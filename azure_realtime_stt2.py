# --- imports you need at top of file (add if missing) ---
import asyncio
import base64
import contextlib
import json
import re
import time
from typing import Optional

import aiohttp
from livekit import rtc
from livekit.agents import stt as stt_api, utils
from livekit.agents.types import (
    NOT_GIVEN,
    NotGivenOr,
    APIConnectOptions,
    DEFAULT_API_CONNECT_OPTIONS,
)
import os
from livekit.agents.utils import AudioBuffer, is_given
SAMPLE_RATE = 24000
NUM_CHANNELS = 1

class AgentBusyGate:
    def __init__(self):
        self._busy = 0
        self._idle_evt = asyncio.Event()
        self._idle_evt.set()  # start idle

    def is_busy(self) -> bool:
        return self._busy > 0

    def mark_busy(self) -> None:
        self._busy += 1
        self._idle_evt.clear()

    def mark_idle(self) -> None:
        self._busy = max(0, self._busy - 1)
        if self._busy == 0:
            self._idle_evt.set()

    async def wait_idle(self) -> None:
        await self._idle_evt.wait()

def _count_tokens_whitespace(s: str) -> int:
    # simple, fast; replace with a tokenizer if you want GPT-like tokens
    return len(s.strip().split())


class SpeechStream(stt_api.SpeechStream):
    """
    LiveKit-driven streaming STT with forced segmentation:
    - Commit and finalize every `token_commit_every` tokens OR `time_commit_s` seconds (whichever first).
    - Uses input_audio_buffer.append + input_audio_buffer.commit.
    - Emits FINAL transcripts on '...transcription.completed'.
    """

    def __init__(
        self,
        *,
        stt: "AzureRealtimeSTT",
        conn_options: APIConnectOptions,
        sample_rate: int = SAMPLE_RATE,
        gate: "AgentBusyGate | None" = None,
        language: str = "en",
    ):
        super().__init__(stt=stt, conn_options=conn_options, sample_rate=sample_rate)
        self._language = language
        self._gate = gate
        self._closing = False

        # Config from parent STT
        self._endpoint = stt._endpoint
        self._api_key = stt._api_key
        self._api_version = stt._api_version
        self._model = stt._model
        self._prompt = stt._prompt
        self._noise_reduction_type = stt._noise_reduction_type

        # Commit policy
        self._token_commit_every = stt._token_commit_every
        self._time_commit_s = stt._time_commit_s

        # State
        self._current_text = ""          # accumulates delta for current (open) segment
        self._awaiting_completed = False # true after we send a commit, until server completes
        self._last_commit_ts = time.time()
        self._send_lock = asyncio.Lock() # serialize ws sends

    def _enqueue_or_emit(self, ev: stt_api.SpeechEvent):
        if self._closing:
            return
        if (
            self._gate
            and self._gate.is_busy()
            and ev.type == stt_api.SpeechEventType.FINAL_TRANSCRIPT
        ):
            async def _flush_when_idle(ev_: stt_api.SpeechEvent):
                await self._gate.wait_idle()
                await asyncio.sleep(0.2)
                if not self._closing:
                    self._event_ch.send_nowait(ev_)
            asyncio.create_task(_flush_when_idle(ev))
        else:
            self._event_ch.send_nowait(ev)

    async def _run(self) -> None:
        # Build ws URL + headers
        base = (self._endpoint or "").rstrip("/")
        if not base:
            raise RuntimeError("AZURE_OPENAI_ENDPOINT is missing")
        url = f"{base}/openai/realtime?api-version={self._api_version}&intent=transcription"
        if url.startswith("http"):
            url = url.replace("http", "ws", 1)

        if not self._api_key:
            raise RuntimeError("AZURE_OPENAI_API_KEY is missing")
        headers = {
            "User-Agent": "LiveKit Agents",
            "OpenAI-Beta": "realtime=v1",
            "api-key": self._api_key,
        }

        # We control segmentation; do NOT enable server VAD here
        session_update = {
            "type": "transcription_session.update",
            "session": {
                "input_audio_format": "pcm16",
                "input_audio_transcription": {
                    "model": self._model,
                    "language": self._language,
                    "prompt": self._prompt or "",
                },
            },
        }
        if self._noise_reduction_type:
            session_update["session"]["input_audio_noise_reduction"] = {
                "type": self._noise_reduction_type
            }

        session = aiohttp.ClientSession()
        ws = await session.ws_connect(url, headers=headers, timeout=self._conn_options.timeout)
        await ws.send_json(session_update)

        async def send_json_safe(payload: dict):
            async with self._send_lock:
                await ws.send_json(payload)

        # ---------------- tasks ----------------

        async def send_task():
            """
            Read from self._input_ch, break into 50ms PCM16 frames, send append.
            """
            audio_bstream = utils.audio.AudioByteStream(
                sample_rate=SAMPLE_RATE,
                num_channels=NUM_CHANNELS,
                samples_per_channel=SAMPLE_RATE // 20,  # 50ms
            )
            try:
                async for data in self._input_ch:
                    frames = []
                    if isinstance(data, rtc.AudioFrame):
                        frames.extend(audio_bstream.write(data.data.tobytes()))
                    elif isinstance(data, self._FlushSentinel):
                        frames.extend(audio_bstream.flush())

                    for frame in frames:
                        await send_json_safe({
                            "type": "input_audio_buffer.append",
                            "audio": base64.b64encode(frame.data.tobytes()).decode("utf-8"),
                        })
            finally:
                # best-effort: flush pending audio; actual finalize handled by timer/thresholds
                pass

        async def commit_timer_task():
            """
            Time-based commit: every _time_commit_s if we have any text accumulated
            and we're not waiting on a previous completion.
            """
            try:
                while True:
                    await asyncio.sleep(0.05)
                    if self._closing:
                        return
                    if self._awaiting_completed:
                        continue
                    if self._current_text and (time.time() - self._last_commit_ts) >= self._time_commit_s:
                        await send_json_safe({"type": "input_audio_buffer.commit"})
                        self._awaiting_completed = True
                        self._last_commit_ts = time.time()
            except asyncio.CancelledError:
                return

        async def recv_task():
            """
            Consume Realtime messages; track tokens and trigger commits.
            Emit FINAL on '...transcription.completed'.
            """
            try:
                while True:
                    msg = await ws.receive()
                    if msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSING):
                        return
                    if msg.type != aiohttp.WSMsgType.TEXT:
                        continue

                    data = json.loads(msg.data)
                    mtype = data.get("type", "")

                    if mtype == "conversation.item.input_audio_transcription.delta":
                        delta = data.get("delta", "")
                        if not delta:
                            continue
                        self._current_text += delta

                        # Token trigger (only if no commit in-flight)
                        if not self._awaiting_completed:
                            tok_count = _count_tokens_whitespace(self._current_text)
                            if tok_count >= self._token_commit_every:
                                await send_json_safe({"type": "input_audio_buffer.commit"})
                                self._awaiting_completed = True
                                self._last_commit_ts = time.time()

                    elif mtype == "conversation.item.input_audio_transcription.completed":
                        transcript = data.get("transcript", "") or ""
                        # Reset segment state FIRST so next segment can start accumulating
                        self._current_text = ""
                        self._awaiting_completed = False
                        self._last_commit_ts = time.time()

                        if transcript:
                            self._enqueue_or_emit(
                                stt_api.SpeechEvent(
                                    type=stt_api.SpeechEventType.FINAL_TRANSCRIPT,
                                    alternatives=[stt_api.SpeechData(text=transcript, language=self._language)],
                                )
                            )
            finally:
                return

        tasks = [
            asyncio.create_task(send_task()),
            asyncio.create_task(commit_timer_task()),
            asyncio.create_task(recv_task()),
        ]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            self._closing = True
            for t in tasks:
                t.cancel()
                with contextlib.suppress(Exception):
                    await t
            # Try to finalize any residual text (best-effort)
            if self._current_text and not self._awaiting_completed:
                with contextlib.suppress(Exception):
                    await send_json_safe({"type": "input_audio_buffer.commit"})
            with contextlib.suppress(Exception):
                await ws.close()
            with contextlib.suppress(Exception):
                await session.close()


class AzureRealtimeSTT(stt_api.STT):
    """
    Streaming STT that segments by token-count/time instead of server VAD.
    """
    def __init__(
        self,
        language: str = "en",
        gate: "AgentBusyGate | None" = None,
        *,
        endpoint: Optional[str] = None,
        api_key: Optional[str] = None,
        model: str = "gpt-4o-mini-transcribe",
        prompt: str = "",
        noise_reduction_type: Optional[str] = None,
        api_version: str = "2025-04-01-preview",
        token_commit_every: int = 10,   # ← configurable
        time_commit_s: float = 2.0,     # ← configurable
    ):
        super().__init__(capabilities=stt_api.STTCapabilities(streaming=True, interim_results=False))
        self._language = language
        self._gate = gate

        self._endpoint = endpoint or os.getenv("AZURE_OPENAI_ENDPOINT")
        self._api_key = api_key or os.getenv("AZURE_OPENAI_API_KEY")
        self._api_version = api_version
        self._model = model
        self._prompt = prompt
        self._noise_reduction_type = noise_reduction_type

        # Commit policy
        self._token_commit_every = max(1, int(token_commit_every))
        self._time_commit_s = max(0.05, float(time_commit_s))

    async def _recognize_impl(
        self,
        buffer: "AudioBuffer",
        *,
        language: NotGivenOr[str] = NOT_GIVEN,
        conn_options: APIConnectOptions,
    ) -> stt_api.SpeechEvent:
        raise NotImplementedError("Non-streaming recognize is not supported. Use stream().")

    def stream(
        self,
        *,
        language: NotGivenOr[str] = NOT_GIVEN,
        conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS,
    ) -> "SpeechStream":
        lang = language if is_given(language) else self._language
        return SpeechStream(
            stt=self,
            conn_options=conn_options,
            sample_rate=SAMPLE_RATE,
            gate=self._gate,
            language=lang,
        )
    
import inspect, io, wave, asyncio
from functools import wraps

AUDIO_METHODS = ("stream", "synthesize_stream", "synthesize", "speak", "generate")

async def _auto_idle_after(gate, seconds: float):
    try:
        await asyncio.sleep(max(0.0, seconds))
    finally:
        gate.mark_idle()
        print(f"[Gate] IDLE (timer {seconds:.3f}s)")

def _estimate_duration_from_obj(obj) -> float | None:
    # Try common properties some TTS adapters expose
    for attr in ("duration", "duration_s", "duration_seconds", "secs"):
        if hasattr(obj, attr):
            try:
                val = float(getattr(obj, attr))
                if val > 0:
                    return val
            except Exception:
                pass
    # Try frame+rate style
    frames = None
    rate = None
    for attr in ("frames", "nframes", "num_frames"):
        if hasattr(obj, attr):
            try:
                frames = int(getattr(obj, attr))
                break
            except Exception:
                pass
    for attr in ("sample_rate", "samplerate", "rate", "hz"):
        if hasattr(obj, attr):
            try:
                rate = int(getattr(obj, attr))
                break
            except Exception:
                pass
    if frames and rate and rate > 0:
        return frames / float(rate)
    return None

def _estimate_duration_from_bytes(audio_bytes: bytes, fallback_rate=24000, fallback_channels=1, sample_bytes=2):
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            return wf.getnframes() / float(wf.getframerate())
    except Exception:
        pass
    if not audio_bytes:
        return 0.0
    samples = len(audio_bytes) / (sample_bytes * fallback_channels)
    return float(samples) / float(fallback_rate)

def _wrap_iterable(gate, it, tail_padding=0.20):
    gate.mark_busy()
    try:
        for chunk in it:
            yield chunk
        if tail_padding > 0:
            time.sleep(tail_padding)  # ok to block briefly; this is sync path
    finally:
        gate.mark_idle()
        print("[Gate] IDLE (iterable consumed)")

def _wrap_audio_methods_in_place(
    obj,
    gate,
    fallback_seconds=2.0,
    padding=0.20,
    known_rate_hz: int | None = None,
    known_channels: int = 1,
):
    for name in AUDIO_METHODS:
        if not hasattr(obj, name):
            continue
        original = getattr(obj, name)
        if not callable(original):
            continue

        # ---- async-generator (streaming) ----
        if inspect.isasyncgenfunction(original):
            @wraps(original)
            async def wrapped_asyncgen(*a, **k):
                print(f"[GatedTTS] {obj.__class__.__name__}.{name} async-gen called")
                gate.mark_busy()
                try:
                    async for chunk in original(*a, **k):
                        yield chunk
                    await asyncio.sleep(padding)  # tail hold
                finally:
                    gate.mark_idle()
                    print(f"[GatedTTS] {obj.__class__.__name__}.{name} async-gen finished")
            setattr(obj, name, wrapped_asyncgen)
            continue

        # ---- coroutine (returns bytes/obj) ----
        if inspect.iscoroutinefunction(original):
            @wraps(original)
            async def wrapped_coro(*a, **k):
                print(f"[GatedTTS] {obj.__class__.__name__}.{name} coro called")
                gate.mark_busy()  # hold during generation too
                try:
                    result = await original(*a, **k)
                    if isinstance(result, (bytes, bytearray)):
                        dur = _estimate_duration_from_bytes(
                            result,
                            fallback_rate=(known_rate_hz or 48000),
                            fallback_channels=known_channels,
                        )
                    else:
                        dur = _estimate_duration_from_obj(result) or fallback_seconds
                    dur = max(dur + padding, fallback_seconds if dur == 0 else dur + padding)
                    asyncio.create_task(_auto_idle_after(gate, dur))  # release after playback+padding
                    return result
                except Exception:
                    gate.mark_idle()
                    raise
            setattr(obj, name, wrapped_coro)
            continue

        # ---- sync (returns bytes/obj/iterable) ----
        @wraps(original)
        def wrapped_sync(*a, **k):
            print(f"[GatedTTS] {obj.__class__.__name__}.{name} sync called")
            gate.mark_busy()  # hold during generation too
            try:
                result = original(*a, **k)
                if hasattr(result, "__iter__") and not isinstance(result, (bytes, bytearray)):
                    print(f"[GatedTTS] {obj.__class__.__name__}.{name} -> iterable")
                    return _wrap_iterable(gate, result, tail_padding=padding)

                if isinstance(result, (bytes, bytearray)):
                    dur = _estimate_duration_from_bytes(
                        result,
                        fallback_rate=(known_rate_hz or 48000),
                        fallback_channels=known_channels,
                    )
                else:
                    dur = _estimate_duration_from_obj(result) or fallback_seconds
                dur = max(dur + padding, fallback_seconds if dur == 0 else dur + padding)
                asyncio.create_task(_auto_idle_after(gate, dur))
                return result
            except Exception:
                gate.mark_idle()
                raise

        setattr(obj, name, wrapped_sync)


def wrap_tts_and_factory(tts_obj, gate, **kwargs):
    _wrap_audio_methods_in_place(tts_obj, gate, **kwargs)
    for factory in ("create", "new", "build", "make"):
        if not hasattr(tts_obj, factory):
            continue
        orig = getattr(tts_obj, factory)
        if not callable(orig):
            continue
        @wraps(orig)
        def wrapped_factory(*a, **k):
            print(f"[GatedTTS] {tts_obj.__class__.__name__}.{factory} called")
            synth = orig(*a, **k)
            try:
                _wrap_audio_methods_in_place(synth, gate, **kwargs)
            except Exception as e:
                print(f"[GatedTTS] failed to wrap returned synthesizer: {e}")
            return synth
        setattr(tts_obj, factory, wrapped_factory)

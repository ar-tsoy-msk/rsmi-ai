import os
import json
import base64
import threading
import time
from typing import Callable, Optional

import pyaudio
import websocket
from dotenv import load_dotenv
from livekit.agents import stt as stt_api
from typing import Callable, Optional
import asyncio
from livekit.agents.types import (
    NOT_GIVEN,
    NotGivenOr,
    APIConnectOptions,
    DEFAULT_API_CONNECT_OPTIONS,
)
from livekit.agents.utils import AudioBuffer, is_given
from collections import deque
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

class AzureRealtimeMicTranscriber:
    """
    Simple microphone -> Azure OpenAI Realtime (transcription) client.

    - Call `start()` to connect and begin streaming mic audio.
    - Provide `on_final`/`on_delta` callbacks to consume transcripts.
    - Call `stop()` to disconnect and clean up.

    By default, emits *only final* transcripts (set emit_deltas=True to also get partials).
    """

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        endpoint: Optional[str] = None,
        model: str = "gpt-4o-mini-transcribe",
        language: str = "en",
        prompt: str = "",
        noise_reduction: Optional[str] = "near_field",
        api_version: str = "2025-04-01-preview",
        intent: str = "transcription",

        # Audio params
        rate: int = 24000,
        channels: int = 1,
        chunk: int = 1024,
        pyaudio_format = pyaudio.paInt16,
        device_index: Optional[int] = None,

        # Commit strategy
        commit_chunks: int = 40,
        commit_seconds: float = 3.5,

        # Transcript emission
        emit_deltas: bool = False,
        on_final: Optional[Callable[[str], None]] = None,
        on_delta: Optional[Callable[[str], None]] = None,
        on_event: Optional[Callable[[dict], None]] = None,
        lk_emit: Optional[Callable[[stt_api.SpeechEvent], None]] = None,
    ):
        load_dotenv()

        self.api_key = api_key or os.environ.get("AZURE_OPENAI_API_KEY")
        if not self.api_key:
            raise RuntimeError("❌ AZURE_OPENAI_API_KEY is missing!")

        self.endpoint = (endpoint or os.environ.get("AZURE_OPENAI_ENDPOINT") or "").rstrip("/")
        if not self.endpoint:
            raise RuntimeError("❌ AZURE_OPENAI_ENDPOINT is missing!")

        self.url = f"{self.endpoint.replace('https', 'wss')}/openai/realtime?api-version={api_version}&intent={intent}"
        self.headers = {"api-key": self.api_key}

        # Session config
        self.model = model
        self.language = language
        self.prompt = prompt
        self.noise_reduction = noise_reduction

        # Audio
        self.rate = rate
        self.channels = channels
        self.chunk = chunk
        self.pyaudio_format = pyaudio_format
        self.device_index = device_index

        self.lk_emit = lk_emit

        # Commit strategy
        self.commit_chunks = commit_chunks
        self.commit_seconds = commit_seconds

        # Emission controls
        self.emit_deltas = emit_deltas
        self.on_final = on_final
        self.on_delta = on_delta
        self.on_event = on_event

        # Runtime
        self._pa = None
        self._stream = None
        self._ws_app = None
        self._ws_thread = None
        self._mic_thread = None
        self._running = False


        self._pending_chunks: list[str] = []




    # ---------- Public API ----------

    def start(self, background: bool = True):
        """Connect and start streaming. If background=True, returns immediately."""
        if self._running:
            return
        self._running = True

        self._ws_app = websocket.WebSocketApp(
            self.url,
            header=self.headers,
            on_open=self._on_open,
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close,
        )

        self._ws_thread = threading.Thread(target=self._ws_app.run_forever, daemon=True)
        self._ws_thread.start()

    def stop(self):
        """Stop streaming and close everything."""
        self._running = False
        try:
            if self._ws_app:
                self._ws_app.close()
        except Exception:
            pass
        if self._mic_thread and self._mic_thread.is_alive():
            self._mic_thread.join(timeout=2.0)
        if self._ws_thread and self._ws_thread.is_alive():
            self._ws_thread.join(timeout=2.0)
        self._teardown_audio()


    def __enter__(self):
        self.start(background=True)
        return self

    def __exit__(self, exc_type, exc, tb):
        self.stop()

    # ---------- WebSocket handlers ----------

    def _on_open(self, ws):
        print("Connected! Start speaking...")

        # Create audio after connection so we can cleanly tear it down on close
        self._setup_audio()

        session = {
            "type": "transcription_session.update",
            "session": {
                "input_audio_format": "pcm16",
                "input_audio_transcription": {
                    "model": self.model,
                    "language": self.language,
                    "prompt": self.prompt,
                },
            },
        }
        if self.noise_reduction:
            session["session"]["input_audio_noise_reduction"] = {"type": self.noise_reduction}

        ws.send(json.dumps(session))

        # Start mic streaming loop
        self._mic_thread = threading.Thread(target=self._mic_loop, args=(ws,), daemon=True)
        self._mic_thread.start()

    # def append_pcm16(self, pcm_bytes: bytes):
    #     """Feed 16-bit PCM (mono, 24 kHz recommended) into Azure."""
    #     if not self._running or not self._ws_app:
    #         return
    #     audio_b64 = base64.b64encode(pcm_bytes).decode("utf-8")
    #     self._ws_app.send(json.dumps({"type": "input_audio_buffer.append", "audio": audio_b64}))
    #     self._commit_chunk_counter += 1
    #     now = time.time()
    #     if (self._commit_chunk_counter >= self.commit_chunks) or ((now - self._last_commit_ts) >= self.commit_seconds):
    #         self.commit()
    # def commit(self):
    #     """Force a buffer commit (tells Azure to emit a transcript unit)."""
    #     if not self._running or not self._ws_app:
    #         return
    #     self._ws_app.send(json.dumps({"type": "input_audio_buffer.commit"}))
    #     self._commit_chunk_counter = 0
    #     self._last_commit_ts = time.time()

    def _on_message(self, ws, message: str):
        try:
            data = json.loads(message)
            evt = data.get("type", "")

            if self.on_event:
                try:
                    self.on_event(data)
                except Exception:
                    pass
            if evt == "conversation.item.input_audio_transcription.completed":
                transcript = data.get("transcript", "")
                if transcript and self.lk_emit:
                    ev = stt_api.SpeechEvent(
                        type=stt_api.SpeechEventType.FINAL_TRANSCRIPT,
                        alternatives=[stt_api.SpeechData(text=transcript, language=self.language)],
                    )
                    self.lk_emit(ev)

        except Exception as e:
            print("Message handling error:", e)

                
    def _on_error(self, ws, error):
        print("WebSocket error:", error)

    def _on_close(self, ws, code, msg):
        print("Disconnected from server.")
        self._running = False
        self._teardown_audio()

    # ---------- Audio + streaming ----------

    def _setup_audio(self):
        if self._pa is None:
            self._pa = pyaudio.PyAudio()
        if self._stream is None:
            kwargs = dict(
                format=self.pyaudio_format,
                channels=self.channels,
                rate=self.rate,
                input=True,
                frames_per_buffer=self.chunk,
            )
            if self.device_index is not None:
                kwargs["input_device_index"] = self.device_index
            self._stream = self._pa.open(**kwargs)

    def _teardown_audio(self):
        try:
            if self._stream:
                self._stream.stop_stream()
                self._stream.close()
        finally:
            self._stream = None
            if self._pa:
                self._pa.terminate()
                self._pa = None

    def _mic_loop(self, ws):

        chunk_count = 0
        last_commit = time.time()

        try:
            while self._running and ws.keep_running:
                audio_data = self._stream.read(self.chunk, exception_on_overflow=False)
                audio_b64 = base64.b64encode(audio_data).decode("utf-8")

                ws.send(json.dumps({
                    "type": "input_audio_buffer.append",
                    "audio": audio_b64
                }))
                chunk_count += 1                                                                                                          
                elapsed = time.time() - last_commit
                if chunk_count >= self.commit_chunks or elapsed >= self.commit_seconds:                                                                      
                    ws.send(json.dumps({"type": "input_audio_buffer.commit"}))
                    chunk_count = 0
                    last_commit = time.time()
        except Exception as e:                                                                                                                        
            print("Audio streaming error:", e)
            try:
                ws.close()                                                                                                                            
            except Exception:
                pass                                                                                                                              
        finally:
            self._teardown_audio()

class SpeechStream(stt_api.SpeechStream):
    def __init__(self, *, stt, conn_options, sample_rate=24000, gate: AgentBusyGate | None = None, language: str = "en"):
        super().__init__(stt=stt, conn_options=conn_options, sample_rate=sample_rate)
        self._language = language
        self._gate = gate
        self._pending_q = deque()               # holds *all* finals to be emitted
        self._flush_task: asyncio.Task | None = None
        self._closing = False
        self._idle_debounce_s = 0.2           #small debounce to avoid flapping

    def _enqueue_or_emit(self, ev: stt_api.SpeechEvent):
        """
        If gate is busy and it's a FINAL_TRANSCRIPT, enqueue.
        Otherwise emit immediately.
        """
        if self._closing:
            return  # or log+drop
        if (
            self._gate
            and self._gate.is_busy()
            and ev.type == stt_api.SpeechEventType.FINAL_TRANSCRIPT
        ):
            self._pending_q.append(ev)          # preserve every final
            if not self._flush_task or self._flush_task.done():
                self._flush_task = asyncio.create_task(self._flush_when_idle())
        else:
            self._event_ch.send_nowait(ev)

    async def _flush_when_idle(self):
        """
        Drain queue in FIFO order whenever the gate is idle.
        If the gate becomes busy mid-drain, pause and resume later.
        """
        # No gate? Drain immediately.
        if not self._gate:
            while self._pending_q and not self._closing:
                self._event_ch.send_nowait(self._pending_q.popleft())
            return

        while not self._closing:
            # Wait for idle, then brief debounce
            await self._gate.wait_idle()
            await asyncio.sleep(self._idle_debounce_s)
            if self._closing:
                return
            if self._gate.is_busy():
                # became busy again; retry next idle
                continue

            # Drain until busy again or queue empty
            while self._pending_q and not self._gate.is_busy() and not self._closing:
                self._event_ch.send_nowait(self._pending_q.popleft())

            # If queue emptied, we're done; otherwise we'll loop and wait for the next idle
            if not self._pending_q:
                return
            await asyncio.sleep(0.05)  # 10ms between emits


    async def _run(self) -> None:
        loop = asyncio.get_running_loop()

        def lk_emit(ev: stt_api.SpeechEvent):
            # hop to this stream's loop, then enqueue or emit
            loop.call_soon_threadsafe(self._enqueue_or_emit, ev)
        self._tx = AzureRealtimeMicTranscriber(
            emit_deltas=False,
            language=getattr(self, "_language", "en"),
            lk_emit=lk_emit,
        )
        self._tx.start(background=True)

        try:
            while True:
                await asyncio.sleep(3600)
        except asyncio.CancelledError:
            pass
        finally:
            # 1) signal shutdown first
            self._closing = True

            # 2) let any active flush finish (best effort)
            if self._flush_task and not self._flush_task.done():
                self._flush_task.cancel()
                try:
                    await self._flush_task
                except Exception:
                    pass

            # 3) on shutdown, drain whatever is left (preserve everything)
            while getattr(self, "_pending_q", None) and self._pending_q:
                self._event_ch.send_nowait(self._pending_q.popleft())

            # 4) stop the transcriber
            self._tx.stop()


class AzureRealtimeSTT(stt_api.STT):
    def __init__(self, language="en", gate: "AgentBusyGate|None" = None):
        super().__init__(capabilities=stt_api.STTCapabilities(streaming=True, interim_results=False))
        self._language = language
        self._gate = gate

    async def _recognize_impl(self, buffer: AudioBuffer, *, language: NotGivenOr[str] = NOT_GIVEN, conn_options: APIConnectOptions) -> stt_api.SpeechEvent:
        raise NotImplementedError("Non-streaming recognize is not supported. Use stream().")

    def stream(self, *, language: NotGivenOr[str] = NOT_GIVEN, conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS) -> "SpeechStream":
        lang = language if is_given(language) else self._language
        return SpeechStream(stt=self, conn_options=conn_options, sample_rate=24000, gate=self._gate, language=lang)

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

# --- imports you need at top of file (add if missing) ---
import asyncio
import base64
import contextlib
import json
import re
import time
import string
from typing import Optional, Any, Dict, List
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
import logging
from livekit.agents.utils import AudioBuffer, is_given
import azure.cognitiveservices.speech as speechsdk
from dataclasses import dataclass
import queue
import threading
import datetime

logger = logging.getLogger(__name__)
SAMPLE_RATE = 16000
NUM_CHANNELS = 1
from dotenv import load_dotenv

load_dotenv()

@dataclass
class TranslationResult:
    """Represents a translation result with metadata"""
    source_language: str
    source_text: str
    translations: Dict[str, str]
    offset_ms: float
    duration_ms: float
    is_final: bool

class AgentBusyGate:
    def __init__(self):
        self._lock = asyncio.Lock()
        self._busy = 0
        self._idle_evt = asyncio.Event()
        self._idle_evt.set()
        self._tts_active = False
        self._thinking = False
        
    def is_busy(self) -> bool:
        """Thread-safe busy check"""
        return self._busy > 0 or self._tts_active or self._thinking
    
    async def mark_busy(self) -> None:
        # async with self._lock:
        self._busy += 1
        self._idle_evt.clear()
        logger.debug(f"[Gate] Marked busy (count: {self._busy})")
    
    async def mark_idle(self) -> None:
        # async with self._lock:
        self._busy = max(0, self._busy - 1)
        if self._busy == 0 and not self._tts_active:
            self._idle_evt.set()
            logger.debug(f"[Gate] Marked idle (count: {self._busy})")
    
    async def mark_tts_started(self) -> None:
        # async with self._lock:
        self._tts_active = True
        self._idle_evt.clear()
        logger.info("[Gate] TTS started - blocking STT")
    
    async def mark_tts_ended(self) -> None:
        # async with self._lock:
        self._tts_active = False
        if self._busy == 0:
            self._idle_evt.set()
            logger.info("[Gate] TTS ended - STT unblocked")
    async def mark_thinking_started(self) -> None:
        self._thinking = True
        self._idle_evt.clear()
        logger.info("[Gate] Agent thinking - blocking STT")
    
    async def mark_thinking_ended(self) -> None:
        self._thinking = False
        if self._busy == 0 and not self._tts_active:
            self._idle_evt.set()
            logger.info("[Gate] Agent thinking ended - STT unblocked")    
    async def wait_idle(self) -> None:
        await self._idle_evt.wait()

class AzureTranslationStream(stt_api.SpeechStream):
    """
    Azure Cognitive Services Translation-based STT stream
    Supports continuous language detection and real-time translation
    """
    def __init__(
        self, 
        *, 
        stt: "AzureTranslationSTT", 
        conn_options: APIConnectOptions, 
        sample_rate: int = SAMPLE_RATE,
        gate: "AgentBusyGate | None" = None,
        source_languages: List[str] = None,
        target_languages: List[str] = None,
        output_language: str = None,
        room: str = None
    ):
        super().__init__(stt=stt, conn_options=conn_options, sample_rate=sample_rate)
        self._gate = gate
        self._closing = False
        
        # Copy config from parent STT
        self._speech_key = stt._speech_key
        self._service_endpoint = stt._service_endpoint
        self._service_region = stt._service_region
        self._source_languages = source_languages or stt._source_languages
        self._target_languages = target_languages or stt._target_languages
        self._primary_language = stt._primary_language
        self._output_language = output_language
        self._room = stt._room
        
        # Transcript queue for TTS coordination
        self._transcript_queue = asyncio.Queue(maxsize=50)
        self._queue_processor_task = None

        # Keep track of accumulated text
        # self._current_accumulated_text: List[str] = []
        self._current_accumulated_text = ""
        self._current_accumulated_puncutations = 0
        
        # Azure recognizer will be created in _run()
        self._recognizer = None
        self._push_stream = None
        
        # Thread-safe queue for passing results from SDK callbacks to async context
        self._result_queue = queue.Queue()
        
    def _enqueue_or_emit(self, ev: stt_api.SpeechEvent):
        """Queue transcripts when TTS is active, emit immediately when idle"""
        # if self._closing:
        #     return
            
        # if (self._gate and self._gate.is_busy() and 
        #     ev.type == stt_api.SpeechEventType.FINAL_TRANSCRIPT):
        #     try:
        #         self._transcript_queue.put_nowait(ev)
        #         logger.debug(f"Queued transcript during TTS: '{ev.alternatives[0].text}' (queue size: {self._transcript_queue.qsize()})")
        #     except asyncio.QueueFull:
        #         try:
        #             dropped = self._transcript_queue.get_nowait()
        #             logger.warning(f"Queue full, dropped: '{dropped.alternatives[0].text[:30]}...'")
        #             self._transcript_queue.put_nowait(ev)
        #         except asyncio.QueueEmpty:
        #             logger.warning("Queue full but empty during cleanup")
        # else:
        #     logger.debug(f"Emitting transcript immediately: '{ev.alternatives[0].text}'")
        #     self._event_ch.send_nowait(ev)
        if self._closing:
            return
            
        if ev.type == stt_api.SpeechEventType.FINAL_TRANSCRIPT:
            # All transcripts go through queue
            try:
                self._transcript_queue.put_nowait(ev)
                if self._gate:
                    logger.debug(f"Queued transcript: '{ev.alternatives[0].text}' (queue size: {self._transcript_queue.qsize()})")

            except asyncio.QueueFull:
                # Drop oldest transcript to make room
                try:
                    dropped = self._transcript_queue.get_nowait()
                    logger.warning(f"Queue full, dropped: '{dropped.alternatives[0].text[:30]}...'")
                    self._transcript_queue.put_nowait(ev)
                except asyncio.QueueEmpty:
                    logger.warning("Queue full but empty during cleanup")
    
    async def _queue_processor_task_func(self):
        """Process queued transcripts when gate becomes idle"""
        try:
            while not self._closing:
                # Wait for gate to become idle
                if self._gate:
                    await self._gate.wait_idle()
                
                # Process all queued transcripts
                while not self._transcript_queue.empty():
                    try:
                        ev = self._transcript_queue.get_nowait()
                        logger.info(f"Releasing queued transcript: '{ev.alternatives[0].text}'")
                        self._event_ch.send_nowait(ev)
                        await asyncio.sleep(0.05)
                    except asyncio.QueueEmpty:
                        break
                
                await asyncio.sleep(0.1)
                
        except asyncio.CancelledError:
            logger.debug("Queue processor task cancelled")
        finally:
            self._flush_queue()
    
    def _flush_queue(self):
        """Flush all remaining transcripts from queue"""
        flushed = 0
        while not self._transcript_queue.empty():
            try:
                ev = self._transcript_queue.get_nowait()
                self._event_ch.send_nowait(ev)
                flushed += 1
            except asyncio.QueueEmpty:
                break
        if flushed > 0:
            logger.info(f"Flushed {flushed} remaining transcripts")
    
    def _setup_azure_recognizer(self):
        """Setup Azure Translation Recognizer with callbacks"""
        # Create translation config
        translation_config = speechsdk.translation.SpeechTranslationConfig(
            subscription= os.environ.get("AZURE_TRANSLATION_KEY"),
            # endpoint=self._service_endpoint,
            endpoint = os.environ.get("AZURE_TRANSLATION_ENDPOINT")
            # region=self._service_region,
        )
        # private_base_url = "wss://ai-speech-rsmi-poc.cognitiveservices.azure.com"
    
        # translation_config.set_property(
        #     speechsdk.PropertyId.SpeechServiceConnection_Host,
        #     "ai-speech-rsmi-poc.cognitiveservices.azure.com"
        # )

        # translation_config.set_property(
        #     speechsdk.PropertyId.Speech_SegmentationSilenceTimeoutMs, "100"
        # )
        translation_config.set_property(speechsdk.PropertyId.Speech_SegmentationStrategy, "Semantic") 
        
        # Set primary language if single language mode
        if len(self._source_languages) == 1:
            translation_config.speech_recognition_language = self._source_languages[0]
        
        # Set target languages
        for target_lang in self._target_languages:
            translation_config.add_target_language(target_lang)
        
        # Create push stream for audio input
        self._push_stream = speechsdk.audio.PushAudioInputStream()
        audio_config = speechsdk.audio.AudioConfig(stream=self._push_stream)
        
        # Setup continuous language detection if multiple source languages
        auto_detect_config = None
        if len(self._source_languages) > 1:
            translation_config.set_property(
                property_id=speechsdk.PropertyId.SpeechServiceConnection_LanguageIdMode,
                value='Continuous'
            )
            auto_detect_config = speechsdk.languageconfig.AutoDetectSourceLanguageConfig(
                languages=self._source_languages
            )
        
        # Create recognizer
        if auto_detect_config:
            self._recognizer = speechsdk.translation.TranslationRecognizer(
                translation_config=translation_config,
                audio_config=audio_config,
                auto_detect_source_language_config=auto_detect_config
            )
        else:
            self._recognizer = speechsdk.translation.TranslationRecognizer(
                translation_config=translation_config,
                audio_config=audio_config
            )
        
        # Connect callbacks
        self._recognizer.recognizing.connect(self._on_recognizing)
        self._recognizer.recognized.connect(self._on_recognized)
        self._recognizer.canceled.connect(self._on_canceled)
        self._recognizer.session_started.connect(self._on_session_started)
        self._recognizer.session_stopped.connect(self._on_session_stopped)
        
        logger.info(f"✅ Azure recognizer setup complete (source: {self._source_languages}, target: {self._target_languages})")
    
    def _on_recognizing(self, evt):
        """Callback for interim results"""
        try:
            result = self._parse_translation_result(evt, is_final=False)
            if result:
                self._result_queue.put(('interim', result))
        except Exception as e:
            logger.error(f"Error in recognizing callback: {e}")
    
    def _on_recognized(self, evt):
        """Callback for final results"""
        try:
            result = self._parse_translation_result(evt, is_final=True)
            if result:
                self._result_queue.put(('final', result))
        except Exception as e:
            logger.error(f"Error in recognized callback: {e}")
    
    def _on_canceled(self, evt):
        """Callback for cancellation"""
        logger.warning(f"Recognition canceled: {evt.reason}")
        if evt.reason == speechsdk.CancellationReason.Error:
            logger.error(f"Error details: {evt.error_details}")
        self._result_queue.put(('error', str(evt.reason)))
    
    def _on_session_started(self, evt):
        logger.info(f"🚀 Azure session started: {evt.session_id}")
    
    def _on_session_stopped(self, evt):
        logger.info(f"⏹️ Azure session stopped: {evt.session_id}")
        self._result_queue.put(('stopped', None))
    
    def _parse_translation_result(self, evt, is_final: bool) -> Optional[TranslationResult]:
        """Parse Azure translation result into structured format"""
        try:
            # Extract source language
            source_lang = self._primary_language
            if evt.result.properties.get(
                speechsdk.PropertyId.SpeechServiceConnection_AutoDetectSourceLanguageResult
            ):
                source_lang = evt.result.properties[
                    speechsdk.PropertyId.SpeechServiceConnection_AutoDetectSourceLanguageResult
                ]
            
            # Get source text
            source_text = evt.result.text
            if not source_text:
                return None
            
            # Get translations
            translations = dict(evt.result.translations)
            # print(translations)
            
            # Extract timing info
            json_str = evt.result.properties.get(
                speechsdk.PropertyId.SpeechServiceResponse_JsonResult, '{}'
            )
            json_result = json.loads(json_str)
            
            offset_ms = json_result.get('Offset', 0) / 10000  # Convert to ms
            duration_ms = json_result.get('Duration', 0) / 10000
            
            return TranslationResult(
                source_language=source_lang,
                source_text=source_text,
                translations=translations,
                offset_ms=offset_ms,
                duration_ms=duration_ms,
                is_final=is_final
            )
        except Exception as e:
            logger.error(f"Error parsing translation result: {e}")
            return None
    
    async def _run(self) -> None:
        """Main run loop for the translation stream"""
        try:
            # Setup Azure recognizer
            self._setup_azure_recognizer()
            
            # Start queue processor
            self._queue_processor_task = asyncio.create_task(self._queue_processor_task_func())
            
            # Start recognition
            self._recognizer.start_continuous_recognition()
            logger.info("Started continuous translation recognition")
            
            # Create tasks
            send_task = asyncio.create_task(self._send_audio_task())
            recv_task = asyncio.create_task(self._receive_results_task())
            
            # Wait for completion
            tasks = [send_task, recv_task]
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            
        finally:
            await self._cleanup()
    
    async def _send_audio_task(self):
        """Send audio data to Azure recognizer"""
        audio_bstream = utils.audio.AudioByteStream(
            sample_rate=SAMPLE_RATE,
            num_channels=NUM_CHANNELS,
            samples_per_channel=SAMPLE_RATE // 20,  # 50ms chunks
        )
        
        try:
            async for data in self._input_ch:
                if self._closing:
                    break
                
                frames = []
                if isinstance(data, rtc.AudioFrame):
                    frames.extend(audio_bstream.write(data.data.tobytes()))
                elif isinstance(data, self._FlushSentinel):
                    frames.extend(audio_bstream.flush())
                
                # Push audio to Azure
                for frame in frames:
                    if self._push_stream:
                        self._push_stream.write(frame.data.tobytes())
        except Exception as e:
            logger.error(f"Error in send audio task: {e}")
        finally:
            if self._push_stream:
                self._push_stream.close()
    
    async def _receive_results_task(self):
        """Receive and process results from Azure recognizer"""
        try:
            while not self._closing:
                # Check for results from SDK callbacks (non-blocking)
                try:
                    result_type, result_data = self._result_queue.get_nowait()
                except queue.Empty:
                    await asyncio.sleep(0.05)
                    continue
                
                if result_type == 'stopped':
                    logger.info("Azure session stopped")
                    break
                
                if result_type == 'error':
                    logger.error(f"Azure error: {result_data}")
                    continue
                
                if result_type in ('interim', 'final'):
                    translation_result: TranslationResult = result_data
                    # print(translation_result)
                    
                    # CRITICAL FIX: Use translated text instead of source text
                    source_text = translation_result.source_text
                    source_language = translation_result.source_language
                    translations = translation_result.translations

                    output_language = source_language
                    text_to_send = source_text

                    if source_language == self._primary_language:
                        # Determine which text to send to LLM
                        
                        # If we have a translation in the target language, use that
                        if translations:
                            # First, try exact match for output language
                            if self._output_language in translations:
                                text_to_send = translations[self._output_language]
                                output_language = self._output_language
                                logger.info(
                                    f"Using translation: [{source_language}] '{source_text}' → "
                                    f"[{output_language}] '{text_to_send}'"
                                )
                            else:
                                # Fallback: use first available translation
                                first_lang = list(translations.keys())[0]
                                text_to_send = translations[first_lang]
                                output_language = first_lang
                                logger.info(
                                    f"Using fallback translation: [{source_language}] '{source_text}' → "
                                    f"[{output_language}] '{text_to_send}'"
                                )
                        else:
                            logger.warning(
                                f"No translations available, using source text: "
                                f"[{source_language}] '{source_text}'"
                            )
                        
                        # Only emit final transcripts

                        # if result_type in ('interim', 'final'):
                        #     if count_conversational_punctuations(text_to_send)- self._current_accumulated_puncutations >= 3:

                        

                        # if result_type == 'final' or result_type == 'interim':
                        if result_type == 'final':
                            speech_event = stt_api.SpeechEvent(
                                type=stt_api.SpeechEventType.FINAL_TRANSCRIPT,
                                alternatives=[
                                    stt_api.SpeechData(
                                        text=text_to_send,  # SEND TRANSLATED TEXT
                                        language=output_language  # WITH TARGET LANGUAGE
                                    )
                                ],
                            )
                            self._enqueue_or_emit(speech_event)
                            
                            transcript_path = f"transcripts/{self._room}.txt"
                            # timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            # line = f"[{timestamp}]: {source_text} ({text_to_send})\n"
                            line = f"{source_text} ({text_to_send})\n"
                            with open(transcript_path, "a", encoding="utf-8") as f:
                                f.write(line)


                    else:
                        logger.info(f"Wrong Language..ignoring")
                        
                        
        except asyncio.CancelledError:
            logger.debug("Receive results task cancelled")
        except Exception as e:
            logger.error(f"Error in receive results task: {e}")
    
    async def _cleanup(self):
        """Cleanup resources"""
        self._closing = True
        
        logger.info("Cleaning up Azure translation stream...")
        
        # Stop recognition
        if self._recognizer:
            try:
                self._recognizer.stop_continuous_recognition()
            except Exception as e:
                logger.error(f"Error stopping recognizer: {e}")
        
        # Cancel queue processor
        if self._queue_processor_task:
            self._queue_processor_task.cancel()
            with contextlib.suppress(Exception):
                await self._queue_processor_task
        
        # Flush queue
        self._flush_queue()
        
        logger.info("✅ Cleanup complete")

class AzureTranslationSTT(stt_api.STT):
    """
    Azure Cognitive Services Translation-based STT
    Supports multi-language detection and real-time translation
    """
    def __init__(
        self,
        *,
        speech_key: Optional[str] = None,
        service_endpoint: Optional[str] = None,
        service_region: Optional[str] = None,
        source_languages: List[str] = None,
        target_languages: List[str] = None,
        primary_language: str = None,
        output_language: str = None,
        gate: "AgentBusyGate | None" = None,
        room: str = None,
    ):
        super().__init__(
            capabilities=stt_api.STTCapabilities(
                streaming=True, 
                interim_results=True
            )
        )
        
        self._speech_key = speech_key or os.getenv("AZURE_TRANSLATION_MODEL_KEY")
        self._service_endpoint = service_endpoint or os.getenv("AZURE_TRANSLATION_MODEL_ENDPOINT")
        self._service_region = service_region or os.getenv("AZURE_SERVICE_REGION", "eastus2")
        self._source_languages = source_languages or ["en-US", "zh-CN"]
        self._target_languages = target_languages or ["en-US"]
        self._primary_language = primary_language
        self._output_language = output_language
        self._gate = gate
        self._room = room
        
        if not self._speech_key:
            raise ValueError("AZURE_SPEECH_KEY is required")
        # if not self._service_endpoint:
        #     raise ValueError("AZURE_SPEECH_ENDPOINT is required")
        if not self._service_region:
            raise ValueError("AZURE_TRANSLATION_REGION is required")
        
        
        logger.info(
            f"Initialized Azure Translation STT: "
            f"source={self._source_languages}, target={self._target_languages}"
        )
    
    async def _recognize_impl(
        self,
        buffer: "AudioBuffer",
        *,
        language: NotGivenOr[str] = NOT_GIVEN,
        conn_options: APIConnectOptions,
    ) -> stt_api.SpeechEvent:
        raise NotImplementedError(
            "Non-streaming recognize is not supported. Use stream()."
        )
    
    def stream(
        self,
        *,
        language: NotGivenOr[str] = NOT_GIVEN,
        conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS,
    ) -> "AzureTranslationStream":
        return AzureTranslationStream(
            stt=self,
            conn_options=conn_options,
            sample_rate=SAMPLE_RATE,
            gate=self._gate,
            source_languages=self._source_languages,
            target_languages=self._target_languages,
            output_language= self._output_language,
            room = self._room
        )


# Keep existing event setup functions
def setup_agent_session_events(session, gate: AgentBusyGate):
    """Setup agent session events for TTS coordination"""
    try:
        @session.on("agent_state_changed")
        def on_agent_state_changed(event):
            old_state = event.old_state
            new_state = event.new_state
            
            logger.info(f"Agent state: {old_state} → {new_state}")
            if new_state == 'thinking':
                asyncio.create_task(gate.mark_thinking_started())
            elif old_state == 'thinking':
                asyncio.create_task(gate.mark_thinking_ended())
            
            if new_state == 'speaking':
                asyncio.create_task(gate.mark_tts_started())
            elif old_state == 'speaking' and new_state in ('listening', 'thinking'):
                asyncio.create_task(gate.mark_tts_ended())
        
        @session.on("user_input_transcribed")
        def on_user_input_transcribed(event):
            transcript = event.transcript
            logger.info(f"User input processed: '{transcript}'")
        
        logger.info("✅ Event-based transcript queueing enabled")
        return True
        
    except Exception as e:
        logger.error(f"❌ Failed to setup events: {e}")
        return False
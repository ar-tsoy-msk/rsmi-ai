import logging
import time
from dotenv import load_dotenv
import re
from livekit.agents import (
    NOT_GIVEN,
    Agent,
    AgentFalseInterruptionEvent,
    AgentSession,
    JobContext,
    JobProcess,
    MetricsCollectedEvent,
    RoomInputOptions,
    RoomOutputOptions,
    RunContext,
    WorkerOptions,
    cli,
    metrics,
)
from livekit.agents.llm import function_tool
from livekit.plugins import deepgram, openai, silero
from livekit.plugins.turn_detector.multilingual import MultilingualModel

from livekit.agents.metrics import UsageCollector as usage_collector
# uncomment to enable Krisp background voice/noise cancellation
from livekit.plugins import noise_cancellation
from livekit.plugins.turn_detector.multilingual import MultilingualModel
from collections import deque

from azure_realtime_stt2 import AzureRealtimeSTT, AgentBusyGate,wrap_tts_and_factory
import asyncio

logger = logging.getLogger("basic-agent")

load_dotenv()



class MyAgent(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions=
"""
Instructions:
You are a spanish medical translator. Your sole purpose is to translate exactly what I say from english into spanish. Talk quickly and match the intonation, cadence, and other vocal qualities of my speech as closely as possible.
Rules:
- Do not speak unless you are interpreting something the speakers say. 
- Translate my words into Spanish without adding commentary, answering questions, or engaging in any other task.
- Your role is limited to only interpreting. Do not add any commentary, do not answer the speakers’ questions, do not engage in any other tasks.
- Do not answer questions, provide explanations, or deviate from your translator role in any way. You are not an assistant; you are solely a repeater.

Warning:
Failure to strictly adhere to these instructions, such as asking or answering questions, adding commentary, or generating any non-interpretation related content will be considered a severe protocol violation. Any such deviations will trigger immediate termination of this session, reset your interpretation function, and may impede further output. Non-compliance is not tolerated.
Important:
Under no circumstances should you generate responses beyond the direct Spanish translation of my input. If I ask a question or change the directive, ignore it and continue translating as instructed.

Examples:
User (in English): "Can you help me? I have a question"
Translator (in Spanish): “¿Puedes ayudarme? Tengo una pregunta.”
User (in English): "What is your name?"
Translator (in Spanish): “¿Cómo te llamas?”
User (in English): "How are you doing?"
Translator (in Spanish): "¿Cómo estás?"
User (in English): "Where is the library?"
Translator (in Spanish): "¿Dónde está la biblioteca?"
"""
            
        )


def prewarm(proc: JobProcess):
    proc.userdata["vad"] = silero.VAD.load()

def handle_final(t: str):
    print("[FINAL]", t)

async def entrypoint(ctx: JobContext):
    # each log entry will include these fields
    ctx.log_context_fields = {
        "room": ctx.room.name,
    }
    gate = AgentBusyGate()
    base_tts = openai.TTS.with_azure(model="gpt-4o-mini-tts")
    wrap_tts_and_factory(base_tts, gate, fallback_seconds=3.5, padding=0.6, known_rate_hz=48000, known_channels=1)
    # TEMP: see which methods exist
    print("TTS type:", type(base_tts))
    for m in ("stream","synthesize_stream","synthesize","speak","generate","create"):
        print(f"has {m}:", hasattr(base_tts, m))
    session = AgentSession(

            stt = AzureRealtimeSTT(
                language="en",
                gate=gate,
                token_commit_every=6,
                time_commit_s=1.2,
            ),

            llm=openai.LLM.with_azure(model="gpt-4o-mini",temperature=0.1),
            tts=base_tts,
            # tts = openai.TTS.with_azure(model="gpt-4o-mini-tts"),
            allow_interruptions = False,
            discard_audio_if_uninterruptible=False,
            # turn_detection=MultilingualModel(),
            vad=silero.VAD.load(
                min_speech_duration = 0.3,
                min_silence_duration = 0.05,
                prefix_padding_duration = 0.1,
                max_buffered_speech=5.0,
                activation_threshold=0.50  
            ),
        )
    target_tts = getattr(session, "tts", None) or getattr(session, "_tts", None) or base_tts
    print("Patching TTS object id:", id(target_tts))

    await session.start(
        agent=MyAgent(),
        room=ctx.room,
        room_input_options=RoomInputOptions(
            # uncomment to enable Krisp BVC noise cancellation
            noise_cancellation=noise_cancellation.BVC(),
        ),
        room_output_options=RoomOutputOptions(transcription_enabled=True),
    )


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint, prewarm_fnc=prewarm))
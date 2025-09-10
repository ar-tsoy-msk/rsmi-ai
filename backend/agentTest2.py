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
from livekit.plugins import openai
# uncomment to enable Krisp background voice/noise cancellation
from livekit.plugins import noise_cancellation
from collections import deque

from azure_translation_model_plugin_stt import AgentBusyGate
import asyncio
import os

from azure_translation_model_plugin_llm import PassThroughLLM
from azure_translation_model_plugin_stt import AzureTranslationSTT,setup_agent_session_events
logger = logging.getLogger("basic-agent")

load_dotenv()

# source Language -> transcriper can recongize this language
# Target language -> expected output language to be translated to
# Primary language -> Expected input language



class MyAgent(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions= ""
        )



lang = "en-US"
other_lang = "es-US"

async def entrypoint(ctx: JobContext):
    # each log entry will include these fields
    ctx.log_context_fields = {
        "room": ctx.room.name,
    }
    gate = AgentBusyGate()
    session = AgentSession(
            stt = AzureTranslationSTT(
                source_languages=[lang,other_lang],  # Auto-detect between these
                target_languages=[other_lang],  # Translate to these
                primary_language=lang,
                output_language =other_lang,
                gate=gate,
            ),
            llm=PassThroughLLM(),
            tts = openai.TTS.with_azure(model="gpt-4o-mini-tts"),
            allow_interruptions = True,
            vad=None,
        )
    setup_agent_session_events(session, gate)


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
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
import logging
import time
from dotenv import load_dotenv
import re
from livekit.agents import (
    NOT_GIVEN,
    Agent,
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
# from azure_translation_model_plugin_llm import AzureOpenAILLM

from azure_translation_model_plugin_stt import AzureTranslationSTT,setup_agent_session_events
logger = logging.getLogger("basic-agent")
# from livekit.plugins import azure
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
            # llm = AzureOpenAILLM(
            #     api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            #     azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
            #     deployment_name="gpt-4o-mini",
            #     temperature=0.0
            # ),
            tts = openai.TTS.with_azure(model="gpt-4o-mini-tts"),
            # tts = azure.TTS(
            #     speech_endpoint = "https://ai-speech-rsmi-poc.cognitiveservices.azure.com/",
            #     speech_key = os.getenv("AZURE_TRANSLATION_MODEL_KEY"),
            #     speech_region = 'eastus2',
            #     language = other_lang
            # ),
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
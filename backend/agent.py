from dotenv import load_dotenv
import os
from livekit import agents
from livekit.agents import AgentSession, Agent, RoomInputOptions,RoomIO
from livekit.plugins import (
    openai,
    noise_cancellation,
    silero
)
from livekit.plugins.turn_detector.multilingual import MultilingualModel
from livekit.plugins import deepgram
from tools import system_prompt, lang_dict
import asyncio
from livekit import api
# import Path
import json
import time
from openai.types.beta.realtime.session import TurnDetection
# from azure_realtime_stt import (
#     AzureRealtimeSTT,
#     AgentBusyGate,
#     setup_agent_session_events,
#     wrap_tts_for_events
# )
from tools import get_free_port
from azure_translation_model_plugin_llm import AzureOpenAILLM

# from azure_translation_model_plugin_llm import PassThroughLLM
from azure_translation_model_plugin_stt import AzureTranslationSTT,setup_agent_session_events,AgentBusyGate
import asyncio

load_dotenv()

from datetime import datetime
os.environ["LIVEKIT_AGENTS_IPC_METHOD"] = "tcp" 
os.environ["LIVEKIT_AGENTS_IPC_TIMEOUT"] = "60"


    
class Assistant(Agent):
    def __init__(self,pitch_shift_semitones: float = -4.0) -> None:
        prompt = os.environ.get("LANGUAGE_PROMPT", "")
        
        super().__init__(instructions="")
        # else:
        #     super().__init__(instructions=system_prompt+"For this session please translate between English and Chinese and vice versa")
        self.pitch_shift_semitones = pitch_shift_semitones
    




async def entrypoint(ctx: agents.JobContext):
    voice = os.environ.get("AGENT_VOICE", "coral")
    gate = AgentBusyGate() 
    room = os.environ.get("ROOM_NAME")
    language = os.environ.get("LANGUAGE","en")
    language = lang_dict[language]
    other_language = os.environ.get("OTHER_LANGUAGE","en")
    other_language = lang_dict[other_language]

    if language == other_language:
        other_language = "en-US"
    session = AgentSession(
        stt=AzureTranslationSTT(
            source_languages= [language,other_language],
            target_languages= [other_language],
            primary_language = language,
            output_language = other_language,
            gate = gate,
            room = room
    ),

        # llm=PassThroughLLM(),
        llm = AzureOpenAILLM(
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
            deployment_name="gpt-4o-mini",
            temperature=0.0
        ),
        tts=openai.TTS.with_azure(model="gpt-4o-mini-tts", voice=voice),
        allow_interruptions = True,
        vad = None
    )
    setup_agent_session_events(session, gate)


    await ctx.connect()
    # Initialize RoomIO *after* session is created
    room_io = RoomIO(session, room=ctx.room)
    room_name = ctx.room.name
    await room_io.start()
    lkapi = api.LiveKitAPI()
    room_service = lkapi.room
    response = await room_service.list_participants(
    api.room_service.ListParticipantsRequest(room=room_name)
    )
    agent_name = ctx.job.agent_name

    user_name = agent_name.split("-agent")[0]

    # finds the user the agent is named after
    user_identity = None
    for participant in response.participants:
        if participant.name == user_name:
            user_identity = participant.identity
            break
        
    # Manually sets who the agent is listening to
    room_io.set_participant(user_identity)

    def log_transcription(text):
        print(json.dumps({
            "timestamp": time.time(),
            "event": "user_transcription",
            "text": text
        }), flush=True)

    session.on_text = log_transcription

    await session.start(
        room=ctx.room,
        agent=Assistant(),
        room_input_options=RoomInputOptions(
            noise_cancellation=noise_cancellation.BVC(),
        ),
    )

    # Gets the local particpant (agent) identity and associates it with the user
    # Updates user metadata with {agent_identity:string} while also maintaining previous info
    # Metadata is string
    local_participant = ctx.room.local_participant
    user = await room_service.get_participant(
    api.room_service.RoomParticipantIdentity(room=room_name,identity = user_identity)
    )
    temp = json.loads(user.metadata)
    temp["agent_identity"] = local_participant.identity

    await lkapi.room.update_participant(api.UpdateParticipantRequest(
    room=room_name,
    identity=user_identity,
    metadata=json.dumps(temp),
    ))
    


    await lkapi.aclose()

    # # Wait for session to complete or handle shutdown
    # try:
    #     await session.wait_for_completion()
    # except KeyboardInterrupt:
    #     print("[agent] Received interrupt, shutting down gracefully", flush=True)
    # except Exception as e:
    #     print(f"[agent] Error in session: {e}", flush=True)
    # finally:
    #     await session.stop()
    #     await ctx.room.disconnect()
    #     print("[agent] Agent stopped successfully", flush=True)

   

# Create and dispatch the agent to a room
async def create_dispatch(agentName: str, room_name: str):
    lkapi = api.LiveKitAPI()

    # Create the dispatch
    dispatch = await lkapi.agent_dispatch.create_dispatch(
        api.CreateAgentDispatchRequest(
            agent_name=agentName,
            room=room_name,
            metadata = '{"user_id": "12345"}',
            # metadata = json.dumps({"user_name": agentName})
        )
    )
    print("Created dispatch:", dispatch,flush=True)

    # List all dispatches in the room
    dispatches = await lkapi.agent_dispatch.list_dispatch(room_name=room_name)
    print(f" There are {len(dispatches)} dispatch(es) in room '{room_name}'",flush=True)

    await lkapi.aclose()

def run_agent(agentName):
    agents.cli.run_app(
        agents.WorkerOptions(
            entrypoint_fnc=entrypoint,
            agent_name=agentName,
            port = get_free_port()
        )
    )
# Main entry
if __name__ == "__main__":
    import sys
    agent_name = os.environ.get("USER","test")+"-agent"
    room_name = os.environ.get("ROOM_NAME","hii")
    agent_voice = os.environ.get("AGENT_VOICE","coral")
    language = os.environ.get("LANGUAGE","en")
    print(f"[INFO] Agent '{agent_name}' joining room '{room_name}' with voice '{agent_voice}' and language pair '{language}'", flush=True)


    if not all([room_name, agent_voice]):
        print("Missing ROOM_NAME or AGENT_VOICE env vars",flush=True)
        sys.exit(1)

    # Launch agent in a separate thread
    from multiprocessing import Process

    # Start agent in separate process
    agent_process = Process(target=run_agent, args=(agent_name,))
    # agent_process = Process(target=run_agent, args=(agentName,))
    agent_process.start()

    # Create dispatch from main thread

    try:
        asyncio.run(create_dispatch(agent_name, room_name))
    except Exception as e:
        print(" Error dispatching agent:", e,flush=True)
        agent_process.terminate()
        sys.exit(1)

    # Wait for agent to finish
    agent_process.join()

# if __name__ == "__main__":
#     agents.cli.run_app(
#         agents.WorkerOptions(entrypoint_fnc=entrypoint,agent_name="my-interpreter-agent")
#         )

# Run python agent.py console       
# https://docs.livekit.io/home/get-started/authentication/
# 
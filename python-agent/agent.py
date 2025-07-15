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
from tools import system_prompt
import asyncio
from livekit import api
# import Path
import json
import time
env_path = os.path.join(os.path.dirname(__file__), '../.env.local')
load_dotenv(dotenv_path=env_path)


class Assistant(Agent):
    def __init__(self,pitch_shift_semitones: float = -4.0) -> None:
        language_pair = os.environ.get("LANGUAGE_PAIR", "English<>Spanish")
        
        # userLan = input("Please Enter which language to use\n1.English<>Spanish\n2.English<>Chinese\n")
        
        super().__init__(instructions=system_prompt+f"For this session please translate between {language_pair} and vice versa")
        # else:
        #     super().__init__(instructions=system_prompt+"For this session please translate between English and Chinese and vice versa")
        self.pitch_shift_semitones = pitch_shift_semitones


def prewarm_fnc(proc: agents.JobProcess):
    # load silero weights and store to process userdata
    proc.userdata["vad"] = silero.VAD.load()


async def entrypoint(ctx: agents.JobContext):
    voice = os.environ.get("AGENT_VOICE", "coral")
    session = AgentSession(
        llm=openai.realtime.RealtimeModel.with_azure(
            turn_detection = None,
            azure_deployment= os.environ["AZURE_OPENAI_DEPLOYMENT"],
            voice = voice,
            azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
            api_key=os.environ["AZURE_OPENAI_API_KEY"]
        ),
        allow_interruptions = False,
        # turn_detection="manual",
        vad = silero.VAD.load(),
        # turn_detection=MultilingualModel(),
        stt=deepgram.STT(model="nova-3", language="multi")
                )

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

    user_identity = None
    for participant in response.participants:
        if participant.name == user_name:
            user_identity = participant.identity
            break
        
    
    room_io.set_participant(user_identity)

    

    await session.start(
        room=ctx.room,
        agent=Assistant(),
        room_input_options=RoomInputOptions(
            noise_cancellation=noise_cancellation.BVC(),
        ),
    )
    # get the agent identity and update the associated user with metadata of agent identity
    local_participant = ctx.room.local_participant
    await lkapi.room.update_participant(api.UpdateParticipantRequest(
    room=room_name,
    identity=user_identity,
    metadata=json.dumps({"agent_identity": f"{local_participant.identity}"}),
    ))
    session.output.set_transcription_enabled(True)

    # transcript_dir = Path(__file__).parent / "transcripts"
    # transcript_dir.mkdir(exist_ok=True)
    session_transcript = []

    # @session.output.on_transcription
    # async def on_transcription(result):
    #     speaker = result.user or "Unknown"
    #     text = result.text
    #     timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
    #     line = f"[{timestamp}] {speaker}: {text}"
        
    #     # Append to in-memory buffer
    #     session_transcript.append(line)
    #     transcript_file = transcript_dir / f"{room_name}.txt"

    #     # Append to file
    #     with open(transcript_file, "a", encoding="utf-8") as f:
    #         f.write(line + "\n")


    # await ctx.shutdown(reason="Session ended")
    await lkapi.aclose()

   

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
            prewarm_fnc=prewarm_fnc
        )
    )
# Main entry
if __name__ == "__main__":
    import sys

    # if len(sys.argv) != 2:
    #     print("Usage: python agent.py dev",flush=True)
    #     sys.exit(1)

    # agent_name = os.environ.get("USER")+"-agent"
    # room_name = os.environ.get("ROOM_NAME")
    # agent_voice = os.environ.get("AGENT_VOICE")
    # language_pair = os.environ.get("LANGUAGE_PAIR", "English<>Spanish")  # Optional default
    # print(f"[INFO] Agent '{agent_name}' joining room '{room_name}' with voice '{agent_voice}' and language pair '{language_pair}'", flush=True)


    # if not all([room_name, agent_voice]):
    #     print("Missing ROOM_NAME or AGENT_VOICE env vars",flush=True)
    #     sys.exit(1)
 
    # # room_name = input("Enter the room name (e.g. 81hi-l578): ").strip()
    # room_name = 'my-room'
    agentName = input("Enter the agent name: ").strip()

    # Launch agent in a separate thread
    from multiprocessing import Process

    # Start agent in separate process
    # agent_process = Process(target=run_agent, args=(agent_name,))
    agent_process = Process(target=run_agent, args=(agentName,))
    agent_process.start()

    # Create dispatch from main thread

    try:
        asyncio.run(create_dispatch(agentName, "my-room"))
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
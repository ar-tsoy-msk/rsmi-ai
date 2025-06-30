from dotenv import load_dotenv
import os
from livekit import agents
from livekit.agents import AgentSession, Agent, RoomInputOptions
from livekit.plugins import (
    openai,
    noise_cancellation,
    silero
)
from livekit.plugins.turn_detector.multilingual import MultilingualModel
from livekit.plugins import deepgram
from tools import system_prompt


env_path = os.path.join(os.path.dirname(__file__), '../.env.local')
load_dotenv(dotenv_path=env_path)


class Assistant(Agent):
    def __init__(self,pitch_shift_semitones: float = -4.0) -> None:
        
        # userLan = input("Please Enter which language to use\n1.English<>Spanish\n2.English<>Chinese\n")
        
        super().__init__(instructions=system_prompt+"For this session please translate between English and Spanish and vice versa")
        # else:
        #     super().__init__(instructions=system_prompt+"For this session please translate between English and Chinese and vice versa")
        self.pitch_shift_semitones = pitch_shift_semitones



async def entrypoint(ctx: agents.JobContext):
    session = AgentSession(
        llm=openai.realtime.RealtimeModel.with_azure(
            turn_detection = None,
            azure_deployment= os.environ["AZURE_OPENAI_DEPLOYMENT"],
            voice = "coral",
            azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
            api_key=os.environ["AZURE_OPENAI_API_KEY"]
        ),
        vad = silero.VAD.load(),
        # turn_detection=MultilingualModel(),
        stt=deepgram.STT(model="nova-3", language="multi")
        #   stt = openai.STT.with_azure(
        #         model="gpt-4o-transcribe",
        #         azure_deployment= "gpt-4o",
        #         api_key=os.environ["AZURE_OPENAI_API_KEY"],
        #     )
                )

    await session.start(
        room=ctx.room,
        agent=Assistant(),
        room_input_options=RoomInputOptions(
            # LiveKit Cloud enhanced noise cancellation
            # - If self-hosting, omit this parameter
            # - For telephony applications, use `BVCTelephony` for best results
            
        ),
    )

    await ctx.connect()

    # await session.generate_reply(
    #     instructions="Only act as an interpreter"
    # )


if __name__ == "__main__":
    agents.cli.run_app(
        agents.WorkerOptions(entrypoint_fnc=entrypoint,agent_name="my-interpreter-agent")
        )

# Run python agent.py console       
# https://docs.livekit.io/home/get-started/authentication/
# 
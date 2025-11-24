import asyncio
import logging

from dotenv import load_dotenv
from livekit import api
from livekit import rtc
from livekit.agents import (
    Agent,
    AgentSession,
    AutoSubscribe,
    JobContext,
    JobProcess,
    RoomInputOptions,
    RoomIO,
    RoomOutputOptions,
    StopResponse,
    WorkerOptions,
    cli,
    llm,
    utils,
)
from livekit.plugins import deepgram, silero
import os
from datetime import datetime
from selective_mute import swap_tracks,human_int_sub_swap
import sqlite3
from azure_realtime_stt import detect_iso6391
import json
from tools import get_free_port
from livekit.plugins import openai
# Connect to the database
conn = sqlite3.connect("interpreters.db")
# Cursor
cursor = conn.cursor()

# Create table for room/interpreter mapping
cursor.execute("""
CREATE TABLE IF NOT EXISTS room_interpreters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    room TEXT NOT NULL,
    interpreter_identity TEXT NOT NULL,
    lang TEXT,
    lang_set TEXT,
    int_sub_lang TEXT
)
""")
# Save changes
conn.commit()
conn.close()

load_dotenv()

logger = logging.getLogger("transcriber")


# This example demonstrates how to transcribe audio from multiple remote participants.
# It creates agent sessions for each participant and transcribes their audio.

    
TRANSCRIPT_DIR = "transcripts"

os.makedirs(TRANSCRIPT_DIR, exist_ok=True)
class Transcriber(Agent):
    def __init__(self, *, participant_identity: str,room_name: str):
        super().__init__(
            instructions="not-needed",
            # stt=deepgram.STT(model="nova-3", language="multi"),
            stt = openai.STT.with_azure(
    model="gpt-4o-mini-transcribe",
  ),
        )
        self.participant_identity = participant_identity
        self.room_name = room_name

    async def on_user_turn_completed(self, chat_ctx: llm.ChatContext, new_message: llm.ChatMessage):
        user_transcript = new_message.text_content
        # logger.info(f"{self.participant_identity} -> {user_transcript}")
        user_transcript = new_message.text_content
        speaker = self.participant_identity.split("__")[0]
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Add a checker here to see if there is a human interpreter in the room or not, if there is then we use this transcript, if not then we skip
        conn = sqlite3.connect("interpreters.db")
        cursor = conn.cursor()
        cursor.execute("SELECT lang FROM room_interpreters WHERE room = ?", (self.room_name,))
        row = cursor.fetchone()
        if row:
            # Derive room name from chat_ctx if available
            transcript_path = os.path.join(TRANSCRIPT_DIR, f"{self.room_name}.txt")
            
            line = f"[{timestamp}] {speaker}: {user_transcript}\n"

            with open(transcript_path, "a", encoding="utf-8") as f:
                f.write(line)
                try:
                    print(line)
                    # DB work
                    conn = sqlite3.connect("interpreters.db")
                    cursor = conn.cursor()
                    # ✅ use self.room_name consistently
                    cursor.execute(
                        "SELECT interpreter_identity, lang, lang_set, int_sub_lang "
                        "FROM room_interpreters WHERE room = ?",
                        (self.room_name,)
                    )
                    conn.commit()
                    row = cursor.fetchone()
                    if row:
                        name, lang, lang_set, int_lang_sub = row
                        print(f"Interpreter: {name}, Language: {lang}, Language Pair: {lang_set}")
                    else:
                        name = lang = lang_set = int_lang_sub = ""
                        print("No interpreter found for that room.")

                    # Language detection
                    detected_lang = detect_iso6391(user_transcript)
                    print(f"{timestamp}: Detected {detected_lang} spoken in room by {speaker}")

                    # Routing logic
                    if name:
                        # if name in speaker:
                        #     # interpreter spoke
                        #     if detected_lang != lang:
                        #         if detected_lang in lang_set:
                        #             await swap_tracks(self.room_name, detected_lang, f"{speaker}: {user_transcript}\n")
                        # else:
                        #     # patient/provider spoke
                        #     if detected_lang != int_lang_sub:
                        #         if detected_lang in lang_set:
                        #             await human_int_sub_swap(self.room_name, detected_lang)
                        if not(name in speaker):
                            if detected_lang != int_lang_sub:
                                if detected_lang in lang_set:
                                    await human_int_sub_swap(self.room_name, detected_lang)
                except Exception:
                    # ✅ surface errors so you see why “nothing happens”
                    logger.exception("on_user_turn_completed post-write logic failed")
                finally:
                    try:
                        conn.close()
                    except Exception:
                        pass

            logger.info(line.strip())
            raise StopResponse()

class MultiUserTranscriber:
    def __init__(self, ctx: JobContext, vad):
        self.ctx = ctx
        self.vad = vad
        self._sessions: dict[str, AgentSession] = {}
        self._tasks: set[asyncio.Task] = set()

    def start(self):
        self.ctx.room.on("participant_connected", self.on_participant_connected)
        self.ctx.room.on("participant_disconnected", self.on_participant_disconnected)

    async def aclose(self):
        await utils.aio.cancel_and_wait(*self._tasks)

        await asyncio.gather(*[self._close_session(session) for session in self._sessions.values()])

        self.ctx.room.off("participant_connected", self.on_participant_connected)
        self.ctx.room.off("participant_disconnected", self.on_participant_disconnected)

    def on_participant_connected(self, participant: rtc.RemoteParticipant):
        if participant.identity in self._sessions:
            return

        logger.info(f"starting session for {participant.identity}")
        task = asyncio.create_task(self._start_session(participant))
        self._tasks.add(task)

        def on_task_done(task: asyncio.Task):
            # try:
            #     self._sessions[participant.identity] = task.result()
            # finally:
            #     self._tasks.discard(task)
            try:
                sess = task.result()  # will raise if _start_session failed
                self._sessions[participant.identity] = sess
            except Exception:
                logger.exception(f"Failed to start session for {participant.identity}")
            finally:
                self._tasks.discard(task)

        task.add_done_callback(on_task_done)

    def on_participant_disconnected(self, participant: rtc.RemoteParticipant):
        # if (session := self._sessions.pop(participant.identity)) is None:
        session = self._sessions.pop(participant.identity, None)
        if session is None:
            return

        logger.info(f"closing session for {participant.identity}")
        task = asyncio.create_task(self._close_session(session))
        self._tasks.add(task)
        task.add_done_callback(lambda _: self._tasks.discard(task))

    async def _start_session(self, participant: rtc.RemoteParticipant) -> AgentSession:
        if participant.identity in self._sessions:
            return self._sessions[participant.identity]

        # session = AgentSession(
        #     vad=self.ctx.proc.userdata["vad"],
        # )
        session = AgentSession(vad=self.vad)

        room_io = RoomIO(
            agent_session=session,
            room=self.ctx.room,
            participant=participant,
            input_options=RoomInputOptions(
                # text input is not supported for multiple room participants
                # if needed, register the text stream handler by yourself
                # and route the text to different sessions based on the participant identity
                text_enabled=False,
            ),
            output_options=RoomOutputOptions(
                transcription_enabled=True,
                audio_enabled=False,
            ),
        )
        await room_io.start()
        await session.start(
            agent=Transcriber(
                participant_identity=participant.identity,
                room_name=self.ctx.room.name,
            )
        )
        return session

    async def _close_session(self, sess: AgentSession) -> None:
        await sess.drain()
        await sess.aclose()


async def entrypoint(ctx: JobContext):
    # transcriber = MultiUserTranscriber(ctx)

    # Try to use VAD from prewarm; if missing, load now (one-time)
    try:
        vad = ctx.proc.userdata.get("vad")  # ctx.proc exists in worker
    except Exception:
        vad = None
    if vad is None:
        vad = silero.VAD.load()

    transcriber = MultiUserTranscriber(ctx, vad=vad)    
    transcriber.start()

    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)
    for participant in ctx.room.remote_participants.values():
        # handle all existing participants
        transcriber.on_participant_connected(participant)

    async def cleanup():
        await transcriber.aclose()

    ctx.add_shutdown_callback(cleanup)

async def create_dispatch(agent_name: str, room_name: str):
    lkapi = api.LiveKitAPI()

    dispatch = await lkapi.agent_dispatch.create_dispatch(
        api.CreateAgentDispatchRequest(
            agent_name=agent_name,
            room=room_name,  
            metadata='{"user_id": "tester"}' 
        )
    )

    print("Created dispatch for transcriber:", dispatch)
    await lkapi.aclose()

def prewarm(proc: JobProcess):
    proc.userdata["vad"] = silero.VAD.load()

def run_agent(agent_name):
    cli.run_app(
        WorkerOptions(agent_name = agent_name,
                      entrypoint_fnc=entrypoint, 
                        prewarm_fnc=prewarm,
                        port = get_free_port()))


if __name__ == "__main__":
    from multiprocessing import Process
    import sys
    room_name = os.environ.get("ROOM_NAME","my-room")
    agent_name = os.environ.get("AGENT_NAME",f'{room_name}-transcriber')
    transcriber_agent_process = Process(target=run_agent, args=(agent_name,))
    transcriber_agent_process.start()

    # Create dispatch from main thread

    try:
        asyncio.run(create_dispatch(agent_name,room_name))
    except Exception as e:
        print(" Error dispatching agent:", e,flush=True)
        transcriber_agent_process.terminate()
        sys.exit(1)
    
    # Wait for agent to finish
    transcriber_agent_process.join()

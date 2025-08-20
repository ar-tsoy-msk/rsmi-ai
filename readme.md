Setup api_server

env.local is assumed to outside backend directory

Steps
    Create venv 'python -m venv venv' './venv/Script/activate'

    Install dependcies 'pip install -r requirements.txt'

    Install model weights 'python agent.py download-files'

    Altering livekit silero VAD
        venv>Lib>livekit>plugins>silero>vad.py
            replace with contents of replacerVad.py

        venv>Lib>livekit>agents>vad.py
            Add " AUDIO_FRAME = "audio_frame" " to 
                @unique
                class VADEventType(str, Enum):

Run api server 'uvicorn api_server:app --port 8000'

Explaination of Files
    api_server.py 
        API server
    launcher.py
        Creates Agent subprocesses
    replaceVad.py
        Placeholder code for copying 
    selective_mute.py
        Logic for selectively muting/subscribing to tracks in a room
    tools.py
        System prompt
    transcriber.py
        Transcriber Agent to be deployed in room
    agent.py
        Logic for starting and deploying agent for simulateous interpretation

Notes
    /start-interpreting/
        Will deploy an agent for every particpant in room, will take ~20 seconds to deploy (maybe longer for first time running)
            Will work on faster deployment
        Currently working on selective muting endpoint, will be based on users language metadata
        Currently working on transcriber agent logic


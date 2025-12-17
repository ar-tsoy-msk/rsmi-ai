Setup api_server

.env file within is assumed to outside backend directory

Steps
    Create venv 'python -m venv venv' './venv/Script/activate'

    Install dependcies 'pip install -r requirements.txt'

    Install model weights 'python agentTest2.py download-files'


Run api server 'uvicorn api_server:app --port 8000'

Run Redis Cache Server
docker run -d -p 6379:6379 redis:latest


Explaination of Files
    api_server.py 
        API server
    agent_launcher.py
        Creates Agent subprocesses
    transcriber_launcher.py
        Creates transcriber agent subprocess
    selective_mute.py
        Logic for selectively muting/subscribing to tracks in a room
    tools.py
        System prompt,functions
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


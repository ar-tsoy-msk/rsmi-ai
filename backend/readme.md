Setup api_server



Steps
    Create venv 'python -m venv venv' './venv/Script/activate'

    Install dependcies 'pip install -r requirements.txt'

    Install model weights 'python agentTest2.py download-files'

    .env.example file is provided


Run api server 'uvicorn api_server:app --port 8000'

Run Redis Cache Server
docker run -d -p 6379:6379 redis:latest

Create and Run Docker Container
    Dockerfile

    docker-compose.yml

Explaination of Files
    api_server.py 
        API server
    agent_launcher.py
        Creates Agent subprocesses
        Logs written to process_logs/agent
    transcriber_launcher.py
        Creates transcriber agent subprocess
        Logs written to process_logs/transcriber
    selective_mute.py
        Logic for selectively muting/subscribing to tracks in a room
    tools.py
        System prompt,functions
    transcriber.py
        Transcriber Agent to be deployed in room
    agent.py
        Logic for starting and deploying agent for simulateous interpretation
    azure_translation_model_plugin_llm.py
        Custom implementation of Livekit Agent LLM Plugin
        Listens for events sent from STT to procress through LLM to act as a context checker
    azure_translation_model_plugin_stt.py
        Custom implementation of Livekit Agent STT Plugin
        Contains
            SimpleStableTracker - tracks stable sentences from azure Translation STT
            TranslationResult - Stores results from Translation Model
            AgentBusyGate -  Keeps track of Interpreter Agent state and determines when is safe to send results through to LLM


            
Endpoints
    /start-interpreting/
        Will deploy an agent for every particpant in room, will take ~20 seconds to deploy 
    
    /interrupt-session/

    /swap-tracks/



# Setup api_server

## Steps

1. **Create venv**
   ```bash
   python -m venv venv
   ./venv/Scripts/activate
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Install model weights**
   ```bash
   python agentTest2.py download-files
   ```

4. **Environment setup**
   - `.env.example` file is provided

5. **Run api server**
   ```bash
   uvicorn api_server:app --port 8000
   ```

## Run Redis Cache Server
```bash
docker run -d -p 6379:6379 redis:latest
```

## Create and Run Docker Container
- `Dockerfile`
- `docker-compose.yml`

---

## Explanation of Files

### `api_server.py`
API server

### `agent_launcher.py`
- Creates Agent subprocesses
- Logs written to `process_logs/agent`

### `transcriber_launcher.py`
- Creates transcriber agent subprocess
- Logs written to `process_logs/transcriber`

### `selective_mute.py`
- Logic for selectively muting/subscribing to tracks in a room
- Determines which state the session is in and determines how all users tracks should be routed

### `tools.py`
System prompt, functions

### `transcriber.py`
Transcriber Agent to be deployed in room

### `agent.py`
Logic for starting and deploying agent for simultaneous interpretation

### `azure_translation_model_plugin_llm.py`
- Custom implementation of Livekit Agent LLM Plugin
- Listens for events sent from STT to process through LLM to act as a context checker and translation validator
- Commented Out Class PassThroughLLM, was used previously before translation validator was added, bypasses LLM and sends results to TTS

### `azure_translation_model_plugin_stt.py`
Custom implementation of Livekit Agent STT Plugin. Contains:
- **SimpleStableTracker** - tracks stable sentences from Azure Translation STT
- **TranslationResult** - Stores results from Translation Model
- **AgentBusyGate** - Keeps track of Interpreter Agent state and determines when is safe to send results through to LLM
- **Echo Mitigation Strategy** - Only sends through results that match the language intended

### `room_cache.py`
Keeps track of the session Human interpreter and updates which language they are listening to

---

## Current Translation Pipeline Models

- Azure AI Speech Translate Model (STT)
- Azure OpenAI GPT-4o mini (LLM)
- Azure OpenAI TTS (TTS)

**Azure Blob Storage** used to store session transcripts

---

## Current Audio Setup of Room

### Each Interpreting Session includes:
- 2 AI Interpreting Agents (1 for each language group)
- 1 Transcriber Agent
- Provider
- Patient
- Caregivers
- Human Interpreter

Each Interpreting Session separated according to language group: **English** and **Non-English**

**Goal:** Reduce in-room echo as much as possible

---

## 2 Possible Audio Setups

### 1. AI-Enabled RSMI Interpreting

#### English Group

**Provider:**
- ✓ Subscribed to AI Interpreter Agent that translates from Non-English→English
- ✗ Unsubscribed to English Caregivers
- ✗ Unsubscribed to Non-English Patient/Caregivers
- ✗ Unsubscribed to Human Interpreter

**Caregiver:**
- ✓ Subscribed to AI Interpreter Agent that translates from Non-English→English
- ✗ Unsubscribed to English Providers/Caregivers
- ✗ Unsubscribed to Non-English Patient/Caregivers
- ✗ Unsubscribed to Human Interpreter

#### Non-English Group

**Patient:**
- ✓ Subscribed to AI Interpreter Agent that translates from English→Non-English
- ✗ Unsubscribed to English Provider/Caregivers
- ✗ Unsubscribed to Non-English Caregivers
- ✗ Unsubscribed to Human Interpreter

**Caregiver:**
- ✓ Subscribed to AI Interpreter Agent that translates from English→Non-English
- ✗ Unsubscribed to English Provider/Caregivers
- ✗ Unsubscribed to Non-English Caregivers
- ✗ Unsubscribed to Human Interpreter

#### Human Interpreter
- ✓ Subscribed to Provider Track (English)
- ✗ Unsubscribed to Caregivers (English, Non-English)
- ✗ Unsubscribed to Patient (Non-English)
- ✓ Subscribed to both AI Agent Interpreter Tracks

---

### 2. Human RSMI Interpreting
*(Enabled once Human Interpreter presses "Interrupt AI Session")*

#### English Group

**Provider:**
- ✗ Unsubscribed to English Caregivers
- ✗ Unsubscribed to Non-English Patient/Caregivers
- ✓/✗ Unsubscribed/Subscribed to Human Interpreter

**Caregiver:**
- ✗ Unsubscribed to English Providers/Caregivers
- ✗ Unsubscribed to Non-English Patient/Caregivers
- ✓/✗ Unsubscribed/Subscribed to Human Interpreter

#### Non-English Group

**Patient:**
- ✗ Unsubscribed to English Provider/Caregivers
- ✗ Unsubscribed to Non-English Caregivers
- ✓/✗ Unsubscribed/Subscribed to Human Interpreter

**Caregiver:**
- ✗ Unsubscribed to English Provider/Caregivers
- ✗ Unsubscribed to Non-English Patient/Caregivers
- ✓/✗ Unsubscribed/Subscribed to Human Interpreter

#### Human Interpreter
Based on `/swap-tracks/` switches between the 2 language groups:

**English Toggle:**
- All English group users will be subscribed to Human Interpreter
- Human Interpreter will be subscribed to Non-English Patient Track

**Non-English Toggle:**
- All Non-English group users will be subscribed to Human Interpreter
- Human Interpreter will be subscribed to English Provider Track

---

## Endpoints

### `/start-interpreting/`
Will deploy an agent for every participant in room (takes ~20 seconds to deploy)

### `/interrupt-session/`

### `/swap-tracks/`

---

## Documentation

[LiveKit Python API Reference](https://docs.livekit.io/reference/python/livekit/api/)

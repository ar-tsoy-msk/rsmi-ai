## Meetings & LiveKit

### Room IDs

- Generated as `AAA-BBB` on the Home screen using uppercase alphanumerics.
- Join screen accepts 6 characters and formats to `AAA-BBB`.

### Token issuance

- `units.ts` POSTs to `/api/tokens` with:
  - `roomName`, `participantName`, `metadata` (language, voice, interpreter flag).
- Server assigns implicit role (first=doctor) and returns `{ serverUrl, participantToken, roomName }`.

### Connecting to LiveKit

- `Conference` creates a `Room` with publish defaults and adaptive stream.
- After connect, the mic is enabled; local role is parsed from `localParticipant.metadata`.

### Participants model

- Each human participant can have a corresponding automation agent (identity starts with `agent-`).
- The UI aggregates:
  - Name, role, speaking indicator, muted state.
  - Presence of related agent.

### Auto‑mute behavior

- If no interpreter is present and the local user has no agent, the mic is muted.
- If an interpreter joins or an agent is present for the local user, the mic is enabled.

### Start interpreting

- After fetching connection details, the app POSTs `/api/start-interpreting` with `{ roomName, voice }`.
- The backend starts the interpreting pipeline for the room.

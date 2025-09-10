## Architecture

### High-level

- **Frontend**: React 19 + Ionic React + Effector for state, built with Vite. LiveKit client provides real‑time audio rooms.
- **Mobile**: Capacitor wraps the same web build (`dist/`) for iOS/Android.
- **Server**: Fastify service issues LiveKit tokens and proxies control calls (e.g., start interpreting) to a backend orchestrator.

### Frontend modules

- `src/app.tsx`: App shell. Routes: `/` (home), `/settings`, `/meetings/:id`, `/join`. Wraps providers: `IntlProvider`, Ant Design `ConfigProvider`, Ionic App, Effector gates, Router & Toast holders.
- `src/core/`
  - `app.ts`: `AppGate` root gate.
  - `router.ts`: Saves `history` in a gate and exposes `push`/`replace` effects.
  - `toast.ts`: Global success/error toasts via Ionic `useIonToast`.
  - `deep-linking.tsx`: Handles OS open-url events; navigates to `#/join?room=...`.
- `src/meetings/`
  - `meeting-screen.tsx`: Orchestrates pre-join flow then opens `Conference` inside an `IonModal`.
  - `pre-join.tsx`: Shows `MeetingConnectionInfo` + `UserPreferences` before token fetch.
  - `user-preferences.tsx`: Collects username, language, voice, interpreter flag, mic enable and device; starts preview track; validates inputs.
  - `conference.tsx`: Connects to LiveKit (`Room`) with chosen options, manages audio tracks and participants list, auto‑mutes logic, exit prompts.
  - `meeting-connection-info.tsx`: QR code + share button + copy‑to‑clipboard.
  - `media-device-select.tsx`: Device picker wired to LiveKit hooks.
  - `units.ts`: Effector stores/events, token fetching, start‑interpreting trigger, local persistence.

### Server

- `server/server.ts`:
  - `/api/health`: health check.
  - `/api/tokens`: Issues LiveKit tokens. Assigns implicit role (first = doctor). Persists a short postfix cookie to keep identity uniqueness per device.
  - `/api/start-interpreting`: Proxies to `BACKEND_URL/start-interpreting` with room and voice.
  - Serves static `dist/` files for web hosting.

### Data flow

1. Home creates or Join enters a `roomId`.
2. Pre‑join collects preferences → POST `/api/tokens` → receive `ConnectionDetails`.
3. On success, frontend immediately POSTs `/api/start-interpreting`.
4. `Conference` connects to LiveKit with the returned `serverUrl` and `participantToken`.
5. Participants metadata informs role, interpreter flag, and related automation agent.

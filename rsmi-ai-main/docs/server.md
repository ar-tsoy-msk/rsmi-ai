## Server

A small Fastify service that:

- Serves the built web app (`dist/`).
- Exposes `/api` endpoints used by the frontend.
- Talks to LiveKit (token issuance) and an external backend (interpreting control).

### Endpoints

- `GET /api/health`: Returns `{ status: "ok" }`.
- `POST /api/tokens`:
  - Request: `{ roomName, participantName, metadata? }`.
  - Behavior:
    - Reads a short cookie to keep a stable, unique identity postfix per device.
    - Computes implicit role: first participant is `doctor`, others default to `patient`.
    - Merges role into provided metadata.
    - Issues a short‑lived LiveKit token with publish/subscribe grants.
  - Response: `{ serverUrl, roomName, participantName, participantToken }`.
- `POST /api/start-interpreting`:
  - Request: `{ roomName, voice }`.
  - Proxies to `BACKEND_URL/start-interpreting` with `{ room, agent_voice }`.
  - Returns `202` on success.

### Environment

Required variables (see `EnvVarsSchema` in `server.ts`):

- `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, `LIVEKIT_URL`
- `COOKIE_SECRET`
- `BACKEND_URL`

### Development

```bash
cd server
npm run dev
# Uses Node --experimental-strip-types and loads ../.env
```

### Production

Options:

- Run `npm run start` with env vars set.
- Or bundle with esbuild: `npm run build` → `server.mjs`.
- PM2 scripts are provided: `pm2:start`, `pm2:stop`, `pm2:delete`, `pm2:logs`, `pm2:monitor`.

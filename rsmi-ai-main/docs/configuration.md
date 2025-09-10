## Configuration

### App config (`src/config.ts`)

- **defaultLocale**: default UI language (`en`).
- **languages**: list used by the preferences selector.
- **api**: Base API path. On web it is `/api` (served by the Node server), on mobile it points to the hosted web URL plus `/api`.
- **videoOptions**: LiveKit client defaults; VP9 codec and high-quality presets by default.
- **toastDuration**: Ionic toast duration (ms).
- **webAppUrl**: Public base URL used to build shareable meeting links and QR codes.

### `package.json` (root)

- **scripts**:
  - `dev`: run Vite dev server.
  - `build`: TypeScript build then Vite production build (outputs to `dist/`).
  - `preview`: local preview of production build.
  - `build:capacitor`: build and `cap sync` native platforms.
  - `i18n:*`: extract/compile/verify message catalogs to `lang/`.
  - `server`: runs the API/token service in `server/` (dev mode).
- **dependencies**: Ionic, Capacitor, LiveKit client, Effector, React Intl, Ant Design, Tailwind, etc.

```json
{
  "scripts": {
    "dev": "vite --host",
    "build": "tsc -b && vite build",
    "server": "cd server && npm run dev"
  }
}
```

### Capacitor (`capacitor.config.ts`)

```ts
export default {
  appId: "org.mskcc.rsmiai",
  appName: "aiRSMI",
  webDir: "dist",
  plugins: { CapacitorHttp: { enabled: true } },
}
```

- `webDir` must match the Vite output folder.
- `CapacitorHttp` is enabled for cross‑platform HTTP calls from mobile builds.

### Environment variables (server)

The `server/` service expects these environment variables (see `server/server.ts`):

- `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`: LiveKit credentials.
- `LIVEKIT_URL`: LiveKit server WebSocket URL (e.g., `wss://your-livekit.example.com`).
- `COOKIE_SECRET`: secret for signing cookies.
- `BACKEND_URL`: URL of the orchestration backend handling interpreting.

Provide them via `server/package.json` scripts using `--env-file=../.env`, or your deployment environment.

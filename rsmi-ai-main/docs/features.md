## Features

### Core user flows

- **Create interpreter session**: Home screen creates a new room ID like `ABC-123` and opens the pre-join screen for the host (implicit role assignment makes the first participant the doctor).
- **Join interpreter session**: Enter a 6‑character ID or scan a QR to join. The server issues a LiveKit token and the app connects to audio.
- **Share meeting**: Display a QR code and shareable URL. Tap the meeting ID to copy it.
- **Audio participation**: Microphone enable/disable and device selection. Local mic auto‑mutes unless the participant has an assigned agent or an interpreter is present.
- **Interpreter automation**: After joining, the app requests the backend to start interpreting for the room (voice can be male/female).
- **Deep links**: `#/join?room=ABC-123` routes directly to the Join screen with the prefilled ID. Mobile OS links are handled via Capacitor.

### Internationalization (i18n)

- UI supports languages: English (`en`), Spanish (`es`), Mandarin (`zh`), Russian (`ru`), Arabic (`ar`), Bengali (`bn`).
- Language is persisted on device and used to populate participant metadata.

### Persistence of preferences

- The following settings are persisted locally using `effector-storage/local`:
  - Username, language, preferred voice, audio device, audio enabled flag, role, interpreter flag.

### Roles and presence

- Roles: `doctor`, `patient`, `caregiver`, `interpreter`.
- First participant in a room becomes `doctor` (computed by server). Others default to `patient` unless `isInterpreter` flag is set in metadata.
- UI indicates presence of automation agent and speaking status per participant.

### Platform support

- Web (Vite), iOS and Android (Capacitor/Ionic). Uses device barcode scanner and OS share sheet when available.

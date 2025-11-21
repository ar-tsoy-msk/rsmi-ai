## Troubleshooting

### Cannot join room / token errors

- Check server logs for `/api/tokens`. Ensure LiveKit env vars are set and correct.
- Verify `LIVEKIT_URL` is reachable from the client network (WebSocket allowed).

### No audio / mic not working

- Ensure mic permissions are granted in the browser/app.
- On pre‑join, enable microphone and pick a valid input device.
- If no interpreter or agent is present, the app might auto‑mute the mic; ensure an interpreter joins or an agent is assigned.

### QR scan not working on web

- Barcode scanning requires the Capacitor plugin on mobile. On web, use manual ID entry.

### Sharing not available

- Some desktop browsers may not support the Share API; copy the link manually by tapping the meeting ID.

### Certificate validation errors on Android

- If you encounter `CertPathValidatorException` or SSL handshake errors, check the [Certificate Management](./certificate-management.md) guide.
- The app includes automatic fallbacks for certificate issues, but updating expired certificates is recommended.
- Common symptoms: network request failures, "trust anchor not found" errors.

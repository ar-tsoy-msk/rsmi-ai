## Mobile & Capacitor

### Capacitor project structure

- iOS app in `ios/`, Android app in `android/`.
- Capacitor uses the built web assets from `dist/`.
- Configured in `capacitor.config.ts`.

### Native plugins used

- `@capacitor/barcode-scanner`: QR scanning on Join screen.
- `@capacitor/share`: share meeting link from `MeetingConnectionInfo`.
- `@capacitor/app`: deep-link handling (`appUrlOpen`).
- `@capacitor/core` HTTP: enabled for mobile network requests.

### Build and run

```bash
npm run build
npx cap sync
npx cap open ios   # or: npx cap open android
```

### Deep links

- When the app is opened with a URL containing `room=AAA-BBB`, the app navigates to `#/join?room=AAA-BBB`.

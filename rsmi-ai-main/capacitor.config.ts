import type { CapacitorConfig } from "@capacitor/cli"

const config: CapacitorConfig = {
  appId: "org.mskcc.rsmiai",
  appName: "aiRSMI",
  webDir: "dist",
  plugins: {
    CapacitorHttp: {
      enabled: true,
      androidRequestsUseCors: true,
    },
  },
  android: {
    allowMixedContent: true,
    captureInput: true,
    webContentsDebuggingEnabled: true,
  },
}

export default config

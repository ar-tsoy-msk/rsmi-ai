import { Capacitor } from "@capacitor/core"

const isWeb = Capacitor.getPlatform() === "web"

const webAppUrl = "https://rsmi.poc.azure.mskcc.org"
// const webAppUrl = "http://localhost:8080"

export const config = {
  platform: Capacitor.getPlatform(),
  isWeb,
  defaultLocale: "en",
  languages: [
    { label: "English", value: "en" },
    { label: "Español", value: "es" },
    { label: "Mandarin", value: "zh" },
    { label: "Русский", value: "ru" },
    { label: "عربي", value: "ar" },
    { label: "বাংলা", value: "bn" },
  ] as const,
  // api: 'http://localhost:8080/api', // MARK: dev only
  // api: isWeb ? "/api" : `${webAppUrl}/api`,
  api: `${webAppUrl}/api`,
  videoOptions: {
    codec: "vp9" as const,
    hq: true,
  },
  toastDuration: 5000,
  webAppUrl,
}

import { IonApp, IonRouterOutlet } from "@ionic/react"
import { IonReactHashRouter } from "@ionic/react-router"
import { Route } from "react-router-dom"
import { IntlProvider } from "react-intl"
import { ConfigProvider } from "antd"
import { getDsmTheme } from "@mskcc/theme-antd"
import { useUnit } from "effector-react"

import { AppGate } from "./core/app"
import { RouterHistoryHolder } from "./core/router"
import { ToastHolder } from "./core/toast"

import { HomeScreen } from "./home/home-screen"
import { SettingsScreen } from "./home/settings-screen"
import { MeetingScreen } from "./meetings/meeting-screen"
import { JoinMeetingScreen } from "./meetings/join-meeting-screen"
import { $language } from "./meetings/units"
import { config } from "./config"
import DeepLinking from "./core/deep-linking"

import en from "../lang/en.json"
import es from "../lang/es.json"
import zh from "../lang/zh.json"
import ru from "../lang/ru.json"
import ar from "../lang/ar.json"
import bn from "../lang/bn.json"
import { SelectRoleScreen } from "./home/select-role-screen.tsx"
import { SelectLanguageScreen } from "./home/select-language-screen.tsx"
import LanguageMenu from "./components/language-menu.tsx"
import SettingsMenu from "./components/settings-menu.tsx"

const messages: Record<string, Record<string, string>> = {
  en,
  es,
  zh,
  ru,
  ar,
  bn,
}

export function App() {
  const locale = useUnit($language)

  return (
    <IntlProvider locale={locale} defaultLocale={config.defaultLocale} messages={messages[locale] ?? messages["en"]}>
      <ConfigProvider theme={getDsmTheme("light", "consumer")}>
        <IonApp>
          <IonReactHashRouter>
            <DeepLinking />
            <IonRouterOutlet id="main-content">
              <Route path="/" exact component={HomeScreen} />
              <Route path="/select-language" component={SelectLanguageScreen} />
              <Route path="/select-role" component={SelectRoleScreen} />
              <Route path="/settings" component={SettingsScreen} />
              <Route path="/meetings/:id" exact component={MeetingScreen} />
              <Route path="/join" component={JoinMeetingScreen} />
            </IonRouterOutlet>

            <SettingsMenu />
            <LanguageMenu />

            <RouterHistoryHolder />
            <ToastHolder />
          </IonReactHashRouter>
        </IonApp>

        <AppGate />
      </ConfigProvider>
    </IntlProvider>
  )
}

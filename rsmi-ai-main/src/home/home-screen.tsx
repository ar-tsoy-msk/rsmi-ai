import { IonPage, IonContent, IonButton, IonIcon } from "@ionic/react"
import { defineMessages, useIntl } from "react-intl"
import { add, people, settings } from "ionicons/icons"
import { Link } from "react-router-dom"

import Logo from "@mskcc/fundamentals/dist/logo/assets/logo-stacked-sans-large-navy.png"

import { randomString } from "../utils"

const messages = defineMessages({
  app_name: {
    id: "home.app_name",
    defaultMessage: "RSMI",
  },
  settings: {
    id: "home.settings",
    defaultMessage: "Settings",
  },
  new_meeting_title: {
    id: "home.new_meeting_title",
    defaultMessage: "START NEW INTERPRETER SESSION",
  },
  join_meeting_title: {
    id: "home.join_meeting_title",
    defaultMessage: "JOIN INTERPRETER SESSION",
  },
})

export function HomeScreen() {
  const intl = useIntl()

  return (
    <IonPage>
      <IonContent>
        <div className="relative flex min-h-screen flex-col items-center justify-center gap-4">
          <img src={Logo} alt="logo" className="mt-10 mb-auto max-h-40 w-auto place-self-center" />

          <div className="py-2 text-center text-5xl font-bold text-[#002569]">
            {intl.formatMessage(messages.app_name)}
          </div>
          <div className="flex w-full flex-col gap-4 px-4">
            <Link to={`/meetings/${createMeetingId()}`}>
              <IonButton expand="block" fill="solid">
                <div className="flex w-full flex-row items-center justify-center py-6">
                  <IonIcon icon={add} className="text-6xl" />
                  <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.new_meeting_title)}</div>
                </div>
              </IonButton>
            </Link>

            <Link to="/join">
              <IonButton expand="block" fill="outline">
                <div className="flex w-full flex-row items-center justify-center py-6">
                  <IonIcon icon={people} className="text-6xl" />
                  <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.join_meeting_title)}</div>
                </div>
              </IonButton>
            </Link>
          </div>

          <IonButton className="mt-auto place-self-start" fill="clear" routerLink="/settings">
            <IonIcon slot="start" icon={settings}></IonIcon>
            <div className="ml-2">{intl.formatMessage(messages.settings)}</div>
          </IonButton>
        </div>
      </IonContent>
    </IonPage>
  )
}

function createMeetingId() {
  return `${randomString(3).toUpperCase()}-${randomString(3).toUpperCase()}`
}

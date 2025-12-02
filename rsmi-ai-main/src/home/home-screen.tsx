import { IonButton, IonContent, IonPage, useIonRouter } from "@ionic/react"
import { defineMessages, useIntl } from "react-intl"
import { Link } from "react-router-dom"

import Logo from "@mskcc/fundamentals/dist/logo/assets/logo-stacked-sans-large-navy.png"

import { randomString } from "../utils"
import { useUnit } from "effector-react/effector-react.umd"
import { $role, roleChanged } from "../meetings/units.ts"
import { useLayoutEffect } from "react"
import { MainHeader } from "../components/main-header.tsx"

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
    defaultMessage: "START SESSION",
  },
  join_meeting_title: {
    id: "home.join_meeting_title",
    defaultMessage: "JOIN SESSION",
  },
})

export function HomeScreen() {
  const intl = useIntl()
  const router = useIonRouter()
  const role = useUnit({ value: $role, onChange: roleChanged })

  useLayoutEffect(() => {
    if (!role?.value) {
      router.push("/select-language")
    }
  }, [])

  return (
    <IonPage>
      <IonContent>
        <MainHeader />

        <div className="relative pt-56">
          <div className="opacity-40">
            <img src={Logo} alt="logo" className="mt-10 mb-auto max-h-40 w-auto place-self-center" />

            <div className="py-2 text-center font-serif text-5xl text-[#002569]">
              {intl.formatMessage(messages.app_name)}
            </div>
          </div>
        </div>

        <div className="absolute bottom-0 flex w-full flex-col gap-4 p-4">
          {role.value === "doctor" ? (
            <Link to={`/meetings/${createMeetingId()}`}>
              <IonButton expand="block" fill="solid">
                <div className="flex w-full flex-row items-center justify-center">
                  <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.new_meeting_title)}</div>
                </div>
              </IonButton>
            </Link>
          ) : (
            <Link to="/join">
              <IonButton expand="block" fill="outline">
                <div className="flex w-full flex-row items-center justify-center">
                  <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.join_meeting_title)}</div>
                </div>
              </IonButton>
            </Link>
          )}
        </div>
      </IonContent>
    </IonPage>
  )
}

function createMeetingId() {
  return `${randomString(3).toUpperCase()}-${randomString(3).toUpperCase()}`
}

import { IonButton, IonContent, IonPage, useIonRouter } from "@ionic/react"
import { defineMessages, useIntl } from "react-intl"
import { $role, roleChanged } from "../meetings/units.ts"
import type { Role } from "../types.ts"
import { useUnit } from "effector-react"
import { DefaultHeader } from "../components/default-header.tsx"

const messages = defineMessages({
  title: {
    id: "select_role.title",
    defaultMessage: "Please select your role",
  },
  doctor_button: {
    id: "select_role.doctor_button",
    defaultMessage: "I AM THE HEALTHCARE PROVIDER",
  },
  patient_button: {
    id: "select_role.patient_button",
    defaultMessage: "I AM THE PATIENT",
  },
  caregiver_button: {
    id: "select_role.caregiver_button",
    defaultMessage: "I AM THE CAREGIVER",
  },
  interpreter_button: {
    id: "select_role.interpreter_button",
    defaultMessage: "I AM THE INTERPRETER",
  },
})

export function SelectRoleScreen() {
  const intl = useIntl()
  const router = useIonRouter()
  const role = useUnit({ value: $role, onChange: roleChanged })

  const setRole = (value: Role) => {
    role.onChange(value)
    router.push("/settings")
  }

  return (
    <IonPage className="settings-screen">
      <IonContent>
        <DefaultHeader />

        <div className="relative">
          <div className="heading-block title flex h-96 w-full flex-row items-center justify-center text-center">
            {intl.formatMessage(messages.title)}
          </div>

          <div className="flex w-full flex-col gap-4 px-4">
            <IonButton expand="block" fill="solid" onClick={() => setRole("doctor")}>
              <div className="flex w-full flex-row items-center justify-center">
                <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.doctor_button)}</div>
              </div>
            </IonButton>
            <IonButton expand="block" fill="solid" onClick={() => setRole("patient")}>
              <div className="flex w-full flex-row items-center justify-center">
                <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.patient_button)}</div>
              </div>
            </IonButton>
            <IonButton expand="block" fill="solid" onClick={() => setRole("caregiver")}>
              <div className="flex w-full flex-row items-center justify-center">
                <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.caregiver_button)}</div>
              </div>
            </IonButton>
            <IonButton expand="block" fill="solid" onClick={() => setRole("interpreter")}>
              <div className="flex w-full flex-row items-center justify-center">
                <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.interpreter_button)}</div>
              </div>
            </IonButton>
          </div>

          {/*<IonButton className="mt-auto place-self-start" fill="clear" routerLink="/settings">*/}
          {/*  <IonIcon slot="start" icon={settings}></IonIcon>*/}
          {/*  <div className="ml-2">{intl.formatMessage(messages.settings)}</div>*/}
          {/*</IonButton>*/}
        </div>
      </IonContent>
    </IonPage>
  )
}

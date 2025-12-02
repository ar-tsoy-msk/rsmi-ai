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
  i_am_a_doctor: {
    id: "select_role.i_am_a_doctor",
    defaultMessage: "I AM A DOCTOR",
  },
  i_am_a_patient: {
    id: "select_role.i_am_a_patient",
    defaultMessage: "I AM A PATIENT",
  },
  i_am_a_caregiver: {
    id: "select_role.i_am_a_caregiver",
    defaultMessage: "I AM A CAREGIVER",
  },
  i_am_an_interpreter: {
    id: "select_role.i_am_an_interpreter",
    defaultMessage: "I AM AN INTERPRETER",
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
                <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.i_am_a_doctor)}</div>
              </div>
            </IonButton>
            <IonButton expand="block" fill="solid" onClick={() => setRole("patient")}>
              <div className="flex w-full flex-row items-center justify-center">
                <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.i_am_a_patient)}</div>
              </div>
            </IonButton>
            <IonButton expand="block" fill="solid" onClick={() => setRole("caregiver")}>
              <div className="flex w-full flex-row items-center justify-center">
                <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.i_am_a_caregiver)}</div>
              </div>
            </IonButton>
            <IonButton expand="block" fill="solid" onClick={() => setRole("interpreter")}>
              <div className="flex w-full flex-row items-center justify-center">
                <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.i_am_an_interpreter)}</div>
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

import { useCallback, useEffect } from "react"
import { IonContent, IonPage, useIonRouter } from "@ionic/react"
import { useParams } from "react-router-dom"
import { useUnit } from "effector-react"

import { Conference } from "./conference"
import { $connectionDetails, $role, loadConnectionDetailsFx, roleChanged } from "./units"

export function MeetingScreen() {
  const { id } = useParams<{ id: string }>()
  const router = useIonRouter()

  const details = useUnit({
    value: $connectionDetails,
    load: loadConnectionDetailsFx,
  })
  const role = useUnit({ value: $role, onChange: roleChanged })

  useEffect(() => {
    details.load({ roomName: id })
  }, [])

  const quitMeeting = useCallback(() => {
    if (role.value === "doctor") {
      // Stop entire session
    }
    router.push("/")
  }, [role.value, router])

  return (
    <IonPage>
      <IonContent>{details.value && <Conference connectionDetails={details.value} onExit={quitMeeting} />}</IonContent>
    </IonPage>
  )
}

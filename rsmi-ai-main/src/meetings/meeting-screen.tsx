import { useCallback, useRef } from "react"
import { IonPage, IonContent, IonHeader, IonToolbar, IonButtons, IonBackButton, IonModal } from "@ionic/react"
import { useParams } from "react-router-dom"
import { useUnit } from "effector-react"

import { Conference } from "./conference"
import { $connectionDetails, loadConnectionDetailsFx } from "./units"
import { PreJoin } from "./pre-join"
import { config } from "../config"

export function MeetingScreen() {
  const { id } = useParams<{ id: string }>()

  const details = useUnit({
    value: $connectionDetails,
    load: loadConnectionDetailsFx,
  })

  const onPreJoinSubmit = useCallback(async () => {
    await details.load({ roomName: id })
  }, [details, id])

  const onPreJoinError = useCallback((error: unknown) => console.error(error), [])

  const isConference = details.value !== null

  const modal = useRef<HTMLIonModalElement>(null)

  const showBackButton = !config.isWeb || !isConference

  return (
    <IonPage>
      {showBackButton && (
        <IonHeader>
          <IonToolbar>
            <IonButtons slot="start">
              <IonBackButton defaultHref="/" />
            </IonButtons>
          </IonToolbar>
        </IonHeader>
      )}

      <IonContent>
        {!isConference && <PreJoin roomId={id} onSubmit={onPreJoinSubmit} onError={onPreJoinError} />}

        {config.isWeb && details.value && <Conference connectionDetails={details.value} />}

        {!config.isWeb && (
          <IonModal ref={modal} isOpen={isConference}>
            {details.value && <Conference connectionDetails={details.value} onExit={() => modal.current?.dismiss()} />}
          </IonModal>
        )}
      </IonContent>
    </IonPage>
  )
}

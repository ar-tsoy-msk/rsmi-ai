import { useEffect, useState } from "react"
import {
  IonPage,
  IonContent,
  IonHeader,
  IonToolbar,
  IonTitle,
  IonBackButton,
  IonButtons,
  IonInputOtp,
  IonButton,
  IonIcon,
} from "@ionic/react"
import { defineMessages, useIntl } from "react-intl"
import { useHistory, useLocation } from "react-router-dom"
import { useUnit } from "effector-react"
import { scanOutline } from "ionicons/icons"
import { CapacitorBarcodeScanner, CapacitorBarcodeScannerTypeHint } from "@capacitor/barcode-scanner"

import { UserPreferences } from "./user-preferences"
import { loadConnectionDetailsFx } from "./units"

const messages = defineMessages({
  scanQrCode: {
    id: "join_meeting_screen.scan_qr_code",
    defaultMessage: "Scan QR Code to join meeting",
  },

  scanQrCodeInstructions: {
    id: "join_meeting_screen.scan_qr_code_instructions",
    defaultMessage: "Scan QR code to create interpreter session",
  },

  joinMeeting: {
    id: "join_meeting_screen.join_meeting",
    defaultMessage: "Join Meeting",
  },

  joinMeetingCaption: {
    id: "join_meeting_screen.join_meeting_caption",
    defaultMessage: "Enter the 6-character meeting ID shared by the host",
  },

  needHelp: {
    id: "join_meeting_screen.need_help",
    defaultMessage: "Need help?",
  },

  joinButton: {
    id: "join_meeting_screen.join_button",
    defaultMessage: "Join visit",
  },

  advice_1: {
    id: "join_meeting_screen.ask_host_for_id",
    defaultMessage: "Ask the meeting host for the 6-character ID",
  },

  advice_2: {
    id: "join_meeting_screen.advice_2",
    defaultMessage: "Make sure your microphone is enabled",
  },

  advice_3: {
    id: "join_meeting_screen.advice_3",
    defaultMessage: "Check your internet connection",
  },
})

export function JoinMeetingScreen() {
  const intl = useIntl()
  const history = useHistory()
  const location = useLocation()

  const [roomId, setRoomId] = useState("")

  useEffect(() => {
    const roomId = new URLSearchParams(location.search).get("room")

    if (roomId) {
      const cleanId = roomId.replace(/[^A-Z0-9]/g, "").slice(0, 6)
      setRoomId(cleanId)
      history.replace(`/join`)
    }
  }, [history, location.search])

  const details = useUnit({
    load: loadConnectionDetailsFx,
  })

  const onChange = (e: CustomEvent) => {
    const value = e.detail.value ?? ""
    setRoomId(value.toUpperCase())
  }

  const onSubmit = async () => {
    const id = `${roomId.slice(0, 3)}-${roomId.slice(3)}`.toUpperCase()
    await details.load({ roomName: id })
    history.replace(`/meetings/${id}`)
  }

  const onScan = async () => {
    const result = await CapacitorBarcodeScanner.scanBarcode({
      hint: CapacitorBarcodeScannerTypeHint.QR_CODE,
      scanInstructions: intl.formatMessage(messages.scanQrCodeInstructions),
    })

    const id = result.ScanResult.split("/")
      .pop()
      ?.replace(/[^A-Z0-9]/g, "")
      .slice(0, 6)

    if (id) {
      setRoomId(id)
    }
  }

  return (
    <IonPage>
      <IonHeader>
        <IonToolbar>
          <IonButtons slot="start">
            <IonBackButton defaultHref="/" />
          </IonButtons>

          <IonTitle>{intl.formatMessage(messages.joinMeeting)}</IonTitle>
        </IonToolbar>
      </IonHeader>

      <IonContent>
        <div className="p-4">
          <h2 className="text-center text-lg">{intl.formatMessage(messages.joinMeetingCaption)}</h2>

          <IonInputOtp value={roomId} length={6} onIonInput={onChange} type="text" shape="round" separators="3" />

          <IonButton onClick={onScan} type="button" color="primary" fill="outline" expand="block" className="mb-4">
            <IonIcon slot="start" icon={scanOutline} />
            <div className="pl-2">{intl.formatMessage(messages.scanQrCode)}</div>
          </IonButton>

          <div className="rounded-xl bg-blue-50 p-4">
            <h4 className="!mt-0 mb-2 font-medium text-blue-900">{intl.formatMessage(messages.needHelp)}</h4>
            <ul className="space-y-1 text-sm text-blue-800">
              <li>{intl.formatMessage(messages.advice_1)}</li>
              <li>{intl.formatMessage(messages.advice_2)}</li>
              <li>{intl.formatMessage(messages.advice_3)}</li>
            </ul>
          </div>

          <UserPreferences
            roomId={roomId}
            onSubmit={onSubmit}
            submitButtonLabel={intl.formatMessage(messages.joinButton)}
          />
        </div>
      </IonContent>
    </IonPage>
  )
}

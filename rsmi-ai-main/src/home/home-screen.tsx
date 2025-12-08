import { IonButton, IonContent, IonIcon, IonInputOtp, IonPage, useIonRouter } from "@ionic/react"
import { defineMessages, useIntl } from "react-intl"
import { Link, useHistory, useLocation } from "react-router-dom"

import Logo from "@mskcc/fundamentals/dist/logo/assets/logo-stacked-sans-large-navy.png"

import { randomString } from "../utils"
import { useUnit } from "effector-react/effector-react.umd"
import { $role, loadConnectionDetailsFx, roleChanged } from "../meetings/units.ts"
import { useEffect, useLayoutEffect, useMemo, useState } from "react"
import { MainHeader } from "../components/main-header.tsx"
import { qrCodeOutline } from "ionicons/icons"
import { CapacitorBarcodeScanner, CapacitorBarcodeScannerTypeHint } from "@capacitor/barcode-scanner"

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
  scanQrCode: {
    id: "join_meeting_screen.scan_qr_code",
    defaultMessage: "Scan QR Code to join meeting",
  },
  scanQrCodeInstructions: {
    id: "join_meeting_screen.scan_qr_code_instructions",
    defaultMessage: "Scan QR code to create interpreter session",
  },
  needHelp: {
    id: "join_meeting_screen.need_help",
    defaultMessage: "Need help?",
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

export function HomeScreen() {
  const intl = useIntl()
  const router = useIonRouter()
  const history = useHistory()
  const location = useLocation()

  const role = useUnit({ value: $role, onChange: roleChanged })
  const isSubmitting = useUnit(loadConnectionDetailsFx.pending)
  const details = useUnit({
    load: loadConnectionDetailsFx,
  })

  const [roomId, setRoomId] = useState("")

  useLayoutEffect(() => {
    if (!role?.value) {
      router.push("/select-language")
    }
  }, [])

  useEffect(() => {
    const roomId = new URLSearchParams(location.search).get("room")

    if (roomId) {
      const cleanId = roomId.replace(/[^A-Z0-9]/g, "").slice(0, 6)
      setRoomId(cleanId)
    }
  }, [history, location.search])

  const isRoomIdValid = useMemo(() => roomId.length === 6, [roomId])

  const onChange = (e: CustomEvent) => {
    const value = e.detail.value ?? ""
    setRoomId(value.toUpperCase())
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

  const joinMeeting = async () => {
    const id = `${roomId.slice(0, 3)}-${roomId.slice(3)}`.toUpperCase()
    await details.load({ roomName: id })
    history.replace(`/meetings/${id}`)
  }

  return (
    <IonPage>
      <IonContent>
        <MainHeader />

        <div className="relative pt-32 flex items-center justify-center">
          <div className="w-96">
            {role.value === "doctor" ? (
            <div className="opacity-40">
              <img src={Logo} alt="logo" className="mt-10 mb-auto max-h-40 w-auto place-self-center" />

              <div className="py-2 text-center font-serif text-5xl text-[#002569]">
                {intl.formatMessage(messages.app_name)}
              </div>
            </div>
          ) : (
            <>
              <div className="qr-input flex flex-col items-center">
                <IonButton fill="clear" className="flex flex-col" onClick={onScan}>
                  <div>
                    <IonIcon icon={qrCodeOutline} className="w-80 h-80" />
                    <div>{intl.formatMessage(messages.scanQrCode)}</div>
                  </div>
                </IonButton>
                <IonInputOtp value={roomId} length={6} onIonInput={onChange} type="text" shape="round" separators="3" />
              </div>

              <div className="rounded-xl bg-blue-50 p-4">
                <h4 className="!mt-0 mb-2 font-medium text-blue-900">{intl.formatMessage(messages.needHelp)}</h4>
                <ul className="space-y-1 text-sm text-blue-800">
                  <li>{intl.formatMessage(messages.advice_1)}</li>
                  <li>{intl.formatMessage(messages.advice_2)}</li>
                  <li>{intl.formatMessage(messages.advice_3)}</li>
                </ul>
              </div>
            </>
          )}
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
            <IonButton expand="block" fill="outline" onClick={joinMeeting} disabled={!isRoomIdValid || isSubmitting}>
              <div className="flex w-full flex-row items-center justify-center">
                <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.join_meeting_title)}</div>
              </div>
            </IonButton>
          )}
        </div>
      </IonContent>
    </IonPage>
  )
}

function createMeetingId() {
  return `${randomString(3).toUpperCase()}-${randomString(3).toUpperCase()}`
}

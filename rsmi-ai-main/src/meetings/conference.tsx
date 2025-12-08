import { useEffect, useMemo } from "react"
import { useHistory } from "react-router-dom"
import { RoomContext } from "@livekit/components-react"
import {
  type Participant,
  Room,
  type RoomConnectOptions,
  RoomEvent,
  type RoomOptions,
  type TrackPublishDefaults,
  type VideoCaptureOptions,
  VideoPresets,
} from "livekit-client"
import { useUnit } from "effector-react"

import { defineMessages, useIntl } from "react-intl"

import { type ConnectionDetails } from "../types"
import { config } from "../config"
import { $audioDeviceId, audioDeviceIdChanged, resetConnectionDetails } from "./units"
import { toast } from "../core/toast"
import { ConferenceContent } from "../components/conference-content.tsx"
import { tryParse } from "../lib/helpers.ts"

const messages = defineMessages({
  doctorLeft: {
    id: "conference.doctor_left",
    defaultMessage: "The doctor has left the meeting.",
  },
})

type Props = {
  connectionDetails: ConnectionDetails
  onExit?: () => void
}

export function Conference(props: Props) {
  const intl = useIntl()
  const history = useHistory()
  const showToast = useUnit(toast)

  const audioDeviceId = useUnit({ value: $audioDeviceId, onChange: audioDeviceIdChanged })
  const resetDetails = useUnit(resetConnectionDetails)

  const roomOptions = useMemo((): RoomOptions => {
    const videoCodec = config.videoOptions.codec

    const videoCaptureDefaults: VideoCaptureOptions = {
      deviceId: undefined,
      resolution: config.videoOptions.hq ? VideoPresets.h2160 : VideoPresets.h720,
    }
    const publishDefaults: TrackPublishDefaults = {
      dtx: false,
      videoSimulcastLayers: config.videoOptions.hq
        ? [VideoPresets.h1080, VideoPresets.h720]
        : [VideoPresets.h540, VideoPresets.h216],
      red: false,
      videoCodec,
    }

    return {
      videoCaptureDefaults: videoCaptureDefaults,
      publishDefaults: publishDefaults,
      audioCaptureDefaults: {
        deviceId: audioDeviceId.value ?? undefined,
      },
      adaptiveStream: { pixelDensity: "screen" },
      dynacast: true,
      e2ee: undefined,
    }
  }, [audioDeviceId.value])

  const room = useMemo(() => new Room(roomOptions), [roomOptions])

  const connectOptions = useMemo((): RoomConnectOptions => {
    return {
      autoSubscribe: true,
    }
  }, [])

  useEffect(() => {
    const onLeave = () => history.replace("/")
    const onError = (error: Error) => {
      console.error(error)
      alert(`Encountered an unexpected error, check the console logs for details: ${error.message}`)
    }

    room.on(RoomEvent.Disconnected, onLeave)
    room.on(RoomEvent.MediaDevicesError, onError)

    let isLocalDoctor = false

    const onParticipantDisconnected = async (participant: Participant) => {
      const meta = tryParse(participant?.metadata)
      if (!isLocalDoctor && meta?.role === "doctor") {
        // doctor left, end meeting for others
        try {
          await room.disconnect()
        } finally {
          resetDetails()
          onLeave()
          showToast(intl.formatMessage(messages.doctorLeft))
        }
      }
    }

    room.on(RoomEvent.ParticipantDisconnected, onParticipantDisconnected)

    room
      .connect(props.connectionDetails.serverUrl, props.connectionDetails.participantToken, connectOptions)
      .then(async () => {
        // set mic on after connect
        try {
          await room.localParticipant.setMicrophoneEnabled(true)
        } catch (error) {
          onError(error as Error)
        }
        // determine local role once connected
        const meta = tryParse(room.localParticipant.metadata)
        isLocalDoctor = meta?.role === "doctor"
      })
      .catch((error) => {
        onError(error)
      })

    return () => {
      room.off(RoomEvent.Disconnected, onLeave)
      room.off(RoomEvent.MediaDevicesError, onError)
      room.off(RoomEvent.ParticipantDisconnected, onParticipantDisconnected)
    }
  }, [
    room,
    connectOptions,
    props.connectionDetails.serverUrl,
    props.connectionDetails.participantToken,
    history,
    resetDetails,
    showToast,
    intl,
  ])

  const handleExit = async () => {
    await room.disconnect()
    resetDetails()
    props.onExit?.()
  }

  return (
    <RoomContext.Provider value={room}>
      <ConferenceContent onExit={handleExit} roomId={props.connectionDetails.roomName} />
    </RoomContext.Provider>
  )
}

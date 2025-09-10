import * as React from "react"
import type { LocalAudioTrack, LocalVideoTrack } from "livekit-client"
import { RoomEvent } from "livekit-client"
import { useMaybeRoomContext, useMediaDeviceSelect } from "@livekit/components-react"
import { IonSelect, IonSelectOption } from "@ionic/react"

export interface MediaDeviceSelectProps extends Omit<React.HTMLAttributes<HTMLUListElement>, "onError"> {
  kind: MediaDeviceKind
  onActiveDeviceChange?: (deviceId: string) => void
  onDeviceListChange?: (devices: MediaDeviceInfo[]) => void
  onDeviceSelectError?: (e: Error) => void
  initialSelection?: string
  /** will force the browser to only return the specified device
   * will call `onDeviceSelectError` with the error in case this fails
   */
  exactMatch?: boolean
  track?: LocalAudioTrack | LocalVideoTrack
  /**
   * this will call getUserMedia if the permissions are not yet given to enumerate the devices with device labels.
   * in some browsers multiple calls to getUserMedia result in multiple permission prompts.
   * It's generally advised only flip this to true, once a (preview) track has been acquired successfully with the
   * appropriate permissions.
   *
   * @see {@link MediaDeviceMenu}
   * @see {@link https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/enumerateDevices | MDN enumerateDevices}
   */
  requestPermissions?: boolean
  onError?: (e: Error) => void

  disabled?: boolean

  label?: string
}

export function MediaDeviceSelect({
  kind,
  initialSelection,
  onActiveDeviceChange,
  onDeviceListChange,
  onDeviceSelectError,
  exactMatch,
  track,
  requestPermissions,
  onError,
  disabled,
  label,
}: MediaDeviceSelectProps) {
  const room = useMaybeRoomContext()
  const previousActiveDeviceId = React.useRef<string>("default")
  const handleError = React.useCallback(
    (e: Error) => {
      if (room) {
        // awkwardly emit the event from outside of the room, as we don't have other means to raise a MediaDeviceError
        room.emit(RoomEvent.MediaDevicesError, e)
      }
      onError?.(e)
    },
    [room, onError],
  )
  const { devices, activeDeviceId, setActiveMediaDevice } = useMediaDeviceSelect({
    kind,
    room,
    track,
    requestPermissions,
    onError: handleError,
  })

  React.useEffect(() => {
    if (initialSelection !== undefined) {
      setActiveMediaDevice(initialSelection)
    }
  }, [setActiveMediaDevice])

  React.useEffect(() => {
    if (typeof onDeviceListChange === "function") {
      onDeviceListChange(devices)
    }
  }, [onDeviceListChange, devices])

  React.useEffect(() => {
    if (activeDeviceId !== previousActiveDeviceId.current) {
      onActiveDeviceChange?.(activeDeviceId)
    }
    previousActiveDeviceId.current = activeDeviceId
  }, [activeDeviceId])

  const handleActiveDeviceChange = async (deviceId: string) => {
    try {
      await setActiveMediaDevice(deviceId, { exact: exactMatch ?? true })
    } catch (e) {
      if (e instanceof Error) {
        onDeviceSelectError?.(e)
      } else {
        throw e
      }
    }
  }

  return (
    <IonSelect
      value={activeDeviceId}
      onIonChange={(e) => handleActiveDeviceChange(e.target.value)}
      disabled={disabled}
      labelPlacement="stacked"
      label={label}
      interface="action-sheet"
    >
      {devices.map((device) => (
        <IonSelectOption key={device.deviceId} value={device.deviceId}>
          {device.label}
        </IonSelectOption>
      ))}
    </IonSelect>
  )
}

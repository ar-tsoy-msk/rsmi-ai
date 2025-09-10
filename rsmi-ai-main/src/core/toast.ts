import { useIonToast, type UseIonToastResult } from "@ionic/react"
import { attach, createEvent, sample } from "effector"
import { createGate, useGate } from "effector-react"

import { config } from "../config"

export const ToastGate = createGate<UseIonToastResult[0]>()

export const ToastHolder = () => {
  const [present] = useIonToast()

  useGate(ToastGate, present)

  return null
}

type Message = string
export const toast = createEvent<Message>()
export const toastError = createEvent<Message>()

const toastFx = attach({
  source: ToastGate.state,
  effect: (present, message: Message) =>
    present({
      message,
      color: "primary",
      duration: config.toastDuration,
    }),
})

const toastErrorFx = attach({
  source: ToastGate.state,
  effect: (present, message: Message) =>
    present({
      message,
      color: "danger",
      duration: config.toastDuration,
    }),
})

sample({
  clock: toast,
  target: toastFx,
})

sample({
  clock: toastError,
  target: toastErrorFx,
})

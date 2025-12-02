import { useEffect } from "react"
import { useHistory } from "react-router-dom"
import { App } from "@capacitor/app"

type URLOpenListenerEvent = {
  url: string
}

const DeepLinking: React.FC = () => {
  const history = useHistory()

  useEffect(() => {
    App.addListener("appUrlOpen", (event: URLOpenListenerEvent) => {
      // Example url: https://rsmi.poc.azure.mskcc.org/#/join?room=WHT-CDH
      // slug = /meetings/123
      const roomId = event.url.split("room=").pop()

      if (roomId) {
        history.push(`/join?room=${roomId}`)
      }
    })
  }, [history])

  useEffect(() => {
    App.getLaunchUrl().then((url) => {
      console.log(`App opened with URL: ${url?.url}`)
    })
  }, [])

  return null
}

export default DeepLinking

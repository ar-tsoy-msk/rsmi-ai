import path from "node:path"
import { fileURLToPath } from "node:url"

import Fastify from "fastify"
import cookie from "@fastify/cookie"
import cors from "@fastify/cors"
import staticPlugin from "@fastify/static"
import { z } from "zod"
import { AccessToken, type AccessTokenOptions, type VideoGrant } from "livekit-server-sdk"
// import dotenv from "dotenv"
// dotenv.config({ path: "../.env" })

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

const EnvVarsSchema = z.object({
  LIVEKIT_API_KEY: z.string(),
  LIVEKIT_API_SECRET: z.string(),
  LIVEKIT_URL: z.string(),
  COOKIE_SECRET: z.string(),
})

const { LIVEKIT_URL, COOKIE_SECRET } = EnvVarsSchema.parse(
  process.env,
)

let BACKEND_URL = process.env.BACKEND_URL
if (process.env.DEBUG === "true") {
  BACKEND_URL = process.env.BACKEND_URL_LOCAL || '/'
}
process.env.NODE_TLS_REJECT_UNAUTHORIZED = 0

type ConnectionDetails = {
  serverUrl: string
  roomName: string
  participantName: string
  participantToken: string
}

const fastify = Fastify({
  logger: {
    transport: {
      target: "pino-pretty",
      options: {
        translateTime: "HH:MM:ss Z",
        ignore: "pid,hostname",
      },
    },
  },
})

fastify.register(cookie, {
  secret: COOKIE_SECRET,
  hook: "onRequest",
})

fastify.register(cors, {
  origin: "*",
  methods: ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
  allowedHeaders: ["Content-Type", "Authorization"],
})
fastify.register(staticPlugin, {
  prefix: "/",
  root: path.join(__dirname, "../dist"),
})

// Health check endpoint
fastify.get("/api/health", async function (_, reply) {
  reply.send({ status: "ok", timestamp: new Date().toISOString() })
})

const StartInterpretingRequestSchema = z.object({
  roomName: z.string(),
  voice: z.string(),
})

fastify.post("/api/start-interpreting", async function (request, reply) {
  const { roomName: room, voice: agent_voice } = StartInterpretingRequestSchema.parse(request.body)

  fastify.log.info({BACKEND_URL})
  try {
    await fetch(`${BACKEND_URL}/start-interpreting`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ room, agent_voice }),
    })
  } catch (error) {
    fastify.log.error(error)
    return reply.status(500).send({ error: "Request to backend failed" })
  }

  reply.status(202).send()
})

const SwapTracksRequestSchema = z.object({
  room: z.string(),
  language: z.string(),
})

fastify.post("/api/swap-tracks", async function (request, reply) {
  const { room, language } = SwapTracksRequestSchema.parse(request.body)

  try {
    await fetch(`${BACKEND_URL}/swap-tracks`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ room, language }),
    })
  } catch (error) {
    fastify.log.error(error)
    return reply.status(500).send({ error: "Request to backend failed" })
  }
})

const NewTokenRequestSchema = z.object({
  roomName: z.string(),
  participantName: z.string(),
  metadata: z.string().optional(),
})

fastify.post("/api/tokens", async function (request, reply) {
  const { roomName, participantName, metadata = "" } = NewTokenRequestSchema.parse(request.body)

  const COOKIE_KEY = "random-participant-postfix"

  const randomParticipantPostfix = request.cookies[COOKIE_KEY] ?? randomString(4)

  reply.cookie(COOKIE_KEY, randomParticipantPostfix, {
    path: "/",
    httpOnly: true,
    sameSite: "strict",
    secure: true,
    expires: getCookieExpirationTime(),
  })

  // assign role implicitly: if room has no participants yet -> doctor, else -> patient
  // const role = await computeImplicitRole(roomName)

  // merge provided metadata (language, voice) with assigned role
  // TODO: move to JWT when implemented
  fastify.log.info({ metadata })
  const mergedMetadata = metadata ? JSON.parse(metadata) : {}
  // try {
  //   const base = metadata ? JSON.parse(metadata) : {}
  //   mergedMetadata = JSON.stringify({ ...base, role })
  // } catch {
  //   mergedMetadata = JSON.stringify({ role })
  // }

  const participantToken = await createParticipantToken(
    {
      identity: `${participantName}__${randomParticipantPostfix}`,
      name: participantName,
      metadata: mergedMetadata,
    },
    roomName,
  )

  fastify.log.info({participantToken})

  const data: ConnectionDetails = {
    // serverUrl: 'ws://localhost:8080',
    serverUrl: LIVEKIT_URL,
    roomName: roomName,
    participantToken: participantToken,
    participantName: participantName,
  }

  reply.send(data)
})

const InterruptSessionRequestSchema = z.object({
  roomName: z.string(),
})

fastify.post("/api/interrupt-session", async function (request, reply) {
  const { roomName: room } = InterruptSessionRequestSchema.parse(request.body)

  try {
    await fetch(`${BACKEND_URL}/interrupt-session/`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ room }),
    })
  } catch (error) {
    fastify.log.error(error)
    return reply.status(500).send({ error: "Request to backend failed" })
  }
})

function createParticipantToken(userInfo: AccessTokenOptions, roomName: string) {
  fastify.log.info({ userInfo })
  const at = new AccessToken(null, null, userInfo)
  at.ttl = "5m"

  const grant: VideoGrant = {
    room: roomName,
    roomJoin: true,
    canPublish: true,
    canPublishData: true,
    canSubscribe: true,
  }
  at.addGrant(grant)

  fastify.log.info({ at })

  const token = at.toJwt()

  fastify.log.info({ token })
  return token
}

function getCookieExpirationTime(): Date {
  const d = new Date()
  const time = d.getTime()
  const expireTime = time + 60 * 120 * 1000
  d.setTime(expireTime)

  return d
}

// async function computeImplicitRole(roomName: string): Promise<"doctor" | "patient"> {
//   const serviceUrl = toServiceUrl(LIVEKIT_URL)
//   const client = new RoomServiceClient(serviceUrl, LIVEKIT_API_KEY, LIVEKIT_API_SECRET)
//   try {
//     const participants = await client.listParticipants(roomName)
//     return participants.length === 0 ? "doctor" : "patient"
//   } catch {
//     // If room doesn't exist yet or API errors, treat caller as first/doctor.
//     return "doctor"
//   }
// }

// function toServiceUrl(wsUrl: string): string {
//   // Convert ws(s)://... to http(s)://... for RoomService REST API
//   return wsUrl.replace(/^ws:\/\//, "http://").replace(/^wss:\/\//, "https://")
// }

const start = async () => {
  try {
    await fastify.listen({ port: 8080, host: "0.0.0.0" })
  } catch (err) {
    fastify.log.error(err)
    process.exit(1)
  }
}

function randomString(length: number): string {
  let result = ""
  const characters = "abcdefghijklmnopqrstuvwxyz0123456789"
  const charactersLength = characters.length
  for (let i = 0; i < length; i++) {
    result += characters.charAt(Math.floor(Math.random() * charactersLength))
  }

  return result
}

start()

import type {
  ChatMessageCommand,
  ConnectionStatus,
  EventOfType,
  ServerEvent,
  ServerEventType,
  WebSocketLike,
  WebSocketV2Client,
  WebSocketV2Config,
} from './types'

const OPEN = 1
const CONNECTING = 0
const serverEventTypes = new Set<ServerEventType>([
  'conversation.bound',
  'assistant.message',
  'chat.duplicate',
  'workflow.snapshot',
  'workflow.event',
  'task.snapshot',
  'task.event',
  'task.selection_required',
  'error',
])

export function defaultWebSocketUrl(location: Location = window.location) {
  const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${protocol}//${location.host}/ws`
}

function browserSocketFactory(url: string): WebSocketLike {
  return new WebSocket(url)
}

export function createWebSocketV2Client(config: WebSocketV2Config): WebSocketV2Client {
  const scheduler = config.scheduler ?? globalThis
  const socketFactory = config.socketFactory ?? browserSocketFactory
  const reconnectDelayMs = config.reconnectDelayMs ?? 3000
  const handlers = new Map<ServerEventType, Set<(event: never) => void>>()
  let socket: WebSocketLike | null = null
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null
  let reconnectAttempt = 0
  let manuallyClosed = false
  let status: ConnectionStatus = 'idle'
  let conversationId: string | null = null
  let boundConversationId: string | null = null

  const setStatus = (next: ConnectionStatus) => {
    status = next
    config.onStatusChange?.(next, reconnectAttempt)
  }

  const send = (payload: object) => {
    if (!socket || socket.readyState !== OPEN) throw new Error('websocket_not_connected')
    socket.send(JSON.stringify(payload))
  }

  const sendBinding = () => {
    if (config.bindingMode === 'required' && conversationId && socket?.readyState === OPEN) {
      boundConversationId = null
      send({ type: 'conversation.bind', protocol_version: 2, conversation_id: conversationId })
    }
  }

  const dispatch = (event: ServerEvent) => {
    if (event.type === 'conversation.bound') boundConversationId = event.conversation_id
    const eventHandlers = handlers.get(event.type)
    eventHandlers?.forEach((handler) => handler(event as never))
  }

  const parseEvent = (data: string): ServerEvent | null => {
    try {
      const value = JSON.parse(data) as Partial<ServerEvent>
      if (
        value &&
        value.protocol_version === 2 &&
        typeof value.type === 'string' &&
        serverEventTypes.has(value.type as ServerEventType)
      ) {
        return value as ServerEvent
      }
      return null
    } catch {
      return { type: 'assistant.message', protocol_version: 2, content: data, legacy: true }
    }
  }

  const scheduleReconnect = () => {
    if (manuallyClosed || reconnectTimer !== null) return
    reconnectAttempt += 1
    setStatus('reconnecting')
    reconnectTimer = scheduler.setTimeout(() => {
      reconnectTimer = null
      connect()
    }, reconnectDelayMs)
  }

  const connect = () => {
    if (socket && (socket.readyState === OPEN || socket.readyState === CONNECTING)) return
    if (manuallyClosed) reconnectAttempt = 0
    manuallyClosed = false
    boundConversationId = null
    setStatus(reconnectAttempt > 0 ? 'reconnecting' : 'connecting')
    const url = typeof config.url === 'function' ? config.url() : (config.url ?? defaultWebSocketUrl())
    const nextSocket = socketFactory(url)
    socket = nextSocket
    nextSocket.onopen = () => {
      if (socket !== nextSocket) return
      setStatus('online')
      sendBinding()
    }
    nextSocket.onmessage = (message) => {
      if (socket !== nextSocket || typeof message.data !== 'string') return
      const event = parseEvent(message.data)
      if (event) dispatch(event)
    }
    nextSocket.onerror = () => {
      if (socket === nextSocket) nextSocket.close()
    }
    nextSocket.onclose = () => {
      if (socket !== nextSocket) return
      socket = null
      boundConversationId = null
      if (manuallyClosed) setStatus('offline')
      else scheduleReconnect()
    }
  }

  return {
    bindConversation(nextConversationId: string) {
      conversationId = nextConversationId
      if (config.bindingMode === 'message-scoped') {
        boundConversationId = nextConversationId
        return
      }
      sendBinding()
    },
    connect,
    disconnect(code?: number, reason?: string) {
      manuallyClosed = true
      if (reconnectTimer !== null) {
        scheduler.clearTimeout(reconnectTimer)
        reconnectTimer = null
      }
      const current = socket
      socket = null
      boundConversationId = null
      current?.close(code, reason)
      setStatus('offline')
    },
    getBoundConversation: () => boundConversationId,
    getStatus: () => status,
    sendChatMessage(command: ChatMessageCommand) {
      if (!command.request_id || !command.content.trim() || !command.conversation_id) {
        throw new Error('invalid_message')
      }
      if (config.bindingMode === 'required' && boundConversationId !== command.conversation_id) {
        throw new Error('conversation_not_bound')
      }
      send({
        type: 'chat.message',
        protocol_version: 2,
        conversation_id: command.conversation_id,
        request_id: command.request_id,
        content: command.content,
        ...(command.task_id ? { task_id: command.task_id } : {}),
        ...(command.language ? { language: command.language } : {}),
      })
    },
    subscribe<T extends ServerEventType>(type: T, handler: (event: EventOfType<T>) => void) {
      const eventHandlers = handlers.get(type) ?? new Set()
      eventHandlers.add(handler as (event: never) => void)
      handlers.set(type, eventHandlers)
      return () => eventHandlers.delete(handler as (event: never) => void)
    },
  }
}

import type { SupportedLocale } from '../i18n'

export type ConnectionStatus = 'idle' | 'connecting' | 'online' | 'reconnecting' | 'offline'
export type WebSocketBindingMode = 'required' | 'message-scoped'

export interface ConversationBindCommand {
  conversation_id: string
  protocol_version: 2
  type: 'conversation.bind'
}

export interface ChatMessageCommand {
  content: string
  conversation_id: string
  language?: SupportedLocale
  protocol_version?: 2
  request_id: string
  task_id?: string
}

interface ServerEventBase {
  conversation_id?: string
  protocol_version: 2
  request_id?: string
}

export interface ConversationBoundEvent extends ServerEventBase {
  conversation_id: string
  type: 'conversation.bound'
}

export interface AssistantMessageEvent extends ServerEventBase {
  content: string
  legacy?: boolean
  type: 'assistant.message'
}

export interface ChatDuplicateEvent extends ServerEventBase {
  type: 'chat.duplicate'
}

export interface WorkflowSnapshotEvent extends ServerEventBase {
  type: 'workflow.snapshot'
  [key: string]: unknown
}

export interface WorkflowEvent extends ServerEventBase {
  event?: unknown
  type: 'workflow.event'
  [key: string]: unknown
}

export interface TaskSnapshotEvent extends ServerEventBase {
  type: 'task.snapshot'
  [key: string]: unknown
}

export interface TaskEvent extends ServerEventBase {
  event?: unknown
  type: 'task.event'
  [key: string]: unknown
}

export interface TaskSelectionRequiredEvent extends ServerEventBase {
  task_ids: string[]
  type: 'task.selection_required'
}

export interface ErrorEvent extends ServerEventBase {
  code: string
  type: 'error'
}

export type ServerEvent =
  | ConversationBoundEvent
  | AssistantMessageEvent
  | ChatDuplicateEvent
  | WorkflowSnapshotEvent
  | WorkflowEvent
  | TaskSnapshotEvent
  | TaskEvent
  | TaskSelectionRequiredEvent
  | ErrorEvent

export type ServerEventType = ServerEvent['type']
export type EventOfType<T extends ServerEventType> = Extract<ServerEvent, { type: T }>

export interface WebSocketLike {
  onclose: ((event: CloseEvent) => void) | null
  onerror: ((event: Event) => void) | null
  onmessage: ((event: MessageEvent<string>) => void) | null
  onopen: ((event: Event) => void) | null
  readonly readyState: number
  close(code?: number, reason?: string): void
  send(data: string): void
}

export interface WebSocketV2Config {
  bindingMode: WebSocketBindingMode
  reconnectDelayMs?: number
  scheduler?: Pick<typeof globalThis, 'clearTimeout' | 'setTimeout'>
  socketFactory?: (url: string) => WebSocketLike
  url?: string | (() => string)
  onStatusChange?: (status: ConnectionStatus, reconnectAttempt: number) => void
}

export interface WebSocketV2Client {
  bindConversation(conversationId: string): void
  connect(): void
  disconnect(code?: number, reason?: string): void
  getBoundConversation(): string | null
  getStatus(): ConnectionStatus
  sendChatMessage(command: ChatMessageCommand): void
  subscribe<T extends ServerEventType>(type: T, handler: (event: EventOfType<T>) => void): () => void
}

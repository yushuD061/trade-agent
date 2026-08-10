import { defineStore } from 'pinia'

import type { ConnectionStatus } from '../websocket'

export const useConnectionStore = defineStore('connection', {
  state: () => ({
    boundConversationId: null as string | null,
    connectedAt: null as number | null,
    conversationId: null as string | null,
    lastError: null as string | null,
    reconnectAttempt: 0,
    status: 'idle' as ConnectionStatus,
  }),
  actions: {
    setBoundConversation(conversationId: string | null) {
      this.boundConversationId = conversationId
    },
    setConversation(conversationId: string | null) {
      this.conversationId = conversationId
    },
    setError(code: string | null) {
      this.lastError = code
    },
    setStatus(status: ConnectionStatus, reconnectAttempt?: number) {
      this.status = status
      if (reconnectAttempt !== undefined) this.reconnectAttempt = reconnectAttempt
      if (status === 'online') this.connectedAt = Date.now()
    },
  },
})

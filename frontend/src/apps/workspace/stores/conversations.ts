import { defineStore } from 'pinia'

import type {
  ConversationFile,
  ConversationMessage,
  ConversationSummary,
  WorkflowRun,
} from '../types'

function messageId(role: string, index: number, timestamp?: string | null) {
  return `${role}-${timestamp || 'message'}-${index}`
}

export const useConversationStore = defineStore('workspace-conversations', {
  state: () => ({
    activeConversationId: null as string | null,
    conversations: [] as ConversationSummary[],
    error: null as string | null,
    filesByConversation: {} as Record<string, ConversationFile[]>,
    loadingConversations: false,
    loadingMessages: false,
    messagesByConversation: {} as Record<string, ConversationMessage[]>,
    pendingByConversation: {} as Record<string, string[]>,
    receivedRequestIds: {} as Record<string, string[]>,
    workflowRunsByConversation: {} as Record<string, WorkflowRun[]>,
  }),
  getters: {
    activeConversation(state) {
      return state.conversations.find((item) => item.conversation_id === state.activeConversationId) ?? null
    },
    activeFiles(state) {
      return state.activeConversationId ? (state.filesByConversation[state.activeConversationId] ?? []) : []
    },
    activeMessages(state) {
      return state.activeConversationId ? (state.messagesByConversation[state.activeConversationId] ?? []) : []
    },
    activeWorkflowRuns(state) {
      return state.activeConversationId ? (state.workflowRunsByConversation[state.activeConversationId] ?? []) : []
    },
  },
  actions: {
    addConversation(item: ConversationSummary) {
      this.conversations = [item, ...this.conversations.filter((row) => row.conversation_id !== item.conversation_id)]
      this.messagesByConversation[item.conversation_id] ??= []
      this.filesByConversation[item.conversation_id] ??= []
    },
    appendAssistant(conversationId: string, content: string, requestId?: string) {
      if (requestId && (this.receivedRequestIds[conversationId] ?? []).includes(requestId)) return
      if (requestId) {
        this.receivedRequestIds[conversationId] = [...(this.receivedRequestIds[conversationId] ?? []), requestId]
      }
      const messages = this.messagesByConversation[conversationId] ?? []
      messages.push({
        content,
        id: requestId ? `assistant-${requestId}` : `assistant-${crypto.randomUUID()}`,
        requestId,
        role: 'assistant',
        status: 'sent',
      })
      this.messagesByConversation[conversationId] = messages
      this.settleRequest(conversationId, requestId, false)
    },
    appendUser(conversationId: string, content: string, requestId: string) {
      const messages = this.messagesByConversation[conversationId] ?? []
      messages.push({ content, id: `user-${requestId}`, requestId, role: 'user', status: 'pending' })
      this.messagesByConversation[conversationId] = messages
      this.pendingByConversation[conversationId] = [...(this.pendingByConversation[conversationId] ?? []), requestId]
    },
    markAllFilesUnsent() {
      for (const files of Object.values(this.filesByConversation)) {
        files.forEach((file) => { file.sent = false })
      }
    },
    markFilesSent(conversationId: string) {
      ;(this.filesByConversation[conversationId] ?? []).forEach((file) => { file.sent = true })
    },
    removeConversation(conversationId: string) {
      this.conversations = this.conversations.filter((item) => item.conversation_id !== conversationId)
      delete this.messagesByConversation[conversationId]
      delete this.filesByConversation[conversationId]
      delete this.pendingByConversation[conversationId]
      delete this.receivedRequestIds[conversationId]
      delete this.workflowRunsByConversation[conversationId]
      if (this.activeConversationId === conversationId) this.activeConversationId = null
    },
    removeFile(conversationId: string, name: string) {
      this.filesByConversation[conversationId] = (this.filesByConversation[conversationId] ?? [])
        .filter((file) => file.name !== name)
    },
    replaceConversations(items: ConversationSummary[]) {
      this.conversations = items
      for (const item of items) {
        this.messagesByConversation[item.conversation_id] ??= []
        this.filesByConversation[item.conversation_id] ??= []
      }
    },
    setActiveConversation(conversationId: string) {
      this.activeConversationId = conversationId
      this.messagesByConversation[conversationId] ??= []
      this.filesByConversation[conversationId] ??= []
    },
    setError(error: string | null) {
      this.error = error
    },
    setFiles(conversationId: string, files: ConversationFile[]) {
      this.filesByConversation[conversationId] = files
    },
    setMessages(conversationId: string, items: Array<Pick<ConversationMessage, 'role' | 'content' | 'timestamp'>>) {
      this.messagesByConversation[conversationId] = items.map((item, index) => ({
        ...item,
        id: messageId(item.role, index, item.timestamp),
        status: 'sent',
      }))
      this.pendingByConversation[conversationId] = []
      this.receivedRequestIds[conversationId] = []
    },
    setWorkflowRuns(conversationId: string, runs: WorkflowRun[]) {
      this.workflowRunsByConversation[conversationId] = runs
    },
    settleRequest(conversationId: string, requestId?: string, failed = false) {
      const pending = this.pendingByConversation[conversationId] ?? []
      const settledId = requestId && pending.includes(requestId) ? requestId : pending[0]
      if (!settledId) return
      this.pendingByConversation[conversationId] = pending.filter((id) => id !== settledId)
      const user = (this.messagesByConversation[conversationId] ?? [])
        .find((message) => message.role === 'user' && message.requestId === settledId)
      if (user) user.status = failed ? 'failed' : 'sent'
    },
  },
})

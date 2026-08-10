import { ApiError, type ApiClient } from '@/shared/api'

import type {
  ConversationFile,
  ConversationMessage,
  ConversationSummary,
  PageResponse,
  WorkflowRunsResponse,
} from './types'

export interface WorkspaceApi {
  archiveConversation(item: ConversationSummary, idempotencyKey: string): Promise<void>
  createConversation(title: string): Promise<ConversationSummary>
  listConversations(): Promise<PageResponse<ConversationSummary>>
  listMessages(conversationId: string): Promise<PageResponse<ConversationMessage>>
  listWorkflowRuns(conversationId: string): Promise<WorkflowRunsResponse>
  readConversationFile(file: File): Promise<Omit<ConversationFile, 'sent'>>
}

export function createWorkspaceApi(client: ApiClient): WorkspaceApi {
  return {
    async archiveConversation(item, idempotencyKey) {
      await client.json(`/api/conversations/${encodeURIComponent(item.conversation_id)}/archive`, {
        headers: { 'Idempotency-Key': idempotencyKey, 'If-Match': item.etag },
        json: {},
        method: 'POST',
      })
    },
    async createConversation(title) {
      return (await client.json<ConversationSummary>('/api/conversations', {
        json: { title }, method: 'POST',
      })).data
    },
    async listConversations() {
      return (await client.json<PageResponse<ConversationSummary>>('/api/conversations', {
        query: { limit: 100 },
      })).data
    },
    async listMessages(conversationId) {
      return (await client.json<PageResponse<ConversationMessage>>(
        `/api/conversations/${encodeURIComponent(conversationId)}/messages`,
        { query: { limit: 500 } },
      )).data
    },
    async listWorkflowRuns(conversationId) {
      try {
        return (await client.json<WorkflowRunsResponse>(
          `/api/conversations/${encodeURIComponent(conversationId)}/workflow-runs`,
        )).data
      } catch (error) {
        if (error instanceof ApiError && error.code === 'workflow_events_disabled') return { items: [] }
        throw error
      }
    },
    async readConversationFile(file) {
      return (await client.upload<Omit<ConversationFile, 'sent'>>('/api/files/read', {
        body: file,
        contentType: 'application/octet-stream',
        fileName: encodeURIComponent(file.name),
        method: 'POST',
      })).data
    },
  }
}

export type WorkspaceView = 'chat' | 'rates' | 'knowledge' | 'email' | 'trade' | 'archive'

export interface ConversationSummary {
  channel: string
  conversation_id: string
  created_at: string
  deleted_at: string | null
  etag: string
  owner_id: string
  title: string
  updated_at: string
  version: number
}

export interface ConversationMessage {
  content: string
  id: string
  requestId?: string
  role: 'user' | 'assistant'
  status: 'pending' | 'sent' | 'failed'
  timestamp?: string | null
}

export interface ConversationFile {
  content: string
  content_type: string
  name: string
  sent: boolean
  size: number
}

export interface WorkflowRun {
  completed_nodes: string[]
  conversation_id: string
  created_at: string
  current_node: string
  last_error_code: string | null
  last_sequence: number
  owner_id: string
  run_id: string
  status: string
  updated_at: string
  version: number
  waiting_reason: string | null
  workflow_type: string
}

export interface PageResponse<T> {
  items: T[]
  limit: number
  offset: number
  total: number
}

export interface WorkflowRunsResponse {
  items: WorkflowRun[]
}

import type { ApiClient } from '@/shared/api'
import type { TaskCreatePayload, TaskEvent, TaskMode, TaskPreflight, TaskSource, WorkspaceTask } from './types'

export interface TaskApi {
  command(task: WorkspaceTask, command: 'pause' | 'resume' | 'retry', idempotencyKey: string): Promise<WorkspaceTask>
  create(payload: TaskCreatePayload, idempotencyKey: string): Promise<WorkspaceTask>
  decide(taskId: string, actionId: string, payload: { decision: string; comment: string; data: Record<string, unknown> }, idempotencyKey: string): Promise<WorkspaceTask>
  detail(taskId: string): Promise<WorkspaceTask>
  events(taskId: string, afterSequence?: number): Promise<TaskEvent[]>
  list(conversationId?: string | null): Promise<WorkspaceTask[]>
  preflight(payload: { mode: TaskMode; conversation_id: string | null; sources: TaskSource[]; monitor_targets: TaskSource[] }): Promise<TaskPreflight>
  templates(): Promise<Record<string, unknown>>
}
export function createTaskApi(client: ApiClient): TaskApi {
  const base = (id: string) => `/api/tasks/${encodeURIComponent(id)}`
  return {
    async command(task, command, key) { return (await client.json<WorkspaceTask>(`${base(task.task_id)}/commands/${command}`, { method: 'POST', json: {}, headers: { 'If-Match': task.etag, 'Idempotency-Key': key } })).data },
    async create(payload, key) { return (await client.json<WorkspaceTask>('/api/tasks', { method: 'POST', json: payload, headers: { 'Idempotency-Key': key } })).data },
    async decide(taskId, actionId, payload, key) { return (await client.json<WorkspaceTask>(`${base(taskId)}/actions/${encodeURIComponent(actionId)}/decision`, { method: 'POST', json: payload, headers: { 'Idempotency-Key': key } })).data },
    async detail(id) { const response = await client.json<WorkspaceTask>(base(id)); return { ...response.data, etag: response.headers.get('etag') || response.data.etag } },
    async events(id, after = 0) { return (await client.json<{ items: TaskEvent[] }>(`${base(id)}/events`, { query: { after_sequence: after } })).data.items },
    async list(conversationId) { return (await client.json<{ items: WorkspaceTask[] }>('/api/tasks', { query: { conversation_id: conversationId || undefined, limit: 100 } })).data.items },
    async preflight(payload) { return (await client.json<TaskPreflight>('/api/tasks/preflight', { method: 'POST', json: payload })).data },
    async templates() { return (await client.json<Record<string, unknown>>('/api/tasks/templates')).data },
  }
}

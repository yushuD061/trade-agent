import { defineStore } from 'pinia'
import { ApiError } from '@/shared/api'
import { createMutationAttempt } from '../../mutation'
import type { TaskApi } from './api'
import type { TaskCreatePayload, TaskEvent, TaskHumanAction, TaskPreflight, WorkspaceTask } from './types'

export const useTaskStore = defineStore('workspace-tasks', {
  state: () => ({ activeTaskId: localStorage.getItem('nanoclaw-active-task') as string | null, error: null as string | null, events: [] as TaskEvent[], loading: false, preflight: null as TaskPreflight | null, selection: null as { conversation_id?: string; request_id?: string; task_ids: string[] } | null, tasks: [] as WorkspaceTask[] }),
  getters: {
    activeTask(state) { return state.tasks.find((item) => item.task_id === state.activeTaskId) ?? null },
    activeTaskForConversation(state) { return (conversationId: string | null) => state.tasks.find((item) => item.task_id === state.activeTaskId && item.conversation_id === conversationId) ?? null },
  },
  actions: {
    select(id: string | null) { this.activeTaskId = id; if (id) localStorage.setItem('nanoclaw-active-task', id); else localStorage.removeItem('nanoclaw-active-task') },
    async load(api: TaskApi) { this.loading = true; try { this.tasks = await api.list(); if (!this.tasks.some((t) => t.task_id === this.activeTaskId)) this.select(this.tasks[0]?.task_id ?? null); if (this.activeTaskId) await this.open(api, this.activeTaskId) } finally { this.loading = false } },
    async open(api: TaskApi, id: string) { const task = await api.detail(id); const index = this.tasks.findIndex((item) => item.task_id === id); if (index >= 0) this.tasks[index] = task; else this.tasks.unshift(task); this.select(id); this.events = await api.events(id, 0) },
    async runPreflight(api: TaskApi, payload: Omit<TaskCreatePayload, 'content' | 'title' | 'changes'>) { this.preflight = await api.preflight(payload); return this.preflight },
    async create(api: TaskApi, payload: TaskCreatePayload) { const attempt = createMutationAttempt(payload); const task = await api.create(attempt.payload, attempt.idempotencyKey); this.tasks.unshift(task); await this.open(api, task.task_id); return task },
    async command(api: TaskApi, command: 'pause' | 'resume' | 'retry') { const task = this.activeTask; if (!task) return; const attempt = createMutationAttempt({ command, etag: task.etag }); try { const updated = await api.command(task, command, attempt.idempotencyKey); await this.open(api, updated.task_id) } catch (error) { if (error instanceof ApiError && [409, 412, 428].includes(error.status)) await this.open(api, task.task_id); throw error } },
    async decide(api: TaskApi, action: TaskHumanAction, decision: string, comment: string, data: Record<string, unknown>) { const task = this.activeTask; if (!task) return; const payload = { decision, comment, data }; const attempt = createMutationAttempt(payload); await api.decide(task.task_id, action.action_id, attempt.payload, attempt.idempotencyKey); await this.open(api, task.task_id) },
    applySnapshot(conversationId: string | undefined, tasks: unknown[]) { if (!conversationId) return; this.tasks = [...tasks as WorkspaceTask[], ...this.tasks.filter((item) => item.conversation_id !== conversationId)] },
  },
})

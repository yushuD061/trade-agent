import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMutationAttempt } from '@/apps/workspace/mutation'
import { createTaskApi, type TaskApi } from '@/apps/workspace/modules/tasks/api'
import { useTaskStore } from '@/apps/workspace/modules/tasks/store'
import type { WorkspaceTask } from '@/apps/workspace/modules/tasks/types'
import type { ApiClient } from '@/shared/api'

const task = (status = 'running'): WorkspaceTask => ({ task_id: 'task-1', conversation_id: 'first', title: 'Trade task', status, current_step_key: 'extract', active_plan_version: 1, last_sequence: 2, version: 1, etag: '"task-task-1-1"', updated_at: '', steps: [], human_actions: [] })
beforeEach(() => { localStorage.clear(); setActivePinia(createPinia()) })

describe('task API and store', () => {
  it('preserves ETag and mutation headers', async () => {
    const json = vi.fn(async () => ({ data: task('paused'), headers: new Headers(), status: 200, response: new Response() }))
    const api = createTaskApi({ json } as unknown as ApiClient)
    await api.command(task(), 'pause', 'idem-1')
    const options = (json.mock.calls as unknown as Array<[string, { headers: Record<string, string> }]>)[0][1]
    expect(options).toMatchObject({ headers: { 'If-Match': '"task-task-1-1"', 'Idempotency-Key': 'idem-1' } })
  })
  it('creates a stable idempotency attempt', () => {
    const attempt = createMutationAttempt({ command: 'pause' }, () => 'same-key')
    expect(attempt.idempotencyKey).toBe('same-key'); expect(attempt.payload).toEqual({ command: 'pause' })
  })
  it('requires successful preflight before callers create and persists active task', async () => {
    const api = { preflight: vi.fn(async () => ({ start_allowed: false, blockers: [{ code: 'task_sources_required', fix_action: 'select_sources' }], warnings: [] })) } as unknown as TaskApi
    const store = useTaskStore(); const result = await store.runPreflight(api, { mode: 'full', conversation_id: 'first', sources: [], monitor_targets: [] })
    expect(result.start_allowed).toBe(false); expect(localStorage.getItem('nanoclaw-active-task')).toBeNull()
    store.tasks = [task()]; store.select('task-1'); expect(localStorage.getItem('nanoclaw-active-task')).toBe('task-1')
  })
})

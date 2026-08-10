export type TaskMode = 'full' | 'organize' | 'monitor'
export interface TaskSource { type: string; id: string; content?: string }
export interface TaskHumanAction { action_id: string; step_key: string; status: string; prompt_key: string; audience?: string; payload?: Record<string, unknown> }
export interface TaskStep { step_key: string; ordinal: number; status: string; label_key?: string; checkpoint_id?: string | null }
export interface WorkspaceTask {
  task_id: string; conversation_id: string | null; title: string; status: string; current_step_key?: string | null
  active_plan_version: number; last_sequence: number; version: number; etag: string; updated_at: string
  steps?: TaskStep[]; human_actions?: TaskHumanAction[]; checkpoints?: Array<Record<string, unknown>>
  artifacts?: Array<Record<string, unknown>>; [key: string]: unknown
}
export interface TaskEvent { event_id: string; task_id: string; sequence: number; type: string; status?: string; step_key?: string | null; safe_data?: Record<string, unknown>; occurred_at?: string }
export interface TaskPreflight { start_allowed: boolean; blockers: Array<{ code: string; fix_action: string }>; warnings: Array<{ code: string; fix_action: string }>; [key: string]: unknown }
export interface TaskCreatePayload { conversation_id: string | null; content: string; title?: string; changes: Record<string, unknown>; mode: TaskMode; sources: TaskSource[]; monitor_targets: TaskSource[] }

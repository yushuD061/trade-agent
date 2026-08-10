export type CustomerView = 'conversations' | 'rates' | 'contact'
export interface CustomerSession { authenticated: boolean; account_id?: string; preferred_locale?: 'zh'|'en'|'de' }
export interface CustomerConversation { conversation_id: string; title: string; status?: string; version: number; updated_at?: string; created_at?: string }
export interface CustomerMessage { message_id?: string; role: 'user'|'assistant'|'system'; content: string; created_at?: string; request_id?: string }
export interface CustomerTask { task_id: string; conversation_id: string; title?: string; status: string; current_step_key?: string; etag?: string; version?: number; active_plan_version?: number; steps?: Array<Record<string, unknown>>; human_actions?: Array<Record<string, unknown>>; artifacts?: Array<Record<string, unknown>>; summary?: Record<string, unknown> }
export interface CustomerEvent { type: string; protocol_version: 2; conversation_id?: string; request_id?: string; content?: string; code?: string; task_id?: string; event?: Record<string, unknown>; task_ids?: string[]; tasks?: CustomerTask[] }

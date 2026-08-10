export type ArchiveKind = 'conversation' | 'task'
export interface ArchiveItem { kind: ArchiveKind; id: string; title: string; status: string; archived_at: string; related_task_count: number; can_purge: boolean; etag: string }
export interface ArchivePage { items: ArchiveItem[]; total: number }
export interface ArchiveResponse { conversations?: ArchivePage; tasks?: ArchivePage; offset: number; limit: number }
export interface ArchiveImpact { kind: ArchiveKind; id: string; title?: string; message_count?: number; subrecord_count?: number; file_count?: number; related_task_count?: number; monitor_references?: unknown[]; can_purge: boolean; etag: string }

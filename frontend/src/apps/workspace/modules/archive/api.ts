import type { ApiClient } from '@/shared/api'
import type { ArchiveImpact, ArchiveItem, ArchiveKind, ArchiveResponse } from './types'
export interface ArchiveApi { list(kind: ArchiveKind, search: string, offset: number, limit: number): Promise<ArchiveResponse>; impact(item: ArchiveItem): Promise<ArchiveImpact>; restore(item: ArchiveItem, key: string): Promise<unknown>; purge(item: ArchiveItem, key: string): Promise<unknown> }
export function createArchiveApi(client: ApiClient): ArchiveApi {
  const plural = (kind: ArchiveKind) => kind === 'conversation' ? 'conversations' : 'tasks'
  return {
    async list(kind, search, offset, limit) { return (await client.json<ArchiveResponse>('/api/archive', { query: { kind, search, offset, limit } })).data },
    async impact(item) { return (await client.json<ArchiveImpact>(`/api/archive/${plural(item.kind)}/${encodeURIComponent(item.id)}/impact`)).data },
    async restore(item, key) { return (await client.json(`/api/${plural(item.kind)}/${encodeURIComponent(item.id)}/restore`, { method: 'POST', json: {}, headers: { 'If-Match': item.etag, 'Idempotency-Key': key } })).data },
    async purge(item, key) { return (await client.json(`/api/archive/${plural(item.kind)}/${encodeURIComponent(item.id)}/purge`, { method: 'POST', json: { confirmed: true }, headers: { 'If-Match': item.etag, 'Idempotency-Key': key } })).data },
  }
}

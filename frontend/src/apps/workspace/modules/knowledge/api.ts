import type { ApiClient } from '@/shared/api'

import type { KnowledgeChunksPreview, KnowledgeClassification, KnowledgeDocument, KnowledgeImagesPreview, KnowledgeListResponse } from './types'

export interface KnowledgeApi {
  approve(documentId: string): Promise<KnowledgeDocument>
  classify(documentId: string, classification: KnowledgeClassification): Promise<KnowledgeDocument>
  detail(documentId: string): Promise<KnowledgeDocument>
  images(documentId: string): Promise<KnowledgeImagesPreview>
  importFile(file: File, classification?: KnowledgeClassification): Promise<{ data: KnowledgeDocument; status: number }>
  list(options?: { search?: string; status?: string; offset?: number; limit?: number; includeDeleted?: boolean }): Promise<KnowledgeListResponse>
  preview(documentId: string): Promise<KnowledgeChunksPreview>
  remove(documentId: string): Promise<KnowledgeDocument>
  retry(documentId: string): Promise<KnowledgeDocument>
}

export function createKnowledgeApi(client: ApiClient): KnowledgeApi {
  const path = (id: string) => `/api/knowledge/documents/${encodeURIComponent(id)}`
  return {
    async approve(id) { return (await client.json<KnowledgeDocument>(`${path(id)}/approve-review`, { method: 'POST' })).data },
    async classify(id, classification) { return (await client.json<KnowledgeDocument>(`${path(id)}/classification`, { method: 'PATCH', json: { classification } })).data },
    async detail(id) { return (await client.json<KnowledgeDocument>(path(id))).data },
    async images(id) { return (await client.json<KnowledgeImagesPreview>(`${path(id)}/images`, { query: { limit: 100 } })).data },
    async importFile(file, classification) {
      const headers = classification ? { 'X-Knowledge-Classification': classification } : undefined
      const response = await client.upload<KnowledgeDocument>('/api/knowledge/import', {
        body: file, contentType: file.type || 'application/octet-stream', fileName: encodeURIComponent(file.name), headers, method: 'POST',
      })
      return { data: response.data, status: response.status }
    },
    async list(options = {}) {
      return (await client.json<KnowledgeListResponse>('/api/knowledge/documents', { query: {
        search: options.search ?? '', status: options.status ?? '', offset: options.offset ?? 0,
        limit: options.limit ?? 100, include_deleted: options.includeDeleted ?? false,
      } })).data
    },
    async preview(id) { return (await client.json<KnowledgeChunksPreview>(`${path(id)}/chunks-preview`, { query: { limit: 12 } })).data },
    async remove(id) { return (await client.request<KnowledgeDocument>(path(id), { method: 'DELETE' })).data },
    async retry(id) { return (await client.json<KnowledgeDocument>(`${path(id)}/retry-index`, { method: 'POST' })).data },
  }
}

import { defineStore } from 'pinia'

import type { KnowledgeApi } from './api'
import type { KnowledgeChunksPreview, KnowledgeClassification, KnowledgeDocument, KnowledgeImagesPreview } from './types'

const working = (item: KnowledgeDocument) => item.status !== 'review_required' &&
  [item.parse_status, item.chunk_status, item.index_status].some((value) => value === 'pending' || value === 'running')

export const useKnowledgeStore = defineStore('workspace-knowledge', {
  state: () => ({
    detail: null as KnowledgeDocument | null,
    detailEpoch: 0,
    error: null as string | null,
    images: null as KnowledgeImagesPreview | null,
    items: [] as KnowledgeDocument[],
    loading: false,
    mutating: false,
    preview: null as KnowledgeChunksPreview | null,
    search: '',
    summary: {} as Record<string, number>,
    total: 0,
  }),
  getters: { hasWorking: (state) => state.items.some(working) },
  actions: {
    async load(api: KnowledgeApi) {
      this.loading = true; this.error = null
      try {
        const response = await api.list({ search: this.search, limit: 100 })
        this.items = response.items; this.total = response.total; this.summary = response.summary
      } catch (error) { this.error = error instanceof Error ? error.message : 'knowledge_load_failed' }
      finally { this.loading = false }
    },
    async open(api: KnowledgeApi, id: string) {
      const epoch = ++this.detailEpoch
      this.detail = null; this.preview = null; this.images = null
      const detail = await api.detail(id)
      if (epoch !== this.detailEpoch) return
      this.detail = detail
      const [preview, images] = await Promise.all([
        detail.content_type === 'application/pdf' && detail.chunk_status === 'ready' ? api.preview(id).catch(() => null) : null,
        Number(detail.image_count || 0) > 0 ? api.images(id).catch(() => null) : null,
      ])
      if (epoch === this.detailEpoch) { this.preview = preview; this.images = images }
    },
    close() { this.detailEpoch += 1; this.detail = null; this.preview = null; this.images = null },
    async importFile(api: KnowledgeApi, file: File, classification: KnowledgeClassification) {
      this.mutating = true
      try { const result = await api.importFile(file, classification); await this.load(api); return result }
      finally { this.mutating = false }
    },
    async mutate(api: KnowledgeApi, action: () => Promise<unknown>, reopen = true) {
      const id = this.detail?.document_id
      this.mutating = true
      try { await action(); await this.load(api); if (id && reopen) await this.open(api, id) }
      finally { this.mutating = false }
    },
  },
})

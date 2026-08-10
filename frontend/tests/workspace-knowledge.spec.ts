import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { createKnowledgeApi, type KnowledgeApi } from '@/apps/workspace/modules/knowledge/api'
import { useKnowledgeStore } from '@/apps/workspace/modules/knowledge/store'
import type { ApiClient } from '@/shared/api'

const document = (id = 'doc-1') => ({
  document_id: id, original_name: `${id}.pdf`, content_type: 'application/pdf', classification: 'internal' as const,
  status: 'published', parse_status: 'ready', chunk_status: 'ready', index_status: 'indexed', image_count: 0,
})

function mockApi(overrides: Partial<KnowledgeApi> = {}): KnowledgeApi {
  return {
    approve: vi.fn(async () => document()), classify: vi.fn(async () => document()), detail: vi.fn(async (id) => document(id)),
    images: vi.fn(async () => ({ items: [], image_count: 0, ocr_image_count: 0 })),
    importFile: vi.fn(async () => ({ data: document(), status: 202 })),
    list: vi.fn(async () => ({ items: [document()], total: 1, offset: 0, limit: 100, summary: { total_documents: 1 } })),
    preview: vi.fn(async () => ({ parents: [], children: [], parent_count: 0, child_count: 0 })),
    remove: vi.fn(async () => document()), retry: vi.fn(async () => document()), ...overrides,
  }
}

beforeEach(() => setActivePinia(createPinia()))

describe('knowledge API and store', () => {
  it('uploads raw bytes with classification and no concurrency headers', async () => {
    const upload = vi.fn(async () => ({ data: document(), status: 202, headers: new Headers(), response: new Response() }))
    const api = createKnowledgeApi({ upload } as unknown as ApiClient)
    await api.importFile(new File(['pdf'], 'quote.pdf', { type: 'application/pdf' }), 'public')
    const options = (upload.mock.calls as unknown as Array<[string, { contentType: string; fileName: string; method: string; headers?: HeadersInit }]>)[0][1]
    expect(options).toMatchObject({ contentType: 'application/pdf', fileName: 'quote.pdf', method: 'POST' })
    expect(new Headers(options.headers)).toEqual(new Headers({ 'X-Knowledge-Classification': 'public' }))
    expect(new Headers(options.headers).has('If-Match')).toBe(false)
    expect(new Headers(options.headers).has('Idempotency-Key')).toBe(false)
  })

  it('ignores a late detail response', async () => {
    let firstResolve!: (value: ReturnType<typeof document>) => void
    const api = mockApi({ detail: vi.fn((id: string) => id === 'first' ? new Promise<ReturnType<typeof document>>((resolve) => { firstResolve = resolve }) : Promise.resolve(document(id))) })
    const store = useKnowledgeStore()
    const first = store.open(api, 'first')
    await store.open(api, 'second')
    firstResolve(document('first'))
    await first
    expect(store.detail?.document_id).toBe('second')
  })

  it('reports working records for visibility-scoped polling', async () => {
    const store = useKnowledgeStore()
    await store.load(mockApi({ list: vi.fn(async () => ({ items: [{ ...document(), index_status: 'running' }], total: 1, offset: 0, limit: 100, summary: {} })) }))
    expect(store.hasWorking).toBe(true)
  })
})

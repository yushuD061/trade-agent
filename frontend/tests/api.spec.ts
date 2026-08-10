import { describe, expect, it, vi } from 'vitest'

import { ApiError, createApiClient } from '@/shared/api'

describe('typed API client', () => {
  it('returns parsed JSON with status and original response headers', async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ id: 'item-1' }), {
      headers: { 'Content-Type': 'application/json', ETag: '"item-1-v3"' },
      status: 200,
    }))
    const client = createApiClient({ fetch: fetchMock as typeof fetch })

    const result = await client.json<{ id: string }>('/api/items', { query: { limit: 20, cursor: null } })

    expect(result.data).toEqual({ id: 'item-1' })
    expect(result.status).toBe(200)
    expect(result.headers.get('ETag')).toBe('"item-1-v3"')
    await expect(result.response.json()).resolves.toEqual({ id: 'item-1' })
    expect(fetchMock).toHaveBeenCalledWith('/api/items?limit=20', expect.objectContaining({ credentials: 'same-origin' }))
  })

  it.each([
    [{ detail: 'invalid_message' }, 'invalid_message'],
    [{ detail: { code: 'version_conflict', current: 4 } }, 'version_conflict'],
    ['gateway unavailable', 'gateway unavailable'],
  ])('preserves API error bodies and normalizes codes', async (body, code) => {
    const value = typeof body === 'string' ? body : JSON.stringify(body)
    const client = createApiClient({
      fetch: vi.fn(async () => new Response(value, { headers: { ETag: '"stale"' }, status: 409 })) as typeof fetch,
    })

    const error = await client.request('/api/failure').catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ code, status: 409 })
    expect((error as ApiError).body).toEqual(body)
    expect((error as ApiError).headers.get('ETag')).toBe('"stale"')
  })

  it('falls back to the HTTP status for empty failures', async () => {
    const client = createApiClient({
      fetch: vi.fn(async () => new Response(null, { status: 503 })) as typeof fetch,
    })
    await expect(client.request('/api/failure')).rejects.toMatchObject({ code: 'HTTP 503' })
  })

  it('supports uploads and keeps caller-provided security headers', async () => {
    const fetchMock = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) => (
      new Response(null, { status: 204 })
    ))
    const client = createApiClient({
      credentials: 'include',
      fetch: fetchMock as typeof fetch,
      headers: () => ({ Authorization: 'Bearer token' }),
    })

    await client.upload('/api/import', {
      body: new Blob(['content']),
      contentType: 'text/plain',
      credentials: 'same-origin',
      fileName: 'notes.txt',
      headers: {
        'Idempotency-Key': 'request-1',
        'If-Match': '"v2"',
        'X-CSRF-Token': 'csrf',
      },
    })

    const init = fetchMock.mock.calls[0][1] as RequestInit
    const headers = new Headers(init.headers)
    expect(init.credentials).toBe('same-origin')
    expect(headers.get('Authorization')).toBe('Bearer token')
    expect(headers.get('Idempotency-Key')).toBe('request-1')
    expect(headers.get('If-Match')).toBe('"v2"')
    expect(headers.get('X-CSRF-Token')).toBe('csrf')
    expect(headers.get('X-File-Name')).toBe('notes.txt')
    expect(headers.get('Content-Type')).toBe('text/plain')
  })
})

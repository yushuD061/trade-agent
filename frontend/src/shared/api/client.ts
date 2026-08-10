export type QueryValue = string | number | boolean | null | undefined

export type HeaderProvider = () => HeadersInit | Promise<HeadersInit>

export interface ApiClientConfig {
  baseUrl?: string
  credentials?: RequestCredentials
  fetch?: typeof fetch
  headers?: HeadersInit | HeaderProvider
}

export interface ApiRequestOptions extends Omit<RequestInit, 'body' | 'headers'> {
  body?: BodyInit | null
  headers?: HeadersInit
  json?: unknown
  query?: Record<string, QueryValue | QueryValue[]>
}

export interface UploadOptions extends Omit<ApiRequestOptions, 'body' | 'json'> {
  body: BodyInit
  contentType?: string
  fileName?: string
}

export interface ApiResponse<T> {
  data: T
  headers: Headers
  response: Response
  status: number
}

export class ApiError extends Error {
  readonly body: unknown
  readonly code: string
  readonly detail: unknown
  readonly headers: Headers
  readonly response: Response
  readonly status: number

  constructor(response: Response, body: unknown, detail: unknown, code: string) {
    super(code)
    this.name = 'ApiError'
    this.body = body
    this.code = code
    this.detail = detail
    this.headers = response.headers
    this.response = response
    this.status = response.status
  }
}

export interface ApiClient {
  json<T>(path: string, options?: ApiRequestOptions): Promise<ApiResponse<T>>
  request<T>(path: string, options?: ApiRequestOptions): Promise<ApiResponse<T>>
  upload<T>(path: string, options: UploadOptions): Promise<ApiResponse<T>>
}

function appendQuery(url: string, query?: ApiRequestOptions['query']) {
  if (!query) return url
  const base = new URL(url, 'http://nanoclaw.local')
  for (const [key, rawValue] of Object.entries(query)) {
    const values = Array.isArray(rawValue) ? rawValue : [rawValue]
    for (const value of values) {
      if (value !== null && value !== undefined) base.searchParams.append(key, String(value))
    }
  }
  return url.startsWith('http://') || url.startsWith('https://')
    ? base.toString()
    : `${base.pathname}${base.search}${base.hash}`
}

function joinUrl(baseUrl: string, path: string) {
  if (/^https?:\/\//i.test(path)) return path
  if (!baseUrl) return path
  return `${baseUrl.replace(/\/$/, '')}/${path.replace(/^\//, '')}`
}

async function parseResponse(response: Response): Promise<unknown> {
  if (response.status === 204) return undefined
  const text = await response.text()
  if (!text) return undefined
  try {
    return JSON.parse(text)
  } catch {
    return text
  }
}

function errorDetail(body: unknown) {
  if (body && typeof body === 'object' && 'detail' in body) {
    return (body as { detail: unknown }).detail
  }
  return body
}

function errorCode(detail: unknown, status: number) {
  if (typeof detail === 'string' && detail) return detail
  if (detail && typeof detail === 'object' && 'code' in detail) {
    const code = (detail as { code?: unknown }).code
    if (typeof code === 'string' && code) return code
  }
  return `HTTP ${status}`
}

async function resolveHeaders(source?: HeadersInit | HeaderProvider) {
  if (typeof source === 'function') return new Headers(await source())
  return new Headers(source)
}

export function createApiClient(config: ApiClientConfig = {}): ApiClient {
  const fetchImplementation = config.fetch ?? globalThis.fetch.bind(globalThis)

  async function request<T>(path: string, options: ApiRequestOptions = {}): Promise<ApiResponse<T>> {
    const hasJsonBody = Object.hasOwn(options, 'json')
    const {
      body: rawBody,
      headers: requestHeaders,
      json: jsonBody,
      query,
      ...requestInit
    } = options
    const commonHeaders = await resolveHeaders(config.headers)
    const headers = new Headers(commonHeaders)
    new Headers(requestHeaders).forEach((value, key) => headers.set(key, value))

    let body = rawBody
    if (hasJsonBody) {
      body = JSON.stringify(jsonBody)
      if (!headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
    }
    if (!headers.has('Accept')) headers.set('Accept', 'application/json')

    const response = await fetchImplementation(
      appendQuery(joinUrl(config.baseUrl ?? '', path), query),
      {
        ...requestInit,
        body,
        credentials: requestInit.credentials ?? config.credentials ?? 'same-origin',
        headers,
      },
    )
    const data = await parseResponse(response.clone())
    if (!response.ok) {
      const detail = errorDetail(data)
      throw new ApiError(response, data, detail, errorCode(detail, response.status))
    }
    return { data: data as T, headers: response.headers, response, status: response.status }
  }

  return {
    json: request,
    request,
    upload<T>(path: string, options: UploadOptions) {
      const { body, contentType, fileName, headers: uploadHeaders, ...requestOptions } = options
      const headers = new Headers(uploadHeaders)
      if (fileName) headers.set('X-File-Name', fileName)
      if (contentType) headers.set('Content-Type', contentType)
      return request<T>(path, { ...requestOptions, body, headers })
    },
  }
}

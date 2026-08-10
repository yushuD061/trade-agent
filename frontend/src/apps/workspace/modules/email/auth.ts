export interface EmailAdminAuth {
  get token(): string
  setToken(value: string): void
  clear(): void
  headers(): HeadersInit
  dispose(): void
}

export function createEmailAdminAuth(target: Window = window): EmailAdminAuth {
  let token = ''
  const clear = () => { token = '' }
  target.addEventListener('pagehide', clear)
  return {
    get token() { return token },
    setToken(value) { token = value.trim() },
    clear,
    headers() { const headers = new Headers(); if (token) headers.set('Authorization', `Bearer ${token}`); return headers },
    dispose() { clear(); target.removeEventListener('pagehide', clear) },
  }
}

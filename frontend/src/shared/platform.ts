import { createPinia } from 'pinia'

import { createApiClient, type ApiClientConfig } from './api'
import {
  browserLocale,
  createNanoClawI18n,
  documentLanguage,
  isSupportedLocale,
  type SupportedLocale,
} from './i18n'
import { useConnectionStore, useSessionStore, useUiStore } from './stores'
import type { ApplicationKind } from './stores/session'
import type { ThemeMode } from './stores/ui'
import {
  createWebSocketV2Client,
  type WebSocketV2Client,
  type WebSocketV2Config,
} from './websocket'

export interface SharedPlatformConfig {
  api?: ApiClientConfig
  application: ApplicationKind
  defaultLocale: SupportedLocale | 'browser'
  localeStorageKey: string
  conversationStorageKey?: string
  themeStorageKey?: string
  webSocket?: Omit<WebSocketV2Config, 'onStatusChange'>
}

function storedLocale(config: SharedPlatformConfig) {
  const stored = localStorage.getItem(config.localeStorageKey)
  if (isSupportedLocale(stored)) return stored
  return config.defaultLocale === 'browser' ? browserLocale() : config.defaultLocale
}

function storedTheme(key?: string): ThemeMode {
  if (!key) return 'system'
  const value = localStorage.getItem(key)
  return value === 'light' || value === 'dark' || value === 'system' ? value : 'system'
}

function applyTheme(theme: ThemeMode, media: MediaQueryList) {
  const resolved = theme === 'system' ? (media.matches ? 'dark' : 'light') : theme
  document.documentElement.dataset.theme = resolved
  document.documentElement.style.colorScheme = resolved
}

function themeMediaQuery(): MediaQueryList {
  if (typeof matchMedia === 'function') return matchMedia('(prefers-color-scheme: dark)')
  return {
    matches: false,
    media: '(prefers-color-scheme: dark)',
    onchange: null,
    addEventListener() {},
    removeEventListener() {},
    addListener() {},
    removeListener() {},
    dispatchEvent: () => false,
  }
}

export function createSharedPlatform(config: SharedPlatformConfig) {
  const pinia = createPinia()
  const locale = storedLocale(config)
  const i18n = createNanoClawI18n(locale)
  const apiClient = createApiClient(config.api)
  const ui = useUiStore(pinia)
  const session = useSessionStore(pinia)
  const connection = useConnectionStore(pinia)
  const media = themeMediaQuery()

  ui.initialize(locale, storedTheme(config.themeStorageKey))
  session.initialize(
    config.application,
    config.conversationStorageKey ? localStorage.getItem(config.conversationStorageKey) : null,
  )
  document.documentElement.lang = documentLanguage(locale)
  applyTheme(ui.theme, media)

  const unsubscribeUi = ui.$subscribe((_mutation, state) => {
    localStorage.setItem(config.localeStorageKey, state.locale)
    if (config.themeStorageKey) localStorage.setItem(config.themeStorageKey, state.theme)
    document.documentElement.lang = documentLanguage(state.locale)
    i18n.global.locale.value = state.locale
    applyTheme(state.theme, media)
  })
  const unsubscribeSession = session.$subscribe((_mutation, state) => {
    if (!config.conversationStorageKey) return
    if (state.activeConversationId) {
      localStorage.setItem(config.conversationStorageKey, state.activeConversationId)
    } else {
      localStorage.removeItem(config.conversationStorageKey)
    }
  })

  const onStorage = (event: StorageEvent) => {
    if (event.key === config.localeStorageKey && isSupportedLocale(event.newValue)) {
      ui.setLocale(event.newValue)
    }
    if (
      config.themeStorageKey &&
      event.key === config.themeStorageKey &&
      (event.newValue === 'light' || event.newValue === 'dark' || event.newValue === 'system')
    ) {
      ui.setTheme(event.newValue)
    }
    if (config.conversationStorageKey && event.key === config.conversationStorageKey) {
      session.setActiveConversation(event.newValue)
    }
  }
  const onSystemTheme = () => {
    if (ui.theme === 'system') applyTheme('system', media)
  }
  window.addEventListener('storage', onStorage)
  media.addEventListener('change', onSystemTheme)

  const createWebSocketClient = config.webSocket
    ? (overrides: Partial<WebSocketV2Config> = {}): WebSocketV2Client => {
        const externalStatus = overrides.onStatusChange
        const client = createWebSocketV2Client({
          ...config.webSocket!,
          ...overrides,
          onStatusChange(status, attempt) {
            connection.setStatus(status, attempt)
            externalStatus?.(status, attempt)
          },
        })
        client.subscribe('conversation.bound', (event) => connection.setBoundConversation(event.conversation_id))
        client.subscribe('error', (event) => connection.setError(event.code))
        return client
      }
    : undefined

  return {
    apiClient,
    createWebSocketClient,
    dispose() {
      unsubscribeUi()
      unsubscribeSession()
      window.removeEventListener('storage', onStorage)
      media.removeEventListener('change', onSystemTheme)
    },
    i18n,
    pinia,
    stores: { connection, session, ui },
  }
}

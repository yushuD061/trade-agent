import { nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'

import { createSharedPlatform } from '@/shared/platform'

beforeEach(() => localStorage.clear())
afterEach(() => localStorage.clear())

describe('shared platform persistence and i18n', () => {
  it('uses the established workspace keys and keeps secrets in memory', async () => {
    const platform = createSharedPlatform({
      application: 'workspace',
      conversationStorageKey: 'nanoclaw-active-conversation',
      defaultLocale: 'zh',
      localeStorageKey: 'nanoclaw-language',
      themeStorageKey: 'nanoclaw-theme',
      webSocket: { bindingMode: 'required' },
    })

    platform.stores.ui.setLocale('de')
    platform.stores.ui.setTheme('dark')
    platform.stores.session.setActiveConversation('conversation-3')
    platform.stores.session.setCsrfToken('do-not-persist')
    await nextTick()

    expect(localStorage.getItem('nanoclaw-language')).toBe('de')
    expect(localStorage.getItem('nanoclaw-theme')).toBe('dark')
    expect(localStorage.getItem('nanoclaw-active-conversation')).toBe('conversation-3')
    expect(Object.values(localStorage)).not.toContain('do-not-persist')
    expect(document.documentElement.lang).toBe('de')
    expect(document.documentElement.dataset.theme).toBe('dark')
    platform.dispose()
  })

  it('derives the customer default from the browser and isolates Pinia state', () => {
    const original = navigator.language
    Object.defineProperty(navigator, 'language', { configurable: true, value: 'de-DE' })
    const customer = createSharedPlatform({
      application: 'customer',
      defaultLocale: 'browser',
      localeStorageKey: 'nanoclaw-customer-language',
      themeStorageKey: 'nanoclaw-customer-theme',
    })
    const workspace = createSharedPlatform({
      application: 'workspace',
      defaultLocale: 'zh',
      localeStorageKey: 'nanoclaw-language',
    })

    expect(customer.stores.ui.locale).toBe('de')
    expect(workspace.stores.ui.locale).toBe('zh')
    customer.stores.ui.setLocale('en')
    expect(workspace.stores.ui.locale).toBe('zh')

    customer.dispose()
    workspace.dispose()
    Object.defineProperty(navigator, 'language', { configurable: true, value: original })
  })

  it('accepts supported locale changes from another tab and ignores invalid values', async () => {
    const platform = createSharedPlatform({
      application: 'marketing',
      defaultLocale: 'zh',
      localeStorageKey: 'nanoclaw-landing-language',
    })

    window.dispatchEvent(new StorageEvent('storage', {
      key: 'nanoclaw-landing-language', newValue: 'en', storageArea: localStorage,
    }))
    await nextTick()
    expect(platform.stores.ui.locale).toBe('en')
    expect(document.documentElement.lang).toBe('en')

    window.dispatchEvent(new StorageEvent('storage', {
      key: 'nanoclaw-landing-language', newValue: 'fr', storageArea: localStorage,
    }))
    expect(platform.stores.ui.locale).toBe('en')
    platform.dispose()
  })
})

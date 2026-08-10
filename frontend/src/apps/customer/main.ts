import { createApp } from 'vue'
import type { Router } from 'vue-router'

import '../../shared/base.css'
import './customer.css'
import './customer-mobile.css'
import { createSharedPlatform } from '../../shared/platform'
import App from './App.vue'
import { createCustomerRouter } from './router'
import { createCustomerApi } from './api'
import { customerApiKey, customerRuntimeKey } from './context'
import { customerMessages } from './i18n'
import { createCustomerRuntime, type CustomerRuntime } from './runtime'
import { useCustomerStore } from './store'

export interface CustomerApplicationOptions { runtime?: CustomerRuntime }
export function createCustomerApplication(router: Router = createCustomerRouter(), options: CustomerApplicationOptions = {}) {
  const app = createApp(App)
  const platform = createSharedPlatform({
    application: 'customer',
    api: { credentials: 'include' },
    defaultLocale: 'browser',
    localeStorageKey: 'nanoclaw-customer-language',
    themeStorageKey: 'nanoclaw-customer-theme',
    webSocket: { bindingMode: 'message-scoped' },
  })
  for (const locale of ['zh','en','de'] as const) platform.i18n.global.mergeLocaleMessage(locale, customerMessages[locale])
  const api = createCustomerApi(platform.apiClient)
  const runtime = options.runtime ?? createCustomerRuntime({
    api, pinia: platform.pinia, translate: key => platform.i18n.global.t(key),
    createSocket: () => platform.createWebSocketClient!({ onStatusChange: status => useCustomerStore(platform.pinia).setConnection(status === 'online') }),
  })
  app.use(platform.pinia)
  app.use(platform.i18n)
  app.use(router)
  app.provide(customerApiKey, api)
  app.provide(customerRuntimeKey, runtime)
  app.onUnmount(() => { runtime.stop(); platform.dispose() })
  return { app, platform, router, runtime }
}

const root = document.querySelector('#app')
if (root) {
  createCustomerApplication().app.mount(root)
}

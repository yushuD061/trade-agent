import { createApp } from 'vue'
import type { Router } from 'vue-router'

import '../../shared/base.css'
import './marketing.css'
import { createSharedPlatform } from '../../shared/platform'
import App from './App.vue'
import { createMarketingRouter } from './router'

export function createMarketingApplication(router: Router = createMarketingRouter()) {
  const app = createApp(App)
  const platform = createSharedPlatform({
    application: 'marketing',
    defaultLocale: 'zh',
    localeStorageKey: 'nanoclaw-landing-language',
  })
  app.use(platform.pinia)
  app.use(platform.i18n)
  app.use(router)
  return { app, platform, router }
}

const root = document.querySelector('#app')
if (root) {
  createMarketingApplication().app.mount(root)
}

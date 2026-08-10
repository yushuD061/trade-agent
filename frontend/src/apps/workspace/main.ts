import { createApp } from 'vue'
import type { Router } from 'vue-router'

import '../../shared/base.css'
import './workspace.css'
import { createSharedPlatform } from '../../shared/platform'
import { createWorkspaceApi } from './api'
import App from './App.vue'
import { workspaceMessages } from './i18n'
import { createWorkspaceDomainBus } from './domain-events'
import { createKnowledgeApi } from './modules/knowledge/api'
import { knowledgeApiKey } from './modules/knowledge/context'
import { knowledgeMessages } from './modules/knowledge/i18n'
import { createTaskApi } from './modules/tasks/api'
import { taskApiKey, workspaceDomainBusKey } from './modules/tasks/context'
import { taskMessages } from './modules/tasks/i18n'
import { createArchiveApi } from './modules/archive/api'
import { archiveApiKey } from './modules/archive/context'
import { archiveMessages } from './modules/archive/i18n'
import { createEmailAdminAuth } from './modules/email/auth'
import { createEmailApi } from './modules/email/api'
import { emailApiKey, emailAuthKey } from './modules/email/context'
import { emailMessages } from './modules/email/i18n'
import { useEmailStore } from './modules/email/store'
import { createWorkspaceRouter } from './router'
import { createWorkspaceChatRuntime, type WorkspaceChatRuntime } from './runtime'
import { workspaceRuntimeKey } from './runtime-context'

export interface WorkspaceApplicationOptions {
  runtime?: WorkspaceChatRuntime
}

export function createWorkspaceApplication(
  router: Router = createWorkspaceRouter(),
  options: WorkspaceApplicationOptions = {},
) {
  const app = createApp(App)
  const platform = createSharedPlatform({
    application: 'workspace',
    conversationStorageKey: 'nanoclaw-active-conversation',
    defaultLocale: 'zh',
    localeStorageKey: 'nanoclaw-language',
    themeStorageKey: 'nanoclaw-theme',
    webSocket: { bindingMode: 'required' },
  })
  for (const locale of ['zh', 'en', 'de'] as const) {
    platform.i18n.global.mergeLocaleMessage(locale, workspaceMessages[locale])
    platform.i18n.global.mergeLocaleMessage(locale, knowledgeMessages[locale])
    platform.i18n.global.mergeLocaleMessage(locale, taskMessages[locale])
    platform.i18n.global.mergeLocaleMessage(locale, archiveMessages[locale])
    platform.i18n.global.mergeLocaleMessage(locale, emailMessages[locale])
  }
  const domainBus = createWorkspaceDomainBus()
  const runtime = options.runtime ?? createWorkspaceChatRuntime({
    api: createWorkspaceApi(platform.apiClient),
    createSocket: (overrides) => platform.createWebSocketClient!(overrides),
    pinia: platform.pinia,
    translate: (key, params) => platform.i18n.global.t(key, params ?? {}),
    domainBus,
  })
  app.use(platform.pinia)
  app.use(platform.i18n)
  app.use(router)
  app.provide(workspaceRuntimeKey, runtime)
  app.provide(knowledgeApiKey, createKnowledgeApi(platform.apiClient))
  app.provide(taskApiKey, createTaskApi(platform.apiClient))
  app.provide(workspaceDomainBusKey, domainBus)
  app.provide(archiveApiKey, createArchiveApi(platform.apiClient))
  const emailAuth = createEmailAdminAuth()
  app.provide(emailAuthKey, emailAuth)
  app.provide(emailApiKey, createEmailApi(platform.apiClient, emailAuth, () => { useEmailStore(platform.pinia).locked = true }))
  app.onUnmount(() => {
    runtime.stop()
    platform.dispose()
    emailAuth.dispose()
  })
  return { app, platform, router, runtime }
}

const root = document.querySelector('#app')
if (root) {
  createWorkspaceApplication().app.mount(root)
}

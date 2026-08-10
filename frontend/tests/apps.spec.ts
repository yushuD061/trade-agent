import { nextTick } from 'vue'
import { describe, expect, it } from 'vitest'

import { createCustomerApplication } from '@/apps/customer/main'
import { createCustomerRouter, createCustomerTestHistory } from '@/apps/customer/router'
import { createMarketingApplication } from '@/apps/marketing/main'
import { createMarketingRouter, createMarketingTestHistory } from '@/apps/marketing/router'
import { createWorkspaceApplication } from '@/apps/workspace/main'
import { createWorkspaceRouter, createWorkspaceTestHistory } from '@/apps/workspace/router'
import type { WorkspaceChatRuntime } from '@/apps/workspace/runtime'

type ApplicationFactory = () => Pick<ReturnType<typeof createWorkspaceApplication>, 'app' | 'platform' | 'router'>
const workspaceRuntime: WorkspaceChatRuntime = {
  archiveConversation: async () => {},
  createConversation: async () => {},
  readFile: async () => {},
  removeFile: () => {},
  selectConversation: async () => {},
  sendMessage: () => {},
  start: async () => {},
  stop: () => {},
}

const cases: Array<[string, string, ApplicationFactory]> = [
  [
    'workspace',
    'NanoClaw',
    () => createWorkspaceApplication(
      createWorkspaceRouter(createWorkspaceTestHistory()),
      { runtime: workspaceRuntime },
    ),
  ],
  [
    'customer',
    'Customer portal',
    () => createCustomerApplication(createCustomerRouter(createCustomerTestHistory())),
  ],
  [
    'marketing',
    'NanoClaw',
    () => createMarketingApplication(createMarketingRouter(createMarketingTestHistory())),
  ],
]

describe.each(cases)('%s application', (entry, heading, factory) => {
  it('starts with its own router and Pinia instance', async () => {
    const root = document.createElement('div')
    document.body.append(root)
    const { app, platform, router } = factory()

    await router.push('/')
    await router.isReady()
    app.mount(root)
    await nextTick()

    expect(root.querySelector(`[data-entry="${entry}"]`)).not.toBeNull()
    expect(root.textContent).toContain(heading)
    expect(app.config.globalProperties.$pinia).toBeDefined()
    expect(app.config.globalProperties.$router).toBe(router)

    app.unmount()
    platform.dispose()
    root.remove()
  })
})

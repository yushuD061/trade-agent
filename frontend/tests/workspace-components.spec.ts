import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import { createI18n } from 'vue-i18n'
import { createMemoryHistory, createRouter } from 'vue-router'
import { beforeAll, describe, expect, it, vi } from 'vitest'

import ChatComposer from '@/apps/workspace/components/ChatComposer.vue'
import ConversationSidebar from '@/apps/workspace/components/ConversationSidebar.vue'
import MessageList from '@/apps/workspace/components/MessageList.vue'
import WorkspaceShell from '@/apps/workspace/components/WorkspaceShell.vue'
import { workspaceMessages } from '@/apps/workspace/i18n'
import { knowledgeApiKey } from '@/apps/workspace/modules/knowledge/context'
import { knowledgeMessages } from '@/apps/workspace/modules/knowledge/i18n'
import type { KnowledgeApi } from '@/apps/workspace/modules/knowledge/api'
import { workspaceRuntimeKey } from '@/apps/workspace/runtime-context'
import type { WorkspaceChatRuntime } from '@/apps/workspace/runtime'
import { useConversationStore, useWorkspaceStore } from '@/apps/workspace/stores'
import type { ConversationSummary } from '@/apps/workspace/types'
import { messages } from '@/shared/i18n'
import { useConnectionStore, useUiStore } from '@/shared/stores'

function conversation(id = 'first'): ConversationSummary {
  return { channel: 'web', conversation_id: id, created_at: '', deleted_at: null, etag: '"v1"', owner_id: 'local', title: 'Conversation', updated_at: '2026-08-09T00:00:00Z', version: 1 }
}

function runtime(): WorkspaceChatRuntime {
  return {
    archiveConversation: vi.fn(async () => {}),
    createConversation: vi.fn(async () => {}),
    readFile: vi.fn(async () => {}),
    removeFile: vi.fn(),
    selectConversation: vi.fn(async () => {}),
    sendMessage: vi.fn(),
    start: vi.fn(async () => {}),
    stop: vi.fn(),
  }
}

function setup() {
  const pinia = createPinia()
  setActivePinia(pinia)
  const i18n = createI18n({
    fallbackLocale: 'zh',
    legacy: false,
    locale: 'en',
    messages: {
      zh: { ...messages.zh, ...workspaceMessages.zh, ...knowledgeMessages.zh },
      en: { ...messages.en, ...workspaceMessages.en, ...knowledgeMessages.en },
      de: { ...messages.de, ...workspaceMessages.de, ...knowledgeMessages.de },
    },
  })
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:pathMatch(.*)*', component: WorkspaceShell }] })
  const chatRuntime = runtime()
  const knowledgeApi = {
    list: vi.fn(async () => ({ items: [], total: 0, offset: 0, limit: 100, summary: {} })),
  } as unknown as KnowledgeApi
  const global = { plugins: [pinia, i18n, router], provide: {
    [workspaceRuntimeKey as symbol]: chatRuntime,
    [knowledgeApiKey as symbol]: knowledgeApi,
  } }
  return { chatRuntime, global, i18n, pinia, router }
}

beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function showModal() { this.setAttribute('open', '') }
  HTMLDialogElement.prototype.close = function close() { this.removeAttribute('open') }
})

describe('workspace components', () => {
  it('uses router query for placeholders and controls the mobile drawer', async () => {
    const { chatRuntime, global, pinia, router } = setup()
    await router.push('/workspace-vue?view=knowledge')
    await router.isReady()
    const wrapper = mount(WorkspaceShell, { attachTo: document.body, global })
    await nextTick()

    expect(wrapper.text()).toContain('Knowledge base')
    expect(chatRuntime.start).toHaveBeenCalledOnce()
    await wrapper.get('[aria-label="Chat"]').trigger('click')
    await vi.waitFor(() => expect(router.currentRoute.value.query.view).toBeUndefined())

    useWorkspaceStore(pinia).openMobileSidebar()
    await nextTick()
    expect(wrapper.find('.mobile-backdrop').exists()).toBe(true)
    await wrapper.get('.mobile-backdrop').trigger('click')
    expect(useWorkspaceStore(pinia).mobileSidebarOpen).toBe(false)
    wrapper.unmount()
  })

  it('sends on Enter only when the active conversation is bound', async () => {
    const { chatRuntime, global, pinia } = setup()
    const conversations = useConversationStore(pinia)
    conversations.replaceConversations([conversation()])
    conversations.setActiveConversation('first')
    const connection = useConnectionStore(pinia)
    connection.setStatus('online')
    connection.setBoundConversation('first')
    const wrapper = mount(ChatComposer, { global })

    const textarea = wrapper.get('textarea')
    await textarea.setValue('Hello')
    await textarea.trigger('keydown', { key: 'Enter', shiftKey: false })
    expect(chatRuntime.sendMessage).toHaveBeenCalledWith('Hello')
    expect((textarea.element as HTMLTextAreaElement).value).toBe('')

    connection.setBoundConversation(null)
    await textarea.setValue('Blocked')
    await textarea.trigger('keydown', { key: 'Enter', shiftKey: false })
    expect(chatRuntime.sendMessage).toHaveBeenCalledTimes(1)
  })

  it('renders assistant Markdown safely and user content as text', () => {
    const { global, pinia } = setup()
    const conversations = useConversationStore(pinia)
    conversations.replaceConversations([conversation()])
    conversations.setActiveConversation('first')
    conversations.setMessages('first', [
      { role: 'user', content: '<img src=x onerror=alert(1)>', timestamp: null },
      { role: 'assistant', content: '**Safe** <script>alert(1)</script>', timestamp: null },
    ])
    const wrapper = mount(MessageList, { global })

    expect(wrapper.find('.message.user img').exists()).toBe(false)
    expect(wrapper.find('.message.user').text()).toContain('<img src=x onerror=alert(1)>')
    expect(wrapper.find('.message.assistant strong').text()).toBe('Safe')
    expect(wrapper.find('script').exists()).toBe(false)
  })

  it('opens archive confirmation and calls the runtime without global bridges', async () => {
    const { chatRuntime, global, pinia } = setup()
    const conversations = useConversationStore(pinia)
    conversations.replaceConversations([conversation()])
    conversations.setActiveConversation('first')
    const wrapper = mount(ConversationSidebar, { attachTo: document.body, global })

    await wrapper.get('.conversation-delete').trigger('click')
    await nextTick()
    expect(wrapper.get('dialog').attributes()).toHaveProperty('open')
    await wrapper.findAll('dialog button').at(-1)!.trigger('click')
    expect(chatRuntime.archiveConversation).toHaveBeenCalledWith('first')
    wrapper.unmount()
  })

  it('switches language and theme through Pinia state', async () => {
    const { global, pinia } = setup()
    const wrapper = mount(WorkspaceShell, { global })
    const ui = useUiStore(pinia)

    await wrapper.get('.language-button').trigger('click')
    await wrapper.findAll('.language-menu button')[2].trigger('click')
    expect(ui.locale).toBe('de')
    await wrapper.get('.theme-button').trigger('click')
    expect(['light', 'dark']).toContain(ui.theme)
    wrapper.unmount()
  })
})

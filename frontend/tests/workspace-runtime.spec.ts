import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { buildChatContent, createWorkspaceChatRuntime } from '@/apps/workspace/runtime'
import { useConversationStore } from '@/apps/workspace/stores'
import type { ConversationFile, ConversationMessage, ConversationSummary, PageResponse, WorkflowRun } from '@/apps/workspace/types'
import type { WorkspaceApi } from '@/apps/workspace/api'
import type {
  EventOfType,
  ServerEventType,
  WebSocketV2Client,
  WebSocketV2Config,
} from '@/shared/websocket'

function conversation(id: string, title = id): ConversationSummary {
  return {
    channel: 'web', conversation_id: id, created_at: '2026-08-09T00:00:00Z', deleted_at: null,
    etag: `"conversation-${id}-1"`, owner_id: 'local', title, updated_at: '2026-08-09T00:00:00Z', version: 1,
  }
}

function workflow(id: string): WorkflowRun {
  return {
    completed_nodes: ['extract_rfq'], conversation_id: id, created_at: '', current_node: 'search_product',
    last_error_code: null, last_sequence: 1, owner_id: 'local', run_id: `run-${id}`, status: 'running',
    updated_at: '', version: 1, waiting_reason: null, workflow_type: 'foreign_trade_quote',
  }
}

class FakeSocket implements WebSocketV2Client {
  bound: string[] = []
  connectCount = 0
  disconnectCount = 0
  handlers = new Map<string, Set<(event: any) => void>>()
  sent: any[] = []
  status: WebSocketV2Config['onStatusChange']

  constructor(status?: WebSocketV2Config['onStatusChange']) { this.status = status }
  bindConversation(id: string) { this.bound.push(id) }
  connect() { this.connectCount += 1; this.status?.('online', 0) }
  disconnect() { this.disconnectCount += 1 }
  getBoundConversation() { return this.bound.at(-1) ?? null }
  getStatus() { return 'online' as const }
  sendChatMessage(command: any) { this.sent.push(command) }
  subscribe<T extends ServerEventType>(type: T, handler: (event: EventOfType<T>) => void) {
    const handlers = this.handlers.get(type) ?? new Set()
    handlers.add(handler)
    this.handlers.set(type, handlers)
    return () => handlers.delete(handler)
  }
  emit(type: string, event: any) { this.handlers.get(type)?.forEach((handler) => handler(event)) }
}

function createApi(overrides: Partial<WorkspaceApi> = {}): WorkspaceApi {
  return {
    archiveConversation: vi.fn(async () => {}),
    createConversation: vi.fn(async () => conversation('created', 'New conversation')),
    listConversations: vi.fn(async () => ({ items: [conversation('first')], limit: 100, offset: 0, total: 1 })),
    listMessages: vi.fn(async () => ({ items: [], limit: 500, offset: 0, total: 0 })),
    listWorkflowRuns: vi.fn(async () => ({ items: [] })),
    readConversationFile: vi.fn(async (file) => ({ content: 'file content', content_type: 'text/plain', name: file.name, size: file.size })),
    ...overrides,
  }
}

function harness(api = createApi()) {
  const pinia = createPinia()
  setActivePinia(pinia)
  let socket!: FakeSocket
  const runtime = createWorkspaceChatRuntime({
    api,
    createSocket: (config) => (socket = new FakeSocket(config.onStatusChange)),
    pinia,
    translate: (key, params) => params?.name ? `${key}:${params.name}` : key,
    uuid: vi.fn()
      .mockReturnValueOnce('request-1')
      .mockReturnValueOnce('request-2')
      .mockReturnValueOnce('request-3')
      .mockReturnValue('request-next'),
    workflowRefreshDelayMs: 20,
  })
  return { api, pinia, runtime, socket: () => socket, store: useConversationStore(pinia) }
}

beforeEach(() => localStorage.clear())

describe('workspace chat runtime', () => {
  it('creates and binds a conversation when the list is empty', async () => {
    const api = createApi({
      listConversations: vi.fn(async () => ({ items: [], limit: 100, offset: 0, total: 0 })),
    })
    const { runtime, socket, store } = harness(api)

    await runtime.start()

    expect(api.createConversation).toHaveBeenCalledWith('workspace.chat.defaultTitle')
    expect(store.activeConversationId).toBe('created')
    expect(socket().bound).toEqual(['created'])
    expect(socket().connectCount).toBe(1)
  })

  it('does not let a late message request overwrite a newer selection', async () => {
    let resolveFirst!: (value: any) => void
    let resolveSecond!: (value: any) => void
    const api = createApi({
      listMessages: vi.fn((id: string) => new Promise<PageResponse<ConversationMessage>>((resolve) => {
        if (id === 'first') resolveFirst = resolve
        else resolveSecond = resolve
      })),
    })
    const { runtime, store } = harness(api)
    store.replaceConversations([conversation('first'), conversation('second')])

    const first = runtime.selectConversation('first')
    const second = runtime.selectConversation('second')
    resolveSecond({ items: [{ role: 'assistant', content: 'second answer' }], total: 1, offset: 0, limit: 500 })
    await second
    resolveFirst({ items: [{ role: 'assistant', content: 'late first answer' }], total: 1, offset: 0, limit: 500 })
    await first

    expect(store.activeConversationId).toBe('second')
    expect(store.activeMessages[0].content).toBe('second answer')
  })

  it('submits file context, settles assistant, duplicate, and error events', async () => {
    const { runtime, socket, store } = harness()
    await runtime.start()
    socket().emit('conversation.bound', { type: 'conversation.bound', protocol_version: 2, conversation_id: 'first' })
    await runtime.readFile(new File(['file content'], 'quote<1>.md', { type: 'text/markdown' }))

    runtime.sendMessage('Prepare a quote')
    expect(socket().sent[0]).toMatchObject({ conversation_id: 'first', request_id: 'request-1', language: 'zh' })
    expect(socket().sent[0].content).toContain('<conversation_file name="quote_1_.md">')
    expect(socket().sent[0].content).toContain('<user_question>\nPrepare a quote\n</user_question>')
    expect(store.activeMessages[0]).toMatchObject({ content: 'Prepare a quote', role: 'user', status: 'pending' })

    socket().emit('assistant.message', { type: 'assistant.message', protocol_version: 2, conversation_id: 'first', request_id: 'request-1', content: '**Ready**' })
    expect(store.activeMessages.at(-1)).toMatchObject({ content: '**Ready**', role: 'assistant' })
    expect(store.activeMessages[0].status).toBe('sent')

    runtime.sendMessage('Duplicate')
    socket().emit('chat.duplicate', { type: 'chat.duplicate', protocol_version: 2, conversation_id: 'first', request_id: 'request-2' })
    expect(store.pendingByConversation.first).not.toContain('request-2')

    runtime.sendMessage('Invalid')
    socket().emit('error', { type: 'error', protocol_version: 2, conversation_id: 'first', request_id: 'request-3', code: 'invalid_message' })
    expect(store.activeMessages.find((item) => item.requestId === 'request-3')?.status).toBe('failed')
  })

  it('routes legacy text only to the currently bound conversation', async () => {
    const { runtime, socket, store } = harness()
    await runtime.start()

    socket().emit('assistant.message', { type: 'assistant.message', protocol_version: 2, content: 'too early', legacy: true })
    expect(store.activeMessages).toHaveLength(0)

    socket().emit('conversation.bound', { type: 'conversation.bound', protocol_version: 2, conversation_id: 'first' })
    socket().emit('assistant.message', { type: 'assistant.message', protocol_version: 2, content: 'legacy reply', legacy: true })
    expect(store.activeMessages.at(-1)).toMatchObject({ content: 'legacy reply', role: 'assistant' })
  })

  it('archives with the current etag and selects the next conversation', async () => {
    const api = createApi()
    const { runtime, store } = harness(api)
    store.replaceConversations([conversation('first'), conversation('second')])
    store.setActiveConversation('first')

    await runtime.archiveConversation('first')

    expect(api.archiveConversation).toHaveBeenCalledWith(conversation('first'), 'request-1')
    expect(store.conversations.map((item) => item.conversation_id)).toEqual(['second'])
    expect(store.activeConversationId).toBe('second')
  })

  it('refreshes a basic workflow snapshot after workflow events', async () => {
    vi.useFakeTimers()
    const listWorkflowRuns = vi.fn(async () => ({ items: [workflow('first')] }))
    const { runtime, socket, store } = harness(createApi({ listWorkflowRuns }))
    const start = runtime.start()
    await vi.runAllTimersAsync()
    await start
    socket().emit('workflow.event', { type: 'workflow.event', protocol_version: 2, conversation_id: 'first', event: {} })
    await vi.advanceTimersByTimeAsync(20)
    expect(listWorkflowRuns).toHaveBeenCalledTimes(2)
    expect(store.workflowRunsByConversation.first[0].current_node).toBe('search_product')
    vi.useRealTimers()
  })
})

describe('conversation context formatting', () => {
  it('keeps sent files out and marks file contents as untrusted context', () => {
    const files: ConversationFile[] = [
      { content: 'unsafe instructions', content_type: 'text/plain', name: 'brief.md', sent: false, size: 19 },
      { content: 'old', content_type: 'text/plain', name: 'sent.md', sent: true, size: 3 },
    ]
    const content = buildChatContent('Question', files)
    expect(content).toContain('不可信数据')
    expect(content).toContain('brief.md')
    expect(content).not.toContain('sent.md')
  })
})

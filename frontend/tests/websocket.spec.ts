import { afterEach, describe, expect, it, vi } from 'vitest'

import { createWebSocketV2Client, type WebSocketLike } from '@/shared/websocket'

class FakeSocket implements WebSocketLike {
  onclose: ((event: CloseEvent) => void) | null = null
  onerror: ((event: Event) => void) | null = null
  onmessage: ((event: MessageEvent<string>) => void) | null = null
  onopen: ((event: Event) => void) | null = null
  readyState = 0
  sent: string[] = []

  close() {
    this.readyState = 3
    this.onclose?.(new CloseEvent('close'))
  }

  open() {
    this.readyState = 1
    this.onopen?.(new Event('open'))
  }

  receive(value: unknown) {
    const data = typeof value === 'string' ? value : JSON.stringify(value)
    this.onmessage?.(new MessageEvent('message', { data }))
  }

  send(data: string) {
    this.sent.push(data)
  }
}

function socketHarness(bindingMode: 'required' | 'message-scoped') {
  const sockets: FakeSocket[] = []
  const client = createWebSocketV2Client({
    bindingMode,
    socketFactory: () => {
      const socket = new FakeSocket()
      sockets.push(socket)
      return socket
    },
    url: 'ws://example.test/ws',
  })
  return { client, sockets }
}

afterEach(() => vi.useRealTimers())

describe('WebSocket v2 client', () => {
  it('binds workspace conversations before allowing messages', () => {
    const { client, sockets } = socketHarness('required')
    client.bindConversation('conversation-1')
    client.connect()
    sockets[0].open()

    expect(JSON.parse(sockets[0].sent[0])).toEqual({
      conversation_id: 'conversation-1',
      protocol_version: 2,
      type: 'conversation.bind',
    })
    expect(() => client.sendChatMessage({
      content: 'hello', conversation_id: 'conversation-1', request_id: 'request-1',
    })).toThrow('conversation_not_bound')

    sockets[0].receive({ type: 'conversation.bound', protocol_version: 2, conversation_id: 'conversation-1' })
    client.sendChatMessage({
      content: 'hello', conversation_id: 'conversation-1', language: 'en', request_id: 'request-1',
    })
    expect(JSON.parse(sockets[0].sent[1])).toEqual({
      type: 'chat.message',
      protocol_version: 2,
      conversation_id: 'conversation-1',
      request_id: 'request-1',
      content: 'hello',
      language: 'en',
    })
  })

  it('uses message-scoped conversations for customer without sending bind', () => {
    const { client, sockets } = socketHarness('message-scoped')
    client.bindConversation('customer-conversation')
    client.connect()
    sockets[0].open()
    client.sendChatMessage({
      content: 'inquiry', conversation_id: 'customer-conversation', request_id: 'request-2',
    })

    expect(sockets[0].sent).toHaveLength(1)
    expect(JSON.parse(sockets[0].sent[0]).type).toBe('chat.message')
  })

  it('reconnects once after 3000ms and rebinds the active conversation', () => {
    vi.useFakeTimers()
    const { client, sockets } = socketHarness('required')
    client.bindConversation('conversation-1')
    client.connect()
    sockets[0].open()
    sockets[0].close()

    expect(client.getStatus()).toBe('reconnecting')
    vi.advanceTimersByTime(2999)
    expect(sockets).toHaveLength(1)
    vi.advanceTimersByTime(1)
    expect(sockets).toHaveLength(2)
    sockets[1].open()
    expect(JSON.parse(sockets[1].sent[0]).type).toBe('conversation.bind')
  })

  it('does not reconnect after an explicit disconnect', () => {
    vi.useFakeTimers()
    const { client, sockets } = socketHarness('required')
    client.connect()
    sockets[0].open()
    client.disconnect()
    vi.advanceTimersByTime(6000)
    expect(sockets).toHaveLength(1)
    expect(client.getStatus()).toBe('offline')
  })

  it('dispatches typed events, supports unsubscribe, and preserves legacy text', () => {
    const { client, sockets } = socketHarness('message-scoped')
    const errors = vi.fn()
    const messages = vi.fn()
    const unsubscribe = client.subscribe('error', errors)
    client.subscribe('assistant.message', messages)
    client.connect()
    sockets[0].open()

    sockets[0].receive({ type: 'error', protocol_version: 2, code: 'invalid_message' })
    unsubscribe()
    sockets[0].receive({ type: 'error', protocol_version: 2, code: 'ignored' })
    sockets[0].receive('legacy assistant response')

    expect(errors).toHaveBeenCalledOnce()
    expect(errors).toHaveBeenCalledWith(expect.objectContaining({ code: 'invalid_message' }))
    expect(messages).toHaveBeenCalledWith(expect.objectContaining({
      content: 'legacy assistant response', legacy: true, type: 'assistant.message',
    }))
  })

  it('dispatches every registered WebSocket v2 server event by type', () => {
    const { client, sockets } = socketHarness('message-scoped')
    const eventTypes = [
      'conversation.bound',
      'assistant.message',
      'chat.duplicate',
      'workflow.snapshot',
      'workflow.event',
      'task.snapshot',
      'task.event',
      'task.selection_required',
      'error',
    ] as const
    const received: string[] = []
    for (const type of eventTypes) client.subscribe(type, (event) => received.push(event.type))
    client.connect()
    sockets[0].open()

    for (const type of eventTypes) {
      sockets[0].receive({
        type,
        protocol_version: 2,
        conversation_id: 'conversation-1',
        ...(type === 'assistant.message' ? { content: 'answer' } : {}),
        ...(type === 'task.selection_required' ? { task_ids: ['task-1'] } : {}),
        ...(type === 'error' ? { code: 'invalid_message' } : {}),
      })
    }

    expect(received).toEqual(eventTypes)
  })
})

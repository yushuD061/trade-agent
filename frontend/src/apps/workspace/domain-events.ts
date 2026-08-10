export interface WorkspaceDomainEvents {
  'archive.changed': { kind: 'conversation' | 'task'; id: string }
  'task.event': { conversation_id?: string; event?: unknown }
  'task.selection_required': { conversation_id?: string; request_id?: string; task_ids: string[] }
  'task.snapshot': { conversation_id?: string; tasks?: unknown[] }
}

export interface WorkspaceDomainBus {
  emit<K extends keyof WorkspaceDomainEvents>(type: K, payload: WorkspaceDomainEvents[K]): void
  subscribe<K extends keyof WorkspaceDomainEvents>(type: K, handler: (payload: WorkspaceDomainEvents[K]) => void): () => void
}

export function createWorkspaceDomainBus(): WorkspaceDomainBus {
  const handlers = new Map<keyof WorkspaceDomainEvents, Set<(payload: never) => void>>()
  return {
    emit(type, payload) { handlers.get(type)?.forEach((handler) => handler(payload as never)) },
    subscribe(type, handler) {
      const listeners = handlers.get(type) ?? new Set()
      listeners.add(handler as (payload: never) => void); handlers.set(type, listeners)
      return () => listeners.delete(handler as (payload: never) => void)
    },
  }
}

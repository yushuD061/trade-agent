import { inject, type InjectionKey } from 'vue'
import type { WorkspaceDomainBus } from '../../domain-events'
import type { TaskApi } from './api'
export const taskApiKey: InjectionKey<TaskApi> = Symbol('task-api')
export const workspaceDomainBusKey: InjectionKey<WorkspaceDomainBus> = Symbol('workspace-domain-bus')
export function useTaskServices() { const api = inject(taskApiKey); const bus = inject(workspaceDomainBusKey); if (!api || !bus) throw new Error('task_services_not_provided'); return { api, bus } }

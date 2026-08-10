import { inject, type InjectionKey } from 'vue'

import type { WorkspaceChatRuntime } from './runtime'

export const workspaceRuntimeKey: InjectionKey<WorkspaceChatRuntime> = Symbol('workspace-runtime')

export function useWorkspaceRuntime() {
  const runtime = inject(workspaceRuntimeKey)
  if (!runtime) throw new Error('workspace_runtime_missing')
  return runtime
}

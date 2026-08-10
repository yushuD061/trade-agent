import type { InjectionKey } from 'vue'
import { inject } from 'vue'

import type { KnowledgeApi } from './api'

export const knowledgeApiKey: InjectionKey<KnowledgeApi> = Symbol('knowledge-api')
export function useKnowledgeApi() {
  const api = inject(knowledgeApiKey)
  if (!api) throw new Error('knowledge_api_not_provided')
  return api
}

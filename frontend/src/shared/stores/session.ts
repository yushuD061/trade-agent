import { defineStore } from 'pinia'

import type { SupportedLocale } from '../i18n'

export type ApplicationKind = 'workspace' | 'customer' | 'marketing'
export type AuthenticationStatus = 'unknown' | 'anonymous' | 'authenticated'

export interface SessionAccount {
  email?: string
  id?: string
  locale?: SupportedLocale
  [key: string]: unknown
}

export const useSessionStore = defineStore('session', {
  state: () => ({
    account: null as SessionAccount | null,
    activeConversationId: null as string | null,
    application: 'workspace' as ApplicationKind,
    authenticationStatus: 'unknown' as AuthenticationStatus,
    csrfToken: null as string | null,
  }),
  actions: {
    clearSession() {
      this.account = null
      this.authenticationStatus = 'anonymous'
      this.csrfToken = null
    },
    initialize(application: ApplicationKind, activeConversationId: string | null = null) {
      this.application = application
      this.activeConversationId = activeConversationId
    },
    setActiveConversation(conversationId: string | null) {
      this.activeConversationId = conversationId
    },
    setAuthenticated(account: SessionAccount) {
      this.account = account
      this.authenticationStatus = 'authenticated'
    },
    setCsrfToken(token: string | null) {
      this.csrfToken = token
    },
  },
})

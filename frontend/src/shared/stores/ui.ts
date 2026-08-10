import { defineStore } from 'pinia'

import type { SupportedLocale } from '../i18n'

export type ThemeMode = 'light' | 'dark' | 'system'
export type ToastTone = 'success' | 'info' | 'warning' | 'error'

export interface ToastMessage {
  duration: number
  id: string
  message: string
  tone: ToastTone
}

export interface DialogState {
  message: string
  open: boolean
  title: string
}

let toastSequence = 0

export const useUiStore = defineStore('ui', {
  state: () => ({
    dialog: { message: '', open: false, title: '' } as DialogState,
    error: null as string | null,
    loading: false,
    locale: 'zh' as SupportedLocale,
    theme: 'system' as ThemeMode,
    toasts: [] as ToastMessage[],
  }),
  actions: {
    closeDialog() {
      this.dialog.open = false
    },
    dismissToast(id: string) {
      this.toasts = this.toasts.filter((toast) => toast.id !== id)
    },
    initialize(locale: SupportedLocale, theme: ThemeMode) {
      this.locale = locale
      this.theme = theme
    },
    openDialog(title: string, message = '') {
      this.dialog = { message, open: true, title }
    },
    pushToast(message: string, tone: ToastTone = 'info', duration = 5000) {
      const id = `toast-${Date.now()}-${toastSequence++}`
      this.toasts.push({ duration, id, message, tone })
      return id
    },
    setError(error: string | null) {
      this.error = error
    },
    setLoading(loading: boolean) {
      this.loading = loading
    },
    setLocale(locale: SupportedLocale) {
      this.locale = locale
    },
    setTheme(theme: ThemeMode) {
      this.theme = theme
    },
    toggleTheme() {
      this.theme = this.theme === 'dark' ? 'light' : this.theme === 'light' ? 'system' : 'dark'
    },
  },
})

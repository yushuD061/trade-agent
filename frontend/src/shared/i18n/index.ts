import { createI18n } from 'vue-i18n'

import { messages } from './messages'

export const supportedLocales = ['zh', 'en', 'de'] as const
export type SupportedLocale = (typeof supportedLocales)[number]

export function isSupportedLocale(value: unknown): value is SupportedLocale {
  return typeof value === 'string' && supportedLocales.includes(value as SupportedLocale)
}

export function browserLocale(language = navigator.language): SupportedLocale {
  const normalized = language.toLowerCase()
  if (normalized.startsWith('zh')) return 'zh'
  if (normalized.startsWith('de')) return 'de'
  return 'en'
}

export function documentLanguage(locale: SupportedLocale) {
  return locale === 'zh' ? 'zh-CN' : locale
}

export function createNanoClawI18n(locale: SupportedLocale) {
  return createI18n({
    fallbackLocale: 'zh',
    legacy: false,
    locale,
    messages,
  })
}

export { messages }

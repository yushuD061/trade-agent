<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ArrowLeftRight, Check, Languages, Mail, Menu, MessageSquare, RefreshCw, Search, Send, SunMoon, Trash2, UserRound } from 'lucide-vue-next'
import { SafeMarkdown } from '@/shared'
import { ApiError } from '@/shared/api'
import { BaseDialog, EmptyState, ErrorState, LoadingState } from '@/shared/components'
import { useUiStore } from '@/shared/stores'
import { useCustomerServices } from '../context'
import { useCustomerStore } from '../store'
import type { CustomerView } from '../types'

const { api, runtime } = useCustomerServices()
const store = useCustomerStore()
const ui = useUiStore()
const { t } = useI18n()
const composer = ref('')
const authOpen = ref(false)
const registering = ref(false)
const email = ref('')
const password = ref('')
const confirm = ref('')
const authError = ref('')
const sidebarOpen = ref(false)
const rates = ref<Record<string, number> | null>(null)
const ratesLoading = ref(false)
const ratesError = ref('')
const amount = ref(1000)
const from = ref('USD')
const to = ref('CNY')
const updatedAt = ref('')
const views: CustomerView[] = ['conversations', 'rates', 'contact']
const currencies = ['USD', 'EUR', 'CNY', 'GBP', 'JPY', 'CAD', 'AUD', 'CHF', 'HKD', 'SGD']
const selectedConversation = computed(() => store.conversations.find(item => item.conversation_id === store.activeConversationId))
const activeTask = computed(() => store.activeTask)
const taskSteps = computed(() => activeTask.value?.steps ?? [])
const completedTaskSteps = computed(() => taskSteps.value.filter(step => String(step.status) === 'completed').length)
const taskProgress = computed(() => {
  if (!activeTask.value) return 0
  if (['completed', 'cancelled'].includes(activeTask.value.status)) return 100
  if (!taskSteps.value.length) return activeTask.value.status === 'running' ? 10 : 0
  return Math.round((completedTaskSteps.value / taskSteps.value.length) * 100)
})
const taskStatusLabel = computed(() => {
  const status = activeTask.value?.status ?? ''
  const key = `customer.taskStatus.${status}`
  const translated = t(key)
  return translated === key ? (taskStatusFallbacks[ui.locale]?.[status] ?? status) : translated
})
const taskStatusFallbacks: Record<string, Record<string, string>> = {
  zh: { pending: '待处理', pause_requested: '正在暂停', waiting_confirmation: '等待确认', retry_wait: '等待重试' },
  en: { pending: 'Pending', pause_requested: 'Pausing', waiting_confirmation: 'Waiting for confirmation', retry_wait: 'Waiting to retry' },
  de: { pending: 'Ausstehend', pause_requested: 'Pausieren', waiting_confirmation: 'Warten auf Bestätigung', retry_wait: 'Warten auf Wiederholung' },
}
const taskStepFallbacks: Record<string, Record<string, string>> = {
  zh: { program: '处理中', inquiry_structuring: '询盘结构化', missing_information: '补充信息', product_matching: '产品匹配', inventory_check: '库存检查', commercial_terms: '商务条款', quote_calculating: '报价计算', quote_drafting: '报价草稿', internal_review: '内部审核', customer_confirmation: '客户确认', follow_up: '跟进' },
  en: { program: 'Processing', inquiry_structuring: 'Inquiry structuring', missing_information: 'Missing information', product_matching: 'Product matching', inventory_check: 'Inventory check', commercial_terms: 'Commercial terms', quote_calculating: 'Quote calculation', quote_drafting: 'Quote drafting', internal_review: 'Internal review', customer_confirmation: 'Customer confirmation', follow_up: 'Follow-up' },
  de: { program: 'In Bearbeitung', inquiry_structuring: 'Anfrage strukturieren', missing_information: 'Fehlende Informationen', product_matching: 'Produktabgleich', inventory_check: 'Bestandsprüfung', commercial_terms: 'Handelskonditionen', quote_calculating: 'Angebot berechnen', quote_drafting: 'Angebotsentwurf', internal_review: 'Interne Prüfung', customer_confirmation: 'Kundenbestätigung', follow_up: 'Nachverfolgung' },
}
function stepLabel(step: Record<string, unknown>) {
  const raw = String(step.label ?? step.label_key ?? step.step_key ?? '')
  const value = raw.replace(/^task\.step\./, '')
  const key = `customer.taskStep.${value}`
  const translated = t(key)
  return translated === key ? (taskStepFallbacks[ui.locale]?.[value] ?? raw) : translated
}
function stepStatusLabel(status: unknown) {
  const value = String(status ?? '')
  const key = `customer.taskStatus.${value}`
  const translated = t(key)
  return translated === key ? (taskStatusFallbacks[ui.locale]?.[value] ?? value) : translated
}
const currentStepLabel = computed(() => {
  const value = String(activeTask.value?.current_step_key ?? '')
  if (!value) return t('customer.waiting')
  return stepLabel({ step_key: value })
})
const converted = computed(() => {
  const target = rates.value?.[to.value] ?? 0
  const source = rates.value?.[from.value] ?? 1
  return (Number(amount.value) || 0) * target / source
})

onMounted(() => void runtime.start())
function choose(view: CustomerView) { store.setView(view); sidebarOpen.value = false }
function send() { const content = composer.value.trim(); if (!content) return; runtime.sendMessage(content); composer.value = '' }
function authErrorMessage(error: unknown) {
  const code = error instanceof ApiError ? error.code : error instanceof Error ? error.message : ''
  if (code === 'customer_input_invalid') return t('customer.inputInvalid')
  if (code === 'customer_identity_conflict') return t('customer.identityConflict')
  if (code === 'customer_auth_failed') return t('customer.authFailed')
  if (code === 'customer_registration_disabled') return t('customer.registrationDisabled')
  return t('customer.authFailed')
}
async function authenticate() {
  authError.value = ''
  if (registering.value && password.value.length < 12) { authError.value = t('customer.passwordHint'); return }
  if (registering.value && password.value !== confirm.value) { authError.value = t('customer.passwordMismatch'); return }
  try {
    if (registering.value) await api.register(email.value, password.value, ui.locale)
    const session = await api.login(email.value, password.value, ui.locale)
    store.setSession(session)
    authOpen.value = false
    runtime.stop()
    await runtime.start()
  } catch (error) { authError.value = authErrorMessage(error) }
  finally { password.value = ''; confirm.value = '' }
}
async function logout() { await api.logout(); store.setSession({ authenticated: false }); store.reset(); await runtime.start() }
async function loadRates() {
  ratesLoading.value = true; ratesError.value = ''
  try {
    const response = await fetch('https://open.er-api.com/v6/latest/USD')
    if (!response.ok) throw new Error('rates_unavailable')
    const data = await response.json()
    rates.value = data.rates ?? {}
    updatedAt.value = new Date().toLocaleString()
  } catch { ratesError.value = t('customer.failed') }
  finally { ratesLoading.value = false }
}
function swapRates() { const previous = from.value; from.value = to.value; to.value = previous }
</script>

<template>
  <div class="customer-shell" :class="`view-${store.view}`" data-entry="customer">
    <aside class="customer-rail" :aria-label="t('customer.portal')">
      <a class="customer-brand" href="/official" aria-label="NanoClaw"><span>NC</span><small>{{ t('customer.brand') }}</small></a>
      <nav>
        <button v-for="view in views" :key="view" :class="{ active: store.view === view }" type="button" @click="choose(view)">
          <MessageSquare v-if="view === 'conversations'" class="customer-nav-icon" :size="18" aria-hidden="true" />
          <ArrowLeftRight v-else-if="view === 'rates'" class="customer-nav-icon" :size="18" aria-hidden="true" />
          <Mail v-else class="customer-nav-icon" :size="18" aria-hidden="true" />
          <b>{{ t(`customer.${view}`) }}</b>
        </button>
      </nav>
      <div class="rail-tools">
        <button type="button" class="customer-account-button" @click="store.session.authenticated ? logout() : (authOpen = true)"><UserRound :size="16" aria-hidden="true" /><span>{{ store.session.authenticated ? t('customer.logout') : t('customer.login') }}</span></button>
        <button type="button" class="customer-theme-button" :aria-label="t('customer.theme')" @click="ui.toggleTheme()"><SunMoon :size="17" aria-hidden="true" /></button>
        <div class="customer-language-picker">
          <button type="button" class="customer-language-button" aria-haspopup="menu"><Languages :size="17" aria-hidden="true" /><span>{{ ui.locale.toUpperCase() }}</span></button>
          <div class="customer-language-menu" role="menu">
            <button v-for="locale in (['zh', 'en', 'de'] as const)" :key="locale" type="button" role="menuitem" :class="{ active: ui.locale === locale }" @click="ui.setLocale(locale)">{{ locale === 'zh' ? 'Chinese' : locale === 'en' ? 'English' : 'German' }}</button>
          </div>
        </div>
      </div>
    </aside>

    <aside v-if="store.view === 'conversations'" class="customer-sidebar" :class="{ open: sidebarOpen }" :aria-label="t('customer.conversations')">
      <header><div><span class="eyebrow">{{ t('customer.portal') }}</span><h1>{{ t('customer.conversations') }}</h1></div><button class="primary-button icon-button" type="button" :aria-label="t('customer.newInquiry')" @click="runtime.createConversation">+</button></header>
      <div class="sidebar-search"><Search :size="17" aria-hidden="true" /><input v-model="store.search" class="customer-search" :placeholder="t('customer.search')"></div>
      <div class="conversation-heading"><span>{{ t('customer.recent') }}</span><small>{{ store.conversations.length }}</small></div>
      <div class="customer-conversations"><button v-for="item in store.visibleConversations" :key="item.conversation_id" type="button" :class="{ active: item.conversation_id === store.activeConversationId }" @click="runtime.selectConversation(item.conversation_id); sidebarOpen = false"><span class="conversation-avatar">N</span><span><strong>{{ item.title }}</strong><small>{{ item.status || t('customer.recent') }}</small></span></button><EmptyState v-if="!store.visibleConversations.length" :title="t('customer.empty')" /></div>
    </aside>
    <div v-if="sidebarOpen" class="customer-sidebar-backdrop" @click="sidebarOpen = false" />

    <main class="customer-main">
      <template v-if="store.view === 'conversations'">
        <header class="customer-header"><button class="mobile-sidebar-toggle" type="button" :aria-label="t('customer.openConversations')" @click="sidebarOpen = true"><Menu :size="19" aria-hidden="true" /></button><div><span class="eyebrow">INQUIRY</span><h2>{{ selectedConversation?.title || t('customer.newInquiryTitle') }}</h2><p><span class="status-pill"><i :class="{ online: store.connected }" />{{ store.connected ? t('customer.connection') : t('customer.offline') }}</span><button v-if="!store.connected && !store.session.authenticated" class="connection-login" type="button" @click="authOpen = true"><UserRound :size="13" aria-hidden="true" />{{ t('customer.login') }}</button><button v-else-if="!store.connected" class="connection-retry" type="button" @click="runtime.reconnect()"><RefreshCw :size="13" aria-hidden="true" />{{ t('customer.reconnect') }}</button></p></div><button class="ghost-button" type="button" :disabled="!selectedConversation" @click="runtime.deleteConversation"><Trash2 :size="15" aria-hidden="true" />{{ t('customer.delete') }}</button></header>
        <aside v-if="activeTask" class="customer-workflow-panel" aria-live="polite">
          <header><div><strong>{{ t('customer.task') }}</strong><small>{{ activeTask.title || t('customer.newInquiryTitle') }}</small></div><span class="customer-task-status" :data-status="activeTask.status">{{ taskStatusLabel }}</span></header>
          <div class="customer-task-progress-copy"><span>{{ t('customer.progress') }}</span><strong>{{ taskProgress }}%</strong></div>
          <div class="customer-task-progress-track" role="progressbar" :aria-valuenow="taskProgress" aria-valuemin="0" aria-valuemax="100" :aria-label="t('customer.task')"><i :style="{ width: `${taskProgress}%` }" /></div>
          <p class="customer-task-current">{{ t('customer.currentStep') }}：{{ activeTask.current_step_key ? currentStepLabel : (taskSteps.length ? stepLabel(taskSteps.find(step => !['completed', 'cancelled'].includes(String(step.status))) || taskSteps[taskSteps.length - 1]) : t('customer.waiting')) }}</p>
          <ol><li v-for="step in taskSteps" :key="String(step.step_key)" :data-status="String(step.status)"><i>{{ String(step.status) === 'completed' ? '✓' : String(step.ordinal ?? '') }}</i><span>{{ stepLabel(step) }}</span><small>{{ stepStatusLabel(step.status) }}</small></li></ol>
          <footer><span>{{ t('customer.completedSteps', { completed: completedTaskSteps, total: taskSteps.length }) }}</span><div class="customer-task-actions"><button v-if="activeTask.status === 'running'" type="button" @click="runtime.taskCommand('pause')">{{ t('customer.pause') }}</button><button v-if="activeTask.status === 'paused'" type="button" @click="runtime.taskCommand('resume')">{{ t('customer.resume') }}</button><button v-if="activeTask.status === 'failed'" type="button" @click="runtime.taskCommand('retry')">{{ t('customer.retry') }}</button></div></footer>
        </aside>
        <LoadingState v-if="store.loading"/><ErrorState v-else-if="store.error && store.session.authenticated" :message="store.error"/>
        <section v-else class="portal-messages customer-content"><div v-if="!store.activeMessages.length" class="welcome"><span class="welcome-mark">N</span><strong>{{ t('customer.welcome') }}</strong><p>{{ t('customer.welcomeHint') }}</p><div class="prompt-chips"><button type="button" @click="composer = 'Product, quantity, destination and delivery date'">{{ t('customer.newInquiry') }}</button></div></div><div class="customer-messages" aria-live="polite"><article v-for="(message, index) in store.activeMessages" :key="message.request_id || index" :class="['customer-message', message.role]"><SafeMarkdown v-if="message.role === 'assistant'" :source="message.content"/><span v-else>{{ message.content }}</span></article></div></section>
        <div v-if="!store.session.authenticated" class="auth-required-notice" role="status"><UserRound :size="16" aria-hidden="true" /><span>{{ t('customer.authRequired') }}</span><button type="button" @click="authOpen = true">{{ t('customer.login') }}</button></div><form class="portal-composer customer-composer" @submit.prevent="send"><textarea id="customer-inquiry" v-model="composer" rows="3" :aria-label="t('customer.send')" :placeholder="t('customer.placeholder')" :disabled="!store.connected || !store.activeConversationId" @keydown.enter.exact.prevent="send"/><button class="send-button primary" type="submit" :disabled="!store.connected || !store.activeConversationId"><Send :size="17" aria-hidden="true" /><span>{{ t('customer.send') }}</span></button></form><p class="privacy">{{ t('customer.disclaimer') }}</p>
      </template>
      <section v-else-if="store.view === 'rates'" class="customer-rates-main customer-info-view"><div class="customer-rates-content"><span class="eyebrow">EXCHANGE RATES</span><h1>{{ t('customer.rates') }}</h1><p class="rates-intro">{{ t('customer.ratesHint') }}</p><div class="customer-converter-card"><label><span>{{ t('customer.rateAmount') }}</span><input v-model.number="amount" type="number" min="0" step="any"></label><div class="customer-currency-row"><label><span>{{ t('customer.from') }}</span><select v-model="from"><option v-for="currency in currencies" :key="currency">{{ currency }}</option></select></label><button type="button" :aria-label="t('customer.swap')" @click="swapRates"><ArrowLeftRight :size="18" aria-hidden="true" /></button><label><span>{{ t('customer.to') }}</span><select v-model="to"><option v-for="currency in currencies" :key="currency">{{ currency }}</option></select></label></div><div class="customer-rate-result"><span>{{ amount }} {{ from }} =</span><strong v-if="rates">{{ converted.toFixed(2) }} {{ to }}</strong><strong v-else>—</strong><small>{{ ratesError || (ratesLoading ? t('customer.loading') : updatedAt ? `${t('customer.updated')}: ${updatedAt}` : t('customer.waiting')) }}</small></div><footer><span>{{ t('customer.disclaimer') }}</span><button type="button" @click="loadRates"><RefreshCw :size="14" aria-hidden="true" />{{ t('customer.refresh') }}</button></footer></div></div></section>
      <section v-else class="contact-main customer-info-view"><div class="contact-card"><span class="welcome-mark"><Check :size="24" aria-hidden="true" /></span><span class="eyebrow">CONTACT US</span><h1>{{ t('customer.contact') }}</h1><p>{{ t('customer.contactHint') }}</p><div class="contact-email-block"><a v-if="store.salesEmail" :href="`mailto:${store.salesEmail}`"><Mail :size="16" aria-hidden="true" />{{ store.salesEmail }}</a><span v-else>{{ t('customer.pending') }}</span></div></div></section>
    </main>

    <BaseDialog :model-value="authOpen" :title="t(registering ? 'customer.registerTitle' : 'customer.loginTitle')" @update:model-value="authOpen = $event" @cancel="authOpen = false" @confirm="authenticate"><form class="customer-auth-form" @submit.prevent="authenticate"><div class="customer-auth-intro"><span class="welcome-mark">NC</span><p>{{ t('customer.authHint') }}</p></div><label><span>{{ t('customer.email') }}</span><input v-model="email" type="email" :placeholder="t('customer.email')" autocomplete="email" required></label><label><span>{{ t('customer.password') }}</span><input v-model="password" type="password" :placeholder="t('customer.password')" autocomplete="current-password" minlength="12" required><small v-if="registering" class="customer-field-hint">{{ t('customer.passwordHint') }}</small></label><label v-if="registering"><span>{{ t('customer.confirmPassword') }}</span><input v-model="confirm" type="password" :placeholder="t('customer.confirmPassword')" autocomplete="new-password" minlength="12" required></label><p v-if="authError" class="customer-error">{{ authError }}</p><button class="customer-auth-switch" type="button" @click="registering = !registering">{{ t(registering ? 'customer.switchLogin' : 'customer.switchRegister') }}</button></form></BaseDialog>
  </div>
</template>

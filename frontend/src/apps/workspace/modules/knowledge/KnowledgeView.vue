<script setup lang="ts">
import { BookOpen, FileSearch, RefreshCw, Trash2, Upload, X } from 'lucide-vue-next'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { BaseDialog, EmptyState, ErrorState, LoadingState } from '@/shared/components'
import { useUiStore } from '@/shared/stores'

import { useKnowledgeApi } from './context'
import { useKnowledgeStore } from './store'
import type { KnowledgeClassification, KnowledgeDocument } from './types'

const api = useKnowledgeApi()
const store = useKnowledgeStore()
const ui = useUiStore()
const { t } = useI18n()
const fileInput = ref<HTMLInputElement | null>(null)
const importClassification = ref<KnowledgeClassification>('internal')
const removeTarget = ref<KnowledgeDocument | null>(null)
let searchTimer: ReturnType<typeof setTimeout> | undefined
let pollTimer: ReturnType<typeof setInterval> | undefined

function errorCode(error: unknown) { return error instanceof Error ? error.message : 'knowledge_request_failed' }
async function notify(action: () => Promise<unknown>, message: string, reopen = true) {
  try { await store.mutate(api, action, reopen); ui.pushToast(message, 'success') }
  catch (error) { ui.pushToast(errorCode(error), 'error') }
}
async function onFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  try { await store.importFile(api, file, importClassification.value); ui.pushToast(t('knowledge.loaded'), 'success') }
  catch (error) { ui.pushToast(errorCode(error), 'error') }
  finally { input.value = '' }
}
async function classify(value: Event) {
  if (!store.detail) return
  const classification = (value.target as HTMLSelectElement).value as KnowledgeClassification
  await notify(() => api.classify(store.detail!.document_id, classification), t('knowledge.updated'))
}
async function confirmRemove() {
  const target = removeTarget.value
  removeTarget.value = null
  if (!target) return
  await notify(() => api.remove(target.document_id), t('knowledge.deleted'), false)
  store.close()
}
function updatePolling() {
  clearInterval(pollTimer)
  if (!document.hidden && store.hasWorking) pollTimer = setInterval(() => void store.load(api), 2000)
}
function onVisibility() { updatePolling(); if (!document.hidden) void store.load(api) }

watch(() => store.search, () => { clearTimeout(searchTimer); searchTimer = setTimeout(() => void store.load(api), 250) })
watch(() => store.hasWorking, updatePolling)
onMounted(() => { void store.load(api); document.addEventListener('visibilitychange', onVisibility) })
onBeforeUnmount(() => { clearTimeout(searchTimer); clearInterval(pollTimer); document.removeEventListener('visibilitychange', onVisibility); store.close() })
</script>

<template>
  <section class="view active business-view knowledge-view" aria-labelledby="knowledge-title">
    <header class="stage-header business-header">
      <div class="title-block"><h2 id="knowledge-title">{{ t('knowledge.title') }}</h2><p>{{ t('knowledge.subtitle') }}</p></div>
      <div class="business-actions">
        <select v-model="importClassification" :aria-label="t('knowledge.classification')"><option value="internal">{{ t('knowledge.internal') }}</option><option value="public">{{ t('knowledge.public') }}</option></select>
        <button type="button" class="primary-button" :disabled="store.mutating" @click="fileInput?.click()"><Upload />{{ t('knowledge.import') }}</button>
        <input ref="fileInput" type="file" hidden @change="onFile">
      </div>
    </header>
    <div class="business-content knowledge-content">
      <div class="metric-strip">
        <div><small>{{ t('knowledge.total') }}</small><strong>{{ store.summary.total_documents ?? store.total }}</strong></div>
        <div><small>{{ t('knowledge.indexed') }}</small><strong>{{ store.summary.indexed_count ?? 0 }}</strong></div>
        <div><small>{{ t('knowledge.errors') }}</small><strong>{{ (store.summary.index_error_count ?? 0) + (store.summary.parse_error_count ?? 0) }}</strong></div>
      </div>
      <label class="business-search"><FileSearch /><input v-model="store.search" :placeholder="t('knowledge.search')"></label>
      <LoadingState v-if="store.loading && !store.items.length" />
      <ErrorState v-else-if="store.error" :title="store.error" @retry="store.load(api)" />
      <EmptyState v-else-if="!store.items.length" :title="t('knowledge.empty')" />
      <div v-else class="knowledge-grid">
        <article v-for="item in store.items" :key="item.document_id" class="knowledge-card" :class="{ active: store.detail?.document_id === item.document_id }">
          <button type="button" class="knowledge-card-main" @click="store.open(api, item.document_id)">
            <span class="document-icon"><BookOpen /></span><span><strong>{{ item.original_name }}</strong><small>{{ item.content_type }} · {{ item.classification }}</small></span>
          </button>
          <div class="stage-row"><span :data-status="item.parse_status">parse: {{ item.parse_status }}</span><span :data-status="item.chunk_status">chunk: {{ item.chunk_status }}</span><span :data-status="item.index_status">index: {{ item.index_status }}</span></div>
          <p v-if="item.last_error_code" class="inline-error">{{ item.last_error_code }}</p>
          <footer><small>{{ item.pages ?? '—' }} pages · {{ item.text_chars ?? 0 }} chars</small><span><button v-if="item.last_error_code" type="button" class="icon-button" :aria-label="t('knowledge.retry')" @click="notify(() => api.retry(item.document_id), t('knowledge.updated'))"><RefreshCw /></button><button type="button" class="icon-button" :aria-label="t('knowledge.remove')" @click="removeTarget = item"><Trash2 /></button></span></footer>
        </article>
      </div>
    </div>
    <aside v-if="store.detail" class="detail-drawer" :aria-label="t('knowledge.detail')">
      <header><div><small>{{ t('knowledge.detail') }}</small><strong>{{ store.detail.original_name }}</strong></div><button type="button" class="icon-button" :aria-label="t('knowledge.close')" @click="store.close()"><X /></button></header>
      <label>{{ t('knowledge.classification') }}<select :value="store.detail.classification" :disabled="store.mutating" @change="classify"><option value="internal">{{ t('knowledge.internal') }}</option><option value="public">{{ t('knowledge.public') }}</option></select></label>
      <section><h3>{{ t('knowledge.stages') }}</h3><div class="stage-row"><span>{{ store.detail.parse_status }}</span><span>{{ store.detail.chunk_status }}</span><span>{{ store.detail.index_status }}</span></div><p v-if="store.detail.last_error_code" class="inline-error">{{ store.detail.last_error_code }}</p></section>
      <section v-if="store.detail.parse_warnings?.length"><h3>{{ t('knowledge.warnings') }}</h3><ul><li v-for="warning in store.detail.parse_warnings" :key="warning">{{ warning }}</li></ul></section>
      <button v-if="store.detail.review_approval_eligible" type="button" class="primary-button" :disabled="store.mutating" @click="notify(() => api.approve(store.detail!.document_id), t('knowledge.updated'))">{{ t('knowledge.approve') }}</button>
      <section><h3>{{ t('knowledge.chunks') }}</h3><p v-if="!store.preview">{{ t('knowledge.noPreview') }}</p><article v-for="(chunk, index) in store.preview?.children" :key="index" class="preview-item"><small>p.{{ chunk.page_start ?? '—' }} · {{ chunk.block_type }}</small><p>{{ chunk.text }}</p></article></section>
      <section><h3>{{ t('knowledge.images') }}</h3><p v-if="!store.images?.items.length">{{ t('knowledge.noPreview') }}</p><article v-for="image in store.images?.items" :key="image.image_id" class="preview-item"><small>#{{ image.image_index }} · {{ image.ocr_status }} · {{ image.ocr_confidence == null ? '—' : `${Math.round(image.ocr_confidence * 100)}%` }}</small><p>{{ image.ocr_text || '—' }}</p></article></section>
    </aside>
    <BaseDialog :model-value="removeTarget !== null" :title="t('knowledge.remove')" @update:model-value="value => { if (!value) removeTarget = null }" @confirm="confirmRemove" @cancel="removeTarget = null"><p>{{ t('knowledge.removeConfirm') }}</p></BaseDialog>
  </section>
</template>

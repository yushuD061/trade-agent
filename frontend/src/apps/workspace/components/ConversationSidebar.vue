<script setup lang="ts">
import { Archive, ChevronLeft, MessageSquare, Plus, Search } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { BaseDialog, EmptyState, LoadingState } from '@/shared/components'

import { useWorkspaceRuntime } from '../runtime-context'
import { useConversationStore, useWorkspaceStore } from '../stores'

const runtime = useWorkspaceRuntime()
const conversations = useConversationStore()
const workspace = useWorkspaceStore()
const { t } = useI18n()
const archiveTarget = ref<string | null>(null)

const defaultTitles = computed(() => [
  t('workspace.chat.defaultTitle', {}, { locale: 'zh' }),
  t('workspace.chat.defaultTitle', {}, { locale: 'en' }),
  t('workspace.chat.defaultTitle', {}, { locale: 'de' }),
])
const filtered = computed(() => {
  const query = workspace.search.trim().toLowerCase()
  return conversations.conversations.filter((item) => !query || displayTitle(item.title).toLowerCase().includes(query))
})

function displayTitle(title: string) {
  return defaultTitles.value.includes(title) ? t('workspace.chat.defaultTitle') : title
}

async function confirmArchive() {
  const target = archiveTarget.value
  archiveTarget.value = null
  if (target) await runtime.archiveConversation(target)
}
</script>

<template>
  <section class="conversation-panel" :class="{ open: workspace.mobileSidebarOpen }">
    <header class="panel-header">
      <div><p class="eyebrow">{{ t('workspace.shell.label') }}</p><h1>NanoClaw</h1></div>
      <span class="workspace-actions">
        <button type="button" class="icon-button workspace-toggle" :aria-label="t('workspace.shell.collapse')" @click="workspace.toggleSidebar()"><ChevronLeft /></button>
        <button type="button" class="icon-button" :aria-label="t('workspace.chat.new')" @click="runtime.createConversation()"><Plus /></button>
      </span>
    </header>
    <label class="search-box">
      <Search aria-hidden="true" />
      <input :value="workspace.search" :placeholder="t('workspace.chat.search')" @input="workspace.setSearch(($event.target as HTMLInputElement).value)">
    </label>
    <div class="section-label"><span>{{ t('workspace.chat.recent') }}</span><span>{{ conversations.conversations.length }}</span></div>
    <LoadingState v-if="conversations.loadingConversations" />
    <EmptyState v-else-if="!filtered.length" class="conversation-empty" :title="t('workspace.chat.empty')" />
    <div v-else class="conversation-list" aria-live="polite">
      <div
        v-for="item in filtered"
        :key="item.conversation_id"
        class="conversation-item"
        :class="{ active: conversations.activeConversationId === item.conversation_id }"
      >
        <button type="button" class="conversation-select" @click="runtime.selectConversation(item.conversation_id)">
          <span class="conversation-icon"><MessageSquare aria-hidden="true" /></span>
          <span><strong>{{ displayTitle(item.title) }}</strong><small>{{ new Date(item.updated_at).toLocaleString() }}</small></span>
        </button>
        <button
          type="button"
          class="conversation-delete"
          :aria-label="t('workspace.chat.archive')"
          @click="archiveTarget = item.conversation_id"
        ><Archive aria-hidden="true" /></button>
      </div>
    </div>
    <BaseDialog
      :model-value="archiveTarget !== null"
      :title="t('workspace.chat.archive')"
      @update:model-value="value => { if (!value) archiveTarget = null }"
      @confirm="confirmArchive"
      @cancel="archiveTarget = null"
    >
      <p>{{ t('workspace.chat.archiveConfirm') }}</p>
    </BaseDialog>
  </section>
</template>

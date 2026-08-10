<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { LoadingState, SafeMarkdown } from '@/shared'

import { useConversationStore } from '../stores'

const conversations = useConversationStore()
const { t } = useI18n()
const host = ref<HTMLElement | null>(null)

watch(() => conversations.activeMessages.length, async () => {
  await nextTick()
  host.value?.scrollTo({ top: host.value.scrollHeight, behavior: 'smooth' })
})
</script>

<template>
  <div ref="host" class="messages" aria-live="polite">
    <LoadingState v-if="conversations.loadingMessages" />
    <div v-else-if="!conversations.activeMessages.length" class="welcome">
      <div class="hero-mark">N</div>
      <h3>{{ t('workspace.welcome.title') }}</h3>
      <p>{{ t('workspace.welcome.description') }}</p>
    </div>
    <template v-else>
      <article v-for="message in conversations.activeMessages" :key="message.id" class="message" :class="message.role">
        <span class="message-avatar">{{ message.role === 'user' ? t('workspace.chat.you').slice(0, 2) : 'N' }}</span>
        <SafeMarkdown v-if="message.role === 'assistant'" class="message-content markdown-body" :source="message.content" />
        <div v-else class="message-content" :class="{ failed: message.status === 'failed' }">{{ message.content }}</div>
      </article>
      <article v-if="(conversations.pendingByConversation[conversations.activeConversationId || ''] || []).length" class="message assistant typing-row">
        <span class="message-avatar">N</span><span class="typing" aria-label="Loading"><i /><i /><i /></span>
      </article>
    </template>
  </div>
</template>

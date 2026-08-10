<script setup lang="ts">
import { FilePlus2, Send } from 'lucide-vue-next'
import { computed, nextTick, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { useConnectionStore } from '@/shared/stores'

import { useWorkspaceRuntime } from '../runtime-context'
import { useConversationStore } from '../stores'
import ConversationFiles from './ConversationFiles.vue'

const runtime = useWorkspaceRuntime()
const conversations = useConversationStore()
const connection = useConnectionStore()
const { t } = useI18n()
const value = ref('')
const textarea = ref<HTMLTextAreaElement | null>(null)
const fileInput = ref<HTMLInputElement | null>(null)

const canSend = computed(() => Boolean(
  value.value.trim() &&
  conversations.activeConversationId &&
  connection.status === 'online' &&
  connection.boundConversationId === conversations.activeConversationId,
))

function resize() {
  if (!textarea.value) return
  textarea.value.style.height = 'auto'
  textarea.value.style.height = `${Math.min(textarea.value.scrollHeight, 150)}px`
}

function submit() {
  if (!canSend.value) return
  runtime.sendMessage(value.value)
  value.value = ''
  void nextTick(resize)
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    submit()
  }
}

async function onFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) await runtime.readFile(file)
  input.value = ''
}
</script>

<template>
  <div class="composer-area">
    <form class="composer" @submit.prevent="submit">
      <ConversationFiles />
      <textarea ref="textarea" v-model="value" rows="1" :placeholder="t('workspace.chat.placeholder')" @input="resize" @keydown="onKeydown" />
      <div class="composer-toolbar">
        <div class="composer-left">
          <button type="button" class="import-button" :title="t('workspace.file.readHint')" @click="fileInput?.click()"><FilePlus2 /><span>{{ t('workspace.file.import') }}</span></button>
          <input ref="fileInput" type="file" hidden accept=".txt,.md,.markdown,.html,.htm,.json,.csv,text/plain,text/markdown,text/html,application/json,text/csv" @change="onFile">
          <span class="shortcut">{{ t('workspace.chat.shortcut') }}</span>
        </div>
        <button type="submit" class="send-button" :disabled="!canSend" :aria-label="t('workspace.chat.send')"><Send /></button>
      </div>
    </form>
    <p class="disclaimer">{{ t('workspace.chat.disclaimer') }}</p>
  </div>
</template>

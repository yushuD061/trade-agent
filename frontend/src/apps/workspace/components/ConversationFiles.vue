<script setup lang="ts">
import { X } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

import { useWorkspaceRuntime } from '../runtime-context'
import { useConversationStore } from '../stores'

const runtime = useWorkspaceRuntime()
const conversations = useConversationStore()
const { t } = useI18n()
</script>

<template>
  <div v-if="conversations.activeFiles.length" class="conversation-files has-files" aria-live="polite">
    <span v-for="file in conversations.activeFiles" :key="file.name" class="file-chip">
      <span :title="file.name">{{ file.name }}</span>
      <button type="button" :aria-label="t('workspace.file.remove')" @click="runtime.removeFile(file.name)"><X /></button>
    </span>
  </div>
</template>

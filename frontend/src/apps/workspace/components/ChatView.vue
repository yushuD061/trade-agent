<script setup lang="ts">
import { Menu } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

import { useConnectionStore } from '@/shared/stores'

import { useConversationStore, useWorkspaceStore } from '../stores'
import ChatComposer from './ChatComposer.vue'
import MessageList from './MessageList.vue'
import WorkflowSnapshotPanel from './WorkflowSnapshotPanel.vue'

const conversations = useConversationStore()
const workspace = useWorkspaceStore()
const connection = useConnectionStore()
const { t } = useI18n()
</script>

<template>
  <section class="view active chat-view" aria-labelledby="chat-title">
    <header class="stage-header">
      <button type="button" class="icon-button mobile-only" :aria-label="t('workspace.shell.menu')" @click="workspace.openMobileSidebar()"><Menu /></button>
      <div class="title-block"><h2 id="chat-title">{{ conversations.activeConversation?.title || t('workspace.chat.defaultTitle') }}</h2><p><span>{{ t(`workspace.connection.${connection.status}`) }}</span><span class="separator">·</span><span>{{ t('workspace.chat.messageAgent') }}</span></p></div>
    </header>
    <WorkflowSnapshotPanel />
    <MessageList />
    <ChatComposer />
  </section>
</template>

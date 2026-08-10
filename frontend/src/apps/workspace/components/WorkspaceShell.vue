<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useWorkspaceRuntime } from '../runtime-context'
import { useWorkspaceStore, workspaceViews } from '../stores'
import type { WorkspaceView } from '../types'
import ChatView from './ChatView.vue'
import ConversationSidebar from './ConversationSidebar.vue'
import NavigationRail from './NavigationRail.vue'
import PlaceholderView from './PlaceholderView.vue'
import RatesView from './RatesView.vue'
import KnowledgeView from '../modules/knowledge/KnowledgeView.vue'
import TaskView from '../modules/tasks/TaskView.vue'
import ArchiveView from '../modules/archive/ArchiveView.vue'
import EmailView from '../modules/email/EmailView.vue'

const route = useRoute()
const router = useRouter()
const runtime = useWorkspaceRuntime()
const workspace = useWorkspaceStore()
const rootClasses = computed(() => ({
  'rail-collapsed': workspace.railCollapsed,
  'workspace-collapsed': workspace.sidebarCollapsed,
  'non-chat-view': workspace.activeView !== 'chat',
}))

function routeView(value: unknown): WorkspaceView {
  return typeof value === 'string' && workspaceViews.includes(value as WorkspaceView) ? value as WorkspaceView : 'chat'
}

async function selectView(view: WorkspaceView) {
  workspace.setActiveView(view)
  await router.replace({ query: { ...route.query, view: view === 'chat' ? undefined : view } })
}

watch(() => route.query.view, (value) => workspace.setActiveView(routeView(value)), { immediate: true })
onMounted(() => void runtime.start())
onBeforeUnmount(() => runtime.stop())
</script>

<template>
  <div class="workspace-app" :class="rootClasses" data-entry="workspace">
    <div class="app-shell">
      <NavigationRail @select="selectView" />
      <ConversationSidebar v-if="workspace.activeView === 'chat'" />
      <main class="main-stage">
        <ChatView v-if="workspace.activeView === 'chat'" />
        <RatesView v-else-if="workspace.activeView === 'rates'" />
        <KnowledgeView v-else-if="workspace.activeView === 'knowledge'" />
        <TaskView v-else-if="workspace.activeView === 'trade'" />
        <ArchiveView v-else-if="workspace.activeView === 'archive'" />
        <EmailView v-else-if="workspace.activeView === 'email'" />
        <PlaceholderView v-else :view="workspace.activeView" />
      </main>
      <button v-if="workspace.mobileSidebarOpen" type="button" class="mobile-backdrop open" aria-label="Close" @click="workspace.closeMobileSidebar()" />
    </div>
  </div>
</template>

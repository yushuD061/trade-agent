<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { useConversationStore } from '../stores'

const conversations = useConversationStore()
const { t } = useI18n()
const selectedRunId = ref<string | null>(null)
const nodeSets: Record<string, string[]> = {
  foreign_trade_quote: ['extract_rfq', 'search_product', 'check_inventory', 'calculate_quote', 'create_quote', 'approve_message', 'create_followup'],
  trade_data_analysis: ['intent', 'contract', 'authorize', 'execute', 'audit'],
}
const selectedRun = computed(() => conversations.activeWorkflowRuns.find((run) => run.run_id === selectedRunId.value) ?? conversations.activeWorkflowRuns[0])
const nodes = computed(() => selectedRun.value ? (nodeSets[selectedRun.value.workflow_type] ?? []) : [])
const progress = computed(() => nodes.value.length ? Math.round((selectedRun.value?.completed_nodes.length ?? 0) / nodes.value.length * 100) : 0)

watch(() => conversations.activeConversationId, () => { selectedRunId.value = null })
</script>

<template>
  <aside v-if="selectedRun" class="workflow-panel" aria-live="polite">
    <header><strong>{{ t('workspace.workflow.title') }}</strong></header>
    <select v-if="conversations.activeWorkflowRuns.length > 1" v-model="selectedRunId" aria-label="Workflow run">
      <option v-for="run in conversations.activeWorkflowRuns" :key="run.run_id" :value="run.run_id">{{ run.workflow_type }} · {{ run.run_id.slice(0, 8) }}</option>
    </select>
    <div class="workflow-summary"><span>{{ selectedRun.workflow_type }}</span><strong>{{ selectedRun.current_node }}</strong><small>{{ selectedRun.status }}</small></div>
    <div class="workflow-progress"><i :style="{ width: `${progress}%` }" /></div>
    <small>{{ t('workspace.workflow.completed', { completed: selectedRun.completed_nodes.length, total: nodes.length }) }}</small>
    <p v-if="selectedRun.waiting_reason || selectedRun.last_error_code" class="workflow-notice">{{ selectedRun.waiting_reason || selectedRun.last_error_code }}</p>
  </aside>
</template>

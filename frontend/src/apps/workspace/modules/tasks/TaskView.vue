<script setup lang="ts">
import { Activity, CheckCircle2, CircleDot, Clock3, Pause, Play, Plus, RefreshCw, ShieldAlert, Workflow } from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { BaseDialog, EmptyState, LoadingState } from '@/shared/components'
import { useUiStore } from '@/shared/stores'
import { useConversationStore } from '../../stores'
import { useTaskServices } from './context'
import { useTaskStore } from './store'
import type { TaskHumanAction, TaskMode, TaskSource } from './types'

const { api, bus } = useTaskServices(); const store = useTaskStore(); const conversations = useConversationStore(); const ui = useUiStore(); const { t } = useI18n()
const startOpen = ref(false); const mode = ref<TaskMode>('full'); const sourceType = ref('text'); const sourceId = ref('manual-1'); const sourceContent = ref(''); const monitorText = ref('')
const decision = ref<{ action: TaskHumanAction; value: string } | null>(null); const decisionComment = ref(''); const decisionData = ref('{}')
const active = computed(() => store.activeTask); const pendingActions = computed(() => active.value?.human_actions?.filter((item) => item.status === 'pending') ?? [])
const completedSteps = computed(() => active.value?.steps?.filter((item) => item.status === 'completed').length ?? 0)
const totalSteps = computed(() => active.value?.steps?.length ?? 0)
const progress = computed(() => totalSteps.value ? Math.round(completedSteps.value / totalSteps.value * 100) : 0)
let unsubscribers: Array<() => void> = []
function sources(): { sources: TaskSource[]; monitor_targets: TaskSource[] } { if (mode.value === 'monitor') return { sources: [], monitor_targets: monitorText.value.split(',').map(v => v.trim()).filter(Boolean).map(v => ({ type: v.includes(':') ? v.split(':', 1)[0] : 'task', id: v.includes(':') ? v.slice(v.indexOf(':') + 1) : v })) }; return { sources: sourceContent.value.trim() ? [{ type: sourceType.value, id: sourceId.value.trim() || `source-${crypto.randomUUID()}`, content: sourceContent.value }] : [], monitor_targets: [] } }
async function preflight() { try { await store.runPreflight(api, { mode: mode.value, conversation_id: conversations.activeConversationId, ...sources() }) } catch (e) { ui.pushToast(e instanceof Error ? e.message : 'task_preflight_failed', 'error') } }
async function create() { if (!store.preflight?.start_allowed) return; try { await store.create(api, { mode: mode.value, conversation_id: conversations.activeConversationId, content: '', title: `${mode.value} task`, changes: {}, ...sources() }); startOpen.value = false } catch (e) { ui.pushToast(e instanceof Error ? e.message : 'task_create_failed', 'error') } }
async function command(value: 'pause' | 'resume' | 'retry') { try { await store.command(api, value) } catch (e) { ui.pushToast(e instanceof Error ? e.message : 'task_command_failed', 'error') } }
async function confirmDecision() { if (!decision.value) return; let data: Record<string, unknown>; try { data = JSON.parse(decisionData.value) } catch { ui.pushToast('invalid_json', 'error'); return } try { await store.decide(api, decision.value.action, decision.value.value, decisionComment.value, data); decision.value = null } catch (e) { ui.pushToast(e instanceof Error ? e.message : 'task_decision_failed', 'error') } }
onMounted(() => { void store.load(api); unsubscribers = [bus.subscribe('task.snapshot', event => store.applySnapshot(event.conversation_id, event.tasks ?? [])), bus.subscribe('task.event', () => { if (store.activeTaskId) void store.open(api, store.activeTaskId) }), bus.subscribe('task.selection_required', event => { store.selection = event })] })
onBeforeUnmount(() => unsubscribers.forEach(fn => fn()))
</script>

<template>
  <section class="view active business-view task-view" aria-labelledby="task-view-title">
    <header class="stage-header business-header"><div class="title-block"><h2 id="task-view-title">{{ t('tasks.title') }}</h2><p>{{ t('tasks.subtitle') }}</p></div><button class="primary-button" type="button" @click="startOpen = true"><Plus />{{ t('tasks.new') }}</button></header>
    <div class="task-layout">
      <aside class="task-list"><header><span>{{t('tasks.queue')}}</span><b>{{store.tasks.length}}</b></header><LoadingState v-if="store.loading" /><EmptyState v-else-if="!store.tasks.length" :title="t('tasks.empty')" /><button v-for="task in store.tasks" :key="task.task_id" type="button" :class="{ active: task.task_id === store.activeTaskId }" @click="store.open(api, task.task_id)"><span class="task-dot" :data-status="task.status" /><span><strong>{{ task.title }}</strong><small>{{ task.current_step_key || '—' }}</small><em :data-status="task.status">{{task.status}}</em></span></button></aside>
      <main v-if="active" class="task-detail">
        <header class="task-detail-header"><div><span class="task-kicker"><Workflow/>{{t('tasks.runtime')}}</span><h3>{{ active.title }}</h3><p>{{ active.task_id }} · v{{ active.active_plan_version }}</p></div><div class="task-commands"><button v-if="['queued','running','retry_wait'].includes(active.status)" type="button" @click="command('pause')"><Pause />{{ t('tasks.pause') }}</button><button v-if="['paused','pause_requested'].includes(active.status)" type="button" @click="command('resume')"><Play />{{ t('tasks.resume') }}</button><button v-if="['failed','retry_wait'].includes(active.status)" type="button" @click="command('retry')"><RefreshCw />{{ t('tasks.retry') }}</button></div></header>
        <div class="task-progress-card"><div><span><CircleDot/>{{t('tasks.currentStatus')}}</span><strong :data-status="active.status">{{ active.status }}</strong></div><div class="task-progress-copy"><span>{{active.current_step_key||'—'}}</span><b>{{progress}}%</b></div><div class="task-progress-track"><i :style="{width:`${progress}%`}"/></div><footer><span><CheckCircle2/>{{t('tasks.completedCount',{completed:completedSteps,total:totalSteps})}}</span><span><Clock3/>#{{active.last_sequence}}</span></footer></div>
        <div class="task-workspace-grid"><section class="task-section task-flow-section"><header><div><Workflow/><span><h4>{{ t('tasks.steps') }}</h4><p>{{t('tasks.stepsHint')}}</p></span></div></header><ol class="task-timeline"><li v-for="step in active.steps" :key="step.step_key" :data-status="step.status"><i>{{ step.status==='completed'?'✓':step.ordinal }}</i><span><strong>{{ step.label_key || step.step_key }}</strong><small>{{ step.status }}</small></span></li></ol></section>
        <section class="task-section human-section"><header><div><ShieldAlert/><span><h4>{{ t('tasks.human') }}</h4><p>{{t('tasks.humanHint')}}</p></span></div><b>{{pendingActions.length}}</b></header><div v-if="!pendingActions.length" class="human-clear"><CheckCircle2/><span>{{t('tasks.noHuman')}}</span></div><article v-for="action in pendingActions" :key="action.action_id" class="human-action"><div><strong>{{ action.prompt_key }}</strong><small>{{ action.step_key }}</small></div><span><button type="button" @click="decision = { action, value: 'approve' }">{{ t('tasks.approve') }}</button><button type="button" class="danger-button" @click="decision = { action, value: 'reject' }">{{ t('tasks.reject') }}</button></span></article></section></div>
        <section class="task-section events-section"><header><div><Activity/><span><h4>{{ t('tasks.events') }}</h4><p>{{t('tasks.eventsHint')}}</p></span></div><b>{{store.events.length}}</b></header><div class="task-events"><article v-for="event in store.events" :key="event.event_id"><Activity /><span><strong>{{ event.type }}</strong><small>#{{ event.sequence }} · {{ event.status }}</small></span></article></div></section>
        <a href="/workspace-legacy" class="legacy-link">{{ t('tasks.oldWorkspace') }}</a>
      </main>
      <EmptyState v-else class="task-detail" :title="t('tasks.empty')" />
    </div>
    <BaseDialog :model-value="startOpen" :title="t('tasks.new')" @update:model-value="value => startOpen = value" @cancel="startOpen = false" @confirm="create">
      <div class="form-stack"><label>{{ t('tasks.mode') }}<select v-model="mode"><option value="full">full</option><option value="organize">organize</option><option value="monitor">monitor</option></select></label><template v-if="mode !== 'monitor'"><label>Type<input v-model="sourceType"></label><label>ID<input v-model="sourceId"></label><label>{{ t('tasks.source') }}<textarea v-model="sourceContent" rows="5" /></label></template><label v-else>{{ t('tasks.monitor') }}<textarea v-model="monitorText" rows="5" placeholder="task:id, email:id" /></label><button type="button" class="secondary-button" @click="preflight">{{ t('tasks.preflight') }}</button><div v-if="store.preflight" class="preflight-result" :class="store.preflight.start_allowed ? 'ready' : 'blocked'"><strong>{{ t(store.preflight.start_allowed ? 'tasks.ready' : 'tasks.blocked') }}</strong><p v-for="item in [...store.preflight.blockers, ...store.preflight.warnings]" :key="item.code">{{ item.code }} · {{ item.fix_action }}</p></div></div>
    </BaseDialog>
    <BaseDialog :model-value="decision !== null" :title="t('tasks.confirmDecision')" @update:model-value="value => { if (!value) decision = null }" @cancel="decision = null" @confirm="confirmDecision"><div class="form-stack"><p>{{ decision?.action.prompt_key }}</p><label>{{ t('tasks.comment') }}<input v-model="decisionComment"></label><label>{{ t('tasks.data') }}<textarea v-model="decisionData" rows="4" /></label></div></BaseDialog>
  </section>
</template>

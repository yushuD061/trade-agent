<script setup lang="ts">
import { ArrowUpRight } from 'lucide-vue-next'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { EmptyState } from '@/shared/components'

import type { WorkspaceView } from '../types'

const props = defineProps<{ view: Exclude<WorkspaceView, 'chat'> }>()
const { t } = useI18n()
const descriptionKey = computed(() => props.view === 'archive' ? 'workspace.archive.unavailable' : `workspace.placeholder.${props.view}`)
</script>

<template>
  <section class="view active placeholder-view">
    <header class="stage-header"><div class="title-block"><h2>{{ t(`workspace.nav.${view}`) }}</h2></div></header>
    <EmptyState :title="t(`workspace.nav.${view}`)" :description="t(descriptionKey)">
      <a class="secondary-button" href="/workspace-legacy">{{ t('workspace.placeholder.openLegacy') }}<ArrowUpRight /></a>
    </EmptyState>
  </section>
</template>

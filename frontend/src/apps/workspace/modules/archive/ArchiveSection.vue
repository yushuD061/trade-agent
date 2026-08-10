<script setup lang="ts">
import { RotateCcw, ShieldAlert, Trash2 } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import { EmptyState } from '@/shared/components'
import type { ArchiveItem, ArchiveKind } from './types'

defineProps<{
  kind: ArchiveKind
  items: ArchiveItem[]
  total: number
  offset: number
  limit: number
}>()

defineEmits<{
  restore: [item: ArchiveItem]
  inspect: [item: ArchiveItem]
  page: [kind: ArchiveKind, direction: number]
}>()

const { t } = useI18n()
</script>

<template>
  <section class="archive-section-vue">
    <header>
      <h3>{{ t(kind === 'conversation' ? 'archiveVue.conversations' : 'archiveVue.tasks') }}</h3>
      <strong>{{ total }}</strong>
    </header>
    <EmptyState v-if="!items.length" :title="t('archiveVue.empty')" />
    <article v-for="item in items" :key="item.id">
      <div>
        <strong>{{ item.title }}</strong>
        <small>{{ item.status }} · {{ new Date(item.archived_at).toLocaleString() }}</small>
      </div>
      <span>
        <button type="button" @click="$emit('restore', item)">
          <RotateCcw />{{ t('archiveVue.restore') }}
        </button>
        <button type="button" @click="$emit('inspect', item)">
          <ShieldAlert />{{ t('archiveVue.impact') }}
        </button>
        <button type="button" :disabled="!item.can_purge" @click="$emit('inspect', item)">
          <Trash2 />{{ t('archiveVue.purge') }}
        </button>
      </span>
    </article>
    <footer>
      <button type="button" :disabled="offset === 0" @click="$emit('page', kind, -1)">
        {{ t('archiveVue.previous') }}
      </button>
      <span>{{ Math.floor(offset / limit) + 1 }}</span>
      <button type="button" :disabled="offset + limit >= total" @click="$emit('page', kind, 1)">
        {{ t('archiveVue.next') }}
      </button>
    </footer>
  </section>
</template>

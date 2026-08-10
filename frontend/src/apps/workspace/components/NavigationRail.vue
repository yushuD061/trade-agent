<script setup lang="ts">
import {
  Archive, BookOpen, ChevronLeft, ChevronRight, CircleDollarSign, Globe2,
  Mail, MessageSquare, Moon, Sun, Warehouse,
} from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { useConnectionStore, useUiStore } from '@/shared/stores'

import { useWorkspaceStore } from '../stores'
import type { WorkspaceView } from '../types'

const emit = defineEmits<{ select: [view: WorkspaceView] }>()
const { t } = useI18n()
const workspace = useWorkspaceStore()
const ui = useUiStore()
const connection = useConnectionStore()
const languageOpen = ref(false)

const navItems = [
  { icon: MessageSquare, view: 'chat' },
  { icon: CircleDollarSign, view: 'rates' },
  { icon: BookOpen, view: 'knowledge' },
  { icon: Mail, view: 'email' },
  { icon: Warehouse, view: 'trade' },
  { icon: Archive, view: 'archive' },
] as const
const languageCode = computed(() => ({ zh: '中', en: 'EN', de: 'DE' })[ui.locale])
const themeIcon = computed(() => ui.theme === 'dark' ? Sun : Moon)

function toggleTheme() {
  ui.setTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark')
}
</script>

<template>
  <aside class="rail" :aria-label="t('workspace.shell.label')">
    <div class="brand" aria-label="NanoClaw"><span class="brand-mark">N</span></div>
    <nav class="rail-nav">
      <button
        v-for="item in navItems"
        :key="item.view"
        type="button"
        class="rail-button"
        :class="{ active: workspace.activeView === item.view }"
        :aria-label="t(`workspace.nav.${item.view}`)"
        :title="t(`workspace.nav.${item.view}`)"
        @click="emit('select', item.view)"
      >
        <component :is="item.icon" aria-hidden="true" />
        <span class="rail-label">{{ t(`workspace.nav.${item.view}`) }}</span>
      </button>
      <a class="rail-button rail-link" href="/official">
        <Globe2 aria-hidden="true" />
        <span class="rail-label">{{ t('workspace.nav.official') }}</span>
      </a>
    </nav>
    <div class="rail-bottom">
      <button
        type="button"
        class="rail-button rail-toggle"
        :aria-label="t(workspace.railCollapsed ? 'workspace.shell.expand' : 'workspace.shell.collapse')"
        @click="workspace.toggleRail()"
      >
        <ChevronRight v-if="workspace.railCollapsed" aria-hidden="true" />
        <ChevronLeft v-else aria-hidden="true" />
        <span class="rail-label">{{ t(workspace.railCollapsed ? 'workspace.shell.expand' : 'workspace.shell.collapse') }}</span>
      </button>
      <button type="button" class="rail-button theme-button" :aria-label="t('theme.title')" @click="toggleTheme">
        <component :is="themeIcon" aria-hidden="true" />
        <span class="rail-label">{{ t('theme.title') }}</span>
      </button>
      <div class="language-wrap">
        <button
          type="button"
          class="rail-button language-button"
          aria-haspopup="listbox"
          :aria-expanded="languageOpen"
          @click="languageOpen = !languageOpen"
        >
          <span>{{ languageCode }}</span><span class="rail-label">{{ ui.locale.toUpperCase() }}</span>
        </button>
        <div v-if="languageOpen" class="language-menu" role="listbox">
          <button v-for="locale in ['zh', 'en', 'de'] as const" :key="locale" type="button" role="option" :aria-selected="ui.locale === locale" @click="ui.setLocale(locale); languageOpen = false">
            <span>{{ { zh: '中文', en: 'English', de: 'Deutsch' }[locale] }}</span><small>{{ locale.toUpperCase() }}</small>
          </button>
        </div>
      </div>
      <div class="rail-profile">
        <span class="avatar">NC</span>
        <span class="rail-profile-copy"><strong>{{ t('workspace.profile.name') }}</strong><small>{{ t('workspace.profile.private') }}</small></span>
        <span class="status-dot" :class="connection.status" :title="t(`workspace.connection.${connection.status}`)" />
      </div>
    </div>
  </aside>
</template>

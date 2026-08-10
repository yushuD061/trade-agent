<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import { useUiStore, type ThemeMode } from '../stores'

const ui = useUiStore()
const { t } = useI18n()
const themes: ThemeMode[] = ['light', 'dark', 'system']
</script>

<template>
  <div class="nc-theme-toggle" role="group" :aria-label="t('theme.title')">
    <button
      v-for="theme in themes"
      :key="theme"
      type="button"
      :aria-pressed="ui.theme === theme"
      :class="{ active: ui.theme === theme }"
      @click="ui.setTheme(theme)"
    >
      {{ t(`theme.${theme}`) }}
    </button>
  </div>
</template>

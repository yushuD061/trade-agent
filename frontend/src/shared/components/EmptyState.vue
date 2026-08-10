<script setup lang="ts">
import { useI18n } from 'vue-i18n'

defineProps<{ description?: string; title?: string }>()
const { t } = useI18n()
</script>

<template>
  <section class="nc-state nc-state--empty">
    <h2>{{ title || t('common.empty') }}</h2>
    <p v-if="description">{{ description }}</p>
    <slot />
  </section>
</template>

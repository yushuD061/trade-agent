<script setup lang="ts">
import { useI18n } from 'vue-i18n'

defineProps<{ label?: string }>()
const { t } = useI18n()
</script>

<template>
  <div class="nc-state" role="status" aria-busy="true">
    <span class="nc-spinner" aria-hidden="true" />
    <p>{{ label || t('common.loading') }}</p>
  </div>
</template>

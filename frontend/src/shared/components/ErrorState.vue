<script setup lang="ts">
import { useI18n } from 'vue-i18n'

defineProps<{ description?: string; retryable?: boolean; title?: string }>()
const emit = defineEmits<{ retry: [] }>()
const { t } = useI18n()
</script>

<template>
  <section class="nc-state nc-state--error" role="alert">
    <h2>{{ title || t('common.error') }}</h2>
    <p v-if="description">{{ description }}</p>
    <button v-if="retryable" type="button" @click="emit('retry')">{{ t('common.retry') }}</button>
  </section>
</template>

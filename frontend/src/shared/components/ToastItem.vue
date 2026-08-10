<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'

import type { ToastMessage } from '../stores'

const props = defineProps<{ toast: ToastMessage }>()
const emit = defineEmits<{ close: [id: string] }>()
const { t } = useI18n()
let timer: ReturnType<typeof setTimeout> | undefined

onMounted(() => {
  if (props.toast.duration > 0) {
    timer = setTimeout(() => emit('close', props.toast.id), props.toast.duration)
  }
})
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <article
    class="nc-toast"
    :class="`nc-toast--${toast.tone}`"
    :role="toast.tone === 'error' ? 'alert' : 'status'"
  >
    <p>{{ toast.message }}</p>
    <button type="button" :aria-label="t('common.close')" @click="emit('close', toast.id)">
      &times;
    </button>
  </article>
</template>

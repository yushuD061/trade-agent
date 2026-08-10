<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'

const props = withDefaults(defineProps<{
  closeOnBackdrop?: boolean
  confirmLabel?: string
  modelValue: boolean
  title: string
}>(), { closeOnBackdrop: true, confirmLabel: undefined })
const emit = defineEmits<{
  cancel: []
  confirm: []
  'update:modelValue': [value: boolean]
}>()
const { t } = useI18n()
const dialog = ref<HTMLDialogElement | null>(null)
const titleId = useId()
let previouslyFocused: HTMLElement | null = null

function close(reason: 'cancel' | 'confirm') {
  if (reason === 'confirm') emit('confirm')
  else emit('cancel')
  emit('update:modelValue', false)
}

function syncDialog(open: boolean) {
  const element = dialog.value
  if (!element) return
  if (open && !element.open) {
    previouslyFocused = document.activeElement as HTMLElement | null
    element.showModal()
  } else if (!open && element.open) {
    element.close()
    previouslyFocused?.focus()
    previouslyFocused = null
  }
}

function onCancel(event: Event) {
  event.preventDefault()
  close('cancel')
}

function onBackdrop(event: MouseEvent) {
  if (props.closeOnBackdrop && event.target === dialog.value) close('cancel')
}

watch(() => props.modelValue, (open) => nextTick(() => syncDialog(open)))
onMounted(() => syncDialog(props.modelValue))
onBeforeUnmount(() => {
  if (dialog.value?.open) dialog.value.close()
  previouslyFocused?.focus()
})
</script>

<template>
  <dialog ref="dialog" class="nc-dialog" :aria-labelledby="titleId" @cancel="onCancel" @click="onBackdrop">
    <div class="nc-dialog__surface">
      <header>
        <h2 :id="titleId">{{ title }}</h2>
        <button type="button" :aria-label="t('common.close')" @click="close('cancel')">&times;</button>
      </header>
      <div class="nc-dialog__body"><slot /></div>
      <footer>
        <slot name="actions">
          <button type="button" @click="close('cancel')">{{ t('common.cancel') }}</button>
          <button type="button" class="primary" @click="close('confirm')">
            {{ confirmLabel || t('common.confirm') }}
          </button>
        </slot>
      </footer>
    </div>
  </dialog>
</template>

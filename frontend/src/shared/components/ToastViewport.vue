<script setup lang="ts">
import { useUiStore } from '../stores'
import ToastItem from './ToastItem.vue'

const ui = useUiStore()
</script>

<template>
  <Teleport to="body">
    <div class="nc-toast-viewport" aria-label="Notifications">
      <ToastItem
        v-for="toast in ui.toasts"
        :key="toast.id"
        :toast="toast"
        @close="ui.dismissToast"
      />
    </div>
  </Teleport>
</template>

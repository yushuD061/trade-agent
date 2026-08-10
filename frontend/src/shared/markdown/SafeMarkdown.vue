<script setup lang="ts">
import { computed } from 'vue'

import { renderSafeMarkdown } from './render'

const props = defineProps<{ source: string }>()
const rendered = computed(() => renderSafeMarkdown(props.source))
</script>

<template>
  <!-- This is the only shared component allowed to render HTML; output is sanitized above. -->
  <div class="nc-markdown" v-html="rendered" />
</template>

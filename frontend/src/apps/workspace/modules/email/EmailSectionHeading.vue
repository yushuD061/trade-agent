<script setup lang="ts">
import type { Component } from 'vue'

defineProps<{ icon: Component; title: string; hint: string; count: number }>()
</script>

<template>
  <header class="email-section-heading">
    <div><component :is="icon" /><span><h3>{{ title }}</h3><p>{{ hint }}</p></span></div>
    <slot><b>{{ count }}</b></slot>
  </header>
</template>

<script setup>
import { Flame, Wind } from '@lucide/vue'
import { classes } from './services/format'
defineProps({ name: String })
</script>

<template>
  <span class="event-type" :class="name">
    <component :is="name === 'fire' ? Flame : Wind" :size="18" />{{ classes[name] || name }}
  </span>
</template>

<script setup>
defineProps({ pattern: { type: String, required: true }, photo: String })
function highlight(i, pattern) {
  const x = i % 11 - 5
  const y = Math.floor(i / 11) - 5
  const r = Math.hypot(x, y)
  if (pattern === 'Scratch') return Math.abs(x + y) <= 1
  if (pattern === 'Donut') return r >= 2 && r < 3.5
  return pattern === 'Edge-Ring' ? r >= 4 : r < 2.5
}
</script>

<template>
  <img v-if="photo" class="avatar" :src="photo" alt="프로필 사진" />
  <svg v-else class="avatar" viewBox="0 0 110 110" aria-hidden="true">
    <rect v-for="i in 121" :key="i" :x="((i-1)%11)*10" :y="Math.floor((i-1)/11)*10"
      width="9" height="9" rx="2" :fill="highlight(i-1, pattern) ? '#f4f1de' : '#568bd1'" />
  </svg>
</template>

<style scoped>
.avatar { width: 5rem; aspect-ratio: 1; border-radius: 50%; background: var(--ink); border: 3px solid var(--ink); flex-shrink: 0; }
</style>

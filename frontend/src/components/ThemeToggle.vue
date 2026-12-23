<script setup>
import { inject } from 'vue'
const light = inject('lightTheme')
function toggleTheme() {
  light.value = !light.value
  const mode = light.value ? 'light' : 'dark'
  document.documentElement.dataset.theme = mode
  try {
    localStorage.setItem('fablens-theme', mode)
  } catch { /* Keep the current tab usable without storage. */ }
}
</script>

<template>
  <button class="theme-toggle" type="button" @click="toggleTheme"
    :aria-label="light ? '다크 모드로 전환' : '라이트 모드로 전환'"
    :title="light ? '다크 모드로 전환' : '라이트 모드로 전환'">
    <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true">
      <path v-if="light" d="M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10Z"/>
      <g v-else>
        <circle cx="12" cy="12" r="4"/>
        <path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>
      </g>
    </svg>
  </button>
</template>

<template>
  <RouterLink class="brand" to="/">
    <svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true">
      <circle cx="16" cy="16" r="14" fill="none" stroke="currentColor" stroke-width="2"/>
      <path v-for="i in 5" :key="i" :d="`M${4*i+4} ${i===1||i===5?10:6} V${i===1||i===5?22:26}`" transform="rotate(35 16 16)" stroke="currentColor" stroke-width="2"/>
    </svg>FabLens</RouterLink>
</template>

<script setup>
import BrandLink from './BrandLink.vue'
import ThemeToggle from './ThemeToggle.vue'
</script>

<template>
  <main class="auth-page">
    <div class="auth-panel">
      <div class="auth-tools">
        <BrandLink aria-label="FabLens 홈으로" />
        <ThemeToggle />
      </div>
      <slot />
    </div>
  </main>
</template>

<style scoped>
.auth-page {
  min-height: 100vh;
  min-height: 100dvh;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  place-items: center;
  padding: clamp(1rem, 4vw, 3rem);
  background: var(--page);
}
.auth-panel {
  width: min(100%, 32rem);
  padding: clamp(1.15rem, 4vw, 2.75rem);
  background: var(--surface);
  border-radius: 1rem;
  box-shadow: 0 20px 65px #01081b24, 0 0 0 1px var(--line);
}
.auth-panel:has(#signup-title) { width: min(100%, 42rem); }
.auth-tools { display:flex; align-items:center; justify-content:space-between; margin-bottom:1.75rem; }
.auth-tools :deep(.brand) { display:flex; align-items:center; gap:.65rem; font:700 1.7rem var(--font-display); letter-spacing:-.04em; }
.auth-tools :deep(.brand svg), .auth-tools :deep(.theme-toggle) { color:var(--accent); }
.auth-tools :deep(.theme-toggle) { margin:0; border-color:var(--field-line); }
.auth-tools :deep(.theme-toggle:hover) { background:var(--tint); }
.auth-panel :deep(.member-panel) { border:none; padding:0; max-width:none; background:none; }
.auth-panel :deep(.member-panel h1) { font-size:2rem; }
.auth-panel :deep(.member-form > input) { min-height:3rem; }
.auth-panel :deep(button[type=submit]) {
  width:100%; min-height:3.2rem; font-weight:700;
  color:var(--on-accent); background:var(--accent); border:0; border-radius:.5rem;
}
.auth-panel :deep(.member-link) { margin:1.5rem 0 0; text-align:center; color:var(--subtle); }
.auth-panel :deep(.member-link a) { color:var(--accent); margin-left:.5rem; }
</style>

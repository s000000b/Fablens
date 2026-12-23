<script setup>
import { inject, provide, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import BrandLink from './components/BrandLink.vue'
import ThemeToggle from './components/ThemeToggle.vue'
import AuthLayout from './components/AuthLayout.vue'
import { accountApi } from './api/accounts.js'
import { apiKey } from './api/client.js'
import { useAuthStore } from './stores/auth.js'

const auth = useAuthStore()
const router = useRouter()
const open = ref(false)
const light = ref(document.documentElement.dataset.theme === 'light')
provide('lightTheme', light)
watch(router.currentRoute, () => { open.value = false })
const accounts = accountApi(inject(apiKey))
const loggingOut = ref(false)
const logoutNotice = ref('')

async function logout() {
  if (loggingOut.value) return
  loggingOut.value = true
  logoutNotice.value = ''
  const session = auth.sessionId
  try {
    await accounts.logout()
  } catch {
    logoutNotice.value = '이 화면에서는 로그아웃했습니다. 서버의 토큰 폐기는 확인하지 못했습니다.'
  } finally {
    if (auth.sessionId === session) auth.clearSession()
    if (!auth.isAuthenticated) await router.replace({ name: 'login' })
    loggingOut.value = false
  }
}
</script>

<template>
  <AuthLayout v-if="$route.name === 'login' || $route.name === 'signup'">
    <p v-if="logoutNotice && !auth.isAuthenticated" class="form-error" role="status">{{ logoutNotice }}</p>
    <RouterView />
  </AuthLayout>
  <template v-else>
    <header class="site-header">
      <nav class="container site-nav" aria-label="주 메뉴" @keydown.esc="open = false">
        <BrandLink @click="open = false" />
        <button class="menu-toggle" :aria-expanded="open" aria-controls="menu" @click="open = !open">{{ open ? '닫기 ×' : '메뉴 ☰' }}</button>
        <div id="menu" class="nav-links" :class="{ open }" @click="open = false">
          <RouterLink to="/guide">이용 가이드</RouterLink>
          <RouterLink to="/dashboard">수율 대시보드</RouterLink>
          <RouterLink to="/wafers">웨이퍼 분석</RouterLink>
          <RouterLink to="/analytics/secom">공정 분석</RouterLink>
          <RouterLink to="/reports">사례 게시판</RouterLink>
          <span class="spacer"></span>
          <template v-if="auth.user">
            <RouterLink :to="{ name: 'profile', params: { username: auth.user.username } }">내 프로필</RouterLink>
            <button type="button" class="nav-action" :disabled="loggingOut" @click="logout">
              {{ loggingOut ? '로그아웃 중…' : '로그아웃' }}
            </button>
          </template>
          <template v-else>
            <RouterLink to="/login" @click="logoutNotice = ''">로그인</RouterLink>
            <RouterLink class="join" to="/signup">시작하기 ↗</RouterLink>
          </template>
        </div>
        <ThemeToggle />
      </nav>
    </header>
    <main :class="$route.path === '/' ? 'landing' : 'container content'">
      <RouterView />
    </main>
  </template>
</template>

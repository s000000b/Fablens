<script setup>
import { inject, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { accountApi, accountError } from '../api/accounts.js'
import { apiKey } from '../api/client.js'
import { useAuthStore } from '../stores/auth.js'

const route = useRoute()
const router = useRouter()
const accounts = accountApi(inject(apiKey))
const auth = useAuthStore()
const savedKey = 'fablens-saved-username'
let saved = ''
try {
  saved = localStorage.getItem(savedKey) || ''
} catch { /* Storage may be disabled. */ }
const joined = typeof route.query.joined === 'string'
const remember = ref(!joined && !!saved)
function saveUsername(username) {
  try {
    if (username) localStorage.setItem(savedKey, username)
    else localStorage.removeItem(savedKey)
  } catch { /* Login is still available without storage. */ }
}
const form = reactive({
  username: joined ? route.query.joined : saved,
  password: '',
})
const submitting = ref(false)
const message = ref('')

function destination() {
  const redirect = route.query.redirect
  if (typeof redirect === 'string' && redirect.startsWith('/') &&
      !redirect.startsWith('//') && !redirect.includes('\\')) {
    const target = router.resolve(redirect)
    if (target.matched.length && target.name !== 'login' && target.name !== 'signup') {
      return target.fullPath
    }
  }
  return { name: 'profile', params: { username: auth.user.username } }
}

async function submit() {
  if (submitting.value) return
  submitting.value = true
  message.value = ''
  let attempt
  try {
    const { data } = await accounts.login(form)
    auth.startSession(data)
    attempt = auth.sessionId
    const profile = await accounts.me()
    if (auth.sessionId !== attempt) return
    auth.user = profile.data
    saveUsername(remember.value ? auth.user.username : '')
    await router.replace(destination())
  } catch (error) {
    if (attempt === auth.sessionId) auth.clearSession()
    message.value = error.response?.status === 401
      ? '아이디 또는 비밀번호를 확인해 주세요.'
      : accountError(error, '로그인하지 못했습니다. 다시 시도해 주세요.')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <section class="member-panel" aria-labelledby="login-title">
    <h1 id="login-title">로그인</h1>
    <p v-if="typeof route.query.joined === 'string'" class="form-notice" role="status">
      회원가입이 완료되었습니다. 로그인해 주세요.
    </p>
    <form class="member-form" @submit.prevent="submit">
      <label for="login-username">아이디</label>
      <input id="login-username" v-model.trim="form.username" placeholder="아이디를 입력해 주세요" autocomplete="username" required />
      <label for="login-password">비밀번호</label>
      <input id="login-password" v-model="form.password" type="password" placeholder="비밀번호를 입력해 주세요" autocomplete="current-password" required />
      <label class="step-option">
        <input v-model="remember" type="checkbox" @change="!remember && saveUsername('')" />
        이 기기에 아이디 저장
      </label>
      <p v-if="message" class="form-error" role="alert">{{ message }}</p>
      <button type="submit" :disabled="submitting">{{ submitting ? '로그인 중…' : '로그인' }}</button>
    </form>
    <p class="member-link">계정이 없나요? <RouterLink :to="{ name: 'signup', query: { redirect: route.query.redirect } }">회원가입</RouterLink></p>
  </section>
</template>

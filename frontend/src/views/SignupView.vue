<script setup>
import { inject, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { apiKey } from '../api/client.js'
import { accountApi, accountError, profileFields } from '../api/accounts.js'
import ProfileFields from '../components/ProfileFields.vue'

const accounts = accountApi(inject(apiKey))
const router = useRouter()
const route = useRoute()
const form = ref({ username: '', password: '', ...profileFields() })
const steps = ref([])
const loadingSteps = ref(true)
const stepsFailed = ref(false)
const submitting = ref(false)
const processing = ref(false)
const message = ref('')
const stepRequest = new AbortController()

onMounted(async () => {
  try {
    steps.value = (await accounts.steps(stepRequest.signal)).data
  } catch {
    if (!stepRequest.signal.aborted) stepsFailed.value = true
  } finally {
    loadingSteps.value = false
  }
})
onUnmounted(() => stepRequest.abort())

async function submit() {
  if (submitting.value || processing.value) return
  submitting.value = true
  message.value = ''
  try {
    const { data } = await accounts.signup({ ...form.value, username: form.value.username.trim() })
    await router.replace({ name: 'login', query: { joined: data.username, redirect: route.query.redirect } })
  } catch (error) {
    message.value = accountError(error, '회원가입에 실패했습니다. 다시 시도해 주세요.')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <section class="member-panel" aria-labelledby="signup-title">
    <h1 id="signup-title">회원가입</h1>
    <form class="member-form" @submit.prevent="submit">
      <label for="signup-username">아이디</label>
      <input id="signup-username" v-model.trim="form.username" autocomplete="username" placeholder="사용할 아이디를 입력해 주세요" maxlength="150" required />

      <label for="signup-password">비밀번호</label>
      <input id="signup-password" v-model="form.password" type="password" placeholder="비밀번호를 입력해 주세요" autocomplete="new-password" required />

      <ProfileFields v-model="form" v-model:processing="processing" :steps="steps" :busy="loadingSteps" :unavailable="stepsFailed" />
      <p v-if="message" class="form-error" role="alert">{{ message }}</p>
      <button type="submit" :disabled="submitting || processing">{{ submitting ? '가입 중…' : '가입' }}</button>
    </form>
    <p class="member-link">이미 계정이 있나요? <RouterLink :to="{ name: 'login', query: { redirect: route.query.redirect } }">로그인</RouterLink></p>
  </section>
</template>

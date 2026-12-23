<script setup>
import { inject, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import { apiKey } from '../api/client.js'
import { useAuthStore } from '../stores/auth.js'

const props = defineProps({ waferId: { type: Number, required: true } })
const api = inject(apiKey)
const route = useRoute()
const auth = useAuthStore()
const report = ref(null)
const loading = ref(false)
const submitting = ref(false)
const loadError = ref(false)
const generationError = ref('')
const reload = ref(0)
const confidence = { low: '낮음', medium: '중간', high: '높음' }
let activeRequest

watch([() => props.waferId, () => auth.sessionId, reload], async ([id], _, onCleanup) => {
  const request = new AbortController()
  activeRequest = request
  onCleanup(() => request.abort())
  report.value = null
  loading.value = false
  submitting.value = false
  loadError.value = false
  generationError.value = ''
  if (!auth.isAuthenticated) return

  loading.value = true
  try {
    const { data } = await api.get(`/wafers/${id}/ai-reports/`, { signal: request.signal })
    if (!request.signal.aborted) report.value = data
  } catch (error) {
    if (!request.signal.aborted && error.response?.status !== 404) loadError.value = true
  } finally {
    if (!request.signal.aborted) loading.value = false
  }
}, { immediate: true })

async function generate(regenerate) {
  if (!auth.isAuthenticated || loading.value || submitting.value) return
  const { signal } = activeRequest
  submitting.value = true
  generationError.value = ''
  try {
    const { data } = await api.post(`/wafers/${props.waferId}/ai-reports/`, { regenerate }, {
      signal,
      timeout: 70000,
    })
    if (!signal.aborted) report.value = data
  } catch (error) {
    if (signal.aborted) return
    generationError.value = error.response?.status === 429
      ? '오늘의 AI 호출 한도에 도달했습니다.'
      : 'AI 가설을 생성하지 못했습니다. 잠시 후 다시 시도해 주세요.'
  } finally {
    if (!signal.aborted) submitting.value = false
  }
}
</script>

<template>
  <section class="analytics-card">
    <h2>AI 원인 가설</h2>
    <p v-if="!auth.isAuthenticated">
      <RouterLink :to="{ name: 'login', query: { redirect: route.fullPath } }">로그인 후 이용</RouterLink>
    </p>
    <p v-else-if="loading" role="status">기존 가설을 불러오는 중입니다.</p>
    <template v-else-if="loadError">
      <p class="form-error" role="alert">기존 가설을 불러오지 못했습니다.</p>
      <button class="nav-action" type="button" @click="reload += 1">다시 시도</button>
    </template>
    <template v-else>
      <template v-if="report">
        <p v-if="report.notice" :class="report.is_mock ? 'form-notice' : 'muted'">{{ report.notice }}</p>
        <p v-if="report.cached" class="muted">저장된 가설</p>
        <p>{{ report.output?.pattern_summary }}</p>
        <ul v-if="report.output?.hypotheses?.length" class="wafer-case-list">
          <li v-for="(hypothesis, index) in report.output.hypotheses" :key="index">
            <strong>{{ hypothesis.process_step }}</strong>
            <span v-if="confidence[hypothesis.confidence]" class="muted"> · 확신도 {{ confidence[hypothesis.confidence] }}</span>
            <p>{{ hypothesis.reason }}</p>
            <ul v-if="hypothesis.evidence?.length">
              <li v-for="(item, row) in hypothesis.evidence" :key="row">{{ item }}</li>
            </ul>
          </li>
        </ul>
        <template v-if="report.output?.next_checks?.length">
          <h3>추가 확인 항목</h3>
          <ul><li v-for="(item, index) in report.output.next_checks" :key="index">{{ item }}</li></ul>
        </template>
      </template>
      <p v-else class="muted">아직 생성된 가설이 없습니다.</p>
      <p v-if="generationError" class="form-error" role="alert">{{ generationError }}</p>
      <button class="nav-action" type="button" :disabled="submitting" @click="generate(Boolean(report))">
        {{ submitting ? '생성 중…' : report ? '가설 다시 생성' : '가설 생성' }}
      </button>
    </template>
  </section>
</template>

<script setup>
// 사례 게시판 (WBS 3.7, FR-14·FR-17) + 맞춤 사례 추천 (FR-10)
import { computed, inject, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { apiKey } from '../api/client.js'
import { useAuthStore } from '../stores/auth.js'
import { authorName, formatDate, PATTERNS } from '../utils/reportFormat.js'
import { formatCount, formatPattern } from '../utils/waferFormat.js'

const api = inject(apiKey)
const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const draft = reactive({ search: '', pattern: '', step: '' })
const steps = ref([])
const results = ref([])
const count = ref(0)
const hasPrevious = ref(false)
const hasNext = ref(false)
const loading = ref(true)
const error = ref('')
const reload = ref(0)
const picks = ref([])
const picksFailed = ref(false)

const scalar = (v) => (typeof v === 'string' ? v : '')
const positiveId = (v) => (/^[1-9][0-9]*$/.test(scalar(v)) ? v : '')
const stepName = (id) => steps.value.find((s) => s.id === id)?.name ?? ''

const query = computed(() => {
  const { search, failure_type, step, page } = route.query
  const filters = {}
  if (scalar(search).trim()) filters.search = scalar(search).trim()
  if (PATTERNS.includes(failure_type)) filters.failure_type = failure_type
  if (positiveId(step)) filters.step = step
  if (positiveId(page) && page !== '1') filters.page = page
  return filters
})
const page = computed(() => Number(query.value.page || 1))

watch(query, (f) => {
  Object.assign(draft, { search: f.search || '', pattern: f.failure_type || '', step: f.step || '' })
}, { immediate: true })

// 공정 단계 이름 (목록 응답은 process_step 을 id 로 준다)
api.get('/process-steps/', { skipAuth: true }).then(({ data }) => { steps.value = data }).catch(() => {})

watch([query, reload], async ([filters], _, onCleanup) => {
  const request = new AbortController()
  onCleanup(() => request.abort())
  error.value = ''
  loading.value = true
  try {
    const { data } = await api.get('/reports/', { params: filters, signal: request.signal, skipAuth: true })
    if (request.signal.aborted) return
    results.value = data.results ?? data
    count.value = data.count ?? results.value.length
    hasPrevious.value = Boolean(data.previous)
    hasNext.value = Boolean(data.next)
  } catch (cause) {
    if (request.signal.aborted) return
    if (cause.response?.status === 404 && filters.page) {
      const { page: _p, ...first } = filters
      await router.replace({ name: 'reports', query: first })
    } else {
      error.value = '사례 목록을 불러오지 못했습니다.'
    }
  } finally {
    if (!request.signal.aborted) loading.value = false
  }
}, { immediate: true })

// 맞춤 추천: 로그인하면 관심 공정·활동 이력 반영, 아니면 인기순
watch(() => auth.sessionId, async (_, __, onCleanup) => {
  const request = new AbortController()
  onCleanup(() => request.abort())
  picksFailed.value = false
  try {
    const { data } = await api.get('/recommendations/reports/', {
      params: { limit: 3 }, signal: request.signal, skipAuth: !auth.isAuthenticated,
    })
    if (!request.signal.aborted) picks.value = data.results ?? []
  } catch {
    if (!request.signal.aborted) picksFailed.value = true
  }
}, { immediate: true })

function submit() {
  const filters = {}
  if (draft.search.trim()) filters.search = draft.search.trim()
  if (draft.pattern) filters.failure_type = draft.pattern
  if (draft.step) filters.step = draft.step
  router.push({ name: 'reports', query: filters })
}
function reset() {
  Object.assign(draft, { search: '', pattern: '', step: '' })
  router.push({ name: 'reports' })
}
function pageLink(n) {
  return { name: 'reports', query: { ...query.value, page: n > 1 ? String(n) : undefined } }
}
</script>

<template>
  <section class="analytics-page" aria-labelledby="reports-title">
    <div class="report-head">
      <h1 id="reports-title">불량 분석 사례</h1>
      <RouterLink v-if="auth.isAuthenticated" class="nav-action report-write" :to="{ name: 'report-new' }">사례 작성</RouterLink>
      <RouterLink v-else :to="{ name: 'login', query: { redirect: '/reports/new' } }">로그인 후 사례 작성</RouterLink>
    </div>

    <section v-if="picks.length || picksFailed" class="analytics-card">
      <h2>{{ auth.isAuthenticated ? '나를 위한 추천 사례' : '인기 사례' }}</h2>
      <p v-if="picksFailed" class="muted">추천을 불러오지 못했습니다.</p>
      <ul v-else class="wafer-case-list">
        <li v-for="item in picks" :key="item.id">
          <RouterLink :to="{ name: 'report-detail', params: { id: item.id } }">{{ item.title }}</RouterLink>
          <span class="muted"> · {{ formatPattern(item.failure_type) }}</span>
          <p class="muted">{{ item.reasons?.join(' · ') }}</p>
        </li>
      </ul>
    </section>

    <form class="analytics-card wafer-filters" role="search" @submit.prevent="submit">
      <label>검색
        <input v-model="draft.search" type="search" placeholder="제목·본문 검색" />
      </label>
      <label>불량 패턴
        <select v-model="draft.pattern">
          <option value="">전체</option>
          <option v-for="p in PATTERNS" :key="p" :value="p">{{ formatPattern(p) }}</option>
        </select>
      </label>
      <label>의심 공정
        <select v-model="draft.step">
          <option value="">전체</option>
          <option v-for="s in steps" :key="s.id" :value="String(s.id)">{{ s.name }}</option>
        </select>
      </label>
      <div class="wafer-filter-actions">
        <button class="nav-action" type="submit">검색</button>
        <button class="nav-action" type="button" @click="reset">초기화</button>
      </div>
    </form>

    <p v-if="loading" role="status">사례를 불러오는 중입니다.</p>
    <div v-else-if="error">
      <p class="form-error" role="alert">{{ error }}</p>
      <button class="nav-action" type="button" @click="reload += 1">다시 시도</button>
    </div>
    <p v-else-if="!results.length" class="muted">조건에 맞는 사례가 없습니다.</p>
    <template v-else>
      <p class="wafer-result-count">사례 {{ formatCount(count) }}건</p>
      <ul class="report-list">
        <li v-for="r in results" :key="r.id" class="analytics-card">
          <RouterLink class="report-title" :to="{ name: 'report-detail', params: { id: r.id } }">{{ r.title }}</RouterLink>
          <p class="report-meta">
            <span class="report-tag">{{ formatPattern(r.failure_type) }}</span>
            <span v-if="stepName(r.process_step)" class="report-tag">{{ stepName(r.process_step) }}</span>
            <span>{{ authorName(r.author) }}</span>
            <span>좋아요 {{ r.like_count ?? 0 }}</span>
            <span>{{ formatDate(r.created_at) }}</span>
          </p>
        </li>
      </ul>
      <nav v-if="hasPrevious || hasNext" class="wafer-pagination" aria-label="사례 목록 페이지">
        <RouterLink v-if="hasPrevious" :to="pageLink(page - 1)">이전</RouterLink>
        <span aria-current="page">{{ page }} 페이지</span>
        <RouterLink v-if="hasNext" :to="pageLink(page + 1)">다음</RouterLink>
      </nav>
    </template>
  </section>
</template>

<style scoped>
.report-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0.75rem; }
.report-write { text-decoration: none; }
.report-list { display: grid; gap: 0.6rem; padding: 0; margin: 0; list-style: none; }
.report-title { font-weight: 700; font-size: 1.05rem; color: var(--link-text); }
.report-meta { display: flex; flex-wrap: wrap; gap: 0.4rem 0.9rem; margin: 0.35rem 0 0; color: var(--subtle); font-size: 1rem; }
.report-tag { padding: 0 0.5rem; border-radius: 999px; background: var(--tint); color: var(--link-text); }
</style>

<script setup>
import { computed, inject, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { apiKey } from '../api/client.js'
import WaferCard from '../components/WaferCard.vue'
import { formatCount, formatPattern } from '../utils/waferFormat.js'

const patternOptions = ['Center', 'Donut', 'Edge-Loc', 'Edge-Ring', 'Loc', 'Near-full', 'Random', 'Scratch', 'none']
const orderingOptions = [
  { value: 'id', label: '번호순' },
  { value: 'yield_rate', label: '수율 낮은 순' },
  { value: '-yield_rate', label: '수율 높은 순' },
  { value: '-defect_count', label: '불량 다이 많은 순' },
]
const api = inject(apiKey)
const route = useRoute()
const router = useRouter()
const draft = reactive({ pattern: '', lot: '', min: '', max: '', order: 'id' })
const lots = ref([])
const lotError = ref(false)
const lotAttempt = ref(0)
const results = ref([])
const count = ref(0)
const hasPrevious = ref(false)
const hasNext = ref(false)
const loading = ref(true)
const error = ref('')
const validation = ref('')
const reload = ref(0)

const scalar = (value) => typeof value === 'string' ? value : ''
const positiveId = (value) => /^[1-9][0-9]*$/.test(scalar(value)) ? value : ''
function yieldFraction(value) {
  const raw = scalar(value)
  const parsed = Number(raw)
  return raw && Number.isFinite(parsed) && parsed >= 0 && parsed <= 1 ? raw : ''
}

const query = computed(() => {
  const { failure_type, lot, yield_min, yield_max, ordering, page } = route.query
  const filters = {}
  const min = yieldFraction(yield_min)
  const max = yieldFraction(yield_max)
  if (patternOptions.includes(failure_type)) filters.failure_type = failure_type
  if (positiveId(lot)) filters.lot = lot
  if (min !== '') filters.yield_min = min
  if (max !== '') filters.yield_max = max
  if (orderingOptions.some((option) => option.value === ordering) && ordering !== 'id') filters.ordering = ordering
  const currentPage = positiveId(page)
  if (currentPage && Number.isSafeInteger(Number(currentPage)) && currentPage !== '1') filters.page = currentPage
  return filters
})
const page = computed(() => Number(query.value.page || 1))

function displayPercentage(fraction) {
  return fraction === undefined ? '' : Number((Number(fraction) * 100).toFixed(8)).toString()
}

watch(query, (filters) => {
  Object.assign(draft, {
    pattern: filters.failure_type || '',
    lot: filters.lot || '',
    min: displayPercentage(filters.yield_min),
    max: displayPercentage(filters.yield_max),
    order: filters.ordering || 'id',
  })
  validation.value = ''
}, { immediate: true })

watch(lotAttempt, async (_, __, onCleanup) => {
  const request = new AbortController()
  onCleanup(() => request.abort())
  lotError.value = false
  const items = []
  let nextPage = 1
  try {
    while (nextPage) {
      const { data } = await api.get('/lots/', {
        params: { page: nextPage, ordering: 'lot_name' },
        signal: request.signal,
        skipAuth: true,
      })
      items.push(...data.results)
      nextPage = data.next ? nextPage + 1 : 0
    }
    if (!request.signal.aborted) lots.value = items
  } catch {
    if (!request.signal.aborted) lotError.value = true
  }
}, { immediate: true })

watch([query, reload], async ([filters], _, onCleanup) => {
  const request = new AbortController()
  onCleanup(() => request.abort())
  error.value = ''
  loading.value = true
  if (filters.yield_min !== undefined && filters.yield_max !== undefined &&
      Number(filters.yield_min) > Number(filters.yield_max)) {
    error.value = '최소 수율은 최대 수율보다 클 수 없습니다.'
    loading.value = false
    return
  }
  try {
    const { data } = await api.get('/wafers/', {
      params: { ...filters, with_map: true },
      signal: request.signal,
      skipAuth: true,
    })
    if (request.signal.aborted) return
    results.value = data.results
    count.value = data.count
    hasPrevious.value = Boolean(data.previous)
    hasNext.value = Boolean(data.next)
  } catch (cause) {
    if (request.signal.aborted) return
    if (cause.response?.status === 404 && filters.page) {
      const { page, ...firstPage } = filters
      await router.replace({ name: 'wafers', query: firstPage })
    } else {
      error.value = '웨이퍼 목록을 불러오지 못했습니다.'
    }
  } finally {
    if (!request.signal.aborted) loading.value = false
  }
}, { immediate: true })

function submit() {
  const min = draft.min === '' ? null : Number(draft.min)
  const max = draft.max === '' ? null : Number(draft.max)
  if ([min, max].some((value) => value !== null && (!Number.isFinite(value) || value < 0 || value > 100))) {
    validation.value = '수율은 0%부터 100% 사이로 입력해 주세요.'
    return
  }
  if (min !== null && max !== null && min > max) {
    validation.value = '최소 수율은 최대 수율보다 클 수 없습니다.'
    return
  }
  validation.value = ''
  const filters = {}
  if (draft.pattern) filters.failure_type = draft.pattern
  if (draft.lot) filters.lot = draft.lot
  if (min !== null) filters.yield_min = String(min / 100)
  if (max !== null) filters.yield_max = String(max / 100)
  if (draft.order !== 'id') filters.ordering = draft.order
  router.push({ name: 'wafers', query: filters })
}

function reset() {
  Object.assign(draft, { pattern: '', lot: '', min: '', max: '', order: 'id' })
  validation.value = ''
  router.push({ name: 'wafers' })
}

function pageLink(number) {
  return { name: 'wafers', query: { ...query.value, page: number > 1 ? String(number) : undefined } }
}
</script>

<template>
  <section class="analytics-page" aria-labelledby="wafers-title">
    <h1 id="wafers-title">웨이퍼 탐색</h1>
    <form class="analytics-card wafer-filters" @submit.prevent="submit">
      <label>불량 패턴
        <select v-model="draft.pattern">
          <option value="">전체</option>
          <option v-for="pattern in patternOptions" :key="pattern" :value="pattern">{{ formatPattern(pattern) }}</option>
        </select>
      </label>
      <label>로트
        <select v-model="draft.lot">
          <option value="">전체</option>
          <option v-if="draft.lot && !lots.some((lot) => String(lot.id) === draft.lot)" :value="draft.lot">로트 #{{ draft.lot }}</option>
          <option v-for="lot in lots" :key="lot.id" :value="String(lot.id)">{{ lot.lot_name }}</option>
        </select>
      </label>
      <div class="yield-filter" role="group" aria-labelledby="yield-label">
        <span id="yield-label">수율 범위 (%)</span>
        <div class="yield-range">
          <input v-model="draft.min" aria-label="최소 수율 (%)" placeholder="최소" type="number" min="0" max="100" step="any" />
          <span aria-hidden="true">–</span>
          <input v-model="draft.max" aria-label="최대 수율 (%)" placeholder="최대" type="number" min="0" max="100" step="any" />
        </div>
      </div>
      <label>정렬
        <select v-model="draft.order">
          <option v-for="option in orderingOptions" :key="option.value" :value="option.value">{{ option.label }}</option>
        </select>
      </label>
      <div class="wafer-filter-actions">
        <button type="submit">
          <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M2 5h4m4 0h8M2 15h9m4 0h3"/><circle cx="8" cy="5" r="2"/><circle cx="13" cy="15" r="2"/></svg>
          필터 적용
        </button>
        <button type="button" @click="reset">
          <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3 3v5h5M3 8a7 7 0 1 1 .6 5"/></svg>
          초기화
        </button>
      </div>
      <p v-if="validation" class="form-error" role="alert">{{ validation }}</p>
      <p v-if="lotError" class="muted">
        로트 목록을 불러오지 못했습니다.
        <button class="nav-action" type="button" @click="lotAttempt += 1">로트 다시 불러오기</button>
      </p>
    </form>
    <p v-if="loading" role="status">웨이퍼를 불러오는 중입니다.</p>
    <div v-else-if="error">
      <p class="form-error" role="alert">{{ error }}</p>
      <button class="nav-action" type="button" @click="reload += 1">다시 시도</button>
    </div>
    <p v-else-if="!results.length" class="muted">조건에 맞는 웨이퍼가 없습니다.</p>
    <template v-else>
      <p class="wafer-result-count">웨이퍼 {{ formatCount(count) }}장</p>
      <ul class="lot-wafer-grid">
        <li v-for="wafer in results" :key="wafer.id"><WaferCard :wafer="wafer" /></li>
      </ul>
      <nav v-if="hasPrevious || hasNext" class="wafer-pagination" aria-label="웨이퍼 목록 페이지">
        <RouterLink v-if="hasPrevious" :to="pageLink(page - 1)">이전</RouterLink>
        <span aria-current="page">{{ page }} 페이지</span>
        <RouterLink v-if="hasNext" :to="pageLink(page + 1)">다음</RouterLink>
      </nav>
    </template>
  </section>
</template>

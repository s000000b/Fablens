<script setup>
import { computed, inject, ref, watch } from 'vue'

import { apiKey } from '../api/client.js'
import WaferBarChart from '../components/WaferBarChart.vue'
import WaferMapCanvas from '../components/WaferMapCanvas.vue'
import { formatCount, formatPattern, formatYield } from '../utils/waferFormat.js'

const props = defineProps({ id: { type: String, required: true } })
const api = inject(apiKey)
const lot = ref(null)
const loading = ref(true)
const problem = ref('')
const retryable = ref(false)
const reload = ref(0)

const composition = computed(() => {
  const patterns = Object.entries(lot.value?.pattern_counts ?? {})
  const total = patterns.reduce((sum, [, count]) => sum + count, 0)
  if (total === 0) return []
  return patterns.sort((a, b) => b[1] - a[1]).map(([pattern, count]) => ({
    label: formatPattern(pattern),
    value: count / total,
  }))
})

watch([() => props.id, reload], async ([id], _, onCleanup) => {
  const request = new AbortController()
  onCleanup(() => request.abort())
  lot.value = null
  loading.value = true
  problem.value = ''
  retryable.value = false
  try {
    if (!/^[1-9][0-9]*$/.test(id)) {
      problem.value = '유효한 로트 번호를 입력해 주세요.'
      return
    }
    const { data } = await api.get(`/lots/${id}/`, { signal: request.signal, skipAuth: true })
    if (!request.signal.aborted) lot.value = data
  } catch (error) {
    if (request.signal.aborted) return
    retryable.value = error.response?.status !== 404
    problem.value = retryable.value ? '로트를 불러오지 못했습니다.' : '해당 로트를 찾을 수 없습니다.'
  } finally {
    if (!request.signal.aborted) loading.value = false
  }
}, { immediate: true })
</script>

<template>
  <section class="analytics-page" aria-labelledby="lot-title">
    <RouterLink class="analytics-back" :to="{ name: 'dashboard' }">← 수율 대시보드</RouterLink>
    <h1 id="lot-title">{{ lot ? '로트 ' + lot.lot_name : '로트 상세' }}</h1>
    <p v-if="loading" role="status">로트를 불러오는 중입니다.</p>
    <template v-else-if="problem">
      <p class="form-error" role="alert">{{ problem }}</p>
      <button v-if="retryable" class="nav-action" type="button" @click="reload += 1">다시 시도</button>
    </template>
    <template v-else-if="lot">
      <dl class="analytics-metrics">
        <div><dt>평균 수율</dt><dd>{{ lot.wafer_count ? formatYield(lot.avg_yield) : '—' }}</dd></div>
        <div><dt>웨이퍼</dt><dd>{{ formatCount(lot.wafer_count) }}</dd></div>
      </dl>
      <WaferBarChart title="불량 패턴 구성비" :points="composition" horizontal fraction />
      <section class="analytics-card">
        <h2>로트 내 웨이퍼</h2>
        <p v-if="!lot.wafers?.length" class="muted">이 로트에 등록된 웨이퍼가 없습니다.</p>
        <ul v-else class="lot-wafer-grid">
          <li v-for="wafer in lot.wafers" :key="wafer.id">
            <RouterLink class="lot-wafer" :to="{ name: 'wafer-detail', params: { id: wafer.id } }">
              <div class="lot-thumbnail">
                <WaferMapCanvas :map-data="wafer.map_data ?? []" :width="wafer.width" :height="wafer.height" compact />
              </div>
              <strong>웨이퍼 #{{ wafer.wafer_index }}</strong>
              <span>{{ formatPattern(wafer.failure_type) }}</span>
              <span>수율 {{ formatYield(wafer.yield_rate) }}</span>
            </RouterLink>
          </li>
        </ul>
      </section>
    </template>
  </section>
</template>

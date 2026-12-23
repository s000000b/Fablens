<script setup>
import { computed, inject, ref, watch } from 'vue'

import { apiKey } from '../api/client.js'
import WaferBarChart from '../components/WaferBarChart.vue'
import { formatCount, formatPattern, formatYield } from '../utils/waferFormat.js'

const api = inject(apiKey)
const summary = ref(null)
const loading = ref(true)
const failed = ref(false)
const reload = ref(0)

const patterns = computed(() => (summary.value?.patterns ?? []).map(({ failure_type, count }) => ({
  label: formatPattern(failure_type),
  value: count,
})))

const histogram = computed(() => summary.value?.wafer_count
  ? (summary.value.yield_histogram ?? []).map(({ range: [min, max], count }) => ({
      label: `${formatYield(min)}–${formatYield(max)}`,
      value: count,
    }))
  : [])

watch(reload, async (_, __, onCleanup) => {
  const request = new AbortController()
  onCleanup(() => request.abort())
  failed.value = false
  loading.value = true
  try {
    const { data } = await api.get('/dashboard/summary/', { signal: request.signal, skipAuth: true })
    if (!request.signal.aborted) summary.value = data
  } catch {
    if (!request.signal.aborted) failed.value = true
  } finally {
    if (!request.signal.aborted) loading.value = false
  }
}, { immediate: true })
</script>

<template>
  <section class="analytics-page" aria-labelledby="dashboard-title">
    <h1 id="dashboard-title">수율 대시보드</h1>
    <p v-if="loading" role="status">수율을 집계하는 중입니다.</p>
    <template v-else-if="failed">
      <p class="form-error" role="alert">수율 데이터를 불러오지 못했습니다.</p>
      <button class="nav-action" type="button" @click="reload += 1">다시 시도</button>
    </template>
    <template v-else-if="summary">
      <dl class="analytics-metrics">
        <div><dt>평균 수율</dt><dd>{{ summary.wafer_count ? formatYield(summary.avg_yield) : '—' }}</dd></div>
        <div><dt>웨이퍼</dt><dd>{{ formatCount(summary.wafer_count) }}</dd></div>
        <div><dt>로트</dt><dd>{{ formatCount(summary.lot_count) }}</dd></div>
        <div><dt>불량 패턴이 분류된 웨이퍼</dt><dd>{{ formatCount(summary.defect_wafer_count) }}</dd></div>
      </dl>
      <div class="analytics-charts">
        <WaferBarChart title="패턴별 웨이퍼" :points="patterns" horizontal />
        <WaferBarChart title="수율 분포" :points="histogram" secondary />
      </div>
      <section class="analytics-card">
        <h2>수율 하위 로트 Top 10</h2>
        <p v-if="!summary.worst_lots?.length" class="muted">등록된 로트가 없습니다.</p>
        <table v-else class="analytics-table">
          <thead><tr><th scope="col">로트</th><th scope="col">웨이퍼 수</th><th scope="col">평균 수율</th></tr></thead>
          <tbody>
            <tr v-for="lot in summary.worst_lots" :key="lot.id">
              <th scope="row"><RouterLink :to="{ name: 'lot-detail', params: { id: lot.id } }">{{ lot.lot_name }}</RouterLink></th>
              <td>{{ formatCount(lot.wafer_count) }}</td>
              <td>{{ formatYield(lot.avg_yield) }}</td>
            </tr>
          </tbody>
        </table>
      </section>
    </template>
  </section>
</template>

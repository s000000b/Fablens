<script setup>
import { computed, inject, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import { apiKey } from '../api/client.js'
import AiReportPanel from '../components/AiReportPanel.vue'
import WaferMapCanvas from '../components/WaferMapCanvas.vue'
import WaferRelatedPanels from '../components/WaferRelatedPanels.vue'
import { useAuthStore } from '../stores/auth.js'
import { formatPattern, formatYield } from '../utils/waferFormat.js'

const props = defineProps({ id: { type: String, required: true } })
const api = inject(apiKey)
const auth = useAuthStore()
const route = useRoute()
const wafer = ref(null)
const loading = ref(true)
const problem = ref('')
const reload = ref(0)
const showDensity = ref(false)
const bookmarkBusy = ref(false)
const bookmarkError = ref(false)
let activeRequest

const rings = ['중심', '안쪽', '중간', '바깥', '가장자리']
// 패턴별 한 줄 설명 (원인이 아니라 모양 설명)
const patternNotes = {
  Center: '불량이 웨이퍼 중앙에 모여 있습니다.',
  Donut: '중앙과 가장자리 사이 중간 링에 불량이 모여 있습니다.',
  'Edge-Loc': '가장자리 한쪽에 불량이 모여 있습니다.',
  'Edge-Ring': '가장자리를 따라 링 모양으로 불량이 있습니다.',
  Loc: '웨이퍼 안쪽 한 곳에 불량이 뭉쳐 있습니다.',
  'Near-full': '웨이퍼 대부분이 불량입니다.',
  Random: '불량이 특정 위치 없이 흩어져 있습니다.',
  Scratch: '긁힌 듯한 선 모양으로 불량이 이어집니다.',
  none: '뚜렷한 불량 패턴이 없습니다. 불량 다이가 없다는 뜻은 아닙니다.',
}
const density = computed(() => {
  const cells = wafer.value?.zone_density
  return cells?.length === 5 && cells.every((row) => Array.isArray(row) && row.length === 8) ? cells : []
})

watch([() => props.id, () => auth.sessionId, reload], async ([id], _, onCleanup) => {
  const request = new AbortController()
  activeRequest = request
  onCleanup(() => request.abort())
  wafer.value = null
  problem.value = ''
  loading.value = true
  showDensity.value = false
  bookmarkBusy.value = false
  bookmarkError.value = false

  try {
    if (!/^[1-9][0-9]*$/.test(id)) {
      problem.value = '유효한 웨이퍼 번호를 입력해 주세요.'
      return
    }
    const { data } = await api.get(`/wafers/${id}/`, {
      signal: request.signal,
      skipAuth: !auth.isAuthenticated,
    })
    if (!request.signal.aborted) wafer.value = data
  } catch (error) {
    if (request.signal.aborted) return
    problem.value = error.response?.status === 404
      ? '해당 웨이퍼를 찾을 수 없습니다.'
      : '웨이퍼를 불러오지 못했습니다.'
  } finally {
    if (!request.signal.aborted) loading.value = false
  }
}, { immediate: true })

async function toggleBookmark() {
  if (!auth.isAuthenticated || bookmarkBusy.value || !wafer.value) return
  const { signal } = activeRequest
  const url = `/wafers/${wafer.value.id}/bookmark/`
  const saved = wafer.value.is_bookmarked
  bookmarkBusy.value = true
  bookmarkError.value = false
  try {
    if (saved) await api.delete(url, { signal })
    else await api.post(url, null, { signal })
    if (!signal.aborted) wafer.value.is_bookmarked = !saved
  } catch {
    if (!signal.aborted) bookmarkError.value = true
  } finally {
    if (!signal.aborted) bookmarkBusy.value = false
  }
}
</script>

<template>
  <section class="analytics-page" aria-labelledby="wafer-title">
    <RouterLink class="analytics-back" :to="{ name: 'wafers', query: route.query }">← 웨이퍼 탐색</RouterLink>
    <h1 id="wafer-title">웨이퍼 상세</h1>
    <p v-if="loading" role="status">웨이퍼를 불러오는 중입니다.</p>
    <template v-else-if="problem">
      <p class="form-error" role="alert">{{ problem }}</p>
      <button class="nav-action" type="button" @click="reload += 1">다시 시도</button>
    </template>
    <template v-else-if="wafer">
      <dl class="wafer-facts">
        <div><dt>웨이퍼</dt><dd>#{{ wafer.id }}</dd></div>
        <div><dt>로트</dt><dd><RouterLink :to="{ name: 'lot-detail', params: { id: wafer.lot } }">{{ wafer.lot_name || wafer.lot }}</RouterLink></dd></div>
        <div><dt>패턴</dt><dd>{{ formatPattern(wafer.failure_type) }}</dd></div>
        <div class="measurement"><dt>수율</dt><dd>{{ formatYield(wafer.yield_rate) }}</dd></div>
        <div class="measurement"><dt>불량 다이</dt><dd>{{ wafer.defect_count }}</dd></div>
      </dl>
      <section class="analytics-card map-card">
        <div class="wafer-map-heading">
          <h2>웨이퍼 맵</h2>
          <button v-if="auth.isAuthenticated" class="nav-action" type="button" :disabled="bookmarkBusy"
            :aria-pressed="wafer.is_bookmarked" @click="toggleBookmark">
            {{ wafer.is_bookmarked ? '북마크 해제' : '북마크' }}
          </button>
          <RouterLink v-else :to="{ name: 'login', query: { redirect: route.fullPath } }">로그인 후 북마크</RouterLink>
        </div>
        <p v-if="bookmarkError" class="form-error" role="alert">북마크를 변경하지 못했습니다.</p>
        <div class="map-layout">
          <WaferMapCanvas :map-data="wafer.map_data ?? []" :width="wafer.width" :height="wafer.height" />
          <div class="map-side">
            <p class="map-pattern">{{ formatPattern(wafer.failure_type) }}</p>
            <p class="muted">{{ patternNotes[wafer.failure_type] ?? '' }}</p>
            <dl class="map-stats">
              <div><dt>수율</dt><dd>{{ formatYield(wafer.yield_rate) }}</dd></div>
              <div><dt>불량 다이</dt><dd>{{ wafer.defect_count }}</dd></div>
            </dl>
            <div class="map-actions">
              <button class="nav-action" type="button" :aria-expanded="showDensity"
                aria-controls="wafer-density" @click="showDensity = !showDensity">
                {{ showDensity ? '구역 밀도 숨기기' : '구역 밀도 보기' }}
              </button>
              <RouterLink class="nav-action" :to="{ name: 'report-new', query: { wafer: wafer.id } }">이 웨이퍼로 사례 작성</RouterLink>
            </div>
          </div>
        </div>
        <div v-show="showDensity" id="wafer-density" class="density-grid">
          <p v-if="!density.length" class="muted">표시할 구역 밀도가 없습니다.</p>
          <table v-else class="analytics-table">
            <caption>구역별 불량 밀도</caption>
            <thead>
              <tr><th scope="col">링</th><th v-for="n in 8" :key="n" scope="col">구역 {{ n }}</th></tr>
            </thead>
            <tbody>
              <tr v-for="(row, index) in density" :key="rings[index]">
                <th scope="row">{{ rings[index] }}</th>
                <td v-for="(value, column) in row" :key="column">{{ formatYield(value) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
      <AiReportPanel :wafer-id="wafer.id" />
      <WaferRelatedPanels :wafer-id="wafer.id" />
    </template>
  </section>
</template>

<style scoped>
.wafer-facts {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem 2rem;
  margin: 1.25rem 0;
}
.wafer-facts dt { color: var(--subtle); font-size: 0.875rem; }
.wafer-facts dd { margin: 0.2rem 0 0; font-weight: 650; }
.wafer-map-heading {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.5rem 1rem;
  margin-bottom: 0.8rem;
}
.wafer-map-heading h2 { margin: 0; }
.map-layout { display: grid; grid-template-columns: minmax(0, 480px) minmax(0, 1fr); gap: 2rem; align-items: start; }
.map-side { display: flex; flex-direction: column; gap: 0.75rem; }
.map-side p { margin: 0; }
.map-pattern { font-size: 1.6rem; font-weight: 700; }
.map-stats { display: flex; gap: 2rem; margin: 0.5rem 0; }
.map-stats dt { color: var(--subtle); font-size: 0.9rem; }
.map-stats dd { margin: 0.2rem 0 0; font-size: 1.5rem; font-weight: 650; }
.map-actions { display: flex; flex-wrap: wrap; gap: 0.6rem; margin-top: 0.5rem; }
@media (max-width: 760px) { .map-layout { grid-template-columns: 1fr; } }
.density-grid { overflow-x: auto; margin-top: 0.75rem; }
.density-grid table { min-width: 34rem; }
.density-grid caption { text-align: left; font-weight: 650; }
</style>

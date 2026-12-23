<script setup>
// 공정 변수 분석 (WBS 3.6, FR-12·FR-13) — 로그인 필요 (router meta.requiresAuth)
// API: GET /secom/summary/, GET /secom/variables/, GET /secom/variables/{index}/spc/
import { computed, inject, onMounted, ref, watch } from 'vue'

import { apiKey } from '../api/client.js'
import SpcChart from '../components/SpcChart.vue'

const api = inject(apiKey)

const summary = ref(null)
const variables = ref([])
const count = ref(0)
const page = ref(1)
const PAGE_SIZE = 20 // 백엔드 PAGE_SIZE 와 같음
const filter = ref('selected') // selected | usable | all
const sortField = ref('importance')
const descending = ref(true)
const ordering = computed(() => (descending.value ? '-' : '') + sortField.value)
let listRequest
const listLoading = ref(false)
const listError = ref('')

const current = ref(null) // 선택한 변수 index
const spc = ref(null)
const spcLoading = ref(false)
const spcError = ref('')
const showFail = ref(true)
const spcCache = new Map()

const totalPages = computed(() => Math.max(1, Math.ceil(count.value / PAGE_SIZE)))

const FILTERS = [
  { key: 'selected', label: '핵심 변수', field: 'selected_variable_count' },
  { key: 'usable', label: '관리도 가능', field: 'usable_variable_count' },
  { key: 'all', label: '전체', field: 'variable_count' },
]

function errorMessage(e, fallback) {
  if (e?.response?.status === 401) return '로그인이 필요합니다.'
  return e?.response?.data?.detail || fallback
}

function pct(v) {
  return v === null || v === undefined ? '-' : `${(v * 100).toFixed(1)}%`
}
function num(v) {
  if (v === null || v === undefined) return '-'
  const a = Math.abs(v)
  return a !== 0 && (a < 0.01 || a >= 10000) ? v.toExponential(2) : v.toFixed(3)
}
function status(v) {
  if (v.is_constant) return { text: '분산 0', cls: 'muted' }
  if (!v.usable) return { text: '결측 과다', cls: 'muted' }
  return { text: v.is_selected ? '핵심' : '사용 가능', cls: v.is_selected ? 'key' : '' }
}

async function loadSummary() {
  try {
    summary.value = (await api.get('/secom/summary/')).data
  } catch (e) {
    listError.value = errorMessage(e, '요약 정보를 불러오지 못했습니다.')
  }
}

async function loadVariables() {
  listRequest?.abort()
  const request = new AbortController()
  listRequest = request
  listLoading.value = true
  listError.value = ''
  const params = { ordering: ordering.value, page: page.value }
  if (filter.value === 'selected') params.selected = 'true'
  if (filter.value === 'usable') params.usable = 'true'
  try {
    const { data } = await api.get('/secom/variables/', { params, signal: request.signal })
    if (request.signal.aborted) return
    variables.value = data.results
    count.value = data.count
    if (current.value === null && data.results.length) selectVariable(data.results[0].index)
  } catch (e) {
    if (!request.signal.aborted) listError.value = errorMessage(e, '변수 목록을 불러오지 못했습니다.')
  } finally {
    if (!request.signal.aborted) listLoading.value = false
  }
}

async function selectVariable(index) {
  current.value = index
  spcError.value = ''
  if (spcCache.has(index)) {
    spc.value = spcCache.get(index)
    return
  }
  spcLoading.value = true
  try {
    const { data } = await api.get(`/secom/variables/${index}/spc/`)
    spcCache.set(index, data)
    if (current.value === index) spc.value = data
  } catch (e) {
    spcError.value = errorMessage(e, '관리도 데이터를 불러오지 못했습니다.')
  } finally {
    spcLoading.value = false
  }
}

watch([filter, ordering], () => {
  if (page.value === 1) loadVariables()
  else page.value = 1
})
watch(page, loadVariables)

onMounted(() => {
  loadSummary()
  loadVariables()
})
</script>

<template>
  <section class="secom">
    <header class="head">
      <h1>공정 변수 분석 (SECOM)</h1>
      <p class="note">
        UCI SECOM 공개 데이터(CC BY 4.0)입니다. 변수의 실제 의미(장비·센서)는 익명화되어 있어,
        변수 번호와 공정 단계를 연결하지 않습니다.
      </p>
    </header>

    <!-- 요약 -->
    <dl v-if="summary" class="kpis">
      <div><dt>샘플</dt><dd>{{ summary.sample_count.toLocaleString() }}</dd></div>
      <div><dt>Fail 비율</dt><dd>{{ pct(summary.fail_rate) }} <small>({{ summary.fail_count }}개)</small></dd></div>
      <div><dt>관리도 가능 변수</dt><dd>{{ summary.usable_variable_count }} <small>/ {{ summary.variable_count }}</small></dd></div>
      <div><dt>핵심 변수</dt><dd>{{ summary.selected_variable_count }}</dd></div>
    </dl>

    <div class="layout">
      <!-- 변수 목록 -->
      <div class="panel list">
        <div class="toolbar">
          <div class="tabs" role="group" aria-label="변수 범위">
            <button v-for="f in FILTERS" :key="f.key" type="button"
                    :aria-pressed="filter === f.key" @click="filter = f.key">
              {{ f.label }}
              <span>{{ summary?.[f.field]?.toLocaleString() ?? '—' }}</span>
            </button>
          </div>
          <div class="sort-row">
            <label class="sort">
              정렬
              <select v-model="sortField" aria-label="정렬 기준">
                <option value="importance">중요도</option>
                <option value="index">변수</option>
                <option value="missing_rate">결측률</option>
              </select>
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="m4 6 4 4 4-4"/></svg>
            </label>
            <button type="button" class="direction" @click="descending = !descending"
                    :title="descending ? '오름차순으로 전환' : '내림차순으로 전환'">
              <svg width="17" height="17" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path :d="descending ? 'M3 5h9M3 10h6M3 15h3M15 4v12m-3-3 3 3 3-3' : 'M3 5h3M3 10h6M3 15h9M15 16V4m-3 3 3-3 3 3'" />
              </svg>
              {{ descending ? '내림차순' : '오름차순' }}
            </button>
          </div>
        </div>

        <p v-if="listError" class="error" role="alert">{{ listError }}</p>
        <table v-else>
          <thead>
            <tr><th>변수</th><th>중요도 |t|</th><th>결측률</th><th>평균</th><th>상태</th></tr>
          </thead>
          <tbody :aria-busy="listLoading">
            <tr v-for="v in variables" :key="v.index" :class="{ active: v.index === current }"
                tabindex="0" @click="selectVariable(v.index)" @keydown.enter="selectVariable(v.index)">
              <td>#{{ v.index }}</td>
              <td>{{ v.importance.toFixed(2) }}</td>
              <td>{{ pct(v.missing_rate) }}</td>
              <td>{{ num(v.mean) }}</td>
              <td><span class="badge" :class="status(v).cls">{{ status(v).text }}</span></td>
            </tr>
            <tr v-if="!listLoading && !variables.length"><td colspan="5" class="muted">변수가 없습니다.</td></tr>
          </tbody>
        </table>

        <nav v-if="totalPages > 1" class="pager" aria-label="페이지">
          <button type="button" :disabled="page <= 1" @click="page--">이전</button>
          <span>{{ page }} / {{ totalPages }}</span>
          <button type="button" :disabled="page >= totalPages" @click="page++">다음</button>
        </nav>
      </div>

      <!-- 관리도 -->
      <div class="panel chart">
        <p v-if="current === null" class="muted">왼쪽 목록에서 변수를 선택하세요.</p>
        <template v-else>
          <div class="chart-head">
            <h2>변수 #{{ current }} 관리도</h2>
            <label class="check"><input v-model="showFail" type="checkbox" /> Fail 샘플 표시</label>
          </div>
          <p v-if="spcLoading" class="muted">관리도를 불러오는 중…</p>
          <p v-else-if="spcError" class="error" role="alert">{{ spcError }}</p>
          <template v-else-if="spc">
            <p v-if="!spc.usable" class="warn">
              이 변수는 결측이 50%를 넘거나 값이 하나뿐이라 관리 한계를 계산하지 않았습니다. 측정값만 표시합니다.
            </p>
            <dl class="stats">
              <div><dt>관리 한계 이탈</dt><dd>{{ spc.out_of_control_count }}개</dd></div>
              <div><dt>그중 Fail</dt><dd>{{ spc.out_of_control_fail_count }}개</dd></div>
              <div><dt>Pass 평균</dt><dd>{{ num(spc.pass_mean) }}</dd></div>
              <div><dt>Fail 평균</dt><dd>{{ num(spc.fail_mean) }}</dd></div>
            </dl>
            <SpcChart :spc="spc" :show-fail="showFail" />
            <p class="note">중요도는 Pass·Fail 두 그룹의 평균 차이 크기(Welch t)이며, 원인을 뜻하지 않습니다.</p>
          </template>
        </template>
      </div>
    </div>
  </section>
</template>

<style scoped>
.secom { display: grid; gap: 16px; }
.head h1 { margin: 0 0 4px; font-size: 1.5rem; }
.note { margin: 0; font-size: 13px; color: var(--subtle); }
.kpis, .stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin: 0; }
.kpis div, .stats div, .panel { background: var(--surface); }
.kpis div, .stats div { border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; }
dt { font-size: 12px; color: var(--subtle); }
dd { margin: 2px 0 0; font-size: 1.15rem; font-weight: 600; }
dd small { font-size: 12px; font-weight: 400; color: var(--subtle); }
.layout { display: grid; grid-template-columns: minmax(300px, 380px) 1fr; gap: 16px; align-items: start; }
.panel { border: 1px solid var(--line); border-radius: 12px; padding: 14px; }
.toolbar { display: grid; gap: 12px; margin-bottom: 12px; }
.tabs { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; padding: 4px; background: var(--page); border-radius: 13px; }
.tabs button { display: grid; gap: 4px; padding: 9px 2px; border: 0; border-radius: 10px; color: var(--subtle); background: transparent; font-size: 13px; cursor: pointer; }
.tabs span { font-size: 19px; font-weight: 700; font-variant-numeric: tabular-nums; }
.tabs button:hover { background: var(--tint); }
.tabs button[aria-pressed=true] { background: var(--accent); color: var(--on-accent); box-shadow: 0 2px 5px #02071521; }
.sort { position: relative; display: flex; align-items: center; gap: 7px; padding-left: 12px; border: 1px solid var(--line); border-radius: 10px; color: var(--subtle); font-size: 13px; }
.sort select { flex: 1; appearance: none; text-align: left; padding: 11px 34px 11px 16px; background: transparent; border: 0; color: var(--text); font: inherit; font-weight: 600; cursor: pointer; }
.sort option { text-align: left; background: var(--field); }
.sort svg:last-child { position: absolute; right: 11px; pointer-events: none; }
.sort-row { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 8px; }
.sort select { min-width: 0; }
.direction { display: flex; align-items: center; gap: 6px; padding: 0 12px; border-radius: 10px; border: 1px solid var(--line); background: var(--field); color: var(--text); font-size: 13px; cursor: pointer; }
.direction:hover, .sort:hover, .sort:focus-within { border-color: var(--accent); }
.pager button { border: 1px solid var(--field-line); background: var(--surface); border-radius: 8px; padding: 4px 10px; cursor: pointer; font-size: 13px; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; padding: 6px 4px; border-bottom: 1px solid var(--line); }
th { color: var(--subtle); font-weight: 500; }
tbody tr { cursor: pointer; }
tbody tr:hover, tbody tr:focus { background: var(--tint); outline: none; }
tbody tr.active { background: var(--tint); }
.badge { font-size: 12px; padding: 1px 8px; border-radius: 999px; background: var(--tint); }
.badge.key { background: var(--tint); color: var(--link); }
.muted { color: var(--subtle); }
.pager { display: flex; gap: 10px; align-items: center; justify-content: center; margin-top: 10px; font-size: 13px; }
.chart-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.chart-head h2 { margin: 0; font-size: 1.1rem; }
.check { font-size: 13px; display: flex; gap: 6px; align-items: center; }
.stats { margin-bottom: 10px; }
.error { color: var(--error); }
.warn { background: var(--warn-bg); border: 1px solid var(--warn-border); color: var(--warn); padding: 8px 10px; border-radius: 8px; font-size: 13px; }
@media (max-width: 900px) {
  .layout { grid-template-columns: 1fr; }
  .kpis, .stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>

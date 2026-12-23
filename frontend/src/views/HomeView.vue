<script setup>
import { computed, inject, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { apiKey } from '../api/client.js'
import WaferPreview from '../components/WaferPreview.vue'
import HomeReportList from '../components/HomeReportList.vue'
import { useAuthStore } from '../stores/auth.js'
import { formatCount, formatYield } from '../utils/waferFormat.js'

const api = inject(apiKey)
const auth = useAuthStore()
const router = useRouter()
const hasReports = router.getRoutes().some(({ path }) => path === '/reports')

function useHomeData(load, sources = []) {
  const data = ref(null)
  const loading = ref(true)
  const failed = ref(false)
  const reload = ref(0)
  watch([reload, ...sources], async (_, __, onCleanup) => {
    const request = new AbortController()
    onCleanup(() => request.abort())
    data.value = null
    loading.value = true
    failed.value = false
    try {
      const result = await load(request.signal)
      if (!request.signal.aborted) data.value = result.data
    } catch {
      if (!request.signal.aborted) failed.value = true
    } finally {
      if (!request.signal.aborted) loading.value = false
    }
  }, { immediate: true })
  return { data, loading, failed, reload }
}

const { data: summary, loading: summaryLoading, failed: summaryFailed, reload: retrySummary } =
  useHomeData((signal) => api.get('/dashboard/summary/', { signal, skipAuth: true }))
const { data: recommended, loading: recommendedLoading, failed: recommendedFailed, reload: retryRecommended } =
  useHomeData((signal) => api.get('/recommendations/reports/', {
    params: { limit: 3 },
    signal,
    skipAuth: !auth.isAuthenticated,
  }), [() => auth.sessionId, () => auth.isAuthenticated])
const { data: recent, loading: recentLoading, failed: recentFailed, reload: retryRecent } =
  useHomeData((signal) => api.get('/reports/', { signal, skipAuth: true }))

const recommendationTitle = computed(() =>
  (recommended.value?.personalized ?? auth.isAuthenticated) ? '맞춤 사례' : '인기 사례'
)
const features = [
  ['수율 대시보드','로트별 수율과 패턴 분포를 비교하고 수율이 낮은 로트를 찾으세요.','/dashboard','M4 20V10h3v10zm7 0V4h3v16zm7 0v-7h3v7z'],
  ['웨이퍼 분석','불량 위치를 확인하고 유사 웨이퍼와 AI가 제안한 원인 가설을 검토하세요.','/wafers','M12 2a10 10 0 1 0 0 20a10 10 0 1 0 0-20M2 12h20M12 2v20M5 6h14M5 18h14'],
  ['공정 분석','공정변수별 관리도에서 관리 한계를 벗어난 샘플과 검사 결과를 비교하세요.','/analytics/secom','M1 12h5l4-9 5 18 4-9h4'],
]
</script>

<template>
  <section class="hero">
    <div class="container split">
      <div>
        <div class="label">Semiconductor analytics</div>
        <h1>웨이퍼 불량을 발견하고<br><em>원인을 탐색하세요.</em></h1>
        <p>실제 반도체 검사 데이터로 수율을 분석하세요.<br>유사 사례와 AI 가설을 바탕으로 다음 점검 항목을 찾아보세요.</p>
        <div class="actions">
          <RouterLink class="primary" to="/dashboard">분석 시작하기　↗</RouterLink>
          <RouterLink class="secondary" to="/reports">사례 둘러보기　→</RouterLink>
        </div>
      </div>
      <WaferPreview />
    </div>
  </section>
  <div class="container">
    <section aria-label="수율 요약">
      <p v-if="summaryLoading" role="status">수율을 집계하고 있습니다.</p>
      <button v-else-if="summaryFailed" class="secondary" @click="retrySummary++">수율 요약 다시 불러오기</button>
      <dl v-else-if="summary">
        <div><dt>전체 웨이퍼</dt><dd>{{ formatCount(summary.wafer_count) }}</dd></div>
        <div><dt>전체 로트</dt><dd>{{ formatCount(summary.lot_count) }}</dd></div>
        <div><dt>평균 수율</dt><dd>{{ summary.wafer_count ? formatYield(summary.avg_yield) : '—' }}</dd></div>
        <div><dt>패턴 분류 웨이퍼</dt><dd>{{ formatCount(summary.defect_wafer_count) }}</dd></div>
      </dl>
    </section>
    <section class="block">
      <div class="label">Features</div>
      <h2>분석 도구</h2>
      <div class="tools">
        <RouterLink v-for="[title,desc,path,icon] in features" :key="path" :to="path">
          <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path :d="icon"/></svg>
          <h3>{{ title }} <span>↗</span></h3>
          <p>{{ desc }}</p>
        </RouterLink>
      </div>
    </section>
    <section class="block">
      <div class="label">{{ recommended?.personalized ? 'Recommended' : 'Popular cases' }}</div>
      <div class="row"><h2>{{ recommendationTitle }}</h2>
        <RouterLink v-if="!auth.isAuthenticated" :to="{ name: 'login', query: { redirect: '/' } }">로그인하고 맞춤 추천 보기 →</RouterLink>
      </div>
      <HomeReportList cards :reports="recommended?.results ?? []" :loading="recommendedLoading" :failed="recommendedFailed" @retry="retryRecommended++"/>
    </section>
    <section class="block">
      <div class="label">Recent cases</div>
      <div class="row"><h2>최근 게시글</h2><RouterLink v-if="hasReports" to="/reports">전체보기 →</RouterLink></div>
      <HomeReportList :reports="recent?.results?.slice(0,5) ?? []" :loading="recentLoading" :failed="recentFailed" @retry="retryRecent++"/>
    </section>
    <footer class="row"><strong>FabLens</strong><RouterLink class="primary" to="/wafers">웨이퍼 탐색하기　↗</RouterLink></footer>
  </div>
</template>

<style scoped>
.hero { background:radial-gradient(ellipse at 76% 48%, color-mix(in srgb, var(--steel) 23%, transparent), transparent 53%),linear-gradient(90deg,var(--page) 30%,transparent),linear-gradient(#7987ad14 1px,transparent 1px),linear-gradient(90deg,#7987ad14 1px,transparent 1px);background-size:auto,auto,48px 48px,48px 48px; }
.split { display:grid;grid-template-columns: 1.16fr 1fr;align-items:center;padding-block:clamp(56px,6vw,94px); }
.label { color:var(--subtle);text-transform:uppercase;letter-spacing:.14em;font:500 12px/1.5 var(--font-data);}
.label::before { content:""; display:inline-block;width:23px;height:2px;background:var(--accent);vertical-align:middle;margin-right:12px; }
h1 { font-size:clamp(34px,4.45vw,62px); font-weight:800;letter-spacing:-.045em;line-height:1.23;margin:23px 0; }
em { color:var(--accent);font-style:normal; }
p,dt { color:var(--subtle);word-break:keep-all; }
.split p { font-size:clamp(15px,1.25vw,18px);line-height:1.8; }
a {text-decoration:none;}
.actions,.row {display:flex;gap:12px;flex-wrap:wrap;align-items:center;}
.actions {margin-top:34px;}
.primary,.secondary {display:inline-flex; padding:14px 22px;border-radius:7px;font-weight:700;font-size:15px;cursor:pointer;}
.primary {background:var(--accent);color:var(--on-accent);}
.secondary {border:1px solid var(--steel);color:var(--text);background:transparent;}
.primary:hover {filter:brightness(1.1);}
.secondary:hover,.tools a:hover {background:var(--tint);border-color:var(--subtle);}
dl {display:grid;grid-template-columns:repeat(4,1fr);margin:0;padding:34px 0;border-block:1px solid var(--line);}
dl div {display:flex;flex-direction:column-reverse;text-align:center;}
dl div+div {border-left:1px solid var(--line);}
dt {font-size:14px;}
dd {margin:0 0 6px;font:600 clamp(26px,3vw,40px) var(--font-numbers);font-variant-numeric:tabular-nums;letter-spacing:-.03em;}
.block {margin-block:72px;}
h2 {font-size:32px;letter-spacing:-.045em;margin:10px 0 24px;}
.row {justify-content:space-between;}
.row a:not(.primary) {font-size:14px;color:var(--accent);}
.row a:hover {font-weight:800;}
.tools {display:grid;grid-template-columns:repeat(3,1fr);gap:20px;}
.tools a {padding:28px;background:var(--surface);border:1px solid var(--line);border-radius:12px;}
.tools svg,.tools span {color:var(--accent);}
.tools span {float:right;}
h3 {font-size:21px;margin:26px 0 8px;}
.tools p {margin:0;line-height:1.75;}
footer {border-top:1px solid var(--line);padding:34px 0;font-size:22px;}
@media(max-width:800px){
  .split,.tools {grid-template-columns:1fr;}
  .split {gap:52px;padding-block:45px 28px;}
  h1 {font-size:clamp(28px,8vw,48px);}
  dl {grid-template-columns:repeat(2,1fr);row-gap:28px;}
  dl div:nth-child(3) {border:0;}
  .primary,.secondary {padding:13px;font-size:14px;}
  .block {margin-block:44px;}
  h2 {font-size:24px;margin-bottom:12px;}
  .row {gap:0 12px;margin-bottom:12px;}
}
</style>

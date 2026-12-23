<script setup>
import { useRouter } from 'vue-router'
import { inject, ref, watch } from 'vue'
import { apiKey } from '../api/client.js'
import WaferMapCanvas from './WaferMapCanvas.vue'

import { formatCount, formatPattern } from '../utils/waferFormat.js'

const props = defineProps({
  cards: Boolean,
  reports: { type: Array, required: true },
  loading: Boolean,
  failed: Boolean,
})
defineEmits(['retry'])
const api = inject(apiKey)
const previews = ref({})
watch(() => props.reports, (reports, _, cleanup) => {
  if (!props.cards) return
  const controller = new AbortController()
  cleanup(() => controller.abort())
  previews.value = {}
  for (const id of new Set(reports.map(r => r.wafer).filter(Boolean))) {
    api.get('/wafers/' + id + '/', { signal: controller.signal, skipAuth: true })
      .then(({ data }) => { if (!controller.signal.aborted) previews.value[id] = data })
      .catch(() => { /* The case remains accessible without a preview. */ })
  }
}, { immediate: true })

const router = useRouter()
const hasReportPage = router.getRoutes().some(({ path }) => path === '/reports/:id')
const dateFormat = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium' })

function displayDate(value) {
  const parsed = Date.parse(value)
  return Number.isFinite(parsed) ? dateFormat.format(parsed) : ''
}
</script>

<template>
  <p v-if="loading" role="status">사례를 불러오는 중입니다.</p>
  <template v-else-if="failed">
    <p class="form-error" role="alert">사례를 불러오지 못했습니다.</p>
    <button type="button" class="nav-action" @click="$emit('retry')">다시 시도</button>
  </template>
  <p v-else-if="!reports.length" class="muted">표시할 사례가 없습니다.</p>
  <ul v-else class="home-reports" :class="{ cards }">
    <li v-for="report in reports" :key="report.id">
      <div v-if="cards && previews[report.wafer]" class="thumbnail">
        <WaferMapCanvas compact :map-data="previews[report.wafer].map_data"
          :width="previews[report.wafer].width" :height="previews[report.wafer].height" />
      </div>
      <RouterLink v-if="hasReportPage" class="report-title" :to="`/reports/${report.id}`">
        {{ report.title }}
      </RouterLink>
      <strong v-else class="report-title">{{ report.title }}</strong>
      <ul class="report-metadata">
        <li v-if="report.failure_type">{{ formatPattern(report.failure_type) }}</li>
        <li v-if="report.author?.username">{{ report.author.nickname || report.author.username }}</li>
        <li v-if="displayDate(report.created_at)">
          <time :datetime="report.created_at">{{ displayDate(report.created_at) }}</time>
        </li>
        <li v-if="Number.isFinite(report.like_count)">좋아요 {{ formatCount(report.like_count) }}</li>
      </ul>
      <p v-if="report.reasons?.length" class="report-reason">{{ report.reasons.join(' · ') }}</p>
    </li>
  </ul>
</template>

<style scoped>
.home-reports, .report-metadata { padding: 0; margin: 0; list-style: none; }
.home-reports > li { padding: 0.85rem 0; }
.home-reports > li + li { border-top: 1px solid var(--line); }
.report-title { display: block; font-weight: 700; overflow-wrap: anywhere; }
a.report-title { color: var(--text); text-decoration:none; }
a.report-title:hover {color:var(--accent);font-weight:800;}
.cards {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:20px;}
.cards > li {position:relative;border:1px solid var(--line);border-radius:12px;background:var(--surface);padding:24px;}
.cards > li:hover {border-color:var(--accent);}
.cards a::after {content:"";position:absolute;inset:0;}
.thumbnail {display:grid;place-items:center;height:154px;margin:-12px 0 12px;}
.thumbnail :deep(canvas) {width:130px;background:transparent;}
.home-reports .report-metadata, .muted {color:var(--subtle);}
.home-reports .report-reason {color:var(--accent);}
.form-error {color:var(--error);}
@media(max-width:800px){.cards{grid-template-columns:1fr;}}
.report-metadata { display: flex; flex-wrap: wrap; gap: 0.25rem 0.8rem; margin-top: 0.4rem; color: var(--subtle); font-size: 0.86rem; }
.report-metadata li { min-width: 0; overflow-wrap: anywhere; }
.report-reason { margin: 0.4rem 0 0; color: var(--link); font-size: 0.9rem; overflow-wrap: anywhere; }
</style>

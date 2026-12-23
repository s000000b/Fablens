<script setup>
import { computed, inject, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { apiKey } from '../api/client.js'
import { useAuthStore } from '../stores/auth.js'
import WaferCard from './WaferCard.vue'

const props = defineProps({ waferId: { type: Number, required: true } })
const api = inject(apiKey)
const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const hasReportPage = router.getRoutes().some(({ path }) => path === '/reports/:id')

function useResults(load, requiresAuth = false) {
  const items = ref([])
  const loading = ref(false)
  const failed = ref(false)
  const reload = ref(0)
  watch([() => props.waferId, () => auth.sessionId, reload], async ([id], _, onCleanup) => {
    items.value = []
    failed.value = false
    if (requiresAuth && !auth.isAuthenticated) {
      loading.value = false
      return
    }
    const request = new AbortController()
    onCleanup(() => request.abort())
    loading.value = true
    try {
      const { data } = await load(id, request.signal)
      if (!request.signal.aborted) items.value = data.results ?? []
    } catch {
      if (!request.signal.aborted) failed.value = true
    } finally {
      if (!request.signal.aborted) loading.value = false
    }
  }, { immediate: true })
  return { items, loading, failed, reload }
}

const { items: similar, loading: similarLoading, failed: similarFailed, reload: retrySimilar } = useResults(
  (id, signal) => api.get(`/wafers/${id}/similar/`, { params: { k: 6 }, signal }),
  true,
)
const { items: reports, loading: reportsLoading, failed: reportsFailed, reload: retryReports } = useResults(
  (id, signal) => api.get('/recommendations/reports/', {
    params: { wafer: id, limit: 6 },
    signal,
    skipAuth: !auth.isAuthenticated,
  }),
)
const otherWafers = computed(() => similar.value.filter(({ id }) => id !== props.waferId))
</script>

<template>
  <section class="analytics-card">
    <h2>유사 웨이퍼</h2>
    <p v-if="!auth.isAuthenticated">
      <RouterLink :to="{ name: 'login', query: { redirect: route.fullPath } }">로그인 후 이용</RouterLink>
    </p>
    <p v-else-if="similarLoading" role="status">유사 웨이퍼를 찾는 중입니다.</p>
    <template v-else-if="similarFailed">
      <p class="form-error" role="alert">유사 웨이퍼를 불러오지 못했습니다.</p>
      <button class="nav-action" type="button" @click="retrySimilar += 1">다시 시도</button>
    </template>
    <p v-else-if="!otherWafers.length" class="muted">유사 웨이퍼가 없습니다.</p>
    <ul v-else class="lot-wafer-grid">
      <li v-for="wafer in otherWafers" :key="wafer.id"><WaferCard :wafer="wafer" /></li>
    </ul>
  </section>
  <section class="analytics-card">
    <h2>관련 사례</h2>
    <p v-if="reportsLoading" role="status">관련 사례를 찾는 중입니다.</p>
    <template v-else-if="reportsFailed">
      <p class="form-error" role="alert">관련 사례를 불러오지 못했습니다.</p>
      <button class="nav-action" type="button" @click="retryReports += 1">다시 시도</button>
    </template>
    <p v-else-if="!reports.length" class="muted">표시할 사례가 없습니다.</p>
    <ul v-else class="wafer-case-list">
      <li v-for="report in reports" :key="report.id">
        <RouterLink v-if="hasReportPage" :to="`/reports/${report.id}`">{{ report.title }}</RouterLink>
        <strong v-else>{{ report.title }}</strong>
        <span v-if="report.process_step" class="muted"> · {{ report.process_step }}</span>
        <p v-if="report.reasons?.length" class="muted">{{ report.reasons.join(' · ') }}</p>
      </li>
    </ul>
  </section>
</template>

<script setup>
import { inject, ref, watch } from 'vue'
import { accountApi } from '../api/accounts.js'
import { apiKey } from '../api/client.js'
import HomeReportList from './HomeReportList.vue'
import WaferCard from './WaferCard.vue'

const props = defineProps({ username: String, owner: Boolean })
const accounts = accountApi(inject(apiKey))
const tab = ref('published')
const page = ref(1)
const retry = ref(0)
const result = ref(null)
const failed = ref(false)
const tabs = { published: '작성한 사례', wafers: '웨이퍼 북마크', reports: '게시글 북마크' }
watch([tab, page, retry], async ([key, number], _, cleanup) => {
  const request = new AbortController()
  cleanup(() => request.abort())
  result.value = null
  failed.value = false
  try {
    const { data } = await accounts.activity(props.username, key, number, request.signal)
    if (!request.signal.aborted) result.value = data
  } catch {
    if (!request.signal.aborted) failed.value = true
  }
}, { immediate: true })
</script>

<template>
  <section class="analytics-card" aria-label="프로필 활동">
    <div class="tabs" v-if="owner">
      <button v-for="(name,key) in tabs" :key="key" type="button" :aria-pressed="tab===key"
        @click="tab=key; page=1">{{ name }}</button>
    </div>
    <h2 v-else>작성한 사례</h2>
    <p v-if="failed" role="alert">목록을 불러오지 못했습니다. <button class="nav-action" @click="retry++">다시 시도</button></p>
    <p v-else-if="!result" role="status">목록을 불러오는 중입니다.</p>
    <template v-else>
      <p class="muted">{{ result.count }}건{{ tab !== 'published' ? ' · 나만 볼 수 있어요' : '' }}</p>
      <p v-if="!result.count">{{ tab === 'published' ? '아직 작성한 사례가 없습니다.' : '아직 저장한 항목이 없습니다.' }}
        <RouterLink v-if="owner" :to="tab === 'wafers' ? '/wafers' : '/reports'">{{ tab === 'wafers' ? '웨이퍼 탐색' : '사례 게시판' }} →</RouterLink>
      </p>
      <ul v-else-if="tab==='wafers'" class="lot-wafer-grid">
        <li v-for="wafer in result.results" :key="wafer.id"><WaferCard :wafer="wafer" /></li>
      </ul>
      <HomeReportList v-else :reports="result.results" />
      <nav v-if="result.previous || result.next" class="wafer-pagination" aria-label="활동 목록">
        <button v-if="result.previous" class="nav-action" @click="page--">이전</button>
        <span>{{ page }} 페이지</span>
        <button v-if="result.next" class="nav-action" @click="page++">다음</button>
      </nav>
    </template>
  </section>
</template>

<style scoped>
.tabs { display:flex; flex-wrap:wrap; gap:.6rem; border-bottom:1px solid var(--line); }
.tabs button { padding:.75rem .3rem; background:none; color:var(--subtle); font-size:.95rem; border:0; border-bottom:3px solid transparent; cursor:pointer; }
.tabs button[aria-pressed=true] { color:var(--text); border-color:var(--accent); }
</style>

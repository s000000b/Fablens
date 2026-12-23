<script setup>
// 사례 상세 (WBS 3.7): 8D 본문 · 좋아요/북마크 · 댓글 · 관련 사례
import { computed, inject, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { apiKey } from '../api/client.js'
import { useAuthStore } from '../stores/auth.js'
import { apiError, authorName, formatDate, SECTIONS } from '../utils/reportFormat.js'
import { formatPattern } from '../utils/waferFormat.js'

const props = defineProps({ id: { type: String, required: true } })
const api = inject(apiKey)
const auth = useAuthStore()
const router = useRouter()

const report = ref(null)
const steps = ref([])
const loading = ref(true)
const error = ref('')
const reload = ref(0)
const actionError = ref('')
const busy = ref(false)

const comments = ref([])
const commentsFailed = ref(false)
const newComment = ref('')
const editingId = ref(null)
const editingText = ref('')
const commentError = ref('')

const related = ref([])

const myId = computed(() => auth.user?.id)
const isMine = computed(() => Boolean(report.value && myId.value === report.value.author?.id))
const stepName = computed(() => steps.value.find((s) => s.id === report.value?.process_step)?.name ?? '')
// 생성 직후 저장 시각이 ms 단위로 달라질 수 있어 1분 이상 차이 날 때만 '수정됨' 표시
const wasEdited = computed(() => report.value?.updated_at &&
  new Date(report.value.updated_at) - new Date(report.value.created_at) > 60000)
const loginLink = computed(() => ({ name: 'login', query: { redirect: `/reports/${props.id}` } }))

api.get('/process-steps/', { skipAuth: true }).then(({ data }) => { steps.value = data }).catch(() => {})

watch([() => props.id, reload, () => auth.sessionId], async ([id], _, onCleanup) => {
  const request = new AbortController()
  onCleanup(() => request.abort())
  loading.value = true
  error.value = ''
  try {
    // 로그인 상태면 토큰을 붙여야 is_liked / is_bookmarked 가 내 기준으로 온다
    const { data } = await api.get(`/reports/${id}/`, { signal: request.signal, skipAuth: !auth.isAuthenticated })
    if (request.signal.aborted) return
    report.value = data
  } catch (cause) {
    if (request.signal.aborted) return
    report.value = null
    error.value = cause.response?.status === 404 ? '사례를 찾을 수 없습니다.' : '사례를 불러오지 못했습니다.'
  } finally {
    if (!request.signal.aborted) loading.value = false
  }
}, { immediate: true })

async function loadComments(signal) {
  commentsFailed.value = false
  try {
    const items = []
    let page = 1
    while (page) {
      const { data } = await api.get(`/reports/${props.id}/comments/`, { signal, skipAuth: true, params: { page } })
      items.push(...(data.results ?? data))
      page = data.next ? page + 1 : 0
    }
    comments.value = items
  } catch {
    if (!signal?.aborted) commentsFailed.value = true
  }
}

watch(() => props.id, (id, _, onCleanup) => {
  const request = new AbortController()
  onCleanup(() => request.abort())
  loadComments(request.signal)
  related.value = []
  api.get(`/reports/${id}/related/`, { params: { limit: 4 }, signal: request.signal, skipAuth: true })
    .then(({ data }) => { related.value = data.results ?? [] })
    .catch(() => {})
}, { immediate: true })

async function toggle(kind) {
  if (!auth.isAuthenticated) return router.push(loginLink.value)
  const state = kind === 'like' ? 'is_liked' : 'is_bookmarked'
  const countField = kind === 'like' ? 'like_count' : 'bookmark_count'
  const on = report.value[state]
  busy.value = true
  actionError.value = ''
  try {
    if (on) {
      await api.delete(`/reports/${props.id}/${kind}/`)
      report.value[state] = false
      report.value[countField] = Math.max(0, (report.value[countField] ?? 1) - 1)
    } else {
      const { data } = await api.post(`/reports/${props.id}/${kind}/`)
      report.value[state] = true
      report.value[countField] = data[countField]
    }
  } catch (cause) {
    actionError.value = apiError(cause, '요청을 처리하지 못했습니다.')
  } finally {
    busy.value = false
  }
}

async function removeReport() {
  if (!window.confirm('이 사례를 삭제할까요? 되돌릴 수 없습니다.')) return
  busy.value = true
  actionError.value = ''
  try {
    await api.delete(`/reports/${props.id}/`)
    await router.replace({ name: 'reports' })
  } catch (cause) {
    actionError.value = apiError(cause, '사례를 삭제하지 못했습니다.')
    busy.value = false
  }
}

async function addComment() {
  const content = newComment.value.trim()
  if (!content) return
  commentError.value = ''
  try {
    const { data } = await api.post(`/reports/${props.id}/comments/`, { content })
    comments.value = [...comments.value, data]
    newComment.value = ''
  } catch (cause) {
    commentError.value = apiError(cause, '댓글을 등록하지 못했습니다.')
  }
}

function startEdit(comment) {
  editingId.value = comment.id
  editingText.value = comment.content
  commentError.value = ''
}

async function saveEdit(comment) {
  const content = editingText.value.trim()
  if (!content) return
  try {
    const { data } = await api.patch(`/reports/${props.id}/comments/${comment.id}/`, { content })
    comments.value = comments.value.map((c) => (c.id === comment.id ? data : c))
    editingId.value = null
  } catch (cause) {
    commentError.value = apiError(cause, '댓글을 수정하지 못했습니다.')
  }
}

async function removeComment(comment) {
  if (!window.confirm('댓글을 삭제할까요?')) return
  try {
    await api.delete(`/reports/${props.id}/comments/${comment.id}/`)
    comments.value = comments.value.filter((c) => c.id !== comment.id)
  } catch (cause) {
    commentError.value = apiError(cause, '댓글을 삭제하지 못했습니다.')
  }
}
</script>

<template>
  <section class="analytics-page" aria-labelledby="report-title">
    <RouterLink class="analytics-back" :to="{ name: 'reports' }">← 사례 목록</RouterLink>
    <p v-if="loading && !report" role="status">사례를 불러오는 중입니다.</p>
    <div v-else-if="error">
      <p class="form-error" role="alert">{{ error }}</p>
      <button class="nav-action" type="button" @click="reload += 1">다시 시도</button>
    </div>
    <template v-else-if="report">
      <header class="analytics-card">
        <h1 id="report-title">{{ report.title }}</h1>
        <p class="report-meta">
          <span class="report-tag">{{ formatPattern(report.failure_type) }}</span>
          <span v-if="stepName" class="report-tag">의심 공정 · {{ stepName }}</span>
          <RouterLink v-if="report.author" :to="{ name: 'profile', params: { username: report.author.username } }">{{ authorName(report.author) }}</RouterLink>
          <span>{{ formatDate(report.created_at) }}</span>
          <span v-if="wasEdited" class="muted">(수정 {{ formatDate(report.updated_at) }})</span>
          <span>조회 {{ report.view_count }}</span>
        </p>
        <p v-if="report.wafer">
          연결 웨이퍼:
          <RouterLink :to="{ name: 'wafer-detail', params: { id: report.wafer } }">웨이퍼 #{{ report.wafer }} 보기</RouterLink>
        </p>
        <div class="report-actions">
          <button class="nav-action" type="button" :aria-pressed="report.is_liked" :disabled="busy" @click="toggle('like')">
            {{ report.is_liked ? '♥ 좋아요 취소' : '♡ 좋아요' }} {{ report.like_count ?? 0 }}
          </button>
          <button class="nav-action" type="button" :aria-pressed="report.is_bookmarked" :disabled="busy" @click="toggle('bookmark')">
            {{ report.is_bookmarked ? '★ 북마크 해제' : '☆ 북마크' }} {{ report.bookmark_count ?? 0 }}
          </button>
          <template v-if="isMine">
            <RouterLink class="nav-action report-link-button" :to="{ name: 'report-edit', params: { id: report.id } }">수정</RouterLink>
            <button class="nav-action" type="button" :disabled="busy" @click="removeReport">삭제</button>
          </template>
        </div>
        <p v-if="actionError" class="form-error" role="alert">{{ actionError }}</p>
      </header>

      <section v-for="section in SECTIONS" :key="section.key" class="analytics-card">
        <h2>{{ section.label }}</h2>
        <p v-if="report[section.key]" class="report-body">{{ report[section.key] }}</p>
        <p v-else class="muted">작성되지 않았습니다.</p>
      </section>

      <section v-if="related.length" class="analytics-card">
        <h2>비슷한 사례</h2>
        <ul class="wafer-case-list">
          <li v-for="item in related" :key="item.id">
            <RouterLink :to="{ name: 'report-detail', params: { id: item.id } }">{{ item.title }}</RouterLink>
            <span class="muted"> · {{ formatPattern(item.failure_type) }} · {{ item.reasons?.join(' · ') }}</span>
          </li>
        </ul>
      </section>

      <section class="analytics-card" aria-labelledby="comments-title">
        <h2 id="comments-title">댓글 {{ comments.length }}</h2>
        <p v-if="commentsFailed" class="form-error">
          댓글을 불러오지 못했습니다.
          <button class="nav-action" type="button" @click="loadComments()">다시 시도</button>
        </p>
        <ul class="report-comments">
          <li v-for="comment in comments" :key="comment.id">
            <p class="report-meta">
              <strong>{{ authorName(comment.author) }}</strong>
              <span>{{ formatDate(comment.created_at) }}</span>
            </p>
            <form v-if="editingId === comment.id" class="member-form report-comment-form" @submit.prevent="saveEdit(comment)">
              <textarea v-model="editingText" rows="3" maxlength="1000" aria-label="댓글 수정"></textarea>
              <div class="report-actions">
                <button class="report-primary" type="submit">저장</button>
                <button class="nav-action" type="button" @click="editingId = null">취소</button>
              </div>
            </form>
            <template v-else>
              <p class="report-body">{{ comment.content }}</p>
              <div v-if="myId && comment.author?.id === myId" class="report-actions">
                <button class="nav-action" type="button" @click="startEdit(comment)">수정</button>
                <button class="nav-action" type="button" @click="removeComment(comment)">삭제</button>
              </div>
            </template>
          </li>
        </ul>
        <form v-if="auth.isAuthenticated" class="member-form report-comment-form" @submit.prevent="addComment">
          <textarea v-model="newComment" rows="3" maxlength="1000" placeholder="분석에 대한 의견이나 비슷한 경험을 남겨 주세요." aria-label="댓글 내용"></textarea>
          <button class="report-primary" type="submit" :disabled="!newComment.trim()">댓글 등록</button>
        </form>
        <p v-else class="muted"><RouterLink :to="loginLink">로그인</RouterLink>하면 댓글을 남길 수 있습니다.</p>
        <p v-if="commentError" class="form-error" role="alert">{{ commentError }}</p>
      </section>
    </template>
  </section>
</template>

<style scoped>
.report-primary {
  width: fit-content; min-height: 2.5rem; padding: 0.5rem 0.9rem; color: var(--on-link); background: var(--link);
  border: 1px solid var(--link); border-radius: 0.35rem; font: inherit; cursor: pointer;
}
.report-meta { display: flex; flex-wrap: wrap; gap: 0.4rem 0.9rem; margin: 0.35rem 0; color: var(--subtle); font-size: 0.9rem; }
.report-tag { padding: 0 0.5rem; border-radius: 999px; background: var(--tint); color: var(--link-text); }
.report-actions { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.6rem; }
.report-link-button { text-decoration: none; }
.report-body { margin: 0; white-space: pre-wrap; line-height: 1.65; }
.report-comments { display: grid; gap: 0.9rem; padding: 0; margin: 0 0 1rem; list-style: none; }
.report-comments > li { padding-bottom: 0.8rem; border-bottom: 1px solid var(--line); }
.report-comment-form { margin-top: 0.5rem; }
</style>

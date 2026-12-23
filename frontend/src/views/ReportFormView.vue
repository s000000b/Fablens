<script setup>
// 사례 작성·수정 (WBS 3.7, FR-14) + AI 작성 보조 (FR-16)
// - AI 초안 만들기: 현장 메모 → 8D 섹션 초안
// - 문장 다듬기: 작성한 섹션 교정 + 바꾼 이유
// AI 결과는 바로 덮어쓰지 않고 미리보기 → 사용자가 '적용'을 눌러야 반영된다.
import { computed, inject, reactive, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'

import { apiKey } from '../api/client.js'
import { useAuthStore } from '../stores/auth.js'
import { apiError, PATTERNS, SECTIONS } from '../utils/reportFormat.js'
import { formatPattern, formatYield } from '../utils/waferFormat.js'

const props = defineProps({ id: { type: String, default: '' } })
const api = inject(apiKey)
const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const isEdit = computed(() => Boolean(props.id))
const emptyForm = () => ({
  title: '', wafer: null, failure_type: '', process_step: '',
  symptom: '', analysis: '', root_cause: '', action: '', result: '',
})
const form = reactive(emptyForm())
const wafer = ref(null)
const waferInput = ref('')
const waferError = ref('')
const steps = ref([])
const loading = ref(false)
const loadError = ref('')
const saving = ref(false)
const saveError = ref('')
const dirty = ref(false)
let ready = false

// AI 작성 보조 상태
const memo = ref('')
const aiBusy = ref('')
const aiError = ref('')
const suggestion = ref(null)

const PLACEHOLDER = /^\s*\(작성 필요\)\s*$/
const hasBody = computed(() => SECTIONS.some(({ key }) => form[key].trim()))
const patternLocked = computed(() => Boolean(wafer.value))

api.get('/process-steps/', { skipAuth: true }).then(({ data }) => { steps.value = data }).catch(() => {})

async function attachWafer(id) {
  waferError.value = ''
  if (!id) {
    wafer.value = null
    form.wafer = null
    return
  }
  try {
    const { data } = await api.get(`/wafers/${id}/`, { skipAuth: true })
    wafer.value = data
    form.wafer = data.id
    form.failure_type = data.failure_type // 서버 검증: 연결 웨이퍼 패턴과 일치해야 함
    waferInput.value = String(data.id)
  } catch {
    waferError.value = `웨이퍼 #${id}을(를) 찾을 수 없습니다.`
  }
}

watch(() => props.id, async (id) => {
  ready = false
  Object.assign(form, emptyForm())
  wafer.value = null
  waferInput.value = ''
  suggestion.value = null
  loadError.value = ''
  if (id) {
    loading.value = true
    try {
      const { data } = await api.get(`/reports/${id}/`)
      if (auth.user && data.author?.id !== auth.user.id) {
        loadError.value = '본인이 작성한 사례만 수정할 수 있습니다.'
        return
      }
      for (const key of Object.keys(form)) form[key] = data[key] ?? ''
      form.process_step = data.process_step ? String(data.process_step) : ''
      if (data.wafer) await attachWafer(data.wafer)
    } catch (cause) {
      loadError.value = cause.response?.status === 404 ? '사례를 찾을 수 없습니다.' : '사례를 불러오지 못했습니다.'
    } finally {
      loading.value = false
    }
  } else if (/^[1-9][0-9]*$/.test(route.query.wafer ?? '')) {
    // 웨이퍼 상세의 '이 웨이퍼로 사례 작성' 링크 → ?wafer=<id>
    await attachWafer(route.query.wafer)
    if (wafer.value) {
      form.title = `${formatPattern(wafer.value.failure_type)} 불량 분석 - ${wafer.value.lot_name} #${wafer.value.wafer_index}`
      memo.value = `${wafer.value.lot_name} 웨이퍼 ${wafer.value.wafer_index}번, ${formatPattern(wafer.value.failure_type)} 패턴, 수율 ${formatYield(wafer.value.yield_rate)}, 불량 다이 ${wafer.value.defect_count}개.\n`
    }
  }
  dirty.value = false
  ready = true
}, { immediate: true })

watch(form, () => { if (ready) dirty.value = true }, { deep: true })

onBeforeRouteLeave(() => {
  if (auth.isAuthenticated && dirty.value && !saving.value) {
    return window.confirm('저장하지 않은 내용이 있습니다. 이 화면을 나갈까요?')
  }
})

function applyWaferInput() {
  const raw = waferInput.value.trim()
  if (raw && !/^[1-9][0-9]*$/.test(raw)) {
    waferError.value = '웨이퍼 번호는 숫자로 입력해 주세요.'
    return
  }
  attachWafer(raw)
}

async function askAi(mode) {
  aiError.value = ''
  suggestion.value = null
  const payload = mode === 'draft'
    ? { mode, memo: memo.value }
    : { mode, sections: Object.fromEntries(SECTIONS.map(({ key }) => [key, form[key]])) }
  aiBusy.value = mode
  try {
    const { data } = await api.post('/ai/report-drafts/', payload, { timeout: 60000 })
    suggestion.value = data
  } catch (cause) {
    const status = cause.response?.status
    aiError.value = status === 502
      ? 'AI 응답을 받지 못했습니다. 잠시 후 다시 시도해 주세요.'
      : cause.code === 'ECONNABORTED'
        ? 'AI 응답이 너무 오래 걸려 중단했습니다. 다시 시도해 주세요.'
        : apiError(cause, 'AI 작성 보조를 사용할 수 없습니다.')
  } finally {
    aiBusy.value = ''
  }
}

function applySection(key) {
  form[key] = suggestion.value.sections[key] ?? ''
}
function applyAll() {
  for (const { key } of SECTIONS) {
    const value = suggestion.value.sections[key]
    // AI가 비워 둔 섹션('(작성 필요)')은 기존 입력을 지우지 않도록 건너뛴다
    if (typeof value === 'string' && value.trim() && !PLACEHOLDER.test(value)) form[key] = value
  }
  suggestion.value = null
}
function changed(key) {
  return (suggestion.value?.sections?.[key] ?? '') !== form[key]
}

async function submit() {
  saveError.value = ''
  if (!form.title.trim()) { saveError.value = '제목을 입력해 주세요.'; return }
  if (!form.failure_type) { saveError.value = '불량 패턴을 선택해 주세요.'; return }
  if (!hasBody.value) { saveError.value = '본문 섹션을 하나 이상 작성해 주세요.'; return }
  const body = {
    ...form,
    title: form.title.trim(),
    process_step: form.process_step ? Number(form.process_step) : null,
    wafer: form.wafer || null,
  }
  saving.value = true
  try {
    const { data } = isEdit.value
      ? await api.patch(`/reports/${props.id}/`, body)
      : await api.post('/reports/', body)
    dirty.value = false
    await router.replace({ name: 'report-detail', params: { id: data.id } })
  } catch (cause) {
    saveError.value = apiError(cause, '사례를 저장하지 못했습니다.')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <section class="analytics-page" aria-labelledby="report-form-title">
    <RouterLink class="analytics-back" :to="isEdit ? { name: 'report-detail', params: { id } } : { name: 'reports' }">← 돌아가기</RouterLink>
    <h1 id="report-form-title">{{ isEdit ? '사례 수정' : '사례 작성' }}</h1>
    <p v-if="loading" role="status">사례를 불러오는 중입니다.</p>
    <p v-else-if="loadError" class="form-error" role="alert">{{ loadError }}</p>

    <div v-else class="report-form-layout">
      <form class="analytics-card member-form report-form" @submit.prevent="submit">
        <label for="rf-title">제목</label>
        <input id="rf-title" v-model="form.title" maxlength="100" required />

        <fieldset class="report-form-row">
          <legend>분석 대상</legend>
          <label>연결 웨이퍼 번호 <small>(선택)</small>
            <span class="report-inline">
              <input v-model="waferInput" inputmode="numeric" placeholder="예: 42" @keydown.enter.prevent="applyWaferInput" />
              <button class="nav-action" type="button" @click="applyWaferInput">연결</button>
              <button v-if="wafer" class="nav-action" type="button" @click="waferInput = ''; attachWafer('')">해제</button>
            </span>
          </label>
          <p v-if="wafer" class="form-notice">
            <RouterLink :to="{ name: 'wafer-detail', params: { id: wafer.id } }">{{ wafer.lot_name }} #{{ wafer.wafer_index }}</RouterLink>
            · {{ formatPattern(wafer.failure_type) }} · 수율 {{ formatYield(wafer.yield_rate) }}
          </p>
          <p v-if="waferError" class="form-error">{{ waferError }}</p>
          <label>불량 패턴
            <select v-model="form.failure_type" :disabled="patternLocked" required>
              <option value="" disabled>선택</option>
              <option v-for="p in PATTERNS" :key="p" :value="p">{{ formatPattern(p) }}</option>
            </select>
            <small v-if="patternLocked">연결한 웨이퍼의 패턴으로 고정됩니다.</small>
          </label>
          <label>의심 공정
            <select v-model="form.process_step">
              <option value="">선택 안 함</option>
              <option v-for="s in steps" :key="s.id" :value="String(s.id)">{{ s.name }}</option>
            </select>
          </label>
        </fieldset>

        <template v-for="section in SECTIONS" :key="section.key">
          <label :for="`rf-${section.key}`">{{ section.label }} <small>{{ section.hint }}</small></label>
          <textarea :id="`rf-${section.key}`" v-model="form[section.key]" rows="4" maxlength="3000"></textarea>
        </template>

        <p v-if="saveError" class="form-error" role="alert">{{ saveError }}</p>
        <button class="report-primary" type="submit" :disabled="saving">{{ saving ? '저장 중…' : (isEdit ? '수정 저장' : '사례 등록') }}</button>
      </form>

      <aside class="analytics-card report-ai" aria-labelledby="ai-title">
        <h2 id="ai-title">AI 작성 보조</h2>
        <p class="muted">AI 제안은 참고용입니다. 숫자·원인은 반드시 데이터로 확인한 뒤 적용하세요.</p>

        <label for="ai-memo"><strong>현장 메모 → 8D 초안</strong></label>
        <textarea id="ai-memo" v-model="memo" rows="5" maxlength="3000" placeholder="예: 3번 로트 웨이퍼 가장자리에 링 모양 불량, CMP 후 측정에서 발견, 패드 교체 후 개선"></textarea>
        <button class="report-primary" type="button" :disabled="Boolean(aiBusy) || !memo.trim()" @click="askAi('draft')">
          {{ aiBusy === 'draft' ? 'AI가 초안을 쓰는 중…' : 'AI 초안 만들기' }}
        </button>

        <p class="report-ai-divider"><strong>작성한 문장 다듬기</strong></p>
        <button class="nav-action" type="button" :disabled="Boolean(aiBusy) || !hasBody" @click="askAi('proofread')">
          {{ aiBusy === 'proofread' ? '문장을 다듬는 중…' : '문장 다듬기' }}
        </button>

        <p v-if="aiError" class="form-error" role="alert">{{ aiError }}</p>

        <div v-if="suggestion" class="report-ai-result" aria-live="polite">
          <p :class="suggestion.is_mock ? 'form-error' : 'form-notice'">{{ suggestion.notice }}</p>
          <p class="muted">모델 {{ suggestion.model_name }}<template v-if="suggestion.total_tokens"> · 토큰 {{ suggestion.total_tokens }}</template></p>
          <ul v-if="suggestion.changes?.length" class="report-ai-changes">
            <li v-for="(change, i) in suggestion.changes" :key="i">{{ change }}</li>
          </ul>
          <div v-for="section in SECTIONS" :key="section.key" class="report-ai-section">
            <template v-if="suggestion.sections?.[section.key]">
              <p class="report-ai-label">
                <strong>{{ section.label }}</strong>
                <button v-if="changed(section.key)" class="nav-action" type="button" @click="applySection(section.key)">이 섹션 적용</button>
                <span v-else class="muted">적용됨</span>
              </p>
              <p class="report-ai-text">{{ suggestion.sections[section.key] }}</p>
            </template>
          </div>
          <div class="report-inline">
            <button class="report-primary" type="button" @click="applyAll">모두 적용</button>
            <button class="nav-action" type="button" @click="suggestion = null">닫기</button>
          </div>
        </div>
      </aside>
    </div>
  </section>
</template>

<style scoped>
.report-primary {
  width: fit-content; min-height: 2.5rem; padding: 0.5rem 0.9rem; color: var(--on-link); background: var(--link);
  border: 1px solid var(--link); border-radius: 0.35rem; font: inherit; cursor: pointer;
}
.report-form-layout { display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(280px, 1fr); gap: 1rem; align-items: start; }
.report-form { margin-top: 0; }
.report-form-row { display: grid; gap: 0.6rem; }
.report-form-row label { display: grid; gap: 0.3rem; font-weight: 650; font-size: 0.92rem; }
.report-form-row input, .report-form-row select, .report-ai textarea {
  padding: 0.55rem 0.7rem; border: 1px solid var(--field-line); border-radius: 0.35rem; font: inherit;
}
.report-inline { display: flex; flex-wrap: wrap; gap: 0.4rem; align-items: center; }
.report-inline input { flex: 1 1 8rem; }
.report-ai { position: sticky; top: 1rem; display: grid; gap: 0.55rem; }
.report-ai textarea { width: 100%; box-sizing: border-box; resize: vertical; }
.report-ai-divider { margin: 0.6rem 0 0; padding-top: 0.6rem; border-top: 1px solid var(--line); }
.report-ai-result { display: grid; gap: 0.5rem; margin-top: 0.4rem; padding-top: 0.6rem; border-top: 1px solid var(--line); }
.report-ai-changes { margin: 0; padding-left: 1.1rem; color: var(--subtle); font-size: 0.9rem; }
.report-ai-label { display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; margin: 0; }
.report-ai-text { margin: 0.2rem 0 0; padding: 0.5rem 0.6rem; border-radius: 0.35rem; background: var(--tint); white-space: pre-wrap; font-size: 0.92rem; line-height: 1.55; }
@media (max-width: 860px) {
  .report-form-layout { grid-template-columns: 1fr; }
  .report-ai { position: static; }
}
</style>

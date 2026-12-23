<script setup>
import { computed, inject, ref, watch } from 'vue'

import { apiKey } from '../api/client.js'
import { accountApi, accountError, profileFields } from '../api/accounts.js'
import ProfileFields from '../components/ProfileFields.vue'
import ProfileAvatar from '../components/ProfileAvatar.vue'
import ProfileActivity from '../components/ProfileActivity.vue'
import { formatPattern } from '../utils/waferFormat.js'
import { useAuthStore } from '../stores/auth.js'

const props = defineProps({ username: { type: String, required: true } })
const accounts = accountApi(inject(apiKey))
const auth = useAuthStore()
const isOwner = computed(() => auth.user?.username === props.username)
const profile = ref(null)
const form = ref(profileFields())
const editing = ref(false)
const steps = ref([])
const person = computed(() => isOwner.value ? auth.user : profile.value)
const interests = computed(() => isOwner.value
  ? steps.value.filter(step => person.value.interest_steps.includes(step.id)).map(step => step.name)
  : profile.value.interest_step_names ?? [])

function edit() {
  form.value = profileFields(auth.user)
  editing.value = true
  saveError.value = notice.value = ''
}
const loading = ref(true)
const loadingSteps = ref(false)
const stepsFailed = ref(false)
const saving = ref(false)
const processing = ref(false)
const loadError = ref('')
const saveError = ref('')
const notice = ref('')
const reload = ref(0)
let activeView

watch([() => props.username, () => auth.sessionId, reload], async ([username], _, onCleanup) => {
  const controller = new AbortController()
  activeView = controller
  onCleanup(() => controller.abort())
  const { signal } = controller
  profile.value = null
  editing.value = false
  loadError.value = ''
  saveError.value = ''
  notice.value = ''
  loading.value = true
  loadingSteps.value = false
  stepsFailed.value = false
  steps.value = []
  saving.value = false
  const ownProfile = isOwner.value

  try {
    const publicRequest = accounts.profile(username, signal)
    const [result, own] = await Promise.all([publicRequest, ownProfile ? accounts.me(signal) : null])
    if (signal.aborted) return
    profile.value = result.data
    if (own) auth.user = own.data
  } catch (error) {
    if (signal.aborted) return
    loadError.value = error.response?.status === 404
      ? '사용자를 찾을 수 없습니다.'
      : accountError(error, '프로필을 불러오지 못했습니다.')
  } finally {
    if (!signal.aborted) loading.value = false
  }

  if (!ownProfile || !profile.value || signal.aborted) return
  loadingSteps.value = true
  try {
    const { data } = await accounts.steps(signal)
    if (!signal.aborted) steps.value = data
  } catch {
    if (!signal.aborted) stepsFailed.value = true
  } finally {
    if (!signal.aborted) loadingSteps.value = false
  }
}, { immediate: true })

async function save() {
  if (saving.value || processing.value || !isOwner.value) return
  saving.value = true
  saveError.value = ''
  notice.value = ''
  const { signal } = activeView
  const details = profileFields(form.value)
  if (details.avatar_image === auth.user.avatar_image) delete details.avatar_image
  if (loadingSteps.value || stepsFailed.value) delete details.interest_steps
  try {
    const { data } = await accounts.updateProfile(details, signal)
    if (signal.aborted) return
    auth.user = data
    editing.value = false
    notice.value = '프로필을 저장했습니다.'
  } catch (error) {
    if (!signal.aborted) saveError.value = accountError(error, '프로필을 저장하지 못했습니다.')
  } finally {
    if (!signal.aborted) saving.value = false
  }
}
</script>

<template>
  <section class="analytics-page profile" aria-labelledby="profile-title">
    <h1 id="profile-title">{{ editing ? '프로필 수정' : isOwner ? '내 프로필' : '프로필' }}</h1>
    <p v-if="loading" role="status">프로필을 불러오는 중입니다.</p>
    <template v-else-if="loadError">
      <p class="form-error" role="alert">{{ loadError }}</p>
      <button type="button" @click="reload += 1">다시 시도</button>
    </template>
    <template v-else-if="profile">
      <form v-if="isOwner && editing" class="member-form analytics-card" @submit.prevent="save">
        <ProfileFields v-model="form" v-model:processing="processing" :steps="steps" :busy="loadingSteps" :unavailable="stepsFailed" />
        <p v-if="saveError" class="form-error" role="alert">{{ saveError }}</p>
        <div class="actions">
          <button type="button" class="nav-action" :disabled="saving || processing" @click="editing=false">취소</button>
          <button type="submit" class="nav-action save" :disabled="saving || processing">{{ saving ? '저장 중…' : '변경사항 저장' }}</button>
        </div>
      </form>
      <template v-else>
        <p v-if="notice" class="form-notice" role="status">{{ notice }}</p>
        <section class="analytics-card">
          <div class="identity">
            <ProfileAvatar :pattern="person.avatar" :photo="person.avatar_image" />
            <div class="name">
              <h2>{{ person.nickname || person.username }}</h2>
              <span class="muted">@{{ person.username }}</span>
            </div>
            <button v-if="isOwner" class="nav-action" @click="edit">프로필 수정</button>
          </div>
          <p class="details">
            <span v-if="person.affiliation_type">{{ person.affiliation_type }}</span>
            <span v-if="person.affiliation">{{ person.affiliation }}<small v-if="isOwner && !person.show_affiliation"> (비공개)</small></span>
            <span v-if="person.role">{{ person.role }}</span>
            <span v-if="person.experience">{{ person.experience }}<small v-if="isOwner && !person.show_experience"> (비공개)</small></span>
          </p>
          <p v-if="person.bio" class="profile-bio">{{ person.bio }}</p>
          <div v-if="interests.length || person.interest_patterns?.length" class="interests">
            <small v-if="isOwner && !person.show_interests" class="muted">관심 분야 비공개</small>
            <div v-if="interests.length"><strong>관심 공정</strong><span v-for="step in interests" :key="step">{{ step }}</span></div>
            <div v-if="person.interest_patterns?.length"><strong>관심 패턴</strong>
              <span v-for="pattern in person.interest_patterns" :key="pattern">{{ formatPattern(pattern) }}</span>
            </div>
          </div>
          <dl class="analytics-metrics">
            <div><dt>작성 사례</dt><dd>{{ profile.report_count }}</dd></div>
            <div><dt>받은 좋아요</dt><dd>{{ profile.received_likes }}</dd></div>
            <div><dt>팔로워</dt><dd>{{ profile.follower_count }}</dd></div>
            <div><dt>팔로잉</dt><dd>{{ profile.following_count }}</dd></div>
          </dl>
        </section>
        <ProfileActivity :key="username" :username="username" :owner="isOwner" />
      </template>
    </template>
  </section>
</template>

<style scoped>
.profile { max-width: 56rem; margin:auto; }
.member-form { margin:0 auto; width:min(100%,44rem); }
.identity,.details,.interests div,.actions {display:flex; align-items:center; flex-wrap:wrap; gap:.8rem;}
.identity h2 { margin:0 0 .25rem; font-size:1.6rem; }
.name { flex:1; min-width:7rem; overflow-wrap:anywhere; }
.details { overflow-wrap:anywhere; }
.details span+span { border-left:1px solid var(--line); padding-left:.8rem; }
.interests span { background:var(--tint); padding:.3rem .7rem; border-radius:1rem; font-size:.9rem; }
.interests div { margin-top:.6rem; gap:.5rem; }
.analytics-metrics { margin-top:1.4rem; grid-template-columns:repeat(4,1fr); }
.analytics-metrics div { padding:.8rem; background:var(--page); }
.actions { justify-content:flex-end; }
.save { background:var(--accent); color:var(--on-accent); border-color:var(--accent); }
@media(max-width:600px){.analytics-metrics { grid-template-columns:repeat(2,1fr); }}
</style>

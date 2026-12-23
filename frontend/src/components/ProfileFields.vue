<script setup>
import { inject, onUnmounted, ref } from 'vue'
import { accountApi } from '../api/accounts.js'
import { apiKey } from '../api/client.js'
import { formatPattern } from '../utils/waferFormat.js'
import InterestSteps from './InterestSteps.vue'
import ProfileAvatar from './ProfileAvatar.vue'

const form = defineModel({ type: Object, required: true })
const processing = defineModel('processing', { type: Boolean, required: true })
const picker = ref(null)
const photoError = ref('')
async function choosePhoto(event) {
  const file = event.target.files[0]
  event.target.value = ''
  if (!file) return
  photoError.value = ''
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size > 5 * 1024 * 1024) {
    photoError.value = '5MB 이하의 JPG, PNG, WebP 파일을 선택해 주세요.'
    return
  }
  processing.value = true
  let bitmap
  try {
    bitmap = await createImageBitmap(file)
    const side = Math.min(bitmap.width, bitmap.height)
    const canvas = document.createElement('canvas')
    canvas.width = canvas.height = 256
    const ctx = canvas.getContext('2d')
    ctx.imageSmoothingQuality = 'high'
    ctx.drawImage(bitmap, (bitmap.width - side) / 2, (bitmap.height - side) / 2, side, side, 0, 0, 256, 256)
    form.value.avatar_image = canvas.toDataURL('image/png')
  } catch {
    photoError.value = '사진을 읽을 수 없습니다. 다른 파일을 선택해 주세요.'
  } finally {
    bitmap?.close()
    processing.value = false
  }
}
defineProps({ steps: Array, busy: Boolean, unavailable: Boolean })
const options = ref(null)
const failed = ref(false)
const controller = new AbortController()
const accounts = accountApi(inject(apiKey))
async function load() {
  failed.value = false
  try {
    options.value = (await accounts.options(controller.signal)).data
  } catch {
    if (!controller.signal.aborted) failed.value = true
  }
}
load()
onUnmounted(() => controller.abort())
</script>

<template>
  <h2>프로필 정보 <small>선택</small></h2>
  <small>아바타, 닉네임, 소속 유형, 직무와 소개는 공개됩니다. 나중에 수정할 수 있어요.</small>
  <div v-if="failed" role="alert">선택 항목을 불러오지 못했습니다. <button type="button" @click="load">다시 시도</button></div>
  <p v-else-if="!options" role="status">선택 항목을 불러오는 중입니다.</p>
  <fieldset :disabled="processing">
    <legend>프로필 사진</legend>
    <div class="photo">
      <ProfileAvatar :pattern="form.avatar" :photo="form.avatar_image" />
      <input ref="picker" type="file" hidden accept="image/jpeg,image/png,image/webp" @change="choosePhoto" />
      <button type="button" class="nav-action" @click="picker.click()">{{ form.avatar_image ? '사진 변경' : '사진 올리기' }}</button>
      <button v-if="form.avatar_image" type="button" class="nav-action" @click="form.avatar_image=''; photoError=''">사진 삭제</button>
    </div>
    <small>JPG, PNG, WebP · 최대 5MB. 사진 중앙을 정사각형으로 잘라 공개 프로필에 표시합니다.</small>
    <p v-if="processing" role="status">사진 준비 중…</p>
    <p v-if="photoError" class="form-error" role="alert">{{ photoError }}</p>
    <p v-if="options" class="fallback">{{ form.avatar_image ? '사진 삭제 시 사용할 기본 아바타' : '기본 아바타' }}</p>
    <div v-if="options" class="avatars">
      <label v-for="pattern in options.avatar" :key="pattern">
        <input v-model="form.avatar" type="radio" name="avatar" :value="pattern" />
        <ProfileAvatar :pattern="pattern" />{{ pattern }}
      </label>
    </div>
  </fieldset>
  <label for="profile-nickname">닉네임</label>
  <input id="profile-nickname" v-model.trim="form.nickname" autocomplete="nickname" maxlength="30" />
  <div v-if="options" class="fields">
    <label>소속 유형
      <select v-model="form.affiliation_type"><option value="">선택 안 함</option>
        <option v-for="item in options.affiliation_type" :key="item">{{ item }}</option>
      </select>
    </label>
    <label>소속명
      <input v-model.trim="form.affiliation" maxlength="80" placeholder="학교, 회사 또는 기관명" autocomplete="organization" />
    </label>
    <label>직무
      <select v-model="form.role"><option value="">선택 안 함</option>
        <option v-for="item in options.role" :key="item">{{ item }}</option>
      </select>
    </label>
    <label>경력
      <select v-model="form.experience"><option value="">선택 안 함</option>
        <option v-for="item in options.experience" :key="item">{{ item }}</option>
      </select>
    </label>
  </div>
  <label for="profile-bio">자기소개</label>
  <textarea id="profile-bio" v-model="form.bio" rows="3" placeholder="관심 분야나 분석 경험을 소개해 주세요."></textarea>
  <InterestSteps v-model="form.interest_steps" :steps="steps" :busy="busy" :unavailable="unavailable" />
  <fieldset v-if="options">
    <legend>관심 불량 패턴</legend>
    <div class="step-options">
      <label v-for="item in options.interest_patterns" :key="item" class="step-option">
        <input v-model="form.interest_patterns" type="checkbox" :value="item" />{{ formatPattern(item) }}
      </label>
    </div>
  </fieldset>
  <fieldset>
    <legend>공개 범위</legend>
    <div class="step-options">
      <label class="step-option"><input type="checkbox" v-model="form.show_affiliation" />소속명 공개</label>
      <label class="step-option"><input type="checkbox" v-model="form.show_experience" />경력 공개</label>
      <label class="step-option"><input type="checkbox" v-model="form.show_interests" />관심 공정·패턴 공개</label>
    </div>
  </fieldset>
</template>

<style scoped>
.photo { display:flex; flex-wrap:wrap; align-items:center; gap:.75rem; margin:.5rem 0; }
.photo button { margin:0; font-size:.9rem; }
.fallback { font-size:.9rem; font-weight:600; margin:.8rem 0 .3rem; }
.fields { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,13rem),1fr)); gap:1rem; }
.fields label { display:grid; gap:.45rem; font-weight:600; min-width:0; }
.fields input, select { width:100%; min-width:0; padding:.65rem; border-radius:.4rem; border:1px solid var(--field-line); font:inherit; font-weight:400; }
.avatars { display:flex; flex-wrap:wrap; gap:.6rem; }
.avatars label { display:grid; justify-items:center; flex:1; gap:.4rem; padding:.55rem; cursor:pointer; font-size:.85rem; border:1px solid transparent; border-radius:.6rem; }
.avatars label:has(:checked) { border-color:var(--link); background:var(--tint); }
.avatars input { position:absolute; opacity:0; }
.avatars label:focus-within { outline:2px solid var(--link); }
.avatars .avatar { width:3rem; }
</style>

<script setup>
defineProps({
  steps: { type: Array, required: true },
  busy: Boolean,
  unavailable: Boolean,
})

const selected = defineModel({ type: Array, required: true })
</script>

<template>
  <fieldset :disabled="busy || unavailable">
    <legend>관심 공정 <small>선택</small></legend>
    <p v-if="busy" role="status" class="muted">공정 목록을 불러오는 중입니다.</p>
    <p v-else-if="unavailable" class="muted">공정 목록을 불러올 수 없습니다.</p>
    <p v-else-if="!steps.length" class="muted">등록된 공정이 없습니다.</p>
    <div v-else class="step-options">
      <label v-for="step in steps" :key="step.id" class="step-option">
        <input v-model="selected" type="checkbox" :value="step.id" />
        {{ step.name }}
      </label>
    </div>
  </fieldset>
</template>

<script setup>
import { inject, onMounted, onUnmounted, ref, computed } from 'vue'
import WaferMapCanvas from './WaferMapCanvas.vue'
import { apiKey } from '../api/client.js'
import { formatYield } from '../utils/waferFormat.js'

const api = inject(apiKey)
const samples = ref([])
const index = ref(0)
const selected = computed(() => samples.value[index.value])
const paused = ref(window.matchMedia('(prefers-reduced-motion: reduce)').matches)
const hover = ref(false)
const ready = ref(false)
const controller = new AbortController()
let timer

onMounted(async () => {
  // Representative Center, Donut and Edge-Ring examples in the WM-811K fixture.
  const results = await Promise.allSettled([494, 340, 157].map(id =>
    api.get('/wafers/' + id + '/', { skipAuth: true, signal: controller.signal })))
  if (controller.signal.aborted) return
  samples.value = results.filter(r => r.value?.data.map_data?.length).map(r => r.value.data)
  ready.value = true
  timer = setInterval(() => {
    if (!paused.value && !hover.value && samples.value.length) index.value = (index.value + 1) % samples.value.length
  }, 7000)
})
onUnmounted(() => { controller.abort(); clearInterval(timer) })

</script>

<template>
  <div class="viewer" @mouseenter="hover=true" @mouseleave="hover=false">
    <template v-if="samples.length">
      <RouterLink class="disc" :to="'/wafers/'+samples[index].id" :aria-label="'웨이퍼 '+samples[index].id+' 상세 보기'">
        <WaferMapCanvas preview :map-data="selected.map_data" :width="selected.width" :height="selected.height" />
        <span v-if="!paused" class="scan"></span>
      </RouterLink>
      <div class="legend"><span>정상 다이</span><span>불량 다이</span></div>
      <div class="caption">
        <RouterLink :to="'/wafers/'+samples[index].id">#{{ samples[index].id }} · {{ samples[index].failure_type }} ↗</RouterLink>
        <span>수율 {{ formatYield(samples[index].yield_rate) }}</span>
        <div v-if="samples.length > 1" class="controls">
          <button v-for="(s,i) in samples" :key="s.id" :aria-label="s.failure_type" :aria-pressed="index===i" @click="index=i; paused=true"></button>
          <button :aria-label="paused ? '자동 재생' : '일시 정지'" @click="paused=!paused">{{ paused ? '▶' : 'Ⅱ' }}</button>
        </div>
      </div>
    </template>
    <p v-else role="status">{{ ready ? '웨이퍼 예시를 불러오지 못했습니다.' : '웨이퍼를 불러오는 중입니다.' }}</p>
  </div>
</template>

<style scoped>
.viewer { display:grid; justify-items:center; align-content:center; gap:34px; min-height: 320px; }
.disc { position:relative; width:min(80%, 404px); aspect-ratio:1; border-radius:50%; }
.disc :deep(canvas) { background:transparent; width:100%; }
.legend { display:flex; gap:20px; font-size:13px; color:var(--subtle); margin:5px 0 -24px; }
.legend span::before { content:""; display:inline-block; width:11px; height:11px; margin-right:7px; background:var(--die-pass);box-shadow:0 0 0 1px var(--steel); }
.legend span+span::before { background:var(--die-fail); }
.scan { position:absolute; inset:0; border-radius:50%; overflow:hidden; }
.scan::before { content:""; display:block; height:24%; background:linear-gradient(transparent,#cad0e018); border-bottom:1px solid var(--mist); animation:sweep 7s linear infinite; }
@keyframes sweep { from {transform:translateY(-110%)} 65%,to {transform:translateY(440%)} }
.caption,.controls {display:flex; align-items:center; justify-content:center; flex-wrap:wrap;}
.caption {gap: 4px 16px; color:var(--subtle); font-size:14px;}
.caption a {color:var(--accent); text-decoration:none; font-weight:650;}
.controls button {cursor:pointer; color:var(--text); background:none; border:0; width:25px; height:32px;}
.controls button[aria-pressed]::before {content:""; display:block; height:7px; width:7px; border-radius:50%; background:var(--steel);}
.controls button[aria-pressed=true]::before {background:var(--accent);}
</style>

<script setup>
// SPC 관리도 (WBS 3.6, FR-13)
// - 차트 라이브러리 없이 SVG 로 그린다 (package.json 을 건드리지 않아 충돌이 없음)
// - 결측값(value=null)은 선을 끊어서 그린다
// - 관리 한계(UCL/LCL)를 넘은 점은 빨간 점, Fail 샘플은 아래쪽 눈금으로 표시
import { computed, ref } from 'vue'

const props = defineProps({
  spc: { type: Object, required: true }, // GET /secom/variables/{index}/spc/ 응답
  showFail: { type: Boolean, default: true },
})

const W = 820
const H = 320
const PAD = { left: 64, right: 16, top: 16, bottom: 40 }
const plotW = W - PAD.left - PAD.right
const plotH = H - PAD.top - PAD.bottom

const points = computed(() => props.spc.points || [])

const yRange = computed(() => {
  const vals = points.value.map((p) => p.value).filter((v) => v !== null)
  const extra = [props.spc.ucl, props.spc.lcl, props.spc.mean].filter((v) => v !== null && v !== undefined)
  const all = vals.concat(extra)
  if (!all.length) return [0, 1]
  let lo = Math.min(...all)
  let hi = Math.max(...all)
  if (lo === hi) { lo -= 1; hi += 1 }
  const pad = (hi - lo) * 0.08
  return [lo - pad, hi + pad]
})

const x = (i) => PAD.left + (points.value.length > 1 ? (i / (points.value.length - 1)) * plotW : plotW / 2)
const y = (v) => {
  const [lo, hi] = yRange.value
  return PAD.top + (1 - (v - lo) / (hi - lo)) * plotH
}

// 결측에서 끊긴 선분들
const segments = computed(() => {
  const segs = []
  let cur = []
  points.value.forEach((p, i) => {
    if (p.value === null) {
      if (cur.length) segs.push(cur)
      cur = []
    } else {
      cur.push(`${x(i).toFixed(1)},${y(p.value).toFixed(1)}`)
    }
  })
  if (cur.length) segs.push(cur)
  return segs.map((s) => s.join(' '))
})

const outPoints = computed(() =>
  points.value.map((p, i) => ({ ...p, i })).filter((p) => p.out_of_control),
)
const failTicks = computed(() =>
  points.value.map((p, i) => ({ ...p, i })).filter((p) => p.is_fail),
)

const yTicks = computed(() => {
  const [lo, hi] = yRange.value
  return Array.from({ length: 5 }, (_, k) => lo + ((hi - lo) * k) / 4)
})

const limitLines = computed(() =>
  [
    { key: 'UCL', v: props.spc.ucl, cls: 'limit' },
    { key: '평균', v: props.spc.mean, cls: 'mean' },
    { key: 'LCL', v: props.spc.lcl, cls: 'limit' },
  ].filter((l) => l.v !== null && l.v !== undefined),
)

function fmt(v) {
  if (v === null || v === undefined) return '-'
  const a = Math.abs(v)
  return a !== 0 && (a < 0.01 || a >= 10000) ? v.toExponential(2) : v.toFixed(3)
}

// 마우스 위치의 샘플 표시
const hover = ref(null)
function onMove(e) {
  const rect = e.currentTarget.getBoundingClientRect()
  const sx = ((e.clientX - rect.left) / rect.width) * W
  if (sx < PAD.left || sx > W - PAD.right || !points.value.length) { hover.value = null; return }
  const i = Math.round(((sx - PAD.left) / plotW) * (points.value.length - 1))
  hover.value = { ...points.value[i], i }
}
</script>

<template>
  <div class="spc">
    <svg :viewBox="`0 0 ${W} ${H}`" role="img"
         :aria-label="`변수 ${spc.index} 관리도: 샘플 ${points.length}개, 관리 한계 이탈 ${spc.out_of_control_count}개`"
         @mousemove="onMove" @mouseleave="hover = null">
      <!-- 축 눈금 -->
      <g v-for="t in yTicks" :key="t">
        <line :x1="PAD.left" :x2="W - PAD.right" :y1="y(t)" :y2="y(t)" class="grid" />
        <text :x="PAD.left - 8" :y="y(t)" class="tick" text-anchor="end" dominant-baseline="middle">{{ fmt(t) }}</text>
      </g>
      <!-- 관리 한계·평균 -->
      <g v-for="l in limitLines" :key="l.key">
        <line :x1="PAD.left" :x2="W - PAD.right" :y1="y(l.v)" :y2="y(l.v)" :class="l.cls" />
        <text v-if="l.cls === 'limit'" :x="W - PAD.right - 4" :y="y(l.v) - 4" class="limit-label" text-anchor="end">{{ l.key }} {{ fmt(l.v) }}</text>
      </g>
      <!-- 측정값 -->
      <polyline v-for="(s, k) in segments" :key="k" :points="s" class="series" />
      <!-- 관리 한계 이탈 -->
      <circle v-for="p in outPoints" :key="`o${p.i}`" :cx="x(p.i)" :cy="y(p.value)" r="3.5" class="out" />
      <!-- Fail 샘플 (아래 눈금) -->
      <template v-if="showFail">
        <line v-for="p in failTicks" :key="`f${p.i}`" :x1="x(p.i)" :x2="x(p.i)"
              :y1="H - PAD.bottom + 4" :y2="H - PAD.bottom + 14" class="fail" />
      </template>
      <text :x="PAD.left" :y="H - 8" class="tick">← 측정 시간순 ({{ points.length.toLocaleString() }}개) →</text>
      <!-- 마우스 위치 -->
      <g v-if="hover">
        <line :x1="x(hover.i)" :x2="x(hover.i)" :y1="PAD.top" :y2="H - PAD.bottom" class="cursor" />
        <circle v-if="hover.value !== null" :cx="x(hover.i)" :cy="y(hover.value)" r="4" class="cursor-dot" />
      </g>
    </svg>
    <p class="hover-info" aria-live="polite">
      <template v-if="hover">
        샘플 #{{ hover.sample_no }} · {{ new Date(hover.measured_at).toLocaleString('ko-KR') }} ·
        값 {{ hover.value === null ? '결측' : fmt(hover.value) }} ·
        <b :class="hover.is_fail ? 'fail-text' : ''">{{ hover.is_fail ? 'Fail' : 'Pass' }}</b>
        <span v-if="hover.out_of_control" class="fail-text"> · 관리 한계 이탈</span>
      </template>
      <template v-else>그래프 위에 마우스를 올리면 샘플 정보가 보입니다.</template>
    </p>
    <ul class="legend">
      <li><span class="sw series-sw"></span>측정값 (결측 구간은 끊김)</li>
      <li><span class="sw limit-sw"></span>UCL / LCL (Pass 평균 ± 3σ)</li>
      <li v-if="spc.mean !== null && spc.mean !== undefined"><span class="sw mean-sw"></span>Pass 평균 {{ fmt(spc.mean) }}</li>
      <li><span class="dot"></span>관리 한계 이탈</li>
      <li v-if="showFail"><span class="tick-sw"></span>Fail 샘플</li>
    </ul>
  </div>
</template>

<style scoped>
.spc svg { width: 100%; height: auto; display: block; }
.grid { stroke: var(--line); stroke-width: 1; }
.tick { font-size: 11px; fill: var(--subtle); }
.series { fill: none; stroke: var(--plot); stroke-width: 1; }
.limit { stroke: var(--limit); stroke-width: 1.2; stroke-dasharray: 6 4; }
.mean { stroke: var(--subtle); stroke-width: 1; stroke-dasharray: 2 3; }
.limit-label { font-size: 11px; fill: var(--error); }
.out { fill: var(--limit); }
.fail { stroke: var(--warn); stroke-width: 1.5; }
.cursor { stroke: var(--text); stroke-width: 0.8; stroke-dasharray: 3 3; }
.cursor-dot { fill: var(--surface); stroke: var(--text); stroke-width: 1.5; }
.hover-info { min-height: 1.5em; margin: 6px 0; font-size: 13px; color: var(--text); }
.fail-text { color: var(--error); }
.legend { display: flex; flex-wrap: wrap; gap: 14px; list-style: none; padding: 0; margin: 0; font-size: 12px; color: var(--subtle); }
.legend li { display: flex; align-items: center; gap: 6px; }
.sw { width: 18px; height: 0; border-top: 2px solid; display: inline-block; }
.series-sw { border-color: var(--plot); }
.limit-sw { border-color: var(--limit); border-top-style: dashed; }
.mean-sw { border-color: var(--subtle); border-top-style: dotted; }
.dot { width: 7px; height: 7px; border-radius: 50%; background: var(--limit); display: inline-block; }
.tick-sw { width: 2px; height: 10px; background: var(--warn); display: inline-block; }
</style>

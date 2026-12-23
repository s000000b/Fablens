<script setup>
import { computed, ref, watchEffect } from 'vue'

const props = defineProps({
  mapData: { type: Array, required: true },
  width: { type: Number, required: true },
  height: { type: Number, required: true },
  compact: Boolean,
  preview: Boolean,
})

const dies = [
  { label: '빈 영역', color: 'var(--die-empty)' },
  { label: '정상 다이', color: 'var(--die-pass)' },
  { label: '불량 다이', color: 'var(--die-fail)' },
]
const canvas = ref(null)
const drawFailed = ref(false)

const counts = computed(() => {
  if (!Number.isInteger(props.width) || !Number.isInteger(props.height) ||
      props.width < 1 || props.height < 1 || props.mapData.length !== props.height) {
    return null
  }
  const counts = [0, 0, 0]
  for (const row of props.mapData) {
    if (!Array.isArray(row) || row.length !== props.width) return null
    for (const value of row) {
      if (!Number.isInteger(value) || value < 0 || value >= dies.length) return null
      counts[value] += 1
    }
  }
  return counts
})

// 실제 웨이퍼는 원형이다. WM-811K 는 다이가 직사각형인 웨이퍼도 있어서
// 다이 1개를 정사각형 1칸으로 그리면 타원으로 늘어난다 → 맵 전체를 정사각형 틀에 맞춘다.
const displayWidth = computed(() => (props.compact ? 112 : 480))
// Keep enough backing pixels for rounded edges even on dense thumbnail maps.
const resolution = computed(() => props.preview ? 1200 : Math.max(
  Math.round(displayWidth.value * Math.max(1, window.devicePixelRatio)),
  Math.min(1024, Math.max(props.width, props.height) * 5),
))

watchEffect(() => {
  drawFailed.value = false
  if (!counts.value || !canvas.value) return

  const ctx = canvas.value.getContext('2d')
  if (!ctx) {
    drawFailed.value = true
    return
  }
  const style = getComputedStyle(canvas.value)
  const color = key => style.getPropertyValue(key).trim()
  const colors = [null, color('--die-pass'), color('--die-fail')]
  const side = canvas.value.width
  if (props.preview) {
    const light = ctx.createLinearGradient(0, side * .15, side, side * .85)
    const base = colors[1]
    const shadow = `color-mix(in srgb, ${base} 60%, ${color('--ink')})`
    const mid = `color-mix(in srgb, ${base} 82%, ${color('--ink')})`
    for (const [position, tone] of [
      [0, shadow], [.19, mid], [.31, base], [.42, mid],
      [.58, shadow], [.75, mid], [.86, base], [1, mid],
    ]) light.addColorStop(position, tone)
    colors[1] = light
  }
  const dx = side / props.width
  const dy = side / props.height
  const gap = Math.max(1, Math.round(Math.min(dx, dy) * .1))
  ctx.clearRect(0, 0, side, side)
  props.mapData.forEach((row, y) => row.forEach((value, x) => {
    if (!value) return
    const left = Math.round(x * dx)
    const top = Math.round(y * dy)
    const width = Math.round((x + 1) * dx) - left
    const height = Math.round((y + 1) * dy) - top
    ctx.fillStyle = colors[value]
    if (props.preview) {
      ctx.fillRect(left, top, width - gap, height - gap)
      return
    }
    // 작은 맵(목록·유사 웨이퍼)은 칸 테두리 효과가 무늬처럼 보여 패턴이 가려진다 → 단색으로 채운다
    if (props.compact) {
      ctx.fillRect(left, top, width, height)
      return
    }
    ctx.save()
    ctx.beginPath()
    ctx.roundRect(left, top, width, height, Math.min(width, height) * .28)
    ctx.clip()
    ctx.fillRect(left, top, width, height)
    const edge = Math.max(1, Math.floor(Math.min(width, height) * .18))
    ctx.fillStyle = 'rgba(255,255,255,.23)'
    ctx.fillRect(left, top, width - edge, edge)
    ctx.fillRect(left, top + edge, edge, height - 2 * edge)
    ctx.fillStyle = 'rgba(0,0,0,.38)'
    ctx.fillRect(left + width - edge, top, edge, height - edge)
    ctx.fillRect(left, top + height - edge, width, edge)
    ctx.restore()
  }))
}, { flush: 'post' })
</script>

<template>
  <div>
    <p v-if="!mapData.length" role="status">표시할 웨이퍼 맵이 없습니다.</p>
    <p v-else-if="!counts" role="alert">웨이퍼 맵 데이터 형식을 확인해 주세요.</p>
    <figure v-else class="wafer-figure">
      <canvas
        v-show="!drawFailed"
        ref="canvas"
        :width="resolution"
        :height="resolution"
        :style="{ '--map-width': displayWidth + 'px' }"
        role="img"
        :aria-label="`웨이퍼 맵. 가로 ${width}, 세로 ${height}. 정상 다이 ${counts[1]}개, 불량 다이 ${counts[2]}개, 빈 영역 ${counts[0]}개.`"
      >
        웨이퍼 맵 요약은 아래 범례에서 확인할 수 있습니다.
      </canvas>
      <p v-if="drawFailed" role="alert">이 브라우저에서 웨이퍼 맵을 그릴 수 없습니다.</p>
      <figcaption v-if="!compact && !preview">
        <ul class="wafer-legend">
          <li v-for="(die, index) in dies" :key="die.label">
            <span class="swatch" :style="{ backgroundColor: die.color }" aria-hidden="true"></span>
            {{ die.label }} <strong>{{ counts[index].toLocaleString('ko-KR') }}</strong>
          </li>
        </ul>
      </figcaption>
    </figure>
  </div>
</template>

<style scoped>
.wafer-figure { margin: 0; }
canvas {
  display: block;
  width: min(100%, var(--map-width));
  aspect-ratio: 1 / 1; /* 가로·세로 칸 수가 달라도 원형으로 표시 */
  background: var(--die-empty);
}
.wafer-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem 1.25rem;
  padding: 0;
  margin: 1rem 0 0;
  list-style: none;
}
.wafer-legend li { display: flex; align-items: center; gap: 0.45rem; }
.swatch { width: 0.9rem; height: 0.9rem; border: 1px solid #a1afba; border-radius: 0.15rem; }
</style>

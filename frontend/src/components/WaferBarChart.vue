<script setup>
import { BarController, BarElement, CategoryScale, Chart, LinearScale, Tooltip } from 'chart.js'
import { inject, ref, watchEffect } from 'vue'

import { formatCount, formatYield } from '../utils/waferFormat.js'

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip)
Chart.defaults.font.family = 'Inter, SUIT, system-ui, sans-serif'
Chart.defaults.font.size = 14

const props = defineProps({
  title: { type: String, required: true },
  points: { type: Array, required: true },
  secondary: Boolean,
  horizontal: Boolean,
  fraction: Boolean,
})

const canvas = ref(null)
const light = inject('lightTheme')
const unavailable = ref(false)
const formatValue = (value) => props.fraction ? formatYield(value) : formatCount(value)

watchEffect((cleanup) => {
  unavailable.value = false
  const target = canvas.value
  if (!target || !props.points.length) return
  const ctx = target.getContext('2d')
  if (!ctx) {
    unavailable.value = true
    return
  }
  const valueAxis = props.horizontal ? 'x' : 'y'
  const categoryAxis = props.horizontal ? 'y' : 'x'
  const valueOptions = props.fraction
    ? { max: 1, ticks: { callback: formatYield } }
    : { ticks: { precision: 0 } }

  const theme = getComputedStyle(target)
  const axis = theme.getPropertyValue('--subtle').trim()
  const grid = theme.getPropertyValue('--chart-grid').trim()
  const chart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: props.points.map(({ label }) => label),
      datasets: [{
        data: props.points.map(({ value }) => value),
        backgroundColor: props.secondary
          ? (light.value ? '#42639a' : '#94b4f5')
          : (light.value ? '#266d7c' : '#67c6cc'),
        borderRadius: 3,
        maxBarThickness: 38,
      }],
    },
    options: {
      indexAxis: categoryAxis,
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      scales: {
        [valueAxis]: { beginAtZero: true, ticks: { ...valueOptions.ticks, color: axis },
          max: valueOptions.max, grid: { color: grid }, border: { color: grid } },
        [categoryAxis]: { ticks: { color: axis }, grid: { display: false }, border: { color: grid } },
      },
      plugins: {
        tooltip: {
          callbacks: { label: (item) => formatValue(item.raw) },
        },
      },
    },
  })
  document.fonts.ready.then(() => {
    if (chart.canvas) chart.update('none')
  })
  cleanup(() => chart.destroy())
}, { flush: 'post' })
</script>

<template>
  <section class="analytics-card">
    <h2>{{ title }}</h2>
    <p v-if="!points.length" class="muted">표시할 데이터가 없습니다.</p>
    <template v-else>
      <p v-if="unavailable" class="muted">차트를 표시할 수 없어 데이터 표를 제공합니다.</p>
      <div v-show="!unavailable" class="chart-area">
        <canvas ref="canvas" role="img" :aria-label="title"></canvas>
      </div>
      <details :open="unavailable">
        <summary>데이터 표</summary>
        <table class="analytics-table">
          <thead><tr><th scope="col">구분</th><th scope="col">{{ fraction ? '비율' : '웨이퍼 수' }}</th></tr></thead>
          <tbody>
            <tr v-for="point in points" :key="point.label">
              <th scope="row">{{ point.label }}</th>
              <td>{{ formatValue(point.value) }}</td>
            </tr>
          </tbody>
        </table>
      </details>
    </template>
  </section>
</template>

<style scoped>
.chart-area { position: relative; height: 16rem; }
.chart-area canvas { max-width: 100%; }
details { margin-top: 0.75rem; }
summary { width: fit-content; cursor: pointer; color: var(--subtle); }
</style>

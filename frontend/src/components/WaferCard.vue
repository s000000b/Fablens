<script setup>
import { useRoute } from 'vue-router'

import { formatPattern, formatYield } from '../utils/waferFormat.js'
import WaferMapCanvas from './WaferMapCanvas.vue'

defineProps({ wafer: { type: Object, required: true } })
const route = useRoute()
</script>

<template>
  <RouterLink class="lot-wafer" :to="{ name: 'wafer-detail', params: { id: wafer.id }, query: route.query }">
    <div class="lot-thumbnail">
      <WaferMapCanvas :map-data="wafer.map_data ?? []" :width="wafer.width" :height="wafer.height" compact />
    </div>
    <strong>웨이퍼 #{{ wafer.id }}</strong>
    <span>{{ wafer.lot_name }} · {{ formatPattern(wafer.failure_type) }}</span>
    <span>수율 {{ formatYield(wafer.yield_rate) }}</span>
    <span v-if="Number.isFinite(wafer.similarity)">유사도 {{ formatYield(wafer.similarity) }}</span>
  </RouterLink>
</template>

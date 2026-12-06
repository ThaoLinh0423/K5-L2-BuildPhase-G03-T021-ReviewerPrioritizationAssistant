<script setup>
import { reasons, colors } from '../constants/review.js'
const p=defineProps({ types:Array, threshold:Number, visibleCount:Number, totalCount:Number, selected:String })
const emit=defineEmits(['update:types','update:threshold','clear','reset'])
function toggle(type){ emit('update:types',p.types.includes(type)?p.types.filter(t=>t!==type):[...p.types,type]) }
</script>
<template>
  <div class="overlay-filters">
    <div class="overlay-filter-line"><b>Overlay AI</b><span class="muted">{{ visibleCount }}/{{ totalCount }} đề xuất</span><button v-if="selected" class="filter-reset" @click="emit('clear')">Bỏ chọn</button><button class="filter-reset" @click="emit('reset')">Đặt lại</button></div>
    <div class="overlay-filter-line"><button v-for="type in reasons" :key="type" class="reason-toggle" :class="{ 'reason-enabled': types.includes(type) }" :style="{ '--reason-color': colors[type] }" :aria-pressed="types.includes(type)" @click="toggle(type)"><i/>{{ type }}</button></div>
    <div class="threshold-row"><label>Ngưỡng xác suất lỗi</label><el-slider :model-value="threshold" :min="0" :max="100" :step="1" :format-tooltip="v=>v+'%'" @update:model-value="v=>emit('update:threshold',v)"/><strong>{{ threshold }}%</strong></div>
  </div>
</template>

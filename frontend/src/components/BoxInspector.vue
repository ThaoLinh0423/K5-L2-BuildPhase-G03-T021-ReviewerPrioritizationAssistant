<script setup>
import { computed } from 'vue'
import { classes, reasons, colors, clone } from '../constants/review.js'
const p = defineProps({ labels: Array, selected: Number, boxes: Array, editing: Boolean, errors: Array, selectedSuggestion: String, totalSuggestions: Number, blind: Boolean })
const emit = defineEmits(['select', 'select-suggestion', 'labels', 'errors'])
const suggestions = computed(() => [...(p.boxes || [])].sort((a,b) => b.error_probability - a.error_probability))
const same = (a,b) => a && b && a.category === b.category && JSON.stringify(a.coordinates) === JSON.stringify(b.coordinates)
function canAccept(b) {
  if (!p.editing) return false
  if (b.status === 'MISSING') return !!b.predicted && !p.labels.some(l => same(l,b.predicted))
  return p.labels.some(l => same(l,b.original)) && (b.status === 'EXTRA' || (!!b.predicted && !same(b.original,b.predicted)))
}
function category(v) { const a = clone(p.labels); if (!a[p.selected]) return; a[p.selected].category = v; emit('labels',a) }
function remove() { emit('labels',p.labels.filter((_,i) => i !== p.selected)); emit('select',-1) }
function accept(b) {
  if (!canAccept(b)) return
  const a = clone(p.labels)
  if (b.status === 'MISSING') a.push(clone(b.predicted))
  else { const i = a.findIndex(l => same(l,b.original)); if (b.status === 'EXTRA') a.splice(i,1); else a[i] = clone(b.predicted) }
  emit('labels',a); emit('errors',[...new Set([...p.errors,b.status])]); emit('select',-1)
}
</script>
<template>
  <aside class="inspector stack refined-inspector">
    <section v-if="!blind">
      <div class="inspector-title"><h3>AI suggestions</h3><span class="count-chip">{{ suggestions.length }}/{{ totalSuggestions }}</span></div>
      <p class="inspector-help">Chọn để định vị box. Xác suất là điểm mô hình, không phải lỗi đã xác nhận.</p>
      <div class="suggestion-list">
        <div v-for="b in suggestions" :key="b.box_id" class="suggestion suggestion-card" :class="{ 'suggestion-active': selectedSuggestion === b.box_id }" :style="{ '--reason-color': colors[b.status] }">
          <button class="suggestion-select" :aria-pressed="selectedSuggestion === b.box_id" @click="emit('select-suggestion', selectedSuggestion === b.box_id ? null : b.box_id)">
            <div class="suggestion-heading"><b class="reason-label">{{ b.status }}</b><strong>{{ (100*b.error_probability).toFixed(1) }}%</strong></div>
            <div class="suggestion-meter"><i :style="{ width: (100*b.error_probability) + '%' }"/></div>
            <div class="suggestion-category">{{ b.original?.category || '—' }} <span>→</span> {{ b.predicted?.category || '—' }}</div>
            <p v-if="selectedSuggestion === b.box_id">{{ b.description }}</p>
          </button>
          <el-button v-if="editing && selectedSuggestion === b.box_id" size="small" :disabled="!canAccept(b)" @click="accept(b)">Áp dụng đề xuất</el-button>
        </div>
        <p v-if="!suggestions.length" class="inspector-empty">Không có đề xuất phù hợp bộ lọc.</p>
      </div>
    </section>
    <section>
      <div class="inspector-title"><h3>Labels</h3><span class="count-chip">{{ labels.length }}</span></div>
      <div class="label-list"><button v-for="(l,i) in labels" :key="i" :class="{ selected: selected === i }" @click="emit('select',i)"><span>{{ i+1 }}</span> {{ l.category }}</button></div>
      <template v-if="editing && labels[selected]"><el-select :model-value="labels[selected].category" @change="category"><el-option v-for="c in classes" :key="c" :value="c"/></el-select><el-button @click="remove">Xóa box</el-button></template>
    </section>
    <section v-if="editing"><h3>Lỗi xác nhận</h3><el-checkbox-group :model-value="errors" @change="emit('errors',$event)"><el-checkbox v-for="r in reasons" :key="r" :value="r">{{ r }}</el-checkbox></el-checkbox-group></section>
  </aside>
</template>

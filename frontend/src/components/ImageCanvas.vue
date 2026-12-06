<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, shallowRef, nextTick } from 'vue'
import { api } from '../api/reviewApi.js'
import { colors } from '../constants/review.js'

const props = defineProps({
  detail: Object, labels: Array, selected: Number, editing: Boolean,
  hideClean: Boolean, blind: Boolean, suggestions: { type: Array, default: () => [] },
  selectedSuggestion: { type: String, default: null }
})
const emit = defineEmits(['select', 'select-suggestion', 'update', 'ready', 'error', 'loading'])
const stage = ref(), transformer = ref(), canvasHost = ref(null)
const image = shallowRef(null), width = ref(800), zoom = ref(1), pos = ref({ x: 0, y: 0 })
const drawing = ref(false), anchor = ref(null), draft = ref(null), hoveredLabel = ref(-1), hoveredSuggestion = ref(null)
let generation = 0, observer
const W = computed(() => width.value)
const H = computed(() => W.value * (props.detail?.height || 720) / (props.detail?.width || 1280))
const rect = l => ({ x: l.coordinates[0] * W.value, y: l.coordinates[1] * H.value,
  width: (l.coordinates[2] - l.coordinates[0]) * W.value, height: (l.coordinates[3] - l.coordinates[1]) * H.value })
const normalize = r => [r.x / W.value, r.y / H.value, (r.x + r.width) / W.value, (r.y + r.height) / H.value].map(x => Math.max(0, Math.min(1, x)))
const overlays = computed(() => props.blind ? [] : props.suggestions.map(b => ({ ...b, label: b.status === 'MISSING' ? b.predicted : b.original || b.predicted })).filter(b => b.label))
const active = computed(() => overlays.value.find(b => b.box_id === props.selectedSuggestion))
const cfg = computed(() => ({ width: W.value, height: H.value, scaleX: zoom.value, scaleY: zoom.value, x: pos.value.x, y: pos.value.y, draggable: !drawing.value && !props.editing }))
const labelVisible = i => props.editing || props.blind || !props.hideClean || props.selected === i
const labelOpacity = i => props.selected === i ? 1 : props.editing || props.blind ? .85 : active.value ? .08 : .2
const overlayOpacity = b => active.value ? (active.value.box_id === b.box_id ? 1 : .12) : hoveredSuggestion.value === b.box_id ? 1 : b.error_probability >= .05 ? .95 : .45
const overlayDash = b => b.status === 'EXTRA' ? [8, 4] : b.status === 'LOOSE' ? [8, 3, 2, 3] : []
function reset() { zoom.value = 1; pos.value = { x: 0, y: 0 } }
function fit() { if (!canvasHost.value) return; const next = Math.max(200, Math.floor(canvasHost.value.clientWidth)); if (next !== width.value) { width.value = next; reset() } }
function setZoom(value, point = { x: W.value / 2, y: H.value / 2 }) {
  const z = Math.max(1, Math.min(5, value)), ratio = z / zoom.value
  pos.value = { x: point.x - (point.x - pos.value.x) * ratio, y: point.y - (point.y - pos.value.y) * ratio }
  zoom.value = z
  if (z === 1) reset()
}
function focus() {
  const b = active.value || [...overlays.value].sort((a, b) => b.error_probability - a.error_probability)[0]
  if (!b) return
  const r = rect(b.label), other = b.predicted && b.original ? rect(b.predicted) : r
  const x = Math.min(r.x, other.x), y = Math.min(r.y, other.y)
  const w = Math.max(r.x + r.width, other.x + other.width) - x, h = Math.max(r.y + r.height, other.y + other.height) - y
  zoom.value = Math.min(4, Math.max(1, Math.min(W.value / (w * 3), H.value / (h * 3))))
  if (zoom.value === 1) { reset(); return }
  pos.value = { x: W.value / 2 - (x + w / 2) * zoom.value, y: H.value / 2 - (y + h / 2) * zoom.value }
}
function selectSuggestion(b) { emit('select-suggestion', b.box_id) }
function tag(l, text) {
  const r = rect(l), font = 12 / zoom.value, pad = 4 / zoom.value
  const x = Math.max(0, Math.min(r.x, W.value - (text.length * font * .63 + pad * 2)))
  const y = Math.max(0, r.y - font - pad * 2)
  return { x, y, text, fontSize: font, padding: pad, fill: '#fff', listening: false }
}
function updateTransformer() {
  const t = transformer.value?.getNode(), node = stage.value?.getNode().findOne('#label-' + props.selected)
  t?.nodes(props.editing && !drawing.value && node ? [node] : [])
}
onMounted(() => { observer = new ResizeObserver(fit); if (canvasHost.value) observer.observe(canvasHost.value); fit() })
onBeforeUnmount(() => { observer?.disconnect(); generation++ })
watch(() => props.detail, d => {
  const token = ++generation; image.value = null; reset(); drawing.value = false; anchor.value = null; draft.value = null; hoveredLabel.value = -1; hoveredSuggestion.value = null
  emit('loading'); if (!d) return
  const img = new Image()
  img.onload = async () => { if (token !== generation) return; image.value = img; await nextTick(); if (token !== generation) return; if (!props.blind) focus(); emit('ready') }
  img.onerror = () => { if (token === generation) emit('error') }
  img.src = api.imageUrl(d.image_id)
}, { immediate: true })
watch(() => [props.selected, props.editing, props.labels.length, props.hideClean, drawing.value], updateTransformer, { flush: 'post' })
watch(() => props.selectedSuggestion, id => { if (id != null && !props.editing) focus() }, { flush: 'post' })
watch(() => props.blind, v => { if (v) reset() })
function change(e, i, resize = false) {
  const n = e.target, r = { x: n.x(), y: n.y(), width: n.width() * n.scaleX(), height: n.height() * n.scaleY() }
  if (resize) { n.scaleX(1); n.scaleY(1) }
  const c = normalize(r)
  if (c[0] < c[2] && c[1] < c[3]) emit('update', i, c)
  else n.setAttrs(rect(props.labels[i]))
}
function pointer() { return stage.value?.getNode().getRelativePointerPosition() }
function down() { if (drawing.value) { anchor.value = pointer(); draft.value = null } }
function move() { if (!anchor.value) return; const p = pointer(), a = anchor.value; if (!p) return; draft.value = { x: Math.min(p.x, a.x), y: Math.min(p.y, a.y), width: Math.abs(p.x - a.x), height: Math.abs(p.y - a.y) } }
function up() { if (drawing.value && draft.value) { const c = normalize(draft.value); if (c[0] < c[2] && c[1] < c[3]) emit('update', -1, c) } anchor.value = null; draft.value = null; drawing.value = false }
function wheel(e) { e.evt.preventDefault(); setZoom(zoom.value * (e.evt.deltaY > 0 ? .9 : 1.1), stage.value?.getNode().getPointerPosition()) }
function dragEnd(e) { if (e.target === stage.value?.getNode()) pos.value = { x: e.target.x(), y: e.target.y() } }
function toggleDrawing() { drawing.value = !drawing.value; anchor.value = null; draft.value = null }
</script>

<template>
  <div class="image-canvas">
    <div class="toolbar canvas-toolbar">
      <el-button @click="setZoom(zoom + .25)">+</el-button>
      <el-button @click="setZoom(zoom - .25)">−</el-button>
      <el-button @click="reset">Toàn ảnh</el-button>
      <el-button v-if="!blind" :disabled="!overlays.length" @click="focus">Focus</el-button>
      <el-button v-if="editing" :type="drawing ? 'primary' : 'default'" @click="toggleDrawing">{{ drawing ? 'Hủy vẽ' : 'Vẽ box mới' }}</el-button>
      <span class="zoom-value">{{ Math.round(zoom * 100) }}%</span>
      <span v-if="drawing" class="muted">Kéo chuột để vẽ</span>
    </div>
    <div ref="canvasHost" class="canvas-wrap refined-canvas">
      <v-stage ref="stage" :config="cfg" @wheel="wheel" @dragend="dragEnd" @mousedown="down" @mousemove="move" @mouseup="up">
        <v-layer>
          <v-rect :config="{ width: W, height: H, fill: '#172337', listening: false }"/>
          <v-text v-if="!image" :config="{ x: 0, y: 20, width: W, align: 'center', text: 'SOURCE IMAGE UNAVAILABLE', fontSize: 14, fill: '#b0c4dc', listening: false }"/>
          <v-image v-if="image" :config="{ image, width: W, height: H, listening: false }"/>
          <template v-for="(l,i) in labels" :key="i">
            <v-rect v-if="labelVisible(i)" :config="{ ...rect(l), id: 'label-' + i, stroke: selected === i ? '#00aaff' : '#a4adb8', strokeWidth: selected === i ? 2.5 : 1.5, strokeScaleEnabled: false, opacity: labelOpacity(i), draggable: editing && !drawing, listening: !drawing }" @click="emit('select', i)" @mouseenter="hoveredLabel = i" @mouseleave="hoveredLabel = -1" @dragend="e => change(e, i)" @transformend="e => change(e, i, true)"/>
            <v-label v-if="labelVisible(i) && (selected === i || hoveredLabel === i)" :config="{ x: tag(l,l.category).x, y: tag(l,l.category).y, listening: false }">
              <v-tag :config="{ fill: '#26364b', cornerRadius: 3 / zoom }"/><v-text :config="{ ...tag(l,l.category), x: 0, y: 0 }"/>
            </v-label>
          </template>
          <template v-for="b in overlays" :key="b.box_id">
            <v-rect :config="{ ...rect(b.label), stroke: colors[b.status], strokeWidth: active?.box_id === b.box_id ? 3.5 : 2, strokeScaleEnabled: false, dash: overlayDash(b).map(x => x / zoom), opacity: overlayOpacity(b), listening: !editing && !drawing, hitStrokeWidth: 12 / zoom }" @click="selectSuggestion(b)" @mouseenter="hoveredSuggestion = b.box_id" @mouseleave="hoveredSuggestion = null"/>
          </template>
          <v-rect v-if="active?.original && active?.predicted && active.status !== 'OK'" :config="{ ...rect(active.predicted), stroke: '#64e2ff', strokeWidth: 2, strokeScaleEnabled: false, dash: [5 / zoom, 4 / zoom], listening: false }"/>
          <template v-for="b in overlays" :key="'tag-' + b.box_id">
            <v-label v-if="active?.box_id === b.box_id || hoveredSuggestion === b.box_id" :config="{ x: tag(b.label,b.status + ' · ' + b.label.category).x, y: tag(b.label,b.status + ' · ' + b.label.category).y, listening: false }">
              <v-tag :config="{ fill: colors[b.status], cornerRadius: 3 / zoom }"/><v-text :config="{ ...tag(b.label,b.status + ' · ' + b.label.category), x: 0, y: 0 }"/>
            </v-label>
          </template>
          <v-rect v-if="draft" :config="{ ...draft, stroke: '#00aaff', dash: [4,4], strokeScaleEnabled: false, listening: false }"/>
          <v-transformer ref="transformer" :config="{ rotateEnabled: false, flipEnabled: false, keepRatio: false, anchorSize: 8 / zoom, borderStroke: '#00aaff' }"/>
        </v-layer>
      </v-stage>
    </div>
    <div v-if="!blind" class="canvas-caption"><span>Chọn một đề xuất để xem chi tiết. Nhãn chỉ hiện khi chọn hoặc rê chuột.</span><span v-if="active?.original && active?.predicted" class="prediction-key">Nét cyan đứt: AI đề xuất</span></div>
  </div>
</template>

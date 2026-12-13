<script setup>
import { ref, computed, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useReview } from '../store/review'
import { useAuth } from '../store/auth'
import { api, sessionPath, imageBlob, message } from '../services/api'
import AnnotationCanvas from '../components/AnnotationCanvas.vue'
import AgentPanel from '../components/AgentPanel.vue'
import { useAgent } from '../store/agent'

const auth = useAuth()
const store = useReview()
const agent = useAgent()
const route = useRoute()
const router = useRouter()
const canvas = ref()
const inspector = ref()
const index = ref(0)
const labels = ref([])
const errors = ref([])
const resolvedAI = ref(new Set())
const selected = ref('')
const tool = ref('select')
const showClean = ref(true)
const queueOpen = ref(true)
const drawDialog = ref(false)
const completing = ref(false)
const drawClass = ref('car')
const busy = ref(false)
const ready = ref(false)
const history = ref([])
const lastSaved = ref(null)
const item = ref(null)
const agentProposal = ref(null)
const detailLoading = ref(false)
const classes = ['person', 'rider', 'bike', 'motor', 'train', 'car', 'truck', 'bus', 'traffic light', 'traffic sign', 'bicycle', 'motorcycle']
const errorCodes = ['MISSING', 'EXTRA', 'CLASS', 'LOOSE']
const canEdit = computed(() => ready.value && !busy.value && !detailLoading.value)
const reviewed = computed(() => store.results.filter(r => r.review_status !== 'skipped'))
const resultMap = computed(() => Object.fromEntries(reviewed.value.map(r => [r.image_id, r])))
const objects = computed(() => {
  const rows = new Map(labels.value.map(label => [label.box_id, { id: label.box_id, label }]))
  if (!store.session?.blind) {
    for (const ai of item.value?.boxes || []) {
      if (ai.status === 'OK' || resolvedAI.value.has(ai.box_id)) continue
      rows.set(ai.box_id, { ...rows.get(ai.box_id), id: ai.box_id, ai })
    }
  }
  for (const { box_id: id } of errors.value) {
    if (!rows.has(id)) rows.set(id, { id })
  }
  return [...rows.values()].map(row => ({
    ...row,
    errors: errors.value.filter(error => error.box_id === row.id).map(error => error.code),
  }))
})
let timer
let lastTick = 0
let elapsed = 0

function clone(value) {
  return JSON.parse(JSON.stringify(value))
}

function notify(error) {
  ElMessage.error(message(error))
}

function event(action, duration = 0) {
  if (item.value && store.session?.status === 'active') {
    store.event({ image_id: item.value.image_id, action, duration_ms: duration }).catch(notify)
  }
}

function snapshot() {
  if (!history.value.length) event('EDIT')
  history.value.push({ labels: clone(labels.value), errors: clone(errors.value), resolvedAI: new Set(resolvedAI.value) })
}

async function select(id, fromCanvas = false) {
  selected.value = id
  if (fromCanvas) {
    await nextTick()
    if (selected.value !== id) return
    const row = [...(inspector.value?.children || [])].find(el => el.dataset.boxId === id)
    if (!row || !inspector.value) return
    const bounds = row.getBoundingClientRect()
    const viewport = inspector.value.getBoundingClientRect()
    if (bounds.top < viewport.top) inspector.value.scrollTop += bounds.top - viewport.top
    else if (bounds.bottom > viewport.bottom) inspector.value.scrollTop += bounds.bottom - viewport.bottom
  }
}

function selectRow(row) {
  select(row.id)
  const box = row.label || row.ai?.predicted || row.ai?.original
  if (box) canvas.value?.reveal(box.coordinates)
}

function undo() {
  if (busy.value || detailLoading.value) return
  const previous = history.value.pop()
  if (previous) {
    labels.value = previous.labels
    errors.value = previous.errors
    resolvedAI.value = previous.resolvedAI
    event('UNDO')
  } else if (lastSaved.value) {
    undoResult()
  }
}

async function undoResult() {
  busy.value = true
  try {
    const id = lastSaved.value
    await api.delete(sessionPath(store.session.id) + '/results/' + encodeURIComponent(id))
    localStorage.removeItem(aiDecisionKey(id))
    store.results = store.results.filter(r => r.image_id !== id)
    lastSaved.value = null
    await go(store.queue.findIndex(row => row.image_id === id), true)
  } catch (error) {
    notify(error)
  } finally {
    busy.value = false
  }
}

function change(id, coordinates) {
  const box = labels.value.find(label => label.box_id === id)
  if (!canEdit.value || !box) return
  snapshot()
  box.coordinates = coordinates
}

function startDraw() {
  if (!canEdit.value) return
  tool.value = 'select'
  drawDialog.value = true
}

function confirmDraw() {
  drawDialog.value = false
  if (canEdit.value) tool.value = 'draw'
}

function add(coordinates) {
  if (!canEdit.value) return
  snapshot()
  const id = crypto.randomUUID?.() || 'manual-' + Date.now()
  labels.value.push({ box_id: id, category: drawClass.value, coordinates })
  select(id, true)
  tool.value = 'select'
}

function remove(id) {
  if (!canEdit.value || !labels.value.some(label => label.box_id === id)) return
  snapshot()
  labels.value = labels.value.filter(label => label.box_id !== id)
  if (selected.value === id && !objects.value.some(row => row.id === id)) selected.value = ''
}

function changeClass(label, category) {
  if (!canEdit.value || label.category === category) return
  snapshot()
  select(label.box_id)
  label.category = category
}

function accept(row) {
  if (!canEdit.value || !row.ai?.predicted) return
  snapshot()
  const { category, coordinates } = row.ai.predicted
  const box = { box_id: row.id, category, coordinates: clone(coordinates) }
  const position = labels.value.findIndex(label => label.box_id === row.id)
  if (position < 0) labels.value.push(box)
  else labels.value.splice(position, 1, box)
  resolvedAI.value.add(row.id)
  selectRow({ ...row, label: box })
}

function dismissAI(row) {
  if (!canEdit.value || row.label || row.ai?.status !== 'MISSING') return
  snapshot()
  resolvedAI.value.add(row.id)
  errors.value = errors.value.filter(error => error.box_id !== row.id)
  if (selected.value === row.id) selected.value = ''
}

function aiDecisionKey(id) {
  return `reviewlab:resolved-ai:${store.session.id}:${id}`
}

function restoreAI(old) {
  if (!old) return new Set()
  try {
    return new Set(JSON.parse(localStorage.getItem(aiDecisionKey(item.value.image_id)) || '[]'))
  } catch {
    return new Set()
  }
}

function setErrors(id, codes) {
  if (!canEdit.value) return
  snapshot()
  errors.value = errors.value.filter(error => error.box_id !== id)
  errors.value.push(...codes.map(code => ({ box_id: id, code })))
  select(id)
}

function reset(old) {
  agentProposal.value = null
  labels.value = clone(old?.corrected_labels || item.value.original_labels || [])
  errors.value = clone(old?.confirmed_errors || [])
  resolvedAI.value = restoreAI(old)
  selected.value = ''
  tool.value = 'select'
  drawDialog.value = false
  history.value = []
  elapsed = 0
  lastTick = performance.now()
  ready.value = false
  event('OPEN')
  prefetchNext()
}

function prefetchNext() {
  for (const next of store.queue.slice(index.value + 1, index.value + 4)) {
    imageBlob(store.session.id, next.image_id).catch(() => {})
  }
}

let requestId = 0
async function go(position, force = false) {
  if ((busy.value && !force) || detailLoading.value || position < 0 || position >= store.total) return
  if (history.value.length && !force && !window.confirm('Bỏ thay đổi chưa lưu?')) return
  detailLoading.value = true
  const ticket = ++requestId
  try {
    while (position >= store.queue.length && store.hasMore) await store.more()
    const row = store.queue[position]
    if (!row) return
    event('NAVIGATE')
    const [detail, old] = await store.detail(row.image_id)
    if (ticket !== requestId) return
    index.value = position
    item.value = null
    agentProposal.value = null
    await nextTick()
    if (ticket !== requestId) return
    item.value = detail
    reset(old)
    if (position + 3 >= store.queue.length && store.hasMore) {
      await store.more()
      prefetchNext()
    }
  } catch (error) {
    notify(error)
  } finally {
    detailLoading.value = false
  }
}

function scrollQueue(e) {
  const el = e.currentTarget
  if (el.scrollHeight - el.scrollTop - el.clientHeight < 100) store.more().catch(notify)
}

function loaded(ms) {
  ready.value = true
  lastTick = performance.now()
  event('LOAD', ms)
}

async function saveReview() {
  if (!canEdit.value || !item.value) return
  const originals = new Map(item.value.original_labels.map(label => [label.box_id, label]))
  const edited = resolvedAI.value.size || errors.value.length || originals.size !== labels.value.length || labels.value.some(label => {
    const original = originals.get(label.box_id)
    return !original || original.category !== label.category ||
      label.coordinates.some((coordinate, axis) => coordinate !== original.coordinates[axis])
  })
  busy.value = true
  try {
    const id = item.value.image_id
    await store.save({
      image_id: id,
      review_status: edited ? 'edited' : 'confirmed',
      duration_ms: Math.round(elapsed),
      corrected_labels: labels.value,
      confirmed_errors: errors.value,
    })
    lastSaved.value = id
    history.value = []
    tool.value = 'select'
    try {
      localStorage.setItem(aiDecisionKey(id), JSON.stringify([...resolvedAI.value]))
    } catch {
      ElMessage.warning('Đã lưu nhãn. Trình duyệt không lưu được trạng thái gợi ý AI.')
      return
    }
    ElMessage.success('Đã lưu kết quả')
  } catch (error) {
    notify(error)
  } finally {
    busy.value = false
  }
}

async function settings(mode){if(busy.value||detailLoading.value||history.value.length){ElMessage.warning('Lưu hoặc bỏ thay đổi trước khi đổi chế độ');return;}busy.value=true;try{await store.settings({mode});lastSaved.value=null;await go(0,true)}catch(e){notify(e)}finally{busy.value=false}}
function openSummary() {
  if (busy.value || detailLoading.value) return
  if (history.value.length && !window.confirm('Mở tổng kết và bỏ thay đổi chưa lưu?')) return
  router.push({ path: '/summary/' + store.session.id, state: { reviewIndex: index.value } })
}

async function complete() {
  if (busy.value || detailLoading.value || completing.value) return
  if (history.value.length) {
    ElMessage.warning('Lưu hoặc bỏ thay đổi trước khi kết thúc.')
    return
  }
  completing.value = true
  try {
    await ElMessageBox.confirm('Kết thúc phiên kiểm duyệt? Ảnh chưa lưu sẽ còn trong nhiệm vụ để tiếp tục ở phiên sau.', 'Xác nhận')
    await api.patch(sessionPath(store.session.id) + '/complete')
    router.push('/summary/' + store.session.id)
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') notify(error)
  } finally {
    completing.value = false
  }
}

function deleteSelected() {
  const row = objects.value.find(object => object.id === selected.value)
  if (row?.label) remove(row.id)
  else if (row?.ai?.status === 'MISSING') dismissAI(row)
}

function key(e) {
  if (e.target?.closest?.('.agent-widget')) return
  const k = e.key.toLowerCase()
  const modalOpen = drawDialog.value || completing.value
  const modified = (e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey
  const saveShortcut = modified && (k === 's' || e.code === 'KeyS')
  const undoShortcut = modified && (k === 'z' || e.code === 'KeyZ')
  const deleteShortcut = !e.ctrlKey && !e.metaKey && !e.altKey && (k === 'delete' || e.code === 'Delete')
  if (saveShortcut || undoShortcut || deleteShortcut) {
    if (modalOpen && !saveShortcut) return
    e.preventDefault()
    e.stopPropagation()
    if (e.repeat || modalOpen) return
    if (saveShortcut) saveReview()
    else if (undoShortcut) undo()
    else deleteSelected()
    return
  }
  if (e.defaultPrevented || e.isComposing) return
  const textInput = e.target.closest?.('input, textarea, select, [role="combobox"]') || e.target.isContentEditable
  if (modalOpen ||
      textInput ||
      e.ctrlKey || e.metaKey || e.altKey || e.repeat) return
  if (k === ' ' && e.target.closest?.('button, a')) return
  const actions = {
    a: saveReview,
    e: startDraw,
    z: undo,
    h: () => { if (!store.session.blind) showClean.value = !showClean.value },
    d: deleteSelected,
    ' ': () => go(index.value + 1),
    arrowright: () => go(index.value + 1),
    arrowleft: () => go(index.value - 1),
  }
  if (actions[k]) {
    e.preventDefault()
    actions[k]()
  }
}

async function agentApprove(proposal) {
  const activeSessionId = store.session?.id, activeImageId = item.value?.image_id, navTicket = requestId
  if (!activeSessionId || busy.value || detailLoading.value || agent.mutating || history.value.length) {
    ElMessage.warning('Lưu hoặc bỏ thay đổi chỉnh sửa trước khi chấp nhận đề xuất.')
    return
  }
  try {
    await ElMessageBox.confirm('Chấp nhận đề xuất này? Kết quả sẽ được lưu như chỉnh sửa của bạn.', 'Xác nhận đề xuất')
    if (busy.value || detailLoading.value || agent.mutating || history.value.length ||
        store.session?.id !== activeSessionId || requestId !== navTicket) {
      ElMessage.warning('Trạng thái ảnh hoặc phiên đã thay đổi; đã hủy áp dụng đề xuất.')
      return
    }
    busy.value = true
    const data = await agent.accept(proposal.id, activeSessionId, proposal.image_id === item.value?.image_id ? Math.round(elapsed) : undefined)
    if (!data || data.stale || store.session?.id !== activeSessionId) return
    const result = data.result || {}
    if (proposal.image_id === activeImageId && proposal.image_id === item.value?.image_id &&
        requestId === navTicket && history.value.length === 0) {
      labels.value = clone(result.corrected_labels || labels.value)
      errors.value = clone(result.confirmed_errors || errors.value)
      history.value = []
      agentProposal.value = null
    }
    store.results = store.results.filter(r => r.image_id !== proposal.image_id)
    store.results.push({ image_id: proposal.image_id, review_status: result.review_status || 'edited' })
    lastSaved.value = proposal.image_id
    ElMessage.success('Đã lưu đề xuất đã chấp nhận.')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') notify(error)
  } finally {
    busy.value = false
  }
}

async function agentReject(proposal) {
  const activeSessionId = store.session?.id
  if (!activeSessionId || busy.value || detailLoading.value || agent.mutating) return
  busy.value = true
  try {
    const data = await agent.reject(proposal.id, activeSessionId)
    if (!data || data.stale || store.session?.id !== activeSessionId) return
    ElMessage.success('Đã từ chối đề xuất.')
  } catch (error) {
    notify(error)
  } finally {
    busy.value = false
  }
}

function agentPreview(proposal) {
  if (proposal.image_id !== item.value?.image_id) {
    ElMessage.warning('Đề xuất thuộc ảnh khác. Hãy mở đúng ảnh trước khi xem.')
    return
  }
  const proposed = proposal.proposed_labels?.[0]
  if (proposed) agentProposal.value = clone(proposed)
  else {
    const current = labels.value.find(box => box.box_id === proposal.box_id)
    agentProposal.value = current ? { ...clone(current), category: 'REMOVE' } : null
  }
}

async function agentApplyPlan(plan) {
  const activeSessionId = store.session?.id, navTicket = requestId
  if (!activeSessionId || busy.value || detailLoading.value || agent.mutating || history.value.length) {
    ElMessage.warning('Lưu hoặc bỏ thay đổi trước khi áp dụng kế hoạch.')
    return
  }
  try {
    await ElMessageBox.confirm('Áp dụng thứ tự kế hoạch cho phiên này? Hàng đợi mặc định không đổi.', 'Xác nhận kế hoạch')
    if (busy.value || detailLoading.value || agent.mutating || history.value.length ||
        store.session?.id !== activeSessionId || requestId !== navTicket) {
      ElMessage.warning('Trạng thái chỉnh sửa hoặc phiên đã thay đổi; đã hủy áp dụng kế hoạch.')
      return
    }
    busy.value = true
    const data = await agent.applyPlan(plan.id, activeSessionId)
    if (!data || data.stale || store.session?.id !== activeSessionId) return
    await store.resetQueue()
    if (store.session?.id !== activeSessionId) return
    await go(0, true)
    ElMessage.success('Đã áp dụng kế hoạch cho phiên này.')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') notify(error)
  } finally {
    busy.value = false
  }
}

async function agentCancelPlan(plan) {
  const activeSessionId = store.session?.id
  if (!activeSessionId || busy.value || detailLoading.value || agent.mutating) return
  const wasApplied = plan.status === 'APPLIED'
  busy.value = true
  try {
    const data = await agent.cancelPlan(plan.id, activeSessionId)
    if (!data || data.stale || store.session?.id !== activeSessionId) return
    if (wasApplied) {
      await store.resetQueue()
      if (store.session?.id === activeSessionId) await go(0, true)
    }
    ElMessage.success('Đã hủy kế hoạch.')
  } catch (error) {
    notify(error)
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  window.addEventListener('keydown', key, true)
  try {
    if (auth.role === 'ADMIN') {
      router.replace('/summary/' + route.params.id)
      return
    }
    store.$reset()
    await store.load(route.params.id)
    agent.bind(store.session.id, { blind: store.session.blind })
    if (!store.session.task_id || store.session.status !== 'active') {
      router.replace('/summary/' + store.session.id)
      return
    }
    const first = store.queue.findIndex(row => !resultMap.value[row.image_id])
    const previousIndex = window.history.state?.reviewIndex
    const initialIndex = Number.isInteger(previousIndex) && previousIndex >= 0 && previousIndex < store.total
      ? previousIndex
      : Math.max(0, first)
    await go(initialIndex, true)
    lastTick = performance.now()
    timer = setInterval(() => {
      const now = performance.now()
      if (canEdit.value && !document.hidden && document.hasFocus()) elapsed += Math.min(250, now - lastTick)
      lastTick = now
    }, 200)
  } catch (error) {
    notify(error)
  }
})

onBeforeUnmount(() => {
  requestId++
  clearInterval(timer)
  window.removeEventListener('keydown', key, true)
})
</script>

<template>
  <div v-if="store.session" class="workspace"><div class="workbar"><strong>Task #{{store.session.task_id}} · Phiên #{{store.session.id}}</strong><span class="muted">{{store.session.username}}</span><el-radio-group v-if="!store.session.blind" :model-value="store.session.mode" size="small" @change="settings"><el-radio-button value="standard">Chuẩn</el-radio-button><el-radio-button value="safety">An toàn</el-radio-button></el-radio-group><span v-else class="tag">Tuần tự</span><span>{{reviewed.length}} / {{store.total}} ảnh đã lưu</span><div class="grow"></div><el-button size="small" @click="openSummary">Tổng kết</el-button><el-button size="small" type="primary" @click="complete">Kết thúc</el-button></div>
  <div class="workgrid" :class="{ 'queue-collapsed': !queueOpen }">
    <aside class="queue">
      <button type="button" class="sidehead queue-toggle" :aria-expanded="queueOpen"
        aria-controls="review-queue" :title="queueOpen ? 'Thu gọn hàng đợi' : 'Mở hàng đợi'"
        aria-label="Hàng đợi" @click="queueOpen = !queueOpen">
        <span aria-hidden="true">{{ queueOpen ? '«' : '»' }}</span>
        <template v-if="queueOpen">Hàng đợi <span>{{ store.queue.length }} / {{ store.total }}</span></template>
      </button>
      <div v-show="queueOpen" id="review-queue" class="queue-list" @scroll.passive="scrollQueue"><button v-for="(q,i) in store.queue" :key="q.image_id" :class="['queue-row',{current:i===index}]" @click="go(i)"><span class="rank">{{i+1}}</span><div><strong>{{q.image_id}}</strong><small v-if="!store.session.blind">Risk {{q.risk_score?.toFixed(2)}} · Safety {{q.safety_score?.toFixed(2)}}</small><small v-if="!store.session.blind">{{q.suspicions?.join(' · ')}}</small><small v-if="q.rank_delta">So với chế độ AI còn lại: {{q.rank_delta>0?'+':''}}{{q.rank_delta}}</small></div><span class="state">{{resultMap[q.image_id]?'✓':''}}</span></button><div v-if="store.loading" class="muted" style="padding:10px">Đang tải…</div><el-button v-else-if="store.hasMore" text @click="store.more().catch(notify)">Tải thêm 20 ảnh</el-button></div>
    </aside>
    <section class="center">
      <div class="canvasbar"><el-button size="small" @click="go(index-1)">‹</el-button><span>{{item?.image_id}} · {{index+1}} / {{store.total}}</span><span v-if="item" class="save-state" aria-live="polite">{{ resultMap[item.image_id] && !history.length ? 'Đã lưu' : 'Chưa lưu' }}</span><el-button size="small" @click="go(index+1)">›</el-button><div class="grow"></div><el-button size="small" @click="canvas?.fit()">Fit</el-button><el-button v-if="!store.session.blind" size="small" @click="canvas?.focus()">Focus</el-button></div>
      <div class="canvasbody">
        <div class="tools" role="group" aria-label="Công cụ trên ảnh">
          <button aria-label="Chọn và di chuyển" title="Chọn và di chuyển" :aria-pressed="tool === 'select'"
            :class="{ active: tool === 'select' }" @click="tool = 'select'">↖</button>
          <button aria-label="Vẽ box" title="Vẽ box (E)" :disabled="!canEdit"
            :aria-pressed="tool === 'draw'" :class="{ active: tool === 'draw' }" @click="startDraw">□</button>
          <button aria-label="Hoàn tác" title="Hoàn tác (Ctrl+Z)" :disabled="busy || detailLoading || (!history.length && !lastSaved)" @click="undo">↶</button>
          <button class="save-tool" aria-keyshortcuts="Control+S Meta+S" aria-label="Lưu" title="Lưu (Ctrl+S)" :disabled="!canEdit" @click="saveReview">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
              <path d="M4 3h13l4 4v14H3V3zM7 3v6h9V3M7 21v-8h10v8"/>
            </svg>
          </button>
        </div>
        <AnnotationCanvas ref="canvas" :item="item" :session-id="store.session.id" :labels="labels" :resolved-ai="resolvedAI"
          :selected="selected" :proposal="agentProposal" :editing="canEdit" :tool="tool" :show-clean="showClean" :blind="store.session.blind"
          @select="id => select(id, true)" @change="change" @add="add" @loaded="loaded"/>
      </div>
    </section>
    <aside class="inspector">
      <div class="sidehead">Nhãn <span>{{ labels.length }}</span></div>
      <div ref="inspector" class="inspectscroll">
        <el-checkbox v-if="!store.session.blind" v-model="showClean">H · Hiện box sạch</el-checkbox>
        <div v-if="!store.session.blind" class="legend">
          <span style="color:#D55E00">━ MISSING</span><span style="color:#E69F00">┄ EXTRA</span>
          <span style="color:#0072B2">━ CLASS</span><span style="color:#CC79A7">┅ LOOSE</span>
        </div>
        <article v-for="row in objects" :key="row.id" :data-box-id="row.id" class="label-row"
          :class="{ 'label-selected': selected === row.id }">
          <button class="object" type="button" :aria-pressed="selected === row.id" @click="selectRow(row)">
            <strong>{{ row.label?.category || row.ai?.predicted?.category || row.ai?.original?.category || 'Box đã xóa' }}</strong>
            <small v-if="row.ai">AI · {{ row.ai.status }} {{ row.ai.error_probability?.toFixed(2) }}</small>
            <small>{{ row.id }}</small>
          </button>
          <div class="label-controls">
            <el-select v-if="row.label" :model-value="row.label.category" size="small" aria-label="Đổi nhãn"
              :disabled="!canEdit" @change="category => changeClass(row.label, category)">
              <el-option v-for="category in classes" :key="category" :label="category" :value="category"/>
            </el-select>
            <el-select :model-value="row.errors" multiple size="small" placeholder="Ghi nhận lỗi" aria-label="Ghi nhận lỗi"
              :disabled="!canEdit" @change="codes => setErrors(row.id, codes)">
              <el-option v-for="code in errorCodes" :key="code" :label="code" :value="code"/>
            </el-select>
            <div v-if="row.label || row.ai?.predicted">
              <el-button v-if="row.label" size="small" :disabled="!canEdit" @click="remove(row.id)">Xóa box</el-button>
              <el-button v-if="row.ai?.predicted" size="small" :disabled="!canEdit" @click="accept(row)">Nhận AI</el-button>
              <el-button v-if="!row.label && row.ai?.status === 'MISSING'" size="small" :disabled="!canEdit" @click="dismissAI(row)">Xóa AI</el-button>
            </div>
          </div>
        </article>
      </div>
    </aside>
  </div>
  <AgentPanel :session-id="store.session.id" :image-id="item?.image_id" :box-id="selected" :blind="store.session.blind"
    :dirty="history.length > 0" :busy="busy || detailLoading || agent.mutating"
    @accept="agentApprove" @reject="agentReject" @preview="agentPreview" @apply-plan="agentApplyPlan" @cancel-plan="agentCancelPlan"/>
  <el-dialog v-model="drawDialog" title="Chọn nhãn để vẽ box" width="min(360px, 95vw)">
    <el-select v-model="drawClass" aria-label="Nhãn cho box mới">
      <el-option v-for="category in classes" :key="category" :label="category" :value="category"/>
    </el-select>
    <template #footer>
      <el-button @click="drawDialog = false">Hủy</el-button>
      <el-button type="primary" :disabled="!canEdit" @click="confirmDraw">Vẽ box</el-button>
    </template>
  </el-dialog>
  </div>
  <main v-else class="page">Đang mở phiên…</main>
</template>

<style scoped>
.inspectscroll { padding-bottom: 124px; }
.workgrid.queue-collapsed { grid-template-columns: 40px minmax(0, 1fr) 290px; }
.queue-toggle { width: 100%; min-height: 42px; align-items: center; gap: 6px; cursor: pointer; }
.queue-collapsed .queue-toggle { justify-content: center; padding-inline: 0; }
.save-state { color: #40566d; font-size: 12px; }
.tools { flex-shrink: 0; }
.tools button { display: grid; place-items: center; cursor: pointer; }
.tools button:disabled { opacity: .5; cursor: default; }
.tools .save-tool { color: #087fa8; }
.label-row { margin: 8px 3px 0; background: #deeaf3; border: 1px solid #9db2c5; border-radius: 6px; }
.label-row .object { background: transparent; border-bottom-color: #b9cad9; }
.label-selected { outline: 3px solid #185779; outline-offset: -2px; }
.label-controls { display: grid; gap: 6px; padding: 8px; }
@media (max-width: 1000px) {
  .workgrid.queue-collapsed { grid-template-columns: 40px minmax(0, 1fr) 240px; }
}
</style>

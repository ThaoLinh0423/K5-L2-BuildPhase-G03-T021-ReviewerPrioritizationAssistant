<script setup>
import { ref, shallowRef, toRaw, computed, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useReview } from '../store/review'
import { useAuth } from '../store/auth'
import { api, sessionPath, imageBlob, message } from '../services/api'
import AnnotationCanvas from '../components/AnnotationCanvas.vue'
import Phase3BenchmarkDrawer from '../components/Phase3BenchmarkDrawer.vue'
import {
  refine,
  normalizedBounds,
  computeSearchCoordinates,
  buildBoxRefineRegion,
  buildPolygonRefineRegion,
  expandRoiWithStrokes,
  validBox,
  cancelRefineRequest,
  disposeRefineWorker,
} from '../services/refine'
import {
  buildPhase3TrialRecord,
  findManifestEntry,
  loadPhase3Trials,
  savePhase3Trials,
  loadPhase3Manifest,
  savePhase3Manifest,
} from '../services/phase3Metrics'
import {
  nextUnresolvedSuspicion,
  restoreSuggestionDecisions,
  serializeSuggestionDecisions,
  findCandidateIdForLabel,
  buildRemovalDecision,
  remoteMatchesPayload,
} from '../services/suggestionDecisions'
import {
  contourToNormalizedPolygon,
  polygonsEqual,
  transformPolygonForBoxes,
  computePolygonArcs,
  splicePolygonSegment,
} from '../services/polygon'

const auth = useAuth()
const store = useReview()
const route = useRoute()
const router = useRouter()
const canvas = ref()
const inspector = ref()
const index = ref(0)
const labels = ref([])
const errors = ref([])
const resolvedAI = ref(new Set())
const decisions = ref({})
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
const detailLoading = ref(false)
const refineDraft = shallowRef(null)
const polyEdit = shallowRef(null)
const serverPolygonsById = ref(new Map())
const clearedPolygons = ref(new Set())
const lassoTarget = shallowRef(null)
const contextMenu = ref(null)
const brushMode = ref(null)
const brushRadius = ref(8)
const phase3Drawer = ref(false)
const phase3Trials = ref(loadPhase3Trials())
const phase3Manifest = ref(loadPhase3Manifest())
const phase3AssignedMethod = ref('unassigned')
const activeTrial = ref(null)
const hasActiveRefine = computed(() => Boolean(refineDraft.value))
const hasActivePolyEdit = computed(() => Boolean(polyEdit.value))
const hasActiveDraft = computed(() => hasActiveRefine.value || hasActivePolyEdit.value)
const canBrush = computed(() => canEdit.value && Boolean(refineDraft.value?.preview) && !refineDraft.value.computing && !store.session?.blind)
const matchedManifestEntry = computed(() =>
  store.session?.blind ? null : findManifestEntry(phase3Manifest.value, item.value?.image_id, selected.value)
)
const selectedRow = computed(() => objects.value.find(row => row.id === selected.value) || null)
const canStartRefine = computed(() => canEdit.value && !store.session?.blind && Boolean(selectedRow.value?.label || selectedRow.value?.ai?.predicted))
const refinePreview = computed(() => {
  const draft = refineDraft.value
  if (!draft || store.session?.blind) return null
  const usePrimary = Boolean(draft.keepPrimaryOnly && draft.preview?.hasMultiple)
  return {
    roi: draft.roi,
    outline: draft.sourceType === 'lasso' ? draft.outline : null,
    searchCoordinates: draft.searchCoordinates,
    coordinates: usePrimary ? draft.preview.primaryCoordinates : (draft.preview?.coordinates || null),
    contours: usePrimary ? draft.preview.primaryContours : (draft.preview?.contours || []),
    strokes: draft.strokes || [],
    computing: draft.computing,
  }
})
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
  const boxes = item.value?.boxes || []
  return [...rows.values()].map(row => {
    const candidateId = store.session?.blind ? null : findCandidateIdForLabel(decisions.value, boxes, row.id)
    return {
      ...row,
      decision: candidateId ? (decisions.value[candidateId] || null) : null,
      errors: errors.value.filter(error => error.box_id === row.id).map(error => error.code),
    }
  })
})
const unresolvedCount = computed(() => {
  if (store.session?.blind) return 0
  return objects.value.filter(row => row.ai && row.ai.status !== 'OK' && !resolvedAI.value.has(row.id)).length
})
const dismissedList = computed(() => {
  if (store.session?.blind) return []
  const byId = new Map((item.value?.boxes || []).map(b => [b.box_id, b]))
  return Object.values(decisions.value)
    .filter(d => d?.decision === 'dismissed')
    .map(d => {
      const box = byId.get(d.box_id)
      const cat = box?.predicted?.category || box?.original?.category || ''
      return { ...d, category: cat, status: box?.status || '' }
    })
})
let timer
let lastTick = 0
let elapsed = 0
let inputVersion = 0
let refineRequestSeq = 0
let workerWarm = false

function clone(value) {
  return JSON.parse(JSON.stringify(value))
}

function appendPhase3Trial(record) {
  phase3Trials.value = [...phase3Trials.value, record]
  savePhase3Trials(phase3Trials.value)
}

function resolveAssignedMethod(manifestEntry, fallbackMethod) {
  if (manifestEntry && manifestEntry.assigned_method !== 'unassigned') return manifestEntry.assigned_method
  if (phase3AssignedMethod.value !== 'unassigned') return phase3AssignedMethod.value
  return fallbackMethod
}

function startOrContinueTrial({ targetId = null, kind = 'existing', category = '', errorStatus = null, initialCoordinates = null, fallbackMethod = 'manual', finishingLasso = false }) {
  if (store.session?.blind || !item.value) return null
  const imageId = item.value.image_id
  const current = activeTrial.value
  if (current && current.imageId === imageId) {
    const sameExisting = targetId && current.targetId === targetId
    const fallbackManualDraw = !targetId && current.awaitingFallback
    // A new object has no ID until Apply. Keep the time spent drawing its outline.
    const sameNewLasso = finishingLasso && !targetId && current.kind === 'new' && !current.targetId
    if (sameExisting || fallbackManualDraw || sameNewLasso) {
      current.awaitingFallback = false
      if (category) current.category = category
      return current
    }
    if (current.canCommitManual) commitManualTrial()
    else abandonActiveTrial()
  }
  const manifestEntry = findManifestEntry(phase3Manifest.value, imageId, targetId || '')
  const next = {
    sessionId: store.session.id,
    imageId,
    targetId: targetId || null,
    kind,
    category: category || manifestEntry?.category || '',
    errorStatus,
    pairId: manifestEntry?.pair_id || null,
    assignedMethod: resolveAssignedMethod(manifestEntry, fallbackMethod),
    referenceCoordinates: manifestEntry?.reference_coordinates || null,
    initialCoordinates: validBox(initialCoordinates) ? [...initialCoordinates] : null,
    finalCoordinates: null,
    startedAt: performance.now(),
    lastEditAt: performance.now(),
    initialPreviewMs: null,
    lastPreviewMs: null,
    maxPreviewMs: null,
    isColdStart: false,
    keepStrokes: 0,
    removeStrokes: 0,
    undoStrokes: 0,
    recomputeCount: 0,
    strokeCount: 0,
    componentCount: 0,
    keepPrimaryOnly: false,
    hadRefine: false,
    hadRefineFailure: false,
    awaitingFallback: false,
    canCommitManual: false,
  }
  activeTrial.value = next
  return next
}

function finalizeActiveTrial(completionMethod, finalObject = {}) {
  const trial = activeTrial.value
  activeTrial.value = null
  if (!trial || store.session?.blind) return
  const sameImage = trial.imageId === item.value?.image_id
  const finalCoords = finalObject.coordinates ?? trial.finalCoordinates
  const objectId = String(finalObject.id ?? trial.targetId ?? '')
  const validFinal = validBox(finalCoords)
  const duplicateCount = objectId ? labels.value.filter(label => label.box_id === objectId).length : 0
  const integrityOk = completionMethod === 'abandoned'
    ? sameImage
    : Boolean(sameImage && validFinal && objectId && duplicateCount <= 1)
  const endedAt = completionMethod === 'manual_adjust' && trial.lastEditAt
    ? trial.lastEditAt
    : performance.now()
  const record = buildPhase3TrialRecord({
    session_id: trial.sessionId,
    image_id: trial.imageId,
    object_id: objectId || 'new',
    category: finalObject.category ?? trial.category,
    error_status: trial.errorStatus,
    pair_id: trial.pairId,
    assigned_method: trial.assignedMethod,
    completion_method: completionMethod,
    total_ms: endedAt - trial.startedAt,
    initial_preview_ms: trial.initialPreviewMs,
    last_preview_ms: trial.lastPreviewMs,
    max_preview_ms: trial.maxPreviewMs,
    is_cold_start: trial.isColdStart,
    stroke_count: trial.strokeCount,
    keep_strokes: trial.keepStrokes,
    remove_strokes: trial.removeStrokes,
    undo_strokes: trial.undoStrokes,
    recompute_count: trial.recomputeCount,
    fallback_to_manual: completionMethod === 'refine_fallback_manual' || trial.hadRefineFailure,
    component_count: trial.componentCount,
    keep_primary_only: trial.keepPrimaryOnly,
    integrity_ok: integrityOk,
    initial_coordinates: trial.initialCoordinates,
    final_coordinates: validFinal ? finalCoords : null,
    reference_coordinates: trial.referenceCoordinates,
  })
  appendPhase3Trial(record)
}

function commitManualTrial() {
  const trial = activeTrial.value
  if (!trial?.canCommitManual || !validBox(trial.finalCoordinates)) return
  const completionMethod = trial.hadRefine ? 'refine_fallback_manual' : 'manual_adjust'
  finalizeActiveTrial(completionMethod, {
    id: trial.targetId,
    category: trial.category,
    coordinates: trial.finalCoordinates,
  })
}

function abandonActiveTrial() {
  const trial = activeTrial.value
  if (!trial) return
  if (trial.hadRefine || trial.hadRefineFailure || trial.canCommitManual) {
    finalizeActiveTrial('abandoned', { id: trial.targetId || 'abandoned', category: trial.category })
  } else {
    activeTrial.value = null
  }
}

function handleImportManifest(entries) {
  phase3Manifest.value = entries
  savePhase3Manifest(entries)
}

function handleClearManifest() {
  phase3Manifest.value = []
  savePhase3Manifest([])
}

function handleClearTrials() {
  phase3Trials.value = []
  savePhase3Trials([])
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
  history.value.push({
    labels: clone(labels.value),
    errors: clone(errors.value),
    resolvedAI: new Set(resolvedAI.value),
    decisions: clone(decisions.value),
    clearedPolygons: new Set(clearedPolygons.value),
  })
}

function recordDecision(candidateId, entry) {
  if (store.session?.blind || !candidateId) return
  decisions.value = {
    ...decisions.value,
    [candidateId]: {
      box_id: candidateId,
      label_id: entry.label_id ?? null,
      decision: entry.decision,
      source: entry.source,
    },
  }
  resolvedAI.value = new Set([...resolvedAI.value, candidateId])
}

function restoreDismissed(boxId) {
  if (!canEdit.value || hasActiveDraft.value || store.session?.blind || !boxId) return
  snapshot()
  const nextDecisions = { ...decisions.value }
  delete nextDecisions[boxId]
  decisions.value = nextDecisions
  const nextResolved = new Set(resolvedAI.value)
  nextResolved.delete(boxId)
  resolvedAI.value = nextResolved
  inputVersion++
  const row = objects.value.find(o => o.id === boxId)
  if (row) selectRow(row)
}

function nextSuspicion() {
  if (!canEdit.value || store.session?.blind || hasActiveDraft.value || tool.value === 'lasso' || tool.value === 'draw') return
  closeContextMenu()
  const res = nextUnresolvedSuspicion(objects.value, selected.value, resolvedAI.value)
  if (!res.row) {
    ElMessage.success('Đã xử lý hết nghi vấn trong ảnh này.')
    return
  }
  selectRow(res.row)
}

function createManualId() {
  return crypto.randomUUID?.() || 'manual-' + Date.now()
}

function hasAcceptedCandidate(id) {
  return labels.value.some(label => label.box_id === id) || resolvedAI.value.has(id)
}

function closeContextMenu() {
  contextMenu.value = null
}

function clearRefineDraft() {
  const current = refineDraft.value
  refineRequestSeq++
  if (current?.requestId) cancelRefineRequest(current.requestId)
  refineDraft.value = null
  brushMode.value = null
  if (tool.value === 'brush') tool.value = 'select'
}

function cancelRefine() {
  clearRefineDraft()
  lassoTarget.value = null
  if (tool.value === 'lasso') tool.value = 'select'
  if (activeTrial.value && (activeTrial.value.hadRefine || activeTrial.value.hadRefineFailure)) {
    activeTrial.value.awaitingFallback = true
  }
}

function isCurrent(draft) {
  if (!draft || toRaw(refineDraft.value) !== toRaw(draft)) return false
  if (!store.session || store.session.blind || store.session.id !== draft.sessionId) return false
  if (!item.value || item.value.image_id !== draft.imageId) return false
  if (draft.inputVersion !== inputVersion || draft.requestSeq !== refineRequestSeq) return false
  if (draft.kind === 'new') return true
  if (draft.kind === 'existing') {
    return labels.value.some(label => label.box_id === draft.targetId)
  }
  if (draft.kind === 'missing') {
    return !hasAcceptedCandidate(draft.targetId) &&
      Boolean(item.value.boxes?.some(box => box.box_id === draft.targetId && box.status === 'MISSING' && box.predicted))
  }
  return false
}

async function executeRefine(draft, nextStrokes = [], options = {}) {
  if (!canEdit.value || store.session?.blind || !item.value || !draft?.baseRegion) return false
  const imageWidth = item.value.width || 1280
  const imageHeight = item.value.height || 720
  const computedRegion = expandRoiWithStrokes(draft.baseRegion, imageWidth, imageHeight, nextStrokes)
  if (!computedRegion) {
    ElMessage.warning('Khung nguồn không hợp lệ để bám biên.')
    return false
  }

  let crop
  try {
    crop = canvas.value?.readCrop(computedRegion.roi)
  } catch (err) {
    ElMessage.warning(err?.message || 'Không đọc được pixel từ ảnh gốc.')
    return false
  }
  if (!crop) return false

  const previous = options.revertOnFail ? refineDraft.value : null
  if (refineDraft.value?.requestId && refineDraft.value?.computing) {
    cancelRefineRequest(refineDraft.value.requestId)
  }
  const seq = ++refineRequestSeq
  const nextDraft = {
    ...draft,
    strokes: nextStrokes,
    roi: crop.roi,
    outline: computedRegion.outline,
    inputVersion,
    requestSeq: seq,
    requestId: 'refine-' + seq,
    preview: null,
    computing: true,
  }
  refineDraft.value = nextDraft

  const reqStartedAt = performance.now()
  const res = await refine({
    request_id: nextDraft.requestId,
    roi: crop.roi,
    outline: computedRegion.outline,
    strokes: computedRegion.roiStrokes,
    rgbaBuffer: crop.rgbaBuffer,
    options: { sourceType: nextDraft.sourceType },
  })
  if (!isCurrent(nextDraft)) return false

  const latencyMs = Math.round(performance.now() - reqStartedAt)
  const coordinates = res.ok ? normalizedBounds(crop.roi, res.bounds, imageWidth, imageHeight) : null
  const validCoords = Boolean(res.ok && validBox(coordinates))

  if (!res.ok || !validCoords) {
    if (previous?.preview) {
      // Restore the matching ROI, strokes and contour under the current request ID.
      refineDraft.value = { ...previous, requestSeq: seq, requestId: nextDraft.requestId, computing: false }
      if (!res.cancelled) {
        ElMessage.warning(res.ok ? 'Khung sau nét tô không hợp lệ; giữ lại xem trước trước đó.' : (res.message || 'Không tách được vùng mới; giữ lại xem trước trước đó.'))
      }
      return false
    }
    refineDraft.value = null
    brushMode.value = null
    tool.value = 'select'
    if (options.clearLassoTargetOnFail) lassoTarget.value = null
    if (activeTrial.value) {
      activeTrial.value.hadRefineFailure = true
      activeTrial.value.awaitingFallback = true
    }
    if (!res.cancelled) {
      ElMessage.warning(res.ok ? 'Khung bám biên trả về không hợp lệ; giữ nguyên nhãn hiện tại.' : (res.message || 'Tách nền thất bại; bạn có thể kéo khung tay.'))
    }
    return false
  }

  const coldStart = !workerWarm
  workerWarm = true
  const primaryCoordinates = res.primaryBounds
    ? normalizedBounds(crop.roi, res.primaryBounds, imageWidth, imageHeight)
    : coordinates
  const hasMultiple = Boolean(res.componentCount > 1 && validBox(primaryCoordinates))
  const keepPrimaryOnly = Boolean(nextDraft.keepPrimaryOnly && hasMultiple)
  const nextRecomputeCount = (draft.recomputeCount || 0) + 1

  if (activeTrial.value && activeTrial.value.imageId === nextDraft.imageId) {
    const trial = activeTrial.value
    trial.hadRefine = true
    trial.awaitingFallback = false
    trial.recomputeCount = (trial.recomputeCount || 0) + 1
    if (trial.initialPreviewMs === null) {
      trial.initialPreviewMs = latencyMs
      trial.isColdStart = coldStart
    }
    trial.lastPreviewMs = latencyMs
    trial.maxPreviewMs = Math.max(trial.maxPreviewMs || 0, latencyMs)
    trial.strokeCount = nextStrokes.length
    trial.keepStrokes = nextStrokes.filter(s => s.mode === 'keep').length
    trial.removeStrokes = nextStrokes.filter(s => s.mode === 'remove').length
    trial.undoStrokes = nextDraft.undoStrokeCount || 0
    trial.componentCount = res.componentCount || 1
    trial.keepPrimaryOnly = keepPrimaryOnly
  }

  refineDraft.value = {
    ...nextDraft,
    computing: false,
    recomputeCount: nextRecomputeCount,
    preview: {
      coordinates,
      contours: res.contours,
      bounds: res.bounds,
      primaryCoordinates,
      primaryContours: res.primaryContours || res.contours,
      hasMultiple,
      componentCount: res.componentCount || 1,
      ms: latencyMs,
    },
  }
  return true
}

async function startRefine(targetRow = null, options = {}) {
  if (!canEdit.value || store.session?.blind || !item.value) return
  const row = targetRow || objects.value.find(object => object.id === selected.value)
  if (!row || (!row.label && !row.ai?.predicted)) {
    ElMessage.warning('Chọn một box hoặc gợi ý hợp lệ trước khi bám biên (R).')
    return
  }
  if (selected.value !== row.id) {
    selected.value = row.id
    const box = row.label || row.ai?.predicted || row.ai?.original
    if (box) canvas.value?.reveal(box.coordinates)
  }
  clearRefineDraft()

  const kind = row.label ? 'existing' : 'missing'
  const resolvesSuggestion = Boolean(
    row.ai && row.ai.status !== 'OK' && !resolvedAI.value.has(row.id) &&
    (kind === 'missing' || row.ai.status === 'LOOSE' || row.ai.status === 'CLASS' || row.ai.status === 'EXTRA')
  )
  const category = row.label ? row.label.category : row.ai.predicted.category
  const baseCoords = clone(row.label ? row.label.coordinates : row.ai.predicted.coordinates)
  const predictedCoords = row.label ? (row.ai?.predicted?.coordinates || null) : null
  const expanded = options.expand ?? (row.ai?.status === 'LOOSE')
  const searchCoordinates = computeSearchCoordinates(baseCoords, predictedCoords, expanded)
  const imageWidth = item.value.width || 1280
  const imageHeight = item.value.height || 720
  const region = buildBoxRefineRegion(searchCoordinates, imageWidth, imageHeight)
  if (!region) {
    ElMessage.warning('Khung nguồn không hợp lệ để bám biên.')
    return
  }

  startOrContinueTrial({
    targetId: row.id,
    kind,
    category,
    errorStatus: row.ai?.status || null,
    initialCoordinates: baseCoords,
    fallbackMethod: 'refine',
  })

  const draft = {
    sessionId: store.session.id,
    imageId: item.value.image_id,
    targetId: row.id,
    kind,
    sourceType: 'box',
    resolvesSuggestion,
    category,
    expanded,
    keepPrimaryOnly: false,
    searchCoordinates,
    baseRegion: region,
    strokes: [],
    undoStrokeCount: 0,
    recomputeCount: 0,
    preview: null,
  }
  tool.value = 'select'
  await executeRefine(draft, [], { revertOnFail: false })
}

function startLassoNew() {
  if (!canEdit.value || store.session?.blind) return
  closeContextMenu()
  clearRefineDraft()
  lassoTarget.value = null
  selected.value = ''
  startOrContinueTrial({
    targetId: null,
    kind: 'new',
    category: drawClass.value,
    errorStatus: 'NEW',
    fallbackMethod: 'refine',
  })
  tool.value = 'lasso'
}

function startRelasso(targetRow = null) {
  if (!canEdit.value || store.session?.blind || !item.value) return
  const row = targetRow || objects.value.find(object => object.id === selected.value)
  if (!row || (!row.label && !row.ai?.predicted)) {
    ElMessage.warning('Chọn một box hoặc gợi ý hợp lệ để khoanh lại.')
    return
  }
  closeContextMenu()
  clearRefineDraft()
  if (selected.value !== row.id) {
    selected.value = row.id
    const box = row.label || row.ai?.predicted || row.ai?.original
    if (box) canvas.value?.reveal(box.coordinates)
  }
  const kind = row.label ? 'existing' : 'missing'
  const category = row.label ? row.label.category : row.ai.predicted.category
  const baseCoords = row.label ? row.label.coordinates : row.ai.predicted.coordinates
  startOrContinueTrial({
    targetId: row.id,
    kind,
    category,
    errorStatus: row.ai?.status || null,
    initialCoordinates: baseCoords,
    fallbackMethod: 'refine',
  })
  lassoTarget.value = {
    id: row.id,
    kind,
    category,
    resolvesSuggestion: Boolean(
      row.ai && row.ai.status !== 'OK' && !resolvedAI.value.has(row.id) &&
      (kind === 'missing' || row.ai.status === 'LOOSE' || row.ai.status === 'CLASS' || row.ai.status === 'EXTRA')
    ),
  }
  tool.value = 'lasso'
}

function retryLasso() {
  const draft = refineDraft.value
  if (!draft || store.session?.blind) return
  const nextTarget = draft.kind === 'new'
    ? null
    : {
        id: draft.targetId,
        kind: draft.kind,
        category: draft.category,
        resolvesSuggestion: draft.resolvesSuggestion,
      }
  clearRefineDraft()
  lassoTarget.value = nextTarget
  tool.value = 'lasso'
}

function togglePrimaryComponent() {
  const draft = refineDraft.value
  if (!draft || draft.computing || !draft.preview?.hasMultiple) return
  const keepPrimaryOnly = !draft.keepPrimaryOnly
  refineDraft.value = { ...draft, keepPrimaryOnly }
  if (activeTrial.value) activeTrial.value.keepPrimaryOnly = keepPrimaryOnly
}

function toggleBrushMode(mode) {
  if (!canBrush.value || !refineDraft.value) return
  if (tool.value === 'brush' && brushMode.value === mode) {
    brushMode.value = null
    tool.value = 'select'
    return
  }
  brushMode.value = mode
  tool.value = 'brush'
}

async function handleStrokeEnd(stroke) {
  const draft = refineDraft.value
  if (!draft || !canBrush.value || !stroke?.points?.length) return
  const nextStroke = {
    id: createManualId(),
    mode: stroke.mode === 'remove' ? 'remove' : 'keep',
    points: stroke.points.map(([x, y]) => [x, y]),
    radius: stroke.radius || brushRadius.value,
  }
  await executeRefine(draft, [...(draft.strokes || []), nextStroke], { revertOnFail: Boolean(draft.preview) })
}

async function undoStroke() {
  const draft = refineDraft.value
  if (!draft || draft.computing || !draft.strokes?.length) return false
  const nextUndo = (draft.undoStrokeCount || 0) + 1
  const nextStrokes = draft.strokes.slice(0, -1)
  return executeRefine({ ...draft, undoStrokeCount: nextUndo }, nextStrokes, { revertOnFail: Boolean(draft.preview) })
}

async function handleLassoEnd(points) {
  if (!canEdit.value || store.session?.blind || !item.value) return
  const imageWidth = item.value.width || 1280
  const imageHeight = item.value.height || 720
  const region = buildPolygonRefineRegion(points, imageWidth, imageHeight)
  if (!region.ok) {
    ElMessage.warning(region.message)
    return
  }

  const target = lassoTarget.value
  if (target?.kind === 'existing' && !labels.value.some(label => label.box_id === target.id)) {
    lassoTarget.value = null
    tool.value = 'select'
    return
  }
  if (target?.kind === 'missing' && hasAcceptedCandidate(target.id)) {
    lassoTarget.value = null
    tool.value = 'select'
    return
  }

  clearRefineDraft()
  startOrContinueTrial({
    finishingLasso: true,
    targetId: target ? target.id : null,
    kind: target ? target.kind : 'new',
    category: target ? target.category : drawClass.value,
    errorStatus: target ? (objects.value.find(o => o.id === target.id)?.ai?.status || null) : 'NEW',
    initialCoordinates: target ? (labels.value.find(l => l.box_id === target.id)?.coordinates || null) : null,
    fallbackMethod: 'refine',
  })

  const draft = {
    sessionId: store.session.id,
    imageId: item.value.image_id,
    targetId: target ? target.id : null,
    kind: target ? target.kind : 'new',
    sourceType: 'lasso',
    resolvesSuggestion: target ? target.resolvesSuggestion : false,
    category: target ? target.category : drawClass.value,
    expanded: false,
    keepPrimaryOnly: false,
    searchCoordinates: region.searchCoordinates,
    baseRegion: region,
    strokes: [],
    undoStrokeCount: 0,
    recomputeCount: 0,
    preview: null,
  }
  tool.value = 'select'
  await executeRefine(draft, [], { revertOnFail: false, clearLassoTargetOnFail: true })
}

function handleContextMenu({ clientX, clientY, boxId }) {
  if (store.session?.blind || !canEdit.value) return
  const row = boxId ? objects.value.find(object => object.id === boxId) || null : null
  const x = Math.min(Math.max(8, clientX), Math.max(8, window.innerWidth - 220))
  const y = Math.min(Math.max(8, clientY), Math.max(8, window.innerHeight - 180))
  contextMenu.value = { x, y, boxId: row ? row.id : '', row }
}

function onWindowPointerDown(e) {
  if (contextMenu.value && !e.target?.closest?.('.canvas-context-menu')) {
    closeContextMenu()
  }
}

async function toggleRefineExpand() {
  const draft = refineDraft.value
  if (!draft || draft.computing || draft.sourceType === 'lasso' || !item.value) return
  const row = objects.value.find(object => object.id === draft.targetId)
  if (!row) return
  const nextExpanded = !draft.expanded
  const baseCoords = clone(row.label ? row.label.coordinates : row.ai.predicted.coordinates)
  const predictedCoords = row.label ? (row.ai?.predicted?.coordinates || null) : null
  const searchCoordinates = computeSearchCoordinates(baseCoords, predictedCoords, nextExpanded)
  const region = buildBoxRefineRegion(searchCoordinates, item.value.width || 1280, item.value.height || 720)
  if (!region) return
  await executeRefine(
    { ...draft, expanded: nextExpanded, searchCoordinates, baseRegion: region },
    draft.strokes || [],
    { revertOnFail: Boolean(draft.preview) }
  )
}

function applyRefine() {
  const draft = refineDraft.value
  if (!canEdit.value || !draft?.preview || draft.computing || !isCurrent(draft)) return
  const usePrimary = Boolean(draft.keepPrimaryOnly && draft.preview.hasMultiple)
  const rawCoordinates = usePrimary ? draft.preview.primaryCoordinates : draft.preview.coordinates
  if (!validBox(rawCoordinates) || !classes.includes(draft.category)) return

  if (draft.kind !== 'new' && !draft.targetId) return
  if (draft.kind === 'missing' && hasAcceptedCandidate(draft.targetId)) return
  const id = draft.targetId ?? createManualId()
  const idx = labels.value.findIndex(label => label.box_id === id)
  if (draft.kind === 'existing' && idx < 0) return
  if (draft.kind !== 'existing' && idx >= 0) return

  const imageWidth = item.value?.width || 1280
  const imageHeight = item.value?.height || 720
  const activeContours = usePrimary ? draft.preview.primaryContours : draft.preview.contours
  const canAttachPoly = (!draft.preview.hasMultiple || usePrimary) && activeContours?.length === 1
  const polyRes = canAttachPoly
    ? contourToNormalizedPolygon(draft.roi, activeContours[0], imageWidth, imageHeight)
    : null
  const coordinates = polyRes ? polyRes.coordinates : rawCoordinates

  const base = idx >= 0 ? clone(labels.value[idx]) : { box_id: id, category: draft.category }
  const next = { ...base, coordinates: [...coordinates] }
  if (polyRes) {
    next.polygon = polyRes.polygon
  } else {
    delete next.polygon
  }

  snapshot()
  if (polyRes) {
    const nextCleared = new Set(clearedPolygons.value)
    nextCleared.delete(id)
    clearedPolygons.value = nextCleared
  } else if (base.polygon || serverPolygonsById.value.has(id)) {
    clearedPolygons.value = new Set([...clearedPolygons.value, id])
  }
  if (idx < 0) labels.value.push(next)
  else labels.value.splice(idx, 1, next)
  if (!store.session?.blind && draft.kind !== 'new' && draft.targetId) {
    const cid = findCandidateIdForLabel(decisions.value, item.value?.boxes, draft.targetId)
    if (cid) {
      recordDecision(cid, { label_id: id, decision: 'modified', source: 'refine' })
    } else if (draft.resolvesSuggestion) {
      resolvedAI.value = new Set([...resolvedAI.value, draft.targetId])
    }
  }
  if (activeTrial.value && activeTrial.value.imageId === draft.imageId) {
    activeTrial.value.strokeCount = draft.strokes?.length || 0
    activeTrial.value.keepStrokes = (draft.strokes || []).filter(s => s.mode === 'keep').length
    activeTrial.value.removeStrokes = (draft.strokes || []).filter(s => s.mode === 'remove').length
    activeTrial.value.keepPrimaryOnly = usePrimary
    finalizeActiveTrial('refine_apply', { id, category: draft.category, coordinates })
  }
  clearRefineDraft()
  lassoTarget.value = null
  inputVersion++
  tool.value = 'select'
  select(id, true)
}

function cancelPolyEdit() {
  polyEdit.value = null
  canvas.value?.clearTransient?.()
  if (tool.value === 'polyseg') tool.value = 'select'
}

function startPolyEdit(targetRow = null) {
  const row = targetRow || objects.value.find(object => object.id === selected.value)
  if (!canEdit.value || store.session?.blind || !row?.label?.polygon?.length || row.label.polygon.length < 3) return
  closeContextMenu()
  clearRefineDraft()
  lassoTarget.value = null
  if (selected.value !== row.id) selected.value = row.id
  canvas.value?.reveal(row.label.coordinates)
  polyEdit.value = {
    boxId: row.id,
    category: row.label.category,
    polygon: clone(row.label.polygon),
    anchorA: null,
    anchorB: null,
    replaceDirection: 'forward',
    replacementSegment: [],
    previewPolygon: null,
    previewCoordinates: null,
    invalidMessage: '',
  }
  tool.value = 'polyseg'
}

function computePolySegmentPreview(pe, normPts, direction = pe.replaceDirection) {
  const iw = item.value?.width || 1280
  const ih = item.value?.height || 720
  const res = splicePolygonSegment(pe.polygon, pe.anchorA, pe.anchorB, normPts, direction, iw, ih)
  if (!res.ok) {
    ElMessage.warning(res.message)
    return {
      ...pe,
      replaceDirection: direction,
      replacementSegment: normPts,
      previewPolygon: null,
      previewCoordinates: null,
      invalidMessage: res.message,
    }
  }
  return {
    ...pe,
    replaceDirection: direction,
    replacementSegment: normPts,
    previewPolygon: res.polygon,
    previewCoordinates: res.coordinates,
    invalidMessage: '',
  }
}

function pickPolyAnchor(vertexIdx) {
  const pe = polyEdit.value
  if (!pe || vertexIdx < 0 || vertexIdx >= pe.polygon.length) return
  if (pe.anchorA === null) {
    polyEdit.value = { ...pe, anchorA: vertexIdx, anchorB: null, replacementSegment: [], previewPolygon: null, previewCoordinates: null, invalidMessage: '' }
    return
  }
  if (pe.anchorB === null) {
    if (vertexIdx === pe.anchorA) return
    const arcs = computePolygonArcs(pe.polygon, pe.anchorA, vertexIdx)
    polyEdit.value = {
      ...pe,
      anchorB: vertexIdx,
      replaceDirection: arcs?.defaultDirection || 'forward',
      replacementSegment: [],
      previewPolygon: null,
      previewCoordinates: null,
      invalidMessage: '',
    }
    return
  }
  polyEdit.value = { ...pe, anchorA: vertexIdx, anchorB: null, replacementSegment: [], previewPolygon: null, previewCoordinates: null, invalidMessage: '' }
}

function resetPolyAnchors() {
  const pe = polyEdit.value
  if (!pe) return
  polyEdit.value = { ...pe, anchorA: null, anchorB: null, replacementSegment: [], previewPolygon: null, previewCoordinates: null, invalidMessage: '' }
}

function swapPolyArc() {
  const pe = polyEdit.value
  if (!pe || pe.anchorA === null || pe.anchorB === null) return
  const nextDir = pe.replaceDirection === 'forward' ? 'backward' : 'forward'
  if (pe.previewPolygon || pe.replacementSegment?.length) {
    polyEdit.value = computePolySegmentPreview(pe, pe.replacementSegment || [], nextDir)
  } else {
    polyEdit.value = { ...pe, replaceDirection: nextDir, invalidMessage: '' }
  }
}

function handlePolySegmentEnd(normPts) {
  const pe = polyEdit.value
  if (!pe || pe.anchorA === null || pe.anchorB === null) return
  polyEdit.value = computePolySegmentPreview(pe, normPts || [], pe.replaceDirection)
}

function straightenPolySegment() {
  const pe = polyEdit.value
  if (!pe || pe.anchorA === null || pe.anchorB === null) return
  polyEdit.value = computePolySegmentPreview(pe, [], pe.replaceDirection)
}

function applyPolyEdit() {
  const pe = polyEdit.value
  if (!canEdit.value || !pe?.previewPolygon || !pe?.previewCoordinates) return
  const idx = labels.value.findIndex(label => label.box_id === pe.boxId)
  if (idx < 0) return
  const current = labels.value[idx]
  snapshot()
  labels.value.splice(idx, 1, {
    ...clone(current),
    coordinates: [...pe.previewCoordinates],
    polygon: clone(pe.previewPolygon),
  })
  if (!store.session?.blind) {
    const cid = findCandidateIdForLabel(decisions.value, item.value?.boxes, pe.boxId)
    if (cid) {
      const prevSource = decisions.value[cid]?.source === 'refine' ? 'refine' : 'reviewer'
      recordDecision(cid, { label_id: pe.boxId, decision: 'modified', source: prevSource })
    }
  }
  const id = pe.boxId
  cancelPolyEdit()
  inputVersion++
  select(id, true)
}

function removePolygon(id) {
  if (!canEdit.value || hasActiveDraft.value) return
  const idx = labels.value.findIndex(label => label.box_id === id)
  if (idx < 0 || !labels.value[idx].polygon) return
  snapshot()
  const next = clone(labels.value[idx])
  delete next.polygon
  labels.value.splice(idx, 1, next)
  if (serverPolygonsById.value.has(id)) {
    clearedPolygons.value = new Set([...clearedPolygons.value, id])
  }
  inputVersion++
}

async function select(id, fromCanvas = false) {
  if (activeTrial.value?.canCommitManual && activeTrial.value.targetId !== id) {
    commitManualTrial()
  } else if (activeTrial.value && !hasActiveDraft.value && activeTrial.value.targetId && activeTrial.value.targetId !== id) {
    abandonActiveTrial()
  }
  if (polyEdit.value && polyEdit.value.boxId !== id) cancelPolyEdit()
  if (refineDraft.value && refineDraft.value.targetId !== id) cancelRefine()
  if (lassoTarget.value && lassoTarget.value.id !== id) {
    lassoTarget.value = null
    if (tool.value === 'lasso') tool.value = 'select'
  }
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
  if (activeTrial.value?.canCommitManual && activeTrial.value.targetId !== row.id) {
    commitManualTrial()
  } else if (activeTrial.value && !hasActiveDraft.value && activeTrial.value.targetId && activeTrial.value.targetId !== row.id) {
    abandonActiveTrial()
  }
  if (polyEdit.value && polyEdit.value.boxId !== row.id) cancelPolyEdit()
  if (refineDraft.value && refineDraft.value.targetId !== row.id) cancelRefine()
  if (lassoTarget.value && lassoTarget.value.id !== row.id) {
    lassoTarget.value = null
    if (tool.value === 'lasso') tool.value = 'select'
  }
  select(row.id, true)
  const box = row.label || row.ai?.predicted || row.ai?.original
  if (box) canvas.value?.reveal(box.coordinates)
}

function undo() {
  if (busy.value || detailLoading.value) return
  closeContextMenu()
  if (hasActivePolyEdit.value || tool.value === 'polyseg') {
    cancelPolyEdit()
    return
  }
  if (hasActiveRefine.value) {
    if (refineDraft.value?.strokes?.length) {
      undoStroke()
    } else {
      cancelRefine()
    }
    return
  }
  if (tool.value === 'lasso' || tool.value === 'draw') {
    canvas.value?.clearTransient?.()
    tool.value = 'select'
    lassoTarget.value = null
    return
  }
  const previous = history.value.pop()
  if (previous) {
    inputVersion++
    labels.value = previous.labels
    errors.value = previous.errors
    resolvedAI.value = previous.resolvedAI
    decisions.value = previous.decisions || {}
    clearedPolygons.value = previous.clearedPolygons || new Set()
    if (activeTrial.value?.canCommitManual && !history.value.length) {
      activeTrial.value = null
    }
    event('UNDO')
  } else if (lastSaved.value) {
    undoResult()
  }
}

async function undoResult() {
  if (hasActiveDraft.value || tool.value === 'lasso' || tool.value === 'draw' || tool.value === 'polyseg') {
    ElMessage.warning('Hủy nháp đang vẽ trước khi hoàn tác kết quả đã lưu.')
    return
  }
  const id = lastSaved.value
  if (!id) return
  try {
    await ElMessageBox.confirm(
      `Hoàn tác kết quả đã lưu của ảnh ${id}? Thao tác này sẽ xóa toàn bộ kết quả đã lưu của ảnh này trên máy chủ.`,
      'Xác nhận hoàn tác'
    )
  } catch {
    return
  }
  busy.value = true
  try {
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

function onCanvasEditStart(boxId) {
  if (!canEdit.value || store.session?.blind || hasActiveDraft.value || !boxId) return
  const row = objects.value.find(object => object.id === boxId)
  if (!row?.label) return
  const trial = startOrContinueTrial({
    targetId: boxId,
    kind: 'existing',
    category: row.label.category,
    errorStatus: row.ai?.status || null,
    initialCoordinates: row.label.coordinates,
    fallbackMethod: 'manual',
  })
  if (trial) trial.canCommitManual = true
}

function change(id, coordinates) {
  const box = labels.value.find(label => label.box_id === id)
  if (!canEdit.value || !box || hasActiveDraft.value) return
  let nextCoordinates = coordinates
  let nextPolygon = box.polygon
  if (Array.isArray(box.polygon) && box.polygon.length >= 3) {
    const xform = transformPolygonForBoxes(box.polygon, box.coordinates, coordinates, item.value?.width || 1280, item.value?.height || 720)
    if (!xform) {
      ElMessage.warning('Không thể co giãn đa giác quá hẹp; giữ nguyên khung trước đó.')
      return
    }
    nextPolygon = xform.polygon
    nextCoordinates = xform.coordinates
  }
  const row = objects.value.find(object => object.id === id)
  const trial = startOrContinueTrial({
    targetId: id,
    kind: 'existing',
    category: box.category,
    errorStatus: row?.ai?.status || null,
    initialCoordinates: box.coordinates,
    fallbackMethod: 'manual',
  })
  if (trial) {
    trial.lastEditAt = performance.now()
    trial.finalCoordinates = clone(nextCoordinates)
    trial.category = box.category
    trial.canCommitManual = true
  }
  clearRefineDraft()
  inputVersion++
  snapshot()
  box.coordinates = nextCoordinates
  if (nextPolygon) box.polygon = nextPolygon
  if (!store.session?.blind) {
    const cid = findCandidateIdForLabel(decisions.value, item.value?.boxes, id)
    if (cid) {
      const prevSource = decisions.value[cid]?.source === 'refine' ? 'refine' : 'reviewer'
      recordDecision(cid, { label_id: id, decision: 'modified', source: prevSource })
    }
  }
}

function startDraw() {
  if (!canEdit.value) return
  closeContextMenu()
  clearRefineDraft()
  lassoTarget.value = null
  tool.value = 'select'
  startOrContinueTrial({
    targetId: null,
    kind: 'new',
    category: drawClass.value,
    errorStatus: 'NEW',
    fallbackMethod: 'manual',
  })
  drawDialog.value = true
}

function confirmDraw() {
  drawDialog.value = false
  if (canEdit.value) tool.value = 'draw'
}

function add(coordinates) {
  if (!canEdit.value) return
  clearRefineDraft()
  inputVersion++
  snapshot()
  const id = createManualId()
  labels.value.push({ box_id: id, category: drawClass.value, coordinates })
  if (activeTrial.value && activeTrial.value.imageId === item.value?.image_id) {
    const method = activeTrial.value.hadRefine ? 'refine_fallback_manual' : 'manual_box'
    finalizeActiveTrial(method, { id, category: drawClass.value, coordinates })
  }
  select(id, true)
  tool.value = 'select'
}

function remove(id) {
  if (!canEdit.value || hasActiveDraft.value || !labels.value.some(label => label.box_id === id)) return
  cancelRefine()
  cancelPolyEdit()
  inputVersion++
  snapshot()
  labels.value = labels.value.filter(label => label.box_id !== id)
  if (!store.session?.blind) {
    const dec = buildRemovalDecision(decisions.value, item.value?.boxes, id)
    if (dec) recordDecision(dec.box_id, dec)
  }
  if (selected.value === id && !objects.value.some(row => row.id === id)) selected.value = ''
}

function changeClass(label, category) {
  if (!canEdit.value || hasActiveDraft.value || label.category === category) return
  cancelRefine()
  inputVersion++
  snapshot()
  select(label.box_id)
  label.category = category
  if (!store.session?.blind) {
    const cid = findCandidateIdForLabel(decisions.value, item.value?.boxes, label.box_id)
    if (cid) {
      const prevSource = decisions.value[cid]?.source === 'refine' ? 'refine' : 'reviewer'
      recordDecision(cid, { label_id: label.box_id, decision: 'modified', source: prevSource })
    }
  }
}

function accept(row) {
  if (!canEdit.value || hasActiveDraft.value || !row.ai?.predicted) return
  const trial = startOrContinueTrial({
    targetId: row.id,
    kind: row.label ? 'existing' : 'missing',
    category: row.ai.predicted.category,
    errorStatus: row.ai?.status || null,
    initialCoordinates: row.label?.coordinates || row.ai.predicted.coordinates,
    fallbackMethod: 'manual',
  })
  clearRefineDraft()
  inputVersion++
  snapshot()
  const { category, coordinates } = row.ai.predicted
  const box = { box_id: row.id, category, coordinates: clone(coordinates) }
  const position = labels.value.findIndex(label => label.box_id === row.id)
  if (position >= 0 && (labels.value[position].polygon || serverPolygonsById.value.has(row.id))) {
    clearedPolygons.value = new Set([...clearedPolygons.value, row.id])
  }
  if (position < 0) labels.value.push(box)
  else labels.value.splice(position, 1, box)
  if (!store.session?.blind) {
    const cid = findCandidateIdForLabel(decisions.value, item.value?.boxes, row.id) || row.id
    recordDecision(cid, { label_id: row.id, decision: 'accepted', source: 'prediction' })
  } else {
    resolvedAI.value = new Set([...resolvedAI.value, row.id])
  }
  if (trial) {
    finalizeActiveTrial(trial.hadRefine ? 'refine_fallback_manual' : 'manual_accept_ai', {
      id: row.id,
      category,
      coordinates: box.coordinates,
    })
  }
  selectRow({ ...row, label: box })
}

function dismissAI(row) {
  if (!canEdit.value || hasActiveDraft.value || store.session?.blind || !row?.ai || row.ai.status === 'OK') return
  cancelRefine()
  inputVersion++
  snapshot()
  recordDecision(row.id, {
    label_id: row.label?.box_id || null,
    decision: 'dismissed',
    source: 'reviewer',
  })
  if (!row.label) {
    errors.value = errors.value.filter(error => error.box_id !== row.id)
    if (selected.value === row.id) selected.value = ''
  }
}

function decisionLabel(decision) {
  if (!decision) return ''
  const map = { accepted: 'Đã nhận', modified: 'Đã sửa', dismissed: 'Đã bác' }
  return `AI · ${map[decision.decision] || decision.decision} (${decision.source})`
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
  if (!canEdit.value || hasActiveRefine.value) return
  cancelRefine()
  inputVersion++
  snapshot()
  errors.value = errors.value.filter(error => error.box_id !== id)
  errors.value.push(...codes.map(code => ({ box_id: id, code })))
  select(id)
}

function reset(old) {
  abandonActiveTrial()
  closeContextMenu()
  clearRefineDraft()
  cancelPolyEdit()
  lassoTarget.value = null
  inputVersion++
  labels.value = clone(old?.corrected_labels || item.value.original_labels || [])
  serverPolygonsById.value = new Map(
    (old?.corrected_labels || [])
      .filter(label => Array.isArray(label?.polygon) && label.polygon.length >= 3)
      .map(label => [label.box_id, clone(label.polygon)])
  )
  clearedPolygons.value = new Set()
  errors.value = clone(old?.confirmed_errors || [])
  const restored = restoreSuggestionDecisions(old, [...restoreAI(old)])
  decisions.value = restored.decisions
  resolvedAI.value = restored.resolvedIds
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
  if ((history.value.length || hasActiveDraft.value) && !force && !window.confirm('Bỏ thay đổi chưa lưu?')) return
  closeContextMenu()
  cancelRefine()
  cancelPolyEdit()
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
  if (hasActiveRefine.value || hasActivePolyEdit.value) {
    ElMessage.warning('Áp dụng (Enter) hoặc hủy (Esc) bản xem trước trước khi lưu.')
    return
  }
  if (activeTrial.value?.canCommitManual) commitManualTrial()
  else if (activeTrial.value) abandonActiveTrial()
  const originals = new Map(item.value.original_labels.map(label => [label.box_id, label]))
  const edited = resolvedAI.value.size || Object.keys(decisions.value).length || errors.value.length || originals.size !== labels.value.length || labels.value.some(label => {
    const original = originals.get(label.box_id)
    return !original || original.category !== label.category ||
      !polygonsEqual(label.polygon, original.polygon) ||
      label.coordinates.some((coordinate, axis) => coordinate !== original.coordinates[axis])
  })
  const serializedLabels = labels.value.map(label => {
    const copy = clone(label)
    if (!copy.polygon && (serverPolygonsById.value.has(label.box_id) || clearedPolygons.value.has(label.box_id))) {
      copy.polygon = null
    }
    return copy
  })
  const payload = {
    image_id: item.value.image_id,
    review_status: edited ? 'edited' : 'confirmed',
    duration_ms: Math.round(elapsed),
    corrected_labels: serializedLabels,
    confirmed_errors: errors.value,
    ...(store.session?.blind ? {} : { suggestion_decisions: serializeSuggestionDecisions(decisions.value) }),
  }
  busy.value = true
  try {
    const id = item.value.image_id
    await store.save(payload)
    serverPolygonsById.value = new Map(
      labels.value
        .filter(label => Array.isArray(label?.polygon) && label.polygon.length >= 3)
        .map(label => [label.box_id, clone(label.polygon)])
    )
    clearedPolygons.value = new Set()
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
    if (!error?.response) {
      try {
        const id = payload.image_id
        const { data: remote } = await api.get(`${sessionPath(store.session.id)}/results/${encodeURIComponent(id)}`)
        if (remoteMatchesPayload(remote, payload, Boolean(store.session?.blind))) {
          store.results = store.results.filter(r => r.image_id !== id)
          store.results.push({ image_id: id, review_status: remote.review_status })
          serverPolygonsById.value = new Map(
            (remote.corrected_labels || [])
              .filter(label => Array.isArray(label?.polygon) && label.polygon.length >= 3)
              .map(label => [label.box_id, clone(label.polygon)])
          )
          clearedPolygons.value = new Set()
          lastSaved.value = id
          history.value = []
          tool.value = 'select'
          try {
            localStorage.setItem(aiDecisionKey(id), JSON.stringify([...resolvedAI.value]))
          } catch {}
          ElMessage.success('Đã đồng bộ kết quả đã lưu trên máy chủ')
          return
        }
      } catch {
        // Keep unsaved local edits intact for retry
      }
    }
    notify(error)
  } finally {
    busy.value = false
  }
}

async function settings(mode){if(busy.value||detailLoading.value||history.value.length||hasActiveDraft.value){ElMessage.warning('Lưu hoặc bỏ thay đổi trước khi đổi chế độ');return;}busy.value=true;try{await store.settings({mode});lastSaved.value=null;await go(0,true)}catch(e){notify(e)}finally{busy.value=false}}
function openSummary() {
  if (busy.value || detailLoading.value) return
  if ((history.value.length || hasActiveDraft.value) && !window.confirm('Mở tổng kết và bỏ thay đổi chưa lưu?')) return
  cancelRefine()
  cancelPolyEdit()
  router.push({ path: '/summary/' + store.session.id, state: { reviewIndex: index.value } })
}

async function complete() {
  if (busy.value || detailLoading.value || completing.value) return
  if (history.value.length || hasActiveDraft.value) {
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
  if (hasActiveDraft.value) {
    ElMessage.warning('Áp dụng (Enter) hoặc hủy (Esc) bản xem trước trước khi xóa.')
    return
  }
  const row = objects.value.find(object => object.id === selected.value)
  if (row?.label) remove(row.id)
  else if (row?.ai?.status === 'MISSING') dismissAI(row)
}

function key(e) {
  if (e.target?.closest?.('.agent-widget')) return
  const k = e.key.toLowerCase()
  const modalOpen = drawDialog.value || completing.value || phase3Drawer.value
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
  if (contextMenu.value && (k === 'escape' || e.code === 'Escape')) {
    e.preventDefault()
    e.stopPropagation()
    closeContextMenu()
    return
  }
  if (hasActivePolyEdit.value) {
    if (k === 'enter' || e.code === 'Enter') {
      e.preventDefault()
      e.stopPropagation()
      applyPolyEdit()
      return
    }
    if (k === 'escape' || e.code === 'Escape') {
      e.preventDefault()
      e.stopPropagation()
      cancelPolyEdit()
      return
    }
  }
  if (hasActiveRefine.value) {
    if (k === 'enter' || e.code === 'Enter') {
      e.preventDefault()
      e.stopPropagation()
      applyRefine()
      return
    }
    if (k === 'escape' || e.code === 'Escape') {
      e.preventDefault()
      e.stopPropagation()
      cancelRefine()
      return
    }
    if ((k === '1' || e.code === 'Digit1') && !store.session?.blind) {
      e.preventDefault()
      e.stopPropagation()
      toggleBrushMode('keep')
      return
    }
    if ((k === '2' || e.code === 'Digit2') && !store.session?.blind) {
      e.preventDefault()
      e.stopPropagation()
      toggleBrushMode('remove')
      return
    }
  }
  if (hasActiveDraft.value) return
  if ((tool.value === 'lasso' || tool.value === 'draw') && (k === 'escape' || e.code === 'Escape')) {
    e.preventDefault()
    e.stopPropagation()
    canvas.value?.clearTransient?.()
    tool.value = 'select'
    lassoTarget.value = null
    return
  }
  if (k === ' ' && e.target.closest?.('button, a')) return
  const actions = {
    a: saveReview,
    e: startDraw,
    l: startLassoNew,
    n: nextSuspicion,
    r: () => startRefine(),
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

onMounted(async () => {
  window.addEventListener('keydown', key, true)
  window.addEventListener('pointerdown', onWindowPointerDown, true)
  try {
    if (auth.role === 'ADMIN') {
      router.replace('/summary/' + route.params.id)
      return
    }
    store.$reset()
    await store.load(route.params.id)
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
  closeContextMenu()
  cancelRefine()
  disposeRefineWorker()
  clearInterval(timer)
  window.removeEventListener('keydown', key, true)
  window.removeEventListener('pointerdown', onWindowPointerDown, true)
})
</script>

<template>
  <div v-if="store.session" class="workspace"><div class="workbar"><strong>Task #{{store.session.task_id}} · Phiên #{{store.session.id}}</strong><span class="muted">{{store.session.username}}</span><el-radio-group v-if="!store.session.blind" :model-value="store.session.mode" size="small" @change="settings"><el-radio-button value="standard">Chuẩn</el-radio-button><el-radio-button value="safety">An toàn</el-radio-button></el-radio-group><span v-else class="tag">Tuần tự</span><span>{{reviewed.length}} / {{store.total}} ảnh đã lưu</span><div class="grow"></div><span v-if="!store.session.blind && activeTrial?.canCommitManual" class="p3-active-pill">Đang đo #{{ activeTrial.targetId }} <button type="button" @click="commitManualTrial">Chốt</button></span><el-button v-if="!store.session.blind" size="small" @click="phase3Drawer = true">Đo P3 · {{ phase3Trials.length }}</el-button><el-button size="small" @click="openSummary">Tổng kết</el-button><el-button size="small" type="primary" @click="complete">Kết thúc</el-button></div>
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
      <div class="canvasbar"><el-button size="small" @click="go(index-1)">‹</el-button><span>{{item?.image_id}} · {{index+1}} / {{store.total}}</span><span v-if="item" class="save-state" aria-live="polite">{{ hasActivePolyEdit ? 'Sửa đoạn viền đa giác' : (hasActiveRefine ? 'Xem trước bám biên' : (resultMap[item.image_id] && !history.length ? 'Đã lưu' : 'Chưa lưu')) }}</span><el-button size="small" @click="go(index+1)">›</el-button><div class="grow"></div><el-button v-if="!store.session.blind" size="small" :disabled="!canEdit || hasActiveDraft" @click="nextSuspicion">Nghi vấn (N) · {{ unresolvedCount }}</el-button><el-button size="small" @click="canvas?.fit()">Fit</el-button><el-button v-if="!store.session.blind" size="small" @click="canvas?.focus()">Focus</el-button></div>
      <div v-if="refineDraft" class="refinebar" role="status" aria-live="polite">
        <span v-if="refineDraft.computing">Đang tính bám biên cho {{ refineDraft.category }}…</span>
        <template v-else>
          <span>
            Xem trước {{ refineDraft.kind === 'new' ? 'tạo mới' : `#${refineDraft.targetId}` }} · {{ refineDraft.category }} ({{ refineDraft.preview?.ms ?? 0 }} ms)
          </span>
          <el-select v-if="refineDraft.kind === 'new'" v-model="drawClass" size="small" style="width:130px" aria-label="Đổi nhãn tạo mới"
            @change="category => { if (refineDraft) refineDraft = { ...refineDraft, category } }">
            <el-option v-for="category in classes" :key="category" :label="category" :value="category"/>
          </el-select>
          <span v-if="refineDraft.strokes?.length" class="stroke-chip">
            {{ refineDraft.strokes.length }} nét
          </span>
          <span v-if="refineDraft.preview?.hasMultiple" class="refine-warn">
            {{ refineDraft.preview.componentCount }} vùng tách rời{{ refineDraft.keepPrimaryOnly ? '' : ' (chỉ lưu khung)' }}
          </span>
        </template>
        <div class="grow"></div>
        <el-button size="small" :type="tool === 'brush' && brushMode === 'keep' ? 'success' : 'default'"
          :disabled="!canBrush" @click="toggleBrushMode('keep')">+ Giữ (1)</el-button>
        <el-button size="small" :type="tool === 'brush' && brushMode === 'remove' ? 'danger' : 'default'"
          :disabled="!canBrush" @click="toggleBrushMode('remove')">- Loại (2)</el-button>
        <el-select v-model="brushRadius" size="small" style="width:88px" aria-label="Cỡ cọ">
          <el-option label="Nhỏ 4" :value="4"/>
          <el-option label="Vừa 8" :value="8"/>
          <el-option label="Lớn 14" :value="14"/>
        </el-select>
        <el-button v-if="refineDraft.strokes?.length" :disabled="refineDraft.computing" size="small" @click="undoStroke">Hoàn tác nét</el-button>
        <el-button v-if="!refineDraft.computing && refineDraft.preview?.hasMultiple" size="small" @click="togglePrimaryComponent">
          {{ refineDraft.keepPrimaryOnly ? 'Gộp mọi vùng' : 'Chỉ vùng chính' }}
        </el-button>
        <el-button v-if="!refineDraft.computing && refineDraft.sourceType !== 'lasso'" size="small" @click="toggleRefineExpand">
          {{ refineDraft.expanded ? 'Khung gốc' : 'Nới vùng' }}
        </el-button>
        <el-button v-if="!refineDraft.computing && refineDraft.sourceType === 'lasso'" size="small" @click="retryLasso">
          Khoanh lại
        </el-button>
        <el-button v-if="!refineDraft.computing && refineDraft.preview" size="small" type="primary" @click="applyRefine">Áp dụng (Enter)</el-button>
        <el-button size="small" @click="cancelRefine">Hủy (Esc)</el-button>
      </div>
      <div v-else-if="polyEdit && !store.session.blind" class="refinebar polybar" role="status" aria-live="polite">
        <span v-if="polyEdit.anchorA === null">
          Sửa đoạn viền #{{ polyEdit.boxId }} ({{ polyEdit.polygon.length }} đỉnh) · Nhấp đỉnh neo thứ 1 (A)
        </span>
        <span v-else-if="polyEdit.anchorB === null">
          Neo A = #{{ polyEdit.anchorA }} · Nhấp đỉnh neo thứ 2 (B) quanh đoạn cần thay
        </span>
        <span v-else-if="polyEdit.previewPolygon">
          Xem trước đoạn mới · {{ polyEdit.previewPolygon.length }} đỉnh (cung cam = đoạn bị thay, cung xanh = giữ nguyên)
        </span>
        <span v-else>
          Neo A=#{{ polyEdit.anchorA }} ↔ B=#{{ polyEdit.anchorB }} · Kéo chuột vẽ đoạn viền mới hoặc nối thẳng
        </span>
        <div class="grow"></div>
        <el-button v-if="polyEdit.anchorA !== null && polyEdit.anchorB !== null" size="small" @click="swapPolyArc">Đổi cung thay</el-button>
        <el-button v-if="polyEdit.anchorA !== null && polyEdit.anchorB !== null" size="small" @click="straightenPolySegment">Nối thẳng A–B</el-button>
        <el-button v-if="polyEdit.anchorA !== null" size="small" @click="resetPolyAnchors">Chọn lại neo</el-button>
        <el-button v-if="polyEdit.previewPolygon" size="small" type="primary" @click="applyPolyEdit">Áp dụng (Enter)</el-button>
        <el-button size="small" @click="cancelPolyEdit">Hủy (Esc)</el-button>
      </div>
      <div v-else-if="tool === 'lasso' && !store.session.blind" class="refinebar lasso-banner" role="status">
        <span v-if="lassoTarget">Khoanh lại vật thể #{{ lassoTarget.id }} ({{ lassoTarget.category }}) · Kéo vòng kín quanh vật thể</span>
        <template v-else>
          <span>Khoanh tạo mới · Nhãn:</span>
          <el-select v-model="drawClass" size="small" style="width:130px" aria-label="Nhãn tạo mới khi khoanh">
            <el-option v-for="category in classes" :key="category" :label="category" :value="category"/>
          </el-select>
          <span>Kéo vòng kín quanh vật thể chưa có nhãn</span>
        </template>
        <div class="grow"></div>
        <el-button size="small" @click="() => { canvas?.clearTransient?.(); tool = 'select'; lassoTarget = null }">Hủy (Esc)</el-button>
      </div>
      <div class="canvasbody">
        <div class="tools" role="group" aria-label="Công cụ trên ảnh">
          <button aria-label="Chọn và di chuyển" title="Chọn và di chuyển" :aria-pressed="tool === 'select'"
            :class="{ active: tool === 'select' }" @click="() => { tool = 'select'; brushMode = null; lassoTarget = null }">↖</button>
          <button aria-label="Vẽ box" title="Vẽ box (E)" :disabled="!canEdit"
            :aria-pressed="tool === 'draw'" :class="{ active: tool === 'draw' }" @click="startDraw">□</button>
          <button v-if="!store.session.blind" aria-label="Khoanh tạo mới" title="Khoanh tạo mới (L)" :disabled="!canEdit"
            :aria-pressed="tool === 'lasso' && !lassoTarget" :class="{ active: tool === 'lasso' && !lassoTarget }" @click="startLassoNew">◯</button>
          <button v-if="!store.session.blind" aria-label="Bám biên từ khung" title="Bám biên từ khung (R)" :disabled="!canStartRefine"
            :class="{ active: hasActiveRefine }" @click="startRefine()">✦</button>
          <button aria-label="Hoàn tác" title="Hoàn tác (Ctrl+Z)" :disabled="busy || detailLoading || (!history.length && !lastSaved && !hasActiveDraft && tool !== 'lasso' && tool !== 'draw' && tool !== 'polyseg')" @click="undo">↶</button>
          <button class="save-tool" aria-keyshortcuts="Control+S Meta+S" aria-label="Lưu" title="Lưu (Ctrl+S)" :disabled="!canEdit" @click="saveReview">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
              <path d="M4 3h13l4 4v14H3V3zM7 3v6h9V3M7 21v-8h10v8"/>
            </svg>
          </button>
        </div>
        <AnnotationCanvas ref="canvas" :item="item" :session-id="store.session.id" :labels="labels" :resolved-ai="resolvedAI"
          :selected="selected" :editing="canEdit && !hasActiveDraft" :can-brush="canBrush" :tool="tool"
          :brush-mode="brushMode" :brush-radius="brushRadius" :show-clean="showClean" :blind="store.session.blind"
          :refine-preview="refinePreview" :poly-edit="polyEdit"
          @select="id => select(id, true)" @change="change" @add="add" @loaded="loaded"
          @lasso-end="handleLassoEnd" @context-menu="handleContextMenu"
          @stroke-end="handleStrokeEnd" @edit-start="onCanvasEditStart"
          @poly-anchor-pick="pickPolyAnchor" @poly-segment-end="handlePolySegmentEnd"/>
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
        <div v-if="!store.session.blind && dismissedList.length" class="dismissed-panel">
          <small class="dismissed-title">Đã bác gợi ý AI ({{ dismissedList.length }})</small>
          <div v-for="d in dismissedList" :key="'dis-' + d.box_id" class="dismissed-item">
            <span>#{{ d.box_id }} · {{ d.category || d.status }}</span>
            <el-button size="small" text type="primary" :disabled="!canEdit || hasActiveDraft" @click="restoreDismissed(d.box_id)">Khôi phục</el-button>
          </div>
        </div>
        <article v-for="row in objects" :key="row.id" :data-box-id="row.id" class="label-row"
          :class="{ 'label-selected': selected === row.id }">
          <button class="object" type="button" :aria-pressed="selected === row.id" @click="selectRow(row)">
            <strong>{{ row.label?.category || row.ai?.predicted?.category || row.ai?.original?.category || 'Box đã xóa' }}</strong>
            <small v-if="row.ai">AI · {{ row.ai.status }} {{ row.ai.error_probability?.toFixed(2) }}</small>
            <small v-if="row.decision" class="decision-pill">{{ decisionLabel(row.decision) }}</small>
            <small v-if="row.label?.polygon?.length" class="poly-pill">Đa giác · {{ row.label.polygon.length }} đỉnh</small>
            <small>{{ row.id }}</small>
          </button>
          <div class="label-controls">
            <el-select v-if="row.label" :model-value="row.label.category" size="small" aria-label="Đổi nhãn"
              :disabled="!canEdit || hasActiveDraft" @change="category => changeClass(row.label, category)">
              <el-option v-for="category in classes" :key="category" :label="category" :value="category"/>
            </el-select>
            <el-select :model-value="row.errors" multiple size="small" placeholder="Ghi nhận lỗi" aria-label="Ghi nhận lỗi"
              :disabled="!canEdit || hasActiveDraft" @change="codes => setErrors(row.id, codes)">
              <el-option v-for="code in errorCodes" :key="code" :label="code" :value="code"/>
            </el-select>
            <div v-if="row.label || row.ai?.predicted || (!store.session.blind && row.ai && row.ai.status !== 'OK')">
              <el-button v-if="row.label" size="small" :disabled="!canEdit || hasActiveDraft" @click="remove(row.id)">Xóa box</el-button>
              <el-button v-if="row.ai?.predicted" size="small" :disabled="!canEdit || hasActiveDraft" @click="accept(row)">Nhận AI</el-button>
              <el-button v-if="!store.session.blind && (row.label || row.ai?.predicted)" size="small" :disabled="!canEdit || hasActivePolyEdit" @click="startRefine(row)">Bám biên</el-button>
              <el-button v-if="!store.session.blind && (row.label || row.ai?.predicted)" size="small" :disabled="!canEdit || hasActivePolyEdit" @click="startRelasso(row)">Khoanh lại</el-button>
              <el-button v-if="!store.session.blind && row.label?.polygon?.length >= 3" size="small" :disabled="!canEdit || hasActiveDraft" @click="startPolyEdit(row)">Sửa viền</el-button>
              <el-button v-if="!store.session.blind && row.label?.polygon?.length >= 3" size="small" :disabled="!canEdit || hasActiveDraft" @click="removePolygon(row.id)">Bỏ viền</el-button>
              <el-button v-if="!store.session.blind && row.ai && row.ai.status !== 'OK' && !resolvedAI.has(row.id)" size="small" :disabled="!canEdit || hasActiveDraft" @click="dismissAI(row)">{{ row.label ? 'Bác AI' : 'Xóa AI' }}</el-button>
            </div>
          </div>
        </article>
      </div>
    </aside>
  </div>
  <div v-if="contextMenu" class="canvas-context-menu" :style="{ left: contextMenu.x + 'px', top: contextMenu.y + 'px' }" role="menu">
    <template v-if="contextMenu.row && (contextMenu.row.label || contextMenu.row.ai?.predicted)">
      <button type="button" role="menuitem" @click="startRefine(contextMenu.row)">Bám biên (R) · #{{ contextMenu.row.id }}</button>
      <button type="button" role="menuitem" @click="startRelasso(contextMenu.row)">Khoanh lại vật thể này</button>
      <button v-if="contextMenu.row.label?.polygon?.length >= 3" type="button" role="menuitem" @click="startPolyEdit(contextMenu.row)">Sửa đoạn viền</button>
      <button v-if="contextMenu.row.label?.polygon?.length >= 3" type="button" role="menuitem" @click="() => { const id = contextMenu.row.id; closeContextMenu(); removePolygon(id) }">Bỏ viền</button>
      <button v-if="contextMenu.row.label" type="button" role="menuitem" @click="() => { const id = contextMenu.row.id; closeContextMenu(); remove(id) }">Xóa box</button>
    </template>
    <button type="button" role="menuitem" @click="startLassoNew()">Khoanh tạo mới (L)</button>
  </div>
  <el-dialog v-model="drawDialog" title="Chọn nhãn để vẽ box" width="min(360px, 95vw)">
    <el-select v-model="drawClass" aria-label="Nhãn cho box mới">
      <el-option v-for="category in classes" :key="category" :label="category" :value="category"/>
    </el-select>
    <template #footer>
      <el-button @click="drawDialog = false">Hủy</el-button>
      <el-button type="primary" :disabled="!canEdit" @click="confirmDraw">Vẽ box</el-button>
    </template>
  </el-dialog>
  <Phase3BenchmarkDrawer
    v-if="!store.session.blind"
    v-model="phase3Drawer"
    :trials="phase3Trials"
    :manifest="phase3Manifest"
    :assigned-method="phase3AssignedMethod"
    :active-trial="activeTrial"
    :matched-entry="matchedManifestEntry"
    @update:assigned-method="v => { phase3AssignedMethod = v }"
    @commit-active="commitManualTrial"
    @import-manifest="handleImportManifest"
    @clear-manifest="handleClearManifest"
    @clear-trials="handleClearTrials"
  />
  </div>
  <main v-else class="page">Đang mở phiên…</main>
</template>

<style scoped>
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
.refinebar { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; padding: 6px 14px; background: #ecfdf5; border-bottom: 1px solid #a7f3d0; color: #065f46; font-size: 13px; }
.refinebar.lasso-banner { background: #eff6ff; border-bottom-color: #bfdbfe; color: #1e40af; }
.refinebar.polybar { background: #ecfeff; border-bottom-color: #a5f3fc; color: #155e75; }
.poly-pill { color: #0e7490; font-weight: 600; }
.refine-warn { font-size: 12px; color: #b45309; font-weight: 600; }
.stroke-chip { font-size: 12px; background: #d1fae5; color: #065f46; padding: 2px 7px; border-radius: 999px; font-weight: 600; }
.p3-active-pill { display: inline-flex; align-items: center; gap: 6px; padding: 3px 8px; border-radius: 999px; background: #e0f2fe; color: #0369a1; font-size: 12px; font-weight: 600; }
.p3-active-pill button { border: 0; background: #0284c7; color: #fff; border-radius: 999px; padding: 2px 8px; font-size: 11px; cursor: pointer; }
.decision-pill { color: #0f766e; font-weight: 600; }
.dismissed-panel { margin-top: 8px; padding: 8px; border: 1px dashed #cbd5e1; border-radius: 6px; background: #f8fafc; display: grid; gap: 4px; }
.dismissed-title { color: #475569; font-weight: 700; }
.dismissed-item { display: flex; align-items: center; justify-content: space-between; gap: 6px; font-size: 12px; color: #334155; }
.canvas-context-menu { position: fixed; z-index: 60; min-width: 196px; background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; box-shadow: 0 10px 25px rgba(15, 23, 42, 0.18); padding: 4px; display: grid; gap: 2px; }
.canvas-context-menu button { text-align: left; background: transparent; border: 0; border-radius: 6px; padding: 7px 10px; font-size: 13px; color: #1e293b; }
.canvas-context-menu button:hover { background: #e0f2fe; color: #0369a1; }
@media (max-width: 1000px) {
  .workgrid.queue-collapsed { grid-template-columns: 40px minmax(0, 1fr) 240px; }
}
</style>

import { validBox } from './refine.js'

export const PHASE3_TRIALS_STORAGE_KEY = 'reviewlab:phase3-trials:v1'
export const PHASE3_MANIFEST_STORAGE_KEY = 'reviewlab:phase3-manifest:v1'

const CSV_COLUMNS = [
  'trial_id',
  'session_id',
  'image_id',
  'object_id',
  'category',
  'error_status',
  'pair_id',
  'assigned_method',
  'completion_method',
  'total_ms',
  'initial_preview_ms',
  'last_preview_ms',
  'max_preview_ms',
  'is_cold_start',
  'stroke_count',
  'keep_strokes',
  'remove_strokes',
  'undo_strokes',
  'recompute_count',
  'fallback_to_manual',
  'component_count',
  'keep_primary_only',
  'integrity_ok',
  'initial_coordinates',
  'final_coordinates',
  'reference_coordinates',
  'reference_iou',
  'created_at',
]

/**
 * Computes exact Intersection-over-Union for two normalized [x1, y1, x2, y2] boxes.
 */
export function computeIoU(boxA, boxB) {
  if (!validBox(boxA) || !validBox(boxB)) return null
  const ix1 = Math.max(boxA[0], boxB[0])
  const iy1 = Math.max(boxA[1], boxB[1])
  const ix2 = Math.min(boxA[2], boxB[2])
  const iy2 = Math.min(boxA[3], boxB[3])
  const iw = Math.max(0, ix2 - ix1)
  const ih = Math.max(0, iy2 - iy1)
  const intersection = iw * ih
  const areaA = (boxA[2] - boxA[0]) * (boxA[3] - boxA[1])
  const areaB = (boxB[2] - boxB[0]) * (boxB[3] - boxB[1])
  const union = areaA + areaB - intersection
  if (union <= 0) return 0
  return intersection / union
}

/**
 * Computes arithmetic median over finite numeric inputs; returns null if empty.
 */
export function computeMedian(values) {
  const nums = (values || [])
    .filter((v) => typeof v === 'number' && Number.isFinite(v))
    .sort((a, b) => a - b)
  const n = nums.length
  if (!n) return null
  const mid = Math.floor(n / 2)
  return n % 2 === 1 ? nums[mid] : (nums[mid - 1] + nums[mid]) / 2
}

/**
 * Builds one normalized Phase 3 per-object measurement record.
 */
export function buildPhase3TrialRecord(input) {
  const finalCoords = validBox(input.final_coordinates) ? [...input.final_coordinates] : null
  const refCoords = validBox(input.reference_coordinates) ? [...input.reference_coordinates] : null
  const initialCoords = validBox(input.initial_coordinates) ? [...input.initial_coordinates] : null
  const refIoU = finalCoords && refCoords ? computeIoU(finalCoords, refCoords) : null

  return {
    trial_id: input.trial_id || globalThis.crypto?.randomUUID?.() || `p3-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`,
    session_id: input.session_id ?? null,
    image_id: String(input.image_id || ''),
    object_id: String(input.object_id || ''),
    category: String(input.category || ''),
    error_status: input.error_status || null,
    pair_id: input.pair_id || null,
    assigned_method: input.assigned_method || 'unassigned',
    completion_method: input.completion_method || 'manual_adjust',
    total_ms: Math.max(0, Math.round(input.total_ms || 0)),
    initial_preview_ms: typeof input.initial_preview_ms === 'number' && Number.isFinite(input.initial_preview_ms)
      ? Math.max(0, Math.round(input.initial_preview_ms))
      : null,
    last_preview_ms: typeof input.last_preview_ms === 'number' && Number.isFinite(input.last_preview_ms)
      ? Math.max(0, Math.round(input.last_preview_ms))
      : null,
    max_preview_ms: typeof input.max_preview_ms === 'number' && Number.isFinite(input.max_preview_ms)
      ? Math.max(0, Math.round(input.max_preview_ms))
      : null,
    is_cold_start: Boolean(input.is_cold_start),
    stroke_count: Math.max(0, Math.round(input.stroke_count || 0)),
    keep_strokes: Math.max(0, Math.round(input.keep_strokes || 0)),
    remove_strokes: Math.max(0, Math.round(input.remove_strokes || 0)),
    undo_strokes: Math.max(0, Math.round(input.undo_strokes || 0)),
    recompute_count: Math.max(0, Math.round(input.recompute_count || 0)),
    fallback_to_manual: Boolean(input.fallback_to_manual || input.completion_method === 'refine_fallback_manual'),
    component_count: Math.max(0, Math.round(input.component_count || 0)),
    keep_primary_only: Boolean(input.keep_primary_only),
    integrity_ok: input.integrity_ok !== false,
    initial_coordinates: initialCoords,
    final_coordinates: finalCoords,
    reference_coordinates: refCoords,
    reference_iou: refIoU === null ? null : Number(refIoU.toFixed(6)),
    created_at: input.created_at || new Date().toISOString(),
  }
}

function isRefineGroup(trial) {
  if (trial.assigned_method === 'refine') return true
  if (trial.assigned_method === 'manual') return false
  return trial.completion_method === 'refine_apply' || trial.completion_method === 'refine_fallback_manual'
}

function isManualGroup(trial) {
  if (trial.assigned_method === 'manual') return true
  if (trial.assigned_method === 'refine') return false
  return (
    trial.completion_method === 'manual_box' ||
    trial.completion_method === 'manual_adjust' ||
    trial.completion_method === 'manual_accept_ai'
  )
}

/**
 * Computes Phase 3 benchmark summary metrics against the five plan acceptance thresholds.
 */
export function evaluatePhase3Summary(trials = []) {
  const validTrials = (trials || []).filter((t) => t && t.completion_method !== 'abandoned')
  const refineTrials = validTrials.filter(isRefineGroup)
  const manualTrials = validTrials.filter(isManualGroup)

  const manualMedianMs = computeMedian(manualTrials.map((t) => t.total_ms))
  const refineMedianMs = computeMedian(refineTrials.map((t) => t.total_ms))
  const speedReductionPct =
    manualMedianMs && refineMedianMs !== null && manualMedianMs > 0
      ? ((manualMedianMs - refineMedianMs) / manualMedianMs) * 100
      : null

  const manualMedianIoU = computeMedian(manualTrials.map((t) => t.reference_iou))
  const refineMedianIoU = computeMedian(refineTrials.map((t) => t.reference_iou))
  const iouDelta =
    manualMedianIoU !== null && refineMedianIoU !== null
      ? refineMedianIoU - manualMedianIoU
      : null

  const fallbackCount = refineTrials.filter(
    (t) => t.fallback_to_manual || t.completion_method === 'refine_fallback_manual'
  ).length
  const fallbackRate = refineTrials.length ? fallbackCount / refineTrials.length : null

  const warmPreviews = validTrials.filter(
    (t) => !t.is_cold_start && typeof t.initial_preview_ms === 'number' && Number.isFinite(t.initial_preview_ms)
  )
  const warmUnder1sCount = warmPreviews.filter((t) => t.initial_preview_ms <= 1000).length
  const warmUnder1sPct = warmPreviews.length ? (warmUnder1sCount / warmPreviews.length) * 100 : null
  const warmPreviewMedianMs = computeMedian(warmPreviews.map((t) => t.initial_preview_ms))

  const integrityErrors = (trials || []).filter((t) => t?.integrity_ok === false).length

  return {
    totalTrials: (trials || []).length,
    completedTrials: validTrials.length,
    abandonedTrials: (trials || []).length - validTrials.length,
    manualCount: manualTrials.length,
    refineCount: refineTrials.length,
    manualMedianMs,
    refineMedianMs,
    speedReductionPct,
    passSpeed: speedReductionPct !== null ? speedReductionPct >= 20 : null,
    manualMedianIoU,
    refineMedianIoU,
    iouDelta,
    passIoU: iouDelta !== null ? iouDelta >= -0.02 : null,
    fallbackCount,
    fallbackRate,
    passFallback: fallbackRate !== null ? fallbackRate <= 0.25 : null,
    warmPreviewCount: warmPreviews.length,
    warmUnder1sCount,
    warmUnder1sPct,
    warmPreviewMedianMs,
    passLatency: warmUnder1sPct !== null ? warmUnder1sPct >= 95 : null,
    integrityErrors,
    passIntegrity: integrityErrors === 0,
  }
}

function escapeCsvCell(value) {
  const raw = value === null || value === undefined
    ? ''
    : Array.isArray(value) || typeof value === 'object'
      ? JSON.stringify(value)
      : String(value)
  return `"${raw.replace(/"/g, '""')}"`
}

/**
 * Serializes Phase 3 trial records into RFC-4180 CSV aligned with logic_code.md fields.
 */
export function exportPhase3Csv(trials = []) {
  const header = CSV_COLUMNS.join(',')
  const rows = (trials || []).map((trial) =>
    CSV_COLUMNS.map((col) => escapeCsvCell(trial?.[col])).join(',')
  )
  return [header, ...rows].join('\n')
}

/**
 * Parses an imported paired-experiment JSON manifest into normalized lookup entries.
 */
export function parsePhase3Manifest(raw) {
  const items = Array.isArray(raw) ? raw : Array.isArray(raw?.items) ? raw.items : null
  if (!items) throw new Error('Manifest phải là mảng JSON các cặp vật thể thử nghiệm.')
  return items
    .filter((entry) => entry && entry.image_id)
    .map((entry, idx) => ({
      pair_id: entry.pair_id ?? `pair-${Math.floor(idx / 2) + 1}`,
      image_id: String(entry.image_id),
      object_id: entry.object_id !== undefined && entry.object_id !== null ? String(entry.object_id) : '',
      category: entry.category ? String(entry.category) : '',
      assigned_method: entry.assigned_method === 'manual' || entry.assigned_method === 'refine'
        ? entry.assigned_method
        : 'unassigned',
      reference_coordinates: validBox(entry.reference_coordinates) ? [...entry.reference_coordinates] : null,
    }))
}

export function findManifestEntry(manifest = [], imageId, objectId = '') {
  if (!Array.isArray(manifest) || !imageId) return null
  if (objectId) {
    const exact = manifest.find((m) => m.image_id === imageId && m.object_id === String(objectId))
    if (exact) return exact
  }
  return null
}

export function loadPhase3Trials() {
  try {
    const raw = globalThis.localStorage?.getItem(PHASE3_TRIALS_STORAGE_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

export function savePhase3Trials(trials) {
  try {
    globalThis.localStorage?.setItem(PHASE3_TRIALS_STORAGE_KEY, JSON.stringify(trials || []))
    return true
  } catch {
    return false
  }
}

export function loadPhase3Manifest() {
  try {
    const raw = globalThis.localStorage?.getItem(PHASE3_MANIFEST_STORAGE_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

export function savePhase3Manifest(entries) {
  try {
    globalThis.localStorage?.setItem(PHASE3_MANIFEST_STORAGE_KEY, JSON.stringify(entries || []))
    return true
  } catch {
    return false
  }
}

import test from 'node:test'
import assert from 'node:assert/strict'
import {
  computeIoU,
  computeMedian,
  buildPhase3TrialRecord,
  evaluatePhase3Summary,
  exportPhase3Csv,
  parsePhase3Manifest,
  findManifestEntry,
} from './phase3Metrics.js'

test('computeIoU and computeMedian compute exact overlap and medians', () => {
  assert.equal(computeIoU([0, 0, 0.5, 0.5], [0, 0, 0.5, 0.5]), 1)
  assert.equal(computeIoU([0, 0, 0.2, 0.2], [0.5, 0.5, 0.8, 0.8]), 0)
  const iou = computeIoU([0, 0, 0.4, 0.4], [0.2, 0, 0.6, 0.4])
  assert.ok(Math.abs(iou - 1 / 3) < 1e-9)
  assert.equal(computeIoU([0.5, 0.2, 0.3, 0.4], [0, 0, 1, 1]), null)

  assert.equal(computeMedian([10, 30, 20]), 20)
  assert.equal(computeMedian([10, 40, 20, 30]), 25)
  assert.equal(computeMedian([]), null)
})

test('evaluatePhase3Summary computes Phase 3 thresholds across paired manual and refine trials', () => {
  const trials = [
    buildPhase3TrialRecord({
      image_id: 'img-1',
      object_id: '1',
      category: 'car',
      assigned_method: 'manual',
      completion_method: 'manual_adjust',
      total_ms: 4000,
      initial_coordinates: [0.1, 0.1, 0.3, 0.3],
      final_coordinates: [0.1, 0.1, 0.4, 0.4],
      reference_coordinates: [0.1, 0.1, 0.4, 0.4],
    }),
    buildPhase3TrialRecord({
      image_id: 'img-2',
      object_id: '2',
      category: 'car',
      assigned_method: 'refine',
      completion_method: 'refine_apply',
      total_ms: 2000,
      initial_preview_ms: 350,
      is_cold_start: false,
      stroke_count: 1,
      keep_strokes: 1,
      final_coordinates: [0.1, 0.1, 0.4, 0.4],
      reference_coordinates: [0.1, 0.1, 0.4, 0.4],
    }),
    buildPhase3TrialRecord({
      image_id: 'img-3',
      object_id: '3',
      category: 'person',
      assigned_method: 'refine',
      completion_method: 'refine_fallback_manual',
      total_ms: 3000,
      initial_preview_ms: 1200,
      is_cold_start: true,
      fallback_to_manual: true,
      final_coordinates: [0.2, 0.2, 0.3, 0.5],
      reference_coordinates: [0.2, 0.2, 0.3, 0.5],
    }),
  ]

  const summary = evaluatePhase3Summary(trials)
  assert.equal(summary.manualMedianMs, 4000)
  assert.equal(summary.refineMedianMs, 2500)
  assert.ok(Math.abs(summary.speedReductionPct - 37.5) < 1e-6)
  assert.equal(summary.passSpeed, true)
  assert.equal(summary.passIoU, true)
  assert.equal(summary.fallbackCount, 1)
  assert.equal(summary.fallbackRate, 0.5)
  assert.equal(summary.passFallback, false)
  // Cold start 1200ms is excluded from after-first-load SLA; 350ms warm run passes <= 1000ms
  assert.equal(summary.warmPreviewCount, 1)
  assert.equal(summary.warmUnder1sPct, 100)
  assert.equal(summary.passLatency, true)
  assert.equal(summary.passIntegrity, true)
})

test('exportPhase3Csv and manifest parsing handle fields cleanly', () => {
  const trial = buildPhase3TrialRecord({
    session_id: 1,
    image_id: '0d2c8e1d-8993cc3e',
    object_id: '5',
    category: 'car',
    assigned_method: 'refine',
    completion_method: 'refine_apply',
    total_ms: 1450,
    initial_preview_ms: 180,
    stroke_count: 2,
    keep_strokes: 1,
    remove_strokes: 1,
    undo_strokes: 1,
    recompute_count: 3,
    final_coordinates: [0.3, 0.4, 0.5, 0.6],
  })
  const csv = exportPhase3Csv([trial])
  const lines = csv.split('\n')
  assert.equal(lines.length, 2)
  assert.match(lines[0], /trial_id,session_id,image_id,object_id/)
  assert.match(lines[1], /"0d2c8e1d-8993cc3e","5","car",""/)

  const manifest = parsePhase3Manifest([
    { pair_id: 'P1', image_id: 'img-a', object_id: 5, assigned_method: 'refine', reference_coordinates: [0.1, 0.1, 0.4, 0.4] },
  ])
  assert.equal(manifest.length, 1)
  const hit = findManifestEntry(manifest, 'img-a', '5')
  assert.equal(hit?.pair_id, 'P1')
  assert.equal(hit?.assigned_method, 'refine')
})

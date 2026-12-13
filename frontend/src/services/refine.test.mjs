import test from 'node:test'
import assert from 'node:assert/strict'
import {
  validBox,
  polygonArea,
  normalizedBounds,
  computeSearchCoordinates,
  buildBoxRefineRegion,
  buildPolygonRefineRegion,
  expandRoiWithStrokes,
  refine,
  cancelRefineRequest,
} from './refine.js'

test('normalizedBounds matches logic_code.md specification example', () => {
  const coords = normalizedBounds(
    { x: 320, y: 260, width: 240, height: 140 },
    { minX: 16, minY: 10, maxX: 199, maxY: 90 },
    1280,
    720
  )
  assert.deepEqual(coords, [0.2625, 0.375, 0.40625, 0.4875])
})

test('validBox rejects inverted, zero-area, non-finite, and out-of-range boxes', () => {
  assert.equal(validBox([0.1, 0.2, 0.3, 0.4]), true)
  assert.equal(validBox([0.3, 0.2, 0.3, 0.4]), false)
  assert.equal(validBox([0.4, 0.2, 0.3, 0.4]), false)
  assert.equal(validBox([-0.01, 0.2, 0.3, 0.4]), false)
  assert.equal(validBox([0.1, 0.2, 1.01, 0.4]), false)
  assert.equal(validBox([0.1, 0.2, Number.NaN, 0.4]), false)
})

test('buildBoxRefineRegion floors left/top, ceils right/bottom, and clips to image bounds', () => {
  const region = buildBoxRefineRegion([0.001, 0.002, 0.1, 0.1], 1280, 720, { minPad: 16, maxPad: 48 })
  assert.equal(region.roi.x, 0)
  assert.equal(region.roi.y, 0)
  assert.ok(region.roi.width >= 128 + 16)
  assert.ok(region.roi.height >= 72 + 16)
  assert.equal(region.outline.length, 4)
  assert.equal(region.imageOutline.length, 4)

  const rightEdge = buildBoxRefineRegion([0.95, 0.9, 1.0, 1.0], 1280, 720, { minPad: 16, maxPad: 48 })
  assert.equal(rightEdge.roi.x + rightEdge.roi.width, 1280)
  assert.equal(rightEdge.roi.y + rightEdge.roi.height, 720)
})

test('expandRoiWithStrokes keeps base ROI when strokes stay inside and expands ROI when keep strokes extend outside', () => {
  const base = buildBoxRefineRegion([0.25, 0.3, 0.4, 0.5], 1280, 720)
  const inside = expandRoiWithStrokes(base, 1280, 720, [
    { mode: 'keep', radius: 6, points: [[base.roi.x + 30, base.roi.y + 30]] },
    { mode: 'remove', radius: 8, points: [[base.roi.x + base.roi.width + 80, base.roi.y + 40]] },
  ])
  assert.deepEqual(inside.roi, base.roi)
  assert.equal(inside.roiStrokes.length, 2)
  assert.deepEqual(inside.roiStrokes[0].points[0], [30, 30])

  const extended = expandRoiWithStrokes(base, 1280, 720, [
    { mode: 'keep', radius: 10, points: [[base.roi.x + base.roi.width + 60, base.roi.y + 20]] },
  ], 16)
  assert.ok(extended.roi.x + extended.roi.width >= base.roi.x + base.roi.width + 60 + 26)
  assert.equal(extended.outline[0][0], base.imageOutline[0][0] - extended.roi.x)
})

test('computeSearchCoordinates unions predicted box on expand and expands standalone boxes', () => {
  const base = [0.35, 0.43, 0.48, 0.65]
  const pred = [0.32, 0.4, 0.5, 0.69]
  assert.deepEqual(computeSearchCoordinates(base, pred, false), base)

  const expandedUnion = computeSearchCoordinates(base, pred, true)
  assert.ok(expandedUnion[0] < pred[0])
  assert.ok(expandedUnion[1] < pred[1])
  assert.ok(expandedUnion[2] > pred[2])
  assert.ok(expandedUnion[3] > pred[3])

  const expandedAlone = computeSearchCoordinates(base, null, true)
  assert.ok(expandedAlone[0] < base[0])
  assert.ok(expandedAlone[1] < base[1])
  assert.ok(expandedAlone[2] > base[2])
  assert.ok(expandedAlone[3] > base[3])
})

test('buildPolygonRefineRegion validates closed polygons, rejects tiny/incomplete loops, and aligns ROI', () => {
  const tooFew = buildPolygonRefineRegion([[10, 10], [20, 20]], 1280, 720)
  assert.equal(tooFew.ok, false)
  assert.equal(tooFew.code, 'incomplete_lasso')

  const tiny = buildPolygonRefineRegion([[10, 10], [12, 10], [12, 12], [10, 12]], 1280, 720)
  assert.equal(tiny.ok, false)
  assert.equal(tiny.code, 'empty_lasso')

  const valid = buildPolygonRefineRegion(
    [[330.4, 270.2], [520.6, 270.2], [520.6, 350.8], [330.4, 350.8]],
    1280,
    720
  )
  assert.equal(valid.ok, true)
  assert.ok(valid.roi.x < 330 && valid.roi.y < 270)
  assert.ok(valid.roi.x + valid.roi.width > 521 && valid.roi.y + valid.roi.height > 351)
  assert.equal(valid.outline.length, 4)
  assert.ok(Math.abs(valid.outline[0][0] - (330.4 - valid.roi.x)) < 1e-9)
  assert.ok(Math.abs(polygonArea([[0, 0], [10, 0], [10, 5], [0, 5]]) - 50) < 1e-9)
})
test('refine rejects invalid inputs cleanly without throwing', async () => {
  const res = await refine({ request_id: 'bad-1' })
  assert.equal(res.ok, false)
  assert.equal(res.code, 'invalid_input')
  cancelRefineRequest('non-existent')
})

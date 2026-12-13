import test from 'node:test'
import assert from 'node:assert/strict'
import {
  polygonArea,
  polygonBoundingBox,
  isSimplePolygon,
  validatePolygon,
  contourToNormalizedPolygon,
  polygonsEqual,
  transformPolygonForBoxes,
  computePolygonArcs,
  splicePolygonSegment,
} from './polygon.js'

test('validatePolygon accepts clean polygon and enforces 1px bbox match, distinct vertices, and simplicity', () => {
  const poly = [
    [0.2625, 0.425],
    [0.30, 0.375],
    [0.39, 0.375],
    [0.40625, 0.4875],
    [0.2625, 0.4875],
  ]
  const bbox = polygonBoundingBox(poly)
  assert.deepEqual(bbox, [0.2625, 0.375, 0.40625, 0.4875])
  assert.equal(validatePolygon(poly, bbox, 1280, 720).ok, true)

  // Within <= 1px offset allowed
  assert.equal(validatePolygon(poly, [0.2625 + 0.5 / 1280, 0.375, 0.40625, 0.4875], 1280, 720).ok, true)
  // > 1px offset rejected
  assert.equal(validatePolygon(poly, [0.2625 + 2.5 / 1280, 0.375, 0.40625, 0.4875], 1280, 720).ok, false)

  // Bowtie self-intersection rejected
  const bowtie = [
    [0.2, 0.2],
    [0.4, 0.4],
    [0.4, 0.2],
    [0.2, 0.4],
  ]
  assert.equal(isSimplePolygon(bowtie), false)
  assert.equal(validatePolygon(bowtie, null, 1280, 720).ok, false)

  // Repeated closing vertex rejected
  assert.equal(validatePolygon([...poly, poly[0]], bbox, 1280, 720).ok, false)
})

test('contourToNormalizedPolygon converts ROI pixel contour and keeps matching tight bbox', () => {
  const res = contourToNormalizedPolygon(
    { x: 320, y: 260, width: 240, height: 140 },
    [[16, 10], [199, 10], [199, 90], [16, 90]],
    1280,
    720
  )
  assert.ok(res)
  assert.equal(res.polygon.length, 4)
  assert.equal(validatePolygon(res.polygon, res.coordinates, 1280, 720).ok, true)
  assert.ok(polygonArea(res.polygon) > 0)
})

test('transformPolygonForBoxes scales vertices identically and detects polygon-only edits', () => {
  const poly = [[0.2, 0.2], [0.4, 0.2], [0.4, 0.5], [0.2, 0.5]]
  const transformed = transformPolygonForBoxes(poly, [0.2, 0.2, 0.4, 0.5], [0.3, 0.3, 0.7, 0.9], 1280, 720)
  assert.ok(transformed)
  const expected = [0.3, 0.3, 0.7, 0.9]
  transformed.coordinates.forEach((v, idx) => assert.ok(Math.abs(v - expected[idx]) < 1e-12))
  assert.ok(Math.abs(transformed.polygon[2][0] - 0.7) < 1e-12)
  assert.ok(Math.abs(transformed.polygon[2][1] - 0.9) < 1e-12)

  const editedMirror = [[0.2, 0.2], [0.35, 0.28], [0.4, 0.5], [0.2, 0.5]]
  // Bounding box stayed [0.2, 0.2, 0.4, 0.5], yet polygon changed!
  assert.deepEqual(polygonBoundingBox(editedMirror), [0.2, 0.2, 0.4, 0.5])
  assert.equal(polygonsEqual(poly, editedMirror), false)
})

test('computePolygonArcs & splicePolygonSegment replace selected mirror segment without touching remaining outline', () => {
  // Rectangular car with protruding mirror at index 1..2 on top-right
  const car = [
    [0.2, 0.4], // 0: hood left
    [0.5, 0.4], // 1: windshield top
    [0.55, 0.35], // 2: tall mirror bump (outer top = 0.35)
    [0.6, 0.4], // 3: roof
    [0.8, 0.4], // 4: trunk
    [0.8, 0.7], // 5: rear bottom
    [0.2, 0.7], // 6: front bottom
  ]
  const arcs = computePolygonArcs(car, 1, 3)
  assert.equal(arcs.defaultDirection, 'forward') // 1 -> 2 -> 3 is much shorter than going around trunk/bottom

  // Flatten mirror to y = 0.42 (interior replacement points) OR draw backwards from anchor 3 toward anchor 1
  const spliced = splicePolygonSegment(car, 1, 3, [[0.58, 0.42], [0.52, 0.42]], 'forward', 1280, 720)
  assert.equal(spliced.ok, true)
  // Trunk/bottom/hood vertices [3,4,5,6,0,1] stay intact; old mirror peak 0.35 gone, top becomes 0.4!
  assert.ok(spliced.coordinates[1] > 0.39)
  assert.ok(spliced.polygon.some(([x, y]) => Math.abs(x - 0.8) < 1e-9 && Math.abs(y - 0.7) < 1e-9))

  // Straight segment replacement (empty interior) drops vertex 2 completely
  const straight = splicePolygonSegment(car, 1, 3, [], 'forward', 1280, 720)
  assert.equal(straight.ok, true)
  assert.equal(straight.polygon.length, 6)

  // Splicing across an interior vertex that causes self-intersection is rejected cleanly
  const crossing = splicePolygonSegment(car, 1, 3, [[0.5, 0.8]], 'forward', 1280, 720)
  assert.equal(crossing.ok, false)
})

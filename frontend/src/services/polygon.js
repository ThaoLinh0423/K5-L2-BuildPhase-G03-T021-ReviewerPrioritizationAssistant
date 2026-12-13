import { validBox } from './refine.js'

export const MAX_POLYGON_VERTICES = 512

function clamp01(value) {
  return Math.max(0, Math.min(1, value))
}

function pointDist(a, b) {
  return Math.hypot(a[0] - b[0], a[1] - b[1])
}

/**
 * Shoelace unsigned area for a closed polygon in normalized or pixel space.
 */
export function polygonArea(points) {
  if (!Array.isArray(points) || points.length < 3) return 0
  let sum = 0
  for (let i = 0; i < points.length; i++) {
    const [x1, y1] = points[i]
    const [x2, y2] = points[(i + 1) % points.length]
    sum += x1 * y2 - x2 * y1
  }
  return Math.abs(sum) * 0.5
}

/**
 * Computes exact tight [minX, minY, maxX, maxY] bounding box from polygon vertices.
 */
export function polygonBoundingBox(points) {
  if (!Array.isArray(points) || points.length < 3) return null
  let minX = 1
  let minY = 1
  let maxX = 0
  let maxY = 0
  for (const pt of points) {
    if (!Array.isArray(pt) || pt.length < 2 || !Number.isFinite(pt[0]) || !Number.isFinite(pt[1])) return null
    const x = clamp01(pt[0])
    const y = clamp01(pt[1])
    if (x < minX) minX = x
    if (x > maxX) maxX = x
    if (y < minY) minY = y
    if (y > maxY) maxY = y
  }
  const coords = [minX, minY, maxX, maxY]
  return validBox(coords) ? coords : null
}

/**
 * Removes consecutive near-duplicate vertices and drops repeated closing vertex.
 */
export function deduplicatePolygon(points, eps = 1e-6) {
  if (!Array.isArray(points)) return []
  const cleaned = []
  for (const pt of points) {
    if (!Array.isArray(pt) || pt.length < 2 || !Number.isFinite(pt[0]) || !Number.isFinite(pt[1])) continue
    const next = [clamp01(pt[0]), clamp01(pt[1])]
    if (!cleaned.length || pointDist(cleaned[cleaned.length - 1], next) > eps) {
      cleaned.push(next)
    }
  }
  if (cleaned.length > 1 && pointDist(cleaned[0], cleaned[cleaned.length - 1]) <= eps) {
    cleaned.pop()
  }
  return cleaned
}

function perpDistance(pt, lineStart, lineEnd) {
  const dx = lineEnd[0] - lineStart[0]
  const dy = lineEnd[1] - lineStart[1]
  const len = Math.hypot(dx, dy)
  if (len <= 1e-12) return pointDist(pt, lineStart)
  return Math.abs(dy * pt[0] - dx * pt[1] + lineEnd[0] * lineStart[1] - lineEnd[1] * lineStart[0]) / len
}

/**
 * Ramer-Douglas-Peucker simplification for an open polyline.
 */
export function simplifyPolyline(points, epsilon = 0.0015) {
  if (!Array.isArray(points) || points.length <= 2) return points ? points.map(([x, y]) => [x, y]) : []
  let maxDist = 0
  let maxIdx = 0
  const start = points[0]
  const end = points[points.length - 1]
  for (let i = 1; i < points.length - 1; i++) {
    const d = perpDistance(points[i], start, end)
    if (d > maxDist) {
      maxDist = d
      maxIdx = i
    }
  }
  if (maxDist > epsilon) {
    const left = simplifyPolyline(points.slice(0, maxIdx + 1), epsilon)
    const right = simplifyPolyline(points.slice(maxIdx), epsilon)
    return [...left.slice(0, -1), ...right]
  }
  return [[start[0], start[1]], [end[0], end[1]]]
}

function orient(a, b, c) {
  return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
}

function onSegment(a, b, p, eps = 1e-10) {
  return (
    p[0] >= Math.min(a[0], b[0]) - eps &&
    p[0] <= Math.max(a[0], b[0]) + eps &&
    p[1] >= Math.min(a[1], b[1]) - eps &&
    p[1] <= Math.max(a[1], b[1]) + eps
  )
}

function segmentsIntersect(a1, a2, b1, b2, eps = 1e-10) {
  const o1 = orient(a1, a2, b1)
  const o2 = orient(a1, a2, b2)
  const o3 = orient(b1, b2, a1)
  const o4 = orient(b1, b2, a2)

  const s1 = Math.abs(o1) <= eps ? 0 : Math.sign(o1)
  const s2 = Math.abs(o2) <= eps ? 0 : Math.sign(o2)
  const s3 = Math.abs(o3) <= eps ? 0 : Math.sign(o3)
  const s4 = Math.abs(o4) <= eps ? 0 : Math.sign(o4)

  if (s1 * s2 < 0 && s3 * s4 < 0) return true
  if (s1 === 0 && onSegment(a1, a2, b1, eps)) return true
  if (s2 === 0 && onSegment(a1, a2, b2, eps)) return true
  if (s3 === 0 && onSegment(b1, b2, a1, eps)) return true
  if (s4 === 0 && onSegment(b1, b2, a2, eps)) return true
  return false
}

/**
 * Checks whether a closed polygon has >=3 distinct non-collinear vertices and does not self-intersect.
 */
export function isSimplePolygon(points) {
  if (!Array.isArray(points) || points.length < 3) return false
  const n = points.length
  if (n > MAX_POLYGON_VERTICES) return false

  for (let i = 0; i < n; i++) {
    const a1 = points[i]
    const a2 = points[(i + 1) % n]
    if (pointDist(a1, a2) <= 1e-8) return false
  }
  if (polygonArea(points) <= 1e-9) return false

  for (let i = 0; i < n; i++) {
    const a1 = points[i]
    const a2 = points[(i + 1) % n]
    for (let j = i + 1; j < n; j++) {
      const b1 = points[j]
      const b2 = points[(j + 1) % n]
      const nextEdge = j === (i + 1) % n || i === (j + 1) % n
      if (nextEdge) {
        // Adjacent edges share one endpoint; reject 180-degree doubling back over the neighbor segment.
        const sharedNext = j === (i + 1) % n
        const pPrev = sharedNext ? a1 : b1
        const pShared = sharedNext ? a2 : b2
        const pNext = sharedNext ? b2 : a2
        if (Math.abs(orient(pPrev, pShared, pNext)) <= 1e-10) {
          const dot = (pPrev[0] - pShared[0]) * (pNext[0] - pShared[0]) + (pPrev[1] - pShared[1]) * (pNext[1] - pShared[1])
          if (dot > 0) return false
        }
        continue
      }
      if (segmentsIntersect(a1, a2, b1, b2)) return false
    }
  }
  return true
}

/**
 * Validates polygon bounds, vertex count, simplicity, positive area, and alignment with bounding box (<= 1px).
 */
export function validatePolygon(points, coordinates = null, imageWidth = 1280, imageHeight = 720) {
  if (!Array.isArray(points)) return { ok: false, message: 'Đa giác phải là danh sách tọa độ đỉnh.' }
  if (points.length < 3) return { ok: false, message: 'Đa giác phải có ít nhất 3 đỉnh phân biệt.' }
  if (points.length > MAX_POLYGON_VERTICES) {
    return { ok: false, message: `Đa giác vượt quá giới hạn ${MAX_POLYGON_VERTICES} đỉnh.` }
  }
  for (const pt of points) {
    if (
      !Array.isArray(pt) ||
      pt.length !== 2 ||
      typeof pt[0] !== 'number' ||
      typeof pt[1] !== 'number' ||
      !Number.isFinite(pt[0]) ||
      !Number.isFinite(pt[1]) ||
      pt[0] < 0 ||
      pt[0] > 1 ||
      pt[1] < 0 ||
      pt[1] > 1
    ) {
      return { ok: false, message: 'Mỗi đỉnh đa giác phải hữu hạn trong [0, 1].' }
    }
  }
  if (pointDist(points[0], points[points.length - 1]) <= 1e-8) {
    return { ok: false, message: 'Không lặp lại đỉnh đầu ở cuối danh sách đa giác.' }
  }
  if (polygonArea(points) <= 1e-9) {
    return { ok: false, message: 'Đa giác phải có diện tích dương.' }
  }
  if (!isSimplePolygon(points)) {
    return { ok: false, message: 'Đường viền đa giác không được tự cắt nhau.' }
  }
  const bbox = polygonBoundingBox(points)
  if (!bbox) return { ok: false, message: 'Không tính được khung bao hợp lệ cho đa giác.' }

  if (coordinates) {
    if (!validBox(coordinates)) return { ok: false, message: 'Khung bao không hợp lệ.' }
    const tolX = 1 / (imageWidth || 1280) + 1e-7
    const tolY = 1 / (imageHeight || 720) + 1e-7
    if (
      Math.abs(coordinates[0] - bbox[0]) > tolX ||
      Math.abs(coordinates[2] - bbox[2]) > tolX ||
      Math.abs(coordinates[1] - bbox[1]) > tolY ||
      Math.abs(coordinates[3] - bbox[3]) > tolY
    ) {
      return { ok: false, message: 'Khung bao lệch quá 1 pixel so với đa giác.' }
    }
  }
  return { ok: true, bbox }
}

/**
 * Converts a single GrabCut ROI pixel contour into a normalized simple polygon and matching tight bbox.
 */
export function contourToNormalizedPolygon(roi, contour, imageWidth, imageHeight) {
  if (!roi || !Array.isArray(contour) || contour.length < 3 || !imageWidth || !imageHeight) return null
  const normalized = contour
    .filter((pt) => Array.isArray(pt) && pt.length >= 2 && Number.isFinite(pt[0]) && Number.isFinite(pt[1]))
    .map(([lx, ly]) => [
      clamp01((roi.x + lx + 0.5) / imageWidth),
      clamp01((roi.y + ly + 0.5) / imageHeight),
    ])

  let poly = deduplicatePolygon(normalized, 1e-5)
  if (poly.length > 64) {
    const simplified = deduplicatePolygon(simplifyPolyline([...poly, poly[0]], 1.5 / Math.max(imageWidth, imageHeight)), 1e-5)
    if (simplified.length >= 3 && simplified.length <= MAX_POLYGON_VERTICES) poly = simplified
  }
  if (poly.length > MAX_POLYGON_VERTICES) {
    const coarser = deduplicatePolygon(simplifyPolyline([...poly, poly[0]], 3.5 / Math.max(imageWidth, imageHeight)), 1e-5)
    if (coarser.length >= 3 && coarser.length <= MAX_POLYGON_VERTICES) poly = coarser
  }
  const check = validatePolygon(poly, null, imageWidth, imageHeight)
  if (!check.ok) return null
  return { polygon: poly, coordinates: check.bbox }
}

/**
 * Deeply compares two optional polygons within floating tolerance.
 */
export function polygonsEqual(polyA, polyB, eps = 1e-7) {
  const hasA = Array.isArray(polyA) && polyA.length > 0
  const hasB = Array.isArray(polyB) && polyB.length > 0
  if (!hasA && !hasB) return true
  if (hasA !== hasB || polyA.length !== polyB.length) return false
  for (let i = 0; i < polyA.length; i++) {
    if (Math.abs(polyA[i][0] - polyB[i][0]) > eps || Math.abs(polyA[i][1] - polyB[i][1]) > eps) return false
  }
  return true
}

/**
 * Applies box drag/resize affine transform to polygon vertices and validates the resulting geometry.
 */
export function transformPolygonForBoxes(poly, oldBox, newBox, imageWidth = 1280, imageHeight = 720) {
  if (!Array.isArray(poly) || poly.length < 3 || !validBox(oldBox) || !validBox(newBox)) return null
  const ow = oldBox[2] - oldBox[0]
  const oh = oldBox[3] - oldBox[1]
  const nw = newBox[2] - newBox[0]
  const nh = newBox[3] - newBox[1]
  if (ow <= 0 || oh <= 0 || nw <= 0 || nh <= 0) return null

  const mapped = poly.map(([x, y]) => [
    clamp01(newBox[0] + ((x - oldBox[0]) / ow) * nw),
    clamp01(newBox[1] + ((y - oldBox[1]) / oh) * nh),
  ])
  const cleaned = deduplicatePolygon(mapped, 1e-7)
  const check = validatePolygon(cleaned, null, imageWidth, imageHeight)
  if (!check.ok) return null
  return { polygon: cleaned, coordinates: check.bbox }
}

function collectArcIndices(n, start, end, step) {
  const list = [start]
  let cur = start
  while (cur !== end) {
    cur = (cur + step + n) % n
    list.push(cur)
  }
  return list
}

function pathPerimeter(poly, indices) {
  let len = 0
  for (let i = 1; i < indices.length; i++) {
    len += pointDist(poly[indices[i - 1]], poly[indices[i]])
  }
  return len
}

/**
 * Computes both complementary arcs between anchors indexA and indexB, defaulting replacement to the shorter arc.
 */
export function computePolygonArcs(poly, indexA, indexB) {
  if (!Array.isArray(poly) || poly.length < 3) return null
  const n = poly.length
  if (indexA < 0 || indexA >= n || indexB < 0 || indexB >= n || indexA === indexB) return null
  const forwardIndices = collectArcIndices(n, indexA, indexB, 1)
  const backwardIndices = collectArcIndices(n, indexA, indexB, -1)
  const forwardLen = pathPerimeter(poly, forwardIndices)
  const backwardLen = pathPerimeter(poly, backwardIndices)
  return {
    forwardIndices,
    backwardIndices,
    forwardLen,
    backwardLen,
    defaultDirection: forwardLen <= backwardLen ? 'forward' : 'backward',
  }
}

/**
 * Replaces one arc between indexA and indexB with an image-normalized replacement polyline,
 * automatically matching endpoint orientation and verifying non-self-intersection.
 */
export function splicePolygonSegment(
  poly,
  indexA,
  indexB,
  replacementNormPoints = [],
  replaceDirection = 'forward',
  imageWidth = 1280,
  imageHeight = 720
) {
  const arcs = computePolygonArcs(poly, indexA, indexB)
  if (!arcs) return { ok: false, message: 'Hãy chọn hai điểm neo phân biệt trên đa giác.' }

  // Kept vertices walk around the opposite side from B..A (if replacing forward A..B) or A..B (if replacing backward)
  const keptIndices = replaceDirection === 'forward'
    ? collectArcIndices(poly.length, indexB, indexA, 1)
    : collectArcIndices(poly.length, indexA, indexB, 1)

  const startAnchor = poly[keptIndices[keptIndices.length - 1]]
  const endAnchor = poly[keptIndices[0]]

  let interior = (replacementNormPoints || [])
    .filter((pt) => Array.isArray(pt) && pt.length >= 2 && Number.isFinite(pt[0]) && Number.isFinite(pt[1]))
    .map(([x, y]) => [clamp01(x), clamp01(y)])

  if (interior.length >= 2) {
    const dForward = pointDist(interior[0], startAnchor) + pointDist(interior[interior.length - 1], endAnchor)
    const dReverse = pointDist(interior[0], endAnchor) + pointDist(interior[interior.length - 1], startAnchor)
    if (dReverse < dForward) interior = interior.slice().reverse()
    const eps = 2 / Math.max(imageWidth || 1280, imageHeight || 720)
    interior = simplifyPolyline([startAnchor, ...interior, endAnchor], eps).slice(1, -1)
  } else if (interior.length === 1) {
    const eps = 2 / Math.max(imageWidth || 1280, imageHeight || 720)
    if (pointDist(interior[0], startAnchor) <= eps || pointDist(interior[0], endAnchor) <= eps) {
      interior = []
    }
  }

  const keptPts = keptIndices.map((idx) => [...poly[idx]])
  const merged = deduplicatePolygon([...keptPts, ...interior], 1e-6)
  if (merged.length > MAX_POLYGON_VERTICES) {
    return { ok: false, message: `Đa giác sau khi thay đoạn vượt quá ${MAX_POLYGON_VERTICES} đỉnh.` }
  }
  const check = validatePolygon(merged, null, imageWidth, imageHeight)
  if (!check.ok) return check
  return { ok: true, polygon: merged, coordinates: check.bbox }
}

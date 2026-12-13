let cvPromise = null

async function getCv() {
  if (!cvPromise) {
    cvPromise = (async () => {
      if (typeof self.cv === 'undefined') {
        const base = self.location?.origin && self.location.origin !== 'null' ? self.location.origin : ''
        importScripts(`${base}/vendor/opencv.js`)
      }
      let mod = self.cv
      if (typeof mod === 'function') {
        mod = await mod()
      } else if (mod && typeof mod.then === 'function') {
        mod = await mod
      }
      if (mod && typeof mod.grabCut === 'function') {
        return mod
      }
      if (mod && mod.onRuntimeInitialized !== undefined) {
        await new Promise((resolve) => {
          const prev = mod.onRuntimeInitialized
          mod.onRuntimeInitialized = () => {
            prev?.()
            resolve()
          }
        })
        return mod
      }
      throw new Error('OpenCV.js grabCut unavailable in worker')
    })()
  }
  return cvPromise
}

function toIntPointPairs(points, sx, sy, maxW, maxH) {
  const flat = []
  for (const pt of points) {
    const x = Math.max(0, Math.min(maxW - 1, Math.round(pt[0] * sx)))
    const y = Math.max(0, Math.min(maxH - 1, Math.round(pt[1] * sy)))
    flat.push(x, y)
  }
  return flat
}

function drawStrokesOnMask(cv, mask, strokes, sx, sy, labelKeep, labelRemove) {
  if (!Array.isArray(strokes) || !strokes.length) return
  for (const stroke of strokes) {
    const pts = stroke?.points
    if (!Array.isArray(pts) || !pts.length) continue
    const val = stroke.mode === 'keep' ? labelKeep : labelRemove
    const color = new cv.Scalar(val)
    const radius = Math.max(1, Math.round((stroke.radius || 6) * Math.max(sx, sy)))
    const thickness = Math.max(2, radius * 2)
    for (let i = 0; i < pts.length; i++) {
      const p1 = new cv.Point(Math.round(pts[i][0] * sx), Math.round(pts[i][1] * sy))
      cv.circle(mask, p1, radius, color, -1)
      if (i > 0) {
        const p0 = new cv.Point(Math.round(pts[i - 1][0] * sx), Math.round(pts[i - 1][1] * sy))
        cv.line(mask, p0, p1, color, thickness)
      }
    }
  }
}

function countMaskSamples(cv, mask) {
  const data = mask.data
  let bg = 0
  let fg = 0
  for (let i = 0; i < data.length; i++) {
    const v = data[i]
    if (v === cv.GC_BGD || v === cv.GC_PR_BGD) bg++
    else if (v === cv.GC_FGD || v === cv.GC_PR_FGD) fg++
  }
  return { bg, fg }
}

function computeMaskedBounds(cv, fgMask, width, height, components) {
  const fgData = fgMask.data
  let minX = width
  let minY = height
  let maxX = -1
  let maxY = -1
  const keptMask = new cv.Mat(height, width, cv.CV_8UC1, new cv.Scalar(0))
  const keptVec = new cv.MatVector()
  try {
    for (const c of components) {
      const m = cv.matFromArray(c.polyPts.length, 1, cv.CV_32SC2, c.polyPts.flat())
      keptVec.push_back(m)
      m.delete()
    }
    cv.drawContours(keptMask, keptVec, -1, new cv.Scalar(255), -1)
    const kmData = keptMask.data
    for (let y = 0; y < height; y++) {
      const row = y * width
      for (let x = 0; x < width; x++) {
        const idx = row + x
        if (fgData[idx] > 0 && kmData[idx] > 0) {
          if (x < minX) minX = x
          if (x > maxX) maxX = x
          if (y < minY) minY = y
          if (y > maxY) maxY = y
        }
      }
    }
  } finally {
    keptVec.delete()
    keptMask.delete()
  }

  if (maxX < minX || maxY < minY) {
    for (const c of components) {
      for (const [x, y] of c.polyPts) {
        if (x < minX) minX = x
        if (x > maxX) maxX = x
        if (y < minY) minY = y
        if (y > maxY) maxY = y
      }
    }
  }

  if (maxX < minX || maxY < minY) return null
  return {
    minX: Math.max(0, minX),
    minY: Math.max(0, minY),
    maxX: Math.min(width - 1, maxX),
    maxY: Math.min(height - 1, maxY),
  }
}

function activeKeepSeeds(strokes) {
  if (!Array.isArray(strokes) || !strokes.length) return []
  const seeds = []
  for (let i = 0; i < strokes.length; i++) {
    const s = strokes[i]
    if (s?.mode !== 'keep' || !Array.isArray(s.points)) continue
    const laterRemovals = strokes.slice(i + 1).filter((next) => next?.mode === 'remove' && Array.isArray(next.points))
    for (const pt of s.points) {
      if (!Array.isArray(pt) || pt.length < 2) continue
      const overwritten = laterRemovals.some((rem) => {
        const r = Math.max(2, rem.radius || 6)
        return rem.points.some(([rx, ry]) => Math.hypot(pt[0] - rx, pt[1] - ry) <= r)
      })
      if (!overwritten) seeds.push({ x: pt[0], y: pt[1], r: Math.max(2, s.radius || 6) })
    }
  }
  return seeds
}

function extractContoursAndBounds(cv, fgMask, width, height, strokes) {
  const contours = new cv.MatVector()
  const hierarchy = new cv.Mat()
  const approx = new cv.Mat()
  try {
    cv.findContours(fgMask, contours, hierarchy, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)
    const n = contours.size()
    if (n === 0) return { contours: [], bounds: null, componentCount: 0 }

    const rawComponents = []
    let maxArea = 0
    for (let i = 0; i < n; i++) {
      const cnt = contours.get(i)
      const area = Math.abs(cv.contourArea(cnt))
      const rect = cv.boundingRect(cnt)
      if (area > maxArea) maxArea = area

      cv.approxPolyDP(cnt, approx, 1.2, true)
      const polyPts = []
      const ad = approx.data32S
      for (let j = 0; j < ad.length; j += 2) {
        polyPts.push([ad[j], ad[j + 1]])
      }
      if (polyPts.length < 3) {
        const cd = cnt.data32S
        polyPts.length = 0
        for (let j = 0; j < cd.length; j += 2) {
          polyPts.push([cd[j], cd[j + 1]])
        }
      }
      rawComponents.push({ cnt, area, rect, polyPts })
    }

    const keepPoints = activeKeepSeeds(strokes)

    const minKeepArea = maxArea >= 24 ? Math.max(8, maxArea * 0.015) : 0
    let kept = rawComponents.filter((c) => c.area >= minKeepArea && c.polyPts.length >= 3)
    if (!kept.length) kept = rawComponents.filter((c) => c.polyPts.length >= 3)

    if (keepPoints.length && kept.length > 1) {
      const touched = kept.filter((c) =>
        keepPoints.some((seed) => cv.pointPolygonTest(c.cnt, new cv.Point(seed.x, seed.y), true) >= -seed.r)
      )
      if (touched.length) kept = touched
    }

    kept.sort((a, b) => b.area - a.area)
    for (const c of rawComponents) c.cnt.delete()

    if (!kept.length) return { contours: [], bounds: null, componentCount: 0 }

    const bounds = computeMaskedBounds(cv, fgMask, width, height, kept)
    if (!bounds) return { contours: [], bounds: null, componentCount: 0 }

    let primaryBounds = bounds
    let primaryContours = kept.map((c) => c.polyPts)
    if (kept.length > 1) {
      const pb = computeMaskedBounds(cv, fgMask, width, height, [kept[0]])
      if (pb) {
        primaryBounds = pb
        primaryContours = [kept[0].polyPts]
      }
    }

    return {
      contours: kept.map((c) => c.polyPts),
      bounds,
      primaryBounds,
      primaryContours,
      componentCount: kept.length,
    }
  } finally {
    approx.delete()
    hierarchy.delete()
    contours.delete()
  }
}

async function runGrabCut(payload) {
  const { request_id, roi, outline, strokes = [], rgbaBuffer, options = {} } = payload || {}
  const width = Math.round(roi?.width || 0)
  const height = Math.round(roi?.height || 0)
  if (!width || !height || !(rgbaBuffer instanceof ArrayBuffer) || rgbaBuffer.byteLength !== width * height * 4) {
    return { request_id, ok: false, code: 'invalid_input', message: 'Dữ liệu vùng cắt ảnh không hợp lệ.' }
  }
  if (!Array.isArray(outline) || outline.length < 3) {
    return { request_id, ok: false, code: 'invalid_outline', message: 'Đường bao khởi tạo không hợp lệ.' }
  }

  const cv = await getCv()
  const maxSide = options.maxSide ?? 240
  const iterCount = options.iterCount ?? 3
  const scale = Math.min(1, maxSide / Math.max(width, height))
  const sw = Math.max(8, Math.round(width * scale))
  const sh = Math.max(8, Math.round(height * scale))
  const sx = sw / width
  const sy = sh / height

  let rgba = null
  let rgbFull = null
  let rgb = null
  let mask = null
  let bgModel = null
  let fgModel = null
  let ptsSmall = null
  let ptsSmallVec = null
  let fgSmall = null
  let fgFull = null
  let outlineMask = null
  let ptsFull = null
  let ptsFullVec = null
  let rect = null

  try {
    rgba = cv.matFromArray(height, width, cv.CV_8UC4, new Uint8Array(rgbaBuffer))
    rgbFull = new cv.Mat()
    cv.cvtColor(rgba, rgbFull, cv.COLOR_RGBA2RGB)

    rgb = new cv.Mat()
    if (scale < 1) {
      cv.resize(rgbFull, rgb, new cv.Size(sw, sh), 0, 0, cv.INTER_AREA)
    } else {
      rgbFull.copyTo(rgb)
    }

    mask = new cv.Mat(sh, sw, cv.CV_8UC1, new cv.Scalar(cv.GC_BGD))
    ptsSmall = cv.matFromArray(outline.length, 1, cv.CV_32SC2, toIntPointPairs(outline, sx, sy, sw, sh))
    ptsSmallVec = new cv.MatVector()
    ptsSmallVec.push_back(ptsSmall)
    cv.fillPoly(mask, ptsSmallVec, new cv.Scalar(cv.GC_PR_FGD))

    drawStrokesOnMask(cv, mask, strokes, sx, sy, cv.GC_FGD, cv.GC_BGD)

    const { bg, fg } = countMaskSamples(cv, mask)
    if (bg < 16 || fg < 16) {
      return {
        request_id,
        ok: false,
        code: 'insufficient_samples',
        message: 'Không đủ vùng nền hoặc vật thể quanh khung để bám biên. Hãy nới vùng tìm kiếm hoặc chỉnh khung tay.',
      }
    }

    bgModel = new cv.Mat()
    fgModel = new cv.Mat()
    rect = new cv.Rect(0, 0, 1, 1)
    cv.grabCut(rgb, mask, rect, bgModel, fgModel, iterCount, cv.GC_INIT_WITH_MASK)

    fgSmall = new cv.Mat(sh, sw, cv.CV_8UC1, new cv.Scalar(0))
    const maskData = mask.data
    const fgSmallData = fgSmall.data
    for (let i = 0; i < maskData.length; i++) {
      const v = maskData[i]
      if (v === cv.GC_FGD || v === cv.GC_PR_FGD) fgSmallData[i] = 255
    }

    fgFull = new cv.Mat()
    if (scale < 1) {
      cv.resize(fgSmall, fgFull, new cv.Size(width, height), 0, 0, cv.INTER_NEAREST)
    } else {
      fgSmall.copyTo(fgFull)
    }

    // Clip to initial outline unless keep strokes extend outside; sequential strokes override earlier ones
    outlineMask = new cv.Mat(height, width, cv.CV_8UC1, new cv.Scalar(0))
    ptsFull = cv.matFromArray(outline.length, 1, cv.CV_32SC2, toIntPointPairs(outline, 1, 1, width, height))
    ptsFullVec = new cv.MatVector()
    ptsFullVec.push_back(ptsFull)
    cv.fillPoly(outlineMask, ptsFullVec, new cv.Scalar(255))
    drawStrokesOnMask(cv, outlineMask, strokes, 1, 1, 255, 0)
    cv.bitwise_and(fgFull, outlineMask, fgFull)

    const extracted = extractContoursAndBounds(cv, fgFull, width, height, strokes)
    if (!extracted.bounds || !extracted.contours.length) {
      return {
        request_id,
        ok: false,
        code: 'empty_mask',
        message: 'Tách nền trả về vùng rỗng. Bạn có thể nới vùng tìm kiếm hoặc kéo khung tay.',
      }
    }

    return {
      request_id,
      ok: true,
      bounds: extracted.bounds,
      contours: extracted.contours,
      primaryBounds: extracted.primaryBounds,
      primaryContours: extracted.primaryContours,
      componentCount: extracted.componentCount,
    }
  } finally {
    rgba?.delete()
    rgbFull?.delete()
    rgb?.delete()
    mask?.delete()
    bgModel?.delete()
    fgModel?.delete()
    ptsSmall?.delete()
    ptsSmallVec?.delete()
    fgSmall?.delete()
    fgFull?.delete()
    outlineMask?.delete()
    ptsFull?.delete()
    ptsFullVec?.delete()
  }
}

self.onmessage = async (event) => {
  const started = performance.now()
  const payload = event?.data || {}
  const requestId = payload.request_id
  try {
    const result = await runGrabCut(payload)
    self.postMessage({ ...result, ms: Math.round(performance.now() - started) })
  } catch (err) {
    self.postMessage({
      request_id: requestId,
      ok: false,
      code: 'worker_error',
      message: err?.message || 'Lỗi tách nền GrabCut trong trình duyệt.',
      ms: Math.round(performance.now() - started),
    })
  }
}

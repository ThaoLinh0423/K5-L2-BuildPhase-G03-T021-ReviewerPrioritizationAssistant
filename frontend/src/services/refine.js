const DEFAULT_TIMEOUT_MS = 10000

let workerInstance = null
const pendingRequests = new Map()

function clamp(value, min, max) {
  return Math.max(min, Math.min(max, value))
}

function clamp01(value) {
  return clamp(value, 0, 1)
}

export function validBox(coordinates) {
  return (
    Array.isArray(coordinates) &&
    coordinates.length === 4 &&
    coordinates.every((v) => typeof v === 'number' && Number.isFinite(v) && v >= 0 && v <= 1) &&
    coordinates[0] < coordinates[2] &&
    coordinates[1] < coordinates[3]
  )
}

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

export function normalizedBounds(roi, bounds, width, height) {
  if (!roi || !bounds || !width || !height) return null
  return [
    clamp01((roi.x + bounds.minX) / width),
    clamp01((roi.y + bounds.minY) / height),
    clamp01((roi.x + bounds.maxX + 1) / width),
    clamp01((roi.y + bounds.maxY + 1) / height),
  ]
}

export function computeSearchCoordinates(baseCoords, predictedCoords = null, expand = false) {
  if (!validBox(baseCoords)) return null
  if (!expand) return [...baseCoords]
  if (validBox(predictedCoords)) {
    const ux1 = Math.min(baseCoords[0], predictedCoords[0])
    const uy1 = Math.min(baseCoords[1], predictedCoords[1])
    const ux2 = Math.max(baseCoords[2], predictedCoords[2])
    const uy2 = Math.max(baseCoords[3], predictedCoords[3])
    const uw = ux2 - ux1
    const uh = uy2 - uy1
    const padX = uw * 0.08
    const padY = uh * 0.08
    return [
      clamp01(ux1 - padX),
      clamp01(uy1 - padY),
      clamp01(ux2 + padX),
      clamp01(uy2 + padY),
    ]
  }
  const bw = baseCoords[2] - baseCoords[0]
  const bh = baseCoords[3] - baseCoords[1]
  const padX = Math.max(0.01, bw * 0.15)
  const padY = Math.max(0.01, bh * 0.15)
  return [
    clamp01(baseCoords[0] - padX),
    clamp01(baseCoords[1] - padY),
    clamp01(baseCoords[2] + padX),
    clamp01(baseCoords[3] + padY),
  ]
}

export function buildBoxRefineRegion(boxCoords, imageWidth, imageHeight, options = {}) {
  if (!validBox(boxCoords) || !imageWidth || !imageHeight) return null
  const { paddingFactor = 0.25, minPad = 16, maxPad = 48 } = options
  const bx1 = boxCoords[0] * imageWidth
  const by1 = boxCoords[1] * imageHeight
  const bx2 = boxCoords[2] * imageWidth
  const by2 = boxCoords[3] * imageHeight
  const pad = Math.max(minPad, Math.min(maxPad, Math.round(Math.max(bx2 - bx1, by2 - by1) * paddingFactor)))

  const rx1 = Math.max(0, Math.floor(bx1) - pad)
  const ry1 = Math.max(0, Math.floor(by1) - pad)
  const rx2 = Math.min(imageWidth, Math.ceil(bx2) + pad)
  const ry2 = Math.min(imageHeight, Math.ceil(by2) + pad)

  const width = rx2 - rx1
  const height = ry2 - ry1
  if (width <= 0 || height <= 0) return null

  const roi = { x: rx1, y: ry1, width, height }
  const imageOutline = [
    [bx1, by1],
    [bx2, by1],
    [bx2, by2],
    [bx1, by2],
  ]
  const outline = imageOutline.map(([x, y]) => [x - rx1, y - ry1])
  return { roi, outline, imageOutline }
}

/**
 * Recomputes ROI and converts outline + image-space strokes to local ROI coordinates,
 * expanding the ROI if any keep stroke reaches outside the initial crop bounds.
 */
export function expandRoiWithStrokes(baseRegion, imageWidth, imageHeight, imageStrokes = [], padding = 16) {
  if (!baseRegion?.roi || !Array.isArray(baseRegion?.imageOutline) || baseRegion.imageOutline.length < 3 || !imageWidth || !imageHeight) {
    return null
  }
  let rx1 = baseRegion.roi.x
  let ry1 = baseRegion.roi.y
  let rx2 = baseRegion.roi.x + baseRegion.roi.width
  let ry2 = baseRegion.roi.y + baseRegion.roi.height

  for (const stroke of imageStrokes || []) {
    if (stroke?.mode !== 'keep' || !Array.isArray(stroke.points)) continue
    const margin = Math.max(4, Math.ceil((stroke.radius || 6) + padding))
    for (const pt of stroke.points) {
      if (!Array.isArray(pt) || pt.length < 2 || !Number.isFinite(pt[0]) || !Number.isFinite(pt[1])) continue
      rx1 = Math.min(rx1, Math.floor(pt[0]) - margin)
      ry1 = Math.min(ry1, Math.floor(pt[1]) - margin)
      rx2 = Math.max(rx2, Math.ceil(pt[0]) + margin)
      ry2 = Math.max(ry2, Math.ceil(pt[1]) + margin)
    }
  }

  rx1 = Math.max(0, rx1)
  ry1 = Math.max(0, ry1)
  rx2 = Math.min(imageWidth, rx2)
  ry2 = Math.min(imageHeight, ry2)
  const width = rx2 - rx1
  const height = ry2 - ry1
  if (width <= 0 || height <= 0) return null

  const roi = { x: rx1, y: ry1, width, height }
  const outline = baseRegion.imageOutline.map(([x, y]) => [x - rx1, y - ry1])
  const roiStrokes = (imageStrokes || [])
    .filter((stroke) => (stroke?.mode === 'keep' || stroke?.mode === 'remove') && Array.isArray(stroke.points) && stroke.points.length)
    .map((stroke) => ({
      mode: stroke.mode,
      radius: stroke.radius || 6,
      points: stroke.points.map(([x, y]) => [x - rx1, y - ry1]),
    }))
  return { roi, outline, roiStrokes }
}

export function buildPolygonRefineRegion(polygonPoints, imageWidth, imageHeight, options = {}) {
  if (!Array.isArray(polygonPoints) || polygonPoints.length < 3 || !imageWidth || !imageHeight) {
    return {
      ok: false,
      code: 'incomplete_lasso',
      message: 'Vòng khoanh chưa đủ nét kín; hãy giữ chuột kéo quanh vật thể.',
    }
  }
  const { paddingFactor = 0.25, minPad = 20, maxPad = 56, minSidePx = 6, minAreaPx = 25 } = options
  const clipped = polygonPoints
    .filter((pt) => Array.isArray(pt) && pt.length >= 2 && Number.isFinite(pt[0]) && Number.isFinite(pt[1]))
    .map(([x, y]) => [clamp(x, 0, imageWidth), clamp(y, 0, imageHeight)])

  if (clipped.length < 3) {
    return {
      ok: false,
      code: 'incomplete_lasso',
      message: 'Vòng khoanh chưa hợp lệ; hãy khoanh lại quanh vật thể.',
    }
  }

  let minX = imageWidth
  let minY = imageHeight
  let maxX = 0
  let maxY = 0
  for (const [x, y] of clipped) {
    if (x < minX) minX = x
    if (x > maxX) maxX = x
    if (y < minY) minY = y
    if (y > maxY) maxY = y
  }
  const bboxW = maxX - minX
  const bboxH = maxY - minY
  const area = polygonArea(clipped)
  if (bboxW < minSidePx || bboxH < minSidePx || area < minAreaPx) {
    return {
      ok: false,
      code: 'empty_lasso',
      message: 'Vòng khoanh quá nhỏ hoặc rỗng; hãy khoanh rộng hơn quanh vật thể.',
    }
  }

  const pad = Math.max(minPad, Math.min(maxPad, Math.round(Math.max(bboxW, bboxH) * paddingFactor)))
  const rx1 = Math.max(0, Math.floor(minX) - pad)
  const ry1 = Math.max(0, Math.floor(minY) - pad)
  const rx2 = Math.min(imageWidth, Math.ceil(maxX) + pad)
  const ry2 = Math.min(imageHeight, Math.ceil(maxY) + pad)

  const width = rx2 - rx1
  const height = ry2 - ry1
  if (width <= 0 || height <= 0) {
    return { ok: false, code: 'invalid_roi', message: 'Vùng cắt ảnh không hợp lệ.' }
  }

  const roi = { x: rx1, y: ry1, width, height }
  const outline = clipped.map(([x, y]) => [x - rx1, y - ry1])
  const searchCoordinates = [
    clamp01(minX / imageWidth),
    clamp01(minY / imageHeight),
    clamp01(maxX / imageWidth),
    clamp01(maxY / imageHeight),
  ]

  return { ok: true, roi, outline, searchCoordinates, imageOutline: clipped }
}

function failAllPending(code, message) {
  for (const [id, entry] of pendingRequests.entries()) {
    clearTimeout(entry.timer)
    entry.resolve({ request_id: id, ok: false, code, message })
  }
  pendingRequests.clear()
}

function getWorker() {
  if (workerInstance) return workerInstance
  workerInstance = new Worker(new URL('../workers/refine.worker.js', import.meta.url))
  workerInstance.onmessage = (event) => {
    const data = event?.data || {}
    const entry = pendingRequests.get(data.request_id)
    if (!entry) return
    clearTimeout(entry.timer)
    pendingRequests.delete(data.request_id)
    entry.resolve(data)
  }
  workerInstance.onerror = (err) => {
    workerInstance?.terminate()
    workerInstance = null
    failAllPending('worker_crash', err?.message || 'Worker bám biên gặp lỗi.')
  }
  return workerInstance
}

export function cancelRefineRequest(requestId) {
  const entry = pendingRequests.get(requestId)
  if (!entry) return
  clearTimeout(entry.timer)
  pendingRequests.delete(requestId)
  entry.resolve({ request_id: requestId, ok: false, cancelled: true, code: 'cancelled', message: 'Đã hủy yêu cầu bám biên.' })
}

export function disposeRefineWorker() {
  failAllPending('disposed', 'Đã đóng bộ bám biên.')
  workerInstance?.terminate()
  workerInstance = null
}

export function refine(input, options = {}) {
  const requestId = input?.request_id
  if (!requestId || !input?.roi || !input?.outline || !(input?.rgbaBuffer instanceof ArrayBuffer)) {
    return Promise.resolve({
      request_id: requestId,
      ok: false,
      code: 'invalid_input',
      message: 'Thiếu dữ liệu ROI để bám biên.',
    })
  }
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS
  const worker = getWorker()
  return new Promise((resolve) => {
    const timer = setTimeout(() => {
      pendingRequests.delete(requestId)
      workerInstance?.terminate()
      workerInstance = null
      resolve({
        request_id: requestId,
        ok: false,
        code: 'timeout',
        message: 'Tính bám biên vượt thời gian cho phép. Bạn có thể kéo khung tay.',
      })
    }, timeoutMs)

    pendingRequests.set(requestId, { resolve, timer })
    worker.postMessage(
      {
        request_id: requestId,
        roi: input.roi,
        outline: input.outline,
        strokes: input.strokes || [],
        rgbaBuffer: input.rgbaBuffer,
        options: input.options || {},
      },
      [input.rgbaBuffer]
    )
  })
}

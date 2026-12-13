const VALID_DECISIONS = new Set(['accepted', 'modified', 'dismissed'])
const VALID_SOURCES = new Set(['prediction', 'refine', 'reviewer', 'luna'])

/**
 * Selects the next unresolved non-OK AI suspicion in descending error_probability order
 * (tie-breaking by string ID ascending) starting cleanly after currentId and wrapping around.
 */
export function nextUnresolvedSuspicion(objects = [], currentId = '', resolvedIds = new Set()) {
  const unresolved = (objects || [])
    .filter((row) => row?.ai && row.ai.status !== 'OK' && !resolvedIds?.has?.(row.id))
    .slice()

  unresolved.sort((a, b) => {
    const pa = Number(a.ai?.error_probability ?? -1)
    const pb = Number(b.ai?.error_probability ?? -1)
    if (pb !== pa) return pb - pa
    return String(a.id).localeCompare(String(b.id))
  })

  if (!unresolved.length) {
    return { row: null, remainingCount: 0, index: -1, wrapped: false }
  }
  const currentIdx = unresolved.findIndex((row) => row.id === currentId)
  const nextIdx = currentIdx < 0 ? 0 : (currentIdx + 1) % unresolved.length
  return {
    row: unresolved[nextIdx],
    remainingCount: unresolved.length,
    index: nextIdx,
    wrapped: currentIdx >= 0 && nextIdx <= currentIdx,
  }
}

/**
 * Restores suggestion decisions from server payload when present (even if []),
 * falling back to legacy localStorage resolved IDs only when the server key is omitted.
 */
export function restoreSuggestionDecisions(oldResult, legacyLocalIds = []) {
  if (!oldResult) {
    return { decisions: {}, resolvedIds: new Set(), fromServer: false }
  }
  if (Array.isArray(oldResult.suggestion_decisions)) {
    const decisions = {}
    const resolvedIds = new Set()
    for (const item of oldResult.suggestion_decisions) {
      if (!item || !item.box_id) continue
      const boxId = String(item.box_id)
      const decision = VALID_DECISIONS.has(item.decision) ? item.decision : 'dismissed'
      const source = VALID_SOURCES.has(item.source) ? item.source : 'reviewer'
      decisions[boxId] = {
        box_id: boxId,
        label_id: item.label_id ? String(item.label_id) : null,
        decision,
        source,
      }
      resolvedIds.add(boxId)
    }
    return { decisions, resolvedIds, fromServer: true }
  }
  return {
    decisions: {},
    resolvedIds: new Set(Array.isArray(legacyLocalIds) ? legacyLocalIds.map(String) : []),
    fromServer: false,
  }
}

/**
 * Serializes decision map into a deterministic array for POST /results.
 */
export function serializeSuggestionDecisions(decisions = {}) {
  return Object.values(decisions || {})
    .filter((d) => d && d.box_id && VALID_DECISIONS.has(d.decision))
    .map((d) => ({
      box_id: String(d.box_id),
      label_id: d.label_id ? String(d.label_id) : null,
      decision: d.decision,
      source: VALID_SOURCES.has(d.source) ? d.source : 'reviewer',
    }))
    .sort((a, b) => a.box_id.localeCompare(b.box_id))
}

/**
 * Finds the AI candidate box_id mapped to a label_id (supports both same-ID and agent-prefixed IDs).
 */
export function findCandidateIdForLabel(decisions = {}, aiBoxes = [], labelId) {
  if (!labelId) return null
  const id = String(labelId)
  const linked = Object.values(decisions || {}).find((d) => d?.label_id === id)
  if (linked) return linked.box_id
  const candidate = (aiBoxes || []).find((b) => b?.box_id === id && b.status !== 'OK')
  return candidate ? candidate.box_id : null
}

/**
 * Returns updated decision entry when a reviewer deletes a label box associated with an AI candidate.
 */
export function buildRemovalDecision(decisions = {}, aiBoxes = [], removedLabelId) {
  const candidateId = findCandidateIdForLabel(decisions, aiBoxes, removedLabelId)
  if (!candidateId) return null
  const candidate = (aiBoxes || []).find((b) => b?.box_id === candidateId)
  const decision = candidate?.status === 'EXTRA' ? 'accepted' : 'dismissed'
  return {
    box_id: candidateId,
    label_id: null,
    decision,
    source: 'reviewer',
  }
}

function normalizeLabelsForCompare(labels = []) {
  return (labels || []).map((l) => {
    if (!l || typeof l !== 'object') return l
    const copy = { ...l }
    if (copy.polygon === null || copy.polygon === undefined) delete copy.polygon
    return copy
  })
}

/**
 * Checks whether a remote result matches the local save payload during network retry reconciliation.
 */
export function remoteMatchesPayload(remote, payload, blind = false) {
  if (!remote || !payload) return false
  if (remote.review_status !== payload.review_status) return false
  if (JSON.stringify(normalizeLabelsForCompare(remote.corrected_labels)) !== JSON.stringify(normalizeLabelsForCompare(payload.corrected_labels))) return false
  if (JSON.stringify(remote.confirmed_errors) !== JSON.stringify(payload.confirmed_errors)) return false
  if (!blind) {
    const remoteDecs = Array.isArray(remote.suggestion_decisions)
      ? serializeSuggestionDecisions(Object.fromEntries(remote.suggestion_decisions.map((d) => [d.box_id, d])))
      : []
    const localDecs = serializeSuggestionDecisions(
      Object.fromEntries((payload.suggestion_decisions || []).map((d) => [d.box_id, d]))
    )
    if (JSON.stringify(remoteDecs) !== JSON.stringify(localDecs)) return false
  }
  return true
}

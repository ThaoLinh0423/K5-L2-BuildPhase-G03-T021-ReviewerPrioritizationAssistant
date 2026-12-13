import test from 'node:test'
import assert from 'node:assert/strict'
import {
  nextUnresolvedSuspicion,
  restoreSuggestionDecisions,
  serializeSuggestionDecisions,
  findCandidateIdForLabel,
  buildRemovalDecision,
  remoteMatchesPayload,
} from './suggestionDecisions.js'

test('nextUnresolvedSuspicion sorts by error_probability desc, tie-breaks by id, and wraps cleanly', () => {
  const objects = [
    { id: '0', ai: { status: 'OK', error_probability: 0.99 } },
    { id: '9', ai: { status: 'MISSING', error_probability: 0.5 } },
    { id: '4', ai: { status: 'LOOSE', error_probability: 0.5 } },
    { id: '5', ai: { status: 'CLASS', error_probability: 0.85 } },
    { id: '7', ai: { status: 'EXTRA', error_probability: 0.2 } },
    { id: 'custom-1' },
  ]
  const resolved = new Set(['7'])

  // Sorted order should be: '5' (0.85), '4' (0.5), '9' (0.5)
  const first = nextUnresolvedSuspicion(objects, '', resolved)
  assert.equal(first.row?.id, '5')
  assert.equal(first.remainingCount, 3)

  const second = nextUnresolvedSuspicion(objects, '5', resolved)
  assert.equal(second.row?.id, '4')

  const third = nextUnresolvedSuspicion(objects, '4', resolved)
  assert.equal(third.row?.id, '9')

  const wrap = nextUnresolvedSuspicion(objects, '9', resolved)
  assert.equal(wrap.row?.id, '5')
  assert.equal(wrap.wrapped, true)

  const exhausted = nextUnresolvedSuspicion(objects, '5', new Set(['5', '4', '9', '7']))
  assert.equal(exhausted.row, null)
  assert.equal(exhausted.remainingCount, 0)
})

test('restoreSuggestionDecisions prioritizes server array (even []) over localStorage and preserves legacy records', () => {
  const legacy = restoreSuggestionDecisions(
    { image_id: 'img-1', corrected_labels: [] },
    ['3', '4']
  )
  assert.equal(legacy.fromServer, false)
  assert.deepEqual([...legacy.resolvedIds], ['3', '4'])
  assert.deepEqual(legacy.decisions, {})

  const clearedOnServer = restoreSuggestionDecisions(
    { image_id: 'img-1', suggestion_decisions: [] },
    ['3', '4']
  )
  assert.equal(clearedOnServer.fromServer, true)
  assert.equal(clearedOnServer.resolvedIds.size, 0)
  assert.deepEqual(clearedOnServer.decisions, {})

  const restored = restoreSuggestionDecisions(
    {
      image_id: 'img-1',
      suggestion_decisions: [
        { box_id: '3', label_id: 'agent-3', decision: 'modified', source: 'refine' },
        { box_id: '4', label_id: null, decision: 'dismissed', source: 'reviewer' },
      ],
    },
    []
  )
  assert.equal(restored.fromServer, true)
  assert.deepEqual([...restored.resolvedIds], ['3', '4'])
  assert.equal(restored.decisions['3'].label_id, 'agent-3')
  assert.equal(restored.decisions['4'].decision, 'dismissed')
  assert.equal(restored.decisions['4'].label_id, null)
})

test('candidate mapping, removal decisions, and network reconciliation handle edge cases', () => {
  const aiBoxes = [
    { box_id: '3', status: 'MISSING' },
    { box_id: '5', status: 'EXTRA' },
  ]
  const decisions = {
    '3': { box_id: '3', label_id: 'agent-3', decision: 'modified', source: 'refine' },
  }
  assert.equal(findCandidateIdForLabel(decisions, aiBoxes, 'agent-3'), '3')
  assert.equal(findCandidateIdForLabel(decisions, aiBoxes, '5'), '5')

  assert.deepEqual(buildRemovalDecision(decisions, aiBoxes, 'agent-3'), {
    box_id: '3',
    label_id: null,
    decision: 'dismissed',
    source: 'reviewer',
  })
  assert.deepEqual(buildRemovalDecision(decisions, aiBoxes, '5'), {
    box_id: '5',
    label_id: null,
    decision: 'accepted',
    source: 'reviewer',
  })

  const payload = {
    review_status: 'edited',
    corrected_labels: [],
    confirmed_errors: [],
    suggestion_decisions: serializeSuggestionDecisions({
      '4': { box_id: '4', label_id: null, decision: 'dismissed', source: 'reviewer' },
    }),
  }
  assert.equal(
    remoteMatchesPayload({ ...payload, suggestion_decisions: [] }, payload, false),
    false
  )
  assert.equal(remoteMatchesPayload(payload, payload, false), true)

  // Cleared polygon sent as polygon: null matches remote where polygon property is omitted
  const clearedLocal = {
    review_status: 'edited',
    corrected_labels: [{ box_id: '3', category: 'car', coordinates: [0.2, 0.2, 0.4, 0.4], polygon: null }],
    confirmed_errors: [],
    suggestion_decisions: [],
  }
  const clearedRemote = {
    review_status: 'edited',
    corrected_labels: [{ box_id: '3', category: 'car', coordinates: [0.2, 0.2, 0.4, 0.4] }],
    confirmed_errors: [],
    suggestion_decisions: [],
  }
  assert.equal(remoteMatchesPayload(clearedRemote, clearedLocal, false), true)
})

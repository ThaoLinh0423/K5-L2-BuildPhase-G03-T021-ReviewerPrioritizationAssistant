import { beforeEach, describe, expect, it, vi } from 'vitest';
import { createPinia, setActivePinia } from 'pinia';

vi.mock('../services/agent', () => ({
  agentHealth: vi.fn(),
  agentChat: vi.fn(),
  evaluationChat: vi.fn(),
  downloadEvaluationReport: vi.fn(),
  agentFeedback: vi.fn(),
  agentProposals: vi.fn(),
  agentAccept: vi.fn(),
  agentReject: vi.fn(),
  agentPreviewPlan: vi.fn(),
  agentApplyPlan: vi.fn(),
  agentCancelPlan: vi.fn(),
}));
vi.mock('../services/api', () => ({ message: (error) => error.message || 'error' }));

import * as service from '../services/agent';
import { useAgent } from './agent';

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe('agent store', () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.clearAllMocks();
    service.agentProposals.mockResolvedValue([]);
    service.agentHealth.mockResolvedValue({ status: 'ok', mode: 'fallback' });
  });

  it('sends a request and retains captured image and box context on both messages', async () => {
    service.agentChat.mockResolvedValue({
      request_id: 'r1',
      status: 'ok',
      reply: 'Xin chào',
      result: { risk_score: 0.9 },
      traces: [],
      proposals: [],
    });
    const store = useAgent();
    await store.send({ sessionId: 1, message: 'Xin chào', imageId: 'img-1', boxId: '0' });
    expect(store.messages).toHaveLength(2);
    expect(store.messages[0].context).toEqual({ image_id: 'img-1', box_id: '0' });
    expect(store.messages[1].context).toEqual({ image_id: 'img-1', box_id: '0' });
    expect(store.messages[1].text).toBe('Xin chào');
    expect(store.requestId).toBe('r1');
    expect(store.loading).toBe(false);
  });

  it('sends history ids on follow-up questions oldest first and caps them at six', async () => {
    const store = useAgent();
    for (let i = 1; i <= 8; i += 1) {
      service.agentChat.mockResolvedValueOnce({ request_id: `r${i}`, status: i % 2 ? 'ok' : 'insufficient_evidence', reply: `reply ${i}` });
      await store.send({ sessionId: 1, message: `question ${i}` });
    }
    expect(service.agentChat.mock.calls[0][0]).not.toHaveProperty('history_request_ids');
    expect(service.agentChat.mock.calls[1][0].history_request_ids).toEqual(['r1']);
    expect(service.agentChat.mock.calls[7][0].history_request_ids).toEqual(['r2', 'r3', 'r4', 'r5', 'r6', 'r7']);
  });

  it('drops history ids after clearing the conversation', async () => {
    service.agentChat.mockResolvedValue({ request_id: 'r1', status: 'ok', reply: 'ok' });
    const store = useAgent();
    await store.send({ sessionId: 1, message: 'First question' });
    store.clear();
    await store.send({ sessionId: 1, message: 'New conversation' });
    expect(service.agentChat.mock.calls[1][0]).not.toHaveProperty('history_request_ids');
  });

  it('uses only the current session history when sending and binding sessions', async () => {
    const store = useAgent();
    service.agentChat.mockResolvedValueOnce({ request_id: 'session-1', status: 'ok', reply: 'one' });
    await store.send({ sessionId: 1, message: 'Question one' });
    service.agentChat.mockResolvedValueOnce({ request_id: 'session-2', status: 'ok', reply: 'two' });
    await store.send({ sessionId: 2, message: 'Question two' });
    expect(service.agentChat.mock.calls[1][0]).not.toHaveProperty('history_request_ids');
    await store.bind(1);
    service.agentChat.mockResolvedValueOnce({ request_id: 'session-1-next', status: 'ok', reply: 'one again' });
    await store.send({ sessionId: 1, message: 'Follow-up one' });
    expect(service.agentChat.mock.calls[2][0].history_request_ids).toEqual(['session-1']);
  });

  it('excludes errors, rejected replies, unavailable replies, and messages without ids from history', async () => {
    const store = useAgent();
    store.sessionId = 1;
    store.messages = [
      { role: 'assistant', request_id: 'ok', status: 'ok' },
      { role: 'error', request_id: 'error', status: 'ok' },
      { role: 'user', request_id: 'user', status: 'ok' },
      { role: 'assistant', request_id: 'rejected', status: 'rejected' },
      { role: 'assistant', request_id: 'unavailable', status: 'unavailable' },
      { role: 'assistant', status: 'ok' },
      { role: 'assistant', request_id: 'insufficient', status: 'insufficient_evidence' },
    ];
    service.agentChat.mockResolvedValue({ request_id: 'next', status: 'ok', reply: 'ok' });
    await store.send({ sessionId: 1, message: 'Follow-up' });
    expect(service.agentChat).toHaveBeenCalledWith({ session_id: 1, message: 'Follow-up', history_request_ids: ['ok', 'insufficient'] });
  });

  it('retries a failed follow-up with eligible history and its original context', async () => {
    service.agentChat.mockResolvedValueOnce({ request_id: 'r1', status: 'ok', reply: 'ok' });
    service.agentChat.mockRejectedValueOnce(new Error('offline'));
    service.agentChat.mockResolvedValueOnce({ request_id: 'r2', status: 'ok', reply: 'recovered' });
    const store = useAgent();
    await store.send({ sessionId: 1, message: 'First question', imageId: 'img-1' });
    await store.send({ sessionId: 1, message: 'Follow-up', imageId: 'img-2', boxId: '0' });
    await store.retry();
    expect(service.agentChat.mock.calls[2][0]).toEqual({
      session_id: 1,
      message: 'Follow-up',
      image_id: 'img-2',
      box_id: '0',
      history_request_ids: ['r1'],
    });
    expect(store.messages.at(-1).request_id).toBe('r2');
  });

  it('stores errors without breaking the session state', async () => {
    service.agentChat.mockRejectedValue(new Error('mất kết nối'));
    const store = useAgent();
    await store.send({ sessionId: 1, message: 'Hỏi', imageId: 'img-1' });
    expect(store.error).toBe('mất kết nối');
    expect(store.messages.at(-1).role).toBe('error');
    expect(store.messages.at(-1).context.image_id).toBe('img-1');
  });

  it('discards a pending response after clearing the conversation', async () => {
    const pending = deferred();
    service.agentChat.mockReturnValue(pending.promise);
    const store = useAgent();
    const first = store.send({ sessionId: 1, message: 'Hỏi', imageId: 'img-1' });
    expect(store.loading).toBe(true);
    store.clear();
    expect(store.loading).toBe(false);
    pending.resolve({ request_id: 'r1', status: 'ok', reply: 'cũ', traces: [], proposals: [] });
    await first;
    expect(store.messages).toEqual([]);
    expect(store.sessions[1]).toEqual([]);
    expect(store.loading).toBe(false);
  });

  it('ignores a stale response after switching sessions', async () => {
    const pending = deferred();
    service.agentChat.mockReturnValue(pending.promise);
    const store = useAgent();
    const first = store.send({ sessionId: 1, message: 'Hỏi' });
    await store.bind(2);
    pending.resolve({ request_id: 'r1', status: 'ok', reply: 'cũ', traces: [], proposals: [] });
    await first;
    expect(store.sessionId).toBe(2);
    expect(store.messages.some((item) => item.text === 'cũ')).toBe(false);
  });

  it('skips proposals fetch on blind sessions and avoids duplicate bind fetches', async () => {
    const store = useAgent();
    await store.bind(10, { blind: true });
    expect(service.agentHealth).toHaveBeenCalledTimes(1);
    expect(service.agentProposals).not.toHaveBeenCalled();
    await store.bind(11, { blind: false });
    await store.bind(11, { blind: false });
    expect(service.agentProposals).toHaveBeenCalledTimes(1);
  });

  it('clears only the active session history', async () => {
    const store = useAgent();
    store.sessionId = 1;
    store.messages = [{ role: 'user', text: 'a' }];
    store.sessions[1] = store.messages;
    store.clear();
    expect(store.messages).toHaveLength(0);
    expect(store.sessions[1]).toHaveLength(0);
  });

  it('updates proposal status in both proposals list and message cards', async () => {
    service.agentAccept.mockResolvedValue({ status: 'ok' });
    service.agentReject.mockResolvedValue({ status: 'ok' });
    const store = useAgent();
    store.sessionId = 1;
    store.proposals = [{ id: 9, status: 'PENDING' }, { id: 10, status: 'PENDING' }];
    store.messages = [{ role: 'assistant', text: 'p', proposals: [{ id: 9, status: 'PENDING' }, { id: 10, status: 'PENDING' }] }];
    await store.accept(9, 1);
    expect(store.proposals[0].status).toBe('ACCEPTED');
    expect(store.messages[0].proposals[0].status).toBe('ACCEPTED');
    await store.reject(10, 1);
    expect(store.proposals[1].status).toBe('REJECTED');
    expect(store.messages[0].proposals[1].status).toBe('REJECTED');
  });

  it('handles plan preview insufficient_evidence and apply/cancel lifecycle', async () => {
    service.agentPreviewPlan.mockResolvedValueOnce({ status: 'insufficient_evidence', plan: null, warnings: ['Thiếu giây/ảnh'] });
    const store = useAgent();
    const missing = await store.previewPlan(1, { budget_minutes: 30 });
    expect(missing.plan).toBeNull();
    expect(store.plans).toHaveLength(0);

    service.agentPreviewPlan.mockResolvedValueOnce({ status: 'ok', plan: { id: 3, status: 'PENDING', percent: 20, image_ids: ['a', 'b'] } });
    service.agentApplyPlan.mockResolvedValueOnce({ status: 'ok' });
    service.agentCancelPlan.mockResolvedValueOnce({ status: 'ok' });
    await store.previewPlan(1, { percent: 20 });
    expect(store.plans).toHaveLength(1);
    await store.applyPlan(3, 1);
    expect(store.plans[0].status).toBe('APPLIED');
    await store.cancelPlan(3, 1);
    expect(store.plans[0].status).toBe('CANCELLED');
  });

  it('clears plans, proposals, and retry across session changes and blocks stale async bind/plan/mutation responses', async () => {
    const store = useAgent();
    service.agentChat.mockResolvedValue({ request_id: 'r1', status: 'ok', reply: 'ok', traces: [], proposals: [] });
    await store.bind(1);
    await store.send({ sessionId: 1, message: 'Hỏi phiên 1', imageId: 'img-1' });
    store.plans = [{ id: 10, status: 'PENDING', image_ids: ['img-1'] }];
    store.proposals = [{ id: 20, status: 'PENDING' }];

    const staleBind = deferred();
    const stalePreview = deferred();
    const staleAccept = deferred();
    const staleApply = deferred();
    service.agentProposals.mockReturnValueOnce(staleBind.promise);
    service.agentPreviewPlan.mockReturnValueOnce(stalePreview.promise);
    service.agentAccept.mockReturnValueOnce(staleAccept.promise);
    service.agentApplyPlan.mockReturnValueOnce(staleApply.promise);

    store.boundSessionId = null;
    const pBind = store.bind(1);
    const pPreview = store.previewPlan(1, { percent: 20 });
    const pAccept = store.accept(20, 1);

    service.agentProposals.mockResolvedValueOnce([]);
    await store.bind(2);
    expect(store.sessionId).toBe(2);
    expect(store.plans).toEqual([]);
    expect(store.proposals).toEqual([]);
    expect(store.lastPayload).toBeNull();
    service.agentChat.mockClear();
    await store.retry();
    expect(service.agentChat).not.toHaveBeenCalled();

    staleBind.resolve([{ id: 99, status: 'PENDING' }]);
    stalePreview.resolve({ status: 'ok', plan: { id: 88, status: 'PENDING', image_ids: ['old'] } });
    staleAccept.resolve({ status: 'ok' });
    await pBind;
    const previewResult = await pPreview;
    const acceptResult = await pAccept;
    expect(previewResult).toBeNull();
    expect(acceptResult).toEqual({ stale: true });
    expect(store.proposals).toEqual([]);
    expect(store.plans).toEqual([]);

    const pApplyWrongSession = await store.applyPlan(10, 1);
    expect(pApplyWrongSession).toEqual({ stale: true });
    staleApply.resolve({ status: 'ok' });
  });

  it('retries the last request with the same frame context', async () => {
    service.agentChat.mockResolvedValue({ request_id: 'r1', status: 'ok', reply: 'ok', traces: [], proposals: [] });
    const store = useAgent();
    await store.send({ sessionId: 1, message: 'Hỏi', imageId: 'img', boxId: '0' });
    service.agentChat.mockClear();
    await store.retry();
    expect(service.agentChat).toHaveBeenCalledWith(expect.objectContaining({ image_id: 'img', box_id: '0' }));
  });
  it('routes evaluation chat and retry without a session or image, and sends feedback as session zero', async () => {
    const store = useAgent();
    await store.bind('evaluation');
    expect(service.agentProposals).not.toHaveBeenCalled();
    service.evaluationChat.mockResolvedValue({ status: 'ok', request_id: 'eval-1', reply: 'Lỗi cài' });
    await store.send({ sessionId: 'evaluation', message: 'Recall?', imageId: 'ignored' });
    expect(service.evaluationChat).toHaveBeenCalledWith({ message: 'Recall?' });
    expect(service.agentChat).not.toHaveBeenCalled();
    await store.retry();
    expect(service.evaluationChat).toHaveBeenLastCalledWith({ message: 'Recall?', history_request_ids: ['eval-1'] });
    await store.feedback(true);
    expect(service.agentFeedback).toHaveBeenCalledWith({ session_id: 0, request_id: 'eval-1', helpful: true, comment: '' });
    await store.bind(5);
    expect(service.agentProposals).toHaveBeenCalledWith(5);
    await store.bind('evaluation');
    expect(store.messages.filter(m => m.role === 'assistant')).toHaveLength(2);
  });

});

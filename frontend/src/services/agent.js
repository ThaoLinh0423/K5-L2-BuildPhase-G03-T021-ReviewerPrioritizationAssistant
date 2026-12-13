import { api, get, download } from './api';

const longTimeout = { timeout: 45000 };
const chatTimeout = { timeout: 210000 };

export const agentHealth = () => get('/agent/health', longTimeout);
export const agentChat = async (payload) => (await api.post('/agent/chat', payload, chatTimeout)).data;
export const agentFeedback = async (payload) => (await api.post('/agent/feedback', payload, longTimeout)).data;
export const agentProposals = (sessionId) => get(`/agent/sessions/${sessionId}/proposals`, longTimeout);
export const agentAccept = async (proposalId, sessionId, durationMs) => (await api.post(`/agent/proposals/${proposalId}/accept`, { session_id: sessionId, ...(durationMs === undefined ? {} : { duration_ms: durationMs }) }, longTimeout)).data;
export const agentReject = async (proposalId, sessionId) => (await api.post(`/agent/proposals/${proposalId}/reject`, { session_id: sessionId }, longTimeout)).data;
export const agentPreviewPlan = async (sessionId, payload) => (await api.post(`/agent/sessions/${sessionId}/plan/preview`, { session_id: sessionId, ...payload }, longTimeout)).data;
export const agentApplyPlan = async (planId, sessionId) => (await api.post(`/agent/plans/${planId}/apply`, { session_id: sessionId }, longTimeout)).data;
export const agentCancelPlan = async (planId, sessionId) => (await api.post(`/agent/plans/${planId}/cancel`, { session_id: sessionId }, longTimeout)).data;

export const evaluationChat = async (payload) => (await api.post('/agent/evaluation/chat', payload, chatTimeout)).data;
export const evaluationOverview = () => get('/agent/evaluation/overview', chatTimeout);
export const evaluationReport = () => get('/agent/evaluation/report', chatTimeout);
export function downloadEvaluationReport(result) {
  if (!result?.report_markdown) return;
  download(result.file_name || 'bao-cao-tv5-nhap.md', result.report_markdown, 'text/markdown;charset=utf-8');
}

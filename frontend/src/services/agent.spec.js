import { beforeEach, describe, expect, it, vi } from 'vitest';
import { agentAccept, agentReject, downloadEvaluationReport, evaluationChat, evaluationOverview, evaluationReport } from './agent';
import { api, download, get } from './api';

vi.mock('./api', () => ({ api: { post: vi.fn(async () => ({ data: {} })) }, get: vi.fn(), download: vi.fn() }));

describe('evaluation HTTP and report download', () => {
  beforeEach(() => vi.clearAllMocks());
  it('uses evaluation routes without a review session', async () => {
    await evaluationChat({ message: 'Recall?', history_request_ids: ['r1'] });
    expect(api.post).toHaveBeenCalledWith('/agent/evaluation/chat', { message: 'Recall?', history_request_ids: ['r1'] }, expect.any(Object));
    await evaluationOverview();
    await evaluationReport();
    expect(get).toHaveBeenCalledWith('/agent/evaluation/overview', expect.any(Object));
    expect(get).toHaveBeenCalledWith('/agent/evaluation/report', expect.any(Object));
  });
  it('adds duration only to accept when supplied', async () => {
    await agentAccept(1, 5, 1234);
    expect(api.post).toHaveBeenLastCalledWith('/agent/proposals/1/accept', { session_id: 5, duration_ms: 1234 }, expect.any(Object));
    await agentAccept(1, 5);
    expect(api.post).toHaveBeenLastCalledWith('/agent/proposals/1/accept', { session_id: 5 }, expect.any(Object));
    await agentReject(1, 5);
    expect(api.post).toHaveBeenLastCalledWith('/agent/proposals/1/reject', { session_id: 5 }, expect.any(Object));
  });
  it('downloads Vietnamese Markdown as UTF-8 through the shared download helper', () => {
    downloadEvaluationReport({ report_markdown: '# Báo cáo lỗi cài', file_name: 'bao-cao-tv5-nhap.md' });
    expect(download).toHaveBeenCalledWith('bao-cao-tv5-nhap.md', '# Báo cáo lỗi cài', 'text/markdown;charset=utf-8');
    downloadEvaluationReport({});
    expect(download).toHaveBeenCalledOnce();
  });
});

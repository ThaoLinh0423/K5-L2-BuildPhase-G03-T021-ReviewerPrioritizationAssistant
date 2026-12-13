import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { flushPromises, mount } from '@vue/test-utils';
import Evaluation from './Evaluation.vue';
import * as service from '../services/agent';
import * as echarts from 'echarts';

vi.mock('../services/agent', () => ({ evaluationOverview: vi.fn(), evaluationReport: vi.fn(), downloadEvaluationReport: vi.fn() }));
vi.mock('echarts', () => ({ init: vi.fn(() => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() })) }));

function pending() {
  const sheets = Object.fromEntries(['tv5', 'tv1', 'consensus'].map(name => [name, { completed: 0, total_expected: 250, code: 'audit_file_missing', invalid_rows: [], invalid_count: 0 }]));
  const methods = Object.fromEntries(['risk', 'safety', 'baseline3', 'baseline2', 'random'].map(key => [key, { event_level: [10, 20, 30, 50].map(k => ({ budget_percent: k, recall_pct: key === 'risk' && k === 20 ? 60.02 : k, lift: key === 'risk' ? 3 : 1 })), image_level: [{ budget_percent: 20, recall_pct: 49.65, lift: 2.48 }] }]));
  const safety = { critical_recall_pct: { 20: 58.33 }, near_critical_recall_pct: { 20: 33.33 }, critical_ranks: { count: 336, median: 1049.5 }, near_critical_ranks: { count: 9 } };
  return {
    overview: { status: 'ok', methods, image_recall20_pct: 49.65, best_baseline20: { method: 'baseline3', recall_pct: 25.01 }, baseline_gap_points: 35.01, safety: { risk: safety, safety }, explanation: { precision_pct: 97.77, box_precision_pct: 72.84 } },
    recall: { status: 'ok', methods },
    error_types: { status: 'ok', error_types: { MISSING: { count: 2164, risk_r20_pct: 68.16, safety_r20_pct: 65.3, baseline3_r20_pct: 28.14 } } },
    economics: { status: 'ok', table: [{ budget_percent: 20, hours_selected: 7.03, hours_full: 24.03, time_saved_pct: 70.76, missed_errors_pct: 39.98 }] },
    audit: { status: 'ok', sample: { seed: 2026 }, sheets, agreement: null, agreement_blocked_reason: 'independent_audit_in_progress', next_step: 'start_reviews', real_error_metrics: null },
    pilot: { status: 'ok', design: { batch_size: 30 }, sessions: Array.from({ length: 6 }, (_, i) => ({ reviewer: `R${Math.floor(i / 2) + 1}`, order: i % 2 + 1, batch: 'A', mode: 'SEQUENTIAL', file_name: `test-only-${i}.csv`, exists: false, zero_duration_images: [], duplicate_session_ids: [] })), results: null, results_blocked_reason: 'pilot_logs_pending', complete: false },
  };
}

describe('TV5 evaluation page', () => {
  let wrapper;
  beforeEach(() => { vi.clearAllMocks(); service.evaluationOverview.mockResolvedValue(pending()); });
  afterEach(() => { wrapper?.unmount(); });
  function mountPage() { wrapper = mount(Evaluation, { global: { stubs: { AgentPanel: { props: { evaluation: Boolean }, template: '<div class="evaluation-agent" />' } } } }); return wrapper; }

  it('renders test metrics and pending audit and pilot, then disposes its chart', async () => {
    mountPage();
    expect(wrapper.text()).toContain('Đang tải');
    await flushPromises();
    expect(wrapper.text()).toContain('60,02');
    expect(wrapper.text()).toContain('70,76');
    expect(wrapper.text()).toContain('39,98');
    expect(wrapper.text()).toContain('Audit lỗi thật');
    expect(wrapper.text()).toContain('Recall, an toàn, giờ công, audit và pilot.');
    expect(wrapper.find('.evaluation-notice').text()).toBe('Các số đo ở đầu trang dựa trên lỗi cài — giới hạn trên, không phải tỷ lệ bắt lỗi thật. Kết quả audit được trình bày riêng bên dưới.');
    expect(wrapper.text()).toContain('Chờ sáu tệp log');
    expect(wrapper.findAll('.pilot-sessions li')).toHaveLength(6);
    expect(wrapper.find('.evidence-cards').exists()).toBe(true);
    expect(wrapper.findAll('.audit-counts')).toHaveLength(0);
    expect(wrapper.text()).toContain('Chưa có bảng chốt chung');
    expect(wrapper.text()).not.toContain('Đồng thuận: 0/250');
    expect(wrapper.findComponent('.evaluation-agent').props('evaluation')).toBe(true);
    const chart = echarts.init.mock.results[0].value;
    const options = chart.setOption.mock.calls[0][0];
    expect(options.series).toHaveLength(4);
    expect(options.series.map(series => series.name)).toEqual(['Chế độ chuẩn', 'Độ tin cậy một mô hình', 'Độ phức tạp cảnh', 'Ngẫu nhiên']);
    expect(wrapper.text()).toContain('Chế độ chuẩn @20%');
    expect(wrapper.text()).toContain('Chế độ an toàn @20%');
    expect(wrapper.text()).toContain('Độ tin cậy một mô hình @20%');
    expect(wrapper.text()).toContain('Tuần tự');
    expect(wrapper.text()).not.toContain('SEQUENTIAL');
    expect(options.series[0].data).toEqual([[0, 0], [10, 10], [20, 60.02], [30, 30], [50, 50], [100, 100]]);
    expect(options.series[3].lineStyle.type).toBe('dashed');
    window.dispatchEvent(new Event('resize'));
    expect(chart.resize).toHaveBeenCalledOnce();
    wrapper.unmount();
    expect(chart.dispose).toHaveBeenCalledOnce();
    window.dispatchEvent(new Event('resize'));
    expect(chart.resize).toHaveBeenCalledOnce();
    wrapper = null;
  });

  it('keeps healthy sections when one fails and retries that part', async () => {
    service.evaluationOverview.mockResolvedValueOnce({ ...pending(), pilot: { status: 'unavailable', code: 'pilot_assignment_missing' } });
    mountPage();
    await flushPromises();
    expect(wrapper.text()).toContain('Chưa có thiết kế pilot');
    expect(wrapper.text()).toContain('60,02');
    await wrapper.findAll('button').find(b => b.text() === 'Thử lại pilot').trigger('click');
    await flushPromises();
    expect(wrapper.text()).toContain('Chờ sáu tệp log');
    expect(wrapper.text()).toContain('Audit lỗi thật');
  });

  it('shows audit agreement and reviewer totals with the correct next step', async () => {
    const response = pending();
    response.audit.sheets.tv5 = { ...response.audit.sheets.tv5, exists: true, code: null, completed: 250, complete: true, error_images: 34, error_total: 37 };
    response.audit.sheets.tv1 = { ...response.audit.sheets.tv1, exists: true, code: null, completed: 250, complete: true, error_images: 52, error_total: 85 };
    response.audit.sheets.consensus.exists = false;
    response.audit.agreement = { binary_cohen_kappa: 0.499, primary_type_cohen_kappa: 0.3, binary_agreement_pct: 85.6, num_disagreements: 39 };
    response.audit.next_step = 'resolve_disagreements';
    service.evaluationOverview.mockResolvedValueOnce(response);
    mountPage();
    await flushPromises();
    expect(wrapper.findAll('.audit-counts').map(row => row.text())).toEqual(['34 ảnh có lỗi / 37 lỗi', '52 ảnh có lỗi / 85 lỗi']);
    const agreement = wrapper.find('.audit-agreement');
    expect(agreement.text()).toContain('Kappa nhị phân: 0,50');
    expect(agreement.text()).toContain('Đồng thuận: 85,60%');
    expect(agreement.text()).toContain('Bất đồng: 39 ảnh');
    expect(agreement.find('.audit-sheet-note').text()).toContain('hai phiếu TV5 và TV1 nhóm đã chốt');
    expect(agreement.text()).toContain('Thứ hạng ảnh được tính trên nhãn đã cài lỗi');
    const card = agreement.element.closest('section').textContent;
    expect(card).toContain('Chưa có bảng chốt chung');
    expect(card).not.toContain('Đồng thuận: 0/250');
    expect(card).toContain('Giải quyết bất đồng rồi điền bảng chốt chung');
    expect(card).toContain('Tỷ lệ bắt lỗi thật chưa có vì chưa có bảng chốt chung');
    expect(card).not.toContain('Hoàn thành đủ 250 dòng hợp lệ cho cả hai reviewer');
  });

  it.each([[false, false], [true, false], [false, true], [true, true]])('shows complete consensus and judges the image KPI from flags %s/%s', async (recallMet, liftMet) => {
    const response = pending();
    response.audit.sheets.tv5 = { ...response.audit.sheets.tv5, exists: true, code: null, complete: true, completed: 250, error_images: 34, error_total: 37 };
    response.audit.sheets.tv1 = { ...response.audit.sheets.tv1, exists: true, code: null, complete: true, completed: 250, error_images: 52, error_total: 85 };
    response.audit.sheets.consensus = { exists: true, completed: 250, total_expected: 250, complete: true, error_images: 53, error_total: 78, invalid_rows: [], invalid_count: 0 };
    response.audit.agreement = { binary_cohen_kappa: 0.499, primary_type_cohen_kappa: 0.3, binary_agreement_pct: 85.6, num_disagreements: 39 };
    response.audit.next_step = 'complete';
    response.audit.real_error_metrics = { horvitz_thompson_image_recall: { k_20: .3066 }, horvitz_thompson_image_lift: { k_20: 1.533 }, horvitz_thompson_event_recall: { k_20: .4144 }, kpi_real_recall20_ge_40pct: recallMet, kpi_real_lift20_ge_2x: liftMet };
    service.evaluationOverview.mockResolvedValueOnce(response);
    mountPage();
    await flushPromises();
    const card = wrapper.find('.audit-agreement').element.closest('section').textContent;
    expect(card).toContain('53/250 ảnh có lỗi / 78 lỗi');
    expect(card).toContain('Audit và đồng thuận đã hoàn tất');
    expect(card).not.toContain('Chưa có bảng chốt chung');
    expect(card).not.toContain('Tỷ lệ bắt lỗi thật chưa có');
    expect(card).not.toContain('Chưa có tệp chấm');
    expect(card).not.toContain('Giải quyết bất đồng');
    expect(card).toContain('Thứ hạng ảnh được tính trên nhãn đã cài lỗi');
    expect(wrapper.find('.audit-kpi strong').text()).toBe(recallMet && liftMet ? 'Đạt' : 'Chưa đạt');
    expect(wrapper.find('.audit-kpi').text()).toContain('Recall sự kiện không dùng để đánh giá KPI ảnh');
    expect(wrapper.findAll('.audit-comparison tbody tr').map(row => row.findAll('td').map(cell => cell.text()))).toEqual([
      ['Recall ảnh @20%', '49,65%', '30,66%'],
      ['Lift ảnh @20%', '2,48', '1,53'],
      ['Recall sự kiện @20%', '60,02%', '41,44%'],
    ]);
  });

  it('uses readable pilot names in the session list and measured results', async () => {
    const response = pending();
    response.pilot.sessions[1].mode = 'PRIORITY';
    const stats = { median_sec: 15, iqr_sec: 4, p25_sec: 13, p75_sec: 17, min_sec: 10, max_sec: 20, n: 30 };
    response.pilot.results = { overall_by_mode: { SEQUENTIAL: stats, PRIORITY: stats } };
    service.evaluationOverview.mockResolvedValueOnce(response);
    mountPage();
    await flushPromises();
    expect(wrapper.text()).toContain('Tuần tự: trung vị 15 giây');
    expect(wrapper.text()).toContain('Ưu tiên: trung vị 15 giây');
    expect(wrapper.text()).not.toContain('SEQUENTIAL');
    expect(wrapper.text()).not.toContain('PRIORITY');
  });

  it('shows request errors and retries, and downloads the report with the shared helper', async () => {
    service.evaluationOverview.mockRejectedValueOnce(new Error('test-only failure'));
    mountPage();
    await flushPromises();
    expect(wrapper.text()).toContain('test-only failure');
    await wrapper.findAll('button').find(b => b.text() === 'Thử lại tổng quan').trigger('click');
    await flushPromises();
    const report = { report_markdown: '# Nháp TV5', file_name: 'bao-cao-tv5-nhap.md' };
    service.evaluationReport.mockRejectedValueOnce(new Error('report pending')).mockResolvedValueOnce(report);
    await wrapper.find('button.primary').trigger('click');
    await flushPromises();
    expect(wrapper.text()).toContain('report pending');
    await wrapper.findAll('button').find(b => b.text() === 'Thử tải lại').trigger('click');
    await flushPromises();
    expect(service.downloadEvaluationReport).toHaveBeenCalledWith(report);
  });
});

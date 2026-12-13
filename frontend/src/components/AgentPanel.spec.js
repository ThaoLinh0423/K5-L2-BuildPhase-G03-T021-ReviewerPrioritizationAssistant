import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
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
import { useAgent } from '../store/agent';
import { translateAgentWarning } from '../services/agentWarnings';
import AgentPanel from './AgentPanel.vue';
import LunaBot from './LunaBot.vue';

const wrappers = [];

function mountPanel(props = {}, options = {}) {
  const pinia = createPinia();
  setActivePinia(pinia);
  const wrapper = mount(AgentPanel, {
    ...options,
    props: { sessionId: 5, imageId: 'img-1', boxId: '0', blind: false, dirty: false, ...props },
    global: { plugins: [pinia] },
  });
  wrappers.push(wrapper);
  return wrapper;
}

function button(wrapper, text) {
  return wrapper.findAll('button').find((item) => item.text().trim() === text);
}

describe('AgentPanel', () => {
  afterEach(() => {
    wrappers.splice(0).forEach((wrapper) => wrapper.unmount());
  });

  beforeEach(() => {
    vi.clearAllMocks();
    service.agentProposals.mockResolvedValue([]);
    service.agentHealth.mockResolvedValue({ status: 'ok', mode: 'fallback' });
    service.agentChat.mockResolvedValue({
      request_id: 'r1',
      status: 'ok',
      mode: 'fallback',
      reply: 'Trả lời an toàn',
      result: { risk_score: 0.87, candidate_box_count: 5, original_annotation_count: 4 },
      traces: [],
      proposals: [],
    });
  });

  it('sends a user request, renders evidence, and retains old image context after navigating', async () => {
    const wrapper = mountPanel({ imageId: 'img-1', boxId: '0' });
    await flushPromises();
    await wrapper.find('.agent-launcher').trigger('click');
    await wrapper.find('textarea').setValue('Hỏi về ảnh');
    await wrapper.find('.send').trigger('click');
    await flushPromises();
    await wrapper.setProps({ imageId: 'img-2', boxId: '9' });
    await flushPromises();
    expect(wrapper.text()).toContain('Trả lời an toàn');
    expect(wrapper.text()).toContain('Ảnh img-1');
    expect(wrapper.text()).toContain('Điểm rủi ro: 0.870');
    expect(service.agentChat).toHaveBeenCalledTimes(1);
    expect(service.agentProposals).toHaveBeenCalledTimes(1);
  });

  it('keeps evidence, translated warnings, mode and tool calls in independent collapsed details', async () => {
    const wrapper = mountPanel();
    await flushPromises();
    await wrapper.find('.agent-launcher').trigger('click');
    const agent = useAgent();
    agent.messages.push({
      role: 'assistant',
      at: '1',
      text: 'Luna đã xem dữ liệu của ảnh.',
      status: 'ok',
      mode: 'hermes',
      request_id: 'r1',
      context: { image_id: 'img-1', box_id: '0' },
      result: { risk_score: 0.87, safety_score: 0.93 },
      warnings: [
        'error_probability is a model score, not a calibrated image-level probability.',
        'Suspected errors come from the precomputed queue artifact, not human-audited ground truth.',
        'Unknown backend warning',
      ],
      traces: [{ tool: 'explain_risk', status: 'ok', latency_ms: 12 }, { tool: 'audit_dataset', status: 'ok', latency_ms: 8 }],
      proposals: [{ id: 9, action: 'CHANGE_CLASS', box_id: '0', status: 'PENDING', image_id: 'img-1' }],
    }, {
      role: 'assistant',
      at: '2',
      text: 'Luna cần thêm dữ liệu.',
      status: 'insufficient_evidence',
      mode: 'fallback',
      warnings: ['No default review time is invented.'],
    }, {
      role: 'assistant',
      at: '3',
      text: 'Xin chào, Luna đây!',
      status: 'ok',
      mode: 'hermes',
    });
    await flushPromises();
    const cards = wrapper.findAll('.message.assistant');
    const details = cards.slice(0, 2).map((card) => card.find('.answer-details'));
    expect(wrapper.findAll('.answer-details')).toHaveLength(2);
    details.forEach((detail) => {
      expect(detail.element.open).toBe(false);
      expect(detail.find('summary').text()).toBe('Xem căn cứ');
    });
    expect(cards[0].find('.meta').text()).toBe('Luna');
    expect(cards[0].find('.meta .badge').exists()).toBe(false);
    expect(cards[0].find('.meta').findComponent(LunaBot).exists()).toBe(true);
    expect(details[0].find('.evidence').text()).toContain('Điểm rủi ro: 0.870');
    expect(details[0].find('.evidence').text()).toContain('Điểm an toàn: 0.930');
    expect(details[0].findAll('.warnings li').map((item) => item.text())).toEqual([
      'Điểm nghi lỗi do mô hình tính, không phải xác suất lỗi của cả ảnh đã được hiệu chỉnh.',
      'Các lỗi nghi vấn lấy từ dữ liệu hàng đợi tính sẵn, chưa phải lỗi được người kiểm duyệt xác nhận.',
      'Unknown backend warning',
    ]);
    expect(details[0].find('.answer-mode').text()).toBe('Chế độ: Hermes');
    expect(details[0].findAll('.traces li').map((item) => item.text())).toEqual(['explain_risk · ok · 12 ms', 'audit_dataset · ok · 8 ms']);
    for (const selector of ['.context', '.feedback-row', '.proposal-list']) {
      expect(cards[0].find(selector).exists()).toBe(true);
      expect(details[0].find(selector).exists()).toBe(false);
    }
    expect(cards[1].find('.meta .badge').text()).toBe('Thiếu bằng chứng');
    expect(cards[1].find('.meta').text()).not.toContain('fallback');
    expect(details[1].find('.answer-mode').text()).toBe('Chế độ: Fallback');
    expect(cards[2].find('.answer-details').exists()).toBe(false);
    expect(cards[2].find('.meta').text()).toBe('Luna');
    await details[0].find('summary').trigger('click');
    expect(details[0].element.open).toBe(true);
    expect(details[1].element.open).toBe(false);
    await details[1].find('summary').trigger('click');
    expect(details[0].element.open).toBe(true);
    expect(details[1].element.open).toBe(true);
  });

  it('translates exact warning matches and leaves unknown strings unchanged', () => {
    const warning = 'The queue order changes only for this session.';
    expect(translateAgentWarning(warning)).toBe('Thứ tự hàng đợi chỉ thay đổi trong phiên này.');
    expect(translateAgentWarning(`${warning} `)).toBe(`${warning} `);
    expect(translateAgentWarning(warning.toLowerCase())).toBe(warning.toLowerCase());
    expect(translateAgentWarning('toString')).toBe('toString');
    expect(translateAgentWarning('Unknown backend warning')).toBe('Unknown backend warning');
  });

  it('renders untrusted HTML safely as plain text without XSS', async () => {
    service.agentChat.mockResolvedValue({
      request_id: 'r-xss',
      status: 'ok',
      reply: '<img src=x onerror=alert(1)>',
      traces: [],
      proposals: [],
    });
    const wrapper = mountPanel();
    await flushPromises();
    await wrapper.find('.agent-launcher').trigger('click');
    await wrapper.find('textarea').setValue('<script>alert(1)</script>');
    await wrapper.find('.send').trigger('click');
    await flushPromises();
    expect(wrapper.find('img').exists()).toBe(false);
    expect(wrapper.find('script').exists()).toBe(false);
    expect(wrapper.text()).toContain('<img src=x onerror=alert(1)>');
  });

  it('shows a loading state while the request is pending', async () => {
    let resolve;
    service.agentChat.mockReturnValue(new Promise((res) => { resolve = res; }));
    const wrapper = mountPanel();
    await flushPromises();
    await wrapper.find('.agent-launcher').trigger('click');
    await wrapper.find('textarea').setValue('Hỏi');
    await wrapper.find('.send').trigger('click');
    expect(wrapper.text()).toContain('Đợi Luna nhé…');
    expect(wrapper.find('.loading-hint').text()).toBe('Bạn có thể đóng khung chat để làm việc khác.');
    expect(wrapper.find('.loading').findComponent(LunaBot).props('mood')).toBe('thinking');
    expect(wrapper.find('.loading').findComponent(LunaBot).props('still')).toBe(false);
    expect(wrapper.find('.loading').findComponent(LunaBot).props('performing')).toBe(false);
    expect(wrapper.find('.loading').findComponent(LunaBot).props('greeting')).toBe(false);
    expect(wrapper.findComponent('.header-luna').classes()).not.toContain('greeting');
    resolve({ request_id: 'r1', status: 'ok', reply: 'xong', traces: [], proposals: [] });
    await flushPromises();
    expect(wrapper.text()).toContain('xong');
  });

  it.each(['send button', 'suggestion chip'])('focuses the editable textarea after the %s starts loading and preserves the next draft', async (source) => {
    let resolve;
    service.agentChat.mockReturnValueOnce(new Promise((res) => { resolve = res; }));
    const wrapper = mountPanel({}, { attachTo: document.body });
    await flushPromises();
    await wrapper.find('.agent-launcher').trigger('click');
    const textarea = wrapper.find('textarea');
    await textarea.setValue('Hỏi');
    const control = wrapper.find(source === 'send button' ? '.send' : '.chip');
    control.element.focus();
    expect(document.activeElement).toBe(control.element);
    await control.trigger('click');
    await flushPromises();
    expect(document.activeElement).toBe(textarea.element);
    expect(textarea.element.disabled).toBe(false);
    expect(textarea.element.value).toBe(source === 'send button' ? '' : 'Hỏi');
    expect(wrapper.find('.send').element.disabled).toBe(true);
    expect(service.agentChat).toHaveBeenCalledTimes(1);
    await textarea.setValue('Bản nháp tiếp theo');
    await textarea.trigger('keydown', { key: 'Enter' });
    expect(service.agentChat).toHaveBeenCalledTimes(1);
    expect(textarea.element.value).toBe('Bản nháp tiếp theo');
    expect(wrapper.find('.send').element.disabled).toBe(true);
    resolve({ request_id: 'r1', status: 'ok', reply: 'xong', traces: [], proposals: [] });
    await flushPromises();
    expect(textarea.element.value).toBe('Bản nháp tiếp theo');
    expect(wrapper.find('.send').element.disabled).toBe(false);
  });

  it('renders an error and retries', async () => {
    service.agentChat.mockRejectedValueOnce(new Error('mất kết nối'));
    const wrapper = mountPanel({}, { attachTo: document.body });
    await flushPromises();
    await wrapper.find('.agent-launcher').trigger('click');
    await wrapper.find('textarea').setValue('Hỏi');
    await wrapper.find('.send').trigger('click');
    await flushPromises();
    expect(wrapper.text()).toContain('mất kết nối');
    let resolve;
    service.agentChat.mockReturnValueOnce(new Promise((res) => { resolve = res; }));
    const retry = button(wrapper, 'Thử lại');
    retry.element.focus();
    await retry.trigger('click');
    await flushPromises();
    expect(document.activeElement).toBe(wrapper.find('textarea').element);
    resolve({ request_id: 'r2', status: 'ok', reply: 'đã phục hồi', traces: [], proposals: [] });
    await flushPromises();
    expect(wrapper.text()).toContain('đã phục hồi');
  });

  it('clears the conversation', async () => {
    const wrapper = mountPanel();
    await flushPromises();
    await wrapper.find('.agent-launcher').trigger('click');
    await wrapper.find('textarea').setValue('Hỏi');
    await wrapper.find('.send').trigger('click');
    await flushPromises();
    await button(wrapper, 'Xóa').trigger('click');
    expect(wrapper.text()).not.toContain('Trả lời an toàn');
  });

  it('disables input and skips proposal fetch for blind sessions', async () => {
    const wrapper = mountPanel({ blind: true });
    await flushPromises();
    await wrapper.find('.agent-launcher').trigger('click');
    expect(wrapper.find('textarea').attributes('disabled')).toBeDefined();
    expect(wrapper.find('.send').attributes('disabled')).toBeDefined();
    expect(service.agentProposals).not.toHaveBeenCalled();
  });

  it('emits accept, reject, and preview through parent and blocks dirty drafts', async () => {
    service.agentChat.mockResolvedValue({
      request_id: 'r1',
      status: 'ok',
      reply: 'Đề xuất',
      traces: [{ tool: 'suggest_correction', status: 'ok', latency_ms: 4 }],
      proposals: [{ id: 9, action: 'CHANGE_CLASS', box_id: '0', status: 'PENDING', image_id: 'img-1', proposed_labels: [] }],
    });
    const wrapper = mountPanel();
    await flushPromises();
    await wrapper.find('.agent-launcher').trigger('click');
    await wrapper.find('textarea').setValue('Sửa hộp này');
    await wrapper.find('.send').trigger('click');
    await flushPromises();
    expect(wrapper.find('.answer-details summary').text()).toBe('Xem căn cứ');
    expect(wrapper.find('.answer-details').element.open).toBe(false);
    expect(wrapper.find('.answer-details .traces').text()).toContain('suggest_correction · ok · 4 ms');
    await button(wrapper, 'Xem trên ảnh').trigger('click');
    expect(wrapper.emitted('preview')).toHaveLength(1);
    await button(wrapper, 'Chấp nhận').trigger('click');
    expect(wrapper.emitted('accept')).toHaveLength(1);
    await button(wrapper, 'Từ chối').trigger('click');
    expect(wrapper.emitted('reject')).toHaveLength(1);
    expect(service.agentAccept).not.toHaveBeenCalled();

    const dirty = mountPanel({ dirty: true });
    await flushPromises();
    await dirty.find('.agent-launcher').trigger('click');
    await dirty.find('textarea').setValue('Sửa hộp này');
    await dirty.find('.send').trigger('click');
    await flushPromises();
    expect(button(dirty, 'Chấp nhận').attributes('disabled')).toBeDefined();
  });

  it('previews and emits apply/cancel for budget plan', async () => {
    service.agentPreviewPlan.mockResolvedValue({
      status: 'ok',
      plan: { id: 12, percent: 20, status: 'PENDING', image_ids: ['img-1', 'img-2'] },
    });
    const wrapper = mountPanel();
    await flushPromises();
    await wrapper.find('.agent-launcher').trigger('click');
    await button(wrapper, 'Kế hoạch ngân sách').trigger('click');
    await button(wrapper, 'Xem trước').trigger('click');
    await flushPromises();
    expect(wrapper.text()).toContain('Kế hoạch #12');
    await button(wrapper, 'Áp dụng').trigger('click');
    expect(wrapper.emitted('apply-plan')).toHaveLength(1);
    await button(wrapper, 'Hủy').trigger('click');
    expect(wrapper.emitted('cancel-plan')).toHaveLength(1);
  });

  it('starts hidden and toggles the panel with matching launcher labels and controls', async () => {
    const wrapper = mountPanel({}, { attachTo: document.body });
    await flushPromises();
    const panel = wrapper.find('.agent-panel');
    const launcher = wrapper.find('.agent-launcher');
    expect(panel.exists()).toBe(true);
    expect(panel.isVisible()).toBe(false);
    expect(panel.attributes('role')).toBe('dialog');
    expect(launcher.attributes('aria-controls')).toBe(panel.attributes('id'));
    expect(launcher.attributes('aria-expanded')).toBe('false');
    expect(launcher.attributes('aria-label')).toBe('Mở Luna, trợ lý chất lượng');
    expect(launcher.attributes('title')).toBe('Mở Luna, trợ lý chất lượng');
    expect(wrapper.find('.launcher-dot').classes()).toContain('ok');
    await launcher.trigger('click');
    await flushPromises();
    expect(panel.isVisible()).toBe(true);
    expect(launcher.attributes('aria-expanded')).toBe('true');
    expect(launcher.isVisible()).toBe(false);
    expect(launcher.attributes('aria-label')).toBe('Mở Luna, trợ lý chất lượng');
    expect(launcher.attributes('title')).toBe('Mở Luna, trợ lý chất lượng');
    expect(document.activeElement).toBe(wrapper.find('textarea').element);
    await wrapper.find('button[aria-label="Đóng"]').trigger('click');
    await flushPromises();
    expect(panel.isVisible()).toBe(false);
    expect(launcher.isVisible()).toBe(true);
    expect(document.activeElement).toBe(launcher.element);
    expect(launcher.attributes('aria-expanded')).toBe('false');
    expect(launcher.attributes('aria-label')).toBe('Mở Luna, trợ lý chất lượng');
  });

  it('preserves the draft and budget form when closed and reopened', async () => {
    const wrapper = mountPanel({}, { attachTo: document.body });
    await flushPromises();
    const launcher = wrapper.find('.agent-launcher');
    await launcher.trigger('click');
    const textarea = wrapper.find('textarea');
    await textarea.setValue('Bản nháp chưa gửi');
    await button(wrapper, 'Kế hoạch ngân sách').trigger('click');
    await wrapper.find('.plan-form input').setValue(35);
    await wrapper.find('button[aria-label="Đóng"]').trigger('click');
    expect(wrapper.find('.agent-panel').isVisible()).toBe(false);
    await launcher.trigger('click');
    expect(wrapper.find('textarea').element).toBe(textarea.element);
    expect(textarea.element.value).toBe('Bản nháp chưa gửi');
    expect(wrapper.find('.plan-form input').element.value).toBe('35');
  });

  it('closes on Escape in the textarea or budget form and returns focus to the launcher', async () => {
    const wrapper = mountPanel({}, { attachTo: document.body });
    await flushPromises();
    const launcher = wrapper.find('.agent-launcher');
    await launcher.trigger('click');
    await wrapper.find('textarea').trigger('keydown', { key: 'Escape' });
    await flushPromises();
    expect(wrapper.find('.agent-panel').isVisible()).toBe(false);
    expect(document.activeElement).toBe(launcher.element);
    await launcher.trigger('click');
    await button(wrapper, 'Kế hoạch ngân sách').trigger('click');
    await wrapper.find('.plan-form input').trigger('keydown', { key: 'Escape' });
    await flushPromises();
    expect(wrapper.find('.agent-panel').isVisible()).toBe(false);
    expect(document.activeElement).toBe(launcher.element);
  });

  it('closes on Escape while loading, marks the later reply unread and restores the draft on reopening', async () => {
    let resolve;
    service.agentChat.mockReturnValueOnce(new Promise((res) => { resolve = res; }));
    const wrapper = mountPanel({}, { attachTo: document.body });
    await flushPromises();
    const launcher = wrapper.find('.agent-launcher');
    await launcher.trigger('click');
    await wrapper.find('textarea').setValue('Hỏi');
    await wrapper.find('.send').trigger('click');
    expect(wrapper.find('.agent-unread').exists()).toBe(false);
    await wrapper.find('textarea').setValue('Nháp trong lúc chờ');
    await wrapper.find('textarea').trigger('keydown', { key: 'Escape' });
    await flushPromises();
    expect(wrapper.find('.agent-panel').isVisible()).toBe(false);
    expect(document.activeElement).toBe(launcher.element);
    expect(useAgent().loading).toBe(true);
    expect(service.agentChat).toHaveBeenCalledTimes(1);
    expect(launcher.classes()).toContain('pending');
    expect(launcher.find('.launcher-bubble').text()).toBe('Đợi Luna nhé');
    expect(launcher.findComponent(LunaBot).props('mood')).toBe('thinking');
    expect(launcher.findComponent(LunaBot).classes()).toContain('performing');
    expect(launcher.find('.luna-burst').exists()).toBe(false);
    expect(launcher.find('.luna-sparkles').exists()).toBe(false);
    expect(wrapper.find('.agent-unread').exists()).toBe(false);
    await launcher.trigger('click');
    await flushPromises();
    expect(wrapper.find('textarea').element.disabled).toBe(false);
    expect(document.activeElement).toBe(wrapper.find('textarea').element);
    expect(wrapper.find('textarea').element.value).toBe('Nháp trong lúc chờ');
    await wrapper.find('textarea').trigger('keydown', { key: 'Escape' });
    await flushPromises();
    expect(wrapper.find('.agent-panel').isVisible()).toBe(false);
    expect(document.activeElement).toBe(launcher.element);
    resolve({ request_id: 'r1', status: 'ok', reply: 'xong', traces: [], proposals: [] });
    await flushPromises();
    expect(wrapper.find('.agent-panel').isVisible()).toBe(false);
    expect(wrapper.find('.agent-unread').exists()).toBe(true);
    expect(launcher.classes()).not.toContain('pending');
    expect(launcher.find('.launcher-bubble').text()).toBe('Luna đã trả lời!');
    expect(launcher.findComponent(LunaBot).props('mood')).toBe('happy');
    expect(launcher.findComponent(LunaBot).classes()).toContain('performing');
    expect(launcher.find('.luna-burst').exists()).toBe(false);
    expect(launcher.find('.luna-sparkles').exists()).toBe(false);
    await launcher.trigger('click');
    expect(wrapper.find('.agent-unread').exists()).toBe(false);
    expect(wrapper.text()).toContain('xong');
    expect(wrapper.find('.agent-panel').isVisible()).toBe(true);
    expect(wrapper.find('textarea').element.value).toBe('Nháp trong lúc chờ');
    await wrapper.find('textarea').setValue('Hỏi tiếp');
    await wrapper.find('.send').trigger('click');
    await flushPromises();
    expect(wrapper.text()).toContain('Trả lời an toàn');
    expect(wrapper.find('.agent-unread').exists()).toBe(false);
    await wrapper.find('button[aria-label="Đóng"]').trigger('click');
    expect(wrapper.find('.agent-unread').exists()).toBe(false);
  });

  it('marks errors received while closed as unread and clears the badge when switching sessions', async () => {
    let reject;
    service.agentChat.mockReturnValueOnce(new Promise((resolve, fail) => { reject = fail; }));
    const wrapper = mountPanel();
    await flushPromises();
    await wrapper.find('.agent-launcher').trigger('click');
    await wrapper.find('textarea').setValue('Hỏi');
    await wrapper.find('.send').trigger('click');
    await wrapper.find('button[aria-label="Đóng"]').trigger('click');
    reject(new Error('mất kết nối'));
    await flushPromises();
    expect(wrapper.find('.agent-unread').exists()).toBe(true);
    const agent = useAgent();
    agent.sessions[6] = [{ role: 'assistant', text: 'Hội thoại trước', at: 'earlier' }];
    await wrapper.setProps({ sessionId: 6 });
    await flushPromises();
    expect(wrapper.find('.agent-unread').exists()).toBe(false);
    expect(wrapper.text()).toContain('Hội thoại trước');
    agent.messages.push({ role: 'user', text: 'Tin nhắn của tôi', at: 'now' });
    await flushPromises();
    expect(wrapper.find('.agent-unread').exists()).toBe(false);
  });

  it('allows review shortcuts from the launcher and isolates every key inside the panel', async () => {
    const wrapper = mountPanel({}, { attachTo: document.body });
    await flushPromises();
    const listener = vi.fn();
    window.addEventListener('keydown', listener);
    try {
      const launcher = wrapper.find('.agent-launcher');
      await launcher.trigger('keydown', { key: 'a' });
      expect(listener).toHaveBeenCalledTimes(1);
      expect(listener.mock.calls[0][0].key).toBe('a');
      listener.mockClear();
      for (const key of ['Enter', ' ']) {
        const event = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true });
        launcher.element.dispatchEvent(event);
        expect(event.defaultPrevented).toBe(false);
      }
      expect(listener).not.toHaveBeenCalled();
      await launcher.trigger('click');
      expect(wrapper.find('.agent-panel').isVisible()).toBe(true);
      await wrapper.find('button[aria-label="Đóng"]').trigger('keydown', { key: 'a' });
      await wrapper.find('textarea').trigger('keydown', { key: 's' });
      await button(wrapper, 'Kế hoạch ngân sách').trigger('click');
      await wrapper.find('.plan-form input').trigger('keydown', { key: 'd' });
      const panel = wrapper.find('.agent-panel');
      expect(panel.attributes('tabindex')).toBe('-1');
      panel.element.focus();
      expect(document.activeElement).toBe(panel.element);
      await panel.trigger('keydown', { key: 'a' });
      await wrapper.find('.notice').trigger('keydown', { key: 's' });
      await panel.trigger('keydown', { key: 'Escape' });
      await flushPromises();
      expect(listener).not.toHaveBeenCalled();
      expect(panel.isVisible()).toBe(false);
      expect(document.activeElement).toBe(launcher.element);
      await launcher.trigger('keydown', { key: 'a' });
      expect(listener).toHaveBeenCalledTimes(1);
      expect(listener.mock.calls[0][0].key).toBe('a');
    } finally {
      window.removeEventListener('keydown', listener);
    }
  });

  it('keeps the blind launcher visible with an off dot and opens the blind notice', async () => {
    const wrapper = mountPanel({ blind: true }, { attachTo: document.body });
    await flushPromises();
    const launcher = wrapper.find('.agent-launcher');
    expect(launcher.isVisible()).toBe(true);
    expect(launcher.find('.launcher-bubble').text()).toBe('Luna đang nghỉ');
    expect(launcher.findComponent(LunaBot).props('mood')).toBe('sleep');
    expect(launcher.findComponent(LunaBot).classes()).not.toContain('performing');
    expect(launcher.find('.luna-burst').exists()).toBe(false);
    expect(launcher.find('.luna-sparkles').exists()).toBe(false);
    expect(wrapper.find('.launcher-dot').classes()).toContain('off');
    expect(wrapper.find('.launcher-dot').classes()).not.toContain('ok');
    expect(wrapper.find('.launcher-dot').classes()).not.toContain('warn');
    expect(wrapper.find('.agent-title .dot').classes()).toContain('off');
    await launcher.trigger('click');
    await flushPromises();
    expect(wrapper.find('.agent-panel').isVisible()).toBe(true);
    expect(wrapper.find('.notice').text()).toContain('Phiên tuần tự mù');
    expect(wrapper.findComponent('.blind-luna').props('mood')).toBe('sleep');
    expect(wrapper.findComponent('.blind-luna').props('performing')).toBe(false);
    expect(wrapper.findComponent('.blind-luna').props('greeting')).toBe(false);
    expect(wrapper.findComponent('.header-luna').classes()).not.toContain('greeting');
    expect(wrapper.find('.luna-greeting').exists()).toBe(false);
    expect(wrapper.find('textarea').attributes('disabled')).toBeDefined();
    expect(document.activeElement).toBe(wrapper.find('button[aria-label="Đóng"]').element);
    expect(service.agentProposals).not.toHaveBeenCalled();
  });

  it('performs continuously at rest without hover or keyboard focus', async () => {
    const wrapper = mountPanel();
    await flushPromises();
    const launcher = wrapper.find('.agent-launcher');
    const luna = launcher.findComponent(LunaBot);
    expect(launcher.find('.launcher-bubble').text()).toBe('Hỏi Luna');
    expect(luna.props('mood')).toBe('idle');
    expect(luna.props('variant')).toBe('full');
    expect(luna.props('performing')).toBe(true);
    expect(luna.props('greeting')).toBe(false);
    expect(luna.classes()).not.toContain('greeting');
    expect(luna.classes()).toContain('performing');
    expect(luna.findAll('.luna-droplet')).toHaveLength(8);
    expect(luna.findAll('.luna-sparkle')).toHaveLength(2);
  });

  it.each(['ok', 'unavailable'])('keeps Luna idle with grey dots until health loads as %s', async (status) => {
    let resolve;
    service.agentHealth.mockReturnValueOnce(new Promise((res) => { resolve = res; }));
    const wrapper = mountPanel();
    await flushPromises();
    const launcher = wrapper.find('.agent-launcher');
    expect(launcher.find('.launcher-bubble').text()).toBe('Hỏi Luna');
    expect(launcher.findComponent(LunaBot).props('mood')).toBe('idle');
    expect(wrapper.find('.launcher-dot').classes()).toContain('off');
    expect(wrapper.find('.launcher-dot').classes()).not.toContain('warn');
    expect(wrapper.find('.agent-title .dot').classes()).toContain('off');
    resolve({ status, mode: 'fallback' });
    await flushPromises();
    expect(wrapper.find('.launcher-dot').classes()).toContain(status === 'ok' ? 'ok' : 'warn');
    expect(wrapper.find('.launcher-dot').classes()).not.toContain('off');
    expect(wrapper.find('.agent-title .dot').classes()).toContain(status === 'ok' ? 'ok' : 'warn');
  });

  it.each(['unavailable', 'disabled'])('shows a sleeping Luna when health is %s', async (status) => {
    service.agentHealth.mockResolvedValueOnce({ status });
    const wrapper = mountPanel();
    await flushPromises();
    const launcher = wrapper.find('.agent-launcher');
    expect(launcher.find('.launcher-bubble').text()).toBe('Luna đang nghỉ');
    expect(launcher.findComponent(LunaBot).props('mood')).toBe('sleep');
    expect(wrapper.find('.launcher-dot').classes()).toContain('warn');
    expect(wrapper.findComponent('.greeting-luna').classes()).not.toContain('greeting');
    expect(wrapper.findComponent('.header-luna').classes()).not.toContain('greeting');
    expect(launcher.findComponent(LunaBot).classes()).not.toContain('performing');
    expect(launcher.find('.luna-burst').exists()).toBe(false);
    expect(launcher.find('.luna-sparkles').exists()).toBe(false);
    const agent = useAgent();
    agent.loading = true;
    agent.messages.push({ role: 'assistant', text: 'Đã trả lời', at: 'now' });
    await flushPromises();
    expect(launcher.find('.launcher-bubble').text()).toBe('Luna đang nghỉ');
    expect(launcher.findComponent(LunaBot).props('mood')).toBe('sleep');
  });

  it('renders no header subtitle or notice in healthy Hermes mode', async () => {
    service.agentHealth.mockResolvedValueOnce({ status: 'ok', mode: 'hermes' });
    const wrapper = mountPanel();
    await flushPromises();
    await wrapper.find('.agent-launcher').trigger('click');
    expect(wrapper.find('.agent-head small').exists()).toBe(false);
    expect(wrapper.find('.agent-head').text()).not.toContain('Trợ lý chất lượng');
    expect(wrapper.find('.agent-title .dot').classes()).toContain('ok');
    expect(wrapper.find('.agent-panel .notice').exists()).toBe(false);
  });

  it('greets only an empty non-blind conversation and adds avatars only to assistant messages', async () => {
    const wrapper = mountPanel();
    await flushPromises();
    await wrapper.find('.agent-launcher').trigger('click');
    expect(wrapper.find('.luna-greeting').text()).toContain('Xin chào, Luna đây!');
    expect(wrapper.find('.luna-greeting').text()).toContain('Luna có thể giúp gì với ảnh này?');
    expect(wrapper.find('.agent-title strong').text()).toBe('Trợ lý Luna');
    expect(wrapper.find('.agent-head small').exists()).toBe(false);
    expect(wrapper.find('.agent-head').text()).not.toContain('Trợ lý chất lượng');
    expect(wrapper.find('.agent-title .dot').classes()).toContain('ok');
    expect(wrapper.findComponent('.header-luna').props('still')).toBe(false);
    expect(wrapper.findComponent('.greeting-luna').props('still')).toBe(false);
    expect(wrapper.findComponent('.header-luna').props('performing')).toBe(false);
    expect(wrapper.findComponent('.greeting-luna').props('performing')).toBe(false);
    expect(wrapper.findComponent('.greeting-luna').props('greeting')).toBe(true);
    expect(wrapper.findComponent('.greeting-luna').classes()).toContain('greeting');
    expect(wrapper.findComponent('.greeting-luna').find('.luna-wink').exists()).toBe(true);
    expect(wrapper.findComponent('.header-luna').props('variant')).toBe('head');
    expect(wrapper.findComponent('.header-luna').props('greeting')).toBe(false);
    expect(wrapper.findComponent('.header-luna').classes()).not.toContain('greeting');
    expect(wrapper.find('.agent-panel').findAll('.greeting')).toHaveLength(1);
    for (const selector of ['.luna-burst', '.luna-antenna-glow', '.luna-sparkles', '.luna-performance-face']) {
      expect(wrapper.find('.agent-panel').find(selector).exists()).toBe(false);
    }
    expect(wrapper.findAllComponents(LunaBot).filter((bot) => bot.props('performing'))).toHaveLength(1);
    const agent = useAgent();
    agent.messages.push({ role: 'user', text: 'Hỏi', at: '1' });
    await flushPromises();
    expect(wrapper.find('.luna-greeting').exists()).toBe(false);
    expect(wrapper.find('.suggestions').exists()).toBe(true);
    agent.messages.push({ role: 'assistant', text: 'Trả lời', at: '2' }, { role: 'error', text: 'Lỗi', at: '3' });
    await flushPromises();
    expect(wrapper.find('.message.assistant .meta').text()).toBe('Luna');
    expect(wrapper.find('.message.assistant').findComponent(LunaBot).props('variant')).toBe('head');
    expect(wrapper.find('.message.assistant').findComponent(LunaBot).props('still')).toBe(true);
    expect(wrapper.find('.message.assistant').findComponent(LunaBot).props('performing')).toBe(false);
    expect(wrapper.find('.message.assistant').findComponent(LunaBot).props('greeting')).toBe(false);
    expect(wrapper.find('.message.assistant').findComponent(LunaBot).classes()).not.toContain('greeting');
    expect(wrapper.find('.message.assistant').findComponent(LunaBot).classes()).toContain('still');
    expect(wrapper.find('.message.user').findComponent(LunaBot).exists()).toBe(false);
    expect(wrapper.find('.message.error').findComponent(LunaBot).exists()).toBe(false);
    await button(wrapper, 'Xóa').trigger('click');
    expect(wrapper.find('.luna-greeting').exists()).toBe(true);
  });
  it('uses TV5 suggestions and downloads report evidence in evaluation mode without proposals or plans', async () => {
    service.evaluationChat.mockResolvedValue({ status: 'ok', request_id: 'eval-1', reply: 'Đã soạn nháp', result: { report_markdown: '# Nháp', file_name: 'bao-cao-tv5-nhap.md' } });
    const wrapper = mountPanel({ evaluation: true, blind: true });
    await flushPromises();
    await wrapper.find('.agent-launcher').trigger('click');
    expect(wrapper.find('.plan').exists()).toBe(false);
    expect(wrapper.find('textarea').attributes('disabled')).toBeUndefined();
    expect(service.agentProposals).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain('Duyệt 20% bắt được bao nhiêu lỗi?');
    expect(wrapper.find('.luna-greeting').text()).toContain('Luna hỗ trợ đánh giá TV5, audit, pilot và báo cáo.');
    expect(wrapper.findAll('.suggestions button').map(b => b.text())).toEqual(['Duyệt 20% bắt được bao nhiêu lỗi?', 'So sánh với các cách xếp hạng khác', 'Kết quả audit thế nào?', 'Tiến độ pilot tới đâu rồi?', 'Soạn nháp báo cáo']);
    const suggestion = wrapper.findAll('.suggestions button').find(b => b.text() === 'Soạn nháp báo cáo');
    await suggestion.trigger('click');
    await flushPromises();
    expect(service.evaluationChat).toHaveBeenCalledWith({ message: 'Soạn nháp báo cáo' });
    const download = wrapper.findAll('button').find(b => b.text() === 'Tải nháp báo cáo');
    await download.trigger('click');
    expect(service.downloadEvaluationReport).toHaveBeenCalledWith({ report_markdown: '# Nháp', file_name: 'bao-cao-tv5-nhap.md' });
    wrapper.unmount();
  });

});

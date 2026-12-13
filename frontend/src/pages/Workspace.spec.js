import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { ElMessageBox } from 'element-plus';

vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { id: '5' } }),
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
}));

vi.mock('../services/api', () => ({
  api: { delete: vi.fn(), patch: vi.fn(), post: vi.fn() },
  clearImageCache: vi.fn(),
  sessionPath: (id) => `/review-sessions/${id}`,
  imageBlob: vi.fn(() => Promise.resolve(new Blob())),
  message: (e) => e?.message || 'error',
  get: vi.fn(),
}));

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

import * as agentService from '../services/agent';
import { api } from '../services/api';
import { useAuth } from '../store/auth';
import { useReview } from '../store/review';
import { useAgent } from '../store/agent';
import Workspace from './Workspace.vue';

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe('Workspace agent mutation race protection', () => {
  const wrappers = [];

  beforeEach(() => {
    vi.clearAllMocks();
    agentService.agentHealth.mockResolvedValue({ status: 'ok', mode: 'fallback' });
    agentService.agentProposals.mockResolvedValue([]);
  });

  afterEach(() => {
    while (wrappers.length) {
      const wrapper = wrappers.pop();
      if (wrapper.exists()) wrapper.unmount();
    }
    vi.restoreAllMocks();
  });

  async function mountWorkspace(imageIds = ['img-1']) {
    const pinia = createPinia();
    setActivePinia(pinia);
    const auth = useAuth();
    auth.role = 'USER';
    const review = useReview();
    review.load = vi.fn(async () => {
      review.session = {
        id: 5,
        task_id: 1,
        username: 'reviewer',
        mode: 'standard',
        status: 'active',
        blind: false,
        budget_percent: 20,
      };
      review.queue = imageIds.map((imageId) => ({ image_id: imageId, risk_score: 0.9, safety_score: 0.9, suspicions: ['CLASS'] }));
      review.total = imageIds.length;
      review.hasMore = false;
      review.results = [];
    });
    review.detail = vi.fn(async (imageId) => [
      {
        image_id: imageId,
        width: 1280,
        height: 720,
        original_labels: [{ box_id: '0', category: 'car', coordinates: [0.1, 0.1, 0.2, 0.2] }],
        boxes: [{ box_id: '0', status: 'CLASS', error_probability: 0.8 }],
      },
      null,
    ]);
    review.event = vi.fn(() => Promise.resolve());
    review.resetQueue = vi.fn(() => Promise.resolve());
    review.save = vi.fn(() => Promise.resolve());

    const wrapper = mount(Workspace, {
      attachTo: document.body,
      global: {
        plugins: [pinia],
        stubs: {
          AnnotationCanvas: {
            props: ['item', 'labels', 'editing', 'proposal'],
            emits: ['loaded', 'change', 'select'],
            watch: {
              item(val) {
                if (val) Promise.resolve().then(() => this.$emit('loaded', 5));
              },
            },
            template: '<div class="stub-canvas" :data-editing="String(editing)">{{ JSON.stringify(labels) }}</div>',
          },
          AgentPanel: {
            props: ['dirty', 'busy'],
            emits: ['accept', 'apply-plan'],
            template: '<div class="stub-panel agent-widget" :data-busy="String(busy)" :data-dirty="String(dirty)" @keydown.stop><textarea /><button class="trigger-accept" @click="$emit(\'accept\', { id: 9, image_id: \'img-1\', box_id: \'0\' })">accept</button><button class="trigger-plan" @click="$emit(\'apply-plan\', { id: 3, status: \'PENDING\' })">apply</button></div>',
          },
          'el-radio-group': { template: '<div><slot /></div>' },
          'el-radio-button': { template: '<button><slot /></button>' },
          'el-button': { props: ['disabled'], template: '<button :disabled="disabled" @click="$emit(\'click\')"><slot /></button>' },
          'el-checkbox': { template: '<input type="checkbox" />' },
          'el-select': { template: '<select><slot /></select>' },
          'el-option': { template: '<option />' },
          'el-dialog': { template: '<div />' },
        },
      },
    });
    wrappers.push(wrapper);
    await flushPromises();
    return { wrapper, review, agent: useAgent() };
  }

  it('keeps a pending answer and its original image context after navigating to another image', async () => {
    const pending = deferred();
    agentService.agentChat.mockReturnValueOnce(pending.promise);
    const { wrapper, review, agent } = await mountWorkspace(['img-1', 'img-2']);
    try {
      const question = agent.send({ sessionId: review.session.id, message: 'Question for img-1', imageId: 'img-1', boxId: '0' });
      expect(agent.loading).toBe(true);
      await wrapper.findAll('.queue-row')[1].trigger('click');
      expect(agent.loading).toBe(true);
      await flushPromises();
      expect(review.detail).toHaveBeenLastCalledWith('img-2');
      expect(wrapper.find('.queue-row.current strong').text()).toBe('img-2');
      expect(agent.loading).toBe(true);
      expect(agent.messages).toHaveLength(1);
      pending.resolve({ request_id: 'r1', status: 'ok', reply: 'Answer for img-1', traces: [], proposals: [] });
      await question;
      await flushPromises();
      expect(agent.loading).toBe(false);
      expect(agent.messages).toHaveLength(2);
      expect(agent.messages[1]).toEqual(expect.objectContaining({
        role: 'assistant',
        text: 'Answer for img-1',
        context: { image_id: 'img-1', box_id: '0' },
      }));
    } finally {
      wrapper.unmount();
    }
  });

  it('aborts approval if user starts editing while confirm dialog is open', async () => {
    const confirmDeferred = deferred();
    vi.spyOn(ElMessageBox, 'confirm').mockReturnValueOnce(confirmDeferred.promise);
    const { wrapper } = await mountWorkspace();

    await wrapper.find('.trigger-accept').trigger('click');
    wrapper.findComponent('.stub-canvas').vm.$emit('change', '0', [0.2, 0.2, 0.3, 0.3]);
    await flushPromises();
    expect(wrapper.find('.stub-panel').attributes('data-dirty')).toBe('true');

    confirmDeferred.resolve('confirm');
    await flushPromises();
    expect(agentService.agentAccept).not.toHaveBeenCalled();
  });

  it('locks edits during in-flight approval and does not overwrite labels on stale session response', async () => {
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValueOnce('confirm');
    const acceptDeferred = deferred();
    agentService.agentAccept.mockReturnValueOnce(acceptDeferred.promise);
    const { wrapper, review, agent } = await mountWorkspace();

    await wrapper.find('.trigger-accept').trigger('click');
    await flushPromises();
    expect(wrapper.find('.stub-panel').attributes('data-busy')).toBe('true');

    wrapper.findComponent('.stub-canvas').vm.$emit('change', '0', [0.2, 0.2, 0.3, 0.3]);
    await flushPromises();
    expect(wrapper.find('.stub-canvas').attributes('data-editing')).toBe('false');
    expect(wrapper.findComponent('.stub-canvas').props('labels')[0].coordinates).toEqual([0.1, 0.1, 0.2, 0.2]);

    review.session.id = 99;
    await agent.bind(99);
    acceptDeferred.resolve({
      status: 'ok',
      result: { corrected_labels: [{ box_id: '0', category: 'truck', coordinates: [0.1, 0.1, 0.2, 0.2] }], confirmed_errors: [] },
    });
    await flushPromises();
    expect(wrapper.find('.stub-canvas').text()).toContain('"category":"car"');
    expect(wrapper.find('.stub-canvas').text()).not.toContain('"category":"truck"');
  });

  it('locks edits during in-flight plan apply and skips queue reset when session changed', async () => {
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValueOnce('confirm');
    const planDeferred = deferred();
    agentService.agentApplyPlan.mockReturnValueOnce(planDeferred.promise);
    const { wrapper, review, agent } = await mountWorkspace();

    await wrapper.find('.trigger-plan').trigger('click');
    await flushPromises();
    expect(wrapper.find('.stub-panel').attributes('data-busy')).toBe('true');

    wrapper.findComponent('.stub-canvas').vm.$emit('change', '0', [0.2, 0.2, 0.3, 0.3]);
    await flushPromises();
    expect(wrapper.find('.stub-canvas').attributes('data-editing')).toBe('false');
    expect(wrapper.findComponent('.stub-canvas').props('labels')[0].coordinates).toEqual([0.1, 0.1, 0.2, 0.2]);

    review.session.id = 77;
    await agent.bind(77);
    planDeferred.resolve({ status: 'ok' });
    await flushPromises();
    expect(review.resetQueue).not.toHaveBeenCalled();
  });

  it('reports dirty only after the canvas changes a box', async () => {
    const { wrapper } = await mountWorkspace();
    expect(wrapper.find('.stub-panel').attributes('data-dirty')).toBe('false');

    wrapper.findComponent('.stub-canvas').vm.$emit('change', '0', [0.2, 0.2, 0.3, 0.3]);
    await flushPromises();
    expect(wrapper.find('.stub-panel').attributes('data-dirty')).toBe('true');
  });

  it('leaves chat shortcuts alone and saves with Ctrl+S outside the agent widget', async () => {
    const { wrapper, review } = await mountWorkspace();
    const canvas = wrapper.findComponent('.stub-canvas');
    canvas.vm.$emit('select', '0');
    canvas.vm.$emit('change', '0', [0.2, 0.2, 0.3, 0.3]);
    await flushPromises();
    const labels = JSON.stringify(canvas.props('labels'));
    review.event.mockClear();

    for (const shortcut of [{ key: 'Delete' }, { key: 'z', ctrlKey: true }, { key: 's', ctrlKey: true }]) {
      const event = new KeyboardEvent('keydown', { ...shortcut, bubbles: true, cancelable: true });
      wrapper.find('.agent-widget textarea').element.dispatchEvent(event);
      await flushPromises();
      expect(event.defaultPrevented).toBe(false);
      expect(JSON.stringify(canvas.props('labels'))).toBe(labels);
      expect(wrapper.find('.stub-panel').attributes('data-dirty')).toBe('true');
    }
    expect(review.event).not.toHaveBeenCalled();
    expect(review.save).not.toHaveBeenCalled();
    expect(api.delete).not.toHaveBeenCalled();

    const save = new KeyboardEvent('keydown', { key: 's', ctrlKey: true, bubbles: true, cancelable: true });
    canvas.element.dispatchEvent(save);
    await flushPromises();
    expect(save.defaultPrevented).toBe(true);
    expect(review.save).toHaveBeenCalledOnce();
    expect(review.save).toHaveBeenCalledWith(expect.objectContaining({ image_id: 'img-1', review_status: 'edited' }));
  });
  it('sends rounded elapsed duration only for a proposal on the open image', async () => {
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm');
    agentService.agentAccept.mockResolvedValue({ result: {} });
    const { wrapper } = await mountWorkspace(['img-1', 'img-2']);
    await wrapper.find('.trigger-accept').trigger('click');
    await flushPromises();
    expect(agentService.agentAccept).toHaveBeenLastCalledWith(9, 5, expect.any(Number));
    const duration = agentService.agentAccept.mock.calls.at(-1)[2];
    expect(Number.isInteger(duration)).toBe(true);
    const panel = wrapper.findComponent('.stub-panel');
    panel.vm.$emit('accept', { id: 10, image_id: 'img-2', box_id: '0' });
    await flushPromises();
    expect(agentService.agentAccept).toHaveBeenLastCalledWith(10, 5, undefined);
  });

});

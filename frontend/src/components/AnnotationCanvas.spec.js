import { beforeEach, describe, expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';

vi.mock('../services/api', () => ({
  imageBlob: vi.fn(),
}));

import { imageBlob } from '../services/api';
import AnnotationCanvas from './AnnotationCanvas.vue';

describe('AnnotationCanvas proposal overlay', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    globalThis.ResizeObserver = class {
      observe() {}
      disconnect() {}
    };
    globalThis.URL.createObjectURL = vi.fn(() => 'blob:mock');
    globalThis.URL.revokeObjectURL = vi.fn();
    globalThis.Image = class {
      set src(value) {
        this._src = value;
        setTimeout(() => this.onload && this.onload(), 0);
      }
    };
    imageBlob.mockResolvedValue(new Blob(['x']));
  });

  it('renders unconstrained label and proposal text without mutating labels and clears on null', async () => {
    const labels = [{ box_id: '0', category: 'traffic light', coordinates: [0.1, 0.1, 0.11, 0.12] }];
    const snapshot = JSON.stringify(labels);
    const wrapper = mount(AnnotationCanvas, {
      props: {
        sessionId: 1,
        item: { image_id: 'img-1', width: 1280, height: 720, boxes: [] },
        labels,
        selected: '',
        editing: false,
        tool: 'select',
        showClean: true,
        blind: false,
        resolvedAi: new Set(),
        proposal: { box_id: 'agent-0', category: 'person', coordinates: [0.2, 0.2, 0.21, 0.22] },
      },
      global: {
        stubs: {
          'v-stage': {
            template: '<div><slot /></div>',
            methods: { getNode: () => ({ findOne: () => null }) },
          },
          'v-layer': { template: '<div><slot /></div>' },
          'v-image': { template: '<div class="stub-image" />' },
          'v-rect': { props: ['config'], template: '<div class="stub-rect" :data-stroke="config?.stroke" />' },
          'v-text': { props: ['config'], template: '<div class="stub-text">{{ config?.text }}</div>' },
          'v-transformer': {
            template: '<div />',
            methods: { getNode: () => ({ nodes: () => {}, getLayer: () => ({ batchDraw: () => {} }) }) },
          },
        },
      },
    });
    await new Promise((resolve) => setTimeout(resolve, 10));
    await flushPromises();
    expect(wrapper.text()).toContain('Đề xuất person');
    const [labelText, proposalText] = wrapper.findAllComponents('.stub-text').map((node) => node.props('config'));
    const scale = Math.min(800 / 1280, 500 / 720) * 0.94;
    expect(labelText).toMatchObject({ id: 'caption-0', x: 128, y: 72 - 15 / scale, text: 'traffic light' });
    expect(labelText).not.toHaveProperty('width');
    expect(labelText).not.toHaveProperty('height');
    expect(proposalText).toMatchObject({ x: 256, y: 144 - 16 / scale, text: 'Đề xuất person' });
    expect(proposalText).not.toHaveProperty('width');
    expect(proposalText).not.toHaveProperty('height');
    expect(JSON.stringify(labels)).toBe(snapshot);

    await wrapper.setProps({ proposal: null });
    await flushPromises();
    expect(wrapper.text()).not.toContain('Đề xuất person');
  });
});

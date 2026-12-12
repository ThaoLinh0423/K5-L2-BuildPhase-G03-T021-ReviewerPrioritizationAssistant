import { beforeEach, describe, expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';

vi.mock('vue-router', () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock('../services/api', () => ({
  api: { post: vi.fn() },
  clearImageCache: vi.fn(),
  get: vi.fn(),
  message: (error) => error.message || 'error',
}));

import { get } from '../services/api';
import { useAuth } from '../store/auth';
import Dashboard from './Dashboard.vue';

describe('Dashboard blind task indicator', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('shows the blind session tag only on the blind task', async () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    useAuth().role = 'ADMIN';
    get.mockImplementation(async (path) => {
      if (path === '/dataset') return { total_images: 3 };
      if (path === '/review-sessions') return { total_elements: 2 };
      return [
        { id: 1, name: 'Blind task', username: 'reviewer', processed: 0, total_images: 1, status: 'active', current_queue: true, session_id: 1, session_blind: true },
        { id: 2, name: 'Regular task', username: 'reviewer', processed: 0, total_images: 1, status: 'active', current_queue: true, session_id: 2, session_blind: false },
        { id: 3, name: 'Pending task', username: 'reviewer', processed: 0, total_images: 1, status: 'pending', current_queue: true, session_id: null, session_blind: null },
      ];
    });
    const wrapper = mount(Dashboard, {
      global: {
        plugins: [pinia],
        stubs: { 'router-link': { template: '<a><slot /></a>' } },
      },
    });
    await flushPromises();
    const tasks = wrapper.findAll('strong').map((title) => title.element.parentElement);
    expect(tasks).toHaveLength(3);
    expect(tasks[0].querySelector('small.tag')?.textContent).toBe('Phiên mù · Không có trợ lý AI');
    expect(tasks[1].querySelector('small.tag')).toBeNull();
    expect(tasks[2].querySelector('small.tag')).toBeNull();
    expect(wrapper.findAll('small.tag')).toHaveLength(1);
    wrapper.unmount();
  });
});

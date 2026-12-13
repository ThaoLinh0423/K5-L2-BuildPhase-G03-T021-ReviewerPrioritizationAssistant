import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';

vi.mock('../services/api', () => ({
  api: { post: vi.fn(), delete: vi.fn() },
  get: vi.fn(),
  message: (error) => error.message || 'error',
}));
vi.mock('element-plus', async (importOriginal) => ({
  ...await importOriginal(),
  ElMessage: { success: vi.fn(), error: vi.fn() },
  ElMessageBox: { confirm: vi.fn(), prompt: vi.fn() },
}));

import ElementPlus, { ElMessage, ElMessageBox } from 'element-plus';
import { api, get } from '../services/api';
import Admin from './Admin.vue';

const oldTask = { id: 7, name: 'Nhiệm vụ cũ', current_queue: false, username: 'reviewer', start_index: 1, end_index: 2, processed: 1, total_images: 2, status: 'active', session_id: 70 };
const currentTask = { ...oldTask, id: 8, name: 'Nhiệm vụ hiện tại', current_queue: true, session_id: null, processed: 0, status: 'pending' };
const reviewedTask = { ...oldTask, id: 9, name: 'Nhiệm vụ đã kiểm duyệt', current_queue: true, session_id: 90, status: 'completed' };
const unknownTask = { ...oldTask, id: 10, name: 'Nhiệm vụ chưa rõ', current_queue: undefined };
const wrappers = [];
let taskRows;

async function mountAdmin() {
  const wrapper = mount(Admin, {
    global: {
      plugins: [ElementPlus],
      stubs: { 'router-link': { template: '<a><slot /></a>' } },
    },
  });
  wrappers.push(wrapper);
  await flushPromises();
  return wrapper;
}

function deleteButton(wrapper) {
  return wrapper.find('button.el-button--danger');
}

describe('Admin task deletion', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    taskRows = [oldTask, currentTask, reviewedTask, unknownTask];
    get.mockImplementation(async (path) => {
      if (path === '/dataset') return { total_images: 3 };
      if (path === '/admin/users') return [{ id: 1, username: 'reviewer', role: 'USER' }];
      return [...taskRows];
    });
    api.delete.mockResolvedValue({});
    ElMessageBox.confirm.mockResolvedValue('confirm');
    ElMessageBox.prompt.mockResolvedValue({ value: reviewedTask.name });
  });

  afterEach(() => {
    wrappers.splice(0).forEach((wrapper) => wrapper.unmount());
  });

  it('shows a delete button on every row and the tag only on old-queue rows', async () => {
    const wrapper = await mountAdmin();
    const rows = wrapper.findAll('.el-table')[0].findAll('.el-table__body-wrapper tbody tr');
    expect(rows).toHaveLength(4);
    expect(rows[0].text()).toContain('Nhiệm vụ cũ');
    expect(rows[0].find('.el-tag').text()).toBe('Dữ liệu cũ');
    expect(deleteButton(rows[0]).text()).toBe('Xóa');
    for (const row of rows.slice(1)) {
      expect(row.find('.el-tag').exists()).toBe(false);
      expect(deleteButton(row).text()).toBe('Xóa');
    }
  });

  it.each([
    [oldTask, 'confirm', 'cancel'],
    [oldTask, 'confirm', 'close'],
    [currentTask, 'confirm', 'cancel'],
    [currentTask, 'confirm', 'close'],
    [reviewedTask, 'prompt', 'cancel'],
    [reviewedTask, 'prompt', 'close'],
  ])('silently cancels deletion for %o using %s with %s', async (task, dialog, action) => {
    taskRows = [task];
    ElMessageBox[dialog].mockRejectedValue(action);
    const wrapper = await mountAdmin();
    await deleteButton(wrapper).trigger('click');
    await flushPromises();
    expect(api.delete).not.toHaveBeenCalled();
    expect(get).toHaveBeenCalledTimes(3);
    expect(ElMessage.error).not.toHaveBeenCalled();
    expect(ElMessage.success).not.toHaveBeenCalled();
    expect(deleteButton(wrapper).classes()).not.toContain('is-loading');
  });

  it.each([oldTask, currentTask, { ...currentTask, session_id: undefined }, unknownTask])('uses confirmation without a name parameter for %o', async (task) => {
    taskRows = [task];
    const wrapper = await mountAdmin();
    taskRows = [];
    await deleteButton(wrapper).trigger('click');
    await flushPromises();
    const warning = ElMessageBox.confirm.mock.calls[0][0];
    expect(warning).toContain(task.name);
    expect(warning).toContain('Tất cả phiên làm việc, kết quả đánh giá và nhật ký');
    expect(warning).toContain('xóa vĩnh viễn');
    expect(warning).toContain('không thể khôi phục');
    expect(ElMessageBox.prompt).not.toHaveBeenCalled();
    expect(api.delete).toHaveBeenCalledExactlyOnceWith('/admin/tasks/' + task.id);
    expect(ElMessage.success).toHaveBeenCalledWith('Đã xóa nhiệm vụ');
    for (const path of ['/dataset', '/admin/users', '/tasks']) {
      expect(get.mock.calls.filter(([url]) => url === path)).toHaveLength(2);
    }
    expect(deleteButton(wrapper).exists()).toBe(false);
    expect(wrapper.text()).not.toContain(task.name);
  });

  it.each(['active', 'partial', 'completed'])('prompts for the exact trimmed name of a current task with a %s session', async (status) => {
    taskRows = [{ ...reviewedTask, status }];
    ElMessageBox.prompt.mockResolvedValueOnce({ value: '  ' + reviewedTask.name + '  ' });
    const wrapper = await mountAdmin();
    taskRows = [];
    await deleteButton(wrapper).trigger('click');
    await flushPromises();
    expect(ElMessageBox.confirm).not.toHaveBeenCalled();
    expect(ElMessageBox.prompt).toHaveBeenCalledTimes(1);
    const [warning, title, options] = ElMessageBox.prompt.mock.calls[0];
    expect(title).toBe('Xóa nhiệm vụ');
    expect(warning).toContain(reviewedTask.name);
    expect(warning).toContain(reviewedTask.processed + ' / ' + reviewedTask.total_images + ' ảnh đã kiểm duyệt');
    expect(warning).toContain('mất vĩnh viễn cùng tất cả phiên kiểm duyệt, kết quả và nhật ký');
    expect(warning).toContain('không thể khôi phục');
    expect(warning).toContain('Phiên đang mở sẽ ngừng hoạt động');
    expect(warning).toContain('nhập tên nhiệm vụ');
    expect(options.inputValidator(reviewedTask.name)).toBe(true);
    expect(options.inputValidator('  ' + reviewedTask.name + '  ')).toBe(true);
    for (const value of ['', '  ', 'wrong name', reviewedTask.name.toUpperCase(), 'Nhiem vu da kiem duyet', null, undefined]) {
      expect(options.inputValidator(value)).toBe('Vui lòng nhập đúng tên nhiệm vụ');
    }
    expect(api.delete).toHaveBeenCalledExactlyOnceWith('/admin/tasks/9', { params: { confirm_name: reviewedTask.name } });
    expect(ElMessage.success).toHaveBeenCalledWith('Đã xóa nhiệm vụ');
    expect(get).toHaveBeenCalledTimes(6);
    expect(deleteButton(wrapper).exists()).toBe(false);
  });

  it('shows the API error and reloads stale rows before retrying with a name prompt', async () => {
    taskRows = [currentTask];
    const error = 'Nhiệm vụ đã có phiên kiểm duyệt. Vui lòng tải lại trang và nhập đúng tên nhiệm vụ để xóa.';
    api.delete.mockRejectedValueOnce(new Error(error));
    const wrapper = await mountAdmin();
    taskRows = [{ ...currentTask, session_id: 80, status: 'active', processed: 1 }];
    await deleteButton(wrapper).trigger('click');
    await flushPromises();
    expect(api.delete).toHaveBeenCalledExactlyOnceWith('/admin/tasks/8');
    expect(ElMessage.error).toHaveBeenCalledWith(error);
    expect(ElMessage.success).not.toHaveBeenCalled();
    for (const path of ['/dataset', '/admin/users', '/tasks']) {
      expect(get.mock.calls.filter(([url]) => url === path)).toHaveLength(2);
    }
    expect(deleteButton(wrapper).classes()).not.toContain('is-loading');
    ElMessageBox.prompt.mockResolvedValueOnce({ value: currentTask.name });
    await deleteButton(wrapper).trigger('click');
    await flushPromises();
    expect(api.delete).toHaveBeenCalledTimes(2);
    expect(api.delete).toHaveBeenLastCalledWith('/admin/tasks/8', { params: { confirm_name: currentTask.name } });
    expect(ElMessageBox.confirm).toHaveBeenCalledTimes(1);
    expect(ElMessageBox.prompt).toHaveBeenCalledTimes(1);
    expect(ElMessage.success).toHaveBeenCalledWith('Đã xóa nhiệm vụ');
  });

  it.each([[oldTask, 'confirm'], [reviewedTask, 'prompt']])('keeps loading scoped to %o and prevents duplicate %s and deletion', async (task, dialog) => {
    taskRows = [task, currentTask];
    let confirm;
    let complete;
    ElMessageBox[dialog].mockReturnValueOnce(new Promise((resolve) => { confirm = resolve; }));
    api.delete.mockReturnValueOnce(new Promise((resolve) => { complete = resolve; }));
    const wrapper = await mountAdmin();
    const buttons = wrapper.findAll('button.el-button--danger');
    await buttons[0].trigger('click');
    await buttons[0].trigger('click');
    expect(ElMessageBox[dialog]).toHaveBeenCalledTimes(1);
    expect(buttons[0].classes()).toContain('is-loading');
    expect(buttons[1].classes()).not.toContain('is-loading');
    expect(api.delete).not.toHaveBeenCalled();
    confirm(dialog === 'prompt' ? { value: task.name } : 'confirm');
    await flushPromises();
    await buttons[0].trigger('click');
    if (dialog === 'prompt') {
      expect(api.delete).toHaveBeenCalledExactlyOnceWith('/admin/tasks/' + task.id, { params: { confirm_name: task.name } });
    } else {
      expect(api.delete).toHaveBeenCalledExactlyOnceWith('/admin/tasks/' + task.id);
    }
    expect(ElMessageBox[dialog]).toHaveBeenCalledTimes(1);
    expect(buttons[0].classes()).toContain('is-loading');
    complete({});
    await flushPromises();
    expect(buttons[0].classes()).not.toContain('is-loading');
  });
});

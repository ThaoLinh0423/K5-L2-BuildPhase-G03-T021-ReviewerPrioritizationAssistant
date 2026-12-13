<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue';
import { ElMessage } from 'element-plus';
import { useAgent } from '../store/agent';
import { translateAgentWarning } from '../services/agentWarnings';
import LunaBot from './LunaBot.vue';
import { downloadEvaluationReport } from '../services/agent';

const props = defineProps({
  sessionId: [Number, String],
  evaluation: Boolean,
  imageId: String,
  boxId: String,
  blind: Boolean,
  dirty: Boolean,
  busy: Boolean,
});
const emit = defineEmits(['accept', 'reject', 'preview', 'apply-plan', 'cancel-plan']);
const agent = useAgent();
const open = ref(false);
const unread = ref(false);
const launcher = ref(null);
const closeButton = ref(null);
const textarea = ref(null);
const scrollArea = ref(null);
const messages = ref(null);
const draft = ref('');
const planPercent = ref(20);
const planMinutes = ref('');
const planSeconds = ref('');
const planClass = ref('');
const planSort = ref('risk');
const planExcludeReviewed = ref(false);
const showPlan = ref(false);
const planNotice = ref('');

const sessionKey = computed(() => props.evaluation ? 'evaluation' : props.sessionId);
const isBlind = computed(() => !props.evaluation && props.blind);
const suggestions = computed(() => props.evaluation ? [
  'Duyệt 20% bắt được bao nhiêu lỗi?',
  'So sánh với các cách xếp hạng khác',
  'Kết quả audit thế nào?',
  'Tiến độ pilot tới đâu rồi?',
  'Soạn nháp báo cáo',
] : [
  'Giải thích rủi ro ảnh này',
  'Lập kế hoạch 30 phút, 15 giây/ảnh',
  'Tìm lỗi person MISSING',
  'Báo cáo tiến độ phiên',
]);
const classes = ['', 'person', 'rider', 'bike', 'motor', 'car', 'truck', 'bus', 'traffic light', 'traffic sign', 'train'];
const actionLabels = {
  ADD_BOX: 'Thêm hộp',
  REMOVE_BOX: 'Xóa hộp',
  CHANGE_CLASS: 'Đổi lớp',
  EDIT_BOX: 'Chỉnh tọa độ',
};
const statusLabels = {
  ok: 'Sẵn sàng',
  unavailable: 'Không khả dụng',
  disabled: 'Đang tắt',
  insufficient_evidence: 'Thiếu bằng chứng',
  rejected: 'Bị từ chối',
};
const launcherStatus = computed(() => (isBlind.value || !agent.health ? 'off' : agent.health.status === 'ok' ? 'ok' : 'warn'));
const healthClass = computed(() => `dot ${launcherStatus.value}`);
const resting = computed(() => isBlind.value || Boolean(agent.health && agent.health.status !== 'ok'));
const lunaMood = computed(() => (resting.value ? 'sleep' : agent.loading ? 'thinking' : unread.value ? 'happy' : 'idle'));
const bubbleText = computed(() => (resting.value ? 'Luna đang nghỉ' : agent.loading ? 'Đợi Luna nhé' : unread.value ? 'Luna đã trả lời!' : 'Hỏi Luna'));
const launcherLabel = 'Mở Luna, trợ lý chất lượng';
const mutationLocked = computed(() => Boolean(isBlind.value || props.busy || agent.mutating));

onMounted(() => agent.bind(sessionKey.value, { blind: isBlind.value }));
watch(() => [sessionKey.value, isBlind.value], ([value, blind]) => agent.bind(value, { blind }));
watch(open, async (value) => {
  if (!value) return;
  unread.value = false;
  await scrollMessages();
  if (!open.value) return;
  (textarea.value?.disabled ? closeButton.value : textarea.value)?.focus();
});
watch(() => ({ sessionId: sessionKey.value, boundSessionId: agent.sessionId, items: agent.messages.slice() }), (value, previous) => {
  if (value.sessionId !== previous.sessionId || value.boundSessionId !== previous.boundSessionId) {
    unread.value = false;
  } else if (!open.value && value.items.slice(previous.items.length).some((item) => item.role === 'assistant' || item.role === 'error')) {
    unread.value = true;
  }
  scrollMessages();
});
watch(() => agent.loading, async (value) => {
  if (!value) return;
  await scrollMessages();
  if (open.value && !isBlind.value) textarea.value?.focus();
});

async function scrollMessages() {
  await nextTick();
  if (!open.value || !scrollArea.value || !messages.value) return;
  scrollArea.value.scrollTop = Math.max(0, messages.value.offsetTop + messages.value.offsetHeight - scrollArea.value.clientHeight);
}

async function close() {
  open.value = false;
  await nextTick();
  launcher.value?.focus();
}

function widgetKeydown(event) {
  if (event.key === 'Escape') {
    event.preventDefault();
    close();
  }
}

function evidenceSummary(result) {
  if (!result || typeof result !== 'object') return [];
  const items = [];
  if (typeof result.risk_score === 'number') items.push(`Điểm rủi ro: ${result.risk_score.toFixed(3)}`);
  if (typeof result.safety_score === 'number') items.push(`Điểm an toàn: ${result.safety_score.toFixed(3)}`);
  if (typeof result.candidate_box_count === 'number') items.push(`Hộp ứng viên: ${result.candidate_box_count}`);
  if (typeof result.original_annotation_count === 'number') items.push(`Nhãn gốc: ${result.original_annotation_count}`);
  if (typeof result.selected_count === 'number') items.push(`Ảnh chọn: ${result.selected_count}`);
  if (typeof result.time_seconds === 'number') items.push(`Thời gian ước tính: ${result.time_seconds}s`);
  if (typeof result.reviewed_count === 'number') items.push(`Đã duyệt: ${result.reviewed_count}`);
  if (typeof result.confirmed_error_count === 'number') items.push(`Lỗi xác nhận: ${result.confirmed_error_count}`);
  return items;
}

function submit(textOverride) {
  const text = (typeof textOverride === 'string' ? textOverride : draft.value).trim();
  if (!text || agent.loading || isBlind.value) return;
  if (typeof textOverride !== 'string') draft.value = '';
  agent.send({ sessionId: sessionKey.value, message: text, imageId: props.evaluation ? undefined : props.imageId, boxId: props.evaluation ? undefined : props.boxId });
}

function keydown(event) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault();
    submit();
  }
}

function copyLast() {
  const last = [...agent.messages].reverse().find((item) => item.role === 'assistant');
  if (!last?.text) return;
  navigator.clipboard?.writeText(last.text).then(() => ElMessage.success('Đã sao chép')).catch(() => ElMessage.warning('Không sao chép được'));
}

async function previewPlan() {
  planNotice.value = '';
  const minutes = planMinutes.value === '' ? null : Number(planMinutes.value);
  const seconds = planSeconds.value === '' ? null : Number(planSeconds.value);
  if (minutes !== null && (!Number.isFinite(minutes) || minutes < 0.5)) {
    ElMessage.warning('Số phút phải từ 0.5 trở lên hoặc để trống.');
    return;
  }
  if (seconds !== null && (!Number.isFinite(seconds) || seconds <= 0)) {
    ElMessage.warning('Số giây mỗi ảnh phải lớn hơn 0 hoặc để trống.');
    return;
  }
  const payload = {
    sort_by: planSort.value,
    exclude_reviewed: planExcludeReviewed.value,
  };
  if (minutes !== null) payload.budget_minutes = minutes;
  else payload.percent = planPercent.value;
  if (seconds !== null) payload.seconds_per_image = seconds;
  if (planClass.value) payload.class_name = planClass.value;
  try {
    const data = await agent.previewPlan(props.sessionId, payload);
    showPlan.value = true;
    if (data?.status === 'insufficient_evidence') {
      planNotice.value = data.warnings?.[0] || 'Thiếu dữ liệu thời gian duyệt; hãy nhập số giây/ảnh.';
    }
  } catch (error) {
    ElMessage.error(error?.response?.data?.message || error.message);
  }
}

function approve(proposal) {
  if (mutationLocked.value) return;
  if (props.dirty) {
    ElMessage.warning('Lưu hoặc bỏ thay đổi chỉnh sửa trước khi chấp nhận đề xuất.');
    return;
  }
  emit('accept', proposal);
}

async function sendFeedback(item, helpful) {
  try {
    await agent.feedback(helpful, '', item.request_id);
    ElMessage.success('Đã ghi nhận phản hồi.');
  } catch (error) {
    ElMessage.error(error?.response?.data?.message || error.message);
  }
}
</script>

<template>
  <div class="agent-widget">
    <section v-show="open" id="agent-panel" class="agent-panel" role="dialog" aria-label="Trợ lý chất lượng" tabindex="-1" @keydown.stop="widgetKeydown">
      <header class="agent-head">
        <div class="agent-title">
          <LunaBot class="header-luna" variant="head" :mood="lunaMood" />
          <div class="agent-name">
            <strong>Trợ lý Luna</strong>
            <span :class="healthClass"></span>
          </div>
        </div>
        <div class="head-actions">
          <button type="button" title="Sao chép câu trả lời gần nhất" @click="copyLast">Sao chép</button>
          <button type="button" title="Xóa hội thoại" @click="agent.clear()">Xóa</button>
          <button ref="closeButton" type="button" aria-label="Đóng" title="Đóng" @click="close">×</button>
        </div>
      </header>

      <div ref="scrollArea" class="agent-body">
        <LunaBot v-if="isBlind" class="blind-luna" mood="sleep" />
        <p v-if="isBlind" class="notice">
          Phiên tuần tự mù: trợ lý bị vô hiệu hóa để không lộ tín hiệu AI.
        </p>
        <p v-else-if="agent.health?.status !== 'ok'" class="notice">
          Trợ lý chưa sẵn sàng. Bạn vẫn có thể duyệt thủ công bình thường.
        </p>
        <p v-else-if="agent.health?.mode !== 'hermes'" class="notice subtle">
          Chế độ fallback: công cụ xác định qua HTTP cục bộ, chưa bật Hermes trực tuyến.
        </p>

        <div v-if="!isBlind && !agent.messages.length" class="luna-greeting">
          <LunaBot class="greeting-luna" :mood="lunaMood" greeting />
          <strong>Xin chào, Luna đây!</strong>
          <p>{{ evaluation ? 'Luna hỗ trợ đánh giá TV5, audit, pilot và báo cáo.' : 'Luna có thể giúp gì với ảnh này?' }}</p>
        </div>

        <div v-if="!isBlind" class="suggestions">
          <button
            v-for="suggestion in suggestions"
            :key="suggestion"
            type="button"
            class="chip"
            :disabled="agent.loading"
            @click="submit(suggestion)"
          >
            {{ suggestion }}
          </button>
        </div>

        <div ref="messages" class="messages" aria-live="polite">
          <article v-for="(item, index) in agent.messages" :key="`${item.at}-${index}`" :class="['message', item.role]">
            <div class="meta">
              <LunaBot v-if="item.role === 'assistant'" class="message-luna" variant="head" still />
              <span>{{ item.role === 'user' ? 'Bạn' : item.role === 'assistant' ? 'Luna' : 'Lỗi' }}</span>
              <span v-if="item.status && item.status !== 'ok'" class="badge">{{ statusLabels[item.status] || item.status }}</span>
            </div>
            <p class="text">{{ item.text }}</p>
            <button v-if="item.result?.report_markdown" type="button" @click="downloadEvaluationReport(item.result)">Tải nháp báo cáo</button>
            <p v-if="item.context?.image_id" class="context">
              Ảnh {{ item.context.image_id }}<span v-if="item.context.box_id"> · hộp {{ item.context.box_id }}</span>
            </p>
            <details v-if="evidenceSummary(item.result).length || item.warnings?.length || item.traces?.length" class="answer-details">
              <summary>Xem căn cứ</summary>
              <ul v-if="evidenceSummary(item.result).length" class="evidence">
                <li v-for="(entry, i) in evidenceSummary(item.result)" :key="i">{{ entry }}</li>
              </ul>
              <ul v-if="item.warnings?.length" class="warnings">
                <li v-for="(warning, i) in item.warnings" :key="i">{{ translateAgentWarning(warning) }}</li>
              </ul>
              <p v-if="item.mode" class="answer-mode">Chế độ: {{ item.mode === 'hermes' ? 'Hermes' : item.mode === 'fallback' ? 'Fallback' : item.mode }}</p>
              <ul v-if="item.traces?.length" class="traces">
                <li v-for="(trace, i) in item.traces" :key="i">{{ trace.tool }} · {{ trace.status }} · {{ trace.latency_ms }} ms</li>
              </ul>
            </details>
            <div v-if="item.role === 'assistant' && item.request_id" class="feedback-row">
              <button type="button" @click="sendFeedback(item, true)">Hữu ích</button>
              <button type="button" @click="sendFeedback(item, false)">Chưa hữu ích</button>
            </div>
            <div v-if="!evaluation && item.proposals?.length" class="proposal-list">
              <article v-for="proposal in item.proposals" :key="proposal.id" class="proposal">
                <strong>{{ actionLabels[proposal.action] || proposal.action }}</strong>
                <small>Ảnh {{ proposal.image_id }} · Hộp {{ proposal.box_id }} · {{ proposal.status }}</small>
                <div class="proposal-actions">
                  <button type="button" :disabled="isBlind" @click="emit('preview', proposal)">Xem trên ảnh</button>
                  <button type="button" :disabled="mutationLocked || dirty || proposal.status !== 'PENDING'" @click="approve(proposal)">Chấp nhận</button>
                  <button type="button" :disabled="mutationLocked || proposal.status !== 'PENDING'" @click="emit('reject', proposal)">Từ chối</button>
                </div>
              </article>
            </div>
          </article>
          <p v-if="agent.loading" class="loading"><LunaBot class="message-luna" variant="head" mood="thinking" /><span>Đợi Luna nhé…<small class="loading-hint">Bạn có thể đóng khung chat để làm việc khác.</small></span></p>
          <p v-if="agent.error" class="error">
            {{ agent.error }}
            <button type="button" :disabled="agent.loading" @click="agent.retry()">Thử lại</button>
          </p>
        </div>

        <div v-if="!evaluation" class="plan">
          <button class="plan-toggle" type="button" @click="showPlan = !showPlan">Kế hoạch ngân sách</button>
          <div v-if="showPlan" class="plan-form">
            <label>Phần trăm <input v-model.number="planPercent" type="number" min="5" max="50" :disabled="planMinutes !== ''" /></label>
            <label>Phút (tùy chọn) <input v-model="planMinutes" type="number" min="0.5" step="0.5" placeholder="VD: 30" /></label>
            <label>Giây/ảnh <input v-model="planSeconds" type="number" min="0.1" step="0.1" placeholder="Không mặc định" /></label>
            <label>
              Lớp
              <select v-model="planClass">
                <option v-for="cls in classes" :key="cls" :value="cls">{{ cls || 'Tất cả' }}</option>
              </select>
            </label>
            <label>
              Sắp xếp
              <select v-model="planSort">
                <option value="risk">Risk</option>
                <option value="safety">Safety</option>
              </select>
            </label>
            <label class="inline-check">
              <input v-model="planExcludeReviewed" type="checkbox" /> Bỏ qua ảnh đã duyệt
            </label>
            <button type="button" :disabled="agent.planLoading || isBlind" @click="previewPlan">Xem trước</button>
          </div>
          <p v-if="planNotice" class="notice">{{ planNotice }}</p>
          <article v-for="plan in agent.plans" :key="plan.id" class="plan-card">
            <strong>Kế hoạch #{{ plan.id }} · {{ plan.percent }}%</strong>
            <small>{{ plan.image_ids?.length || 0 }} ảnh · {{ plan.status }}</small>
            <div class="proposal-actions">
              <button type="button" :disabled="plan.status !== 'PENDING' || dirty || mutationLocked" @click="emit('apply-plan', plan)">Áp dụng</button>
              <button type="button" :disabled="mutationLocked || (plan.status !== 'PENDING' && plan.status !== 'APPLIED')" @click="emit('cancel-plan', plan)">Hủy</button>
            </div>
          </article>
        </div>
      </div>

      <div class="compose">
        <textarea
          v-model="draft"
          rows="3"
          maxlength="4000"
          placeholder="Hỏi về ảnh, ngân sách theo phút, lỗi nghi vấn hoặc tiến độ…"
          :disabled="isBlind"
          ref="textarea"
          @keydown="keydown"
        ></textarea>
        <div class="compose-actions">
          <small>{{ draft.length }}/4000</small>
          <button class="send" type="button" :disabled="isBlind || agent.loading || !draft.trim()" @click="submit()">Gửi</button>
        </div>
      </div>
    </section>
    <button
      v-show="!open"
      ref="launcher"
      type="button"
      class="agent-launcher"
      :class="{ pending: agent.loading && !open }"
      :aria-label="launcherLabel"
      :aria-expanded="open"
      aria-controls="agent-panel"
      :title="launcherLabel"
      @click="open = true"
      @keydown.enter.stop
      @keydown.space.stop
    >
      <span class="launcher-bubble"><span>{{ bubbleText }}</span></span>
      <LunaBot class="launcher-luna" :mood="lunaMood" performing />
      <span :class="['launcher-dot', launcherStatus]" aria-hidden="true"></span>
      <span v-if="unread" class="agent-unread" role="status" aria-label="Tin nhắn chưa đọc"></span>
    </button>
  </div>
</template>

<style scoped>
.agent-panel { position: fixed; right: 20px; bottom: 20px; z-index: 1000; width: 380px; max-width: calc(100vw - 40px); height: min(660px, calc(100vh - 138px)); display: flex; flex-direction: column; border: 1px solid #dce5ed; border-radius: 12px; background: #f7fafc; box-shadow: 0 12px 36px #172b4233; overflow: hidden; }
.agent-panel:focus { outline: none; }
.agent-head { display: flex; flex-shrink: 0; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; padding: 8px 10px; background: linear-gradient(100deg, #7cdecf, #bdecb5); border-bottom: 1px solid #dce5ed; }
.agent-title { display: flex; align-items: center; gap: 6px; color: #063b46; }
.agent-title .header-luna { width: 38px; height: 40px; }
.agent-name { display: flex; align-items: center; gap: 3px; }
.agent-title .dot { width: 6px; height: 6px; }
.head-actions { display: flex; gap: 4px; }
.head-actions button, .proposal-actions button, .plan-form button, .compose-actions button, .error button, .feedback-row button, .chip { border: 1px solid #c7d6e3; background: #fff; border-radius: 5px; padding: 3px 7px; cursor: pointer; color: #172b42; font-size: 11px; }
.chip:hover { border-color: #087f8c; color: #087f8c; }
button:disabled { opacity: .55; cursor: not-allowed; }
.dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
.dot.ok { background: #16835d; }
.dot.warn { background: #d97706; }
.dot.off { background: #94a3b8; }
.agent-body { position: relative; flex: 1; min-height: 0; padding: 8px 10px 10px; overflow: auto; }
.agent-launcher { position: fixed; right: 20px; bottom: 12px; z-index: 1000; height: 104px; max-width: calc(100vw - 40px); display: flex; align-items: center; gap: 3px; padding: 0; border: 0; border-radius: 14px; background: transparent; cursor: pointer; }
.agent-launcher .launcher-luna { height: 104px; width: 59px; flex-shrink: 0; }
.launcher-bubble { position: relative; align-self: flex-start; margin-top: 10px; padding: 16px 17px; border: 1px solid #c6eee3; border-radius: 40px; background: linear-gradient(110deg, #cef6ec, #eaf8ef); box-shadow: inset 0 1px 1px #ffffffa6; }
.launcher-bubble::before { content: ''; position: absolute; top: 6px; left: 20px; width: 27px; height: 4px; border-radius: 50%; background: #fff; box-shadow: 34px 0 0 -1px #ffffffd9; }
.launcher-bubble::after { content: ''; position: absolute; bottom: -13px; right: 8px; width: 23px; height: 24px; border-radius: 0 0 0 100%; background: #e2f8ed; transform: skewX(24deg); box-shadow: inset -3px 0 #ffffffb3; }
.launcher-bubble > span { position: relative; z-index: 1; display: block; color: #087f8c; background: linear-gradient(100deg, #087fa8, #16835d); background-clip: text; -webkit-background-clip: text; -webkit-text-fill-color: transparent; font: 900 15px/1.25 ui-rounded, 'Segoe UI', system-ui, sans-serif; white-space: nowrap; }
.agent-widget button:focus-visible, .compose textarea:focus-visible { outline: 3px solid #087f8c; outline-offset: 3px; }
.agent-launcher:focus-visible { outline-color: #063b46; }
.launcher-dot, .agent-unread { position: absolute; width: 11px; height: 11px; border: 2px solid #fff; border-radius: 50%; }
.launcher-dot { right: 3px; bottom: 3px; }
.launcher-dot.ok { background: #16835d; }
.launcher-dot.warn { background: #d97706; }
.launcher-dot.off { background: #94a3b8; }
.agent-unread { top: 12px; right: -5px; background: #dc2626; }
.agent-launcher.pending .launcher-bubble { border-color: #78cfc9; }
.luna-greeting { display: flex; flex-direction: column; align-items: center; margin: 10px 0 14px; color: #063b46; }
.luna-greeting .greeting-luna, .agent-body .blind-luna { height: 110px; width: 62px; margin: 0 auto; }
.luna-greeting strong { font-size: 14px; }
.luna-greeting p { margin: 5px 0 0; font-size: 12px; }
.meta .message-luna, .loading .message-luna { width: 23px; height: 24px; flex-shrink: 0; }
.notice { font-size: 12px; color: #7c4d03; background: #fff6df; border: 1px solid #efd99c; padding: 6px; border-radius: 6px; margin: 0 0 6px; }
.notice.subtle { color: #475569; background: #eef4f8; border-color: #dce5ed; }
.suggestions { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 8px; }
.messages { display: flex; flex-direction: column; gap: 8px; margin: 8px 0; }
.message { border-radius: 7px; padding: 7px 8px; background: #fff; border: 1px solid #dce5ed; }
.message.user { background: #e3f3fa; border-color: #b7dfef; }
.message.error { background: #fff1ef; border-color: #fecaca; }
.meta { display: flex; gap: 5px; align-items: center; font-size: 11px; color: #6c8196; }
.badge { background: #e1f3f7; border-radius: 999px; padding: 1px 6px; color: #086985; }
.text { margin: 5px 0; white-space: pre-wrap; line-height: 1.45; font-size: 13px; color: #172b42; }
.context { margin: 2px 0; font-size: 11px; color: #6c8196; }
.evidence { margin: 4px 0; padding-left: 16px; font-size: 11px; color: #086985; }
.warnings { margin: 4px 0; padding-left: 16px; font-size: 11px; color: #92400e; }
.answer-details { margin: 6px 0; font-size: 11px; color: #475569; }
.answer-details summary { color: #6c8196; font-size: 11px; cursor: pointer; }
.answer-mode { margin: 4px 0; }
.traces { margin: 4px 0; padding-left: 16px; font-size: 11px; color: #475569; }
.feedback-row { display: flex; gap: 4px; margin-top: 5px; }
.proposal-list { display: flex; flex-direction: column; gap: 6px; margin-top: 6px; }
.proposal, .plan-card { border: 1px dashed #087f8c; background: #f2f9fc; border-radius: 6px; padding: 6px; display: flex; flex-direction: column; gap: 3px; font-size: 12px; }
.proposal-actions { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 3px; }
.loading { display: flex; align-items: center; gap: 5px; font-size: 12px; color: #475569; }
.loading-hint { display: block; margin-top: 3px; font-size: 11px; color: #6c8196; }
.error { font-size: 12px; color: #b42318; display: flex; gap: 6px; align-items: center; }
.compose { flex-shrink: 0; border-top: 1px solid #dce5ed; padding: 8px 10px 10px; }
.compose textarea { width: 100%; box-sizing: border-box; resize: none; border: 1px solid #cbd5e1; border-radius: 6px; padding: 6px; font: inherit; font-size: 12px; }
.compose-actions { display: flex; justify-content: space-between; align-items: center; margin-top: 4px; }
.send { background: #087f8c !important; color: #fff !important; border-color: #087f8c !important; }
.plan { border-top: 1px solid #dce5ed; margin-top: 8px; padding-top: 8px; display: flex; flex-direction: column; gap: 6px; }
.plan-toggle { text-align: left; border: 0; background: transparent; color: #087f8c; cursor: pointer; font-weight: 600; font-size: 12px; }
.plan-form { display: flex; flex-wrap: wrap; gap: 5px; align-items: end; font-size: 11px; }
.plan-form label { display: flex; flex-direction: column; gap: 2px; }
.plan-form input, .plan-form select { width: 92px; border: 1px solid #cbd5e1; border-radius: 5px; padding: 3px 5px; font-size: 11px; }
.plan-form .inline-check { flex-direction: row; align-items: center; gap: 4px; width: 100%; }
.plan-form .inline-check input { width: auto; }
</style>

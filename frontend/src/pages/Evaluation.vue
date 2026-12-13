<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue';
import * as echarts from 'echarts';
import AgentPanel from '../components/AgentPanel.vue';
import { evaluationOverview, evaluationReport, downloadEvaluationReport } from '../services/agent';
import { message } from '../services/api';

const keys = ['overview', 'recall', 'error_types', 'economics', 'audit', 'pilot'];
const parts = reactive(Object.fromEntries(keys.map(key => [key, { loading: true, data: null, error: '' }])));
const chart = ref(null);
const reportLoading = ref(false);
const reportError = ref('');
let instance;
let disposed = false;
const fmt = value => typeof value === 'number' ? value.toLocaleString('vi-VN', { maximumFractionDigits: 2 }) : 'Chưa có dữ liệu';
const fmtFixed = value => typeof value === 'number' ? value.toLocaleString('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : 'Chưa có dữ liệu';
const auditRankNote = 'Thứ hạng ảnh được tính trên nhãn đã cài lỗi nên tỷ lệ bắt lỗi thật tính từ thứ hạng này bị lệch.';
const risk20 = computed(() => parts.overview.data?.methods?.risk?.event_level?.find(r => r.budget_percent === 20));
const riskImage20 = computed(() => parts.overview.data?.methods?.risk?.image_level?.find(r => r.budget_percent === 20));
const realAudit = computed(() => parts.audit.data?.real_error_metrics);
const auditRows = computed(() => [
  { name: 'Recall ảnh @20%', planted: parts.overview.data?.image_recall20_pct, real: realAudit.value?.horvitz_thompson_image_recall.k_20 * 100, percent: true },
  { name: 'Lift ảnh @20%', planted: riskImage20.value?.lift, real: realAudit.value?.horvitz_thompson_image_lift.k_20, percent: false },
  { name: 'Recall sự kiện @20%', planted: risk20.value?.recall_pct, real: realAudit.value?.horvitz_thompson_event_recall.k_20 * 100, percent: true },
]);
const econ20 = computed(() => parts.economics.data?.table?.find(r => r.budget_percent === 20));
const methodNames = { risk: 'Chế độ chuẩn', safety: 'Chế độ an toàn', baseline3: 'Độ tin cậy một mô hình', baseline2: 'Độ phức tạp cảnh', random: 'Ngẫu nhiên' };
const modeNames = { SEQUENTIAL: 'Tuần tự', PRIORITY: 'Ưu tiên' };
const steps = {
  start_reviews: 'TV5 và TV1 bắt đầu hai lượt audit độc lập trên nhãn gốc BDD100K.',
  finish_reviews: 'Hoàn thành đủ 250 dòng hợp lệ cho cả hai reviewer, không trao đổi khi chấm.',
  fix_invalid_rows: 'Sửa các dòng không hợp lệ trước khi phân tích.',
  resolve_disagreements: 'Giải quyết bất đồng rồi điền bảng chốt chung.',
  finish_consensus: 'Điền đủ 250 dòng hợp lệ trong bảng chốt chung.',
  complete: 'Audit và đồng thuận đã hoàn tất.',
};
const issues = {
  missing_image_id: 'Thiếu ảnh trong mẫu', duplicate_image_id: 'Ảnh bị lặp', image_not_in_sample: 'Ảnh ngoài mẫu',
  invalid_blind_order: 'Sai thứ tự mù', invalid_has_real_error: 'Cột có lỗi chưa hợp lệ', invalid_primary_error_type: 'Loại lỗi chính chưa hợp lệ',
  invalid_error_count: 'Số lỗi chưa hợp lệ', invalid_all_error_types: 'Danh sách loại lỗi chưa hợp lệ', invalid_has_critical_error: 'Cột lỗi nguy hiểm chưa hợp lệ',
};
const reasons = {
  independent_audit_in_progress: 'Kappa đang ẩn để giữ hai lượt chấm độc lập. Cần đủ 250 dòng hợp lệ của cả TV5 và TV1.',
  consensus_incomplete: 'Chờ đủ 250 dòng đồng thuận hợp lệ.',
  pilot_logs_pending: 'Chờ sáu tệp log pilot có thể đọc được.',
  logs_contain_other_images: 'Log chứa ảnh ngoài batch. Hãy xuất lại đúng phạm vi trước khi phân tích.',
  duplicate_session_id: 'Mã phiên bị trùng giữa các tệp. Hãy kiểm tra lại sáu phiên.',
  unsupported_format: 'CSV sai dấu phân cách; hãy lưu bằng dấu phẩy, có thể dùng UTF-8 BOM.',
  missing_columns: 'CSV thiếu cột bắt buộc.',
  unreadable_file: 'Không đọc được CSV; hãy kiểm tra định dạng và quyền đọc.',
  audit_file_missing: 'Chưa có tệp chấm.',
  pilot_path_outside_results: 'Đường dẫn log phải nằm trong results/pilot_logs.',
  invalid_pilot_manifest: 'Danh sách log chưa khớp thiết kế sáu phiên.',
  pilot_assignment_missing: 'Chưa có thiết kế pilot. Cần bổ sung pilot_assignment.json.',
  audit_sample_missing: 'Chưa có mẫu audit. Cần bổ sung audit_sample_250.json.',
  test_summary_missing: 'Chưa có bản tổng hợp test. Cần bổ sung test_evaluation_summary.json.',
  evaluation_dependencies_missing: 'Thiếu thư viện đánh giá. Cài lại phụ thuộc Python của agent.',
};
const reason = code => reasons[code] || 'Chưa lấy được dữ liệu hợp lệ. Kiểm tra tệp kết quả và thử lại.';
const recallRows = computed(() => Object.entries(parts.recall.data?.methods || {}).flatMap(([key, method]) => method.event_level.map(row => ({ method: methodNames[key], ...row }))));

async function load(only) {
  const targets = only ? [only] : keys;
  targets.forEach(key => { parts[key].loading = true; parts[key].error = ''; });
  try {
    const response = await evaluationOverview();
    if (disposed) return;
    for (const key of targets) {
      const data = response[key];
      parts[key].data = data?.status === 'ok' ? data : null;
      parts[key].error = data?.status === 'ok' ? '' : reason(data?.code);
    }
  } catch (error) {
    if (!disposed) targets.forEach(key => { parts[key].error = message(error); });
  } finally {
    if (!disposed) {
      targets.forEach(key => { parts[key].loading = false; });
      await nextTick();
      draw();
    }
  }
}

function draw() {
  if (disposed || !chart.value || !parts.recall.data) return;
  instance ||= echarts.init(chart.value);
  const colors = { risk: '#257de0', baseline3: '#f47230', baseline2: '#00b894', random: '#94a3b8' };
  instance.setOption({
    textStyle: { color: '#30475e', fontFamily: 'inherit' },
    tooltip: { trigger: 'axis', valueFormatter: value => `${fmt(value)}%` },
    legend: { bottom: 0, textStyle: { color: '#30475e' } },
    grid: { left: 52, right: 24, top: 32, bottom: 75 },
    xAxis: { type: 'value', name: 'Ngân sách (%)', min: 0, max: 100, nameLocation: 'middle', nameGap: 28, axisLabel: { formatter: '{value}%' }, splitLine: { lineStyle: { color: '#edf2f6' } } },
    yAxis: { type: 'value', name: 'Recall sự kiện (%)', min: 0, max: 100, axisLabel: { formatter: '{value}%' }, splitLine: { lineStyle: { color: '#edf2f6' } } },
    series: Object.keys(colors).map(key => ({
      name: methodNames[key], type: 'line', symbol: 'circle', symbolSize: 8,
      lineStyle: { width: 2, color: colors[key], type: key === 'random' ? 'dashed' : 'solid' },
      itemStyle: { color: colors[key] },
      data: [[0, 0], ...parts.recall.data.methods[key].event_level.map(r => [r.budget_percent, r.recall_pct]), [100, 100]],
    })),
  });
}

async function report() {
  if (reportLoading.value) return;
  reportLoading.value = true;
  reportError.value = '';
  try {
    const result = await evaluationReport();
    if (!result.report_markdown) throw new Error(reason(result.code));
    downloadEvaluationReport(result);
  } catch (error) {
    reportError.value = message(error);
  } finally {
    reportLoading.value = false;
  }
}

function resize() { instance?.resize(); }
onMounted(() => { load(); window.addEventListener('resize', resize); });
onBeforeUnmount(() => { disposed = true; window.removeEventListener('resize', resize); instance?.dispose(); });
</script>

<template>
  <main class="page evaluation">
    <div class="evaluation-head">
      <div><div class="eyebrow">TV5 · CHẤT LƯỢNG GÁN NHÃN</div><h1>Đánh giá</h1><p>Recall, an toàn, giờ công, audit và pilot.</p></div>
      <div class="evaluation-actions">
        <button :disabled="keys.some(key => parts[key].loading)" @click="load()">Cập nhật dữ liệu</button>
        <button class="primary" :disabled="reportLoading" @click="report">{{ reportLoading ? 'Đang soạn…' : 'Tải nháp báo cáo' }}</button>
      </div>
    </div>
    <p v-if="reportError" role="alert">{{ reportError }} <button @click="report">Thử tải lại</button></p>
    <p class="evaluation-notice">Các số đo ở đầu trang dựa trên <strong>lỗi cài — giới hạn trên</strong>, không phải tỷ lệ bắt lỗi thật. Kết quả audit được trình bày riêng bên dưới.</p>
    <div class="metrics evaluation-tiles">
      <section><small>Recall@20% sự kiện · lỗi cài</small><h2>{{ fmt(risk20?.recall_pct) }}{{ risk20 ? '%' : '' }}</h2></section>
      <section><small>Lift@20% · lỗi cài</small><h2>{{ fmt(risk20?.lift) }}{{ risk20 ? '×' : '' }}</h2></section>
      <section><small>Thời gian tiết kiệm ở 20%</small><h2>{{ fmt(econ20?.time_saved_pct) }}{{ econ20 ? '%' : '' }}</h2></section>
      <section><small>Lỗi còn sót ở 20% · sự kiện</small><h2>{{ fmt(econ20?.missed_errors_pct) }}{{ econ20 ? '%' : '' }}</h2></section>
    </div>
    <p v-if="parts.overview.loading">Đang tải số đo tổng quan…</p>
    <p v-else-if="parts.overview.error" role="alert">{{ parts.overview.error }} <button @click="load('overview')">Thử lại tổng quan</button></p>

    <section class="panel">
      <h2>Bốn đường Recall sự kiện trên lỗi cài</h2>
      <p v-if="parts.recall.loading">Đang tải Recall…</p>
      <p v-else-if="parts.recall.error" role="alert">{{ parts.recall.error }} <button @click="load('recall')">Thử lại Recall</button></p>
      <div ref="chart" class="recall-chart" role="img" aria-label="Recall sự kiện theo ngân sách, bốn phương pháp" />
      <div v-if="parts.recall.data" class="table-scroll">
        <table><thead><tr><th>Phương pháp</th><th>Ngân sách</th><th>Recall sự kiện</th><th>Lift</th></tr></thead><tbody>
          <tr v-for="row in recallRows" :key="`${row.method}-${row.budget_percent}`"><td>{{ row.method }}</td><td>{{ row.budget_percent }}%</td><td>{{ fmt(row.recall_pct) }}%</td><td>{{ fmt(row.lift) }}×</td></tr>
        </tbody></table>
      </div>
      <p v-if="parts.overview.data">Recall ảnh @20%: {{ fmt(parts.overview.data.image_recall20_pct) }}%. Phương pháp đối chiếu tốt nhất @20% sự kiện: {{ methodNames[parts.overview.data.best_baseline20.method] }}, {{ fmt(parts.overview.data.best_baseline20.recall_pct) }}%; chênh lệch {{ fmt(parts.overview.data.baseline_gap_points) }} điểm phần trăm.</p>
      <p>Recall sự kiện và Recall ảnh có mẫu số khác nhau. Đường ngẫu nhiên là mốc tham chiếu.</p>
    </section>

    <section class="panel">
      <h2>Theo loại lỗi cài</h2>
      <p v-if="parts.error_types.loading">Đang tải loại lỗi…</p>
      <p v-else-if="parts.error_types.error" role="alert">{{ parts.error_types.error }} <button @click="load('error_types')">Thử lại loại lỗi</button></p>
      <div v-else class="table-scroll"><table><thead><tr><th>Loại</th><th>Số sự kiện</th><th>Chế độ chuẩn @20%</th><th>Chế độ an toàn @20%</th><th>Độ tin cậy một mô hình @20%</th></tr></thead><tbody>
        <tr v-for="(row, name) in parts.error_types.data?.error_types" :key="name"><td>{{ name }}</td><td>{{ row.count }}</td><td>{{ fmt(row.risk_r20_pct) }}%</td><td>{{ fmt(row.safety_r20_pct) }}%</td><td>{{ fmt(row.baseline3_r20_pct) }}%</td></tr>
      </tbody></table></div>
    </section>

    <section v-if="parts.overview.data" class="panel">
      <h2>An toàn và giải thích · lỗi cài</h2>
      <div class="table-scroll"><table><thead><tr><th>Chế độ</th><th>Recall person/rider @20%</th><th>Hạng trung vị</th><th>Recall ở gần @20%</th></tr></thead><tbody>
        <tr v-for="mode in ['risk', 'safety']" :key="mode"><td>{{ methodNames[mode] }}</td><td>{{ fmt(parts.overview.data.safety[mode].critical_recall_pct['20']) }}%</td><td>{{ fmt(parts.overview.data.safety[mode].critical_ranks.median) }}</td><td>{{ fmt(parts.overview.data.safety[mode].near_critical_recall_pct['20']) }}%</td></tr>
      </tbody></table></div>
      <p>Nhóm person/rider: n={{ parts.overview.data.safety.risk.critical_ranks.count }}. Nhóm ở gần: n={{ parts.overview.data.safety.risk.near_critical_ranks.count }}, quá nhỏ để khái quát.</p>
      <p>Độ chính xác giải thích: {{ fmt(parts.overview.data.explanation.precision_pct) }}%. Độ chính xác hộp: {{ fmt(parts.overview.data.explanation.box_precision_pct) }}%.</p>
    </section>

    <section class="panel">
      <h2>Kinh tế: giờ công và lỗi còn sót</h2>
      <p>Giả định báo cáo TV5: 6.655 ảnh, tỷ lệ lỗi 15%, 10 giây/ảnh sạch, 30 giây/ảnh lỗi. Recall sự kiện trên lỗi cài áp dụng cho toàn hàng đợi test, không phải phạm vi một reviewer. Chưa tự dùng thời lượng pilot.</p>
      <p v-if="parts.economics.loading">Đang tính giờ công…</p>
      <p v-else-if="parts.economics.error" role="alert">{{ parts.economics.error }} <button @click="load('economics')">Thử lại kinh tế</button></p>
      <div v-else class="table-scroll"><table><thead><tr><th>Ngân sách</th><th>Giờ chọn</th><th>Giờ toàn bộ</th><th>Tiết kiệm</th><th>Lỗi còn sót</th></tr></thead><tbody>
        <tr v-for="row in parts.economics.data?.table" :key="row.budget_percent"><td>{{ row.budget_percent }}%</td><td>{{ fmt(row.hours_selected) }}</td><td>{{ fmt(row.hours_full) }}</td><td>{{ fmt(row.time_saved_pct) }}%</td><td>{{ fmt(row.missed_errors_pct) }}%</td></tr>
      </tbody></table></div>
    </section>

    <div class="evidence-cards">
      <section class="panel">
        <h2>Audit lỗi thật · 250 ảnh</h2>
        <button :disabled="parts.audit.loading" @click="load('audit')">Cập nhật audit</button>
        <p v-if="parts.audit.loading">Đang tải audit…</p>
        <p v-else-if="parts.audit.error" role="alert">{{ parts.audit.error }} <button @click="load('audit')">Thử lại audit</button></p>
        <template v-else-if="parts.audit.data">
          <p>Mẫu phân tầng, seed {{ parts.audit.data.sample.seed }}; nhãn gốc BDD100K.</p>
          <div v-for="(sheet, name) in parts.audit.data.sheets" :key="name" class="audit-sheet">
            <p v-if="name === 'consensus' && !sheet.exists" class="consensus-pending">Chưa có bảng chốt chung</p>
            <template v-else>
              <strong>{{ name === 'consensus' ? 'Bảng chốt chung' : name.toUpperCase() }}: {{ sheet.completed }}/{{ sheet.total_expected }}</strong>
              <progress :value="sheet.completed" :max="sheet.total_expected" :aria-label="`Tiến độ ${name}`" />
              <p v-if="sheet.error_images !== undefined" class="audit-counts">{{ sheet.error_images }}{{ name === 'consensus' ? '/' + sheet.total_expected : '' }} ảnh có lỗi / {{ sheet.error_total }} lỗi</p>
              <p v-if="sheet.code">{{ reason(sheet.code) }}</p>
              <p v-if="sheet.invalid_count">{{ sheet.invalid_count }} vấn đề cần sửa (hiển thị tối đa 30).</p>
              <ul v-if="sheet.invalid_rows.length"><li v-for="(row, index) in sheet.invalid_rows" :key="index">Dòng mù {{ row.blind_order ?? '?' }}: {{ issues[row.issue_code] || 'Dòng không hợp lệ' }}</li></ul>
            </template>
          </div>
          <div class="audit-agreement">
            <p v-if="parts.audit.data.agreement">Kappa nhị phân: {{ fmtFixed(parts.audit.data.agreement.binary_cohen_kappa) }}; loại lỗi: {{ fmtFixed(parts.audit.data.agreement.primary_type_cohen_kappa) }}. Đồng thuận: {{ fmtFixed(parts.audit.data.agreement.binary_agreement_pct) }}%. Bất đồng: {{ parts.audit.data.agreement.num_disagreements }} ảnh.</p>
            <p v-else>{{ reason(parts.audit.data.agreement_blocked_reason) }}</p>
            <p v-if="parts.audit.data.agreement" class="audit-sheet-note">Kết quả từ hai phiếu TV5 và TV1 nhóm đã chốt.</p>
            <p>{{ auditRankNote }}</p>
          </div>
          <p>{{ steps[parts.audit.data.next_step] }}</p>
          <p v-if="!parts.audit.data.real_error_metrics">{{ parts.audit.data.agreement ? 'Tỷ lệ bắt lỗi thật chưa có vì chưa có bảng chốt chung đầy đủ; không ước lượng chỉ số này.' : 'Tỷ lệ bắt lỗi thật còn chờ hai lượt chấm hợp lệ và bảng chốt chung đầy đủ.' }}</p>
          <p v-if="realAudit" class="audit-kpi">KPI ảnh @20% (Recall ≥ 40,00%, Lift ≥ 2,00): <strong>{{ realAudit.kpi_real_recall20_ge_40pct && realAudit.kpi_real_lift20_ge_2x ? 'Đạt' : 'Chưa đạt' }}</strong>. Recall ảnh: {{ realAudit.kpi_real_recall20_ge_40pct ? 'đạt' : 'chưa đạt' }}; Lift ảnh: {{ realAudit.kpi_real_lift20_ge_2x ? 'đạt' : 'chưa đạt' }}. Recall sự kiện không dùng để đánh giá KPI ảnh.</p>
          <table class="audit-comparison"><thead><tr><th>Chỉ số</th><th>Lỗi cài</th><th>Lỗi thật (HT)</th></tr></thead><tbody><tr v-for="row in auditRows" :key="row.name"><td>{{ row.name }}</td><td>{{ Number.isFinite(row.planted) ? fmtFixed(row.planted) + (row.percent ? '%' : '') : 'Chưa có dữ liệu' }}</td><td>{{ Number.isFinite(row.real) ? fmtFixed(row.real) + (row.percent ? '%' : '') : 'Chưa có dữ liệu' }}</td></tr></tbody></table>
        </template>
      </section>

      <section class="panel">
        <h2>Pilot bấm giờ · quan sát ban đầu</h2>
        <button :disabled="parts.pilot.loading" @click="load('pilot')">Cập nhật pilot</button>
        <p>Tắt Luna trong pilot. Thiết kế không bao gồm trợ lý; chưa khẳng định ý nghĩa thống kê.</p>
        <p v-if="parts.pilot.loading">Đang tải pilot…</p>
        <p v-else-if="parts.pilot.error" role="alert">{{ parts.pilot.error }} <button @click="load('pilot')">Thử lại pilot</button></p>
        <template v-else-if="parts.pilot.data">
          <p>3 reviewer × 2 lô A/B × {{ parts.pilot.data.design.batch_size }} ảnh.</p>
          <ul class="pilot-sessions"><li v-for="session in parts.pilot.data.sessions" :key="`${session.reviewer}-${session.order}`">
            <strong>{{ session.reviewer }} · lượt {{ session.order }} · {{ session.batch }} · {{ modeNames[session.mode] }}</strong><br>
            {{ session.file_name }}: {{ !session.exists ? 'Chưa có tệp' : !session.readable ? 'Không đọc được log' : `${session.images_timed}/30 ảnh có thời lượng` }}
            <span v-if="session.zero_duration_images.length"> · Có ảnh thời lượng 0</span><span v-if="session.outside_batch_images"> · {{ session.outside_batch_images }} ảnh ngoài batch</span><span v-if="session.duplicate_session_ids.length"> · Trùng mã phiên</span>
          </li></ul>
          <template v-if="parts.pilot.data.results"><p v-for="(stats, mode) in parts.pilot.data.results.overall_by_mode" :key="mode">{{ modeNames[mode] }}: trung vị {{ fmt(stats.median_sec) }} giây; IQR {{ fmt(stats.iqr_sec) }}; p25–p75 {{ fmt(stats.p25_sec) }}–{{ fmt(stats.p75_sec) }}; min–max {{ fmt(stats.min_sec) }}–{{ fmt(stats.max_sec) }}; n={{ stats.n }}.</p></template>
          <p v-else>{{ reason(parts.pilot.data.results_blocked_reason) }}</p>
          <p v-if="!parts.pilot.data.complete">Hoàn thành sáu phiên đúng batch, xuất log với thời lượng dương cho đủ ảnh rồi kiểm tra lại.</p>
        </template>
      </section>
    </div>
    <AgentPanel evaluation />
  </main>
</template>

<style scoped>
.evaluation { color: #172b42; }
.evaluation-head { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.evaluation-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.evaluation button { border: 1px solid #cbd5e1; border-radius: 6px; padding: 8px 12px; cursor: pointer; background: #fff; color: #086985; }
.evaluation button.primary { background: #087f8c; color: #fff; border-color: #087f8c; }
.evaluation button:disabled { opacity: .6; cursor: wait; }
.evaluation-notice { border: 1px solid #d7e7ef; background: #eff7fb; border-radius: 8px; padding: 16px; line-height: 1.6; }
.evaluation-tiles { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }
.evaluation-tiles h2 { font-size: 26px; }
.recall-chart { height: 350px; width: 100%; }
.table-scroll { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th, td { padding: 10px; border-bottom: 1px solid #e2e8f0; text-align: left; white-space: nowrap; }
th { color: #30475e; background: #f5f9fc; }
.panel p { color: #475569; line-height: 1.6; }
.evidence-cards { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; }
.evidence-cards .panel { min-width: 0; overflow-x: auto; }
.audit-sheet { margin: 14px 0; }
.audit-agreement .audit-sheet-note { padding: 12px; border-left: 3px solid #b7791f; background: #fff8e6; color: #704d13; }
progress { display: block; width: 100%; accent-color: #087f8c; margin-top: 6px; }
.pilot-sessions { padding-left: 20px; line-height: 1.6; overflow-wrap: anywhere; }
.pilot-sessions li { margin-bottom: 12px; }
[role='alert'] { color: #b42318; }
@media (max-width: 900px) { .evaluation-tiles, .evidence-cards { grid-template-columns: repeat(2, minmax(0, 1fr)); } .evidence-cards { grid-template-columns: 1fr; } }
@media (max-width: 540px) { .evaluation-head { flex-direction: column; align-items: flex-start; } .evaluation-tiles { grid-template-columns: 1fr; } .recall-chart { height: 310px; } }
</style>

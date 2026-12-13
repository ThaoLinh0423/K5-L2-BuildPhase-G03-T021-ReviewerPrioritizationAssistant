<script setup>
import { computed, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { download } from '../services/api'
import { evaluatePhase3Summary, exportPhase3Csv, parsePhase3Manifest } from '../services/phase3Metrics'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  trials: { type: Array, default: () => [] },
  manifest: { type: Array, default: () => [] },
  assignedMethod: { type: String, default: 'unassigned' },
  activeTrial: { type: Object, default: null },
  matchedEntry: { type: Object, default: null },
})

const emit = defineEmits([
  'update:modelValue',
  'update:assignedMethod',
  'commit-active',
  'import-manifest',
  'clear-manifest',
  'clear-trials',
])

const fileInput = ref(null)
const summary = computed(() => evaluatePhase3Summary(props.trials))
const recentTrials = computed(() => [...(props.trials || [])].reverse().slice(0, 30))

function formatSec(ms) {
  if (ms === null || ms === undefined) return '—'
  return `${(ms / 1000).toFixed(2)} s`
}

function formatPct(pct) {
  if (pct === null || pct === undefined) return '—'
  return `${pct.toFixed(1)}%`
}

function formatNum(value, digits = 3) {
  if (value === null || value === undefined) return '—'
  return value.toFixed(digits)
}

function statusTag(flag) {
  if (flag === null || flag === undefined) return { text: 'Chưa đủ mẫu', cls: 'p3-neutral' }
  return flag ? { text: 'Đạt', cls: 'p3-pass' } : { text: 'Chưa đạt', cls: 'p3-fail' }
}

function triggerImport() {
  fileInput.value?.click()
}

async function onFileSelected(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  try {
    const parsed = JSON.parse(await file.text())
    const entries = parsePhase3Manifest(parsed)
    emit('import-manifest', entries)
    ElMessage.success(`Đã nạp ${entries.length} vật thể từ manifest Phase 3`)
  } catch (err) {
    ElMessage.error(err?.message || 'Không đọc được tệp manifest JSON.')
  }
}

function downloadCsv() {
  download('phase3-object-trials.csv', exportPhase3Csv(props.trials), 'text/csv;charset=utf-8')
}

function downloadJson() {
  download('phase3-benchmark-report.json', {
    generated_at: new Date().toISOString(),
    summary: summary.value,
    trials: props.trials,
  })
}

async function confirmClearTrials() {
  try {
    await ElMessageBox.confirm(
      `Xóa toàn bộ ${props.trials.length} bản ghi đo Phase 3 lưu cục bộ trên trình duyệt?`,
      'Xác nhận xóa nhật ký đo'
    )
    emit('clear-trials')
  } catch {
    // cancelled
  }
}
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    title="Đo hiệu năng theo vật thể (Phase 3)"
    size="min(620px, 95vw)"
    @update:model-value="v => emit('update:modelValue', v)"
  >
    <div class="p3-stack">
      <section class="p3-card">
        <div class="p3-head">
          <strong>Phân công lượt thử hiện tại</strong>
          <span v-if="matchedEntry" class="p3-pill">
            Manifest · {{ matchedEntry.pair_id }} · {{ matchedEntry.assigned_method }}
          </span>
        </div>
        <div class="p3-row">
          <el-radio-group
            :model-value="assignedMethod"
            size="small"
            @update:model-value="v => emit('update:assignedMethod', v)"
          >
            <el-radio-button value="unassigned">Tự nhận theo công cụ</el-radio-button>
            <el-radio-button value="manual">Gán: Vẽ tay</el-radio-button>
            <el-radio-button value="refine">Gán: Bám biên</el-radio-button>
          </el-radio-group>
          <div class="p3-actions">
            <input ref="fileInput" type="file" accept=".json,application/json" style="display:none" @change="onFileSelected">
            <el-button size="small" @click="triggerImport">Nạp manifest JSON</el-button>
            <el-button v-if="manifest.length" size="small" @click="emit('clear-manifest')">Bỏ manifest ({{ manifest.length }})</el-button>
          </div>
        </div>
        <div v-if="activeTrial" class="p3-active">
          <span>Đang đo vật thể <strong>#{{ activeTrial.targetId || 'new' }}</strong> ({{ activeTrial.assignedMethod }})</span>
          <el-button v-if="activeTrial.canCommitManual" size="small" type="primary" @click="emit('commit-active')">
            Chốt lượt vẽ tay
          </el-button>
        </div>
        <p class="p3-note">
          Thời gian được tính từ trước thao tác đầu tiên đến khi chốt khung (bao gồm chờ Worker, nét Giữ/Loại và quay lại vẽ tay). Dữ liệu lưu cục bộ tách khỏi <code>POST /logs</code> của TV5 Pilot.
        </p>
      </section>

      <section class="p3-card">
        <div class="p3-head">
          <strong>Tổng hợp theo 5 ngưỡng Phase 3</strong>
          <span class="muted">{{ summary.completedTrials }} hoàn tất · {{ summary.abandonedTrials }} hủy</span>
        </div>
        <table class="p3-table">
          <thead>
            <tr>
              <th>Chỉ số</th>
              <th>Kết quả</th>
              <th>Ngưỡng</th>
              <th>Trạng thái</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Trung vị thời gian / vật thể</td>
              <td>Tay: {{ formatSec(summary.manualMedianMs) }} ({{ summary.manualCount }}) · Biên: {{ formatSec(summary.refineMedianMs) }} ({{ summary.refineCount }}) · Giảm {{ formatPct(summary.speedReductionPct) }}</td>
              <td>&ge; 20%</td>
              <td><span :class="['p3-badge', statusTag(summary.passSpeed).cls]">{{ statusTag(summary.passSpeed).text }}</span></td>
            </tr>
            <tr>
              <td>Trung vị IoU vs tham chiếu</td>
              <td>Tay: {{ formatNum(summary.manualMedianIoU) }} · Biên: {{ formatNum(summary.refineMedianIoU) }} · &Delta; {{ formatNum(summary.iouDelta) }}</td>
              <td>Giảm &le; 0.02</td>
              <td><span :class="['p3-badge', statusTag(summary.passIoU).cls]">{{ statusTag(summary.passIoU).text }}</span></td>
            </tr>
            <tr>
              <td>Bỏ bám biên sang vẽ tay</td>
              <td>{{ summary.fallbackCount }} / {{ summary.refineCount }} ({{ summary.fallbackRate !== null ? formatPct(summary.fallbackRate * 100) : '—' }})</td>
              <td>&le; 25% (5/20)</td>
              <td><span :class="['p3-badge', statusTag(summary.passFallback).cls]">{{ statusTag(summary.passFallback).text }}</span></td>
            </tr>
            <tr>
              <td>Độ trễ xem trước sau tải đầu</td>
              <td>{{ summary.warmUnder1sCount }} / {{ summary.warmPreviewCount }} &le; 1s ({{ formatPct(summary.warmUnder1sPct) }} · median {{ summary.warmPreviewMedianMs ?? '—' }} ms)</td>
              <td>&ge; 95% &le; 1s</td>
              <td><span :class="['p3-badge', statusTag(summary.passLatency).cls]">{{ statusTag(summary.passLatency).text }}</span></td>
            </tr>
            <tr>
              <td>Mất nhãn / trùng ID / sai ảnh</td>
              <td>{{ summary.integrityErrors }} ca</td>
              <td>0 ca</td>
              <td><span :class="['p3-badge', statusTag(summary.passIntegrity).cls]">{{ statusTag(summary.passIntegrity).text }}</span></td>
            </tr>
          </tbody>
        </table>
        <div class="p3-actions" style="margin-top:10px">
          <el-button size="small" type="primary" :disabled="!trials.length" @click="downloadCsv">Xuất CSV</el-button>
          <el-button size="small" :disabled="!trials.length" @click="downloadJson">Xuất JSON</el-button>
          <el-button size="small" type="danger" plain :disabled="!trials.length" @click="confirmClearTrials">Xóa nhật ký</el-button>
        </div>
      </section>

      <section class="p3-card">
        <div class="p3-head">
          <strong>Nhật ký gần đây ({{ trials.length }})</strong>
        </div>
        <div v-if="!recentTrials.length" class="muted">Chưa có lượt thử nào được ghi.</div>
        <table v-else class="p3-table">
          <thead>
            <tr>
              <th>Ảnh / Vật thể</th>
              <th>Phân / Hoàn tất</th>
              <th>Tổng</th>
              <th>Xem trước</th>
              <th>Nét</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="t in recentTrials" :key="t.trial_id">
              <td>
                <div><strong>#{{ t.object_id }}</strong> ({{ t.category || '?' }})</div>
                <small>{{ t.image_id }}</small>
              </td>
              <td>
                <div>{{ t.assigned_method }}</div>
                <small>{{ t.completion_method }}</small>
              </td>
              <td>{{ t.total_ms }} ms</td>
              <td>{{ t.initial_preview_ms !== null ? `${t.initial_preview_ms} ms` : '—' }}</td>
              <td>{{ t.stroke_count }} (+{{ t.keep_strokes }}/-{{ t.remove_strokes }})</td>
            </tr>
          </tbody>
        </table>
      </section>
    </div>
  </el-drawer>
</template>

<style scoped>
.p3-stack { display: grid; gap: 14px; }
.p3-card { border: 1px solid #dbe4ed; border-radius: 8px; padding: 12px; background: #f8fafc; }
.p3-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 8px; }
.p3-row { display: grid; gap: 8px; }
.p3-actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.p3-active { margin-top: 8px; padding: 8px 10px; border-radius: 6px; background: #e0f2fe; color: #0369a1; display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 13px; }
.p3-note { margin: 8px 0 0; font-size: 12px; color: #475569; line-height: 1.5; }
.p3-pill { font-size: 11px; padding: 3px 7px; border-radius: 4px; background: #dbeafe; color: #1d4ed8; font-weight: 600; }
.p3-table { width: 100%; border-collapse: collapse; font-size: 12px; background: #fff; }
.p3-table th, .p3-table td { border: 1px solid #e2e8f0; padding: 6px 8px; text-align: left; vertical-align: top; }
.p3-table th { background: #f1f5f9; color: #334155; }
.p3-badge { display: inline-block; padding: 2px 7px; border-radius: 999px; font-size: 11px; font-weight: 600; }
.p3-pass { background: #dcfce7; color: #166534; }
.p3-fail { background: #fee2e2; color: #991b1b; }
.p3-neutral { background: #e2e8f0; color: #475569; }
</style>

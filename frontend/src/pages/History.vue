<script setup>import {ref,onMounted,onBeforeUnmount} from 'vue';import {get,message} from '../services/api';import {useAuth} from '../store/auth';import {ElMessage} from 'element-plus';const auth=useAuth(),rows=ref([]),page=ref(1),total=ref(0);const pageSize=20;async function load(){try{const d=await get('/review-sessions',{params:{page:page.value-1,size:pageSize}});rows.value=d.content;total.value=d.total_elements}catch(e){ElMessage.error(message(e))}}
const now = ref(Date.now())
const imageRanges = ref(new Map())
const relativeTime = new Intl.RelativeTimeFormat('vi')
const exactTime = new Intl.DateTimeFormat('vi-VN', { dateStyle: 'medium', timeStyle: 'short' })
const minute = 60_000
const hour = 60 * minute
const day = 24 * hour
const units = [
  ['year', 365 * day],
  ['month', 30 * day],
  ['day', day],
  ['hour', hour],
  ['minute', minute],
]
let clock

function dateOf(row) {
  return row.completed_at || row.created_at
}

function relativeDate(value) {
  const timestamp = Date.parse(value)
  if (!Number.isFinite(timestamp)) return '—'
  const age = now.value - timestamp
  if (Math.abs(age) < minute) return 'Vừa xong'
  const [unit, duration] = units.find(([, duration]) => Math.abs(age) >= duration)
  return relativeTime.format(-Math.trunc(age / duration), unit)
}

function exactDate(value) {
  const timestamp = Date.parse(value)
  return Number.isFinite(timestamp) ? exactTime.format(timestamp) : undefined
}

async function loadImageRanges() {
  try {
    const tasks = await get('/tasks')
    imageRanges.value = new Map(tasks
      .filter(task => Number.isInteger(task.start_index) && Number.isInteger(task.end_index))
      .map(task => [task.id, `${task.start_index}–${task.end_index}`]))
  } catch (error) {
    ElMessage.error(message(error))
  }
}

onMounted(() => {
  load()
  loadImageRanges()
  clock = window.setInterval(() => { now.value = Date.now() }, 10_000)
})
onBeforeUnmount(() => window.clearInterval(clock))
</script><template><main class="page"><div class="eyebrow">REVIEW RECORDS</div><h1>Lịch sử kiểm duyệt</h1><section class="panel"><el-table :data="rows"><el-table-column type="index" label="STT" width="80" :index="index => (page - 1) * pageSize + index + 1"/><el-table-column prop="username" label="Reviewer"/><el-table-column prop="mode" label="Chế độ"/><el-table-column prop="status" label="Trạng thái"/><el-table-column label="Phạm vi ảnh"><template #default="{ row }">{{ imageRanges.get(row.task_id) ?? '—' }}</template></el-table-column><el-table-column label="Thời gian" min-width="130">
  <template #default="{ row }">
    <time :datetime="dateOf(row)" :title="exactDate(dateOf(row))">{{ relativeDate(dateOf(row)) }}</time>
  </template>
</el-table-column><el-table-column label="Tác vụ"><template #default="{row}"><router-link :to="(row.status==='active'&&row.task_id&&auth.role!=='ADMIN'?'/review/':'/summary/')+row.id">{{row.status==='active'&&row.task_id&&auth.role!=='ADMIN'?'Tiếp tục':'Tổng kết'}}</router-link></template></el-table-column></el-table><el-pagination v-model:current-page="page" :page-size="pageSize" :total="total" layout="prev,pager,next" @current-change="load"/></section></main></template>

<script setup>
import {reactive} from 'vue'
import {modes} from '../constants/review.js'
const emit=defineEmits(['submit']);defineProps({busy:Boolean})
const form=reactive({reviewer_code:'',mode:'STANDARD',budget_percent:20,blind:false,purpose:'DEMO'})
function submit(){if(form.reviewer_code.trim())emit('submit',{...form,reviewer_code:form.reviewer_code.trim(),mode:form.purpose==='AUDIT'?'SEQUENTIAL':form.mode})}
</script><template><el-card><template #header>Tạo phiên kiểm duyệt</template><el-form label-width="130px" @submit.prevent="submit"><el-form-item label="Reviewer"><el-input v-model="form.reviewer_code" maxlength="100" required /></el-form-item><el-form-item label="Mục đích"><el-select v-model="form.purpose"><el-option v-for="p in ['DEMO','PILOT','AUDIT']" :key="p" :value="p" /></el-select></el-form-item><el-form-item label="Mode"><el-select v-model="form.mode" :disabled="form.purpose==='AUDIT'"><el-option v-for="m in modes" :key="m" :value="m" /></el-select></el-form-item><el-form-item label="Budget (%)"><el-input-number v-model="form.budget_percent" :min="5" :max="50" :precision="0" /></el-form-item><el-form-item label="Ẩn AI"><el-checkbox v-model="form.blind" /></el-form-item><el-button native-type="submit" type="primary" :loading="busy">Bắt đầu</el-button></el-form></el-card></template>

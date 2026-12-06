<script setup>
import {computed,ref,watch} from 'vue'
const p=defineProps({rows:Array,current:String,busy:Boolean});defineEmits(['open'])
const query=ref(''),status=ref('ALL'),page=ref(1),size=40
const filtered=computed(()=>p.rows.filter(r=>r.image_id.toLowerCase().includes(query.value.toLowerCase())&&(status.value==='ALL'||(status.value==='PENDING'?!r.review_status:!!r.review_status))))
const visible=computed(()=>filtered.value.slice((page.value-1)*size,page.value*size))
watch([query,status],()=>page.value=1)
watch(()=>p.current,()=>{const i=filtered.value.findIndex(r=>r.image_id===p.current);if(i>=0)page.value=Math.floor(i/size)+1})
</script>
<template><section class="queue"><h3>Hàng đợi <small class="muted">{{rows.length}}</small></h3><el-input v-model="query" placeholder="Tìm ID ảnh" clearable/><el-select v-model="status" style="width:100%;margin:8px 0"><el-option label="Tất cả" value="ALL"/><el-option label="Chưa xử lý" value="PENDING"/><el-option label="Đã xử lý" value="DONE"/></el-select><button v-for="r in visible" :key="r.image_id" :disabled="busy" :class="{selected:current===r.image_id}" @click="$emit('open',r.image_id)"><b>#{{r.rank}}</b> · {{r.image_id}}<br><span v-if="r.risk_score!=null">Risk {{r.risk_score.toFixed(2)}} · Safety {{r.safety_score.toFixed(2)}}<br>{{r.reasons.join(', ')}} | Δ {{r.rank_change}}</span><br><small>{{r.review_status||'PENDING'}}</small></button><p v-if="!visible.length">Không có ảnh phù hợp.</p><el-pagination small layout="prev, next" v-model:current-page="page" :page-size="size" :total="filtered.length"/><small class="muted">Trang {{page}} / {{Math.max(1,Math.ceil(filtered.length/size))}}</small></section></template>

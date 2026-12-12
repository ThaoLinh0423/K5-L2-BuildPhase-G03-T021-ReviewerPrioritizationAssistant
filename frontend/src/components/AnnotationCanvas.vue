<script setup>
import {ref,computed,watch,onMounted,onBeforeUnmount,nextTick,shallowRef} from 'vue';import {imageBlob} from '../services/api';const props=defineProps({sessionId:[Number,String],item:Object,labels:Array,selected:String,editing:Boolean,tool:String,showClean:Boolean,blind:Boolean,proposal:Object,resolvedAi:{type:Set,required:true}});const emit=defineEmits(['select','change','add','loaded']);const host=ref(),stage=ref(),tr=ref(),bitmap=shallowRef(null),size=ref({width:800,height:500}),scale=ref(1),offset=ref({x:0,y:0}),draft=ref(null),loading=ref(false),loadError=ref(false);let observer,token=0;const colors={MISSING:'#D55E00',EXTRA:'#E69F00',CLASS:'#0072B2',LOOSE:'#CC79A7',OK:'#a0aec0'};const dash={EXTRA:[9,5],LOOSE:[10,4,2,4]};const iw=computed(()=>props.item?.width||1280),ih=computed(()=>props.item?.height||720);const stageConfig=computed(()=>({...size.value,scaleX:scale.value,scaleY:scale.value,x:offset.value.x,y:offset.value.y,draggable:props.tool==='select'&&!!bitmap.value,dragDistance:2}));function fit(){scale.value=Math.min(size.value.width/iw.value,size.value.height/ih.value)*.94;offset.value={x:(size.value.width-iw.value*scale.value)/2,y:(size.value.height-ih.value*scale.value)/2};syncTransformer()}function focus(){if(props.blind)return fit();const b=[...(props.item?.boxes||[])].filter(x=>x.status!=='OK').sort((a,b)=>b.error_probability-a.error_probability)[0];const c=(b?.predicted||b?.original)?.coordinates;if(!c)return fit();const z=Math.min(Math.min(size.value.width/iw.value,size.value.height/ih.value)*2.5,size.value.width/((c[2]-c[0])*iw.value*2),size.value.height/((c[3]-c[1])*ih.value*2));scale.value=z;offset.value={x:size.value.width/2-(c[0]+c[2])/2*iw.value*z,y:size.value.height/2-(c[1]+c[3])/2*ih.value*z}}function zoom(factor,point={x:size.value.width/2,y:size.value.height/2}){const old=scale.value,n=Math.max(.1,Math.min(8,old*factor));offset.value={x:point.x-(point.x-offset.value.x)*n/old,y:point.y-(point.y-offset.value.y)*n/old};scale.value=n}function wheel(e){e.evt.preventDefault();zoom(e.evt.deltaY<0?1.12:1/1.12,e.target.getStage().getPointerPosition())}function rect(c){return {x:c[0]*iw.value,y:c[1]*ih.value,width:(c[2]-c[0])*iw.value,height:(c[3]-c[1])*ih.value}}function status(b){return props.blind||props.resolvedAi.has(b.box_id)?'OK':props.item?.boxes?.find(x=>x.box_id===b.box_id)?.status||'OK'}function style(b){const s=status(b);return {...rect(b.coordinates),id:'label-'+b.box_id,stroke:props.selected===b.box_id?'#00e5ff':props.blind?'#00b8d9':colors[s],strokeWidth:(props.selected===b.box_id||s==='MISSING'?3:2)/scale.value,fill:'rgba(0,0,0,0)',dash:(dash[s]||[]).map(x=>x/scale.value),opacity:!props.blind&&s==='OK'&&props.selected!==b.box_id?0.45:1,visible:props.blind||props.showClean||s!=='OK'||props.selected===b.box_id,listening:props.tool==='select',draggable:props.editing&&props.tool==='select',dragDistance:2,perfectDrawEnabled:false}}function labelText(b){const s=status(b);return {x:b.coordinates[0]*iw.value,id:'caption-'+b.box_id,y:b.coordinates[1]*ih.value-15/scale.value,text:b.category+(s==='OK'?'':' · '+s),fontSize:13/scale.value,fill:props.blind?'#00d9ef':colors[s],listening:false,visible:props.blind||props.showClean||s!=='OK'||props.selected===b.box_id,opacity:!props.blind&&s==='OK'&&props.selected!==b.box_id?0.55:1}}function syncTransformer(){nextTick(()=>{const t=tr.value?.getNode(),st=stage.value?.getNode();if(!t||!st)return;const n=st.findOne(node=>node.id() === 'label-'+props.selected);t.nodes(props.editing&&props.tool==='select'&&n?[n]:[]);t.getLayer()?.batchDraw()})}watch(()=>[props.selected,props.editing,props.tool,props.labels],syncTransformer,{deep:true});
function coords(node, moving = false) {
  const box = props.labels.find(label => 'label-' + label.box_id === node.id());
  if (!box) return;
  const width = node.width() * node.scaleX() / iw.value;
  const height = node.height() * node.scaleY() / ih.value;
  const clamp = (value, max = 1) => Math.min(max, Math.max(0, value));
  const x = node.x() / iw.value;
  const y = node.y() / ih.value;
  const left = clamp(x, moving ? 1 - width : 1);
  const top = clamp(y, moving ? 1 - height : 1);
  const coordinates = [
    left, top,
    clamp((moving ? left : x) + width),
    clamp((moving ? top : y) + height),
  ];
  const valid = props.editing && coordinates[2] > left && coordinates[3] > top;
  node.scale({ x: 1, y: 1 });
  node.setAttrs(rect(valid ? coordinates : box.coordinates));
  if (valid && coordinates.some((value, axis) => Math.abs(value - box.coordinates[axis]) > 1e-8)) {
    emit('change', box.box_id, coordinates);
  }
  syncTransformer();
}

function reveal(coordinates) {
  if (!coordinates) return;
  const { x, y, width, height } = rect(coordinates);
  const z = scale.value;
  const { width: viewWidth, height: viewHeight } = size.value;
  if (offset.value.x + x * z >= 0 && offset.value.y + y * z >= 0 &&
      offset.value.x + (x + width) * z <= viewWidth &&
      offset.value.y + (y + height) * z <= viewHeight) return;
  scale.value = Math.min(z, viewWidth * .9 / width, viewHeight * .9 / height);
  offset.value = {
    x: viewWidth / 2 - (x + width / 2) * scale.value,
    y: viewHeight / 2 - (y + height / 2) * scale.value,
  };
}


const displayedIds = computed(() => new Set(props.labels.map(label => label.box_id)));
const originalIds = computed(() => new Set((props.item?.original_labels || []).map(label => label.box_id)));
const predictions = computed(() => (props.item?.boxes || []).filter(box =>
  !props.resolvedAi.has(box.box_id) && (!originalIds.value.has(box.box_id) || displayedIds.value.has(box.box_id))
));

let draggedCaption;
function startBoxDrag(event) {
  const box = event.target;
  const captionId = 'caption-' + box.id().slice(6);
  draggedCaption = box.getLayer().findOne(node => node.id() === captionId);
}

function moveBoxCaption(event) {
  const box = event.target;
  draggedCaption?.position({ x: box.x(), y: box.y() - 15 / scale.value });
}

function endBoxDrag(event) {
  coords(event.target, true);
  moveBoxCaption(event);
  draggedCaption = null;
  emit('select', event.target.id().slice(6));
}

function focusCanvas() {
  host.value?.focus({ preventScroll: true });
}

function dragEnded(event) {
  if (event.target !== stage.value?.getNode()) return;
  offset.value = { x: event.target.x(), y: event.target.y() };
}

function stopPan(event) {
  event.cancelBubble = true;
}

watch(() => [props.tool, props.editing], () => { draft.value = null });
function pos(){return stage.value.getNode().getRelativePointerPosition()}function down(e){if(e.evt.button!==0||props.tool!=='draw'||!props.editing)return;const p=pos();if(p.x<0||p.y<0||p.x>iw.value||p.y>ih.value)return;draft.value={x:p.x,y:p.y,x2:p.x,y2:p.y}}function move(){if(draft.value){const p=pos();draft.value.x2=p.x;draft.value.y2=p.y}}function up(){if(!draft.value)return;const d=draft.value;draft.value=null;const clamp=v=>Math.max(0,Math.min(1,v));const c=[clamp(Math.min(d.x,d.x2)/iw.value),clamp(Math.min(d.y,d.y2)/ih.value),clamp(Math.max(d.x,d.x2)/iw.value),clamp(Math.max(d.y,d.y2)/ih.value)];if(c[2]-c[0]>.005&&c[3]-c[1]>.005)emit('add',c)}const draftRect=computed(()=>draft.value?{x:Math.min(draft.value.x,draft.value.x2),y:Math.min(draft.value.y,draft.value.y2),width:Math.abs(draft.value.x2-draft.value.x),height:Math.abs(draft.value.y2-draft.value.y),stroke:'#00e5ff',strokeWidth:2/scale.value,listening:false}:{});watch(()=>props.item?.image_id,async id=>{const t=++token;bitmap.value=null;loadError.value=false;if(!id)return;loading.value=true;const start=performance.now(),img=new Image();img.onload=()=>{if(t!==token)return;bitmap.value=img;loading.value=false;fit();if(!props.blind)focus();emit('loaded',Math.round(performance.now()-start))};img.onerror=()=>{if(t===token){loading.value=false;loadError.value=true}};imageBlob(props.sessionId,id).then(blob=>{if(t!==token)return;const url=URL.createObjectURL(blob);const success=img.onload,failed=img.onerror;img.onload=()=>{URL.revokeObjectURL(url);success()};img.onerror=()=>{URL.revokeObjectURL(url);failed()};img.src=url}).catch(()=>img.onerror())},{immediate:true});onMounted(() => {
  observer = new ResizeObserver(() => {
    const previous = size.value;
    const width = Math.max(1, host.value.clientWidth);
    const height = Math.max(1, host.value.clientHeight);
    size.value = { width, height };
    if (!bitmap.value) {
      fit();
      return;
    }
    offset.value = {
      x: offset.value.x + (width - previous.width) / 2,
      y: offset.value.y + (height - previous.height) / 2,
    };
  });
  observer.observe(host.value);
});
onBeforeUnmount(()=>{token++;observer?.disconnect()});defineExpose({fit,focus,reveal});
</script><template><div ref="host" class="canvas-host" tabindex="-1" @pointerdown.capture="focusCanvas" :class="{ 'draw-mode': tool === 'draw' }"><div v-if="loading||loadError" class="canvas-overlay">{{loading?'Đang tải ảnh…':'Không tải được ảnh'}}</div><v-stage ref="stage" :config="stageConfig" @wheel="wheel" @mousedown="down" @mousemove="move" @mouseup="up" @dragend="dragEnded" @mouseleave="up"><v-layer><v-image v-if="bitmap" :config="{image:bitmap,width:iw,height:ih,listening:false}"/><template v-if="bitmap"><template v-if="!blind"><template v-for="b in predictions" :key="'ai-'+b.box_id"><v-rect v-if="b.predicted&&b.status!=='OK'&&b.status!=='EXTRA'" :config="{...rect(b.predicted.coordinates),stroke:selected===b.box_id?'#00e5ff':colors[b.status],strokeWidth:(selected===b.box_id?4:3)/scale,fill:'rgba(0,0,0,0)',dash:(dash[b.status]||[]).map(x=>x/scale),opacity:.85,perfectDrawEnabled:false,listening:tool==='select'}" @click="emit('select',b.box_id)" @tap="emit('select',b.box_id)"/><v-text v-if="b.predicted&&b.status!=='OK'" :config="{x:b.predicted.coordinates[0]*iw,y:b.predicted.coordinates[3]*ih,text:b.status+' · '+b.predicted.category,fontSize:13/scale,fill:colors[b.status],listening:false}"/></template><template v-for="b in labels" :key="b.box_id"><v-rect :config="style(b)" @click="emit('select',b.box_id)" @tap="emit('select',b.box_id)" @dragstart="startBoxDrag" @dragmove="moveBoxCaption" @dragend="endBoxDrag" @transformend="e=>coords(e.target)"/><v-text :config="labelText(b)"/></template></template><template v-if="proposal&&proposal.coordinates"><v-rect :config="{...rect(proposal.coordinates),stroke:proposal.category==='REMOVE'?'#dc2626':'#10b981',strokeWidth:3/scale,dash:[8/scale,6/scale],listening:false}"/><v-text :config="{x:proposal.coordinates[0]*iw,y:proposal.coordinates[1]*ih-16/scale,text:'Đề xuất '+(proposal.category||''),fontSize:13/scale,fill:proposal.category==='REMOVE'?'#dc2626':'#10b981',listening:false}"/></template><v-rect v-if="draft" :config="draftRect"/><v-transformer ref="tr" @mousedown="stopPan" @touchstart="stopPan" :config="{rotateEnabled:false,flipEnabled:false,keepRatio:false,anchorSize:8,boundBoxFunc:(oldBox,newBox)=>newBox.width<5||newBox.height<5?oldBox:newBox}"/></template></v-layer></v-stage></div></template>

<style scoped>
.canvas-host { cursor: grab; outline: none; touch-action: none; }
.canvas-host:active { cursor: grabbing; }
.canvas-host.draw-mode { cursor: crosshair; }
</style>

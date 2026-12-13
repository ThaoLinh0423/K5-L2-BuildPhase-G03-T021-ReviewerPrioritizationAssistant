<script setup>
import {ref,computed,watch,onMounted,onBeforeUnmount,nextTick,shallowRef} from 'vue';import {imageBlob} from '../services/api';const props=defineProps({sessionId:[Number,String],item:Object,labels:Array,selected:String,editing:Boolean,canBrush:Boolean,tool:String,brushMode:{type:String,default:null},brushRadius:{type:Number,default:8},showClean:Boolean,blind:Boolean,refinePreview:{type:Object,default:null},polyEdit:{type:Object,default:null},resolvedAi:{type:Set,required:true}});const emit=defineEmits(['select','change','add','loaded','lasso-end','context-menu','stroke-end','edit-start','poly-anchor-pick','poly-segment-end']);const host=ref(),stage=ref(),tr=ref(),bitmap=shallowRef(null),size=ref({width:800,height:500}),scale=ref(1),offset=ref({x:0,y:0}),draft=ref(null),lasso=ref(null),activeStroke=ref(null),cursorPoint=ref(null),polyTrace=ref(null),draggingBoxId=ref(null),draggingBoxDelta=ref({dx:0,dy:0}),loading=ref(false),loadError=ref(false);let observer,token=0;const colors={MISSING:'#D55E00',EXTRA:'#E69F00',CLASS:'#0072B2',LOOSE:'#CC79A7',OK:'#a0aec0'};const dash={EXTRA:[9,5],LOOSE:[10,4,2,4]};const iw=computed(()=>props.item?.width||1280),ih=computed(()=>props.item?.height||720);const effectiveBrushRadius=computed(()=>Math.max(1.5,Math.min(48,Math.round((props.brushRadius/scale.value)*2)/2)));const stageConfig=computed(()=>({...size.value,scaleX:scale.value,scaleY:scale.value,x:offset.value.x,y:offset.value.y,draggable:props.tool==='select'&&!!bitmap.value,dragDistance:2}));function fit(){scale.value=Math.min(size.value.width/iw.value,size.value.height/ih.value)*.94;offset.value={x:(size.value.width-iw.value*scale.value)/2,y:(size.value.height-ih.value*scale.value)/2};syncTransformer()}function focus(){if(props.blind)return fit();const b=[...(props.item?.boxes||[])].filter(x=>x.status!=='OK').sort((a,b)=>b.error_probability-a.error_probability)[0];const c=(b?.predicted||b?.original)?.coordinates;if(!c)return fit();const z=Math.min(Math.min(size.value.width/iw.value,size.value.height/ih.value)*2.5,size.value.width/((c[2]-c[0])*iw.value*2),size.value.height/((c[3]-c[1])*ih.value*2));scale.value=z;offset.value={x:size.value.width/2-(c[0]+c[2])/2*iw.value*z,y:size.value.height/2-(c[1]+c[3])/2*ih.value*z}}function zoom(factor,point={x:size.value.width/2,y:size.value.height/2}){const old=scale.value,n=Math.max(.1,Math.min(8,old*factor));offset.value={x:point.x-(point.x-offset.value.x)*n/old,y:point.y-(point.y-offset.value.y)*n/old};scale.value=n}function wheel(e){e.evt.preventDefault();zoom(e.evt.deltaY<0?1.12:1/1.12,e.target.getStage().getPointerPosition())}function rect(c){return {x:c[0]*iw.value,y:c[1]*ih.value,width:(c[2]-c[0])*iw.value,height:(c[3]-c[1])*ih.value}}function status(b){return props.blind||props.resolvedAi.has(b.box_id)?'OK':props.item?.boxes?.find(x=>x.box_id===b.box_id)?.status||'OK'}function style(b){const s=status(b);return {...rect(b.coordinates),id:'label-'+b.box_id,stroke:props.selected===b.box_id?'#00e5ff':props.blind?'#00b8d9':colors[s],strokeWidth:(props.selected===b.box_id||s==='MISSING'?3:2)/scale.value,fill:'rgba(0,0,0,0)',dash:(dash[s]||[]).map(x=>x/scale.value),opacity:!props.blind&&s==='OK'&&props.selected!==b.box_id?0.45:1,visible:props.blind||props.showClean||s!=='OK'||props.selected===b.box_id,listening:props.tool==='select',draggable:props.editing&&props.tool==='select',dragDistance:2,perfectDrawEnabled:false}}function labelText(b){const s=status(b);return {...rect(b.coordinates),id:'caption-'+b.box_id,y:b.coordinates[1]*ih.value-15/scale.value,text:b.category+(s==='OK'?'':' · '+s),fontSize:13/scale.value,fill:props.blind?'#00d9ef':colors[s],listening:false,visible:props.blind||props.showClean||s!=='OK'||props.selected===b.box_id,opacity:!props.blind&&s==='OK'&&props.selected!==b.box_id?0.55:1}}function syncTransformer(){nextTick(()=>{const t=tr.value?.getNode(),st=stage.value?.getNode();if(!t||!st)return;const n=st.findOne(node=>node.id() === 'label-'+props.selected);t.nodes(props.editing&&props.tool==='select'&&n?[n]:[]);t.getLayer()?.batchDraw()})}watch(()=>[props.selected,props.editing,props.tool,props.labels],syncTransformer,{deep:true});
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

let draggedCaption, draggedBoxOrig = null;
function startBoxDrag(event) {
  const box = event.target;
  const id = box.id().slice(6);
  const captionId = 'caption-' + id;
  draggedCaption = box.getLayer().findOne(node => node.id() === captionId);
  const label = props.labels?.find(l => l.box_id === id);
  draggedBoxOrig = label ? { x: label.coordinates[0] * iw.value, y: label.coordinates[1] * ih.value } : null;
  draggingBoxId.value = id;
  draggingBoxDelta.value = { dx: 0, dy: 0 };
  emit('edit-start', id);
}

function onTransformStart() {
  if (props.editing && props.selected) emit('edit-start', props.selected);
}

function moveBoxCaption(event) {
  const box = event.target;
  draggedCaption?.position({ x: box.x(), y: box.y() - 15 / scale.value });
  if (draggedBoxOrig) {
    draggingBoxDelta.value = { dx: box.x() - draggedBoxOrig.x, dy: box.y() - draggedBoxOrig.y };
  }
}

function endBoxDrag(event) {
  coords(event.target, true);
  moveBoxCaption(event);
  draggedCaption = null;
  draggedBoxOrig = null;
  draggingBoxId.value = null;
  draggingBoxDelta.value = { dx: 0, dy: 0 };
  emit('select', event.target.id().slice(6));
}

function labelPolygonPoints(b) {
  if (!Array.isArray(b?.polygon) || b.polygon.length < 3) return [];
  const d = draggingBoxId.value === b.box_id ? draggingBoxDelta.value : { dx: 0, dy: 0 };
  return b.polygon.flatMap(([px, py]) => [px * iw.value + d.dx, py * ih.value + d.dy]);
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

watch(() => [props.tool, props.editing, props.blind, () => props.item?.image_id], () => {
  draft.value = null;
  lasso.value = null;
  activeStroke.value = null;
  polyTrace.value = null;
  if (props.tool !== 'brush') cursorPoint.value = null;
});
function findNearestPolyAnchor(p) {
  const pe = props.polyEdit;
  if (!pe?.polygon?.length || !p) return -1;
  const maxDist = 14 / scale.value;
  let best = -1;
  let bestDist = maxDist;
  for (let i = 0; i < pe.polygon.length; i++) {
    const vx = pe.polygon[i][0] * iw.value;
    const vy = pe.polygon[i][1] * ih.value;
    const d = Math.hypot(p.x - vx, p.y - vy);
    if (d <= bestDist) {
      bestDist = d;
      best = i;
    }
  }
  return best;
}
function pos(){return stage.value.getNode().getRelativePointerPosition()}
function down(e){
  if(e.evt.button!==0)return;
  const p=pos();
  if(!p||p.x<0||p.y<0||p.x>iw.value||p.y>ih.value)return;
  if(props.tool==='polyseg'&&props.polyEdit){
    const hitVertex=findNearestPolyAnchor(p);
    if(hitVertex>=0&&(props.polyEdit.anchorA===null||props.polyEdit.anchorB===null)){
      emit('poly-anchor-pick',hitVertex);
      return;
    }
    if(props.polyEdit.anchorA!==null&&props.polyEdit.anchorB!==null){
      polyTrace.value=[[p.x,p.y]];
    }
    return;
  }
  if(props.tool==='brush'&&props.canBrush&&props.brushMode&&!props.blind){
    activeStroke.value={mode:props.brushMode,points:[[p.x,p.y]],radius:effectiveBrushRadius.value};
    return;
  }
  if(!props.editing)return;
  if(props.tool==='draw'){
    emit('edit-start',null);
    draft.value={x:p.x,y:p.y,x2:p.x,y2:p.y};
  }else if(props.tool==='lasso'&&!props.blind){
    lasso.value=[[p.x,p.y]];
  }
}
function move(){
  const p=pos();
  if(props.tool==='brush'&&props.canBrush&&props.brushMode&&!props.blind){
    cursorPoint.value=(p&&p.x>=0&&p.y>=0&&p.x<=iw.value&&p.y<=ih.value)?p:null;
  }else if(cursorPoint.value){
    cursorPoint.value=null;
  }
  if(polyTrace.value&&p){
    const x=Math.max(0,Math.min(iw.value,p.x));
    const y=Math.max(0,Math.min(ih.value,p.y));
    const last=polyTrace.value[polyTrace.value.length-1];
    if(Math.hypot(x-last[0],y-last[1])>=Math.max(1.5,2/scale.value)){
      polyTrace.value.push([x,y]);
    }
    return;
  }
  if(draft.value){
    if(p){draft.value.x2=p.x;draft.value.y2=p.y;}
    return;
  }
  if(lasso.value){
    if(!p)return;
    const x=Math.max(0,Math.min(iw.value,p.x));
    const y=Math.max(0,Math.min(ih.value,p.y));
    const last=lasso.value[lasso.value.length-1];
    if(Math.hypot(x-last[0],y-last[1])>=Math.max(1.5,2/scale.value)){
      lasso.value.push([x,y]);
    }
    return;
  }
  if(activeStroke.value&&p){
    const x=Math.max(0,Math.min(iw.value,p.x));
    const y=Math.max(0,Math.min(ih.value,p.y));
    const last=activeStroke.value.points[activeStroke.value.points.length-1];
    if(Math.hypot(x-last[0],y-last[1])>=Math.max(1,1.5/scale.value)){
      activeStroke.value.points.push([x,y]);
    }
  }
}
function up(){
  if(polyTrace.value){
    const pts=polyTrace.value;
    polyTrace.value=null;
    if(pts.length>=1)emit('poly-segment-end',pts.map(([x,y])=>[x/iw.value,y/ih.value]));
    return;
  }
  if(draft.value){
    const d=draft.value;draft.value=null;const clamp=v=>Math.max(0,Math.min(1,v));const c=[clamp(Math.min(d.x,d.x2)/iw.value),clamp(Math.min(d.y,d.y2)/ih.value),clamp(Math.max(d.x,d.x2)/iw.value),clamp(Math.max(d.y,d.y2)/ih.value)];if(c[2]-c[0]>.005&&c[3]-c[1]>.005)emit('add',c);
    return;
  }
  if(lasso.value){
    const pts=lasso.value;
    lasso.value=null;
    emit('lasso-end',pts);
    return;
  }
  if(activeStroke.value){
    const stroke=activeStroke.value;
    activeStroke.value=null;
    emit('stroke-end',stroke);
  }
}
function handleMouseLeave(){
  cursorPoint.value=null;
  up();
}
function hitTestBox(p){
  const tol=4/scale.value;
  const hits=[];
  for(const b of props.labels||[]){
    const s=status(b);
    const vis=props.blind||props.showClean||s!=='OK'||props.selected===b.box_id;
    if(!vis)continue;
    const x1=b.coordinates[0]*iw.value,y1=b.coordinates[1]*ih.value,x2=b.coordinates[2]*iw.value,y2=b.coordinates[3]*ih.value;
    if(p.x>=x1-tol&&p.x<=x2+tol&&p.y>=y1-tol&&p.y<=y2+tol){
      hits.push({id:b.box_id,area:(x2-x1)*(y2-y1)});
    }
  }
  if(!props.blind){
    for(const b of predictions.value||[]){
      if(!b.predicted||b.status==='OK'||b.status==='EXTRA')continue;
      const c=b.predicted.coordinates;
      const x1=c[0]*iw.value,y1=c[1]*ih.value,x2=c[2]*iw.value,y2=c[3]*ih.value;
      if(p.x>=x1-tol&&p.x<=x2+tol&&p.y>=y1-tol&&p.y<=y2+tol){
        hits.push({id:b.box_id,area:(x2-x1)*(y2-y1)});
      }
    }
  }
  if(!hits.length)return '';
  const selectedHit=hits.find(h=>h.id===props.selected);
  if(selectedHit)return selectedHit.id;
  hits.sort((a,b)=>a.area-b.area);
  return hits[0].id;
}
function onContextMenu(e){
  if(!bitmap.value||props.blind||!props.editing)return;
  const p=pos();
  if(!p||p.x<0||p.y<0||p.x>iw.value||p.y>ih.value)return;
  e.evt.preventDefault();
  const boxId=hitTestBox(p);
  if(boxId)emit('select',boxId,true);
  emit('context-menu',{clientX:e.evt.clientX,clientY:e.evt.clientY,boxId,point:[p.x,p.y]});
}
function clearTransient(){
  draft.value=null;
  lasso.value=null;
  activeStroke.value=null;
  cursorPoint.value=null;
  polyTrace.value=null;
}
const polyEditOverlay = computed(() => {
  const pe = props.polyEdit;
  if (!pe?.polygon?.length) return null;
  const poly = pe.polygon;
  const pts = poly.map(([x, y]) => [x * iw.value, y * ih.value]);
  let keptLine = pts.flat();
  let keptClosed = true;
  let replaceArc = [];
  if (pe.anchorA !== null && pe.anchorB !== null) {
    const n = poly.length;
    const collect = (start, end, step) => {
      const arr = [start];
      let c = start;
      while (c !== end) {
        c = (c + step + n) % n;
        arr.push(c);
      }
      return arr;
    };
    const replaceIdx = pe.replaceDirection === 'forward'
      ? collect(pe.anchorA, pe.anchorB, 1)
      : collect(pe.anchorA, pe.anchorB, -1);
    const keptIdx = pe.replaceDirection === 'forward'
      ? collect(pe.anchorB, pe.anchorA, 1)
      : collect(pe.anchorA, pe.anchorB, 1);
    keptLine = keptIdx.flatMap((idx) => pts[idx]);
    keptClosed = false;
    replaceArc = replaceIdx.flatMap((idx) => pts[idx]);
  }
  return {
    vertices: pts,
    keptLine,
    keptClosed,
    replaceArc,
    previewPoints: pe.previewPolygon?.length >= 3
      ? pe.previewPolygon.flatMap(([x, y]) => [x * iw.value, y * ih.value])
      : [],
    previewCoords: pe.previewCoordinates || null,
    tracePoints: polyTrace.value ? polyTrace.value.flat() : [],
  };
});
const lassoFlatPoints=computed(()=>lasso.value?lasso.value.flat():[]);
const lassoClosePoints=computed(()=>{
  if(!lasso.value||lasso.value.length<2)return [];
  const first=lasso.value[0],last=lasso.value[lasso.value.length-1];
  return [last[0],last[1],first[0],first[1]];
});
const draftRect=computed(()=>draft.value?{x:Math.min(draft.value.x,draft.value.x2),y:Math.min(draft.value.y,draft.value.y2),width:Math.abs(draft.value.x2-draft.value.x),height:Math.abs(draft.value.y2-draft.value.y),stroke:'#00e5ff',strokeWidth:2/scale.value,listening:false}:{});watch(()=>props.item?.image_id,async id=>{const t=++token;bitmap.value=null;loadError.value=false;if(!id)return;loading.value=true;const start=performance.now(),img=new Image();img.onload=()=>{if(t!==token)return;bitmap.value=img;loading.value=false;fit();if(!props.blind)focus();emit('loaded',Math.round(performance.now()-start))};img.onerror=()=>{if(t===token){loading.value=false;loadError.value=true}};imageBlob(props.sessionId,id).then(blob=>{if(t!==token)return;const url=URL.createObjectURL(blob);const success=img.onload,failed=img.onerror;img.onload=()=>{URL.revokeObjectURL(url);success()};img.onerror=()=>{URL.revokeObjectURL(url);failed()};img.src=url}).catch(()=>img.onerror())},{immediate:true});onMounted(() => {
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
const previewOutlinePoints = computed(() => {
  const preview = props.refinePreview;
  if (!preview?.roi || !Array.isArray(preview.outline) || preview.outline.length < 3) return [];
  const ox = preview.roi.x;
  const oy = preview.roi.y;
  return preview.outline.flatMap(([lx, ly]) => [ox + lx, oy + ly]);
});

const previewLines = computed(() => {
  const preview = props.refinePreview;
  if (!preview?.roi || !Array.isArray(preview.contours)) return [];
  const ox = preview.roi.x;
  const oy = preview.roi.y;
  return preview.contours.map((contour) =>
    contour.flatMap(([lx, ly]) => [ox + lx, oy + ly])
  );
});

let cropCanvas = null;
function readCrop(roi) {
  const img = bitmap.value;
  if (!img) throw new Error('Ảnh gốc chưa tải xong');
  const naturalW = img.naturalWidth || img.width;
  const naturalH = img.naturalHeight || img.height;
  if (naturalW !== iw.value || naturalH !== ih.value) {
    throw new Error(`Kích thước ảnh (${naturalW}x${naturalH}) không khớp metadata (${iw.value}x${ih.value})`);
  }
  const x = Math.max(0, Math.min(iw.value - 1, Math.floor(roi.x)));
  const y = Math.max(0, Math.min(ih.value - 1, Math.floor(roi.y)));
  const width = Math.max(1, Math.min(iw.value - x, Math.ceil(roi.width)));
  const height = Math.max(1, Math.min(ih.value - y, Math.ceil(roi.height)));
  if (!cropCanvas) cropCanvas = document.createElement('canvas');
  cropCanvas.width = width;
  cropCanvas.height = height;
  const ctx = cropCanvas.getContext('2d', { willReadFrequently: true });
  if (!ctx) throw new Error('Không thể khởi tạo canvas đọc pixel');
  ctx.drawImage(img, x, y, width, height, 0, 0, width, height);
  const imageData = ctx.getImageData(0, 0, width, height);
  return {
    roi: { x, y, width, height },
    rgbaBuffer: imageData.data.buffer,
  };
}

onBeforeUnmount(()=>{token++;observer?.disconnect()});defineExpose({fit,focus,reveal,readCrop,clearTransient});
</script><template><div ref="host" class="canvas-host" tabindex="-1" @pointerdown.capture="focusCanvas" :class="{ 'draw-mode': tool === 'draw', 'lasso-mode': tool === 'lasso', 'brush-mode': tool === 'brush', 'polyseg-mode': tool === 'polyseg' }"><div v-if="loading||loadError" class="canvas-overlay">{{loading?'Đang tải ảnh…':'Không tải được ảnh'}}</div><v-stage ref="stage" :config="stageConfig" @wheel="wheel" @mousedown="down" @mousemove="move" @mouseup="up" @dragend="dragEnded" @mouseleave="handleMouseLeave" @contextmenu="onContextMenu"><v-layer><v-image v-if="bitmap" :config="{image:bitmap,width:iw,height:ih,listening:false}"/><template v-if="bitmap"><template v-if="!blind"><template v-for="b in predictions" :key="'ai-'+b.box_id"><v-rect v-if="b.predicted&&b.status!=='OK'&&b.status!=='EXTRA'" :config="{...rect(b.predicted.coordinates),stroke:selected===b.box_id?'#00e5ff':colors[b.status],strokeWidth:(selected===b.box_id?4:3)/scale,fill:'rgba(0,0,0,0)',dash:(dash[b.status]||[]).map(x=>x/scale),opacity:.85,perfectDrawEnabled:false,listening:tool==='select'}" @click="emit('select',b.box_id)" @tap="emit('select',b.box_id)"/><v-text v-if="b.predicted&&b.status!=='OK'" :config="{x:b.predicted.coordinates[0]*iw,y:b.predicted.coordinates[3]*ih,text:b.status+' · '+b.predicted.category,fontSize:13/scale,fill:colors[b.status],listening:false}"/></template></template><template v-for="b in labels" :key="b.box_id"><v-line v-if="b.polygon?.length>=3 && (!polyEdit || polyEdit.boxId!==b.box_id) && (blind||showClean||status(b)!=='OK'||selected===b.box_id)" :config="{points:labelPolygonPoints(b),closed:true,stroke:selected===b.box_id?'#00e5ff':'#22d3ee',strokeWidth:(selected===b.box_id?2.2:1.6)/scale,fill:selected===b.box_id?'rgba(0,229,255,0.12)':'rgba(34,211,238,0.06)',dash:[4/scale,3/scale],listening:false,perfectDrawEnabled:false}"/><v-rect :config="style(b)" @click="emit('select',b.box_id)" @tap="emit('select',b.box_id)" @dragstart="startBoxDrag" @dragmove="moveBoxCaption" @dragend="endBoxDrag" @transformend="e=>coords(e.target)"/><v-text :config="labelText(b)"/></template><template v-if="polyEdit && polyEditOverlay"><v-line v-if="polyEditOverlay.keptLine.length>=4" :config="{points:polyEditOverlay.keptLine,closed:polyEditOverlay.keptClosed,stroke:'#10b981',strokeWidth:2.8/scale,lineCap:'round',lineJoin:'round',listening:false,perfectDrawEnabled:false}"/><v-line v-if="polyEditOverlay.replaceArc.length>=4" :config="{points:polyEditOverlay.replaceArc,closed:false,stroke:'#f97316',strokeWidth:2.5/scale,dash:[6/scale,4/scale],listening:false,perfectDrawEnabled:false}"/><v-line v-if="polyEditOverlay.previewPoints.length>=6" :config="{points:polyEditOverlay.previewPoints,closed:true,stroke:'#00e5ff',strokeWidth:2.2/scale,fill:'rgba(16,185,129,0.18)',listening:false,perfectDrawEnabled:false}"/><v-rect v-if="polyEditOverlay.previewCoords" :config="{...rect(polyEditOverlay.previewCoords),stroke:'#10b981',strokeWidth:2/scale,dash:[8/scale,4/scale],fill:'rgba(0,0,0,0)',listening:false,perfectDrawEnabled:false}"/><v-line v-if="polyEditOverlay.tracePoints.length>=4" :config="{points:polyEditOverlay.tracePoints,closed:false,stroke:'#00e5ff',strokeWidth:2.5/scale,lineCap:'round',lineJoin:'round',listening:false,perfectDrawEnabled:false}"/><v-circle v-for="(pt, vIdx) in polyEditOverlay.vertices" :key="'poly-v-' + vIdx" :config="{x:pt[0],y:pt[1],radius:(vIdx===polyEdit.anchorA||vIdx===polyEdit.anchorB?7:4.5)/scale,fill:vIdx===polyEdit.anchorA?'#00e5ff':vIdx===polyEdit.anchorB?'#f59e0b':'#ffffff',stroke:'#0f172a',strokeWidth:1.5/scale,hitStrokeWidth:10/scale,perfectDrawEnabled:false}" @mousedown="e => { e.cancelBubble = true }" @click="e => { e.cancelBubble = true; emit('poly-anchor-pick', vIdx) }" @tap="e => { e.cancelBubble = true; emit('poly-anchor-pick', vIdx) }"/></template><template v-if="refinePreview && !blind"><v-line v-if="previewOutlinePoints.length>=6" :config="{points:previewOutlinePoints,closed:true,stroke:'#f59e0b',strokeWidth:1.5/scale,dash:[6/scale,4/scale],fill:'rgba(245, 158, 11, 0.05)',listening:false,perfectDrawEnabled:false}"/><v-rect v-else-if="refinePreview.searchCoordinates" :config="{...rect(refinePreview.searchCoordinates),stroke:'#f59e0b',strokeWidth:1.5/scale,dash:[6/scale,4/scale],fill:'rgba(245, 158, 11, 0.05)',listening:false,perfectDrawEnabled:false}"/><v-line v-for="(pts, idx) in previewLines" :key="'refine-contour-'+idx" :config="{points:pts,closed:true,stroke:'#10b981',strokeWidth:2/scale,fill:'rgba(16, 185, 129, 0.16)',listening:false,perfectDrawEnabled:false}"/><template v-for="(s, idx) in refinePreview.strokes || []" :key="'refine-stroke-'+idx"><v-circle v-if="s.points.length===1" :config="{x:s.points[0][0],y:s.points[0][1],radius:s.radius,fill:s.mode==='keep'?'rgba(16,185,129,0.58)':'rgba(239,68,68,0.58)',listening:false,perfectDrawEnabled:false}"/><v-line v-else :config="{points:s.points.flat(),closed:false,stroke:s.mode==='keep'?'rgba(16,185,129,0.58)':'rgba(239,68,68,0.58)',strokeWidth:s.radius*2,lineCap:'round',lineJoin:'round',listening:false,perfectDrawEnabled:false}"/></template><template v-if="activeStroke"><v-circle v-if="activeStroke.points.length===1" :config="{x:activeStroke.points[0][0],y:activeStroke.points[0][1],radius:activeStroke.radius,fill:activeStroke.mode==='keep'?'rgba(16,185,129,0.7)':'rgba(239,68,68,0.7)',listening:false,perfectDrawEnabled:false}"/><v-line v-else :config="{points:activeStroke.points.flat(),closed:false,stroke:activeStroke.mode==='keep'?'rgba(16,185,129,0.7)':'rgba(239,68,68,0.7)',strokeWidth:activeStroke.radius*2,lineCap:'round',lineJoin:'round',listening:false,perfectDrawEnabled:false}"/></template><v-circle v-if="tool==='brush'&&canBrush&&brushMode&&cursorPoint&&!activeStroke" :config="{x:cursorPoint.x,y:cursorPoint.y,radius:effectiveBrushRadius,stroke:brushMode==='keep'?'#10b981':'#ef4444',strokeWidth:1.5/scale,fill:brushMode==='keep'?'rgba(16,185,129,0.18)':'rgba(239,68,68,0.18)',listening:false,perfectDrawEnabled:false}"/><v-rect v-if="refinePreview.coordinates" :config="{...rect(refinePreview.coordinates),stroke:'#10b981',strokeWidth:2.5/scale,dash:[8/scale,4/scale],fill:'rgba(0,0,0,0)',listening:false,perfectDrawEnabled:false}"/><v-text v-if="refinePreview.coordinates" :config="{x:refinePreview.coordinates[0]*iw,y:Math.max(0,refinePreview.coordinates[1]*ih-18/scale),text:'Xem trước · Enter áp dụng · Esc hủy',fontSize:13/scale,fill:'#10b981',listening:false}"/></template><v-line v-if="lassoFlatPoints.length>=4" :config="{points:lassoFlatPoints,closed:false,stroke:'#10b981',strokeWidth:2.5/scale,lineCap:'round',lineJoin:'round',listening:false}"/><v-line v-if="lassoClosePoints.length===4" :config="{points:lassoClosePoints,stroke:'#10b981',strokeWidth:1.5/scale,dash:[5/scale,4/scale],opacity:0.75,listening:false}"/><v-circle v-if="lasso?.length" :config="{x:lasso[0][0],y:lasso[0][1],radius:4/scale,fill:'#10b981',listening:false}"/><v-rect v-if="draft" :config="draftRect"/><v-transformer ref="tr" @mousedown="stopPan" @touchstart="stopPan" @transformstart="onTransformStart" :config="{rotateEnabled:false,flipEnabled:false,keepRatio:false,anchorSize:8,boundBoxFunc:(oldBox,newBox)=>newBox.width<5||newBox.height<5?oldBox:newBox}"/></template></v-layer></v-stage></div></template>

<style scoped>
.canvas-host { cursor: grab; outline: none; touch-action: none; }
.canvas-host:active { cursor: grabbing; }
.canvas-host.draw-mode, .canvas-host.lasso-mode, .canvas-host.brush-mode, .canvas-host.polyseg-mode { cursor: crosshair; }
</style>

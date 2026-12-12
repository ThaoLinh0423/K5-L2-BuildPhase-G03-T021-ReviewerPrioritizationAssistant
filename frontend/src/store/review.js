import {defineStore} from 'pinia'; import {api,get,sessionPath} from '../services/api';
let pending=null,serial=0;
export const useReview=defineStore('review',{state:()=>({session:null,queue:[],results:[],total:0,hasMore:false,page:0,loading:false,generation:0}),actions:{
 async load(id){this.session=await get(sessionPath(id));if(!this.session.task_id||this.session.status!=='active')return;await this.resetQueue();this.results=await get(sessionPath(id)+'/progress')},
 async resetQueue(){this.generation=++serial;this.queue=[];this.page=0;this.hasMore=true;this.loading=false;await this.more()},
 async more(){if(this.loading)return pending;if(!this.hasMore)return;const generation=this.generation;this.loading=true;pending=(async()=>{try{const d=await get(sessionPath(this.session.id)+'/queue',{params:{page:this.page,size:20}});if(generation!==this.generation)return;this.queue.push(...d.content);this.total=d.total_elements;this.hasMore=d.has_more;this.page++}finally{if(generation===this.generation)this.loading=false}})();return pending},
 async detail(id){const p=sessionPath(this.session.id);return Promise.all([get(p+'/images/'+encodeURIComponent(id)),get(p+'/results/'+encodeURIComponent(id))])},
 async settings(data){const p=sessionPath(this.session.id);this.session=(await api.patch(p+'/settings',data)).data;if(data.mode)await this.resetQueue()},
 async save(data){const result=(await api.post(sessionPath(this.session.id)+'/results',data)).data;this.results=this.results.filter(r=>r.image_id!==result.image_id);this.results.push({image_id:result.image_id,review_status:result.review_status})},async event(data){await api.post(sessionPath(this.session.id)+'/logs',data)}}})

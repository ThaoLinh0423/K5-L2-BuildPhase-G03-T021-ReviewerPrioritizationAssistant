import {createRouter,createWebHistory} from 'vue-router'
import MainLayout from '../layouts/MainLayout.vue'
export default createRouter({history:createWebHistory(),routes:[{path:'/',component:MainLayout,children:[{path:'',component:()=>import('../views/DashboardView.vue')},{path:'sessions',component:()=>import('../views/SessionsView.vue')},{path:'review/:id',component:()=>import('../views/WorkspaceView.vue')},{path:'summary/:id',component:()=>import('../views/SummaryView.vue')}]}]})

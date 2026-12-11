import {defineStore} from 'pinia';
import {api,clearImageCache} from '../services/api';
export const useAuth=defineStore('auth',{
 state:()=>({role:sessionStorage.getItem('reviewlab_role')||'USER',username:sessionStorage.getItem('reviewlab_username')||'',token:sessionStorage.getItem('reviewlab_token')||''}),
 actions:{async login(form){const {data}=await api.post('/auth/login',form);this.username=data.username;this.role=data.role;sessionStorage.setItem('reviewlab_role',this.role);this.token=data.access_token;sessionStorage.setItem('reviewlab_token',this.token);sessionStorage.setItem('reviewlab_username',this.username)},
 async refresh(){const {data}=await api.get('/auth/me');this.role=data.role;sessionStorage.setItem('reviewlab_role',this.role)},async register(form){await api.post('/auth/register',form)},logout(){clearImageCache();this.username='';this.token='';this.role='USER';sessionStorage.removeItem('reviewlab_role');sessionStorage.removeItem('reviewlab_token');sessionStorage.removeItem('reviewlab_username')}}
});

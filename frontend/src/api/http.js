import axios from 'axios'
export const base=import.meta.env.VITE_API_BASE_URL||'/api/v1'
export const http=axios.create({baseURL:base,timeout:15000})
export function errorMessage(e){return e.response?.data?.message||e.message||'Request failed'}

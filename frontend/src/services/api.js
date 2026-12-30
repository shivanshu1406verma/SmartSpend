import axios from 'axios'
export const api=axios.create({baseURL:'/api',withCredentials:true,timeout:20000})
export function errorText(e){
 const d=e?.response?.data?.detail
 if(typeof d==='string') return d
 if(Array.isArray(d)) return d.map(v=>v.msg?.replace('Value error, ','') || 'Invalid input').join(' · ')
 return e?.message==='Network Error'?'Unable to connect to SmartSpend. Check your connection.':e?.message||'Something went wrong.'
}
export async function downloadReport(type,params){
 const r=await api.get('/reports/'+type,{params,responseType:'blob'})
 const url=URL.createObjectURL(r.data)
 const a=document.createElement('a');a.href=url;a.download='smartspend-report.'+type;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
}

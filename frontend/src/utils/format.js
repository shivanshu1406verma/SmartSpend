export const money=(value,digits=Number(value||0)%1===0?0:2)=>new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',minimumFractionDigits:digits,maximumFractionDigits:digits}).format(Number(value||0))
export const percent=value=>Number(value||0).toFixed(1)+'%'
export const localDate=(d=new Date())=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).format(d)
export function shortDate(value){if(!value)return '—';return new Date(value+'T12:00:00').toLocaleDateString('en-IN',{day:'numeric',month:'short',year:'numeric'})}
export function monthLabel(value){return new Date(value+'T12:00:00').toLocaleDateString('en-IN',{month:'long',year:'numeric'})}
export function getRange(period,custom){
 const end=localDate(), date=new Date(end+'T12:00:00Z')
 let start=end
 if(period==='week'){date.setUTCDate(date.getUTCDate()-((date.getUTCDay()+6)%7));start=date.toISOString().slice(0,10)}
 if(period==='month')start=end.slice(0,7)+'-01'
 if(period==='year')start=end.slice(0,4)+'-01-01'
 return period==='custom'?custom:{start,end}
}
export const chartColors=['#1e8165','#89bba7','#e2ae65','#7894b7','#a995ce','#d5988c','#b8bda0','#6a849a','#5caaad','#a4aaba','#e0c498']

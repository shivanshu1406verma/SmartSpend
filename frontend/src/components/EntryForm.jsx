import React,{useEffect,useState} from 'react'
import {ArrowDownLeft,ArrowUpRight,Sparkles} from 'lucide-react'
import {api,errorText} from '../services/api'
import {useApp} from '../context/AppContext'
import {Button,Field,Select,Modal,ErrorBox} from './UI'
import {localDate} from '../utils/format'

export default function EntryForm({entry,type='expense',recurring=false,onClose}){
 const {reference,refresh,notify}=useApp()
 const [form,setForm]=useState(()=>({type:entry?.type||type,amount:entry?.amount||'',category_id:entry?.category_id||'',payment_method_id:entry?.payment_method_id||'',description:entry?.description||'',notes:entry?.notes||'',transaction_date:entry?.transaction_date||localDate(),frequency:entry?.frequency||'monthly',start_date:entry?.start_date||localDate(),active:entry?.active??true}))
 const [busy,setBusy]=useState(false),[error,setError]=useState('')
 // Existing categories are respected until the description/type changes.
 // Manual selection then wins over any pending automatic suggestions.
 const [manual,setManual]=useState(false),[rerun,setRerun]=useState(0),[suggestion,setSuggestion]=useState(null)
 const unchanged=!!entry&&form.description===entry.description&&form.type===entry.type&&rerun===0
 const auto=!manual&&!unchanged
 const update=(k,v)=>setForm(f=>({...f,[k]:v}))
 const cats=reference.categories.filter(c=>c.type===form.type)
 const paymentOptions=reference.payment_methods.filter(p=>['UPI','Cash','Credit Card'].includes(p.name))
 const legacy=!!entry&&!!entry.payment_method&&!['UPI','Cash','Credit Card'].includes(entry.payment_method)
 const keepingLegacy=legacy&&Number(form.payment_method_id)===entry.payment_method_id

 useEffect(()=>{
  if(!auto||!form.description.trim()){setSuggestion(null);return}
  const controller=new AbortController()
  setSuggestion({pending:true})
  const timer=setTimeout(async()=>{
   try{
    const {data}=await api.post('/transactions/suggest-category',{description:form.description.trim(),type:form.type},{signal:controller.signal})
    if(controller.signal.aborted)return
    setForm(f=>({...f,category_id:data.category_id}))
    setSuggestion(data)
   }catch(e){
    if(!controller.signal.aborted)setSuggestion({unavailable:true})
   }
  },300)
  return()=>{clearTimeout(timer);controller.abort()}
 },[form.description,form.type,auto,rerun])

 function changeType(next){
  if(next===form.type)return
  setManual(false);setRerun(n=>n+1);setSuggestion(null)
  setForm(f=>({...f,type:next,category_id:''}))
 }
 function changeDescription(next){
  setForm(f=>({...f,description:next,...(!manual?{category_id:entry&&next===entry.description&&f.type===entry.type&&rerun===0?entry.category_id:''}:{})}))
  if(!manual)setSuggestion(null)
 }
 function autoSelect(){
  setManual(false);setRerun(n=>n+1);setForm(f=>({...f,category_id:''}))
 }
 async function submit(e){
  e.preventDefault();setBusy(true);setError('')
  // The backend always reclassifies automatic entries from their final text,
  // even if the user saves before the debounced suggestion returns.
  const payload={type:form.type,amount:form.amount,...(auto?{}:{category_id:Number(form.category_id)}),payment_method_id:Number(form.payment_method_id),description:form.description,notes:form.notes||null,...(recurring?{frequency:form.frequency,start_date:form.start_date,active:form.active}:{transaction_date:form.transaction_date})}
  try{const path=recurring?'/recurring':'/transactions';entry?await api.put(path+'/'+entry.id,payload):await api.post(path,payload);refresh();notify(entry?'Changes saved.':recurring?'Recurring transaction scheduled.':'Transaction added.');onClose()}catch(e){setError(errorText(e))}finally{setBusy(false)}
 }
 const categoryHint=manual?'Manual selection':unchanged?'Existing category kept':suggestion?.pending?'Finding a category…':suggestion?.matched?'Suggested from description':suggestion?.unavailable?'Category will be selected when saved':suggestion?'No clear match — review the selected category':'Enter a description to select a category automatically.'
 return <Modal title={entry?'Edit '+(recurring?'recurring transaction':'transaction'):'Add '+(recurring?'recurring transaction':'transaction')} subtitle="Enter the details below." onClose={()=>{if(!busy)onClose()}}>
  <form onSubmit={submit}>
   <div className="type-toggle">
    <button type="button" className={form.type==='expense'?'active expense':''} onClick={()=>changeType('expense')}><ArrowUpRight size={18}/> Expense</button>
    <button type="button" className={form.type==='income'?'active income':''} onClick={()=>changeType('income')}><ArrowDownLeft size={18}/> Income</button>
   </div>
   {error&&<ErrorBox message={error}/>}
   <div className="form-grid">
    <Field label="Description" wide><input autoFocus required maxLength={160} placeholder={form.type==='expense'?'e.g. Zomato dinner or monthly rent':'e.g. Monthly salary or freelance payment'} value={form.description} onChange={e=>changeDescription(e.target.value)}/></Field>
    <Field label="Amount (₹)"><input required type="number" step="0.01" min="0.01" max="999999999999.99" placeholder="0.00" value={form.amount} onChange={e=>update('amount',e.target.value)}/></Field>
    <Field label={recurring?'Start date':'Transaction date'}><input required type="date" max={recurring?undefined:localDate()} value={recurring?form.start_date:form.transaction_date} onChange={e=>update(recurring?'start_date':'transaction_date',e.target.value)}/></Field>
    <Field label="Category">
     <Select required={!auto} value={form.category_id} onChange={e=>{if(!e.target.value){autoSelect();return}setManual(true);setSuggestion(null);update('category_id',e.target.value)}}>
      <option value="">Auto-select category</option>
      {cats.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}
     </Select>
     <small className="category-hint"><Sparkles size={13}/>{categoryHint}</small>
    </Field>
    <Field label="Payment method">
     <Select required={!legacy} value={keepingLegacy?'':form.payment_method_id} onChange={e=>update('payment_method_id',e.target.value|| (legacy?entry.payment_method_id:''))}>
      <option value="">{legacy?'Keep existing method':'Select method'}</option>
      {paymentOptions.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}
     </Select>
     {legacy&&<small>Existing method: {entry.payment_method}. Choose a new method only if you want to change it.</small>}
    </Field>
    {recurring&&<><Field label="Frequency"><Select value={form.frequency} onChange={e=>update('frequency',e.target.value)}>{['daily','weekly','monthly','yearly'].map(v=><option key={v} value={v}>{v[0].toUpperCase()+v.slice(1)}</option>)}</Select></Field><Field label="Status"><Select value={String(form.active)} onChange={e=>update('active',e.target.value==='true')}><option value="true">Active</option><option value="false">Paused</option></Select></Field></>}
    <Field label="Notes (optional)" wide><textarea rows={3} maxLength={2000} placeholder="Add any additional details" value={form.notes} onChange={e=>update('notes',e.target.value)}/></Field>
   </div>
   <div className="modal-footer"><Button variant="outline" disabled={busy} onClick={onClose}>Cancel</Button><Button type="submit" disabled={busy}>{busy?'Saving…':entry?'Save changes':'Add '+(recurring?'schedule':'transaction')}</Button></div>
  </form>
 </Modal>
}

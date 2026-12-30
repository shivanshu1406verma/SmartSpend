import React, {useState} from 'react'
import {RotateCcw, UserX, AlertTriangle} from 'lucide-react'
import {useNavigate} from 'react-router-dom'
import {useApp} from '../context/AppContext'
import {broadcastAuth} from '../context/useOffline'
import {api, errorText} from '../services/api'
import {Button, Card, Field, Modal, ErrorBox} from './UI'

function AccountConfirmation({action, onClose}){
 const permanent=action==='delete'
 const phrase=permanent?'DELETE':'CLEAR'
 const {notify,refresh,setUser,user,offline}=useApp(),navigate=useNavigate()
 const [password,setPassword]=useState(''),[confirmation,setConfirmation]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('')
 async function submit(e){
  e.preventDefault()
  if(busy||confirmation!==phrase||!password)return
  setBusy(true);setError('')
  try{
   const response=await api.delete(permanent?'/users/me':'/users/me/financial-data',{data:{current_password:password,confirmation}})
   offline.clear();broadcastAuth(permanent?'signed-out':'cleared')
   setPassword('');setConfirmation('')
   onClose()
   refresh()
   if(permanent){
    setUser(null);navigate('/login',{replace:true});notify('Your account has been permanently deleted.')
   }else{
    setUser({...user,finance_version:response.data.finance_version})
    navigate('/dashboard',{replace:true});notify('All financial records cleared. You can start fresh.')
   }
  }catch(e){setError(errorText(e))}
  finally{setBusy(false)}
 }
 return <Modal title={permanent?'Permanently delete account?':'Clear all financial records?'} subtitle="This action cannot be undone." onClose={()=>{if(!busy)onClose()}}>
  <div className="danger-warning"><AlertTriangle size={21}/><p>{permanent?'Your profile, income, expenses, budgets, savings goals, recurring schedules, custom categories and tracked credit cards will be deleted permanently. You will be signed out on all devices.':'All income, expenses, budgets, savings goals, recurring schedules, custom categories and tracked credit cards will be deleted. Your account and sign-in details will remain active.'}</p></div>
  <p className="muted text-sm danger-copy">Download any reports you want to keep before continuing.</p>
  <form onSubmit={submit} className="account-confirm-form">
   {error&&<ErrorBox message={error}/>}
   <Field label="Current password"><input autoFocus required type="password" autoComplete="current-password" minLength={1} maxLength={72} value={password} disabled={busy} onChange={e=>setPassword(e.target.value)}/></Field>
   <Field label={'Type '+phrase+' to confirm'}><input required autoComplete="off" autoCapitalize="characters" spellCheck={false} value={confirmation} disabled={busy} placeholder={phrase} onChange={e=>setConfirmation(e.target.value)}/></Field>
   <div className="modal-footer"><Button variant="outline" disabled={busy} onClick={onClose}>Cancel</Button><Button variant="danger" type="submit" disabled={busy||!password||confirmation!==phrase}>{busy?'Please wait…':permanent?'Delete account permanently':'Clear all records'}</Button></div>
  </form>
 </Modal>
}

export default function AccountDataControls(){
 const [action,setAction]=useState(null)
 return <>
  <Card title="Data & account" subtitle="Manage or permanently remove your information." className="account-data-card">
   <div className="account-action-row"><span className="account-action-icon"><RotateCcw size={22}/></span><div><strong>Clear all financial records</strong><p>Start fresh without losing your account. All income, expenses, budgets, savings goals recurring schedules, custom categories and tracked credit cards will be removed.</p></div><Button variant="outline" className="account-danger-outline" onClick={()=>setAction('clear')}>Clear all records</Button></div>
   <div className="account-action-row"><span className="account-action-icon"><UserX size={22}/></span><div><strong>Permanently delete account</strong><p>Delete your account and all associated data, and sign out of every device.</p></div><Button variant="danger" onClick={()=>setAction('delete')}>Delete account</Button></div>
  </Card>
  {action&&<AccountConfirmation action={action} onClose={()=>setAction(null)}/>}
 </>
}

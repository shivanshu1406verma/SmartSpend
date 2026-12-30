import {useCallback,useEffect,useRef,useState} from 'react'
import {api,errorText} from '../services/api'
import {vaultPrefix,hasVault,draftKeys,purgeVaults,keys,unlockVault,writeDraft,readDraft} from '../services/offline'
export const authEventKey='smartspend-auth-event'
export function broadcastAuth(kind){localStorage.setItem(authEventKey,JSON.stringify({kind,id:Date.now()+'-'+Math.random()}))}
export default function useOffline(user,refresh,notify){
 const prefix=vaultPrefix(user),identity=useRef(null),unlocked=useRef(null),syncing=useRef(false)
 identity.current=prefix
 const [,recount]=useState(0),[busy,setBusy]=useState(false),[syncError,setSyncError]=useState('')
 const changed=useCallback(()=>recount(n=>n+1),[])
 const count=draftKeys(prefix).length,enabled=hasVault(prefix)
 const active=()=>unlocked.current?.prefix===prefix&&identity.current===prefix&&unlocked.current.header===localStorage.getItem(prefix+'header')
 const isUnlocked=active()
 const lock=()=>{unlocked.current=null;changed()}
 useEffect(()=>{unlocked.current=null;setSyncError('');if(prefix)purgeVaults(prefix);changed()},[prefix,changed])
 useEffect(()=>{function storage(e){if(e.key===null||e.key?.startsWith('smartspend-vault:')){if(unlocked.current&&unlocked.current.header!==localStorage.getItem(unlocked.current.prefix+'header'))unlocked.current=null;changed()}}window.addEventListener('storage',storage);return()=>window.removeEventListener('storage',storage)},[changed])
 async function unlock(pass,create=false){
  if(!prefix)throw Error('Sign in to use offline storage.')
  const result=await unlockVault(prefix,pass,create)
  if(identity.current!==prefix)throw Error('Account changed. Please try again.')
  if(result.created){
   if(hasVault(prefix))throw Error('Offline storage was enabled in another tab. Unlock it instead.')
   localStorage.setItem(prefix+'header',result.header)
  }
  if(localStorage.getItem(prefix+'header')!==result.header)throw Error('Offline storage changed. Try again.')
  unlocked.current={prefix,key:result.key,header:result.header};changed()
 }
 function clear(){
  unlocked.current=null
  if(prefix)for(const k of keys(prefix))localStorage.removeItem(k)
  changed();setSyncError('')
 }
 async function discard(name){
  if(!name.startsWith(prefix+'draft:'))return
  localStorage.removeItem(name);changed()
 }
 async function submit(payload){
  if(!prefix||identity.current!==prefix)throw Error('Your account has changed. Sign in again.')
  const draft={...payload,account_id:user.id,finance_version:user.finance_version}
  const key=active()?unlocked.current.key:null
  let name=null
  try{if(key)name=await writeDraft(prefix,key,draft,active)}catch(e){e.notSent=true;throw e}
  changed()
  if(!navigator.onLine){
   if(!name){const e=Error('You are offline. Enable and unlock encrypted offline storage in Settings before recording offline.');e.notSent=true;throw e}
   return {queued:true}
  }
  try{
   await api.post('/sync/transactions',draft)
   if(name)localStorage.removeItem(name)
   changed();return {queued:false}
  }catch(e){
   if(name&&(!e.response||e.response.status>=500)){
    if(identity.current!==prefix)throw Error('Account changed. Please sign in again.')
    return {queued:true}
   }
   if(name)localStorage.removeItem(name)
   changed();throw e
  }
 }
 async function sync(){
  if(!active()||!navigator.onLine||syncing.current)return
  syncing.current=true;setBusy(true);setSyncError('')
  let sent=0,failed=0
  try{
   const key=unlocked.current.key
   for(const name of draftKeys(prefix)){
    if(!active()||!navigator.onLine)break
    let draft
    try{draft=await readDraft(key,name)}catch{failed++;continue}
    if(!active()||draft.account_id!==user.id||draft.finance_version!==user.finance_version)break
    try{
     await api.post('/sync/transactions',draft)
     localStorage.removeItem(name);sent++;changed()
    }catch(e){
     if(!active()||e.response?.status===401)break
     if(!e.response||e.response.status>=500)break
     failed++
     setSyncError(errorText(e)+' Review or discard the remaining drafts in Settings.')
    }
   }
   if(sent){refresh();notify(sent+' offline '+(sent===1?'transaction':'transactions')+' synchronized.')}
   if(failed)setSyncError(v=>v||'Some drafts could not be read. Discard them if no longer needed.')
  }finally{syncing.current=false;setBusy(false);changed()}
 }
 // Keep the latest callback without restarting synchronization on every render.
 const syncRef=useRef(sync);syncRef.current=sync
 useEffect(()=>{const online=()=>syncRef.current();window.addEventListener('online',online);return()=>window.removeEventListener('online',online)},[])
 useEffect(()=>{if(isUnlocked&&count&&navigator.onLine&&!syncing.current)syncRef.current()},[prefix,isUnlocked]) // also sync after unlocking
 async function listDrafts(){
  if(!active())return []
  const result=[]
  for(const name of draftKeys(prefix)){
   if(!active())return []
   try{const draft=await readDraft(unlocked.current.key,name);result.push({name,description:draft.description,amount:draft.amount,date:draft.transaction_date,type:draft.type})}
   catch{result.push({name,description:'Unreadable encrypted draft'})}
  }
  return active()?result:[]
 }
 return {enabled,unlocked:isUnlocked,count,busy,syncError,unlock,lock,clear,discard,submit,sync,listDrafts}
}

import React,{createContext,useContext,useEffect,useState,useCallback,useRef} from 'react'
import useOffline,{authEventKey,broadcastAuth} from './useOffline'
import {purgeVaults,vaultPrefix} from '../services/offline'
import {api,errorText} from '../services/api'
const Context=createContext(null)
export const useApp=()=>useContext(Context)
export function AppProvider({children}){
 const [user,updateUser]=useState(null),[ready,setReady]=useState(false),[authError,setAuthError]=useState(''),[reference,setReference]=useState({categories:[],payment_methods:[]}),[revision,setRevision]=useState(0),[toast,setToast]=useState(null)
 const [theme,setTheme]=useState(()=>localStorage.getItem('smartspend-theme')||'light')
 const notify=useCallback((message,type='success')=>setToast({message,type,key:Date.now()}),[])
 const refresh=useCallback(()=>setRevision(r=>r+1),[])
 const current=useRef(null)
 current.current=user
 const setUser=useCallback(next=>{
  if(!next){purgeVaults();broadcastAuth("signed-out")}
  else if(current.current?.id!==next.id){setReference({categories:[],payment_methods:[]});purgeVaults(vaultPrefix(next));broadcastAuth("session-changed")}
  updateUser(next)
 },[])
 const offline=useOffline(user,refresh,notify)
 const loadUser=useCallback(async()=>{
  setReady(false);setAuthError('');setReference({categories:[],payment_methods:[]})
  try{const next=(await api.get('/users/me')).data;purgeVaults(vaultPrefix(next));updateUser(next);refresh()}
  catch(e){if(e.response?.status!==401)setAuthError(errorText(e));else purgeVaults();updateUser(null)}
  finally{setReady(true)}
 },[refresh])
 useEffect(()=>{
  const listener=e=>{
   if(e.key!==authEventKey||!e.newValue)return
   let kind;try{kind=JSON.parse(e.newValue).kind}catch{return}
   if(kind==="signed-out"){purgeVaults();updateUser(null);setReference({categories:[],payment_methods:[]})}
   else if(kind==="cleared"||kind==="session-changed")loadUser()
  }
  window.addEventListener("storage",listener);return()=>window.removeEventListener("storage",listener)
 },[loadUser])
 useEffect(()=>{loadUser()},[loadUser])
 useEffect(()=>{const interceptor=api.interceptors.response.use(v=>v,e=>{if(e.response?.status===401&&!['/auth/login','/users/me'].includes(e.config?.url)){setUser(null);notify('Your session has expired. Please sign in.','error')}return Promise.reject(e)});return()=>api.interceptors.response.eject(interceptor)},[notify])
 useEffect(()=>{const controller=new AbortController();if(user){api.get('/reference',{signal:controller.signal}).then(r=>setReference(r.data)).catch(e=>{if(!controller.signal.aborted)notify(errorText(e),'error')})}else setReference({categories:[],payment_methods:[]});return()=>controller.abort()},[user?.id,user?.finance_version,revision,notify])
 useEffect(()=>{document.documentElement.classList.toggle('dark',theme==='dark');localStorage.setItem('smartspend-theme',theme)},[theme])
 useEffect(()=>{if(!toast)return;const id=setTimeout(()=>setToast(null),4200);return()=>clearTimeout(id)},[toast])
 return <Context.Provider value={{user,setUser,ready,authError,loadUser,reference,revision,refresh,notify,toast,setToast,theme,setTheme,offline}}>{children}</Context.Provider>
}
export function useData(url,params={},enabled=true){
 const {revision}=useApp(),[data,setData]=useState(null),[loading,setLoading]=useState(true),[error,setError]=useState(''),[retry,setRetry]=useState(0)
 const key=JSON.stringify(params)
 useEffect(()=>{if(!enabled){setLoading(false);return}const c=new AbortController();setLoading(true);setError('');api.get(url,{params:JSON.parse(key),signal:c.signal}).then(r=>{setData(r.data);setLoading(false)}).catch(e=>{if(!c.signal.aborted){setError(errorText(e));setLoading(false)}});return()=>c.abort()},[url,key,revision,retry,enabled])
 return {data,loading,error,reload:()=>setRetry(x=>x+1)}
}

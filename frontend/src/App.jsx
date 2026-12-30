import React,{lazy,Suspense} from 'react'
import {BrowserRouter, Routes, Route, Navigate, Outlet, useOutletContext} from 'react-router-dom'
import {AppProvider,useApp} from './context/AppContext'
import Shell from './layouts/Shell'
const Dashboard=lazy(()=>import('./pages/Dashboard'))
const Transactions=lazy(()=>import('./pages/Transactions'))
const Planning=lazy(()=>import('./pages/Planning'))
const Recurring=lazy(()=>import('./pages/Recurring'))
const Analytics=lazy(()=>import('./pages/Analytics'))
const CreditCards=lazy(()=>import('./pages/CreditCards'))
const Profile=lazy(()=>import('./pages/Profile'))
import Auth from './pages/Auth'
import {Loading,ErrorBox} from './components/UI'
import {CheckCircle2,AlertCircle,X} from 'lucide-react'
function Protected(){const {user}=useApp();return user?<Outlet key={user.id+":"+user.finance_version}/>:<Navigate to="/login" replace/>}
function Guest({mode}){const {user}=useApp();return user&&mode!=='reset'?<Navigate to="/dashboard" replace/>:<Auth key={mode} mode={mode}/>}
function DashboardPage(){const {onAdd}=useOutletContext();return <Dashboard onAdd={onAdd}/>}
function Router(){const {ready,authError,loadUser,toast,setToast}=useApp();if(!ready)return <div className="startup"><Loading/></div>;if(authError)return <div className="startup"><ErrorBox message={authError} reload={loadUser}/></div>;return <><Suspense fallback={<Loading/>}><Routes><Route path="/login" element={<Guest mode="login"/>}/><Route path="/register" element={<Guest mode="register"/>}/><Route path="/forgot-password" element={<Guest mode="forgot"/>}/><Route path="/reset-password" element={<Guest mode="reset"/>}/><Route element={<Protected/>}><Route element={<Shell/>}><Route path="/dashboard" element={<DashboardPage/>}/><Route path="/transactions" element={<Transactions key="transactions"/>}/><Route path="/income" element={<Transactions key="income" income/>}/><Route path="/budgets" element={<Planning key="budget" kind="budget"/>}/><Route path="/goals" element={<Planning key="goals" kind="goal"/>}/><Route path="/analytics" element={<Analytics/>}/><Route path="/recurring" element={<Recurring/>}/><Route path="/credit-cards" element={<CreditCards/>}/><Route path="/profile" element={<Profile/>}/></Route></Route><Route path="*" element={<Navigate to="/dashboard" replace/>}/></Routes></Suspense>{toast&&<div className={'toast '+toast.type} role="status">{toast.type==='error'?<AlertCircle size={20}/>:<CheckCircle2 size={20}/>}<span>{toast.message}</span><button aria-label="Dismiss notification" onClick={()=>setToast(null)}><X size={17}/></button></div>}</>}
export default function App(){return <AppProvider><BrowserRouter><Router/></BrowserRouter></AppProvider>}

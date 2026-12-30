import React,{useEffect,useState} from 'react'
import {Plus,Search,ChevronLeft,ChevronRight,ArrowDownLeft,Wallet,Briefcase} from 'lucide-react'
import {useApp,useData} from '../context/AppContext'
import {api,errorText} from '../services/api'
import {money,localDate} from '../utils/format'
import {Button,PageHead,Card,Select,TxTable,Confirm,Loading,ErrorBox,Stat,DateRange,useRange} from '../components/UI'
import EntryForm from '../components/EntryForm'
import {IncomeExpense,Distribution} from '../components/Charts'
export default function Transactions({income=false}){
 const {reference,refresh,notify}=useApp(),[search,setSearch]=useState(''),[kind,setKind]=useState(''),[category,setCategory]=useState(''),[page,setPage]=useState(1),[edit,setEdit]=useState(null),[remove,setRemove]=useState(null)
 const range=useRange(), [allDates,setAllDates]=useState(!income)
 const filterType=income?'income':kind
 const params={...(allDates?{}:range.params),...(filterType?{type:filterType}:{}),...(category?{category_id:category}:{}),...(search?{search}:{}),page,page_size:15}
 const {data,loading,error,reload}=useData(income?'/income':'/transactions',params)
 const summary=useData('/analytics',range.params,income)
 useEffect(()=>{setPage(1)},[search,kind,category,allDates,JSON.stringify(range.params),income])
 async function del(){try{await api.delete('/transactions/'+remove.id);refresh();notify('Transaction deleted.');if(data?.items.length===1&&page>1)setPage(p=>p-1)}catch(e){notify(errorText(e),'error');throw e}}
 return <><PageHead title={income?'Income':'Transactions'} subtitle={income?'Track all your earnings and income sources.':'Manage and review every income and expense.'}><Button onClick={()=>setEdit({})}><Plus size={18}/>{income?'Add income':'Add transaction'}</Button></PageHead>
 {income&&summary.data&&<><div className="stats-grid income-grid"><Stat label="Income this period" value={money(summary.data.income)} icon={ArrowDownLeft} hint="Total recorded earnings"/><Stat label="Net income" value={money(summary.data.balance)} icon={Wallet} hint="Income after expenses"/><Stat label="Income sources" value={summary.data.income_sources.length} icon={Briefcase} tone="blue" hint="Active sources in selected period"/></div><div className="chart-grid"><IncomeExpense data={summary.data.monthly}/><Card title="Income breakdown" subtitle="By income source">{summary.data.income_sources.length?summary.data.income_sources.map(c=><div className="income-source" key={c.name}><span>{c.name}</span><strong>{money(c.amount,2)}</strong></div>):<p className="muted">No income recorded in the selected period.</p>}</Card></div></>}
 <Card title={income?'Income history':'Transaction history'} subtitle={data?data.total+' matching records':''}><div className="filters"><div className="search-box"><Search size={18}/><input aria-label="Search transactions" placeholder="Search transactions…" value={search} onChange={e=>setSearch(e.target.value)}/></div>{!income&&<Select aria-label="Transaction type" value={kind} onChange={e=>{setKind(e.target.value);setCategory('')}}><option value="">All types</option><option value="expense">Expenses</option><option value="income">Income</option></Select>}<Select aria-label="Category filter" value={category} onChange={e=>setCategory(e.target.value)}><option value="">All categories</option>{reference.categories.filter(c=>!filterType||c.type===filterType).map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</Select><label className="check-inline"><input type="checkbox" checked={allDates} onChange={e=>setAllDates(e.target.checked)}/> All dates</label>{!allDates&&<DateRange {...range}/>}</div>{error?<ErrorBox message={error} reload={reload}/>:loading?<Loading/>:<><TxTable items={data?.items} actions onEdit={setEdit} onDelete={setRemove}/><div className="pagination"><span>{data?.total?((page-1)*15+1)+'–'+Math.min(page*15,data.total)+' of '+data.total:'0 records'}</span><div><Button variant="outline" disabled={page===1} onClick={()=>setPage(p=>p-1)}><ChevronLeft size={16}/> Previous</Button><Button variant="outline" disabled={page*15>=data?.total} onClick={()=>setPage(p=>p+1)}>Next <ChevronRight size={16}/></Button></div></div></>}</Card>
 {edit!==null&&<EntryForm entry={edit.id?edit:null} type={income?'income':'expense'} onClose={()=>setEdit(null)}/>}
 {remove&&<Confirm title="Delete transaction?" description={'“'+remove.description+'” will be permanently removed.'} onClose={()=>setRemove(null)} onConfirm={del}/>}</>
}

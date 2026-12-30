import test from 'node:test'
import assert from 'node:assert/strict'
import {vaultPrefix,unlockVault,writeDraft,readDraft,draftKeys,purgeVaults} from '../src/services/offline.js'
class Storage {
 data=new Map()
 get length(){return this.data.size}
 key(i){return Array.from(this.data.keys())[i]??null}
 getItem(k){return this.data.get(k)??null}
 setItem(k,v){this.data.set(k,String(v))}
 removeItem(k){this.data.delete(k)}
}
Object.defineProperty(globalThis,'localStorage',{value:new Storage(),configurable:true})
test('encrypted drafts use a passphrase, account generation and integrity checks',async()=>{
 const prefix=vaultPrefix({id:1,finance_version:0}),other=vaultPrefix({id:2,finance_version:0})
 const pass='A strong offline passphrase'
 const vault=await unlockVault(prefix,pass,true)
 localStorage.setItem(prefix+'header',vault.header)
 const draft={request_id:crypto.randomUUID(),description:'Private expense description',amount:'350.25',account_id:1,finance_version:0}
 const key=await writeDraft(prefix,vault.key,draft,()=>true)
 assert.equal(draftKeys(prefix).length,1)
 assert.equal(draftKeys(other).length,0)
 assert.ok(!localStorage.getItem(key).includes(draft.description))
 assert.ok(!localStorage.getItem(key).includes(draft.amount))
 assert.ok(!localStorage.getItem(prefix+'header').includes(pass))
 await assert.rejects(unlockVault(prefix,'wrong offline password'),/Incorrect/)
 const unlocked=await unlockVault(prefix,pass)
 assert.deepEqual(await readDraft(unlocked.key,key),draft)
 const otherKey=other+'draft:'+draft.request_id
 localStorage.setItem(otherKey,localStorage.getItem(key))
 await assert.rejects(readDraft(unlocked.key,otherKey))
 await assert.rejects(writeDraft(prefix,vault.key,{...draft,request_id:crypto.randomUUID()},()=>false),/account changed/)
 const changedGeneration=vaultPrefix({id:1,finance_version:1})
 purgeVaults(changedGeneration)
 assert.equal(draftKeys(prefix).length,0)
 assert.equal(draftKeys(other).length,0)
 assert.equal(localStorage.getItem(prefix+'header'),null)
})

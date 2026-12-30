// Opt-in encrypted drafts only. No dashboard, session token or API response is
// persisted. The passphrase-derived key exists only in memory, never on disk.
const ROOT='smartspend-vault:'
const bytes=new TextEncoder(),decoder=new TextDecoder()
const b64=b=>btoa(String.fromCharCode(...new Uint8Array(b)))
const un64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0))
export const vaultPrefix=user=>user?ROOT+user.id+':'+user.finance_version+':':null
export function keys(prefix){return Array.from({length:localStorage.length},(_,i)=>localStorage.key(i)).filter(k=>k?.startsWith(prefix))}
export function purgeVaults(keep=null){for(const k of keys(ROOT))if(!keep||!k.startsWith(keep))localStorage.removeItem(k)}
export function draftKeys(prefix){return prefix?keys(prefix+'draft:'):[]}
export function hasVault(prefix){return !!prefix&&!!localStorage.getItem(prefix+'header')}
async function derive(pass,salt){
 if(!globalThis.crypto?.subtle)throw new Error('Offline encryption requires HTTPS or localhost.')
 const material=await crypto.subtle.importKey('raw',bytes.encode(pass),'PBKDF2',false,['deriveKey'])
 return crypto.subtle.deriveKey({name:'PBKDF2',hash:'SHA-256',salt,iterations:600000},material,{name:'AES-GCM',length:256},false,['encrypt','decrypt'])
}
async function encrypt(key,value,aad){
 const iv=crypto.getRandomValues(new Uint8Array(12))
 const ciphertext=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:bytes.encode(aad)},key,bytes.encode(JSON.stringify(value)))
 return JSON.stringify({iv:b64(iv),data:b64(ciphertext)})
}
async function decrypt(key,raw,aad){
 const {iv,data}=JSON.parse(raw)
 return JSON.parse(decoder.decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:un64(iv),additionalData:bytes.encode(aad)},key,un64(data))))
}
export async function unlockVault(prefix,pass,create=false){
 const raw=localStorage.getItem(prefix+'header')
 if(raw){
  const {salt,proof}=JSON.parse(raw),key=await derive(pass,un64(salt))
  try{if(await decrypt(key,proof,prefix+'header')!=='SmartSpend offline vault v1')throw Error()}catch{throw new Error('Incorrect offline passphrase or damaged vault.')}
  return {key,header:raw}
 }
 if(!create)throw new Error('Offline storage is not enabled.')
 if(pass.length<12)throw new Error('Choose a passphrase with at least 12 characters.')
 const salt=crypto.getRandomValues(new Uint8Array(16)),key=await derive(pass,salt)
 const header=JSON.stringify({salt:b64(salt),proof:await encrypt(key,'SmartSpend offline vault v1',prefix+'header')})
 // Caller commits the header only if the account is still current.
 return {key,header,created:true}
}
export async function writeDraft(prefix,key,payload,guard){
 const name=prefix+'draft:'+payload.request_id,raw=await encrypt(key,payload,name)
 if(!guard())throw new Error('Offline storage was locked or the account changed.')
 localStorage.setItem(name,raw)
 return name
}
export function readDraft(key,name){return decrypt(key,localStorage.getItem(name),name)}

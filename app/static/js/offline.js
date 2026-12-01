/** Explicit device-local snapshot and durable task/event outbox. */
const DB='unisync-offline-v1';
function database(){return new Promise((resolve,reject)=>{const r=indexedDB.open(DB,1);r.onupgradeneeded=()=>r.result.createObjectStore('workspace');r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);});}
async function storage(mode,fn){const db=await database();return new Promise((resolve,reject)=>{const tx=db.transaction('workspace',mode);const request=fn(tx.objectStore('workspace'));tx.oncomplete=()=>{db.close();resolve(request?.result);};tx.onerror=()=>{db.close();reject(tx.error);};});}
const read=()=>storage('readonly',s=>s.get('current'));
const write=value=>storage('readwrite',s=>s.put(value,'current'));
const channel=new BroadcastChannel('unisync-offline');
const exclusive=fn=>navigator.locks.request('unisync-offline-write',fn);
export async function clearOffline(){await exclusive(()=>storage('readwrite',s=>s.clear()));channel.postMessage('cleared');await render();}
export async function canLogout(){const saved=await read();return !saved?.queue.length||confirm(`${saved.queue.length} offline changes are not synchronized. Logging out clears them from this device. Cancel to return to the offline workspace and resolve or export them first.`);}
channel.onmessage=()=>render();
const status=document.querySelector('#offline-status');
const say=text=>{if(status)status.textContent=text;};
const uid=document.querySelector('#workspace-state')?.dataset.uid;
let busy=false;
let backendUp=navigator.onLine;
let lastSyncAt='';
let lastSyncError='';

function formatSyncTime(iso){
  if(!iso)return 'Not synced yet';
  try{
    const d=new Date(iso);
    if(Number.isNaN(d.getTime()))return 'Just now';
    return d.toLocaleTimeString([],{hour:'numeric',minute:'2-digit'});
  }catch{return 'Just now';}
}

async function updateConnectionUI(){
  const badge=document.querySelector('#sync-status');
  if(!badge)return;
  const saved=await read().catch(()=>null);
  const queue=saved?.queue||[];
  const pending=queue.length;
  const errors=queue.filter(x=>x.error);
  const syncTime=lastSyncAt||saved?.savedAt||'';
  badge.classList.remove('is-online','is-offline','is-syncing','is-error');
  let label='● Connected to workspace';
  let stateClass='is-online';
  let backendLabel=backendUp?'Available':'Unavailable';
  let badgeText='Backend online';
  if(busy){
    label=`↻ Synchronizing (${pending})`;
    stateClass='is-syncing';
    badgeText='Synchronizing';
  }else if(errors.length||lastSyncError){
    label=errors.length?`⚠ Sync issue (${errors.length})`:'⚠ Sync failed';
    stateClass='is-error';
    badgeText='Needs attention';
  }else if(!navigator.onLine||!backendUp){
    label=pending?`○ Offline · ${pending} pending`:'○ Offline';
    stateClass='is-offline';
    badgeText=navigator.onLine?'Backend unreachable':'Browser offline';
    backendLabel='Unavailable';
  }else if(pending>0){
    label=`● Connected · ${pending} pending`;
    stateClass='is-syncing';
    badgeText='Pending sync';
  }
  badge.textContent=label;
  badge.classList.add(stateClass);
  const set=(id,val)=>{const el=document.querySelector(id);if(el)el.textContent=val;};
  set('#sp-conn-state',label.replace(/^[●○↻⚠]\s*/,''));
  set('#sp-backend-badge',badgeText);
  set('#sp-backend-state',backendLabel);
  set('#sp-last-sync',formatSyncTime(syncTime));
  set('#sp-pending-count',String(pending));
  const offNotice=document.querySelector('#sp-offline-notice');
  if(offNotice)offNotice.hidden=navigator.onLine&&backendUp;
  const retryBtn=document.querySelector('#sync-now');
  if(retryBtn&&!document.querySelector('#offline-records'))retryBtn.hidden=pending===0&&!lastSyncError&&backendUp;
  const conflictBox=document.querySelector('#sp-conflict-box');
  if(conflictBox){
    if(errors.length||lastSyncError){
      conflictBox.hidden=false;
      conflictBox.textContent=errors.length?`${errors.length} change(s) failed to sync: ${errors[0].error}`:lastSyncError;
    }else{
      conflictBox.hidden=true;
      conflictBox.textContent='';
    }
  }
}

async function context(){const response=await fetch('/api/v2/sync-context',{cache:'no-store',signal:AbortSignal.timeout(8000)});if(!response.ok){backendUp=false;throw new Error('Reconnect and sign in to synchronize.');}backendUp=true;lastSyncAt=new Date().toISOString();return response.json();}
async function probeBackend(){
  if(!navigator.onLine){backendUp=false;await updateConnectionUI();return false;}
  try{
    const res=await fetch('/api/v2/sync-context',{cache:'no-store',signal:AbortSignal.timeout(5000)});
    backendUp=res.ok;
    if(res.ok){lastSyncAt=new Date().toISOString();lastSyncError='';}
  }catch{backendUp=false;}
  await updateConnectionUI();
  return backendUp;
}
async function sync(){
  return exclusive(syncLocked);
}
async function syncLocked(){
  if(busy)return;busy=true;await updateConnectionUI();
  try{
    let saved=await read();
    if(!saved){await probeBackend();return;}
    const remote=await context();
    if(remote.uid!==saved.uid){await storage('readwrite',s=>s.clear());channel.postMessage('cleared');await render();say('Offline data cleared because the signed-in account changed.');lastSyncError='';return;}
    for(const op of saved.queue){
      if(op.error)break;
      const response=await fetch('/api/v2/sync',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':remote.csrf},body:JSON.stringify(op.payload),signal:AbortSignal.timeout(10000)});
      const result=await response.json();
      if(response.status===401||response.status===403||response.status>=500)throw new Error(result.error||'Sign in again before retrying.');
      if(!response.ok){op.error=result.error||'Synchronization failed.';lastSyncError=op.error;await write(saved);await render();say(op.error);return;}
      saved.queue=saved.queue.filter(x=>x.payload.operationId!==op.payload.operationId);await write(saved);
    }
    const latest=await context();saved.state=latest.state;saved.savedAt=new Date().toISOString();await write(saved);
    lastSyncError='';
    say(saved.queue.length?`${saved.queue.length} change(s) need review.`:'Offline workspace is up to date.');
    if(document.querySelector('#offline-records'))await render();
  }catch(error){lastSyncError=error.message||'Backend unavailable.';say('Backend unavailable. Changes remain on this device. '+error.message);}
  finally{busy=false;await updateConnectionUI();}
}
document.querySelector('#enable-offline')?.addEventListener('click',()=>exclusive(async()=>{
  try{const old=await read();if(old?.uid===uid&&old.queue.length){say('Synchronize or resolve pending changes before refreshing the snapshot.');return;}
    const remote=await context();await write({uid:remote.uid,state:remote.state,queue:[],savedAt:new Date().toISOString()});say('Saved on this device. Open offline workspace to work without the backend.');await updateConnectionUI();
  }catch(error){say(error.message);await updateConnectionUI();}
}));
if(uid){const old=await read();if(old&&old.uid!==uid)await clearOffline();else if(old)sync();else probeBackend();}
document.querySelector('#sync-now')?.addEventListener('click',sync);
document.querySelector('#forget-offline')?.addEventListener('click',async()=>{if(confirm('Clear this device’s offline snapshot and unsynchronized changes?')){await clearOffline();await render();}});
document.querySelector('#export-offline')?.addEventListener('click',async()=>{const saved=await read();if(!saved)return;const url=URL.createObjectURL(new Blob([JSON.stringify(saved.queue,null,2)],{type:'application/json'}));const link=document.createElement('a');link.href=url;link.download='unisync-pending-changes.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
window.addEventListener('online',sync);
window.addEventListener('offline',()=>{backendUp=false;updateConnectionUI();});
if(document.querySelector('#offline-records'))setInterval(sync,30000);

function node(tag,text){const el=document.createElement(tag);el.textContent=text;return el;}
async function render(){
  const host=document.querySelector('#offline-records');if(!host)return;
  host.replaceChildren();const saved=await read();
  document.querySelector('#offline-form').hidden=!saved;
  if(!saved){say('No offline snapshot. Sign in online and choose Save offline workspace.');return;}
  say(`Snapshot ${saved.savedAt}. ${saved.queue.length} pending change(s).`);
  const shown=structuredClone(saved.state);
  for(const op of saved.queue){shown[op.payload.kind][op.payload.data.id]={...shown[op.payload.kind][op.payload.data.id],...op.payload.data};}
  for(const kind of ['tasks','personalEvents','classSessions','subjects','grades','accounts','transactions']){
    const section=node('section','');section.className='card';section.append(node('h3',kind));
    for(const row of Object.values(shown[kind]||{}).filter(x=>!x.archivedAt&&!x.voidedAt)){
      const article=node('article','');article.className='record-row';
      const title=row.title||row.subjectName||row.name||row.description||row.type||row.dayOfWeek||'Record';
      const details=kind==='classSessions'?`${row.dayOfWeek} ${row.startTime}–${row.endTime}`:kind==='transactions'?`${row.date} PHP ${(row.amountCents/100).toFixed(2)}`:kind==='grades'?`${row.score}% / ${row.weight}% weight`:row.dueDate||row.date||'';
      article.append(node('span',`${title} ${details}`));
      if(['tasks','personalEvents'].includes(kind)){
        const button=node('button','Edit');button.type='button';button.className='button outline small';
        button.disabled=saved.queue.some(x=>x.payload.kind===kind&&x.payload.data.id===row.id);
        button.onclick=()=>{const form=document.querySelector('#offline-form');form.reset();form.elements.kind.value=kind;form.elements.id.value=row.id;form.elements.version.value=row.updatedAt||'';form.elements.title.value=row.title;form.elements.date.value=row.dueDate||row.date;form.elements.startTime.value=row.startTime||'';form.elements.endTime.value=row.endTime||'';form.scrollIntoView();};article.append(button);
      }
      section.append(article);
    }
    host.append(section);
  }
  for(const op of saved.queue){
    const box=node('section',`${op.payload.data.title}: ${op.error||'Waiting to synchronize'}`);box.className='notice';
    if(op.error){box.append(node('p','Your change is retained. Copy it before discarding; reload the server version and reapply intentionally.'));
      const discard=node('button','Discard this pending change');discard.onclick=async()=>{if(confirm('Discard this unsynchronized change?')){await exclusive(async()=>{const latest=await read();latest.queue=latest.queue.filter(x=>x.payload.operationId!==op.payload.operationId);await write(latest);});await sync();await render();}};box.append(discard);}
    host.append(box);
  }
}
document.querySelector('#offline-form')?.addEventListener('reset',event=>{event.target.elements.id.value='';event.target.elements.version.value='';});
document.querySelector('#offline-form')?.addEventListener('submit',async event=>{
  event.preventDefault();if(busy){say('Wait for synchronization to finish.');return;}
  await exclusive(async()=>{
  const form=event.target,saved=await read();if(!saved)return;
  const values=Object.fromEntries(new FormData(form)),kind=values.kind;
  const data={id:values.id||crypto.randomUUID().replaceAll('-',''),title:values.title};
  if(kind==='tasks')data.dueDate=values.date;else Object.assign(data,{date:values.date,startTime:values.startTime,endTime:values.endTime});
  if(saved.queue.some(x=>x.payload.kind===kind&&x.payload.data.id===data.id)){say('Synchronize the pending change for this record first.');return;}
  saved.queue.push({payload:{uid:saved.uid,operationId:crypto.randomUUID().replaceAll('-',''),kind,data,expectedVersion:values.version||null}});
  await write(saved);form.reset();await render();
  });
  await sync();
});
await render();

/** Shared real-backend CRUD, with one submit handler per form. */
const $=s=>document.querySelector(s);
const state=JSON.parse($('#workspace-state')?.textContent||'{}');
const key=()=>crypto.randomUUID().replaceAll('-','');
function message(text){const box=$('#toast');box.textContent=text;box.classList.add('visible');setTimeout(()=>box.classList.remove('visible'),5000);}
export async function request(url,data,method='POST'){
  const multipart=data instanceof FormData;
  const response=await fetch(url,{method,headers:{'X-CSRF-Token':$('meta[name="csrf-token"]').content,...(multipart?{}:{'Content-Type':'application/json'})},body:method==='GET'?undefined:multipart?data:JSON.stringify(data),signal:AbortSignal.timeout(90000)});
  const text=await response.text();let result;
  try{result=JSON.parse(text);}catch{throw new Error(response.redirected?'Your session expired. Sign in again.':'The server could not complete this request. Please retry.');}
  if(!response.ok)throw new Error(Object.values(result.fields||{}).join(' ')||result.error||'Unable to save.');
  return result;
}
function fill(form,values){for(const [name,value] of Object.entries(values)){const input=form.elements.namedItem(name);if(input&&typeof value!=='object')input.value=value??'';}}
function fresh(dialog){
  const form=dialog.querySelector('form');if(!form)return;
  form.reset();form.dataset.editKind='';form.dataset.recordId='';form.dataset.operationKey=key();
  for(const option of form.querySelectorAll('select[name=dependencies] option'))option.disabled=false;
  if(form.elements.namedItem('id'))form.elements.namedItem('id').value='';
  if(form.elements.namedItem('idempotencyKey'))form.elements.namedItem('idempotencyKey').value=key();
  form.querySelector('.form-status').textContent='';dialog.dataset.dirty='false';
}
document.addEventListener('click',async event=>{
  const calendarCard=event.target.closest('[data-session-id]');
  if(calendarCard){document.querySelector(`[data-edit="classSessions"][data-id="${CSS.escape(calendarCard.dataset.sessionId)}"]`)?.click();return;}
  const opener=event.target.closest('[data-open]');if(opener){const dialog=document.getElementById(opener.dataset.open);if(dialog)fresh(dialog);}
  const edit=event.target.closest('[data-edit]');
  if(edit){
    const item=state[edit.dataset.edit]?.[edit.dataset.id];if(!item)return;
    const dialog=document.getElementById(edit.dataset.dialog);fresh(dialog);const form=dialog.querySelector('form');
    const values={...item};
    const centsFields={amountCents:'amount',openingBalanceCents:'openingBalance',limitCents:'limit',estimatedCostCents:'estimatedCost',fareCents:'fare',targetCents:'target',monthlyContributionCents:'monthlyContribution'};
    for(const [source,target] of Object.entries(centsFields))if(source in item)values[target]=(item[source]/100).toFixed(2);
    if(edit.dataset.edit==='classSessions')Object.assign(values,state.subjects[item.subjectId],item);
    fill(form,values);form.dataset.editKind=edit.dataset.edit;form.dataset.recordId=item.id;
    if(edit.dataset.edit==='tasks'){
      form.elements.namedItem('subtaskLines').value=(item.subtasks||[]).map(x=>(x.done?'[x] ':'')+x.title).join('\n');
      for(const option of form.elements.namedItem('dependencies').options){option.selected=(item.dependencies||[]).includes(option.value);option.disabled=option.value===item.id;}
      form.elements.namedItem('reminderDate').value=item.reminders?.[0]||'';
    }
    if(form.elements.namedItem('expectedUpdatedAt'))form.elements.namedItem('expectedUpdatedAt').value=item.updatedAt||'';
    dialog.showModal();
  }
  const action=event.target.closest('[data-archive],[data-complete],[data-void],[data-pay-bill],[data-repay]');
  if(!action)return;
  if(action.dataset.payBill){const dialog=$('#pay-bill-modal');fresh(dialog);fill(dialog.querySelector('form'),{billId:action.dataset.payBill});dialog.showModal();return;}
  if(action.dataset.repay){const loan=state.obligations[action.dataset.repay],dialog=$('#transaction-modal');fresh(dialog);fill(dialog.querySelector('form'),{obligationId:loan.id,type:loan.direction==='receivable'?'repayment_received':'repayment_made',merchant:loan.party,accountId:loan.accountId});dialog.showModal();return;}
  if(!action.dataset.complete&&!confirm('Remove this record from active use? History and linked records will be protected.'))return;
  action.disabled=true;
  try{
    if(action.dataset.archive)await request('/api/v2/archive',{kind:action.dataset.archive,id:action.dataset.id});
    else if(action.dataset.void)await request('/api/v2/transaction-revise',{id:action.dataset.void,delete:true});
    else await request('/api/v2/tasks',{id:action.dataset.complete,status:'done'});
    location.reload();
  }catch(error){message(error.message);action.disabled=false;}
});
document.querySelectorAll('.v2-form').forEach(form=>form.addEventListener('submit',async event=>{
  event.preventDefault();if(form.dataset.saving==='true')return;
  form.dataset.saving='true';const button=form.querySelector('[type=submit]'),status=form.querySelector('.form-status');button.disabled=true;status.style.display='block';status.textContent='Saving…';
  let data=Object.fromEntries(new FormData(form));let action=form.dataset.action;
  const recordId=form.dataset.recordId||data.id;
  if(!data.id)data.id=form.dataset.operationKey||key();
  form.dataset.operationKey=data.id;
  if(action==='tasks'){
    data.dependencies=Array.from(form.elements.namedItem('dependencies').selectedOptions,option=>option.value);
    data.subtasks=data.subtaskLines.split('\n').map(x=>x.trim()).filter(Boolean).map(x=>({title:x.replace(/^\[x\]\s*/i,''),done:/^\[x\]/i.test(x)}));
    delete data.subtaskLines;
  }
  if(action==='classes'){
    if(form.closest('dialog').id==='subject-modal')data={...data,subjectId:recordId||undefined,newSubjectId:data.id,sessions:[]};
    else{
      const subjectId=data.subjectId||undefined;
      const session={dayOfWeek:data.dayOfWeek,startTime:data.startTime,endTime:data.endTime,room:data.room,section:data.section,sessionType:data.sessionType,timezone:'Asia/Manila'};
      if(form.dataset.editKind==='classSessions')session.id=recordId;else session.id=data.id;
      data={subjectId,newSubjectId:data.id,subjectName:data.subjectName,subjectCode:data.subjectCode,color:data.color,sessions:[session]};
    }
  }
  if(action==='transactions'&&form.dataset.editKind==='transactions'){action='transaction-revise';data.id=recordId;}
  if(action==='transactions'&&!data.idempotencyKey)data.idempotencyKey=form.dataset.operationKey;
  try{await request('/api/v2/'+action,data);form.closest('dialog').dataset.dirty='false';location.reload();}
  catch(error){status.textContent=error.message;button.disabled=false;form.dataset.saving='false';}
}));
$('#class-modal select[name=subjectId]')?.addEventListener('change',event=>{const subject=state.subjects[event.target.value];if(subject)fill(event.target.form,{subjectName:subject.subjectName,subjectCode:subject.subjectCode,color:subject.color});});
function filterTasks(){const query=$('#task-search').value.toLowerCase(),filter=$('#task-filter').value;const today=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Manila',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());document.querySelectorAll('.task-row').forEach(row=>row.hidden=!row.textContent.toLowerCase().includes(query)||(filter==='overdue'?! (row.dataset.due<today&&row.dataset.status!=='done'):filter&&row.dataset.status!==filter));}
$('#task-search')?.addEventListener('input',filterTasks);$('#task-filter')?.addEventListener('change',filterTasks);
let fingerprint='';
function importRow(value={}){
  const row=document.createElement('div');row.className='review-row';
  for(const [name,title] of [['subjectCode','Subject code'],['subjectName','Subject name'],['dayOfWeek','Day'],['startTime','Starts'],['endTime','Ends'],['room','Room'],['section','Section']]){
    const label=document.createElement('label');label.textContent=title;
    const input=document.createElement(name==='dayOfWeek'?'select':'input');input.name=name;
    if(name==='dayOfWeek'){input.add(new Option('Choose day',''));for(const day of ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'])input.add(new Option(day,day));}
    else input.type=name.endsWith('Time')?'time':'text';
    input.value=value[name]==='Unresolved'?'':value[name]||'';input.required=['subjectName','dayOfWeek','startTime','endTime'].includes(name);label.append(input);row.append(label);
  }
  const remove=document.createElement('button');remove.type='button';remove.className='text-button';remove.textContent='Remove';remove.onclick=()=>row.remove();row.append(remove);$('#import-rows').append(row);
}
$('#extract-schedule')?.addEventListener('click',async event=>{
  const file=$('#import-file').files[0],status=$('#import-status');if(!file){status.textContent='Choose a document first.';return;}
  event.target.disabled=true;status.textContent='Extracting your schedule locally…';
  try{const data=new FormData();data.append('file',file);data.append('kind','schedule');const result=await request('/api/v2/documents/extract',data);fingerprint=result.fingerprint;$('#import-rows').replaceChildren();for(const row of result.parsed.rows)importRow(row);if(!result.parsed.rows.length)importRow();status.textContent=[...result.warnings,...result.parsed.warnings].join(' ')||'Review each meeting before saving.';}
  catch(error){status.textContent=error.message;}finally{event.target.disabled=false;}
});
$('#add-import-row')?.addEventListener('click',()=>importRow());
$('#save-import')?.addEventListener('click',async event=>{
  if(!fingerprint){$('#import-status').textContent='Upload a valid document first.';return;}
  if([...$('#import-rows').querySelectorAll('input,select')].some(input=>!input.reportValidity()))return;
  event.target.disabled=true;const rows=[...$('#import-rows').children].map(row=>Object.fromEntries([...row.querySelectorAll('input,select')].map(input=>[input.name,input.value])));
  try{await request('/api/v2/schedule-confirm',{rows,fingerprint});location.reload();}catch(error){$('#import-status').textContent=error.message;event.target.disabled=false;}
});
$('#extract-receipt')?.addEventListener('click',async event=>{
  const file=$('#receipt-file').files[0],status=$('#receipt-status');if(!file){status.textContent='Choose a receipt.';return;}
  event.target.disabled=true;status.textContent='Extracting receipt locally…';
  try{const data=new FormData();data.append('file',file);data.append('kind','receipt');const result=await request('/api/v2/documents/extract',data);$('#receipt-modal').close();const dialog=$('#transaction-modal');fresh(dialog);fill(dialog.querySelector('form'),{...result.parsed,receiptId:result.receiptId});dialog.querySelector('.form-status').textContent=result.parsed.warnings.join(' ');dialog.showModal();}
  catch(error){status.textContent=error.message;}finally{event.target.disabled=false;}
});
// #target-form is handled by grades.js on the redesigned /app/grades module
document.querySelectorAll('.record-form').forEach(form=>form.addEventListener('submit',async event=>{event.preventDefault();const button=form.querySelector('button'),status=form.querySelector('.form-status');button.disabled=true;status.textContent='Saving…';try{await request(form.dataset.endpoint,Object.fromEntries(new FormData(form)));status.textContent='Saved.';}catch(error){status.textContent=error.message;}finally{button.disabled=false;}}));
$('#approve-plan-v2-btn')?.addEventListener('click',async event=>{event.target.disabled=true;try{await request('/api/v2/plan-approve',{});location.reload();}catch(error){message(error.message);event.target.disabled=false;}});
document.querySelectorAll('.logout').forEach(button=>button.addEventListener('click',async()=>{if(!await (await import('./offline.js')).canLogout())return;button.disabled=true;try{await request('/auth/logout',{});await (await import('./offline.js')).clearOffline();localStorage.removeItem('unisync-trusted');location.assign('/login');}catch(error){message(error.message);button.disabled=false;}}));
$('#delete-request-form')?.addEventListener('submit',async event=>{event.preventDefault();try{const result=await request('/api/v2/privacy/delete-request',{confirmation:$('#delete-confirm-input').value});$('#delete-status').textContent=result.message;}catch(error){$('#delete-status').textContent=error.message;}});
$('#notifications')?.addEventListener('click',()=>{
  const dialog=$('#reminders-dialog');dialog.showModal();
});

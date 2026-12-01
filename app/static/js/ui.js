document.querySelector('.menu-toggle')?.addEventListener('click',e=>{const open=document.querySelector('#mobile-nav').classList.toggle('open');e.currentTarget.setAttribute('aria-expanded',open);});
document.querySelectorAll('#mobile-nav a').forEach(a=>a.addEventListener('click',()=>{document.querySelector('#mobile-nav').classList.remove('open');document.querySelector('.menu-toggle').setAttribute('aria-expanded','false');}));
const sidebar=document.querySelector('.sidebar');
const backdrop=document.querySelector('#sidebar-backdrop');
const moreSheet=document.querySelector('#mobile-more-sheet');
const moreToggle=document.querySelector('#mobile-more-toggle');
function toggleDrawer(force){
  if(!sidebar)return;
  const open=typeof force==='boolean'?force:!sidebar.classList.contains('open');
  sidebar.classList.toggle('open',open);
  backdrop?.classList.toggle('visible',open);
}
function toggleMoreSheet(force){
  if(!moreSheet)return;
  const open=typeof force==='boolean'?force:moreSheet.hidden;
  moreSheet.hidden=!open;
  backdrop?.classList.toggle('visible',open);
  moreToggle?.setAttribute('aria-expanded',String(open));
}
document.querySelector('.sidebar-toggle')?.addEventListener('click',()=>toggleDrawer());
moreToggle?.addEventListener('click',()=>toggleMoreSheet());
document.querySelector('#mobile-more-close')?.addEventListener('click',()=>toggleMoreSheet(false));
backdrop?.addEventListener('click',()=>{toggleDrawer(false);toggleMoreSheet(false);});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){toggleDrawer(false);toggleMoreSheet(false);}});

window.unisyncToast=function(msg,kind='info'){
  let host=document.querySelector('#toast-host');
  if(!host){host=document.createElement('div');host.id='toast-host';host.className='toast-host';document.body.appendChild(host);}
  const el=document.createElement('div');el.className=`toast-item is-${kind}`;el.textContent=msg;
  host.appendChild(el);
  setTimeout(()=>{el.classList.add('is-leaving');setTimeout(()=>el.remove(),220);},2600);
};
const syncBtn=document.querySelector('#sync-status');
const syncPop=document.querySelector('#sync-popover');
function setSyncPopover(open){
  if(!syncBtn||!syncPop)return;
  const next=typeof open==='boolean'?open:syncPop.hidden;
  syncPop.hidden=!next;
  syncBtn.setAttribute('aria-expanded',String(next));
}
syncBtn?.addEventListener('click',e=>{e.stopPropagation();setSyncPopover();});
document.addEventListener('click',e=>{if(syncPop&&!syncPop.hidden&&!syncPop.contains(e.target)&&e.target!==syncBtn)setSyncPopover(false);});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&syncPop&&!syncPop.hidden)setSyncPopover(false);});
if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{});
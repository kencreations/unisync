import {initializeApp} from 'https://www.gstatic.com/firebasejs/11.10.0/firebase-app.js';
import {getAuth,setPersistence,browserSessionPersistence} from 'https://www.gstatic.com/firebasejs/11.10.0/firebase-auth.js';
const config=JSON.parse(document.querySelector('#firebase-config').textContent);
export const app=config.apiKey&&config.projectId?initializeApp(config):null;
export const auth=app?getAuth(app):null;
let prepared;
export async function prepare(){if(!auth)throw new Error('Google authentication is not configured.');prepared??=setPersistence(auth,browserSessionPersistence);await prepared;}
export async function clearCache(){
  localStorage.removeItem('unisync-trusted');
  if(!app)return;
  const sdk=await import('https://www.gstatic.com/firebasejs/11.10.0/firebase-firestore.js');
  const db=sdk.initializeFirestore(app,{localCache:sdk.memoryLocalCache()});
  await sdk.terminate(db);await sdk.clearIndexedDbPersistence(db);
}
export async function post(url,data){
  const response=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':document.querySelector('meta[name="csrf-token"]').content},body:JSON.stringify(data),signal:AbortSignal.timeout(45000)});
  const body=await response.json();if(!response.ok)throw new Error(body.error||'Unable to complete sign-in. Please retry.');return body;
}

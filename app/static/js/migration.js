import {post} from './http.js';
const button=document.querySelector('#migrate'),status=document.querySelector('#migration-status');
button.addEventListener('click',async()=>{button.disabled=true;status.textContent='Importing your existing records…';try{const result=await post('/auth/migrate',{});location.assign(result.redirect);}catch(error){status.textContent=error.message;button.disabled=false;}});

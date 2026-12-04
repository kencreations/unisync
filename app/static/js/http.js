export async function post(url,data){
  const response=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':document.querySelector('meta[name="csrf-token"]').content},body:JSON.stringify(data),signal:AbortSignal.timeout(45000)});
  const body=await response.json();if(!response.ok){const error=new Error(Object.values(body.fields||{}).join(' ')||body.error||'Unable to save. Please retry.');error.code=body.code;error.linkRequired=body.linkRequired;throw error;}return body;
}

const form=document.querySelector('#attempt-form');
if(form?.dataset.active==='1'){
 const status=document.querySelector('#save-status'), timer=document.querySelector('#timer');
 const started=performance.now(), remaining=Number(timer.dataset.deadline)-Number(timer.dataset.serverTime);
 let chain=Promise.resolve(), closing=false, latestFailure=false, lastAttempt=0;
 function snapshot(){const answers={};for(const [k,v] of new FormData(form))if(k.startsWith('q_')) answers[k.slice(2)]=Number(v);return answers;}
 function save(submit=false){lastAttempt=performance.now();const answers=snapshot(); chain=chain.catch(()=>{}).then(async()=>{try{status.textContent=submit?'Submitting…':'Saving…';const res=await fetch(location.pathname,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':form.elements.csrf.value},body:JSON.stringify({answers,submit})});const data=await res.json();if(!res.ok)throw Error(data.error||'Save failed.');latestFailure=false; status.textContent='Saved'; if(data.submitted)location.reload();}catch(error){latestFailure=true;status.textContent='Not saved: '+error.message+' Check your connection and select an answer again or retry submission.';closing=false;}});return chain;}
 form.addEventListener('change',()=>save());
 form.addEventListener('submit',e=>{e.preventDefault();if(!closing){closing=true;save(true);}});
 function tick(){const seconds=Math.max(0,Math.ceil(remaining-(performance.now()-started)/1000));timer.textContent='Time remaining: '+Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0');if(seconds===0&&!closing&&performance.now()-lastAttempt>5000){closing=true;save(true);}}
 tick();setInterval(tick,1000);
 window.addEventListener('beforeunload',e=>{if(latestFailure){e.preventDefault();e.returnValue='';}});
}

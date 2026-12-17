(()=>{"use strict";
const endpoint="https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-newsletter",el=id=>document.getElementById(id);
const msg=s=>{el("status").textContent=s;};
async function call(data){const r=await fetch(endpoint,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data),credentials:"omit",referrerPolicy:"no-referrer"});if(!r.ok)throw Error("unavailable");return r.json();}
const link=location.hash.match(/^#(confirm|unsubscribe)=([a-f0-9]{64})$/);
if(link){
 history.replaceState(null,"",location.pathname);
 const action=link[1],button=el("action");button.hidden=false;button.textContent=action==="confirm"?"Confirm my subscription":"Unsubscribe from GoodWorld Daily";msg(action==="confirm"?"Confirm to start receiving the daily newsletter.":"Click to stop receiving the daily newsletter.");
 button.addEventListener("click",async()=>{button.disabled=true;try{const r=await call({action,token:link[2]});msg(r.state==="confirmed"?"Subscription confirmed. Welcome to GoodWorld Daily!":r.state==="unsubscribed"?"You are unsubscribed.":"This confirmation link has expired or has already been used.");button.hidden=true;}catch{msg("The service is temporarily unavailable. Please try again.");button.disabled=false;}});
 return;
}
if(location.hash)history.replaceState(null,"",location.pathname);
call({action:"status"}).then(r=>{if(r.ready){el("signup").hidden=false;el("submit").disabled=false;msg("");}else msg("Email subscriptions are not available right now. You can still read today’s edition or subscribe via RSS.");}).catch(()=>msg("Email subscriptions are temporarily unavailable. Please try again later."));
el("signup").addEventListener("submit",async e=>{e.preventDefault();el("submit").disabled=true;try{const r=await call({action:"subscribe",email:el("email").value,consent:el("consent").checked,website:el("website").value});if(r.state==="accepted"){msg("If this address can be subscribed, a confirmation email will be sent. Please check your inbox and spam folder. You will not receive the newsletter until you confirm.");el("signup").reset();el("signup").hidden=true;}else{msg("Subscriptions are temporarily at capacity. Please try again later.");el("submit").disabled=false;}}catch{msg("Could not submit. Please check your email address and try again.");el("submit").disabled=false;}});
})();
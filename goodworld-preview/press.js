"use strict";
(function(){
 const form=document.getElementById("pressForm");
 if(!form)return;
 const status=document.getElementById("pressStatus"),submit=document.getElementById("pressSubmit");
 const db=window.supabase?.createClient("https://jdmpmrhyjitmjyjuhtds.supabase.co","sb_publishable_Mi4xc0jwt_MFKhjKWZ1Vpw_bG6VPp3_");
 form.addEventListener("submit",async e=>{
  e.preventDefault();
  if(!form.reportValidity()||submit.disabled)return;
  if(!db){status.textContent="The form is temporarily unavailable. Please email our editorial team.";return;}
  const fd=new FormData(form),get=k=>String(fd.get(k)||"").trim();
  const message=["GOODWORLD PRESS NETWORK: story proposal","Name: "+get("name"),"Organization: "+(get("organization")||"Independent contributor"),"Country / location: "+get("location"),"Headline: "+get("headline"),"What happened and why it matters: "+get("details"),"Evidence / original source: "+(get("evidence")||"Not supplied"),"Photo / material links: "+(get("photos")||"Not supplied"),"Photo rights: "+get("rights"),"Contact permission: editorial review and reply only"].join("\n");
  if(message.length>3500){status.textContent="Please shorten your proposal to fit the form, or email us.";return;}
  submit.disabled=true;status.textContent="Sending…";
  try{
   const {data,error}=await db.rpc("submit_goodworld_feedback",{p_topic:"source",p_message:message,p_email:get("email"),p_story_url:null,p_website:get("website")});
   if(error||data?.accepted!==true)throw Error("submission");
   form.reset();status.textContent="Thank you. Your proposal has been received for editorial review. Publication is not guaranteed.";
   window.GWAnalytics?.track("press_proposal_sent",{section:"press_network"});
  }catch{status.textContent="We could not receive your proposal. Please try again later or email goodworldeditorial@gmail.com.";}
  finally{submit.disabled=false;}
 });
})();
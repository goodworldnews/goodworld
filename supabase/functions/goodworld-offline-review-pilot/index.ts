import {createRemoteJWKSet,jwtVerify} from "npm:jose@6.1.0";
import {createClient} from "npm:@supabase/supabase-js@2.49.4";
const sb=createClient(Deno.env.get("SUPABASE_URL")!,Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!,{auth:{persistSession:false,autoRefreshToken:false}});
const jwks=createRemoteJWKSet(new URL("https://token.actions.githubusercontent.com/.well-known/jwks"));
const out=(status:number,data:unknown)=>Response.json(data,{status,headers:{"Cache-Control":"no-store"}});
Deno.serve(async req=>{
 if(req.method!=="POST")return out(405,{error:"Method"});
 let p;
 try{
  const a=req.headers.get("authorization")||"";
  if(!a.startsWith("Bearer "))return out(401,{error:"Unauthorized"});
  p=(await jwtVerify(a.slice(7),jwks,{issuer:"https://token.actions.githubusercontent.com",audience:"https://www.goodworld.news/offline-review-pilot",algorithms:["RS256"],maxTokenAge:"10 min"})).payload;
 }catch{return out(401,{error:"Unauthorized"});}
 if(p.repository_id!=="1481989089"||p.repository_owner_id!=="364361628"||p.repository!=="goodworldnews/goodworld"||p.ref!=="refs/heads/main"||p.workflow_ref!=="goodworldnews/goodworld/.github/workflows/goodworld-offline-review.yml@refs/heads/main"||!["push","schedule","workflow_dispatch"].includes(String(p.event_name)))return out(403,{error:"Forbidden"});
 const run=String(p.run_id)+":"+String(p.run_attempt);
 if(!/^[0-9]{1,20}:[0-9]{1,6}$/.test(run))return out(403,{error:"Run identity"});
 try {
  const raw=await req.text();
  if(raw.length>80000)return out(413,{error:"Payload too large"});
  const q=JSON.parse(raw);
  if(!q||!["probe","claim","save","fail"].includes(q.action))return out(400,{error:"Action"});
  if(["save","fail"].includes(q.action)&&!(/^[a-f0-9-]{36}$/.test(q.id||"")))return out(400,{error:"Claim"});
  const payload=q.action==="save"?{id:q.id,title:q.title,summary:q.summary,body:q.body}:q.action==="fail"?{id:q.id,reason:q.reason}:{};
  if(q.action==="save"&&!["title","summary","body"].every(k=>typeof q[k]==="string"))return out(400,{error:"Fields"});
  const {data,error}=await sb.rpc("goodworld_offline_review_pilot",{p_action:q.action,p_run:run,p_payload:payload});
  if(error)return out(503,{error:"Worker unavailable"});
  return out(200,data);
 }catch{return out(500,{error:"Request failed"});}
});
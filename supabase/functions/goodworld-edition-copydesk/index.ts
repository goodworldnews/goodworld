import {createRemoteJWKSet,jwtVerify} from "npm:jose@6.1.0";
import {createClient} from "npm:@supabase/supabase-js@2.49.4";

const sb=createClient(Deno.env.get("SUPABASE_URL")!,Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!,
  {auth:{persistSession:false,autoRefreshToken:false}});
const jwks=createRemoteJWKSet(new URL("https://token.actions.githubusercontent.com/.well-known/jwks"));
const out=(status:number,data:unknown)=>Response.json(data,{status,headers:{"Cache-Control":"no-store"}});
const workflow="goodworldnews/goodworld/.github/workflows/goodworld-edition-copydesk.yml@refs/heads/main";
const audience="https://www.goodworld.news/edition-copydesk";
Deno.serve(async req=>{
  if(req.method!=="POST")return out(405,{error:"Method"});
  let p;
  try {
    const a=req.headers.get("authorization")||"";
    if(!a.startsWith("Bearer "))return out(401,{error:"Unauthorized"});
    p=(await jwtVerify(a.slice(7),jwks,{issuer:"https://token.actions.githubusercontent.com",audience,
      algorithms:["RS256"],maxTokenAge:"7 min",requiredClaims:["exp","iat","run_id","run_attempt"]})).payload;
  }catch{return out(401,{error:"Unauthorized"});}
  if(p.repository_id!=="1481989089"||p.repository_owner_id!=="364361628"||
     p.repository!=="goodworldnews/goodworld"||p.ref!=="refs/heads/main"||p.workflow_ref!==workflow||
     !["push","workflow_run","workflow_dispatch"].includes(String(p.event_name)))return out(403,{error:"Forbidden"});
  try {
    if(Number(req.headers.get("content-length")||"0")>80000)return out(413,{error:"Size"});
    const raw=await req.text();
    if(raw.length>80000)return out(413,{error:"Size"});
    const q=JSON.parse(raw);
    if(!q||!["plan","take","finish"].includes(q.action)||!Number.isInteger(q.slot)||q.slot<0||q.slot>12||
      (q.action==="plan")!==(q.slot===0))return out(400,{error:"Request"});
    const run=String(p.run_id)+":"+String(p.run_attempt)+":"+String(q.slot);
    if(!/^[0-9]{1,20}:[0-9]{1,6}:([0-9]|1[0-2])$/.test(run))return out(403,{error:"Worker"});
    let payload:Record<string,unknown>={};
    if(q.action==="take") {
      if(!/^\d{4}-\d{2}-\d{2}$/.test(q.day||""))return out(400,{error:"Day"});
      payload={day:q.day};
    } else if(q.action==="finish") {
      if(!/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(q.ticket||"")||
        !["alternative","flagged","error"].includes(q.state))return out(400,{error:"Result"});
      if(q.state==="alternative"&&(!Array.isArray(q.result)||q.result.length!==3||
        !q.result.every((s:unknown)=>typeof s==="string")))return out(400,{error:"Fields"});
      payload={ticket:q.ticket,state:q.state,details:q.details,result:q.state==="alternative"?q.result:null};
    }
    const {data,error}=await sb.rpc("goodworld_edition_copydesk",{p_action:q.action,p_run:run,p_payload:payload});
    if(error)return out(503,{error:"Worker unavailable"});
    return out(200,data);
  }catch{return out(400,{error:"Request failed"});}
});

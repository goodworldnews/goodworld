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
    if(Number(req.headers.get("content-length")||"0")>640)return out(413,{error:"Size"});
    const raw=await req.text();
    if(raw.length>640)return out(413,{error:"Size"});
    const q=JSON.parse(raw);
    if(!q||!["scan","plan","take","finish"].includes(q.action))return out(400,{error:"Request"});
    const coordinator=q.action==="scan"||q.action==="plan";
    const slot=coordinator?0:q.slot;
    if(!Number.isInteger(slot)||(!coordinator&&(slot<1||slot>8)))return out(400,{error:"Slot"});
    const {action,slot:provided,...payload}=q;
    if(coordinator && Object.keys(q).length!==1)return out(400,{error:"Shape"});
    if(action==="take" && (Object.keys(payload).length!==1||!/^\d{4}-\d{2}-\d{2}$/.test(payload.day)))return out(400,{error:"Day"});
    if(action==="finish" && (Object.keys(payload).length!==4||!["ticket","state","reason","field"].every(
      k=>typeof payload[k]==="string" && /^[a-z0-9-]{1,36}$/.test(payload[k]))))return out(400,{error:"Result"});
    const run=String(p.run_id)+":"+String(p.run_attempt)+":"+slot;
    if(!/^[0-9]{1,20}:[0-9]{1,6}:[0-8]$/.test(run))return out(403,{error:"Run"});
    const {data,error}=await sb.rpc("goodworld_edition_copydesk",{p_action:action,p_run:run,p_payload:payload});
    if(error||!data)return out(503,{error:"Screen unavailable"});
    if(action==="scan")return ["stored","waiting"].includes(data.status)?out(200,{status:data.status}):out(503,{error:"Scan unavailable"});
    if(action==="plan")return out(200,{day:data.day,workers:data.workers});
    if(action==="finish")return out(200,{saved:data.saved===true});
    if(data.available!==true)return out(200,{available:false});
    return out(200,{available:true,ticket:data.ticket,lang:data.lang,original:data.original,draft:data.draft});
  }catch{return out(400,{error:"Request failed"});}
});

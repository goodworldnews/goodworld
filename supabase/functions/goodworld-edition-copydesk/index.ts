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
    if(Number(req.headers.get("content-length")||"0")>128)return out(413,{error:"Size"});
    const raw=await req.text();
    if(raw.length>128)return out(413,{error:"Size"});
    const q=JSON.parse(raw);
    if(!q||q.action!=="scan"||Object.keys(q).length!==1)return out(400,{error:"Request"});
    const run=String(p.run_id)+":"+String(p.run_attempt)+":0";
    if(!/^[0-9]{1,20}:[0-9]{1,6}:0$/.test(run))return out(403,{error:"Run"});
    const {data,error}=await sb.rpc("goodworld_edition_copydesk",{p_action:"scan",p_run:run,p_payload:{}});
    if(error||!data||!["stored","waiting"].includes(data.status))return out(503,{error:"Scan unavailable"});
    return out(200,{status:data.status});
  }catch{return out(400,{error:"Request failed"});}
});

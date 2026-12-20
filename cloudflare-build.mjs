// Cloudflare Workers Static Assets: preserve the existing public URL scheme.
// Build in an isolated output directory; never delete source articles or translations.
import fs from "node:fs/promises";
import path from "node:path";
import {execFileSync} from "node:child_process";

const source=path.resolve("goodworld-preview");
const dest=path.resolve("cloudflare-dist");
const revision=process.env.WORKERS_CI_COMMIT_SHA||execFileSync("git",["rev-parse","HEAD"],{encoding:"utf8"}).trim();
execFileSync(process.execPath,["goodworld-preview/build-seo.mjs"],{
  stdio:"inherit",
  env:{...process.env,GOODWORLD_OUTPUT_DIR:source,RENDER_GIT_COMMIT:revision}
});

const buildOnly=new Set(["build-seo.mjs","optimize-photos.mjs","localized-seo.mjs","seo-links.mjs","seo-locales-extra.mjs","category-seo.mjs","new-topics.mjs"]);
function excluded(relative){
  const parts=relative.split("/");
  return parts.some(p=>p==="node_modules"||p===".git"||p===".goodworld-image-cache"||/^\.env(?:\.|$)/i.test(p))||
    buildOnly.has(relative)||/\.(?:pem|key)$/i.test(relative)||relative==="_redirects"||relative==="_headers";
}
const files=new Set();
let bytes=0;
async function copy(dir,relative=""){
  for(const entry of await fs.readdir(dir,{withFileTypes:true})){
    const rel=relative?relative+"/"+entry.name:entry.name;
    if(excluded(rel))continue;
    const src=path.join(dir,entry.name),dst=path.join(dest,rel);
    if(entry.isDirectory()){await copy(src,rel);continue;}
    if(!entry.isFile())throw Error("Unexpected non-regular asset: "+rel);
    const stat=await fs.stat(src);
    if(stat.size>25*1024*1024)throw Error("Cloudflare asset exceeds 25 MiB: "+rel);
    if(files.size>=20000)throw Error("Free asset limit would be exceeded; preserve existing deployment.");
    await fs.mkdir(path.dirname(dst),{recursive:true});
    await fs.copyFile(src,dst);
    files.add(rel);bytes+=stat.size;
  }
}
function makeRoutes(files){
  const rules=[];
  for(const file of [...files].sort()){
    if(file!=="index.html"&&!file.endsWith("/index.html"))continue;
    const full="/"+file.split("/").map(encodeURIComponent).join("/");
    const dir=full.slice(0,-"index.html".length);
    rules.push(dir+" "+full+" 200");
    if(dir!=="/"&&!files.has(file.slice(0,-"/index.html".length)))rules.push(dir.slice(0,-1)+" "+dir+" 301");
  }
  if(rules.length>2000||rules.some(r=>r.length>1000))throw Error("Static route rules exceed Cloudflare limits.");
  return rules;
}
function validateSitemap(xml,files){
  const urls=[...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m=>m[1]);
  if(!urls.length)throw Error("Empty sitemap");
  for(const url of urls){
    const u=new URL(url);
    if(u.origin!=="https://www.goodworld.news")throw Error("Unexpected sitemap origin: "+u.origin);
    const pathname=decodeURIComponent(u.pathname).slice(1);
    const file=pathname.endsWith("/")||pathname===""?pathname+"index.html":pathname;
    if(!files.has(file))throw Error("Sitemap URL missing from static output: "+file);
  }
  return urls.length;
}
// Only our generated scratch directory may be replaced.
await fs.rm(dest,{recursive:true,force:true});
await fs.mkdir(dest,{recursive:true});
await copy(source);
for(const required of ["index.html","sitemap.xml","news-sitemap.xml","feed.xml","build-info.json","newsletter-edition.json","dashboard/index.html","rss/index.html"]){
  if(!files.has(required))throw Error("Required public asset missing: "+required);
}
const count=validateSitemap(await fs.readFile(path.join(dest,"sitemap.xml"),"utf8"),files);
const rules=makeRoutes(files);
await fs.writeFile(path.join(dest,"_redirects"),rules.join("\n")+"\n","utf8");
await fs.writeFile(path.join(dest,"_headers"),"https://:version.:subdomain.workers.dev/*\n  X-Robots-Tag: noindex\n/optimized-photos/*\n  Cache-Control: public, max-age=31556952, immutable\n","utf8");
console.log(JSON.stringify({cloudflare_static_assets:files.size,sitemap_urls:count,static_routes:rules.length,asset_bytes:bytes,commit:revision}));

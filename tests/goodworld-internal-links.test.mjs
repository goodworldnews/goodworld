import test from "node:test";
import assert from "node:assert/strict";
import {TOPICS,articleBody,buildStoryLinks,navigationStory} from "../goodworld-preview/seo-links.mjs";

const story=(day,title,category="Technology for Good")=>({
 slug:"article-"+day,published_at:new Date(Date.UTC(2026,1,day)).toISOString(),title,category
});
const escape=s=>s.replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");

test("historical sections have active hubs without mutating editorial records",()=>{
 for(const [category,slug] of [["Animals","animal-rescues"],["Nature & Planet","nature-returns"],
  ["Science & Health","medical-miracles"],["Innovation","technology-for-good"]]){
  const original=Object.freeze(story(1,"Title",category));
  const result=navigationStory(original);
  assert.equal(TOPICS[result.category],slug);
  assert.equal(original.category,category);
  assert.equal(result.slug,original.slug);
  assert.equal(navigationStory(result),result);
 }
});

test("specific subjects can cross sections, but not languages or publication gates",()=>{
 const a=story(1,"A new oyster reef"),b=story(2,"Recycled oyster shells","Nature Returns");
 const c=story(3,"Wetlands recover","Nature Returns"),local=[{s:a},{s:c}];
 assert.equal(buildStoryLinks([a,b,c])(a).context,b);
 const links=buildStoryLinks(local,x=>x.s)(a);
 assert.equal(links.context,undefined);
 assert.deepEqual(links.related,[local[1]]);
 assert.deepEqual(buildStoryLinks([a])(a).related,[]);
});

test("do not infer a subject from ambiguous terms or two summaries",()=>{
 for(const [x,y] of [["Elephant seal returns","Elephant reaches sanctuary"],
   ["Wildlife trafficking seizures","New treatment for seizures"],["One team","Another team"]]){
  const a=story(1,x),b=story(2,y);
  a.summary=b.summary="An oyster reef";
  assert.equal(buildStoryLinks([a,b])(a).context,undefined);
 }
});

test("neighbours stay reachable in both directions without duplicate links",()=>{
 const rows=Array.from({length:14},(_,i)=>story(i+1,"Voyager 1 update "+i,i%2?"AI for Good":"Technology for Good"));
 const make=buildStoryLinks([...rows].reverse());
 for(const [i,s] of rows.entries()){
  const {context,related}=make(s);
  const links=new Set([context,...related]);
  assert.equal(links.size,7);
  assert(!links.has(s)&&!links.has(undefined));
  for(const j of [i-2,i-1,i+1,i+2])if(rows[j])assert(links.has(rows[j]));
 }
});

test("escape both title and text, link once, leave article paragraphs intact",()=>{
 const dest={href:"/stories/related.html",title:'Voyager 1 & "space" <script>'};
 const text="Voyager 1 < 2\n\nVoyager 1";
 const linked=articleBody(text,dest,"Related",escape);
 assert.equal(linked.match(/data-gw-context/g).length,1);
 assert(!linked.includes("<script>"));
 assert.equal(linked.replace(/<a [^>]+>|<\/a>/g,""),articleBody(text,null,"Related",escape));
 const other=articleBody("Texte & image",dest,"Autres",escape);
 assert(other.includes('<p>Texte &amp; image</p>'));
 assert(other.includes('Autres · <a data-gw-context'));
 assert(!other.includes("<script>"));
});

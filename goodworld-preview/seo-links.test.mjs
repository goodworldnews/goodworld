import assert from "node:assert/strict";
import {relatedStories,archiveLanguageLinks} from "./seo-links.mjs";
const items=Array.from({length:35},(_,i)=>({slug:"story-"+i,published_at:new Date(2026,0,i+1).toISOString(),category:"cat-"+i%7}));
const inbound=new Set();
for(const s of items){const links=relatedStories(s,items);assert.equal(links.length,6);assert.equal(new Set(links.map(x=>x.slug)).size,links.length);assert(!links.some(x=>x.slug===s.slug));for(const x of links)inbound.add(x.slug);}
assert.equal(inbound.size,items.length);
assert.deepEqual(relatedStories(items[0],[items[0]]),[]);
assert.equal(relatedStories(items[0],items.map(s=>({s})),x=>x.s).length,6);
assert(archiveLanguageLinks(["en","de"],"de",l=>l==="en"?"/stories/":"/"+l+"/stories/").includes('href="/de/stories/" aria-current="page"'));
console.log("SEO link tests passed");

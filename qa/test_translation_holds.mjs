// Network-free integration check of the actual deploy-only override stage.
import {strict as assert} from 'node:assert';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';

const code=await fs.readFile(new URL('../goodworld-preview/build-seo.mjs',import.meta.url),'utf8');
const start=code.indexOf('const reviewHolds = ');
const end=code.indexOf('// Audit the actual deploy-time files',start);
assert(start>0 && end>start);
const root=await fs.mkdtemp(path.join(os.tmpdir(),'gw-holds-'));
const stories=[{id:'one',slug:'a',published_at:'2026-12-23T08:00:00Z',title:'Original title',summary:'Original summary',body:'Original body'},
               {id:'two',slug:'b',published_at:'2026-12-23T08:00:00Z',title:'Other original',summary:'Another summary',body:'Another body'}];
const make=(story)=>({title:'Un título de prueba',body:'Un cuerpo de prueba',summary:'Un resumen de prueba',original_title:story.title,original_body:story.body,original_summary:story.summary,ai_postedited_fields:['title','summary','body']});
let entries=[{story_id:'one',language:'es'}];
const fetch=async url=>{
 assert.equal(url.pathname,'/rest/v1/goodworld_translation_holds');
 return {ok:true,json:async()=>entries};
};
const apply=Function('fs','path','OUT','LOCALIZED','CATEGORY_LABELS','API','PUBLIC_KEY','fetch','process',
 '"use strict";'+code.slice(start,end)+';return applyEditorialOverrides;')(
 fs,path,root,{es:{},de:{}},{},'https://example.invalid/rest/v1/goodworld_stories','test',fetch,{env:{}});
const file=lang=>path.join(root,'translations',lang+'.json');
const read=async lang=>JSON.parse(await fs.readFile(file(lang),'utf8'));
try {
 await fs.mkdir(path.join(root,'translations'));
 for(const language of ['es','de'])await fs.writeFile(file(language),JSON.stringify({language,stories:{one:make(stories[0]),two:make(stories[1])}}));
 await apply(stories);
 assert.deepEqual((await read('es')).held_for_review,['one']);
 assert(!(await read('es')).stories.one);
 assert((await read('es')).stories.two);
 assert((await read('de')).stories.one);
 entries=[];
 const fixed=await read('es');
 fixed.stories.one=make(stories[0]);
 await fs.writeFile(file('es'),JSON.stringify(fixed));
 await apply(stories);
 assert.deepEqual((await read('es')).held_for_review,[]);
 assert((await read('es')).stories.one);
 entries=null;
 await assert.rejects(apply(stories),/Invalid translation holds/);
 console.log('Isolated hold, fallback and corrected release passed.');
} finally {await fs.rm(root,{recursive:true,force:true})}

// Stable, duplicate-free links to nearby news and recent relevant news.
// Every non-singleton archive has bidirectional chronological coverage.
export function relatedStories(current,items,unwrap=x=>x){
 const ordered=items.slice().sort((a,b)=>Date.parse(unwrap(b).published_at)-Date.parse(unwrap(a).published_at)||unwrap(a).slug.localeCompare(unwrap(b).slug));
 const idx=ordered.findIndex(x=>unwrap(x).slug===current.slug);
 const chosen=new Map();
 function add(x){if(x&&unwrap(x).slug!==current.slug&&!chosen.has(unwrap(x).slug)&&chosen.size<6)chosen.set(unwrap(x).slug,x)}
 const same=ordered.filter(x=>unwrap(x).category===current.category),i=same.findIndex(x=>unwrap(x).slug===current.slug);
 if(i>=0){add(same[i-1]);add(same[i+1]);}
 if(idx>=0){add(ordered[idx-1]);add(ordered[idx+1]);}
 // Reserve a slot for the latest story in the section, then prefer
 // distinctive words shared with the article over recency alone.
 add(same[0]);
 if(chosen.size<6){
  const skip=new Set("after their there these those first years world about under through helps before again people could found opens brings since other across".split(" "));
  const words=s=>new Set((s.title||"").toLowerCase().match(/[a-z]{5,}/g)?.filter(w=>!skip.has(w))||[]);
  const topic=words(current);
  const ranked=same.map(x=>({x,n:[...words(unwrap(x))].filter(w=>topic.has(w)).length}));
  for(const {x,n} of ranked.sort((a,b)=>b.n-a.n)){if(n>0)add(x);if(chosen.size===6)break;}
 }
 for(const x of same)add(x);
 for(const x of ordered)add(x);
 return [...chosen.values()];
}
export function archiveLanguageLinks(languages,current,pathFor){
 if(languages.length<2)return "";
 const escape=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
 return '<nav class="gw-topic-nav" aria-label="Languages">'+languages.map(l=>{let label=l;try{label=new Intl.DisplayNames([l],{type:"language"}).of(l)||l}catch{}return '<a lang="'+escape(l)+'" href="'+escape(pathFor(l))+'"'+(l===current?' aria-current="page"':'')+'>'+escape(label)+'</a>'}).join("")+'</nav>';
}

import {NEW_TOPICS} from "./new-topics.mjs";

export const TOPICS={"Medical Miracles":"medical-miracles","Animal Rescues":"animal-rescues","Human Kindness":"human-kindness","Nature Returns":"nature-returns","Happy Endings":"happy-endings","Breakthroughs for Good":"breakthroughs-for-good","Lucky Breaks":"lucky-breaks",...NEW_TOPICS};
const formerCategories=new Map([
 ["Animals","Animal Rescues"],["Nature & Planet","Nature Returns"],
 ["Science & Health","Medical Miracles"],["Innovation","Technology for Good"]
]);

// Normalize only the public view. Source records, slugs and translation checks stay untouched.
export function navigationStory(s){
 const category=formerCategories.get(s.category);
 return category?{...s,category}:s;
}

// A contextual link needs a specific subject in BOTH stories. Never link an
// arbitrary word from the body or infer a match from the category alone.
const subjects=[
 /\bVoyager[ -]1\b/i,/\bSabastian Sawe\b/i,/\b(?:ISS|[Ss]pace [Ss]tation)\b/,
 /\b(?:spacewalks?|extra-vehicular activit(?:y|ies))\b/i,/\bexoplanets?\b/i,
 /\bsolar (?:power|energy|panels?|farms?|arrays?|batter(?:y|ies))\b/i,/\bbattery[- ](?:electric )?trains?\b/i,
 /\b(?:energy|electricity|battery) storage\b/i,/\b(?:safe|clean|drinking|potable) water\b/i,
 /\b(?:rescued (?:[a-z]+ ){0,2}(?:trees|plants|orchids)|replanted|transplanted orchids)\b/i,
 /\b(?:protected (?:areas?|forests?|wetlands?)|expands .{0,30}national park|nature reserves?)\b/i,
 /\b(?:restor(?:ing|ed|e)|regenerating|recovering|protecting) (?:native |mountain |tropical )*forests?\b/i,
 /\boysters?\b/i,/\bcorals?\b/i,/\bTennessee fish\b/i,
 /\belephants?\b(?![- ]seals?\b)/i,/\b(?:tigers?|tigress(?:es)?)\b/i,/\bgorillas?\b/i,
 /\borangutans?\b/i,/\b(?:black|brown|spectacled|polar) bears?\b/i,/\bsea turtles?\b/i,
 /\b(?:sea lions?|elephant seals?|harbou?r seals?|seal pups?)\b/i,
 /\b(?:parrots?|parakeets?|k[āa]k[āa]p[ōo])\b/i,/\bvultures?\b/i,
 /\b(?:wildlife|animal) trafficking\b/i,/\b(?:bats|bat colonies)\b/i,
 /\b(?:lifeboats?|RNLI)\b/i,/\b(?:stranded boaters?|stranded sailors?)\b/i,
 /\b(?:hikers?|trekkers?)\b/i,/\b(?:paddleboarders?|paddleboards?)\b/i,
 /\b(?:wedding (?:bands?|rings?)|(?:lost|engagement|diamond|heirloom) rings?)\b/i,
 /\b(?:school meals?|school lunches|free lunches)\b/i,
 /\bdinosaurs?\b/i,/\b(?:Roman|Viking|ancient|medieval|silver|gold) coins?\b/i,
 /\b(?:Egyptian archaeologists|ancient Egypt|Egyptian tombs?)\b/i,/\b(?:Ice Age|mammoths?)\b/i,
 /\b(?:lung transplants?|donor lungs?)\b/i,/\b(?:kidney (?:transplants?|donors?|donation)|donor kidneys?|gives (?:a )?kidney)\b/i,
 /\bkidney[- ]cancers?\b/i,
 /\b(?:heart surgery|cardiac surgery|heart operations?)\b/i,/\bbreast cancer\b/i,/\blung cancer\b/i,
 /\b(?:immunotherapy|CAR[- ]T|cancer (?:therap(?:y|ies)|treatments?))\b/i,
 /\btrachoma\b/i,/\bHIV\b/,/\bEbola\b/i,/\brabies\b/i
];
// Broad subjects only count when named in the headline, on both sides.
const headlinesOnly=[
 /\btelescopes?\b/i,/\bsatellites?\b/i,/\bwetlands?\b/i,/\b(?:dog|puppy|spaniel)\b/i,
 /\bcancers?\b/i,/\bgalax(?:y|ies)\b/i,/\bmarathons?\b/i
];
const skip=new Set("after their there these those first years months world about under through helps before again people could found opens brings since other across children million still three seven returns helped rescued scientists researchers study early".split(" "));
function describe(s){
 const title=s.title||"",summary=s.summary||"";
 const topics=new Map();
 for(const pattern of subjects){
  if(pattern.test(title))topics.set(pattern,2);
  else if(pattern.test(summary))topics.set(pattern,1);
 }
 for(const pattern of headlinesOnly)if(pattern.test(title))topics.set(pattern,2);
 const words=new Set((title.toLowerCase().match(/[a-z]{5,}/g)||[]).filter(w=>!skip.has(w)));
 return {topics,words};
}

// Build each index once per language, using the original news to match topics
// and only the eligible local entries as potential destinations.
export function buildStoryLinks(items,unwrap=x=>x){
 const ordered=items.slice().sort((a,b)=>Date.parse(unwrap(b).published_at)-Date.parse(unwrap(a).published_at)||unwrap(a).slug.localeCompare(unwrap(b).slug));
 const sections=new Map(),descriptions=new Map(),byTopic=new Map();
 for(const x of ordered){
  const s=unwrap(x),info=describe(s);
  descriptions.set(s.slug,info);
  if(!sections.has(s.category))sections.set(s.category,[]);
  sections.get(s.category).push(x);
  for(const key of info.topics.keys()){
   if(!byTopic.has(key))byTopic.set(key,[]);
   byTopic.get(key).push(x);
  }
 }
 return function linksFor(current){
  const same=sections.get(current.category)||[];
  const origin=descriptions.get(current.slug)||describe(current);
  const candidates=new Set(same);
  for(const key of origin.topics.keys())for(const x of byTopic.get(key)||[])candidates.add(x);
  const ranked=[];
  for(const x of candidates){
   const s=unwrap(x);
   if(s.slug===current.slug)continue;
   const info=descriptions.get(s.slug);
   let weight=0,overlap=0;
   for(const [key,n] of origin.topics){
    const m=info.topics.get(key);
    if(m&&m+n>=3)weight+=m+n; // exclude matches in two summaries
   }
   for(const word of info.words)if(origin.words.has(word))overlap++;
   if(weight||(overlap&&s.category===current.category))
    ranked.push({x,weight,score:weight*10+Math.min(5,overlap)+(s.category===current.category?1:0)});
  }
  ranked.sort((a,b)=>b.score-a.score);
  const context=ranked.find(r=>r.weight)?.x;
  const contextSlug=context&&unwrap(context).slug;
  const chosen=new Map();
  function add(x){
   if(!x||chosen.size>=6)return;
   const slug=unwrap(x).slug;
   if(slug!==current.slug&&slug!==contextSlug&&!chosen.has(slug))chosen.set(slug,x);
  }
  function neighbours(list){
   const i=list.findIndex(x=>unwrap(x).slug===current.slug);
   if(i>=0){add(list[i-1]);add(list[i+1]);}
  }
  // Promote the best remaining match without breaking chronological paths.
  for(const {x} of ranked){add(x);if(chosen.size)break;}
  neighbours(same);
  neighbours(ordered);
  add(same[0]);
  for(const {x} of ranked)add(x);
  for(const x of same){if(chosen.size===6)break;add(x);}
  for(const x of ordered){if(chosen.size===6)break;add(x);}
  return {context,related:[...chosen.values()]};
 };
}

// Preserve the card-only API for consumers which do not render article text.
export function relatedStories(current,items,unwrap=x=>x){
 const {context,related}=buildStoryLinks(items,unwrap)(current);
 return context?[context,...related].slice(0,6):related;
}

export function articleBody(body,link,more,esc){
 const paragraphs=body.trim().split(/\n\s*\n/).filter(Boolean);
 const html=paragraphs.map(p=>"<p>"+esc(p)+"</p>");
 if(!link)return html.join("\n");
 const href=esc(link.href),title=esc(link.title);
 // Only a shared named entity can replace a plain text span.
 // Never link a generic noun as though a different incident were the source.
 for(const entity of [/\bVoyager[ -]1\b/i,/\bSabastian Sawe\b/i,/\bInternational Space Station\b/i,/Вояджер[ -]1(?!\d)/iu]){
  if(!entity.test(link.title))continue;
  const i=paragraphs.findIndex(p=>entity.test(p));
  if(i<0)continue;
  const p=paragraphs[i],match=entity.exec(p);
  html[i]="<p>"+esc(p.slice(0,match.index))+'<a data-gw-context href="'+href+'" title="'+title+'">'+esc(match[0])+"</a>"+esc(p.slice(match.index+match[0].length))+"</p>";
  return html.join("\n");
 }
 // Keep the reporting verbatim. Show the related headline in its own aside,
 // at the end for short briefs, or after paragraph two for longer stories.
 html.splice(Math.min(2,html.length),0,'<aside class="article-byline"><span data-nosnippet>'+esc(more)+' · <a data-gw-context href="'+href+'"><bdi>'+title+'</bdi></a></span></aside>');
 return html.join("\n");
}
export function archiveLanguageLinks(languages,current,pathFor){
 if(languages.length<2)return "";
 const escape=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
 return '<nav class="gw-topic-nav" aria-label="Languages">'+languages.map(l=>{let label=l;try{label=new Intl.DisplayNames([l],{type:"language"}).of(l)||l}catch{}return '<a lang="'+escape(l)+'" href="'+escape(pathFor(l))+'"'+(l===current?' aria-current="page"':'')+'>'+escape(label)+'</a>'}).join("")+'</nav>';
}

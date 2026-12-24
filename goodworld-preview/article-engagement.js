(()=>{"use strict";
const root=document.querySelector(".reader-actions[data-story-slug]");
if(!root)return;
const like=root.querySelector("[data-article-like]"),share=root.querySelector("[data-article-share]");
const slug=root.dataset.storySlug;
const endpoint="https://jdmpmrhyjitmjyjuhtds.supabase.co";
const key="sb_publishable_Mi4xc0jwt_MFKhjKWZ1Vpw_bG6VPp3_";
let client=null,story=null,busy=false;
const getClient=()=>{if(!client&&window.supabase?.createClient)client=window.supabase.createClient(endpoint,key);return client};
const update=()=>{if(!story)return;like.setAttribute("aria-pressed",String(!!story.liked_by_me));root.querySelector("[data-like-label]").textContent=story.liked_by_me?(root.dataset.liked||"Liked"):(root.dataset.like||"Like");root.querySelector("[data-like-count]").textContent=String(story.likes_total??0)};
async function init(){const c=getClient();if(!c)return;const {data,error}=await c.rpc("get_goodworld_feed",{p_order:"new"});if(!error){story=(data||[]).find(x=>x.slug===slug);update()}}
like.addEventListener("click",async()=>{const c=getClient();if(!c||busy)return;busy=true;try{
const {data:{session}}=await c.auth.getSession();
if(!session?.user){alert("Please sign in on GoodWorld to like this story.");return}
if(!story)await init();if(!story)return;
const wasLiked=!!story.liked_by_me;
const result=wasLiked?await c.from("goodworld_likes").delete().eq("story_id",story.id).eq("user_id",session.user.id):await c.from("goodworld_likes").insert({story_id:story.id,user_id:session.user.id});
if(result.error)throw result.error;
story.liked_by_me=!wasLiked;story.likes_total=Math.max(0,Number(story.likes_total||0)+(wasLiked?-1:1));update();window.GWAnalytics?.track(wasLiked?"unlike_story":"like_story",{content_type:"article",content_id:slug,language:document.documentElement.lang||"en"})
}catch(e){console.warn("GoodWorld like failed",e);alert("Unable to save your like right now.")}finally{busy=false}});
// Share the permanent canonical URL, never auth tokens or a visitor's query.
function shareURL(method){
 const canonical=document.querySelector('link[rel="canonical"]')?.href||location.origin+location.pathname;
 const url=new URL(canonical,location.origin);
 url.search="";url.hash="";
 url.searchParams.set("utm_source",method);
 url.searchParams.set("utm_medium","share");
 url.searchParams.set("utm_campaign","reader_share");
 return url;
}
const socialGroup=document.createElement("span");
socialGroup.className="reader-social-links";
socialGroup.setAttribute("role","group");
socialGroup.setAttribute("aria-label",root.dataset.share||"Share");
for(const [method,label,iconPath] of [["whatsapp","WhatsApp","M12 0C5.373 0 0 5.373 0 12c0 2.118.553 4.185 1.604 6.006L0 24l6.16-1.616A11.96 11.96 0 0 0 12 24c6.627 0 12-5.373 12-12S18.627 0 12 0Zm0 21.82a9.78 9.78 0 0 1-4.99-1.366l-.358-.213-3.654.96.977-3.56-.234-.369A9.8 9.8 0 1 1 12 21.82Zm5.378-7.347c-.294-.147-1.739-.858-2.009-.955-.269-.098-.465-.147-.661.147-.196.294-.76.955-.931 1.151-.172.196-.343.22-.637.073-.294-.147-1.242-.457-2.366-1.459-.875-.78-1.465-1.743-1.636-2.037-.172-.294-.018-.453.129-.6.132-.132.294-.343.441-.514.147-.172.196-.294.294-.49.098-.196.049-.368-.025-.515-.073-.147-.661-1.592-.906-2.18-.238-.573-.481-.495-.661-.504-.171-.009-.367-.011-.563-.011-.196 0-.515.073-.784.367-.27.294-1.029 1.005-1.029 2.45s1.053 2.842 1.2 3.038c.147.196 2.073 3.165 5.022 4.438.702.303 1.249.484 1.676.62.704.223 1.345.192 1.852.116.565-.084 1.739-.711 1.984-1.397.245-.686.245-1.274.172-1.397-.074-.122-.27-.196-.564-.343Z"],["telegram","Telegram","M12 0a12 12 0 1 0 0 24 12 12 0 0 0 0-24Zm5.56 8.16-1.97 9.28c-.15.66-.54.82-1.1.51l-3-2.21-1.45 1.39c-.16.16-.3.3-.61.3l.21-3.05 5.55-5.01c.24-.21-.05-.33-.37-.12l-6.86 4.32L5 12.64c-.64-.2-.65-.64.14-.95l11.58-4.46c.53-.2 1 .12.84.93Z"],["facebook","Facebook","M24 12.073C24 5.405 18.627 0 12 0S0 5.405 0 12.073C0 18.099 4.388 23.094 10.125 24v-8.437H7.078v-3.49h3.047v-2.66c0-3.025 1.792-4.697 4.533-4.697 1.312 0 2.686.236 2.686.236v2.97H15.83c-1.491 0-1.956.931-1.956 1.886v2.265h3.328l-.532 3.49h-2.796V24C19.612 23.094 24 18.099 24 12.073Z"],["x","X","M18.901 1.153h3.68l-8.04 9.19L24 22.846h-7.406l-5.8-7.584-6.64 7.584H.47l8.6-9.835L0 1.154h7.594l5.243 6.932 6.064-6.933Zm-1.29 19.492h2.039L6.488 3.24H4.3L17.61 20.645Z"]]){
 const url=shareURL(method).href;
 const title=document.querySelector("h1")?.textContent?.trim()||document.title;
 const encoded=encodeURIComponent(url),message=encodeURIComponent(title);
 const targets={
  whatsapp:"https://wa.me/?text="+encodeURIComponent(title+"\n"+url),
  telegram:"https://t.me/share/url?url="+encoded+"&text="+message,
  facebook:"https://www.facebook.com/sharer/sharer.php?u="+encoded,
  x:"https://twitter.com/intent/tweet?url="+encoded+"&text="+message
 };
 const link=document.createElement("a");
 link.className="reader-social-icon";
 link.dataset.network=method;
 link.setAttribute("aria-label",label);link.title=label;
 link.target="_blank";link.rel="noopener noreferrer";link.href=targets[method];
 const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
 svg.setAttribute("viewBox","0 0 24 24");svg.setAttribute("aria-hidden","true");svg.setAttribute("focusable","false");
 const path=document.createElementNS("http://www.w3.org/2000/svg","path");
 path.setAttribute("d",iconPath);svg.append(path);link.append(svg);
 link.addEventListener("click",()=>window.GWAnalytics?.track("share",{method,content_type:"article",content_id:slug,language:document.documentElement.lang||"en"}));
 socialGroup.append(link);
}
root.append(socialGroup);
share.addEventListener("click",async()=>{
 const url=shareURL("goodworld");
 let method="dialog";
 try{
  if(navigator.share){await navigator.share({title:document.title,url:url.href});method="native"}
  else if(navigator.clipboard?.writeText){await navigator.clipboard.writeText(url.href);method="clipboard";share.textContent=root.dataset.copied||"Link copied";setTimeout(()=>share.textContent="↗ "+(root.dataset.share||"Share"),1800)}
  else prompt("Copy story link",url.href);
  window.GWAnalytics?.track("share",{method,content_type:"article",content_id:slug,language:document.documentElement.lang||"en"});
 }catch(e){if(e.name!=="AbortError")console.warn(e)}
});
if(window.supabase)init();else{const script=document.createElement("script");script.src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/dist/umd/supabase.min.js";script.onload=init;document.head.append(script)}
})();

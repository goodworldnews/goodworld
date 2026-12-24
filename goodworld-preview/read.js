"use strict";
/* Read an already published GoodWorld brief in the visitor's chosen language.
   Machine translations come from the offline translation job and are labeled.
   The original official source and copyright information remain accessible. */
(function(){
 const GW_URL="https://jdmpmrhyjitmjyjuhtds.supabase.co";
 const GW_KEY="sb_publishable_Mi4xc0jwt_MFKhjKWZ1Vpw_bG6VPp3_";
 const out=document.getElementById("articleRegion");
 const lang=()=>window.GW_I18N;
 const tx=k=>lang()?.t(k)||k;

 const LOCALIZED_META={
  en:{revised:"AI-edited translation · Check the original source for precise details.",sourceDate:"Original publication",brief:"Short source-based brief",crop:"cropped for layout"},
  ru:{revised:"Перевод отредактирован с помощью ИИ. Точные детали сверяйте с первоисточником.",sourceDate:"Дата первоисточника",brief:"Краткое изложение первоисточника",crop:"кадрировано для оформления"},
  es:{revised:"Traducción revisada con IA. Consulte la fuente original para verificar los detalles.",sourceDate:"Publicación original",brief:"Resumen breve basado en la fuente",crop:"recortada para el diseño"},
  fr:{revised:"Traduction révisée à l'aide de l'IA. Vérifiez les détails précis dans la source originale.",sourceDate:"Publication d'origine",brief:"Brève synthèse de la source",crop:"recadrée pour la mise en page"},
  pt:{revised:"Tradução revista com IA. Confirme os pormenores na fonte original.",sourceDate:"Publicação original",brief:"Resumo breve baseado na fonte",crop:"recortada para a página"},
  zh:{revised:"译文已由人工智能辅助修订。重要细节请以原始来源为准。",sourceDate:"原始发布日期",brief:"依据原始来源的简讯",crop:"为版面裁剪"},
  hi:{revised:"अनुवाद का एआई की सहायता से संपादन किया गया है। सटीक जानकारी के लिए मूल स्रोत देखें।",sourceDate:"मूल प्रकाशन",brief:"मूल स्रोत पर आधारित संक्षिप्त खबर",crop:"पृष्ठ के अनुरूप काटी गई"},
  ar:{revised:"رُوجعت الترجمة بمساعدة الذكاء الاصطناعي. يُرجى الرجوع إلى المصدر الأصلي للتحقق من التفاصيل الدقيقة.",sourceDate:"تاريخ النشر الأصلي",brief:"موجز قصير يستند إلى المصدر",crop:"قُصّت لتناسب التنسيق"},
  bn:{revised:"এআই-এর সহায়তায় অনুবাদটি সম্পাদনা করা হয়েছে। সঠিক তথ্যের জন্য মূল উৎস দেখুন।",sourceDate:"মূল প্রকাশের তারিখ",brief:"মূল উৎসভিত্তিক সংক্ষিপ্ত সংবাদ",crop:"পাতার বিন্যাস অনুযায়ী কাটা"},
  id:{revised:"Terjemahan telah disunting dengan bantuan AI. Periksa sumber asli untuk detail yang tepat.",sourceDate:"Terbit pertama",brief:"Ringkasan singkat berdasarkan sumber",crop:"dipangkas agar sesuai tata letak"},
  ur:{revised:"ترجمے کی مصنوعی ذہانت کی مدد سے تدوین کی گئی ہے۔ درست تفصیلات کے لیے اصل ماخذ دیکھیں۔",sourceDate:"اصل اشاعت",brief:"اصل ماخذ پر مبنی مختصر خبر",crop:"صفحے کی ترتیب کے لیے تراشی گئی"}
 };
 const meta=()=>LOCALIZED_META[lang()?.getLang()||"en"]||LOCALIZED_META.en;
 const escape=s=>String(s??"").replace(/[&<>"']/g,ch=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
 const safe=u=>{try{const a=new URL(u);return a.protocol==="https:"?a.href:""}catch{return ""}};
 const query=new URLSearchParams(location.search), slug=query.get("story")||(/^\/news\/([a-z0-9-]+)\.html$/.exec(location.pathname)?.[1])||null;
 let article=null,rights=null,originalSourceDate=null;
 let engagementTracked=false;
 function trackArticleRead(){
  if(!article||engagementTracked||!window.GWAnalytics?.enabled())return;
  engagementTracked=true;
  const chosen=lang()?.getLang()||"en";
  window.GWAnalytics.track("read_article",{
   content_type:"article",content_id:article.slug,
   language:chosen,story_category:article.category,
   translation_status:chosen==="en"?"original":!lang()?.translated(article)?"pending":lang()?.translated(article)?.ai_postedited_fields?.includes("body")?"ai_edited":"machine"
  });
 }
 window.addEventListener("gw:analytics-ready",trackArticleRead);

 async function load(){
  if(!slug||!/^[-a-z0-9]{5,120}$/.test(slug)){renderUnavailable();return}
  try{
   const client=window.supabase?.createClient(GW_URL,GW_KEY);
   if(!client)throw new Error("News service unavailable");
   const {data,error}=await client.rpc("get_goodworld_feed",{p_order:"new"});
   if(error)throw error;
   article=(data||[]).find(s=>s.slug===slug);
   if(!article){
    // Older bookmarked reports remain readable even if editorial standards
    // have since excluded them from the homepage.
    const {data:published,error:lookupError}=await client.from("goodworld_stories")
     .select("id,slug,title,summary,body,category,image_url,source_url,source_name,published_at")
     .eq("slug",slug).eq("status","published").maybeSingle();
    if(!lookupError)article=published;
   }
   if(!article){renderUnavailable();return}
   const {data:images,error:imageError}=await client.from("goodworld_story_images")
    .select("story_id,image_url,credit,credit_url,alt_text,rights_url,image_license,image_rights_status,image_kind")
    .eq("story_id",article.id).limit(1);
   if(!imageError&&images?.length&&images[0].image_rights_status==="allowed_auto"&&images[0].image_url===article.image_url)
    rights=images[0];
   // Original-source date is different from the date GoodWorld indexed a brief.
   if(article.slug.startsWith("gov-")){
    try{
     const {data:sourceDate,error:dateError}=await client.rpc(
      "get_goodworld_original_publication_date",{p_story_id:article.id}
     );
     if(!dateError)originalSourceDate=sourceDate||null;
    }catch(_){}
   }
   render();
  }catch(e){console.warn("Unable to load GoodWorld story",e);renderUnavailable()}
 }
 function renderUnavailable(){
  out.innerHTML='<h1>'+escape(tx("unable"))+'</h1><p><a class="reader-link" href="/?lang='+
   encodeURIComponent(lang()?.getLang()||"en")+'">'+escape(tx("back"))+'</a></p>';
 }
 function render(){
  if(!article)return;
  const locale=lang()?.locale()||"en-US";
  const selected=lang()?.getLang()||"en";
  const t=lang()?.translated(article);
  const original=safe(article.source_url);
  const back=document.getElementById("backHome");
  if(back)back.href=selected==="en"?"/":(lang()?.LANGS?.some(x=>x[0]===selected)?"/"+encodeURIComponent(selected)+"/":"/?lang="+encodeURIComponent(selected));

  // English must never silently replace the visitor's requested language.
  if(selected!=="en"&&!t){
   const notes={
    ru:["Перевод готовится","Эта история ещё переводится на русский. Пока можно открыть первоисточник или вернуться к готовым новостям."],
    es:["Traducción en preparación","Estamos traduciendo esta historia. Puedes leer la fuente original mientras tanto."],
    fr:["Traduction en préparation","Nous traduisons cette histoire. Vous pouvez consulter la source originale en attendant."],
    pt:["Tradução em preparação","Estamos traduzindo esta história. Enquanto isso, você pode consultar a fonte original."],
    zh:["翻译准备中","这篇新闻正在翻译。您可以先查看原始来源。"],
    hi:["अनुवाद तैयार हो रहा है","इस खबर का अनुवाद चल रहा है। फिलहाल मूल स्रोत पढ़ सकते हैं।"],
    ar:["جارٍ إعداد الترجمة","تجري ترجمة هذه القصة. يمكنك الاطلاع على المصدر الأصلي مؤقتًا."],
    bn:["অনুবাদ তৈরি হচ্ছে","এই খবরটির অনুবাদ চলছে। আপাতত মূল উৎস দেখতে পারেন।"],
    id:["Terjemahan sedang disiapkan","Cerita ini sedang diterjemahkan. Anda dapat membaca sumber aslinya sementara itu."],
    ur:["ترجمہ تیار ہو رہا ہے","اس خبر کا ترجمہ جاری ہے۔ اس دوران اصل ماخذ دیکھ سکتے ہیں۔"]
   };
   const msg=notes[selected]||[lang()?.missingTranslationLabel?.()||"Translation in progress","The verified translation is being prepared. You can read the original source in the meantime."];
   document.title=msg[0]+" | GoodWorld";
   out.innerHTML='<div class="reader-wait" role="status"><h1>'+escape(msg[0])+'</h1><p>'+escape(msg[1])+'</p>'+
    (original?'<a class="reader-link" href="'+escape(original)+'" target="_blank" rel="noopener noreferrer">'+escape(tx("original"))+'</a>':'')+
    '<p><a class="reader-link" href="'+escape(back?.href||"/")+'">'+escape(tx("back"))+'</a></p></div>';
   return;
  }
  const title=t?.title||article.title;
  const summary=t?.summary||article.summary;
  const body=t?.body||article.body||"";
  const brief=article.slug.startsWith("gov-");
  const actualDate=originalSourceDate||article.published_at;
  const readDate=new Intl.DateTimeFormat(locale,{day:"numeric",month:"long",year:"numeric"}).format(new Date(actualDate));
  document.title=title+" | GoodWorld";

  const photo=rights&&safe(rights.image_url)?
   '<figure class="article-hero reader-hero"><img class="reader-photo" loading="eager" decoding="async" referrerpolicy="no-referrer" fetchpriority="high" '+(window.GW_PHOTO_ATTRS?window.GW_PHOTO_ATTRS(safe(rights.image_url),escape,"article"):'src="'+escape(safe(rights.image_url))+'"')+' alt="'+escape(rights.alt_text)+'">'+
   '<figcaption class="reader-image-credit">'+
   (rights.image_kind==="illustration"?escape(tx("editorialIllustration")+( /^AI-generated /i.test(rights.alt_text||"")?" · AI":""))+" · ":rights.image_kind==="representative"?escape(tx("representative"))+" · ":"")+
   '<a href="'+escape(safe(rights.credit_url))+'" rel="noopener noreferrer" target="_blank">'+escape(rights.credit)+'</a>'+
   (safe(rights.rights_url)?' · <a href="'+escape(safe(rights.rights_url))+'" rel="noopener noreferrer" target="_blank">'+escape(rights.image_license||tx("rights"))+'</a>':'')+
   ' · <span>'+escape(meta().crop)+'</span>'+
   '</figcaption></figure>':"";

  // Government briefs contain only a short licensed source excerpt; avoid
  // repeating the excerpt and a full page of legal boilerplate as a fake article.
  const readableSummary=summary.trim()+(brief&&!/[.!?…]$/.test(summary.trim())?"…":"");
  const paragraphs=brief?"":String(body).split(/\n\s*\n/).filter(Boolean).map(p=>'<p>'+escape(p).replace(/\n/g," ")+'</p>').join("");
  const edited=selected!=="en"&&["title","summary","body"].every(field=>t?.ai_postedited_fields?.includes(field));
  const note=selected==="en"?"":'<p class="reader-translation-note">'+escape(edited?meta().revised:tx("machine"))+'</p>';
  const sourceDateLabel=originalSourceDate?meta().sourceDate:"";
  out.innerHTML=
   '<p class="reader-meta">'+escape(lang()?.categoryName?.(article.category)||article.category)+' <span aria-hidden="true">·</span> '+
   (sourceDateLabel?'<span>'+escape(sourceDateLabel)+': </span>':'')+
   '<time datetime="'+escape(actualDate)+'">'+escape(readDate)+'</time></p>'+
   '<h1>'+escape(title)+'</h1>'+
   photo+
   '<p class="reader-summary">'+escape(readableSummary)+'</p>'+
   (paragraphs?'<div class="read-news-body">'+paragraphs+'</div>':"")+
   '<div class="reader-actions"><button type="button" class="reader-action" id="readerLike" aria-pressed="'+!!article.liked_by_me+'">♡ <span>'+escape(tx(article.liked_by_me?'unlike':'like'))+'</span> <span class="reader-action-count">'+Number(article.likes_total||0)+'</span></button><button type="button" class="reader-action" id="readerShare">↗ '+escape(tx('share'))+'</button></div>'+
   '<div class="reader-citation"><p class="reader-citation-label">'+escape(tx("source"))+'</p>'+
   '<p>'+escape(article.source_name)+'</p>'+
   (original?'<a class="reader-link" href="'+escape(original)+'" rel="noopener noreferrer" target="_blank">'+escape(tx("original"))+' ↗</a>':'')+
   (brief?'<p class="reader-brief-label">'+escape(meta().brief)+'</p>':"")+
   note+
   '<p class="reader-back"><a class="reader-link" href="'+escape(back?.href||"/")+'">'+escape(tx("back"))+'</a></p></div>';
  out.querySelector("#readerLike")?.addEventListener("click",async()=>{
   const client=window.supabase?.createClient(GW_URL,GW_KEY);
   if(!client)return;
   const {data:{session}}=await client.auth.getSession();
   if(!session?.user){alert("Sign in on GoodWorld to like stories.");return}
   const liked=!!article.liked_by_me;
   const result=liked ? await client.from("goodworld_likes").delete().eq("story_id",article.id).eq("user_id",session.user.id) : await client.from("goodworld_likes").insert({story_id:article.id,user_id:session.user.id});
   if(result.error){alert("Could not save like.");return}
   article.liked_by_me=!liked;article.likes_total=Math.max(0,Number(article.likes_total||0)+(liked?-1:1));render();
  });
  const shareTarget=method=>{
   const url=new URL("/news/"+encodeURIComponent(article.slug)+".html",location.origin);
   url.searchParams.set("lang",selected);
   url.searchParams.set("utm_source",method);
   url.searchParams.set("utm_medium","share");
   url.searchParams.set("utm_campaign","reader_share");
   return url.href;
  };
  const actions=out.querySelector(".reader-actions");
  const socialGroup=document.createElement("span");
  socialGroup.className="reader-social-links";
  socialGroup.setAttribute("role","group");
  socialGroup.setAttribute("aria-label",tx("share"));
  for(const [method,label,iconPath] of [["whatsapp","WhatsApp","M12 0C5.373 0 0 5.373 0 12c0 2.118.553 4.185 1.604 6.006L0 24l6.16-1.616A11.96 11.96 0 0 0 12 24c6.627 0 12-5.373 12-12S18.627 0 12 0Zm0 21.82a9.78 9.78 0 0 1-4.99-1.366l-.358-.213-3.654.96.977-3.56-.234-.369A9.8 9.8 0 1 1 12 21.82Zm5.378-7.347c-.294-.147-1.739-.858-2.009-.955-.269-.098-.465-.147-.661.147-.196.294-.76.955-.931 1.151-.172.196-.343.22-.637.073-.294-.147-1.242-.457-2.366-1.459-.875-.78-1.465-1.743-1.636-2.037-.172-.294-.018-.453.129-.6.132-.132.294-.343.441-.514.147-.172.196-.294.294-.49.098-.196.049-.368-.025-.515-.073-.147-.661-1.592-.906-2.18-.238-.573-.481-.495-.661-.504-.171-.009-.367-.011-.563-.011-.196 0-.515.073-.784.367-.27.294-1.029 1.005-1.029 2.45s1.053 2.842 1.2 3.038c.147.196 2.073 3.165 5.022 4.438.702.303 1.249.484 1.676.62.704.223 1.345.192 1.852.116.565-.084 1.739-.711 1.984-1.397.245-.686.245-1.274.172-1.397-.074-.122-.27-.196-.564-.343Z"],["telegram","Telegram","M12 0a12 12 0 1 0 0 24 12 12 0 0 0 0-24Zm5.56 8.16-1.97 9.28c-.15.66-.54.82-1.1.51l-3-2.21-1.45 1.39c-.16.16-.3.3-.61.3l.21-3.05 5.55-5.01c.24-.21-.05-.33-.37-.12l-6.86 4.32L5 12.64c-.64-.2-.65-.64.14-.95l11.58-4.46c.53-.2 1 .12.84.93Z"],["facebook","Facebook","M24 12.073C24 5.405 18.627 0 12 0S0 5.405 0 12.073C0 18.099 4.388 23.094 10.125 24v-8.437H7.078v-3.49h3.047v-2.66c0-3.025 1.792-4.697 4.533-4.697 1.312 0 2.686.236 2.686.236v2.97H15.83c-1.491 0-1.956.931-1.956 1.886v2.265h3.328l-.532 3.49h-2.796V24C19.612 23.094 24 18.099 24 12.073Z"],["x","X","M18.901 1.153h3.68l-8.04 9.19L24 22.846h-7.406l-5.8-7.584-6.64 7.584H.47l8.6-9.835L0 1.154h7.594l5.243 6.932 6.064-6.933Zm-1.29 19.492h2.039L6.488 3.24H4.3L17.61 20.645Z"]]){
   const url=shareTarget(method);
   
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
   link.addEventListener("click",()=>window.GWAnalytics?.track("share",{method,content_type:"article",content_id:article.slug,language:selected}));
   socialGroup.append(link);
  }
  actions?.append(socialGroup);
  out.querySelector("#readerShare")?.addEventListener("click",async()=>{
   const url=shareTarget("goodworld");
   try{if(navigator.share)await navigator.share({title:article.title,url});else if(navigator.clipboard?.writeText){await navigator.clipboard.writeText(url);alert("Story link copied");}else prompt("Copy story link",url)}
   catch(e){if(e.name!=="AbortError")console.warn(e)}
  });
  trackArticleRead();
 }
 window.addEventListener("goodworld:language-changed",render);
 window.addEventListener("goodworld:translations-loaded",render);
 if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",load,{once:true});else load();
})();

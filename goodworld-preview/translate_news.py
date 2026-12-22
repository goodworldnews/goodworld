#!/usr/bin/env python3
"""GoodWorld automatic machine translations with local offline models.
Run hourly in GitHub Actions. No paid APIs or story-text transmission to a translator.
All published story IDs and original English text are sourced from the public read-only feed.
"""
import json, os, pathlib, re, sys, time, urllib.request, urllib.error, random
from datetime import datetime, timezone

ROOT=pathlib.Path(__file__).resolve().parent
OUT=ROOT/"translations"
TARGETS_CORE=("zh","hi","es","ar","fr","bn","pt","id","ur","ru","de","it","pl","nl","uk","ro","tr","ja","ko")
# Additional site languages with a confirmed direct English-to-target Argos model.
# Languages without a suitable model remain on explicit English fallback.
TARGETS_ADDITIONAL=("bg","cs","da","et","fi","el","hu","ga","lv","lt","sk","sl","sv","sq","nb","az","ca","eu","gl")
TARGETS_PRIORITY=("hr","mt","be","bs","is","mk","sr","ka","hy","cnr")
TARGETS=TARGETS_CORE+TARGETS_ADDITIONAL+TARGETS_PRIORITY
# Limit the first backfill for a new language to prevent CI timeouts. Progress is persistent.
MAX_NEW_PER_RUN=int(os.environ.get("GOODWORLD_TRANSLATION_BATCH_SIZE","25"))
PAGE_SIZE=250
MAX_SECONDS_PER_RUN=int(os.environ.get("GOODWORLD_TRANSLATION_SECONDS","0"))

def get_public_feed():
    """Read the complete published archive, not the 60-item reader feed RPC."""
    app=(ROOT/"app.js").read_text(encoding="utf-8")
    key=re.search(r'const GW_KEY="([^"]+)";',app)
    url=re.search(r'const GW_URL="([^"]+)";',app)
    if not key or not url: raise RuntimeError("Public Supabase endpoint not found")
    headers={"apikey":key.group(1),"Authorization":"Bearer "+key.group(1),
             "Accept":"application/json","User-Agent":"GoodWorld-Argos-Translations/2.0"}
    stories=[]
    offset=0
    time.sleep(random.random()*4)
    while True:
        # Published originals are public; draft and private editorial data are never fetched.
        endpoint=(url.group(1)+"/rest/v1/goodworld_stories"
                  "?select=id,slug,title,summary,body,published_at"
                  "&status=eq.published&order=published_at.desc,id.asc"
                  +"&limit="+str(PAGE_SIZE)+"&offset="+str(offset))
        request=urllib.request.Request(endpoint,headers=headers)
        for attempt in range(5):
            try:
                with urllib.request.urlopen(request,timeout=45) as response:
                    batch=json.load(response)
                break
            except (TimeoutError, urllib.error.URLError, OSError) as exc:
                if isinstance(exc, urllib.error.HTTPError) and exc.code not in (408, 429, 500, 502, 503, 504):
                    raise
                if attempt == 4:
                    raise
                delay=min(30, 2 ** (attempt + 1)) + random.random()*3
                print("Feed read failed; retry", attempt+1, str(exc), flush=True)
                time.sleep(delay)
        if not isinstance(batch,list):
            raise RuntimeError("Published archive endpoint returned an unexpected shape")
        stories.extend(s for s in batch if s.get("id") and s.get("title")
                       and s.get("summary") and s.get("body"))
        if len(batch)<PAGE_SIZE:
            break
        offset+=PAGE_SIZE
        if offset>100000:
            raise RuntimeError("Archive pagination exceeded safety limit")
    # A missing edition row may be intentional. Never regenerate a held draft.
    by_id={s["id"]:s for s in stories}
    for offset in range(0,100001,PAGE_SIZE):
        endpoint=(url.group(1)+"/rest/v1/goodworld_translation_holds"
                  "?select=story_id,language&order=story_id.asc,language.asc"
                  +"&limit="+str(PAGE_SIZE)+"&offset="+str(offset))
        with urllib.request.urlopen(urllib.request.Request(endpoint,headers=headers),timeout=30) as resp:
            held=json.load(resp)
        if not isinstance(held,list):
            raise RuntimeError("Translation holds unavailable")
        for entry in held:
            if entry["story_id"] in by_id:
                by_id[entry["story_id"]].setdefault("_held",[]).append(entry["language"])
        if len(held)<PAGE_SIZE:
            return stories
    raise RuntimeError("Translation hold pagination limit")

def ensure_translation(language):
    if language in TARGETS_PRIORITY:
        from translate_priority_models import load_model
        return load_model(language)
    import argostranslate.package
    import argostranslate.translate
    installed=argostranslate.translate.get_installed_languages()
    english=next((p for p in installed if p.code=="en"),None)
    target=next((p for p in installed if p.code==language),None)
    if english and target:
        existing=english.get_translation(target)
        if existing: return existing
    argostranslate.package.update_package_index()
    available=argostranslate.package.get_available_packages()
    direct=next((p for p in available if p.from_code=="en" and p.to_code==language),None)
    if not direct: raise RuntimeError("Argos model not found: en to "+language)
    print("Installing open-source Argos model en ->",language,flush=True)
    argostranslate.package.install_from_path(direct.download())
    installed=argostranslate.translate.get_installed_languages()
    english=next((p for p in installed if p.code=="en"),None)
    target=next((p for p in installed if p.code==language),None)
    if not english or not target: raise RuntimeError("Argos model was not loaded: "+language)
    return english.get_translation(target)

def trans(model,value):
    if not isinstance(value,str) or not value.strip():return ""
    # Preserve logical paragraph breaks; long paragraphs can exceed NMT context.
    paragraphs=value.strip().split("\n")
    out=[]
    for line in paragraphs:
        if not line.strip():out.append("");continue
        if len(line)<=540:segments=[line]
        else:
            sentences=re.split(r'(?<=[.!?])\s+',line)
            segments=[];part=""
            for sentence in sentences:
                if len(part)+len(sentence)>480 and part:
                    segments.append(part.strip());part=""
                part+=((" " if part else "")+sentence)
            if part:segments.append(part.strip())
            if not segments:segments=[line[:500]]
        result=[]
        for segment in segments:
            try:
                translated=model.translate(segment).strip()
            except Exception as exc:
                raise RuntimeError("NMT inference failed for text: "+str(exc)) from exc
            if not translated or len(translated)>max(500,len(segment)*5):
                raise RuntimeError("Invalid machine translation result")
            result.append(translated)
        out.append(" ".join(result))
    return "\n".join(out)

def valid_translation(entry, source):
    """The same validity contract for planning, checkpointing and publishing."""
    return isinstance(entry,dict) and all(
        isinstance(entry.get(k),str) and entry[k].strip() and
        entry.get("original_"+k)==source.get(k)
        for k in ("title","summary","body")
    ) and entry["body"].strip().casefold()!=source["body"].strip().casefold()


def released_for(language,feed):
    return [s for s in feed if language not in s.get("_held",())]


def pending_for_language(language, feed):
    """Read-only preflight: avoid installing a model when nothing needs work."""
    feed=released_for(language,feed)
    target=OUT/(language+".json")
    try:
        doc=json.loads(target.read_text("utf-8"))
        entries=doc.get("stories",{})
        if not isinstance(entries,dict): entries={}
    except (OSError,ValueError,TypeError,AttributeError):
        entries={}
    published_ids={s["id"] for s in feed}
    return sum(not valid_translation(entries.get(s["id"]),s) for s in feed)+len(set(entries)-published_ids)


def translate_language(language,feed):
    feed=released_for(language,feed)
    OUT.mkdir(parents=True,exist_ok=True)
    target=OUT/(language+".json")
    if target.is_file():
        try:existing=json.loads(target.read_text("utf-8"))
        except Exception:existing={}
    else:existing={}
    entries=existing.get("stories",{}) if isinstance(existing,dict) else {}
    if not isinstance(entries,dict):entries={}
    # A translated JSON bundle is publicly readable. Never retain translations
    # of stories that have been unpublished or withdrawn from the public feed.
    published_ids={s["id"] for s in feed}
    removed=len(set(entries)-published_ids)
    entries={story_id:value for story_id,value in entries.items()
             if story_id in published_ids}
    new=[s for s in feed if not valid_translation(entries.get(s["id"]),s)]
    if not new and not removed:
        print(language,": already translated",len(entries),"published stories",flush=True)
        return 0
    pending=len(new)
    if MAX_NEW_PER_RUN>0:
        new=new[:MAX_NEW_PER_RUN]
    print(language,": pending",pending,"processing",len(new),
          "removed unpublished",removed,flush=True)
    from translate_priority_models import engine_for
    engine=engine_for(language)
    started=time.monotonic()
    model=ensure_translation(language) if new else None
    count=0
    failed=0
    def save_checkpoint():
        document={"language":language,"source_language":"en",
            "updated_at":datetime.now(timezone.utc).isoformat(),"engine":engine,
            "notice":"Automatic machine translation, not reviewed. Refer to the original source for precise medical or scientific terminology.",
            "stories":entries}
        tmp=target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(document,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
        os.replace(tmp,target)
    for s in new:
        if MAX_SECONDS_PER_RUN and time.monotonic()-started>=MAX_SECONDS_PER_RUN:
            print("Time budget reached; saving completed articles.",flush=True)
            break
        try:
            translated={
                "title":trans(model,s["title"]),
                "summary":trans(model,s["summary"]),
                "body":trans(model,s["body"]),
                "original_title":s["title"],
                "original_summary":s["summary"],
                "original_body":s["body"],
                "engine":engine,
            }
            if any(not translated[k].strip() for k in ("title","summary","body")) or translated["body"].strip().casefold()==s["body"].strip().casefold():
                raise RuntimeError("Empty or untranslated body")
            entries[s["id"]]=translated
            count+=1
            save_checkpoint()
        except Exception as exc:
            failed+=1
            print("Translation error",language,s["id"],str(exc),file=sys.stderr,flush=True)
    if count or removed:
        save_checkpoint()
    print(language,": added",count,"new translations; total",len(entries),flush=True)
    if failed:
        raise RuntimeError(str(failed)+" article(s) failed; completed articles checkpointed")
    return count

def main():
    feed=get_public_feed()
    if not feed:raise RuntimeError("Public feed is empty; refusing to erase translations")
    if len(sys.argv)==3 and sys.argv[1]=="--plan":
        groups={"core":TARGETS_CORE,"priority":TARGETS_PRIORITY,"additional":TARGETS_ADDITIONAL}
        if sys.argv[2] not in groups:raise SystemExit("Unknown group")
        print(json.dumps([lang for lang in groups[sys.argv[2]] if pending_for_language(lang,feed)],separators=(",",":")))
        return
    if len(sys.argv)==3 and sys.argv[1]=="--needs-work" and sys.argv[2] in TARGETS:
        print("true" if pending_for_language(sys.argv[2],feed) else "false")
        return
    print("Public verified stories:",len(feed),flush=True)
    failures=[]
    languages=(sys.argv[1],) if len(sys.argv)==2 and sys.argv[1] in TARGETS else TARGETS
    for lang in languages:
        try:translate_language(lang,feed)
        except Exception as exc:
            print("Failed language",lang,str(exc),file=sys.stderr,flush=True)
            failures.append(lang)
    if failures:raise SystemExit("Partial translation failure: "+", ".join(failures))
if __name__=="__main__": main()

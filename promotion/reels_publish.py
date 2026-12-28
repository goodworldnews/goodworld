#!/usr/bin/env python3
"""Create and distribute a maximum of three rights-checked GoodWorld Reels per local day."""
import argparse, base64, datetime as dt, hashlib, io, json, math, os, re, subprocess, tempfile, time, warnings
from pathlib import Path
import urllib.parse as u
from PIL import Image, ImageOps, ImageDraw, ImageFont
from bluesky_publish import SITE, TZ, ORDER, Page, request, stories_from_feed, make_card
from instagram_publish import graph, ACCOUNT, HANDLE, reconcile_pending
VOICE="af_heart"
def compact_credit(credit):
    # Keep creator, licence, source links (separate), and the illustration disclosure.
    return credit.replace("Representative photo, not a photograph of the reported event. Photo: ", "Illustrative photo: ").replace("Official source photo. Photo: ", "Photo: ").replace("Resized/compressed for web where available; cropped to fit layout", "cropped/reframed")

def font(size,bold=False):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if bold else "")+".ttf",size)
def lines(d,text,f,width):
    result=[]; line=""
    for word in text.split():
        trial=(line+" "+word).strip()
        if d.textlength(trial,font=f)<=width:line=trial
        else:
            if not line:raise ValueError("Unbreakable text")
            result.append(line);line=word
    if line:result.append(line)
    return result

class ArticlePage(Page):
    """Read only the public article-body container, never comments or UI text."""
    def __init__(self):
        super().__init__()
        self.body=[];self.body_depth=0
    def handle_starttag(self,tag,attrs):
        super().handle_starttag(tag,attrs)
        if tag=="div":
            if self.body_depth:self.body_depth+=1
            elif "article-body" in dict(attrs).get("class","").split():self.body_depth=1
        if self.body_depth and tag=="p":self.body.append(" ")
    def handle_endtag(self,tag):
        super().handle_endtag(tag)
        if tag=="div" and self.body_depth:self.body_depth-=1
        if tag=="p" and self.body_depth:self.body.append(" ")
    def handle_data(self,data):
        super().handle_data(data)
        if self.body_depth:self.body.append(data)

BRIDGE="https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-reels-publisher"
AUDIENCE="https://www.goodworld.news/reels-publisher"
SLOTS={12:1,16:2,20:3}
QUEUE_SLOTS={8:4,12:1,14:6,16:2,20:3,23:5}
def bridge(action,slug="",data=b"",mime="application/json",extra=None):
    url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    url+=("&" if "?" in url else "?")+u.urlencode({"audience":AUDIENCE})
    oidc=json.loads(request(url,token=os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"])[0])["value"]
    import urllib.request, urllib.error
    from bluesky_publish import OPENER
    req=urllib.request.Request(BRIDGE,data=data,headers={"Authorization":"Bearer "+oidc,"Content-Type":mime,"x-gw-action":action,"x-gw-slug":slug,**(extra or {})})
    try:
        with OPENER.open(req,timeout=60) as r:return json.loads(r.read(16384))
    except urllib.error.HTTPError as e:raise RuntimeError("Reels guard HTTP "+str(e.code)+"; inspect ledger before retrying") from None

def candidate(story):
    card,image=make_card(story)
    if not image:return None
    p=ArticlePage();p.feed(request(story["url"])[0].decode("utf-8"))
    credit=compact_credit(" ".join(p.caption.split()))
    rights=" ".join(dict.fromkeys(p.credit_links))
    if not credit or not rights:return None
    if re.search(r"CC BY[- ]?(?:NC|ND|SA)|non.?commercial|no.?derivatives|share.?alike|AI.generated|illustration",credit+" "+rights,re.I):return None
    if not re.search(r"creativecommons\.org/(?:licenses/by/[0-9.]+|publicdomain/(?:zero|mark)/[0-9.]+)|public domain|PD-US|PD-NASA|CC0",credit+" "+rights,re.I):return None
    summary=" ".join(p.meta.get("og:description","").split())
    title=card["title"]
    if not 15<=len(summary.split())<=85 or not title:return None
    if len(title)>165 or len(credit)+len(rights)>800:return None
    representative=bool(re.search(r"representative|illustrative",credit,re.I))
    # Small observed 66-video cohort: favor reunions, animal rescues and recovery of wildlife.
    # Keep real-photo and publication-date priority, and all categories eligible.
    priority={"Happy Endings":14,"Animal Rescues":14,"Human Kindness":11,"Medical Miracles":10,"Nature Returns":12,"Breakthroughs for Good":8,"Incredible Achievements":9,"Technology for Good":6,"AI for Good":6,"Lucky Breaks":10}
    # Prefer strong human/animal stories and an actual event photo when available.
    score=priority.get(story["category"],5)+(0 if representative else 5)
    score+=2 if re.search(r"\b(?:[1-9]\d+|million|first|record|years)\b",title,re.I) else 0
    return dict(story=story,title=title,summary=summary,body=" ".join("".join(p.body).split()),credit=credit,rights=rights,image=image,representative=representative,score=score)

def photo_of(c):
    raw,mime=request(c["image"],limit=12000000)
    if mime not in ("image/jpeg","image/png","image/webp"):raise ValueError("Invalid image")
    Image.MAX_IMAGE_PIXELS=40000000
    with warnings.catch_warnings():
        warnings.simplefilter("error",Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(raw),formats=["JPEG","PNG","WEBP"]) as im:
            return ImageOps.exif_transpose(im).convert("RGB")

STOP={"a","an","the","of","to","in","on","at","by","for","and","or","with","from","after","as","is","are","was","were","has","have","had","that","this","its","it","their","they","also","been","be"}
def words(s):
    return set(re.findall(r"[^\W_]+",s.casefold(),re.UNICODE))-STOP
def similar(a,b):
    x,y=words(a),words(b)
    if not x or not y:return False
    return len(x&y)/min(len(x),len(y))>=0.76 or len(x&y)/len(x|y)>=0.62

def script(c):
    # Extractive scenes: every claim comes from the current published article.
    # No generated facts, invented dialogue or duplicate headline/subtitle.
    hook=c["title"].rstrip(".!?")+"."
    split=lambda s:re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ0-9])",s)
    parts=[hook]
    pool=split(c["summary"])+split(c.get("body",""))
    # Prefer new measurable details over a second paraphrase of the headline.
    # After selecting, restore source order so the narrative is coherent.
    chosen=[]
    for idx,sentence in sorted(enumerate(pool),key=lambda p:(-int(bool(re.search(r"\d|\b(?:million|billion|one in|half|third|first)\b",p[1],re.I))),p[0])):
        sentence=sentence.strip()
        n=len(sentence.split())
        if not 6<=n<=31 or any(similar(sentence,x) for x in [hook]+[v for _,v in chosen]):continue
        if sum(len(x.split()) for x in [hook]+[v for _,v in chosen])+n>77:continue
        chosen.append((idx,sentence))
        if len(chosen)>=3:break
    parts.extend(v for _,v in sorted(chosen))
    if len(parts)<3 or sum(len(x.split()) for x in parts)<35:
        raise ValueError("Not enough distinct verified facts for a compelling short")
    parts.append("More good news at GoodWorld dot news.")
    return parts

def fit(d,text,width,height,large=58,small=32,bold=False):
    for size in range(large,small-1,-2):
        f=font(size,bold);ls=lines(d,text,f,width)
        step=round(size*1.22)
        if all(d.textlength(x,font=f)<=width for x in ls) and len(ls)*step<=height:return f,ls,step
    raise ValueError("Text cannot fit safe area")

def render(c,photo,text,i,total,png):
    # 9:16 layout: main copy is kept clear of the right-side controls
    # and bottom caption overlays common to Shorts and Reels.
    im=Image.new("RGB",(1080,1920),"#111111");d=ImageDraw.Draw(im)
    d.text((80,170),"goodworld",font=font(62,True),fill="white")
    d.text((80,256),c["story"]["category"].upper(),font=font(27,True),fill="#a9c5b7")
    d.rectangle((80,311,865,315),fill="#777777")
    display=text.replace("GoodWorld dot news","goodworld.news")
    if i==total-1 and display=="More good news at goodworld.news.":
        display=display[:-1]
    f,ls,step=fit(d,display,785,252,58 if i==0 else 52,30,True)
    y=342
    for line in ls:d.text((80,y),line,font=f,fill="white");y+=step
    # Photo is a separate layer so animation never moves text or credits.
    target=(1080,900);ratio=photo.width/photo.height/(target[0]/target[1])
    img=ImageOps.fit(photo,target,Image.Resampling.LANCZOS) if .67<=ratio<=1.5 else ImageOps.contain(photo,target,Image.Resampling.LANCZOS)
    canvas=Image.new("RGB",target,"#111111")
    canvas.paste(img,((1080-img.width)//2,(720-img.height)//2))
    canvas.save(png.with_name(png.stem+"-photo.png"))
    im.save(png)

def smooth_photo_frame(photo,frame_index):
    # Subpixel crop, fixed optical centre, no rounding to whole-pixel offsets.
    # Absolute frame index keeps the motion continuous across text changes.
    w,h=photo.size
    z=1+0.08*min(frame_index/(30*35),1)
    x=(w-w/z)/2
    y=(h-h/z)/2
    return photo.resize((w,h),Image.Resampling.BICUBIC,box=(x,y,w-x,h-y))

def encode_scene(png,wav,clip,seconds,frame_offset):
    with Image.open(png.with_name(png.stem+"-photo.png")) as source:
        photo=source.convert("RGB")
    if photo.size!=(1080,900):raise ValueError("Invalid photo layer")
    count=max(1,math.ceil(seconds*30-1e-8))
    cmd=["ffmpeg","-v","error","-y","-filter_complex_threads","1","-loop","1","-framerate","30","-i",str(png),"-f","rawvideo","-pix_fmt","rgb24","-s","1080x900","-framerate","30","-i","pipe:0","-i",str(wav),"-filter_complex","[0:v][1:v]overlay=0:620:shortest=1[v]","-map","[v]","-map","2:a","-af","apad","-t",f"{count/30:.6f}","-c:v","libx264","-preset","fast","-crf","20","-maxrate","3000k","-bufsize","3000k","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-ar","48000","-ac","1","-movflags","+faststart",str(clip)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as process:
        try:
            for n in range(count):
                process.stdin.write(smooth_photo_frame(photo,frame_offset+n).tobytes())
        finally:
            process.stdin.close()
        if process.wait()!=0:raise RuntimeError("Smooth scene encoding failed")
    return count

MAX_VIDEO_BYTES=20_000_000

def video_validation_errors(probe, size):
    streams=probe.get("streams",[])
    errors=[]
    if not any(x.get("codec_name")=="h264" and x.get("width")==1080 and x.get("height")==1920 and x.get("pix_fmt")=="yuv420p" for x in streams):
        errors.append("expected H.264 1080x1920 yuv420p")
    if not any(x.get("codec_name")=="aac" for x in streams):
        errors.append("missing AAC audio")
    try:
        duration=float(probe.get("format",{}).get("duration",0))
    except (TypeError,ValueError):
        duration=0
    if not 19.9<=duration<=40.5:
        errors.append(f"container duration {duration:.3f}s outside 19.9–40.5s")
    if not 10000<=size<=MAX_VIDEO_BYTES:
        errors.append(f"file size {size} bytes outside 10000–{MAX_VIDEO_BYTES}")
    return errors

def inspect_video(video):
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","stream=codec_name,width,height,pix_fmt:format=duration","-of","json",str(video)]))
    size=video.stat().st_size
    errors=video_validation_errors(probe,size)
    print("Video probe:",json.dumps({"bytes":size,"duration":probe.get("format",{}).get("duration"),"streams":probe.get("streams",[]),"errors":errors},ensure_ascii=False),flush=True)
    return errors

def finalize_video(video):
    errors=inspect_video(video)
    # A detailed scene can exceed the private storage/bridge limit even at
    # the approved CRF. Re-encode once, without trimming or changing speech.
    # Never mark an invalid video ready, and never retry any social upload.
    if video.stat().st_size>MAX_VIDEO_BYTES and len(errors)==1 and errors[0].startswith("file size "):
        smaller=video.with_name("size-controlled.mp4")
        subprocess.run(["ffmpeg","-v","error","-y","-i",str(video),"-map","0:v:0","-map","0:a:0","-c:v","libx264","-preset","slow","-crf","20","-maxrate","2600k","-bufsize","2600k","-pix_fmt","yuv420p","-c:a","copy","-movflags","+faststart",str(smaller)],check=True)
        errors=inspect_video(smaller)
        if not errors:
            smaller.replace(video)
    if errors:
        raise ValueError("Video validation failed: "+"; ".join(errors))

def build(c,out,pipeline=None):
    out.mkdir(parents=True,exist_ok=True)
    from reel_preview import voice_pipeline, narrate
    photo=photo_of(c);parts=script(c);pipeline=pipeline or voice_pipeline()
    # Measure all narration before expensive rendering; never cut a spoken sentence.
    import wave
    scenes=[]
    for i,part in enumerate(parts):
        wav=out/f"{i:02}.wav"
        scenes.append((part,wav,narrate(pipeline,part,wav)))
    total=sum(s[2] for s in scenes)
    # Keep the hook, at least two distinct verified facts and the closing CTA.
    # Drop only an optional third fact if a modest tempo adjustment is insufficient.
    if total>39.0*1.15 and len(scenes)>=5:
        scenes.pop(-2)
        total=sum(s[2] for s in scenes)
    if total>39.0:
        rate=total/39.0
        if rate>1.25:
            raise ValueError(f"Narration too long for safe tempo: {total:.2f}s")
        adjusted=[]
        for i,(part,wav,_) in enumerate(scenes):
            faster=out/f"tempo-{i:02}.wav"
            subprocess.run(["ffmpeg","-v","error","-y","-i",str(wav),"-af",f"atempo={rate:.6f}",str(faster)],check=True)
            with wave.open(str(faster),"rb") as audio:
                seconds=audio.getnframes()/audio.getframerate()
            adjusted.append((part,faster,seconds))
        scenes=adjusted
    parts=[s[0] for s in scenes]
    clips=[];duration=0;frame_offset=0
    for i,(part,wav,seconds) in enumerate(scenes):
        png=out/f"{i:02}.png";clip=out/f"{i:02}.mp4"
        if i==len(scenes)-1 and duration+seconds<20:
            seconds=20.1-duration
        duration+=seconds
        render(c,photo,part,i,len(scenes),png)
        frame_offset+=encode_scene(png,wav,clip,seconds,frame_offset)
        clips.append(clip.name)
    if not 20<=duration<=40:raise ValueError("Rendered duration outside 20–40 seconds")
    concat=out/"concat.txt";concat.write_text("".join(f"file '{p}'\n" for p in clips),encoding="utf-8")
    final=out/"GoodWorld_Reel.mp4"
    subprocess.run(["ffmpeg","-v","error","-y","-f","concat","-safe","1","-i",str(concat),"-c","copy","-movflags","+faststart",str(final)],check=True)
    finalize_video(final)
    tags={"Happy Endings":"#HappyEndings #InspiringStories","Animal Rescues":"#AnimalRescue #AnimalWelfare","Human Kindness":"#KindnessMatters #InspiringStories","Nature Returns":"#NatureNews #Conservation","Medical Miracles":"#MedicalNews #ScienceNews"}
    caption=c["title"]+"\n\n"+c["summary"]+"\n\nRead more at goodworld.news (link in bio).\n\n#GoodWorld #GoodNews #PositiveNews "+tags.get(c["story"]["category"],"#InspiringStories #HopefulNews")+"\n\n"+c["credit"]+"\nPhoto credits: "+c["story"]["url"]
    if len(caption)>2150:raise ValueError("Caption too long")
    (out/"caption.txt").write_text(caption,encoding="utf-8")
    (out/"manifest.json").write_text(json.dumps({"slug":c["story"]["slug"],"source":c["story"]["url"],"voice":VOICE,"duration":duration,"narration":parts,"format_version":4,"motion":"continuous_subpixel","credit":c["credit"],"rights":c["story"]["url"],"full_rights":c["rights"]},ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"Rendered {c['story']['slug']}, {duration:.2f}s, {VOICE}, validated MP4",flush=True)
    return final,caption

def recent_reels():
    q={"fields":"id,caption,media_product_type,timestamp,permalink","limit":50};rows=[];seen=set()
    cutoff=dt.datetime.now(TZ).date()-dt.timedelta(days=7)
    for _ in range(10):
        r=graph(ACCOUNT+"/media",q)
        if not isinstance(r.get("data"),list):raise ValueError("Incomplete media")
        items=r["data"];rows.extend(x for x in items if x.get("media_product_type")=="REELS")
        if not r.get("paging",{}).get("next") or (items and all(dt.datetime.fromisoformat(x["timestamp"].replace("Z","+00:00")).astimezone(TZ).date()<cutoff for x in items)):return rows
        cursor=r["paging"].get("cursors",{}).get("after")
        if not cursor or cursor in seen:raise ValueError("Incomplete media pagination")
        seen.add(cursor);q["after"]=cursor
    raise ValueError("Media pagination limit")

def recent_feed():
    today=dt.datetime.now(TZ).date()
    raw=request(SITE+"/feed.xml")[0]
    if dt.datetime.now(TZ).hour>=9:
        from promotion_prepare import verified_live_edition
        verified_live_edition(today,raw)
    stories=[];seen=set()
    for delta in range(7):
        day=today-dt.timedelta(days=delta)
        for story in stories_from_feed(raw,day):
            if story["slug"] not in seen:
                seen.add(story["slug"]);stories.append(story)
    return stories

def preparation_slots(now,target_day,occupied):
    if target_day==now.date()+dt.timedelta(days=1):
        return [] if 4 in occupied else [4]
    if target_day!=now.date():return []
    minute=now.hour*60+now.minute
    # Prepare in an open slot when there is still time to render, not only before its start.
    # Before today's edition is live, reserve only the morning slot.
    return [slot for hour,slot in QUEUE_SLOTS.items()
            if slot not in occupied and (now.hour>=9 or slot==4)
            and minute<min(hour*60+20+120,1440)-15]

def prepare_queue(target_day=None):
    now=dt.datetime.now(TZ)
    target_day=target_day or now.date()
    extra={"x-gw-queue-day":target_day.isoformat()}
    q=bridge("queue-list",extra=extra)
    if q.get("day")!=target_day.isoformat() or not isinstance(q.get("rows"),list):raise ValueError("Invalid daily queue")
    rows=q["rows"];occupied={r["slot"] for r in rows}|set(q["occupied"])
    slots=preparation_slots(now,target_day,occupied)
    print("Queue day:",target_day,"previously ready:",len(rows),"remaining slots:",slots,flush=True)
    if not slots:return
    # Clean only old video objects, preserving the private publication history.
    if target_day==now.date():
        try:bridge("queue-clean")
        except RuntimeError:print("Old queue cleanup unavailable; no current files removed",flush=True)
    # Slot 6 belongs exclusively to the current edition digest. Never fill it
    # with an ordinary story if today’s full live edition is unavailable.
    pipeline=None
    if 6 in slots:
        slots.remove(6)
        try:
            from five_good_things_preview import build as build_digest
            from reel_preview import voice_pipeline
            from youtube_publish import manifest as validate
            pipeline=voice_pipeline()
            with tempfile.TemporaryDirectory(prefix="goodworld-digest-") as tmp:
                out=Path(tmp)
                _,caption=build_digest(target_day,out,pipeline)
                slug,title,_,raw=validate(out)
                m=json.loads((out/"manifest.json").read_text("utf-8"))
                payload=dict(title=title,caption=caption,manifest=m,sha256=hashlib.sha256(raw).hexdigest())
                enc=base64.b64encode(json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode()).decode("ascii")
                if len(enc)>10000:raise ValueError("Digest metadata too large")
                if 6 not in preparation_slots(dt.datetime.now(TZ),target_day,occupied):raise ValueError("Digest slot elapsed")
                res=bridge("queue-put",slug,raw,"video/mp4",{**extra,"x-gw-slot":"6","x-gw-meta":enc})
                if res.get("ok") is not True or res.get("slot")!=6 or res.get("slug")!=slug:raise ValueError("Digest queue not confirmed")
                print("Ready top-five digest slot 6:",slug,flush=True)
                occupied.add(6)
        except Exception as e:
            print("::warning::Daily digest not prepared:",type(e).__name__,str(e) if isinstance(e,(ValueError,RuntimeError)) else "safe diagnostic",flush=True)
    if not slots:return
    used={r["slug"] for r in rows}|set(q["used"])
    feed=recent_feed()
    if not feed:raise ValueError("No current or recent published stories")
    candidates=[]
    for story in feed:
        if story["slug"] in used:continue
        try:c=candidate(story)
        except Exception:c=None
        if c:candidates.append(c)
    candidates.sort(key=lambda c:(-c["story"]["date"].astimezone(TZ).date().toordinal(),-c["score"],c["story"]["slug"]))
    print("Eligible fresh videos:",len(candidates),flush=True)
    if not candidates:
        if rows:
            print("::warning::Partial queue: no additional legally eligible recent stories; existing files retained",flush=True);return
        raise ValueError("No legally eligible videos")
    from reel_preview import voice_pipeline
    pipeline=pipeline or voice_pipeline()
    for c in candidates:
        slots=[slot for slot in slots if slot in preparation_slots(dt.datetime.now(TZ),target_day,occupied)]
        if not slots:break
        with tempfile.TemporaryDirectory(prefix="goodworld-video-") as tmp:
            out=Path(tmp)
            try:
                video,caption=build(c,out,pipeline)
                # Reuse the production YouTube metadata validator before marking ready.
                from youtube_publish import manifest as validate
                slug,_,_,raw=validate(out)
                m=json.loads((out/"manifest.json").read_text("utf-8"))
                payload=dict(title=c["title"],caption=caption,manifest=m,sha256=hashlib.sha256(raw).hexdigest())
                enc=base64.b64encode(json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode()).decode("ascii")
                if len(enc)>10000:raise ValueError("Queue metadata too large")
            except (ValueError,RuntimeError,subprocess.CalledProcessError) as e:
                reason=str(e) if isinstance(e,ValueError) and str(e) in ("Not enough distinct verified facts for a compelling short","Invalid image","Unbreakable text","Rendered duration outside 20–40 seconds","Video validation failed","Caption too long","Queue metadata too large","Metadata too long","Invalid verified Reel manifest","Missing video credits") else type(e).__name__
                if isinstance(e,ValueError) and str(e).startswith("Video validation failed: "):
                    reason=str(e)
                print("Skipped candidate:",c["story"]["slug"],reason,flush=True);continue
            # Re-evaluate the open slots after rendering; no late reservation or duplicate.
            slots=[slot for slot in slots if slot in preparation_slots(dt.datetime.now(TZ),target_day,occupied)]
            if not slots:break
            res=bridge("queue-put",slug,raw,"video/mp4",{**extra,"x-gw-slot":str(slots[0]),"x-gw-meta":enc})
            if res.get("ok") is not True or res.get("slug")!=slug or res.get("slot")!=slots[0]:raise ValueError("Queue storage not confirmed")
            print("Ready video slot",slots.pop(0),slug,flush=True)
    q=bridge("queue-list",extra=extra)
    print("Verified ready queue:",target_day,len(q["rows"]),"/",1 if target_day!=now.date() else 6,flush=True)
    if not q["rows"]:raise ValueError("No videos ready")
    if slots:print("::warning::Partial queue: not enough eligible stories; retry at next preparation run",flush=True)

def prepare_all():
    now=dt.datetime.now(TZ)
    errors=[]
    # Today's remaining slots first. Once the live edition is verified, reserve
    # tomorrow's morning video independently even if today's queue is already full.
    days=[now.date()]+([now.date()+dt.timedelta(days=1)] if now.hour>=9 else [])
    for target_day in days:
        try:prepare_queue(target_day)
        except (ValueError,RuntimeError,subprocess.CalledProcessError) as e:
            errors.append(str(target_day))
            print("::warning::Preparation incomplete:",target_day,type(e).__name__,flush=True)
    if errors:raise ValueError("Incomplete preparation for "+", ".join(errors))

def publication_slot(now):
    n=now.hour*60+now.minute
    return next((slot for start,slot in ((500,4),(740,1),(860,6),(980,2),(1220,3),(1400,5)) if start<=n<min(start+120,1440)),None)

def load_queued(out,catchup=False):
    q=bridge("queue-get",extra={"x-gw-catchup":"1"} if catchup else None)
    if q.get("ready") is not True:return None
    slug=q["slug"];m=q["manifest"];caption=q["caption"]
    digest=q["slot"]==6
    if m.get("slug")!=slug or q["title"]!=caption.split("\n",1)[0]:raise ValueError("Invalid queue manifest")
    if digest:
        from digest_manifest import validate as validate_digest
        validate_digest(m,caption,dt.datetime.now(TZ).date())
    elif m.get("source")!=SITE+"/stories/"+slug+".html" or m.get("format")=="daily_top5":raise ValueError("Invalid ordinary queue manifest")
    parsed=u.urlsplit(q["video_url"])
    if parsed.scheme!="https" or parsed.netloc!="jdmpmrhyjitmjyjuhtds.supabase.co" or not parsed.path.startswith("/storage/v1/object/sign/goodworld-reels-private/queue/"):raise ValueError("Unexpected private video URL")
    raw,mime=request(q["video_url"],limit=20000000)
    if len(raw)!=q["byte_count"] or hashlib.sha256(raw).hexdigest()!=q["sha256"]:raise ValueError("Queued video checksum mismatch")
    # Revalidate the live story and its license immediately before distribution.
    if digest:
        from digest_manifest import revalidate
        revalidate(m,caption)
    else:
        today=dt.datetime.now(TZ).date()
        story=next((x for x in recent_feed() if x["slug"]==slug),None)
        current=candidate(story) if story else None
        if not current or current["title"]!=q["title"] or current["credit"]!=compact_credit(m["credit"]) or current["rights"]!=m.get("full_rights",m["rights"]) or ("full_rights" in m and m["rights"]!=m["source"]) or current["summary"] not in caption:raise ValueError("Article or photo provenance changed after rendering")
    out.mkdir(parents=True,exist_ok=True)
    video=out/"GoodWorld_Reel.mp4";video.write_bytes(raw)
    (out/"caption.txt").write_text(caption,encoding="utf-8")
    (out/"manifest.json").write_text(json.dumps(m,ensure_ascii=False),encoding="utf-8")
    from youtube_publish import manifest as validate
    validate(out)
    print("Using pre-rendered queue slot:",q["slot"],slug,flush=True)
    return slug,video,caption,q

def main(mode,out):
    if mode=="prepare":
        prepare_all();return
    if mode=="check":
        q=bridge("queue-list")
        print("Verified queue rows:",len(q["rows"]),flush=True);return
    if mode=="verify":
        print("Instagram API diagnostics disabled; publishing only",flush=True);return
        me=graph(ACCOUNT,{"fields":"id,username"})
        if str(me.get("id"))!=ACCOUNT or me.get("username")!=HANDLE:raise ValueError("Wrong Instagram account")
        reconcile_pending(bridge,recent_reels())
        control=bridge("control")
        if control.get("paused") is True:
            print("Instagram publishing paused: account restriction; no upload",flush=True);return
        if control.get("paused") is not False:raise ValueError("Unverified account control")
        ledger=bridge("list")
        if ledger.get("day")!=dt.datetime.now(TZ).date().isoformat() or not isinstance(ledger.get("rows"),list):raise ValueError("Invalid Instagram ledger")
        if ledger.get("pending"):raise ValueError("Previous Reel confirmation pending")
        for row in ledger["rows"]:
            mid=str(row.get("media_id") or "")
            if not re.fullmatch(r"[0-9]+",mid):raise ValueError("Invalid confirmed media ID")
            p=graph(mid,{"fields":"id,permalink,media_product_type"})
            if str(p.get("id"))!=mid or p.get("media_product_type")!="REELS" or not re.fullmatch(r"https://(?:www\.)?instagram\.com/(?:p|reel)/[A-Za-z0-9_-]+/?",p.get("permalink","")):raise ValueError("Confirmed Reel not verified")
        if ledger["rows"]:
            mid=str(ledger["rows"][0]["media_id"])
            try:
                result=graph(mid+"/insights",{"metric":"reach"})
                rows=result.get("data")
                if not isinstance(rows,list) or not any(isinstance(x,dict) and x.get("name")=="reach" for x in rows):raise ValueError("Reach metric missing")
                print("Instagram Insights reach permission verified",flush=True)
            except (RuntimeError,ValueError) as e:
                print("::warning::Instagram Insights not confirmed: "+str(e),flush=True)
        else:
            print("Instagram Insights check skipped: no confirmed Reel today",flush=True)
        print("Verified Instagram account and confirmed Reels:",len(ledger["rows"]),"; no upload",flush=True);return
    now=dt.datetime.now(TZ)
    expected_day=os.environ.get("EXPECTED_DAY","");expected_slot=os.environ.get("EXPECTED_SLOT","")
    if publication_slot(now)!=3 or expected_day!=now.date().isoformat() or expected_slot!="3":
        print("Outside requested Instagram slot; no API request",flush=True);return
    initial_control=bridge("control")
    if initial_control.get("paused") is not False:
        print("Instagram paused; no API request",flush=True);return
    initial_ledger=bridge("list")
    if initial_ledger.get("pending") or initial_ledger.get("rows"):
        print("Instagram ledger occupied; no API request",flush=True);return
    me=graph(ACCOUNT,{"fields":"id,username"})
    if str(me.get("id"))!=ACCOUNT or me.get("username")!=HANDLE:raise ValueError("Wrong Instagram account")
    reconcile_pending(bridge,recent_reels())
    control=bridge("control")
    if control.get("paused") is True:
        print("Instagram publishing paused: account restriction; no upload",flush=True);return
    if control.get("paused") is not False:raise ValueError("Unverified account control")
    now=dt.datetime.now(TZ);ledger=bridge("list")
    if ledger.get("day")!=now.date().isoformat() or not isinstance(ledger.get("rows"),list):raise ValueError("Invalid ledger")
    expected_day=os.environ.get("EXPECTED_DAY","");expected_slot=os.environ.get("EXPECTED_SLOT","")
    if publication_slot(now)!=3 or ((expected_day or expected_slot) and (expected_day!=now.date().isoformat() or expected_slot!="3")):
        print("Outside Instagram publication slot; no upload",flush=True);return
    if ledger.get("pending"):
        raise ValueError("Previous Reel confirmation pending; no upload")
    prior=next((r for r in ledger["rows"] if r["slot"]==3),None)
    if prior:
        if not prior.get("media_id"):raise ValueError("Instagram slot unconfirmed")
        p=graph(str(prior["media_id"]),{"fields":"id,permalink,media_product_type"})
        if str(p.get("id"))!=str(prior["media_id"]) or p.get("media_product_type")!="REELS" or not re.fullmatch(r"https://(?:www\.)?instagram\.com/(?:p|reel)/[A-Za-z0-9_-]+/?",p.get("permalink","")):raise ValueError("Existing Instagram Reel not verified")
        print("Instagram already confirmed:",p["permalink"],flush=True);return
    loaded=load_queued(out)
    if loaded is None:raise ValueError("No ready video for this slot; publishing stopped")
    if loaded[3]["slot"]!=3:raise ValueError("Slot changed; no upload")
    slug,video,caption,q=loaded
    recent=recent_reels()
    if sum(dt.datetime.fromisoformat(r["timestamp"].replace("Z","+00:00")).astimezone(TZ).date()==now.date() for r in recent)>=1:
        print("Reduced daily Reel limit reached; no upload",flush=True);return
    if any(q["title"] in (r.get("caption") or "") for r in recent):raise ValueError("Instagram duplicate")
    current=dt.datetime.now(TZ)
    if publication_slot(current)!=3 or current.date()!=now.date():
        print("Reel slot expired before claim; no upload",flush=True);return
    signed=bridge("prepare",slug,video.read_bytes(),"video/mp4").get("video_url","")
    if not signed.startswith("https://jdmpmrhyjitmjyjuhtds.supabase.co/storage/v1/object/sign/goodworld-reels-private/"):raise ValueError("Invalid signed video URL")
    cid=str(graph(ACCOUNT+"/media",{"media_type":"REELS","video_url":signed,"caption":caption,"share_to_feed":"false"},True).get("id",""))
    if not re.fullmatch(r"[0-9]+",cid):raise ValueError("Invalid container")
    for _ in range(36):
        status=graph(cid,{"fields":"status_code"}).get("status_code")
        if status=="FINISHED":break
        if status in ("ERROR","EXPIRED","PUBLISHED"):raise ValueError("Container "+status)
        time.sleep(5)
    else:raise ValueError("Container not ready")
    pid=str(graph(ACCOUNT+"/media_publish",{"creation_id":cid},True).get("id",""))
    if not re.fullmatch(r"[0-9]+",pid):raise ValueError("Invalid media ID")
    p=graph(pid,{"fields":"id,caption,permalink,media_product_type"})
    link=p.get("permalink","")
    if str(p.get("id"))!=pid or p.get("media_product_type")!="REELS" or " ".join((p.get("caption") or "").split())!=" ".join(caption.split()) or not re.fullmatch(r"https://(?:www\.)?instagram\.com/(?:p|reel)/[A-Za-z0-9_-]+/?",link):raise ValueError("Publication not verified")
    if not bridge("confirm",slug,json.dumps({"media_id":pid,"permalink":link}).encode()).get("ok"):raise ValueError("Ledger confirmation failed")
    print("Published reel:",link,flush=True)
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",choices=["check","prepare","publish","verify"],default="check")
    parser.add_argument("--out",type=Path,default=Path("daily-reel"))
    args=parser.parse_args()
    try:main(args.mode,args.out)
    except Exception as e:
        print("Reel failed:",type(e).__name__,str(e) if isinstance(e,(ValueError,RuntimeError)) else "safe diagnostic",flush=True)
        raise SystemExit(1)

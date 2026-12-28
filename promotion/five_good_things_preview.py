#!/usr/bin/env python3
"""Private 9:16 five-story pilot; no social API calls or uploads."""
import argparse, datetime as dt, json, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
from bluesky_publish import SITE, TZ, request
from daily_digest_preview import verified_digest_edition, sentence_list, draw_text
from reels_publish import ArticlePage, candidate, photo_of, font, fit, similar
from reel_preview import voice_pipeline, narrate

SIZE=(1080,1920)
BG="#111111"
MINT="#a9c5b7"

def verified_story(s):
    page=ArticlePage()
    page.feed(request(s["url"])[0].decode("utf-8"))
    if page.canonical!=s["url"] or page.meta.get("og:type")!="article" or page.meta.get("og:title","").strip()!=s["title"]:
        raise ValueError("Unverified article metadata")
    title=s["title"].rstrip(".!?")+"."
    summary=" ".join(page.meta.get("og:description","").split())
    body=" ".join("".join(page.body).split())
    if not summary or not body or not 5<=len(title.split())<=26:
        return None
    extras=[x for x in sentence_list(summary)+sentence_list(body)
            if 6<=len(x.split())<=17 and not similar(x,title)]
    try:
        c=candidate(s)
        photo=photo_of(c) if c else None
    except (ValueError,RuntimeError,OSError):
        c=photo=None
    return dict(story=s,title=title,extra=extras[0] if extras else "",candidate=c,photo=photo)

def scene(path,item,i,day,extra):
    im=Image.new("RGB",SIZE,BG)
    d=ImageDraw.Draw(im)
    d.text((80,170),"goodworld",font=font(62,True),fill="white")
    d.text((80,258),f"5 GOOD THINGS TODAY  /  {i+1} OF 5",font=font(30,True),fill=MINT)
    d.text((80,305),day.strftime("%d %B %Y").upper(),font=font(25,True),fill=MINT)
    d.rectangle((80,350,865,354),fill="#777777")
    s=item["story"]
    d.text((80,390),s["category"].upper(),font=font(27,True),fill=MINT)
    y=draw_text(d,s["title"],80,450,785,300,58,32,True)
    if extra:
        draw_text(d,extra,80,max(y+25,755),785,240,36,25)
    photo=item["photo"]; c=item["candidate"]; credit=None
    if photo is not None and c:
        try:
            credit=c["credit"]
            f,ls,step=fit(d,credit,785,160,23,17)
            pic=ImageOps.contain(photo,(920,530),Image.Resampling.LANCZOS)
            im.paste(pic,((1080-pic.width)//2,1010+(530-pic.height)//2))
            y=1555
            for line in ls:
                d.text((80,y),line,font=f,fill=MINT);y+=step
        except (ValueError,RuntimeError,OSError):
            d.rectangle((0,1000,1080,1720),fill=BG)
            credit=None
    if i==4:
        d.text((80,1730),"More good news at goodworld.news",font=font(30,True),fill="white")
    im.save(path)
    return credit

def build(day,out):
    all_stories=verified_digest_edition(day)
    items=[x for s in all_stories if (x:=verified_story(s)) is not None]
    # Prefer rights-cleared photos and existing editorial video score; text-only
    # fallback is safer than an unlicensed or misleading photograph.
    items.sort(key=lambda x:(x["photo"] is not None,(x["candidate"] or {}).get("score",0)),reverse=True)
    items=items[:5]
    if len(items)!=5:raise ValueError("Five verified stories unavailable")
    out.mkdir(parents=True,exist_ok=True)
    pipeline=voice_pipeline()
    intro="Five good things in today’s news."
    outro="More good news at GoodWorld dot news."
    total_words=sum(len(x["title"].split()) for x in items)+len((intro+" "+outro).split())
    extras=[""]*5
    for i,x in enumerate(items):
        if x["extra"] and total_words+len(x["extra"].split())<=112 and total_words<100:
            extras[i]=x["extra"];total_words+=len(x["extra"].split())
    def make_audio():
        durations=[]
        for i,x in enumerate(items):
            narration=" ".join(v for v in (intro if i==0 else "",x["title"],extras[i],outro if i==4 else "") if v)
            durations.append(narrate(pipeline,narration,out/f"{i:02d}.wav"))
        return durations
    durations=make_audio()
    if sum(durations)>57:
        extras=[""]*5
        durations=make_audio()
    if sum(durations)>59:
        raise ValueError("Verified narration exceeds one-minute pilot limit")
    # Keep natural voice; short extra reading time on each story if necessary.
    pad=max(.10,(45.1-sum(durations))/5)
    if pad>3.0 or sum(durations)+5*pad>59.7:
        raise ValueError("Narration outside 45–60 second pilot range")
    clips=[];credits=[]
    for i,x in enumerate(items):
        png=out/f"{i:02d}.png";wav=out/f"{i:02d}.wav";mp4=out/f"{i:02d}.mp4"
        credit=scene(png,x,i,day,extras[i])
        if credit:
            credits.append(credit+" "+x["candidate"]["rights"])
        seconds=durations[i]+pad
        subprocess.run(["ffmpeg","-v","error","-y","-loop","1","-framerate","25","-i",str(png),"-i",str(wav),"-af","apad","-t",f"{seconds:.6f}","-c:v","libx264","-preset","fast","-tune","stillimage","-crf","23","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-ar","48000","-ac","1","-movflags","+faststart",str(mp4)],check=True)
        clips.append(mp4.name)
    concat=out/"concat.txt"
    concat.write_text("".join(f"file '{p}'\n" for p in clips),encoding="utf-8")
    final=out/"GoodWorld_Five_Good_Things.mp4"
    subprocess.run(["ffmpeg","-v","error","-y","-f","concat","-safe","1","-i",str(concat),"-c","copy","-movflags","+faststart",str(final)],check=True)
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","stream=codec_name,width,height,pix_fmt:format=duration","-of","json",str(final)]))
    duration=float(probe["format"]["duration"])
    if not 45<=duration<=60 or not any(x.get("codec_name")=="h264" and x.get("width")==1080 and x.get("height")==1920 and x.get("pix_fmt")=="yuv420p" for x in probe["streams"]) or not any(x.get("codec_name")=="aac" for x in probe["streams"]):
        raise ValueError("Pilot media verification failed")
    if final.stat().st_size>20_000_000:raise ValueError("Pilot exceeds shared video size limit")
    caption=f"5 good things today | {day:%d %B %Y}\n\nMore good news at goodworld.news.\n\n"
    # Separate captions retain attribution and distinguish the experiment's UTM
    # from ordinary daily news. No article URLs in the caption: avoid triggering
    # existing single-story YouTube duplicate detection.
    for i,x in enumerate(items,1):
        caption+=f"{i}. {x['story']['title']}\n"
    if credits:caption+="\nPhoto credits:\n"+"\n".join(credits)
    for channel in ("youtube","instagram","facebook"):
        text=caption+f"\n\n{SITE}/?utm_source={channel}&utm_medium=social&utm_campaign=five_good_things"
        (out/f"caption-{channel}.txt").write_text(text,encoding="utf-8")
    (out/"manifest.json").write_text(json.dumps({"day":day.isoformat(),"title":f"5 Good Things Today | {day:%d %B %Y}","stories":[{"slug":x["story"]["slug"],"url":x["story"]["url"],"title":x["story"]["title"]} for x in items],"duration":duration,"format":"vertical_pilot","voice":"af_heart","photos":len(credits),"published":False},indent=2),encoding="utf-8")
    print(f"Verified five-story vertical pilot: {duration:.1f}s, {len(credits)} credited photos, no upload",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--day",type=dt.date.fromisoformat,default=dt.datetime.now(TZ).date())
    p.add_argument("--out",type=Path,default=Path("five-good-things-preview"))
    a=p.parse_args()
    build(a.day,a.out)

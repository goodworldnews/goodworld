#!/usr/bin/env python3
"""Render a private landscape digest of a complete, verified live GoodWorld edition."""
import argparse, datetime as dt, json, re, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
from bluesky_publish import SITE, TZ, ORDER, request, stories_from_feed
from xml.etree import ElementTree as ET
from reels_publish import ArticlePage, candidate, photo_of, font, fit, similar
from reel_preview import voice_pipeline, narrate

SIZE=(1280,720)
BG="#123D31"
MINT="#C1E8CC"

def sentence_list(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ0-9])",text) if s.strip()]

def story_content(s):
    page=ArticlePage()
    page.feed(request(s["url"])[0].decode("utf-8"))
    if page.canonical!=s["url"] or page.meta.get("og:type")!="article" or page.meta.get("og:title","").strip()!=s["title"]:
        raise ValueError("Unverified article metadata")
    summary=" ".join(page.meta.get("og:description","").split())
    body=" ".join("".join(page.body).split())
    if not summary or not body:
        raise ValueError("Missing published article text")
    parts=[s["title"].rstrip(".!?")+"."]
    for sentence in sentence_list(summary)+sentence_list(body):
        if not 6<=len(sentence.split())<=45 or any(similar(sentence,x) for x in parts):
            continue
        if sum(len(x.split()) for x in parts)+len(sentence.split())>66:
            continue
        parts.append(sentence)
        if sum(len(x.split()) for x in parts)>=45:
            break
    if sum(len(x.split()) for x in parts)<25:
        raise ValueError("Not enough distinct published facts")
    return " ".join(parts)

def draw_text(d,text,x,y,w,h,large,small,bold=False,color="white"):
    f,ls,step=fit(d,text,w,h,large,small,bold)
    for line in ls:
        d.text((x,y),line,font=f,fill=color)
        y+=step
    return y

def slide(path,day,index=None,s=None,narration="",c=None):
    im=Image.new("RGB",SIZE,BG)
    d=ImageDraw.Draw(im)
    d.text((56,42),"goodworld",font=font(40,True),fill="white")
    d.text((56,105),day.strftime("%d %B %Y").upper(),font=font(20,True),fill=MINT)
    d.rectangle((56,145,1224,148),fill=MINT)
    if s is None:
        headline="10 positive stories today" if index==0 else "The world is better than you think."
        draw_text(d,headline,56,216,1168,180,67,42,True)
        d.text((56,470),"goodworld.news",font=font(68,True),fill=MINT)
        d.text((56,565),"Read the full stories on our website.",font=font(32),fill="white")
    else:
        d.text((56,172),f"{index:02d} / 10   {s['category'].upper()}",font=font(23,True),fill=MINT)
        # Photos are optional: use the existing strict publication-rights validator.
        # If attribution cannot fit, use text only rather than truncating credits.
        with_photo=False
        if c:
            try:
                img=photo_of(c)
                credit=c["credit"]
                f,ls,step=fit(d,credit,490,105,19,15)
                photo=ImageOps.contain(img,(490,315),Image.Resampling.LANCZOS)
                im.paste(photo,(734+(490-photo.width)//2,218+(315-photo.height)//2))
                y=542
                for line in ls:
                    d.text((734,y),line,font=f,fill=MINT);y+=step
                with_photo=True
            except (ValueError,RuntimeError,OSError):
                d.rectangle((734,218,1224,655),fill=BG)
        w=640 if with_photo else 1168
        end=draw_text(d,s["title"],56,220,w,192,42,25,True)
        detail=narration[len(s["title"].rstrip(".!?")+"."):].strip()
        draw_text(d,detail,56,max(end+26,380),w,640-max(end+26,380),28,18,color="white")
        d.text((56,673),"Read the full story at goodworld.news",font=font(21,True),fill=MINT)
    im.save(path)

def verified_digest_edition(day):
    # The multilingual sitemap has grown beyond the legacy 12 MB cap.
    # Keep a hard bound and check all ten canonical article URLs.
    stories=stories_from_feed(request(SITE+"/feed.xml",limit=4_000_000)[0],day)
    if len(stories)!=10 or {s["category"] for s in stories}!=set(ORDER):
        raise ValueError("Current live edition incomplete")
    sitemap=ET.fromstring(request(SITE+"/sitemap.xml",limit=52_428_800)[0])
    urls={x.text for x in sitemap.findall("{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
    if any(s["url"] not in urls for s in stories):
        raise ValueError("Current edition missing from live sitemap")
    print("Verified ten canonical digest articles",flush=True)
    return stories

def build(day,out):
    stories=verified_digest_edition(day)
    out.mkdir(parents=True,exist_ok=True)
    pipeline=voice_pipeline()
    intro="Welcome to GoodWorld. Here are ten positive stories from around the world, in today's edition."
    outro="Find all ten full stories and their sources at GoodWorld dot news. The world is better than you think."
    scenes=[(0,None,intro,None)]
    for i,s in enumerate(stories,1):
        narration=story_content(s)
        try:
            c=candidate(s)
        except (ValueError,RuntimeError,OSError):
            c=None
        scenes.append((i,s,narration,c))
    scenes.append((11,None,outro,None))
    clips=[];total=0
    for i,s,narration,c in scenes:
        png=out/f"{i:02d}.png";wav=out/f"{i:02d}.wav";mp4=out/f"{i:02d}.mp4"
        slide(png,day,i,s,narration,c)
        duration=narrate(pipeline,narration,wav)
        total+=duration
        subprocess.run(["ffmpeg","-v","error","-y","-loop","1","-framerate","25","-i",str(png),"-i",str(wav),"-t",f"{duration:.6f}","-c:v","libx264","-preset","fast","-tune","stillimage","-crf","23","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-ar","48000","-ac","1","-movflags","+faststart",str(mp4)],check=True)
        clips.append(mp4.name)
        print(f"Digest scene {i}: {duration:.1f}s",flush=True)
    if not 120<=total<=330:
        raise ValueError(f"Digest duration {total:.1f}s outside preview range")
    concat=out/"concat.txt"
    concat.write_text("".join(f"file '{p}'\n" for p in clips),encoding="utf-8")
    final=out/"GoodWorld_Daily_Digest.mp4"
    subprocess.run(["ffmpeg","-v","error","-y","-f","concat","-safe","1","-i",str(concat),"-c","copy","-movflags","+faststart",str(final)],check=True)
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","stream=codec_name,width,height,pix_fmt:format=duration","-of","json",str(final)]))
    if not any(x.get("codec_name")=="h264" and x.get("width")==1280 and x.get("height")==720 for x in probe.get("streams",[])) or not any(x.get("codec_name")=="aac" for x in probe.get("streams",[])):
        raise ValueError("Digest media verification failed")
    if not 120<=float(probe["format"]["duration"])<=331:
        raise ValueError("Digest container duration invalid")
    utm="?utm_source=youtube&utm_medium=social&utm_campaign=daily_digest"
    desc="Read today's good news: "+SITE+"/"+utm+"\n\n"
    for s in stories:
        desc+=s["title"]+"\n"+s["url"]+utm+"\n\n"
    desc+="Sources and any photo credits are available in the linked articles. AI narration: Kokoro."
    if len(desc.encode())>4800:raise ValueError("Digest description exceeds YouTube limit")
    (out/"description.txt").write_text(desc,encoding="utf-8")
    (out/"manifest.json").write_text(json.dumps({"day":day.isoformat(),"title":f"10 Good News Stories Today | {day:%d %B %Y}","stories":[s["slug"] for s in stories],"duration":total,"voice":"af_heart","format":"landscape_preview","published":False},indent=2),encoding="utf-8")
    print(f"Verified private digest preview: {total:.1f}s; nothing uploaded",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--day",type=dt.date.fromisoformat,default=dt.datetime.now(TZ).date()-dt.timedelta(days=1))
    p.add_argument("--out",type=Path,default=Path("daily-digest-preview"))
    a=p.parse_args()
    build(a.day,a.out)

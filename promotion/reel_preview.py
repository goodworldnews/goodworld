#!/usr/bin/env python3
"""Offline Kokoro narration and an unpublished GoodWorld video preview."""
import argparse
import io
import json
from pathlib import Path
import subprocess
import datetime as dt
import numpy as np
import soundfile as sf
from kokoro import KPipeline
from PIL import Image, ImageOps, ImageDraw, ImageFont
from bluesky_publish import SITE, Page, request, make_card

VOICE = "af_heart"
SAMPLE_RATE = 24000
SCENES = [
    ("12 YEARS MISSING", "A tiny dog disappeared in Chicago. Twelve years later, she finally came home."),
    ("A TINY CLUE", "Flor was found at a shelter in Indiana. A microchip offered a clue."),
    ("VOLUNTEERS HELPED", "Shelter workers and volunteers tracked down her owner, Vanessa."),
    ("REUNITED AT LAST", "In August 2026, they were reunited in Evanston, Illinois."),
    ("ONE SIMPLE STEP", "Keep your pet's microchip details up to date. It could make all the difference."),
    ("GOOD NEWS EVERY DAY", "Find more stories worth sharing at GoodWorld dot news."),
]
def voice_pipeline():
    return KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M", device="cpu")

def narrate(pipeline, text, target):
    chunks=[]
    for _, _, audio in pipeline(text, voice=VOICE, speed=1.0, split_pattern=r"\n+"):
        if audio is not None:
            chunks.append(np.asarray(audio, dtype=np.float32).reshape(-1))
    if not chunks:
        raise RuntimeError("Kokoro returned no audio")
    audio=np.concatenate(chunks)
    if not np.isfinite(audio).all() or np.max(np.abs(audio))<0.005:
        raise RuntimeError("Invalid narration")
    audio=np.pad(audio,(int(SAMPLE_RATE*0.08),int(SAMPLE_RATE*0.18)))
    sf.write(target,audio,SAMPLE_RATE,subtype="PCM_16")
    return len(audio)/SAMPLE_RATE

def font(size,bold=False):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if bold else "")+".ttf",size)

def lines(d,text,f,width):
    result=[]; line=""
    for word in text.split():
        trial=(line+" "+word).strip()
        if d.textlength(trial,font=f)<=width:
            line=trial
        else:
            if not line:raise ValueError("Unbreakable text")
            result.append(line);line=word
    if line:result.append(line)
    return result

def render_scene(photo,heading,narration,index,path):
    im=Image.new("RGB",(1080,1920),"#111111");d=ImageDraw.Draw(im)
    d.text((80,158),"goodworld",font=font(64,True),fill="white")
    d.text((80,252),"HAPPY ENDINGS  /  USA",font=font(30,True),fill="#bdbdbd")
    d.rectangle((80,310,970,314),fill="#777777")
    im.paste(ImageOps.fit(photo,(1080,650),Image.Resampling.LANCZOS),(0,350))
    d.rectangle((80,945,418,988),fill="#111111")
    d.text((91,953),"REPRESENTATIVE PHOTO",font=font(23,True),fill="white")
    d.text((80,1030),f"{index+1:02d} / {len(SCENES):02d}",font=font(25),fill="#aaaaaa")
    y=1090;f=font(63,True)
    for line in lines(d,heading,f,920):
        d.text((80,y),line,font=f,fill="white");y+=76
    d.rectangle((80,1345,960,1349),fill="#777777")
    y=1390;f=font(43)
    for line in lines(d,narration,f,920):
        d.text((80,y),line,font=f,fill="white");y+=57
    if y>1605:raise ValueError("Subtitle exceeds safe area")
    d.text((80,1630),"goodworld.news",font=font(35,True),fill="#dedede")
    d.text((80,1685),"Photo: Binkleyz / Wikimedia Commons · CC BY 3.0",font=font(22),fill="#bdbdbd")
    d.text((80,1718),"creativecommons.org/licenses/by/3.0/ · cropped",font=font(21),fill="#bdbdbd")
    d.rectangle((80,1760,960,1764),fill="#3a3a3a")
    d.rectangle((80,1760,80+int(880*(index+1)/len(SCENES)),1764),fill="white")
    im.save(path)

def preview(out):
    out.mkdir(parents=True,exist_ok=True)
    story={"slug":"news-b31811babe1e45b7bf5f3a295dec6854","title":"Chihuahua Flor returns home after 12 years thanks to a microchip and volunteers","url":SITE+"/stories/news-b31811babe1e45b7bf5f3a295dec6854.html"}
    _,image=make_card(story)
    if not image:raise ValueError("Original photo not approved")
    p=Page();p.feed(request(story["url"])[0].decode("utf-8"))
    attribution=" ".join(p.caption.split())
    if not all(x in attribution.lower() for x in ("binkleyz","cc by 3.0","representative")):
        raise ValueError("Photo attribution changed; inspect before reuse")
    data,mime=request(image,limit=12000000)
    if mime not in ("image/jpeg","image/png","image/webp"):raise ValueError("Invalid original image")
    with Image.open(io.BytesIO(data)) as original:
        photo=ImageOps.exif_transpose(original).convert("RGB")
    pipeline=voice_pipeline()
    parts=[];sound=[];total=0
    for i,(heading,narration) in enumerate(SCENES):
        wav=out/f"{i:02d}.wav";png=out/f"{i:02d}.png";clip=out/f"{i:02d}.mp4"
        duration=narrate(pipeline,narration,wav);total+=duration
        sound.append(sf.read(wav,dtype="float32")[0])
        render_scene(photo,heading,narration,i,png)
        subprocess.run(["ffmpeg","-v","error","-y","-loop","1","-framerate","30","-i",str(png),"-i",str(wav),"-t",f"{duration:.6f}","-c:v","libx264","-preset","fast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-movflags","+faststart",str(clip)],check=True)
        parts.append(clip.name)
        print(f"Scene {i+1}: {duration:.2f} seconds, Kokoro {VOICE}",flush=True)
    concat=out/"concat.txt";concat.write_text("".join(f"file '{p}'\n" for p in parts),encoding="utf-8")
    final=out/"GoodWorld_Reel_Kokoro.mp4"
    subprocess.run(["ffmpeg","-v","error","-y","-f","concat","-safe","1","-i",str(concat),"-c","copy","-movflags","+faststart",str(final)],check=True)
    sf.write(out/"GoodWorld_Kokoro_voice.wav",np.concatenate(sound),SAMPLE_RATE,subtype="PCM_16")
    (out/"credits.txt").write_text(attribution+"\n"+"\n".join(p.credit_links)+"\nPhoto cropped for video.\n"+story["url"]+"\nNarration: Kokoro-82M af_heart.\n",encoding="utf-8")
    subprocess.run(["ffprobe","-v","error","-show_entries","stream=codec_name,width,height:format=duration","-of","json",str(final)],check=True)
    print(f"Preview complete: {total:.2f}s; nothing published",flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=Path("reel-preview"))
    args=parser.parse_args()
    preview(args.out)

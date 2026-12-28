#!/usr/bin/env python3
"""Metadata contract for the daily top-five digest, independent of voice stack."""
import datetime as dt
import re
from bluesky_publish import SITE, TZ

MARKER="GoodWorld daily digest: "
CAMPAIGN="five_good_things"

def caption_for(m):
    text=m["title"]+"\n\nMore good news at goodworld.news.\n\n"
    text+="\n".join(f"{i}. {s['title']}" for i,s in enumerate(m["stories"],1))
    credits=[f"{i}. {s['photo']['credit']} {s['photo']['rights']}" for i,s in enumerate(m["stories"],1) if s["photo"]]
    if credits:text+="\n\nPhoto credits:\n"+"\n".join(credits)
    return text

def validate(m,caption,day=None):
    if not isinstance(m,dict) or m.get("format")!="daily_top5" or m.get("voice")!="af_heart":
        raise ValueError("Invalid daily digest format")
    d=dt.date.fromisoformat(m["day"])
    if day is not None and d!=day:raise ValueError("Digest edition date mismatch")
    if m.get("slug")!="news-digest-"+d.isoformat() or m.get("source")!=SITE+"/" or m.get("title")!=f"Top 5 Good News Stories Today | {d:%d %B %Y}" or not isinstance(m.get("duration"),(int,float)) or not 45<=m["duration"]<=60:
        raise ValueError("Invalid daily digest manifest")
    stories=m.get("stories")
    if not isinstance(stories,list) or len(stories)!=5:raise ValueError("Invalid five-story selection")
    seen=set()
    for s in stories:
        slug=s["slug"]
        if not re.fullmatch(r"news-[a-z0-9-]{1,100}",slug) or slug.startswith("news-digest-") or slug in seen or s["url"]!=SITE+"/stories/"+slug+".html" or not isinstance(s["title"],str) or not s["title"] or not isinstance(s["extra"],str):
            raise ValueError("Invalid digest story")
        seen.add(slug)
        p=s["photo"]
        if p is not None and (not isinstance(p,dict) or not all(isinstance(p.get(k),str) and p[k] for k in ("credit","rights","image")) or not p["image"].startswith("https://")):
            raise ValueError("Invalid digest photo rights")
    if caption!=caption_for(m) or len(caption)>2150:raise ValueError("Digest caption mismatch")
    return d

def description_for(m,caption):
    d=validate(m,caption)
    desc=MARKER+d.isoformat()+"\n\n"+caption+"\n\nFull stories and source information:\n"
    desc+="\n".join(s["url"] for s in m["stories"])
    desc+="\n\n"+SITE+"/?utm_source=youtube&utm_medium=social&utm_campaign="+CAMPAIGN+"\n\nAI narration: Kokoro.\n#Shorts"
    if len(desc.encode("utf-8"))>4900:raise ValueError("Digest description too long")
    return desc

def is_digest(description):
    return re.search(r"(?m)^GoodWorld daily digest: (\d{4}-\d{2}-\d{2})$",description or "") is not None

def revalidate(m,caption):
    from promotion_prepare import verified_live_edition
    from reels_publish import ArticlePage,candidate
    from bluesky_publish import request
    day=validate(m,caption,dt.datetime.now(TZ).date())
    stories={s["slug"]:s for s in verified_live_edition(day)}
    for item in m["stories"]:
        s=stories.get(item["slug"])
        if not s or s["title"]!=item["title"] or s["url"]!=item["url"]:
            raise ValueError("Digest article changed")
        page=ArticlePage()
        page.feed(request(s["url"])[0].decode("utf-8"))
        if page.canonical!=s["url"] or page.meta.get("og:type")!="article" or page.meta.get("og:title","").strip()!=s["title"]:
            raise ValueError("Digest live article mismatch")
        if item["extra"]:
            summary=" ".join(page.meta.get("og:description","").split())
            body=" ".join("".join(page.body).split())
            if item["extra"] not in summary and item["extra"] not in body:
                raise ValueError("Digest detail changed")
        if item["photo"]:
            c=candidate(s)
            if not c or any(c[k]!=item["photo"][k] for k in ("credit","rights","image")):
                raise ValueError("Digest photo provenance changed")
    return day

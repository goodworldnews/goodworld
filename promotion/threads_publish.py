#!/usr/bin/env python3
"""Publish at most one verified, already-live article per local hour."""
import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.parse as u
import urllib.error
import urllib.request
from bluesky_publish import SITE, TZ, ORDER, OPENER, request, stories_from_feed, make_card, Page

BASE = "https://graph.threads.net/v1.0"
HANDLE = "goodworld.news.official"

def graph(path, token, params=None, post=False):
    if not re.fullmatch(r"(?:me|[0-9]+)(?:/(?:threads|threads_publish))?",path):
        raise ValueError("Invalid Threads path")
    data=u.urlencode(params or {}).encode()
    url=BASE+"/"+path
    if not post and data:
        url+="?"+data.decode()
    req=urllib.request.Request(url,data=data if post else None,headers={
        "Authorization":"Bearer "+token,
        "Content-Type":"application/x-www-form-urlencoded",
        "Accept":"application/json"})
    try:
        with OPENER.open(req,timeout=30) as resp:
            raw=resp.read(4000001)
            if len(raw)>4000000: raise ValueError("Oversized API response")
            result=json.loads(raw)
    except urllib.error.HTTPError as e:
        try:
            err=json.loads(e.read(16000)).get("error",{})
            code=int(err.get("code",0)); subcode=int(err.get("error_subcode",0))
        except Exception:
            code=subcode=0
        raise RuntimeError(f"Threads HTTP {e.code}; code {code}; subcode {subcode}") from None
    if not isinstance(result,dict) or "error" in result:
        raise RuntimeError("Threads API returned an error")
    return result

def recent(token, since):
    params={"fields":"id,text,timestamp,permalink,link_attachment_url","limit":50,"since":int(since.timestamp())}
    records=[]
    seen=set()
    for _ in range(20):
        result=graph("me/threads",token,params)
        if not isinstance(result.get("data"),list): raise ValueError("Invalid Threads list")
        records.extend(result["data"])
        paging=result.get("paging",{})
        if not paging.get("next"): return records
        cursor=paging.get("cursors",{}).get("after")
        if not cursor or cursor in seen: raise ValueError("Incomplete pagination")
        seen.add(cursor);params["after"]=cursor
    raise ValueError("Too many posts to check safely")

def shared(story, post):
    return story["url"] in (post.get("text") or "") or u.urlsplit(post.get("link_attachment_url") or "").path==u.urlsplit(story["url"]).path

def prepare(story):
    card,image=make_card(story)
    if not image: return None
    page=Page()
    page.feed(request(story["url"])[0].decode("utf-8"))
    credit=" ".join(page.caption.split())
    rights=" ".join(page.credit_links)
    link=card["uri"].replace("utm_source=bluesky","utm_source=threads")
    # Keep attribution and license URLs intact, including representative-photo disclosure.
    text=card["title"]+"\n\n"+credit+"\n"+rights+"\n\n"+link
    if len(text)>500: return None
    desc=page.meta.get("og:description","").strip()
    if desc and len(text)+len(desc)+2<=500:
        text=card["title"]+"\n\n"+desc+"\n\n"+credit+"\n"+rights+"\n\n"+link
    return text,link

def main(mode):
    token=os.environ.get("THREADS_ACCESS_TOKEN","").strip()
    if not token: raise ValueError("Missing THREADS_ACCESS_TOKEN")
    now=dt.datetime.now(TZ)
    me=graph("me",token,{"fields":"id,username"})
    if me.get("username")!=HANDLE or not re.fullmatch(r"[0-9]+",str(me.get("id",""))):
        raise ValueError("Wrong Threads account")
    print("Authenticated verified GoodWorld Threads account.",flush=True)
    stories=stories_from_feed(request(SITE+"/feed.xml")[0],now.date())
    if not stories or len(stories)>len(ORDER) or len({s["category"] for s in stories})!=len(stories):
        raise ValueError("Invalid daily edition")
    posts=recent(token,now.replace(hour=0,minute=0,second=0,microsecond=0)-dt.timedelta(days=7))
    todo=[s for s in stories if not any(shared(s,p) for p in posts)]
    print(f"Today's stories: {len(stories)}; remaining: {len(todo)}",flush=True)
    eligible=[]
    for s in todo:
        content=prepare(s)
        if content: eligible.append((s,content))
        else: print("Skipping ineligible or overlength preview:",s["slug"],flush=True)
    print("Eligible remaining:",len(eligible),flush=True)
    if mode=="check":
        print("DRY RUN: identity, recent posts and article previews verified. No post created.")
        return
    if not 10<=now.hour<=22:
        print("Outside distribution hours.");return
    if mode=="bootstrap" and any(shared(s,p) for s in stories for p in posts):
        print("Initial current-day distribution already started; no push publication.");return
    if not todo:
        print("All articles already shared.");return
    for p in posts:
        try: created=dt.datetime.fromisoformat(p["timestamp"].replace("Z","+00:00")).astimezone(TZ)
        except (ValueError,KeyError,AttributeError): raise ValueError("Unverifiable timestamp")
        if created.date()==now.date() and created.hour==now.hour:
            print("Post already exists this hour.");return
    if not eligible: raise ValueError("No legally eligible preview fits Threads")
    s,(message,link)=eligible[0]
    container=graph("me/threads",token,{"media_type":"TEXT","text":message,"link_attachment":link},post=True).get("id","")
    if not re.fullmatch(r"[0-9]+",str(container)):
        raise ValueError("Unexpected container ID; do not retry blindly")
    result=graph("me/threads_publish",token,{"creation_id":container},post=True)
    post_id=str(result.get("id",""))
    if not re.fullmatch(r"[0-9]+",post_id):
        raise ValueError("Unexpected publication ID; do not retry blindly")
    confirmed=graph(post_id,token,{"fields":"id,text,permalink,timestamp,link_attachment_url"})
    permalink=confirmed.get("permalink","")
    if str(confirmed.get("id"))!=post_id or not shared(s,confirmed) or u.urlsplit(permalink).hostname not in ("www.threads.net","threads.net","www.threads.com","threads.com"):
        raise ValueError("Publication not verified; inspect profile before retrying")
    print("Published:",permalink,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=["check","publish","bootstrap"],default="check")
    try: main(p.parse_args().mode)
    except Exception as e:
        print("Failed:",type(e).__name__,str(e) if isinstance(e,(ValueError,RuntimeError)) else "safe diagnostic",file=sys.stderr)
        sys.exit(1)

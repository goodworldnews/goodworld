#!/usr/bin/env python3
"""Publish at most one verified, already-live article per local hour."""
import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.parse as u
import urllib.error
import urllib.request
from bluesky_publish import SITE, TZ, ORDER, OPENER, request, stories_from_feed, make_card, Page

BASE = "https://graph.threads.net/v1.0"
HANDLE = "goodworld.news.official"

def graph(path, token, params=None, post=False):
    if not re.fullmatch(r"(?:me|[0-9]+)(?:/(?:threads|threads_publish|threads_insights|insights))?",path):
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
    if not image:
        print("Photo provenance or preview not approved:",story["slug"],flush=True)
        return None
    page=Page()
    page.feed(request(story["url"])[0].decode("utf-8"))
    credit=" ".join(page.caption.split())
    rights=" ".join(dict.fromkeys(page.credit_links))
    link=card["uri"].replace("utm_source=bluesky","utm_source=threads")
    # Threads accepts the article URL separately as link_attachment.
    # Preserve the complete photo attribution and source/license links.
    attribution=credit.replace("Representative photo, not a photograph of the reported event. Photo: ", "Illustrative photo: ").replace("Official source photo. Photo: ", "Photo: ").replace("Resized/compressed for web where available; cropped to fit layout", "cropped/reframed")+". Full photo credits in article."
    def fits(value):
        return len(value.encode("utf-8"))<=500
    title=card["title"]
    desc=page.meta.get("og:description","").strip()
    base=title+"\n\n"+attribution
    if not fits(base):
        budget=500-len(("\n\n"+attribution).encode("utf-8"))
        if budget<24:
            print("Full attribution exceeds text budget:",story["slug"],flush=True)
            return None
        prefix=title.encode("utf-8")[:budget-3].decode("utf-8","ignore")
        title=(prefix.rsplit(" ",1)[0] or prefix).rstrip()+"…"
        base=title+"\n\n"+attribution
    # Prefer an explicit article URL for readability if it fits. Otherwise
    # use the API's separate link attachment, which is also checked for duplicates.
    suffix="\n\n"+link if fits(base+"\n\n"+link) else ""
    if desc and fits(title+"\n\n"+desc+"\n\n"+attribution+suffix):
        base=title+"\n\n"+desc+"\n\n"+attribution
    text=base+suffix
    if not fits(text):
        print("Text exceeds safe Threads budget:",story["slug"],flush=True)
        return None
    if len(set(re.findall(r"https?://[^\s]+",text)+[link]))>5:
        print("Too many attribution URLs:",story["slug"],flush=True)
        return None
    return text,link

def managed_token():
    bootstrap=os.environ.get("THREADS_ACCESS_TOKEN","").strip()
    url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    url+=("&" if "?" in url else "?")+u.urlencode({"audience":"https://www.goodworld.news/threads-token"})
    oidc=json.loads(request(url,token=os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"])[0])["value"]
    result=json.loads(request("https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-threads-token",payload={"bootstrap":bootstrap},token=oidc)[0])
    token=result.get("token")
    if not isinstance(token,str) or not token:raise RuntimeError("Managed Threads token unavailable")
    status=result.get("status")
    if status not in ("initialized","refreshed","refresh_failed"):raise RuntimeError("Invalid token manager status")
    print("Threads token manager:",status,flush=True)
    if status=="refresh_failed":
        diagnostic=result.get("last_error_code","")
        if not isinstance(diagnostic,str) or not re.fullmatch(r"[a-z0-9_-]{1,100}",diagnostic):
            diagnostic="unknown"
        print("::warning::Threads token refresh failed ("+diagnostic+"); retry scheduled within one day")
    return token,result

def main(mode):
    token,_=managed_token()
    now=dt.datetime.now(TZ)
    me=graph("me",token,{"fields":"id,username"})
    if me.get("username")!=HANDLE or not re.fullmatch(r"[0-9]+",str(me.get("id",""))):
        raise ValueError("Wrong Threads account")
    print("Authenticated verified GoodWorld Threads account.",flush=True)
    stories=stories_from_feed(request(SITE+"/feed.xml")[0],now.date())
    if len(stories)!=10 or {s["category"] for s in stories}!=set(ORDER):
        raise ValueError("Invalid daily edition")
    posts=recent(token,now.replace(hour=0,minute=0,second=0,microsecond=0)-dt.timedelta(days=7))
    todo=[s for s in stories if not any(shared(s,p) for p in posts)]
    print(f"Today's stories: {len(stories)}; remaining: {len(todo)}",flush=True)
    eligible=[]
    for s in todo:
        try:
            content=prepare(s)
        except (ValueError, RuntimeError) as e:
            print("Article validation failed:",s["slug"],type(e).__name__,flush=True)
            continue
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
    # A created container ID alone does not mean the post can be published.
    for _ in range(24):
        status=graph(str(container),token,{"fields":"id,status,error_message"}).get("status")
        if status=="FINISHED":break
        if status in ("ERROR","EXPIRED","PUBLISHED"):raise ValueError("Threads container "+str(status)+"; inspect profile before retrying")
        if status not in ("IN_PROGRESS",):raise ValueError("Unknown Threads container status")
        time.sleep(5)
    else:raise ValueError("Threads container not ready")
    # Allow processing propagation, then submit exactly once.
    time.sleep(5)
    try:
        result=graph("me/threads_publish",token,{"creation_id":container},post=True)
    except RuntimeError as exc:
        # A failed response may still correspond to a published post. Reconcile
        # through a fresh account read, never automatically create a second container.
        if "code 24; subcode 4279009" not in str(exc):raise
        time.sleep(10)
        matches=[p for p in recent(token,now-dt.timedelta(minutes=5)) if shared(s,p)]
        if len(matches)!=1:raise RuntimeError("Threads container not found; no confirmed post, retry next scheduled cycle") from None
        result={"id":str(matches[0]["id"])}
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

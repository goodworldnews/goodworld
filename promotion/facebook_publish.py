#!/usr/bin/env python3
"""Distribute published GoodWorld articles to its Facebook Page."""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
import urllib.parse as u
import urllib.error
import urllib.request
from bluesky_publish import SITE, TZ, request, stories_from_feed, make_card

PAGE = "1511722615351347"
BASE = "https://graph.facebook.com/v26.0"

def graph(path, token, params=None, post=False):
    if not re.fullmatch(r"(?:me|[0-9_]+)(?:/(?:published_posts|feed))?", path):
        raise ValueError("Invalid Graph path")
    data = u.urlencode(params or {}).encode()
    url = BASE + "/" + path
    if not post and data:
        url += "?" + data.decode()
    req = urllib.request.Request(url, data=data if post else None,
        headers={"Authorization":"Bearer "+token,
                 "Content-Type":"application/x-www-form-urlencoded"})
    from bluesky_publish import OPENER
    try:
        with OPENER.open(req, timeout=30) as resp:
            result = json.loads(resp.read(4000000))
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read(16000)).get("error", {})
            code = int(err.get("code", 0))
            subcode = int(err.get("error_subcode", 0))
        except Exception:
            code = subcode = 0
        raise RuntimeError(f"Meta HTTP {e.code}; code {code}; subcode {subcode}") from None
    if "error" in result:
        raise RuntimeError("Meta returned an API error")
    return result

def recent(token, since):
    params = {"fields":"id,message,created_time,is_published,permalink_url",
              "since":int(since.timestamp()),"limit":100}
    records = []
    for _ in range(10):
        result = graph(PAGE+"/published_posts", token, params)
        records.extend(result["data"])
        paging = result.get("paging", {})
        if not paging.get("next"):
            return records
        cursor = paging.get("cursors", {}).get("after")
        if not cursor:
            raise ValueError("Incomplete pagination")
        params["after"] = cursor
    raise ValueError("Too many posts to check safely")

def article_key(url):
    try:
        parts = u.urlsplit(url)
        if parts.scheme not in ("http", "https") or parts.hostname not in ("goodworld.news", "www.goodworld.news"):
            return None
        return u.unquote(parts.path).rstrip("/")
    except ValueError:
        return None

def same_article(post, url):
    key = article_key(url)
    return bool(key and any(
        article_key(found.rstrip(".,;:!?)]}")) == key
        for found in re.findall(r"https?://[^\s<>]+", post.get("message") or "")
    ))

# Reserve a story before a write. A timeout or an unconfirmed POST must
# leave a durable record even when the Page cannot read visitor content.
MARKER = re.compile(r"gw-fb-v1-(\d{10})-([a-f0-9]{32})")
ARTIFACTS = "https://api.github.com/repos/goodworldnews/goodworld/actions/artifacts"

def story_key(url):
    path = article_key(url)
    if not path or not re.fullmatch(r"/stories/news-[a-z0-9-]+\.html",path):
        raise ValueError("Invalid story URL")
    return hashlib.sha256(path.encode()).hexdigest()[:32]

def reservations(now):
    # This public repository exposes artifact metadata without credentials.
    # Do not send a Page token to GitHub or download any artifact.
    day = now.strftime("%Y%m%d")
    records, seen = [], set()
    for page in range(1,11):
        data = request(ARTIFACTS + "?" + u.urlencode({"per_page":100,"page":page}))[0]
        result = json.loads(data)
        items = result["artifacts"]
        for item in items:
            seen.add(item["id"])
            match = MARKER.fullmatch(item["name"])
            if not match or not match[1].startswith(day):
                continue
            if item.get("expired"):
                raise ValueError("Expired reservation for current edition")
            records.append((match[1], match[2], str(item["id"]), str(item["workflow_run"]["id"])))
        if len(seen) >= int(result["total_count"]):
            return records
        if not items:
            break
    raise ValueError("Incomplete reservation history")

def permitted_stories(stories, posts, records, now, current=None):
    held = set()
    hour = now.strftime("%Y%m%d%H")
    for slot, digest, artifact, run in records:
        if current == (artifact, run):
            continue
        if slot == hour:
            return []
        held.add(digest)
    return [s for s in stories if story_key(s["url"]) not in held and
            not any(same_article(post, s["url"]) for post in posts)]

def reserve(story, now):
    marker = "gw-fb-v1-" + now.strftime("%Y%m%d%H") + "-" + story_key(story["url"])
    with open(os.path.join(os.environ["RUNNER_TEMP"], "gw-fb-reservation.txt"), "x", encoding="ascii") as f:
        f.write(marker + "\n")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="ascii") as f:
        f.write("marker=" + marker + "\n")
    print("Selected one verified story for reservation. No post created.")

def reserved_story(stories, posts, records, now):
    current = (os.environ["GW_FB_RECEIPT"], os.environ["GITHUB_RUN_ID"])
    own = [key for slot,key,artifact,run in records if current == (artifact,run)
           and slot == now.strftime("%Y%m%d%H")]
    if len(own) != 1:
        raise ValueError("Reservation not confirmed for this hour and run")
    return [s for s in permitted_stories(stories,posts,records,now,current)
            if story_key(s["url"]) == own[0]]

def confirm_post(token, post_id, link, now):
    # Only retry GETs; never repeat the create request.
    last = {}
    for delay in (0, 2, 5):
        if delay:
            time.sleep(delay)
        try:
            last = graph(post_id, token, {"fields":"id,is_published,permalink_url,message"})
        except RuntimeError as err:
            print("Read-back unavailable:", str(err))
            continue
        if last.get("id") == post_id and last.get("is_published") is True and same_article(last, link):
            return last
    # Membership in published_posts is an independent publication check.
    for post in recent(token, now-dt.timedelta(hours=2)):
        if post.get("id") == post_id and post.get("is_published") is not False and same_article(post, link):
            return post
    print("Unconfirmed post ID:",post_id,
          "is_published:",last.get("is_published"),
          "article_match:",same_article(last,link),
          "has_permalink:",bool(last.get("permalink_url")))
    raise ValueError("Meta accepted post ID but publication is unconfirmed; do not retry create")

def main(mode):
    token = os.environ.get("FACEBOOK_PAGE_ACCESS_TOKEN","").strip()
    if not token:
        raise ValueError("Missing Facebook Page secret")
    now = dt.datetime.now(TZ)
    if mode != "check" and not 10 <= now.hour <= 22:
        print("Outside distribution hours")
        return
    page = graph("me",token,{"fields":"id,name"})
    if page.get("id") != PAGE or page.get("name") != "GoodWorld":
        raise ValueError("Wrong Page identity")
    print("Authenticated verified GoodWorld Page.")
    stories = stories_from_feed(request(SITE+"/feed.xml")[0],now.date())
    if not stories or len(stories)>10 or len({s["category"] for s in stories})!=len(stories):
        raise ValueError("Invalid daily edition")
    since = now.replace(hour=0,minute=0,second=0,microsecond=0)-dt.timedelta(days=7)
    posts = recent(token, since)
    print("Page identity and own published posts verified.")
    records = reservations(now)
    todo = permitted_stories(stories,posts,records,now)
    if mode == "publish":
        todo = reserved_story(stories,posts,records,now)
    print("Own recent records:",len(posts), "explicitly unpublished:",sum(p.get("is_published") is False for p in posts))
    print(f"Today's stories: {len(stories)}; remaining: {len(todo)}")
    if mode == "check":
        for s in stories:
            card,image = make_card(s)
            print("Verified article:",s["slug"],"eligible preview:",bool(image))
        print("DRY RUN: Page identity, published posts and articles verified. No post created.")
        return
    # Posts accepted under the old workflow on the migration date may be
    # invisible in published_posts. Never replay that edition.
    if now.date() <= dt.date(2026,12,14):
        print("Skipping the pre-reservation edition")
        return
    if (os.getenv("GITHUB_REF")!="refs/heads/main" or os.getenv("GITHUB_RUN_ATTEMPT")!="1"
            or os.getenv("GITHUB_EVENT_NAME") not in {"schedule","workflow_dispatch"}):
        raise ValueError("Only a first run on main can send a post")
    if not todo:
        print("No eligible unreserved story in this slot")
        return
    for p in posts:
        created = dt.datetime.fromisoformat(p["created_time"]).astimezone(TZ)
        if created.date()==now.date() and created.hour==now.hour:
            print("Post already exists this hour")
            return
    # Do not let one article without a verified preview block the whole edition.
    # Preserve the existing photo-rights check; never post an ineligible image.
    for s in todo:
        card,image=make_card(s)
        if image:
            break
        print("Skipping article without explicitly eligible preview:",s["slug"])
    else:
        raise ValueError("No remaining article has an explicitly eligible preview")
    link=card["uri"].replace("utm_source=bluesky","utm_source=facebook")
    if story_key(card["uri"]) != story_key(s["url"]):
        raise ValueError("Preview does not match article")
    if mode == "plan":
        return reserve(s,now)
    if mode != "publish" or now.strftime("%Y%m%d%H") != dt.datetime.now(TZ).strftime("%Y%m%d%H"):
        raise ValueError("Publication slot changed")
    # Include source/credit text, including representative-image disclosure.
    message=card["title"]+"\n\n"+card["description"]+"\n\n"+link
    # Link-post preview comes from the article Open Graph metadata.
    result=graph(PAGE+"/feed",token,{"message":message,"link":link,"published":"1"},post=True)
    post_id=result.get("id","")
    if not re.fullmatch(PAGE+r"_[0-9]+",post_id):
        raise ValueError("Unexpected post ID; do not retry blindly")
    print("Meta accepted post ID:",post_id)
    confirmed=confirm_post(token,post_id,link,now)
    print("Published:",confirmed.get("permalink_url",post_id))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=["check","plan","publish"],default="check")
    try:
        main(p.parse_args().mode)
    except Exception as e:
        print("Failed:",type(e).__name__,str(e) if isinstance(e,(ValueError,RuntimeError)) else "safe diagnostic",file=sys.stderr)
        sys.exit(1)

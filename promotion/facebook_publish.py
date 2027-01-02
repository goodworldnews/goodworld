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

POST_FIELDS = "id,message,created_time,is_published,permalink_url,attachments{unshimmed_url,url,target}"

def recent(token, since):
    params = {"fields":POST_FIELDS,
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

def unshim_url(url):
    # Meta may return a link shim rather than the original article URL.
    # Decode only known Facebook link wrappers, without fetching them.
    try:
        parts = u.urlsplit(url)
        if (parts.scheme in ("https", "http") and
                parts.hostname in ("l.facebook.com", "lm.facebook.com", "www.facebook.com", "facebook.com") and
                parts.path == "/l.php"):
            values = u.parse_qs(parts.query).get("u", [])
            return values[0] if len(values) == 1 else ""
    except (ValueError, TypeError):
        return ""
    return url

def attachment_urls(post):
    attachments = post.get("attachments") or {}
    for item in attachments.get("data", []):
        for url in (item.get("unshimmed_url"), item.get("url"),
                    (item.get("target") or {}).get("url")):
            if isinstance(url, str):
                yield unshim_url(url)

def same_article(post, url):
    key = article_key(url)
    links = [unshim_url(found.rstrip(".,;:!?)]}")) for found in
             re.findall(r"https?://[^\s<>]+", post.get("message") or "")]
    links.extend(attachment_urls(post))
    return bool(key and any(article_key(found) == key for found in links))

# Reserve a story before a write. A timeout or an unconfirmed POST must
# leave a durable record even when the Page cannot read visitor content.
MARKER = re.compile(r"gw-fb-v1-(\d{10})-([a-f0-9]{32})")
ACTIONS = "https://api.github.com/repos/goodworldnews/goodworld/actions"
ARTIFACTS = ACTIONS + "/artifacts"
WORKFLOW_RUNS = ACTIONS + "/workflows/goodworld-facebook.yml/runs"

def story_key(url):
    path = article_key(url)
    if not path or not re.fullmatch(r"/stories/news-[a-z0-9-]+\.html",path):
        raise ValueError("Invalid story URL")
    return hashlib.sha256(path.encode()).hexdigest()[:32]

def github_artifact_metadata(url):
    # GitHub's anonymous artifact listing can lag behind a successful upload.
    # Use the workflow's read-only token, exclusively for this fixed API path.
    if not (url.startswith(WORKFLOW_RUNS + "?") or
            re.fullmatch(re.escape(ARTIFACTS) + r"/[0-9]+", url) or
            re.fullmatch(re.escape(ACTIONS) + r"/runs/[0-9]+/artifacts\?[^#]+", url)):
        raise ValueError("Invalid GitHub artifact metadata URL")
    token = os.environ.get("GW_FB_GITHUB_TOKEN", "").strip()
    if not token:
        raise ValueError("Missing read-only GitHub token")
    from bluesky_publish import OPENER
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + token,
        "User-Agent": "GoodWorldEditorial/1.0",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Cache-Control": "no-cache, no-store",
        "Pragma": "no-cache",
    })
    try:
        with OPENER.open(req, timeout=15) as response:
            data = response.read(4000001)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"GitHub artifact metadata HTTP {error.code}") from None
    if len(data) > 4000000:
        raise ValueError("Artifact metadata exceeds safe limit")
    return json.loads(data)


def complete_list(url, key, params, maximum_pages=3):
    """Bounded, paginated read. Inconsistent or truncated history is an error."""
    records, seen = [], set()
    for page in range(1, maximum_pages + 1):
        query = dict(params, per_page=100, page=page)
        result = github_artifact_metadata(url + "?" + u.urlencode(query))
        items = result[key]
        total = int(result["total_count"])
        for item in items:
            identity = str(item["id"])
            if identity in seen:
                raise ValueError("Duplicate item in reservation history pagination")
            seen.add(identity)
            records.append(item)
        if len(records) == total:
            return records
        if not items or len(records) > total:
            break
    raise ValueError("Incomplete Facebook reservation history")

def reservations(now):
    # Only this workflow creates gw-fb-v1 reservation receipts. Query its
    # runs for the local edition day, not the entire repository artifact
    # archive (which also contains thousands of unrelated translation files).
    day = now.strftime("%Y%m%d")
    midnight = now.replace(hour=0,minute=0,second=0,microsecond=0)
    # Include the preceding UTC day to cover queued jobs near midnight.
    first = midnight.astimezone(dt.timezone.utc).date() - dt.timedelta(days=1)
    last = now.astimezone(dt.timezone.utc).date()
    runs = complete_list(WORKFLOW_RUNS, "workflow_runs",
                         {"created":first.isoformat()+".."+last.isoformat()})
    current = os.environ.get("GITHUB_RUN_ID","")
    if current and current not in {str(run["id"]) for run in runs}:
        raise ValueError("Current workflow run missing from history")
    records, seen = [], set()
    for run in runs:
        owner = str(run["id"])
        if not owner.isdecimal():
            raise ValueError("Invalid workflow run ID")
        # No successful reservation is discarded because a workflow failed.
        items = complete_list(ACTIONS+"/runs/"+owner+"/artifacts", "artifacts", {})
        for item in items:
            match = MARKER.fullmatch(item["name"])
            if not match or not match[1].startswith(day):
                continue
            identity = str(item["id"])
            if (not identity.isdecimal() or identity in seen or
                    item.get("expired") is not False):
                raise ValueError("Invalid or expired reservation")
            metadata_owner = (item.get("workflow_run") or {}).get("id")
            if metadata_owner is not None and str(metadata_owner) != owner:
                raise ValueError("Reservation owner mismatch")
            seen.add(identity)
            records.append((match[1],match[2],identity,owner))
    print("Verified Facebook reservation history:",len(runs),"runs,",len(records),"current-edition receipts.")
    return records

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

def verified_reservations(now):
    receipt = os.environ.get("GW_FB_RECEIPT", "")
    run = os.environ.get("GITHUB_RUN_ID", "")
    if not receipt.isdecimal() or not run.isdecimal():
        raise ValueError("Invalid reservation receipt or run")
    hour = now.strftime("%Y%m%d%H")
    # Upload success and the REST listing may become visible at different times.
    # Wait only for metadata reads; the create request is never retried.
    for delay in (0, 2, 5, 10, 20):
        if delay:
            time.sleep(delay)
        if dt.datetime.now(TZ).strftime("%Y%m%d%H") != hour:
            raise ValueError("Publication slot changed during verification")
        try:
            item = github_artifact_metadata(ARTIFACTS + "/" + receipt)
            match = MARKER.fullmatch(item.get("name", ""))
            if (str(item.get("id")) != receipt or item.get("expired") is not False
                    or str((item.get("workflow_run") or {}).get("id")) != run
                    or not match or match[1] != hour):
                raise ValueError("Reservation receipt identity mismatch")
            records = reservations(now)
        except (RuntimeError, ValueError) as err:
            print("Reservation metadata verification pending:", str(err))
            continue
        own = [(slot, digest, artifact, owner) for slot, digest, artifact, owner in records
               if artifact == receipt and owner == run]
        if own == [(hour, match[2], receipt, run)]:
            print("Confirmed uploaded reservation and complete reservation history.")
            return records
        print("Reservation not yet visible in complete history; waiting for metadata.")
    raise ValueError("Reservation not confirmed for this hour and run after verification retries")


def confirm_post(token, post_id, link, now):
    # Only retry GETs; never repeat the create request.
    last = {}
    for delay in (0, 2, 5):
        if delay:
            time.sleep(delay)
        try:
            last = graph(post_id, token, {"fields":POST_FIELDS})
        except RuntimeError as err:
            print("Read-back unavailable:", str(err))
            continue
        if last.get("id") == post_id and last.get("is_published") is True and last.get("permalink_url") and same_article(last, link):
            return last
    # Membership in published_posts is an independent publication check.
    for post in recent(token, now-dt.timedelta(hours=2)):
        if post.get("id") == post_id and post.get("is_published") is not False and post.get("permalink_url") and same_article(post, link):
            return post
    print("Unconfirmed post ID:",post_id,
          "is_published:",last.get("is_published"),
          "article_match:",same_article(last,link),
          "has_permalink:",bool(last.get("permalink_url")),
          "attachment_links:",sum(1 for _ in attachment_urls(last)))
    raise ValueError("Meta accepted post ID but publication is unconfirmed; do not retry create")

def facebook_message(card):
    """Use the verified article summary, not a second copy of its link headline."""
    summary,sep,credit=card["description"].rpartition("\n")
    suffix=". Full photo credits in article."
    if not sep or not credit.endswith(suffix) or not re.search(r"CC BY|CC0|public domain|PD-US|PD-NASA",credit,re.I):
        raise ValueError("Verified Facebook photo attribution missing")
    # Keep the creator, license, representative-image disclosure and modification
    # notice. The linked article contains the full attribution and license links.
    credit=credit[:-len(suffix)].strip()
    summary=" ".join(summary.split())
    if not summary or not credit:
        raise ValueError("Facebook summary or photo credit missing")
    # Facebook displays the headline and image from the attached link itself.
    return summary+"\n\n"+credit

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
    records = verified_reservations(now) if mode == "publish" else reservations(now)
    todo = permitted_stories(stories,posts,records,now)
    if mode == "publish":
        todo = reserved_story(stories,posts,records,now)
    print("Own recent records:",len(posts), "explicitly unpublished:",sum(p.get("is_published") is False for p in posts))
    print(f"Today's stories: {len(stories)}; remaining: {len(todo)}")
    if mode == "check":
        for s in stories:
            card,image = make_card(s)
            if image:
                message=facebook_message(card)
                assert message.endswith(card["description"].rpartition("\n")[2].removesuffix(". Full photo credits in article.").strip())
                print("Verified compact caption:",s["slug"],len(message),"characters")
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
        facebook_message(card)  # Validate the compact caption before reserving.
        return reserve(s,now)
    if mode != "publish" or now.strftime("%Y%m%d%H") != dt.datetime.now(TZ).strftime("%Y%m%d%H"):
        raise ValueError("Publication slot changed")
    # The attachment carries the canonical tracked link and the article headline.
    message=facebook_message(card)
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

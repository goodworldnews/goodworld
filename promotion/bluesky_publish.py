#!/usr/bin/env python3
"""Publish at most one already-live GoodWorld article per local hour."""
import argparse
import datetime as dt
import email.utils
import hashlib
import html
import io
import json
import os
import re
import warnings
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

SITE = "https://www.goodworld.news"
HANDLE = "goodworldnews.bsky.social"
DID = "did:plc:qaincorgv7gkiszmptnmm35z"
COLLECTION = "app.bsky.feed.post"
TZ = ZoneInfo("Europe/Bratislava")
ORDER = ["Happy Endings", "Animal Rescues", "Human Kindness",
         "Breakthroughs for Good", "Medical Miracles", "Lucky Breaks", "Nature Returns",
         "AI for Good", "Technology for Good", "Incredible Achievements"]
BASE32 = "234567abcdefghijklmnopqrstuvwxyz"

class HTTPFailure(Exception):
    def __init__(self, status, code=""):
        self.status, self.code = status, code
        super().__init__(f"HTTP {status} {code}")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

OPENER = urllib.request.build_opener(NoRedirect)
def request(url, payload=None, token=None, raw=None, mime=None, limit=4000000):
    headers = {"User-Agent": "GoodWorldEditorial/1.0", "Accept": "*/*"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = raw
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode()
        headers["Content-Type"] = "application/json"
    elif raw is not None:
        headers["Content-Type"] = mime
    try:
        with OPENER.open(urllib.request.Request(url, data=data, headers=headers), timeout=25) as r:
            data = r.read(limit + 1)
            if len(data) > limit:
                raise ValueError("response exceeds safe limit")
            return data, r.headers.get_content_type()
    except urllib.error.HTTPError as e:
        try:
            code = json.loads(e.read(4096)).get("error", "")
            code = code if re.fullmatch(r"[A-Za-z0-9_]{1,60}", code) else ""
        except Exception:
            code = ""
        raise HTTPFailure(e.code, code) from None

def rpc(base, method, params=None, payload=None, token=None, raw=None, mime=None):
    url = base + "/xrpc/" + method
    if params:
        url += "?" + urllib.parse.urlencode(params)
    return json.loads(request(url, payload, token, raw, mime)[0])

def rkey(story):
    # Stable valid timestamp identifier: date in microseconds plus a hash-derived
    # sub-second offset and clock ID; independent of retries and order.
    h = int(hashlib.sha256(story["slug"].encode()).hexdigest()[:16], 16)
    n = ((int(story["date"].timestamp()) * 1000000 + h % 1000000) << 10) | ((h >> 20) & 1023)
    return "".join(BASE32[(n >> (5*i)) & 31] for i in range(12, -1, -1))

def stories_from_feed(data, day):
    stories = []
    seen = set()
    for item in ET.fromstring(data).findall("./channel/item"):
        u = urllib.parse.urlsplit(item.findtext("link", ""))
        match = re.fullmatch(r"/stories/(news-[a-z0-9-]+)\.html", u.path)
        if u.scheme != "https" or u.netloc != "www.goodworld.news" or not match:
            continue
        date = email.utils.parsedate_to_datetime(item.findtext("pubDate"))
        category = item.findtext("category", "")
        if date.astimezone(TZ).date() != day or category not in ORDER:
            continue
        slug = match[1]
        if slug in seen:
            continue
        seen.add(slug)
        stories.append(dict(slug=slug, date=date, category=category,
                            title=item.findtext("title", "").strip(), url=SITE+u.path))
    return sorted(stories, key=lambda s: (ORDER.index(s["category"]), s["slug"]))

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.canonical = ""
        self.in_caption = False
        self.caption = ""
        self.credit_links = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and a.get("property"):
            self.meta[a["property"]] = a.get("content", "")
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href", "")
        if tag == "figcaption":
            self.in_caption = True
        if tag == "a" and self.in_caption and a.get("href", "").startswith("https://"):
            self.credit_links.append(a["href"])
    def handle_endtag(self, tag):
        if tag == "figcaption":
            self.in_caption = False
    def handle_data(self, data):
        if self.in_caption:
            self.caption += data + " "

def make_card(story):
    page = Page()
    page.feed(request(story["url"])[0].decode("utf-8"))
    if page.canonical != story["url"] or page.meta.get("og:type") != "article":
        raise ValueError("live page not canonical editorial article")
    title = page.meta.get("og:title", "").strip()
    if not title or title != story["title"]:
        raise ValueError("RSS/article title mismatch")
    desc = page.meta.get("og:description", "").strip()
    uri = story["url"] + "?utm_source=bluesky&utm_medium=social&utm_campaign=daily_news"
    caption = " ".join(page.caption.split())
    image = urllib.parse.urljoin(SITE, page.meta.get("og:image", ""))
    image_url = urllib.parse.urlsplit(image)
    # Restrict to GoodWorld-controlled media URLs and explicit photo provenance.
    trusted = (image_url.scheme == "https" and not image_url.query and not image_url.fragment
               and ((image_url.netloc == "www.goodworld.news" and image_url.path.startswith("/optimized-photos/"))
                    or (image_url.netloc == "jdmpmrhyjitmjyjuhtds.supabase.co"
                        and re.fullmatch(r"/storage/v1/object/public/goodworld-media/[a-f0-9]{64}\.(?:jpg|jpeg|png|webp)", image_url.path))))
    approved = (trusted and len(caption) >= 20 and page.credit_links
                and re.search(r"CC BY|CC0|public domain|PD-US|PD-NASA", caption, re.I))
    if approved:
        credit = caption.replace("Representative photo, not a photograph of the reported event. Photo: ", "Illustrative photo: ").replace("Official source photo. Photo: ", "Photo: ").replace("Resized/compressed for web where available; cropped to fit layout", "cropped/reframed") + " · " + " ".join(page.credit_links)
        # Never cut the credit or license details out of the card.
        if len(credit) > 800:
            approved = False
        else:
            desc = desc[:max(0, 900 - len(credit) - 2)] + "\n" + credit
    return {"uri": uri, "title": title, "description": desc[:900]}, image if approved else None

def prepare_thumbnail(image):
    if not image:
        return None
    data, mime = request(image, limit=12000000)
    if mime not in ("image/jpeg", "image/png", "image/webp"):
        raise ValueError("unexpected image MIME")
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = 40000000
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as im:
            img = ImageOps.exif_transpose(im).convert("RGB")
            img.thumbnail((1000, 1000), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            img.save(out, format="JPEG", quality=82, optimize=True)
    data = out.getvalue()
    if not data or len(data) > 1000000:
        raise ValueError("thumbnail exceeds safe size")
    return data


def existing(pds, token, story):
    try:
        r = rpc(pds, "com.atproto.repo.getRecord",
                params={"repo": DID, "collection": COLLECTION, "rkey": rkey(story)}, token=token)
    except HTTPFailure as e:
        if e.status in (400, 404) and e.code == "RecordNotFound":
            return False
        raise
    uri = r.get("value", {}).get("embed", {}).get("external", {}).get("uri", "")
    if urllib.parse.urlsplit(uri).path != urllib.parse.urlsplit(story["url"]).path:
        raise ValueError("record key collision; refusing to overwrite")
    return True

def main(mode):
    now = dt.datetime.now(TZ)
    if mode == "publish" and not 10 <= now.hour <= 22:
        print("Outside distribution hours; no post.")
        return
    password = os.environ.get("BLUESKY_APP_PASSWORD", "").strip()
    if not password:
        raise ValueError("BLUESKY_APP_PASSWORD is missing")
    session = rpc("https://bsky.social", "com.atproto.server.createSession",
                  payload={"identifier": HANDLE, "password": password})
    if session.get("did") != DID:
        raise ValueError("Wrong account")
    token = session["accessJwt"]
    # Verify the DID document before sending the session token to its PDS.
    doc = session.get("didDoc") or json.loads(request("https://plc.directory/"+DID)[0])
    if doc.get("id") != DID:
        raise ValueError("DID document mismatch")
    pds = next(s["serviceEndpoint"] for s in doc["service"] if s["id"].endswith("#atproto_pds"))
    if pds not in ("https://bsky.social", "https://magic.us-west.host.bsky.network"):
        raise ValueError("Unrecognized Bluesky PDS endpoint")
    print("Authenticated verified GoodWorld account.")
    stories = stories_from_feed(request(SITE + "/feed.xml")[0], now.date())
    if not stories:
        raise ValueError("No current-day canonical RSS stories")
    if len(stories) > len(ORDER) or len({s["category"] for s in stories}) != len(stories):
        raise ValueError("Unexpected daily edition, refusing ambiguous posts")
    posted = [s for s in stories if existing(pds, token, s)]
    todo = [s for s in stories if s not in posted]
    print(f"Today's feed: {len(stories)}; previously posted by automation: {len(posted)}")
    if not todo:
        print("All available stories posted.")
        return
    # Detect manually shared stories and avoid another post in the same local hour.
    recent = rpc(pds, "com.atproto.repo.listRecords",
                 params={"repo": DID, "collection": COLLECTION, "limit": 50}, token=token)
    for record in recent.get("records", []):
        v = record.get("value", {})
        external = v.get("embed", {}).get("external", {})
        paths = {urllib.parse.urlsplit(external.get("uri", "")).path}
        for f in v.get("facets", []):
            paths.update(urllib.parse.urlsplit(feat.get("uri", "")).path
                         for feat in f.get("features", []) if feat.get("$type") == "app.bsky.richtext.facet#link")
        todo = [s for s in todo if urllib.parse.urlsplit(s["url"]).path not in paths
                and s["url"] not in v.get("text", "")]
        try:
            created = dt.datetime.fromisoformat(v["createdAt"].replace("Z", "+00:00")).astimezone(TZ)
            if mode == "publish" and created.date() == now.date() and created.hour == now.hour:
                print("A post already exists in this hour; skipping.")
                return
        except (ValueError, KeyError):
            pass
    if not todo:
        print("All remaining stories already shared manually.")
        return
    if mode == "check":
        ready = 0
        for story in todo:
            _, image = make_card(story)
            try:
                thumb = prepare_thumbnail(image)
            except Exception as e:
                print("Thumbnail diagnostic:", type(e).__name__, str(e) if isinstance(e,(HTTPFailure,ValueError)) else "image processing failed")
                thumb = None
            ready += bool(thumb)
            print("Verified live story:", story["slug"], "eligible image:", bool(image), "thumbnail ready:", bool(thumb))
        print(f"DRY RUN: {len(todo)} cards checked; {ready} thumbnails ready; no post created.")
        return
    s = todo[0]
    card, image = make_card(s)
    if image:
        try:
            thumb = prepare_thumbnail(image)
            if thumb:
                card["thumb"] = rpc(pds, "com.atproto.repo.uploadBlob",
                                    token=token, raw=thumb, mime="image/jpeg")["blob"]
        except Exception:
            print("Thumbnail unavailable; using link card without image.")
    title = card["title"]
    if len(title) > 290:
        raise ValueError("Title exceeds safe Bluesky length")
    record = {"$type": COLLECTION, "text": title,
              "createdAt": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00","Z"),
              "langs": ["en"], "embed": {"$type": "app.bsky.embed.external", "external": card}}
    rpc(pds, "com.atproto.repo.createRecord",
        payload={"repo": DID, "collection": COLLECTION, "rkey": rkey(s), "record": record}, token=token)
    if not existing(pds, token, s):
        raise ValueError("Post creation not confirmed")
    print("Published:", "https://bsky.app/profile/"+HANDLE+"/post/"+rkey(s))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["check", "publish"], default="check")
    args = parser.parse_args()
    try:
        main(args.mode)
    except Exception as e:
        # Never dump raw request bodies, passwords, JWTs or HTTP response bodies.
        print("Failed:", type(e).__name__, str(e) if isinstance(e, (HTTPFailure, ValueError)) else "see safe diagnostic", file=sys.stderr)
        sys.exit(1)

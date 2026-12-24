#!/usr/bin/env python3
"""Prepare rights-checked cards for the published edition, never publish."""
import base64, datetime as dt, hashlib, json, os, sys, urllib.parse, urllib.request, urllib.error
from bluesky_publish import SITE, TZ, ORDER, OPENER, request, stories_from_feed
from instagram_publish import prepare
from xml.etree import ElementTree as ET

ENDPOINT="https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-promotion-preparation"
AUDIENCE="https://www.goodworld.news/promotion-preparation"

def bridge(action, slug="", fingerprint="", data=b"", meta=None):
    url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    url+=("&" if "?" in url else "?")+urllib.parse.urlencode({"audience":AUDIENCE})
    token=json.loads(request(url,token=os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"])[0])["value"]
    headers={"Authorization":"Bearer "+token,"x-gw-action":action,"x-gw-slug":slug,"x-gw-fingerprint":fingerprint,"Content-Type":"image/jpeg" if action=="ready" else "application/json"}
    if meta:
        headers["x-gw-meta"]=base64.b64encode(json.dumps(meta,ensure_ascii=False,separators=(",",":")).encode()).decode("ascii")
    req=urllib.request.Request(ENDPOINT,data=data,headers=headers)
    try:
        with OPENER.open(req,timeout=60) as resp:
            return json.loads(resp.read(65536))
    except urllib.error.HTTPError as e:
        raise RuntimeError("Preparation guard HTTP "+str(e.code)) from None

def verified_live_edition(day, raw=None):
    if raw is None:
        raw=request(SITE+"/feed.xml")[0]
    stories=stories_from_feed(raw,day)
    if len(stories)!=10 or {s["category"] for s in stories}!=set(ORDER):
        raise ValueError("Current live edition incomplete")
    sitemap=ET.fromstring(request(SITE+"/sitemap.xml",limit=52_428_800)[0])
    urls={x.text for x in sitemap.findall("{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
    if any(s["url"] not in urls for s in stories):
        raise ValueError("Current edition missing from live sitemap")
    return stories

def main():
    q=bridge("list")
    day=dt.datetime.now(TZ).date()
    if q.get("day")!=day.isoformat() or len(q.get("rows",[]))!=10:
        raise ValueError("Server edition incomplete")
    stories=verified_live_edition(day)
    by_slug={r["slug"]:r for r in q["rows"]}
    if {s["slug"] for s in stories}!=set(by_slug):
        raise ValueError("Live edition differs from published database")
    for s in stories:
        row=by_slug[s["slug"]]
        if s["title"]!=row["title"] or s["category"]!=row["category"]:
            raise ValueError("Live article metadata differs from database")
        if row["status"] in ("ready","ineligible"):
            continue
        try:
            rendered=prepare(s)
        except Exception as exc:
            rendered=None
            action="retry"
            print("Card renderer:",s["slug"],type(exc).__name__,flush=True)
        else:
            action="ready" if rendered else "ineligible"
        if action=="ready":
            data,caption=rendered
            result=bridge(action,s["slug"],row["fingerprint"],data,{"caption":caption,"sha256":hashlib.sha256(data).hexdigest()})
        else:
            result=bridge(action,s["slug"],row["fingerprint"])
        if result.get("saved") is not True:
            raise RuntimeError("Card checkpoint not confirmed")
        print(s["slug"],action,flush=True)
    end=bridge("list")
    statuses=[r["status"] for r in end["rows"]]
    print("Verified card queue: ready",statuses.count("ready"),"ineligible",statuses.count("ineligible"),"pending",statuses.count("pending"),flush=True)
    if "pending" in statuses:
        raise RuntimeError("Incomplete preparation; retry required")
    if "ready" not in statuses:
        raise RuntimeError("No legally eligible cards")
if __name__=="__main__":
    try:main()
    except Exception as exc:
        print("Preparation failed:",type(exc).__name__,str(exc) if isinstance(exc,(ValueError,RuntimeError)) else "safe diagnostic",file=sys.stderr)
        sys.exit(1)

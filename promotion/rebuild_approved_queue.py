"""One-time rebuild of explicitly approved unpublished videos; never publishes."""
import base64, datetime as dt, hashlib, json, tempfile
from pathlib import Path
from reels_publish import candidate, build, bridge, recent_feed, TZ
from reel_preview import voice_pipeline
from youtube_publish import manifest as validate

APPROVED={
    "news-ee5227f9de644aefb9167a7c0c5ee2fe":4,
    "news-208c618ffceb402cbf9f037c516ac1dd":1,
    "news-dce721f19015476eaa5e8fd5fdebd825":2,
}
def main():
    now=dt.datetime.now(TZ)
    if now.date().isoformat()!="2026-12-10" or now.hour>=6:
        raise ValueError("Rebuild window closed")
    stories={s["slug"]:s for s in recent_feed()}
    q=bridge("queue-list")
    existing={r["slug"]:r for r in q["rows"]}
    pipeline=voice_pipeline()
    for slug,slot in APPROVED.items():
        if slug in existing:
            if existing[slug]["slot"]==slot:continue
            raise ValueError("Unexpected occupied slot")
        if any(r["slot"]==slot for r in q["rows"]):raise ValueError("Slot occupied")
        if slug not in stories:raise ValueError("Published source not in feed")
        c=candidate(stories[slug])
        if not c:raise ValueError("Source or license verification failed: "+slug)
        with tempfile.TemporaryDirectory(prefix="goodworld-rebuild-") as tmp:
            out=Path(tmp)
            video,caption=build(c,out,pipeline)
            checked,_,_,raw=validate(out)
            m=json.loads((out/"manifest.json").read_text("utf-8"))
            if checked!=slug or m.get("format_version")!=4 or m.get("motion")!="continuous_subpixel":raise ValueError("Wrong video format")
            meta=base64.b64encode(json.dumps(dict(title=c["title"],caption=caption,manifest=m,sha256=hashlib.sha256(raw).hexdigest()),ensure_ascii=False,separators=(",",":")).encode()).decode("ascii")
            res=bridge("queue-rebuild-approved",slug,raw,"video/mp4",{"x-gw-slot":str(slot),"x-gw-meta":meta})
            if res.get("ok") is not True or res.get("slug")!=slug or res.get("slot")!=slot:raise ValueError("Replacement not confirmed")
            print("Rebuilt and scheduled:",slot,slug,flush=True)
    q=bridge("queue-list")
    assert all(any(r["slug"]==slug and r["slot"]==slot for r in q["rows"]) for slug,slot in APPROVED.items())
    print("All three rebuilt and scheduled; no social publication performed.",flush=True)
if __name__=="__main__":main()

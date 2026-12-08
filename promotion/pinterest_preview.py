#!/usr/bin/env python3
"""Generate reviewed Pinterest drafts only. Never calls Pinterest or accesses OAuth."""
import datetime as dt, json
from pathlib import Path
from pinterest_trial import prepare
from bluesky_publish import SITE,TZ,request,stories_from_feed

def main():
    feed=request(SITE+"/feed.xml")[0]
    day=dt.datetime.now(TZ).date()
    out=Path("pinterest-preview");out.mkdir(exist_ok=True)
    records=[];categories=set();seen=set()
    for delta in range(7):
        for s in stories_from_feed(feed,day-dt.timedelta(days=delta)):
            if s["slug"] in seen or s["category"] in categories:continue
            seen.add(s["slug"])
            try:card=prepare(s)
            except Exception:
                print("Skipped candidate:",s["slug"],flush=True);continue
            if not card:continue
            title,description,data=card
            filename=s["slug"]+".jpg"
            (out/filename).write_bytes(data)
            records.append(dict(image=filename,title=title,description=description,board=s["category"],link=s["url"]+"?utm_source=pinterest&utm_medium=social&utm_campaign=daily_news"))
            categories.add(s["category"])
            print("Draft verified:",s["slug"],flush=True)
            if len(records)>=3:break
        if len(records)>=3:break
    (out/"metadata.json").write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Drafts prepared:",len(records),"; no publication",flush=True)
    if not records:raise SystemExit("No legally eligible drafts")
if __name__=="__main__":main()

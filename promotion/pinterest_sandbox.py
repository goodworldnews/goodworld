#!/usr/bin/env python3
"""One isolated Sandbox test, with no production writes."""
import base64,datetime as dt,json,os,re,sys
import urllib.parse as u
import urllib.request as req
import urllib.error
from pathlib import Path
from pinterest_trial import prepare
from bluesky_publish import SITE,TZ,request,stories_from_feed,OPENER
def api(t,path,payload=None):
    data=json.dumps(payload,ensure_ascii=False).encode() if payload is not None else None
    r=req.Request("https://api-sandbox.pinterest.com/v5/"+path,data=data,headers={"Authorization":"Bearer "+t,"Content-Type":"application/json"})
    try:
        with OPENER.open(r,timeout=30) as f:return json.load(f)
    except urllib.error.HTTPError as e:
        try:
            j=json.loads(e.read(4096));code=str(j.get("code",""))
            if not code.isdigit():code=""
        except Exception:code=""
        raise RuntimeError("Sandbox HTTP "+str(e.code)+" code "+code) from None
def pages(t,path):
    out=[];cursor=None;seen=set()
    for _ in range(20):
        q={"page_size":25}
        if cursor:q["bookmark"]=cursor
        r=api(t,path+"?"+u.urlencode(q))
        if not isinstance(r.get("items"),list):raise ValueError("Invalid list")
        out.extend(r["items"])
        cursor=r.get("bookmark")
        if not cursor:return out
        if cursor in seen:raise ValueError("Repeated cursor")
        seen.add(cursor)
    raise ValueError("Incomplete pagination")
def main():
    t=os.environ.get("PINTEREST_SANDBOX_TOKEN","").strip()
    if not t:raise ValueError("Missing Sandbox secret")
    me=api(t,"user_account")
    if me.get("username")!="goodworldnews":raise ValueError("Wrong Sandbox account")
    print("Sandbox account verified: @goodworldnews",flush=True)
    # Choose a canonical recent live article and keep complete licensed attribution.
    feed=request(SITE+"/feed.xml")[0];selected=None
    for delta in range(7):
        for s in stories_from_feed(feed,dt.datetime.now(TZ).date()-dt.timedelta(days=delta)):
            try:card=prepare(s)
            except Exception:card=None
            if card:selected=(s,card);break
        if selected:break
    if not selected:raise ValueError("No legally eligible story")
    s,(title,description,data)=selected
    # A dedicated board clearly marked as a test; don't duplicate category boards.
    name="GoodWorld API Sandbox Test"
    boards=pages(t,"boards")
    matches=[b for b in boards if b.get("name")==name]
    if len(matches)>1:raise ValueError("Duplicate sandbox boards")
    b=matches[0] if matches else api(t,"boards",{"name":name,"description":"Isolated API integration test for GoodWorld News.","privacy":"PUBLIC"})
    bid=str(b.get("id",""))
    if not re.fullmatch(r"[0-9]+",bid):raise ValueError("Board ID invalid")
    b=api(t,"boards/"+bid)
    if b.get("name")!=name or b.get("owner",{}).get("username","goodworldnews")!="goodworldnews":raise ValueError("Board not verified")
    print("Sandbox board verified:",bid,flush=True)
    existing=pages(t,"boards/"+bid+"/pins")
    if existing:
        if len(existing)!=1:raise ValueError("Unexpected existing pins")
        p=existing[0];pid=str(p.get("id",""))
        if not re.fullmatch(r"[0-9]+",pid) or not p.get("link","").startswith(SITE+"/stories/"):raise ValueError("Unexpected existing pin")
        v=api(t,"pins/"+pid)
        if str(v.get("id"))!=pid or str(v.get("board_id"))!=bid:raise ValueError("Existing Pin unconfirmed")
        print("Existing Sandbox Pin verified: https://www.pinterest.com/pin/"+pid,flush=True);return
    url=s["url"]+"?utm_source=pinterest&utm_medium=social&utm_campaign=daily_news"
    Path("pinterest-sandbox").mkdir(exist_ok=True)
    Path("pinterest-sandbox/pin.jpg").write_bytes(data)
    Path("pinterest-sandbox/metadata.json").write_text(json.dumps({"title":title,"description":description,"link":url,"board":name},ensure_ascii=False,indent=2),encoding="utf-8")
    print("Card prepared: 1000x1500;",s["slug"],flush=True)
    p=api(t,"pins",{"board_id":bid,"title":title,"description":description,"alt_text":"GoodWorld news card: "+title,"link":url,"media_source":{"source_type":"image_base64","content_type":"image/jpeg","data":base64.b64encode(data).decode("ascii")}})
    pid=str(p.get("id",""))
    if not re.fullmatch(r"[0-9]+",pid):raise ValueError("Pin ID invalid")
    print("Sandbox Pin created: https://www.pinterest.com/pin/"+pid,flush=True)
    v=api(t,"pins/"+pid)
    if str(v.get("id"))!=pid or str(v.get("board_id"))!=bid or v.get("title")!=title or u.urlsplit(v.get("link","")).path!=u.urlsplit(url).path:raise ValueError("Read-back verification failed")
    print("Sandbox Pin verified:",title,flush=True)
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("Sandbox test failed:",type(e).__name__,str(e) if isinstance(e,(RuntimeError,ValueError)) else "safe diagnostic",flush=True)
        sys.exit(1)

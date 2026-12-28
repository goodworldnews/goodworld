#!/usr/bin/env python3
"""Publish a verified queue video to GoodWorld YouTube independently of Instagram."""
import argparse,datetime as dt,hashlib,json,os,re,sys,time
from pathlib import Path
import urllib.parse as u
import urllib.request as req
import urllib.error
from bluesky_publish import SITE,TZ,request
from youtube_first_short import CHANNEL,token,get,call,op
BRIDGE="https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-reels-publisher"
AUDIENCE="https://www.goodworld.news/reels-publisher"
SLOTS={8:4,12:1,14:6,16:2,20:3,23:5}
def bridge(action,slug="",payload=None,catchup=False):
    url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    url+=("&" if "?" in url else "?")+u.urlencode({"audience":AUDIENCE})
    oidc=json.loads(request(url,token=os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"])[0])["value"]
    data=json.dumps(payload or {}).encode()
    try:
        with op.open(req.Request(BRIDGE,data=data,headers={"Authorization":"Bearer "+oidc,"Content-Type":"application/json","x-gw-action":action,"x-gw-slug":slug,**({"x-gw-catchup":"1"} if catchup else {})}),timeout=25) as r:
            return json.loads(r.read(16384))
    except urllib.error.HTTPError as e:raise RuntimeError("YouTube publication guard HTTP "+str(e.code)) from None
def channel(t):
    items=get(t,"channels",{"part":"contentDetails,statistics","mine":"true"}).get("items",[])
    if len(items)!=1 or items[0]["id"]!=CHANNEL:raise RuntimeError("Wrong YouTube channel")
    return items[0]
def uploads(t,playlist):
    rows=[];cursor=None;seen=set()
    cutoff=dt.datetime.now(TZ).date()-dt.timedelta(days=7)
    for _ in range(10):
        p={"part":"snippet,contentDetails","playlistId":playlist,"maxResults":50}
        if cursor:p["pageToken"]=cursor
        r=get(t,"playlistItems",p)
        items=r.get("items")
        if not isinstance(items,list):raise RuntimeError("Invalid uploads response")
        rows.extend(items)
        if not r.get("nextPageToken"):return rows
        if items and all(local_day(x["snippet"]["publishedAt"])<cutoff for x in items):return rows
        cursor=r["nextPageToken"]
        if cursor in seen:raise RuntimeError("Incomplete uploads pagination")
        seen.add(cursor)
    raise RuntimeError("Uploads pagination limit")
def local_day(v):
    return dt.datetime.fromisoformat(v.replace("Z","+00:00")).astimezone(TZ).date()
def manifest(out):
    m=json.loads((out/"manifest.json").read_text("utf-8"))
    if m.get("format")=="daily_top5":
        from digest_manifest import description_for,validate
        caption=(out/"caption.txt").read_text("utf-8")
        validate(m,caption)
        video=(out/"GoodWorld_Reel.mp4").read_bytes()
        if not 10000<=len(video)<=20000000 or video[4:8]!=b"ftyp":raise ValueError("Invalid digest MP4")
        metadata={"snippet":{"title":m["title"]+" #Shorts","description":description_for(m,caption),"categoryId":"25","defaultLanguage":"en","defaultAudioLanguage":"en"},"status":{"privacyStatus":"public","selfDeclaredMadeForKids":False,"containsSyntheticMedia":True}}
        return m["slug"],m["title"],metadata,video
    slug=m.get("slug","");source=SITE+"/stories/"+slug+".html"
    if not re.fullmatch(r"news-[a-z0-9-]{1,100}",slug) or m.get("source")!=source or m.get("voice")!="af_heart" or not 20<=m["duration"]<=40 or not m.get("credit") or not m.get("rights"):raise ValueError("Invalid verified Reel manifest")
    caption=(out/"caption.txt").read_text("utf-8")
    headline=caption.split("\n",1)[0].strip()
    if not headline or m["credit"] not in caption or m["rights"] not in caption:raise ValueError("Missing video credits")
    # Legacy queue entries retain their original provenance for validation.
    caption=caption.replace("Representative photo, not a photograph of the reported event. Photo: ", "Illustrative photo: ").replace("Official source photo. Photo: ", "Photo: ").replace("Resized/compressed for web where available; cropped to fit layout", "cropped/reframed").replace("\nPhoto resized/reframed. AI narration: Kokoro.", "")
    title=headline
    if len(title)>92:
        title=title[:89].rsplit(" ",1)[0]+"…"
    caption=caption.replace("\nPhoto credits: "+source, "") if "full_rights" in m else caption.replace("\n"+m["rights"], "")
    # Shorts descriptions do not have clickable external links. Keep the
    # tracked article URL for provenance and give viewers the memorable domain.
    description="Read ten positive stories every day at goodworld.news.\n\n"+caption.replace("Read more at goodworld.news (link in bio).","Full story and photo credits: "+source+"?utm_source=youtube&utm_medium=social&utm_campaign=daily_news")+"\n\n#Shorts"
    if len(title+" #Shorts")>100 or len(description.encode("utf-8"))>4900:raise ValueError("Metadata too long")
    video=(out/"GoodWorld_Reel.mp4").read_bytes()
    if not 10000<=len(video)<=20000000 or video[4:8]!=b"ftyp":raise ValueError("Invalid shared MP4")
    metadata={"snippet":{"title":title+" #Shorts","description":description,"categoryId":"25","defaultLanguage":"en","defaultAudioLanguage":"en"},"status":{"privacyStatus":"public","selfDeclaredMadeForKids":False,"containsSyntheticMedia":True}}
    return slug,headline,metadata,video
def upload(t,metadata,video):
    url="https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
    headers={"Authorization":"Bearer "+t,"Content-Type":"application/json; charset=UTF-8","X-Upload-Content-Length":str(len(video)),"X-Upload-Content-Type":"video/mp4"}
    try:
        with op.open(req.Request(url,data=json.dumps(metadata).encode(),headers=headers,method="POST"),timeout=45) as r:session=r.headers.get("Location","")
    except urllib.error.HTTPError as e:raise RuntimeError("Upload initialization HTTP "+str(e.code)) from None
    s=u.urlsplit(session)
    if s.scheme!="https" or s.hostname not in ("www.googleapis.com","youtube.googleapis.com") or not s.path.startswith("/upload/youtube/"):raise RuntimeError("Unexpected upload session")
    result,_=call(session,"PUT",video,{"Authorization":"Bearer "+t,"Content-Type":"video/mp4","Content-Length":str(len(video))})
    vid=result.get("id","")
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}",vid):raise RuntimeError("Upload not confirmed")
    return vid
def verify(t,vid,wait=True):
    for i in range(12 if wait else 1):
        rows=get(t,"videos",{"part":"snippet,status,processingDetails","id":vid}).get("items",[])
        if len(rows)!=1 or rows[0]["snippet"]["channelId"]!=CHANNEL:raise RuntimeError("Video owner not verified")
        v=rows[0];s=v["status"];processing=v.get("processingDetails",{}).get("processingStatus")
        if s.get("privacyStatus")!="public":raise RuntimeError("Video is not public")
        if s.get("uploadStatus") in ("failed","rejected","deleted") or processing in ("failed","terminated"):raise RuntimeError("Video processing failed")
        if s.get("uploadStatus")=="processed" or processing=="succeeded":
            print("Public Short verified: https://www.youtube.com/shorts/"+vid,flush=True);return
        if wait:time.sleep(5)
    if wait:raise RuntimeError("Uploaded video still processing; do not retry")
    raise RuntimeError("Existing test video not processed")
def main(mode,out):
    t=token();me=channel(t);now=dt.datetime.now(TZ);ledger=bridge("youtube-list")
    if ledger.get("day")!=now.date().isoformat() or not isinstance(ledger.get("rows"),list):raise RuntimeError("Invalid YouTube ledger")
    if mode=="check":
        verify(t,"RaAGfKNf-Tg",False)
        if (out/"manifest.json").is_file():manifest(out)
        print("YouTube shared workflow check passed; no upload",flush=True);return
    catchup=mode=="single-test"
    if mode=="catchup":raise ValueError("Old catchup disabled")
    if catchup and not (now.date().isoformat()=="2026-12-09" and now.hour==23 or now.date().isoformat()=="2026-12-10" and now.hour==0 and now.minute<25):
        raise ValueError("Single test window closed")
    from reels_publish import publication_slot
    expected_day=os.environ.get("EXPECTED_DAY","")
    expected_slot=os.environ.get("EXPECTED_SLOT","")
    def expected_window(current):
        return not (expected_day or expected_slot) or (mode=="publish" and not catchup and current.date().isoformat()==expected_day and str(publication_slot(current))==expected_slot)
    if not expected_window(now):
        print("Server-directed slot expired or mismatched; no upload",flush=True);return
    slot=(5 if now.date().isoformat()=='2026-12-09' else 4) if catchup else publication_slot(now)
    if not slot or ledger.get("pending") or len(ledger["rows"])>=6 or any(r["slot"]==slot for r in ledger["rows"]):
        print("YouTube slot unavailable or previous claim pending; no upload");return
    from reels_publish import load_queued
    loaded=load_queued(out,catchup=catchup)
    if loaded is None:
        print("No ready video for this slot; no YouTube upload");return
    if loaded[3]["slot"]!=(5 if catchup else slot):raise ValueError("Slot changed; no upload")
    if catchup and loaded[0]!="news-1eee2feeb21b48e792a1cc61ccfaafb4":raise ValueError("Wrong single-test story")
    slug,headline,metadata,video=manifest(out)
    if loaded[0]!=slug or loaded[3]["sha256"]!=hashlib.sha256(video).hexdigest():raise ValueError("Prepared video mismatch")
    rows=uploads(t,me["contentDetails"]["relatedPlaylists"]["uploads"])
    from digest_manifest import is_digest,MARKER
    if slot==6:
        if slug!="news-digest-"+now.date().isoformat():raise ValueError("Wrong digest edition")
        duplicate=any(MARKER+now.date().isoformat() in r["snippet"].get("description","") or r["snippet"].get("title","")==metadata["snippet"]["title"] for r in rows)
    else:
        duplicate=any(not is_digest(r["snippet"].get("description","")) and (slug in r["snippet"].get("description","") or r["snippet"].get("title","")==metadata["snippet"]["title"]) for r in rows)
    if duplicate:
        print("YouTube already has this story; no upload");return
    if sum(local_day(r["snippet"]["publishedAt"])==now.date() for r in rows)>=6:
        print("YouTube daily limit reached");return
    if not expected_window(dt.datetime.now(TZ)):
        print("Server-directed slot expired before claim; no upload",flush=True);return
    if not bridge("youtube-claim",slug,{"sha256":hashlib.sha256(video).hexdigest()},catchup=catchup).get("ok"):raise RuntimeError("YouTube claim failed")
    vid=upload(t,metadata,video)
    print("Uploaded Short: https://www.youtube.com/shorts/"+vid,flush=True)
    verify(t,vid)
    if not bridge("youtube-confirm",slug,{"video_id":vid}).get("ok"):raise RuntimeError("YouTube ledger confirmation failed")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=["check","publish","catchup","single-test"],default="check")
    p.add_argument("--out",type=Path,default=Path("daily-reel"))
    a=p.parse_args()
    try:main(a.mode,a.out)
    except Exception as e:
        print("YouTube shared workflow failed:",type(e).__name__,str(e) if isinstance(e,(RuntimeError,ValueError)) else "safe diagnostic",flush=True)
        sys.exit(1)

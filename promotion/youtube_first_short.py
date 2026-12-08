#!/usr/bin/env python3
"""One explicitly approved first public Short from the verified Reel artifact."""
import hashlib,io,json,os,re,sys,time,urllib.request as req,urllib.parse as u,urllib.error,zipfile
from pathlib import Path
CHANNEL="UCCOgeUGSmaxJyjnHB1xeK_w"
SLUG="news-b31811babe1e45b7bf5f3a295dec6854"
TITLE="Chihuahua Flor returns home after 12 years"
class NoRedirect(req.HTTPRedirectHandler):
    def redirect_request(self,*a,**k):return None
op=req.build_opener(NoRedirect())
def call(url,method="GET",data=None,headers=None,raw=False):
    try:
        with op.open(req.Request(url,data=data,headers=headers or {},method=method),timeout=90) as r:
            return (r.read(25000000) if raw else json.load(r)),r.headers
    except urllib.error.HTTPError as e:
        try:
            x=json.load(e).get("error","")
            if isinstance(x,dict):x=x.get("errors",[{}])[0].get("reason","")
            x=x if isinstance(x,str) and re.fullmatch(r"[a-zA-Z0-9_]{1,60}",x) else ""
        except Exception:x=""
        raise RuntimeError(f"HTTP {e.code} {x}") from None
def token():
    form=u.urlencode(dict(client_id=os.environ["YOUTUBE_CLIENT_ID"].strip(),client_secret=os.environ["YOUTUBE_CLIENT_SECRET"].strip(),refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"].strip(),grant_type="refresh_token")).encode()
    return call("https://oauth2.googleapis.com/token","POST",form)[0]["access_token"]
def get(t,path,params):
    return call("https://www.googleapis.com/youtube/v3/"+path+"?"+u.urlencode(params),headers={"Authorization":"Bearer "+t})[0]
def verify(t,vid):
    for _ in range(12):
        items=get(t,"videos",{"part":"snippet,status,processingDetails,contentDetails","id":vid}).get("items",[])
        if len(items)!=1:raise RuntimeError("Uploaded video not found")
        v=items[0]
        if v["snippet"]["channelId"]!=CHANNEL:raise RuntimeError("Wrong video owner")
        s=v["status"];p=v.get("processingDetails",{}).get("processingStatus","unknown")
        print("Visibility:",s.get("privacyStatus"),"Upload:",s.get("uploadStatus"),"Processing:",p,flush=True)
        if p in ("failed","terminated") or s.get("uploadStatus") in ("failed","rejected","deleted"):raise RuntimeError("Video rejected or processing failed")
        if s.get("uploadStatus")=="processed" or p=="succeeded":
            public=get(t,"videos",{"part":"status","id":vid})["items"][0]["status"]["privacyStatus"]
            print("Confirmed privacy:",public,flush=True)
            return
        time.sleep(5)
    print("Upload confirmed; processing still pending",flush=True)
def main():
    t=token()
    me=get(t,"channels",{"part":"contentDetails","mine":"true"}).get("items",[])
    if len(me)!=1 or me[0]["id"]!=CHANNEL:raise RuntimeError("Wrong account")
    playlist=me[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    page=None
    for _ in range(10):
        params={"part":"snippet,contentDetails","playlistId":playlist,"maxResults":50}
        if page:params["pageToken"]=page
        r=get(t,"playlistItems",params)
        for v in r.get("items",[]):
            s=v["snippet"]
            if TITLE.lower() in s.get("title","").lower() or SLUG in s.get("description",""):
                vid=v["contentDetails"]["videoId"]
                print("Existing test video: https://www.youtube.com/shorts/"+vid,flush=True)
                verify(t,vid);return
        page=r.get("nextPageToken")
        if not page:break
    else:raise RuntimeError("Incomplete duplicate check")
    z=Path("approved-reel.zip").read_bytes()
    if hashlib.sha256(z).hexdigest()!="51deb411569acca92c660919c366b24d8ffbebee6acd29ed75e2d67e4f14c818":raise RuntimeError("Artifact digest mismatch")
    with zipfile.ZipFile(io.BytesIO(z)) as f:
        def entry(name,limit):
            matches=[x for x in f.infolist() if x.filename.split("/")[-1]==name]
            if len(matches)!=1 or matches[0].file_size>limit:raise RuntimeError("Artifact entries invalid")
            return f.read(matches[0])
        m=json.loads(entry("manifest.json",30000));video=entry("GoodWorld_Reel.mp4",20000000)
        caption=entry("caption.txt",30000).decode("utf-8")
    if m["slug"]!=SLUG or m["voice"]!="af_heart" or not 20<=m["duration"]<=40 or video[4:8]!=b"ftyp":raise RuntimeError("Wrong approved artifact")
    if not m.get("credit") or not m.get("rights") or not m.get("source","").startswith("https://www.goodworld.news/stories/"+SLUG):raise RuntimeError("Credits missing")
    description=caption.replace("Read more at goodworld.news (link in bio).","Read the full story: "+m["source"])+ "\n\n#Shorts"
    if len(description)>4500:raise RuntimeError("Description too long")
    metadata={"snippet":{"title":TITLE+" #Shorts","description":description,"categoryId":"25","defaultLanguage":"en","defaultAudioLanguage":"en"},"status":{"privacyStatus":"public","selfDeclaredMadeForKids":False,"containsSyntheticMedia":True}}
    data=json.dumps(metadata).encode()
    # Initiate the documented resumable upload. Never retry a potentially completed upload blindly.
    url="https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
    headers={"Authorization":"Bearer "+t,"Content-Type":"application/json; charset=UTF-8","X-Upload-Content-Length":str(len(video)),"X-Upload-Content-Type":"video/mp4"}
    try:
        with op.open(req.Request(url,data=data,headers=headers,method="POST"),timeout=45) as r:session=r.headers.get("Location","")
    except urllib.error.HTTPError as e:raise RuntimeError("Upload initialization HTTP "+str(e.code)) from None
    s=u.urlsplit(session)
    if s.scheme!="https" or s.hostname not in ("www.googleapis.com","youtube.googleapis.com") or not s.path.startswith("/upload/youtube/"):raise RuntimeError("Unexpected upload session")
    result,_=call(session,"PUT",video,{"Authorization":"Bearer "+t,"Content-Type":"video/mp4","Content-Length":str(len(video))})
    vid=result.get("id","")
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}",vid):raise RuntimeError("Upload response unconfirmed")
    print("Uploaded: https://www.youtube.com/shorts/"+vid,flush=True)
    verify(t,vid)
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("YouTube test failed:",type(e).__name__,str(e) if isinstance(e,RuntimeError) else "safe diagnostic",flush=True)
        sys.exit(1)

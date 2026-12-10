#!/usr/bin/env python3
"""Publish a branded, rights-checked GoodWorld news card."""
import datetime as dt
import hashlib, io, json, os, re, sys, time, warnings
import urllib.parse as u
import urllib.request, urllib.error
from PIL import Image, ImageOps, ImageDraw, ImageFont
from bluesky_publish import SITE, TZ, ORDER, OPENER, request, stories_from_feed, Page, make_card

ACCOUNT="17841479780173338"
HANDLE="goodworld.news.official"
BASE="https://graph.facebook.com/v27.0/"
BRIDGE="https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-instagram-publisher"
TOKEN=os.environ.get("INSTAGRAM_ACCESS_TOKEN","").strip()
def graph(path,params=None,post=False):
    if not re.fullmatch(r"[0-9]+(?:/(?:media|media_publish|content_publishing_limit|insights))?",path):raise ValueError("Invalid graph path")
    data=u.urlencode(params or {}).encode()
    url=BASE+path+("?" + data.decode() if data and not post else "")
    req=urllib.request.Request(url,data=data if post else None,headers={"Authorization":"Bearer "+TOKEN,"Content-Type":"application/x-www-form-urlencoded"})
    try:
        with OPENER.open(req,timeout=30) as r:
            x=json.loads(r.read(4000000))
    except urllib.error.HTTPError as e:
        try:
            err=json.loads(e.read(16000)).get("error",{})
            code=int(err.get("code",0));sub=int(err.get("error_subcode",0))
        except Exception:code=sub=0
        raise RuntimeError(f"Instagram HTTP {e.code}; code {code}; subcode {sub}") from None
    if not isinstance(x,dict) or "error" in x:raise RuntimeError("Graph response invalid")
    return x

def posts():
    params={"fields":"id,caption,timestamp,permalink,media_product_type","limit":50}
    rows=[];seen=set()
    cutoff=dt.datetime.now(TZ).date()-dt.timedelta(days=7)
    for _ in range(10):
        r=graph(ACCOUNT+"/media",params)
        if not isinstance(r.get("data"),list):raise ValueError("Invalid media list")
        rows.extend(x for x in r["data"] if x.get("media_product_type")!="REELS")
        if not r.get("paging",{}).get("next") or (r["data"] and all(dt.datetime.fromisoformat(x["timestamp"].replace("Z","+00:00")).astimezone(TZ).date()<cutoff for x in r["data"])):return rows
        cursor=r["paging"].get("cursors",{}).get("after")
        if not cursor or cursor in seen:raise ValueError("Incomplete media pagination")
        seen.add(cursor);params["after"]=cursor
    raise ValueError("Media pagination exceeds safe limit")

def font(size,bold=False):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if bold else "")+".ttf",size)
def wrap(draw,text,f,width):
    result=[];line=""
    for word in text.split():
        trial=(line+" "+word).strip()
        if draw.textlength(trial,font=f)<=width:line=trial
        else:
            if not line or draw.textlength(word,font=f)>width:raise ValueError("Text cannot fit")
            result.append(line);line=word
    if line:result.append(line)
    return result

def prepare(s):
    card,image=make_card(s)
    if not image:return None
    p=Page();p.feed(request(s["url"])[0].decode("utf-8"))
    credit=" ".join(p.caption.split())
    rights=" ".join(dict.fromkeys(p.credit_links))
    # Do not use NC, ND, share-alike or ambiguous licenses in branded compositions.
    if re.search(r"CC BY[- ]?(?:NC|ND|SA)|non.?commercial|no.?derivatives|share.?alike|AI.generated|illustration",credit+" "+rights,re.I):return None
    if not re.search(r"creativecommons\.org/(?:licenses/by/[0-9.]+|publicdomain/(?:zero|mark)/[0-9.]+)|public domain|PD-US|PD-NASA|CC0",credit+" "+rights,re.I):return None
    if not credit or not rights:return None
    representative=bool(re.search(r"representative|illustrative",credit,re.I))
    raw,mime=request(image,limit=12000000)
    if mime not in ("image/jpeg","image/png","image/webp"):return None
    Image.MAX_IMAGE_PIXELS=40000000
    with warnings.catch_warnings():
        warnings.simplefilter("error",Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(raw),formats=["JPEG","PNG","WEBP"]) as original:
            photo=ImageOps.exif_transpose(original).convert("RGB")
    canvas=Image.new("RGB",(1080,1350),"#111111");d=ImageDraw.Draw(canvas)
    # Anchor footer and calculate the photo height from the actual headline.
    # Longer titles get more space, shorter titles get a taller photograph.
    for size in range(58,35,-2):
        f=font(size,True);lines=wrap(d,card["title"],f,984)
        if len(lines)<=5 and len(lines)*(size+8)<=315:break
    else:return None
    step=size+8
    title_y=1240-len(lines)*step
    photo_top=85;photo_bottom=title_y-64
    photo_h=photo_bottom-photo_top
    if photo_h<660:return None
    d.text((48,14),"goodworld",font=font(43,True),fill="white")
    d.text((1032,39),"GOOD NEWS",font=font(21,True),fill="white",anchor="rm")
    # Use the original licensed image, never an AI recreation. Limit cropping
    # for very wide or tall images so the subject is not needlessly lost.
    ratio=photo.width/photo.height;target=1080/photo_h
    if min(ratio/target,target/ratio)>=0.67:
        photo=ImageOps.fit(photo,(1080,photo_h),Image.Resampling.LANCZOS)
    else:
        photo=ImageOps.contain(photo,(1080,photo_h),Image.Resampling.LANCZOS)
    canvas.paste(photo,((1080-photo.width)//2,photo_top+(photo_h-photo.height)//2))
    if representative:
        label="Representative photo";lf=font(21)
        w=int(d.textlength(label,font=lf))+28
        d.rectangle((24,photo_bottom-41,24+w,photo_bottom-7),fill="#111111")
        d.text((38,photo_bottom-37),label,font=lf,fill="white")
    d.text((48,photo_bottom+16),s["category"].upper(),font=font(25,True),fill="#c9c9c9")
    for i,line in enumerate(lines):
        d.text((48,title_y+i*step),line,font=f,fill="white")
    d.text((48,1281),"goodworld.news",font=font(28),fill="#c9c9c9")
    out=io.BytesIO();canvas.save(out,"JPEG",quality=90,optimize=True)
    data=out.getvalue()
    if len(data)>2000000:return None
    # Preserve the complete author/source/license information and URLs.
    # Only compact known boilerplate; never truncate attribution.
    compact=credit
    compact=re.sub(r"^Representative photo, not a photograph of the reported event\.\s*", "Representative photo (not the reported event). ",compact,flags=re.I)
    compact=re.sub(r"^Photo:\s*","",compact,flags=re.I)
    compact=compact.replace("Representative photo (not the reported event). Photo: ","Representative photo (not the reported event). ")
    compact=compact.replace("Resized/compressed for web where available; cropped to fit layout","Resized/compressed; cropped for layout")
    topics={
        "Happy Endings":("#HappyEndings","#InspiringStories"),
        "Animal Rescues":("#AnimalRescue","#AnimalWelfare"),
        "Human Kindness":("#KindnessMatters","#HumanKindness"),
        "Breakthroughs for Good":("#ScienceNews","#Innovation"),
        "Medical Miracles":("#MedicalNews","#MedicalResearch"),
        "Lucky Breaks":("#HappyEndings","#HopefulNews"),
        "Nature Returns":("#NatureNews","#Conservation"),
        "AI for Good":("#AIForGood","#ArtificialIntelligence"),
        "Technology for Good":("#TechForGood","#Innovation"),
        "Incredible Achievements":("#InspiringStories","#HumanAchievement"),
    }
    tags=" ".join(("#GoodWorld","#GoodNews","#PositiveNews")+topics.get(s["category"],("#HopefulNews","#InspiringStories")))
    caption=card["title"]+"\n\n"+p.meta.get("og:description","").strip()+"\n\nRead the full story on goodworld.news (link in bio).\n\n"+compact+"\n"+rights+"\nImage resized/reframed for GoodWorld.\n\n"+tags
    if len(caption)>2150:return None
    return data,caption

def bridge(action,slug,data,mime):
    url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    url+=("&" if "?" in url else "?")+u.urlencode({"audience":"https://www.goodworld.news/instagram-publisher"})
    oidc=json.loads(request(url,token=os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"])[0])["value"]
    req=urllib.request.Request(BRIDGE,data=data,headers={"Authorization":"Bearer "+oidc,"Content-Type":mime,"x-gw-action":action,"x-gw-slug":slug})
    try:
        with OPENER.open(req,timeout=40) as r:return json.loads(r.read(8192))
    except urllib.error.HTTPError as e:raise RuntimeError("Publication guard HTTP "+str(e.code)+"; inspect ledger before retrying") from None


def reconcile_pending(call, records):
    result=call("pending","",b"","application/json")
    if not isinstance(result.get("rows"),list):
        raise ValueError("Invalid pending ledger")
    cutoff=dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=6)
    for row in result["rows"]:
        caption=row.get("caption")
        claimed=dt.datetime.fromisoformat(row["claimed_at"].replace("Z","+00:00"))
        if not caption or claimed<cutoff:
            print("Manual reconciliation required:",row["slug"],flush=True)
            continue
        normalize=lambda s:" ".join((s or "").split())
        matches=[p for p in records if normalize(p.get("caption"))==normalize(caption) and dt.datetime.fromisoformat(p["timestamp"].replace("Z","+00:00"))>=claimed-dt.timedelta(minutes=1)]
        if len(matches)==1:
            p=matches[0]
            evidence={"result":"found","media_id":str(p["id"]),"permalink":p["permalink"],"timestamp":p["timestamp"],"caption":p["caption"]}
        elif not matches and result.get("paused") is True and dt.datetime.now(dt.timezone.utc)-claimed>=dt.timedelta(hours=1):
            evidence={"result":"not_found","complete_scan":True}
        else:
            print("Unresolved claim retained:",row["slug"],flush=True)
            continue
        verified=call("reconcile",row["slug"],json.dumps(evidence).encode(),"application/json")
        if verified.get("ok") is not True:raise ValueError("Reconciliation not confirmed")
        print("Reconciled",row["slug"],verified.get("result"),flush=True)

def prepared_card(s):
    try:
        q=bridge("queue-get",s["slug"],b"","application/json")
    except RuntimeError as e:
        if "HTTP 409" in str(e):
            return None
        raise
    url=q.get("image_url","")
    parsed=u.urlsplit(url)
    if parsed.scheme!="https" or parsed.netloc!="jdmpmrhyjitmjyjuhtds.supabase.co" or not parsed.path.startswith("/storage/v1/object/sign/goodworld-instagram-cards/queue/"):
        raise ValueError("Invalid private card URL")
    data,mime=request(url,limit=2000000)
    if mime!="image/jpeg" or len(data)!=q.get("byte_count") or hashlib.sha256(data).hexdigest()!=q.get("sha256"):
        raise ValueError("Prepared card checksum mismatch")
    caption=q.get("caption")
    if not isinstance(caption,str) or not caption.startswith(s["title"]+"\n"):
        raise ValueError("Prepared caption mismatch")
    return data,caption

def card_slot(now):
    n=now.hour*60+now.minute
    return next((h for start,end,h in ((773,840,12),(1133,1200,18)) if start<=n<end),None)

def expected_card_window(now):
    slot=card_slot(now)
    day=os.environ.get("EXPECTED_DAY","")
    requested=os.environ.get("EXPECTED_SLOT","")
    return slot is not None and (not (day or requested) or (day==now.date().isoformat() and requested==str(slot)))

def main(mode):
    if mode!="publish":
        print("Instagram API diagnostics disabled; publishing only",flush=True);return
    now=dt.datetime.now(TZ)
    if not expected_card_window(now):
        print("Outside distribution hours; no Instagram request",flush=True);return
    initial_control=bridge("control","",b"","application/json")
    if initial_control.get("paused") is not False:
        print("Instagram paused; no API request",flush=True);return
    if not TOKEN:raise ValueError("Missing Instagram secret")
    me=graph(ACCOUNT,{"fields":"id,username"})
    if str(me.get("id"))!=ACCOUNT or me.get("username")!=HANDLE:raise ValueError("Wrong Instagram account")
    now=dt.datetime.now(TZ)
    records=posts()
    if mode=="check":
        print("Diagnostic: existing token resolves expected account; media list readable.",flush=True)
        try:
            limits=graph(ACCOUNT+"/content_publishing_limit",{"fields":"quota_usage,config"})
            rows=limits.get("data",[])
            if not isinstance(rows,list) or not rows:raise ValueError("No quota response")
            for row in rows:
                config=row.get("config") or {}
                safe={k:row.get(k) for k in ("quota_usage",) if isinstance(row.get(k),int)}
                safe.update({k:config.get(k) for k in ("quota_total","quota_duration") if isinstance(config.get(k),int)})
                print("Diagnostic: publishing quota",json.dumps(safe),flush=True)
        except (RuntimeError,ValueError) as exc:
            print("Diagnostic: quota read unavailable:",str(exc),flush=True)
        today_posts=[p for p in records if dt.datetime.fromisoformat(p["timestamp"].replace("Z","+00:00")).astimezone(TZ).date()==now.date()]
        print("Diagnostic: today's non-Reel media count",len(today_posts),flush=True)
        for p in today_posts:
            link=p.get("permalink","")
            if "Native parrots recover in New Zealand forest after two decades of protection" in (p.get("caption") or "") and re.fullmatch(r"https://(?:www\.)?instagram\.com/p/[A-Za-z0-9_-]+/?",link):
                print("Diagnostic: manual test post verified",link,flush=True)
    reconcile_pending(bridge,records)
    control=bridge("control","",b"","application/json")
    stories=stories_from_feed(request(SITE+"/feed.xml")[0],now.date())
    if not stories or len(stories)>len(ORDER) or len({s["category"] for s in stories})!=len(stories):raise ValueError("Invalid current edition")
    if len(stories)!=10 or {s["category"] for s in stories}!=set(ORDER):raise ValueError("Live edition incomplete")
    todo=[s for s in stories if not any(s["url"] in (r.get("caption") or "") or s["title"] in (r.get("caption") or "") for r in records)]
    eligible=[]
    for s in todo:
        try:
            prepared=prepared_card(s)
            if mode=="check" and prepared:
                with Image.open(io.BytesIO(prepared[0])) as im:
                    im.verify()
                with Image.open(io.BytesIO(prepared[0])) as im:
                    print("Diagnostic: verified signed JPEG",s["slug"],im.format,im.size,len(prepared[0]),flush=True)
        except Exception as exc:
            if mode=="check":
                print("Diagnostic: card read failed",s["slug"],type(exc).__name__,flush=True)
            prepared=None
        if prepared:eligible.append((s,prepared))
        print("Card",s["slug"],"eligible" if prepared else "skipped: photo rights or rendering",flush=True)
    print("Eligible cards:",len(eligible),flush=True)
    if control.get("paused") is True:
        print("Instagram publishing paused; no upload",flush=True);return
    if control.get("paused") is not False:raise ValueError("Unverified account control")
    if mode=="check":return
    if mode=="bootstrap" and records:
        print("Account already has media; push does not publish.");return
    if not expected_card_window(now):
        print("Outside distribution hours");return
    if sum(dt.datetime.fromisoformat(r["timestamp"].replace("Z","+00:00")).astimezone(TZ).date()==now.date() for r in records)>=2:
        print("Reduced daily card limit reached; no upload",flush=True);return
    for r in records:
        t=dt.datetime.fromisoformat(r["timestamp"].replace("Z","+00:00")).astimezone(TZ)
        if t.date()==now.date() and card_slot(t)==card_slot(now):
            print("Already posted this hour");return
    if not todo:return
    if not eligible:raise ValueError("No legally eligible cards")
    s,(data,caption)=eligible[0]
    if not expected_card_window(dt.datetime.now(TZ)):
        print("Card slot expired before claim; no upload",flush=True);return
    signed=bridge("prepare",s["slug"],data,"image/jpeg").get("image_url","")
    if not signed.startswith("https://jdmpmrhyjitmjyjuhtds.supabase.co/storage/v1/object/sign/goodworld-instagram-cards/"):raise ValueError("Invalid media URL")
    print("Creating one card container",s["slug"],flush=True)
    c=str(graph(ACCOUNT+"/media",{"image_url":signed,"caption":caption},True).get("id",""))
    if not re.fullmatch(r"[0-9]+",c):raise ValueError("Unconfirmed container")
    for _ in range(15):
        status=graph(c,{"fields":"status_code"}).get("status_code")
        print("Card container status:",status,flush=True)
        if status=="FINISHED":break
        if status in ("ERROR","EXPIRED","PUBLISHED"):raise ValueError("Container "+status)
        time.sleep(4)
    else:raise ValueError("Container not ready")
    print("Submitting media_publish once; no retries",flush=True)
    pid=str(graph(ACCOUNT+"/media_publish",{"creation_id":c},True).get("id",""))
    if not re.fullmatch(r"[0-9]+",pid):raise ValueError("Publication not confirmed")
    r=graph(pid,{"fields":"id,caption,permalink,timestamp"})
    link=r.get("permalink","")
    if str(r.get("id"))!=pid or  " ".join((r.get("caption") or "").split())!=" ".join(caption.split()) or not re.fullmatch(r"https://(?:www\.)?instagram\.com/p/[A-Za-z0-9_-]+/?",link):raise ValueError("Published media could not be verified")
    if bridge("confirm",s["slug"],json.dumps({"media_id":pid,"permalink":link}).encode(),"application/json").get("ok") is not True:raise ValueError("Ledger confirmation failed")
    print("Published:",link,flush=True)
if __name__=="__main__":
    try:main(sys.argv[1] if len(sys.argv)>1 else "check")
    except Exception as e:
        print("Failed:",type(e).__name__,str(e) if isinstance(e,(RuntimeError,ValueError)) else "safe diagnostic",file=sys.stderr)
        sys.exit(1)

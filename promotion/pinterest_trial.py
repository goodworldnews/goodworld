#!/usr/bin/env python3
"""One-time owner-visible Pinterest Trial test; no recurring publication."""
import base64,datetime as dt,io,json,os,re,sys,warnings
import urllib.parse as u
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw,ImageFont
from bluesky_publish import SITE,TZ,ORDER,request,stories_from_feed,Page,make_card,HTTPFailure
DESCRIPTIONS={
"Medical Miracles":"Discover medical breakthroughs, recovery stories and advances in healthcare bringing hope to people around the world. Positive health news from GoodWorld.",
"Animal Rescues":"Heartwarming animal rescues, wildlife rehabilitation and remarkable stories of compassion for animals. Discover positive news from around the world.",
"Human Kindness":"Acts of kindness, generosity, community support and inspiring people making a positive difference in the lives of others.",
"Nature Returns":"Positive environmental news about conservation, ecosystem restoration, returning wildlife and the recovery of our natural world.",
"Breakthroughs for Good":"Scientific discoveries, research breakthroughs and innovative solutions that help people and improve our planet.",
"Incredible Achievements":"Remarkable human accomplishments, records, inspiring milestones and stories of determination from around the world.",
"Happy Endings":"Uplifting reunions, remarkable recoveries and real-life stories with happy endings. Find your daily dose of good news.",
"Technology for Good":"Positive technology news, practical inventions and innovations that help solve real-world challenges and improve lives.",
"AI for Good":"Discover constructive uses of artificial intelligence in science, health, education, conservation and other areas that benefit society.",
"Lucky Breaks":"Extraordinary strokes of luck, unexpected opportunities and uplifting true stories from around the world."
}
def api(t,path,payload=None):
    return json.loads(request("https://api.pinterest.com/v5/"+path,payload=payload,token=t)[0])
def pages(t,path):
    rows=[];cursor=None;seen=set()
    for _ in range(10):
        params={"page_size":100}
        if cursor:params["bookmark"]=cursor
        r=api(t,path+"?"+u.urlencode(params))
        if not isinstance(r.get("items"),list):raise ValueError("Invalid Pinterest list")
        rows.extend(r["items"])
        cursor=r.get("bookmark")
        if not cursor:return rows
        if cursor in seen:raise ValueError("Duplicate pagination cursor")
        seen.add(cursor)
    raise ValueError("Incomplete Pinterest pagination")
def token():
    url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    url+=("&" if "?" in url else "?")+u.urlencode({"audience":"https://www.goodworld.news/pinterest-token"})
    oidc=json.loads(request(url,token=os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"])[0])["value"]
    t=json.loads(request("https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-pinterest-token",payload={"action":"trial-token"},token=oidc)[0]).get("access_token")
    if not isinstance(t,str) or not t.startswith("pina"):raise ValueError("Invalid token")
    return t
def font(n,bold=False):return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if bold else "")+".ttf",n)
def wrap(d,headline,f):
    lines=[];line=""
    for word in headline.split():
        trial=(line+" "+word).strip()
        if d.textlength(trial,font=f)<=900:line=trial
        elif line and d.textlength(word,font=f)<=900:lines.append(line);line=word
        else:raise ValueError("Headline cannot fit")
    if line:lines.append(line)
    return lines
def prepare(s):
    card,image=make_card(s)
    if not image:return None
    p=Page();p.feed(request(s["url"])[0].decode("utf-8"))
    credit=" ".join(p.caption.split());rights=" ".join(dict.fromkeys(p.credit_links))
    if not credit or not rights or re.search(r"CC BY[- ]?(?:NC|ND|SA)|non.?commercial|no.?derivatives|share.?alike|AI.generated|illustration",credit+" "+rights,re.I):return None
    if not re.search(r"creativecommons\.org/(?:licenses/by/[0-9.]+|publicdomain/(?:zero|mark)/[0-9.]+)|public domain|PD-US|PD-NASA|CC0",credit+" "+rights,re.I):return None
    title=card["title"]
    if len(title)>100:return None
    # Keep full provenance and license URLs within Pinterest's 800 character limit.
    attribution=credit+"\n"+rights+"\nImage resized/reframed for GoodWorld."
    if len(attribution)>650:return None
    summary=" ".join(p.meta.get("og:description","").split())
    available=800-len(attribution)-2
    if len(summary)>available:summary=summary[:available-1].rsplit(" ",1)[0]+"…"
    description=summary+"\n\n"+attribution
    data,mime=request(image,limit=12000000)
    if mime not in ("image/jpeg","image/png","image/webp"):return None
    Image.MAX_IMAGE_PIXELS=40000000
    with warnings.catch_warnings():
        warnings.simplefilter("error",Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(data),formats=["JPEG","PNG","WEBP"]) as img:photo=ImageOps.exif_transpose(img).convert("RGB")
    canvas=Image.new("RGB",(1000,1500),"#111111");d=ImageDraw.Draw(canvas)
    for size in range(62,34,-2):
        f=font(size,True);ls=wrap(d,title,f)
        if len(ls)<=5 and len(ls)*(size+10)<=350:break
    else:return None
    ty=1385-len(ls)*(size+10);bottom=ty-70;h=bottom-112
    if h<650:return None
    d.text((48,23),"goodworld",font=font(48,True),fill="white")
    d.text((952,57),"POSITIVE NEWS",font=font(23,True),fill="#dddddd",anchor="rm")
    ratio=photo.width/photo.height/(1000/h)
    photo=ImageOps.fit(photo,(1000,h),Image.Resampling.LANCZOS) if .67<=ratio<=1.5 else ImageOps.contain(photo,(1000,h),Image.Resampling.LANCZOS)
    canvas.paste(photo,((1000-photo.width)//2,112+(h-photo.height)//2))
    if re.search(r"representative|illustrative",credit,re.I):
        d.rectangle((20,bottom-44,300,bottom-8),fill="#111111")
        d.text((32,bottom-39),"Representative photo",font=font(20),fill="white")
    d.text((48,bottom+20),s["category"].upper(),font=font(25,True),fill="#c9c9c9")
    for i,line in enumerate(ls):d.text((48,ty+i*(size+10)),line,font=f,fill="white")
    d.text((48,1430),"goodworld.news",font=font(30),fill="#dddddd")
    out=io.BytesIO();canvas.save(out,"JPEG",quality=90,optimize=True)
    data=out.getvalue()
    if not 10000<=len(data)<=2000000:return None
    return title,description,data
def main():
    t=token()
    me=api(t,"user_account")
    if me.get("username")!="goodworldnews":raise ValueError("Wrong Pinterest account")
    # Render before writing; only one already-published article with verified rights.
    feed=request(SITE+"/feed.xml")[0]
    day=dt.datetime.now(TZ).date()
    selected=None
    for delta in range(7):
        for s in stories_from_feed(feed,day-dt.timedelta(days=delta)):
            try:card=prepare(s)
            except (ValueError,HTTPFailure,OSError):card=None
            if card:selected=(s,card);break
        if selected:break
    if not selected:raise ValueError("No legally eligible published article")
    s,(title,description,data)=selected
    # Reuse exact names when present; never delete or modify existing boards.
    boards=pages(t,"boards")
    boardmap={}
    for name in ORDER:
        found=[b for b in boards if b.get("name")==name]
        if len(found)>1:raise ValueError("Duplicate board names")
        if found:b=found[0]
        else:
            b=api(t,"boards",{"name":name,"description":DESCRIPTIONS[name],"privacy":"PUBLIC"})
        bid=str(b.get("id",""))
        if not re.fullmatch(r"[0-9]+",bid):raise ValueError("Board ID not confirmed")
        verified=api(t,"boards/"+bid)
        if verified.get("name")!=name or verified.get("owner",{}).get("username","goodworldnews")!="goodworldnews":raise ValueError("Board verification failed")
        boardmap[name]=bid
        print("Verified board:",name,bid,flush=True)
    print("Boards verified:",len(boardmap),flush=True)
    # First test only. If any pin already exists, do not create another.
    existing=pages(t,"pins")
    if existing:
        if len(existing)!=1:raise ValueError("Existing pins; refusing trial write")
        p=existing[0];pid=str(p.get("id",""))
        if not re.fullmatch(r"[0-9]+",pid) or not p.get("link","").startswith(SITE+"/stories/"):raise ValueError("Unexpected existing pin")
        print("Existing test Pin: https://www.pinterest.com/pin/"+pid,flush=True);return
    url=s["url"]+"?utm_source=pinterest&utm_medium=social&utm_campaign=daily_news"
    Path("pinterest-trial").mkdir(exist_ok=True)
    Path("pinterest-trial/pin.jpg").write_bytes(data)
    Path("pinterest-trial/metadata.json").write_text(json.dumps({"title":title,"description":description,"link":url,"board":s["category"]},ensure_ascii=False,indent=2),encoding="utf-8")
    print("Rendered test card: 1000x1500;",s["slug"],flush=True)
    result=api(t,"pins",{"board_id":boardmap[s["category"]],"title":title,"description":description,"alt_text":"GoodWorld news card: "+title,"link":url,"media_source":{"source_type":"image_base64","content_type":"image/jpeg","data":base64.b64encode(data).decode("ascii")}})
    pid=str(result.get("id",""))
    if not re.fullmatch(r"[0-9]+",pid):raise ValueError("Pin creation not confirmed")
    print("Created trial Pin: https://www.pinterest.com/pin/"+pid,flush=True)
    v=api(t,"pins/"+pid)
    if str(v.get("id"))!=pid or str(v.get("board_id"))!=boardmap[s["category"]] or v.get("title")!=title or u.urlsplit(v.get("link","")).path!=u.urlsplit(url).path:raise ValueError("Pin verification failed")
    print("Trial Pin verified:",title,flush=True)
    print("Owner-only Trial entities; no production schedule enabled",flush=True)
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("Pinterest trial failed:",type(e).__name__,str(e) if isinstance(e,(ValueError,HTTPFailure)) else "safe diagnostic",flush=True)
        sys.exit(1)

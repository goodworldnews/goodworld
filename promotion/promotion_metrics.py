#!/usr/bin/env python3
"""Read-only social analytics, privately delivered to GoodWorld's owner dashboard."""
import datetime as dt
import json
import os
import re
import urllib.parse as u
from bluesky_publish import request, rpc, HTTPFailure, TZ, DID
from facebook_publish import graph, PAGE, POST_FIELDS, attachment_urls, unshim_url, article_key
from threads_publish import graph as threads_graph, recent as threads_recent, HANDLE as THREADS_HANDLE, managed_token

NOW = dt.datetime.now(TZ)
DAY = NOW.date()
START = dt.datetime.combine(DAY-dt.timedelta(days=29), dt.time.min, TZ)
SLUG = re.compile(r"https://www\.goodworld\.news/stories/(news-[a-z0-9-]+)\.html(?:[?#][^\s]*)?")
ENDPOINT = "https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-promotion-sync"
AUDIENCE = "https://www.goodworld.news/promotion-sync"

def num(x):
    return x if type(x) is int and 0 <= x <= 10**12 else None

def local_day(s):
    return dt.datetime.fromisoformat(s.replace("Z","+00:00")).astimezone(TZ).date()

def story_slug(s):
    match = SLUG.search(s or "")
    return match.group(1) if match else None

def total(rows, key):
    values = [r.get(key) for r in rows]
    return sum(values) if all(v is not None for v in values) else None

def metrics(channel, followers, rows, partial=None):
    rows = [r for r in rows if START.date() <= r["day"] <= DAY]
    top = sorted(rows,key=lambda r:(r.get("views") or 0,sum(r.get(k) or 0 for k in ("likes","comments","shares"))),reverse=True)[:5]
    return dict(channel=channel,state="partial" if partial or followers is None or any(total(rows,k) is None for k in ("likes","comments","shares")) else "ok",
        error_code=partial,followers=followers,posts_today=sum(r["day"]==DAY for r in rows),
        posts_7d=sum(r["day"]>=DAY-dt.timedelta(days=6) for r in rows),posts_30d=len(rows),
        likes_30d=total(rows,"likes"),comments_30d=total(rows,"comments"),shares_30d=total(rows,"shares"),
        reach_30d=None,top=[{k:r.get(k) for k in ("slug","title","likes","comments","shares","views")} for r in top])

def bluesky():
    base="https://public.api.bsky.app"
    profile=rpc(base,"app.bsky.actor.getProfile",params={"actor":DID})
    if profile.get("did")!=DID: raise ValueError("Wrong Bluesky identity")
    rows=[]; seen=set(); cursor=None
    for _ in range(20):
        q={"actor":DID,"filter":"posts_no_replies","limit":100}
        if cursor:q["cursor"]=cursor
        feed=rpc(base,"app.bsky.feed.getAuthorFeed",params=q)
        items=feed["feed"]
        for item in items:
            p=item["post"]; r=p["record"]
            if p.get("author",{}).get("did")!=DID or p.get("uri") in seen:continue
            seen.add(p.get("uri"))
            day=local_day(r["createdAt"])
            external=r.get("embed",{}).get("external",{})
            slug=story_slug(external.get("uri",""))
            if not slug or day<START.date():continue
            rows.append(dict(day=day,slug=slug,title=str(external.get("title",""))[:250],likes=num(p.get("likeCount")),comments=num(p.get("replyCount")),shares=num(p.get("repostCount"))))
        cursor=feed.get("cursor")
        if not cursor or not items:break
        if all(local_day(item["post"]["record"]["createdAt"])<START.date() for item in items):break
    else: raise ValueError("Bluesky pagination limit")
    return metrics("bluesky",num(profile.get("followersCount")),rows)

def facebook():
    token=os.environ.get("FACEBOOK_PAGE_ACCESS_TOKEN","").strip()
    if not token:raise ValueError("Missing Facebook token")
    identity=graph("me",token,{"fields":"id,name"})
    if identity.get("id")!=PAGE:raise ValueError("Wrong Facebook Page")
    followers=None; partial=None
    try:
        followers=num(graph(PAGE,token,{"fields":"followers_count"}).get("followers_count"))
    except (RuntimeError, ValueError):
        partial="Follower count unavailable"
    def posts(detailed):
        fields=POST_FIELDS
        if detailed:fields+=",reactions.limit(0).summary(true),comments.limit(0).summary(true),shares"
        q={"fields":fields,"since":int(START.timestamp()),"limit":100}
        result=[]
        for _ in range(10):
            data=graph(PAGE+"/published_posts",token,q)
            result.extend(data["data"])
            paging=data.get("paging",{})
            if not paging.get("next"):return result
            cursor=paging.get("cursors",{}).get("after")
            if not cursor:raise ValueError("Incomplete Facebook pagination")
            q["after"]=cursor
        raise ValueError("Facebook pagination limit")
    try:
        records=posts(True); detailed=True
    except (RuntimeError, ValueError):
        records=posts(False); detailed=False;partial="Engagement unavailable"
    rows=[];seen=set()
    for p in records:
        if p.get("id") in seen:continue
        seen.add(p.get("id"))
        # Facebook may store the article URL only in a link attachment or shim.
        # Count only confirmed published posts linking to a GoodWorld article.
        links=[unshim_url(url.rstrip(".,;:!?)]}")) for url in re.findall(r"https?://[^\s<>]+",p.get("message") or "")]
        links.extend(attachment_urls(p))
        slugs=set()
        for link in links:
            key=article_key(link)
            match=re.fullmatch(r"/stories/([a-z0-9][a-z0-9-]+)\.html",key or "")
            if match:slugs.add(match.group(1))
        if len(slugs)!=1 or p.get("is_published") is False:continue
        slug=next(iter(slugs))
        rows.append(dict(day=local_day(p["created_time"]),slug=slug,title=(p.get("message") or "").split("\n",1)[0][:250],
            likes=num(p.get("reactions",{}).get("summary",{}).get("total_count")) if detailed else None,
            comments=num(p.get("comments",{}).get("summary",{}).get("total_count")) if detailed else None,
            shares=num(p.get("shares",{}).get("count")) if detailed else None))
    result=metrics("facebook",followers,rows,partial)
    if not detailed:
        for key in ("likes_30d","comments_30d","shares_30d"):result[key]=None
    return result

def threads():
    token,token_state=managed_token()
    identity=threads_graph("me",token,{"fields":"id,username"})
    if identity.get("username")!=THREADS_HANDLE:raise ValueError("Wrong Threads identity")
    followers=None; partial=None
    def insight(path, names):
        data=threads_graph(path,token,{"metric":",".join(names)})
        result={}
        for m in data.get("data",[]):
            value=m.get("total_value",{}).get("value")
            if value is None and len(m.get("values",[]))==1:
                value=m["values"][0].get("value")
            result[m.get("name")]=num(value)
        return result
    try:
        followers=insight("me/threads_insights",["followers_count"]).get("followers_count")
    except (RuntimeError, ValueError):
        partial="Follower count unavailable"
    posts=threads_recent(token,START)
    rows=[];seen=set();insights_available=True
    for p in posts:
        pid=str(p.get("id",""))
        if not re.fullmatch(r"[0-9]+",pid) or pid in seen:continue
        seen.add(pid)
        slug=story_slug(p.get("link_attachment_url","")) or story_slug(p.get("text",""))
        if not slug:continue
        day=local_day(p["timestamp"])
        if not START.date()<=day<=DAY:continue
        m={}
        if insights_available:
            try:
                m=insight(pid+"/insights",["likes","replies","reposts","views"])
            except (RuntimeError, ValueError):
                insights_available=False;partial="Engagement unavailable"
        rows.append(dict(day=day,slug=slug,title=(p.get("text") or "").split("\n",1)[0][:250],
            likes=m.get("likes"),comments=m.get("replies"),shares=m.get("reposts"),views=m.get("views")))
    result=metrics("threads",followers,rows,partial)
    if not insights_available:
        for key in ("likes_30d","comments_30d","shares_30d"):result[key]=None
    result["views_30d"]=total(rows,"views") if insights_available else None
    if token_state.get("status")=="refresh_failed":
        result["state"]="partial";result["error_code"]="Threads token refresh failed"
    return result

def instagram():
    token=os.environ.get("INSTAGRAM_ACCESS_TOKEN","").strip()
    if not token:raise ValueError("Missing Instagram token")
    account="17841479780173338"
    oidc_url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    oidc_url+=("&" if "?" in oidc_url else "?")+u.urlencode({"audience":AUDIENCE})
    oidc=json.loads(request(oidc_url,token=os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"])[0])["value"]
    ledger=json.loads(request(ENDPOINT,payload={"action":"instagram_ledger"},token=oidc)[0])
    if not ledger.get("ok") or not isinstance(ledger.get("publications"),list):raise ValueError("Instagram ledger unavailable")
    if not isinstance(ledger.get("reels"),list):raise ValueError("Reel ledger unavailable")
    slug_by_media={str(r["media_id"]):r["slug"] for r in ledger["publications"]}
    reel_by_media={str(r["media_id"]):r["slug"] for r in ledger["reels"]}
    def get(path,params):
        if not re.fullmatch(r"[0-9]+(?:/media)?",path):raise ValueError("Invalid Instagram path")
        return json.loads(request("https://graph.facebook.com/v27.0/"+path+"?"+u.urlencode(params),token=token)[0])
    identity=get(account,{"fields":"id,username,followers_count"})
    if str(identity.get("id"))!=account or identity.get("username")!="goodworld.news.official":raise ValueError("Wrong Instagram identity")
    followers=num(identity.get("followers_count"))
    q={"fields":"id,caption,timestamp,like_count,comments_count,media_product_type","limit":50}
    rows=[];reels=[];seen=set();cursors=set()
    for _ in range(20):
        data=get(account+"/media",q)
        if not isinstance(data.get("data"),list):raise ValueError("Invalid Instagram media")
        items=data["data"]
        for p in items:
            pid=str(p.get("id",""))
            if not pid or pid in seen:continue
            seen.add(pid)
            day=local_day(p["timestamp"]);caption=p.get("caption") or "";slug=slug_by_media.get(pid) or reel_by_media.get(pid) or story_slug(caption)
            if day<START.date() or not slug:continue
            target=reels if p.get("media_product_type")=="REELS" or pid in reel_by_media else rows
            target.append(dict(day=day,slug=slug,title=caption.split("\n",1)[0][:250],likes=num(p.get("like_count")),comments=num(p.get("comments_count")),shares=None))
        if not data.get("paging",{}).get("next") or (items and all(local_day(p["timestamp"])<START.date() for p in items)):break
        cursor=data.get("paging",{}).get("cursors",{}).get("after")
        if not cursor or cursor in cursors:raise ValueError("Incomplete Instagram pagination")
        cursors.add(cursor);q["after"]=cursor
    else:raise ValueError("Instagram pagination limit")
    result=metrics("instagram",followers,rows,"Insights permission unavailable")
    result["shares_30d"]=None
    result.update(reels_today=sum(r["day"]==DAY for r in reels),reels_7d=sum(r["day"]>=DAY-dt.timedelta(days=6) for r in reels),reels_30d=len(reels),reels_likes_30d=total(reels,"likes"),reels_comments_30d=total(reels,"comments"))
    return result

def youtube():
    from youtube_first_short import token,get,CHANNEL
    t=token()
    items=get(t,"channels",{"part":"contentDetails,statistics","mine":"true"}).get("items",[])
    if len(items)!=1 or items[0]["id"]!=CHANNEL:raise ValueError("Wrong YouTube channel")
    c=items[0];stats=c.get("statistics",{})
    def number(x):
        return num(int(x)) if isinstance(x,str) and x.isdigit() else num(x)
    playlist=c["contentDetails"]["relatedPlaylists"]["uploads"]
    ids=[];seen=set();cursor=None;cursors=set()
    for _ in range(10):
        q={"part":"snippet,contentDetails","playlistId":playlist,"maxResults":50}
        if cursor:q["pageToken"]=cursor
        data=get(t,"playlistItems",q)
        items=data.get("items")
        if not isinstance(items,list):raise ValueError("Invalid uploads playlist")
        for p in items:
            vid=p["contentDetails"]["videoId"]
            if vid not in seen and local_day(p["snippet"]["publishedAt"])>=START.date():
                seen.add(vid);ids.append(vid)
        if not data.get("nextPageToken") or (items and all(local_day(p["snippet"]["publishedAt"])<START.date() for p in items)):break
        cursor=data["nextPageToken"]
        if cursor in cursors:raise ValueError("Incomplete YouTube pagination")
        cursors.add(cursor)
    else:raise ValueError("YouTube pagination limit")
    rows=[]
    for i in range(0,len(ids),50):
        videos=get(t,"videos",{"part":"snippet,statistics,status","id":",".join(ids[i:i+50])}).get("items",[])
        for v in videos:
            sn=v["snippet"];st=v.get("statistics",{})
            if sn["channelId"]!=CHANNEL or v["status"]["privacyStatus"]!="public":continue
            digest=re.search(r"(?m)^GoodWorld daily digest: (\d{4}-\d{2}-\d{2})$",sn.get("description",""))
            slug="news-digest-"+digest[1] if digest else story_slug(sn.get("description",""))
            if not slug and v["id"]=="RaAGfKNf-Tg":slug="news-b31811babe1e45b7bf5f3a295dec6854"
            if not slug:continue
            day=local_day(sn["publishedAt"])
            if not START.date()<=day<=DAY:continue
            rows.append(dict(video_id=v["id"],day=day,slug=slug,title=sn["title"][:250],likes=number(st.get("likeCount")),comments=number(st.get("commentCount")),shares=None,views=number(st.get("viewCount"))))
    result=metrics("youtube",number(stats.get("subscriberCount")),rows,"Shares unavailable")
    # Full cohort, not just the five winners. No private viewer information.
    result["cohort"]=[dict(video_id=r["video_id"],slug=r["slug"],day=r["day"].isoformat(),views=r["views"],likes=r["likes"],comments=r["comments"]) for r in rows]
    result.update(views_30d=total(rows,"views"),channel_views_total=number(stats.get("viewCount")),channel_videos_total=number(stats.get("videoCount")))
    digests=[r for r in rows if r["slug"].startswith("news-digest-")]
    result["digest_30d"]={"posts":len(digests),"views":total(digests,"views"),"likes":total(digests,"likes")}
    return result

def pinterest():
    url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    url+=("&" if "?" in url else "?")+u.urlencode({"audience":"https://www.goodworld.news/pinterest-token"})
    oidc=json.loads(request(url,token=os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"])[0])["value"]
    out=json.loads(request("https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-pinterest-token",payload={"action":"metrics"},token=oidc)[0])
    if out.get("ok") is not True:raise ValueError("Pinterest metrics not confirmed")
    # The server excludes known Sandbox board and pin IDs. Trial totals are not evidence of public visibility.
    return dict(channel="pinterest",state="partial",error_code="Trial access",followers=num(out.get("followers")),boards_total=num(out.get("boards_total")),pins_total=num(out.get("pins_total")),monthly_views=num(out.get("monthly_views")),oauth_expires_at=num(out.get("expires_at",0)//1000),top=[])

def safe_error(exc):
    if isinstance(exc,HTTPFailure):return "HTTP "+str(exc.status)
    if isinstance(exc,RuntimeError) and re.fullmatch(r"Meta HTTP \d+; code \d+; subcode \d+",str(exc)):return str(exc)
    if isinstance(exc,ValueError) and re.fullmatch(r"[A-Za-z0-9 ]{1,100}",str(exc)):return str(exc)
    return type(exc).__name__

def workflow(channel):
    url="https://api.github.com/repos/goodworldnews/goodworld/actions/workflows/goodworld-"+("reels" if channel=="youtube" else channel)+".yml/runs?event=schedule&per_page=1"
    try:
        data=json.loads(request(url,token=os.environ["GITHUB_TOKEN"])[0])
        r=data["workflow_runs"][0]
        return dict(workflow_status=r.get("conclusion") or r.get("status"),workflow_run_id=r.get("id"),workflow_at=r.get("updated_at"))
    except Exception:return dict(workflow_status=None)

def main():
    channels=[]
    scope=os.environ.get("GOODWORLD_METRICS_CHANNEL","all")
    if scope not in ("all","youtube"):raise ValueError("Invalid metrics scope")
    collectors=[("bluesky",bluesky),("facebook",facebook),("threads",threads),("instagram",lambda:dict(channel="instagram",state="partial",error_code="Instagram metrics disabled by owner; publishing only")),("youtube",youtube),("pinterest",pinterest)]
    for channel,fn in collectors:
        if scope=="youtube" and channel!="youtube":continue
        try:result=fn()
        except Exception as exc:result=dict(channel=channel,state="error",error_code=safe_error(exc))
        if channel=="pinterest":
            # Historical verified test on 2026-12-08; no repeated sandbox writes.
            result.update(sandbox_verified=True,sandbox_run_id=47963139900)
        else:
            result.update(workflow(channel))
        channels.append(result)
    # Use a short-lived GitHub OIDC token, never persist or print credentials.
    url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    url+=("&" if "?" in url else "?")+u.urlencode({"audience":AUDIENCE})
    oidc=json.loads(request(url,token=os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"])[0])["value"]
    out=json.loads(request(ENDPOINT,payload={"channels":channels},token=oidc)[0])
    if not out.get("ok"):raise RuntimeError("Promotion snapshot not acknowledged")
    print("Private promotion snapshot saved:",", ".join(x["channel"]+"="+x["state"] for x in channels))

if __name__=="__main__":
    try: main()
    except Exception as exc:
        print("Promotion sync failed:",safe_error(exc))
        raise SystemExit(1)

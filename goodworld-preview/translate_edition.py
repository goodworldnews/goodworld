#!/usr/bin/env python3
"""Translate only the private, verified edition manifest using existing offline models.
Never print source text, tokens or translations; never publish an artifact.
"""
import json, os, sys, time, urllib.request, urllib.parse
from translate_news import TARGETS, TARGETS_PRIORITY, ensure_translation, trans
from translate_priority_models import engine_for, validate

ENDPOINT="https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-edition-translations"
AUDIENCE="https://www.goodworld.news/edition-translations"

def call(payload):
    url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    url+=("&" if "?" in url else "?")+urllib.parse.urlencode({"audience":AUDIENCE})
    request=urllib.request.Request(url,headers={"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
    with urllib.request.urlopen(request,timeout=30) as resp:
        token=json.load(resp)["value"]
    request=urllib.request.Request(ENDPOINT,data=json.dumps(payload).encode("utf-8"),headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},method="POST")
    with urllib.request.urlopen(request,timeout=45) as resp:
        return json.load(resp)

def get_pending(language):
    data=call({"action":"list","language":language})
    if not isinstance(data.get("rows"),list) or not 0<=data.get("source_count",-1)<=10:
        raise RuntimeError("Invalid edition response")
    if data["source_count"]!=10:
        raise RuntimeError("Edition is incomplete")
    return data

def run(language):
    data=get_pending(language)
    if not data["rows"]:
        print(language+": no missing translations",flush=True)
        return
    model=ensure_translation(language)
    saved=failed=0
    start=time.monotonic()
    for row in data["rows"]:
        if time.monotonic()-start>=2700:
            failed+=1
            break
        try:
            values={k:validate(language,row[k],trans(model,row[k])) for k in ("title","summary","body")}
            # Structural guards do not certify meaning or fluency.
            if len(values["body"])<max(80,int(len(row["body"])*0.18)):
                raise ValueError("Body too short")
            if any(values[k].strip().casefold()==row[k].strip().casefold() for k in values):
                raise ValueError("Untranslated field")
            result=call({"action":"save","language":language,"date":data["date"],"id":row["candidate_id"],"fingerprint":row["source_fingerprint"],"engine":engine_for(language),**values})
            if result.get("saved") is not True:
                raise RuntimeError("Save not confirmed")
            saved+=1
            print(language+": saved "+str(saved),flush=True)
        except Exception as exc:
            failed+=1
            print(language+": rejected or failed ("+type(exc).__name__+")",flush=True)
    remaining=len(get_pending(language)["rows"])
    print(language+": remaining "+str(remaining),flush=True)
    if failed or remaining:
        raise RuntimeError("Partial edition translation")

def main():
    if sys.argv[1:]==["--plan"]:
        try:
            data=call({"action":"plan"})
            languages=data.get("languages")
            if not isinstance(languages,list) or len(set(languages))!=len(languages) or any(x not in TARGETS for x in languages):
                raise RuntimeError("Invalid language plan")
            if data.get("ready") is not True or data.get("source_count")!=10:
                raise RuntimeError("Edition is incomplete")
            print(json.dumps(languages,separators=(",",":")))
            return 0
        except Exception as exc:
            print("Edition plan failed: "+type(exc).__name__,file=sys.stderr)
            return 1
    if len(sys.argv)!=3 or sys.argv[1] not in ("--needs-work","--translate") or sys.argv[2] not in TARGETS:
        return 2
    try:
        if sys.argv[1]=="--needs-work":
            print("true" if get_pending(sys.argv[2])["rows"] else "false")
        else:
            run(sys.argv[2])
        return 0
    except Exception as exc:
        print("Edition translation failed: "+type(exc).__name__,file=sys.stderr)
        return 1
if __name__=="__main__":
    sys.exit(main())

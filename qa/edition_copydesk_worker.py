"""Private, read-only access to articles. Can submit separate suggestions only.
Never log inputs, predictions, authentication data, or response bodies.
"""
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError, URLError

from edition_copydesk import Editor, Invalid, LANGUAGES, FIELDS, check
from offline_model_benchmark import get_model

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"goodworld-preview"))
from translate_edition import checked_output, TranslationValidationError, TARGETS

ENDPOINT="https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-edition-copydesk"
AUDIENCE="https://www.goodworld.news/edition-copydesk"
MODEL="qwen3-4b"
SCRIPTS = {
    "ru":r"[а-яё]","uk":r"[а-яіїєґ]","be":r"[а-яіўё]","bg":r"[а-я]","mk":r"[а-яѓќј]",
    "el":r"[\u0370-\u03ff]","ar":r"[\u0600-\u06ff]","ur":r"[\u0600-\u06ff]",
    "hi":r"[\u0900-\u097f]","bn":r"[\u0980-\u09ff]","ka":r"[\u10a0-\u10ff]",
    "hy":r"[\u0530-\u058f]","zh":r"[\u3400-\u9fff]","ja":r"[\u3040-\u30ff]",
    "ko":r"[\uac00-\ud7af]",
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


OPEN=urllib.request.build_opener(NoRedirect)
def invoke(slot,action,**kw):
    for attempt in range(3):
        try:
            url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
            url+=("&" if "?" in url else "?")+urllib.parse.urlencode({"audience":AUDIENCE})
            request=urllib.request.Request(url,headers={"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
            with OPEN.open(request,timeout=25) as response:
                token=json.load(response)["value"]
            packet=json.dumps(dict(action=action,slot=slot,**kw),ensure_ascii=False).encode()
            request=urllib.request.Request(ENDPOINT,data=packet,method="POST",
                headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
            with OPEN.open(request,timeout=35) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code not in (408,429,500,502,503,504) or attempt==2:
                raise RuntimeError("Copydesk HTTP "+str(exc.code)) from None
        except (URLError,TimeoutError,ConnectionError):
            if attempt==2:
                raise RuntimeError("Copydesk connection failed") from None
        time.sleep(3*(attempt+1))


def plan():
    data=invoke(0,"plan")
    n=data["remaining"]
    day=data.get("day","")
    if type(n)!=int or not 0<=n<=480 or (n>0 and not re.fullmatch(r"\d{4}-\d\d-\d\d",day)):
        raise RuntimeError("Invalid plan")
    initial=os.environ["GITHUB_EVENT_NAME"]=="push"
    slots=min(8 if initial else 12,n)
    size=0 if not n else min(3 if initial else 42,math.ceil(n/slots))
    with open(os.environ["GITHUB_OUTPUT"],"a") as out:
        print("slots="+json.dumps(list(range(1,slots+1))),file=out)
        print("day="+day,file=out)
        print("size="+str(size),file=out)
    print("GW_DESK",json.dumps(dict(remaining=n,workers=slots,limit_per_worker=size)),flush=True)


def verify(lang,source,proposal):
    try:
        check(source,proposal)
        for f in FIELDS:
            checked_output(lang,source[f],proposal[f])
        if lang in SCRIPTS and len(re.findall(SCRIPTS[lang],proposal["body"],re.I)) < .12*len(proposal["body"]):
            raise Invalid("script")
        if lang not in SCRIPTS and lang!="sr":
            letters=[x for x in proposal["body"] if x.isalpha()]
            if len(letters)<20 or sum("a"<=x.lower()<="z" for x in letters)<.35*len(letters):
                raise Invalid("script")
        if any(len(proposal[k])<n or len(proposal[k])>m for k,n,m in zip(FIELDS,(3,10,80),(1000,3000,50000))):
            raise Invalid("length")
        if len(proposal["body"])<.18*len(source["body"]):
            raise Invalid("length")
        return "ok"
    except TranslationValidationError:
        return "language_or_year"
    except Invalid as exc:
        return str(exc)


def prepare(editor,record):
    lang=record["lang"]
    source=dict(zip(FIELDS,record["original"],strict=True))
    raw=dict(zip(FIELDS,record["draft"],strict=True))
    details={"model":MODEL,"draft":verify(lang,source,raw)}
    if lang not in LANGUAGES:
        raise Invalid("language")
    try:
        result=editor.translate(lang,source)
        reason=verify(lang,source,result)
        if reason!="ok":
            raise Invalid(reason)
        assessment=editor.audit(lang,source,result)
        details.update(assessment)
        if any(v!="yes" for v in assessment.values()):
            raise Invalid("comparison")
        details["reason"]="ok"
        return dict(state="alternative",result=[result[f] for f in FIELDS],details=details)
    except Invalid as exc:
        details["reason"]=str(exc)
        return dict(state="flagged",details=details)


def work(slot,day,size):
    if not 1<=slot<=12 or not 1<=size<=42 or not re.fullmatch(r"\d{4}-\d\d-\d\d",day):
        raise RuntimeError("Invalid worker parameters")
    started=time.monotonic()
    editor=Editor(get_model(MODEL))
    counts=Counter()
    for _ in range(size):
        if time.monotonic()-started>100*60:
            break
        item=invoke(slot,"take",day=day)
        if not item["available"]:
            break
        before=time.monotonic()
        try:
            payload=prepare(editor,item)
        except Exception:
            payload={"state":"error","details":{"reason":"inference","model":MODEL}}
        payload["details"]["seconds"]=round(time.monotonic()-before)
        accepted=invoke(slot,"finish",ticket=item["ticket"],**payload)
        if accepted.get("saved") is not True:
            raise RuntimeError("No matching claim")
        counts[accepted["state"]]+=1
        print("GW_DESK",json.dumps(counts),flush=True)
        if counts["error"]>=2:
            raise RuntimeError("Stopped after two local inference errors")
    if counts["error"]:
        raise RuntimeError("Inference failure recorded for one bounded retry")


def selftest():
    from offline_model_benchmark import CASES
    assert len(set(LANGUAGES))==48 and set(LANGUAGES)==set(TARGETS)
    source=CASES[0][1]
    good=dict(title="Die Studie dauerte 52 Wochen",
        summary="Studie meldet 36 % weniger Symptome gegenüber Placebo, keine Heilung.",
        body="An der 52 Wochen dauernden Studie nahmen 240 Erwachsene teil. Forscher berichteten über 36 % weniger Symptome als unter Placebo. Die Behandlung heilt Herzkrankheiten nicht.\n\nDie Forscher hielten eine längere Nachbeobachtung für nötig, um die Sicherheit zu beurteilen. Kinder waren nicht an der Studie beteiligt.")
    raw=dict(lang="de",original=[source[f] for f in FIELDS],draft=[CASES[0][2][f] for f in FIELDS])
    class Mock:
        candidate=good
        accuracy="yes"
        def translate(self,*_):
            return self.candidate.copy()
        def audit(self,*_):
            return dict(accuracy=self.accuracy,completeness="yes",fluency="yes")
    model=Mock()
    assert prepare(model,raw)["state"]=="alternative"
    model.accuracy="unsure"
    rejected=prepare(model,raw)
    assert rejected["state"]=="flagged" and "result" not in rejected
    model.accuracy="yes"
    for bad in (source,dict(good,title=good["title"].replace("52","25")),
                dict(good,body=good["body"].split("\n\n")[0]),
                dict(good,body=good["body"]+"<h1>"),dict(good,body=good["body"]+" "+source["body"])):
        model.candidate=bad
        rejected=prepare(model,raw)
        assert rejected["state"]=="flagged" and "result" not in rejected
    print("PASS 48 configured languages, controls, numbers, paragraph loss, markup, English, uncertainty")


if __name__=="__main__":
    if sys.argv[1:]==["--test"]:
        selftest()
    elif sys.argv[1:]==["--plan"]:
        plan()
    elif sys.argv[1:]==["--work"]:
        work(int(os.environ["SLOT"]),os.environ["DAY"],int(os.environ["LIMIT"]))
    else:
        raise SystemExit(2)

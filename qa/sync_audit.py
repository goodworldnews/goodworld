import json, os, pathlib, urllib.parse, urllib.request
def main():
    report=pathlib.Path("qa-results/report.json")
    data=json.loads(report.read_text()) if report.exists() else {"checks":[],"profiles":[],"deployment":None}
    data["outcome"]=os.environ.get("AUDIT_OUTCOME","skipped")
    url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    url+=("&" if "?" in url else "?")+urllib.parse.urlencode({"audience":"https://www.goodworld.news/browser-audit-sync"})
    req=urllib.request.Request(url,headers={"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
    with urllib.request.urlopen(req,timeout=20) as r: token=json.load(r)["value"]
    req=urllib.request.Request("https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-browser-audit-sync",data=json.dumps(data).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+token},method="POST")
    with urllib.request.urlopen(req,timeout=25) as r: result=json.load(r)
    if result.get("ok") is not True: raise RuntimeError("Browser report was not acknowledged")
    print("Private browser audit synced")
if __name__=="__main__":
    try: main()
    except Exception as e:
        print("Browser audit sync failed:",type(e).__name__)
        raise SystemExit(1)

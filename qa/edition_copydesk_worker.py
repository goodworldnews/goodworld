"""Signal an in-database translation audit. Articles and counts stay private."""
import json
import os
import time
import urllib.parse
import urllib.request
from urllib.error import HTTPError, URLError

ENDPOINT="https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-edition-copydesk"
AUDIENCE="https://www.goodworld.news/edition-copydesk"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def scan():
    op=urllib.request.build_opener(NoRedirect)
    url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    url+=("&" if "?" in url else "?")+urllib.parse.urlencode({"audience":AUDIENCE})
    for attempt in range(3):
        try:
            request=urllib.request.Request(url,headers={"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
            with op.open(request,timeout=20) as response:
                token=json.load(response)["value"]
            request=urllib.request.Request(ENDPOINT,data=b'{"action":"scan"}',method="POST",
                headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
            with op.open(request,timeout=35) as response:
                status=json.load(response)["status"]
            if status not in ("waiting","stored"):
                raise RuntimeError("Unexpected audit result")
            print("Private translation preflight:",status)
            return
        except HTTPError as exc:
            if exc.code not in (408,429,500,502,503,504) or attempt==2:
                raise RuntimeError("Copydesk HTTP "+str(exc.code)) from None
        except (URLError,TimeoutError,ConnectionError):
            if attempt==2:
                raise RuntimeError("Copydesk connection failed") from None
        time.sleep(3*(attempt+1))


if __name__=="__main__":
    scan()

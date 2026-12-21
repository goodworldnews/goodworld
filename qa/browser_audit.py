"""Read-only production browser smoke tests. No real accounts, likes or feedback."""
import datetime as dt
import json
import re
import os
import pathlib
import time
import urllib.parse
import urllib.request
import urllib.error
from playwright.sync_api import sync_playwright, expect, Error as PlaywrightError

SITE = "https://www.goodworld.news"
OUT = pathlib.Path("qa-results")
OUT.mkdir(exist_ok=True)
REPORT = {"checks": [], "profiles": [], "deployment": None}
BACKEND = "jdmpmrhyjitmjyjuhtds.supabase.co"
READ_RPC = {"get_goodworld_feed", "get_goodworld_original_publication_date", "is_goodworld_editor"}

def is_commit(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{40}", value) is not None

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def commit_relation(expected, actual):
    if expected == actual:
        return "exact"
    if not is_commit(expected) or not is_commit(actual):
        return "invalid"
    # A subsequent build may supersede the requested commit. Only accept it
    # after GitHub confirms the requested commit is in its ancestry.
    url = ("https://api.github.com/repos/goodworldnews/goodworld/compare/"
           + expected + "..." + actual + "?per_page=1")
    headers = {"Accept":"application/vnd.github+json",
               "User-Agent":"GoodWorldProductionAudit/1.0",
               "X-GitHub-Api-Version":"2022-11-28"}
    token = os.environ.get("GW_AUDIT_GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, headers=headers)
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(req, timeout=15) as response:
        comparison = json.load(response)
    if (comparison.get("status") == "ahead"
            and comparison.get("merge_base_commit", {}).get("sha") == expected):
        return "descendant"
    return "not_confirmed"

def read_build_info(page):
    # Use the same real browser engine as the production smoke tests.
    # No challenge bypass or relaxed TLS verification.
    url = SITE + "/build-info.json?qa=" + str(time.time_ns())
    response = page.goto(url, wait_until="domcontentloaded", timeout=20000)
    if not response:
        raise ValueError("No build-info HTTP response")
    if response.status != 200:
        raise ValueError(f"build-info HTTP {response.status}")
    parsed = urllib.parse.urlsplit(response.url)
    if parsed.scheme != "https" or parsed.netloc != "www.goodworld.news" or parsed.path != "/build-info.json":
        raise ValueError("Unexpected build-info redirect")
    content_type = response.headers.get("content-type", "").lower()
    if "json" not in content_type:
        raise ValueError("build-info did not return JSON")
    raw = response.body()
    if len(raw) > 16384:
        raise ValueError("Oversized build-info response")
    info = json.loads(raw)
    if not isinstance(info, dict) or not is_commit(info.get("commit")):
        raise ValueError("Missing or invalid deployed commit SHA")
    built_at = info.get("built_at")
    if not isinstance(built_at, str):
        raise ValueError("Missing build timestamp")
    parsed_date = dt.datetime.fromisoformat(built_at.replace("Z", "+00:00"))
    if parsed_date.tzinfo is None or parsed_date > dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=5):
        raise ValueError("Invalid build timestamp")
    return {"commit":info["commit"],"built_at":built_at}

def deployed(browser):
    expected = os.environ.get("EXPECTED_COMMIT", "").strip()
    if expected and not is_commit(expected):
        raise ValueError("Invalid expected commit SHA")
    # Workers Builds routinely takes longer than the old four-minute poll.
    deadline = time.monotonic() + (720 if expected else 120)
    context = browser.new_context(extra_http_headers={"Cache-Control":"no-cache","Pragma":"no-cache"})
    init(context)
    page = context.new_page()
    last_error = "No build-info response"
    relations = {}
    try:
        while True:
            try:
                info = read_build_info(page)
                actual = info["commit"]
                relation = "current_production"
                if expected:
                    if actual not in relations:
                        relations[actual] = commit_relation(expected, actual)
                    relation = relations[actual]
                if not expected or relation in ("exact","descendant"):
                    REPORT["deployment"] = {**info, "expected_commit":expected or None,
                                            "verification":relation}
                    print("Verified deployed commit",actual,"relation",relation,
                          "built at",info["built_at"],flush=True)
                    return
                last_error = "Expected commit "+expected[:12]+"; live "+actual[:12]+" ("+relation+")"
            except urllib.error.HTTPError as error:
                last_error = "GitHub compare HTTP "+str(error.code)
            except ValueError as error:
                last_error = str(error)[:200] if not isinstance(error,json.JSONDecodeError) else "Invalid build-info JSON"
            except (OSError, PlaywrightError) as error:
                last_error = type(error).__name__+": production metadata request failed"
            print("Deployment verification pending:",last_error,flush=True)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                REPORT["deployment_error"] = last_error
                raise AssertionError("Expected deployment not confirmed: "+last_error)
            time.sleep(min(15,remaining))
    finally:
        context.close()

def check(label, fn):
    try:
        fn()
        REPORT["checks"].append({"name": label, "passed": True})
        print("PASS", label, flush=True)
    except Exception as e:
        REPORT["checks"].append({"name": label, "passed": False, "error": str(e)[:800]})
        print("FAIL", label, str(e)[:800], flush=True)

def init(context):
    context.add_init_script("""(() => {
      try { localStorage.setItem('gw_analytics_consent_v1','declined'); } catch(e) {}
      window.__gwQaShare = null;
      Object.defineProperty(navigator,'share',{configurable:true,value:async data=>{window.__gwQaShare=data}});
      window.__gwQaPerf={lcp:null,cls:0};
      try {new PerformanceObserver(l=>{for(const e of l.getEntries())window.__gwQaPerf.lcp=e.startTime}).observe({type:'largest-contentful-paint',buffered:true})} catch(e){}
      try {new PerformanceObserver(l=>{for(const e of l.getEntries())if(!e.hadRecentInput)window.__gwQaPerf.cls+=e.value}).observe({type:'layout-shift',buffered:true})} catch(e){}
    })()""")
    def protect(route):
        req = route.request
        url = urllib.parse.urlsplit(req.url)
        if url.hostname == BACKEND and req.method not in ("GET", "HEAD", "OPTIONS"):
            if req.method == "POST" and url.path.startswith("/rest/v1/rpc/") and url.path.rsplit("/", 1)[-1] in READ_RPC:
                return route.continue_()
            return route.abort()
        if url.hostname and (url.hostname.endswith("google-analytics.com") or url.hostname.endswith("googletagmanager.com")):
            return route.abort()
        route.continue_()
    context.route("**/*", protect)

def go(page, path):
    response = page.goto(SITE + path, wait_until="domcontentloaded", timeout=45000)
    assert response and response.status == 200, f"HTTP error: {path}"
    return response

def width_ok(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"), "Horizontal document overflow"
    assert page.evaluate("""() => [...document.querySelectorAll('.header-inner,.header-controls,.stories-grid')].every(e=>e.getBoundingClientRect().right<=innerWidth+2 && e.getBoundingClientRect().left>=-2)"""), "Header or feed extends outside viewport"

def ready(page):
    expect(page.locator("#feed .story").first).to_be_visible(timeout=25000)
    expect(page.locator("#languageSelect option").first).to_be_attached(timeout=20000)
    page.wait_for_function("""() => window.GW_I18N?.isReady?.() && document.querySelectorAll('#feed .story').length>0""", timeout=25000)

def profile(browser, name, viewport, locale, path, mobile=False, touch=False, interactions=False):
    context = browser.new_context(viewport=viewport, locale=locale, timezone_id="Europe/Bratislava", is_mobile=mobile, has_touch=touch)
    init(context)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)[:400]))
    def homepage():
        go(page, path)
        ready(page)
        expected = "ar" if path.startswith("/ar/") else "ru" if path.startswith("/ru/") else "en"
        expect(page.locator("html")).to_have_attribute("lang", expected)
        if expected == "ar": expect(page.locator("html")).to_have_attribute("dir", "rtl")
        page.locator("#feed .story img.photo").first.wait_for(state="visible", timeout=20000)
        page.wait_for_function("""() => {const img=document.querySelector('#feed .story img.photo');return img && img.complete && img.naturalWidth>0}""", timeout=20000)
        page.wait_for_timeout(1000)
        width_ok(page)
        perf = page.evaluate("""() => {const n=performance.getEntriesByType('navigation')[0];return {lcp_ms:window.__gwQaPerf?.lcp,cls:window.__gwQaPerf?.cls,dom_content_loaded_ms:n?.domContentLoadedEventEnd,resources:performance.getEntriesByType('resource').length,known_transfer_bytes:performance.getEntriesByType('resource').reduce((a,r)=>a+(r.transferSize||0),n?.transferSize||0)}}""")
        REPORT["profiles"].append({"name": name, **perf})
        print("LAB", name, json.dumps(perf), flush=True)
        page.screenshot(path=str(OUT / (name+"-home.png")), full_page=False)
    check(name+" homepage, language, image, layout", homepage)
    def menu():
        page.locator("#menuButton").click(timeout=15000)
        expect(page.locator("#menuOverlay")).to_be_visible()
        expect(page.locator("#menuButton")).to_have_attribute("aria-expanded","true")
        expect(page.locator("#menuOverlay a[href='/contact.html']")).to_be_visible()
        width_ok(page)
        page.screenshot(path=str(OUT / (name+"-menu.png")), full_page=False)
        page.locator("#menuClose").click()
        expect(page.locator("#menuOverlay")).to_be_hidden()
    check(name+" menu", menu)
    if interactions:
        def tabs():
            for value in ("top","new"):
                with page.expect_response(lambda r: "/rpc/get_goodworld_feed" in r.url and r.request.method=="POST", timeout=20000) as event:
                    page.locator('[data-tab="'+value+'"]').click()
                assert event.value.ok, "Feed RPC failed"
                expect(page.locator('[data-tab="'+value+'"]')).to_have_attribute("aria-pressed","true")
            expect(page.locator("#feed .story").first).to_be_visible(timeout=20000)
        check(name+" Latest and Top RPC", tabs)
        def language():
            page.locator("#languageSelect").select_option("ru")
            page.wait_for_url("**/ru/", timeout=30000)
            ready(page)
            expect(page.locator("html")).to_have_attribute("lang","ru")
            width_ok(page)
        check(name+" switch to Russian",language)
        def article():
            go(page,"/?lang=en")
            ready(page)
            href=page.locator("#feed .story .story-title a").first.get_attribute("href")
            assert href and "/stories/" in href, "Expected editorial article URL"
            go(page,urllib.parse.urlsplit(urllib.parse.urljoin(SITE,href)).path)
            expect(page.locator("article h1").first).to_be_visible()
            canonical=page.locator("link[rel=canonical]").get_attribute("href")
            assert canonical and canonical.startswith(SITE+"/stories/")
            share=page.locator("[data-article-share]")
            expect(share).to_be_visible()
            share.click()
            page.wait_for_function("window.__gwQaShare && window.__gwQaShare.url")
            shared=urllib.parse.urlsplit(page.evaluate("window.__gwQaShare.url"))
            assert shared.netloc=="www.goodworld.news" and shared.path==urllib.parse.urlsplit(canonical).path
            assert urllib.parse.parse_qs(shared.query).get("utm_medium")==["share"]
            expect(page.locator("[data-article-like]")).to_be_visible()
            width_ok(page)
            page.screenshot(path=str(OUT / (name+"-article.png")), full_page=False)
        check(name+" article and simulated native share",article)
        def contact():
            go(page,"/contact.html")
            expect(page.locator("#goodworldFeedbackForm")).to_be_visible()
            expect(page.locator("#feedbackMessage")).to_be_editable()
            expect(page.locator("#feedbackSubmit")).to_be_visible()
            width_ok(page)
        check(name+" contact form UI (no submission)",contact)
    check(name+" no uncaught JavaScript errors",lambda: (_ for _ in ()).throw(AssertionError("; ".join(errors))) if errors else None)
    context.close()

def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            deployed(browser)
            profile(browser,"desktop-chromium",{"width":1366,"height":768},"en-US","/?lang=en",interactions=True)
            profile(browser,"mobile-chromium-320",{"width":320,"height":700},"en-US","/?lang=en",mobile=True,touch=True)
        finally: browser.close()
        browser = pw.webkit.launch()
        try:
            profile(browser,"mobile-webkit-ru",{"width":390,"height":844},"ru-RU","/ru/",mobile=True,touch=True)
            profile(browser,"mobile-webkit-ar",{"width":390,"height":844},"ar","/ar/",mobile=True,touch=True)
        finally: browser.close()

if __name__ == "__main__":
    try:
        main()
    finally:
        (OUT/"report.json").write_text(json.dumps(REPORT,ensure_ascii=False,indent=2),encoding="utf-8")
    if any(not c["passed"] for c in REPORT["checks"]) or not REPORT["checks"]:
        raise SystemExit(1)

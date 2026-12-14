from unittest import TestCase,main
from unittest.mock import patch, mock_open, Mock
import datetime as dt, json, os, tempfile, pathlib
import facebook_publish as fb
class Clock(dt.datetime):
    @classmethod
    def now(cls,tz=None):
        return cls(2026,12,15,12,45,tzinfo=fb.TZ)
day=Clock.now()
s=[{"url":fb.SITE+"/stories/news-test-"+str(i)+".html","slug":"news-test-"+str(i),"category":"cat"+str(i)} for i in [1,2]]
def card(x):
    return {"uri":x["url"]+"?utm_source=bluesky","title":"Test","description":"Example"},True
def make_record(i,hh="12",a="3",run="5"):
    return ("20261215"+hh,fb.story_key(s[i]["url"]),a,run)
class Tests(TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        for obj in [patch.dict(os.environ,FACEBOOK_PAGE_ACCESS_TOKEN="dummy",GITHUB_RUN_ID="5",GW_FB_RECEIPT="3",GITHUB_EVENT_NAME="schedule",GITHUB_REF="refs/heads/main",GITHUB_RUN_ATTEMPT="1",RUNNER_TEMP=self.temp.name,GITHUB_OUTPUT=self.temp.name+"/output"),patch.object(fb.dt,"datetime",Clock),patch.object(fb,"stories_from_feed",return_value=s),patch.object(fb,"request",return_value=(b"feed",None)),patch.object(fb,"make_card",side_effect=card),patch.object(fb.time,"sleep")]:
            obj.start()
            self.addCleanup(obj.stop)
        self.writes=[]
        self.posts=[]
        self.receipts=[]
        def graph(path,token,params=None,post=False):
            if post:
                self.writes.append(params)
                return {"id":fb.PAGE+"_56"}
            if path=="me":return {"id":fb.PAGE,"name":"GoodWorld"}
            if path.endswith("/published_posts"):return {"data":self.posts}
            if path==fb.PAGE+"_56":return {"id":path,"is_published":True,"message":self.writes[0]["message"]}
            raise AssertionError(path)
        for p in [patch.object(fb,"graph",side_effect=graph),patch.object(fb,"reservations",side_effect=lambda n:self.receipts)]:
            p.start()
            self.addCleanup(p.stop)
    def test_check(self):
        fb.main("check")
        self.assertFalse(self.writes)
        self.assertFalse(os.path.exists(os.environ["GITHUB_OUTPUT"]))
    def test_plan_and_reserve(self):
        fb.main("plan")
        self.assertFalse(self.writes)
        self.assertEqual(pathlib.Path(os.environ["GITHUB_OUTPUT"]).read_text(),"marker=gw-fb-v1-2026121512-"+fb.story_key(s[0]["url"])+"\n")
        self.receipts=[make_record(0)]
        fb.main("publish")
        self.assertEqual(len(self.writes),1)
        self.assertIn("utm_source=facebook", self.writes[0]["link"])
    def test_missing_wrong_run_expired_denies(self):
        for records in [[],[make_record(1,run="8")],[make_record(1,hh="11")],[make_record(1,a="55")]]:
            self.receipts=records
            self.assertRaises(ValueError,fb.main,"publish")
        self.assertFalse(self.writes)
    def test_previous_hour_unconfirmed(self):
        self.assertEqual(fb.permitted_stories(s,[],[make_record(0,hh="11")],day),[s[1]])
    def test_same_hour_blocked(self):
        self.receipts=[make_record(0,a="5"),make_record(1)]
        fb.main("publish")
        self.assertFalse(self.writes)
    def test_utm_dedup(self):
        self.posts=[{"message":"hi "+s[0]["url"]+"?utm_source=other","created_time":day.replace(hour=10).isoformat()}]
        self.receipts=[make_record(0)]
        fb.main("publish")
        self.assertFalse(self.writes)
    def test_hourly(self):
        self.posts=[{"message":"other","created_time":day.isoformat()}]
        self.receipts=[make_record(0)]
        fb.main("publish")
        self.assertFalse(self.writes)
    def test_rights(self):
        fb.make_card.side_effect=lambda x: (card(x)[0],False)
        self.receipts=[make_record(0)]
        self.assertRaises(ValueError,fb.main,"publish")
        self.assertFalse(self.writes)
    def test_rerun(self):
        os.environ["GITHUB_RUN_ATTEMPT"]="2"
        self.receipts=[make_record(0)]
        self.assertRaises(ValueError,fb.main,"publish")
        self.assertFalse(self.writes)
    def test_push_cannot_send(self):
        os.environ["GITHUB_EVENT_NAME"]="push"
        self.receipts=[make_record(0)]
        self.assertRaises(ValueError,fb.main,"publish")
        self.assertFalse(self.writes)
    def test_pending_never_create_twice(self):
        before=fb.graph.side_effect
        def fail(path,*args,**kwargs):
            if path.endswith("_56"):return {"is_published":False}
            return before(path,*args,**kwargs)
        fb.graph.side_effect=fail
        self.receipts=[make_record(0)]
        self.assertRaises(ValueError,fb.main,"publish")
        self.assertEqual(len(self.writes),1)
    def test_other_page(self):
        fb.graph.side_effect=lambda *a,**kw:{"name":"Other","id":"0"}
        self.assertRaises(ValueError,fb.main,"plan")
        self.assertFalse(self.writes)
class Metadata(TestCase):
    def test_no_other_tokens(self):
        r={"total_count":1,"artifacts":[{"id":3,"name":"gw-fb-v1-2026121512-"+fb.story_key(s[0]["url"]),"workflow_run":{"id":5}}]}
        with patch.object(fb,"request",return_value=(json.dumps(r).encode(),None)) as read:
            self.assertEqual(fb.reservations(day),[make_record(0)])
            read.assert_called_once_with(fb.ARTIFACTS+"?per_page=100&page=1")
    def test_no_partial_data(self):
        with patch.object(fb,"request",return_value=(b'{"total_count":100,"artifacts":[]}',None)):
            self.assertRaises(ValueError,fb.reservations,day)
if __name__=="__main__":main()

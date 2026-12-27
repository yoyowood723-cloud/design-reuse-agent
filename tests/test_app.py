import base64, json, tempfile, threading, unittest, urllib.request, urllib.error
from pathlib import Path
from app import Store,make_server
PNG="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jW3sAAAAASUVORK5CYII="
PAY={"title":"批量任务","description":"批量审批步骤与流程","context":"多人协作","limitations":"不适用单人","evidence":PNG}
REVIEW={"decision":"approved","note":"合成测试审核","category":"交互流程","tags":"流程"}
class Tests(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"test.sqlite";self.s=Store(self.path)
 def tearDown(self):self.tmp.cleanup()
 def test_capture(self):self.assertEqual(self.s.capture(PAY)["category"],"交互流程")
 def test_missing_title(self):
    with self.assertRaises(ValueError): self.s.capture(dict(PAY,title=""))
 def test_bad_image(self):
    with self.assertRaises(ValueError): self.s.capture(dict(PAY,evidence="data:image/png;base64,AAAA"))
 def test_pending_not_asset(self):
    self.s.capture(PAY); self.assertEqual(self.s.list(status="approved"),[])
 def test_review_gate(self):
    r=self.s.capture(dict(PAY,evidence=""))
    with self.assertRaises(ValueError): self.s.review(r["id"],REVIEW)
 def test_review(self):
    i=self.s.capture(PAY)["id"];self.s.review(i,REVIEW);self.assertEqual(len(self.s.list(status="approved")),1);self.assertEqual(len(self.s.detail(i)["events"]),2)
 def test_duplicate(self):
    i=self.s.capture(PAY)["id"];j=self.s.capture(PAY)["id"];self.s.review(i,REVIEW);self.assertTrue(self.s.detail(j)["similar"][0]["exact"])
    with self.assertRaises(ValueError):self.s.review(j,REVIEW)
 def test_same_evidence_different_solution(self):
    i=self.s.capture(PAY)["id"];j=self.s.capture(dict(PAY,description="另一种表格方案"))["id"];self.assertFalse(self.s.detail(j)["similar"][0]["exact"])
 def test_rejected_kept(self):
    i=self.s.capture(PAY)["id"];self.s.review(i,dict(REVIEW,decision="rejected"));self.assertEqual(self.s.detail(i)["evidence"],PNG)
 def test_reuse_gate(self):
    i=self.s.capture(PAY)["id"]
    with self.assertRaises(ValueError): self.s.reuse(i,{"scenario":"第二场景","outcome":"未知"})
 def test_reuse_and_restart(self):
    i=self.s.capture(PAY)["id"];self.s.review(i,REVIEW);self.s.reuse(i,{"scenario":"第二场景","outcome":"未知"});self.assertEqual(Store(self.path).detail(i)["reuses"][0]["outcome"],"未知")
 def test_search(self):
    i=self.s.capture(PAY)["id"];self.s.review(i,REVIEW);self.assertEqual(self.s.list("审批","approved")[0]["id"],i);self.assertEqual(self.s.list("不相关","approved"),[])
 def test_approved_immutable(self):
    i=self.s.capture(PAY)["id"];self.s.review(i,REVIEW)
    with self.assertRaises(ValueError): self.s.review(i,dict(REVIEW,decision="rejected"))
 def test_ai_requires_consent(self):
    i=self.s.capture(PAY)["id"]
    with self.assertRaises(PermissionError):self.s.ai_suggest(i,{"model":"local","consent":False})
 def test_ai_cloud_name_rejected(self):
    i=self.s.capture(PAY)["id"]
    with self.assertRaises(ValueError):self.s.ai_suggest(i,{"model":"example-cloud","consent":True})
 def test_http(self):
    serv=make_server(self.s,0);thread=threading.Thread(target=serv.serve_forever,daemon=True);thread.start();url="http://127.0.0.1:"+str(serv.server_port)
    try:
      def get(p):return json.load(urllib.request.urlopen(url+p))
      def post(p,d,token=""):
        req=urllib.request.Request(url+p,data=json.dumps(d).encode(),headers={"Content-Type":"application/json","X-Local-Token":token})
        return json.load(urllib.request.urlopen(req))
      self.assertIn(b"Design Reuse Agent",urllib.request.urlopen(url+"/").read())
      with self.assertRaises(urllib.error.HTTPError) as e:post("/api/designs",PAY)
      self.assertEqual(e.exception.code,403);token=get("/api/session")["token"];r=post("/api/designs",PAY,token);self.assertEqual(r["status"],"pending")
      post("/api/designs/"+str(r["id"])+"/review",REVIEW,token);self.assertEqual(len(get("/api/designs?status=approved")),1)
    finally:serv.shutdown();serv.server_close();thread.join()
if __name__=="__main__":unittest.main()

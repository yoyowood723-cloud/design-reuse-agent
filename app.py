"""Independent local prototype; Python standard library only."""
import base64, http.client, hashlib, json, os, re, secrets, sqlite3, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
ROOT=Path(__file__).resolve().parent
CATEGORIES={"交互流程":("审批","步骤","流程","workflow"),"信息呈现":("表格","图表","数据","table"),"反馈状态":("错误","提示","加载","error"),"表单录入":("表单","输入","校验","form")}
def clean(s,n=2000):
    if not isinstance(s,str) or len(s)>n: raise ValueError("文本不合法或过长")
    return s.strip()
def suggest(s):
    hits={k:sum(w in s.lower() for w in v) for k,v in CATEGORIES.items()}
    k=max(hits,key=hits.get); return k if hits[k] else "待分类"
def score(a,b):
    x,y=set(a.lower()),set(b.lower())
    return round(len(x&y)/len(x|y),3) if x and y else 0
def image(s):
    if not s:return None,None
    if not isinstance(s,str) or len(s)>7_100_000:raise ValueError("图片限5MB")
    m=re.fullmatch(r"data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=]+)",s)
    if not m:raise ValueError("仅支持PNG/JPEG/WebP")
    b=base64.b64decode(m[2],validate=True)
    ok=(m[1]=="png" and b.startswith(b"\x89PNG\r\n\x1a\n")) or (m[1]=="jpeg" and b.startswith(b"\xff\xd8\xff")) or (m[1]=="webp" and b[:4]==b"RIFF" and b[8:12]==b"WEBP")
    if not ok or len(b)>5_000_000:raise ValueError("图片类型或大小不合法")
    return s,hashlib.sha256(b).hexdigest()
def ollama_request(path, payload=None, timeout=5):
    """Fixed loopback endpoint; no API key, remote host, redirect, or automatic download."""
    conn=http.client.HTTPConnection("127.0.0.1",11434,timeout=timeout)
    try:
        conn.request("GET" if payload is None else "POST",path,
                     None if payload is None else json.dumps(payload).encode(),
                     {"Content-Type":"application/json"})
        response=conn.getresponse()
        if response.status!=200:raise ValueError("本地 Ollama 接口返回 "+str(response.status))
        result=json.loads(response.read(1_000_001))
        if not isinstance(result,dict):raise ValueError("接口格式错误")
        return result
    except (OSError,http.client.HTTPException,ValueError) as e:
        raise ValueError("本地 Ollama 请求失败：请确认服务已启动、模型已安装；可继续使用规则模式。") from e
    finally:conn.close()

def check_model(name):
    model=clean(name,100)
    if not re.fullmatch(r"[A-Za-z0-9_.:-]+",model) or "cloud" in model.lower():
        raise ValueError("请输入本机已安装的非云模型名称，例如 qwen3-vl:2b-instruct")
    models=ollama_request("/api/tags").get("models",[])
    match=next((m for m in models if isinstance(m,dict) and model in (m.get("name"),m.get("model"))),None)
    if not match or not match.get("size",0) or match.get("remote_model") or match.get("remote_host"):
        raise ValueError("未找到本机模型；请先安装本地视觉模型并填写 ollama list 显示的完整名称")
    detail=ollama_request("/api/show",{"model":model})
    if detail.get("remote_model") or detail.get("remote_host") or "vision" not in detail.get("capabilities",[]):
        raise ValueError("该模型未通过本地视觉能力预检，请更换支持图片的本机模型")
    return {"model":model,"endpoint":"http://127.0.0.1:11434","vision":True,"note":"接口预检通过；尚未执行视觉推理，请确认已关闭 Ollama 云功能"}

class Store:
    def __init__(self,path):
        self.path=path
        with self.db() as c:c.executescript("""CREATE TABLE IF NOT EXISTS designs(id INTEGER PRIMARY KEY,title TEXT,description TEXT,context TEXT,limitations TEXT,evidence TEXT,digest TEXT,category TEXT,tags TEXT,status TEXT DEFAULT 'pending',note TEXT DEFAULT '',created REAL);
CREATE UNIQUE INDEX IF NOT EXISTS exact_asset ON designs(digest,description) WHERE status='approved' AND digest IS NOT NULL;
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,design_id INTEGER,action TEXT,details TEXT,created REAL);
CREATE TABLE IF NOT EXISTS reuses(id INTEGER PRIMARY KEY,design_id INTEGER,scenario TEXT,outcome TEXT,created REAL);""")
    def db(self):
        c=sqlite3.connect(self.path);c.row_factory=sqlite3.Row;return c
    def event(self,c,i,a,d):c.execute("INSERT INTO events(design_id,action,details,created) VALUES(?,?,?,?)",(i,a,json.dumps(d,ensure_ascii=False),time.time()))
    def get(self,c,i):
        r=c.execute("SELECT * FROM designs WHERE id=?",(i,)).fetchone()
        if not r:raise ValueError("方案不存在")
        return dict(r)
    def capture(self,d):
        t=clean(d.get("title",""),120);s=clean(d.get("description",""));ctx=clean(d.get("context",""));lim=clean(d.get("limitations",""));ev,h=image(d.get("evidence",""))
        if not t or not s:raise ValueError("标题与设计说明必填")
        cat=suggest(s);tags=[w for w in CATEGORIES.get(cat,()) if w in s.lower()]
        with self.db() as c:
            i=c.execute("INSERT INTO designs(title,description,context,limitations,evidence,digest,category,tags,created) VALUES(?,?,?,?,?,?,?,?,?)",(t,s,ctx,lim,ev,h,cat,",".join(tags),time.time())).lastrowid
            self.event(c,i,"capture",{"suggestion":"local rule, not AI vision"})
            return self.get(c,i)
    def list(self,q="",status="all"):
        q=clean(q,120).casefold()
        with self.db() as c:
            rows=[dict(x) for x in c.execute("SELECT id,title,description,context,limitations,category,tags,status,note,created FROM designs ORDER BY id DESC")]
        return [x for x in rows if (status=="all" or x["status"]==status) and (not q or q in " ".join(str(x[k]) for k in ("title","description","context","category","tags")).casefold())]
    def detail(self,i):
        with self.db() as c:
            r=self.get(c,i);r["similar"]=[]
            for x in c.execute("SELECT id,title,description,digest,status FROM designs WHERE id!=?",(i,)):
                same=bool(r["digest"] and x["digest"]==r["digest"]);exact=same and x["description"]==r["description"];sim=score(r["description"],x["description"])
                if same or sim>=.4:r["similar"].append({"id":x["id"],"title":x["title"],"exact":exact,"same_image":same,"score":sim})
            r["events"]=[dict(x) for x in c.execute("SELECT action,details,created FROM events WHERE design_id=? ORDER BY id",(i,))]
            r["reuses"]=[dict(x) for x in c.execute("SELECT scenario,outcome FROM reuses WHERE design_id=? ORDER BY id",(i,))]
            return r
    def ai_suggest(self,i,d):
        if d.get("consent") is not True:raise PermissionError("需明确授权本地模型处理")
        model=clean(d.get("model",""),100)
        if not re.fullmatch(r"[A-Za-z0-9_.:-]+",model) or "cloud" in model.lower():raise ValueError("仅填写本地已安装模型名称")
        with self.db() as c:r=self.get(c,i)
        if r["status"]=="approved":raise ValueError("已审核资产不可改写")
        if not r["evidence"]:raise ValueError("缺少视觉证据")
        prompt="分析用户授权的设计截图与说明。只输出 JSON 对象 category (字符串), tags (逗号分隔字符串), observations (字符串), uncertainties (字符串)。仅提出候选，不推断不可见交互或价值。说明："+r["description"]
        payload=json.dumps({"model":model,"prompt":prompt,"images":[r["evidence"].split(",",1)[1]],"stream":False,"format":"json"}).encode()
        check_model(model)
        try:
            result=ollama_request("/api/generate",json.loads(payload),timeout=120)
            candidate=json.loads(result["response"])
            if not isinstance(candidate,dict):raise ValueError("模型结构错误")
            out={k:clean(candidate[k],2000 if k in ("observations","uncertainties") else 200) for k in ("category","tags","observations","uncertainties")}
            if not out["category"]:raise ValueError("分类缺失")
        except (KeyError,TypeError,ValueError) as e:
            raise ValueError("本地视觉识别失败；原记录未被改写，请检查本地模型与接口，或继续手工审核") from e
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            if self.get(c,i)["status"]=="approved":raise ValueError("已审核资产不可改写")
            c.execute("UPDATE designs SET category=?,tags=? WHERE id=?",(out["category"],out["tags"],i))
            self.event(c,i,"ai_candidate",{"model":model,"candidate":out,"verified":False})
        return self.detail(i)
    def review(self,i,d):
        a=d.get("decision");note=clean(d.get("note",""));cat=clean(d.get("category",""),60);tags=clean(d.get("tags",""),200)
        if a not in ("approved","rejected","pending") or not note or not cat or (a=="approved" and cat=="待分类"):raise ValueError("确认分类并填写审核说明")
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE");r=self.get(c,i)
            if r["status"]=="approved":raise ValueError("已入库资产不可直接覆盖")
            if a=="approved":
                if not all(r[k] for k in ("evidence","context","limitations")):raise ValueError("正式入库须有图片证据、适用场景及使用限制")
                if c.execute("SELECT 1 FROM designs WHERE status='approved' AND digest=? AND description=? AND id!=?",(r["digest"],r["description"],i)).fetchone():raise ValueError("完全重复，禁止再次入库")
            c.execute("UPDATE designs SET status=?,note=?,category=?,tags=? WHERE id=?",(a,note,cat,tags,i));self.event(c,i,"review",{"decision":a,"note":note,"previous":r["status"],"category":cat});return self.get(c,i)
    def reuse(self,i,d):
        s=clean(d.get("scenario",""));o=clean(d.get("outcome",""))
        if not s or not o:raise ValueError("填写实际场景与结果（可为未知）")
        with self.db() as c:
            if self.get(c,i)["status"]!="approved":raise ValueError("仅已审核资产可记录复用")
            c.execute("INSERT INTO reuses(design_id,scenario,outcome,created) VALUES(?,?,?,?)",(i,s,o,time.time()));self.event(c,i,"reuse",{"scenario":s,"outcome":o})
        return self.detail(i)
def make_server(store,port=8765):
    token=secrets.token_urlsafe(32)
    class H(BaseHTTPRequestHandler):
        def send(self,status,body,ctype="application/json; charset=utf-8"):
            if not isinstance(body,bytes):body=json.dumps(body,ensure_ascii=False).encode()
            self.send_response(status);self.send_header("Content-Type",ctype);self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' data: blob:; style-src 'self'; script-src 'self'; frame-ancestors 'none'");self.end_headers();self.wfile.write(body)
        def guard(self):
            if self.headers.get("Host") not in {f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}"}:raise PermissionError("仅本地访问")
        def do_GET(self):
            try:
                self.guard();p=urlsplit(self.path);q=parse_qs(p.query)
                if p.path in ("/","/style.css","/app.js"):
                    f={"/":"index.html","/style.css":"style.css","/app.js":"app.js"}[p.path];self.send(200,(ROOT/"web"/f).read_bytes(),{"index.html":"text/html; charset=utf-8","style.css":"text/css","app.js":"application/javascript"}[f]);return
                if p.path=="/api/session":self.send(200,{"token":token});return
                if p.path=="/example.png":self.send(200,(ROOT/"examples"/"synthetic-workflow.png").read_bytes(),"image/png");return
                if p.path=="/api/designs":self.send(200,store.list(q.get("q",[""])[0],q.get("status",["all"])[0]));return
                if re.fullmatch(r"/api/designs/\d+",p.path):self.send(200,store.detail(int(p.path.split("/")[-1])));return
                self.send(404,{"error":"未找到"})
            except PermissionError as e:self.send(403,{"error":str(e)})
            except ValueError as e:self.send(400,{"error":str(e)})
        def do_POST(self):
            try:
                self.guard()
                if self.headers.get("X-Local-Token")!=token:raise PermissionError("本地会话校验失败")
                if self.headers.get("Content-Type","").split(";")[0]!="application/json":raise ValueError("仅JSON")
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=7_500_000:raise ValueError("请求大小不合法")
                d=json.loads(self.rfile.read(n))
                if not isinstance(d,dict):raise ValueError("需要JSON对象")
                p=urlsplit(self.path).path
                if p=="/api/model-check":out=check_model(d.get("model",""))
                elif p=="/api/designs":out=store.capture(d)
                elif re.fullmatch(r"/api/designs/\d+/(review|reuse|ai)",p):
                    _,_,_,i,a=p.split("/");out={"review":store.review,"reuse":store.reuse,"ai":store.ai_suggest}[a](int(i),d)
                else:self.send(404,{"error":"未找到"});return
                self.send(200,out)
            except PermissionError as e:self.send(403,{"error":str(e)})
            except (ValueError,sqlite3.IntegrityError) as e:self.send(400,{"error":str(e)})
    return ThreadingHTTPServer(("127.0.0.1",port),H)
if __name__=="__main__":
    os.umask(0o077);data=ROOT/"local-data";data.mkdir(mode=0o700,exist_ok=True)
    server=make_server(Store(data/"designs.sqlite"),int(os.environ.get("DESIGN_PORT","8765")))
    print(f"Design Reuse Agent: http://127.0.0.1:{server.server_port}",flush=True);server.serve_forever()

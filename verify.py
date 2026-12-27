"""Real local HTTP acceptance using only synthetic data and an isolated copy."""
import argparse, base64, json, os, re, shutil, subprocess, sys, tempfile, urllib.request, urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--model",help="Explicitly run actual local visual inference on the synthetic image only")
    args=ap.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        d=Path(directory)
        for name in ("app.py","launch.py","web","examples"):
            src=ROOT/name
            if src.is_dir():shutil.copytree(src,d/name)
            else:shutil.copy2(src,d/name)
        with open(d/"server.log","a",encoding="utf-8") as log:
            def start():
                p=subprocess.Popen([sys.executable,"launch.py","--no-browser","--port","0"],cwd=d,stdout=subprocess.PIPE,stderr=log,text=True,encoding="utf-8",env=dict(os.environ,PYTHONIOENCODING="utf-8"))
                line=p.stdout.readline()
                m=re.search(r"http://127\.0\.0\.1:\d+",line)
                if not m:
                    p.terminate();p.wait(timeout=5);raise RuntimeError("启动失败："+line)
                return p,m[0]
            def stop(p):
                p.terminate()
                try:p.wait(timeout=5)
                except subprocess.TimeoutExpired:p.kill();p.wait()
                p.stdout.close()
            p,url=start()
            def get(path):return urllib.request.urlopen(url+path,timeout=8).read()
            def js(path):return json.loads(get(path))
            def post(path,data,auth=True,timeout=8):
                headers={"Content-Type":"application/json"}
                if auth:headers["X-Local-Token"]=token
                return json.load(urllib.request.urlopen(urllib.request.Request(url+path,json.dumps(data).encode(),headers),timeout=timeout))
            def reject(path,data,code=400,auth=True):
                try:post(path,data,auth)
                except urllib.error.HTTPError as e:
                    assert e.code==code,(e.code,code)
                else:raise AssertionError("错误请求未被拒绝")
            try:
                assert b"Design Reuse Agent" in get("/")
                assert b"captureForm" in get("/app.js") and get("/style.css")
                photo=get("/example.png")
                assert photo==(d/"examples"/"synthetic-workflow.png").read_bytes()
                print("PASS 启动器、网页资源、原创示例图片")
                token=js("/api/session")["token"]
                payload={"title":"合成示例：批量恢复","description":"批量操作流程和重试","context":"多条独立任务","limitations":"须支持安全重试","evidence":"data:image/png;base64,"+base64.b64encode(photo).decode()}
                review={"decision":"approved","note":"合成验收","category":"交互流程","tags":"流程"}
                reject("/api/designs",payload,403,False)
                r=post("/api/designs",payload);i=r["id"];path=f"/api/designs/{i}"
                assert r["status"]=="pending" and js("/api/designs?status=approved")==[]
                reject(path+"/ai",{"model":"qwen3-vl:2b-instruct","consent":False},403)
                reject("/api/model-check",{"model":"example-cloud"})
                print("PASS 采集、待审核隔离、写接口与模型授权保护")
                if args.model:
                    print("真实视觉推理开始，仅使用合成示例图片",flush=True)
                    print(json.dumps(post("/api/model-check",{"model":args.model}),ensure_ascii=False))
                    out=post(path+"/ai",{"model":args.model,"consent":True},timeout=140)
                    event=next(x for x in out["events"] if x["action"]=="ai_candidate")
                    print("PASS 真实接口返回结构化视觉候选（语义准确性须人工核对）：",event["details"],flush=True)
                else:print("SKIP 真实视觉推理未请求，不能视为通过")
                post(path+"/review",review);assert js("/api/designs?status=approved&q=%E6%89%B9%E9%87%8F")[0]["id"]==i
                dup=post("/api/designs",payload)["id"];assert js(f"/api/designs/{dup}")["similar"][0]["exact"]
                reject(f"/api/designs/{dup}/review",review)
                post(path+"/reuse",{"scenario":"合成第二场景","outcome":"未知"})
                print("PASS 审核、批准入库、检索、重复拦截、复用")
                stop(p);p,url=start()
                assert js(path)["reuses"][0]["scenario"]=="合成第二场景"
                print("PASS 重启后数据保留；临时数据将删除")
                print("基础 HTTP 验收完成；仍需实际浏览器交互验收。")
            finally:stop(p)
if __name__=="__main__":main()

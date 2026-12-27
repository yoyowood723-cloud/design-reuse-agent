"""Optional browser verification; requires locally installed Playwright & Chromium."""
from pathlib import Path
import tempfile,threading,base64,os,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import Store,make_server
from playwright.sync_api import sync_playwright
from test_app import PNG
with tempfile.TemporaryDirectory() as t:
    tmp=Path(t); pic=tmp/"synthetic.png";pic.write_bytes(base64.b64decode(PNG.split(",")[1]))
    server=make_server(Store(tmp/"test.sqlite"),0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
      with sync_playwright() as pw:
        path=os.environ.get("CHROMIUM_PATH")
        if not path and Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome").is_file():path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        if not path and Path("/usr/bin/chromium").is_file():path="/usr/bin/chromium"
        b=pw.chromium.launch(**({"executable_path":path} if path else {}),args=["--no-sandbox"] if sys.platform=="linux" else [])
        p=b.new_page(viewport={"width":1280,"height":900});errors=[];p.on("pageerror",lambda err:errors.append(str(err)))
        p.goto("http://127.0.0.1:"+str(server.server_port));p.locator('[name=title]').fill("合成场景：批量任务恢复");p.locator('[name=description]').fill("批量审批流程恢复设计");p.locator('[name=context]').fill("批量申请");p.locator('[name=limitations]').fill("不适用单次操作");p.locator('#image').set_input_files(str(pic));p.locator('#preview').wait_for(state="visible");p.get_by_role("button",name="保存并生成待审核记录").click();p.get_by_role("button",name="查看详情").click();p.get_by_text("人工审核",exact=True).wait_for();p.get_by_label("审核意见 *").fill("合成证据，功能测试");p.get_by_role("button",name="批准并入库").click();p.get_by_text("记录复用",exact=True).wait_for();p.locator('[data-tab=approved]').click();p.locator('#search').fill("批量");p.get_by_role("button",name="查看详情").click();p.get_by_label("实际复用场景").fill("合成第二场景");p.get_by_label("实际结果（可记录未知）").fill("未知（测试）");p.get_by_role("button",name="保存复用记录").click();p.get_by_text("合成第二场景 — 未知（测试）",exact=True).wait_for();p.reload();p.locator('[data-tab=approved]').click();p.get_by_text("合成场景：批量任务恢复",exact=True).wait_for();assert not errors,errors
        if os.environ.get("SCREENSHOT_PATH"):p.screenshot(path=os.environ["SCREENSHOT_PATH"],full_page=True)
        p.set_viewport_size({"width":390,"height":844});assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        print("PASS: screenshot upload, pending review, approval, search, reuse, reload persistence, mobile overflow, no page errors")
        b.close()
    finally:server.shutdown();server.server_close();thread.join()

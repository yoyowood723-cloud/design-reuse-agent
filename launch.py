"""Standard-library launcher. Default opens a browser after the local server is ready."""
import argparse, os, sys, webbrowser
from pathlib import Path
from threading import Timer
from app import Store,make_server,ROOT

def main():
    if sys.version_info < (3,10):sys.exit("请先安装 Python 3.10 或更新版本。")
    parser=argparse.ArgumentParser()
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--port",type=int,default=8765)
    args=parser.parse_args()
    os.umask(0o077)
    data=ROOT/"local-data";data.mkdir(mode=0o700,exist_ok=True)
    store=Store(data/"designs.sqlite")
    try:server=make_server(store,args.port)
    except OSError:
        print("指定端口不可用，正在选择空闲本地端口。",flush=True);server=make_server(store,0)
    url=f"http://127.0.0.1:{server.server_port}"
    print("Design Reuse Agent 已就绪："+url,flush=True)
    print("关闭终端或按 Ctrl+C 停止运行；数据保留于 local-data/。",flush=True)
    if not args.no_browser:
        def open_page():
            try:webbrowser.open(url)
            except Exception:print("浏览器未自动打开，请手动复制上方地址。",flush=True)
        timer=Timer(.25,open_page);timer.daemon=True;timer.start()
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=="__main__":main()

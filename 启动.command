#!/bin/bash
set -e
cd "$(dirname "$0")"
echo "浏览器访问 http://127.0.0.1:8765 （关闭终端即停止）"
exec python3 app.py

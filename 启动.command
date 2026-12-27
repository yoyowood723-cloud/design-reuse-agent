#!/bin/bash
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
  echo "未检测到 Python 3。请从 https://www.python.org/downloads/ 安装 Python 3.10 或以上版本后重试。"
  read -r -p "按回车退出..." ; exit 1
fi
python3 launch.py
status=$?
if [ "$status" -ne 0 ]; then read -r -p "启动失败。请复制上述错误，按回车退出..."; fi
exit "$status"

#!/bin/bash
# 在阿里云「网页终端」里粘贴执行（当本机 scp 不可用时）
set -e
cd /var/www/my_anki

echo "==> 备份旧文件"
cp -a server.py "server.py.bak.$(date +%Y%m%d%H%M)" 2>/dev/null || true
cp -a index.html "index.html.bak.$(date +%Y%m%d%H%M)" 2>/dev/null || true

echo "==> 请先在左侧文件管理器上传 index.html 和 server.py 到 /var/www/my_anki/"
echo "    上传完成后按回车继续..."
read -r _

python3 -m py_compile server.py
pm2 restart my-anki
sleep 2
pm2 logs my-anki --lines 8 --nostream
curl -sk https://127.0.0.1:3006/api/health || true
echo ""
echo "完成。浏览器打开 https://39.105.176.96:3006 并 Ctrl+F5"

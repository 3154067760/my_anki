# MiniAnki

仿 Anki 轻量化单页记忆卡，纯前端 SPA（单文件 `index.html`），数据存本机，适合阿里云 Nginx 静态部署。

## 功能

- 新建卡片（文本 / 图片粘贴 / MP3）
- 今日复习（忘记 / 记住）
- 强制提醒 + 全屏锁复习
- 本机 IndexedDB + 可选绑定磁盘 JSON 文件

## 本地预览（数据进 data/ 文件夹）

```powershell
cd "c:\Users\31540\Desktop\project\study\Anki"
python server.py
```

浏览器打开 `http://localhost:8080`。卡片会自动保存到：

**`data/minianaki-data.json`**

（不要用 `python -m http.server`，那样无法写入 data/ 文件夹。）

## 数据存储

| 方式 | 路径 |
|------|------|
| **推荐** | 项目内 `data/minianaki-data.json`（`server.py` 启动） |
| **可选** | 设置里「绑定本地文件夹」，写入你选的目录下的 `minianaki-data.json` |
| **缓存** | 浏览器 IndexedDB（同步备份） |

## 阿里云 Nginx 部署

1. 将 `index.html` 上传到站点根目录（如 `/var/www/minianaki/`）
2. Nginx 配置示例：

```nginx
server {
    listen 80;
    server_name your.domain.com;
    root /var/www/minianaki;
    index index.html;
    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

3. 重载 Nginx：`nginx -s reload`

## 推送到 GitHub

```bash
git add index.html README.md .gitignore
git commit -m "MiniAnki: single-file flashcard SPA per product spec"
git push
```

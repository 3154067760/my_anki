# MiniAnki 部署与 Git 操作指南

本文档记录本项目从本地 → GitHub → 阿里云服务器的完整流程，方便以后复习和重复操作。

---

## 一、整体流程概览

```
本地开发 (Windows)
    │
    ├─ git push ──→ GitHub 代码仓库（备份、版本管理）
    │
    └─ scp / ssh ─→ 阿里云服务器 /var/www/my_anki（线上运行）
                        │
                        └─ data/minianaki-data.json（卡片数据，单独同步）
```

| 环节 | 工具 | 作用 |
|------|------|------|
| 版本管理 | Git + GitHub | 保存代码历史，可回滚 |
| 线上运行 | SSH + SCP + PM2 | 把程序放到服务器并常驻运行 |
| 个人数据 | SCP | 卡片/图片/音频数据，不进 Git |

---

## 二、Git：把代码同步到 GitHub

### 2.1 前提

- 已在 GitHub 创建空仓库：https://github.com/3154067760/my_anki
- 本机已安装 Git

### 2.2 第一次上传（只需做一次）

在 **PowerShell** 中进入项目目录：

```powershell
Set-Location "c:\Users\31540\Desktop\project\study\Anki"
```

**① 初始化本地仓库**

```powershell
git init
```

作用：在当前文件夹创建 `.git` 目录，让 Git 开始跟踪变更。

**② 添加文件到暂存区**

```powershell
git add .
```

作用：把要提交的文件放进「暂存区」。  
`.gitignore` 里写明的文件会被自动跳过，例如：

```
data/minianaki-data.json   # 个人卡片数据，含 base64 图片，不进仓库
```

**③ 提交到本地**

```powershell
git commit -m "Initial commit: MiniAnki flashcard web app with local data sync."
```

作用：在本地保存一次快照（commit），`-m` 后面是说明文字。

**④ 绑定远程仓库**

```powershell
git remote add origin https://github.com/3154067760/my_anki.git
```

作用：给远程起别名 `origin`，指向 GitHub 地址。  
若已添加过，改用：

```powershell
git remote set-url origin https://github.com/3154067760/my_anki.git
```

**⑤ 推送到 GitHub**

```powershell
git push -u origin main
```

| 参数 | 含义 |
|------|------|
| `push` | 上传本地提交 |
| `-u origin main` | 绑定本地 `main` 与远程 `main`，以后可直接 `git push` |

### 2.3 日常改代码后再同步

```powershell
Set-Location "c:\Users\31540\Desktop\project\study\Anki"
git add .
git commit -m "描述你改了什么"
git push
```

### 2.4 常用查看命令

```powershell
git status              # 当前有哪些改动
git log --oneline -5    # 最近 5 条提交
git remote -v           # 远程仓库地址
git diff                # 具体改了哪些行
```

### 2.5 推送失败时

**现象：** `Connection was reset` 或连接超时  

**原因：** 访问 GitHub 网络不稳定（国内较常见）  

**处理：**

1. 等几秒后重试同一条 `git push`
2. 用浏览器确认能打开 https://github.com
3. 若 HTTPS 一直失败，可配置 SSH 密钥后改用：
   ```powershell
   git remote set-url origin git@github.com:3154067760/my_anki.git
   git push -u origin main
   ```

**验证是否成功：**

```powershell
git ls-remote origin main
git status   # 应显示 Your branch is up to date with 'origin/main'
```

---

## 三、服务器部署：放到 /var/www 并运行

### 3.1 环境信息（本项目实际使用）

| 项目 | 值 |
|------|-----|
| 服务器 | 阿里云 Ubuntu |
| 公网 IP | `39.105.176.96` |
| SSH 别名 | `aliyun-ubuntu`（写在 `~/.ssh/config`） |
| 部署目录 | `/var/www/my_anki` |
| 服务端口 | `3006`（需在云防火墙放行） |
| 进程管理 | PM2 |
| 访问地址 | http://39.105.176.96:3006 |

### 3.2 配置 SSH 免密登录（本地 Windows）

编辑 `C:\Users\31540\.ssh\config`：

```
Host aliyun-ubuntu
    HostName 39.105.176.96
    User admin
    Port 22
    IdentityFile ~/.ssh/id_ed25519_aliyun
    IdentitiesOnly yes
```

之后可用别名代替完整地址：

```powershell
ssh aliyun-ubuntu
```

等价于 `ssh admin@39.105.176.96`，且自动使用指定密钥。

### 3.3 云防火墙放行端口

在阿里云控制台 → 安全组/防火墙，添加规则：

- 协议：TCP
- 端口：`3006`
- 来源：`0.0.0.0/0`（允许公网访问）

### 3.4 为什么改 server.py？

本地开发时只监听 `127.0.0.1`，外网无法访问。部署时需要监听 `0.0.0.0`：

```python
host = os.environ.get("HOST", "127.0.0.1")   # 本地默认只本机
port = int(os.environ.get("PORT", "8080"))
HTTPServer((host, port), Handler).serve_forever()
```

PM2 启动时设置 `HOST=0.0.0.0`、`PORT=3006`，外网即可访问。

### 3.5 PM2 配置文件

项目根目录 `ecosystem.config.cjs`：

```javascript
module.exports = {
  apps: [{
    name: "my-anki",
    script: "server.py",
    interpreter: "python3",
    cwd: __dirname,
    env: {
      HOST: "0.0.0.0",
      PORT: "3006",
    },
    autorestart: true,
    max_restarts: 10,
    restart_delay: 3000,
  }],
};
```

| 字段 | 含义 |
|------|------|
| `name` | PM2 里的进程名 |
| `script` | 要运行的 Python 文件 |
| `interpreter` | 用 python3 执行 |
| `env` | 环境变量（端口、监听地址） |
| `autorestart` | 崩溃后自动重启 |

### 3.6 第一次部署（在本地 PowerShell 执行）

**① 在服务器创建目录**

```powershell
ssh aliyun-ubuntu "mkdir -p /var/www/my_anki/data"
```

**② 上传项目文件**

```powershell
scp "c:\Users\31540\Desktop\project\study\Anki\index.html" `
    "c:\Users\31540\Desktop\project\study\Anki\server.py" `
    "c:\Users\31540\Desktop\project\study\Anki\ecosystem.config.cjs" `
    "c:\Users\31540\Desktop\project\study\Anki\README.md" `
    aliyun-ubuntu:/var/www/my_anki/
```

`scp` = secure copy，通过 SSH 把文件拷到远程。

**③ 启动服务**

```powershell
ssh aliyun-ubuntu "cd /var/www/my_anki && pm2 start ecosystem.config.cjs && pm2 save"
```

- `pm2 start`：启动进程
- `pm2 save`：保存进程列表，服务器重启后 PM2 可自动恢复

**④ 验证**

```powershell
# 本地测试外网是否通
curl.exe -I http://39.105.176.96:3006/
```

浏览器打开：http://39.105.176.96:3006

### 3.7 同步个人数据到服务器

卡片数据含图片/音频，体积较大，**不进 Git**，需单独上传：

```powershell
scp "c:\Users\31540\Desktop\project\study\Anki\data\minianaki-data.json" `
    aliyun-ubuntu:/var/www/my_anki/data/minianaki-data.json
```

上传后无需重启，刷新页面即可；服务器会通过 `/api/data` 读取该文件。

**验证数据是否到位（在服务器上）：**

```bash
ls -lh /var/www/my_anki/data/minianaki-data.json
curl -s http://127.0.0.1:3006/api/data | head -c 200
```

### 3.8 以后只更新代码

```powershell
# 1. 上传改动的文件
scp "c:\Users\31540\Desktop\project\study\Anki\index.html" `
    "c:\Users\31540\Desktop\project\study\Anki\server.py" `
    aliyun-ubuntu:/var/www/my_anki/

# 2. 重启服务
ssh aliyun-ubuntu "pm2 restart my-anki"
```

若只改了 `index.html`（纯前端），有时不重启也能生效，但 `server.py` 改动必须 restart。

### 3.9 以后只更新数据

```powershell
scp "c:\Users\31540\Desktop\project\study\Anki\data\minianaki-data.json" `
    aliyun-ubuntu:/var/www/my_anki/data/minianaki-data.json
```

> 注意：本地和服务器各有一份数据。在服务器上复习/新建卡片会写服务器那份；在本地浏览器操作会写本地那份。两边不会自动双向同步，需要时用上面的 `scp` 手动覆盖。

---

## 四、服务器常用运维命令

登录服务器：

```bash
ssh aliyun-ubuntu
# 或
cd /var/www/my_anki
```

### 4.1 查看所有运行的程序

在**本地 PowerShell** 或**服务器终端**执行：

```powershell
ssh aliyun-ubuntu "pm2 list"
```

当前服务器上由 PM2 管理的程序（ID 可能随重启变化，以 `pm2 list` 为准）：

| ID | 名称 | 端口 | 目录 | 说明 |
|----|------|------|------|------|
| 0 | nnnu-shop | 3000 | `/var/www/nnnu-campus-market` | 南师闲转（二手网站） |
| 5 | file-bridge | 3001 | `/var/www/mobile_connect_cm` | 手机文件桥接 |
| 4 | danci-app | 3002 | `/var/www/danci_app` | 单词 App |
| 7 | danci-img | 3003 | `/var/www/danci_img` | 单词图片服务 |
| 8 | lawyer | 3004 | `/var/www/lawyer` | 律师闪卡 |
| 9 | luman-card-box | 3005 | `/var/www/luman_card_box` | 卢曼卡片盒 |
| 10 | my-anki | 3006 | `/var/www/my_anki` | MiniAnki |

`status` 为 **online** 表示正在运行，**stopped** 表示已停止。

### 4.2 停止程序

**按名称停止（推荐，名称不会变）：**

```powershell
ssh aliyun-ubuntu "pm2 stop my-anki"
```

**按 ID 停止：**

```powershell
ssh aliyun-ubuntu "pm2 stop 0"
```

**一次停止多个（名称或 ID 均可混用）：**

```powershell
# 示例：停止南师闲转(0) 和 单词 App(4)
ssh aliyun-ubuntu "pm2 stop 0 4"

# 或按名称
ssh aliyun-ubuntu "pm2 stop nnnu-shop danci-app"
```

**停止后保存状态**（避免服务器重启后自动拉起已停的程序）：

```powershell
ssh aliyun-ubuntu "pm2 stop 0 4; pm2 save"
```

### 4.3 重新启动已停止的程序

```powershell
ssh aliyun-ubuntu "pm2 start 0 4"
# 或
ssh aliyun-ubuntu "pm2 start nnnu-shop danci-app"
```

### 4.4 其他常用命令

| 命令 | 作用 |
|------|------|
| `pm2 list` | 查看所有进程状态 |
| `pm2 logs my-anki` | 查看运行日志 |
| `pm2 restart my-anki` | 重启应用 |
| `pm2 stop my-anki` | 停止应用 |
| `pm2 start my-anki` | 启动已停止的应用 |
| `pm2 delete my-anki` | 从 PM2 列表中移除（需重新 `pm2 start` 才能再跑） |
| `pm2 save` | 保存当前进程列表 |
| `pm2 start ecosystem.config.cjs` | 在对应目录下首次/再次启动 |
| `ss -tlnp \| grep 3006` | 确认 3006 端口在监听 |

---

## 五、本地开发 vs 线上运行

| | 本地 | 服务器 |
|---|------|--------|
| 启动 | `python server.py` | PM2 管理 |
| 地址 | http://localhost:8080 | http://39.105.176.96:3006 |
| 监听 | 127.0.0.1:8080 | 0.0.0.0:3006 |
| 数据文件 | `data/minianaki-data.json` | 同路径 |
| 代码同步 | — | `scp` 或 `git clone` |

本地调试：

```powershell
Set-Location "c:\Users\31540\Desktop\project\study\Anki"
python server.py
```

---

## 六、推荐工作流（总结）

```
改代码
  → git add / commit / push     （备份到 GitHub）
  → scp 到服务器 + pm2 restart  （更新线上）

改卡片（仅本地）
  → 可选 scp 数据到服务器      （让线上也有最新卡片）

改卡片（在服务器网页上）
  → 可选 scp 拉回本地          （让本地也有最新卡片）
```

---

## 七、命令速查表

```powershell
# ── Git ──
git status
git add .
git commit -m "说明"
git push

# ── 部署代码 ──
scp index.html server.py ecosystem.config.cjs aliyun-ubuntu:/var/www/my_anki/
ssh aliyun-ubuntu "pm2 restart my-anki"

# ── 同步数据 ──
scp data/minianaki-data.json aliyun-ubuntu:/var/www/my_anki/data/

# ── 检查 ──
curl.exe -I http://39.105.176.96:3006/
ssh aliyun-ubuntu "pm2 list"

# ── 停止 / 启动程序 ──
ssh aliyun-ubuntu "pm2 stop 0 4"              # 按 ID 停止多个
ssh aliyun-ubuntu "pm2 stop nnnu-shop danci-app"  # 按名称停止
ssh aliyun-ubuntu "pm2 stop 0 4; pm2 save"    # 停止并保存（重启后不自动拉起）
ssh aliyun-ubuntu "pm2 start 0 4"             # 重新启动
```

---

## 八、相关文件说明

```
Anki/
├── index.html              # 前端页面（单文件应用）
├── server.py               # Python 静态服务 + /api/data 读写
├── ecosystem.config.cjs    # PM2 进程配置（端口 3006）
├── .gitignore              # 排除 data/minianaki-data.json
├── data/
│   ├── .gitkeep            # 占位，保证 data 目录进 Git
│   └── minianaki-data.json # 卡片数据（仅本地/服务器，不进 Git）
└── 部署与Git指南.md         # 本文档
```

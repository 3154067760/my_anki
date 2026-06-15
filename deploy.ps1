# MiniAnki 一键部署到阿里云
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$sshOpts = @("-o", "ConnectTimeout=20", "-o", "ServerAliveInterval=10")
$remote = "aliyun-ubuntu:/var/www/my_anki/"

Write-Host "==> 1/3 测试 SSH 连接..."
ssh @sshOpts aliyun-ubuntu "echo SSH_OK"
if ($LASTEXITCODE -ne 0) {
    Write-Host "SSH 连接失败。请检查：服务器是否开机、22 端口是否放行、~/.ssh/config 是否正确。" -ForegroundColor Red
    exit 1
}

Write-Host "==> 2/3 上传 index.html 和 server.py ..."
scp @sshOpts index.html server.py $remote
if ($LASTEXITCODE -ne 0) { exit 1 }

Write-Host "==> 3/3 校验语法并重启 PM2 ..."
ssh @sshOpts aliyun-ubuntu @"
cd /var/www/my_anki
python3 -m py_compile server.py
pm2 restart my-anki
sleep 2
pm2 logs my-anki --lines 6 --nostream
timeout 8 curl -sk -o /dev/null -w 'health:%{http_code}\n' https://127.0.0.1:3006/api/health || true
"@

Write-Host ""
Write-Host "部署完成。" -ForegroundColor Green
Write-Host "请打开 https://39.105.176.96:3006 按 Ctrl+F5 刷新"
Write-Host "系统设置里应显示：已连接服务器（API v2，单卡快速保存）"

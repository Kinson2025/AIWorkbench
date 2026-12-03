@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在安装 AI工作台（注册通知协议 / OpenCode 插件 / Claude hooks）...
"AI工作台.exe" --install
if errorlevel 1 (
  echo 安装失败。
) else (
  echo 安装完成。双击 "AI工作台.exe" 启动，或右键菜单设为开机自启。
  echo 提示：已打开的 OpenCode 需 /reload 一次，Claude 需重开会话刷新 hook。
)
pause

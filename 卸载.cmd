@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在卸载 AI工作台（清除注册表协议/AUMID、开机自启、OpenCode 插件、Claude hooks）...
echo 注意：不会删除你的窗口布局/历史等用户数据。
"AI工作台.exe" --uninstall
if errorlevel 1 (echo 卸载失败。) else (echo 卸载完成。可直接删除本文件夹。已打开的 OpenCode 建议 /reload。 )
pause

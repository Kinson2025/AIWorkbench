# 更新日志

## v1.3 — 提示音系统

- 6 种内置铃声下拉可选：清脆铃、柔和钟、上扬琶音、电子叮、空灵音、低鸣号
- 支持自定义 WAV 文件
- 试听按钮
- toast 改为静音，由程序用 winsound 播放
- 去掉冗余说明文字

## v1.2 — DPI 自适应与布局记忆

- 英文名 AIWorkbench / AI Workbench
- Treeview 字体、行高、列宽跟随系统 DPI 缩放
- 记住主窗口大小与位置（防屏幕外重置）
- 列宽可拖动记忆
- 修复几何/列宽被 persist 覆盖回弹的 bug
- 安装/卸载.cmd 可靠自检

## v1.1 — 移除默认 Godot

- 不再预置 Godot 窗口条目

## v1.0 — 三页工作台

- 终端页签：OpenCode / Claude Code 独立通知开关，四类通知
- 终端窗口布局：设置/应用/自动套用
- 工具页签：通用窗口布局注册表，双击启动，右键修改路径
- 设置页签：开机自启
- 托盘稳定：左键打开，右键菜单退出
- 会话回跳：Windows Terminal（UI Automation）、WezTerm（mux socket）
- 通知历史：多选删除、清空、双击回跳
- 便携包：PyInstaller onedir，免 Python 运行

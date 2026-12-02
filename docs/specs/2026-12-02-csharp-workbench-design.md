# AI 游戏工作台 · C# 原生重写 设计文档

> **已作废（2026-12-03）**：用户决定保留 Python，不做 C# 重写。本文仅作历史参考；现行实现见仓库根目录代码与 README。

日期：2026-12-02
位置：`GameWorkbench/`（本文件夹即交付物，拷贝到任何 Win11 x64 电脑即用）

## 意图与背景

现有工作台是 Python + pywin32 + PowerShell toast + 注册表协议的四层胶水，换电脑需要装 Python 并改硬编码路径。用户决定：**用 C# 重写面板，发布 self-contained 单文件 exe，目标电脑零安装，"拷贝文件夹过去就完事"**。

本机已有 .NET 8 SDK（8.0.400）用于构建；目标电脑不需要 .NET 运行时（self-contained 打包）、不需要 Python、不需要 Node（OpenCode 插件由 OpenCode 自带运行时执行）。

## 目标

1. **单文件夹交付**：`GameBench.exe`（self-contained、单文件、win-x64）+ 源码 + OpenCode 插件模板，全部在 `GameWorkbench/` 内
2. **拷贝即用**：exe 首次运行自动完成安装（HKCU 协议注册、AUMID、把插件 `tui.ts` 写入 `~/.config/opencode/plugins/gamebench/` 并注入本机数据目录绝对路径）；无需任何手动步骤
3. **功能 1:1 对齐现 Python 版**：
   - 托盘常驻 + 设置窗口（隐藏到托盘，单实例）
   - 游戏窗口钉右上 / 终端右下；自由拖动不被吸附；保存/恢复布局（比例坐标，跨分辨率/DPI）
   - 六类通知：done ✔ / permission ⚠ / question ❓ / error ✖ / retry ↻ / subagent ◈，声音可开关
   - 通知点击 → 协议 → 唤起绑定终端并切到对应会话（focus/ack 文件协议，路由到根会话）
   - pending 状态去重（一次询问只提醒一次，答完再问重新提醒）
   - 游戏窗口客户区截图（PrintWindow）+ 按客户区坐标合成点击（供 AI 验证）
   - 历史记录读盘合并写入（实例交替不丢数据）
4. **路径可配置**：Godot exe 路径、项目路径在设置里选（本机默认沿用现值）；不再有写死路径
5. **原生通知**：用 Windows.UI.Notifications（WinRT）直接弹 toast，**删除 toast.ps1 这层胶水**；`gamebench:` 协议保留（跨进程回跳的最简可靠方案）
6. 纯逻辑（布局换算、路由 key、去重、kind 文案、文件协议编解码）用 xUnit 测试；GUI/窗口操作实机验收

## 非目标

- 不做安装包/卸载器（用户明确：拷贝文件夹即可）；卸载 = 删文件夹 + 跑一次 `GameBench.exe --uninstall` 清 HKCU 键与插件
- 不做 WPF/花哨 UI，WinForms 够用
- 不改 OpenCode 插件的事件逻辑（tui.ts 已实机验证，仅把数据目录改为安装时注入）
- 不做多语言、主题皮肤

## 约束

- 目标平台仅 Windows 11 x64；.NET 8（`net8.0-windows10.0.19041.0`，WinRT toast 需要）
- 数据目录改为**文件夹内 `data/`**（便携：拷到哪，状态跟到哪；协议注册与插件注入都指向 exe 所在目录的 data/）
- 文件协议格式与现版**保持兼容**（pending.json / notify-*.json / heartbeat.json / focus.json / ack.json / recent.json / settings.json），迁移时新旧面板可无缝接管（同一套文件）
- 单实例：命名 Mutex；二次启动 = 唤起已有实例
- 进程命令行识别（游戏窗口归属）用 System.Management（WMI），self-contained 可打包
- 声音：SoundPlayer 播放 `%WINDIR%\Media` 系统音（完成/警示两类），无外部音频文件

## 方案（已定）

| 层 | 选择 | 理由 |
|---|---|---|
| UI | WinForms + 托盘 NotifyIcon | 原生、轻、self-contained 友好；WPF 无必要 |
| 窗口操作 | P/Invoke user32（EnumWindows/SetWindowPos/PrintWindow/GetMonitorInfo…） | 与 pywin32 同一批 API，逻辑一比一翻译 |
| 通知 | WinRT ToastNotificationManager + HKCU `gamebench:` 协议激活 | 删掉 PowerShell 层；点击回跳仍是协议→exe→focus 文件 |
| 游戏检测 | EnumWindows + 标题匹配 project.godot 的 config/name + WMI 命令行 `--path` 核对；后台线程 + 缓存 | 复刻现版（含 Engine 类名修正） |
| 打包 | `dotnet publish -r win-x64 --self-contained -p:PublishSingleFile=true` | 目标机零依赖 |
| 测试 | xUnit（纯逻辑）+ 实机验收脚本（GUI/窗口/通知） | 沿用 TDD 流程 |

## 架构

```
GameWorkbench/
├── GameBench.exe            # 交付物（publish 产物拷回本目录）
├── src/
│   ├── GameBench.csproj     # net8.0-windows10.0.19041.0, WinForms
│   ├── Core/                # 纯逻辑：LayoutMath, NotifyKinds, PendingKey, FileProtocol, Settings
│   ├── Win/                 # P/Invoke：WindowOps, MonitorInfo, Capture, ClickSynth, ProcessLookup
│   ├── App/                 # TrayApp, SettingsForm, Notifier(toast+sound), FocusRouter, GameWatcher
│   └── Install/             # 首启自安装/卸载：registry + tui.ts 注入数据目录
├── plugin/tui.ts            # 插件模板（含 __DATA_DIR__ 占位，安装时替换）
├── data/                    # 运行时状态（gitignore）
├── tests/                   # xUnit
└── docs/                    # 本设计 + 计划
```

Python 版文件保留至 C# 版验收通过后**一次性删除**（README 改写为 C# 版）。

## 迁移与验收

1. 本机：`dotnet test` 全绿 → publish → 用 C# exe 跑完整 acceptance（六类通知、去重、再问、布局归位、截图、点击、回跳）
2. 切换：杀 Python 面板 → 注册表改指 exe → 插件重写为注入版 → `/reload` → 探针子代理实测 subagent/error 路由
3. 跨机演练：把整个 `GameWorkbench/` 拷到临时目录（模拟另一台机）→ 删除本机安装痕迹 → 双击 exe 验证自安装 + 通知链路（同机以目录隔离近似，真实跨机由用户执行）
4. 交付标准：新电脑上 = 装好 OpenCode → 拷文件夹 → 双击 GameBench.exe → 右下 OpenCode `/reload` 一次 → 全部功能可用

## 留给 builder 的决定

- 类/函数命名、窗体布局细节、WMI 查询写法、xUnit 用例组织
- 首启自安装的检测方式（注册表键存在且路径匹配当前 exe 即视为已装）
- 声音文件具体选哪几个系统 wav

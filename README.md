# AI Workbench

> Windows 常驻托盘的 AI 开发工作台：OpenCode / Claude Code 通知回跳、终端与通用窗口布局管理、提示音自定义。

![Platform](https://img.shields.io/badge/platform-Windows-blue)
![Python](https://img.shields.io/badge/python-3.12-green)
![License](https://img.shields.io/badge/license-MIT-orange)
![Version](https://img.shields.io/badge/version-v1.3-brightgreen)

![终端页签](docs/screenshots/terminal.png)

---

## 核心特性

- **精准通知**：本轮完成、等待授权、等待回答、出错停止四类通知，自动区分 OpenCode 与 Claude Code 来源
- **会话回跳**：点击通知直接回到发出请求的终端标签与会话，支持 Windows Terminal（UI Automation）和 WezTerm（mux socket）
- **窗口布局**：为终端和任意窗口保存位置/大小，新窗口首次出现即自动套用
- **通用窗口管理**：注册任意 exe/文件/文件夹，双击启动、右键修改路径、自动归位
- **提示音系统**：6 种内置合成铃声 + 自定义 WAV + 试听
- **DPI 自适应**：字体、行高、列宽跟随系统缩放，高 DPI 不截断
- **持久记忆**：窗口大小/位置、列宽、通知历史、布局配置全部持久化

---

## 快速开始

### 方式一：下载便携包（推荐）

1. 前往 [Releases](https://github.com/Kinson2025/AIWorkbench/releases/latest) 下载 `AIWorkbench-v1.3-win-x64-portable.zip`
2. 解压到任意目录
3. 双击 `安装.cmd`
4. 双击 `AIWorkbench.exe` 启动

### 方式二：从源码构建

```bash
git clone https://github.com/Kinson2025/AIWorkbench.git
cd AIWorkbench
pip install -r requirements.txt pyinstaller
powershell -ExecutionPolicy Bypass -File build_exe.ps1
```

产物在 `dist\AIWorkbench\`，双击 `安装.cmd` 即可。

### 方式三：Python 源码直接运行

```bash
git clone https://github.com/Kinson2025/AIWorkbench.git
cd AIWorkbench
pip install -r requirements.txt
python workbench.py --install
python workbench.py
```

> 装好后：已开着的 OpenCode 输入 `/reload`，Claude 重开一次会话，通知才会生效。

---

## 文档

| 文档 | 说明 |
|------|------|
| [安装指南](docs/INSTALL.md) | 三种安装路径、SmartScreen 处理、卸载 |
| [使用说明](docs/USAGE.md) | 三个页签详细操作、通知回跳机制、提示音、布局规则、FAQ |
| [变更日志](docs/CHANGELOG.md) | v1.0 至 v1.3 的功能变化 |
| [贡献指南](CONTRIBUTING.md) | 开发环境、测试、构建 |

---

## 通知与会话回跳

工作台接收 OpenCode V2 TUI 插件和 Claude Code hooks 的结构化事件，不需要绑定窗口。新通知携带单独的跳转凭据，点击通知后：

- **Windows Terminal**：通过 UI Automation 按唯一标记选择原标签
- **WezTerm**：通过 mux socket 和 `WEZTERM_PANE` 定位，验证标记后调用 `wezterm cli activate-pane`
- **其他终端**：可接收通知，但不支持精确回跳

---

## 界面预览

| 终端 | 工具 | 设置 |
|------|------|------|
| ![终端](docs/screenshots/terminal.png) | ![工具](docs/screenshots/tools.png) | ![设置](docs/screenshots/settings.png) |

---

## 常见问题

- **没收到通知？** 确认 OpenCode 已 `/reload`、Claude 已重开会话；检查 Windows 勿扰/通知设置未屏蔽"AI Workbench"。
- **点通知没跳到原标签？** 该会话可能已关闭或标题被改；需保持默认标题标记。
- **双击启动跑错？** 右键「修改启动路径」填完整命令（含参数），保存即生效。
- **开机没自启？** 去「设置」页勾选「开机自启」并点「应用/确定」。
- **SmartScreen 拦截？** 未签名 exe 可能触发提示，选「仍要运行」或加白名单。

---

## 开发与测试

```bash
python -m unittest discover
python acceptance.py
```

---

## 许可证

[MIT](LICENSE)

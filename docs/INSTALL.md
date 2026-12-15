# 安装指南

## 方式一：下载便携包（推荐）

适合不想装 Python 的用户。

1. 前往 [Releases](https://github.com/Kinson2025/AIWorkbench/releases/latest)
2. 下载 `AIWorkbench-v1.3-win-x64-portable.zip`
3. 解压到任意目录（推荐 `D:\Tools\AIWorkbench` 之类的短路径）
4. 双击 **安装.cmd**
5. 双击 **AIWorkbench.exe** 启动

> 首次运行可能触发 SmartScreen，选「仍要运行」。如果杀毒软件拦截，将解压目录加入白名单。

安装完成后：
- 已开着的 **OpenCode** 输入 `/reload`
- 已开着的 **Claude Code** 重开一次会话

通知才会生效。

## 方式二：从源码构建便携包

适合开发者或有 Python 环境的用户。

### 环境要求

- Windows 10/11 x64
- Python 3.12（含 tkinter）
- pywin32
- PyInstaller

### 步骤

```bash
git clone https://github.com/Kinson2025/AIWorkbench.git
cd AIWorkbench
pip install -r requirements.txt pyinstaller
powershell -ExecutionPolicy Bypass -File build_exe.ps1
```

产物在 `dist\AIWorkbench\`，包含 `AIWorkbench.exe`、`_internal\`、`安装.cmd`、`卸载.cmd`。

把整个 `dist\AIWorkbench` 文件夹拷到目标电脑即可。

## 方式三：Python 源码直接运行

适合开发调试。

```bash
git clone https://github.com/Kinson2025/AIWorkbench.git
cd AIWorkbench
pip install -r requirements.txt
python workbench.py --install
python workbench.py          # 打开设置窗口
python workbench.py --tray   # 静默进托盘
```

## 开机自启

安装后打开设置窗口 → 「设置」页 → 勾选「开机自启（登录后隐藏到托盘）」→ 点「应用」或「确定」。

自启是当前用户的登录启动项，不需要管理员权限。

## 卸载

双击便携包目录中的 **卸载.cmd**，或运行：

```bash
python workbench.py --uninstall
```

卸载会清除：
- 注册表协议 `aiworkbench:`
- 开机自启项
- OpenCode 插件
- Claude Code hooks

**保留**：窗口布局、通知历史、提示音配置。之后可直接删除文件夹。

## 数据目录

所有配置、历史、临时文件存于 `%LOCALAPPDATA%\AIWorkbench`，卸载不会删除。

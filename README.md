# AI工作台（Windows 11 / Python）

双击 `Start.cmd`。三个属性页共用底部按钮：**确定**保存后收进托盘，**应用**保存并留在窗口，**取消**或 **×** 撤销未应用设置并隐藏。托盘左键打开，右键菜单退出。删除历史、归位/套用布局、新增窗口等即时操作不受取消影响。

* **终端**：OpenCode / Claude Code 的独立通知开关；四类通知分别为本轮完成、待授权、待回答、出错停止。关闭某个来源只静音且不弹窗，仍记录历史。历史表区分时间、来源、状态、终端和会话，可以多选删除、清空或双击回到原会话。重试和子任务完成不新增记录。
* **终端窗口布局**：「设置布局」选一个终端、拖到想要的位置、回工作台点页内「确认」——**确认即保存**；「应用布局」把所有 Windows Terminal / WezTerm 窗口移到保存的布局（未设置过时为各显示器右下角）。勾选「自动套用」后，**新打开的终端窗口首次出现即自动套用**该布局（面板启动时已开着的终端不被挪动）；底部「取消」不会撤销已确认的布局。布局按各窗口所在显示器的工作区比例记录。
* **工具**：通用窗口布局管理，不限游戏。「新增」从当前打开的窗口里选一个登记（也可在新增里「启动…」一个 exe 或 Godot 项目），记录其 进程/窗口类/标题 作为匹配身份，并推导默认启动命令（Godot 自动带 `--path`）。**双击条目=启动/显示**该窗口；**右键**可「修改启动路径…」（完整命令含参数，可浏览 exe）或「删除」。每条可「设置布局」（拖到想要位置后页内确认，确认即保存）与「应用布局」（套用到当前匹配窗口），顺序为先设置后应用。勾选「自动套用」后，该窗口**下次一出现就自动套用**保存的布局（只套首次，之后自由拖动不拉回）；一条匹配到多个未定位窗口时全部套用。最小化/全屏跳过。「截取窗口」对选中条目截图（未选中时弹选择）。`python workbench.py --capture` / `--click X Y` 仍按 Godot 项目客户区截图/点击。
* **设置**：开机自启是当前用户的登录启动项；应用后生效，登录时隐藏到托盘，不启动终端或窗口。

## 会话定位

工作台接收 OpenCode V2 TUI 插件和 Claude Code hooks 的结构化事件，不需要绑定窗口。新通知携带单独的跳转凭据。OpenCode 每个 TUI 有独立邮箱，先选择正确客户端里的会话，再定位外层标签。Claude 在 SessionStart 将唯一标记加入会话标题，保持该标记以便找回原标签。

* Windows Terminal：使用 Windows UI Automation 按唯一标记选择原标签。需允许应用更新标签标题；每个 AI 客户端使用独立标签。
* WezTerm：通过该实例的 mux socket 和 `WEZTERM_PANE` 定位，验证标记后调用 `wezterm cli activate-pane`，支持标签与分栏。需让 `wezterm.exe` 在 PATH 中。如果自定义标题或 Windows 前台策略阻止窗口确认/置前，会提示，而不会新开一份对话。
* 其他终端可接收事件，但没有精确回跳适配。旧版通知未记录终端实例，不能精确回跳；原客户端退出或 OpenCode 插件重载后，旧实例的通知也不猜测新的目标。

## 便携 exe（另一台 Win10 x64，免 Python）

在本机（有 Python+pywin32）运行 `powershell -File build_exe.ps1`，产物在 `dist\GameBench\`（GameBench.exe + _internal）。**把整个 `dist\GameBench` 文件夹拷到目标电脑**即可，目标无需 Python/.NET。

目标电脑首次使用：`GameBench.exe --install`（注册通知协议、OpenCode 插件、Claude hooks、可选自启），之后双击 `GameBench.exe` 或加 `--tray` 静默启动。状态存于目标机 `%LOCALAPPDATA%\AI-GameWorkbench`。Godot 引擎/项目不在便携包内；如需用「启动…」跑 Godot，把引擎目录放到便携文件夹下 `godot-4.3\` 或右键改启动路径。

注意：PyInstaller 无签名 exe 在部分 Win10 上可能触发 SmartScreen/杀软提示，选「仍要运行」或加白名单；onedir 比 onefile 更不易误报。

## 安装及验证

使用 Python 3.12（含 tkinter）、pywin32、Windows PowerShell，运行 `python workbench.py --install` 配置当前用户的通知协议、OpenCode 插件和 Claude hooks。状态继续保存在 `%LOCALAPPDATA%\AI-GameWorkbench`，原配置和历史沿用。已开的 OpenCode 可 `/reload`；已开的 Claude 需重新进入以执行 SessionStart。Claude 的错误通知对应 `StopFailure`，提问对应 AskUserQuestion 或 MCP Elicitation，普通空闲不算提问。

`python -m unittest discover` 测试策略、路由、布局；`python acceptance.py` 在临时数据目录验证面板应用/取消、历史删除、独立通知开关。

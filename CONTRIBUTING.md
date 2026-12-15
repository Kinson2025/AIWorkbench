# 贡献指南

## 开发环境

- Python 3.12（含 tkinter）
- Windows 10/11 x64
- pywin32

## 克隆与安装

```bash
git clone https://github.com/Kinson2025/AIWorkbench.git
cd AIWorkbench
pip install -r requirements.txt
```

## 运行源码

```bash
python workbench.py --install
python workbench.py
```

## 测试

```bash
python -m unittest discover
python acceptance.py
```

## 构建便携包

```powershell
powershell -ExecutionPolicy Bypass -File build_exe.ps1
```

产物在 `dist\AIWorkbench\`，包含 `AIWorkbench.exe`、`_internal\`、`安装.cmd` 和 `卸载.cmd`。

## 提交规范

- 使用英文 commit message，中文功能说明放在正文。
- 每个提交对应一个独立改动。
- 提交前确保 `python -m unittest discover` 全部通过。

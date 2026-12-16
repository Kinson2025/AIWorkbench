# Contributing

## Development Environment

- Python 3.12 (with tkinter)
- Windows 10/11 x64
- pywin32

## Clone & Install

```bash
git clone https://github.com/Kinson2025/AIWorkbench.git
cd AIWorkbench
pip install -r requirements.txt
```

## Run from Source

```bash
python workbench.py --install
python workbench.py
```

## Testing

```bash
python -m unittest discover
python acceptance.py
```

## Building the Portable Package

```powershell
powershell -ExecutionPolicy Bypass -File build_exe.ps1
```

Output is in `dist\AIWorkbench\`, containing `AIWorkbench.exe`, `_internal\`, `安装.cmd`, and `卸载.cmd`.

## Regenerating Screenshots

```bash
python tools/make_screenshots.py docs/screenshots
```

This creates three PNG files (`terminal.png`, `tools.png`, `settings.png`) using a temporary panel instance with sample data. No real project names or user paths are included.

## Commit Convention

- Use English commit messages.
- Each commit should represent one independent change.
- Ensure `python -m unittest discover` passes before committing.

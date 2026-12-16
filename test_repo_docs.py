import unittest
from pathlib import Path
import make_cmd


class RepoDocs(unittest.TestCase):
    root = Path(make_cmd.__file__).resolve().parent

    def test_make_cmd_exposes_write_scripts(self):
        self.assertTrue(hasattr(make_cmd, "write_scripts"))

    def test_make_cmd_does_not_write_root_scripts(self):
        self.assertFalse((self.root / "安装.cmd").exists())
        self.assertFalse((self.root / "卸载.cmd").exists())

    def test_requirements_declares_pywin32(self):
        self.assertIn("pywin32", (self.root / "requirements.txt").read_text(encoding="utf8").lower())

    def test_license_and_contributing_exist(self):
        self.assertTrue((self.root / "LICENSE").is_file())
        self.assertTrue((self.root / "CONTRIBUTING.md").is_file())

    def test_readme_has_github_sections(self):
        text = (self.root / "README.md").read_text(encoding="utf8")
        for needle in ("Quick Start", "Releases", "docs/INSTALL.md", "docs/USAGE.md", "docs/screenshots/terminal.png"):
            self.assertIn(needle, text)

    def test_readme_is_english(self):
        text = (self.root / "README.md").read_text(encoding="utf8")
        for needle in ("Features", "Documentation", "FAQ", "License"):
            self.assertIn(needle, text)

    def test_readme_does_not_require_author_dist_folder(self):
        text = (self.root / "README.md").read_text(encoding="utf8")
        self.assertNotIn("把整个 `dist\\AIWorkbench` 文件夹拷到目标电脑", text)

    def test_docs_exist(self):
        for name in ("docs/INSTALL.md", "docs/USAGE.md", "docs/CHANGELOG.md"):
            self.assertTrue((self.root / name).is_file(), name)

    def test_build_exe_does_not_copy_root_scripts(self):
        """C1: build_exe.ps1 must not reference root 安装.cmd/卸载.cmd (deleted in this branch)."""
        text = (self.root / "build_exe.ps1").read_text(encoding="utf8")
        self.assertNotIn("安装.cmd", text)
        self.assertNotIn("卸载.cmd", text)

    def test_usage_guide_not_at_root(self):
        """I1: 使用说明.md should be deleted; content lives in docs/USAGE.md."""
        self.assertFalse((self.root / "使用说明.md").exists())


if __name__ == "__main__":
    unittest.main()

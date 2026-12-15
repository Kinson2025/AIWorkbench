import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tools.make_screenshots import make_screenshots


class Screenshots(unittest.TestCase):
    def test_make_screenshots_creates_three_pngs(self):
        with TemporaryDirectory() as d:
            paths = make_screenshots(Path(d) / "screens")
            self.assertEqual([p.name for p in paths], ["terminal.png", "tools.png", "settings.png"])
            for p in paths:
                self.assertGreater(p.stat().st_size, 1000)
                self.assertEqual(p.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main()

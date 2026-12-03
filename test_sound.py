import unittest
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from sound import write_wav, ensure_default, resolve, SR


class Sound(unittest.TestCase):
    def test_wav_is_valid_and_right_length(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "x.wav"
            n = write_wav(p)
            with wave.open(str(p), "rb") as w:
                self.assertEqual(w.getnchannels(), 1)
                self.assertEqual(w.getframerate(), SR)
                self.assertEqual(w.getnframes(), n)
            self.assertGreater(p.stat().st_size, 1000)

    def test_ensure_default_creates_once(self):
        with TemporaryDirectory() as d:
            p = ensure_default(d)
            self.assertTrue(p.is_file())
            first = p.stat().st_size
            self.assertEqual(ensure_default(d), p)  # not overwritten

    def test_resolve_prefers_custom(self):
        with TemporaryDirectory() as d:
            custom = Path(d) / "mine.wav"
            custom.write_bytes(b"RIFFfake")
            r = resolve({"sound_file": str(custom)}, d)
            self.assertEqual(r, custom)
            self.assertEqual(resolve({}, d), ensure_default(d))

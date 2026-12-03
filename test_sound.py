import unittest
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from sound import write_wav, ensure, resolve, PRESETS, DEFAULT, SR


class Sound(unittest.TestCase):
    def test_wav_is_valid_and_right_length(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "x.wav"
            n = write_wav(p, PRESETS[DEFAULT])
            with wave.open(str(p), "rb") as w:
                self.assertEqual(w.getnchannels(), 1)
                self.assertEqual(w.getframerate(), SR)
                self.assertEqual(w.getnframes(), n)
            self.assertGreater(p.stat().st_size, 1000)

    def test_all_presets_render(self):
        with TemporaryDirectory() as d:
            for name in PRESETS:
                self.assertTrue(ensure(d, name).is_file(), name)

    def test_ensure_default_creates_once(self):
        with TemporaryDirectory() as d:
            p = ensure(d)
            self.assertTrue(p.is_file())
            self.assertEqual(ensure(d), p)

    def test_resolve_prefers_custom_then_kind(self):
        with TemporaryDirectory() as d:
            custom = Path(d) / "mine.wav"
            custom.write_bytes(b"RIFFfake")
            self.assertEqual(resolve({"sound_file": str(custom)}, d), custom)
            self.assertEqual(resolve({}, d), ensure(d, DEFAULT))
            self.assertEqual(resolve({"sound_kind": "空灵音"}, d), ensure(d, "空灵音"))

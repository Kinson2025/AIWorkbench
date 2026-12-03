"""Distinctive notification chime synthesized with the stdlib only, plus sound-file resolution."""
import math
import struct
import wave
from pathlib import Path

SR = 44100


def _synth_frames():
    # A signature sound: quick rising bell arpeggio with a detuned harmonic shimmer.
    notes = [(880.0, 0.00, 0.30), (1318.5, 0.10, 0.40), (1760.0, 0.20, 0.55)]
    total = 0.95
    n = int(SR * total)
    buf = [0.0] * n
    for freq, start, dur in notes:
        s = int(SR * start)
        L = int(SR * dur)
        for i in range(L):
            idx = s + i
            if idx >= n:
                break
            t = i / SR
            env = math.exp(-3.2 * t)
            v = (math.sin(2 * math.pi * freq * t)
                 + 0.35 * math.sin(2 * math.pi * freq * 2.01 * t)) * env
            buf[idx] += v * 0.5
    peak = max(1e-6, max(abs(x) for x in buf))
    return b"".join(struct.pack("<h", int(max(-1.0, min(1.0, x / peak)) * 32767 * 0.9)) for x in buf), n


def write_wav(path):
    frames, n = _synth_frames()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(frames)
    return n


def ensure_default(data_dir):
    p = Path(data_dir) / "notify.wav"
    if not p.exists():
        write_wav(p)
    return p


def resolve(cfg, data_dir):
    custom = cfg.get("sound_file")
    if custom and Path(custom).is_file():
        return Path(custom)
    return ensure_default(data_dir)

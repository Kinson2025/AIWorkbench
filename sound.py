"""Distinctive notification chimes synthesized with the stdlib only, plus sound resolution."""
import math
import struct
import wave
from pathlib import Path

SR = 44100

# name -> (notes[(freq,start,dur)], total_seconds, decay, harmonic_level)
PRESETS = {
    "清脆铃": ([(880.0, 0.0, .30), (1318.5, .10, .40), (1760.0, .20, .55)], 0.95, 3.2, 0.35),
    "柔和钟": ([(523.25, 0, .6), (659.25, .12, .7), (783.99, .24, .9)], 1.35, 1.6, 0.25),
    "上扬琶音": ([(523.25, 0, .18), (659.25, .12, .18), (783.99, .24, .18), (1046.5, .36, .4)], 0.82, 4.0, 0.30),
    "电子叮": ([(1046.5, 0, .12), (1568.0, .14, .22)], 0.42, 8.0, 0.15),
    "空灵音": ([(392.0, 0, .9), (587.33, .10, .9)], 1.45, 1.2, 0.40),
    "低鸣号": ([(196.0, 0, .5), (293.66, .18, .7)], 1.1, 2.2, 0.30),
}
DEFAULT = next(iter(PRESETS))


def _render(notes, total, decay, harm, amp=0.5):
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
            env = math.exp(-decay * t)
            v = (math.sin(2 * math.pi * freq * t)
                 + harm * math.sin(2 * math.pi * freq * 2.01 * t)) * env
            buf[idx] += v * amp
    peak = max(1e-6, max(abs(x) for x in buf))
    return b"".join(struct.pack("<h", int(max(-1.0, min(1.0, x / peak)) * 32767 * 0.9)) for x in buf), n


def write_wav(path, spec):
    notes, total, decay, harm = spec
    frames, n = _render(notes, total, decay, harm)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(frames)
    return n


def ensure(data_dir, kind=None):
    kind = kind if kind in PRESETS else DEFAULT
    p = Path(data_dir) / f"notify-{kind}.wav"
    if not p.exists():
        write_wav(p, PRESETS[kind])
    return p


def resolve(cfg, data_dir):
    custom = cfg.get("sound_file")
    if custom and Path(custom).is_file():
        return Path(custom)
    return ensure(data_dir, cfg.get("sound_kind", DEFAULT))

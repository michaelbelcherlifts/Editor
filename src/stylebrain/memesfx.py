"""Meme and comedy sound effects, all synthesised here (no download, no licence question): a sub boom for the
punchline, a record scratch for the freeze, an air horn, a spring boing, slide whistles, a dramatic three-hit
sting, a sad trombone, a bell ding, awkward crickets, a bonk, a rimshot, a wrong-answer buzzer and a deep
slow-motion drop. Our own sounds made from oscillators and noise, in the spirit of the classics, not copies.

`sfx-memes` writes them into the sound library with tags (`meme`, and what each is for), so `sfx-place` and the
arsenal pairings can find them like any other sound.
"""
from __future__ import annotations

import math
import wave
from pathlib import Path

RATE = 44100


def _t(d: float):
    import numpy as np
    return np.arange(int(RATE * d)) / RATE


def _env(n: int, attack: float = 0.005, release: float = 0.1):
    import numpy as np
    e = np.ones(n)
    a, r = max(1, int(attack * RATE)), max(1, int(release * RATE))
    e[:a] = np.linspace(0, 1, a)
    e[-r:] *= np.linspace(1, 0, r)
    return e


def _phase(freq):
    import numpy as np
    return 2 * np.pi * np.cumsum(freq) / RATE


def _saw(ph):
    import numpy as np
    return 2 * ((ph / (2 * np.pi)) % 1.0) - 1


def _noise(n: int, seed: int = 1):
    import numpy as np
    return np.random.default_rng(seed).uniform(-1, 1, n)


def _lowpass(x, cutoff: float):
    import numpy as np
    a = math.exp(-2 * math.pi * cutoff / RATE)
    try:
        from scipy.signal import lfilter
        return lfilter([1 - a], [1, -a], x)
    except ImportError:
        pass
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):                 # one-pole; the sounds are short, so a loop is fine
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def _reverb(x, decay: float = 0.4, length: float = 0.6, seed: int = 3):
    import numpy as np
    n = int(length * RATE)
    ir = _noise(n, seed) * np.exp(-np.arange(n) / RATE / (decay / 4))
    ir[0] = 1.0
    return np.convolve(x, ir * 0.15)[: len(x) + n]


def boom():
    import numpy as np
    t = _t(1.4)
    f = 48 + 70 * np.exp(-t * 18)
    x = np.sin(_phase(f)) * np.exp(-t * 2.4)
    x = np.tanh(x * 3.5) * 0.8 + 0.25 * _lowpass(_noise(len(t)), 300) * np.exp(-t * 30)
    return _reverb(x, 0.9, 0.9)


def record_scratch():
    import numpy as np
    t = _t(0.55)
    speed = np.sin(2 * np.pi * 7 * t) * (1 - t / 0.55)
    src = _lowpass(_noise(len(t), 4), 2500)
    pos = np.cumsum(speed * 3.0)
    pos = (pos - pos.min()) % (len(src) - 1)
    x = np.interp(pos, np.arange(len(src)), src) * (0.4 + np.abs(speed)) * 2.2
    return x * _env(len(t), 0.002, 0.08)


def airhorn():
    import numpy as np
    out = []
    for k, d in enumerate((0.16, 0.16, 0.55)):
        t = _t(d)
        x = sum(_saw(_phase(np.full(len(t), f))) for f in (466, 470, 698, 702, 932)) / 5
        x = np.tanh(x * 2.5) * _env(len(t), 0.01, 0.04)
        out += [x, np.zeros(int(0.06 * RATE))]
    return np.concatenate(out) * 0.7


def boing():
    import numpy as np
    t = _t(0.7)
    f = 180 + 260 * np.exp(-t * 4) + 40 * np.sin(2 * np.pi * 18 * t) * np.exp(-t * 3)
    return np.sin(_phase(f)) * np.exp(-t * 4.5) * 0.8


def slide_up():
    import numpy as np
    t = _t(0.6)
    f = 500 * 2 ** (t / 0.6 * 1.6) * (1 + 0.01 * np.sin(2 * np.pi * 6 * t))
    return (np.sin(_phase(f)) + 0.15 * _lowpass(_noise(len(t)), 4000)) * _env(len(t), 0.03, 0.08) * 0.6


def slide_down():
    import numpy as np
    return slide_up()[::-1].copy() * _env(int(0.6 * RATE), 0.03, 0.12)


def dun_dun():
    import numpy as np
    parts = []
    for f, d in ((110, 0.32), (104, 0.32), (98, 1.1)):
        t = _t(d)
        x = sum(_saw(_phase(np.full(len(t), f * m))) / m for m in (1, 2, 3))
        x = _lowpass(np.tanh(x * 1.8), 1400) * np.exp(-t * (1.2 if d > 1 else 4)) * _env(len(t), 0.004, 0.05)
        parts += [x, np.zeros(int(0.05 * RATE))]
    return _reverb(np.concatenate(parts) * 0.8, 1.2, 1.0)


def sad_trombone():
    import numpy as np
    parts = []
    for k, (f, d) in enumerate(((294, 0.38), (277, 0.38), (262, 0.38), (247, 1.1))):
        t = _t(d)
        wob = 1 + (0.03 * np.sin(2 * np.pi * 5.5 * t) if k == 3 else 0)
        x = _lowpass(_saw(_phase(f * wob * (1 - 0.02 * t))), 1100)
        parts.append(x * _env(len(t), 0.04, 0.08))
    return np.concatenate(parts) * 0.9


def ding():
    import numpy as np
    t = _t(1.6)
    x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * dcy)
            for f, a, dcy in ((1568, 0.6, 2.2), (3920, 0.25, 4), (5880, 0.12, 6), (2350, 0.2, 3)))
    return x * _env(len(t), 0.001, 0.2)


def crickets():
    import numpy as np
    out = np.zeros(int(2.4 * RATE))
    rng = np.random.default_rng(5)
    for start in np.arange(0.1, 2.2, 0.55):
        for k in range(3):
            s = int((start + k * 0.05 + rng.uniform(0, 0.01)) * RATE)
            t = _t(0.03)
            chirp = np.sin(2 * np.pi * 4600 * t) * np.sin(np.pi * t / 0.03) * 0.35
            out[s:s + len(chirp)] += chirp
    return out


def bonk():
    import numpy as np
    t = _t(0.25)
    x = np.sin(_phase(600 * np.exp(-t * 6))) * np.exp(-t * 28) + _lowpass(_noise(len(t), 9), 1800) * np.exp(-t * 60)
    return x * 0.9


def rimshot():
    import numpy as np
    def tom(f, d=0.25):
        t = _t(d)
        return np.sin(_phase(f * (1 + np.exp(-t * 30)))) * np.exp(-t * 14)
    t = _t(1.0)
    cym = _noise(len(t), 11) * np.exp(-t * 3.5)
    cym = cym - _lowpass(cym, 5000)
    gap = np.zeros(int(0.14 * RATE))
    snare = tom(220, 0.18) + _noise(int(0.18 * RATE), 12) * np.exp(-_t(0.18) * 25) * 0.6
    return np.concatenate([tom(160), gap[: int(0.02 * RATE)], snare, gap, cym * 0.7 + np.pad(tom(130, 0.25), (0, len(t) - int(0.25 * RATE))) * 0.5]) * 0.7


def buzzer():
    import numpy as np
    t = _t(0.8)
    x = np.sign(np.sin(2 * np.pi * 110 * t)) * 0.5 + np.sign(np.sin(2 * np.pi * 116 * t)) * 0.5
    return _lowpass(x, 1800) * _env(len(t), 0.005, 0.06) * 0.5


def slowmo_drop():
    import numpy as np
    t = _t(1.2)
    f = 220 * 2 ** (-t / 1.2 * 2.5)
    x = _saw(_phase(f)) * 0.5 + _lowpass(_noise(len(t), 2), 600) * 0.6
    return _reverb(_lowpass(x, 900) * _env(len(t), 0.02, 0.3), 1.0, 0.8)


SOUNDS = {
    "meme-boom": (boom, ["boom", "punchline", "reveal", "stare"]),
    "meme-scratch": (record_scratch, ["scratch", "freeze", "record", "stop"]),
    "meme-airhorn": (airhorn, ["airhorn", "hype", "win"]),
    "meme-boing": (boing, ["boing", "bounce", "joke"]),
    "meme-slide-up": (slide_up, ["slide-up", "rise", "joke"]),
    "meme-slide-down": (slide_down, ["slide-down", "fall", "fail"]),
    "meme-dun-dun": (dun_dun, ["dun-dun", "dramatic", "stakes", "reveal"]),
    "meme-sad-trombone": (sad_trombone, ["sad-trombone", "fail", "miss"]),
    "meme-ding": (ding, ["ding", "correct", "idea"]),
    "meme-crickets": (crickets, ["crickets", "awkward", "silence"]),
    "meme-bonk": (bonk, ["bonk", "hit", "joke"]),
    "meme-rimshot": (rimshot, ["rimshot", "punchline", "joke"]),
    "meme-buzzer": (buzzer, ["buzzer", "wrong", "fail"]),
    "meme-slowmo": (slowmo_drop, ["slowmo", "drop", "rewind"]),
}


def write(name: str, path: str | Path) -> Path:
    """One sound as a 16-bit mono .wav at about -16 dBFS RMS (the loud ones brought down so none jumps out of
    a mix), never peaking over -1 dBFS."""
    import numpy as np
    fn, _ = SOUNDS[name]
    x = np.asarray(fn(), np.float64)
    peak = float(np.abs(x).max()) or 1.0
    rms = float(np.sqrt(np.mean(x ** 2))) or 1.0
    x = x * min(10 ** (-1 / 20) / peak, 10 ** (-16 / 20) / rms)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    return path


def make_all(base: str | Path = ".") -> list[dict]:
    """Every meme sound into the library (tagged `meme` and by use). Returns the library items."""
    import shutil

    from .sfx import add, root
    tmp = root(base) / "_tmp_memes"
    tmp.mkdir(parents=True, exist_ok=True)
    out = []
    try:
        for name, (_, tags) in SOUNDS.items():
            out.append(add(write(name, tmp / f"{name}.wav"), ["meme"] + tags, "made-here", "stylebrain memesfx", base=base))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out

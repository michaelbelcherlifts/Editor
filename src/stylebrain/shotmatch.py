"""Match one camera's colour to another's (shot matching): two angles of the same session (phone and camera, A and
B cam) made to look like one camera before the grade goes on.

Both clips are sampled; in Lab, the other clip's lightness is mapped onto the hero's by quantiles (exposure and
contrast), and its colour by moving the a/b means and spreads onto the hero's (white balance and tint). Chroma is
never pushed up (his rule: no saturation boost): when the hero is more saturated, the other clip keeps its own
saturation and that is said. The result is a 33-point .cube saved as a look (`look-use NAME` puts it on an edit,
or load it on the clip's first node in Resolve), with how far apart the two were before and after (delta E of
their average colour).
"""
from __future__ import annotations

from pathlib import Path

from .edl import EditError

SIZE = 33


def _lab(rgb):
    """uint8 or 0..1 float RGB (N x 3) -> Lab (N x 3, L 0..100)."""
    import cv2
    import numpy as np
    x = np.asarray(rgb, np.float32)
    if x.max() > 1.5:
        x = x / 255
    return cv2.cvtColor(x.reshape(-1, 1, 3), cv2.COLOR_RGB2Lab).reshape(-1, 3)


def _rgb(lab):
    import cv2
    import numpy as np
    return np.clip(cv2.cvtColor(np.asarray(lab, np.float32).reshape(-1, 1, 3), cv2.COLOR_Lab2RGB).reshape(-1, 3), 0, 1)


def fit(hero_px, other_px, max_chroma: float = 1.0) -> dict:
    """The transform taking `other` pixels toward `hero` pixels (both N x 3 RGB)."""
    import numpy as np
    h, o = _lab(hero_px), _lab(other_px)
    qs = np.linspace(0, 100, 65)
    lq_o, lq_h = np.percentile(o[:, 0], qs), np.percentile(h[:, 0], qs)
    lq_o = np.maximum.accumulate(lq_o + np.arange(len(lq_o)) * 1e-4)        # strictly rising for interp
    mo, mh = o[:, 1:].mean(0), h[:, 1:].mean(0)
    so, sh = o[:, 1:].std(0) + 1e-3, h[:, 1:].std(0) + 1e-3
    gain = sh / so
    capped = bool((gain > max_chroma).any())
    gain = np.minimum(gain, max_chroma)
    return {"lq_o": lq_o.tolist(), "lq_h": lq_h.tolist(), "mo": mo.tolist(), "mh": mh.tolist(), "gain": gain.tolist(),
            "capped": capped}


def apply(t: dict, rgb):
    """RGB (N x 3, 0..1 or uint8) through the transform, 0..1 floats out."""
    import numpy as np
    lab = _lab(rgb)
    lab[:, 0] = np.interp(lab[:, 0], t["lq_o"], t["lq_h"])
    lab[:, 1:] = (lab[:, 1:] - np.array(t["mo"])) * np.array(t["gain"]) + np.array(t["mh"])
    return _rgb(lab)


def delta_e(a_px, b_px) -> float:
    """How far apart two clips' average colours are (CIE76 delta E of the mean Lab)."""
    import numpy as np
    return float(np.linalg.norm(_lab(a_px).mean(0) - _lab(b_px).mean(0)))


def lut(t: dict, size: int = SIZE):
    import numpy as np
    g = np.linspace(0, 1, size, dtype=np.float32)
    b, gg, r = np.meshgrid(g, g, g, indexing="ij")                      # red changes fastest
    grid = np.stack([r.ravel(), gg.ravel(), b.ravel()], 1)
    return apply(t, grid)


def _samples(video: str, samples: int = 24, start: float | None = None, end: float | None = None):
    from .media import info, read_frames
    d = info(video).duration
    a = start if start is not None else d * 0.02
    b = end if end is not None else d * 0.98
    if b <= a:
        raise EditError(f"{video}: nothing between {a:g} and {b:g} s")
    frames = read_frames(video, a, b, fps=max(samples / (b - a), 0.01), width=160)
    return frames.reshape(-1, 3)


def match(hero: str, other: str, name: str, base: str | Path = ".", samples: int = 24, bake: str | None = None,
          hero_span: tuple | None = None, other_span: tuple | None = None) -> dict:
    """Save a look that makes `other` match `hero`. Returns {look, before, after, capped, baked}."""
    from .look import apply_to_file, path_for, write_cube3d
    hp = _samples(hero, samples, *(hero_span or (None, None)))
    op = _samples(other, samples, *(other_span or (None, None)))
    t = fit(hp, op)
    path = write_cube3d(path_for(name, base), lut(t), f"match {Path(other).stem} to {Path(hero).stem}", SIZE)
    after = delta_e(hp, apply(t, op) * 255)
    out = {"look": str(path), "before": round(delta_e(hp, op), 2), "after": round(after, 2), "capped": t["capped"],
           "baked": None}
    if bake:
        out["baked"] = str(apply_to_file(other, path, bake))
    return out

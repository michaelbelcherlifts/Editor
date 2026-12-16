"""Background picks from a long gameplay (or any B-roll) recording, by script instead of looking at frames.

Michael on the X-Bow reel (10 Dec 2026): backgrounds must be sharp, moving gameplay tracked to the action, and
change with each line. `bg-pick` measures every sampled frame once (sharpness, how much moves, where it moves,
hard cuts), then finds the best stretch of each wanted length: sharp, moving but not chaos, no cut inside, no
held menu. With `--write` it cuts each pick, and `--vertical` crops a 9:16 window that follows the action.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .edl import EditError

SAMPLE_W = 320


def measure(video: str, rate: float = 6.0) -> dict:
    """Per sample: t, sharp (variance of the Laplacian), motion (mean change from the last sample, 0..255),
    centre (x of the change, 0..1), cut (a hard cut since the last sample)."""
    import cv2
    import numpy as np

    from .media import info
    i = info(video)
    h = max(2, int(round(SAMPLE_W * i.height / i.width / 2)) * 2)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", video, "-vf", f"fps={rate},scale={SAMPLE_W}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    rows, prev, prev_hist, n = [], None, None, 0
    xs = np.arange(SAMPLE_W, dtype=np.float32)
    try:
        while True:
            b = dec.stdout.read(SAMPLE_W * h)
            if len(b) < SAMPLE_W * h:
                break
            g = np.frombuffer(b, np.uint8).reshape(h, SAMPLE_W)
            sharp = float(cv2.Laplacian(g, cv2.CV_32F).var())
            hist = cv2.calcHist([g], [0], None, [32], [0, 256]).ravel()
            hist /= max(1.0, hist.sum())
            if prev is None:
                motion, centre, cut = 0.0, 0.5, False
            else:
                d = cv2.absdiff(g, prev).astype(np.float32)
                motion = float(d.mean())
                col = d.sum(0)
                centre = float((col * xs).sum() / max(1e-6, col.sum()) / SAMPLE_W) if col.sum() > 0 else 0.5
                cut = bool(0.5 * np.abs(hist - prev_hist).sum() > 0.45 and motion > 25)
            rows.append({"t": round(n / rate, 3), "sharp": sharp, "motion": motion, "centre": centre, "cut": cut})
            prev, prev_hist, n = g, hist, n + 1
    finally:
        dec.stdout.close()
        dec.wait()
    if len(rows) < 3:
        raise EditError("the recording is too short to pick from")
    return {"video": video, "rate": rate, "rows": rows, "width": i.width, "height": i.height, "duration": i.duration}


def _scores(m: dict) -> list[float]:
    """A score per sample: sharp and moving count for, a held frame and whip-fast chaos against."""
    import numpy as np
    s = np.array([r["sharp"] for r in m["rows"]], np.float32)
    mo = np.array([r["motion"] for r in m["rows"]], np.float32)
    s_n = (np.log1p(s) - np.log1p(np.median(s))) / (np.std(np.log1p(s)) + 1e-6)
    lo, hi = np.percentile(mo, 20), np.percentile(mo, 95)
    mo_n = np.clip((mo - lo) / max(1e-6, hi - lo), 0, 1.2)
    chaos = np.clip(mo - hi, 0, None) / max(1.0, hi)
    held = (mo < max(0.6, lo * 0.5)).astype(np.float32)
    return list(s_n + 1.5 * mo_n - 1.5 * chaos - 2.0 * held)


def pick(m: dict, lengths: list[float], gap: float = 1.0) -> list[dict]:
    """For each wanted length (in order), the best stretch not overlapping the ones already taken and with no
    hard cut inside. Returns [{start, end, score, sharp, motion}]."""
    import numpy as np
    rows, rate = m["rows"], m["rate"]
    sc = np.array(_scores(m), np.float32)
    cuts = np.array([r["cut"] for r in rows], bool)
    taken: list[tuple[float, float]] = []
    out = []
    for length in lengths:
        if length <= 0:
            raise EditError("every length must be positive")
        k = max(2, int(round(length * rate)))
        if k > len(rows):
            raise EditError(f"the recording is shorter than {length:.1f} s")
        best, best_i = None, None
        for i in range(0, len(rows) - k + 1):
            a, b = rows[i]["t"], rows[i]["t"] + length
            if cuts[i + 1:i + k].any():
                continue
            if any(a < tb + gap and b > ta - gap for ta, tb in taken):
                continue
            v = float(np.mean(sc[i:i + k]) + 0.5 * np.min(sc[i:i + k]))     # no dead patch inside the stretch
            if best is None or v > best:
                best, best_i = v, i
        if best_i is None:
            raise EditError(f"no clean {length:.1f} s stretch left (cuts or picks everywhere); give fewer or shorter lines")
        a = rows[best_i]["t"]
        taken.append((a, a + length))
        seg = rows[best_i:best_i + k]
        out.append({"start": round(a, 2), "end": round(a + length, 2), "score": round(best, 2), "ok": best >= 1.0,
                    "sharp": round(float(np.median([r["sharp"] for r in seg])), 1),
                    "motion": round(float(np.mean([r["motion"] for r in seg])), 2)})
    return out


def lengths_from(spec: str) -> list[float]:
    """Wanted lengths from '3.2,2.5,4' or from a lines.json ([{start, end}] or {"lines": [...]})."""
    p = Path(spec)
    if p.suffix == ".json" and p.exists():
        data = json.loads(p.read_text(encoding="utf-8"))
        lines = data.get("lines", data) if isinstance(data, dict) else data
        out = []
        for ln in lines:
            if isinstance(ln, (int, float)):
                out.append(float(ln))
            else:
                out.append(float(ln["end"]) - float(ln["start"]))
        return out
    try:
        return [float(v) for v in spec.split(",") if v.strip()]
    except ValueError:
        raise EditError("lengths are seconds like 3.2,2.5,4 or a lines.json file") from None


def follow_x(m: dict, start: float, end: float, smooth: float = 0.8) -> list[tuple[float, float]]:
    """(t, centre x) of the action from start to end, smoothed over `smooth` seconds so the crop glides."""
    import numpy as np
    rows = [r for r in m["rows"] if start - 1e-6 <= r["t"] <= end + 1e-6]
    if not rows:
        return [(0.0, 0.5)]
    xs = np.array([r["centre"] if r["motion"] > 0.8 else np.nan for r in rows], np.float32)
    if np.isnan(xs).all():
        xs[:] = 0.5
    idx = np.arange(len(xs))
    good = ~np.isnan(xs)
    xs = np.interp(idx, idx[good], xs[good])
    k = max(1, int(round(smooth * m["rate"])))
    xs = np.convolve(np.pad(xs, (k, k), mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), mode="valid")
    return [(r["t"] - start, float(x)) for r, x in zip(rows, xs)]


def write(m: dict, picks: list[dict], folder: str, vertical: bool = False, width: int = 1080, height: int = 1920) -> list[str]:
    """Cut each pick to `folder/bg-NN.mp4` (no sound). `vertical` crops a 9:16 window following the action."""
    from .media import run
    Path(folder).mkdir(parents=True, exist_ok=True)
    files = []
    for n, p in enumerate(picks, 1):
        out = str(Path(folder) / f"bg-{n:02d}.mp4")
        length = p["end"] - p["start"]
        if vertical and m["width"] / m["height"] > height / width:
            path = follow_x(m, p["start"], p["end"])
            share = (m["height"] * width / height) / m["width"]          # crop width as a share of the frame
            # piecewise-linear x over time (a point every half second), kept inside the frame
            step = max(1, int(round(m["rate"] / 2)))
            path = path[::step] + ([path[-1]] if (len(path) - 1) % step else [])
            pts = [(t, min(max(x - share / 2, 0.0), 1 - share)) for t, x in path]
            expr = f"{pts[-1][1]:.4f}"
            for (t0, a0), (t1, a1) in reversed(list(zip(pts, pts[1:]))):
                if t1 <= t0:
                    continue
                expr = f"if(lt(t,{t1:.3f}),{a0:.4f}+({a1:.4f}-{a0:.4f})*(t-{t0:.3f})/{t1 - t0:.3f},{expr})"
            vf = f"crop=w=ih*{width}/{height}:h=ih:x='({expr})*iw':y=0,scale={width}:{height},setsar=1"
        else:
            vf = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1"
        script = Path(out).with_suffix(".vf.txt")
        script.write_text(vf, encoding="utf-8")
        try:
            run(["ffmpeg", "-v", "error", "-y", "-ss", f"{p['start']}", "-t", f"{length:.3f}", "-i", m["video"],
                 "-filter_script:v", str(script), "-an", "-c:v", "libx264", "-crf", "16", "-preset", "veryfast",
                 "-pix_fmt", "yuv420p", out])
        finally:
            script.unlink(missing_ok=True)
        files.append(out)
    return files

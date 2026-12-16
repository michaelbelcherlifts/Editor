"""Object wipe: something big passes the lens (a person walking past, a plate carried across, a pillar in a dolly
move, his own arm) and the next clip appears behind it, so the object itself is the wipe.

`passes(clip)` finds those moments: stretches where a large part of the frame moves together across it, with
the direction it travels. `wipe(a, b, at, ...)` makes the transition: while the object crosses, the next clip
fills the side it has already passed (its trailing edge, never going back), the object stays on top from the
first clip, and once it has left the frame it is all the next clip.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .edl import EditError

SMALL = 160


def _motion(video: str, width: int = SMALL):
    """Per frame: the moving mask (small, 0/1), its share of the frame and its centre x (0..1)."""
    import cv2
    import numpy as np

    from .media import info
    i = info(video)
    h = max(2, int(round(width * i.height / i.width)))
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", video, "-vf", f"scale={width}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    prev, bg, rows = None, None, []
    try:
        while True:
            b = dec.stdout.read(width * h)
            if len(b) < width * h:
                break
            g = cv2.GaussianBlur(np.frombuffer(b, np.uint8).reshape(h, width).astype(np.float32), (0, 0), 1.5)
            if prev is None:
                m = np.zeros((h, width), np.uint8)
                bg = g.copy()
            else:
                # what moved since the last frame, and what differs from the slowly learnt background (a big
                # flat object barely changes from frame to frame inside its outline, but it is not the background)
                moved = np.abs(g - prev) > 18
                if moved.mean() > 0.6:                 # a hard cut in the clip, not an object: learn the new shot
                    bg = g.copy()
                    rows.append((np.zeros((h, width), np.uint8), 0.0, 0.5))
                    prev = g
                    continue
                m = (moved | (np.abs(g - bg) > 28)).astype(np.uint8)
                m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
                m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
                still = m == 0
                bg[still] = bg[still] * 0.9 + g[still] * 0.1
                n, labels, stats, _ = cv2.connectedComponentsWithStats(m)     # the object: the biggest blob only
                m = (labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8) if n > 1 else m
            prev = g
            cov = float(m.mean())
            cx = float((np.arange(width)[None, :] * m).sum() / max(1, m.sum()) / width) if m.any() else 0.5
            rows.append((m, cov, cx))
    finally:
        dec.stdout.close()
        dec.wait()
    return rows, (i.fps or 30)


def passes(video: str, min_cover: float = 0.18, min_frames: int = 4) -> list[dict]:
    """The moments something big crosses the frame: [{start, end, peak, cover, direction}] (s), best first."""
    rows, fps = _motion(video)
    out, k = [], 0
    while k < len(rows):
        if rows[k][1] < min_cover:
            k += 1
            continue
        j = k
        lo = hi = rows[k][2]
        while j + 1 < len(rows) and rows[j + 1][1] >= min_cover * 0.25:     # until it has left the frame
            x = rows[j + 1][2]
            # what it left behind can linger in the learnt background; when the middle of the moving area turns
            # back the way it came, the object itself has gone
            if (hi - lo > 0.12) and ((rows[k][2] <= lo + 0.01 and x < hi - 0.06) or (rows[k][2] >= hi - 0.01 and x > lo + 0.06)):
                break
            lo, hi = min(lo, x), max(hi, x)
            j += 1
        if j - k + 1 >= min_frames:
            xs = [rows[n][2] for n in range(k, j + 1)]
            travel = xs[-1] - xs[0]
            if abs(travel) > 0.12:                     # it really goes across, not someone moving in place
                peak = max(range(k, j + 1), key=lambda n: rows[n][1])
                if out and k / fps - out[-1]["end"] < 2.5 / fps and (travel > 0) != (out[-1]["direction"] == "right"):
                    k = j + 1                          # the trace a pass leaves behind, not a second object
                    continue
                out.append({"start": round(k / fps, 3), "end": round((j + 1) / fps, 3), "peak": round(peak / fps, 3),
                            "cover": round(max(rows[n][1] for n in range(k, j + 1)), 3),
                            "direction": "right" if travel > 0 else "left"})
        k = j + 1
    return sorted(out, key=lambda p: -p["cover"])


def wipe(a: str, b: str, out: str, at: float | None = None, end: float | None = None, direction: str | None = None,
         soft: float = 0.02) -> dict:
    """A and B joined by an object wipe over the pass from `at` to `end` in A (found with `passes` when not given).
    B starts playing at `at`. Sound: A to the middle of the pass, then B. Returns {out, at, end, direction}."""
    import cv2
    import numpy as np

    from .media import has_audio, info
    if at is None or end is None or direction is None:
        found = passes(a)
        if at is not None:
            found = sorted(found, key=lambda p: abs(p["start"] - at)) or found
        if not found:
            raise EditError("nothing big crosses the frame in A: give --at, --end and --direction, or pick another clip")
        p = found[0]
        at = p["start"] if at is None else at
        end = p["end"] if end is None else end
        direction = direction or p["direction"]
    if direction not in ("left", "right"):
        raise EditError("direction is left or right (the way the object travels)")
    if end <= at:
        raise EditError("the pass ends after it starts")
    rows, fps = _motion(a)
    ia = info(a)
    w, h = ia.width - ia.width % 2, ia.height - ia.height % 2
    n0, n1 = int(round(at * fps)), int(round(end * fps))
    nb = int(round(info(b).duration * fps))
    total = n0 + nb
    dec_a = subprocess.Popen(["ffmpeg", "-v", "error", "-i", a, "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt",
                              "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    dec_b = subprocess.Popen(["ffmpeg", "-v", "error", "-i", b, "-vf",
                              f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps:g}",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    tmp = str(Path(out).with_suffix(".video.mp4"))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                            "-r", f"{fps:g}", "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "medium",
                            "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    size = w * h * 3
    xs = np.arange(w, dtype=np.float32)[None, :] / w
    edge = 0.0                                        # how far across the trailing edge has come (0..1), only forward
    written, last_a = 0, None
    try:
        for n in range(total):
            fa = None
            if n <= n1:
                buf = dec_a.stdout.read(size)
                fa = np.frombuffer(buf, np.uint8).reshape(h, w, 3) if len(buf) == size else last_a
                last_a = fa
            fb = None
            if n >= n0:
                buf = dec_b.stdout.read(size)
                if len(buf) < size:
                    break
                fb = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            if n < n0:
                frame = fa
            elif n >= n1 or fa is None:
                frame = fb
            else:
                m, cov, _ = rows[min(n, len(rows) - 1)]
                cols = m.mean(0)
                on = np.where(cols > 0.25)[0]
                if on.size:
                    trail = on.min() / m.shape[1] if direction == "right" else 1 - (on.max() + 1) / m.shape[1]
                    edge = max(edge, float(trail))
                k = (n - n0) / max(1, n1 - n0)
                edge = max(edge, k ** 3 * 0.5)                  # never stalls: it is gone by the end of the pass
                u = xs if direction == "right" else 1 - xs
                show_b = np.clip((edge - u) / max(soft, 1e-3) + 0.5, 0, 1)
                obj = cv2.resize(m.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
                obj = cv2.GaussianBlur(obj, (0, 0), max(1.0, w / 300))
                mix = np.clip(show_b * (1 - obj), 0, 1)[..., None]
                frame = (fa * (1 - mix) + fb * mix + 0.5).astype(np.uint8)
            if frame is None:
                break
            enc.stdin.write(np.ascontiguousarray(frame).tobytes())
            written += 1
    finally:
        for d in (dec_a, dec_b):
            d.stdout.close()
            d.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0 or written == 0:
        raise EditError("could not write the object wipe")
    length = written / fps
    mid = (at + end) / 2
    ins, parts = ["-i", tmp], []
    if has_audio(a):
        ins += ["-i", a]
        parts.append(f"[1:a]atrim=0:{mid:.4f},asetpts=PTS-STARTPTS,aresample=48000[a0]")
    else:
        parts.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{mid:.4f}[a0]")
    if has_audio(b):
        ins += ["-i", b]
        parts.append(f"[{len(ins) // 2 - 1}:a]atrim={mid - at:.4f},asetpts=PTS-STARTPTS,aresample=48000[a1]")
    else:
        parts.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{max(0.01, length - mid):.4f}[a1]")
    parts.append("[a0][a1]concat=n=2:v=0:a=1[aout]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(parts), "-map", "0:v", "-map",
                    "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{length:.4f}", out], check=True)
    Path(tmp).unlink(missing_ok=True)
    return {"out": out, "at": round(at, 3), "end": round(end, 3), "direction": direction, "length": round(length, 3)}

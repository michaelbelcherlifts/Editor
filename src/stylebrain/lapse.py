"""Time-lapse, hyperlapse and stabilisation (Michael's checklist, 7 Dec 2026: "a whole workout or meal prep
compressed", "moving time-lapse through the gym", "clean up handheld footage").

- `timelapse`: keep one frame in N; with `blend` the frames skipped in between are averaged in, so movement smears
  like a long shutter instead of strobing (people walking become trails, the bar path a ribbon).
- `stabilise`: finds corners in each frame, follows them to the next (optical flow), works out how the camera moved
  (shift, turn and zoom), smooths that path and moves each frame back onto the smooth one, zoomed in just enough that
  no edge shows. `lock` holds the camera still (a tripod), `smooth` keeps the walk and takes out the shake.
- `hyperlapse`: stabilise, then time-lapse (a walk through the gym at 8x that glides).

All local (OpenCV and ffmpeg). Sound is dropped from a time-lapse (put music or a riser under it). Resolve does the
same with Clip Speed (or Retime Process: Frame Blend) and the Stabilizer in the Inspector (Mode Perspective or
Similarity, Camera Lock for `lock`); `RESOLVE` says so for each.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .edl import EditError

RESOLVE = {
    "timelapse": "Inspector > Speed Change > Speed % (e.g. 800%), Retime Process Frame Blend for the smeared look; "
                 "or Change Clip Speed (R).",
    "stabilise": "Inspector > Stabilization: Mode Similarity (Perspective for walking shots), Smooth 0.3-0.6, Strength 1, "
                 "Zoom on; tick Camera Lock for a locked-off tripod look; press Stabilize.",
    "hyperlapse": "Stabilize the clip first (Similarity, Smooth 0.8), then Speed Change 800-1600% with Frame Blend.",
}


def timelapse(src: str, out: str, speed: float = 8.0, blend: float = 1.0, max_width: int = 1080) -> dict:
    """The clip `speed` times faster, silent. `blend` 0 keeps only every Nth frame; 1 averages all the frames
    between them in (a long-shutter smear)."""
    from .bake import _VIDEO_OUT
    from .media import info, run
    if speed < 1.5:
        raise EditError("a time-lapse is at least 1.5x; use `speed` for gentle changes")
    i = info(src)
    n = max(2, int(round(speed)))
    w = min(max_width, i.width)
    vf = [f"scale={w}:-2"]
    if blend > 0:
        k = max(2, int(round(n * min(1.0, blend))))
        vf.append(f"tmix=frames={k}")
    # framestep keeps 1 frame in n; the timestamps still count source time, so they are divided by the speed
    vf += [f"framestep={n}", f"setpts=(PTS-STARTPTS)/{speed:g}", f"fps={i.fps or 30:g}"]
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-v", "error", "-y", "-i", src, "-an", "-vf", ",".join(vf)] + _VIDEO_OUT + [out])
    return {"out": out, "length": round(info(out).duration, 3), "speed": speed}


def motion(src: str, max_width: int = 480):
    """How the camera moved from each frame to the next: (dx, dy, turn in radians, log zoom) per frame, measured on
    a small grey copy, in shares of the width."""
    import cv2
    import numpy as np

    from .media import info
    i = info(src)
    w = min(max_width, i.width)
    h = int(round(i.height * w / i.width / 2) * 2)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    frames = [np.frombuffer(raw[k:k + w * h], np.uint8).reshape(h, w) for k in range(0, len(raw) - w * h + 1, w * h)]
    steps = [(0.0, 0.0, 0.0, 0.0)]
    cuts = [0]
    for k, (a, b) in enumerate(zip(frames, frames[1:]), 1):
        if float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean()) > 35:     # a cut: a new shot starts here
            steps.append((0.0, 0.0, 0.0, 0.0))
            cuts.append(k)
            continue
        pts = cv2.goodFeaturesToTrack(a, maxCorners=300, qualityLevel=0.01, minDistance=8, blockSize=3)
        m = None
        if pts is not None and len(pts) >= 8:
            nxt, ok, _ = cv2.calcOpticalFlowPyrLK(a, b, pts, None)
            good = ok.reshape(-1) == 1
            if good.sum() >= 8:
                m, keep = cv2.estimateAffinePartial2D(pts[good], nxt[good], method=cv2.RANSAC, ransacReprojThreshold=2.0)
                if m is not None and keep is not None and keep.sum() < 0.3 * len(pts):
                    m = None                        # too few points agree: not a camera move we can trust
        if m is None:
            steps.append((0.0, 0.0, 0.0, 0.0))
            if pts is None or len(pts) < 8:
                cuts.append(k)
            continue
        turn = float(np.arctan2(m[1, 0], m[0, 0]))
        zoom = float(np.log(max(1e-6, np.hypot(m[0, 0], m[1, 0]))))
        steps.append((float(m[0, 2]) / w, float(m[1, 2]) / w, turn, zoom))
    return np.array(steps), (w, h), sorted(set(cuts))


def _smooth(path, radius: int):
    import numpy as np
    if radius <= 0:
        return path.copy()
    k = np.ones(2 * radius + 1) / (2 * radius + 1)
    out = np.empty_like(path)
    for c in range(path.shape[1]):
        padded = np.pad(path[:, c], radius, mode="edge")
        out[:, c] = np.convolve(padded, k, mode="valid")
    return out


def stabilise(src: str, out: str, mode: str = "smooth", smooth: float = 1.0, max_zoom: float = 1.25,
              max_width: int = 1080) -> dict:
    """The clip steadied. mode "smooth" keeps the camera's journey (smoothed over `smooth` seconds), "lock" holds
    it still. Zoomed just enough to hide the edges, never more than `max_zoom`. Sound kept."""
    import cv2
    import numpy as np

    from .bake import _VIDEO_OUT
    from .media import has_audio, info
    if mode not in ("smooth", "lock"):
        raise EditError("mode is smooth or lock")
    i = info(src)
    fps = i.fps or 30
    steps, _, cuts = motion(src)
    path = np.cumsum(steps, axis=0)
    target = np.zeros_like(path)
    for a, b in zip(cuts, cuts[1:] + [len(path)]):          # each shot on its own: a cut never pulls the next one
        seg = path[a:b]
        target[a:b] = seg[:1].repeat(len(seg), 0) if mode == "lock" else _smooth(seg, int(round(smooth * fps / 2)))
    fix = target - path                                   # how far to move each frame back
    w = min(max_width, i.width)
    h = int(round(i.height * w / i.width / 2) * 2)
    w -= w % 2
    need = 1.0                                            # the zoom that hides every frame's edges
    for dx, dy, turn, _ in fix:
        need = max(need, 1 + 2 * max(abs(dx), abs(dy) * w / h) + abs(turn) * (w + h) / max(w, h))
    zoom = min(max_zoom, need)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt",
                            "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    tmp = str(Path(out).with_suffix(".video.mp4"))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                            "-r", f"{fps:g}", "-i", "-"] + _VIDEO_OUT + [tmp], stdin=subprocess.PIPE)
    size, n = w * h * 3, 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            dx, dy, turn, lz = fix[min(n, len(fix) - 1)]
            m = cv2.getRotationMatrix2D((w / 2, h / 2), -np.degrees(turn), zoom * float(np.exp(lz)))
            m[0, 2] += dx * w * zoom
            m[1, 2] += dy * w * zoom
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            enc.stdin.write(cv2.warpAffine(f, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101).tobytes())
            n += 1
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    from .media import run
    if has_audio(src):
        run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-i", src, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
             "-c:a", "aac", "-b:a", "192k", "-shortest", out])
    else:
        run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-c", "copy", out])
    Path(tmp).unlink(missing_ok=True)
    shake_before = float(np.abs(np.diff(path[:, :2], axis=0)).mean()) if len(path) > 1 else 0.0
    shake_after = float(np.abs(np.diff(target[:, :2], axis=0)).mean()) if len(target) > 1 else 0.0
    return {"out": out, "zoom": round(zoom, 3), "wanted": round(need, 3), "frames": n, "shots": len(cuts),
            "shake_before": round(shake_before * 1000, 2), "shake_after": round(shake_after * 1000, 2)}


def hyperlapse(src: str, out: str, speed: float = 8.0, smooth: float = 2.0, blend: float = 0.5) -> dict:
    """Stabilise (smoothed over `smooth` seconds), then time-lapse."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        s = stabilise(src, str(Path(tmp) / "steady.mp4"), "smooth", smooth)
        r = timelapse(str(Path(tmp) / "steady.mp4"), out, speed, blend)
    return {**r, "zoom": s["zoom"]}

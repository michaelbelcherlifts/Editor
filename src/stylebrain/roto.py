"""Rotoscoping: him cut out of every frame at full size, for compositing in DaVinci or here.

The person mask (MediaPipe, at a small size) is brought up to the picture's full size with a guided filter (the
picture itself steers the edge, so hair, fingers and the bar's knurl follow the real outline instead of a blurry
blob), steadied over time so the edge does not crawl, then choked or grown and feathered to taste. With two
people `who` keeps the left or right one (`keyframe --who` uses the same picking).

Outputs (`MODES`): `cutout` (him on transparency: ProRes 4444 .mov, for a track above anything in Resolve),
`matte` (the black-and-white matte as an .mp4, for a Fusion Matte Control or a Resolve external matte), `bg`
(him over a new picture or clip, here).
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .edl import EditError

MODES = ("cutout", "matte", "bg")


def _box(x, r: int):
    import cv2
    return cv2.boxFilter(x, -1, (2 * r + 1, 2 * r + 1), borderType=cv2.BORDER_REFLECT)


def guided(guide, p, r: int = 8, eps: float = 1e-3):
    """He et al.'s guided filter: `p` (the coarse matte, 0..1) made to follow the edges of `guide` (grey 0..1)."""
    mean_i, mean_p = _box(guide, r), _box(p, r)
    cov = _box(guide * p, r) - mean_i * mean_p
    var = _box(guide * guide, r) - mean_i * mean_i
    a = cov / (var + eps)
    b = mean_p - a * mean_i
    return _box(a, r) * guide + _box(b, r)


def refine(frame, coarse, choke: float = 0.0, feather: float = 1.5, r: int | None = None):
    """A full-size matte (H x W float 0..1) from a coarse one (any size) and the frame (uint8 RGB)."""
    import cv2
    import numpy as np
    h, w = frame.shape[:2]
    m = cv2.resize(coarse.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    grey = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
    # the guided filter at half size (the same edge, a quarter of the work), then up again
    hs, ws = max(2, h // 2), max(2, w // 2)
    g2, m2 = cv2.resize(grey, (ws, hs), interpolation=cv2.INTER_AREA), cv2.resize(m, (ws, hs), interpolation=cv2.INTER_AREA)
    rr = r or max(2, int(min(hs, ws) / 90))
    m2 = guided(g2, m2, rr, 2e-3)
    m = cv2.resize(m2, (w, h), interpolation=cv2.INTER_LINEAR)
    m = np.clip((m - 0.5) * 3.0 + 0.5, 0, 1)                 # firm the inside and outside, keep a soft edge band
    if choke:
        k = max(1, int(abs(choke)))
        se = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1))
        m = cv2.erode(m, se) if choke > 0 else cv2.dilate(m, se)
    if feather > 0:
        m = cv2.GaussianBlur(m, (0, 0), feather)
    return np.clip(m, 0, 1)


def roto(src: str, out: str, mode: str = "cutout", bg: str | None = None, who: str = "both", choke: float = 0.0,
         feather: float = 1.5, steady: float = 0.5, start: float = 0.0, end: float | None = None,
         max_width: int = 1080) -> dict:
    """Him rotoscoped out of `src` from `start` to `end`. Returns {out, frames, coverage} (coverage: the share
    of frames where someone was found)."""
    import numpy as np

    from .media import has_audio, info
    from .moves import pick_person
    from .people import _segmenter
    if mode not in MODES:
        raise EditError(f"mode is one of {', '.join(MODES)}")
    if mode == "bg" and not bg:
        raise EditError("mode bg needs --bg PICTURE or CLIP")
    if mode == "cutout" and not out.lower().endswith(".mov"):
        raise EditError("a cutout keeps its transparency in a .mov (ProRes 4444)")
    i = info(src)
    fps = i.fps or 30
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    stop = end if end is not None else i.duration
    span = ["-ss", f"{start:.4f}", "-t", f"{max(0.05, stop - start):.4f}"]
    dec = subprocess.Popen(["ffmpeg", "-v", "error", *span, "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    under = None
    if mode == "bg":
        under = subprocess.Popen(["ffmpeg", "-v", "error", "-stream_loop", "-1", "-i", bg, "-vf",
                                  f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps:g}",
                                  "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    tmp = str(Path(out).with_suffix(".video" + Path(out).suffix)) if mode == "bg" else out
    if mode == "cutout":
        pix, codec = "rgba", ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"]
    elif mode == "matte":
        pix, codec = "gray", ["-c:v", "libx264", "-crf", "12", "-preset", "medium", "-pix_fmt", "yuv420p"]
    else:
        pix, codec = "rgb24", ["-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p"]
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", pix, "-s", f"{w}x{h}",
                            "-r", f"{fps:g}", "-i", "-", *codec, tmp], stdin=subprocess.PIPE)
    mp, seg = _segmenter(True)
    import cv2
    size, n, found, prev = w * h * 3, 0, 0, None
    sw = 256
    sh = max(2, int(sw * h / w))
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            frame = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            small = np.ascontiguousarray(cv2.resize(frame, (sw, sh), interpolation=cv2.INTER_AREA))
            r = seg.segment_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=small), int(n * 1000 / fps))
            c = 1 - np.squeeze(r.confidence_masks[0].numpy_view())
            if who != "both":
                c = pick_person(c, who)
            if prev is not None and steady > 0:            # steadied: the edge holds still where he does
                c = steady * prev + (1 - steady) * c
            prev = c
            if c.mean() > 0.005:
                found += 1
            m = refine(frame, c, choke, feather)
            if mode == "cutout":
                pic = np.dstack([frame, (m * 255 + 0.5).astype(np.uint8)])
            elif mode == "matte":
                pic = (m * 255 + 0.5).astype(np.uint8)
            else:
                ub = under.stdout.read(size)
                if len(ub) < size:
                    ub = bytes(size)
                back = np.frombuffer(ub, np.uint8).reshape(h, w, 3).astype(np.float32)
                pic = (frame * m[..., None] + back * (1 - m[..., None]) + 0.5).astype(np.uint8)
            enc.stdin.write(np.ascontiguousarray(pic).tobytes())
            n += 1
    finally:
        seg.close()
        dec.stdout.close()
        dec.wait()
        if under is not None:
            under.kill()
            under.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0 or n == 0:
        raise EditError("could not write the roto")
    if mode == "bg":
        if has_audio(src):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, *span, "-i", src, "-map", "0:v", "-map", "1:a",
                            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
            Path(tmp).unlink(missing_ok=True)
        else:
            Path(tmp).replace(out)
    return {"out": out, "frames": n, "coverage": round(found / n, 3)}

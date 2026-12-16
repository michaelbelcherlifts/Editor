"""Animated logos and stingers: his logo (a PNG, or his initials or name set in one of our fonts) revealed with
a move, on its own (a transparent .mov to drop on a track in DaVinci), over a clip, or as a stinger
transition (a coloured panel sweeps across the cut with the logo on it and leaves on the next clip).

Reveals (`STYLES`): pop (scales in past full size and settles, a ring flashes out), shine (fades in, then a
light sweeps across it), glitch (RGB-split and sliced, then settles clean), stamp (slams down from big with a
frame shake), sweep (wiped on from the left behind a glowing edge), spin (spins in from small with motion
blur), flicker (neon sign striking on). Each holds, then leaves (scale down and fade) unless --hold-out.
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

from .edl import EditError

FONTS = Path(__file__).parent / "fonts"
STYLES = ("pop", "shine", "glitch", "stamp", "sweep", "spin", "flicker")
RESOLVE = {
    "pop": "Fusion: Text+ or the logo in a Transform, Size keyed 0 > 1.15 > 1.0 (ease out, back), plus an Ellipse "
           "mask ring with Size keyed up and Gain down.",
    "shine": "Fusion: logo Merge over, a thin white Rectangle mask (angled 30 degrees) keyed across, masked by the "
             "logo's alpha (Bitmap mask) and merged in Screen.",
    "glitch": "Fusion: Transform with jitter, Channel Booleans splitting red and blue a few pixels, keyed off after "
              "8 frames; or Effects > Glitch on the Edit page.",
    "stamp": "Fusion: Transform Size keyed 2.6 > 1.0 over 4 frames (ease in), then Camera Shake for 6 frames.",
    "sweep": "Fusion: a Rectangle mask keyed left to right revealing the logo, with a soft white line riding the edge "
             "(a second thin Rectangle, Glow after it).",
    "spin": "Fusion: Transform Angle keyed -360 > 0 and Size 0.2 > 1.0 (ease out), Motion Blur on in the Transform.",
    "flicker": "Fusion: Brightness keyed on/off for 10 frames like a neon tube striking, then Soft Glow.",
}


def _font(name: str | None) -> str:
    files = sorted(FONTS.glob("*.ttf")) + sorted(FONTS.glob("*.otf"))
    if not files:
        raise EditError("no fonts in src/stylebrain/fonts")
    if not name:
        name = "anton"
    for f in files:
        if f.stem.lower() == name.lower().replace("-", "").replace("_", ""):
            return str(f)
    for f in files:
        if name.lower() in f.stem.lower():
            return str(f)
    raise EditError(f"no font '{name}': {', '.join(f.stem for f in files)}")


def _hex(c: str):
    c = c.lstrip("#")
    if len(c) != 6:
        raise EditError("a colour is #rrggbb")
    return tuple(int(c[k:k + 2], 16) for k in (0, 2, 4))


def logo_rgba(logo: str | None = None, text: str | None = None, font: str | None = None, colour: str = "#ffffff",
              outline: str | None = None, width: int = 540):
    """The logo as an RGBA uint8 array `width` pixels wide: a PNG (its own alpha; a picture with none keeps its
    box) or `text` set in one of our fonts."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    if logo:
        if not Path(logo).exists():
            raise EditError(f"no logo at {logo}")
        im = Image.open(logo).convert("RGBA")
    elif text:
        size = 400
        f = ImageFont.truetype(_font(font), size)
        stroke = max(0, size // 22) if outline else 0
        box = ImageDraw.Draw(Image.new("RGBA", (8, 8))).textbbox((0, 0), text, font=f, stroke_width=stroke)
        im = Image.new("RGBA", (box[2] - box[0] + 40, box[3] - box[1] + 40), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((20 - box[0], 20 - box[1]), text, font=f, fill=_hex(colour) + (255,),
                                stroke_width=stroke, stroke_fill=(_hex(outline) + (255,)) if outline else None)
    else:
        raise EditError("give --logo PNG or --text WORDS")
    h = max(2, int(round(im.height * width / im.width)))
    return np.array(im.resize((width, h), Image.LANCZOS))


def _ease_back(t: float, s: float = 1.9) -> float:
    t = min(1.0, max(0.0, t)) - 1
    return t * t * ((s + 1) * t + s) + 1


def _ease_out(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def _ease_in(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t ** 3


def frame_layer(lg, style: str, t: float, dur: float, w: int, h: int, cx: float = 0.5, cy: float = 0.5,
                glow: str = "#ffffff", hold_out: bool = False, seed: int = 7):
    """The logo layer at time t (s) of a reveal lasting `dur`: an RGBA float frame (premultiplied), plus a frame
    shake (dx, dy) in pixels for the whole picture (stamp)."""
    import cv2
    import numpy as np
    if style not in STYLES:
        raise EditError(f"style is one of {', '.join(STYLES)}")
    fps_in = 0.45 if style in ("shine", "sweep", "flicker") else 0.32       # how long the entry takes
    scale, rot, alpha, rgb, slices, shake = 1.0, 0.0, 1.0, 0.0, 0, (0.0, 0.0)
    u = t / fps_in
    if style == "pop":
        scale = max(0.0, _ease_back(u))
        alpha = min(1.0, u * 3)
    elif style == "stamp":
        scale = 2.6 - 1.6 * _ease_in(u * 1.4)
        alpha = min(1.0, u * 4)
        k = (t - fps_in / 1.4) * 30
        if 0 <= k < 7:
            amp = 18 * (1 - k / 7)
            rng = np.random.default_rng(int(k) + seed)
            shake = tuple(float(v) for v in rng.uniform(-amp, amp, 2))
    elif style == "spin":
        e = _ease_out(u)
        scale, rot, alpha = 0.2 + 0.8 * e, -360 * (1 - e), min(1.0, u * 2.5)
    elif style == "glitch":
        alpha = 1.0 if u > 0.05 else 0.0
        if u < 1.0:
            rgb, slices = 0.03 * (1 - u), 6
    elif style in ("shine", "sweep"):
        alpha = min(1.0, u * 1.6) if style == "shine" else 1.0
    elif style == "flicker":
        pattern = [0, 1, 0, 0, 1, 1, 0, 1, 0.4, 1, 1, 0, 1]
        k = int(t * 30)
        alpha = float(pattern[k]) if k < len(pattern) else 1.0
    out_len = 0.28
    if not hold_out and t > dur - out_len:
        v = (t - (dur - out_len)) / out_len
        scale *= 1 - 0.35 * _ease_in(v)
        alpha *= 1 - _ease_in(v)
    lh, lw = lg.shape[:2]
    src = lg.astype(np.float32) / 255
    src[..., :3] *= src[..., 3:4]                                          # premultiply
    if style == "sweep" and u < 1.2:
        edge = _ease_out(u / 1.2) * (lw + 60) - 30
        xs = np.arange(lw, dtype=np.float32)
        reveal = np.clip((edge - xs) / 6 + 0.5, 0, 1)[None, :, None]
        src = src * reveal
        line = np.exp(-((xs - edge) / 10) ** 2)[None, :, None] * (lg[..., 3:4].astype(np.float32) / 255 > 0.05)
        g = np.array(_hex(glow), np.float32) / 255
        src[..., :3] += line[..., 0:1] * g * 0.9
        src[..., 3:4] = np.maximum(src[..., 3:4], line[..., 0:1] * 0.9)
    if style == "shine" and 0.35 < t < 0.35 + 0.55:
        v = (t - 0.35) / 0.55
        ys, xs = np.mgrid[0:lh, 0:lw].astype(np.float32)
        band = (xs + ys * 0.55) / (lw + lh * 0.55)
        light = np.exp(-((band - (v * 1.4 - 0.2)) / 0.05) ** 2)[..., None]
        src[..., :3] = src[..., :3] + light * src[..., 3:4] * (1 - src[..., :3]) * 0.95
    m = cv2.getRotationMatrix2D((lw / 2, lh / 2), -rot, scale)
    m[0, 2] += cx * w - lw / 2
    m[1, 2] += cy * h - lh / 2
    layer = cv2.warpAffine(src, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    if rgb > 0:
        d = int(round(rgb * w))
        layer[..., 0] = np.roll(layer[..., 0], d, axis=1)
        layer[..., 2] = np.roll(layer[..., 2], -d, axis=1)
    if slices:
        rng = np.random.default_rng(int(t * 30) + seed)
        top, bottom = int(cy * h - lh * scale / 2), int(cy * h + lh * scale / 2)
        for _ in range(slices):
            y0 = int(rng.uniform(top, max(top + 1, bottom)))
            y1 = min(h, y0 + int(rng.uniform(4, 30)))
            layer[y0:y1] = np.roll(layer[y0:y1], int(rng.uniform(-40, 40)), axis=1)
    if style == "pop" and 0.12 < t < 0.6:                                  # a ring flashes out behind it
        v = (t - 0.12) / 0.48
        ys, xs = np.ogrid[0:h, 0:w]
        r = (0.25 + 0.55 * _ease_out(v)) * max(lw, lh) * 0.8
        d = np.sqrt((xs - cx * w) ** 2 + (ys - cy * h) ** 2)
        ring = np.exp(-((d - r) / (6 + 10 * v)) ** 2) * (1 - v)
        g = np.array(_hex(glow), np.float32) / 255
        a = ring[..., None].astype(np.float32) * 0.9
        layer[..., :3] = layer[..., :3] + (g * a) * (1 - layer[..., 3:4])
        layer[..., 3:4] = layer[..., 3:4] + a * (1 - layer[..., 3:4])
    if style == "flicker" and alpha > 0.5:                                 # neon glow round the letters
        glow_a = cv2.GaussianBlur(layer[..., 3], (0, 0), sigmaX=max(2, lw / 40)) * 0.8
        g = np.array(_hex(glow), np.float32) / 255
        under = (1 - layer[..., 3:4])
        layer[..., :3] = layer[..., :3] + g * glow_a[..., None] * under
        layer[..., 3] = layer[..., 3] + glow_a * under[..., 0]
    return np.clip(layer * alpha, 0, 1), shake


def _probe(path: str):
    from .media import info
    return info(path)


def make(out: str, logo: str | None = None, text: str | None = None, style: str = "pop", dur: float = 1.6,
         size: float = 0.5, over: str | None = None, at: float = 0.0, bg: str | None = None, font: str | None = None,
         colour: str = "#ffffff", outline: str | None = None, glow: str = "#ffffff", y: float = 0.5,
         width: int = 1080, height: int = 1920, fps: float = 30.0, hold_out: bool = False) -> dict:
    """The reveal on its own (a transparent .mov, ProRes 4444, unless `bg` gives a colour) or over a clip from
    `at` (the clip's sound kept). Returns {out, frames, length}."""
    import numpy as np
    if style not in STYLES:
        raise EditError(f"style is one of {', '.join(STYLES)}")
    src = None
    total = int(round(dur * fps))
    if over:
        i = _probe(over)
        fps = i.fps or fps
        width, height = i.width - i.width % 2, i.height - i.height % 2
        total = int(round(i.duration * fps))
        src = subprocess.Popen(["ffmpeg", "-v", "error", "-i", over, "-vf", f"scale={width}:{height}", "-f", "rawvideo",
                                "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    lg = logo_rgba(logo, text, font, colour, outline, int(width * size))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    alpha_out = src is None and not bg
    if alpha_out and not out.lower().endswith(".mov"):
        raise EditError("a transparent logo is a .mov (ProRes 4444); give --bg COLOUR for an .mp4")
    tmp = str(Path(out).with_suffix(".video" + Path(out).suffix)) if src is not None else out
    codec = (["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"] if alpha_out
             else ["-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p"])
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba" if alpha_out else "rgb24",
                            "-s", f"{width}x{height}", "-r", f"{fps:g}", "-i", "-"] + codec + [tmp], stdin=subprocess.PIPE)
    base_col = np.array(_hex(bg), np.float32) / 255 if bg else None
    size_px = width * height * 3
    written = 0
    try:
        for n in range(total):
            t = n / fps
            if src is not None:
                buf = src.stdout.read(size_px)
                if len(buf) < size_px:
                    break
                base = np.frombuffer(buf, np.uint8).reshape(height, width, 3).astype(np.float32) / 255
            elif base_col is not None:
                base = np.broadcast_to(base_col, (height, width, 3)).copy()
            else:
                base = None
            u = t - at
            if 0 <= u < dur:
                layer, (dx, dy) = frame_layer(lg, style, u, dur, width, height, 0.5, y, glow, hold_out)
                if base is None:
                    a = layer[..., 3:4]
                    rgb = np.where(a > 1e-4, layer[..., :3] / np.maximum(a, 1e-4), 0)
                    frame = np.concatenate([rgb, a], axis=2)
                else:
                    if dx or dy:
                        import cv2
                        base = cv2.warpAffine(base, np.float32([[1, 0, dx], [0, 1, dy]]), (width, height),
                                              borderMode=cv2.BORDER_REFLECT)
                    frame = layer[..., :3] + base * (1 - layer[..., 3:4])
            elif base is None:
                frame = np.zeros((height, width, 4), np.float32)
            else:
                frame = base
            enc.stdin.write((np.clip(frame, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
            written += 1
    finally:
        if src is not None:
            src.stdout.close()
            src.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0 or written == 0:
        raise EditError("could not write the logo")
    if src is not None:
        from .media import has_audio
        if has_audio(over):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-i", over, "-map", "0:v", "-map", "1:a",
                            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
            Path(tmp).unlink(missing_ok=True)
        else:
            Path(tmp).replace(out)
    return {"out": out, "frames": written, "length": round(written / fps, 3)}


def stinger_cut(a: str, b: str, out: str, at: float, logo: str | None = None, text: str | None = None,
                style: str = "pop", panel: str = "#111111", dur: float = 1.0, size: float = 0.45,
                font: str | None = None, colour: str = "#ffffff", outline: str | None = None, glow: str = "#ffffff",
                direction: str = "left") -> dict:
    """A stinger transition: a `panel` coloured sheet sweeps across A from `at`, the logo pops on it, and the sheet
    sweeps off to show B. The cut happens under the panel, halfway. Sound: A up to the cut, then B."""
    import numpy as np
    from .media import has_audio
    if direction not in ("left", "right", "up", "down"):
        raise EditError("direction is left, right, up or down")
    ia, ib = _probe(a), _probe(b)
    fps = ia.fps or 30
    w, h = ia.width - ia.width % 2, ia.height - ia.height % 2
    if at >= ia.duration:
        raise EditError(f"--at {at:g} is past the end of A ({ia.duration:.2f} s)")
    cut = at + dur / 2
    lg = logo_rgba(logo, text, font, colour, outline, int(w * size))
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
    col = np.array(_hex(panel), np.float32) / 255
    n_cut = int(round(cut * fps))
    total = n_cut + int(round(ib.duration * fps))
    size_px = w * h * 3
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    along = {"left": 1 - xs / w, "right": xs / w, "up": 1 - ys / h, "down": ys / h}[direction]
    slide = 0.3 * dur
    written = 0
    last = None
    try:
        for n in range(total):
            t = n / fps
            src = dec_a if n < n_cut else dec_b
            buf = src.stdout.read(size_px)
            if len(buf) < size_px:
                if n < n_cut and last is not None:
                    frame = last
                else:
                    break
            else:
                frame = np.frombuffer(buf, np.uint8).reshape(h, w, 3).astype(np.float32) / 255
            last = frame
            u = t - at
            if 0 <= u < dur:
                if u < slide:                                   # the panel comes on (leading edge eased)
                    cover = (along >= 1 - _ease_out(u / slide) * 1.0).astype(np.float32)
                elif u > dur - slide:                           # and leaves the same way
                    cover = (along < 1 - _ease_in((u - (dur - slide)) / slide)).astype(np.float32)
                else:
                    cover = np.ones((h, w), np.float32)
                f = frame + (col - frame) * cover[..., None]
                lu = u - slide * 0.6
                if 0 <= lu < dur - slide * 1.2:
                    layer, _ = frame_layer(lg, style, lu, dur - slide * 1.2, w, h, glow=glow)
                    f = layer[..., :3] + f * (1 - layer[..., 3:4])
                frame = f
            enc.stdin.write((np.clip(frame, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
            written += 1
    finally:
        for d in (dec_a, dec_b):
            d.stdout.close()
            d.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0 or written == 0:
        raise EditError("could not write the stinger")
    length = written / fps
    ins = ["-i", tmp]
    parts = []
    if has_audio(a):
        ins += ["-i", a]
        parts.append(f"[{len(ins) // 2 - 1}:a]atrim=0:{cut:.4f},asetpts=PTS-STARTPTS[a0]")
    else:
        parts.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{cut:.4f}[a0]")
    if has_audio(b):
        ins += ["-i", b]
        parts.append(f"[{len(ins) // 2 - 1}:a]aresample=48000,asetpts=PTS-STARTPTS[a1]")
    else:
        parts.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{max(0.01, length - cut):.4f}[a1]")
    parts.append("[a0]aresample=48000[a0r];[a0r][a1]concat=n=2:v=0:a=1[aout]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(parts), "-map", "0:v",
                    "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{length:.4f}", out],
                   check=True)
    Path(tmp).unlink(missing_ok=True)
    return {"out": out, "frames": written, "length": round(length, 3), "cut": round(cut, 3)}


def list_text() -> str:
    lines = ["Logo reveals (stinger --style, or stinger-cut --style for the logo on the panel):"]
    for s in STYLES:
        lines.append(f"  {s:8} in DaVinci: {RESOLVE[s]}")
    return "\n".join(lines)

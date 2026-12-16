"""Montage finishers: what rides on top of a montage's cuts at its end.

`levelup`: in the pixel look, a white flash on every cut (blocky for its first frame, as an old handheld screen
does), and over the last stretch of fast cuts a LEVEL UP card that steps in, bumps on each later cut and holds to
the last frame, with an optional stat line typed on (`STR 98 > 99`). Our own pixel box and font (Press Start 2P,
OFL); never a franchise's name or art. Built for the crescendo montage (`rapid-montage --build-up`, round 106:
cuts every 0.6 s, then 0.3 s into the last frame, each on a sound onset).

`flashes`: only the flash on every cut, in any look (white, or a colour).
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .edl import EditError

FONT = Path(__file__).parent / "fonts" / "PressStart2P.ttf"
STYLES = ("levelup", "flashes")


def card_at(cuts: list[float], total: float) -> float:
    """Where the fast end starts: the first cut, after 60% of the way, whose piece is under 0.6 of the piece
    before it (the half-beat cuts of a build-up); 85% of the way when there is no such step."""
    lengths = [b - a for a, b in zip([0.0] + cuts, cuts + [total])]
    starts = [0.0] + cuts
    for k in range(1, len(lengths)):
        if starts[k] >= 0.6 * total and lengths[k] < 0.6 * lengths[k - 1] + 1e-6:
            return starts[k]
    return 0.85 * total


def _card(text: str, sub: str | None, width: int, colour=(248, 248, 248), ink=(40, 40, 56), edge=(72, 112, 200)):
    """The LEVEL UP card as an RGBA uint8 picture `width` pixels wide, drawn at a small pixel size and scaled up
    with nearest-neighbour so every pixel stays square."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    px = 8                                                   # the font's own pixel grid
    f = ImageFont.truetype(str(FONT), px * 2)
    fs = ImageFont.truetype(str(FONT), px)
    d0 = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    tw = d0.textbbox((0, 0), text, font=f)[2]
    sw = d0.textbbox((0, 0), sub, font=fs)[2] if sub else 0
    w = max(tw, sw) + px * 4
    h = px * (2 + 2 + (2 if sub else 0) + 2) + (px if sub else 0)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w - 1, h - 1), fill=edge + (255,))           # stepped double border
    d.rectangle((2, 2, w - 3, h - 3), fill=ink + (255,))
    d.rectangle((4, 4, w - 5, h - 5), fill=colour + (255,))
    d.text(((w - tw) // 2, px * 2), text, font=f, fill=ink + (255,))
    if sub:
        d.text(((w - sw) // 2, px * 5), sub, font=fs, fill=edge + (255,))
    scale = max(1, width // w)
    big = im.resize((w * scale, h * scale), Image.NEAREST)
    return np.array(big)


def finish(src: str, out: str, cuts: list[float], style: str = "levelup", text: str = "LEVEL UP!",
           sub: str | None = None, at: float | None = None, flash: float = 0.85, colour: str = "#ffffff",
           y: float = 0.22, size: float = 0.78) -> dict:
    """The montage `src` with the finisher over it. `cuts` are the cut times (s); the card comes in at `at`
    (default: where the fast end starts). The montage's sound is kept. Returns {out, frames, card_at, flashes}."""
    import cv2
    import numpy as np

    from .media import has_audio, info
    if style not in STYLES:
        raise EditError(f"style is one of {', '.join(STYLES)}")
    i = info(src)
    fps = i.fps or 30
    w, h = i.width - i.width % 2, i.height - i.height % 2
    cuts = sorted(c for c in cuts if 0 < c < i.duration)
    start = (at if at is not None else card_at(cuts, i.duration)) if style == "levelup" else None
    cut_frames = sorted({int(round(c * fps)) for c in cuts})
    tint = np.array([int(colour.lstrip("#")[k:k + 2], 16) for k in (0, 2, 4)], np.float32)
    card = _card(text, sub, int(w * size)) if style == "levelup" else None
    if card is not None:
        ca = card[..., 3:4].astype(np.float32) / 255
        crgb = card[..., :3].astype(np.float32)
        ch, cw = card.shape[:2]
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    tmp = str(Path(out).with_suffix(".video.mp4"))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                            "-r", f"{fps:g}", "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "medium",
                            "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    size_px, n, flashes = w * h * 3, 0, 0
    start_n = None if start is None else int(round(start * fps))
    try:
        while True:
            buf = dec.stdout.read(size_px)
            if len(buf) < size_px:
                break
            frame = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            since = min((n - c for c in cut_frames if 0 <= n - c), default=None)
            if since is not None and since < 3:                 # a flash: full on the cut, gone in 3 frames
                k = flash * (1.0, 0.45, 0.15)[since]
                f = frame.astype(np.float32)
                if style == "levelup" and since == 0:            # blocky for the first frame, like an old screen
                    small = cv2.resize(frame, (max(1, w // 24), max(1, h // 24)), interpolation=cv2.INTER_AREA)
                    f = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST).astype(np.float32)
                f = f + (tint - f) * k
                frame = np.clip(f, 0, 255).astype(np.uint8)
                if since == 0:
                    flashes += 1
            if start_n is not None and n >= start_n:
                u = n - start_n
                steps = (0.25, 0.6, 1.15, 1.0)                    # steps in, 2 frames a step
                s = steps[u // 2] if u // 2 < len(steps) else 1.0
                if since is not None and since < 2 and u >= 8:
                    s = 1.08                                      # bumps on each later cut
                cs = cv2.resize(crgb, (max(2, int(cw * s)), max(2, int(ch * s))), interpolation=cv2.INTER_NEAREST)
                ka = cv2.resize(ca, (cs.shape[1], cs.shape[0]), interpolation=cv2.INTER_NEAREST)
                ka = ka[..., None] if ka.ndim == 2 else ka
                x0, y0 = int(w / 2 - cs.shape[1] / 2), int(y * h - cs.shape[0] / 2)
                xa, ya, xb, yb = max(0, x0), max(0, y0), min(w, x0 + cs.shape[1]), min(h, y0 + cs.shape[0])
                if xb > xa and yb > ya:
                    f = frame.astype(np.float32).copy()
                    sub_a = ka[ya - y0:yb - y0, xa - x0:xb - x0]
                    f[ya:yb, xa:xb] = cs[ya - y0:yb - y0, xa - x0:xb - x0] * sub_a + f[ya:yb, xa:xb] * (1 - sub_a)
                    frame = f.astype(np.uint8)
            enc.stdin.write(np.ascontiguousarray(frame).tobytes())
            n += 1
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0 or n == 0:
        raise EditError("could not write the finisher")
    if has_audio(src):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-i", src, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-c:a", "copy", "-shortest", out], check=True)
        Path(tmp).unlink(missing_ok=True)
    else:
        Path(tmp).replace(out)
    return {"out": out, "frames": n, "card_at": None if start is None else round(start, 3), "flashes": flashes}


def cuts_from_pieces(pieces: list[dict]) -> list[float]:
    """Cut times from a montage's pieces (`rapid_montage(...)["pieces"]`)."""
    t, out = 0.0, []
    for p in pieces[:-1]:
        t += p["length"]
        out.append(round(t, 4))
    return out


def detect_cuts(src: str, threshold: float = 0.35) -> list[float]:
    """Cut times found in a finished video (ffmpeg's scene score), for a montage made elsewhere."""
    import re
    r = subprocess.run(["ffmpeg", "-v", "info", "-i", src, "-vf", f"select='gt(scene,{threshold})',showinfo",
                        "-f", "null", "-"], capture_output=True, text=True)
    return [round(float(m), 4) for m in re.findall(r"pts_time:([\d.]+)", r.stderr)]

"""Effects baked into footage with ffmpeg, for things Resolve scripting cannot keyframe:
punch-ins, speed changes, a screen shake on a hit and the pixelated picture of the house look."""

from __future__ import annotations

from pathlib import Path

from .edl import EditError
from .media import has_audio, info, run

_VIDEO_OUT = ["-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p"]


def punch_in(src: str, out: str, start: float, end: float, zoom: float = 1.2, ease: float = 0.25,
             cx: float = 0.5, cy: float = 0.5) -> str:
    """Zoom in to `zoom` between start and end seconds, easing in and out.

    cx, cy (0 to 1) choose the point the zoom centres on. ease=0 gives a hard cut zoom.
    """
    if not (zoom >= 1.0 and end > start and 0 <= cx <= 1 and 0 <= cy <= 1 and ease >= 0):
        raise EditError("punch_in needs zoom >= 1, end after start, and cx, cy between 0 and 1")
    i = info(src)
    w, h = i.width, i.height
    if ease > 0:
        up = f"clip((t-{start})/{ease},0,1)"
        down = f"clip(({end}-t)/{ease},0,1)"
        k = f"min({up},{down})"
        k = f"({k})*({k})*(3-2*({k}))"  # smoothstep
    else:
        k = f"between(t,{start},{end})"
    z = f"(1+{zoom - 1}*{k})"
    vf = (f"scale=w='2*trunc({w}*{z}/2)':h='2*trunc({h}*{z}/2)':eval=frame,"
          f"crop={w}:{h}:'(in_w-{w})*{cx}':'(in_h-{h})*{cy}'")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", vf, *_VIDEO_OUT, "-c:a", "copy", out])
    return out


def change_speed(src: str, out: str, factor: float) -> str:
    """Play the clip `factor` times faster (0.5 is half speed). Audio pitch is kept."""
    if not 0.25 <= factor <= 8:
        raise EditError("speed factor must be between 0.25 and 8")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", f"setpts=PTS/{factor}"]
    if has_audio(src):
        steps, f = [], factor
        while f > 2.0:
            steps.append("atempo=2.0"); f /= 2.0
        while f < 0.5:
            steps.append("atempo=0.5"); f /= 0.5
        steps.append(f"atempo={f}")
        cmd += ["-af", ",".join(steps)]
    run(cmd + _VIDEO_OUT + [out])
    return out


def pixelate(src: str, out: str, start: float | None = None, end: float | None = None, block: int = 24,
             colours: int | None = None) -> str:
    """Make the picture blocky (the house pixel look) between start and end seconds, or the whole clip.
    block is the size of a block on a 1080-wide frame; it scales with the footage. colours (4 to 256)
    also cuts the picture down to that many colours, like an old handheld's screen."""
    if colours is not None and not 4 <= colours <= 256:
        raise EditError("colours is between 4 and 256")
    if block < 2:
        raise EditError("block must be at least 2 pixels")
    if start is not None and end is not None and end <= start:
        raise EditError("end must be after start")
    i = info(src)
    b = max(2, round(block * min(i.width, i.height) / 1080))
    w, h = i.width - i.width % 2, i.height - i.height % 2
    few = (f",split[c0][c1];[c0]palettegen=max_colors={colours}:stats_mode=single[pl];[c1][pl]paletteuse=dither=none:new=1"
           if colours else "")
    blocky = f"scale=trunc(iw/{b}):trunc(ih/{b}):flags=area{few},scale={w}:{h}:flags=neighbor"
    if start is None and end is None:
        vf = f"[0:v]{blocky}[v]"
    else:
        when = f"between(t,{start or 0},{end if end is not None else 1e9})"
        vf = f"[0:v]scale={w}:{h},split[a][b];[b]{blocky}[p];[a][p]overlay=enable='{when}'[v]"
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-filter_complex", vf, "-map", "[v]"]
    if has_audio(src):
        cmd += ["-map", "0:a", "-c:a", "copy"]
    run(cmd + _VIDEO_OUT + [out])
    return out


def shake(src: str, out: str, at: float, duration: float = 0.3, amount: float = 0.025) -> str:
    """Shake the picture for `duration` seconds from `at` (a hit: a plate slam, a PR lockout), dying
    away. amount is the largest jolt as a share of the frame's short side. The frame is zoomed in
    just enough that the edges never show."""
    if duration <= 0 or not 0 < amount <= 0.1:
        raise EditError("shake needs a duration above 0 and an amount up to 0.1")
    i = info(src)
    w, h = i.width - i.width % 2, i.height - i.height % 2
    a = max(2, round(amount * min(w, h)))
    k = f"between(t,{at},{at + duration})*(1-(t-{at})/{duration})"
    x = f"{a}+{a}*{k}*sin(t*97)"
    y = f"{a}+{a}*{k}*cos(t*83)"
    vf = f"scale={w + 2 * a}:{h + 2 * a},crop={w}:{h}:'{x}':'{y}'"
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", vf]
    if has_audio(src):
        cmd += ["-c:a", "copy"]
    run(cmd + _VIDEO_OUT + [out])
    return out


def brightness(src: str, out: str, levels: list, at: float = 0.0, base: float | None = None,
               strength: float = 0.5) -> str:
    """Brighten and darken the clip itself along phone brightness levels ([[t, 0-1], ...] counted from `at`
    in the clip), so the picture follows a `brightness_slider` placed with the same levels. `base` is the
    level where the picture stays as filmed (default the first level); above it the mid-tones lift (a
    level of 1 over a base of 0.5 at strength 0.5 is gamma 1.4), below it they sink the same way."""
    from .music import slider_levels

    pts = slider_levels(1.0, levels) if levels else []
    if len(pts) < 2 or not 0 < strength <= 1.5:
        raise EditError("brightness needs two or more levels and a strength above 0 up to 1.5")
    b0 = pts[0][1] if base is None else float(base)
    expr = f"{pts[-1][1]}"
    for (t1, v1), (t2, v2) in reversed(list(zip(pts, pts[1:]))):
        expr = f"if(lt(t,{at + t2}),{v1}+({v2}-{v1})*(t-{at + t1})/{max(t2 - t1, 1e-3)},{expr})"
    expr = f"if(lt(t,{at + pts[0][0]}),{pts[0][1]},{expr})"
    d = f"(({expr})-{b0})"
    vf = f"eq=eval=frame:gamma='pow(2,{d}*{2 * strength})':brightness='{d}*{0.12 * strength}'"
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", vf]
    if has_audio(src):
        cmd += ["-c:a", "copy"]
    run(cmd + _VIDEO_OUT + [out])
    return out

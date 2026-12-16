"""Effects baked into footage with ffmpeg, for things Resolve scripting cannot keyframe:
punch-ins, speed changes, a screen shake on a hit and the pixelated picture of the house look."""

from __future__ import annotations

from pathlib import Path

from .edl import EditError
from .media import has_audio, info, run

def _window(start: float, stop: float) -> str:
    """ffmpeg timeline option: the filter works only from start to stop and passes frames through elsewhere,
    so an effect on two seconds of a long clip costs two seconds of filtering."""
    return f":enable='between(t,{start:.3f},{stop:.3f})'"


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


def slow_push(src: str, out: str, start: float = 0.0, end: float | None = None, rate: float = 0.03,
              way: str = "in", cx: float = 0.5, cy: float = 0.5) -> str:
    """A slow cinematic push-in (or pull-out): the picture grows steadily by `rate` (share a second) from start
    to end, with no ease, then holds. Round 79 (docs/techniques/match-cuts.md): Blaze Kennedy's held shots that
    grow do so by 2 to 6% a second, median about 3%, far gentler than a punch-in; most of his held shots don't."""
    if way not in ("in", "out"):
        raise EditError("slow push way is in or out")
    if not (0.005 <= rate <= 0.15 and 0 <= cx <= 1 and 0 <= cy <= 1):
        raise EditError("slow push rate is 0.005 to 0.15 (share a second), cx and cy 0 to 1")
    i = info(src)
    w, h = i.width, i.height
    end = i.duration if end is None else end
    if end <= start:
        raise EditError("slow push needs end after start")
    dur = end - start
    k = f"clip((t-{start})/{dur},0,1)" if way == "in" else f"(1-clip((t-{start})/{dur},0,1))"
    z = f"(1+{rate * dur}*{k})"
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


def fisheye(src: str, out: str, start: float = 0.0, end: float | None = None, strength: float = 0.5,
            ease: float = 0.15) -> str:
    """A fisheye bulge on the picture from `start` to `end` seconds (Instagram Edits and CapCut's fisheye):
    the middle swells toward the lens like a skate or action cam, easing in and out over `ease` seconds.
    strength 0.1 (a hint) to 1 (a full GoPro bulge); the frame is zoomed so the edges stay filled."""
    if not 0.05 <= strength <= 1.0 or ease < 0:
        raise EditError("fisheye strength is 0.05 to 1")
    i = info(src)
    w, h = i.width - i.width % 2, i.height - i.height % 2
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("fisheye needs end after start")
    k = f"min(clip((T-{start})/{max(ease, 1e-3)},0,1),clip(({stop}-T)/{max(ease, 1e-3)},0,1))"
    on = _window(start, stop)
    vf = (f"format=yuv444p,split[a][b];[b]lenscorrection=k1={-0.45 * strength:.3f}:k2={-0.12 * strength:.3f}{on},"
          f"scale={int(w * (1 + 0.35 * strength)) // 2 * 2}:{int(h * (1 + 0.35 * strength)) // 2 * 2},crop={w}:{h}[f];"
          f"[a][f]blend=all_expr='A*(1-{k})+B*{k}'{on},format=yuv420p")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-filter_complex", vf]
    if has_audio(src):
        cmd += ["-c:a", "copy"]
    run(cmd + _VIDEO_OUT + [out])
    return out


def bounce(src: str, out: str, at: float, amount: float = 0.08, duration: float = 0.5) -> str:
    """The picture punches in on a hit at `at` and springs back with a small bounce (Edits' bounce effect):
    up to `amount` larger, settling over `duration` seconds. Pair it with a hit or a bass drop."""
    if not 0.01 <= amount <= 0.3 or duration <= 0:
        raise EditError("bounce needs an amount 0.01 to 0.3 and a duration above 0")
    i = info(src)
    w, h = i.width - i.width % 2, i.height - i.height % 2
    u = f"((t-{at})/{duration})"
    z = f"(1+{amount}*between(t,{at},{at + duration})*exp(-4*{u})*abs(cos(3*PI*{u})))"
    vf = (f"scale=w='2*trunc({w}*{z}/2)':h='2*trunc({h}*{z}/2)':eval=frame,"
          f"crop={w}:{h}:'(in_w-{w})/2':'(in_h-{h})/2'")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", vf]
    if has_audio(src):
        cmd += ["-c:a", "copy"]
    run(cmd + _VIDEO_OUT + [out])
    return out


def blackout(src: str, out: str, at: float, hold: float = 0.4, blinks: int = 2) -> str:
    """The picture drops to black on a hit (Instagram Edits' blackout): `blinks` quick black flickers from
    `at`, then black held for the rest of `hold` seconds, then a hard cut back. Put `at` on the beat before
    the drop, so the picture slams back in on it."""
    if not 0.05 <= hold <= 3 or not 0 <= blinks <= 4:
        raise EditError("blackout needs hold 0.05 to 3 seconds and 0 to 4 blinks")
    i = info(src)
    if not 0 <= at < i.duration:
        raise EditError(f"blackout time is inside the clip (0 to {i.duration:.2f} s)")
    w, h = i.width - i.width % 2, i.height - i.height % 2
    fr = 1 / (i.fps or 30)
    spans, t = [], at
    for _ in range(blinks):                       # black for two frames, picture for two
        spans.append((t, t + 2 * fr))
        t += 4 * fr
    spans.append((t, at + max(hold, t - at + 2 * fr)))
    enable = "+".join(f"between(t,{a:.4f},{b - fr / 2:.4f})" for a, b in spans)
    vf = (f"[0:v]crop={w}:{h}[v];color=black:s={w}x{h}:r={i.fps or 30}[k];"
          f"[v][k]overlay=shortest=1:enable='{enable}',format=yuv420p")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-filter_complex", vf]
    if has_audio(src):
        cmd += ["-map", "0:a", "-c:a", "copy"]
    run(cmd + _VIDEO_OUT + [out])
    return out


def ray_frame(frame, amount: float, x: float = 0.5, y: float = 0.15, threshold: float = 0.72,
              length: float = 0.35, color=(255, 236, 200), samples: int = 36):
    """Light rays streaming out of the bright parts of one frame (an H x W x 3 uint8 array) away from the
    light at (x, y), as shares of the frame: the bright areas are smeared outward from the light and
    screened back over the picture. amount 0 to 1."""
    import numpy as np
    if amount <= 0:
        return frame
    h, w = frame.shape[:2]
    s = max(1, min(w, h) // 270)                    # rays are soft: work at about 270 pixels across
    small = frame[::s, ::s].astype(np.float32) / 255
    sh, sw = small.shape[:2]
    lum = small @ np.array([0.299, 0.587, 0.114], np.float32)
    bright = np.clip((lum - threshold) / max(1e-3, 1 - threshold), 0, 1)[..., None] * small
    cy, cx = y * sh, x * sw
    ys, xs = np.mgrid[0:sh, 0:sw].astype(np.float32)
    acc = np.zeros_like(small)
    for k in range(samples):
        f = 1 - length * k / samples                  # sample toward the light: rays point away from it
        yi = np.clip((cy + (ys - cy) * f).astype(np.int32), 0, sh - 1)
        xi = np.clip((cx + (xs - cx) * f).astype(np.int32), 0, sw - 1)
        acc += bright[yi, xi] * (1 - k / samples)
    acc = acc / samples * 2.2 * amount
    tint = np.array(color, np.float32) / 255
    rays = np.clip(acc.mean(axis=2, keepdims=True) * tint, 0, 1)
    if s > 1:                                       # back up to full size, smoothly
        yy = np.minimum((np.arange(h) + 0.5) / s - 0.5, sh - 1).clip(0)
        xx = np.minimum((np.arange(w) + 0.5) / s - 0.5, sw - 1).clip(0)
        y0, x0 = yy.astype(int), xx.astype(int)
        y1, x1 = np.minimum(y0 + 1, sh - 1), np.minimum(x0 + 1, sw - 1)
        fy, fx = (yy - y0)[:, None, None], (xx - x0)[None, :, None]
        rays = ((rays[y0][:, x0] * (1 - fx) + rays[y0][:, x1] * fx) * (1 - fy)
                + (rays[y1][:, x0] * (1 - fx) + rays[y1][:, x1] * fx) * fy)
    out = 1 - (1 - frame.astype(np.float32) / 255) * (1 - rays)      # screen
    return (out * 255).astype(np.uint8)


def light_rays(src: str, out: str, start: float = 0.0, end: float | None = None, x: float = 0.5, y: float = 0.15,
               strength: float = 0.7, threshold: float = 0.72, ease: float = 0.3, max_width: int = 1080) -> str:
    """God rays from a light in the shot (CapCut's light rays): bright parts of the picture stream outward
    from (x, y) (shares of the frame, such as the gym's ceiling light or a window) from `start` to `end`,
    easing in and out. For the payoff or a walk-in; one a video."""
    import subprocess

    import numpy as np
    if not 0.05 <= strength <= 1 or not 0 <= x <= 1 or not 0 <= y <= 1 or not 0.3 <= threshold < 1:
        raise EditError("light rays need strength 0.05 to 1, x and y as shares of the frame, threshold 0.3 to 0.99")
    i = info(src)
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("light rays need end after start")
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    fps = i.fps or 30
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    n = len(raw) // (w * h * 3)
    pics = np.frombuffer(raw[:n * w * h * 3], np.uint8).reshape(n, h, w, 3)
    frames = []
    for k, p in enumerate(pics):
        t = k / fps
        a = min(max(0.0, (t - start) / max(ease, 1e-3)), max(0.0, (stop - t) / max(ease, 1e-3)), 1.0)
        frames.append(ray_frame(p, a * strength, x, y, threshold) if a > 0 else p)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
           "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    subprocess.run(cmd + _VIDEO_OUT + [out], input=b"".join(f.tobytes() for f in frames), capture_output=True, check=True)
    return out


def dream(src: str, out: str, start: float = 0.0, end: float | None = None, strength: float = 0.6,
          ease: float = 0.4, warm: float = 0.3) -> str:
    """The dream look (a soft glow over the whole picture, lifted shadows, a little warmth) from `start` to
    `end` seconds, easing in and out: a blurred copy screened over the picture. strength 0.1 to 1. For a
    flashback, a 'when I started' memory or the calm after a PR."""
    if not 0.1 <= strength <= 1 or not 0 <= warm <= 1 or ease < 0:
        raise EditError("dream needs strength 0.1 to 1 and warm 0 to 1")
    i = info(src)
    w, h = i.width - i.width % 2, i.height - i.height % 2
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("dream needs end after start")
    k = f"({strength}*min(clip((T-{start})/{max(ease, 1e-3)},0,1),clip(({stop}-T)/{max(ease, 1e-3)},0,1)))"
    sigma = max(8, round(min(w, h) * 0.03))
    on = _window(start, stop)
    vf = (f"crop={w}:{h},format=gbrp,split[a][b];[b]gblur=sigma={sigma}{on},"
          f"colorchannelmixer=rr={1 + 0.08 * warm:.3f}:bb={1 - 0.1 * warm:.3f}{on},eq=brightness=0.06:contrast=0.85{on}[g];"
          f"[a][g]blend=all_expr='(A*(1-{k})+(255-(255-A)*(255-B)/255)*{k})*(1-0.4*{k})+B*0.4*{k}'{on},format=yuv420p")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-filter_complex", vf]
    if has_audio(src):
        cmd += ["-c:a", "copy"]
    run(cmd + _VIDEO_OUT + [out])
    return out


def muffle(src: str, out: str, start: float = 0.0, end: float | None = None, cutoff: float = 500.0,
           ring: float = 0.0, ease: float = 0.3, vignette: float = 0.5) -> str:
    """The "how life sounds after X hits" effect: from `start` to `end` seconds the clip's sound goes muffled
    (as if through a wall or underwater) and a dark vignette closes in, easing in and out. `cutoff` is the
    low-pass in Hz (200 to 2000, lower is more muffled); `ring` 0 to 1 adds a quiet high ringing in the ears
    (after a heavy pull or a loud hit); `vignette` 0 to 1 (0 leaves the picture alone)."""
    if not 200 <= cutoff <= 2000 or not 0 <= ring <= 1 or not 0 <= vignette <= 1 or ease < 0:
        raise EditError("muffle needs cutoff 200 to 2000 Hz, ring 0 to 1 and vignette 0 to 1")
    i = info(src)
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("muffle needs end after start")
    e = max(ease, 1e-3)
    k = f"min(clip((t-{start})/{e},0,1),clip(({stop}-t)/{e},0,1))"
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src]
    parts = []
    vmap = "0:v"
    if vignette > 0:
        # angle 0 is no vignette; PI/2 is the strongest; saturation drops a little with it
        parts.append(f"[0:v]vignette=angle='{vignette * 1.2:.3f}*{k}':eval=frame,"
                     f"eq=saturation='1-{0.35 * vignette:.3f}*{k}':eval=frame[v]")
        vmap = "[v]"
    amap = None
    if has_audio(src):
        a = (f"[0:a]asplit=2[dry][wet];[dry]volume='1-{k}':eval=frame[d];"
             f"[wet]lowpass=f={cutoff:.0f},lowpass=f={cutoff:.0f},volume='1.4*{k}':eval=frame[w];")
        if ring > 0:
            cmd += ["-f", "lavfi", "-t", f"{i.duration:.3f}", "-i", "sine=frequency=3900:sample_rate=48000"]
            a += (f"[1:a]volume='{0.06 * ring:.4f}*{k}':eval=frame,aformat=channel_layouts=stereo[r];"
                  "[d][w][r]amix=inputs=3:normalize=0:duration=first[a]")
        else:
            a += "[d][w]amix=inputs=2:normalize=0:duration=first[a]"
        parts.append(a)
        amap = "[a]"
    if parts:
        cmd += ["-filter_complex", ";".join(parts)]
    cmd += ["-map", vmap]
    if amap:
        cmd += ["-map", amap, "-c:a", "aac", "-b:a", "192k"]
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    run(cmd + _VIDEO_OUT + [out])
    return out


def horror(src: str, out: str, start: float = 0.0, end: float | None = None, strength: float = 0.8,
           flicker: float = 0.5, ease: float = 0.3) -> str:
    """The horror-film look on a stretch of a clip, for a joke ("my coach wrote sets of 15"): colour drained
    to a sick green-grey, crushed contrast, heavy grain, a dark vignette and a light that flickers, easing in
    and out of the normal picture. strength 0.1 to 1; flicker 0 to 1 (0 is a steady light). Pair it with a
    horror sting or drone and slow motion. Not a grade: it is a gag, so keep it to the joke."""
    if not 0.1 <= strength <= 1 or not 0 <= flicker <= 1 or ease < 0:
        raise EditError("horror needs strength 0.1 to 1 and flicker 0 to 1")
    i = info(src)
    w, h = i.width - i.width % 2, i.height - i.height % 2
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("horror needs end after start")
    e = max(ease, 1e-3)
    k = f"({strength}*min(clip((T-{start})/{e},0,1),clip(({stop}-T)/{e},0,1)))"
    # the light dips on an irregular beat: two sines out of step, only their joint peaks drop it
    dip = f"{0.22 * flicker:.3f}*gt(sin(t*23.0)*sin(t*7.3+1.0),0.55)"
    on = _window(start, stop)
    vf = (f"crop={w}:{h},split[a][b];[b]eq=saturation=0.22:contrast=1.35:brightness='-0.05-{dip}':eval=frame{on},"
          f"colorchannelmixer=rr=0.92:gg=1.04:bb=0.95{on},noise=alls=22:allf=t{on},vignette=angle=PI/3.2{on},format=gbrp[h];"
          f"[a]format=gbrp[o];[o][h]blend=all_expr='A*(1-{k})+B*{k}'{on},format=yuv420p")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-filter_complex", vf]
    if has_audio(src):
        cmd += ["-c:a", "copy"]
    run(cmd + _VIDEO_OUT + [out])
    return out


def shutter(src: str, out: str, fps: float = 24.0, angle: float = 180.0, smooth: bool = False) -> str:
    """The cinematic shutter (DM reel #01, bennettlooper: "not 4K60; 1/50 shutter"): phones film at a fast
    shutter, so motion looks stuttery and sharp. This blends the frames that a 1/(2*fps) shutter (the 180
    degree rule) would have caught into each output frame and plays it at `fps` (24 or 30), so a swinging
    bar or a fast turn gets real-looking motion blur. Best from 60 or 120 fps footage; `smooth` first
    makes in-between frames (slower) so 30 fps footage blurs without ghost copies. angle 45 to 360."""
    if not 12 <= fps <= 60 or not 45 <= angle <= 360:
        raise EditError("shutter needs fps 12 to 60 and an angle of 45 to 360 degrees")
    i = info(src)
    rate = i.fps * (4 if smooth else 1)
    if rate < fps:
        raise EditError(f"the clip is {i.fps:g} fps; the shutter look needs footage at {fps:g} fps or more")
    n = max(1, round(angle / 360 / fps * rate))
    chain = ([f"minterpolate=fps={rate:g}:mi_mode=mci:mc_mode=aobmc:vsbmc=1"] if smooth else []) + \
        ([f"tmix=frames={n}"] if n > 1 else []) + [f"fps={fps:g}"]
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", ",".join(chain)]
    if has_audio(src):
        cmd += ["-c:a", "copy"]
    run(cmd + _VIDEO_OUT + [out])
    return out


def jello_frame(frame, amount: float, phase: float = 0.0, waves: float = 1.5, rgb: float = 0.0):
    """One frame of the rolling-shutter wobble: each row slides sideways along a sine down the frame (the
    "jello" a phone's rolling shutter makes on a hit), `amount` as a share of the width; `phase` moves the
    wave down the frame over time. `rgb` pulls the red and blue apart along the same wave (0 to 1)."""
    import cv2
    import numpy as np
    if amount <= 0:
        return frame
    h, w = frame.shape[:2]
    y = np.arange(h, dtype=np.float32)
    shift = amount * w * np.sin(2 * np.pi * (y / h * waves - phase)).astype(np.float32)
    xs = np.arange(w, dtype=np.float32)
    mx = (xs[None, :] - shift[:, None]).astype(np.float32)
    my = np.repeat(y[:, None], w, axis=1)
    out = cv2.remap(frame, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if rgb > 0:
        d = (shift * rgb * 0.5)[:, None]
        out[..., 0] = cv2.remap(frame[..., 0], mx - d, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        out[..., 2] = cv2.remap(frame[..., 2], mx + d, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return out


def rolling_shutter(src: str, out: str, hits: list | None = None, start: float = 0.0, end: float | None = None,
                    amount: float = 0.04, decay: float = 0.4, waves: float = 1.5, speed: float = 3.0,
                    rgb: float = 0.3, max_width: int = 1080) -> str:
    """The rolling-shutter wobble (burner report 29 Nov s2, art3.studi0's Resolve tutorial): the picture
    bends sideways in a wave that runs down the frame, like a phone's shutter on a heavy hit. On each time in
    `hits` (a plate slam, a beat drop) it kicks in at `amount` (share of the width) and dies away over
    `decay` seconds; with no hits it wobbles steadily from `start` to `end`. `rgb` splits red and blue along
    the wave. Frames outside the effect are passed through untouched."""
    import subprocess

    import numpy as np
    if not 0.005 <= amount <= 0.15 or not 0.1 <= decay <= 2 or not 0.5 <= waves <= 6 or not 0 <= rgb <= 1:
        raise EditError("rolling shutter needs amount 0.005 to 0.15, decay 0.1 to 2 s, waves 0.5 to 6, rgb 0 to 1")
    i = info(src)
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("the rolling shutter needs end after start")
    hits = sorted(float(t) for t in (hits or []))
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    fps = i.fps or 30

    def level(t: float) -> float:
        if hits:
            past = [t - b for b in hits if 0 <= t - b < decay]
            return max((1 - d / decay) ** 2 for d in past) if past else 0.0
        return 1.0 if start <= t <= stop else 0.0

    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
           "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n = w * h * 3, 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / fps
            n += 1
            a = level(t)
            if a <= 0:
                enc.stdin.write(buf)
                continue
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3).copy()
            enc.stdin.write(jello_frame(f, amount * a, t * speed, waves, rgb * a).tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0:
        raise EditError("could not write the rolling-shutter clip")
    return out


def invert_frame(frame, matte, target: str = "subject", amount: float = 1.0):
    """One frame with the colours turned negative on him (`target` "subject"), on everything but him
    ("background") or on all of it ("all"); `matte` is his matte 0..1 (H x W), `amount` 0..1 blends it in."""
    import numpy as np
    if amount <= 0:
        return frame
    f = frame.astype(np.float32)
    if target == "all":
        m = np.ones(frame.shape[:2], np.float32)
    else:
        m = np.asarray(matte, np.float32)
        m = m if target == "subject" else 1 - m
    m = (m * amount)[..., None]
    return np.clip(f * (1 - m) + (255 - f) * m, 0, 255).astype(np.uint8)


def _mediapipe_matter(fps: float):
    """A function frame, n -> his matte 0..1, from MediaPipe's person segmenter in video mode (worked out at
    360 px wide and smoothed over time so the edge does not flicker)."""
    import cv2
    import numpy as np

    from .people import _segmenter
    mp, seg = _segmenter(True)
    state = {"prev": None}

    def matter(frame, n):
        h, w = frame.shape[:2]
        sw = min(360, w)
        small = cv2.resize(frame, (sw, max(2, int(h * sw / w))))
        r = seg.segment_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(small)),
                                  int(n * 1000 / fps))
        m = 1 - np.squeeze(r.confidence_masks[0].numpy_view())
        m = m if state["prev"] is None else 0.6 * m + 0.4 * state["prev"]
        state["prev"] = m
        m = cv2.resize(np.clip((m - 0.35) / 0.3, 0, 1).astype(np.float32), (w, h))   # tight to his edge
        return cv2.GaussianBlur(m, (0, 0), max(1.0, w * 0.002))
    matter.close = seg.close
    return matter


def invert(src: str, out: str, hits: list | None = None, start: float = 0.0, end: float | None = None,
           target: str = "subject", hold: float = 0.15, max_width: int = 1080, matter=None) -> str:
    """The invert-subject trick (burner report 29 Nov s2, t0mmayyy): his colours flip to a negative while
    the room stays as it is (`target` "subject"), or the room flips and he stays ("background"), or the
    whole frame ("all"). On each time in `hits` it flashes for `hold` seconds; with no hits it stays on from
    `start` to `end`. His shape comes from MediaPipe's person matte; frames outside are passed through."""
    import subprocess

    import numpy as np
    if target not in ("subject", "background", "all"):
        raise EditError("invert target is subject, background or all")
    if not 0.03 <= hold <= 2:
        raise EditError("invert hold is 0.03 to 2 seconds")
    i = info(src)
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("invert needs end after start")
    hits = sorted(float(t) for t in (hits or []))
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    fps = i.fps or 30
    if matter is None and target != "all":
        matter = _mediapipe_matter(fps)

    def on(t: float) -> bool:
        if hits:
            return any(0 <= t - b < hold for b in hits)
        return start <= t <= stop

    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
           "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n = w * h * 3, 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / fps
            n += 1
            if not on(t):
                enc.stdin.write(buf)
                continue
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            m = None if target == "all" else matter(f, n - 1)
            enc.stdin.write(invert_frame(f, m, target).tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
        if hasattr(matter, "close"):
            matter.close()
    if enc.returncode != 0:
        raise EditError("could not write the inverted clip")
    return out


def flare_frame(frame, amount: float = 0.6, threshold: float = 0.85, tint=(95, 180, 255), length: float = 0.6):
    """One frame with anamorphic lens streaks: every highlight brighter than `threshold` (0..1) throws a thin
    horizontal streak of `tint` light across the frame (`length` is how far, as a share of the width), plus a
    soft glow where the light is. Screen-blended, so it only lightens."""
    import cv2
    import numpy as np
    if amount <= 0:
        return frame
    h, w = frame.shape[:2]
    f = frame.astype(np.float32) / 255
    # max-pooled to a quarter size, so a lamp a few pixels across still counts
    lum = cv2.resize(cv2.dilate(f.max(axis=2), np.ones((4, 4), np.uint8)), (max(8, w // 4), max(8, h // 4)),
                     interpolation=cv2.INTER_NEAREST)
    hot = np.clip((lum - threshold) / max(1e-3, 1 - threshold), 0, 1)
    # only small light sources streak (a lamp, the sun, a glint): a white shirt or wall is taken out by
    # keeping what stands above its surroundings at the scale of a lamp (a white top-hat)
    r = max(3, int(lum.shape[1] * 0.025) | 1)
    spots = cv2.morphologyEx(hot, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r, r)))
    n, lab, stats, _ = cv2.connectedComponentsWithStats((spots > 0.15).astype(np.uint8))
    big = np.zeros(n, bool)
    big[1:] = stats[1:, cv2.CC_STAT_WIDTH] > r * 2            # wide bands (a strip of bright pixels) do not count
    spots[big[lab]] = 0
    small = spots ** 1.5
    k = max(3, int(small.shape[1] * length) | 1)
    streak = cv2.blur(small, (k, 1)) * 14 + cv2.blur(small, (max(3, k // 4) | 1, 1)) * 5
    streak = cv2.GaussianBlur(streak, (0, 0), sigmaX=1.0, sigmaY=0.6)
    glow = cv2.GaussianBlur(small, (0, 0), max(1.0, small.shape[1] * 0.01)) * 1.5
    light = cv2.resize(np.clip(streak + glow, 0, 1.5), (w, h), interpolation=cv2.INTER_LINEAR)
    t = np.asarray(tint, np.float32) / 255
    leak = np.clip(light[..., None] * t * amount, 0, 1)
    out = 1 - (1 - f) * (1 - leak)
    return np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)


def anamorphic(src: str, out: str, start: float = 0.0, end: float | None = None, flare: float = 0.6,
               threshold: float = 0.85, tint: str = "#5fb4ff", length: float = 0.6, ease: float = 0.3,
               max_width: int = 1080) -> str:
    """The anamorphic lens look (Michael, 3 Dec: cinematic effects, as in cinematography): bright lights in
    the shot (gym strip lights, the sun, a phone torch, chrome on the bar) throw thin horizontal streaks of
    blue light across the frame, as a cinema lens does, easing in and out over `ease` seconds from `start` to
    `end`. On horizontal footage pair it with letterbox bars (`letterbox` template, ratio 2.39) or a 16:9 strip (`wide-clip --fill
    film`). `threshold` is how bright a light must be; `length` how far its streak reaches (share of width)."""
    import subprocess

    import numpy as np
    if not 0.05 <= flare <= 1.5 or not 0.4 <= threshold < 1 or not 0.1 <= length <= 1.5:
        raise EditError("anamorphic needs flare 0.05 to 1.5, threshold 0.4 to 0.99, length 0.1 to 1.5")
    c = tint.lstrip("#")
    if len(c) != 6:
        raise EditError("tint is #rrggbb")
    rgb = tuple(int(c[k:k + 2], 16) for k in (0, 2, 4))
    i = info(src)
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("anamorphic needs end after start")
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    fps = i.fps or 30
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
           "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n = w * h * 3, 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / fps
            n += 1
            a = min(max(0.0, (t - start) / max(ease, 1e-3)), max(0.0, (stop - t) / max(ease, 1e-3)), 1.0)
            if a <= 0:
                enc.stdin.write(buf)
                continue
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            enc.stdin.write(flare_frame(f, flare * a, threshold, rgb, length).tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0:
        raise EditError("could not write the anamorphic clip")
    return out


def focus_frame(frame, matte, focus: float, blur: float = 0.012):
    """One frame of a rack focus. `focus` 0 is the room sharp and him soft, 1 is him sharp and the room soft;
    `matte` is his matte 0..1. The soft room is blurred with his shape held out (normalised), so his colours
    do not bleed into it; `blur` is the strongest blur as a share of the width."""
    import cv2
    import numpy as np
    focus = float(min(1.0, max(0.0, focus)))
    h, w = frame.shape[:2]
    f = frame.astype(np.float32)
    m = np.asarray(matte, np.float32)
    s_room, s_him = blur * w * focus, blur * w * (1 - focus)
    if s_room > 0.3:
        keep = 1 - m
        num = cv2.GaussianBlur(f * keep[..., None], (0, 0), s_room)
        den = cv2.GaussianBlur(keep, (0, 0), s_room)[..., None]
        room = np.where(den > 1e-3, num / np.maximum(den, 1e-3), cv2.GaussianBlur(f, (0, 0), s_room))
    else:
        room = f
    him = cv2.GaussianBlur(f, (0, 0), s_him) if s_him > 0.3 else f
    edge = cv2.GaussianBlur(m, (0, 0), max(1.0, (s_him + 1) * 0.5))[..., None]   # his edge softens with him
    return np.clip(him * edge + room * (1 - edge) + 0.5, 0, 255).astype(np.uint8)


def rack_focus(src: str, out: str, start: float = 0.0, end: float | None = None, to: str = "subject",
               pull: float = 0.8, blur: float = 0.012, max_width: int = 1080, matter=None) -> str:
    """The rack focus (Michael, 3 Dec: cinematography): from `start` the focus sits on the room (him soft),
    then over `pull` seconds it slides onto him and the room goes soft, as a focus puller would turn the
    ring; held to `end`. `to` "room" pulls the other way (him sharp to the room sharp, for a reveal of the
    gym or the crowd). His shape comes from MediaPipe's person matte; outside start to end the clip is
    untouched. `blur` is the softest blur as a share of the width (0.012 is a fast prime at f/1.8)."""
    import subprocess

    import numpy as np
    if to not in ("subject", "room"):
        raise EditError("rack focus goes to subject or room")
    if not 0.1 <= pull <= 4 or not 0.002 <= blur <= 0.04:
        raise EditError("rack focus needs pull 0.1 to 4 s and blur 0.002 to 0.04 of the width")
    i = info(src)
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("rack focus needs end after start")
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    fps = i.fps or 30
    if matter is None:
        matter = _mediapipe_matter(fps)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
           "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n = w * h * 3, 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / fps
            n += 1
            if not start <= t <= stop:
                enc.stdin.write(buf)
                continue
            p = min(1.0, max(0.0, (t - start) / pull))
            p = p * p * (3 - 2 * p)                    # a focus puller eases the ring in and out
            focus = p if to == "subject" else 1 - p
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            enc.stdin.write(focus_frame(f, matter(f, n - 1), focus, blur).tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
        if hasattr(matter, "close"):
            matter.close()
    if enc.returncode != 0:
        raise EditError("could not write the rack focus clip")
    return out


def clean_plate(frame, matte):
    """The room with him painted out: his matte (grown a little) is inpainted at a quarter size and laid back
    in, so a background moved behind him shows the room, not a ghost of him."""
    import cv2
    import numpy as np
    h, w = frame.shape[:2]
    m = np.asarray(matte, np.float32)
    sw, sh = max(8, w // 4), max(8, h // 4)
    small = cv2.resize(frame, (sw, sh), interpolation=cv2.INTER_AREA)
    hole = cv2.dilate((cv2.resize(m, (sw, sh)) > 0.1).astype(np.uint8), np.ones((5, 5), np.uint8))
    filled = cv2.inpaint(np.ascontiguousarray(small), hole, 4, cv2.INPAINT_TELEA)
    filled = cv2.GaussianBlur(cv2.resize(filled, (w, h)).astype(np.float32), (0, 0), max(1.0, w * 0.004))
    grow = cv2.GaussianBlur(cv2.resize(hole.astype(np.float32), (w, h)), (0, 0), max(1.0, w * 0.004))[..., None]
    return frame.astype(np.float32) * (1 - grow) + filled * grow


def dolly_frame(frame, matte, scale: float, centre=None, plate=None):
    """One frame of a dolly zoom: the room is scaled by `scale` about `centre` (x, y in pixels; the middle by
    default) while he stays the size he is, laid back over it by his matte. The room behind him comes from
    `clean_plate`, so the gap he leaves is filled."""
    import cv2
    import numpy as np
    h, w = frame.shape[:2]
    m = np.asarray(matte, np.float32)
    cx, cy = centre if centre is not None else (w / 2, h / 2)
    room = clean_plate(frame, m) if plate is None else plate
    M = np.float32([[scale, 0, cx - scale * cx], [0, scale, cy - scale * cy]])
    room = cv2.warpAffine(np.asarray(room, np.float32), M, (w, h), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT)
    a = m[..., None]
    return np.clip(frame.astype(np.float32) * a + room * (1 - a) + 0.5, 0, 255).astype(np.uint8)


def dolly_zoom(src: str, out: str, start: float = 0.0, end: float | None = None, way: str = "in",
               amount: float = 0.25, max_width: int = 1080, matter=None) -> str:
    """The dolly zoom, or vertigo shot (Michael, 3 Dec: cinematography): from `start` to `end` he stays the
    same size while the room behind him swells toward the camera (`way` "in", the room grows by `amount`)
    or falls away from him ("out", the room starts `amount` bigger and settles back), as a camera tracking
    in while the lens zooms out would do. Eased over the whole window; the room is scaled about his middle
    at the start. Best on a locked-off shot of him standing still; "out" starts on a cut, as it jumps in.
    His shape comes from MediaPipe's person matte; outside start to end the clip is untouched."""
    import subprocess

    import numpy as np
    if way not in ("in", "out"):
        raise EditError("dolly zoom way is in or out")
    if not 0.05 <= amount <= 0.8:
        raise EditError("dolly zoom amount is 0.05 to 0.8 (the room grows by that share)")
    i = info(src)
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("dolly zoom needs end after start")
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    fps = i.fps or 30
    if matter is None:
        matter = _mediapipe_matter(fps)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
           "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n, centre = w * h * 3, 0, None
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / fps
            n += 1
            if not start <= t <= stop:
                enc.stdin.write(buf)
                continue
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            m = matter(f, n - 1)
            if centre is None:                          # held still, so the room does not wobble with him
                ys, xs = np.nonzero(np.asarray(m) > 0.5)
                centre = (float(xs.mean()), float(ys.mean())) if len(xs) else (w / 2, h / 2)
            p = (t - start) / (stop - start)
            p = p * p * (3 - 2 * p)
            scale = 1 + amount * (p if way == "in" else 1 - p)
            enc.stdin.write(dolly_frame(f, m, scale, centre).tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
        if hasattr(matter, "close"):
            matter.close()
    if enc.returncode != 0:
        raise EditError("could not write the dolly zoom clip")
    return out


def _warp(img, scale: float, centre, shift=(0.0, 0.0), border=None):
    """`img` scaled by `scale` about `centre` and moved by `shift` (pixels), same size out."""
    import cv2
    import numpy as np
    h, w = img.shape[:2]
    cx, cy = centre
    M = np.float32([[scale, 0, cx - scale * cx + shift[0]], [0, scale, cy - scale * cy + shift[1]]])
    return cv2.warpAffine(np.asarray(img, np.float32), M, (w, h), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT if border is None else border)


def parallax_frame(image, matte, plate, p: float, push: float = 0.08, drift: float = 0.03,
                   centre=None):
    """One frame of the 2.5D photo move at progress `p` 0..1: the room (`plate`, him painted out) creeps in
    and slides one way while he pushes in faster and slides the other, so a still photo gets depth like a
    camera move past him. `push` is how much more he grows than the room; `drift` the slide, share of width."""
    import cv2
    import numpy as np
    h, w = image.shape[:2]
    m = np.asarray(matte, np.float32)
    c = centre if centre is not None else (w / 2, h / 2)
    side = drift * w * (p - 0.5)
    room = _warp(plate, 1.04 + push * 0.3 * p, c, (-side, 0))
    him = _warp(image, 1.04 + push * p, c, (side * 0.5, 0))
    a = _warp(m, 1.04 + push * p, c, (side * 0.5, 0), border=cv2.BORDER_CONSTANT)[..., None]
    return np.clip(him * a + room * (1 - a) + 0.5, 0, 255).astype(np.uint8)


def parallax(photo: str, out: str, duration: float = 3.0, way: str = "in", push: float = 0.08,
             drift: float = 0.03, fps: float = 30, width: int = 1080, matte=None) -> str:
    """The 2.5D parallax move on a still (Michael, 3 Dec: cinematography): his photo becomes a clip of
    `duration` seconds where he comes forward off the room, as if the camera tracked past him. `way` "in"
    pushes toward him, "out" pulls back from him, "side" only slides (no push). His shape comes from
    MediaPipe's person matte (pass `matte` 0..1 to skip it); the room behind him is painted in
    (`clean_plate`). For photo dumps, a meet-day still or a physique shot between clips."""
    import subprocess

    import cv2
    import numpy as np
    if way not in ("in", "out", "side"):
        raise EditError("parallax way is in, out or side")
    if not 0.5 <= duration <= 15 or not 0 <= push <= 0.4 or not 0 <= drift <= 0.15:
        raise EditError("parallax needs duration 0.5 to 15 s, push 0 to 0.4 and drift 0 to 0.15")
    img = cv2.imread(str(photo), cv2.IMREAD_COLOR)
    if img is None:
        raise EditError(f"could not read the photo {photo}")
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    h0, w0 = img.shape[:2]
    w = min(width, w0) // 2 * 2
    h = int(round(h0 * w / w0 / 2) * 2)
    img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    if matte is None:
        from .people import person_matte_raw
        matte = person_matte_raw(img)
    m = cv2.resize(np.asarray(matte, np.float32), (w, h))
    m = cv2.GaussianBlur(np.clip((m - 0.35) / 0.3, 0, 1), (0, 0), max(1.0, w * 0.002))
    ys, xs = np.nonzero(m > 0.5)
    centre = (float(xs.mean()), float(ys.mean())) if len(xs) else (w / 2, h / 2)
    plate = clean_plate(img, m)
    if way == "side":
        push = 0.0
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                            "-r", f"{fps:g}", "-i", "-"] + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    frames = max(2, int(round(duration * fps)))
    try:
        for k in range(frames):
            p = k / (frames - 1)
            p = p * p * (3 - 2 * p) * 0.6 + p * 0.4      # eased, but never quite still
            p = 1 - p if way == "out" else p
            enc.stdin.write(parallax_frame(img, m, plate, p, push, drift, centre).tobytes())
    finally:
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0:
        raise EditError("could not write the parallax clip")
    return out


def silhouette_frame(frame, matte, amount: float = 0.85, rim: float = 0.8, width: float = 0.01):
    """One frame of the backlit silhouette ("shoot the dark side"): him pulled down toward black by `amount`
    while a rim of the room's own light wraps his edge (`rim` strength, `width` as a share of the frame
    width), as if the light were behind him. The room is left as it is; no colour is added."""
    import cv2
    import numpy as np
    h, w = frame.shape[:2]
    f = frame.astype(np.float32)
    m = np.clip((np.asarray(matte, np.float32) - 0.4) / 0.35, 0, 1)     # inside his edge, so no grey halo
    m = cv2.GaussianBlur(m, (0, 0), max(1.0, w * 0.0025))
    k = max(3, int(w * width) | 1)
    inner = cv2.GaussianBlur(cv2.erode(m, np.ones((k, k), np.uint8)), (0, 0), k * 0.6)
    edge = cv2.GaussianBlur(np.clip(m - inner, 0, 1) * m, (0, 0), max(1.0, k * 0.25))[..., None]
    room = m[..., None]
    glow = cv2.GaussianBlur(f * (1 - room), (0, 0), max(2.0, w * 0.02))
    norm = cv2.GaussianBlur(1 - m, (0, 0), max(2.0, w * 0.02))[..., None]
    light = np.maximum(glow / np.maximum(norm, 1e-3), 150)        # the light the room throws at his edge
    dark = f * (1 - amount * room)
    lit = 255 - (255 - dark) * (1 - np.clip(edge * rim * 1.2 * light / 255, 0, 1))   # screen
    return np.clip(lit + 0.5, 0, 255).astype(np.uint8)


def silhouette(src: str, out: str, start: float = 0.0, end: float | None = None, fade: float = 0.5,
               amount: float = 0.85, rim: float = 0.8, max_width: int = 1080, matter=None) -> str:
    """The backlit silhouette (doddsfilms, "shoot the dark side"; Michael, 3 Dec: cinematography): from
    `start` he darkens to a silhouette over `fade` seconds with a rim of light on his edge, held to `end`,
    where he snaps back. For an intro ("who is this"), a walk-out or a mood beat before the reveal. His
    shape comes from MediaPipe's person matte; outside start to end the clip is untouched."""
    import subprocess

    import numpy as np
    if not 0.2 <= amount <= 1 or not 0 <= rim <= 1.5 or not 0 <= fade <= 4:
        raise EditError("silhouette needs amount 0.2 to 1, rim 0 to 1.5 and fade 0 to 4 s")
    i = info(src)
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("silhouette needs end after start")
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    fps = i.fps or 30
    if matter is None:
        matter = _mediapipe_matter(fps)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
           "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n = w * h * 3, 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / fps
            n += 1
            if not start <= t <= stop:
                enc.stdin.write(buf)
                continue
            p = 1.0 if fade <= 0 else min(1.0, (t - start) / fade)
            p = p * p * (3 - 2 * p)
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            enc.stdin.write(silhouette_frame(f, matter(f, n - 1), amount * p, rim * p).tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
        if hasattr(matter, "close"):
            matter.close()
    if enc.returncode != 0:
        raise EditError("could not write the silhouette clip")
    return out


def handheld_path(frames: int, fps: float, amount: float = 0.006, roll: float = 0.4, speed: float = 0.35,
                  seed: int = 7):
    """The slow drift of a camera held by hand or on a gimbal: per frame (dx, dy as a share of the width, roll
    in degrees), each a sum of three slow sines at unrelated rates, so it never repeats or jerks. `speed` is
    the main rate in Hz (0.35 is a breathing operator), `amount` the largest drift, `roll` the largest tilt."""
    import numpy as np
    rng = np.random.default_rng(seed)
    t = np.arange(frames) / fps
    out = []
    for size in (amount, amount * 0.8, roll):
        rates = speed * np.array([1.0, 1.73, 2.91]) * rng.uniform(0.8, 1.2, 3)
        phases = rng.uniform(0, 2 * np.pi, 3)
        wave = sum(np.sin(2 * np.pi * r * t + p) * g for r, p, g in zip(rates, phases, (0.6, 0.3, 0.1)))
        out.append(wave * size)
    return np.stack(out, axis=1)


def camera_float(src: str, out: str, start: float = 0.0, end: float | None = None, amount: float = 0.006,
                 roll: float = 0.4, speed: float = 0.35, ease: float = 0.3, max_width: int = 1080,
                 seed: int = 7) -> str:
    """The cinematic handheld float (Michael, 3 Dec: cinematography): a locked-off or tripod shot gets the slow
    drift and tilt of an operator breathing, from `start` to `end`, easing in and out over `ease` seconds so
    the cut into it is clean. The frame is pushed in just enough that no edge shows. Use it on talking shots
    and slow b-roll; not on a lift, where the bar path should stay still."""
    import subprocess

    import cv2
    import numpy as np
    if not 0.001 <= amount <= 0.03 or not 0 <= roll <= 3 or not 0.05 <= speed <= 2:
        raise EditError("camera float needs amount 0.001 to 0.03, roll 0 to 3 degrees and speed 0.05 to 2 Hz")
    i = info(src)
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("camera float needs end after start")
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    fps = i.fps or 30
    path = handheld_path(int((stop - start) * fps) + 2, fps, amount, roll, speed, seed)
    # push in so the largest move and tilt never show an edge
    zoom = 1 + 2 * amount * 1.1 + np.sin(np.radians(roll)) * (h / w + w / h) * 0.55
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
           "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n, k = w * h * 3, 0, 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / fps
            n += 1
            if not start <= t <= stop:
                enc.stdin.write(buf)
                continue
            e = 1.0 if ease <= 0 else min(1.0, (t - start) / ease, (stop - t) / ease)
            e = e * e * (3 - 2 * e)
            dx, dy, r = path[min(k, len(path) - 1)] * e
            k += 1
            M = cv2.getRotationMatrix2D((w / 2, h / 2), float(r), 1 + (zoom - 1) * e)
            M[0, 2] += dx * w
            M[1, 2] += dy * w
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            enc.stdin.write(cv2.warpAffine(f, M, (w, h), flags=cv2.INTER_LINEAR,
                                           borderMode=cv2.BORDER_REFLECT).tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0:
        raise EditError("could not write the camera float clip")
    return out


def tilt_shift_frame(frame, focus: float = 0.6, band: float = 0.18, blur: float = 0.012, fall: float = 0.25):
    """One frame through a tilt-shift lens: a level band of sharp focus at `focus` (share of the height from
    the top, `band` tall) and the picture going soft above and below it over `fall` of the height, up to
    `blur` of the width. Two blur levels blend, so the softness grows the way a tilted lens's does."""
    import cv2
    import numpy as np
    h, w = frame.shape[:2]
    f = frame.astype(np.float32)
    soft = cv2.GaussianBlur(f, (0, 0), max(0.5, blur * w))
    half = cv2.GaussianBlur(f, (0, 0), max(0.5, blur * w * 0.45))
    y = (np.arange(h, dtype=np.float32) + 0.5) / h
    d = np.clip((np.abs(y - focus) - band / 2) / max(fall, 1e-3), 0, 1)[:, None, None]
    lo, hi = np.clip(d * 2, 0, 1), np.clip(d * 2 - 1, 0, 1)
    out = f * (1 - lo) + half * lo
    out = out * (1 - hi) + soft * hi
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def tilt_shift(src: str, out: str, start: float = 0.0, end: float | None = None, focus: float = 0.6,
               band: float = 0.18, blur: float = 0.012, fall: float = 0.25, max_width: int = 1080) -> str:
    """The tilt-shift miniature (Michael, 3 Dec: cinematography): a wide shot seen through a tilted lens, one
    level band sharp and the rest soft, so a gym floor, a meet hall or a street from above looks like a
    model. From `start` to `end`; the rest is untouched. Works best looking down from high up; pair it
    with a sped-up clip (`speed`) for the full miniature look. No colour is added."""
    import subprocess

    import numpy as np
    if not 0 <= focus <= 1 or not 0.02 <= band <= 0.8 or not 0.002 <= blur <= 0.04 or not 0.05 <= fall <= 0.6:
        raise EditError("tilt-shift needs focus 0 to 1, band 0.02 to 0.8, blur 0.002 to 0.04 and fall 0.05 to 0.6")
    i = info(src)
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("tilt-shift needs end after start")
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    fps = i.fps or 30
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
           "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n = w * h * 3, 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / fps
            n += 1
            if not start <= t <= stop:
                enc.stdin.write(buf)
                continue
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            enc.stdin.write(tilt_shift_frame(f, focus, band, blur, fall).tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0:
        raise EditError("could not write the tilt-shift clip")
    return out


def pop_out_frame(frame, matte, zoom: float = 1.12, dx: float = 0.0, dy: float = -0.02, angle: float = 0.0,
                  shadow: float = 0.5, outline: float = 0.0, centre=None):
    """One frame of the cutout pop-out: a copy of him cut out by his matte, scaled by `zoom` about `centre`,
    turned by `angle` degrees and moved by `dx`, `dy` (shares of the width), laid over the untouched frame
    with a soft drop shadow (`shadow` 0..1) and, if `outline` > 0, a white sticker edge that many shares of
    the width thick. The frame under it is left as it is."""
    import cv2
    import numpy as np
    h, w = frame.shape[:2]
    f = frame.astype(np.float32)
    m = np.asarray(matte, np.float32)
    cx, cy = centre if centre is not None else (w / 2, h / 2)
    M = cv2.getRotationMatrix2D((cx, cy), float(angle), float(zoom))
    M[0, 2] += dx * w
    M[1, 2] += dy * w
    him = cv2.warpAffine(f, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    a = cv2.warpAffine(m, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    out = f
    if shadow > 0:
        s = cv2.GaussianBlur(np.roll(a, (int(w * 0.012), int(w * 0.006)), axis=(0, 1)), (0, 0), max(1.0, w * 0.012))
        out = out * (1 - shadow * 0.7 * s[..., None])
    if outline > 0:
        k = max(3, int(w * outline) | 1)
        ring = cv2.GaussianBlur(cv2.dilate(a, np.ones((k, k), np.uint8)), (0, 0), 1.0)[..., None]
        out = out * (1 - ring) + 255 * ring
    a = a[..., None]
    return np.clip(him * a + out * (1 - a) + 0.5, 0, 255).astype(np.uint8)


def pop_out(src: str, out: str, start: float = 0.0, end: float | None = None, zoom: float = 1.12,
            dx: float = 0.0, dy: float = -0.02, angle: float = 0.0, shadow: float = 0.5, outline: float = 0.0,
            ease: float = 0.15, max_width: int = 1080, matter=None) -> str:
    """The held cutout pop-out (burner report 5 Dec, simonvollert): from `start` to `end` a copy of him, cut
    out by his person matte, lifts off the frame (bigger by `zoom`, moved by `dx`/`dy`, turned by `angle`)
    over a soft shadow, easing in and out over `ease` seconds, while the shot keeps playing under it. For a
    "this guy" beat, an intro or a callout; with --outline it reads as a sticker. Everyone in frame counts
    as him (person matte)."""
    import subprocess

    import numpy as np
    if not 1 <= zoom <= 1.6 or abs(angle) > 30 or abs(dx) > 0.3 or abs(dy) > 0.3 or not 0 <= outline <= 0.03:
        raise EditError("pop-out needs zoom 1 to 1.6, angle within 30, dx and dy within 0.3 and outline 0 to 0.03")
    i = info(src)
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("pop-out needs end after start")
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    fps = i.fps or 30
    if matter is None:
        matter = _mediapipe_matter(fps)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
           "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n = w * h * 3, 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / fps
            n += 1
            if not start <= t <= stop:
                enc.stdin.write(buf)
                continue
            e = 1.0 if ease <= 0 else min(1.0, (t - start) / ease, (stop - t) / ease)
            e = e * e * (3 - 2 * e)
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            m = np.asarray(matter(f, n - 1), np.float32)
            ys, xs = np.nonzero(m > 0.5)
            c = (float(xs.mean()), float(ys.mean())) if len(xs) else (w / 2, h / 2)
            enc.stdin.write(pop_out_frame(f, m, 1 + (zoom - 1) * e, dx * e, dy * e, angle * e, shadow * e,
                                          outline * e, c).tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
        if hasattr(matter, "close"):
            matter.close()
    if enc.returncode != 0:
        raise EditError("could not write the pop-out clip")
    return out


def clone_frame(frame, mattes, offsets, fade: float = 1.0, sources=None):
    """One frame of the clone effect: for each offset (dx as a share of the width) a copy of him, cut out by
    the matching matte in `mattes` (and taken from the matching picture in `sources`, for a delay), slid
    sideways and laid over the frame behind the real him, at `fade` opacity. The first matte is the current
    frame's; he stays on top."""
    import cv2
    import numpy as np
    h, w = frame.shape[:2]
    f = frame.astype(np.float32)
    out = f.copy()
    sources = sources or [frame] * len(offsets)
    for dx, m, src in sorted(zip(offsets, mattes, sources), key=lambda z: -abs(z[0])):
        M = np.float32([[1, 0, dx * w], [0, 1, 0]])
        pic = cv2.warpAffine(np.asarray(src, np.float32), M, (w, h), flags=cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_REFLECT)
        a = cv2.warpAffine(np.asarray(m, np.float32), M, (w, h), flags=cv2.INTER_LINEAR)[..., None] * fade
        out = pic * a + out * (1 - a)
    me = np.asarray(mattes[0], np.float32)[..., None]
    return np.clip(f * me + out * (1 - me) + 0.5, 0, 255).astype(np.uint8)


def clone(src: str, out: str, start: float = 0.0, end: float | None = None, copies: int = 2,
          spacing: float = 0.3, delay: float = 0.0, fade: float = 0.25, max_width: int = 1080, matter=None) -> str:
    """The clone effect (DM study 7 Dec, simon__saad's gym effects): from `start` to `end`, copies of him
    (`copies`, 1 to 4, half to each side) stand beside him `spacing` of the width apart, cut out by his person
    matte. With `delay` > 0 each copy plays that many seconds behind the last, so the clones follow him
    through the rep like a canon. They fade in over `fade` seconds. Best on a locked-off wide shot with
    room either side of him."""
    import subprocess
    from collections import deque

    import numpy as np
    if not 1 <= copies <= 4 or not 0.08 <= spacing <= 0.5 or not 0 <= delay <= 1.5:
        raise EditError("clone needs copies 1 to 4, spacing 0.08 to 0.5 and delay 0 to 1.5 s")
    i = info(src)
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("clone needs end after start")
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    fps = i.fps or 30
    if matter is None:
        matter = _mediapipe_matter(fps)
    offsets = [spacing * (k // 2 + 1) * (1 if k % 2 == 0 else -1) for k in range(copies)]
    lag = [int(round(delay * fps * (k // 2 + 1))) for k in range(copies)]
    keep = deque(maxlen=max(lag) + 1)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
           "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n = w * h * 3, 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / fps
            n += 1
            if not start <= t <= stop:
                enc.stdin.write(buf)
                continue
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            m = np.asarray(matter(f, n - 1), np.float32)
            keep.append((f, m))
            past = [keep[max(0, len(keep) - 1 - d)] for d in lag]
            e = 1.0 if fade <= 0 else min(1.0, (t - start) / fade)
            enc.stdin.write(clone_frame(f, [m] + [p[1] for p in past], [0.0] + offsets, e,
                                        [f] + [p[0] for p in past]).tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
        if hasattr(matter, "close"):
            matter.close()
    if enc.returncode != 0:
        raise EditError("could not write the clone clip")
    return out


def mirror(src: str, out: str, start: float = 0.0, end: float | None = None, keep: str = "left") -> str:
    """The mirror effect (DM study 7 Dec, simon__saad): from `start` to `end` one half of the frame is
    reflected onto the other (`keep` "left", "right", "top" or "bottom" is the half kept), so he faces
    himself or the gym folds into a symmetric hall. Plain ffmpeg; audio is kept."""
    if keep not in ("left", "right", "top", "bottom"):
        raise EditError("mirror keeps the left, right, top or bottom half")
    i = info(src)
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("mirror needs end after start")
    flip, horiz = ("hflip", True) if keep in ("left", "right") else ("vflip", False)
    half = "iw/2:ih:0:0" if keep == "left" else "iw/2:ih:iw/2:0" if keep == "right" else \
        "iw:ih/2:0:0" if keep == "top" else "iw:ih/2:0:ih/2"
    a, b = ("[h]", "[f]") if keep in ("left", "top") else ("[f]", "[h]")
    stack = "hstack" if horiz else "vstack"
    graph = (f"[0:v]split[o][c];[c]crop={half},split[h][x];[x]{flip}[f];{a}{b}{stack},"
             f"scale={i.width - i.width % 2}:{i.height - i.height % 2},setsar=1[m];"
             f"[o][m]overlay=enable='between(t,{start:g},{stop:g})'[v]")
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-filter_complex", graph, "-map", "[v]"]
    if has_audio(src):
        cmd += ["-map", "0:a", "-c:a", "copy"]
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    import subprocess
    r = subprocess.run(cmd + _VIDEO_OUT + [out], capture_output=True)
    if r.returncode != 0:
        raise EditError("could not write the mirror clip: " + r.stderr.decode(errors="replace")[-300:])
    return out


def radial_blur_frame(frame, amount: float, centre=(0.5, 0.5), samples: int = 12):
    """One frame of the radial blur: copies of the frame scaled up round `centre` (shares of width and
    height) by up to 1 + 0.3 * `amount`, averaged, so it smears outward from that point. 0 is the frame."""
    import cv2
    import numpy as np
    if amount <= 0:
        return frame
    h, w = frame.shape[:2]
    cx, cy = centre[0] * w, centre[1] * h
    f = np.asarray(frame, np.float32)
    acc = np.zeros_like(f)
    top = 1 + 0.3 * amount
    for k in range(samples):
        s = 1 + (top - 1) * k / max(samples - 1, 1)
        M = np.float32([[s, 0, cx * (1 - s)], [0, s, cy * (1 - s)]])
        acc += cv2.warpAffine(f, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return np.clip(acc / samples + 0.5, 0, 255).astype(np.uint8)


def radial_hit(src: str, out: str, at, length: float = 0.2, strength: float = 0.7, centre=(0.5, 0.5),
               max_width: int = 1080) -> str:
    """The radial blur hit (DM reel #26, simon__saad's 'viral effects, gym edition'): on each beat in `at`
    (seconds, one or a list) the shot smears outward from `centre` for `length` seconds, hardest on the beat
    and easing out, inside one shot rather than as a cut transition. `strength` 0.1 to 1. Frames are
    streamed; audio is kept."""
    import subprocess

    import numpy as np
    beats = sorted(float(a) for a in (at if isinstance(at, (list, tuple)) else [at]))
    if not beats or not 0.03 <= length <= 1.0 or not 0.1 <= strength <= 1.0:
        raise EditError("radial hit needs a beat, length 0.03 to 1 s and strength 0.1 to 1")
    if not (0 <= centre[0] <= 1 and 0 <= centre[1] <= 1):
        raise EditError("the centre is x,y as shares of the frame, 0 to 1")
    i = info(src)
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    fps = i.fps or 30
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
           "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n = w * h * 3, 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / fps
            n += 1
            e = max((1 - (t - b) / length) ** 2 for b in beats if b - 0.5 / fps <= t < b + length) \
                if any(b - 0.5 / fps <= t < b + length for b in beats) else 0.0
            if e <= 0:
                enc.stdin.write(buf)
                continue
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            enc.stdin.write(radial_blur_frame(f, strength * min(1.0, e), centre).tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0:
        raise EditError("could not write the radial hit clip")
    return out


def glow_frame(frame, matte, on: float = 1.0, room: float = 0.55, glow: float = 0.03, colour=(255, 255, 255)):
    """One frame of the flicker silhouette: the room pulled darker by `room` (0 leaves it, 1 is black) and
    his shape filled with a bright `colour` and a soft glow `glow` of the width wide, at strength `on`
    (0 is the plain frame with the room darkened, 1 is fully lit)."""
    import cv2
    import numpy as np
    h, w = frame.shape[:2]
    f = frame.astype(np.float32) * (1 - room)
    m = np.asarray(matte, np.float32)
    if on <= 0:
        return np.clip(f + 0.5, 0, 255).astype(np.uint8)
    halo = cv2.GaussianBlur(m, (0, 0), max(1.0, glow * w))
    a = np.clip(np.maximum(m, halo * 1.4) * on, 0, 1)[..., None]
    lit = np.array(colour, np.float32) * (0.85 + 0.15 * m[..., None])
    return np.clip(f * (1 - a) + lit * a + 0.5, 0, 255).astype(np.uint8)


def flicker_pattern(frames: int, fps: float, rate: float = 8.0, seed: int = 11):
    """On/off strengths for the flicker: bursts of a few frames lit and dark at about `rate` changes a
    second, irregular like a failing tube, starting dark and ending lit."""
    import numpy as np
    rng = np.random.default_rng(seed)
    out, k, state = [], 0, 0.0
    while k < frames:
        run = max(1, int(round(rng.exponential(fps / rate))))
        level = 1.0 if state == 0 else float(rng.choice([0.0, 0.0, 0.35]))
        out += [level] * run
        state, k = level, k + run
    out = out[:frames]
    if frames > 3:
        out[-3:] = [1.0, 1.0, 1.0]
    return out


def flicker_silhouette(src: str, out: str, start: float = 0.0, end: float | None = None, rate: float = 8.0,
                       room: float = 0.55, colour: str = "#ffffff", max_width: int = 1080, matter=None) -> str:
    """The flicker silhouette (DM study 7 Dec, filianospyre's "FLICKR"): from `start` to `end` the room goes
    dark and his shape lights up as a glowing white figure that flickers on and off like a failing light,
    about `rate` times a second, ending lit; the clip is untouched outside. Good under a beat drop or an
    intro title. His shape comes from the person matte (everyone in frame lights up)."""
    import subprocess

    import numpy as np
    if not 1 <= rate <= 20 or not 0 <= room <= 1:
        raise EditError("flicker needs rate 1 to 20 a second and room 0 to 1")
    c = colour.lstrip("#")
    if len(c) != 6:
        raise EditError("colour is #rrggbb")
    rgb = tuple(int(c[k:k + 2], 16) for k in (0, 2, 4))
    i = info(src)
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("flicker needs end after start")
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    fps = i.fps or 30
    pattern = flicker_pattern(int((stop - start) * fps) + 2, fps, rate)
    if matter is None:
        matter = _mediapipe_matter(fps)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
           "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n, k = w * h * 3, 0, 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / fps
            n += 1
            if not start <= t <= stop:
                enc.stdin.write(buf)
                continue
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            on = pattern[min(k, len(pattern) - 1)]
            k += 1
            enc.stdin.write(glow_frame(f, matter(f, n - 1), on, room, colour=rgb).tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
        if hasattr(matter, "close"):
            matter.close()
    if enc.returncode != 0:
        raise EditError("could not write the flicker clip")
    return out


def _ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def _place(canvas, src, x0: int, x1: int, y0: int, y1: int, dx: int = 0, dy: int = 0) -> None:
    """Copy src[y0:y1, x0:x1] into canvas moved by (dx, dy), clipped to the frame."""
    h, w = canvas.shape[:2]
    ty0, ty1, tx0, tx1 = y0 + dy, y1 + dy, x0 + dx, x1 + dx
    cy0, cy1, cx0, cx1 = max(0, ty0), min(h, ty1), max(0, tx0), min(w, tx1)
    if cy1 <= cy0 or cx1 <= cx0:
        return
    canvas[cy0:cy1, cx0:cx1] = src[cy0 - dy:cy1 - dy, cx0 - dx:cx1 - dx]


def strip_frame(frames, final, p: float, strips: int = 6, gap: int = 8):
    """One frame of the strip collage at progress `p` (0 to 1). `frames` are the montage clips' current
    frames, `final` the closing shot's. Up to 0.4: tall strips slide in from above and below, each showing its
    own clip; 0.4 to 0.7: wide bands slide in from the sides over them; 0.7 to 1: band by band the
    closing shot takes over and the gaps close, so p = 1 is the closing shot whole."""
    import numpy as np
    h, w = final.shape[:2]
    canvas = np.zeros_like(final)
    m = len(frames)
    if p < 0.7:
        sw = w / strips
        for i in range(strips):
            x0, x1 = int(i * sw + gap / 2), int((i + 1) * sw - gap / 2)
            e = _ease((p - i * 0.035) / 0.16)
            dy = int(round((1 - e) * h * (1 if i % 2 else -1)))
            _place(canvas, frames[i % m], x0, x1, 0, h, 0, dy)
        if p < 0.4:
            return canvas
    bh = h / strips
    close = 0.0 if p < 0.7 else _ease((p - 0.7) / 0.3)
    g = gap * (1 - close)
    for j in range(strips):
        y0, y1 = int(round(j * bh + g / 2)), int(round((j + 1) * bh - g / 2))
        if p < 0.7:
            e = _ease((p - 0.4 - j * 0.025) / 0.14)
            dx = int(round((1 - e) * w * (1 if j % 2 else -1)))
            _place(canvas, frames[(j + 1) % m], 0, w, y0, y1, dx, 0)
        else:
            take = p >= 0.7 + j * 0.035
            _place(canvas, final if take else frames[(j + 1) % m], 0, w, y0, y1)
    return canvas


def strip_collage(clips: list[str], out: str, duration: float = 3.0, strips: int = 6, tail: float = 1.5,
                  max_width: int = 1080) -> str:
    """The strip collage opener (DM study 7 Dec, cal1star): the montage clips (all but the last of `clips`)
    play as tall strips side by side, reshuffle into wide bands, then the last clip takes over band by band
    and plays on whole for `tail` seconds. Every clip is cropped to the last clip's frame and starts from its
    beginning; the sound is the last clip's. About 3 s is the reference's length."""
    import subprocess

    import numpy as np
    if len(clips) < 2 or len(clips) > 9:
        raise EditError("strip collage needs 2 to 9 clips (the last is the shot it settles on)")
    if not 1.0 <= duration <= 8.0 or not 3 <= strips <= 12 or not 0 <= tail <= 10:
        raise EditError("strip collage needs duration 1 to 8 s, strips 3 to 12 and tail 0 to 10 s")
    last = info(clips[-1])
    w, h = last.width, last.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    fps = last.fps or 30
    total = duration + tail
    fit = f"fps={fps:g},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"

    def decoder(path: str, length: float):
        return subprocess.Popen(["ffmpeg", "-v", "error", "-stream_loop", "-1", "-i", path, "-t", f"{length:.3f}",
                                 "-vf", fit, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)

    decs = [decoder(c, duration) for c in clips[:-1]]
    fin = subprocess.Popen(["ffmpeg", "-v", "error", "-i", clips[-1], "-t", f"{total:.3f}", "-vf", fit, "-f",
                            "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
           "-i", "-"]
    if has_audio(clips[-1]):
        cmd += ["-i", clips[-1], "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-t", f"{total:.3f}"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n = w * h * 3, 0
    held = [np.zeros((h, w, 3), np.uint8) for _ in decs]
    try:
        while True:
            buf = fin.stdout.read(size)
            if len(buf) < size:
                break
            t = n / fps
            n += 1
            if t >= duration:
                enc.stdin.write(buf)
                continue
            for k, d in enumerate(decs):
                b = d.stdout.read(size)
                if len(b) == size:
                    held[k] = np.frombuffer(b, np.uint8).reshape(h, w, 3)
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            enc.stdin.write(strip_frame(held, f, t / duration, strips).tobytes())
    finally:
        for d in decs + [fin]:
            d.stdout.close()
            d.kill()
            d.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0:
        raise EditError("could not write the strip collage")
    return out


def stack_filter(width: int = 1080, height: int = 1920, band: float = 0.3, fade: float = 0.8,
                 opacity: float = 0.85, colour: bool = False) -> str:
    """The ffmpeg graph for ghost_stack: input 0 fills the frame in colour; inputs 1 and 2 become bands
    across the top and bottom (`band` of the height each), grey and see-through, fading in over `fade`
    seconds. colour=True gives the payoff panel instead: three stacked colour bands, no fade."""
    if not 0.1 <= band <= 0.45:
        raise EditError("band is a share of the height from 0.1 to 0.45")
    bh = int(round(height * band / 2) * 2)
    cover = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1"
    parts = [f"[0:v]{cover},format=yuv420p[c]"]
    for i in (1, 2):
        g = f"[{i}:v]{cover},crop={width}:{bh}:0:(ih-{bh})/2"
        if colour:
            g += ",format=yuva420p"
        else:
            # grey, a touch softer in contrast, never more colour: the look stays calm
            g += (f",hue=s=0,eq=contrast=0.92,format=yuva420p,colorchannelmixer=aa={opacity:g}"
                  f",fade=t=in:st=0:d={fade:g}:alpha=1")
        parts.append(f"{g}[g{i}]")
    parts.append(f"[c][g1]overlay=0:0:eof_action=pass[t]")
    parts.append(f"[t][g2]overlay=0:{height - bh}:eof_action=pass,format=yuv420p[v]")
    return ";".join(parts)


def ghost_stack(src: str, out: str, start: float, end: float, others: list[str] | None = None,
                offset: float = 0.6, band: float = 0.3, fade: float = 0.8, colour: bool = False,
                width: int = 1080, height: int = 1920) -> str:
    """The ghost pose stack (ishaanthakurr's physique reel, Nov 2026): the pose plays in colour while
    grey ghosts of other poses fade in above and below him. `others` are up to two clips for the top and
    bottom bands (their start is used); without them the same clip is used `offset` seconds ahead and
    behind, so the ghosts are his own next and last moves. colour=True is the three-up colour panel the
    reel cuts to after it."""
    if end <= start:
        raise EditError("end must be after start")
    dur = end - start
    others = list(others or [])
    if len(others) > 2:
        raise EditError("give at most two other clips (top and bottom)")
    srcs = [(src, start)]
    for i, sign in enumerate((1, -1)):
        srcs.append((others[i], 0.0) if i < len(others) else (src, max(0.0, start + sign * offset)))
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for path, at in srcs:
        cmd += ["-ss", f"{at:.3f}", "-t", f"{dur:.3f}", "-i", path]
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd += ["-filter_complex", stack_filter(width, height, band, fade, colour=colour), "-map", "[v]", "-an",
            *_VIDEO_OUT, out]
    run(cmd)
    return out


def screen_overlay(base: str, rec: str, out: str, at: float = 0.0, rec_start: float = 0.0, length: float | None = None,
                   crop: list[float] | None = None, x: float = 0.5, y: float = 0.3, width: float = 0.8,
                   mode: str = "screen", fade: float = 0.15, rec_audio: float = 0.0) -> str:
    """A phone screen recording laid over a clip with its black keyed out (the real-way Control Center edit,
    burner report 29 Nov: record the swipe-down on a black screen, put it over the footage, blend Screen).
    `at` is when it appears in the clip; `rec_start` and `length` pick the part of the recording; `crop`
    [x, y, w, h] keeps a box of the recording (shares of its frame); `x`, `y` place its centre and `width`
    its width (shares of the clip's frame). mode "screen" (black vanishes, light parts glow through) or
    "key" (black cut out, the rest solid). `rec_audio` 0 to 1 mixes in the recording's own sound."""
    if mode not in ("screen", "key"):
        raise EditError("screen_overlay mode is screen or key")
    if not 0.05 <= width <= 1.5 or not 0 <= rec_audio <= 1:
        raise EditError("screen_overlay needs width 0.05 to 1.5 and rec_audio 0 to 1")
    if not Path(rec).exists():
        raise EditError(f"no screen recording at {rec}")
    b, r = info(base), info(rec)
    span = length if length is not None else r.duration - rec_start
    if span <= 0 or rec_start < 0 or at < 0:
        raise EditError("screen_overlay needs a positive length inside the recording")
    cx, cy, cw, ch = crop or [0, 0, 1, 1]
    if not (0 <= cx < 1 and 0 <= cy < 1 and 0 < cw <= 1 - cx + 1e-9 and 0 < ch <= 1 - cy + 1e-9):
        raise EditError("crop is [x, y, w, h] as shares of the recording, inside it")
    W, H = b.width - b.width % 2, b.height - b.height % 2
    ow = max(2, int(W * width) // 2 * 2)
    e = max(fade, 1e-3)
    rec_chain = (f"[1:v]trim=start={rec_start:.3f}:duration={span:.3f},setpts=PTS-STARTPTS+{at:.3f}/TB,fps={b.fps:g},"
                 f"crop=iw*{cw:.4f}:ih*{ch:.4f}:iw*{cx:.4f}:ih*{cy:.4f},scale={ow}:-2")
    a = f"clip((T-{at:.3f})/{e},0,1)*clip(({at + span:.3f}-T)/{e},0,1)"
    if mode == "screen":
        # the recording on a black frame the size of the clip, then screen-blended: black adds nothing
        vf = (f"{rec_chain}[r];color=black:s={W}x{H}:r={b.fps:g}:d={b.duration:.3f}[k];"
              f"[k][r]overlay=x=W*{x:.4f}-w/2:y=H*{y:.4f}-h/2:eof_action=pass,format=gbrp[top];"
              f"[0:v]crop={W}:{H},format=gbrp[bot];"
              f"[bot][top]blend=all_expr='A+(255-A)*B/255*{a}'{_window(at, at + span)},format=yuv420p[v]")
    else:
        vf = (f"{rec_chain},format=rgba,colorkey=black:0.12:0.08,colorchannelmixer=aa=1[r];"
              f"[0:v]crop={W}:{H}[bg];[bg][r]overlay=x=W*{x:.4f}-w/2:y=H*{y:.4f}-h/2:eof_action=pass:"
              f"enable='between(t,{at:.3f},{at + span:.3f})',format=yuv420p[v]")
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", base, "-i", rec]
    maps = ["-map", "[v]"]
    if has_audio(base) and rec_audio > 0 and has_audio(rec):
        vf += (f";[1:a]atrim=start={rec_start:.3f}:duration={span:.3f},asetpts=PTS-STARTPTS,"
               f"adelay={int(at * 1000)}:all=1,volume={rec_audio}[ra];[0:a][ra]amix=inputs=2:normalize=0:duration=first[a]")
        maps += ["-map", "[a]", "-c:a", "aac", "-b:a", "192k"]
    elif has_audio(base):
        maps += ["-map", "0:a", "-c:a", "copy"]
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    run(cmd + ["-filter_complex", vf] + maps + _VIDEO_OUT + ["-t", f"{b.duration:.3f}", out])
    return out

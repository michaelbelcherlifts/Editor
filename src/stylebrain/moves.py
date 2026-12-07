"""The keyframe engine (Michael's checklist, 7 Dec 2026: scale, position, rotation, opacity, speed, masks and effect
parameters keyed over time). One move is a set of keyframed tracks, each a list of [time, value, ease], with time
in seconds (or "4f" for frames) from the move's start:

    scale     1 = 100%                       x, y      shift in shares of the frame (x right, y down)
    rot       degrees, + is anticlockwise    anchor_x, anchor_y   the point zoom and spin happen about (0..1)
    lock      0..1: carry the anchor to the centre of the frame (with `follow`, a tracking zoom or reframe)
    mblur     shutter (1 = a whole frame): motion blur made by averaging the move between frames
    blur      gaussian blur, share of the width        rgb    red/blue split, share of the width
    exposure  stops (+ brighter)             sat       0..1 only: colour drained toward black and white
    glow      bloom on the highlights        flash     0..1 toward white      opacity   0..1 over the background
    spot      0..1 darkness round a soft spotlight (on him with `follow`)    spot_r  its radius
    echo      0..1 ghost trails of the frames before    speed  playback speed: 0 freezes, -1 plays backwards
    wipe      0..1 how much of the next clip is revealed, through `"shape"`: luma (bright parts first), circle,
              diamond, star, heart, left, right, up, down, clock, bars, split (a hard divider with a line), or
              person (the next shot shows through his body first, then spreads out from him)

Eases: linear, in, out, inout, back (overshoots and settles), hold (keeps the value, then jumps), and
"bezier:x1,y1,x2,y2" (the curve handles, as in Resolve's curve editor or CSS).

Generators add to the tracks: `shake` (handheld or a decaying impact jolt on x, y and rot), `pulse` (a bump on
every beat, on any track), `stutter` (each chunk of frames played twice). With `follow` the anchor and the
spotlight sit on him (MediaPipe's person mask, smoothed). With `--next B` the move is a transition: the moved
layer is cut over the next clip (or the next clip moves in over this one, `"layer": "next"`), and the next clip
carries on after.

Every move is baked by one streaming pass (`stylebrain keyframe CLIP --preset NAME --at T --out OUT`) and can be
written as a Fusion comp with the same keyframes (`--fusion FILE.setting`), to paste on the Fusion page of the
clip in DaVinci Resolve.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

from .edl import EditError

DATA = Path(__file__).parent / "data" / "moves.json"

DEFAULTS = {"scale": 1.0, "x": 0.0, "y": 0.0, "rot": 0.0, "anchor_x": 0.5, "anchor_y": 0.5, "lock": 0.0,
            "mblur": 0.0, "blur": 0.0, "rgb": 0.0, "exposure": 0.0, "sat": 1.0, "glow": 0.0, "flash": 0.0,
            "opacity": 1.0, "spot": 0.0, "spot_r": 0.38, "echo": 0.0, "speed": 1.0, "wipe": 0.0,
            "leak": 0.0}
TRACKS = tuple(DEFAULTS)
EASES = ("linear", "in", "out", "inout", "back", "hold")
SHAPES = ("luma", "circle", "diamond", "star", "heart", "left", "right", "up", "down", "clock", "bars", "split", "person")


# Time and easing ---------------------------------------------------------------------------------------------

def secs(v, fps: float) -> float:
    """A key time: seconds, or "Nf" for N frames."""
    if isinstance(v, (int, float)):
        return float(v)
    m = re.fullmatch(r"\s*(-?[\d.]+)\s*f\s*", str(v))
    if m:
        return float(m.group(1)) / fps
    try:
        return float(v)
    except ValueError:
        raise EditError(f"a key time is seconds or frames like 4f, not {v!r}") from None


def _bezier(u: float, x1: float, y1: float, x2: float, y2: float) -> float:
    """CSS-style cubic bezier: find s with x(s) = u, return y(s)."""
    def coord(s, a, b):
        return 3 * a * s * (1 - s) ** 2 + 3 * b * s * s * (1 - s) + s ** 3
    lo, hi = 0.0, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if coord(mid, x1, x2) < u:
            lo = mid
        else:
            hi = mid
    return coord((lo + hi) / 2, y1, y2)


def ease(name: str, u: float) -> float:
    u = min(1.0, max(0.0, u))
    if name in (None, "", "linear"):
        return u
    if name == "in":
        return u ** 3
    if name == "out":
        return 1 - (1 - u) ** 3
    if name == "inout":
        return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2
    if name == "back":                                   # overshoot past the target, then settle
        c1 = 1.70158
        c3 = c1 + 1
        return 1 + c3 * (u - 1) ** 3 + c1 * (u - 1) ** 2
    if name == "hold":
        return 0.0 if u < 1 else 1.0
    if str(name).startswith("bezier:"):
        try:
            x1, y1, x2, y2 = (float(v) for v in name.split(":", 1)[1].split(","))
        except ValueError:
            raise EditError(f"bezier ease is bezier:x1,y1,x2,y2, not {name!r}") from None
        return _bezier(u, x1, y1, x2, y2)
    raise EditError(f"ease is one of {', '.join(EASES)} or bezier:x1,y1,x2,y2, not {name!r}")


def sample(keys: list, t: float) -> float:
    """The value of one keyframed track at time t (keys already in seconds, sorted)."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0, e0), (t1, v1, _) in zip(keys, keys[1:]):
        if t < t1:
            if t1 <= t0:
                return v1
            return v0 + (v1 - v0) * ease(e0, (t - t0) / (t1 - t0))
    return keys[-1][1]


# A move ----------------------------------------------------------------------------------------------------

def presets() -> dict:
    return json.loads(DATA.read_text())


def load(preset: str | None = None, keys: str | dict | None = None) -> dict:
    """A move: a preset from data/moves.json, or keys given as JSON (a file or text), or a preset with keys
    laid over it."""
    move: dict = {}
    if preset:
        ps = presets()
        if preset not in ps:
            raise EditError(f"no move {preset!r}; `stylebrain keyframe-list` lists them")
        move = json.loads(json.dumps(ps[preset]))
    if keys:
        if isinstance(keys, str):
            p = Path(keys)
            try:
                keys = json.loads(p.read_text() if p.suffix == ".json" and p.exists() else keys)
            except json.JSONDecodeError as e:
                raise EditError(f"--keys is JSON: {e}") from None
        extra = keys if "tracks" in keys else {"tracks": keys}
        move.setdefault("tracks", {}).update(extra.get("tracks", {}))
        for k, v in extra.items():
            if k != "tracks":
                move[k] = v
    if not move.get("tracks") and not move.get("shake") and not move.get("pulse") and not move.get("stutter"):
        raise EditError("give a --preset or --keys")
    for name in move.get("tracks", {}):
        if name not in TRACKS:
            raise EditError(f"no track {name!r}; tracks are {', '.join(TRACKS)}")
    return move


class Plan:
    """A move resolved for one clip: tracks in seconds, the beats, the length of the move."""

    def __init__(self, move: dict, fps: float, beats: list[float] | None = None, at: float = 0.0,
                 stretch: float = 1.0, strength: float = 1.0):
        self.move, self.fps, self.at = move, fps, at
        self.beats = [b - at for b in (beats or [])]
        self.tracks: dict[str, list] = {}
        for name, keys in move.get("tracks", {}).items():
            ks = []
            for k in keys:
                if not 2 <= len(k) <= 3:
                    raise EditError(f"{name}: a key is [time, value] or [time, value, ease]")
                v = float(k[1])
                if strength != 1 and name not in ("speed", "anchor_x", "anchor_y", "spot_r", "sat", "opacity"):
                    v = DEFAULTS[name] + (v - DEFAULTS[name]) * strength
                ks.append([secs(k[0], fps) * stretch, v, k[2] if len(k) > 2 else "linear"])
            ks.sort(key=lambda k: k[0])
            for k in ks:
                ease(k[2], 0.5)                     # an unknown ease fails now, not halfway through a render
            if name == "sat" and max(k[1] for k in ks) > 1.0001:
                raise EditError("sat only drains colour (0..1): the house rule is never a saturation boost")
            self.tracks[name] = ks
        for p in move.get("pulse", []):
            if p.get("track", "scale") not in TRACKS:
                raise EditError(f"pulse track {p.get('track')!r} is not a track")
            if not self.beats and "every" not in p:
                raise EditError("this move pulses on the beat: give --beats 1.0,1.5,... or --beats auto")
        self.follow = bool(move.get("follow"))
        ends = [k[-1][0] for k in self.tracks.values()]
        ends += [secs(s.get("to", 0), fps) * stretch for s in move.get("shake", []) if s.get("to") is not None]
        ends += [secs(p.get("to", 0), fps) * stretch for p in move.get("pulse", []) if p.get("to") is not None]
        if move.get("stutter"):
            ends.append(secs(move["stutter"].get("to", 0.5), fps) * stretch)
        self.span = max(ends + [0.0])
        self.stretch = stretch
        self.strength = strength

    def params(self, t: float) -> dict:
        """Every parameter at t seconds from the move's start (t < 0 or past the end: the ends of the keys)."""
        p = dict(DEFAULTS)
        for name, keys in self.tracks.items():
            p[name] = sample(keys, t)
        for s in self.move.get("shake", []):
            a, b = secs(s.get("from", 0), self.fps) * self.stretch, s.get("to")
            b = None if b is None else secs(b, self.fps) * self.stretch
            if t < a or (b is not None and t > b):
                continue
            fall = 1.0
            if s.get("decay") and b is not None and b > a:
                fall = (1 - (t - a) / (b - a)) ** 2
            amp = s.get("amp", 0.01) * fall * self.strength
            f = s.get("freq", 8.0)
            seed = s.get("seed", 7)
            p["x"] += amp * _noise(t * f, seed)
            p["y"] += amp * _noise(t * f, seed + 11)
            p["rot"] += s.get("rot", 0.0) * fall * self.strength * _noise(t * f, seed + 23)
        for pu in self.move.get("pulse", []):
            track = pu.get("track", "scale")
            length = secs(pu.get("len", 0.18), self.fps)
            hits = self.beats
            if "every" in pu:
                step = secs(pu["every"], self.fps)
                stop = secs(pu.get("to", 4), self.fps) * self.stretch
                hits = [k * step for k in range(int(stop / step) + 1)]
            amount = pu.get("amount", 0.04) * self.strength
            for h in hits:
                if h <= t < h + length:
                    u = (t - h) / length
                    p[track] += amount * (1 - u) ** 2 if pu.get("shape") != "square" else amount
        return p

    def source_times(self, duration: float, total_frames: int) -> list[float]:
        """For a move with `speed` or `stutter`: the source time of every output frame (the clip is re-timed in the
        window and plays on at normal speed after it)."""
        fps = self.fps
        out, n = [], 0
        src_end = None
        st = self.move.get("stutter")
        while True:
            t = n / fps
            if t < self.at:
                src = t
            elif t <= self.at + self.span:
                u = t - self.at
                if st:
                    a = secs(st.get("from", 0), fps) * self.stretch
                    chunk = secs(st.get("chunk", "3f"), fps)
                    times = int(st.get("times", 2))
                    if u < a:
                        src = self.at + u
                    else:
                        src = self.at + a + _stutter(u - a, chunk, times, fps)
                else:
                    src = self._integral(u)
                src_end = max(0.0, src)
            else:
                src = (src_end if src_end is not None else self.at) + (t - self.at - self.span)
            if src > duration - 0.5 / fps or n > total_frames * 8 + 600:
                break
            out.append(max(0.0, src))
            n += 1
        return out

    def _integral(self, u: float) -> float:
        """The source time reached u seconds into the move, playing at the keyed speed."""
        steps = max(1, int(round(u * self.fps * 4)))
        dt = u / steps
        s = self.at
        for k in range(steps):
            s += dt * self.params((k + 0.5) * dt)["speed"]
        return s

    @property
    def retimed(self) -> bool:
        return "speed" in self.tracks or bool(self.move.get("stutter"))


def _stutter(w: float, chunk: float, times: int, fps: float) -> float:
    """Source seconds reached w seconds into a stutter where each chunk of frames plays `times` times."""
    wf, cf = int(round(w * fps)), max(1, int(round(chunk * fps)))
    return (cf * (wf // (cf * times)) + wf % cf) / fps


def _noise(x: float, seed: int) -> float:
    """Smooth noise in -1..1: a few sines with fixed odd ratios and seeded phases."""
    r = (seed * 9301 + 49297) % 233280 / 233280
    return (math.sin(x * 1.0 + r * 6.283) * 0.5 + math.sin(x * 2.31 + r * 12.1) * 0.3
            + math.sin(x * 4.97 + r * 3.7) * 0.2)


# Frames ----------------------------------------------------------------------------------------------------

def _matrix(p: dict, w: int, h: int, ax: float, ay: float):
    """The 2x3 affine for scale, rotation and shift about the anchor (and the lock that carries it to centre)."""
    import cv2
    m = cv2.getRotationMatrix2D((ax * w, ay * h), p["rot"], p["scale"])
    m[0, 2] += p["x"] * w + p["lock"] * (0.5 - ax) * w
    m[1, 2] += p["y"] * h + p["lock"] * (0.5 - ay) * h
    return m


def _warp(img, m, w: int, h: int, edge: str):
    import cv2
    border = cv2.BORDER_REFLECT_101 if edge == "mirror" else cv2.BORDER_CONSTANT
    return cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=border)


def _moving(p: dict) -> bool:
    return abs(p["scale"] - 1) > 1e-4 or abs(p["rot"]) > 1e-3 or abs(p["x"]) > 1e-5 or abs(p["y"]) > 1e-5 or p["lock"] > 1e-4


class Tracker:
    """Where he is in each frame (the centre of the person mask, a little above it for the chest), smoothed."""

    def __init__(self, smooth: float = 0.85, who=None):
        self.smooth, self.pos, self.seg, self.mp, self.ms = smooth, None, None, None, 0
        self.matte = None
        self.who = sorted(who or [], key=lambda k: k[0])     # [[t, "left" | "right" | "both"]]: who to frame when

    def _target(self, t: float) -> str:
        pick = "both"
        for at, name in self.who:
            if t + 1e-6 >= at:
                pick = name
        return pick

    def __call__(self, frame, fps: float, t: float = 0.0):
        import cv2
        import numpy as np
        if self.seg is None:
            try:
                from .people import _segmenter
                self.mp, self.seg = _segmenter(True)
            except Exception:
                self.seg = False
        found = None
        if self.seg:
            small = cv2.resize(frame, (256, int(256 * frame.shape[0] / frame.shape[1])))
            self.ms += int(1000 / fps)
            r = self.seg.segment_for_video(self.mp.Image(image_format=self.mp.ImageFormat.SRGB,
                                                         data=np.ascontiguousarray(small)), self.ms)
            m = 1 - np.squeeze(r.confidence_masks[0].numpy_view())
            self.matte = cv2.resize(m, (frame.shape[1], frame.shape[0]))
            if self.who and m.mean() > 0.01:
                m = pick_person(m, self._target(t))
            if m.mean() > 0.01:
                ys, xs = np.mgrid[0:m.shape[0], 0:m.shape[1]]
                wsum = m.sum()
                cx, cy = float((xs * m).sum() / wsum / m.shape[1]), float((ys * m).sum() / wsum / m.shape[0])
                top = float(ys[m > 0.5].min() / m.shape[0]) if (m > 0.5).any() else cy
                found = (cx, top + (cy - top) * 0.55)          # chest height: between the head and the middle
        if found is None:
            found = self.pos or (0.5, 0.45)
        if self.pos is None:
            self.pos = found
        else:
            k = self.smooth
            self.pos = (self.pos[0] * k + found[0] * (1 - k), self.pos[1] * k + found[1] * (1 - k))
        return self.pos

    def close(self):
        if self.seg:
            self.seg.close()


WHO = ("left", "right", "both")


def pick_person(m, who: str):
    """The part of a person mask that is one person: `left` or `right` is the biggest blob on that side of the
    two biggest (a two-shot), `both` the whole mask. With only one person in frame it is that person."""
    import cv2
    import numpy as np
    if who not in WHO:
        raise EditError(f"who is one of {', '.join(WHO)}")
    if who == "both":
        return m
    n, labels, stats, cents = cv2.connectedComponentsWithStats((m > 0.5).astype(np.uint8))
    blobs = sorted(range(1, n), key=lambda k: -stats[k, cv2.CC_STAT_AREA])[:2]
    blobs = [k for k in blobs if stats[k, cv2.CC_STAT_AREA] > 0.08 * m.size * max(0.01, float((m > 0.5).mean()))]
    if len(blobs) < 2:
        return m
    k = min(blobs, key=lambda b: cents[b][0]) if who == "left" else max(blobs, key=lambda b: cents[b][0])
    return m * (labels == k)


def parse_who(text: str | None) -> list:
    """'0:left,2.5:right' -> [[0.0, 'left'], [2.5, 'right']]."""
    out = []
    for part in (text or "").split(","):
        if not part.strip():
            continue
        if ":" not in part:
            raise EditError("--who is TIME:left|right|both, comma separated, e.g. 0:left,2.5:right")
        t, name = part.split(":", 1)
        name = name.strip()
        if name not in WHO:
            raise EditError(f"who is one of {', '.join(WHO)}")
        out.append([float(t), name])
    return out


def wipe_mask(p: float, shape: str, h: int, w: int, soft: float = 0.12, top=None, matte=None, cx: float = 0.5,
              cy: float = 0.5):
    """How much of the next clip shows at each pixel (0..1) when a wipe of `shape` is `p` of the way through."""
    import numpy as np
    if shape not in SHAPES:
        raise EditError(f"wipe shape is one of {', '.join(SHAPES)}")
    if p <= 0:
        return np.zeros((h, w), np.float32)
    if p >= 1:
        return np.ones((h, w), np.float32)
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = xs / w, ys / h
    dx, dy = (xs - cx * w) / max(w, h), (ys - cy * h) / max(w, h)
    if shape == "luma":
        lum = (top[..., 0] * 0.2126 + top[..., 1] * 0.7152 + top[..., 2] * 0.0722).astype(np.float32) / 255
        d = 1 - lum                                          # the brightest parts go first
    elif shape == "circle":
        d = np.sqrt(dx ** 2 + dy ** 2)
    elif shape == "diamond":
        d = np.abs(dx) + np.abs(dy)
    elif shape in ("star", "heart"):
        ang = np.arctan2(dy, dx)
        r = np.sqrt(dx ** 2 + dy ** 2)
        if shape == "star":
            d = r / (0.62 + 0.38 * np.cos(5 * (ang + np.pi / 2)))
        else:                                                 # a heart: the polar cardioid, point down
            a = ang + np.pi / 2
            d = r / np.maximum(0.15, 0.55 * (1 - np.sin(a)) * 0.6 + 0.35 * np.abs(np.cos(a)) + 0.12)
    elif shape == "left":
        d = 1 - u
    elif shape == "right":
        d = u
    elif shape == "up":
        d = 1 - v
    elif shape == "down":
        d = v
    elif shape == "clock":
        d = (np.arctan2(dx, -dy) % (2 * np.pi)) / (2 * np.pi)
    elif shape == "bars":
        d = (v * 8) % 1.0
    elif shape == "split":
        d, soft = 1 - u, 0.002
    else:                                                     # person: inside him first, then out from his edge
        import cv2
        m = (matte if matte is not None else np.zeros((h, w), np.float32)) > 0.5
        if m.any():
            dist = cv2.distanceTransform((~m).astype(np.uint8), cv2.DIST_L2, 3) / max(w, h)
            d = np.where(m, 0.0, 0.05 + dist)
        else:
            d = np.sqrt(dx ** 2 + dy ** 2)
    d = d.astype(np.float32)
    lo, hi = float(d.min()), float(d.max())
    d = (d - lo) / max(1e-6, hi - lo)
    return np.clip((p * (1 + soft) - d) / max(1e-4, soft), 0, 1).astype(np.float32)


def render_frame(top, p: dict, ax: float, ay: float, prev_p: dict | None = None, under=None, edge: str = "mirror",
                 history=None, spot_at=None, n: int = 0, fps: float = 30.0, shape: str = "circle", matte=None,
                 line: str | None = None, leak: tuple | None = None):
    """One frame (uint8 H x W x 3) through the parameters. `under` is what shows where the moved layer does not
    cover (the next clip); without it the edges are mirrored or black."""
    import cv2
    import numpy as np
    h, w = top.shape[:2]
    f = top.astype(np.float32) / 255
    if p["echo"] > 0.001 and history:
        acc, wsum = f.copy(), 1.0
        for k, old in enumerate(reversed(history), 1):
            a = p["echo"] ** k
            acc += old.astype(np.float32) / 255 * a
            wsum += a
        f = acc / wsum
    moving = _moving(p) or (prev_p is not None and _moving(prev_p))
    alpha = None
    if moving:
        if p["mblur"] > 0.01 and prev_p is not None:
            subs = max(2, min(12, int(4 + 8 * p["mblur"])))
            acc = np.zeros_like(f)
            acc_a = np.zeros((h, w), np.float32) if under is not None or edge == "black" else None
            for k in range(subs):
                u = 1 - p["mblur"] * k / subs                  # from this frame back across the shutter
                q = {name: prev_p[name] + (p[name] - prev_p[name]) * u for name in ("scale", "rot", "x", "y", "lock")}
                m = _matrix(q, w, h, ax, ay)
                acc += _warp(f, m, w, h, edge if under is None else "black")
                if acc_a is not None:
                    acc_a += _warp(np.ones((h, w), np.float32), m, w, h, "black")
            f = acc / subs
            alpha = None if acc_a is None else acc_a / subs
        else:
            m = _matrix(p, w, h, ax, ay)
            f = _warp(f, m, w, h, edge if under is None else "black")
            if under is not None or edge == "black":
                alpha = _warp(np.ones((h, w), np.float32), m, w, h, "black")
    if p["blur"] > 1e-5:
        s = p["blur"] * w
        f = cv2.GaussianBlur(f, (0, 0), sigmaX=s, sigmaY=s)
    if p["rgb"] > 1e-5:
        d = p["rgb"] * w
        f = f.copy()
        f[..., 0] = _warp(f[..., 0], np.float32([[1, 0, d], [0, 1, 0]]), w, h, "mirror")
        f[..., 2] = _warp(f[..., 2], np.float32([[1, 0, -d], [0, 1, 0]]), w, h, "mirror")
    if abs(p["exposure"]) > 1e-4:
        f = f * (2.0 ** p["exposure"])
    if p["sat"] < 0.999:
        lum = (f[..., 0] * 0.2126 + f[..., 1] * 0.7152 + f[..., 2] * 0.0722)[..., None]
        f = lum + (f - lum) * max(0.0, p["sat"])
    if p["glow"] > 1e-3:
        from .lightfx import bloom
        f = bloom(np.clip(f, 0, 1), n, fps, threshold=0.6, radius=0.03, strength=p["glow"])
    if p["spot"] > 1e-3:
        cx, cy = spot_at or (ax, ay)
        ys, xs = np.ogrid[0:h, 0:w]
        r = max(1e-3, p["spot_r"]) * max(w, h)
        d = np.sqrt(((xs - cx * w) / 0.8) ** 2 + (ys - cy * h) ** 2) / r
        light = np.clip(1.4 - d, 0, 1) ** 1.5
        f = f * (1 - p["spot"] * (1 - light))[..., None]
    base = None
    if under is not None:
        base = under.astype(np.float32) / 255
    elif alpha is not None:
        base = np.zeros_like(f)
    o = p["opacity"]
    if alpha is not None or o < 0.999:
        a = (alpha if alpha is not None else np.ones((h, w), np.float32)) * o
        if base is None:
            base = np.zeros_like(f)
        if alpha is not None and under is not None:
            f = np.where(alpha[..., None] > 1e-4, f / np.maximum(alpha[..., None], 1e-4), 0)   # un-premultiply
        f = base + (f - base) * a[..., None]
    if p["wipe"] > 1e-4 and under is not None:
        c = spot_at or (0.5, 0.5)
        m = wipe_mask(p["wipe"], shape, h, w, top=top, matte=matte, cx=c[0], cy=c[1])
        f = f + (under.astype(np.float32) / 255 - f) * m[..., None]
        if line and 0 < p["wipe"] < 1:                           # the divider of a split screen
            x = int(round((1 - p["wipe"]) * w))
            f[:, max(0, x - 2):x + 2] = _line_colour(line)
    if p["flash"] > 1e-3:
        f = f + (1 - f) * p["flash"]
    if p["leak"] > 1e-3:                                     # warm film leak screened over the cut
        from .lightfx import light_leak
        colour, side = leak or ("#ff8a3d", "left")
        f = light_leak(np.clip(f, 0, 1), n, fps, colour=colour, edge=side, strength=min(1.0, p["leak"]),
                       speed=2.5, size=0.55 + 0.6 * p["leak"])
        f = f + (1 - f) * max(0.0, p["leak"] - 0.75) * 1.6   # at its peak the leak burns out to near white
    return (np.clip(f, 0, 1) * 255 + 0.5).astype(np.uint8)


def _line_colour(c: str):
    import numpy as np
    c = c.lstrip("#") if c.startswith("#") else {"white": "ffffff", "black": "000000"}.get(c, "ffffff")
    return np.array([int(c[k:k + 2], 16) / 255 for k in (0, 2, 4)], np.float32)


# Baking ----------------------------------------------------------------------------------------------------

def _read_all(src: str, w: int, h: int):
    import subprocess

    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt",
                          "rgb24", "-"], capture_output=True, check=True).stdout
    size = w * h * 3
    return [np.frombuffer(raw[k:k + size], np.uint8).reshape(h, w, 3) for k in range(0, len(raw) - size + 1, size)]


def _beats(clip: str, beats) -> list[float]:
    if not beats:
        return []
    if isinstance(beats, str) and beats.strip() == "auto":
        from .music import analyse
        return analyse(clip, cache=None)["beats"]
    if isinstance(beats, str):
        try:
            return [float(b) for b in beats.split(",") if b.strip()]
        except ValueError:
            raise EditError("--beats is times in seconds, 1.0,1.5,2.0, or auto") from None
    return [float(b) for b in beats]


def bake(src: str, out: str, move: dict, at: float = 0.0, beats=None, next_clip: str | None = None,
         stretch: float = 1.0, strength: float = 1.0, max_width: int = 1080) -> dict:
    """The clip with the move from `at`. Returns {out, frames, length, retimed}. Sound: kept as it is, except a
    re-timed stretch (frozen, reversed, ramped), which is silent and the sound picks up in sync after it."""
    import subprocess
    from collections import deque

    import numpy as np

    from .bake import _VIDEO_OUT
    from .media import has_audio, info
    i = info(src)
    fps = i.fps or 30
    plan = Plan(move, fps, _beats(src, beats), at, stretch, strength)
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    if at > i.duration:
        raise EditError(f"--at {at:g} is past the end of the clip ({i.duration:.2f} s)")
    layer_next = move.get("layer") == "next"
    if "wipe" in move.get("tracks", {}) and not next_clip:
        raise EditError("a wipe reveals the next clip: give --next CLIP")
    shape = move.get("shape", "circle")
    if shape not in SHAPES:
        raise EditError(f"wipe shape is one of {', '.join(SHAPES)}")
    if layer_next and not next_clip:
        raise EditError("this move brings the next clip in: give --next CLIP")
    nxt = None
    if next_clip:
        ni = info(next_clip)
        nxt = subprocess.Popen(["ffmpeg", "-v", "error", "-i", next_clip, "-vf",
                                f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps:g}",
                                "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    edge = move.get("edge", "mirror")
    frames = None
    times = None
    if plan.retimed:
        frames = _read_all(src, w, h)
        times = plan.source_times(len(frames) / fps, len(frames))
        total = len(times)
    else:
        total = int(round(i.duration * fps))
    if nxt is not None:                       # a transition ends on the next clip: it plays on after the move
        total = int(math.ceil(at * fps - 0.5)) + int(round(ni.duration * fps))
    dec = None
    if frames is None:
        dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                                "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    tmp_video = str(Path(out).with_suffix(".video.mp4"))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                            "-r", f"{fps:g}", "-i", "-"] + _VIDEO_OUT + [tmp_video], stdin=subprocess.PIPE)
    tracker = Tracker(who=move.get("who")) if plan.follow or (shape == "person" and "wipe" in plan.tracks) else None
    history: deque = deque(maxlen=int(move.get("echo_frames", 4)))
    echo_gap = int(move.get("echo_gap", 2))
    recent: deque = deque(maxlen=max(1, echo_gap * history.maxlen + 1))
    size = w * h * 3
    prev_p = None
    path: list = []
    last_top = None
    written = 0
    window_end = at + plan.span
    try:
        for n in range(total):
            t = n / fps
            if frames is not None:
                if n >= len(times):
                    top = frames[-1]
                else:
                    top = frames[min(len(frames) - 1, int(round(times[n] * fps)))]
            elif nxt is None or t <= window_end + 0.5 / fps:
                buf = dec.stdout.read(size)
                if len(buf) < size:
                    if nxt is None:
                        break
                    top = last_top
                else:
                    top = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            else:
                top = last_top
            last_top = top
            under = None
            if nxt is not None and t >= at - 0.5 / fps:
                buf = nxt.stdout.read(size)
                if len(buf) < size:
                    break
                under = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
                if t > window_end + 0.5 / fps:      # the move is over: the next clip plays on as it is
                    enc.stdin.write(under.tobytes())
                    written += 1
                    continue
                if layer_next:
                    top, under = under, top
            u = t - at
            if u < -0.5 / fps:
                enc.stdin.write(top.tobytes())
                written += 1
                recent.append(top)
                continue
            p = plan.params(u)
            if plan.retimed and u > plan.span:
                p = plan.params(plan.span)
                p["speed"] = 1.0
            ax, ay = p["anchor_x"], p["anchor_y"]
            spot = None
            if tracker is not None:
                tx, ty = tracker(top, fps, max(0.0, t - at))
                if plan.follow:
                    ax, ay = tx, ty
                spot = (tx, ty)
                path.append([round(t, 4), round(ax, 4), round(ay, 4)])
            if p["echo"] > 0.001:
                history.clear()
                for k in range(echo_gap, len(recent) + 1, echo_gap):
                    if len(history) < history.maxlen:
                        history.appendleft(recent[-k])
            frame = render_frame(top, p, ax, ay, prev_p, under, edge, list(history), spot, n, fps, shape,
                                 tracker.matte if tracker is not None else None, move.get("line"),
                                 (move.get("leak_colour", "#ff8a3d"), move.get("leak_edge", "left")))
            recent.append(top)
            enc.stdin.write(frame.tobytes())
            written += 1
            prev_p = p
    finally:
        if dec is not None:
            dec.stdout.close()
            dec.wait()
        if nxt is not None:
            nxt.stdout.close()
            nxt.wait()
        enc.stdin.close()
        enc.wait()
        if tracker is not None:
            tracker.close()
    if enc.returncode != 0 or written == 0:
        raise EditError("could not write the move")
    length = written / fps
    _sound(src, next_clip, tmp_video, out, plan, length, fps)
    Path(tmp_video).unlink(missing_ok=True)
    return {"out": out, "frames": written, "length": round(length, 3), "retimed": plan.retimed,
            "span": round(min(plan.span, max(0.0, length - at)), 3), "path": path,
            "beats": [round(b + at, 4) for b in plan.beats]}


def _sound(src: str, next_clip: str | None, video: str, out: str, plan: Plan, length: float, fps: float) -> None:
    """Lay the sound back: as it was; silent through a re-timed stretch and back in sync after it; or the first
    clip's sound up to the move and the next clip's from it."""
    from .media import has_audio, run
    at, end = plan.at, plan.at + plan.span
    copy_v = ["-map", "0:v", "-c:v", "copy"]
    if next_clip:
        parts, labels = [], []
        if has_audio(src):
            parts.append(f"[1:a]atrim=0:{at:.4f},asetpts=N/SR/TB[a0]")
            labels.append("[a0]")
        else:
            parts.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{at:.4f}[a0]")
            labels.append("[a0]")
        if has_audio(next_clip):
            parts.append("[2:a]asetpts=N/SR/TB[a1]")
        else:
            parts.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{max(0.01, length - at):.4f}[a1]")
        labels.append("[a1]")
        parts.append(f"{''.join(labels)}concat=n=2:v=0:a=1[a]")
        run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", src, "-i", next_clip, "-filter_complex", ";".join(parts)]
            + copy_v + ["-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-t", f"{length:.4f}", out])
        return
    if not has_audio(src):
        run(["ffmpeg", "-v", "error", "-y", "-i", video, "-c", "copy", out])
        return
    if not plan.retimed:
        run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", src, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
             "-c:a", "aac", "-b:a", "192k", "-t", f"{length:.4f}", out])
        return
    src_after = plan.end_source()
    gap = max(0.0, end - at)
    f = (f"[1:a]atrim=0:{at:.4f},asetpts=N/SR/TB[a0];"
         f"anullsrc=r=48000:cl=stereo,atrim=0:{gap:.4f}[s];"
         f"[1:a]atrim=start={src_after:.4f},asetpts=N/SR/TB[a1];"
         "[a0]aresample=48000,aformat=channel_layouts=stereo[b0];[a1]aresample=48000,aformat=channel_layouts=stereo[b1];"
         "[b0][s][b1]concat=n=3:v=0:a=1[a]")
    run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", src, "-filter_complex", f] + copy_v
        + ["-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-t", f"{length:.4f}", out])


def _end_source(self: Plan) -> float:
    """Where the source has got to when a re-timed move ends."""
    st = self.move.get("stutter")
    if st:
        fps = self.fps
        a = secs(st.get("from", 0), fps) * self.stretch
        chunk = secs(st.get("chunk", "3f"), fps)
        times = int(st.get("times", 2))
        return self.at + a + _stutter(self.span - a, chunk, times, fps)
    return max(0.0, self._integral(self.span))


Plan.end_source = _end_source


# Fusion ----------------------------------------------------------------------------------------------------

def _spline(name: str, values: list[tuple[int, float]]) -> str:
    """A Fusion BezierSpline with a linear key on each frame where the value changes."""
    keep = []
    for k, (fr, v) in enumerate(values):
        if 0 < k < len(values) - 1 and abs(values[k - 1][1] - v) < 1e-6 and abs(values[k + 1][1] - v) < 1e-6:
            continue
        keep.append(f"\t\t\t\t[{fr}] = {{ {v:.6g}, Flags = {{ Linear = true }} }},")
    return (f"\t\t{name} = BezierSpline {{\n\t\t\tSplineColor = {{ Red = 220, Green = 120, Blue = 40 }},\n"
            f"\t\t\tKeyFrames = {{\n" + "\n".join(keep) + "\n\t\t\t}\n\t\t},")


def fusion(move: dict, out: str, fps: float = 30.0, at: float = 0.0, beats=None, stretch: float = 1.0,
           strength: float = 1.0, size: tuple[int, int] = (1080, 1920), path: list | None = None) -> str:
    """The move as Fusion tools with a keyframe on every frame (a .setting to paste on the clip's Fusion page,
    between MediaIn1 and MediaOut1; frames count from the clip's first frame, a key on every frame; RGB split has
    no Fusion tool here, so key ResolveFX Chromatic Aberration on the colour page). `path` is [[t, x, y]] of him for a move that follows him (from
    `follow-path`); without it a follow move stays on the anchor keys."""
    plan = Plan(move, fps, _beats("", beats) if not isinstance(beats, str) or beats != "auto" else [], at, stretch,
                strength)
    first = int(math.floor(at * fps))
    last = int(math.ceil((at + plan.span) * fps)) + 1
    used = set(plan.tracks) | ({"x", "y", "rot"} if move.get("shake") else set())
    used |= {p.get("track", "scale") for p in move.get("pulse", [])}
    rows = []
    for fr in range(max(0, first - 1), last + 1):
        p = plan.params(fr / fps - at)
        if path:
            from bisect import bisect_left
            ts = [q[0] for q in path]
            k = min(len(path) - 1, bisect_left(ts, fr / fps))
            p["anchor_x"], p["anchor_y"] = path[k][1], path[k][2]
        rows.append((fr, p))
    if "leak" in used:
        raise EditError("a light-leak transition has no Fusion paste here; in Resolve: put a Light Leak "
                        "(Film Look Creator or a leak clip in Screen mode) over the cut and fade it")
    if "wipe" in used:
        raise EditError("a shaped reveal has no Fusion paste here; in Resolve: " + (move.get("resolve") or "use the Edit page's Iris, Shape and Wipe transitions"))
    tools, splines = [], []
    src = "MediaIn1"

    def chain(name: str, kind: str, inputs: list[str]):
        nonlocal src
        ins = "\n".join(f"\t\t\t\t{i}" for i in inputs)
        tools.append(f"\t\t{name} = {kind} {{\n\t\t\tInputs = {{\n{ins}\n"
                     f"\t\t\t\tInput = Input {{ SourceOp = \"{src}\", Source = \"Output\", }},\n\t\t\t}},\n\t\t}},")
        src = name

    def keyed(name: str, values) -> str:
        splines.append(_spline(name, values))
        return f"Input {{ SourceOp = \"{name}\", Source = \"Value\", }}"

    if plan.retimed:
        st = [(fr, round(t * fps, 3)) for fr, t in enumerate(plan.source_times(10 ** 5, 10 ** 5)[:last + 1])]
        chain("MoveTime", "TimeStretcher", [f"SourceTime = {keyed('MoveTimeSource', st)},",
                                             "InterpolateBetweenFrames = Input { Value = 0, },"])
    if used & {"echo"}:
        chain("MoveEcho", "Trails", [f"Gain = {keyed('MoveEchoGain', [(fr, p['echo']) for fr, p in rows])},"])
    if used & {"scale", "x", "y", "rot", "lock", "anchor_x", "anchor_y"} or plan.follow:
        cx = [(fr, 0.5 + p["x"] + p["lock"] * (0.5 - p["anchor_x"])) for fr, p in rows]
        cy = [(fr, 0.5 - p["y"] - p["lock"] * (0.5 - p["anchor_y"])) for fr, p in rows]
        px = [(fr, p["anchor_x"]) for fr, p in rows]
        py = [(fr, 1 - p["anchor_y"]) for fr, p in rows]
        tools.append("\t\tMoveCenter = XYPath {\n\t\t\tInputs = {\n"
                     f"\t\t\t\tX = {keyed('MoveCenterX', cx)},\n\t\t\t\tY = {keyed('MoveCenterY', cy)},\n\t\t\t}},\n\t\t}},")
        tools.append("\t\tMovePivot = XYPath {\n\t\t\tInputs = {\n"
                     f"\t\t\t\tX = {keyed('MovePivotX', px)},\n\t\t\t\tY = {keyed('MovePivotY', py)},\n\t\t\t}},\n\t\t}},")
        edges = 3 if move.get("edge", "mirror") == "mirror" else 0
        ins = [f"Size = {keyed('MoveSize', [(fr, p['scale']) for fr, p in rows])},",
               f"Angle = {keyed('MoveAngle', [(fr, p['rot']) for fr, p in rows])},",
               "Center = Input { SourceOp = \"MoveCenter\", Source = \"Value\", },",
               "Pivot = Input { SourceOp = \"MovePivot\", Source = \"Value\", },",
               f"Edges = Input {{ Value = {edges}, }},"]
        if "mblur" in used:
            mb = max(p["mblur"] for _, p in rows)
            ins += ["MotionBlur = Input { Value = 1, },", "Quality = Input { Value = 8, },",
                    f"ShutterAngle = Input {{ Value = {min(360, round(mb * 360))}, }},"]
        chain("MoveTransform", "Transform", ins)
    if "blur" in used:
        chain("MoveBlur", "Blur", [f"XBlurSize = {keyed('MoveBlurSize', [(fr, p['blur'] * size[0] * 2) for fr, p in rows])},"])
    if used & {"exposure", "sat", "opacity", "flash"}:
        chain("MoveGrade", "BrightnessContrast", [
            f"Gain = {keyed('MoveGradeGain', [(fr, 2 ** p['exposure'] * p['opacity'] * (1 - p['flash'])) for fr, p in rows])},",
            f"Lift = {keyed('MoveGradeLift', [(fr, p['flash']) for fr, p in rows])},",
            f"Saturation = {keyed('MoveGradeSat', [(fr, p['sat']) for fr, p in rows])},"])
    if "glow" in used:
        chain("MoveGlow", "SoftGlow", ["Threshold = Input { Value = 0.6, },",
                                       f"Gain = {keyed('MoveGlowGain', [(fr, p['glow'] * 2) for fr, p in rows])},"])
    if "spot" in used:
        tools.append("\t\tMoveSpotMask = EllipseMask {\n\t\t\tInputs = {\n\t\t\t\tInvert = Input { Value = 1, },\n"
                     "\t\t\t\tSoftEdge = Input { Value = 0.25, },\n"
                     f"\t\t\t\tWidth = {keyed('MoveSpotW', [(fr, p['spot_r'] * 1.6) for fr, p in rows])},\n"
                     f"\t\t\t\tHeight = {keyed('MoveSpotH', [(fr, p['spot_r'] * 1.6 * size[0] / size[1]) for fr, p in rows])},\n"
                     "\t\t\t\tCenter = Input { SourceOp = \"MovePivot\", Source = \"Value\", },\n\t\t\t},\n\t\t},"
                     if used & {"anchor_x", "anchor_y"} or plan.follow else
                     "\t\tMoveSpotMask = EllipseMask {\n\t\t\tInputs = {\n\t\t\t\tInvert = Input { Value = 1, },\n"
                     "\t\t\t\tSoftEdge = Input { Value = 0.25, },\n\t\t\t},\n\t\t},")
        chain("MoveSpot", "BrightnessContrast", [
            f"Gain = {keyed('MoveSpotGain', [(fr, 1 - p['spot']) for fr, p in rows])},",
            "EffectMask = Input { SourceOp = \"MoveSpotMask\", Source = \"Mask\", },"])
    if not tools:
        raise EditError("nothing in this move has a Fusion tool")
    body = "\n".join(tools + splines)
    text = "{\n\tTools = ordered() {\n" + body + f"\n\t}},\n\tActiveTool = \"{src}\"\n}}\n"
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(text)
    return out


def list_text() -> str:
    rows = []
    for name, m in presets().items():
        rows.append(f"{name:<22} {m['about']}")
    return "\n".join(rows)

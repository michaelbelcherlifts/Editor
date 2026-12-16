"""Hand-drawn marks (DM study 7 Dec, thisiszohair's editing breakdown, 64.2K): white arrows, circles and
underlines that draw themselves on over a screen card or the frame, like a pen on a whiteboard, to point at
the thing being explained. Each stroke wobbles a little so it reads as drawn by hand.

Marks are written as text, one per `;`:
    arrow X1,Y1 X2,Y2 @T      an arrow from (X1,Y1) to the tip at (X2,Y2)
    circle X,Y R @T           a loose loop round (X,Y), R a share of the width
    underline X,Y LENGTH @T   a line under something, from (X,Y) to the right
Positions are shares of the frame (0,0 top left); @T is when it starts drawing, in seconds.
"""

from __future__ import annotations

import json
import math
import random
import re

from .edl import EditError
from .pagekit import _page, _stage

KINDS = ("arrow", "circle", "underline")
_NUM = r"(-?\d*\.?\d+)"


def parse_marks(marks: str) -> list[dict]:
    """The marks text as [{kind, ...numbers, at}]."""
    out = []
    for raw in marks.split(";"):
        part = raw.strip()
        if not part:
            continue
        m = re.match(rf"^(\w+)\s+(.*?)\s*@\s*{_NUM}$", part)
        if not m or m.group(1) not in KINDS:
            raise EditError(f"a mark is 'arrow X1,Y1 X2,Y2 @T', 'circle X,Y R @T' or 'underline X,Y LENGTH @T': {part!r}")
        kind, args, at = m.group(1), m.group(2), float(m.group(3))
        nums = [float(v) for v in re.findall(_NUM, args)]
        need = {"arrow": 4, "circle": 3, "underline": 3}[kind]
        if len(nums) != need:
            raise EditError(f"{kind} needs {need} numbers: {part!r}")
        if any(not -0.2 <= v <= 1.2 for v in nums):
            raise EditError(f"mark positions are shares of the frame, 0 to 1: {part!r}")
        out.append({"kind": kind, "v": nums, "at": at})
    if not out:
        raise EditError("no marks given")
    if len(out) > 12:
        raise EditError("at most 12 marks")
    return out


def _wobbly(points, rng, amount):
    """A smooth path through `points` with each inner point nudged by up to `amount` pixels."""
    pts = [(x + rng.uniform(-amount, amount), y + rng.uniform(-amount, amount)) if 0 < i < len(points) - 1 else (x, y)
           for i, (x, y) in enumerate(points)]
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
    for i in range(1, len(pts) - 1):
        mx, my = (pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2
        d += f" Q{pts[i][0]:.1f},{pts[i][1]:.1f} {mx:.1f},{my:.1f}"
    d += f" L{pts[-1][0]:.1f},{pts[-1][1]:.1f}"
    return d


def mark_paths(mark: dict, sw: float, sh: float, seed: int = 3) -> list[str]:
    """SVG path data for one mark in design pixels (an arrow is its shaft then the two strokes of its head)."""
    rng = random.Random(seed)
    v = mark["v"]
    wob = sw * 0.006
    if mark["kind"] == "arrow":
        x1, y1, x2, y2 = v[0] * sw, v[1] * sh, v[2] * sw, v[3] * sh
        n = 5
        # a slight bow, like a drawn line, bending to one side
        nx, ny = -(y2 - y1), x2 - x1
        ln = math.hypot(nx, ny) or 1
        bow = 0.06 * ln
        pts = [(x1 + (x2 - x1) * k / n + nx / ln * bow * math.sin(math.pi * k / n),
                y1 + (y2 - y1) * k / n + ny / ln * bow * math.sin(math.pi * k / n)) for k in range(n + 1)]
        shaft = _wobbly(pts, rng, wob)
        ang = math.atan2(y2 - pts[-2][1], x2 - pts[-2][0])
        head = min(70.0, 0.22 * ln + 20)
        heads = []
        for side in (1, -1):
            a = ang + math.pi - side * 0.5
            heads.append(f"M{x2:.1f},{y2:.1f} L{x2 + head * math.cos(a):.1f},{y2 + head * math.sin(a):.1f}")
        return [shaft] + heads
    if mark["kind"] == "circle":
        cx, cy, r = v[0] * sw, v[1] * sh, v[2] * sw
        start = rng.uniform(0, 2 * math.pi)
        pts = []
        for k in range(15):                        # a little over one turn, the ends overlapping like a pen loop
            a = start - k * (2.15 * math.pi / 14)
            rr = r * (1 + 0.06 * math.sin(3 * a + start))
            pts.append((cx + rr * math.cos(a) * 1.15, cy + rr * math.sin(a) * 0.85))
        return [_wobbly(pts, rng, wob * 0.6)]
    x, y, length = v[0] * sw, v[1] * sh, v[2] * sw
    pts = [(x + length * k / 4, y + (k % 2) * sh * 0.002) for k in range(5)]
    return [_wobbly(pts, rng, wob * 0.5)]


def drawn_marks(marks: str = "arrow 0.25,0.42 0.45,0.62 @0.4;circle 0.55,0.66 0.12 @1.2", colour: str = "#ffffff",
                stroke: float = 9.0, draw: float = 0.45, glow: bool = True, duration: float = 4.0,
                width: int = 1080, height: int = 1920):
    """White hand-drawn arrows, circles and underlines that draw themselves on, each in `draw` seconds from
    its @time, and stay to the end. See the module notes for the marks text. `stroke` is the pen width in
    pixels; `glow` adds a soft dark shadow so they read on bright footage."""
    if not 2 <= stroke <= 30 or not 0.1 <= draw <= 3:
        raise EditError("stroke is 2 to 30 px and draw 0.1 to 3 s")
    ms = parse_marks(marks)
    sw, sh, _ = _stage(width, height)
    paths, timing = [], []
    for i, m in enumerate(ms):
        ps = mark_paths(m, sw, sh, seed=i + 3)
        for k, d in enumerate(ps):
            # an arrow's head follows its shaft
            a = m["at"] if k == 0 else m["at"] + draw * (0.9 + 0.25 * (k - 1))
            timing.append({"at": round(a, 3), "d": round(draw if k == 0 else draw * 0.3, 3)})
            paths.append(f"<path d='{d}'/>")
    shadow = "filter:drop-shadow(0 0 6px rgba(0,0,0,.55));" if glow else ""
    body = (f"<svg width='{sw:.0f}' height='{sh:.0f}' viewBox='0 0 {sw:.0f} {sh:.0f}' style='position:absolute;left:0;top:0;{shadow}'>"
            f"<g fill='none' stroke='{colour}' stroke-width='{stroke}' stroke-linecap='round' stroke-linejoin='round'>"
            + "".join(paths) + "</g></svg>")
    js = (f"(()=>{{const T={json.dumps(timing)};const ps=[...document.querySelectorAll('path')];"
          "const L=ps.map(p=>p.getTotalLength());ps.forEach((p,i)=>{p.style.strokeDasharray=L[i]+' '+L[i];});"
          "window.seek=t=>{ps.forEach((p,i)=>{const q=Math.max(0,Math.min(1,(t-T[i].at)/T[i].d)),e=1-Math.pow(1-q,2);"
          "p.style.strokeDashoffset=L[i]*(1-e);p.style.opacity=q>0?1:0;});};window.seek(0);})();")
    return _page(body, "", width, height, js), float(duration)

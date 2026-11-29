"""The placement solver: where each graphic goes so it never covers what matters.

The remix engine's fourth stage (docs/remix-engine.md). Given the video map (`videomap.py`), the pieces an
edit takes from the source, and a list of graphics with their time and size, it finds for each graphic a
box that stays clear, on every frame it is up, of:

- the apps' always-covered areas (top bar, the name and caption line, the like and share buttons),
- faces (with a margin), and the whole person in a lift shot (the bar is in his hands),
- the old burned-in title while it shows (unless the graphic is the cover for it),
- his burned-in caption band, insets laid over the picture and other text on screen,
- graphics already placed.

It prefers the graphic's slot (`placement.SLOTS`), then anywhere in the safe box, then a smaller size (down
to 75%). A graphic with no clear box is reported, never forced. Old titles get covers cut to their own box
for exactly the time they show (`covers`). Boxes are [left, top, right, bottom] as shares of the frame.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .placement import SLOTS, rail, zones

FACE_MARGIN = 0.02
STRICT_SLOTS = {"hook"}   # house rule: the hook sits 10 to 30% down, never elsewhere
STEP = 0.2                 # seconds between the frames checked
TAIL = 0.45                # an exit animation's length, kept clear after a graphic's time


@dataclass
class Request:
    id: str
    at: float                  # timeline seconds
    dur: float
    w: float                   # width and height, shares of the frame
    h: float
    slot: str = "popup"
    may_cover_title: bool = False
    min_dur: float | None = None      # may end sooner (not before this) when the full time has no room


@dataclass
class Placed:
    id: str
    at: float
    dur: float
    box: list[float] | None
    scale: float = 1.0
    where: str = ""            # slot, anywhere, or a reason it found no room
    notes: list[str] = field(default_factory=list)


def timeline_to_source(pieces: list[list[float]], t: float) -> float | None:
    """The source second shown at timeline second t."""
    at = 0.0
    for a, b in pieces:
        if at <= t < at + (b - a) - 1e-9:
            return a + (t - at)
        at += b - a
    return None


def source_spans(pieces: list[list[float]], start: float, end: float) -> list[tuple[float, float]]:
    """Timeline stretches where the source time is between start and end."""
    out, at = [], 0.0
    for a, b in pieces:
        lo, hi = max(a, start), min(b, end)
        if hi > lo:
            out.append((round(at + lo - a, 3), round(at + hi - a, 3)))
        at += b - a
    return out


def _grow(box, m):
    return [box[0] - m, box[1] - m, box[2] + m, box[3] + m]


def _overlap(a, b) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    return ix * iy


def keep_out(m: dict, src: float, cover_title: bool = False) -> list[tuple[str, list[float]]]:
    """What must stay clear at one source second, with what each box is."""
    out = []
    shot = next((s for s in m["shots"] if s["start"] <= src < s["end"]), m["shots"][-1] if m["shots"] else {})
    for f in shot.get("faces") or []:
        out.append(("face", _grow(f, FACE_MARGIN)))
    big_face = any(f[3] - f[1] > 0.12 for f in shot.get("faces") or [])
    p = shot.get("person")
    if p and (shot.get("lift") or {}).get("likely"):
        out.append(("lift", p))                    # a lift: keep off all of him and the bar
    elif p and not big_face:
        # a whole body in the frame, not known to be lifting: keep off his head, arms and anything in his
        # hands (the upper part of him); text may sit over his legs
        out.append(("body", [p[0], p[1], p[2], p[1] + 0.55 * (p[3] - p[1])]))
    if not cover_title:
        for t in m.get("title") or []:
            if t["start"] <= src < t["end"]:
                out.append(("old title", t["box"]))
    band = m.get("caption_band")
    if band:
        out.append(("his captions", [0.0, band["top"] - 0.01, 1.0, band["bottom"] + 0.01]))
    for i in m.get("insets") or []:
        if i["start"] <= src < i["end"]:
            out.append(("inset", i["box"]))
    for lb in m.get("labels") or []:
        if lb["start"] <= src < lb["end"]:
            out.append(("text on screen", lb["box"]))
    return out


def _app_zones(platform: str = "all") -> list[list[float]]:
    return [list(z.box) for z in zones(platform) if z.hard]


def clear(box: list[float], blocks: list[list[float]]) -> bool:
    return all(_overlap(box, b) <= 1e-6 for b in blocks)


def _candidates(w: float, h: float, ys: tuple[float, float], step: float = 0.01):
    """Boxes of size w x h with their centre in the y range, centred first, then out to each side."""
    edge = rail()
    lo, hi = 0.04, 0.96
    xs = [0.5]
    k = 1
    while True:
        moved = [0.5 - k * 0.03, 0.5 + k * 0.03]
        moved = [x for x in moved if lo + w / 2 <= x <= hi - w / 2]
        if not moved:
            break
        xs += moved
        k += 1
    y0, y1 = ys
    mid = (y0 + y1) / 2
    yl = sorted({round(y0 + i * step, 3) for i in range(int((y1 - y0) / step) + 1)}, key=lambda y: abs(y - mid))
    for y in yl:
        for x in xs:
            box = [x - w / 2, y - h / 2, x + w / 2, y + h / 2]
            if box[0] < lo or box[2] > hi or box[1] < 0.08 or box[3] > 0.80:
                continue
            if box[3] > 0.48 and box[2] > edge:          # beside the like and share buttons
                continue
            yield [round(v, 4) for v in box]


def framing_at(framing: list[dict] | None, t: float) -> tuple[float, float, float]:
    """The punch-in at timeline second t: (zoom, x, y) of the crop's centre in the source frame."""
    for f in framing or []:
        if f["from"] <= t < f["to"]:
            return float(f["zoom"]), float(f.get("x", 0.5)), float(f.get("y", 0.5))
    return 1.0, 0.5, 0.5


def to_screen(box: list[float], zoom: float, x: float, y: float) -> list[float] | None:
    """A source-frame box as it shows on screen under a punch-in; None when it is cropped out."""
    if zoom == 1.0:
        return box
    hw = 0.5 / zoom
    cx, cy = min(max(x, hw), 1 - hw), min(max(y, hw), 1 - hw)
    b = [(box[0] - cx) * zoom + 0.5, (box[1] - cy) * zoom + 0.5, (box[2] - cx) * zoom + 0.5, (box[3] - cy) * zoom + 0.5]
    if b[2] <= 0 or b[0] >= 1 or b[3] <= 0 or b[1] >= 1:
        return None
    out = [max(0.0, b[0]), max(0.0, b[1]), min(1.0, b[2]), min(1.0, b[3])]
    if out[3] - out[1] < 0.03 or out[2] - out[0] < 0.03:
        return None                                # only a hair of it shows (the margin round a title)
    return out


def blocks_over(m: dict, pieces: list[list[float]], at: float, dur: float, cover_title: bool,
                placed: list[Placed], framing: list[dict] | None = None) -> list[list[float]]:
    """Everything a graphic up from `at` for `dur` must avoid, over all its frames, as it shows on screen."""
    blocks = _app_zones()
    t = at
    while t < at + dur - 1e-9:
        src = timeline_to_source(pieces, t)
        if src is not None:
            z, x, y = framing_at(framing, t)
            for k, b in keep_out(m, src, cover_title):
                sb = to_screen(b, z, x, y)
                if sb and k == "inset" and (sb[2] - sb[0]) * (sb[3] - sb[1]) > 0.6:
                    # a picture punched in to fill the screen is the shot itself: keep its middle clear, as
                    # for any shot, and let a line sit in its top or bottom band
                    h = sb[3] - sb[1]
                    sb = [sb[0], sb[1] + 0.22 * h, sb[2], sb[3] - 0.22 * h]
                if sb:
                    blocks.append(sb)
        t += STEP
    for p in placed:                               # a graphic's exit runs a little past its time
        if p.box and p.at < at + dur + TAIL and at < p.at + p.dur + TAIL:
            blocks.append(_grow(p.box, 0.025))
    return blocks


def place(m: dict, pieces: list[list[float]], requests: list[Request], placed: list[Placed] | None = None,
          framing: list[dict] | None = None) -> list[Placed]:
    """Place each request in turn (earliest first), each clear of the map and of those before it."""
    done = list(placed or [])
    out = []
    for r in sorted(requests, key=lambda r: r.at):
        slot = SLOTS.get(r.slot)
        durs = [r.dur]
        if r.min_dur and r.min_dur < r.dur:
            d = r.dur - 0.5
            while d > r.min_dur:
                durs.append(round(d, 3))
                d -= 0.5
            durs.append(r.min_dur)
        got = None
        for dur in durs:
            blocks = blocks_over(m, pieces, r.at, dur, r.may_cover_title, done, framing)
            tries = []
            for scale in (1.0, 0.9, 0.8, 0.75):
                h = r.h * scale
                if slot:
                    tries.append((scale, "slot", (slot.y[0] + h / 2, slot.y[1] - h / 2)))
                if not (slot and slot.name in STRICT_SLOTS):      # the hook keeps to its band (house rule)
                    tries.append((scale, "anywhere", (0.08 + h / 2, 0.80 - h / 2)))
            for scale, where, ys in tries:
                if ys[1] < ys[0]:
                    ys = ((ys[0] + ys[1]) / 2, (ys[0] + ys[1]) / 2)
                for box in _candidates(r.w * scale, r.h * scale, ys):
                    if clear(box, blocks):
                        got = Placed(r.id, r.at, dur, box, scale, where,
                                     [f"shortened to {dur:.1f}s"] if dur < r.dur else [])
                        break
                if got:
                    break
            if got:
                break
        if not got:
            got = Placed(r.id, r.at, r.dur, None, 0.0, "no clear box", ["nothing clear of faces, captions and the apps"])
        out.append(got)
        done.append(got)
    return out


def covers(m: dict, pieces: list[list[float]], margin: float = 0.0, framing: list[dict] | None = None) -> list[dict]:
    """A cover for every stretch of the old title that shows in the edit: its own box as it shows on screen,
    for exactly that time. Stretches a punch-in crops the title out of need none."""
    out = []
    for t in m.get("title") or []:
        for a, b in source_spans(pieces, t["start"], t["end"]):
            k = a
            while k < b - 1e-9:                     # split where the framing changes
                z, x, y = framing_at(framing, k)
                nxt = min([b] + [f["from"] for f in framing or [] if k < f["from"] < b]
                          + [f["to"] for f in framing or [] if k < f["to"] < b])
                box = to_screen(_grow(t["box"], margin), z, x, y)
                if box and nxt - k >= 1 / 30:
                    out.append({"at": round(k, 3), "dur": round(nxt - k, 3), "box": [round(v, 4) for v in box],
                                "text": t["text"]})
                k = nxt
    return out


def text_size(text: str, size: float, family: str = "heavy", pad: tuple[float, float] = (0.6, 0.5),
              width: int = 1080, height: int = 1920) -> tuple[float, float]:
    """A label's box from its words, font size (design px on a 1080 wide frame) and family, as shares."""
    from .textfx import _CHAR_W
    lines = [ln for ln in str(text).split("|") if ln.strip()] or [""]
    cw = _CHAR_W.get(family, 0.7)
    wpx = max(len(ln) for ln in lines) * cw * size + 2 * pad[0] * size
    hpx = len(lines) * 1.2 * size + 2 * pad[1] * size
    return round(min(wpx / width, 0.9), 4), round(hpx / height, 4)


def report(results: list[Placed]) -> str:
    lines = []
    for p in results:
        if p.box:
            lines.append(f"  {p.id:<28} {p.at:6.2f}s +{p.dur:.2f}s  {p.where:<8} at "
                         f"{p.box[0]:.2f},{p.box[1]:.2f} to {p.box[2]:.2f},{p.box[3]:.2f}"
                         + (f"  (scaled {p.scale:.0%})" if p.scale < 1 else ""))
        else:
            lines.append(f"  {p.id:<28} {p.at:6.2f}s  NO ROOM: {'; '.join(p.notes)}")
    return "\n".join(lines)


def rendered_duration(entry_id: str, sets: dict, fallback: float) -> float:
    """How long a graphic really stays up once rendered (its entrance and exit can run past the time asked
    for), so the solver keeps the space clear for all of it."""
    try:
        from . import arsenal
        from .templates import build
        e = arsenal.get(entry_id)
        params = {**e.get("params", {}), **sets}
        return float(build(e["template"], params)[1])
    except Exception:
        return fallback

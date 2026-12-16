"""Where captions, pop-ups and graphics go on a vertical video: the template.

Two halves, both from docs/techniques/placement.md:

- The apps' covered areas (ZONES): Instagram Reels, TikTok and YouTube Shorts draw
  their buttons, name, caption and audio line over the video. "hard" areas are
  covered on every post; "soft" areas are covered only sometimes (an expanded
  caption, an ad's button, a long title), so keep words that matter out of them.
- The slots (SLOTS): where each kind of text sits, measured from reference
  creators' Shorts (Nippard, Russel Orhii, Noah Anderson, Vince Wilkinson, the
  Tren Twins) and fitted inside the covered areas of all three apps.

`guide` draws both on a 1080x1920 picture to lay over the edit in Resolve or a
preview. `check` reads each overlay's own pixels (its alpha) and reports text
that lands under an app's buttons, overlays that cover each other, and timing
that differs from the measured habits. It never moves anything: placement is
Michael's choice, and the check says where and why.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .edl import EditError, EditList
from .media import run


@dataclass(frozen=True)
class Zone:
    name: str
    box: tuple[float, float, float, float]   # x0, y0, x1, y1 as shares of the frame
    hard: bool
    source: str


# Covered areas on a 9:16 frame. No app publishes these for ordinary posts; the hard
# lines follow the organic measurements in the guides (about 320 px at the bottom of
# 1920) with a margin, the soft lines follow the apps' own ad templates.
ZONES: dict[str, list[Zone]] = {
    "reels": [
        Zone("top bar (Reels, camera)", (0, 0, 1, 0.08), True, "organic guides 108 to 210 px"),
        Zone("name, caption and audio line", (0, 0.80, 1, 1), True, "organic guides 310 to 320 px"),
        Zone("like, comment, share, audio buttons", (0.87, 0.48, 1, 1), True, "organic guides 84 to 120 px wide"),
        Zone("expanded caption or ad button", (0, 0.65, 1, 0.80), False, "Meta ads guide, 35% at the bottom"),
        Zone("top on some phones and ads", (0, 0.08, 1, 0.14), False, "Meta ads guide, 14% at the top"),
    ],
    "tiktok": [
        Zone("Following and For You tabs", (0, 0, 1, 0.07), True, "organic guides 108 to 150 px"),
        Zone("name, caption and sound", (0, 0.83, 1, 1), True, "organic guides 320 px"),
        Zone("like, comment, share, sound buttons", (0.88, 0.44, 1, 1), True, "120 to 140 px wide from y 840"),
        Zone("long caption or ad button", (0, 0.66, 1, 0.83), False, "TikTok in-feed ad template, 660 px"),
        Zone("top on ads", (0, 0.07, 1, 0.125), False, "TikTok in-feed ad template, 240 px"),
    ],
    "shorts": [
        Zone("search and menu", (0, 0, 1, 0.06), True, "organic guides 120 px"),
        Zone("channel, title and Subscribe", (0, 0.80, 1, 1), True, "organic guides 300 to 380 px"),
        Zone("like, dislike, comment, share, remix buttons", (0.86, 0.45, 1, 1), True, "organic guides 96 to 150 px wide"),
        Zone("open description or ad", (0, 0.75, 1, 0.80), False, "Google Shorts ads, 480 px"),
        Zone("top on ads", (0, 0.06, 1, 0.10), False, "Google Shorts ads, 192 px"),
    ],
}
PLATFORMS = ("reels", "tiktok", "shorts")


def zones(platform: str = "all") -> list[Zone]:
    """The covered areas of one app, or of all three ("all", what a cross-posted reel must clear)."""
    if platform == "all":
        return [z for p in PLATFORMS for z in ZONES[p]]
    if platform not in ZONES:
        raise EditError(f"platform is one of {', '.join(PLATFORMS)} or all")
    return ZONES[platform]


def safe_box(platform: str = "all", soft: bool = False) -> tuple[float, float, float, float]:
    """The box clear of every full-width covered band (x0, y0, x1, y1), with the usual 6% side
    margin. soft also clears the sometimes-covered bands. The button column on the right is not
    full-width: below the middle of the frame keep text left of `rail(platform)`."""
    top, bottom = 0.0, 1.0
    for z in zones(platform):
        if (z.hard or soft) and z.box[0] == 0 and z.box[2] == 1:
            if z.box[1] < 0.5:
                top = max(top, z.box[3])
            else:
                bottom = min(bottom, z.box[1])
    return (0.06, top, 0.94, bottom)


def rail(platform: str = "all") -> float:
    """How far across text may reach below the middle of the frame before the buttons."""
    return min(z.box[0] for z in zones(platform) if z.hard and z.box[0] > 0)


@dataclass(frozen=True)
class Slot:
    name: str
    y: tuple[float, float]        # where the text block sits, top and bottom, shares of the height
    when: str
    measured: str


# Where each kind of text goes, from the measured Shorts (docs/techniques/placement.md).
SLOTS: dict[str, Slot] = {
    "hook": Slot("hook", (0.10, 0.30), "on frame 1, gone by about 3 to 5 s",
                 "Russel Orhii's hook 8 to 30%, gone by 5 s; Noah Anderson's at 38 to 45% from 4 s"),
    "hook_low": Slot("hook_low", (0.55, 0.72), "on frame 1 when he talks from the first word: the hook where "
                     "the captions will run, so the eye stays in one place",
                     "creator study: Shorts whose text in the first 3 s sits below the middle reached further "
                     "than the same creator's others (reach rank 0.65 vs 0.49 for text at the top, 191 Shorts)"),
    "title": Slot("title", (0.12, 0.27), "the topic label, held for the whole reel (or until the cut to the lift)",
                  "Dylan Turner's Instagram reels, 2 Dec 2026: 4 of 5 hold one title from frame 1 at 13 to 27%, "
                  "3 of them for the whole reel"),
    "tracker": Slot("tracker", (0.10, 0.18), "from the moment it starts to the end, changing on each beat",
                    "Noah Anderson's calorie counter 12 to 16%, on screen for the rest of the video"),
    "callout": Slot("callout", (0.12, 0.24), "a second or two on the beat it names (a weight, a PR)",
                    "Russel Orhii's 760LBS at 15 to 20%"),
    "popup": Slot("popup", (0.34, 0.62), "a beat: 1 to 3 s, beside the face, not over it",
                  "Nippard's charts in the lower half of a split frame; Vince Wilkinson's photos on frame 1"),
    "caption": Slot("caption", (0.58, 0.74), "the whole time he talks; none over wordless lifting",
                    "Noah Anderson 67 to 69%, Russel Orhii 78 to 80% (over YouTube's bar only), Nippard at the split"),
    "dialogue": Slot("dialogue", (0.63, 0.78), "his own line, typed on from its first syllable",
                     "house pixel text box, kept above every app's name and caption line"),
}


def slot(name: str) -> Slot:
    if name not in SLOTS:
        raise EditError(f"slot is one of {', '.join(SLOTS)}")
    return SLOTS[name]


def dialogue_y(width: int, height: int) -> float:
    """Centre of the house text box: low on a landscape frame, above the apps' caption line on a vertical one."""
    a, b = SLOTS["dialogue"].y
    return round((a + b) / 2, 3) if height > width else 0.80


# ---- the guide picture -------------------------------------------------------------------

_COLOURS = {True: "red@0.45", False: "orange@0.25"}
_SLOT_COLOUR = "cyan@0.9"


def guide(out: str | Path, platform: str = "all", width: int = 1080, height: int = 1920) -> Path:
    """A transparent PNG with the covered areas shaded (red: always covered, orange: sometimes)
    and the slots outlined, to lay over the edit on a track that is switched off for export."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    font = Path(__file__).parent / "fonts" / "Inter.ttf"
    draws = []
    for z in sorted(zones(platform), key=lambda z: z.hard):
        x0, y0, x1, y1 = z.box
        draws.append(f"drawbox=x={x0 * width:.0f}:y={y0 * height:.0f}:w={(x1 - x0) * width:.0f}:h={(y1 - y0) * height:.0f}:"
                     f"color={_COLOURS[z.hard]}:t=fill:replace=1")
    fs = max(14, width // 40)
    edge = rail(platform)
    for n, s in enumerate(SLOTS.values()):
        y0, y1 = s.y
        x0 = (0.06 + 0.012 * n) * width                                  # nested a little so overlapping slots stay readable
        x1 = (edge if y1 > 0.45 else 0.94) * width - 0.012 * n * width   # below the middle, stop at the buttons
        draws.append(f"drawbox=x={x0:.0f}:y={y0 * height:.0f}:w={x1 - x0:.0f}:"
                     f"h={(y1 - y0) * height:.0f}:color={_SLOT_COLOUR}:t={max(2, width // 360)}:replace=1")
        draws.append(f"drawtext=fontfile='{font}':expansion=none:text='{s.name} {y0 * 100:.0f}-{y1 * 100:.0f}':"
                     f"x={x0 + 0.01 * width + (n % 2) * 0.42 * width:.0f}:y={y0 * height + 6:.0f}:"
                     f"fontsize={fs}:fontcolor=cyan:borderw=2:bordercolor=black")
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=black@0.0:s={width}x{height}:d=1,format=rgba",
         "-vf", ",".join(draws), "-frames:v", "1", str(out)])
    return out


# ---- reading an overlay's pixels ---------------------------------------------------------

_W, _H = 108, 192


def _seconds(path: str) -> float:
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], text=True).stdout
    try:
        return float(out.strip())
    except ValueError:
        return 0.0


def content_box(path: str | Path, at: float, threshold: int = 32) -> tuple[float, float, float, float] | None:
    """The box around the visible pixels (alpha above `threshold`) of an overlay at `at` seconds into
    the file, as shares of its frame, or None when the frame is empty or has no alpha."""
    try:
        raw = run(["ffmpeg", "-v", "error", "-ss", f"{max(at, 0):.3f}", "-i", str(path), "-frames:v", "1",
                   "-vf", f"format=yuva444p,alphaextract,scale={_W}:{_H}:flags=area,format=gray",
                   "-f", "rawvideo", "-"]).stdout
    except EditError:                                  # not a picture ffmpeg can read
        return None
    if len(raw) < _W * _H:
        return None
    xs, ys = [], []
    for i in range(_W * _H):
        if raw[i] > threshold:
            ys.append(i // _W)
            xs.append(i % _W)
    if not xs or len(xs) > 0.97 * _W * _H:       # nothing there, or a full-frame picture with no transparency
        return None
    return (min(xs) / _W, min(ys) / _H, (max(xs) + 1) / _W, (max(ys) + 1) / _H)


def _overlap(a, b) -> float:
    """Share of box a's area that lies inside box b."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    return w * h / max((a[2] - a[0]) * (a[3] - a[1]), 1e-9)


def _pct(box) -> str:
    return f"{box[1] * 100:.0f} to {box[3] * 100:.0f}% down, {box[0] * 100:.0f} to {box[2] * 100:.0f}% across"


@dataclass
class Report:
    problems: list[str]
    notes: list[str]
    boxes: dict[str, tuple[float, float, float, float]]

    def text(self) -> str:
        lines = [f"  problem: {p}" for p in self.problems] + [f"  note: {n}" for n in self.notes]
        return "\n".join(lines) if lines else "  placement: every overlay is clear of the apps' buttons"


def _on_its_plate(plate, text, boxes, tol: float = 0.012) -> bool:
    """A backing plate (an overlay named plate...) with text above it on a higher track, the text inside it."""
    if not plate.name.startswith("plate") or text.track <= plate.track:
        return False
    p, t = boxes[plate.name], boxes[text.name]
    return p[0] - tol <= t[0] and p[1] - tol <= t[1] and t[2] <= p[2] + tol and t[3] <= p[3] + tol


def check(edit: EditList, platform: str = "all", samples: tuple[float, ...] = (0.2, 0.5, 0.85),
          box_of=content_box) -> Report:
    """Where each overlay's pixels land against the apps' covered areas and each other.

    Overlays whose file cannot be read (missing, or no alpha) are skipped. `box_of(path, seconds)`
    is replaceable for tests.
    """
    fps = edit.fps
    problems, notes, boxes = [], [], {}
    hard = [z for z in zones(platform) if z.hard]
    soft = [z for z in zones(platform) if not z.hard]
    for o in edit.overlays:
        if not Path(o.source).exists():
            continue
        seconds = o.duration / fps
        found = [box_of(o.source, o.src_in / fps + s * seconds) for s in samples]
        found = [b for b in found if b]
        if not found:
            continue
        box = (min(b[0] for b in found), min(b[1] for b in found), max(b[2] for b in found), max(b[3] for b in found))
        if (box[2] - box[0]) * (box[3] - box[1]) > 0.85:
            continue                                   # a transition or wipe covers the frame on purpose
        boxes[o.name] = box
        where = f"{o.name!r} at {o.at / fps:.2f}s ({_pct(box)})"
        for z in hard:
            share = _overlap(box, z.box)
            if share > 0.08:
                problems.append(f"{where} runs under {z.name} on {_platform_of(z)}: move it inside the safe box")
                break
        else:
            for z in soft:
                if _overlap(box, z.box) > 0.25:
                    notes.append(f"{where} sits where {z.name} can cover it on {_platform_of(z)}")
                    break
    # Overlays on screen together should not cover each other (a pop-up over the captions).
    live = [o for o in edit.overlays if o.name in boxes]
    for i, a in enumerate(live):
        for b in live[i + 1:]:
            if a.at < b.at + b.duration and b.at < a.at + a.duration:
                if _on_its_plate(a, b, boxes) or _on_its_plate(b, a, boxes):
                    continue                           # text on the plate made for it (restyle captions)
                if _overlap(boxes[a.name], boxes[b.name]) > 0.2 or _overlap(boxes[b.name], boxes[a.name]) > 0.2:
                    t = max(a.at, b.at) / fps
                    problems.append(f"{a.name!r} and {b.name!r} cover each other from {t:.2f}s: give one another slot")
    # Timing habits from the measured reels.
    if live:
        first = min(live, key=lambda o: o.at)
        top = boxes[first.name][3] <= 0.5
        if top and first.at / fps > 0.5:
            notes.append(f"the first text ({first.name!r}) appears at {first.at / fps:.2f}s; measured hooks are on frame 1")
        starts = sorted(o.at / fps for o in live if not o.name.startswith("captions"))
        for x, y, z in zip(starts, starts[1:], starts[2:]):
            if z - x < 2.0:
                notes.append(f"three graphics start within {z - x:.1f}s at {x:.2f}s; measured reels bring one in per beat")
                break
    return Report(problems, notes, boxes)


def _platform_of(z: Zone) -> str:
    for p, zs in ZONES.items():
        if z in zs:
            return {"reels": "Instagram", "tiktok": "TikTok", "shorts": "Shorts"}[p]
    return "an app"


def describe(platform: str = "all") -> str:
    """The template as text: the safe box, the covered areas and the slots."""
    x0, y0, x1, y1 = safe_box(platform)
    sx0, sy0, sx1, sy1 = safe_box(platform, soft=True)
    lines = [f"safe box ({platform}): {y0 * 100:.0f} to {y1 * 100:.0f}% down, {x0 * 100:.0f} to {x1 * 100:.0f}% across; "
             f"words that matter: {sy0 * 100:.0f} to {sy1 * 100:.0f}% down. Keep text left of "
             f"{rail(platform) * 100:.0f}% across below the middle.",
             "slots:"]
    for s in SLOTS.values():
        lines.append(f"  {s.name:<9}{s.y[0] * 100:3.0f} to {s.y[1] * 100:3.0f}% down  {s.when}")
    lines.append("covered:")
    for z in zones(platform):
        lines.append(f"  {'always' if z.hard else 'sometimes':<10}{_pct(z.box):<36}{z.name} ({_platform_of(z)}; {z.source})")
    return "\n".join(lines)

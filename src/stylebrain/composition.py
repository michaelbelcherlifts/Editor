"""The composition check for creature photos: every rule Michael has graded, run as a script on each take.

Each take gets a list of named checks (pass, fail, or unchecked when the facts are missing), saved beside the
picture as `<take>.json`, so a take can be ranked, rejected, or graded later without looking at it. The checks:

- whole_in_frame: the frame cuts nothing of it but its feet, and those only when his are cut too
- head_in_frame: its head is wholly in the picture
- clear_of_him: it doesn't cover him
- on_his_floor: its feet are on his floor line (or both of theirs are below the frame)
- size: a partner is near his size, a small one stays small
- looks_right: its eyes look where its part says (at him when it faces him, with him at the camera when it
  mirrors his pose); Michael, 29 Nov, on the sprite Lickitung: "its eyes are looking at the camera"
- faces_him: its body doesn't turn away from him
- together: it stands near him, not off on its own ("just hanging out")
- no_touch: a clear gap between its outline and his (round 12: "why does it look like it's licking me?")
- not_huge: its body's area is at most 1.2 of his (round 11: "some of the pokemon are huge!")

Which way a game sprite looks can't be read reliably from its pixels (a profile's eye sits back from its snout,
a front-on face looks square), so it is a table, `data/creature-photos/sprite-gaze.json`, filled in by looking
at a sheet of every era's sprite (`stylebrain summon-sprites NAME`). Labels are for the sprite as drawn, before
any mirroring: camera, left, right or away.
"""

from __future__ import annotations

import json
from pathlib import Path

from .edl import EditError

GAZE_TABLE = Path("data") / "creature-photos" / "sprite-gaze.json"
GAZES = ("camera", "left", "right", "away")
MIN_GAP = 0.02       # clear space between its outline and his, a share of the width (round 12: "licking me")
MAX_BULK = 1.2       # its area against his: the Machamp he approved sits near 1.15; Lickilicky at 0.97 of his height is ~2
# what its eyes should do, by its part in the picture (posematch relations)
# (a mirror of his pose may look at the camera with him, as the Machamps he approved do; one that does what he
# does beside him looks at him: Michael, 29 Nov, on the Lickitung doing his tongue: "its eyes are looking at the
# camera")
WANTS = {"face-him": "him", "point-to": "out", "mirror": "camera-or-him", "echo": "him", "back": "any"}


def _np():
    import cv2
    import numpy as np
    return cv2, np


def gaze_table(path: Path = GAZE_TABLE) -> dict:
    if not Path(path).exists():
        return {}
    return {k: v for k, v in json.loads(Path(path).read_text()).items() if not k.startswith("_")}


def gaze(name: str, pose: str, table: dict | None = None) -> str | None:
    """Where this creature's sprite in this pose looks, as drawn (camera, left, right, away), or None."""
    table = gaze_table() if table is None else table
    g = table.get(name, {}).get(pose)
    return g if g in GAZES else None


def screen_gaze(g: str | None, flip: bool) -> str | None:
    """The gaze once the sprite is mirrored (or not) into the photo."""
    if g in ("left", "right") and flip:
        return "right" if g == "left" else "left"
    return g


def want_flip(g: str | None, toward: str) -> bool | None:
    """Mirror the sprite so it looks `toward` (left or right); None when its gaze doesn't decide it."""
    if g not in ("left", "right"):
        return None
    return g != toward


def rank_gaze(name: str, poses, relation: str, table: dict | None = None) -> list[str]:
    """`poses` ordered so the sprites whose eyes suit the part come first: a sideways look for one that faces
    him or looks where he points, then unknown ones, then ones looking at the camera or away."""
    table = gaze_table() if table is None else table
    want = WANTS.get(relation, "any")

    def key(ps):
        g = gaze(name, ps, table)
        if want in ("him", "out"):
            return 0 if g in ("left", "right") else 1 if g is None else 2
        if want == "camera-or-him":
            return 0 if g in ("camera", "left", "right") else 1 if g is None else 2
        return 0
    return sorted(poses, key=key)


def check(shape, his_mask, his_box, placement, alpha, *, relation: str = "face-him", gaze_as_drawn: str | None = None,
          feet_seen: bool = True, small: bool = False, his_height_px: float | None = None) -> dict:
    """The composition checks for one take. `alpha` is the creature's sprite alpha (unmirrored size doesn't
    matter, it is resized to the placement); `placement` a summon.Placement. Returns the report."""
    cv2, np = _np()
    H, W = shape
    p = placement
    a = cv2.resize(np.asarray(alpha).astype(np.uint8) * 255, (max(p.w, 1), max(p.h, 1)),
                   interpolation=cv2.INTER_NEAREST) > 127
    if p.flip:
        a = a[:, ::-1]
    total = max(int(a.sum()), 1)
    xs = np.arange(p.w) + p.x
    ys = np.arange(p.h) + p.y
    out_l = a[:, xs < 0].sum() / total
    out_r = a[:, xs >= W].sum() / total
    out_t = a[ys < 0].sum() / total
    out_b = a[ys >= H].sum() / total
    rows = np.nonzero(a.any(1))[0]
    head = a[:rows[0] + max(1, int((rows[-1] - rows[0]) * 0.3))] if len(rows) else a
    hx = np.arange(p.w) + p.x
    hy = np.arange(head.shape[0]) + p.y
    head_out = (head[:, (hx < 0) | (hx >= W)].sum() + head[hy < 0].sum()) / max(int(head.sum()), 1)
    # in the photo
    full = np.zeros((H, W), bool)
    x0c, y0c, x1c, y1c = max(p.x, 0), max(p.y, 0), min(p.x + p.w, W), min(p.y + p.h, H)
    if x1c > x0c and y1c > y0c:
        full[y0c:y1c, x0c:x1c] = a[y0c - p.y:y1c - p.y, x0c - p.x:x1c - p.x]
    him = np.asarray(his_mask) > 0.5
    cover = (full & him).sum() / max(int(full.sum()), 1)
    bx0, by0, bx1, by1 = his_box
    his_h = his_height_px or max(by1 - by0, 1)
    gap = max(bx0 - (p.x + p.w), p.x - bx1, 0) / W
    centre = p.x + p.w / 2
    toward = "right" if centre < (bx0 + bx1) / 2 else "left"
    # its body's lean, on screen
    ry = np.nonzero(a.any(1))[0]
    lean = 0.0
    if len(ry) >= 4:
        cut = ry[0] + max(1, (ry[-1] - ry[0]) // 3)
        _, hxs = np.nonzero(a[:cut])
        _, bxs = np.nonzero(a)
        if len(hxs):
            lean = float(np.clip((hxs.mean() - bxs.mean()) / max(p.w, 1) * 6, -1, 1))
    sign = 1 if toward == "right" else -1
    g = screen_gaze(gaze_as_drawn, p.flip)
    want = WANTS.get(relation, "any")

    checks = []

    def add(name, ok, value, rule):
        checks.append({"check": name, "ok": ok, "value": value, "rule": rule})

    feet_cut_ok = not feet_seen
    add("whole_in_frame", bool(max(out_l, out_r, out_t) <= 0.03 and (out_b <= 0.03 or feet_cut_ok)),
        {"left": round(out_l, 3), "right": round(out_r, 3), "top": round(out_t, 3), "bottom": round(out_b, 3)},
        "the frame cuts nothing of it but its feet, and those only when his are cut too")
    add("head_in_frame", bool(head_out <= 0.01), round(float(head_out), 3), "its head is wholly in the picture")
    # nothing of it touches him: a clear gap between its outline and his, so a tongue or a hand never reads as
    # licking or grabbing him (Michael, 29 Nov, round 12: "why does it look like it's licking me?")
    if full.any():
        dist = cv2.distanceTransform((~him).astype(np.uint8), cv2.DIST_L2, 3)
        gap_px = float(dist[full].min())
    else:
        gap_px = float(W)
    add("no_touch", bool(gap_px >= MIN_GAP * W), round(gap_px / W, 3),
        f"at least {MIN_GAP:.0%} of the width between its outline and his")
    # beside him it stands clear; a step behind him a little of it may pass behind him (never its head)
    clear = 0.12 if p.mode == "behind" else 0.06
    add("clear_of_him", bool(cover <= clear), round(float(cover), 3),
        f"at most {clear:.0%} of it is hidden by him ({p.mode})")
    if feet_seen and p.base:
        off = abs(p.base - p.ground) / H
        add("on_his_floor", bool(off <= 0.05), round(float(off), 3),
            "its feet within 5% of the picture's height of his floor line (or a step behind)")
    else:
        add("on_his_floor", bool(p.y + p.h >= H - 2), "below the frame",
            "his feet are below the frame, so its are too")
    ratio = p.h / his_h
    # how much of the picture it takes against him: its whole body's area over his whole body's (his visible
    # area scaled up when the frame cuts him); Michael, 29 Nov: "some of the pokemon are huge!"
    seen_h = max(min(by1, H) - by0, 1)
    his_area = max(float(him.sum()), 1.0) * max(his_h / seen_h, 1.0)
    bulk = total / his_area
    add("not_huge", bool(bulk <= MAX_BULK or small), round(float(bulk), 2),
        f"its body covers at most {MAX_BULK:.0%} of his body's area")
    if small:
        add("size", bool(ratio <= 0.6), round(float(ratio), 2), "a small one stays small, at his feet")
    else:
        add("size", bool(0.55 <= ratio <= 1.1), round(float(ratio), 2),
            "a partner stands 0.55 to 1.1 of his height in the picture")
    if want == "any":
        add("looks_right", True, g, "any gaze suits this part")
    elif g is None:
        add("looks_right", None, None, "unchecked: this sprite's gaze isn't in sprite-gaze.json yet")
    elif want == "him":
        add("looks_right", g == toward, g, f"it looks at him ({toward})")
    elif want == "out":
        add("looks_right", g == ("left" if toward == "right" else "right"), g, "it looks where he points")
    else:
        add("looks_right", g in ("camera", toward), g, "it looks at the camera with him, or at him")
    add("faces_him", bool(lean * sign >= -0.15 or relation == "point-to"), round(lean * sign, 2),
        "its body doesn't turn away from him")
    add("together", bool(gap <= 0.12), round(float(gap), 3), "at most 12% of the width between them")
    fails = [c["check"] for c in checks if c["ok"] is False]
    unchecked = [c["check"] for c in checks if c["ok"] is None]
    return {"checks": checks, "fails": fails, "unchecked": unchecked,
            "passed": sum(1 for c in checks if c["ok"]), "of": len(checks), "ok": not fails}


def line(report: dict) -> str:
    """One line for the terminal."""
    s = f"composition {report['passed']}/{report['of']}"
    if report["fails"]:
        s += " (failed: " + ", ".join(report["fails"]) + ")"
    if report["unchecked"]:
        s += " (unchecked: " + ", ".join(report["unchecked"]) + ")"
    return s


def save(report: dict, take: str | Path, extra: dict | None = None) -> Path:
    """The take's record beside it: what was made and how its composition checked out."""
    dest = Path(take).with_suffix(".json")
    dest.write_text(json.dumps({**(extra or {}), "composition": report}, indent=1, default=str))
    return dest


def sprite_sheet(name: str, out: str | Path, cache=None) -> tuple[Path, list[str]]:
    """Every era's game sprite of one creature on one sheet, labelled, for filling in sprite-gaze.json."""
    cv2, np = _np()
    from .summon import CACHE, SPRITE_POSES, fetch_character, key_background, read_rgba, trim
    cache = cache or CACHE
    tiles, names = [], []
    for ps in SPRITE_POSES:
        try:
            rgba = trim(key_background(read_rgba(fetch_character(f"dex:{name}:{ps}", cache))))
        except EditError:
            continue
        a = rgba[..., 3:4] / 255
        rgb = (rgba[..., :3] * a + 200 * (1 - a)).astype(np.uint8)
        k = max(1, 240 // max(rgb.shape[:2]))
        t = cv2.resize(rgb, (rgb.shape[1] * k, rgb.shape[0] * k), interpolation=cv2.INTER_NEAREST)
        tile = np.full((280, 260, 3), 200, np.uint8)
        th, tw = min(t.shape[0], 250), min(t.shape[1], 260)
        tile[28:28 + th, (260 - tw) // 2:(260 - tw) // 2 + tw] = t[:th, :tw]
        cv2.putText(tile, ps, (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (20, 20, 160), 2)
        tiles.append(tile)
        names.append(ps)
    if not tiles:
        raise EditError(f"no game sprites of {name}")
    while len(tiles) % 5:
        tiles.append(np.full_like(tiles[0], 200))
    sheet = np.vstack([np.hstack(tiles[i:i + 5]) for i in range(0, len(tiles), 5)])
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR))
    return out, names

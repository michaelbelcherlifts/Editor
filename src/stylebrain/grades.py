"""Colour grades written out node by node (Michael, 7 Dec 2026: "color grades, with all the steps for all the
color grades"). Each grade in src/stylebrain/data/grades.json is a list of nodes in the order a colourist would
build them (balance, exposure, contrast, saturation and density, colour, roll-off), each with its numbers and
the reason for it. From that one description the code makes:

- the whole grade as one .cube LUT in library/looks/ (so `look-use NAME` puts it on an edit),
- one .cube per node plus the node's CDL numbers where the node is a CDL (slope, offset, power, saturation),
- a step sheet (GRADE.md) that says how to build the same tree by hand in DaVinci Resolve,
- `grade-apply`: in Resolve, each node's LUT (and CDL) on the clip's nodes, when the clip has enough nodes
  (load the empty node template once, see docs/grades.md); otherwise the whole grade on node 1.

Every node works on Rec.709 display values with the maths done in linear light where light is involved. No node
raises saturation: saturation nodes take values up to 1.0, and the density node darkens strong colours the way
print film does. Grades are options on the library; his default stays `neon` (signature.py).
"""

from __future__ import annotations

import json
from pathlib import Path

from .edl import EditError

DATA = Path(__file__).parent / "data" / "grades.json"
SIZE = 33
W = (0.2126, 0.7152, 0.0722)


def library() -> dict:
    return json.loads(DATA.read_text())


def get(name: str) -> dict:
    g = library().get(name)
    if g is None:
        raise EditError(f"no grade {name!r}; `stylebrain grade-list` lists them")
    return g


def _hex(c: str):
    c = c.lstrip("#")
    return [int(c[k:k + 2], 16) / 255 for k in (0, 2, 4)]


def _luma(x):
    return x[..., 0:1] * W[0] + x[..., 1:2] * W[1] + x[..., 2:3] * W[2]


def _lin(x):
    import numpy as np
    return np.clip(x, 0, None) ** 2.2


def _disp(x):
    import numpy as np
    return np.clip(x, 0, 1) ** (1 / 2.2)


def _hsv_hue(x):
    import numpy as np
    r, g, b = x[..., 0], x[..., 1], x[..., 2]
    mx, mn = x.max(-1), x.min(-1)
    d = np.where(mx - mn < 1e-6, 1e-6, mx - mn)
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, (mx - mn) / np.maximum(mx, 1e-6)


# Node operations: x is float RGB display values (N x 3 or H x W x 3), returns the same shape.

def op_exposure(x, stops=0.0):
    return _disp(_lin(x) * 2 ** stops)


def op_balance(x, temp=0.0, tint=0.0):
    """Warmer (temp > 0) or cooler, greener (tint < 0) or more magenta, as linear gains that keep luminance."""
    import numpy as np
    g = np.array([1 + 0.25 * temp - 0.05 * tint, 1 + 0.12 * tint, 1 - 0.25 * temp - 0.05 * tint], np.float32)
    g = g / (g * W).sum()
    return _disp(_lin(x) * g)


def op_cdl(x, slope=(1, 1, 1), offset=(0, 0, 0), power=(1, 1, 1)):
    """ASC CDL per channel: (x * slope + offset) ^ power (Resolve's Offset/Gain/Gamma in one)."""
    import numpy as np
    return np.clip(np.clip(x * np.array(slope) + np.array(offset), 0, None) ** np.array(power), 0, 1)


def op_contrast(x, amount=1.15, pivot=0.43):
    """Contrast on luminance only (Luminosity composite): the ratio carries the colours, so saturation holds."""
    import numpy as np
    y = _luma(x)
    y2 = np.clip(pivot + (y - pivot) * amount, 0, 1)
    soft = np.clip(y2, 0, 1)
    return np.clip(x * (soft / np.maximum(y, 1e-4)), 0, 1)


def op_scurve(x, amount=0.15):
    """A gentle S on luminance (toe and shoulder), saturation held."""
    import numpy as np
    y = _luma(x)
    s = np.clip(y + amount * (y - 0.5) * 4 * y * (1 - y), 0, 1)
    return np.clip(x * (s / np.maximum(y, 1e-4)), 0, 1)


def op_saturation(x, amount=0.9):
    if amount > 1.0:
        raise EditError("saturation nodes go up to 1.0: never a saturation boost")
    y = _luma(x)
    return y + (x - y) * amount


def op_density(x, amount=0.2):
    """Print-film density: strong colours get darker, not brighter (subtractive), neutrals untouched."""
    import numpy as np
    s = x.max(-1, keepdims=True) - x.min(-1, keepdims=True)
    return np.clip(x * (1 - amount * s), 0, 1)


def op_split(x, shadows="#2a6f7a", highlights="#e0a060", amount=0.08, protect=0.6):
    """Split tone: a tint in the shadows and another in the highlights, small, and held off near-neutral greys
    by `protect` (0 tints everything, 1 tints only what already has colour)."""
    import numpy as np
    y = _luma(x)
    s = x.max(-1, keepdims=True) - x.min(-1, keepdims=True)
    keep = (1 - protect) + protect * np.clip(s * 4, 0, 1)
    sh = np.array(_hex(shadows)) - 0.5
    hi = np.array(_hex(highlights)) - 0.5
    lo_w = np.clip(1 - y * 2, 0, 1)
    hi_w = np.clip(y * 2 - 1, 0, 1)
    out = x + amount * keep * (lo_w * sh + hi_w * hi)
    return np.clip(out - (_luma(out) - y), 0, 1)       # luminance kept


def op_hue(x, centre=120.0, width=40.0, shift=-30.0, sat=1.0):
    """Hue vs hue (and vs sat): colours near `centre` degrees turn by `shift`, and their saturation scales by
    `sat` (at most 1). Greens to teal, oranges to gold, and so on."""
    import numpy as np
    if sat > 1.0:
        raise EditError("hue nodes take sat up to 1.0")
    h, s = _hsv_hue(x)
    d = (h - centre + 180) % 360 - 180
    wgt = np.clip(1 - abs(d) / width, 0, 1) * np.clip(s * 3, 0, 1)
    y = _luma(x)
    c = x - y
    a = np.radians(shift * wgt)[..., None]
    # rotate the colour difference round the grey axis
    k = np.array([1, 1, 1]) / np.sqrt(3)
    cos, sin = np.cos(a), np.sin(a)
    rot = c * cos + np.cross(k, c) * sin + k * (c @ k)[..., None] * (1 - cos)
    rot = rot * (1 - (1 - sat) * wgt[..., None])
    out = y + rot
    return np.clip(out - (_luma(out) - y), 0, 1)


def op_rolloff(x, knee=0.8, shadows=0.1):
    """Path to white and clean blacks: colour fades out above `knee` and below `shadows`."""
    import numpy as np
    y = _luma(x)
    k = np.clip((y - knee) / max(1e-3, 1 - knee), 0, 1) + np.clip((shadows - y) / max(1e-3, shadows), 0, 1)
    k = np.clip(k, 0, 1)
    return y + (x - y) * (1 - k)


def op_fade(x, lift=0.06, tint="#808080"):
    """Matte blacks: the black point lifted (a little tinted if asked), whites kept."""
    import numpy as np
    t = np.array(_hex(tint))
    t = t / max(1e-4, (t * W).sum())
    return np.clip(x * (1 - lift) + lift * t, 0, 1)


def op_bleach(x, amount=0.5):
    """Bleach bypass: a black-and-white copy laid over the colour, higher contrast, colour drained."""
    import numpy as np
    y = _luma(x)
    over = np.where(y < 0.5, 2 * x * y, 1 - 2 * (1 - x) * (1 - y))
    return np.clip(x + (over - x) * amount, 0, 1)


def op_mono(x, tint="#ffffff", amount=1.0, strength=0.3):
    """Black and white; a tint (sepia, cyanotype) is laid on at `strength`, strongest in the mid-tones."""
    import numpy as np
    y = _luma(x)
    t = np.array(_hex(tint))
    t = t / max(1e-4, (t * W).sum())
    mid = 4 * y * (1 - y)
    m = np.clip(y + (y * t - y) * strength * mid, 0, 1)
    m = np.clip(m - (_luma(m) - y), 0, 1)
    return x + (m - x) * amount


def op_night(x, amount=0.8, blue="#6f8fc8"):
    """Day for night: down two stops or so in linear, colour drained, a cool cast, skies and highlights held
    down so it reads as moonlight."""
    import numpy as np
    lin = _lin(x) * (2 ** (-2.2 * amount))
    y = _luma(_disp(lin))
    b = np.array(_hex(blue))
    b = b / max(1e-4, (b * W).sum())
    out = y * b * 0.6 + _disp(lin) * 0.4
    return np.clip(out, 0, 1)


# Resolve's built-in film emulation LUTs (LUT folder "Film Looks"); each expects Cineon Film Log in front of it.
FILM_LUTS = tuple(f"{space} {stock} {white}" for space in ("Rec709", "DCI-P3")
                  for stock in ("Kodak 2383", "Fujifilm 3513DI") for white in ("D55", "D60", "D65"))


def op_cst(x, frm="Rec.709 Gamma 2.4", to="DaVinci Wide Gamut / DaVinci Intermediate"):
    """A Color Space Transform node. In the baked LUT (display values in, display values out) the round trip
    into the working space and back is the identity; the step sheet says which CST to build in Resolve."""
    return x


def op_filmprint(x, lut="Rec709 Kodak 2383 D65", gain=0.6):
    """Resolve's film emulation LUT (`lut`, one of FILM_LUTS) on its own node at Key Output Gain `gain`
    (DM reel #35, maxt.xp). The baked version keeps the print's useful behaviours: a soft toe and shoulder,
    strong colours darker (density), blue bent towards cyan, red held off orange, a warm (Kodak) or cooler
    (Fuji) cast in the shadows, colour falling away towards white and black. Never a saturation boost."""
    import numpy as np
    if lut not in FILM_LUTS:
        raise EditError(f"film LUT is one of Resolve's Film Looks: {', '.join(FILM_LUTS)}")
    if not 0 < gain <= 1:
        raise EditError("Key Output Gain is above 0 and at most 1 (lower it, never push the print past 100%)")
    fuji = "Fujifilm" in lut
    y = op_scurve(x, 0.3 if fuji else 0.35)
    y = op_density(y, 0.25 if fuji else 0.3)
    y = op_hue(y, centre=220, width=50, shift=-12, sat=0.95)
    y = op_hue(y, centre=15, width=20, shift=-5, sat=1.0)
    y = op_split(y, shadows="#2f6a70" if fuji else "#2a4f5a", highlights="#e8d0a8" if fuji else "#f0c090",
                 amount=0.04, protect=0.6)
    y = op_rolloff(y, knee=0.8, shadows=0.08)
    y = op_saturation(y, 0.95)
    return np.clip(x + (y - x) * gain, 0, 1)


OPS = {"exposure": op_exposure, "balance": op_balance, "cdl": op_cdl, "contrast": op_contrast, "scurve": op_scurve,
       "saturation": op_saturation, "density": op_density, "split": op_split, "hue": op_hue, "rolloff": op_rolloff,
       "fade": op_fade, "bleach": op_bleach, "mono": op_mono, "night": op_night,
       "cst": op_cst, "filmprint": op_filmprint}

RESOLVE = {
    "exposure": "Primaries, HDR palette Global Exposure {stops:+.2f} stops (or a node with gamma set to Linear and Gain).",
    "balance": "Primaries Temp {temp100:+.0f} and Tint {tint100:+.0f} (or a linear-gamma node and Gain per channel).",
    "cdl": "Primaries: Gain/Slope {slope}, Offset {offset}, Gamma/Power {power} (set by the script as a CDL).",
    "contrast": "Contrast {amount:.2f} with Pivot {pivot:.3f}, node Composite Mode Luminosity so colours do not gain saturation.",
    "scurve": "Custom curve, Y only (luminance), a gentle S: toe down and shoulder up by about {pct:.0f}%.",
    "saturation": "Saturation {sat50:.0f} (50 is unity), or a node in HSV with channel 2 Gain {amount:.2f}.",
    "density": "Color Slice (Resolve 19+) Density +{pct:.0f} on the strong colours, or Sat vs Lum dipping the bright saturated range.",
    "split": "Color Wheels: Lift towards {shadows}, Gain towards {highlights}, small ({amount:.2f}); hold greys with a Sat vs Sat key.",
    "hue": "Hue vs Hue: a point at {centre:.0f} degrees turned {shift:+.0f}, width about {width:.0f}; Hue vs Sat at {sat:.2f} there.",
    "rolloff": "Lum vs Sat: roll saturation down above {knee:.2f} and below {shadows:.2f}.",
    "fade": "Custom curve: lift the black point by {pct:.0f}% (matte blacks).",
    "bleach": "Layer mixer: a black-and-white node composited in Overlay at {pct:.0f}%.",
    "mono": "Saturation 0, then Gain tinted towards {tint} for the tone.",
    "cst": "Color Space Transform: input {frm}, output {to}, Tone Mapping None, Gamut Mapping None.",
    "filmprint": "LUT node: Film Looks > {lut} (Resolve's built-in film emulation), Key Output Gain {gain:.2f} "
                 "(Node Key panel), so the print shows at {gainpct:.0f}%. Nothing after it raises saturation.",
    "night": "Exposure about {stops:.1f} stops down, Saturation 20 to 30, Gain cooled towards {blue}, sky window darker.",
}


def _guide(op: str, s: dict) -> str:
    v = {"stops": 0.0, "temp": 0.0, "tint": 0.0, "amount": 1.0, "pivot": 0.43, "slope": (1, 1, 1),
         "offset": (0, 0, 0), "power": (1, 1, 1), "shadows": 0.1, "highlights": "", "centre": 0, "width": 40,
         "shift": 0, "sat": 1.0, "knee": 0.8, "lift": 0.06, "tint_hex": "", "blue": "#6f8fc8"}
    v.update(s)
    v["temp100"], v["tint100"] = 100 * float(v["temp"]) if not isinstance(v["temp"], str) else 0, \
        100 * float(v["tint"]) if not isinstance(v["tint"], str) else 0
    v["sat50"] = 50 * float(v["amount"]) if op == "saturation" else 50
    v["pct"] = 100 * float(v.get("amount", v.get("lift", 0)) if op != "fade" else v["lift"])
    if op == "night":
        v["stops"] = -2.2 * float(v["amount"])
    if op == "filmprint":
        v.setdefault("lut", "Rec709 Kodak 2383 D65")
        v.setdefault("gain", 0.6)
        v["gainpct"] = 100 * float(v["gain"])
    try:
        return RESOLVE[op].format(**v)
    except (KeyError, ValueError, IndexError):
        return RESOLVE[op]


def run_node(x, node: dict):
    op = node["op"]
    if op not in OPS:
        raise EditError(f"node op is one of {', '.join(OPS)}")
    try:
        return OPS[op](x, **node.get("set", {}))
    except TypeError as e:
        raise EditError(f"{node.get('name', op)}: {e}") from None


def apply(x, grade: dict | str, upto: int | None = None, mix: float | None = None):
    """Float RGB (any shape ending in 3) through a grade's nodes (the first `upto` of them)."""
    import numpy as np
    g = get(grade) if isinstance(grade, str) else grade
    y = np.asarray(x, np.float32)
    orig = y
    for node in g["nodes"][:upto]:
        y = run_node(y, node)
    m = g.get("mix", 1.0) if mix is None else mix
    return orig + (y - orig) * m if m < 1 else y


def _grid(size: int = SIZE):
    import numpy as np
    v = np.linspace(0, 1, size, dtype=np.float32)
    b, g, r = np.meshgrid(v, v, v, indexing="ij")
    return np.stack([r, g, b], -1).reshape(-1, 3)        # red fastest, as .cube wants


def cube_table(grade: dict | str, nodes: list | None = None, size: int = SIZE):
    g = get(grade) if isinstance(grade, str) else grade
    if nodes is not None:
        g = {**g, "nodes": nodes, "mix": 1.0}
    return apply(_grid(size), g)


def export(name: str, folder: str | Path = "library/grades", looks: str | Path = "library/looks",
           size: int = SIZE) -> dict:
    """Write the grade's whole LUT (also into library/looks as NAME.cube for `look-use`), one LUT per node and
    the step sheet. Returns the paths."""
    from .look import write_cube3d
    g = get(name)
    out = Path(folder) / name
    out.mkdir(parents=True, exist_ok=True)
    whole = write_cube3d(out / f"{name}.cube", cube_table(g, size=size), name, size)
    look = write_cube3d(Path(looks) / f"{name}.cube", cube_table(g, size=size), name, size)
    nodes = []
    for i, node in enumerate(g["nodes"], 1):
        p = write_cube3d(out / f"node{i:02d}-{node['op']}.cube", cube_table(g, [node], size), f"{name} {i}", size)
        nodes.append(str(p))
    sheet = out / f"{name}.md"
    sheet.write_text(step_sheet(name))
    return {"whole": str(whole), "look": str(look), "nodes": nodes, "sheet": str(sheet)}


def step_sheet(name: str) -> str:
    g = get(name)
    lines = [f"# {g['title']} ({name})", "", g["about"], "",
             g.get("project") or "Project: DaVinci YRGB, timeline Rec.709 Gamma 2.4 (or DaVinci Wide Gamut with a "
             "CST in and out round these nodes). Build the nodes in this order, serial, on the clip (or the timeline "
             "level for a whole video).", "", "| # | Node | What it does | In Resolve |", "|---|---|---|---|"]
    for i, n in enumerate(g["nodes"], 1):
        lines.append(f"| {i} | {n.get('name', n['op'])} | {n.get('why', '')} | {_guide(n['op'], n.get('set', {}))} |")
    if g.get("mix", 1.0) < 1:
        lines += ["", f"Mix the whole grade at {g['mix'] * 100:.0f}% (Key Output Gain on the last node)."]
    lines += ["", f"Baked: `stylebrain look-use {name}` after `stylebrain grade-export {name}`; per node in Resolve: "
              f"`stylebrain grade-apply {name}`."]
    return "\n".join(lines) + "\n"


def cdl_of(node: dict) -> dict | None:
    """The node as an ASC CDL for Resolve's SetCDL, when it is one (cdl, exposure, saturation)."""
    s = node.get("set", {})
    if node["op"] == "cdl":
        f = lambda v: " ".join(f"{float(a):.4f}" for a in v)  # noqa: E731
        return {"Slope": f(s.get("slope", (1, 1, 1))), "Offset": f(s.get("offset", (0, 0, 0))),
                "Power": f(s.get("power", (1, 1, 1))), "Saturation": "1.0000"}
    if node["op"] == "saturation":
        return {"Slope": "1 1 1", "Offset": "0 0 0", "Power": "1 1 1", "Saturation": f"{float(s.get('amount', 1)):.4f}"}
    return None


def apply_in_resolve(resolve, name: str, folder: str | Path = "library/grades",
                     looks_folder: str | Path = "library/looks") -> list[str]:
    """Put the grade on every clip of the current timeline's first video track: each node's LUT on its own
    node when the clip has enough nodes, else the whole grade's LUT on node 1. Returns what it did."""
    paths = export(name, folder, looks_folder)
    project = resolve.GetProjectManager().GetCurrentProject()
    if hasattr(project, "RefreshLUTList"):
        project.RefreshLUTList()
    tl = project.GetCurrentTimeline()
    if tl is None:
        raise EditError("open a timeline in Resolve first")
    items = tl.GetItemListInTrack("video", 1) or []
    g = get(name)
    template = Path(looks_folder) / "nodes8.drx"
    report, whole, per = [], 0, 0
    for item in items:
        graph = item.GetNodeGraph() if hasattr(item, "GetNodeGraph") else None
        count = graph.GetNumNodes() if graph is not None and hasattr(graph, "GetNumNodes") else 1
        if graph is not None and count < len(g["nodes"]) and template.exists() and hasattr(graph, "ApplyGradeFromDRX"):
            graph.ApplyGradeFromDRX(str(template.resolve()), 0)       # the empty node template (docs/grades.md)
            count = graph.GetNumNodes() if hasattr(graph, "GetNumNodes") else count
        if graph is not None and count >= len(g["nodes"]):
            for i, (node, lut) in enumerate(zip(g["nodes"], paths["nodes"]), 1):
                cdl = cdl_of(node)
                if cdl and hasattr(item, "SetCDL"):
                    item.SetCDL({"NodeIndex": str(i), **cdl})
                else:
                    graph.SetLUT(i, str(Path(lut).resolve()))
            per += 1
        else:
            target = graph if graph is not None and hasattr(graph, "SetLUT") else item
            target.SetLUT(1, str(Path(paths["whole"]).resolve()))
            whole += 1
    if per:
        report.append(f"{name}: node by node on {per} clips ({len(g['nodes'])} nodes)")
    if whole:
        report.append(f"{name}: as one LUT on node 1 of {whole} clips (they have fewer than {len(g['nodes'])} "
                      "nodes; load the empty node template, docs/grades.md, to get every step as its own node)")
    if not items:
        report.append("no clips on V1")
    return report


def list_text() -> str:
    return "\n".join(f"{k:<22} {g['title']}: {len(g['nodes'])} nodes" for k, g in library().items())


def preview_sheet(photo: str, out: str, names: list[str] | None = None, width: int = 270, columns: int = 6) -> str:
    """One still through many grades, labelled, for picking a look."""
    import cv2
    import numpy as np
    img = cv2.imread(photo)
    if img is None:
        raise EditError(f"could not read {photo}")
    h = int(img.shape[0] * width / img.shape[1])
    img = cv2.resize(img, (width, h))[..., ::-1].astype(np.float32) / 255
    names = names or list(library())
    tiles = []
    for n in names:
        t = (np.clip(apply(img, n), 0, 1) * 255).astype(np.uint8)[..., ::-1].copy()
        cv2.putText(t, n, (5, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(t, n, (5, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(t)
    while len(tiles) % columns:
        tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[i:i + columns]) for i in range(0, len(tiles), columns)]
    cv2.imwrite(out, np.vstack(rows))
    return out

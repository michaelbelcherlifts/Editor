"""A route drawn across a map (the documentary look: Johnny Harris's maps, a travel or "where I trained" path).

The map is drawn, not downloaded: a street grid, a river and parks made up from a seed, in "atlas" (paper
map) or "night" (dark map, glowing line) style. A real map screenshot can sit under it instead (`image`).
`stops` are [[x, y, "label"], ...] as shares of the map; the line draws through them at an even speed with a
dot at its head, each stop's pin drops in when the line reaches it, and the camera follows the dot,
zoomed in by `zoom`.
"""

from __future__ import annotations

import base64
import json
import math
import mimetypes
import random
from html import escape
from pathlib import Path

from .edl import EditError
from .pagekit import _page, _stage, font_faces

STYLES = ("atlas", "night")
_PAL = {
    "atlas": {"bg": "#efe6d2", "road": "#ffffff", "edge": "#d8cbb0", "major": "#f7d58a", "water": "#a9cfe0",
              "park": "#cfe0b4", "line": "#e0322d", "ink": "#2a2620", "glow": "none"},
    "night": {"bg": "#10141c", "road": "#232a36", "edge": "#1a1f29", "major": "#2f3a4c", "water": "#0d2a3a",
              "park": "#142219", "line": "#38e1ff", "ink": "#e9f1ff", "glow": "drop-shadow(0 0 6px #38e1ff)"},
}


def _streets(w: float, h: float, p: dict, seed: int) -> str:
    """A made-up town: a river, parks and a jittered street grid with a few main roads."""
    r = random.Random(seed)
    out = [f"<rect width='{w:.0f}' height='{h:.0f}' fill='{p['bg']}'/>"]
    for _ in range(5):
        x, y = r.uniform(0, w), r.uniform(0, h)
        out.append(f"<rect x='{x:.0f}' y='{y:.0f}' width='{r.uniform(w * .08, w * .2):.0f}' "
                   f"height='{r.uniform(h * .04, h * .1):.0f}' rx='12' fill='{p['park']}'/>")
    ys = [h * (0.15 + 0.7 * k / 8) + r.uniform(-h * .03, h * .03) for k in range(9)]
    river = "M" + " L".join(f"{w * k / 8:.0f},{ys[k]:.0f}" for k in range(9))
    out.append(f"<path d='{river}' fill='none' stroke='{p['water']}' stroke-width='{w * .045:.0f}' "
               "stroke-linecap='round' stroke-linejoin='round'/>")
    for k in range(-2, 16):          # streets leaning one way
        x = w * k / 12 + r.uniform(-20, 20)
        major = r.random() < 0.18
        c, sw = (p["major"], 16) if major else (p["road"], 7)
        out.append(f"<line x1='{x:.0f}' y1='0' x2='{x + w * .12:.0f}' y2='{h:.0f}' stroke='{p['edge']}' stroke-width='{sw + 4}'/>"
                   f"<line x1='{x:.0f}' y1='0' x2='{x + w * .12:.0f}' y2='{h:.0f}' stroke='{c}' stroke-width='{sw}'/>")
    for k in range(-1, 22):          # and across
        y = h * k / 20 + r.uniform(-15, 15)
        major = r.random() < 0.15
        c, sw = (p["major"], 16) if major else (p["road"], 7)
        out.append(f"<line x1='0' y1='{y:.0f}' x2='{w:.0f}' y2='{y - h * .03:.0f}' stroke='{p['edge']}' stroke-width='{sw + 4}'/>"
                   f"<line x1='0' y1='{y:.0f}' x2='{w:.0f}' y2='{y - h * .03:.0f}' stroke='{c}' stroke-width='{sw}'/>")
    return "".join(out)


def map_route(stops: list | None = None, style: str = "atlas", title: str = "", image: str | None = None,
              zoom: float = 1.6, at: float = 0.3, travel: float | None = None, seed: int = 7, family: str = "inter",
              line: str | None = None, duration: float = 5.0, width: int = 1080, height: int = 1920):
    """A route that draws itself across a map, stop by stop. `stops` [[x, y, "label"], ...] as shares of the
    map; the line takes `travel` seconds (default: most of the clip) from `at`. style "atlas" or "night";
    `image` puts a map screenshot under the route instead of the drawn town; `zoom` 1 shows the whole map."""
    from .pagekit import EMBEDDED
    if style not in STYLES:
        raise EditError(f"the map style is one of {', '.join(STYLES)}")
    if family not in EMBEDDED:
        raise EditError(f"family is an embedded font: {', '.join(EMBEDDED)}")
    if not 1 <= zoom <= 4:
        raise EditError("zoom is 1 (the whole map) to 4")
    stops = stops or [[0.22, 0.72, "Home"], [0.48, 0.55, "Coffee"], [0.62, 0.38, "The gym"], [0.8, 0.24, "Meet"]]
    try:
        pts = [(float(s[0]), float(s[1]), str(s[2]) if len(s) > 2 else "") for s in stops]
    except (TypeError, ValueError, IndexError):
        raise EditError("stops are [[x, y, \"label\"], ...] with x and y as shares of the map") from None
    if len(pts) < 2 or not all(0 <= x <= 1 and 0 <= y <= 1 for x, y, _ in pts):
        raise EditError("a route needs two or more stops inside the map (x and y 0 to 1)")
    travel = travel if travel is not None else max(1.0, duration - at - 1.2)
    if at + travel > duration:
        raise EditError("the route has to finish inside the clip: at + travel <= duration")
    sw, sh, _ = _stage(width, height)
    p = dict(_PAL[style])
    if line:
        p["line"] = line
    if image:
        if not Path(image).exists():
            raise EditError(f"no map image at {image}")
        mime = mimetypes.guess_type(image)[0] or "image/png"
        data = base64.b64encode(Path(image).read_bytes()).decode()
        ground = f"<image href='data:{mime};base64,{data}' width='{sw:.0f}' height='{sh:.0f}' preserveAspectRatio='xMidYMid slice'/>"
    else:
        ground = _streets(sw, sh, p, seed)
    xy = [(x * sw, y * sh) for x, y, _ in pts]
    seg = [math.dist(xy[i], xy[i + 1]) for i in range(len(xy) - 1)]
    total = sum(seg)
    reach = [0.0]
    for s in seg:
        reach.append(reach[-1] + s)
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    fam = EMBEDDED[family][0]
    def reached(f):   # when the eased line gets to fraction f of the route (inverse of the in-out ease)
        return at + travel * (math.sqrt(f / 2) if f <= 0.5 else 1 - math.sqrt((1 - f) / 2))
    pins = "".join(
        f"<g class='pin' data-t='{reached(reach[i] / total):.3f}' transform='translate({x:.1f},{y:.1f})'><g class='pp'>"
        f"<circle r='16' fill='{p['line']}' stroke='#fff' stroke-width='5'/>"
        + (f"<text x='26' y='-18' class='lb'>{escape(lbl)}</text>" if lbl else "") + "</g></g>"
        for i, ((x, y), (_, _, lbl)) in enumerate(zip(xy, pts)))
    svg = (f"<svg class='map' width='{sw:.0f}' height='{sh:.0f}' viewBox='0 0 {sw:.0f} {sh:.0f}'><g class='cam'>{ground}"
           f"<path class='rt0' d='{d}'/><path class='rt' d='{d}'/>{pins}<circle class='dot' r='13'/></g></svg>")
    chip = f"<div class='ti'>{escape(title)}</div>" if title else ""
    css = (font_faces(family) +
           f".map{{position:absolute;left:0;top:0}}.cam{{transform-origin:0 0}}"
           f".rt0{{fill:none;stroke:{'rgba(0,0,0,.18)' if style == 'atlas' else 'rgba(56,225,255,.15)'};stroke-width:22;"
           "stroke-linecap:round;stroke-linejoin:round;"
           f"stroke-dasharray:{total:.1f};stroke-dashoffset:{total:.1f}}}"
           f".rt{{fill:none;stroke:{p['line']};stroke-width:12;stroke-linecap:round;stroke-linejoin:round;"
           f"stroke-dasharray:{total:.1f};stroke-dashoffset:{total:.1f};filter:{p['glow']}}}"
           f".dot{{fill:#fff;stroke:{p['line']};stroke-width:6}}"
           ".pp{transform:scale(0);transform-box:fill-box;transform-origin:center}"
           f".lb{{font-family:'{fam}';font-weight:800;font-size:44px;fill:{p['ink']};paint-order:stroke;"
           f"stroke:{p['bg']};stroke-width:10px;stroke-linejoin:round}}"
           f".ti{{position:absolute;left:{sw * .06:.0f}px;top:{sh * .1:.0f}px;padding:14px 26px;border-radius:14px;"
           f"font-family:'{fam}';font-weight:800;font-size:54px;color:{p['ink']};"
           f"background:{'rgba(255,255,255,.88)' if style == 'atlas' else 'rgba(16,20,28,.85)'};"
           "box-shadow:0 8px 24px rgba(0,0,0,.25)}")
    js = (f"(()=>{{const XY={json.dumps([[round(x, 1), round(y, 1)] for x, y in xy])},R={json.dumps([round(v, 1) for v in reach])},"
          f"T={total:.1f},A={at},TR={travel},Z={zoom},SW={sw:.1f},SH={sh:.1f},D={duration};"
          "const rt=document.querySelector('.rt'),rt0=document.querySelector('.rt0'),dot=document.querySelector('.dot'),cam=document.querySelector('.cam'),"
          "pins=[...document.querySelectorAll('.pin')],ti=document.querySelector('.ti'),map=document.querySelector('.map');"
          "const ease=u=>u<.5?2*u*u:1-Math.pow(-2*u+2,2)/2;"
          "function head(L){for(let i=1;i<R.length;i++){if(L<=R[i]){const f=(L-R[i-1])/((R[i]-R[i-1])||1);"
          "return [XY[i-1][0]+(XY[i][0]-XY[i-1][0])*f,XY[i-1][1]+(XY[i][1]-XY[i-1][1])*f];}}return XY[XY.length-1];}"
          "window.seek=t=>{const u=Math.max(0,Math.min(1,(t-A)/TR)),L=ease(u)*T;rt.style.strokeDashoffset=T-L;rt0.style.strokeDashoffset=T-L;"
          "const h=head(L);dot.setAttribute('cx',h[0]);dot.setAttribute('cy',h[1]);"
          "const z=1+(Z-1)*Math.min(1,t/0.6);let cx=SW/2-h[0]*z,cy=SH*0.42-h[1]*z;"
          "cx=Math.min(0,Math.max(SW-SW*z,cx));cy=Math.min(0,Math.max(SH-SH*z,cy));"
          "cam.style.transform=`translate(${cx}px,${cy}px) scale(${z})`;"
          "pins.forEach(g=>{const q=Math.max(0,Math.min(1,(t-g.dataset.t)/0.25));"
          "const s=q<=0?0:q<1?1.25*Math.sin(q*Math.PI/2)-0.25*q:1;g.firstChild.style.transform=`scale(${s})`;});"
          "if(ti)ti.style.opacity=Math.min(1,t/0.3);map.style.opacity=Math.min(1,t/0.25,(D-t)/0.3);};window.seek(0);})();")
    return _page(svg + chip, css, width, height, js), float(duration)

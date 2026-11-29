"""A label that follows him around the frame (CapCut's body tracking: a sticker or name tag pinned to a person).

The body is read with `bodypose` (MediaPipe, local); one point (head, chest, hips, a hand) gives a path
of [[t, x, y]] in shares of the frame, smoothed so the label glides instead of shaking, and short losses
are bridged. `follow_label` draws the label on that path: a name tag on a thin leader line (`tag`), a
speech bubble with its tail on him (`bubble`), or a pixel name plate (`pixel`). The label stays inside
the frame and left of the apps' buttons; its leader line still reaches the point.
`stylebrain follow-label CLIP --text ...` reads the clip and renders the label as a transparent video.
"""

from __future__ import annotations

import json
from html import escape

from .edl import EditError
from .pagekit import _page, _stage, font_faces
from .placement import rail

POINTS = ("head", "chest", "hips", "left_hand", "right_hand", "feet")
STYLES = ("tag", "bubble", "pixel")


def anchor_path(track, point: str = "head", smooth: float = 0.35, start: float = 0.0,
                end: float | None = None) -> list[list[float]]:
    """[[t, x, y]] of one body point through a `bodypose.Track` (t from `start`), smoothed (0 none, 0.9
    very floaty), with short losses bridged and long ones held at the last place seen."""
    import warnings

    import numpy as np

    from . import bodypose as bp
    warnings.filterwarnings("ignore", "Mean of empty slice", RuntimeWarning)
    if point not in POINTS:
        raise EditError(f"the point is one of {', '.join(POINTS)}")
    if not 0 <= smooth < 1:
        raise EditError("smooth is 0 up to (not including) 1")
    joints = {"head": [bp.NOSE, bp.L_EAR, bp.R_EAR], "chest": [bp.L_SHOULDER, bp.R_SHOULDER],
              "hips": [bp.L_HIP, bp.R_HIP], "left_hand": [bp.L_WRIST], "right_hand": [bp.R_WRIST],
              "feet": [bp.L_ANKLE, bp.R_ANKLE]}[point]
    xs = np.nanmean([track.series(j, 0) for j in joints], axis=0) if track.image else np.array([])
    ys = np.nanmean([track.series(j, 1) for j in joints], axis=0) if track.image else np.array([])
    if point == "head":       # the nose sits mid-face: put the point on the top of the head
        sh = np.nanmean([track.series(j, 1) for j in (bp.L_SHOULDER, bp.R_SHOULDER)], axis=0)
        ys = ys - np.abs(sh - ys) * 0.75
    xs, ys = bp.fill(xs, 8), bp.fill(ys, 8)
    out, px, py = [], None, None
    for t, x, y in zip(track.times, xs, ys):
        if t < start or (end is not None and t > end):
            continue
        if np.isnan(x) or np.isnan(y):
            if px is None:
                continue
            x, y = px, py                                  # lost for long: hold where he was last seen
        if px is not None:
            x, y = px + (x - px) * (1 - smooth), py + (y - py) * (1 - smooth)
        px, py = float(x), float(y)
        out.append([round(t - start, 3), round(px, 4), round(py, 4)])
    if len(out) < 2:
        raise EditError("he was not found in enough of the clip to follow")
    return out


def follow_label(path: list | None = None, text: str = "MICHAEL", sub: str = "", style: str = "tag",
                 accent: str = "#ffd400", color: str = "#ffffff", family: str = "montserrat", size: int = 54,
                 lift: float = 0.09, at: float = 0.0, duration: float = 4.0, width: int = 1080, height: int = 1920):
    """A label pinned to him that moves with him. `path` is [[t, x, y]] (shares of the frame, from
    `follow.anchor_path` or `stylebrain follow-label`); the label floats `lift` of the frame height above the
    point. style "tag": a name tag with `sub` under it on a thin line down to him; "bubble": a speech bubble
    whose tail points at him; "pixel": a pixel name plate. Pops in at `at`, fades in the last 0.25 s."""
    from .pagekit import EMBEDDED
    if style not in STYLES:
        raise EditError(f"the label style is one of {', '.join(STYLES)}")
    if not text.strip() or not 0 <= at < duration - 0.3 or not 0 <= lift <= 0.4:
        raise EditError("the label needs text, 0 <= at < duration - 0.3 and lift 0 to 0.4")
    if family not in EMBEDDED:
        raise EditError(f"family is an embedded font: {', '.join(EMBEDDED)}")
    if isinstance(path, str):                    # a saved path (.json from `stylebrain follow-label --path-out`)
        from pathlib import Path
        if not Path(path).exists():
            raise EditError(f"no path file at {path}")
        path = json.loads(Path(path).read_text())
    pts = path or [[0, 0.45, 0.42], [duration * 0.5, 0.55, 0.40], [duration, 0.48, 0.43]]
    try:
        pts = sorted([float(t), float(x), float(y)] for t, x, y in pts)
    except (TypeError, ValueError):
        raise EditError("path is [[t, x, y], ...] with x and y as shares of the frame") from None
    sw, sh, _ = _stage(width, height)
    right = (rail() - 0.02) if height > width else 0.96
    if style == "pixel":
        from .pixel import PRESS, _box_css, _faces, _pal
        p = _pal("#" + accent.lstrip("#")[:6] + "/dark") if accent.startswith("#") else _pal(accent)
        u = max(3.0, size / 9)
        css = (_faces() + _box_css(".lb", p, u) +
               f".lb{{position:absolute;padding:{u * 1.6:.0f}px {u * 2.2:.0f}px;font-family:{PRESS};"
               f"font-size:{size * 0.55:.0f}px;white-space:nowrap}}.lb small{{display:block;font-size:{size * 0.36:.0f}px;"
               f"margin-top:{u:.0f}px;color:{p['accent']}}}"
               f".ln{{position:absolute;width:{u * 1.2:.0f}px;background:{p['frame2']};"
               f"background-image:repeating-linear-gradient(transparent 0 {u * 1.5:.0f}px,{p['frame']} {u * 1.5:.0f}px {u * 3:.0f}px)}}"
               f".dt{{position:absolute;width:{u * 3:.0f}px;height:{u * 3:.0f}px;background:{p['accent']};"
               f"box-shadow:0 0 0 {u:.0f}px {p['frame']}}}")
        label = f"{escape(text.upper())}" + (f"<small>{escape(sub.upper())}</small>" if sub else "")
    else:
        fam = EMBEDDED[family][0]
        if style == "tag":
            css = (font_faces(family) +
                   f".lb{{position:absolute;padding:{size * 0.28:.0f}px {size * 0.5:.0f}px;border-radius:{size * 0.4:.0f}px;"
                   f"background:rgba(14,14,18,.72);border:2px solid {accent};font-family:'{fam}';font-weight:800;"
                   f"font-size:{size:.0f}px;color:{color};white-space:nowrap;line-height:1.05;box-shadow:0 8px 24px rgba(0,0,0,.35)}}"
                   f".lb small{{display:block;font-size:{size * 0.5:.0f}px;font-weight:600;color:{accent};margin-top:{size * 0.1:.0f}px}}"
                   f".ln{{position:absolute;width:3px;background:{accent};box-shadow:0 0 6px rgba(0,0,0,.5)}}"
                   f".dt{{position:absolute;width:{size * 0.32:.0f}px;height:{size * 0.32:.0f}px;border-radius:50%;"
                   f"background:{accent};box-shadow:0 0 0 {size * 0.12:.0f}px rgba(255,255,255,.35)}}")
        else:
            css = (font_faces(family) +
                   f".lb{{position:absolute;padding:{size * 0.35:.0f}px {size * 0.55:.0f}px;border-radius:{size * 0.6:.0f}px;"
                   f"background:#fff;font-family:'{fam}';font-weight:800;font-size:{size:.0f}px;color:#111;white-space:nowrap;"
                   f"line-height:1.05;box-shadow:0 8px 24px rgba(0,0,0,.3)}}.lb small{{display:block;font-size:{size * 0.5:.0f}px;"
                   f"font-weight:600;color:#555}}.ln{{position:absolute;width:0;height:0;border-left:{size * 0.32:.0f}px solid transparent;"
                   f"border-right:{size * 0.32:.0f}px solid transparent;border-top:{size * 0.55:.0f}px solid #fff}}.dt{{display:none}}")
        label = escape(text) + (f"<small>{escape(sub)}</small>" if sub else "")
    body = f"<div class='ln'></div><div class='dt'></div><div class='lb'>{label}</div>"
    js = (f"(()=>{{const P={json.dumps(pts)},A={at},D={duration},SW={sw:.1f},SH={sh:.1f},R={right * sw:.1f},LIFT={lift * sh:.1f},"
          f"BUB={'true' if style == 'bubble' else 'false'};"
          "const lb=document.querySelector('.lb'),ln=document.querySelector('.ln'),dt=document.querySelector('.dt');"
          "function at(k){if(k<=P[0][0])return P[0];for(let i=1;i<P.length;i++){if(k<=P[i][0]){const a=P[i-1],b=P[i],"
          "f=(k-a[0])/((b[0]-a[0])||1);return [k,a[1]+(b[1]-a[1])*f,a[2]+(b[2]-a[2])*f];}}return P[P.length-1];}"
          "window.seek=t=>{const k=t-A;const vis=k>=0&&t<=D;[lb,ln,dt].forEach(e=>e.style.visibility=vis?'visible':'hidden');"
          "if(!vis)return;const q=at(t),x=q[1]*SW,y=q[2]*SH;const w=lb.offsetWidth,h=lb.offsetHeight;"
          "let lx=Math.min(Math.max(x-w/2,SW*0.04),R-w),ly=Math.min(Math.max(y-LIFT-h,SH*0.07),SH*0.78-h);"
          "const p=Math.min(1,k/0.2),o=Math.min(p,Math.max(0,(D-t)/0.25));const s=0.6+0.4*(1-Math.pow(1-p,3))+0.08*Math.sin(Math.PI*p);"
          "lb.style.left=lx+'px';lb.style.top=ly+'px';lb.style.opacity=o;lb.style.transform=`scale(${s})`;"
          "lb.style.transformOrigin=`${x-lx}px 100%`;"
          "if(BUB){ln.style.left=(Math.min(Math.max(x,lx+30),lx+w-30)-ln.offsetWidth/2)+'px';ln.style.top=(ly+h-2)+'px';ln.style.opacity=o;}"
          "else{const top=ly+h,len=Math.max(0,y-top);ln.style.left=(x-1.5)+'px';ln.style.top=top+'px';ln.style.height=(len*p)+'px';"
          "ln.style.opacity=o;dt.style.left=(x-dt.offsetWidth/2)+'px';dt.style.top=(y-dt.offsetHeight/2)+'px';dt.style.opacity=o;}};"
          "window.seek(0);})();")
    return _page(body, css, width, height, js), float(duration)

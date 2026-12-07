"""The camcorder HUD (DM study 7 Dec, simon__saad's gym effects reel): a camera viewfinder laid over a clip, so
the footage reads as raw "shot on camera" tape: a blinking red REC dot, a running timecode, corner brackets,
a battery, a format tag (4K 60, a lens length) and an optional label for the effect or the moment. Our own
generic design: never a camera maker's name or model on screen.

It keeps out of the areas the apps cover: the top line sits below the status bar, the bottom line above the
caption and buttons (`top`, `bottom` are shares of the height).
"""

from __future__ import annotations

from html import escape

from .edl import EditError
from .pagekit import EMBEDDED, _page, _stage, font_faces

BRANDS = ("sony", "canon", "nikon", "panasonic", "lumix", "fuji", "fujifilm", "blackmagic", "arri", "gopro",
          "dji", "iphone", "zv-e", "a7s", "fx3", "fx30", "handycam")


def _timecode(start: str) -> float:
    parts = start.split(":")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise EditError("start_tc is HH:MM:SS, such as 00:12:04")
    h, m, s = (int(p) for p in parts)
    return h * 3600 + m * 60 + s


def camcorder(label: str = "", tag: str = "4K 60", lens: str = "24mm", start_tc: str = "00:00:00",
              colour: str = "#ffffff", family: str = "spacemono", top: float = 0.09, bottom: float = 0.74,
              side: float = 0.06, blink: float = 1.0, battery: int = 3, grain: bool = False, duration: float = 4.0,
              width: int = 1080, height: int = 1920):
    """A camcorder viewfinder over the whole clip: REC with its dot blinking every `blink` seconds and a
    timecode running from `start_tc` along the top, `tag` and `lens` with a `battery` (0 to 4 bars) along the
    bottom, corner brackets between them, and `label` (the effect's or the moment's name) bottom left. `top` and
    `bottom` are where the two lines sit (shares of the height; the defaults keep clear of the apps' status bar,
    caption and buttons on a vertical frame). `grain` adds faint scan lines."""
    if family not in EMBEDDED:
        raise EditError(f"family is an embedded font: {', '.join(EMBEDDED)}")
    if not 0.02 <= top < bottom <= 0.95 or not 0.02 <= side <= 0.2:
        raise EditError("top 0.02 to bottom, bottom up to 0.95 and side 0.02 to 0.2 of the frame")
    if not 0 <= battery <= 4 or not 0.2 <= blink <= 3:
        raise EditError("battery is 0 to 4 bars and blink 0.2 to 3 s")
    words = f" {label} {tag} {lens} ".lower()
    if any(b in words for b in BRANDS):
        raise EditError("no camera maker's name or model on screen: use a generic tag such as '4K 60'")
    t0 = _timecode(start_tc)
    sw, sh, _ = _stage(width, height)
    u = min(sw, sh) / 1080
    fam = EMBEDDED[family][0]
    x0, x1, y0, y1 = side * sw, (1 - side) * sw, top * sh, bottom * sh
    arm, th = 70 * u, 5 * u
    corners = "".join(
        f"<div class='c' style='left:{x - (arm if r else 0):.0f}px;top:{y - (arm if b else 0):.0f}px;"
        f"border-{'right' if r else 'left'}:{th:.0f}px solid {colour};border-{'bottom' if b else 'top'}:{th:.0f}px solid {colour}'></div>"
        for x, r in ((x0, False), (x1, True)) for y, b in ((y0, False), (y1, True)))
    bars = "".join(f"<i style='opacity:{1 if k < battery else .25}'></i>" for k in range(4))
    pad = 24 * u
    body = (corners +
            f"<div class='row' style='top:{y0 + pad:.0f}px'><span><b class='dot'></b>REC</span>"
            f"<span class='tc'>00:00:00:00</span></div>"
            f"<div class='row' style='top:{y1 - pad - 40 * u:.0f}px'><span>{escape(tag)}"
            + (f" &nbsp;{escape(lens)}" if lens else "") +
            f"</span><span class='bat'>{bars}</span></div>"
            + (f"<div class='lab' style='top:{y1 - pad - 110 * u:.0f}px'>{escape(label)}</div>" if label else "")
            + "<div class='mid'></div>" + ("<div class='scan'></div>" if grain else ""))
    css = (font_faces(family) +
           f".c{{position:absolute;width:{arm:.0f}px;height:{arm:.0f}px;box-sizing:border-box;"
           f"filter:drop-shadow(0 0 {3 * u:.0f}px rgba(0,0,0,.6))}}"
           f".row{{position:absolute;left:{x0 + pad:.0f}px;width:{x1 - x0 - 2 * pad:.0f}px;display:flex;"
           f"justify-content:space-between;align-items:center;font-family:'{fam}';font-size:{36 * u:.0f}px;"
           f"font-weight:700;color:{colour};letter-spacing:.06em;text-shadow:0 0 {6 * u:.0f}px rgba(0,0,0,.7)}}"
           f".dot{{display:inline-block;width:{24 * u:.0f}px;height:{24 * u:.0f}px;border-radius:50%;background:#ff2a2a;"
           f"margin-right:{14 * u:.0f}px;vertical-align:middle;box-shadow:0 0 {10 * u:.0f}px #ff2a2a}}"
           f".tc{{font-variant-numeric:tabular-nums}}"
           f".bat{{display:inline-flex;gap:{4 * u:.0f}px;padding:{5 * u:.0f}px;border:{3 * u:.0f}px solid {colour};"
           f"border-radius:{5 * u:.0f}px}}.bat i{{display:block;width:{11 * u:.0f}px;height:{20 * u:.0f}px;background:{colour}}}"
           f".lab{{position:absolute;left:{x0 + pad:.0f}px;font-family:'{fam}';font-size:{44 * u:.0f}px;font-weight:700;"
           f"color:{colour};letter-spacing:.08em;text-transform:uppercase;text-shadow:0 0 {6 * u:.0f}px rgba(0,0,0,.7)}}"
           f".mid{{position:absolute;left:{sw / 2 - 22 * u:.0f}px;top:{(y0 + y1) / 2 - 22 * u:.0f}px;width:{44 * u:.0f}px;"
           f"height:{44 * u:.0f}px;background:linear-gradient({colour},{colour}) center/100% {3 * u:.0f}px no-repeat,"
           f"linear-gradient({colour},{colour}) center/{3 * u:.0f}px 100% no-repeat;opacity:.75}}"
           f".scan{{position:absolute;inset:0;background:repeating-linear-gradient(0deg,rgba(0,0,0,.10) 0 {2 * u:.1f}px,"
           f"transparent {2 * u:.1f}px {6 * u:.1f}px)}}")
    js = (f"(()=>{{const d=document.querySelector('.dot'),tc=document.querySelector('.tc'),T0={t0},B={blink};"
          "const p=n=>String(n).padStart(2,'0');"
          "window.seek=t=>{d.style.opacity=(t%B)<B/2?1:0;const s=T0+Math.floor(t),f=Math.floor((t%1)*30);"
          "tc.textContent=`${p(Math.floor(s/3600))}:${p(Math.floor(s/60)%60)}:${p(s%60)}:${p(f)}`;};"
          "window.seek(0);})();")
    return _page(body, css, width, height, js), float(duration)

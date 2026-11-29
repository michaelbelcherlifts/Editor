"""The day-counter series header ("day 92 of posting memes to my songs until one goes viral"): the line
at the top of every post in a series, with the day number ticking up from yesterday's as it appears, so
viewers who saw the last one feel the count move. It is what makes a series a series (trend report
29 Nov 2026: crumleymemes, 1.3M likes and 325K shares on day 92).

Styles: "meme" (black text on a white band across the top, the classic meme caption), "native" (white
text with a thin black edge, like the app's own text tool), "pixel" (the house look's text box).
"""

from __future__ import annotations

from html import escape

from .edl import EditError
from .pagekit import _page, _stage, font_faces
from .placement import rail

STYLES = ("meme", "native", "pixel")


def series_header(day: int = 53, text: str = "day {n} of benching until I hit 405", style: str = "meme",
                  tick: bool = True, size: int = 58, family: str = "inter", accent: str = "#e0322d",
                  y: float = 0.11, duration: float = 3.0, width: int = 1080, height: int = 1920):
    """The series line at the top of a post. `text` holds {n} where the day number goes; with `tick` the
    number rolls up from day - 1 as it appears, and is drawn in `accent`. style "meme", "native" or "pixel"."""
    from .pagekit import EMBEDDED
    if style not in STYLES:
        raise EditError(f"the series style is one of {', '.join(STYLES)}")
    if "{n}" not in text:
        raise EditError("the series text needs {n} where the day number goes, such as 'day {n} of ...'")
    if day < 1:
        raise EditError("the day is 1 or more")
    if family not in EMBEDDED:
        raise EditError(f"family is an embedded font: {', '.join(EMBEDDED)}")
    sw, sh, _ = _stage(width, height)
    left = sw * 0.05
    reach = (rail() - 0.01) * sw if height > width else sw * 0.95
    before, after = (escape(p) for p in text.split("{n}", 1))
    prev = max(0, day - 1) if tick else day
    num = (f"<span class='n'><span class='roll'><i>{prev}</i><i>{day}</i></span></span>" if tick
           else f"<span class='n'><i>{day}</i></span>")
    line = f"<div class='hd'><span class='tx'>{before}{num}{after}</span></div>"
    if style == "pixel":
        from .pixel import PRESS, _box_css, _faces, _pal
        p = _pal("#" + accent.lstrip("#")[:6] + "/dark") if accent.startswith("#") else _pal(accent)
        u = max(3.0, size / 12)
        css = (_faces() + _box_css(".tx", p, u) +
               f".hd{{position:absolute;left:{left:.0f}px;width:{reach - left:.0f}px;top:{y * sh:.0f}px;text-align:center}}"
               f".tx{{display:inline-block;padding:{u * 2:.0f}px {u * 3:.0f}px;font-family:{PRESS};font-size:{size * 0.55:.0f}px;"
               f"line-height:1.5}}.n{{color:{p['accent']}}}")
    else:
        fam = EMBEDDED[family][0]
        if style == "meme":
            look = (f".hd{{left:0;width:{sw:.0f}px;background:#fff;padding:{size * 0.32:.0f}px {sw * 0.05:.0f}px}}"
                    f".tx{{color:#111}}")
        else:
            look = (f".tx{{color:#fff;-webkit-text-stroke:{max(2, size // 18)}px #000;paint-order:stroke fill;"
                    "text-shadow:0 3px 10px rgba(0,0,0,.35)}")
        css = (font_faces(family) +
               f".hd{{position:absolute;left:{left:.0f}px;width:{reach - left:.0f}px;top:{y * sh:.0f}px;text-align:center;"
               f"box-sizing:border-box}}.tx{{font-family:'{fam}';font-weight:800;font-size:{size}px;line-height:1.18}}"
               f".n{{color:{accent}}}" + look)
    css += (".n{display:inline-block;height:1.18em;overflow:hidden;vertical-align:bottom}"
            ".n i{display:block;font-style:normal;height:1.18em}.roll{display:block}")
    js = ("(()=>{const hd=document.querySelector('.hd'),r=document.querySelector('.roll');"
          f"const D={duration};window.seek=t=>{{hd.style.opacity=Math.min(1,t/0.15,(D-t)/0.25);"
          "if(r){const p=Math.max(0,Math.min(1,(t-0.35)/0.35)),e=1-Math.pow(1-p,3);"
          "r.style.transform=`translateY(${-50*e}%)`;}};window.seek(0);})();")
    return _page(line, css, width, height, js), float(duration)

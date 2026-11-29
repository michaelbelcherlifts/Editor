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


def digit_roll(frm: str = "2025", to: str = "2026", above: str = "", below: str = "", size: int = 260,
               family: str = "anton", color: str = "#ffffff", accent: str = "", spins: int = 0, at: float = 0.6,
               roll: float = 0.8, stagger: float = 0.12, y: float = 0.4, duration: float = 3.0,
               width: int = 1080, height: int = 1920):
    """An odometer: each digit (or letter) that changes from `frm` to `to` rolls upward inside its own
    masked column, the others stay still (axisrunn's 2025 to 2026 year roll, 249K likes; burner report
    29 Nov). Digits roll through the numbers between, plus `spins` whole turns; columns start `stagger`
    seconds apart from the right. `above` and `below` are small lines; `accent` colours the changed
    characters. For a PR (585 to 600), a year, a day count or a bodyweight."""
    from .pagekit import EMBEDDED
    a, b = str(frm), str(to)
    if not a or not b or len(a) > 12 or len(b) > 12:
        raise EditError("digit_roll needs a from and a to of 1 to 12 characters")
    if family not in EMBEDDED:
        raise EditError(f"family is an embedded font: {', '.join(EMBEDDED)}")
    if not 0 <= spins <= 5 or roll <= 0 or at < 0:
        raise EditError("digit_roll needs spins 0 to 5 and a positive roll time")
    n = max(len(a), len(b))
    a, b = a.rjust(n), b.rjust(n)
    sw, sh, _ = _stage(width, height)
    fam = EMBEDDED[family][0]
    cols, plan, k = [], [], 0
    for i in range(n - 1, -1, -1):           # right to left, so the last digit moves first
        p, q = a[i], b[i]
        if p == q:
            cols.append((i, f"<span class='c'><i>{escape(q) if q != ' ' else '&nbsp;'}</i></span>"))
            continue
        if p.isdigit() and q.isdigit():
            steps = (int(q) - int(p)) % 10 + 10 * spins
            seq = [str((int(p) + s) % 10) for s in range(steps + 1)]
        else:
            seq = [p, q]
        cells = "".join(f"<i>{escape(c) if c != ' ' else '&nbsp;'}</i>" for c in seq)
        cols.append((i, f"<span class='c ch'><span class='r' data-k='{len(seq) - 1}' data-t='{at + k * stagger:.3f}'>"
                        f"{cells}</span></span>"))
        k += 1
    cols.sort()
    row = "".join(c for _, c in cols)
    small = size * 0.22
    parts = ((f"<div class='sm'>{escape(above)}</div>" if above else "") + f"<div class='num'>{row}</div>" +
             (f"<div class='sm'>{escape(below)}</div>" if below else ""))
    css = (font_faces(family) +
           f".wrap{{position:absolute;left:0;width:{sw:.0f}px;top:{y * sh:.0f}px;transform:translateY(-50%);text-align:center;"
           f"font-family:'{fam}';color:{color};text-shadow:0 6px 24px rgba(0,0,0,.45)}}"
           f".num{{font-size:{size}px;line-height:1;white-space:nowrap}}"
           f".sm{{font-size:{small:.0f}px;font-weight:700;letter-spacing:.06em;margin:{small * 0.3:.0f}px 0}}"
           ".c{display:inline-block;height:1.2em;line-height:1.2em;overflow:hidden;vertical-align:top}"
           ".c i{display:block;font-style:normal;height:1.2em}.r{display:block}"
           + (f".ch{{color:{accent}}}" if accent else ""))
    js = (f"(()=>{{const w=document.querySelector('.wrap'),rs=[...document.querySelectorAll('.r')],R={roll},D={duration};"
          "window.seek=t=>{w.style.opacity=Math.min(1,t/0.2,(D-t)/0.25);"
          "rs.forEach(r=>{const p=Math.max(0,Math.min(1,(t-r.dataset.t)/R)),e=p<1?1-Math.pow(1-p,3):1;"
          "r.style.transform=`translateY(${-1.2*e*r.dataset.k}em)`;});};window.seek(0);})();")
    return _page(f"<div class='wrap'>{parts}</div>", css, width, height, js), float(duration)

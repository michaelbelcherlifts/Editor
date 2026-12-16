"""The stats card (burner report 29 Nov s3: Hybrid TG's 50-mile finish with his run stats laid over the
finish-line clip, 209K views): a fitness-app style activity card over the last lift or the walk-off, with a
title line, a small line (meet, date, weight class) and rows of stats that count up as the card lands.
For a meet result (squat, bench, deadlift, total, DOTS, placing), a PR session or a run. Our own design:
no app's name or logo.
"""

from __future__ import annotations

import re
from html import escape

from .edl import EditError
from .pagekit import _page, _stage, font_faces

STYLES = {   # card fill, text, small text, rule line
    "glass": ("rgba(18,18,22,.62)", "#ffffff", "rgba(255,255,255,.66)", "rgba(255,255,255,.16)"),
    "dark": ("#111114", "#ffffff", "#9a9aa3", "#26262c"),
    "light": ("#ffffff", "#141416", "#6b6b73", "#e7e7ea"),
}
_NUM = re.compile(r"^([^\d\-]*)(-?\d[\d,]*(?:\.\d+)?)(.*)$")


def parse_stats(stats) -> list[tuple[str, str]]:
    """'Squat=272.5 kg;Bench=180 kg' (or a list of pairs) as [(label, value)]."""
    if isinstance(stats, str):
        rows = [p.split("=", 1) for p in stats.split(";") if p.strip()]
    else:
        rows = [list(p) for p in stats]
    if not rows or any(len(r) != 2 or not r[0].strip() for r in rows):
        raise EditError("stats are label=value pairs split by ';', such as 'Squat=272.5 kg;Total=762.5 kg'")
    if len(rows) > 8:
        raise EditError("a stats card holds at most 8 stats")
    return [(a.strip(), b.strip()) for a, b in rows]


def _value(v: str) -> str:
    """The value as HTML: its number in a span the page counts up (decimals and thousands commas kept)."""
    m = _NUM.match(v)
    if not m:
        return escape(v)
    pre, num, post = m.groups()
    dec = len(num.split(".")[1]) if "." in num else 0
    comma = "1" if "," in num else "0"
    return (f"{escape(pre)}<span class='n' data-v='{num.replace(',', '')}' data-d='{dec}' data-c='{comma}'>"
            f"{escape(num)}</span><small>{escape(post)}</small>")


def stats_card(title: str = "Meet day", sub: str = "", stats="Squat=272.5 kg;Bench=180 kg;Deadlift=310 kg;Total=762.5 kg",
               highlight: str = "", style: str = "glass", accent: str = "#ff5a1f", family: str = "inter",
               columns: int = 2, at: float = 0.3, count: float = 0.9, y: float = 0.78, duration: float = 4.0,
               width: int = 1080, height: int = 1920):
    """A stats card that slides up at `at` seconds, its rows landing one after another and each number
    counting up over `count` seconds. `stats` is 'label=value;...' (up to 8); `highlight` names the stat
    drawn big across the bottom in `accent` (such as Total or DOTS). style glass, dark or light; `y` is
    where the card's bottom edge sits, as a share of the height (0.78 keeps it above the apps' caption
    and buttons; the card grows upward with more stats)."""
    from .pagekit import EMBEDDED
    if style not in STYLES:
        raise EditError(f"the stats card style is one of {', '.join(STYLES)}")
    if family not in EMBEDDED:
        raise EditError(f"family is an embedded font: {', '.join(EMBEDDED)}")
    if not 0.3 <= y <= 0.95:
        raise EditError("y (the card's bottom edge) is 0.3 to 0.95 of the height")
    if columns not in (1, 2, 3):
        raise EditError("a stats card has 1, 2 or 3 columns")
    rows = parse_stats(stats)
    big = next((r for r in rows if highlight and r[0].lower() == highlight.lower()), None)
    if highlight and not big:
        raise EditError(f"the highlight {highlight} is not one of the stats")
    small = [r for r in rows if r is not big]
    fill, ink, dim, rule = STYLES[style]
    sw, sh, _ = _stage(width, height)
    cw = sw * 0.86
    fam = EMBEDDED[family][0]
    u = cw / 900                                  # sizes are set for a 900 px wide card
    cells = "".join(f"<div class='s' data-i='{k}'><div class='l'>{escape(a)}</div><div class='v'>{_value(b)}</div></div>"
                    for k, (a, b) in enumerate(small))
    hero = (f"<div class='s hero' data-i='{len(small)}'><div class='l'>{escape(big[0])}</div>"
            f"<div class='v'>{_value(big[1])}</div></div>" if big else "")
    body = (f"<div class='card'><div class='hd'><div class='t'>{escape(title)}</div>"
            + (f"<div class='sub'>{escape(sub)}</div>" if sub else "") +
            f"</div><div class='grid'>{cells}</div>{hero}</div>")
    css = (font_faces(family) +
           f".card{{position:absolute;left:{(sw - cw) / 2:.0f}px;width:{cw:.0f}px;bottom:{(1 - y) * sh:.0f}px;box-sizing:border-box;"
           f"padding:{44 * u:.0f}px {48 * u:.0f}px;border-radius:{36 * u:.0f}px;background:{fill};color:{ink};"
           f"font-family:'{fam}';backdrop-filter:blur(18px);box-shadow:0 {18 * u:.0f}px {60 * u:.0f}px rgba(0,0,0,.35);"
           f"border-top:{6 * u:.0f}px solid {accent}}}"
           f".t{{font-size:{54 * u:.0f}px;font-weight:800;line-height:1.1}}"
           f".sub{{font-size:{30 * u:.0f}px;color:{dim};margin-top:{8 * u:.0f}px;font-weight:600}}"
           f".grid{{display:grid;grid-template-columns:repeat({columns},1fr);gap:{30 * u:.0f}px {36 * u:.0f}px;"
           f"margin-top:{34 * u:.0f}px;padding-top:{30 * u:.0f}px;border-top:{2 * u:.0f}px solid {rule}}}"
           f".l{{font-size:{27 * u:.0f}px;color:{dim};font-weight:600;letter-spacing:.02em}}"
           f".v{{font-size:{62 * u:.0f}px;font-weight:800;line-height:1.1;margin-top:{4 * u:.0f}px;white-space:nowrap}}"
           f".v small{{font-size:.5em;font-weight:700;color:{dim};margin-left:.15em}}"
           f".hero{{margin-top:{34 * u:.0f}px;padding-top:{28 * u:.0f}px;border-top:{2 * u:.0f}px solid {rule}}}"
           f".hero .v{{font-size:{120 * u:.0f}px;color:{accent}}}.n{{font-variant-numeric:tabular-nums}}")
    js = (f"(()=>{{const c=document.querySelector('.card'),ss=[...document.querySelectorAll('.s')],"
          f"A={at},C={count},D={duration},G=0.12;"
          "const fmt=(x,d,k)=>{let s=x.toFixed(d);if(k==='1'){const p=s.split('.');p[0]=p[0].replace(/\\B(?=(\\d{3})+(?!\\d))/g,',');s=p.join('.');}return s;};"
          "window.seek=t=>{const p=Math.max(0,Math.min(1,(t-A)/0.45)),e=1-Math.pow(1-p,3);"
          "c.style.opacity=Math.min(e,(D-t)/0.3);c.style.transform=`translateY(${(1-e)*120}px)`;"
          "ss.forEach(s=>{const t0=A+0.25+s.dataset.i*G,q=Math.max(0,Math.min(1,(t-t0)/0.3)),eq=1-Math.pow(1-q,3);"
          "s.style.opacity=eq;s.style.transform=`translateY(${(1-eq)*24}px)`;"
          "s.querySelectorAll('.n').forEach(n=>{const r=Math.max(0,Math.min(1,(t-t0)/C)),er=1-Math.pow(1-r,3);"
          "n.textContent=fmt(parseFloat(n.dataset.v)*er,+n.dataset.d,n.dataset.c);});});};window.seek(0);})();")
    return _page(body, css, width, height, js), float(duration)

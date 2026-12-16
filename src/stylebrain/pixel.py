"""The house look (from 2026-11-28): a retro handheld RPG, drawn by us in pixels.

Everything here is our own pixel art and layout in the spirit of 2000s handheld
monster-catching RPGs. No game's name, logo or ripped sprites. Text uses Pixelify
Sans and Press Start 2P (both SIL OFL, bundled in `fonts/`).

- pixel_dialogue: the bottom text box; text types on letter by letter, page by page,
  with the blinking arrow when a page is done.
- pixel_hud: a battle status box (name, level, HP bar that drains, EXP bar).
- pixel_levelup: "grew to Lv. N!" with the stat window counting up.
- pixel_menu: a command menu (FIGHT / BAG / ...) with the arrow cursor moving.
- pixel_banner: the location sign that drops in at the top-left (chapter titles).
- pixel_emote: the "!" (or ?, ..., heart, anger) bubble over someone's head.
- pixel_sprite: our own sprites (capture ball, sparkle, star, heart, dumbbell).
- pixel_movecard, pixel_checklist, pixel_counter, pixel_bag: the explainers in the house look
  (a lift as a move card, a ticked checklist, a rep tally, macros or an end card as an item bag).
- pixel_talk: two-person dialogue as speech bubbles on each speaker's side.
- pixel_nametag, pixel_progress: a name tag and a series progress bar ("WEEK 3/12").
- pixel_next, pixel_weather: the next-episode end card, and pixel rain or snow for a low point.
- pixel_clock: a time-of-day card ("4:30 AM / THE GYM") with a sun or moon.
- pixel_compare, pixel_timer, pixel_map, pixel_episode: me-against-them bars, a rest countdown,
  a route map with our sprite walking to the next stop, and the series opener ("EP. 7") on frame 1.
- pixel_trainer_card, pixel_badge: a profile card for intros and a badge award for milestones.
- pixel_transition: battle-style screen transitions (flashes, sliding bars, closing grid,
  spinning ball, slash band with VS, swirl), covering the frame at the middle (the cut).

Palettes are named (`PALETTES`); every template takes `palette`.
"""

from __future__ import annotations

import json
import math
import re
from html import escape

from .edl import EditError
from .pagekit import _page, _stage, font_faces
from .music import slider_levels
from .placement import dialogue_y, rail

PIXEL = "'Pixelify Sans','Press Start 2P',monospace"
PRESS = "'Press Start 2P','Pixelify Sans',monospace"

# name: frame (border), frame2 (inner border), fill, text, shadow, accent, dark
PALETTES = {
    "fire": dict(frame="#d84838", frame2="#f8b070", fill="#f8f8f8", text="#404048", shadow="#d0d0c8",
                 accent="#e83828", dark="#202028"),
    "leaf": dict(frame="#389848", frame2="#a8e070", fill="#f8f8f8", text="#404048", shadow="#d0d0c8",
                 accent="#38a050", dark="#182818"),
    "sea": dict(frame="#3870b8", frame2="#90c8f0", fill="#f8f8f8", text="#404048", shadow="#d0d0c8",
                accent="#3080e0", dark="#102038"),
    "emerald": dict(frame="#208870", frame2="#78d8b0", fill="#f8f8f0", text="#383838", shadow="#d8d0b8",
                    accent="#18a078", dark="#103028"),
    "classic": dict(frame="#283848", frame2="#88a0b8", fill="#f8f8f8", text="#303030", shadow="#c8c8c8",
                    accent="#4878c8", dark="#101820"),
    "dmg": dict(frame="#0f380f", frame2="#306230", fill="#9bbc0f", text="#0f380f", shadow="#8bac0f",
                accent="#306230", dark="#0f380f"),
    "night": dict(frame="#5848a0", frame2="#b0a0f0", fill="#202038", text="#f0f0f8", shadow="#484870",
                  accent="#f8d030", dark="#101020"),
}
HP_COLOURS = ("#58d080", "#f8c030", "#f05838")   # high, middle, low


_HEX = re.compile(r"^#[0-9a-fA-F]{6}(/dark)?$")


def _mix(hex_: str, other: str, k: float) -> str:
    a = [int(hex_[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * k) for x, y in zip(a, b))


def palette_from(accent: str, dark: bool = False) -> dict:
    """A full box palette from one colour (a video's own accent, e.g. from ref-palette): the frame is
    the colour, the inner frame a lighter tint, the fill white (or deep navy with dark=True)."""
    if not _HEX.match(accent.split("/")[0]):
        raise EditError("a palette colour is #rrggbb")
    accent = accent.split("/")[0].lower()
    if dark:
        return dict(frame=accent, frame2=_mix(accent, "#ffffff", 0.45), fill=_mix(accent, "#101018", 0.82),
                    text="#f0f0f8", shadow=_mix(accent, "#000000", 0.6), accent=_mix(accent, "#ffffff", 0.3),
                    dark=_mix(accent, "#000000", 0.75))
    return dict(frame=_mix(accent, "#000000", 0.1), frame2=_mix(accent, "#ffffff", 0.5), fill="#f8f8f8",
                text="#404048", shadow="#d0d0c8", accent=accent, dark=_mix(accent, "#000000", 0.75))


def _pal(palette: str) -> dict:
    """A named palette, or any colour as "#rrggbb" (light fill) or "#rrggbb/dark" (dark fill)."""
    if palette in PALETTES:
        return PALETTES[palette]
    if isinstance(palette, str) and _HEX.match(palette):
        return palette_from(palette, palette.endswith("/dark"))
    raise EditError(f"palette is one of {', '.join(PALETTES)}, or a colour as #rrggbb or #rrggbb/dark")


def _faces() -> str:
    return font_faces("pixel", "pressstart")


def _box_css(sel: str, p: dict, u: float) -> str:
    """A pixel box: square corners notched by one pixel, a double frame, flat fill."""
    return (f"{sel}{{background:{p['fill']};border:{u:.1f}px solid {p['frame2']};"
            f"box-shadow:0 0 0 {u:.1f}px {p['frame']},0 {u:.1f}px 0 {u:.1f}px {p['frame']},"
            f"0 -{u:.1f}px 0 {u:.1f}px {p['frame']},{u:.1f}px 0 0 {u:.1f}px {p['frame']},"
            f"-{u:.1f}px 0 0 {u:.1f}px {p['frame']},0 {3 * u:.1f}px 0 {u:.1f}px rgba(0,0,0,.25);"
            f"border-radius:{u:.1f}px;color:{p['text']};text-shadow:{u * 0.6:.1f}px {u * 0.6:.1f}px 0 {p['shadow']}}}")


_TYPE_JS = """
const PAGES=__PAGES__;const box=document.getElementById('tx'),arr=document.getElementById('ar');
window.seek=t=>{let cur=null;for(const p of PAGES){if(t>=p.start)cur=p;}
 if(!cur){box.textContent='';arr.style.visibility='hidden';return;}
 const n=Math.min(cur.text.length,Math.floor((t-cur.start)*cur.cps));
 box.textContent=cur.text.slice(0,n);
 const done=n>=cur.text.length;arr.style.visibility=done&&cur.arrow&&(Math.floor(t*3)%2===0)?'visible':'hidden';};
window.seek(0);
"""


def pixel_dialogue(text: str | list[str], speaker: str = "", palette: str = "fire", cps: float = 30.0,
                   hold: float = 1.0, size: int = 66, y: float | None = None, at: float = 0.2, arrow: bool = True,
                   instant: bool = False, width: int = 1080, height: int = 1920):
    """The RPG text box at the bottom: text types on letter by letter, page after page, and the
    arrow blinks when a page is done. text is a string (pages split on a blank line or " | ")
    or a list of pages. speaker adds a name tab. cps is letters per second. instant puts the box
    and the whole first page on the very first frame (a hook has to read on frame 1); later pages type.
    y is the box's centre; by default 0.705 on a vertical frame (the dialogue slot, clear of every
    app's name and caption line, docs/techniques/placement.md) and 0.80 on a landscape one.
    """
    if y is None:
        y = dialogue_y(width, height)
    pages = text if isinstance(text, list) else [t for t in str(text).replace(" | ", "\n\n").split("\n\n")]
    pages = [p.strip() for p in pages if p.strip()]
    if not pages:
        raise EditError("pixel_dialogue needs text")
    if cps <= 0:
        raise EditError("cps (letters per second) must be above 0")
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    u = max(3.0, size / 9)
    plan, t = [], 0.0 if instant else at
    for n, page in enumerate(pages):
        whole = instant and n == 0
        plan.append({"text": page, "start": round(-len(page) / cps - 0.1 if whole else t, 3), "cps": cps, "arrow": arrow})
        t += (0 if whole else len(page) / cps) + hold
    duration = t + 0.2
    # On a vertical frame the box stops short of the like and share buttons on the right (placement.rail).
    left_x, box_w = (sw * 0.05, sw * (rail() - 0.06)) if height > width else (sw * 0.04, sw * 0.92)
    lines_h = size * 1.35 * 2 + 4 * u
    name = (f"<div class='nm'>{escape(speaker)}</div>" if speaker else "")
    fade = "" if instant else "animation:bi .12s steps(2) both"
    css = (_faces() + _box_css(".bx", p, u) + _box_css(".nm", p, u * 0.8) +
           f".bx{{position:absolute;left:{left_x:.0f}px;width:{box_w:.0f}px;top:{y * 100:.1f}%;"
           f"height:{lines_h:.0f}px;transform:translateY(-50%);box-sizing:border-box;padding:{2.2 * u:.0f}px {3 * u:.0f}px;"
           f"font-family:{PIXEL};font-size:{size}px;line-height:1.35;font-weight:500;"
           + fade + "}"
           f".nm{{position:absolute;left:{left_x + 2 * u:.0f}px;top:calc({y * 100:.1f}% - {lines_h / 2 + size * 1.25 + 3 * u:.0f}px);"
           f"padding:{u:.0f}px {2.5 * u:.0f}px;font-family:{PIXEL};font-size:{size * 0.8:.0f}px;font-weight:700;"
           + fade + "}"
           f"#tx{{white-space:pre-wrap}}#ar{{position:absolute;right:{3 * u:.0f}px;bottom:{1.6 * u:.0f}px;"
           f"color:{p['accent']};font-family:{PRESS};font-size:{size * 0.55:.0f}px;text-shadow:none}}"
           "@keyframes bi{from{opacity:0}to{opacity:1}}")
    body = f"{name}<div class='bx'><span id='tx'></span><span id='ar'>&#9660;</span></div>"
    js = _TYPE_JS.replace("__PAGES__", json.dumps(plan))
    return _page(body, css, width, height, js), round(duration, 3)


def _hp_colour(frac: float) -> str:
    return HP_COLOURS[0] if frac > 0.5 else HP_COLOURS[1] if frac > 0.2 else HP_COLOURS[2]


def pixel_hud(name: str, level: int = 50, hp_from: float = 100, hp_to: float = 100, max_hp: float = 100,
              side: str = "enemy", exp: float | None = None, drain_at: float = 0.6, drain: float = 0.9,
              duration: float = 3.0, palette: str = "fire", size: int = 56, show_numbers: bool | None = None,
              family: str = "pixel", width: int = 1080, height: int = 1920):
    """A battle status box: name, level, an HP bar that drains (or fills) from hp_from to hp_to
    at drain_at over `drain` seconds, colour stepping green, yellow, red. side enemy sits top-left;
    side player sits lower right and shows HP numbers and an EXP bar (exp 0 to 1). Under a fifth
    of its HP the bar blinks, as an old handheld does when you are nearly out.
    """
    if side not in ("enemy", "player"):
        raise EditError("side is enemy or player")
    if family not in ("pixel", "press"):
        raise EditError("family is pixel or press (Press Start 2P: big Pixelify reads 5 as S)")
    face = PRESS if family == "press" else PIXEL
    if max_hp <= 0 or not (0 <= hp_from <= max_hp and 0 <= hp_to <= max_hp):
        raise EditError("hp_from and hp_to are between 0 and max_hp")
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    u = max(3.0, size / 8)
    nums = side == "player" if show_numbers is None else show_numbers
    w = sw * 0.72
    # The player box sits lower right; on a vertical frame it keeps its right edge left of the buttons.
    right = sw * (1 - rail() + 0.01) if height > width else sw * 0.05
    if side == "player":
        w = min(w, sw - right - sw * 0.05)
    pos = (f"left:{sw * 0.05:.0f}px;top:{sh * 0.12:.0f}px" if side == "enemy"
           else f"right:{right:.0f}px;top:{sh * 0.56:.0f}px")
    css = (_faces() + _box_css(".hd", p, u) +
           f".hd{{position:absolute;{pos};width:{w:.0f}px;box-sizing:border-box;padding:{1.8 * u:.0f}px {2.6 * u:.0f}px;"
           f"font-family:{face};font-size:{size if family == 'pixel' else size * 0.7:.0f}px;font-weight:700;animation:sl .35s steps(6) both}}"
           f"@keyframes sl{{from{{transform:translateX({'-' if side == 'enemy' else ''}120%)}}to{{transform:none}}}}"
           ".row{display:flex;justify-content:space-between;align-items:baseline}"
           f".lv{{font-size:{size * 0.85:.0f}px}}"
           f".hp{{display:flex;align-items:center;gap:{u:.0f}px;margin-top:{u:.0f}px}}"
           f".tag{{font-family:{PRESS};font-size:{size * 0.42:.0f}px;color:#f8d030;background:{p['dark']};"
           f"padding:{u * 0.5:.0f}px {u:.0f}px;text-shadow:none}}"
           f".tr{{flex:1;height:{2.2 * u:.0f}px;background:#506058;border:{u * 0.7:.1f}px solid {p['dark']};position:relative}}"
           f"#bar{{position:absolute;left:0;top:0;bottom:0;background:{HP_COLOURS[0]}}}"
           f".num{{text-align:right;font-size:{size * 0.8:.0f}px;margin-top:{u * 0.4:.0f}px}}"
           f".ex{{height:{1.2 * u:.0f}px;background:#405048;margin-top:{u:.0f}px;position:relative}}"
           f".ex i{{position:absolute;left:0;top:0;bottom:0;background:#48a8f8;width:{(exp or 0) * 100:.1f}%}}")
    num = "<div class='num' id='nm'></div>" if nums else ""
    ex = "<div class='ex'><i></i></div>" if (side == "player" and exp is not None) else ""
    body = (f"<div class='hd'><div class='row'><span>{escape(name.upper())}</span><span class='lv'>Lv{int(level)}</span></div>"
            f"<div class='hp'><span class='tag'>HP</span><div class='tr'><div id='bar'></div></div></div>{num}{ex}</div>")
    js = (f"const A={hp_from},B={hp_to},M={max_hp},T0={drain_at},D={max(drain, 0.01)},C={json.dumps(HP_COLOURS)};"
          "const bar=document.getElementById('bar'),nm=document.getElementById('nm');"
          "window.seek=t=>{const k=Math.min(Math.max((t-T0)/D,0),1);const hp=A+(B-A)*k;const f=hp/M;"
          "bar.style.width=(f*100)+'%';bar.style.background=f>.5?C[0]:f>.2?C[1]:C[2];"
          "bar.style.visibility=(f<=.2&&f>0&&Math.floor(t*4)%2===1)?'hidden':'visible';"
          "if(nm)nm.textContent=Math.round(hp)+'/'+Math.round(M);};window.seek(0);")
    return _page(body, css, width, height, js), float(max(duration, drain_at + drain + 0.4))


def pixel_levelup(line: str = "NEW PR!", stats: list[dict] | None = None, palette: str = "fire",
                  size: int = 60, duration: float = 4.5, width: int = 1080, height: int = 1920):
    """The level-up moment: a short line in the text box (his words, "NEW PR!" by default) then a
    stat window where each stat shows +gain, then flips to its new total.
    stats: [{"label", "value", "gain"}].
    """
    stats = stats or [{"label": "SQUAT", "value": 260, "gain": 5}, {"label": "BENCH", "value": 182, "gain": 2.5},
                      {"label": "DEADLIFT", "value": 300, "gain": 5}, {"label": "TOTAL", "value": 742, "gain": 12.5}]
    for s in stats:
        if "label" not in s or "value" not in s:
            raise EditError("each stat needs a label and a value (gain is optional)")
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    u = max(3.0, size / 8)
    if not line.strip():
        raise EditError("pixel_levelup needs a line")
    dlg, _d = pixel_dialogue(line, palette=palette, size=size, cps=34, hold=10, width=width, height=height)
    flip = 0.6 + len(line) / 34 + 1.0
    rows = "".join(
        f"<div class='r'><span>{escape(str(s['label']))}</span><span class='v' data-g='+{s.get('gain', 0):g}' "
        f"data-v='{s['value']:g}'>+{s.get('gain', 0):g}</span></div>" for s in stats)
    css = (_box_css(".st", p, u) +
           f".st{{position:absolute;right:{sw * 0.05:.0f}px;top:{sh * 0.36:.0f}px;width:{sw * 0.5:.0f}px;box-sizing:border-box;"
           f"padding:{2 * u:.0f}px {3 * u:.0f}px;font-family:{PIXEL};font-size:{size}px;font-weight:700;"
           f"visibility:hidden;animation:sv {duration:.2f}s steps(1) {0.4 + len(line) / 34:.2f}s}}"
           "@keyframes sv{from,to{visibility:visible}}"
           f".r{{display:flex;justify-content:space-between;line-height:1.5}}.v{{color:{p['accent']}}}")
    js = (f"const F={flip:.2f};const vs=document.querySelectorAll('.v');const old=window.seek;"
          "window.seek=t=>{old(t);for(const v of vs){v.textContent=t>=F?v.dataset.v:v.dataset.g;}};window.seek(0);")
    html = dlg.replace("</style>", css + "</style>", 1).replace("<div class='bx'>", f"<div class='st'>{rows}</div><div class='bx'>", 1)
    html = html.replace("</body>", f"<script>{js}</script></body>", 1)
    return html, float(duration)


def pixel_menu(options: list[str] | None = None, moves: list[float] | None = None, pick_at: float | None = None,
               palette: str = "fire", size: int = 60, columns: int = 2, x: float = 0.52, y: float | None = None,
               duration: float = 3.0, prompt: str = "", family: str = "pixel", width: int = 1080, height: int = 1920):
    """A command menu with the arrow cursor: it moves to the next option at each time in `moves`,
    and the chosen option blinks at pick_at. prompt adds a box on the left ("What will
    MICHAEL do?"). y is the menu's centre, by default the dialogue slot (see pixel_dialogue).
    family: pixel (Pixelify Sans) or press (Press Start 2P): big Pixelify reads C as O ("NEOK").
    """
    if family not in ("pixel", "press"):
        raise EditError("family is pixel or press")
    face, char_w = (PRESS, 0.95) if family == "press" else (PIXEL, 0.56)
    if y is None:
        y = dialogue_y(width, height)
    options = options or ["LIFT", "EAT", "SLEEP", "RUN"]
    if not options:
        raise EditError("pixel_menu needs options")
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    u = max(3.0, size / 8)
    moves = sorted(float(m) for m in (moves or []))
    cells = "".join(f"<div class='op'><span class='cu'>&#9654;</span>{escape(o.upper())}</div>" for o in options)
    left_w = (x - 0.04) * sw
    right_gap = sw * (1 - rail() + 0.01) if height > width else sw * 0.04   # clear of the buttons on a vertical frame
    # Long options shrink the type so every option stays inside the box.
    psize = size
    longest = max(len(o) for o in options) + 1.6
    room = sw * (1 - x) - right_gap - 4 * u - (columns - 1) * 2 * u
    if columns * longest * char_w * size > room:
        size = int(room / (columns * longest * char_w))
        u = max(3.0, size / 8)
    css = (_faces() + _box_css(".mn", p, u) + _box_css(".pr", p, u) +
           f".mn{{position:absolute;left:{x * sw:.0f}px;right:{right_gap:.0f}px;top:{y * 100:.1f}%;transform:translateY(-50%);"
           f"box-sizing:border-box;padding:{2 * u:.0f}px {2 * u:.0f}px;display:grid;grid-template-columns:repeat({columns},1fr);"
           f"gap:{u:.0f}px {2 * u:.0f}px;font-family:{face};font-size:{size}px;font-weight:700;animation:bi .12s steps(2) both}}"
           f".pr{{position:absolute;left:{sw * 0.04:.0f}px;width:{left_w - sw * 0.04 - 2 * u:.0f}px;top:{y * 100:.1f}%;"
           f"transform:translateY(-50%);box-sizing:border-box;padding:{2 * u:.0f}px {2.4 * u:.0f}px;font-family:{PIXEL};"
           f"font-size:{psize * 0.9:.0f}px;font-weight:600;line-height:1.3}}"
           f".cu{{visibility:hidden;color:{p['text']};margin-right:{u * 0.6:.0f}px;font-size:.8em}}"
           "@keyframes bi{from{opacity:0}to{opacity:1}}")
    js = (f"const M={json.dumps(moves)},P={json.dumps(pick_at)};const ops=document.querySelectorAll('.op');"
          "window.seek=t=>{let k=0;for(const m of M)if(t>=m)k++;k=k%ops.length;"
          "ops.forEach((o,i)=>{o.querySelector('.cu').style.visibility=i===k?'visible':'hidden';"
          "o.style.opacity=(P!==null&&t>=P&&i===k&&Math.floor((t-P)*8)%2===1)?0.25:1;});};window.seek(0);")
    pr = f"<div class='pr'>{escape(prompt)}</div>" if prompt else ""
    return _page(f"{pr}<div class='mn'>{cells}</div>", css, width, height, js), float(duration)


def pixel_banner(text: str, palette: str = "fire", size: int = 66, duration: float = 2.5, sign: bool = True,
                 x: float = 0.06, y: float = 0.15, width: int = 1080, height: int = 1920):
    """The location sign that drops in at the top-left, holds and slides away: chapter titles
    ("LEG DAY", "MEET DAY", "THE KITCHEN"). sign=True draws it as a wooden signboard.
    x and y are its top-left corner as shares of the frame. The default sits below the apps' top
    bars (the first 14% of a reel): at the old 4% the sign was under Instagram's top bar.
    """
    if not (0 <= x < 0.9 and 0 <= y < 0.9):
        raise EditError("the sign's x and y are shares of the frame, such as 0.06 and 0.15")
    if not text.strip():
        raise EditError("pixel_banner needs text")
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    u = max(3.0, size / 8)
    out = max(duration - 0.35, 0.4)
    if sign:
        look = (f".bn{{background:#c88848;color:#f8f8f0;border:{u:.1f}px solid #f0c078;"
                f"box-shadow:0 0 0 {u:.1f}px #784020,0 {3 * u:.1f}px 0 {u:.1f}px rgba(0,0,0,.3);"
                f"text-shadow:{u * 0.6:.1f}px {u * 0.6:.1f}px 0 #784020}}")
    else:
        look = _box_css(".bn", p, u)
    css = (_faces() + look +
           f".bn{{position:absolute;left:{sw * x:.0f}px;top:{sh * y:.0f}px;padding:{1.6 * u:.0f}px {3.4 * u:.0f}px;"
           f"font-family:{PIXEL};font-size:{size}px;font-weight:700;"
           f"animation:dn .3s steps(5) both,up .3s steps(5) {out:.2f}s forwards}}"
           f"@keyframes dn{{from{{transform:translateY(-{sh * y + 400:.0f}px)}}to{{transform:none}}}}"
           f"@keyframes up{{to{{transform:translateY(-{sh * y + 400:.0f}px)}}}}")
    return _page(f"<div class='bn'>{escape(text)}</div>", css, width, height), float(duration)


# Sprites as rows of characters, one per pixel. Our own drawings.
SPRITES = {
    "ball": [
        "....KKKKKK....", "..KKRRRRRRKK..", ".KRRRRRRRRWRK.", ".KRRRRRRRRRRK.", "KRRRRRRRRRRRRK",
        "KRRRRRKKRRRRRK", "KKKKKKWWKKKKKK", "KWWWWWKKWWWWWK", "KWWWWWWWWWWWWK", ".KWWWWWWWWWWK.",
        ".KWWWWWWWWWWK.", "..KKWWWWWWKK..", "....KKKKKK....",
    ],
    "sparkle": ["...Y...", "...Y...", "..YWY..", "YYWWWYY", "..YWY..", "...Y...", "...Y..."],
    "star": ["....Y....", "...YYY...", "YYYYWYYYY", ".YYWWWYY.", "..YYYYY..", ".YYY.YYY.", "YY.....YY"],
    "lock": ["...........", "..GGGGGGG..", ".GG.....GG.", ".G.......G.", ".G.......G.", "KKKKKKKKKKK",
             "KYYYYYYYYYK", "KYYYYKYYYYK", "KYYYYKYYYYK", "KYYYYYYYYYK", "KKKKKKKKKKK"],
    "unlock": ["..GGGGGGG..", ".GG.....GG.", ".G.......G.", ".G.........", ".G.........", "KKKKKKKKKKK",
               "KYYYYYYYYYK", "KYYYYKYYYYK", "KYYYYKYYYYK", "KYYYYYYYYYK", "KKKKKKKKKKK"],
    "heart": [".RR...RR.", "RRRR.RRWR", "RRRRRRRRR", ".RRRRRRR.", "..RRRRR..", "...RRR...", "....R...."],
    "dumbbell": ["KK.......KK", "KGK.....KGK", "KGKKKKKKKGK", "KGGGGGGGGGK", "KGKKKKKKKGK", "KGK.....KGK", "KK.......KK"],
    "exclaim": [".KKK.", "KWWWK", "KWWWK", "KWWWK", ".KWK.", ".KWK.", "..K..", ".KKK.", ".KWK.", ".KKK."],
    "check": ["......N", ".....NN", "N...NN.", "NN.NN..", ".NNN...", "..N...."],
    "lifter": [
        "GG........GG", "GGKKKKKKKKGG", "GG.S....S.GG", "...S.HH.S...", "...SHHHHS...", "...SKSSKS...",
        "...SSSSSS...", "...UUUUUU...", "...UUUUUU...", "...UUUUUU...", "....KKKK....", "....KKKK....",
        "....S..S....", "....S..S....", "...KK..KK...",
    ],
    "sun": ["...Y...", ".Y.Y.Y.", "..YYY..", "YYYWYYY", "..YYY..", ".Y.Y.Y.", "...Y..."],
    "moon": ["..YYY..", ".YYK...", "YYK....", "YYK....", "YYK....", ".YYK...", "..YYY.."],
    "badge": [
        "...KKKKK...", "..KLLBBBK..", ".KLLBBBBBK.", "KLLBBWBBBBK", "KLBBWWWBBBK", "KBBBBWBBBBK",
        "KBBBBBBBBDK", "KBBBBBBBDDK", ".KBBBBBDDK.", "..KBBBDDK..", "...KKKKK...",
    ],
}
_SPRITE_COLOURS = {"K": "#202028", "R": "#e83828", "W": "#f8f8f8", "Y": "#f8d030", "G": "#a0a8b0",
                   "N": "#38a050", "S": "#f0b888", "H": "#583020", "U": "#3870b8",
                   "B": "#e83828", "L": "#f8a8a0", "D": "#a02018"}
# Badge colours: light, body, dark.
BADGE_COLOURS = {"red": ("#f8a8a0", "#e83828", "#a02018"), "blue": ("#a8d0f8", "#3878d8", "#204890"),
                 "green": ("#b8f0a8", "#48b048", "#286828"), "gold": ("#f8f0a8", "#e8b828", "#987010"),
                 "purple": ("#d8b8f8", "#8858d0", "#503088"), "grey": ("#e0e0e0", "#a0a0a8", "#606068"),
                 "bronze": ("#f0c8a0", "#c07838", "#784018")}


def badge_svg(px: float, colour: str = "gold") -> str:
    if colour not in BADGE_COLOURS:
        raise EditError(f"badge colour is one of {', '.join(BADGE_COLOURS)}")
    lt, body, dk = BADGE_COLOURS[colour]
    return sprite_svg("badge", px, {"L": lt, "B": body, "D": dk})


def sprite_svg(name: str, px: float, colours: dict | None = None) -> str:
    rows = SPRITES[name]
    cols = {**_SPRITE_COLOURS, **(colours or {})}
    rects = [f"<rect x='{x}' y='{y}' width='1.02' height='1.02' fill='{cols[c]}'/>"
             for y, row in enumerate(rows) for x, c in enumerate(row) if c in cols]
    w, h = len(rows[0]), len(rows)
    return (f"<svg width='{w * px:.0f}' height='{h * px:.0f}' viewBox='0 0 {w} {h}' shape-rendering='crispEdges'>"
            f"{''.join(rects)}</svg>")


def _popup_y(width: int, height: int) -> float:
    """Centre of the pop-up slot on a vertical frame (beside the face, above the captions); middle on landscape."""
    from .placement import SLOTS
    a, b = SLOTS["popup"].y
    return round((a + b) / 2, 3) if height > width else 0.45


def _side_box(width: int, height: int, share: float) -> tuple[float, float]:
    """Left edge and width for a box `share` of the frame wide, kept left of the buttons on a vertical frame."""
    sw, _, _ = _stage(width, height)
    reach = rail() - 0.01 if height > width else 0.96
    w = min(share, reach - 0.05)
    return sw * 0.05, sw * w


def pixel_movecard(name: str = "SQUAT", kind: str = "LEGS", stats: list | None = None, note: str = "",
                   palette: str = "fire", size: int = 56, y: float | None = None, duration: float = 3.5,
                   width: int = 1080, height: int = 1920):
    """A lift shown as a move card: its name with a type tag, then its numbers row by row
    (stats: [[label, value], ...], e.g. weight, sets x reps, RPE) and a one-line note.
    Steps in from the left; sits in the pop-up slot."""
    stats = stats if stats is not None else [["WEIGHT", "260 KG"], ["SETS", "3 x 3"], ["RPE", "8"]]
    if not name.strip():
        raise EditError("pixel_movecard needs a name")
    if any(not isinstance(r, (list, tuple)) or len(r) != 2 for r in stats):
        raise EditError("each stat is [label, value]")
    y = _popup_y(width, height) if y is None else y
    p = _pal(palette)
    u = max(3.0, size / 8)
    left, w = _side_box(width, height, 0.78)
    rows = "".join(f"<div class='r' style='animation-delay:{0.35 + 0.18 * i:.2f}s'><span>{escape(str(a).upper())}</span>"
                   f"<span class='v'>{escape(str(b))}</span></div>" for i, (a, b) in enumerate(stats))
    nt = f"<div class='nt' style='animation-delay:{0.35 + 0.18 * len(stats):.2f}s'>{escape(note)}</div>" if note else ""
    css = (_faces() + _box_css(".mc", p, u) +
           f".mc{{position:absolute;left:{left:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;transform:translateY(-50%);"
           f"box-sizing:border-box;padding:{2 * u:.0f}px {3 * u:.0f}px;font-family:{PIXEL};font-size:{size}px;font-weight:700;"
           "animation:si .3s steps(6) both}@keyframes si{from{transform:translate(-130%,-50%)}to{transform:translateY(-50%)}}"
           f".hd{{display:flex;justify-content:space-between;align-items:center;border-bottom:{u:.0f}px solid {p['frame2']};"
           f"padding-bottom:{u:.0f}px;margin-bottom:{u:.0f}px;font-size:{size * 1.15:.0f}px}}"
           f".tg{{font-family:{PRESS};font-size:{size * 0.42:.0f}px;color:#f8f8f8;background:{p['accent']};"
           f"padding:{u * 0.8:.0f}px {1.4 * u:.0f}px;text-shadow:none}}"
           ".r,.nt{display:flex;justify-content:space-between;line-height:1.45;animation:ri .01s steps(1) both}"
           f".v{{color:{p['accent']}}}.nt{{font-size:{size * 0.8:.0f}px;font-weight:500;margin-top:{u * 0.6:.0f}px}}"
           "@keyframes ri{from{visibility:hidden}to{visibility:visible}}")
    body = (f"<div class='mc'><div class='hd'><span>{escape(name.upper())}</span><span class='tg'>{escape(kind.upper())}</span>"
            f"</div>{rows}{nt}</div>")
    return _page(body, css, width, height), float(duration)


def pixel_checklist(items: list[str] | None = None, ticks: list[float] | None = None, title: str = "",
                    reward: str = "", palette: str = "fire", size: int = 54, y: float | None = None, duration: float | None = None,
                    width: int = 1080, height: int = 1920):
    """A checklist window: each item gets a pixel tick at its time in `ticks` (default one every
    0.6 s from 0.6 s). title adds a header. reward adds a line that blinks in after the last tick
    (a quest log: "QUEST: 600 TOTAL", the goals, "REWARD: ..."). For form cues, a warm-up, a meet-day list."""
    items = items or ["BRACE", "BAR OVER MIDFOOT", "PUSH THE FLOOR"]
    if not items:
        raise EditError("pixel_checklist needs items")
    ticks = [float(t) for t in ticks] if ticks else [0.6 + 0.6 * i for i in range(len(items))]
    if len(ticks) != len(items):
        raise EditError("give one tick time per item")
    y = _popup_y(width, height) if y is None else y
    p = _pal(palette)
    u = max(3.0, size / 8)
    left, w = _side_box(width, height, 0.78)
    check = sprite_svg("check", size * 0.13)
    rows = "".join(f"<div class='r'><span class='bx'><span class='ck' style='animation-delay:{t:.2f}s'>{check}</span></span>"
                   f"<span>{escape(it)}</span></div>" for it, t in zip(items, ticks))
    hd = f"<div class='hd'>{escape(title)}</div>" if title else ""
    if reward.strip():
        rows += f"<div class='rw' style='animation-delay:{max(ticks) + 0.4:.2f}s'>{escape(reward)}</div>"
    css = (_faces() + _box_css(".cl", p, u) +
           f".rw{{margin-top:{u:.0f}px;padding-top:{u:.0f}px;border-top:{u * 0.6:.0f}px solid {p['frame2']};"
           f"color:{p['accent']};animation:rb .5s steps(4) both}}"
           "@keyframes rb{0%,50%{visibility:hidden}25%,75%,100%{visibility:visible}}" +
           f".cl{{position:absolute;left:{left:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;transform:translateY(-50%);"
           f"box-sizing:border-box;padding:{2 * u:.0f}px {3 * u:.0f}px;font-family:{PIXEL};font-size:{size}px;font-weight:700;"
           "animation:bi .12s steps(2) both}@keyframes bi{from{opacity:0}to{opacity:1}}"
           f".hd{{font-size:{size * 1.1:.0f}px;margin-bottom:{u:.0f}px;color:{p['accent']}}}"
           f".r{{display:flex;align-items:center;gap:{2 * u:.0f}px;line-height:1.5}}"
           f".bx{{flex:none;width:{size * 0.8:.0f}px;height:{size * 0.8:.0f}px;border:{u * 0.8:.0f}px solid {p['text']};"
           f"box-sizing:border-box;position:relative;background:#fff}}"
           f".ck{{position:absolute;left:-{u * 0.2:.0f}px;bottom:-{u * 0.2:.0f}px;animation:ck .2s steps(3) both}}"
           ".ck svg{display:block}@keyframes ck{from{transform:scale(0)}60%{transform:scale(1.4)}to{transform:scale(1)}}")
    end = duration if duration is not None else max(ticks) + (2.0 if reward.strip() else 1.2)
    return _page(f"<div class='cl'>{hd}{rows}</div>", css, width, height), float(end)


def pixel_counter(label: str = "REPS", start: int = 0, end: int = 5, times: list[float] | None = None,
                  at: float = 0.5, step: float = 0.8, total: int | None = None, pips: bool = True,
                  palette: str = "fire", size: int = 52, x: float = 0.05, y: float | None = None,
                  duration: float | None = None, width: int = 1080, height: int = 1920):
    """A rep tally (or any count) in a small window at the top: "REPS 3/5" with a row of pips
    filling. The count goes up at each time in `times` (put them on the lockouts), or every
    `step` seconds from `at`. total shows "/N" (default: end). Sits in the tracker slot."""
    if end <= start:
        raise EditError("end must be above start")
    n = end - start
    times = [float(t) for t in times] if times else [at + step * i for i in range(n)]
    if len(times) != n:
        raise EditError(f"give {n} times, one per count")
    total = end if total is None else total
    if y is None:
        from .placement import SLOTS
        y = SLOTS["tracker"].y[0] + 0.012 if height > width else 0.06   # the frame's shadow clear of the top bar
    p = _pal(palette)
    u = max(3.0, size / 8)
    pip_row = ("<div class='pp'>" + "".join(f"<i data-k='{k}'></i>" for k in range(1, total + 1)) + "</div>"
               if pips and 0 < total <= 12 else "")
    css = (_faces() + _box_css(".ct", p, u) +
           f".ct{{position:absolute;left:{x * 100:.1f}%;top:{y * 100:.1f}%;box-sizing:border-box;padding:{1.6 * u:.0f}px {2.6 * u:.0f}px;"
           f"font-family:{PIXEL};font-size:{size}px;font-weight:700;animation:dn .25s steps(5) both}}"
           "@keyframes dn{from{transform:translateY(-140%)}to{transform:none}}"
           f"#n{{color:{p['accent']};display:inline-block}}.pp{{display:flex;gap:{u * 0.8:.0f}px;margin-top:{u * 0.6:.0f}px}}"
           f".pp i{{width:{size * 0.38:.0f}px;height:{size * 0.38:.0f}px;background:{p['shadow']};border:{u * 0.5:.0f}px solid {p['text']}}}"
           f".pp i.on{{background:{p['accent']}}}")
    js = (f"const T={json.dumps(times)},S={start},N=document.getElementById('n'),P=document.querySelectorAll('.pp i');"
          "window.seek=t=>{let c=S;let last=-9;for(const x of T)if(t>=x){c++;last=x;}N.textContent=c;"
          "N.style.transform=(t-last<0.12)?'scale(1.35)':'none';"
          "P.forEach(p=>p.className=(+p.dataset.k<=c)?'on':'');};window.seek(0);")
    body = (f"<div class='ct'><div>{escape(label.upper())} <span id='n'>{start}</span>/{total}</div>{pip_row}</div>")
    end_t = duration if duration is not None else max(times) + 1.0
    return _page(body, css, width, height, js), float(end_t)


def pixel_bag(items: list | None = None, title: str = "BAG", moves: list[float] | None = None, line: str = "",
              palette: str = "fire", size: int = 54, duration: float = 4.0, width: int = 1080, height: int = 1920):
    """An item bag window: a pocket name on top and the items with amounts (items: [[name, amount], ...]),
    the cursor moving down at each time in `moves`. For macros, a meal, a supplement stack, gym-bag
    essentials. line adds his own words in the text box below (an end card: "Full plan in my bio")."""
    items = items if items is not None else [["PROTEIN", "220 G"], ["CARBS", "380 G"], ["FAT", "80 G"], ["WATER", "4 L"]]
    if not items or any(not isinstance(r, (list, tuple)) or len(r) != 2 for r in items):
        raise EditError("each item is [name, amount]")
    moves = sorted(float(m) for m in (moves or []))
    p = _pal(palette)
    u = max(3.0, size / 8)
    left, w = _side_box(width, height, 0.78)
    y = _popup_y(width, height)
    rows = "".join(f"<div class='bgi'><span class='bgc'>&#9654;</span><span class='bgn'>{escape(str(a).upper())}</span>"
                   f"<span class='bgq'>{escape(str(b))}</span></div>" for a, b in items)
    css = (_faces() + _box_css(".bgb", p, u) + _box_css(".bgt", p, u) +
           f".bgw{{position:absolute;left:{left:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;transform:translateY(-50%);"
           f"font-family:{PIXEL};font-size:{size}px;font-weight:700;animation:si .3s steps(6) both}}"
           "@keyframes si{from{transform:translate(0,40%);opacity:0}to{transform:translateY(-50%);opacity:1}}"
           f".bgt{{display:inline-block;padding:{u:.0f}px {3 * u:.0f}px;margin-bottom:{2 * u:.0f}px;font-size:{size * 0.95:.0f}px;"
           f"background:{p['frame']};color:#f8f8f8;text-shadow:{u * 0.6:.1f}px {u * 0.6:.1f}px 0 {p['dark']}}}"
           f".bgb{{box-sizing:border-box;padding:{2 * u:.0f}px {2.6 * u:.0f}px}}"
           ".bgi{display:flex;align-items:baseline;line-height:1.5}.bgn{flex:1}"
           f".bgq{{color:{p['accent']}}}.bgc{{visibility:hidden;width:{size * 0.9:.0f}px;font-size:.75em}}")
    js = (f"const M={json.dumps(moves)};const its=document.querySelectorAll('.bgi');"
          "const old=window.seek;window.seek=t=>{if(old)old(t);let k=0;for(const m of M)if(t>=m)k++;k=Math.min(k,its.length-1);"
          "its.forEach((o,i)=>o.querySelector('.bgc').style.visibility=i===k?'visible':'hidden');};window.seek(0);")
    body = f"<div class='bgw'><div class='bgt'>{escape(title.upper())}</div><div class='bgb'>{rows}</div></div>"
    if not line.strip():
        return _page(body, css, width, height, js), float(duration)
    dlg, _d = pixel_dialogue(line, palette=palette, size=size + 6, at=0.5, hold=30, width=width, height=height)
    html = dlg.replace("</style>", css + "</style>", 1).replace("<div class='bx'>", body + "<div class='bx'>", 1)
    return html.replace("</body>", f"<script>{js}</script></body>", 1), float(duration)


def pixel_trainer_card(name: str = "MICHAEL", title: str = "POWERLIFTER", rows: list | None = None,
                       badges: int = 8, earned: int = 3, badge_colours: list[str] | None = None,
                       palette: str = "sea", size: int = 50, duration: float = 4.0,
                       width: int = 1080, height: int = 1920):
    """A profile card for an intro: our own pixel lifter on the left, his name, a title and his
    numbers on the right (rows: [[label, value], ...]), and a row of badges (`earned` of `badges`
    in colour, the rest greyed). Flips in like a card turned over."""
    rows = rows if rows is not None else [["TOTAL", "742 KG"], ["DOTS", "516"], ["MEETS", "12"]]
    if any(not isinstance(r, (list, tuple)) or len(r) != 2 for r in rows):
        raise EditError("each row is [label, value]")
    if not 0 <= earned <= badges <= 12:
        raise EditError("badges is up to 12, and earned between 0 and badges")
    p = _pal(palette)
    u = max(3.0, size / 8)
    left, w = _side_box(width, height, 0.84)
    y = _popup_y(width, height)
    colours = badge_colours or ["gold", "red", "blue", "green", "purple", "bronze"]
    bad = "".join(badge_svg(size * 0.085, colours[i % len(colours)] if i < earned else "grey") for i in range(badges))
    info = "".join(f"<div class='r'><span>{escape(str(a).upper())}</span><span class='v'>{escape(str(b))}</span></div>"
                   for a, b in rows)
    css = (_faces() + _box_css(".tc", p, u) +
           f".tc{{position:absolute;left:{left:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;box-sizing:border-box;"
           f"padding:{2.4 * u:.0f}px {2.6 * u:.0f}px;font-family:{PIXEL};font-size:{size}px;font-weight:700;"
           "animation:fl .45s steps(6) both}"
           "@keyframes fl{from{transform:translateY(-50%) scaleX(0)}to{transform:translateY(-50%) scaleX(1)}}"
           f".tp{{display:flex;justify-content:space-between;font-size:{size * 0.62:.0f}px;font-family:{PRESS};"
           f"color:{p['frame']};margin-bottom:{2 * u:.0f}px;padding-bottom:{1.4 * u:.0f}px;border-bottom:{u * 0.7:.0f}px solid {p['frame2']}}}"
           f".md{{display:flex;gap:{3 * u:.0f}px;align-items:center}}"
           f".av{{flex:none;background:{p['frame2']};padding:{1.4 * u:.0f}px;border:{u * 0.7:.0f}px solid {p['frame']}}}"
           f".av svg{{display:block}}.in{{flex:1}}.nm{{font-size:{size * 1.3:.0f}px;line-height:1.2}}"
           f".r{{display:flex;justify-content:space-between;line-height:1.4}}.v{{color:{p['accent']}}}"
           f".bd{{display:flex;flex-wrap:wrap;gap:{u:.0f}px;margin-top:{2.4 * u:.0f}px;padding-top:{1.6 * u:.0f}px;"
           f"border-top:{u * 0.7:.0f}px solid {p['frame2']}}}.bd svg{{display:block}}")
    body = (f"<div class='tc'><div class='tp'><span>{escape(title.upper())}</span><span>ID CARD</span></div>"
            f"<div class='md'><div class='av'>{sprite_svg('lifter', size * 0.26)}</div>"
            f"<div class='in'><div class='nm'>{escape(name.upper())}</div>{info}</div></div>"
            f"<div class='bd'>{bad}</div></div>")
    return _page(body, css, width, height), float(duration)


def pixel_badge(name: str = "SQUAT", colour: str = "gold", line: str | None = None, palette: str = "fire",
                scale: float = 22, at: float = 0.2, duration: float = 3.5, width: int = 1080, height: int = 1920):
    """A badge award: our own pixel badge spins in, sparkles around it, then a line in a box
    under it (by default "<NAME> BADGE"). For a milestone: first 600 total, 100 days of training."""
    if not name.strip():
        raise EditError("pixel_badge needs a name")
    line = f"{name.upper()} BADGE" if line is None else line
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    u = 6.0
    y = 0.36 if height > width else 0.40
    spark = sprite_svg("sparkle", scale * 0.5)
    sparks = "".join(f"<div class='sk' style='left:{dx}%;top:{dy}%;animation-delay:{at + 0.55 + 0.15 * i:.2f}s'>{spark}</div>"
                     for i, (dx, dy) in enumerate([(-30, -10), (105, 5), (-15, 85), (95, 80)]))
    css = (_faces() + _box_css(".ln", p, u) +
           f".bw{{position:absolute;left:50%;top:{y * 100:.1f}%;transform:translate(-50%,-50%)}}"
           f".bg{{animation:sp .6s steps(8) {at:.2f}s both}}.bg svg{{display:block}}"
           "@keyframes sp{from{transform:scale(0) rotateY(0)}70%{transform:scale(1.15) rotateY(720deg)}to{transform:scale(1) rotateY(720deg)}}"
           ".sk{position:absolute;opacity:0;animation:tw .9s steps(4) both}"
           "@keyframes tw{0%{opacity:0;transform:scale(.3)}30%{opacity:1;transform:scale(1)}70%{opacity:1}100%{opacity:0;transform:scale(.4)}}"
           f".ln{{position:absolute;left:50%;top:calc({y * 100:.1f}% + {scale * 7.5:.0f}px);transform:translateX(-50%);white-space:nowrap;"
           f"padding:{1.6 * u:.0f}px {3.4 * u:.0f}px;font-family:{PIXEL};font-size:60px;font-weight:700;"
           f"animation:bi .15s steps(2) {at + 0.65:.2f}s both}}@keyframes bi{{from{{opacity:0}}to{{opacity:1}}}}")
    body = f"<div class='bw'><div class='bg'>{badge_svg(scale, colour)}</div>{sparks}</div>"
    if line.strip():
        body += f"<div class='ln'>{escape(line)}</div>"
    return _page(body, css, width, height), float(max(duration, at + 1.6))


def pixel_talk(lines: list[dict] | None = None, speakers: dict | None = None, palette: str = "fire",
               cps: float = 40.0, size: int = 58, linger: float = 0.5, duration: float | None = None,
               width: int = 1080, height: int = 1920):
    """Two-person dialogue as pixel speech bubbles, one per spoken line, on the speaker's side of
    the frame with the tail pointing at them, typing on from the line's first word.
    lines: [{"who", "text", "start", "end"}] in seconds. speakers: {"who": "left"|"right"} (the
    first speaker defaults to left, the next to right). Each bubble stays half a second after its
    line (`linger`) and gives way to the next; no blank of a few frames between two (it flickers).

    From the study: MekLuvin's top Shorts and Dylan Turner's best reels are real exchanges with
    strangers captioned as quoted dialogue, and MekLuvin's hits change text less often
    (17.5 changes per 10 s against 27.9), so one bubble per line, not two words at a time."""
    lines = lines or [{"who": "ME", "text": "How many pull-ups can you do?", "start": 0.2, "end": 1.6},
                      {"who": "HIM", "text": "Like five.", "start": 1.9, "end": 2.6},
                      {"who": "ME", "text": "Do five right now and the shake is yours.", "start": 2.9, "end": 4.6}]
    for ln in lines:
        if not {"who", "text", "start", "end"} <= set(ln) or float(ln["end"]) <= float(ln["start"]):
            raise EditError("each line needs who, text, start and end, with end after start")
    lines = sorted(lines, key=lambda ln: float(ln["start"]))
    sides = dict(speakers or {})
    for ln in lines:
        if ln["who"] not in sides:
            sides[ln["who"]] = "left" if "left" not in sides.values() else "right"
    if any(v not in ("left", "right") for v in sides.values()):
        raise EditError("each speaker's side is left or right")
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    u = max(3.0, size / 8)
    reach = (rail() - 0.01) if height > width else 0.96
    from .placement import SLOTS
    top = SLOTS["popup"].y[0] if height > width else 0.30
    plan = []
    for i, ln in enumerate(lines):
        s0, e0 = float(ln["start"]), float(ln["end"]) + linger
        if i + 1 < len(lines):
            nxt = float(lines[i + 1]["start"])
            e0 = nxt if nxt - e0 < 0.4 else min(e0, nxt)   # close short blanks, never overlap
        plan.append({"t": str(ln["text"]), "a": round(s0, 3), "b": round(e0, 3), "side": sides[ln["who"]]})
    end = duration if duration is not None else round(plan[-1]["b"] + 0.1, 3)
    bw = sw * (reach - 0.05) * 0.72
    css = (_faces() + _box_css(".tb", p, u) +
           f".tb{{position:absolute;top:{top * 100:.1f}%;max-width:{bw:.0f}px;box-sizing:border-box;"
           f"padding:{1.8 * u:.0f}px {2.6 * u:.0f}px;font-family:{PIXEL};font-size:{size}px;font-weight:600;line-height:1.3;"
           f"visibility:hidden;white-space:pre-wrap}}.tb.l{{left:{sw * 0.05:.0f}px}}.tb.r{{right:{sw * (1 - reach):.0f}px}}"
           f".tb:after{{content:'';position:absolute;bottom:-{8 * u:.0f}px;border:{3 * u:.0f}px solid transparent;"
           f"border-top:{5 * u:.0f}px solid {p['frame']}}}.tb.l:after{{left:{4 * u:.0f}px}}.tb.r:after{{right:{4 * u:.0f}px}}")
    body = "".join(f"<div class='tb {'l' if q['side'] == 'left' else 'r'}'></div>" for q in plan)
    js = (f"const Q={json.dumps(plan)},C={cps};const B=document.querySelectorAll('.tb');"
          "window.seek=t=>{Q.forEach((q,i)=>{const on=t>=q.a&&t<q.b;B[i].style.visibility=on?'visible':'hidden';"
          "if(on){const n=Math.min(q.t.length,Math.max(1,Math.floor((t-q.a)*C)+1));B[i].textContent=q.t.slice(0,n);}});};window.seek(0);")
    return _page(body, css, width, height, js), float(end)


def pixel_nametag(name: str = "MICHAEL", title: str = "ARMY POWERLIFTER", palette: str = "fire", size: int = 56,
                  sprite: str | None = "dumbbell", y: float | None = None, duration: float = 3.0,
                  width: int = 1080, height: int = 1920):
    """A name tag (the lower third of a vertical video): name in a pixel box with a small sprite,
    the title on a dark strip under it. Steps in from the left, steps out at the end.
    Sits at the middle of the pop-up slot on a vertical frame: clear of a speech bubble at the top
    of the slot and of the captions below."""
    if not name.strip():
        raise EditError("pixel_nametag needs a name")
    if sprite is not None and sprite not in SPRITES:
        raise EditError(f"sprite is one of {', '.join(SPRITES)}, or none")
    from .placement import SLOTS
    y = (0.48 if height > width else 0.72) if y is None else y
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    u = max(3.0, size / 8)
    out = max(duration - 0.3, 0.4)
    icon = f"<span class='ic'>{sprite_svg(sprite, size * 0.09)}</span>" if sprite else ""
    css = (_faces() + _box_css(".nt", p, u) +
           f".tg{{position:absolute;left:{sw * 0.05:.0f}px;top:{y * 100:.1f}%;font-family:{PIXEL};"
           f"animation:in .3s steps(6) both,out .3s steps(6) {out:.2f}s forwards}}"
           f"@keyframes in{{from{{transform:translateX(-{sw:.0f}px)}}to{{transform:none}}}}"
           f"@keyframes out{{to{{transform:translateX(-{sw:.0f}px)}}}}"
           f".nt{{display:inline-flex;align-items:center;gap:{1.6 * u:.0f}px;padding:{1.4 * u:.0f}px {2.6 * u:.0f}px;"
           f"font-size:{size}px;font-weight:700}}.ic svg{{display:block}}"
           f".tt{{display:inline-block;margin:{1.6 * u:.0f}px 0 0 {2 * u:.0f}px;padding:{0.8 * u:.0f}px {1.8 * u:.0f}px;"
           f"background:{p['dark']};color:#f8f8f8;font-family:{PRESS};font-size:{size * 0.42:.0f}px;"
           f"animation:bi .1s steps(1) .3s both}}@keyframes bi{{from{{visibility:hidden}}to{{visibility:visible}}}}")
    tt = f"<br><span class='tt'>{escape(title.upper())}</span>" if title.strip() else ""
    return _page(f"<div class='tg'><div class='nt'>{icon}{escape(name.upper())}</div>{tt}</div>", css,
                 width, height), float(duration)


def pixel_progress(label: str = "ROAD TO PLATFORM", step: int = 3, steps: int = 12, unit: str = "WEEK",
                   from_step: int | None = None, fill_at: float = 0.6, palette: str = "fire", size: int = 46,
                   duration: float = 3.0, width: int = 1080, height: int = 1920):
    """A series progress bar at the top: the label, "WEEK 3/12" and a bar of segments, the new
    segment filling in steps at fill_at (from from_step, default step - 1). For a running series:
    the road to a meet, a 100-day challenge, a cut. Sits in the tracker slot."""
    if not 1 <= step <= steps <= 40:
        raise EditError("step is between 1 and steps (up to 40)")
    start = step - 1 if from_step is None else from_step
    if not 0 <= start <= step:
        raise EditError("from_step is between 0 and step")
    from .placement import SLOTS
    y = SLOTS["tracker"].y[0] + 0.012 if height > width else 0.06
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    u = max(3.0, size / 8)
    left, w = _side_box(width, height, 0.9)
    segs = "".join(f"<i data-k='{k}'></i>" for k in range(1, steps + 1))
    css = (_faces() + _box_css(".pg", p, u) +
           f".pg{{position:absolute;left:{left:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;box-sizing:border-box;"
           f"padding:{1.6 * u:.0f}px {2.4 * u:.0f}px;font-family:{PIXEL};font-size:{size}px;font-weight:700;"
           "animation:dn .25s steps(5) both}@keyframes dn{from{transform:translateY(-160%)}to{transform:none}}"
           f".hd{{display:flex;justify-content:space-between}}#n{{color:{p['accent']}}}"
           f".br{{display:flex;gap:{u * 0.6:.0f}px;margin-top:{u:.0f}px;height:{size * 0.45:.0f}px}}"
           f".br i{{flex:1;background:{p['shadow']};border:{u * 0.5:.0f}px solid {p['text']}}}.br i.on{{background:{p['accent']}}}"
           ".br i.new{background:#f8d030}")
    js = (f"const A={start},B={step},T={fill_at};const I=document.querySelectorAll('.br i'),N=document.getElementById('n');"
          "window.seek=t=>{const c=t>=T?B:A;N.textContent=c;I.forEach(i=>{const k=+i.dataset.k;"
          "i.className=k<=c?((k>A&&t-T<0.6&&Math.floor((t-T)*8)%2===0)?'new':'on'):'';});};window.seek(0);")
    body = (f"<div class='pg'><div class='hd'><span>{escape(label.upper())}</span><span>{escape(unit.upper())} "
            f"<span id='n'>{start}</span>/{steps}</span></div><div class='br'>{segs}</div></div>")
    return _page(body, css, width, height, js), float(max(duration, fill_at + 1.0))


def pixel_compare(rows: list | None = None, left: str = "ME", right: str = "HYBRID GUY", fill_at: float = 0.5,
                  fill: float = 0.8, palette: str = "fire", size: int = 48, duration: float = 4.0,
                  width: int = 1080, height: int = 1920):
    """Two people (or two choices) compared stat by stat: each row has a label and both numbers,
    and two bars fill from the middle outward, the bigger one in the accent colour.
    rows: [[label, left value, right value], ...]; values are numbers (shown as given in an
    optional 4th and 5th item, e.g. "5:42/km"). lower_is_better per row as a 6th item.
    For the "mid at both" running scoreboard and any me-against-them beat."""
    rows = rows if rows is not None else [["SQUAT", 260, 140], ["DEADLIFT", 300, 180], ["5K", 24.5, 21.0, "24:30", "21:00", True]]
    out = []
    for r in rows:
        if not isinstance(r, (list, tuple)) or len(r) < 3:
            raise EditError("each row is [label, left value, right value] (shown values and lower_is_better optional)")
        a, b = float(r[1]), float(r[2])
        if a < 0 or b < 0 or a + b == 0:
            raise EditError("compare values are numbers of 0 or more, not both 0")
        la = str(r[3]) if len(r) > 3 else f"{a:g}"
        lb = str(r[4]) if len(r) > 4 else f"{b:g}"
        low = bool(r[5]) if len(r) > 5 else False
        win = (a < b) if low else (a > b)
        m = max(a, b)
        fa, fb = (min(a, b) / a if low else a / m), (min(a, b) / b if low else b / m)
        out.append((str(r[0]).upper(), la, lb, fa, fb, "a" if win else ("b" if a != b else "")))
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.86)
    y = _popup_y(width, height)
    rows_html = "".join(
        f"<div class='cr'><div class='lb'>{escape(lab)}</div><div class='bs'>"
        f"<span class='va'>{escape(la)}</span><div class='tr l'><i class='{'w' if win == 'a' else ''}' data-f='{fa:.3f}'></i></div>"
        f"<div class='tr r'><i class='{'w' if win == 'b' else ''}' data-f='{fb:.3f}'></i></div><span class='vb'>{escape(lb)}</span>"
        f"</div></div>" for lab, la, lb, fa, fb, win in out)
    css = (_faces() + _box_css(".cp", p, u) +
           f".cp{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;transform:translateY(-50%);"
           f"box-sizing:border-box;padding:{2 * u:.0f}px {2.4 * u:.0f}px;font-family:{PIXEL};font-size:{size}px;font-weight:700;"
           "animation:bi .12s steps(2) both}@keyframes bi{from{opacity:0}to{opacity:1}}"
           f".hd{{display:flex;justify-content:space-between;color:{p['accent']};margin-bottom:{u:.0f}px}}"
           f".cr{{margin-top:{u:.0f}px}}.lb{{text-align:center;font-size:{size * 0.8:.0f}px}}"
           f".bs{{display:flex;align-items:center;gap:{u * 0.8:.0f}px}}.va,.vb{{width:22%;font-size:{size * 0.8:.0f}px}}.vb{{text-align:right}}"
           f".tr{{flex:1;height:{size * 0.42:.0f}px;background:{p['shadow']};border:{u * 0.5:.0f}px solid {p['text']};position:relative}}"
           f".tr i{{position:absolute;top:0;bottom:0;background:{p['frame2']}}}.tr i.w{{background:{p['accent']}}}"
           ".tr.l i{right:0}.tr.r i{left:0}")
    js = (f"const T={fill_at},D={max(fill, 0.01)};const I=document.querySelectorAll('.tr i');"
          "window.seek=t=>{const k=Math.min(Math.max((t-T)/D,0),1);const s=Math.floor(k*8)/8;"
          "I.forEach(i=>i.style.width=(s*i.dataset.f*100)+'%');};window.seek(0);")
    body = (f"<div class='cp'><div class='hd'><span>{escape(left.upper())}</span><span>{escape(right.upper())}</span></div>"
            f"{rows_html}</div>")
    return _page(body, css, width, height, js), float(max(duration, fill_at + fill + 0.8))


def pixel_timer(seconds: int = 120, label: str = "REST", speed: float = 1.0, show: float | None = None,
                palette: str = "fire", size: int = 60, x: float = 0.05, width: int = 1080, height: int = 1920):
    """A countdown clock in a small window at the top ("REST 1:59"), ticking once a second, or
    `speed` times faster to squeeze a long rest into a few seconds of video. It blinks in the
    last 3 counts. show is how long it stays (default: until it reaches 0:00, plus half a second)."""
    if seconds <= 0 or speed <= 0:
        raise EditError("seconds and speed must be above 0")
    from .placement import SLOTS
    y = SLOTS["tracker"].y[0] + 0.012 if height > width else 0.06
    p = _pal(palette)
    u = max(3.0, size / 8)
    end = show if show is not None else seconds / speed + 0.5
    css = (_faces() + _box_css(".tm", p, u) +
           f".tm{{position:absolute;left:{x * 100:.1f}%;top:{y * 100:.1f}%;padding:{1.4 * u:.0f}px {2.6 * u:.0f}px;"
           f"font-family:{PIXEL};font-size:{size}px;font-weight:700;animation:dn .25s steps(5) both}}"
           "@keyframes dn{from{transform:translateY(-160%)}to{transform:none}}"
           f"#c{{font-family:{PRESS};font-size:{size * 0.8:.0f}px;color:{p['accent']};margin-left:{2.4 * u:.0f}px}}")
    js = (f"const S={seconds},V={speed};const c=document.getElementById('c');"
          "window.seek=t=>{const r=Math.max(0,Math.ceil(S-t*V));c.textContent=Math.floor(r/60)+':'+String(r%60).padStart(2,'0');"
          "c.style.visibility=(r<=3&&r>0&&Math.floor(t*V*2)%2===1)?'hidden':'visible';};window.seek(0);")
    return _page(f"<div class='tm'>{escape(label.upper())}<span id='c'></span></div>", css, width, height, js), float(end)


def pixel_map(stops: list[str] | None = None, at_stop: int = 1, walk_at: float = 0.8, walk: float = 1.2,
              title: str = "", palette: str = "leaf", size: int = 40, sprite: str = "lifter", duration: float = 4.0,
              width: int = 1080, height: int = 1920):
    """A route map: stops joined by a dotted path in a window, and our sprite walking in steps from
    the stop before `at_stop` to it at walk_at. Visited stops are filled, the rest hollow, the
    current one blinks. For a series (week 1, week 2, ... meet day) or a video across several
    gyms ("GYM 1, GYM 2, GYM 3")."""
    stops = stops or ["WEEK 1", "WEEK 4", "WEEK 8", "MEET DAY"]
    if len(stops) < 2:
        raise EditError("pixel_map needs at least two stops")
    if not 0 <= at_stop < len(stops):
        raise EditError("at_stop is a stop's number counted from 0")
    if sprite not in SPRITES:
        raise EditError(f"sprite is one of {', '.join(SPRITES)}")
    p = _pal(palette)
    u = max(3.0, size / 6)
    lft, w = _side_box(width, height, 0.86)
    y = _popup_y(width, height)
    n = len(stops)
    xs = [8 + 84 * i / (n - 1) for i in range(n)]
    ys = [62 if i % 2 == 0 else 38 for i in range(n)]   # a zig-zag road
    dots = "".join(f"<div class='st{' v' if i < at_stop else ''}{' cur' if i == at_stop else ''}' style='left:{x:.1f}%;top:{yy}%'></div>"
                   f"<div class='nm' style='left:{x:.1f}%;top:{yy + 9}%'>{escape(s.upper())}</div>"
                   for i, (s, x, yy) in enumerate(zip(stops, xs, ys)))
    path = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f} {yy}" for i, (x, yy) in enumerate(zip(xs, ys)))
    a = max(at_stop - 1, 0)
    hd = f"<div class='hd'>{escape(title.upper())}</div>" if title else ""
    css = (_faces() + _box_css(".mp", p, u) +
           f".mp{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;transform:translateY(-50%);"
           f"box-sizing:border-box;padding:{1.6 * u:.0f}px {2 * u:.0f}px;font-family:{PIXEL};font-size:{size}px;font-weight:700;"
           f"background:#a8d878;animation:bi .12s steps(2) both}}@keyframes bi{{from{{opacity:0}}to{{opacity:1}}}}"
           f".hd{{text-align:center;color:{p['dark']}}}.fd{{position:relative;height:{w * 0.42:.0f}px}}"
           f".fd svg.rd{{position:absolute;inset:0;width:100%;height:100%}}"
           f".st{{position:absolute;width:{3 * u:.0f}px;height:{3 * u:.0f}px;margin:-{1.5 * u:.0f}px 0 0 -{1.5 * u:.0f}px;"
           f"background:#f8f8f8;border:{u * 0.6:.0f}px solid {p['dark']};box-sizing:border-box}}.st.v,.st.cur{{background:{p['accent']}}}"
           ".st.cur{animation:bl .5s steps(1) infinite}@keyframes bl{50%{background:#f8f8f8}}"
           f".nm{{position:absolute;transform:translateX(-50%);white-space:nowrap;font-size:{size * 0.75:.0f}px;color:{p['dark']}}}"
           f".me{{position:absolute;transform:translate(-50%,-100%)}}.me svg{{display:block}}")
    js = (f"const X={json.dumps(xs)},Y={json.dumps(ys)},A={a},B={at_stop},T={walk_at},D={max(walk, 0.01)};"
          "const me=document.querySelector('.me');window.seek=t=>{const k=Math.floor(Math.min(Math.max((t-T)/D,0),1)*10)/10;"
          "me.style.left=(X[A]+(X[B]-X[A])*k)+'%';me.style.top=(Y[A]+(Y[B]-Y[A])*k)+'%';"
          "me.style.marginTop=(Math.floor(t*6)%2?-4:0)+'px';};window.seek(0);")
    body = (f"<div class='mp'>{hd}<div class='fd'><svg class='rd' viewBox='0 0 100 100' preserveAspectRatio='none'>"
            f"<path d='{path}' fill='none' stroke='{p['dark']}' stroke-width='1.6' stroke-dasharray='2.5 2'/></svg>"
            f"{dots}<div class='me'>{sprite_svg(sprite, size * 0.16)}</div></div></div>")
    return _page(body, css, width, height, js), float(max(duration, walk_at + walk + 0.6))


def pixel_episode(series: str = "ROAD TO PLATFORM", number: int = 1, line: str = "", palette: str = "fire",
                  size: int = 64, duration: float = 3.0, width: int = 1080, height: int = 1920):
    """The series opener on frame 1: "EP. 7" in a tab over the series name, and his opening line
    (the same one every episode) under it. Everything is on screen on the very first frame, as a
    hook has to be. Sits in the hook slot (10 to 30% down)."""
    if number < 0 or not series.strip():
        raise EditError("pixel_episode needs a series name and an episode number of 0 or more")
    from .placement import SLOTS
    y = SLOTS["hook"].y[0] + 0.012 if height > width else 0.08
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.9)
    ln = f"<div class='ln'>{escape(line)}</div>" if line.strip() else ""
    css = (_faces() + _box_css(".ep", p, u) +
           f".ep{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;box-sizing:border-box;"
           f"padding:{2 * u:.0f}px {2.6 * u:.0f}px;font-family:{PIXEL};font-size:{size}px;font-weight:700;margin-top:{size * 0.7:.0f}px}}"
           f".tb{{position:absolute;left:{2 * u:.0f}px;top:-{size * 0.95:.0f}px;padding:{u * 0.6:.0f}px {2 * u:.0f}px;"
           f"background:{p['accent']};color:#f8f8f8;font-family:{PRESS};font-size:{size * 0.5:.0f}px;text-shadow:none}}"
           f".ln{{font-size:{size * 0.72:.0f}px;font-weight:500;margin-top:{u * 0.6:.0f}px}}")
    body = f"<div class='ep'><span class='tb'>EP. {int(number)}</span>{escape(series.upper())}{ln}</div>"
    return _page(body, css, width, height), float(duration)


def pixel_clock(time: str = "4:30 AM", place: str = "THE GYM", night: bool | None = None, palette: str = "night",
                size: int = 60, duration: float = 2.5, width: int = 1080, height: int = 1920):
    """A time-of-day card in the hook slot: a sun or moon sprite, the time in big pixel digits
    and a place under it ("4:30 AM / THE GYM"). night defaults from the time (before 6 AM or
    from 8 PM). Drops in like the location sign. For the early-morning and day-in-the-life beats."""
    import re
    if not time.strip():
        raise EditError("pixel_clock needs a time")
    if night is None:
        m = re.match(r"\s*(\d{1,2})(?::\d{2})?\s*([AaPp])?", time)
        hour = (int(m.group(1)) % 12 + (12 if m.group(2) and m.group(2).lower() == "p" else 0)) if m else 12
        night = hour < 6 or hour >= 20
    from .placement import SLOTS
    y = SLOTS["hook"].y[0] + 0.012 if height > width else 0.08
    p = _pal(palette)
    u = max(3.0, size / 8)
    css = (_faces() + _box_css(".ck", p, u) +
           f".ck{{position:absolute;left:5%;top:{y * 100:.1f}%;display:flex;align-items:center;gap:{2.4 * u:.0f}px;"
           f"padding:{1.6 * u:.0f}px {3 * u:.0f}px;font-family:{PIXEL};font-weight:700;animation:dn .3s steps(5) both}}"
           "@keyframes dn{from{transform:translateY(-200%)}to{transform:none}}.ck svg{display:block}"
           f".tm{{font-family:{PRESS};font-size:{size:.0f}px;color:{p['accent']}}}.pl{{font-size:{size * 0.7:.0f}px;margin-top:{u:.0f}px}}")
    pl = f"<div class='pl'>{escape(place.upper())}</div>" if place.strip() else ""
    body = (f"<div class='ck'>{sprite_svg('moon' if night else 'sun', size * 0.16)}"
            f"<div><div class='tm'>{escape(time.upper())}</div>{pl}</div></div>")
    return _page(body, css, width, height), float(duration)


def pixel_next(series: str = "ROAD TO PLATFORM", number: int = 4, title: str = "Meet day", line: str = "",
               palette: str = "fire", size: int = 58, duration: float = 3.0, width: int = 1080, height: int = 1920):
    """The end card that names the next episode: "NEXT" tab, "EP. 4: MEET DAY" and the series name,
    with a blinking arrow, in the pop-up slot. line adds his own words in the text box below
    ("Follow so you don't miss it."). Series mechanic: every episode ends on the next one."""
    if number < 0 or not title.strip():
        raise EditError("pixel_next needs an episode number and a title")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.86)
    y = _popup_y(width, height)
    css = (_faces() + _box_css(".nx", p, u) +
           f".nx{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;transform:translateY(-50%);"
           f"box-sizing:border-box;padding:{2.4 * u:.0f}px {3 * u:.0f}px;font-family:{PIXEL};font-weight:700;"
           f"animation:si .3s steps(6) both}}@keyframes si{{from{{transform:translate(130%,-50%)}}to{{transform:translateY(-50%)}}}}"
           f".tg{{position:absolute;left:{2 * u:.0f}px;top:-{size * 0.9:.0f}px;padding:{u * 0.6:.0f}px {2 * u:.0f}px;"
           f"background:{p['accent']};color:#f8f8f8;font-family:{PRESS};font-size:{size * 0.45:.0f}px;text-shadow:none}}"
           f".ep{{font-size:{size:.0f}px;line-height:1.2}}.sr{{font-size:{size * 0.7:.0f}px;font-weight:500;margin-top:{u:.0f}px}}"
           f".ar{{position:absolute;right:{3 * u:.0f}px;bottom:{2 * u:.0f}px;color:{p['accent']};font-family:{PRESS};"
           f"font-size:{size * 0.5:.0f}px;animation:bl .5s steps(1) infinite}}@keyframes bl{{50%{{visibility:hidden}}}}")
    body = (f"<div class='nx'><span class='tg'>NEXT</span><div class='ep'>EP. {int(number)}: {escape(title.upper())}</div>"
            f"<div class='sr'>{escape(series.upper())}</div><span class='ar'>&#9654;</span></div>")
    if not line.strip():
        return _page(body, css, width, height), float(duration)
    dlg, _d = pixel_dialogue(line, palette=palette, size=size, at=0.6, hold=30, width=width, height=height)
    return (dlg.replace("</style>", css + "</style>", 1).replace("<div class='bx'>", body + "<div class='bx'>", 1),
            float(duration))


def pixel_weather(kind: str = "rain", amount: int = 60, speed: float = 1.0, tint: bool = True, duration: float = 4.0,
                  seed: int = 7, width: int = 1080, height: int = 1920):
    """Pixel weather over the whole shot: rain (short streaks falling at a slant) or snow (square
    flakes drifting down), in steps, with a light blue-grey tint over the picture when tint is on.
    For a low point: a missed lift, a bad day, the walk home. amount is how many drops or flakes."""
    import random
    if kind not in ("rain", "snow"):
        raise EditError("weather kind is rain or snow")
    if not 5 <= amount <= 400 or speed <= 0:
        raise EditError("amount is 5 to 400, and speed above 0")
    sw, sh, _ = _stage(width, height)
    rnd = random.Random(seed)
    drops = [(rnd.random() * sw, rnd.random(), 0.6 + rnd.random() * 0.8) for _ in range(amount)]
    size = (6, 30) if kind == "rain" else (12, 12)
    colour = "rgba(200,220,255,.75)" if kind == "rain" else "rgba(248,248,255,.9)"
    body = ("<div class='tn'></div>" if tint else "") + "".join(
        f"<i style='left:{x:.0f}px;width:{size[0] * z:.0f}px;height:{size[1] * z:.0f}px' data-o='{o:.3f}' data-z='{z:.2f}'></i>"
        for x, o, z in drops)
    css = (f"i{{position:absolute;top:0;background:{colour}}}"
           + (".tn{position:absolute;inset:0;background:rgba(60,80,120,.22)}" if tint else ""))
    fall = (sh * 1.1) / ((1.6 if kind == "rain" else 0.35) * speed)   # seconds per screen height, inverted below
    js = (f"const D=document.querySelectorAll('i'),H={sh * 1.1:.0f},V={sh * 1.1 / fall:.4f},K='{kind}';"
          "window.seek=t=>{const s=Math.floor(t*12)/12;D.forEach((d,i)=>{const o=+d.dataset.o,z=+d.dataset.z;"
          "let y=((o*H+s*V*H*z)%H)-40;let x=K==='rain'?-y*0.18:Math.sin(s*2+i)*10;"
          "d.style.transform=`translate(${Math.round(x/6)*6}px,${Math.round(y/6)*6}px)`;});};window.seek(0);")
    return _page(body, css, width, height, js), float(duration)


def pixel_sprite(sprite: str = "ball", x: float = 0.5, y: float = 0.5, scale: float = 12, motion: str = "pop",
                 duration: float = 2.0, at: float = 0.1, colour: str | None = None,
                 width: int = 1080, height: int = 1920):
    """One of our pixel sprites (ball, sparkle, star, heart, dumbbell, exclaim) with a motion:
    pop (springs in), throw (arcs in from the lower left, spinning), wobble (rocks three
    times, as a ball does before it clicks shut), bounce, twinkle (blinks).
    scale is screen pixels per sprite pixel. colour replaces the red.
    """
    if sprite not in SPRITES:
        raise EditError(f"sprite is one of {', '.join(SPRITES)}")
    motions = {
        "pop": "from{transform:scale(0)}60%{transform:scale(1.25)}to{transform:scale(1)}",
        "throw": "from{transform:translate(-120%,140%) rotate(-540deg)}to{transform:none}",
        "wobble": "0%,100%{transform:none}10%{transform:rotate(-22deg)}20%{transform:rotate(18deg)}30%{transform:none}"
                  "45%{transform:rotate(-22deg)}55%{transform:rotate(18deg)}65%{transform:none}"
                  "80%{transform:rotate(-14deg)}88%{transform:none}",
        "bounce": "0%{transform:translateY(-200%)}40%{transform:none}55%{transform:translateY(-40%)}70%{transform:none}"
                  "80%{transform:translateY(-12%)}to{transform:none}",
        "twinkle": "0%,40%,80%{opacity:1;transform:scale(1)}20%,60%{opacity:.2;transform:scale(.6)}100%{opacity:0}",
    }
    if motion not in motions:
        raise EditError(f"motion is one of {', '.join(motions)}")
    length = {"pop": 0.35, "throw": 0.55, "wobble": 1.6, "bounce": 0.8, "twinkle": 0.9}[motion]
    svg = sprite_svg(sprite, scale, {"R": colour} if colour else None)
    css = (f".sp{{position:absolute;left:{x * 100:.1f}%;top:{y * 100:.1f}%;transform:translate(-50%,-50%)}}"
           f".in{{display:inline-block;animation:mv {length}s cubic-bezier(.3,.8,.4,1) {at:.2f}s both;transform-origin:50% 90%}}"
           f"@keyframes mv{{{motions[motion]}}}")
    return _page(f"<div class='sp'><div class='in'>{svg}</div></div>", css, width, height), float(max(duration, at + length))


def pixel_emote(kind: str = "!", x: float = 0.5, y: float = 0.3, size: int = 90, at: float = 0.1,
                duration: float = 1.2, width: int = 1080, height: int = 1920):
    """The speech-bubble emote that pops over someone's head: ! (spotted), ?, ..., heart, anger."""
    marks = {"!": "!", "?": "?", "...": "...", "heart": "&#9829;", "anger": "&#10022;"}
    if kind not in marks:
        raise EditError(f"emote kind is one of {', '.join(marks)}")
    u = max(3.0, size / 10)
    colour = {"heart": "#e83828", "anger": "#e83828"}.get(kind, "#202028")
    css = (_faces() +
           f".em{{position:absolute;left:{x * 100:.1f}%;top:{y * 100:.1f}%;transform:translate(-50%,-100%)}}"
           f".bb{{background:#f8f8f8;border:{u:.1f}px solid #202028;padding:{u:.0f}px {2 * u:.0f}px;font-family:{PRESS};"
           f"font-size:{size}px;line-height:1;color:{colour};animation:ep .18s steps(3) {at:.2f}s both;position:relative}}"
           f".bb:after{{content:'';position:absolute;left:50%;bottom:-{3 * u:.0f}px;margin-left:-{u * 1.5:.0f}px;"
           f"border:{1.5 * u:.0f}px solid transparent;border-top-color:#202028}}"
           "@keyframes ep{from{transform:translateY(40%) scale(.2);opacity:0}to{transform:none;opacity:1}}")
    return _page(f"<div class='em'><div class='bb'>{marks[kind]}</div></div>", css, width, height), float(duration)


TRANSITIONS = ("flashes", "bars", "grid", "ball", "slash", "swirl", "shrink", "checker", "fade", "doors", "drip")


def pixel_transition(kind: str = "bars", duration: float = 1.2, palette: str = "fire", text: str = "VS",
                     colour: str = "#000000", width: int = 1080, height: int = 1920):
    """Battle-style screen transitions, in steps like an old handheld. The frame is fully covered
    at the middle of `duration` (put the cut there) and uncovered after.

    flashes (three white flashes, then black), bars (alternate rows slide in from both sides),
    grid (squares fill in a spiral), ball (our ball sprite spins and grows to fill the screen),
    slash (a band slashes across with text such as VS), swirl (black sweeps round from the
    centre), shrink (the black closes in from the edges in steps), checker (a checkerboard fills in),
    fade (the screen fades in four hard levels through a dither, as when walking between areas),
    doors (two halves slide shut and open again), drip (columns fall in at staggered times).
    """
    if kind not in TRANSITIONS:
        raise EditError(f"pixel transition kind is one of {', '.join(TRANSITIONS)}")
    if duration <= 0:
        raise EditError("duration must be above 0")
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    d, half = float(duration), float(duration) / 2
    body, css, js = "", "", ""
    if kind == "flashes":
        body = "<div class='w'></div><div class='k'></div>"
        css = (f".w,.k{{position:absolute;inset:0}}.w{{background:#fff;animation:fw {half:.3f}s steps(1) both}}"
               "@keyframes fw{0%,16%,34%,50%,66%,84%{opacity:0}8%,25%,42%,58%,75%,92%{opacity:1}100%{opacity:0}}"
               f".k{{background:{colour};opacity:0}}")
        js = ("const k=document.querySelector('.k');"
              f"window.seek=t=>{{k.style.opacity=t>={half - 0.02:.3f}?Math.max(0,1-Math.max(t-{half:.3f},0)/{half:.3f}*1.2):0;}};window.seek(0);")
    elif kind in ("bars", "grid", "checker", "shrink"):
        cells = []
        if kind == "bars":
            n = 12
            for i in range(n):
                side = -1 if i % 2 else 1
                cells.append(f"<div class='c' style='left:0;right:0;top:{i * 100 / n:.3f}%;height:{100 / n + 0.3:.3f}%;"
                             f"--x:{side * 101}%'></div>")
            css = (f".c{{position:absolute;background:{colour};animation:bx {d:.3f}s steps(8) both}}"
                   "@keyframes bx{0%{transform:translateX(var(--x))}48%,52%{transform:none}100%{transform:translateX(calc(var(--x) * -1))}}")
        else:
            n = 8 if kind != "shrink" else 10
            rows = max(1, round(n * sh / sw))
            order = _spiral(n, rows) if kind in ("grid", "shrink") else \
                [(c, r) for r in range(rows) for c in range(n) if (r + c) % 2 == 0] + \
                [(c, r) for r in range(rows) for c in range(n) if (r + c) % 2 == 1]
            for k, (c, r) in enumerate(order):
                frac = k / len(order)
                cells.append(f"<div class='c' style='left:{c * 100 / n:.3f}%;top:{r * 100 / rows:.3f}%;"
                             f"width:{100 / n + .3:.3f}%;height:{100 / rows + .3:.3f}%' data-k='{frac:.4f}'></div>")
            js = (f"const cs=document.querySelectorAll('.c');window.seek=t=>{{const a=Math.min(t/{half * 0.9:.3f},1),"
                  f"b=Math.max((t-{half * 1.1:.3f})/{half * 0.9:.3f},0);"
                  "cs.forEach(c=>{const k=+c.dataset.k;c.style.opacity=k<a&&(1-k)>=b?1:0;});};window.seek(0);")
            css = f".c{{position:absolute;background:{colour};opacity:0}}"
        body = "".join(cells)
    elif kind == "ball":
        size_px = math.hypot(sw, sh) * 1.25
        svg = sprite_svg("ball", 1).replace("width='14' height='13'", "width='100%' height='100%'")
        body = f"<div class='b'>{svg}</div><div class='k'></div>"
        css = (f".b{{position:absolute;left:50%;top:50%;width:{size_px:.0f}px;height:{size_px:.0f}px;"
               f"margin:-{size_px / 2:.0f}px 0 0 -{size_px / 2:.0f}px;animation:bg {d:.3f}s steps(12) both}}"
               "@keyframes bg{0%{transform:scale(0) rotate(0)}45%{transform:scale(1) rotate(540deg);opacity:1}"
               "55%{opacity:0}100%{opacity:0}}"
               f".k{{position:absolute;inset:0;background:{colour};animation:kk {d:.3f}s steps(1) both}}"
               "@keyframes kk{0%,44%{opacity:0}45%,55%{opacity:1}56%,100%{opacity:0}}")
        css += ".b svg{width:100%;height:100%}"
    elif kind == "slash":
        fs = min(sw, sh) * 0.28
        body = (f"<div class='k'></div><div class='bd'></div><div class='bd b2'></div>"
                f"<div class='vs'>{escape(text.upper())}</div>")
        css = (_faces() +
               f".k{{position:absolute;inset:0;background:{colour};animation:kk {d:.3f}s steps(1) both}}"
               "@keyframes kk{0%,34%{opacity:0}35%,60%{opacity:1}61%,100%{opacity:0}}"
               f".bd{{position:absolute;left:-50%;width:200%;top:38%;height:9%;background:{p['accent']};"
               f"transform:rotate(-12deg) translateX(-100%);animation:bd {d:.3f}s steps(10) both}}"
               f".b2{{top:52%;height:5%;background:{p['frame2']};animation-delay:{d * 0.05:.3f}s}}"
               "@keyframes bd{0%{transform:rotate(-12deg) translateX(-100%)}30%,62%{transform:rotate(-12deg) translateX(0)}"
               "80%,100%{transform:rotate(-12deg) translateX(100%)}}"
               f".vs{{position:absolute;left:50%;top:47%;transform:translate(-50%,-50%) scale(0);font-family:{PRESS};font-size:{fs:.0f}px;"
               f"color:#f8f8f8;text-shadow:{fs / 14:.0f}px {fs / 14:.0f}px 0 {p['frame']};animation:vs {d:.3f}s steps(4) both}}"
               "@keyframes vs{0%,30%{transform:translate(-50%,-50%) scale(0)}40%,60%{transform:translate(-50%,-50%) scale(1)}"
               "70%,100%{transform:translate(-50%,-50%) scale(0)}}")
    elif kind == "swirl":
        js = (f"const el=document.getElementById('r');window.seek=t=>{{const p=Math.min(Math.max(t/{d},0),1);"
              "const steps=24;let a;if(p<.5){a=Math.floor(p*2*steps)/steps*360;}else{a=360-Math.floor((p-.5)*2*steps)/steps*360;}"
              f"el.style.background=`conic-gradient(from ${{p<.5?0:360-a}}deg,{colour} 0deg ${{a}}deg,transparent ${{a}}deg)`;}};window.seek(0);")
        body = "<div id='r' style='position:absolute;left:-60%;top:-60%;width:220%;height:220%'></div>"
    elif kind in ("fade", "doors", "drip"):
        # c is how much of the frame is covered: 0 to 1 by the middle, back to 0 at the end.
        cover = f"const P=Math.min(Math.max(t/{d},0),1),c=Math.min(1,(P<.5?P*2:(1-P)*2)*1.2);"   # held shut round the cut
        if kind == "fade":
            body = "<div id='f'></div>"
            css = (f"#f{{position:absolute;inset:0}}")
            js = ("const f=document.getElementById('f');"
                  f"window.seek=t=>{{{cover}const L=Math.min(Math.floor(c*4.999),4);"
                  f"const pat=['transparent','repeating-conic-gradient({colour} 0 25%,transparent 0 50%) 0 0/16px 16px',"
                  f"'repeating-conic-gradient({colour} 0 25%,transparent 0 50%) 0 0/8px 8px',"
                  f"'repeating-conic-gradient({colour} 0 25%,#0000 0 50%) 0 0/4px 4px,{colour}80','{colour}'];"
                  "f.style.background=pat[L];};window.seek(0);")
        elif kind == "doors":
            body = "<div class='dr' id='l'></div><div class='dr' id='rr'></div>"
            css = (f".dr{{position:absolute;top:0;bottom:0;width:50.5%;background:{colour};"
                   f"box-shadow:inset 0 0 0 {max(sw / 90, 6):.0f}px {p['frame']}}}#l{{left:0}}#rr{{right:0}}")
            js = ("const l=document.getElementById('l'),r=document.getElementById('rr');"
                  f"window.seek=t=>{{{cover}const s=Math.floor(c*8)/8;"
                  "l.style.transform=`translateX(${(s-1)*101}%)`;r.style.transform=`translateX(${(1-s)*101}%)`;};window.seek(0);")
        else:
            n = 10
            delays = [((i * 7) % n) / n * 0.45 for i in range(n)]
            body = "".join(f"<i style='left:{i * 100 / n:.2f}%' data-o='{o:.3f}'></i>" for i, o in enumerate(delays))
            css = (f"i{{position:absolute;top:0;width:{100 / n + 0.3:.2f}%;height:0;background:{colour}}}")
            js = ("const cs=document.querySelectorAll('i');"
                  f"window.seek=t=>{{{cover}cs.forEach(e=>{{const k=Math.min(Math.max((c-+e.dataset.o)/0.55,0),1);"
                  "e.style.height=(Math.floor(k*6)/6*101)+'%';});};window.seek(0);")
    return _page(body, css, width, height, js), d


def _spiral(cols: int, rows: int) -> list[tuple[int, int]]:
    """Cells in a spiral from the outside in (the grid closes on the middle)."""
    out, top, left, bottom, right = [], 0, 0, rows - 1, cols - 1
    while top <= bottom and left <= right:
        out += [(c, top) for c in range(left, right + 1)]
        out += [(right, r) for r in range(top + 1, bottom + 1)]
        if top < bottom:
            out += [(c, bottom) for c in range(right - 1, left - 1, -1)]
        if left < right:
            out += [(left, r) for r in range(bottom - 1, top, -1)]
        top, left, bottom, right = top + 1, left + 1, bottom - 1, right - 1
    return out


def pixel_damage(text: str = "+5 KG", x: float = 0.5, y: float = 0.36, colour: str = "#f8d030",
                 size: int = 96, at: float = 0.1, rise: float = 0.08, duration: float = 1.4,
                 width: int = 1080, height: int = 1920):
    """A number that pops off a hit and floats up, as damage numbers do in a battle: it jumps in
    with a hop, hangs, then rises by `rise` (share of the height) and blinks out. Use his number
    ("+5 KG", "x3", "-2 S"). Land `at` on the lockout or the plate clang (cut_at in the arsenal).
    """
    if not text.strip():
        raise EditError("damage text is empty")
    if duration <= at + 0.3:
        raise EditError("duration must run at least 0.3 s past `at`")
    sw, sh, _ = _stage(width, height)
    u = max(2.0, size / 14)
    if height > width:     # keep the number left of the buttons on a vertical frame
        x = min(x, rail() - 0.02 - 0.3 * len(text) * size * 0.9 / sw)
    out = max(duration - at - 0.45, 0.1)
    css = (_faces() +
           f".dm{{position:absolute;left:{x * 100:.1f}%;top:{y * 100:.1f}%;transform:translate(-50%,-50%);"
           f"font-family:{PRESS};font-size:{size * 0.9:.0f}px;color:{colour};white-space:nowrap;"
           f"text-shadow:{u:.0f}px 0 #202028,-{u:.0f}px 0 #202028,0 {u:.0f}px #202028,0 -{u:.0f}px #202028,"
           f"{u:.0f}px {u:.0f}px #202028,{2 * u:.0f}px {2 * u:.0f}px #202028;"
           f"animation:hop .3s steps(5) {at:.2f}s both,up {out:.2f}s steps(8) {at + 0.35:.2f}s forwards,"
           f"bl .3s steps(2) {duration - 0.3:.2f}s forwards}}"
           "@keyframes hop{0%{transform:translate(-50%,0) scale(.3);opacity:0}"
           "60%{transform:translate(-50%,-90%) scale(1.15);opacity:1}100%{transform:translate(-50%,-50%)}}"
           f"@keyframes up{{to{{transform:translate(-50%,calc(-50% - {rise * sh:.0f}px))}}}}"
           "@keyframes bl{0%{opacity:1}50%{opacity:0}100%{opacity:0}}")
    return _page(f"<div class='dm'>{escape(text)}</div>", css, width, height), float(duration)


def pixel_flash(colour: str = "#ffffff", times: int = 2, at: float = 0.0, frame: float = 1 / 30,
                strength: float = 0.85, duration: float | None = None, width: int = 1080, height: int = 1920):
    """The hit flash: the whole frame flashes `colour` `times` times, a frame on and a frame off,
    the way an old handheld flashes when a move lands. Full-frame on purpose; put `at` on the
    impact (lockout, plate clang, the punchline word).
    """
    if not 1 <= times <= 6:
        raise EditError("times is 1 to 6")
    if not 0 < strength <= 1:
        raise EditError("strength is above 0 and at most 1")
    total = float(duration if duration is not None else at + 2 * times * frame + 0.1)
    js = (f"const A={at},F={frame},N={times},S={strength};const f=document.getElementById('fl');"
          "window.seek=t=>{const k=Math.floor((t-A)/F);f.style.opacity=(t>=A&&k<2*N&&k%2===0)?S:0;};window.seek(0);")
    css = f"#fl{{position:absolute;inset:0;background:{colour};opacity:0}}"
    return _page("<div id='fl'></div>", css, width, height, js), total


def pixel_sparkle(x: float = 0.5, y: float = 0.4, count: int = 8, radius: float = 0.2, colour: str = "#f8f0a0",
                  size: int = 44, at: float = 0.1, duration: float = 1.2, width: int = 1080, height: int = 1920):
    """A burst of pixel stars thrown out from a point and twinkling out: the shine on a new PR,
    a badge or a finished set. `radius` is how far they fly (share of the short side).
    """
    if not 3 <= count <= 24:
        raise EditError("count is 3 to 24")
    sw, sh, _ = _stage(width, height)
    if height > width:
        x = min(x, rail() - 0.02 - radius * sw / width)
    r = radius * sw
    stars = []
    for i in range(count):
        a = 2 * math.pi * i / count + (0.3 if i % 2 else 0)
        dx, dy = r * math.cos(a) * (0.7 if i % 2 else 1), r * math.sin(a) * (0.7 if i % 2 else 1)
        d = at + 0.03 * (i % 3)
        stars.append(f"<i style='--dx:{dx:.0f}px;--dy:{dy:.0f}px;animation-delay:{d:.2f}s,{d + 0.45:.2f}s'></i>")
    s = size
    star = (f"linear-gradient({colour},{colour}) center/{s / 3:.0f}px {s:.0f}px no-repeat,"
            f"linear-gradient({colour},{colour}) center/{s:.0f}px {s / 3:.0f}px no-repeat")
    css = (f".sp{{position:absolute;left:{x * 100:.1f}%;top:{y * 100:.1f}%}}"
           f".sp i{{position:absolute;left:-{s / 2:.0f}px;top:-{s / 2:.0f}px;width:{s}px;height:{s}px;background:{star};"
           "filter:drop-shadow(2px 2px 0 #202028);opacity:0;"
           "animation:fly .35s steps(5) forwards,tw .5s steps(4) forwards}"
           "@keyframes fly{from{transform:translate(0,0) scale(.3);opacity:1}"
           "to{transform:translate(var(--dx),var(--dy)) scale(1);opacity:1}}"
           "@keyframes tw{0%{transform:translate(var(--dx),var(--dy)) scale(1);opacity:1}"
           "50%{transform:translate(var(--dx),var(--dy)) scale(.5) rotate(45deg);opacity:1}"
           "100%{transform:translate(var(--dx),var(--dy)) scale(0);opacity:0}}")
    return _page(f"<div class='sp'>{''.join(stars)}</div>", css, width, height), float(duration)


CAPTION_KINDS = ("typed", "cursor", "tag", "drop")


def pixel_captions(words: list[dict] | None = None, text: str | None = None, duration: float | None = None,
                   kind: str = "typed", max_words: int = 3, size: int = 72, palette: str = "fire",
                   accent: str = "#f8d030", accent_words: list[str] | None = None, y: float = 0.66,
                   box: bool = False, width: int = 1080, height: int = 1920):
    """Running captions in the house look, timed to his words ({"word","start","end"}, or text).

    typed: each word types out letter by letter as he says it, with the box's blinking arrow once
    the chunk is done. cursor: the menu cursor jumps to the word being said, which lights up.
    tag: his key words (accent_words) sit in palette tag boxes, like a move's type badge.
    drop: each word drops in, in three steps, as it is said. box puts the chunk on a dark plate.
    On a vertical frame the lines stay left of the like and share buttons.
    """
    from .kinetic import _chunks, _key, timed_words
    if kind not in CAPTION_KINDS:
        raise EditError(f"pixel caption kind is one of {', '.join(CAPTION_KINDS)}")
    p = _pal(palette)
    ws = timed_words(words, text, duration)
    hot = {_key(w) for w in (accent_words or [])}
    groups = _chunks(ws, max(1, max_words))
    total = float(max(duration or 0, ws[-1][2] + 0.3))
    sw, sh, _ = _stage(width, height)
    u = max(2.0, size / 16)
    right = (1 - rail() + 0.01) if height > width else 0.06
    lines = []
    for gi, g in enumerate(groups):
        a = g[0][1] - (0.05 if kind != "typed" else 0)
        b = min(groups[gi + 1][0][1], g[-1][2] + 0.6) if gi + 1 < len(groups) else total
        spans = []
        for t, s, e in g:
            cls = "w k" if _key(t) in hot else "w"
            if kind == "typed":
                n = max(len(t), 1)
                inner = "".join(f"<i data-t='{s + (e - s) * 0.8 * i / n:.3f}'>{escape(c)}</i>" for i, c in enumerate(t.upper()))
            else:
                inner = escape(t.upper())
            spans.append(f"<span class='{cls}' data-s='{s:.3f}' data-e='{e:.3f}'>{inner}</span>")
        arrow = f"<b class='ar' data-s='{g[-1][2]:.3f}'>&#9660;</b>" if kind == "typed" else ""
        lines.append(f"<div class='ln' data-a='{a:.3f}' data-b='{b:.3f}'><span class='pl'>{' '.join(spans)}{arrow}</span></div>")
    shadow = (f"{u:.0f}px {u:.0f}px 0 {p['dark']},{u:.0f}px 0 0 {p['dark']},0 {u:.0f}px 0 {p['dark']},"
              f"-{u * 0.6:.0f}px -{u * 0.6:.0f}px 0 {p['dark']}")
    plate = (f"background:rgba(16,16,32,.82);border:{u:.0f}px solid {p['frame2']};padding:{u:.0f}px {2.5 * u:.0f}px;"
             if box else "")
    css = (_faces() +
           f".ln{{position:absolute;left:6%;right:{right * 100:.1f}%;top:{y * 100:.1f}%;transform:translateY(-50%);"
           f"text-align:center;font-family:{PIXEL};font-weight:700;font-size:{size}px;line-height:1.3;color:#f8f8f8;display:none}}"
           f".pl{{display:inline-block;{plate}text-shadow:{shadow}}}"
           ".w{display:inline-block;position:relative}.w i{font-style:normal;visibility:hidden}"
           f".k{{color:{accent}}}.ar{{color:{accent};font-size:.6em;margin-left:.3em;visibility:hidden}}"
           f".on{{color:{accent}}}.on:before{{content:'\\25B6';position:absolute;right:100%;margin-right:.15em;"
           f"font-size:.7em;top:.2em;color:#f8f8f8}}"
           f".tg{{background:{p['accent']};color:#f8f8f8;padding:0 .25em;box-shadow:{u:.0f}px {u:.0f}px 0 {p['dark']};"
           "text-shadow:none}" + (".w{margin:0 .12em 0 .5em}" if kind == "cursor" else ""))
    js = (f"const K='{kind}';const L=[...document.querySelectorAll('.ln')];"
          "window.seek=t=>{L.forEach(l=>{const on=t>=+l.dataset.a&&t<+l.dataset.b;l.style.display=on?'block':'none';"
          "if(!on)return;l.querySelectorAll('.w').forEach(w=>{const s=+w.dataset.s,e=+w.dataset.e;"
          "if(K==='typed'){w.querySelectorAll('i').forEach(c=>c.style.visibility=t>=+c.dataset.t?'visible':'hidden');}"
          "else if(K==='cursor'){w.classList.toggle('on',t>=s&&t<e+0.05);}"
          "else if(K==='tag'){w.classList.toggle('tg',w.classList.contains('k'));w.style.visibility=t>=s-0.05?'visible':'hidden';}"
          "else{const k=Math.min(Math.max((t-s+0.05)/0.12,0),1);const st=Math.floor(k*3)/3;"
          "w.style.visibility=k>0?'visible':'hidden';w.style.transform=`translateY(${(st-1)*0.5}em)`;}});"
          "const ar=l.querySelector('.ar');if(ar)ar.style.visibility=(t>=+ar.dataset.s&&Math.floor(t*3)%2===0)?'visible':'hidden';});};"
          "window.seek(0);")
    return _page("".join(lines), css, width, height, js), total


def pixel_party(members: list[dict] | None = None, pick: int | None = None, pick_at: float = 1.6,
                title: str = "", palette: str = "fire", size: int = 46, y: float | None = None,
                duration: float = 3.5, width: int = 1080, height: int = 1920):
    """A party screen: up to six rows, each a sprite, a name, a level and an HP bar, sliding in one
    after the other in steps; with pick, the cursor lands on that row (0 first) at pick_at and the
    row lights up. His lifts, his training split, his crew: members [{"name", "level" (optional), "hp" 0 to 1,
    "sprite" (optional, one of ours), "note" (optional short text instead of the bar)}].
    """
    members = members if members is not None else [{"name": "SQUAT", "level": 260, "hp": 0.9}, {"name": "BENCH", "level": 182, "hp": 0.55},
                          {"name": "DEADLIFT", "level": 300, "hp": 1.0}, {"name": "MILE", "level": 6, "hp": 0.25}]
    if not 1 <= len(members) <= 6:
        raise EditError("a party has 1 to 6 members")
    for m in members:
        if not str(m.get("name", "")).strip():
            raise EditError("every party member needs a name")
        if not 0 <= float(m.get("hp", 1)) <= 1:
            raise EditError("hp is 0 to 1")
        if m.get("sprite") and m["sprite"] not in SPRITES:
            raise EditError(f"sprite is one of {', '.join(SPRITES)}")
    if pick is not None and not 0 <= pick < len(members):
        raise EditError("pick is the row number, from 0")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.84)
    cy = (y if y is not None else (0.40 if height > width else 0.5))
    rows = []
    for i, m in enumerate(members):
        hp = float(m.get("hp", 1))
        colour = HP_COLOURS[0] if hp > .5 else HP_COLOURS[1] if hp > .2 else HP_COLOURS[2]
        spr = sprite_svg(m["sprite"], max(2, round(u * 0.8))) if m.get("sprite") else ""
        right = (f"<span class='nt'>{escape(str(m['note']).upper())}</span>" if m.get("note") else
                 f"<span class='tr'><i style='width:{hp * 100:.0f}%;background:{colour}'></i></span>")
        on = " pk" if pick == i else ""
        lv = f"<span class='lv'>Lv{int(m['level'])}</span>" if m.get("level") is not None else ""
        rows.append(f"<div class='rw{on}' style='animation-delay:{0.15 + i * 0.12:.2f}s'>"
                    f"<span class='sp'>{spr}</span><span class='nm'>{escape(str(m['name']).upper())}</span>"
                    f"{lv}{right}</div>")
    head = f"<div class='hd'>{escape(title.upper())}</div>" if title.strip() else ""
    css = (_faces() + _box_css(".rw", p, u) +
           f".pt{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%);"
           f"font-family:{PIXEL};font-weight:700;font-size:{size}px}}"
           f".hd{{font-family:{PRESS};font-size:{size * 0.55:.0f}px;color:#f8f8f8;text-shadow:{u * 0.6:.0f}px {u * 0.6:.0f}px 0 {p['dark']};"
           f"margin-bottom:{2 * u:.0f}px}}"
           f".rw{{display:flex;align-items:center;gap:{1.5 * u:.0f}px;padding:{u:.0f}px {2 * u:.0f}px;margin-bottom:{2.6 * u:.0f}px;"
           "opacity:0;animation:ri .3s steps(5) forwards}"
           "@keyframes ri{from{opacity:1;transform:translateX(-110%)}to{opacity:1;transform:none}}"
           f".sp{{width:{size * 1.1:.0f}px;display:flex;justify-content:center}}.nm{{flex:1;white-space:nowrap}}"
           f".lv{{font-size:{size * 0.8:.0f}px;margin-right:{u:.0f}px}}"
           f".tr{{width:30%;height:{2 * u:.0f}px;background:#506058;border:{u * 0.6:.1f}px solid {p['dark']};position:relative}}"
           ".tr i{position:absolute;left:0;top:0;bottom:0}"
           f".nt{{font-size:{size * 0.7:.0f}px;color:{p['accent']}}}"
           f".pk.on{{background:{p['frame2']}}}"
           f".pk.on:before{{content:'\\25B6';font-family:{PRESS};font-size:{size * 0.6:.0f}px;color:{p['accent']};"
           f"margin-left:-{u:.0f}px}}")
    js = (f"const k=document.querySelector('.pk');window.seek=t=>{{if(k)k.classList.toggle('on',t>={pick_at});}};window.seek(0);")
    return _page(f"<div class='pt'>{head}{''.join(rows)}</div>", css, width, height, js), float(duration)


def pixel_quiz(question: str = "Which lift moves the most weight?", options: list[str] | None = None,
               answer: int = 2, reveal_at: float = 2.4, countdown: bool = True, palette: str = "fire",
               size: int = 54, y: float | None = None, duration: float = 4.0, width: int = 1080, height: int = 1920):
    """A quiz screen for a comment or retention beat: his question in a box, up to four lettered
    options, a stepped countdown bar running to reveal_at, then the right answer (answer, from 0)
    lights up and the rest grey out. Ask before the answer is shown in the video, reveal on the cut.
    """
    options = options if options is not None else ["SQUAT", "BENCH", "DEADLIFT", "OVERHEAD PRESS"]
    if not 2 <= len(options) <= 4:
        raise EditError("a quiz has 2 to 4 options")
    if not 0 <= answer < len(options):
        raise EditError("answer is the right option's number, from 0")
    if not question.strip():
        raise EditError("the quiz needs a question")
    if not 0 < reveal_at < duration:
        raise EditError("reveal_at is inside the duration")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.86)
    cy = y if y is not None else (_popup_y(width, height) if height > width else 0.5)
    opts = "".join(f"<div class='qo' data-i='{i}'><b>{'ABCD'[i]}</b>{escape(o.upper())}</div>" for i, o in enumerate(options))
    bar = "<div class='cd'><i id='cb'></i></div>" if countdown else ""
    css = (_faces() + _box_css(".qq", p, u) + _box_css(".qo", p, u) +
           f".qz{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%);"
           f"font-family:{PIXEL};font-weight:700;font-size:{size}px}}"
           f".qq{{padding:{2 * u:.0f}px {2.4 * u:.0f}px;line-height:1.25;margin-bottom:{3 * u:.0f}px;animation:qi .2s steps(4) both}}"
           f".qo{{padding:{u:.0f}px {2 * u:.0f}px;margin-bottom:{2.4 * u:.0f}px;opacity:0;animation:qi .2s steps(4) forwards}}"
           + "".join(f".qo[data-i='{i}']{{animation-delay:{0.35 + i * 0.15:.2f}s}}" for i in range(len(options))) +
           "@keyframes qi{from{opacity:1;transform:translateX(-110%)}to{opacity:1;transform:none}}"
           f".qo b{{display:inline-block;width:1.4em;color:{p['accent']};font-family:{PRESS};font-size:.7em}}"
           f".qo.ok{{background:{HP_COLOURS[0]};color:#f8f8f8;text-shadow:{u * 0.5:.0f}px {u * 0.5:.0f}px 0 {p['dark']}}}"
           f".qo.ok b{{color:#f8f8f8}}.qo.no{{filter:grayscale(1);opacity:.45!important}}"
           f".cd{{height:{1.6 * u:.0f}px;background:#506058;border:{u * 0.6:.1f}px solid {p['dark']};margin-top:{u:.0f}px}}"
           f"#cb{{display:block;height:100%;background:{p['accent']}}}")
    js = (f"const R={reveal_at},A={answer},S=0.6;const os=document.querySelectorAll('.qo'),cb=document.getElementById('cb');"
          "window.seek=t=>{const on=t>=R;os.forEach(o=>{const i=+o.dataset.i;o.classList.toggle('ok',on&&i===A);"
          "o.classList.toggle('no',on&&i!==A&&Math.floor((t-R)*8)>=2);});"
          "if(cb){const k=Math.min(Math.max((t-S)/(R-S),0),1);cb.style.width=((1-Math.floor(k*10)/10)*100)+'%';}};window.seek(0);")
    return _page(f"<div class='qz'><div class='qq'>{escape(question)}</div>{opts}{bar}</div>", css, width, height, js), float(duration)


def pixel_guide(name: str = "OATS", number: int = 1, kind: str = "CARB", sprite: str = "heart",
                stats: list | None = None, line: str = "Slow carbs before a heavy day.", palette: str = "leaf",
                size: int = 50, y: float | None = None, duration: float = 4.0, width: int = 1080, height: int = 1920):
    """A field-guide card for a thing: a food, a supplement, a piece of gear, a gym. Number and
    name, a type tag, our sprite in a window, two or three stats (stats [[label, value], ...]),
    and his one-line note typing out underneath. What-I-eat and gear reels."""
    if not name.strip():
        raise EditError("the card needs a name")
    if sprite not in SPRITES:
        raise EditError(f"sprite is one of {', '.join(SPRITES)}")
    stats = stats if stats is not None else [["KCAL", "380"], ["PROTEIN", "13 G"], ["CARBS", "68 G"]]
    if len(stats) > 4 or any(len(s) != 2 for s in stats):
        raise EditError("stats are up to 4 [label, value] pairs")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.84)
    cy = y if y is not None else (_popup_y(width, height) if height > width else 0.5)
    rows = "".join(f"<div class='st'><span>{escape(str(a).upper())}</span><span>{escape(str(b).upper())}</span></div>"
                   for a, b in stats)
    n = max(len(line), 1)
    chars = "".join(f"<i style='animation-delay:{0.9 + 0.035 * i:.3f}s'>{escape(c)}</i>" for i, c in enumerate(line))
    css = (_faces() + _box_css(".gd", p, u) +
           f".gd{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%);"
           f"box-sizing:border-box;padding:{2.4 * u:.0f}px {2.6 * u:.0f}px;font-family:{PIXEL};font-weight:700;"
           f"font-size:{size}px;animation:gi .3s steps(5) both}}"
           "@keyframes gi{from{transform:translateY(-50%) scaleY(0)}to{transform:translateY(-50%)}}"
           f".hd{{display:flex;justify-content:space-between;align-items:center;margin-bottom:{1.6 * u:.0f}px}}"
           f".no{{font-family:{PRESS};font-size:{size * 0.5:.0f}px;margin-right:{u:.0f}px}}"
           f".tg{{background:{p['accent']};color:#f8f8f8;font-family:{PRESS};font-size:{size * 0.42:.0f}px;"
           f"padding:{u * 0.6:.0f}px {u * 1.2:.0f}px;text-shadow:none}}"
           f".bd{{display:flex;gap:{2.4 * u:.0f}px;align-items:center}}"
           f".wn{{width:{size * 2.4:.0f}px;height:{size * 2.4:.0f}px;flex:none;display:flex;align-items:center;justify-content:center;"
           f"background:{p['frame2']};border:{u * 0.6:.1f}px solid {p['frame']}}}"
           f".ss{{flex:1}}.st{{display:flex;justify-content:space-between;font-size:{size * 0.8:.0f}px;line-height:1.35;"
           f"border-bottom:{max(2, u * 0.4):.0f}px dotted {p['shadow']}}}"
           f".ln{{margin-top:{1.8 * u:.0f}px;font-weight:600;font-size:{size * 0.82:.0f}px;line-height:1.3;min-height:2.6em}}"
           ".ln i{font-style:normal;opacity:0;animation:ch .01s steps(1) forwards}@keyframes ch{to{opacity:1}}")
    body = (f"<div class='gd'><div class='hd'><span><span class='no'>No.{int(number):03d}</span>{escape(name.upper())}</span>"
            f"<span class='tg'>{escape(kind.upper())}</span></div>"
            f"<div class='bd'><div class='wn'>{sprite_svg(sprite, max(3, round(size / 6)))}</div><div class='ss'>{rows}</div></div>"
            f"<div class='ln'>{chars}</div></div>")
    return _page(body, css, width, height), float(max(duration, 0.9 + 0.035 * n + 0.8))


def pixel_shop(items: list | None = None, money: float = 500, currency: str = "$", buy_at: float | None = None,
               title: str = "PRO SHOP", palette: str = "fire", size: int = 50, y: float | None = None,
               duration: float = 4.0, width: int = 1080, height: int = 1920):
    """A shop list: a money box at the top, items with prices sliding in, and from buy_at the cursor
    buys each item in turn, the money ticking down in steps. "What powerlifting costs", a meal-prep
    budget, gear. items [[name, price], ...]; money is what he starts with."""
    items = items if items is not None else [["BELT", 120], ["SLEEVES", 90], ["SINGLET", 70], ["MEET FEE", 150]]
    if not 1 <= len(items) <= 6 or any(len(i) != 2 for i in items):
        raise EditError("a shop has 1 to 6 [name, price] items")
    try:
        prices = [float(i[1]) for i in items]
    except (TypeError, ValueError):
        raise EditError("each price is a number") from None
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.84)
    cy = y if y is not None else (0.42 if height > width else 0.5)
    buy_at = buy_at if buy_at is not None else 0.6 + 0.15 * len(items) + 0.4
    rows = "".join(f"<div class='it' data-i='{k}'><span class='cu'>&#9654;</span><span class='nm'>{escape(str(n).upper())}</span>"
                   f"<span class='pr'>{escape(currency)}{float(c):,.0f}</span></div>" for k, (n, c) in enumerate(items))
    css = (_faces() + _box_css(".mb", p, u) + _box_css(".ls", p, u) +
           f".sh{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%);"
           f"font-family:{PIXEL};font-weight:700;font-size:{size}px}}"
           f".mb{{display:flex;justify-content:space-between;padding:{1.2 * u:.0f}px {2.4 * u:.0f}px;margin-bottom:{3 * u:.0f}px}}"
           f".mb b{{font-family:{PRESS};font-size:{size * 0.55:.0f}px;align-self:center}}"
           f".ls{{padding:{1.6 * u:.0f}px {2.4 * u:.0f}px}}"
           f".it{{display:flex;align-items:center;line-height:1.5;opacity:0;animation:si .2s steps(4) forwards}}"
           + "".join(f".it[data-i='{k}']{{animation-delay:{0.6 + 0.15 * k:.2f}s}}" for k in range(len(items))) +
           "@keyframes si{from{opacity:1;transform:translateX(-30%)}to{opacity:1;transform:none}}"
           f".cu{{width:1.2em;font-size:.7em;color:{p['accent']};visibility:hidden}}.nm{{flex:1}}"
           f".it.sold .nm,.it.sold .pr{{text-decoration:line-through;color:{p['shadow']}}}"
           f".it.on .cu{{visibility:visible}}#mo.low{{color:{HP_COLOURS[2]}}}")
    js = (f"const P={json.dumps(prices)},M={float(money)},B={buy_at},G=0.45,C={json.dumps(currency)};"
          "const its=document.querySelectorAll('.it'),mo=document.getElementById('mo');"
          "window.seek=t=>{let spent=0;its.forEach((e,i)=>{const at=B+i*G;const sold=t>=at+0.2;"
          "e.classList.toggle('on',t>=at&&!sold);e.classList.toggle('sold',sold);"
          "if(t>=at){const k=Math.min((t-at)/0.3,1);spent+=P[i]*Math.floor(k*5)/5;}});"
          "const left=M-spent;mo.textContent=C+Math.round(left).toLocaleString('en-US');mo.classList.toggle('low',left<0.2*M);};"
          "window.seek(0);")
    body = (f"<div class='sh'><div class='mb'><b>{escape(title.upper())}</b><span id='mo'></span></div>"
            f"<div class='ls'>{rows}</div></div>")
    end = buy_at + len(items) * 0.45 + 0.8
    return _page(body, css, width, height, js), float(max(duration, end))


def pixel_transform(before: str = "DAY 1", after: str = "DAY 365", at: float = 0.4, swaps: int = 8,
                    burst_at: float = 2.4, palette: str = "fire", size: int = 110, y: float = 0.22,
                    duration: float = 4.0, width: int = 1080, height: int = 1920):
    """The transformation reveal: two labels swap back and forth, faster and faster, with the frame
    flashing, then a white burst and the new label holds with sparkles. Put it over a before shot
    cutting to the after shot on burst_at (the cut goes there; cut_at in the arsenal)."""
    if not before.strip() or not after.strip():
        raise EditError("transform needs a before and an after label")
    if not 2 <= swaps <= 20 or not at < burst_at < duration:
        raise EditError("swaps is 2 to 20, and at < burst_at < duration")
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    # swap times speed up towards the burst: gaps shrink geometrically
    gaps = [0.6 ** i for i in range(swaps)]
    scale = (burst_at - at) / sum(gaps)
    times, t = [], at
    for g in gaps:
        t += g * scale
        times.append(round(t, 3))
    u = max(3.0, size / 14)
    stars = "".join(f"<i style='left:{50 + 34 * math.cos(a):.1f}%;top:{50 + 60 * math.sin(a):.1f}%'></i>"
                    for a in [2 * math.pi * k / 8 for k in range(8)])
    css = (_faces() +
           f".lb{{position:absolute;left:50%;top:{y * 100:.1f}%;transform:translate(-50%,-50%);font-family:{PRESS};"
           f"font-size:{size * 0.6:.0f}px;color:#f8f8f8;white-space:nowrap;"
           f"text-shadow:{u:.0f}px {u:.0f}px 0 {p['dark']},-{u * 0.5:.0f}px 0 0 {p['dark']},0 -{u * 0.5:.0f}px 0 {p['dark']}}}"
           f"#af{{color:{p['frame2']}}}"
           "#fl{position:absolute;inset:0;background:#fff;opacity:0}"
           f".st{{position:absolute;left:50%;top:{y * 100:.1f}%;width:{size * 4:.0f}px;height:{size * 1.6:.0f}px;transform:translate(-50%,-50%)}}"
           f".st i{{position:absolute;width:{size * 0.22:.0f}px;height:{size * 0.22:.0f}px;margin:-{size * 0.11:.0f}px;"
           "background:linear-gradient(#f8f0a0,#f8f0a0) center/34% 100% no-repeat,linear-gradient(#f8f0a0,#f8f0a0) center/100% 34% no-repeat;"
           "visibility:hidden}")
    js = (f"const T={json.dumps(times)},A={at},X={burst_at};const b=document.getElementById('bf'),a=document.getElementById('af'),"
          "f=document.getElementById('fl'),ss=document.querySelectorAll('.st i');"
          "window.seek=t=>{let n=0;for(const s of T)if(t>=s)n++;const done=t>=X;"
          "const show=t>=A;b.style.visibility=show&&!done&&n%2===0?'visible':'hidden';"
          "a.style.visibility=show&&(done||n%2===1)?'visible':'hidden';"
          "let fo=0;if(done&&t<X+0.5)fo=1-Math.floor((t-X)/0.5*4)/4;else if(show&&!done){const near=T.some(s=>t>=s&&t<s+0.04);fo=near?0.5:0;}"
          "f.style.opacity=fo;ss.forEach((s,i)=>s.style.visibility=(done&&t>X+0.2&&Math.floor(t*6+i)%3!==0)?'visible':'hidden');};"
          "window.seek(0);")
    body = (f"<div id='fl'></div><div class='lb' id='bf'>{escape(before.upper())}</div>"
            f"<div class='lb' id='af'>{escape(after.upper())}</div><div class='st'>{stars}</div>")
    return _page(body, css, width, height, js), float(duration)


def pixel_save(line: str = "Save this for leg day?", done: str = "SAVED!", at: float = 0.8, fill: float = 1.0,
               palette: str = "fire", size: int = 52, y: float | None = None, duration: float = 3.2,
               width: int = 1080, height: int = 1920):
    """The save screen as a call to action: his line in a box, a save bar filling in steps from
    `at` over `fill` seconds, then `done` flashes in. Teaching reels get saved far more than others
    (see the instagram-insights study), so this asks for the save on a value beat."""
    if not line.strip() or not done.strip():
        raise EditError("the save screen needs a line and a done word")
    if fill <= 0 or at < 0:
        raise EditError("fill is above 0 and at is 0 or more")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.84)
    cy = y if y is not None else (_popup_y(width, height) if height > width else 0.5)
    css = (_faces() + _box_css(".sv", p, u) +
           f".sv{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%);"
           f"box-sizing:border-box;padding:{2.4 * u:.0f}px {2.6 * u:.0f}px;font-family:{PIXEL};font-weight:700;"
           f"font-size:{size}px;line-height:1.25;animation:sa .25s steps(4) both}}"
           "@keyframes sa{from{transform:translateY(-50%) scaleY(0)}to{transform:translateY(-50%)}}"
           f".bar{{display:flex;gap:{u * 0.6:.0f}px;margin-top:{2 * u:.0f}px;height:{2.4 * u:.0f}px}}"
           f".bar i{{flex:1;background:{p['shadow']}}}.bar i.on{{background:{p['accent']}}}"
           f".dn{{font-family:{PRESS};font-size:{size * 0.6:.0f}px;color:{p['accent']};margin-top:{1.6 * u:.0f}px;visibility:hidden}}")
    cells = "".join("<i></i>" for _ in range(12))
    js = (f"const A={at},F={fill};const cs=document.querySelectorAll('.bar i'),dn=document.querySelector('.dn');"
          "window.seek=t=>{const k=Math.min(Math.max((t-A)/F,0),1);const n=Math.floor(k*cs.length);"
          "cs.forEach((c,i)=>c.classList.toggle('on',i<n));"
          "dn.style.visibility=(k>=1&&Math.floor((t-A-F)*6)%2===0)||t>A+F+0.6?'visible':'hidden';};window.seek(0);")
    body = (f"<div class='sv'>{escape(line)}<div class='bar'>{cells}</div>"
            f"<div class='dn'>{escape(done.upper())}</div></div>")
    return _page(body, css, width, height, js), float(max(duration, at + fill + 1.0))


def pixel_continue(word: str = "CONTINUE?", start: int = 9, per: float = 0.45, line: str = "",
                   palette: str = "fire", size: int = 120, y: float = 0.36, duration: float | None = None,
                   width: int = 1080, height: int = 1920):
    """The arcade continue screen for the end of a video: the word blinks and a number counts down
    from `start`, one step every `per` seconds. With line, his words sit under it ("Watch it again
    and count the reps."). Made to loop back to the start, so it serves the next-loop beat."""
    if not word.strip() or not 1 <= start <= 20 or per <= 0:
        raise EditError("continue needs a word, start 1 to 20 and per above 0")
    p = _pal(palette)
    u = max(3.0, size / 16)
    total = float(duration if duration is not None else (start + 1) * per + 0.3)
    sub = (f"<div class='ln'>{escape(line)}</div>" if line.strip() else "")
    css = (_faces() +
           f".cn{{position:absolute;left:0;right:{(1 - rail() + 0.01) * 100 if height > width else 0:.1f}%;top:{y * 100:.1f}%;"
           f"transform:translateY(-50%);text-align:center;font-family:{PRESS};color:#f8f8f8;"
           f"text-shadow:{u:.0f}px {u:.0f}px 0 {p['dark']},-{u * 0.5:.0f}px 0 0 {p['dark']}}}"
           f".wd{{font-size:{size * 0.42:.0f}px}}.nb{{font-size:{size:.0f}px;color:{p['frame2']};margin-top:{u * 2:.0f}px}}"
           f".ln{{font-family:{PIXEL};font-weight:700;font-size:{size * 0.4:.0f}px;margin-top:{u * 3:.0f}px;padding:0 6%}}")
    js = (f"const S={int(start)},P={per};const wd=document.querySelector('.wd'),nb=document.querySelector('.nb');"
          "window.seek=t=>{const n=Math.max(S-Math.floor(t/P),0);nb.textContent=n;"
          "wd.style.visibility=Math.floor(t*2.5)%2===0?'visible':'hidden';};window.seek(0);")
    body = f"<div class='cn'><div class='wd'>{escape(word.upper())}</div><div class='nb'></div>{sub}</div>"
    return _page(body, css, width, height, js), total


def pixel_charge(label: str = "POWER", at: float = 0.2, full_at: float = 2.0, max_word: str = "MAX!",
                 segments: int = 10, palette: str = "fire", size: int = 48, x: float = 0.08, y: float = 0.30,
                 duration: float = 3.0, width: int = 1080, height: int = 1920):
    """A power meter that charges through a grind: segments light from `at` to `full_at` (put it on
    lockout, cut_at in the arsenal), colour stepping green, yellow, red, then `max_word` flashes.
    Sits upper left, clear of the buttons."""
    if not 4 <= segments <= 20 or not 0 <= at < full_at < duration:
        raise EditError("segments is 4 to 20, and 0 <= at < full_at < duration")
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    u = max(3.0, size / 8)
    cells = "".join(f"<i data-k='{(k + 1) / segments:.4f}'></i>" for k in range(segments))
    css = (_faces() + _box_css(".pc", p, u) +
           f".pc{{position:absolute;left:{x * 100:.1f}%;top:{y * 100:.1f}%;padding:{1.4 * u:.0f}px {2 * u:.0f}px;"
           f"font-family:{PRESS};font-size:{size * 0.5:.0f}px;animation:pa .2s steps(3) both}}"
           "@keyframes pa{from{opacity:0}to{opacity:1}}"
           f".mt{{display:flex;gap:{u * 0.5:.0f}px;margin-top:{u:.0f}px;height:{size:.0f}px;align-items:flex-end}}"
           f".mt i{{width:{size * 0.34:.0f}px;background:#506058}}"
           f".mx{{font-family:{PRESS};font-size:{size * 0.8:.0f}px;color:{HP_COLOURS[2]};margin-left:{u:.0f}px;visibility:hidden}}"
           f".row{{display:flex;align-items:flex-end}}")
    js = (f"const A={at},F={full_at},C={json.dumps(HP_COLOURS)};const cs=document.querySelectorAll('.mt i'),mx=document.querySelector('.mx');"
          "cs.forEach((c,i)=>c.style.height=(35+65*(i+1)/cs.length)+'%');"
          "window.seek=t=>{const k=Math.min(Math.max((t-A)/(F-A),0),1);"
          "cs.forEach(c=>{const on=+c.dataset.k<=k+1e-6;const v=+c.dataset.k;"
          "c.style.background=on?(v<=.5?C[0]:v<=.8?C[1]:C[2]):'#506058';});"
          "mx.style.visibility=k>=1&&Math.floor((t-F)*8)%2===0?'visible':'hidden';};window.seek(0);")
    body = (f"<div class='pc'>{escape(label.upper())}<div class='row'><div class='mt'>{cells}</div>"
            f"<span class='mx'>{escape(max_word.upper())}</span></div></div>")
    return _page(body, css, width, height, js), float(duration)


STATUS_TONES = {"red": "#e05038", "blue": "#4878d8", "purple": "#a050c0", "yellow": "#d8a820",
                "grey": "#788088", "green": "#48a058"}


def pixel_status(name: str = "MICHAEL", status: str = "SORE", tone: str = "purple", at: float = 0.5,
                 palette: str = "fire", size: int = 52, y: float | None = None, duration: float = 3.0,
                 width: int = 1080, height: int = 1920):
    """A status tag for a low point: his name box, then at `at` a coloured tag drops in beside it with
    his word for how he feels (SORE, TIRED, SICK, STUCK). Calm; sits in the pop-up slot."""
    if not name.strip() or not status.strip() or not 0 <= at < duration:
        raise EditError("status needs a name, a status word and 0 <= at < duration")
    if tone not in STATUS_TONES:
        raise EditError(f"tone is one of {', '.join(STATUS_TONES)}")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, _ = _side_box(width, height, 0.84)
    cy = y if y is not None else (_popup_y(width, height) if height > width else 0.5)
    css = (_faces() + _box_css(".nm", p, u) +
           f".row{{position:absolute;left:{lft:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%);display:flex;"
           f"align-items:center;gap:{2 * u:.0f}px}}"
           f".nm{{padding:{1.4 * u:.0f}px {2.4 * u:.0f}px;font-family:{PRESS};font-size:{size * 0.55:.0f}px;"
           "animation:na .2s steps(3) both}@keyframes na{from{opacity:0}to{opacity:1}}"
           f".tg{{background:{STATUS_TONES[tone]};color:#f8f8f8;font-family:{PRESS};font-size:{size * 0.5:.0f}px;"
           f"padding:{u:.0f}px {1.6 * u:.0f}px;border:{u * 0.6:.0f}px solid {p['dark']};"
           f"box-shadow:0 {u:.0f}px 0 rgba(0,0,0,.3);visibility:hidden}}")
    js = (f"const A={at};const tg=document.querySelector('.tg');"
          "window.seek=t=>{const k=t-A;tg.style.visibility=k>=0?'visible':'hidden';"
          f"tg.style.transform='translateY('+(k>=0&&k<0.15?-Math.round((0.15-k)/0.05)*{u:.1f}:0)+'px)';}};"
          "window.seek(0);")
    body = (f"<div class='row'><div class='nm'>{escape(name.upper())}</div>"
            f"<div class='tg'>{escape(status.upper())}</div></div>")
    return _page(body, css, width, height, js), float(duration)


def pixel_dots(line: str = "", dots: int = 3, at: float = 0.3, per: float = 0.5, palette: str = "fire",
               size: int = 56, y: float | None = None, duration: float | None = None,
               width: int = 1080, height: int = 1920):
    """The silent text box: a box opens and dots type one at a time, every `per` seconds, then his
    line (if any) replaces them. For the quiet second after a miss or bad news: "..." then
    "Not today." Slow on purpose; sits in the text-box slot."""
    if not 1 <= dots <= 6 or per <= 0 or at < 0:
        raise EditError("dots is 1 to 6, per above 0 and at 0 or more")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.84)
    from .placement import dialogue_y
    cy = y if y is not None else dialogue_y(width, height)
    end_dots = at + dots * per
    total = float(duration if duration is not None else end_dots + (1.8 if line.strip() else 0.8))
    css = (_faces() + _box_css(".db", p, u) +
           f".db{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%);"
           f"box-sizing:border-box;min-height:{size * 2.2:.0f}px;padding:{2.4 * u:.0f}px {2.6 * u:.0f}px;"
           f"font-family:{PIXEL};font-weight:700;font-size:{size}px;line-height:1.25;animation:da .25s steps(4) both}}"
           "@keyframes da{from{transform:translateY(-50%) scaleY(0)}to{transform:translateY(-50%)}}")
    js = (f"const A={at},P={per},N={int(dots)},L={json.dumps(line)},E={end_dots};const tx=document.getElementById('dt');"
          "window.seek=t=>{if(L&&t>=E+0.3){tx.textContent=L.slice(0,Math.floor((t-E-0.3)*30));return;}"
          "const n=Math.min(Math.max(Math.floor((t-A)/P)+1,0),N);tx.textContent=t<A?'':'.'.repeat(n);};window.seek(0);")
    body = "<div class='db'><span id='dt'></span></div>"
    return _page(body, css, width, height, js), total


def pixel_timing(word: str = "GOOD LIFT", label: str = "", at: float = 1.4, sweep: float = 0.7,
                 zone: tuple | list = (0.62, 0.78), palette: str = "fire", size: int = 48, y: float = 0.24,
                 duration: float = 2.8, width: int = 1080, height: int = 1920):
    """A timing meter for a lift: a cursor sweeps back and forth across a bar with a green window
    and stops inside it at `at` (put that on lockout; cut_at in the arsenal), then `word` flashes.
    Upper left, clear of the buttons."""
    lo, hi = (float(v) for v in zone)
    if not word.strip() or not 0 <= lo < hi <= 1 or sweep <= 0 or not 0 < at < duration:
        raise EditError("timing needs a word, a zone inside 0..1, sweep above 0 and 0 < at < duration")
    p = _pal(palette)
    sw, _, _ = _stage(width, height)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.7)
    stop = (lo + hi) / 2
    head = f"<div class='lb'>{escape(label.upper())}</div>" if label.strip() else ""
    css = (_faces() + _box_css(".tm", p, u) +
           f".tm{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;box-sizing:border-box;"
           f"padding:{1.6 * u:.0f}px {2 * u:.0f}px;font-family:{PRESS};font-size:{size * 0.5:.0f}px;"
           "animation:ta .2s steps(3) both}@keyframes ta{from{opacity:0}to{opacity:1}}"
           f".tr{{position:relative;height:{size * 0.7:.0f}px;background:#506058;margin-top:{u:.0f}px}}"
           f".zn{{position:absolute;top:0;bottom:0;left:{lo * 100:.1f}%;width:{(hi - lo) * 100:.1f}%;background:{HP_COLOURS[0]}}}"
           f".cu{{position:absolute;top:-{u:.0f}px;bottom:-{u:.0f}px;width:{u * 1.6:.0f}px;margin-left:-{u * 0.8:.0f}px;"
           f"background:{p['dark']}}}"
           f".wd{{margin-top:{1.4 * u:.0f}px;font-size:{size * 0.75:.0f}px;color:{p['accent']};visibility:hidden}}")
    js = (f"const A={at},S={sweep},Z={stop:.4f};const cu=document.querySelector('.cu'),wd=document.querySelector('.wd');"
          # the sweep is phased so the cursor is at the window's middle exactly at A, moving right
          "const D=Z*S-A;const pos=t=>{const k=((((t+D)/S)%2)+2)%2;return k<1?k:2-k;};"
          "window.seek=t=>{const x=t>=A?Z:Math.round(pos(t)*24)/24;cu.style.left=(x*100)+'%';"
          "wd.style.visibility=t>=A&&(Math.floor((t-A)*8)%2===0||t>A+0.5)?'visible':'hidden';};window.seek(0);")
    body = (f"<div class='tm'>{head}<div class='tr'><div class='zn'></div><div class='cu'></div></div>"
            f"<div class='wd'>{escape(word.upper())}</div></div>")
    return _page(body, css, width, height, js), float(duration)


def pixel_plates(plates: list | None = None, bar: float = 20, unit: str = "KG", at: float = 0.3, per: float = 0.35,
                 palette: str = "fire", size: int = 64, y: float = 0.30, duration: float | None = None,
                 width: int = 1080, height: int = 1920):
    """Loading the bar: a pixel barbell, then one plate per side every `per` seconds (heaviest first)
    while the total counts up beside it (bar plus both sides), ending on the number. For the weight
    reveal before a heavy set."""
    plates = [25, 25, 20] if plates is None else [float(v) for v in plates]
    if not 1 <= len(plates) <= 8 or any(v <= 0 for v in plates) or bar < 0 or per <= 0 or at < 0:
        raise EditError("plates is 1 to 8 weights above 0, bar 0 or more, per above 0")
    p = _pal(palette)
    u = max(3.0, size / 10)
    sw, _, _ = _stage(width, height)
    reach = (rail() - 0.02 if height > width else 0.96) * sw
    lft = sw * 0.05
    span = min(reach - lft, size * 10)
    colours = {25: "#e03838", 20: "#3868d0", 15: "#e8c030", 10: "#40a050", 5: "#f0f0f0"}
    ph = [size * (0.9 + min(v, 25) / 25 * 1.3) for v in plates]
    pw = size * 0.42
    side = len(plates) * (pw + u)
    sleeve = side + size * 0.3
    mid = max(span - 2 * sleeve - 2 * u * 4, size)
    total_end = at + len(plates) * per
    total = float(duration if duration is not None else total_end + 1.5)
    steps = [bar + 2 * sum(plates[:k]) for k in range(len(plates) + 1)]
    fmt = lambda v: f"{v:g}"
    def plate(i, v, side_):
        c = colours.get(int(v), p["accent"])
        return (f"<i class='pl' data-k='{i}' style='height:{ph[i]:.0f}px;width:{pw:.0f}px;background:{c};"
                f"order:{i if side_ == 'r' else len(plates) - i}'></i>")
    left = "".join(plate(i, v, "l") for i, v in enumerate(plates))
    right = "".join(plate(i, v, "r") for i, v in enumerate(plates))
    css = (_faces() +
           f".bb{{position:absolute;left:{lft:.0f}px;width:{span:.0f}px;top:{y * 100:.1f}%;transform:translateY(-50%)}}"
           f".rk{{display:flex;align-items:center;justify-content:center;height:{max(ph) + 2 * u:.0f}px}}"
           f".sd{{display:flex;align-items:center;gap:{u:.0f}px;width:{sleeve:.0f}px;height:{size * 0.22:.0f}px;"
           f"background:#a8a8b0;border:{u * 0.5:.0f}px solid {p['dark']}}}.sd.l{{justify-content:flex-end}}"
           f".sh{{width:{mid:.0f}px;height:{size * 0.14:.0f}px;background:#c8c8d0;border:{u * 0.5:.0f}px solid {p['dark']}}}"
           f".cl{{width:{u * 2:.0f}px;height:{size * 0.5:.0f}px;background:#707078;border:{u * 0.5:.0f}px solid {p['dark']}}}"
           f".pl{{flex:none;border:{u * 0.5:.0f}px solid {p['dark']};visibility:hidden}}"
           f".tt{{text-align:center;font-family:{PRESS};font-size:{size * 0.8:.0f}px;color:#f8f8f8;margin-top:{u * 2:.0f}px;"
           f"text-shadow:{u * 0.6:.0f}px {u * 0.6:.0f}px 0 {p['dark']}}}")
    js = (f"const A={at},P={per},S={json.dumps([fmt(v) for v in steps])},U={json.dumps(unit.upper())};"
          "const ps=document.querySelectorAll('.pl'),tt=document.querySelector('.tt');"
          "window.seek=t=>{const n=Math.min(Math.max(Math.floor((t-A)/P)+1,0),S.length-1);"
          "ps.forEach(e=>e.style.visibility=+e.dataset.k<n?'visible':'hidden');tt.textContent=S[n]+' '+U;};window.seek(0);")
    body = (f"<div class='bb'><div class='rk'><div class='sd l'>{left}</div><div class='cl'></div>"
            f"<div class='sh'></div><div class='cl'></div><div class='sd'>{right}</div></div><div class='tt'></div></div>")
    return _page(body, css, width, height, js), total


def pixel_rewind(start: str = "0:24", word: str = "REWIND", line: str = "", per: float = 0.04,
                 palette: str = "fire", size: int = 72, y: float = 0.20, duration: float | None = None,
                 width: int = 1080, height: int = 1920):
    """A rewind to loop the video: double arrows blink beside `word` while a clock counts down from
    `start` (m:ss, the video's length) to 0:00, one second every `per` seconds, then holds on 0:00.
    With line, his words sit under it ("Watch the bar path this time."). Put it on the last second so the
    video ends where it starts; serves the next-loop beat."""
    try:
        m, s = (int(v) for v in start.split(":"))
    except ValueError:
        raise EditError("start is minutes:seconds, such as 0:24") from None
    secs = m * 60 + s
    if not word.strip() or not 1 <= secs <= 3600 or s >= 60 or per <= 0:
        raise EditError("rewind needs a word, start from 0:01 to 60:00 and per above 0")
    p = _pal(palette)
    u = max(3.0, size / 14)
    total = float(duration if duration is not None else secs * per + 0.9)
    sub = f"<div class='ln'>{escape(line)}</div>" if line.strip() else ""
    css = (_faces() +
           f".rw{{position:absolute;left:5%;right:{(1 - rail() + 0.02) * 100 if height > width else 5:.1f}%;top:{y * 100:.1f}%;"
           f"font-family:{PRESS};color:#f8f8f8;text-shadow:{u:.0f}px {u:.0f}px 0 {p['dark']}}}"
           f".hd{{display:flex;align-items:center;gap:{u * 3:.0f}px;font-size:{size * 0.5:.0f}px}}"
           f".ar{{color:{p['accent']};font-size:{size * 0.6:.0f}px;letter-spacing:-{u:.0f}px}}"
           f".ck{{font-size:{size:.0f}px;margin-top:{u * 2:.0f}px}}"
           f".ln{{font-family:{PIXEL};font-weight:700;font-size:{size * 0.45:.0f}px;margin-top:{u * 3:.0f}px}}")
    js = (f"const N={secs},P={per};const ar=document.querySelector('.ar'),ck=document.querySelector('.ck');"
          "window.seek=t=>{const n=Math.max(N-Math.floor(t/P),0);"
          "ck.textContent=Math.floor(n/60)+':'+String(n%60).padStart(2,'0');"
          "ar.style.visibility=n>0?(Math.floor(t*5)%2===0?'visible':'hidden'):'visible';};window.seek(0);")
    body = (f"<div class='rw'><div class='hd'><span class='ar'>&#9664;&#9664;</span>"
            f"<span>{escape(word.upper())}</span></div><div class='ck'></div>{sub}</div>")
    return _page(body, css, width, height, js), total


def pixel_record(title: str = "BEST TOTAL", scores: list | None = None, new: list | None = None, at: float = 1.0,
                 palette: str = "fire", size: int = 50, y: float | None = None, duration: float = 3.6,
                 width: int = 1080, height: int = 1920):
    """A high-score table for a PR: his earlier bests listed ([[label, value], ...], best first), then
    at `at` the rows step down one place and `new` ([label, value]) drops into first, blinking in the
    accent colour. For the payoff beat; sits in the pop-up slot."""
    scores = [["2025", "780 KG"], ["2024", "742 KG"], ["2023", "701 KG"]] if scores is None else scores
    new = ["2026", "811 KG"] if new is None else new
    if not title.strip() or not 1 <= len(scores) <= 5 or len(new) != 2 or any(len(r) != 2 for r in scores):
        raise EditError("record needs a title, 1 to 5 [label, value] scores and new as [label, value]")
    if not 0 <= at < duration:
        raise EditError("0 <= at < duration")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.8)
    cy = y if y is not None else (_popup_y(width, height) if height > width else 0.5)
    rh = size * 1.35
    rows = [new] + [list(r) for r in scores]
    html_rows = "".join(f"<div class='r{' nw' if i == 0 else ''}' data-i='{i}'><b class='k'></b>"
                        f"<span>{escape(str(a).upper())}</span><span class='v'>{escape(str(b).upper())}</span></div>"
                        for i, (a, b) in enumerate(rows))
    css = (_faces() + _box_css(".hs", p, u) +
           f".hs{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%);"
           f"box-sizing:border-box;padding:{2 * u:.0f}px {2.4 * u:.0f}px;font-family:{PRESS};font-size:{size * 0.55:.0f}px;"
           "animation:ha .25s steps(4) both}@keyframes ha{from{transform:translateY(-50%) scaleY(0)}to{transform:translateY(-50%)}}"
           f".tt{{color:{p['accent']};margin-bottom:{u * 1.5:.0f}px}}"
           f".ls{{position:relative;height:{rh * len(scores):.0f}px;overflow:hidden}}"
           f".r{{position:absolute;left:0;right:0;height:{rh:.0f}px;display:flex;align-items:center;gap:{u * 2:.0f}px}}"
           ".r .v{margin-left:auto}.r .k{width:3ch}"
           f".r.nw{{color:{p['accent']}}}")
    js = (f"const A={at},RH={rh:.1f},N={len(scores)};const rs=[...document.querySelectorAll('.r')];"
          "window.seek=t=>{const k=t<A?0:Math.min(Math.floor((t-A)/0.08)+1,4)/4;"
          "rs.forEach(r=>{const i=+r.dataset.i;let pos;"
          "if(i===0){pos=-(1-k)*RH*1.2;r.style.visibility=t<A?'hidden':(k<1||Math.floor((t-A)*6)%2===0||t>A+1.2?'visible':'hidden');}"
          "else{pos=(i-1+k)*RH;r.style.visibility=pos<N*RH-1?'visible':'hidden';}"
          "r.style.top=pos+'px';const rank=i===0?1:(t<A?i:i+1);r.querySelector('.k').textContent=rank+'.';});};"
          "window.seek(0);")
    body = f"<div class='hs'><div class='tt'>{escape(title.upper())}</div><div class='ls'>{html_rows}</div></div>"
    return _page(body, css, width, height, js), float(duration)


def pixel_quest(goal: str = "Bench 140 kg by March", head: str = "NEW GOAL", reward: str = "", by: str = "",
                palette: str = "fire", size: int = 54, y: float | None = None, duration: float = 3.5,
                width: int = 1080, height: int = 1920):
    """A quest-log card for a hook or the stakes: a header tab (NEW GOAL), his goal in his words and an
    optional deadline and reward row. Up in 0.2 s, so it reads on frame 1 with --frame1. Sits in the
    hook slot on a vertical frame, left of the buttons."""
    if not goal.strip() or not head.strip():
        raise EditError("the quest card needs a goal and a header")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.84)
    if y is None:
        from .placement import SLOTS
        a, b = SLOTS["hook"].y
        y = (a + b) / 2 if height > width else 0.3
    rows = "".join(f"<div class='rw'><span class='k'>{escape(k)}</span><span>{escape(v)}</span></div>"
                   for k, v in (("BY", by), ("REWARD", reward)) if v.strip())
    css = (_faces() + _box_css(".qc", p, u) +
           f".wrap{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;transform:translateY(-50%)}}"
           f".tab{{display:inline-block;background:{p['frame']};color:#f8f8f8;font-family:{PRESS};"
           f"font-size:{size * 0.42:.0f}px;padding:{u:.0f}px {1.6 * u:.0f}px;margin:0 0 {u * 2.4:.0f}px {u * 2:.0f}px;"
           "position:relative;z-index:1;animation:qa .2s steps(2) both}"
           f".qc{{padding:{2.2 * u:.0f}px {2.6 * u:.0f}px;font-family:{PIXEL};font-weight:700;font-size:{size}px;"
           "line-height:1.2;animation:qa .2s steps(3) both}@keyframes qa{from{opacity:0}to{opacity:1}}"
           f".rw{{display:flex;gap:{u * 2:.0f}px;font-size:{size * 0.62:.0f}px;margin-top:{u * 1.2:.0f}px}}"
           f".k{{font-family:{PRESS};font-size:{size * 0.36:.0f}px;color:{p['accent']};align-self:center;min-width:6ch}}"
           f".gl::before{{content:'\\25B6';color:{p['accent']};margin-right:{u * 1.5:.0f}px;font-size:{size * 0.6:.0f}px}}")
    body = (f"<div class='wrap'><div class='tab'>{escape(head.upper())}</div>"
            f"<div class='qc'><div class='gl'>{escape(goal)}</div>{rows}</div></div>")
    js = "window.seek=t=>{};"
    return _page(body, css, width, height, js), float(duration)


def pixel_freeze(label: str = "Yep. That's me.", at: float = 0.0, word: str = "PAUSE", palette: str = "fire",
                 size: int = 56, duration: float = 2.5, width: int = 1080, height: int = 1920):
    """A pause screen for a joke: a stepped pixel frame closes in round the picture, a PAUSE tag blinks
    top left, and his label types into a box low left ("Yep. That's me."). Put it over a frozen frame
    or a held shot; the picture itself is not touched."""
    if not label.strip() or not word.strip() or not 0 <= at < duration:
        raise EditError("the pause screen needs a label, a word and 0 <= at < duration")
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.7)
    from .placement import dialogue_y
    cy = dialogue_y(width, height)
    bw = round(sw * 0.035)
    css = (_faces() + _box_css(".lb", p, u) +
           f".fr{{position:absolute;inset:0;box-sizing:border-box;border:0 solid {p['dark']};opacity:.85}}"
           f".pz{{position:absolute;left:5%;top:{0.12 * 100 if height > width else 6:.0f}%;font-family:{PRESS};"
           f"font-size:{size * 0.55:.0f}px;color:#f8f8f8;background:{p['frame']};padding:{u:.0f}px {1.6 * u:.0f}px}}"
           f".lb{{position:absolute;left:{lft:.0f}px;max-width:{w:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%);"
           f"padding:{2 * u:.0f}px {2.4 * u:.0f}px;font-family:{PIXEL};font-weight:700;font-size:{size}px}}")
    js = (f"const A={at},L={json.dumps(label)},B={bw};const fr=document.querySelector('.fr'),pz=document.querySelector('.pz'),"
          "lb=document.querySelector('.lb'),tx=document.getElementById('lt');"
          "window.seek=t=>{const k=t-A;const s=Math.min(Math.max(Math.floor(k/0.05)+1,0),4)/4;"
          "fr.style.borderWidth=(s*B)+'px';pz.style.visibility=k>=0&&(Math.floor(k*3)%2===0)?'visible':'hidden';"
          "lb.style.visibility=k>=0.2?'visible':'hidden';tx.textContent=L.slice(0,Math.max(0,Math.floor((k-0.2)*28)));};"
          "window.seek(0);")
    body = (f"<div class='fr'></div><div class='pz'>&#10074;&#10074; {escape(word.upper())}</div>"
            f"<div class='lb'><span id='lt'></span></div>")
    return _page(body, css, width, height, js), float(duration)


def pixel_trade(line: str = "Send this to your lifting partner.", give: str = "YOU", get: str = "PARTNER",
                sprite: str = "dumbbell", at: float = 0.4, travel: float = 0.8, palette: str = "fire",
                size: int = 50, y: float | None = None, duration: float = 3.2,
                width: int = 1080, height: int = 1920):
    """A trade screen as a share ask: two name boxes, and one of our sprites hops from the first to the
    second in steps from `at` over `travel` seconds, then his line types in under them. For the
    call-to-action beat when the ask is to send the reel to someone."""
    if not line.strip() or not give.strip() or not get.strip() or travel <= 0 or not 0 <= at < duration:
        raise EditError("the trade screen needs a line, two names, travel above 0 and 0 <= at < duration")
    if sprite not in SPRITES:
        raise EditError(f"sprite is one of {', '.join(SPRITES)}")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.84)
    cy = y if y is not None else (_popup_y(width, height) if height > width else 0.5)
    spr = sprite_svg(sprite, u * 1.6)
    css = (_faces() + _box_css(".nb", p, u) + _box_css(".ln", p, u) +
           f".tw{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%)}}"
           f".rw{{position:relative;display:flex;justify-content:space-between;align-items:center;height:{size * 2.6:.0f}px}}"
           f".nb{{padding:{1.4 * u:.0f}px {2 * u:.0f}px;font-family:{PRESS};font-size:{size * 0.5:.0f}px;"
           "animation:ta .2s steps(3) both}@keyframes ta{from{opacity:0}to{opacity:1}}"
           ".sp{position:absolute;top:50%;z-index:2;transform:translate(-50%,-50%)}"
           f".ln{{margin-top:{u * 2:.0f}px;padding:{2 * u:.0f}px {2.4 * u:.0f}px;font-family:{PIXEL};font-weight:700;"
           f"font-size:{size}px;min-height:{size * 1.3:.0f}px;visibility:hidden}}")
    js = (f"const A={at},T={travel},R={size * 1.4:.0f},L={json.dumps(line)};const sp=document.querySelector('.sp'),ln=document.querySelector('.ln'),"
          "tx=document.getElementById('tt');"
          "window.seek=t=>{const k=Math.min(Math.max((t-A)/T,0),1);const s=Math.round(k*8)/8;"
          "sp.style.left=(12+76*s)+'%';sp.style.marginTop=(-Math.sin(s*Math.PI)*60-(s>=1?R:0))+'px';"
          "sp.style.visibility=t>=A&&k<1?'visible':(k>=1?'visible':'hidden');"
          "const r=t-A-T-0.1;ln.style.visibility=r>=0?'visible':'hidden';tx.textContent=L.slice(0,Math.max(0,Math.floor(r*30)));};"
          "window.seek(0);")
    body = (f"<div class='tw'><div class='rw'><div class='nb'>{escape(give.upper())}</div><div class='sp'>{spr}</div>"
            f"<div class='nb'>{escape(get.upper())}</div></div><div class='ln'><span id='tt'></span></div></div>")
    return _page(body, css, width, height, js), float(max(duration, at + travel + 0.2 + len(line) / 30 + 0.8))


def pixel_stamp(word: str = "CLEARED", at: float = 0.3, tilt: float = -8, colour: str = "#e03838",
                size: int = 120, x: float = 0.42, y: float = 0.30, duration: float = 2.4,
                width: int = 1080, height: int = 1920):
    """A stamp for a payoff: `word` in a thick pixel frame drops from large to its size in three hard
    steps at `at`, tilted by `tilt` degrees, with a one-frame shake, then holds. Put it over a goal card
    or a lift's last frame (CLEARED, DONE, PR, GOOD LIFT). Centred at x, y; kept left of the buttons."""
    if not word.strip() or not 0 <= at < duration or not -30 <= tilt <= 30:
        raise EditError("the stamp needs a word, 0 <= at < duration and tilt from -30 to 30")
    sw, sh, _ = _stage(width, height)
    u = max(4.0, size / 12)
    reach = rail() - 0.02 if height > width else 0.96
    fit = sw * (reach - 0.04) / max(len(word) * 0.95 + 1.2, 1)
    fs = min(size, fit)
    cx = min(x, reach - 0.5 * (len(word) * 0.95 + 1.2) * fs / sw - 0.01)
    css = (_faces() +
           f".st{{position:absolute;left:{max(cx, 0.06) * 100:.1f}%;top:{y * 100:.1f}%;font-family:{PRESS};"
           f"font-size:{fs:.0f}px;color:{colour};border:{u:.0f}px solid {colour};padding:{u:.0f}px {u * 1.5:.0f}px;"
           f"background:rgba(255,255,255,.08);text-shadow:{u * 0.5:.0f}px {u * 0.5:.0f}px 0 rgba(0,0,0,.35);"
           "white-space:nowrap;visibility:hidden}")
    js = (f"const A={at},R={tilt};const st=document.querySelector('.st');"
          "window.seek=t=>{const k=t-A;if(k<0){st.style.visibility='hidden';return;}st.style.visibility='visible';"
          "const n=Math.min(Math.floor(k/0.04),3);const s=[2.2,1.6,1.15,1][n];"
          "const j=(n===3&&k<0.2)?(Math.floor(k*60)%2?4:-4):0;"
          "st.style.transform='translate(-50%,-50%) translate('+j+'px,0) rotate('+R+'deg) scale('+s+')';};window.seek(0);")
    body = f"<div class='st'>{escape(word.upper())}</div>"
    return _page(body, css, width, height, js), float(duration)


def pixel_attempt(lift: str = "SQUAT", attempt: int = 3, weight: str = "230 KG", note: str = "",
                  palette: str = "fire", size: int = 52, y: float = 0.16, duration: float = 3.0,
                  width: int = 1080, height: int = 1920):
    """A meet attempt card, as a platform scoreboard shows it: the lift and attempt number in a header
    row, then the weight big, with an optional note row (OPENER, PR ATTEMPT). Up in 0.2 s so it reads
    on frame 1; sits in the callout slot, left of the buttons."""
    if not lift.strip() or not weight.strip() or not 1 <= int(attempt) <= 4:
        raise EditError("the attempt card needs a lift, a weight and an attempt from 1 to 4")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.66)
    nth = {1: "1ST", 2: "2ND", 3: "3RD", 4: "4TH"}[int(attempt)]
    extra = f"<div class='nt'>{escape(note.upper())}</div>" if note.strip() else ""
    css = (_faces() + _box_css(".ac", p, u) +
           f".ac{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;box-sizing:border-box;"
           f"padding:{1.6 * u:.0f}px {2.2 * u:.0f}px;font-family:{PRESS};animation:aa .2s steps(3) both}}"
           "@keyframes aa{from{opacity:0}to{opacity:1}}"
           f".hd{{display:flex;justify-content:space-between;font-size:{size * 0.45:.0f}px;color:{p['accent']}}}"
           f".wt{{font-size:{size * 1.1:.0f}px;margin-top:{u * 1.4:.0f}px}}"
           f".nt{{font-size:{size * 0.38:.0f}px;margin-top:{u * 1.2:.0f}px;background:{p['frame']};color:#f8f8f8;"
           f"display:inline-block;padding:{u * 0.6:.0f}px {u:.0f}px}}")
    body = (f"<div class='ac'><div class='hd'><span>{escape(lift.upper())}</span><span>{nth} ATTEMPT</span></div>"
            f"<div class='wt'>{escape(weight.upper())}</div>{extra}</div>")
    return _page(body, css, width, height, "window.seek=t=>{};"), float(duration)


def pixel_interrupt(first: str = "I was ready for 200 kg", then: str = "Then my belt snapped.", cut: float = 1.2,
                    palette: str = "fire", size: int = 54, duration: float | None = None,
                    width: int = 1080, height: int = 1920):
    """The turn, as a text box that gets cut off: his first line types on and stops mid-word with a
    dash at `cut`, a red ! bubble pops on the box's corner, then the box clears and his second line
    types in. Sits in the text-box slot."""
    if not first.strip() or not then.strip() or cut <= 0:
        raise EditError("the interrupt needs a first line, a then line and cut above 0")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.84)
    from .placement import dialogue_y
    cy = dialogue_y(width, height)
    rate = max(len(first) / max(cut, 0.1), 12.0)
    total = float(duration if duration is not None else cut + 0.7 + len(then) / 30 + 1.0)
    css = (_faces() + _box_css(".ib", p, u) +
           f".ib{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%);"
           f"box-sizing:border-box;min-height:{size * 2.4:.0f}px;padding:{2.4 * u:.0f}px {2.6 * u:.0f}px;"
           f"font-family:{PIXEL};font-weight:700;font-size:{size}px;line-height:1.25;animation:ia .25s steps(4) both}}"
           "@keyframes ia{from{transform:translateY(-50%) scaleY(0)}to{transform:translateY(-50%)}}"
           f".bx{{position:absolute;right:{u * 2:.0f}px;top:-{size * 1.3:.0f}px;background:#f8f8f8;color:{p['accent']};"
           f"font-family:{PRESS};font-size:{size * 0.8:.0f}px;padding:{u:.0f}px {u * 1.6:.0f}px;"
           f"border:{u * 0.7:.0f}px solid {p['dark']};visibility:hidden}}")
    js = (f"const F={json.dumps(first)},N={json.dumps(then)},C={cut},R={rate:.2f};"
          "const tx=document.getElementById('it'),bx=document.querySelector('.bx');"
          "window.seek=t=>{bx.style.visibility=(t>=C&&t<C+0.7&&Math.floor((t-C)*10)%3!==2)?'visible':'hidden';"
          "if(t<C){tx.textContent=F.slice(0,Math.floor(t*R));}"
          "else if(t<C+0.5){tx.textContent=F.slice(0,Math.floor(C*R))+'—';}"
          "else{tx.textContent=N.slice(0,Math.floor((t-C-0.5)*30));}};window.seek(0);")
    body = "<div class='ib'><span id='it'></span><div class='bx'>!</div></div>"
    return _page(body, css, width, height, js), total


def pixel_toast(title: str = "ACHIEVEMENT", line: str = "Skipped leg day (again)", sprite: str = "star",
                at: float = 0.2, palette: str = "fire", size: int = 44, y: float = 0.14, duration: float = 3.0,
                width: int = 1080, height: int = 1920):
    """A game toast: a small box with a sprite icon slides down from the top in steps at `at`, a
    title over his line, holds, then slides back up. For a joke beat (an 'achievement' for a bad habit)
    or a light call to action. Upper left, clear of the buttons."""
    if not title.strip() or not line.strip() or not 0 <= at < duration - 0.5:
        raise EditError("the toast needs a title, a line and 0 <= at < duration - 0.5")
    if sprite not in SPRITES:
        raise EditError(f"sprite is one of {', '.join(SPRITES)}")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.76)
    css = (_faces() + _box_css(".to", p, u) +
           f".to{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;box-sizing:border-box;display:flex;"
           f"align-items:center;gap:{u * 2:.0f}px;padding:{1.4 * u:.0f}px {2 * u:.0f}px}}"
           f".tt{{font-family:{PRESS};font-size:{size * 0.5:.0f}px;color:{p['accent']}}}"
           f".tl{{font-family:{PIXEL};font-weight:700;font-size:{size}px;margin-top:{u * 0.6:.0f}px}}")
    js = (f"const A={at},D={duration};const to=document.querySelector('.to');"
          "window.seek=t=>{let k;if(t<A)k=0;else if(t<D-0.3)k=Math.min(Math.floor((t-A)/0.05)+1,4)/4;"
          "else k=Math.max(4-Math.floor((t-(D-0.3))/0.06)-1,0)/4;"
          "to.style.visibility=k>0?'visible':'hidden';to.style.transform='translateY('+((k-1)*150)+'%)';};window.seek(0);")
    body = (f"<div class='to'>{sprite_svg(sprite, u * 1.4)}<div><div class='tt'>{escape(title.upper())}</div>"
            f"<div class='tl'>{escape(line)}</div></div></div>")
    return _page(body, css, width, height, js), float(duration)


def pixel_scan(readout: str = "FORM CHECK: 3 FIXES", x: float = 0.40, y: float = 0.48, w: float = 0.40,
               h: float = 0.30, at: float = 0.0, palette: str = "fire", size: int = 40, duration: float = 3.0,
               width: int = 1080, height: int = 1920):
    """A scan of something in the shot: four pixel corner brackets close in on a box (centre x, y, size
    w by h as frame fractions) in steps from `at`, a scan line sweeps it once, then `readout` types
    in a tag under the box. For a hook or a teaching point on a lift, a body part or a piece of kit."""
    if not readout.strip() or not 0 < w <= 0.8 or not 0 < h <= 0.8 or not 0 <= at < duration:
        raise EditError("the scan needs a readout, w and h up to 0.8 and 0 <= at < duration")
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    u = max(4.0, size / 6)
    reach = rail() - 0.02 if height > width else 0.96
    w = min(w, 2 * (reach - x), 2 * x - 0.04)
    left, top = (x - w / 2) * 100, (y - h / 2) * 100
    c = p["accent"]
    corner = lambda pos: (f"<i class='c' style='{pos};border-color:{c}'></i>")
    css = (_faces() +
           f".bx{{position:absolute;left:{left:.1f}%;top:{top:.1f}%;width:{w * 100:.1f}%;height:{h * 100:.1f}%}}"
           f".c{{position:absolute;width:{u * 5:.0f}px;height:{u * 5:.0f}px;border:0 solid}}"
           f".c.tl{{left:0;top:0;border-left-width:{u:.0f}px;border-top-width:{u:.0f}px}}"
           f".c.tr{{right:0;top:0;border-right-width:{u:.0f}px;border-top-width:{u:.0f}px}}"
           f".c.bl{{left:0;bottom:0;border-left-width:{u:.0f}px;border-bottom-width:{u:.0f}px}}"
           f".c.br{{right:0;bottom:0;border-right-width:{u:.0f}px;border-bottom-width:{u:.0f}px}}"
           f".ln{{position:absolute;left:0;right:0;height:{u * 0.6:.0f}px;background:{c};opacity:.7;visibility:hidden}}"
           f".rd{{position:absolute;left:0;top:calc(100% + {u * 2:.0f}px);background:{p['dark']};color:#f8f8f8;"
           f"font-family:{PRESS};font-size:{size * 0.6:.0f}px;padding:{u:.0f}px {u * 1.4:.0f}px;white-space:nowrap;"
           f"border-left:{u:.0f}px solid {c};visibility:hidden}}")
    js = (f"const A={at},R={json.dumps(readout.upper())};const bx=document.querySelector('.bx'),ln=document.querySelector('.ln'),"
          "rd=document.querySelector('.rd'),cs=document.querySelectorAll('.c');"
          "window.seek=t=>{const k=t-A;const n=Math.min(Math.max(Math.floor(k/0.06)+1,0),4);"
          "bx.style.visibility=k>=0?'visible':'hidden';bx.style.transform='scale('+(1+(4-n)*0.12)+')';"
          "const s=(k-0.3)/0.6;ln.style.visibility=s>=0&&s<1?'visible':'hidden';ln.style.top=(Math.floor(Math.max(0,Math.min(s,1))*8)/8*100)+'%';"
          "const r=k-0.9;rd.style.visibility=r>=0?'visible':'hidden';rd.textContent=R.slice(0,Math.max(0,Math.floor(r*30)));};"
          "window.seek(0);")
    body = (f"<div class='bx'>{corner('')}".replace("class='c'", "class='c tl'") +
            corner('').replace("class='c'", "class='c tr'") + corner('').replace("class='c'", "class='c bl'") +
            corner('').replace("class='c'", "class='c br'") + "<i class='ln'></i><div class='rd'></div></div>")
    return _page(body, css, width, height, js), float(max(duration, at + 0.9 + len(readout) / 30 + 0.8))


def pixel_name_entry(word: str = "PROGRAM", prompt: str = "COMMENT", at: float = 0.3, per: float = 0.28,
                     palette: str = "fire", size: int = 64, y: float | None = None, duration: float | None = None,
                     width: int = 1080, height: int = 1920):
    """Arcade name entry for a comment-keyword ask: `prompt` over a row of blank slots, then each letter
    of `word` rolls through a few letters and locks in, one every `per` seconds from `at`, the cursor
    blinking under the next slot. The keyword reads as something to type."""
    w0 = word.strip().upper()
    if not w0 or len(w0) > 10 or not all(c.isalnum() for c in w0) or per <= 0:
        raise EditError("the keyword is 1 to 10 letters or digits, and per above 0")
    p = _pal(palette)
    u = max(3.0, size / 10)
    lft, w = _side_box(width, height, 0.84)
    cy = y if y is not None else (_popup_y(width, height) if height > width else 0.5)
    fs = min(size, w / (len(w0) * 1.35 + 0.5))
    total = float(duration if duration is not None else at + len(w0) * per + 1.4)
    slots = "".join(f"<span class='sl'><b></b><i></i></span>" for _ in w0)
    css = (_faces() + _box_css(".ne", p, u) +
           f".ne{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%);"
           f"box-sizing:border-box;padding:{2 * u:.0f}px {2 * u:.0f}px;text-align:center;font-family:{PRESS};"
           "animation:na .2s steps(3) both}@keyframes na{from{opacity:0}to{opacity:1}}"
           f".pr{{font-size:{size * 0.45:.0f}px;color:{p['accent']};margin-bottom:{u * 2:.0f}px}}"
           f".rw{{display:flex;justify-content:center;gap:{fs * 0.3:.0f}px}}"
           f".sl{{display:inline-flex;flex-direction:column;align-items:center;width:{fs:.0f}px}}"
           f".sl b{{font-size:{fs:.0f}px;height:{fs * 1.1:.0f}px;font-weight:400}}"
           f".sl i{{display:block;width:100%;height:{u:.0f}px;background:{p['text']};margin-top:{u * 0.5:.0f}px}}")
    js = (f"const A={at},P={per},W={json.dumps(w0)};const sl=[...document.querySelectorAll('.sl')];"
          "const AB='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';"
          "window.seek=t=>{const k=(t-A)/P;const n=Math.floor(k);"
          "sl.forEach((s,i)=>{const b=s.querySelector('b'),ln=s.querySelector('i');"
          "if(i<n)b.textContent=W[i];else if(i===n&&k>=0){const c=AB.indexOf(W[i]);const r=Math.floor((k-n)*4);"
          "b.textContent=AB[(c-3+r+AB.length)%AB.length];}else b.textContent='';"
          "ln.style.visibility=(i===Math.max(n,0)&&n<W.length&&Math.floor(t*4)%2===0)?'hidden':'visible';});};"
          "window.seek(0);")
    body = f"<div class='ne'><div class='pr'>{escape(prompt.upper())}</div><div class='rw'>{slots}</div></div>"
    return _page(body, css, width, height, js), total


def pixel_warning(line: str = "This will fix your deadlift.", word: str = "WARNING", at: float = 0.0,
                  stripe: str = "#f8c030", size: int = 60, y: float = 0.20, duration: float = 3.0,
                  width: int = 1080, height: int = 1920):
    """A hazard banner: a striped band with `word` blinking three times, then his line under it. Up
    within 0.2 s for a frame-1 hook or a stakes beat; the band stays left of the buttons."""
    if not line.strip() or not word.strip() or not 0 <= at < duration:
        raise EditError("the warning needs a line, a word and 0 <= at < duration")
    sw, _, _ = _stage(width, height)
    u = max(4.0, size / 8)
    reach = rail() - 0.02 if height > width else 0.96
    lft, wd = sw * 0.04, sw * (reach - 0.04)
    css = (_faces() +
           f".wb{{position:absolute;left:{lft:.0f}px;width:{wd:.0f}px;top:{y * 100:.1f}%}}"
           f".bd{{height:{size * 1.5:.0f}px;display:flex;align-items:center;justify-content:center;"
           f"background:repeating-linear-gradient(-45deg,{stripe} 0 {u * 3:.0f}px,#202028 {u * 3:.0f}px {u * 6:.0f}px);"
           f"border:{u * 0.6:.0f}px solid #202028}}"
           f".wd{{font-family:{PRESS};font-size:{size * 0.75:.0f}px;color:#f8f8f8;background:#202028;"
           f"padding:{u:.0f}px {u * 2:.0f}px}}"
           f".ln{{margin-top:{u * 2:.0f}px;font-family:{PIXEL};font-weight:700;font-size:{size}px;color:#f8f8f8;"
           f"text-shadow:{u * 0.6:.0f}px {u * 0.6:.0f}px 0 #000}}")
    js = (f"const A={at};const wb=document.querySelector('.wb'),wd=document.querySelector('.wd'),ln=document.querySelector('.ln');"
          "window.seek=t=>{const k=t-A;wb.style.visibility=k>=0?'visible':'hidden';"
          "wd.style.visibility=k<0.9&&Math.floor(k/0.15)%2===1?'hidden':'visible';"
          "ln.style.visibility=k>=0.15?'visible':'hidden';};window.seek(0);")
    body = (f"<div class='wb'><div class='bd'><span class='wd'>{escape(word.upper())}</span></div>"
            f"<div class='ln'>{escape(line)}</div></div>")
    return _page(body, css, width, height, js), float(duration)


def pixel_sign(text: str = "STEAL MY|BENCH PROGRAM", rect: list | None = None, palette: str = "fire",
               size: int | None = None, at: float = 0.0, duration: float = 3.0, exit: str = "cut",
               family: str = "auto", width: int = 1080, height: int = 1920):
    """A pixel sign drawn at an exact box: the hook on frame 1 that also covers an old burned-in
    title (a reel's black pill) only while that title shows. `rect` is [left, top, right, bottom]
    as shares of the frame; measure the title and give its box with a small margin. `text` is one
    or two short lines split by "|". The fill is opaque, so nothing under the box shows through.
    The sign is up at `at` (0 = on frame 1, no entrance) and leaves at the end of `duration`:
    exit "cut" (gone on the cut, for a cover) or "step" (shrinks out in steps over 0.2 s).
    `size` is the font size in design pixels; left out, the text is fitted to the box.
    family: pixel (Pixelify Sans), press (Press Start 2P) or auto, which takes press for lines of up
    to 16 letters (big Pixelify reads 5 as S and C as O at a glance) and pixel for longer ones."""
    rect = list(rect) if rect is not None else [0.10, 0.09, 0.90, 0.265]
    if len(rect) != 4 or not (0 <= rect[0] < rect[2] <= 1 and 0 <= rect[1] < rect[3] <= 1):
        raise EditError("rect is [left, top, right, bottom] as shares of the frame, such as [0.1, 0.09, 0.9, 0.27]")
    lines = [ln.strip() for ln in text.split("|") if ln.strip()]
    if not lines or len(lines) > 3:
        raise EditError("the sign needs one to three lines of text, split by |")
    if exit not in ("cut", "step"):
        raise EditError("exit is cut or step")
    if family not in ("auto", "pixel", "press"):
        raise EditError("family is auto, pixel or press")
    if not 0 <= at < duration:
        raise EditError("the sign needs 0 <= at < duration")
    if family == "auto":
        family = "press" if max(len(ln) for ln in lines) <= 16 else "pixel"
    face, char_w = (PRESS, 1.0) if family == "press" else (PIXEL, 0.62)
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    left, top = sw * rect[0], sh * rect[1]
    w, h = sw * (rect[2] - rect[0]), sh * (rect[3] - rect[1])
    u = max(4.0, min(w, h) / 40)
    inner_w, inner_h = w - 8 * u, h - 6 * u
    longest = max(len(ln) for ln in lines)
    fit = min(inner_h / (len(lines) * 1.3), inner_w / (max(longest, 1) * char_w))
    font = float(size) if size else max(18.0, fit)
    out = max(duration - 0.2, at)
    css = (_faces() + _box_css(".sg", p, u) +
           f".sg{{position:absolute;left:{left:.0f}px;top:{top:.0f}px;width:{w:.0f}px;height:{h:.0f}px;"
           f"box-sizing:border-box;display:flex;flex-direction:column;align-items:center;justify-content:center;"
           f"font-family:{face};font-weight:700;font-size:{font:.0f}px;line-height:1.25;text-align:center;"
           f"transform-origin:50% 50%}}.sg div{{white-space:nowrap}}")
    js = (f"const A={at},O={out:.3f},X={json.dumps(exit)};const s=document.querySelector('.sg');"
          "window.seek=t=>{s.style.visibility=t>=A?'visible':'hidden';"
          "if(X==='step'&&t>O){const k=Math.min(4,Math.floor((t-O)/0.05)+1);s.style.transform='scale('+(1-k*0.25)+')';}"
          "else{s.style.transform='none';}};window.seek(0);")
    body = "<div class='sg'>" + "".join(f"<div>{escape(ln)}</div>" for ln in lines) + "</div>"
    return _page(body, css, width, height, js), float(duration)


_ENVELOPE = ["kkkkkkkkkkkkkkkk",
             "kwkwwwwwwwwwwkwk",
             "kwwkwwwwwwwwkwwk",
             "kwwwkwwwwwwkwwwk",
             "kwwwwkkwwkkwwwwk",
             "kwwwwwwkkwwwwwwk",
             "kwwwwwwwwwwwwwwk",
             "kwwwwwwwwwwwwwwk",
             "kwwwwwwwwwwwwwwk",
             "kkkkkkkkkkkkkkkk"]


def pixel_mail(line: str = "Comment PLAN and I'll send you the program.", sender: str = "MICHAEL",
               at: float = 0.0, palette: str = "fire", size: int = 48, y: float | None = None,
               duration: float = 3.5, width: int = 1080, height: int = 1920):
    """New mail, game style: a pixel envelope hops in at `at` with a NEW MESSAGE tag, then a box
    opens under it with FROM `sender` and his line typing in. For a call to action (the ask as a
    letter) or a low point (a message from his coach). Pop-up slot, left of the buttons."""
    if not line.strip() or not sender.strip() or not 0 <= at < duration - 0.5:
        raise EditError("the mail needs a line, a sender and 0 <= at < duration - 0.5")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.80)
    yy = _popup_y(width, height) if y is None else y
    rects = "".join(f"<rect x='{x}' y='{r}' width='1.02' height='1.02' fill='{'#202028' if c == 'k' else '#f8f8f8'}'/>"
                    for r, row in enumerate(_ENVELOPE) for x, c in enumerate(row))
    env = (f"<svg class='ev' width='{16 * u * 0.9:.0f}' height='{10 * u * 0.9:.0f}' viewBox='0 0 16 10' "
           f"shape-rendering='crispEdges'>{rects}</svg>")
    css = (_faces() + _box_css(".mb", p, u) +
           f".mw{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{yy * 100:.1f}%;transform:translateY(-50%)}}"
           f".hd{{display:flex;align-items:center;gap:{u * 2:.0f}px}}"
           f".nt{{font-family:{PRESS};font-size:{size * 0.45:.0f}px;color:#f8f8f8;background:{p['accent']};"
           f"padding:{u:.0f}px {u * 1.5:.0f}px}}"
           f".mb{{margin-top:{u * 2:.0f}px;padding:{1.4 * u:.0f}px {2 * u:.0f}px;box-sizing:border-box}}"
           f".fr{{font-family:{PRESS};font-size:{size * 0.42:.0f}px;color:{p['accent']}}}"
           f".ml{{font-family:{PIXEL};font-weight:700;font-size:{size}px;margin-top:{u:.0f}px;min-height:1.2em}}")
    js = (f"const A={at},L={json.dumps(line)};const hd=document.querySelector('.hd'),ev=document.querySelector('.ev'),"
          "mb=document.querySelector('.mb'),ml=document.querySelector('.ml');"
          "window.seek=t=>{const k=t-A;hd.style.visibility=k>=0?'visible':'hidden';"
          "const hop=k<0.3?[0,-3,-1,0][Math.min(Math.floor(k/0.075),3)]:0;ev.style.transform='translateY('+(hop*"
          f"{u:.1f}"
          ")+'px)';mb.style.visibility=k>=0.35?'visible':'hidden';"
          "const n=Math.max(0,Math.min(L.length,Math.floor((k-0.4)/0.03)));ml.textContent=L.slice(0,n);};window.seek(0);")
    body = (f"<div class='mw'><div class='hd'>{env}<span class='nt'>NEW MESSAGE</span></div>"
            f"<div class='mb'><div class='fr'>FROM: {escape(sender.upper())}</div><div class='ml'></div></div></div>")
    return _page(body, css, width, height, js), float(max(duration, 0.4 + 0.03 * len(line) + 1.2))


def pixel_loading(label: str = "LOADING 500 LB DEADLIFT", done: str = "READY", at: float = 0.0, fill: float = 1.2,
                  palette: str = "fire", size: int = 44, y: float = 0.22, duration: float = 3.0,
                  width: int = 1080, height: int = 1920):
    """A game loading bar: `label` over a segmented bar that fills in uneven steps over `fill`
    seconds from `at`, with the percent counting, then `done` blinks in its place. For a hook or
    the walk-up before a lift (the bar fills while he sets up; `done` lands as the rep starts)."""
    if not label.strip() or not done.strip() or fill <= 0 or not 0 <= at < duration - fill:
        raise EditError("the loading bar needs a label, a done word, fill > 0 and 0 <= at < duration - fill")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.80)
    segs = 12
    cells = "".join(f"<i class='sg' data-i='{i}'></i>" for i in range(segs))
    css = (_faces() + _box_css(".lb", p, u) +
           f".lw{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%}}"
           f".ll{{font-family:{PRESS};font-size:{size * 0.55:.0f}px;color:#f8f8f8;"
           f"text-shadow:{u * 0.6:.0f}px {u * 0.6:.0f}px 0 #000;margin-bottom:{u * 1.5:.0f}px}}"
           f".lb{{display:flex;align-items:center;gap:{u * 0.6:.0f}px;padding:{u:.0f}px;box-sizing:border-box}}"
           f".sg{{flex:1;height:{size * 0.7:.0f}px;background:{p['accent']};visibility:hidden}}"
           f".pc{{font-family:{PRESS};font-size:{size * 0.5:.0f}px;min-width:4.5em;text-align:right}}")
    js = (f"const A={at},F={fill},N={segs};const lw=document.querySelector('.lw'),pc=document.querySelector('.pc'),"
          "sg=[...document.querySelectorAll('.sg')];const W=[0,.1,.18,.2,.42,.5,.52,.53,.78,.9,.97,1];"
          f"const D={json.dumps(done.upper())};"
          "window.seek=t=>{const k=t-A;lw.style.visibility=k>=0?'visible':'hidden';"
          "const q=Math.max(0,Math.min(1,k/F));let f=0;for(let i=0;i<W.length;i++)if(q>=i/(W.length-1))f=W[i];"
          "const n=Math.round(f*N);sg.forEach((s,i)=>s.style.visibility=i<n?'visible':'hidden');"
          "if(k<F)pc.textContent=Math.round(f*100)+'%';"
          "else pc.textContent=(k-F<0.6&&Math.floor((k-F)/0.12)%2===1)?'':D;};window.seek(0);")
    body = (f"<div class='lw'><div class='ll'>{escape(label.upper())}</div>"
            f"<div class='lb'>{cells}<span class='pc'>0%</span></div></div>")
    return _page(body, css, width, height, js), float(duration)


_CHEST_SHUT = ["..KKKKKKKKKKKK..",
               ".KHHHHHHHHHHHHK.",
               "KHHHHHHHHHHHHHHK",
               "KYYYYYYYYYYYYYYK",
               "KHHHHHHKKHHHHHHK",
               "KHHHHHHYYHHHHHHK",
               "KHHHHHHHHHHHHHHK",
               "KYYYYYYYYYYYYYYK",
               "KHHHHHHHHHHHHHHK",
               "KKKKKKKKKKKKKKKK"]
_CHEST_OPEN = ["..KKKKKKKKKKKK..",
               ".KHHHHHHHHHHHHK.",
               "KYYYYYYYYYYYYYYK",
               "KKKKKKKKKKKKKKKK",
               "KWYWYWYWYWYWYWYK",
               "KHHHHHHYYHHHHHHK",
               "KHHHHHHHHHHHHHHK",
               "KYYYYYYYYYYYYYYK",
               "KHHHHHHHHHHHHHHK",
               "KKKKKKKKKKKKKKKK"]


def _grid_svg(rows: list[str], px: float, cls: str) -> str:
    cols = {"K": "#202028", "H": "#8a5028", "Y": "#f8d030", "W": "#f8f8f8"}
    rects = "".join(f"<rect x='{x}' y='{y}' width='1.02' height='1.02' fill='{cols[c]}'/>"
                    for y, row in enumerate(rows) for x, c in enumerate(row) if c in cols)
    return (f"<svg class='{cls}' width='{len(rows[0]) * px:.0f}' height='{len(rows) * px:.0f}' "
            f"viewBox='0 0 {len(rows[0])} {len(rows)}' shape-rendering='crispEdges'>{rects}</svg>")


def pixel_chest(item: str = "600 lb squat", title: str = "YOU GOT", at: float = 0.0, palette: str = "fire",
                size: int = 56, y: float | None = None, duration: float = 3.5, width: int = 1080, height: int = 1920):
    """A treasure chest: it shakes twice from `at`, the lid flips open at +0.5 s with a flash of
    sparkles, and `title` over `item` rises out of it in steps. For a payoff (the number he got)
    or a call to action (the free thing he gives). Pop-up slot, left of the buttons."""
    if not item.strip() or not title.strip() or not 0 <= at < duration - 0.8:
        raise EditError("the chest needs an item, a title and 0 <= at < duration - 0.8")
    p = _pal(palette)
    u = max(4.0, size / 8)
    lft, w = _side_box(width, height, 0.80)
    yy = _popup_y(width, height) if y is None else y
    css = (_faces() + _box_css(".it", p, u) +
           f".cw{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{yy * 100:.1f}%;display:flex;"
           f"flex-direction:column;align-items:center}}"
           f".it{{padding:{u:.0f}px {2 * u:.0f}px;text-align:center;margin-bottom:{u * 2:.0f}px}}"
           f".ti{{font-family:{PRESS};font-size:{size * 0.45:.0f}px;color:{p['accent']}}}"
           f".nm{{font-family:{PRESS};font-size:{size * 0.8:.0f}px;margin-top:{u:.0f}px}}"
           f".ch{{position:relative}}.sp{{position:absolute;top:-{u * 3:.0f}px}}")
    js = (f"const A={at};const cw=document.querySelector('.cw'),it=document.querySelector('.it'),"
          "sh=document.querySelector('.shut'),op=document.querySelector('.open'),ch=document.querySelector('.ch'),"
          "sp=[...document.querySelectorAll('.sp')];"
          "window.seek=t=>{const k=t-A;cw.style.visibility=k>=0?'visible':'hidden';"
          "const shake=k<0.5?[0,-1,1,0,-1,1,0,0][Math.min(Math.floor(k/0.0625),7)]:0;"
          f"ch.style.transform='translateX('+(shake*{u:.1f})+'px)';const o=k>=0.5;"
          "sh.style.display=o?'none':'';op.style.display=o?'':'none';"
          "sp.forEach((s,i)=>s.style.visibility=(o&&k<1.1&&Math.floor((k-0.5)/0.1)%2===i%2)?'visible':'hidden');"
          "const r=o?Math.min(Math.floor((k-0.5)/0.06)+1,4)/4:0;it.style.visibility=r>0?'visible':'hidden';"
          "it.style.transform='translateY('+((1-r)*60)+'%)';};window.seek(0);")
    spr = "".join(f"<span class='sp' style='left:{x}%'>{sprite_svg('sparkle', u * 0.9)}</span>" for x in (-30, 40, 100))
    body = (f"<div class='cw'><div class='it'><div class='ti'>{escape(title.upper())}</div>"
            f"<div class='nm'>{escape(item.upper())}</div></div>"
            f"<div class='ch'>{spr}{_grid_svg(_CHEST_SHUT, u * 2.6, 'shut')}{_grid_svg(_CHEST_OPEN, u * 2.6, 'open')}</div></div>")
    return _page(body, css, width, height, js), float(duration)


def pixel_thought(line: str = "Just one more set...", at: float = 0.0, x: float = 0.30, y: float = 0.30,
                  palette: str = "classic", size: int = 60, duration: float = 3.0, width: int = 1080, height: int = 1920):
    """A thought bubble: three pixel dots step up from his head at (x, y) one by one from `at`, then a
    cloud box opens above them and his line types in. For a joke (what he is really thinking) or the
    turn. Set x, y near his head; the box keeps left of the buttons."""
    if not line.strip() or not 0 <= at < duration - 0.5 or not 0 < x < 1 or not 0 < y < 1:
        raise EditError("the thought needs a line, 0 <= at < duration - 0.5 and x, y inside the frame")
    p = _pal(palette)
    sw, sh, _ = _stage(width, height)
    u = max(4.0, size / 8)
    lft, w = _side_box(width, height, 0.70)
    dots = "".join(f"<i class='dt' style='left:{x * 100 + i * 4:.1f}%;top:{y * 100 - i * 2.6:.1f}%;"
                   f"width:{u * (2.6 + 1.6 * i):.0f}px;height:{u * (2.6 + 1.6 * i):.0f}px'></i>" for i in range(3))
    css = (_faces() + _box_css(".cl", p, u) +
           f".dt{{position:absolute;background:{p['fill']};border:{u * 0.6:.0f}px solid {p['frame']};border-radius:{u * 0.6:.0f}px;visibility:hidden}}"
           f".cl{{position:absolute;left:{lft:.0f}px;max-width:{w:.0f}px;bottom:{(1 - y + 0.085) * 100:.1f}%;"
           f"padding:{1.6 * u:.0f}px {2.4 * u:.0f}px;border-radius:{u * 4:.0f}px;box-sizing:border-box;visibility:hidden;"
           f"font-family:{PIXEL};font-weight:700;font-size:{size}px;min-height:1.2em}}")
    js = (f"const A={at},L={json.dumps(line)};const dt=[...document.querySelectorAll('.dt')],cl=document.querySelector('.cl');"
          "window.seek=t=>{const k=t-A;dt.forEach((d,i)=>d.style.visibility=k>=i*0.12?'visible':'hidden');"
          "cl.style.visibility=k>=0.4?'visible':'hidden';"
          "cl.textContent=L.slice(0,Math.max(0,Math.min(L.length,Math.floor((k-0.45)/0.035))))||'\\u00a0';};window.seek(0);")
    return _page(f"{dots}<div class='cl'></div>", css, width, height, js), float(max(duration, 0.45 + 0.035 * len(line) + 1.0))


TIER_COLOURS = {"S": "#e83828", "A": "#f89030", "B": "#f8d030", "C": "#38a050", "D": "#3870b8", "F": "#8858b8"}


def pixel_tiers(picks: list | None = None, title: str = "RANKING SQUAT ACCESSORIES", tiers: str = "SABC",
                at: float = 0.0, step: float = 0.6, palette: str = "fire", size: int = 48, y: float = 0.16,
                duration: float | None = None, width: int = 1080, height: int = 1920):
    """A tier list: `title` over one row per letter in `tiers` (coloured label squares), then each
    pick ([tier, item], in the order he ranks them) drops into its row every `step` seconds from
    `at`. For a value reel that ranks things, or a hook ("ranking every ... "). Upper part of the
    frame, left of the buttons; keep items to a word or two."""
    picks = picks if picks is not None else [["B", "Lunges"], ["S", "Pause squat"], ["C", "Leg ext"],
                                             ["A", "Belt squat"]]
    tiers = tiers.upper()
    if not picks or not title.strip() or not tiers or any(t not in TIER_COLOURS for t in tiers) or step <= 0:
        raise EditError(f"the tier list needs picks, a title, tiers from {''.join(TIER_COLOURS)} and step > 0")
    for pick in picks:
        if len(pick) != 2 or str(pick[0]).upper() not in tiers or not str(pick[1]).strip():
            raise EditError(f"each pick is [tier, item] with a tier in {tiers}")
    end = at + step * len(picks) + 1.5
    duration = float(duration if duration is not None else end)
    if not 0 <= at < duration:
        raise EditError("0 <= at < duration")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.82)
    rows = "".join(f"<div class='tr'><b class='tl' style='background:{TIER_COLOURS[t]}'>{t}</b>"
                   f"<div class='ti' data-t='{t}'></div></div>" for t in tiers)
    css = (_faces() + _box_css(".tw", p, u) +
           f".tw{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;padding:{u * 1.4:.0f}px;box-sizing:border-box}}"
           f".tt{{font-family:{PRESS};font-size:{size * 0.55:.0f}px;margin-bottom:{u * 1.4:.0f}px;color:{p['accent']}}}"
           f".tr{{display:flex;align-items:stretch;margin-top:{u * 0.8:.0f}px;min-height:{size * 1.6:.0f}px;"
           f"background:rgba(32,32,40,.08)}}"
           f".tl{{display:flex;align-items:center;justify-content:center;width:{size * 1.6:.0f}px;font-family:{PRESS};"
           f"font-size:{size * 0.9:.0f}px;color:#f8f8f8;text-shadow:{u * 0.5:.0f}px {u * 0.5:.0f}px 0 #202028}}"
           f".ti{{display:flex;flex-wrap:wrap;align-items:center;gap:{u:.0f}px;padding:0 {u:.0f}px}}"
           f".pk{{font-family:{PIXEL};font-weight:700;font-size:{size}px;background:#f8f8f8;color:#202028;"
           f"border:{u * 0.5:.0f}px solid #202028;padding:0 {u:.0f}px;visibility:hidden}}")
    js = (f"const A={at},S={step},P={json.dumps([[str(a).upper(), str(b)] for a, b in picks])};"
          "const tw=document.querySelector('.tw');const els=P.map(([t,s])=>{const e=document.createElement('span');"
          "e.className='pk';e.textContent=s;document.querySelector(`.ti[data-t=\"${t}\"]`).appendChild(e);return e;});"
          "window.seek=t=>{const k=t-A;tw.style.visibility=k>=0?'visible':'hidden';"
          "els.forEach((e,i)=>{const q=k-(i+1)*S;e.style.visibility=q>=0?'visible':'hidden';"
          "e.style.transform='translateY('+(q>=0&&q<0.12?-40:0)+'%)';});};window.seek(0);")
    body = f"<div class='tw'><div class='tt'>{escape(title.upper())}</div>{rows}</div>"
    return _page(body, css, width, height, js), duration


def pixel_lights(lights: str = "WWW", verdict: str = "", at: float = 0.0, stagger: float = 0.3,
                 palette: str = "fire", size: int = 60, y: float = 0.18, duration: float = 3.2,
                 width: int = 1080, height: int = 1920):
    """Meet judging lights in pixel art: three round pixel lamps (W white, R red) switch on one by one
    every `stagger` seconds from `at`, then the verdict box steps in under them (GOOD LIFT when two or
    more are white, NO LIFT otherwise, unless `verdict` is given). For the payoff of a lift or the miss."""
    lights = lights.upper()
    if len(lights) != 3 or any(c not in "WR" for c in lights) or stagger <= 0:
        raise EditError("lights is three letters of W (white) and R (red), and stagger > 0")
    if not 0 <= at < duration - 3 * stagger:
        raise EditError("0 <= at < duration - 3 * stagger")
    verdict = verdict.strip() or ("GOOD LIFT" if lights.count("W") >= 2 else "NO LIFT")
    p = _pal(palette)
    u = max(4.0, size / 8)
    lft, w = _side_box(width, height, 0.80)
    lamp = ["..KKKK..", ".KccccK.", "KccbbccK", "KcbbcccK", "KccccccK", "KccccccK",
            ".KccccK.", "..KKKK.."]

    def svg(c: str) -> str:
        fill, shine = ("#f8f8f8", "#ffffff") if c == "W" else ("#e83828", "#f8a8a0")
        cols = {"K": "#202028", "c": fill, "b": shine}
        rects = "".join(f"<rect x='{x}' y='{r}' width='1.02' height='1.02' fill='{cols[ch]}'/>"
                        for r, row in enumerate(lamp) for x, ch in enumerate(row) if ch in cols)
        off = "".join(f"<rect x='{x}' y='{r}' width='1.02' height='1.02' fill='{'#202028' if ch == 'K' else '#585860'}'/>"
                      for r, row in enumerate(lamp) for x, ch in enumerate(row) if ch in cols)
        px = size * 0.32
        return (f"<span class='lp'><svg class='off' width='{8 * px:.0f}' height='{8 * px:.0f}' viewBox='0 0 8 8' "
                f"shape-rendering='crispEdges'>{off}</svg><svg class='on' width='{8 * px:.0f}' height='{8 * px:.0f}' "
                f"viewBox='0 0 8 8' shape-rendering='crispEdges' style='display:none'>{rects}</svg></span>")

    css = (_faces() + _box_css(".vd", p, u) +
           f".lw{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;display:flex;flex-direction:column;"
           f"align-items:center}}.lr{{display:flex;gap:{size * 0.5:.0f}px}}"
           f".vd{{margin-top:{u * 2.5:.0f}px;padding:{u:.0f}px {u * 2.5:.0f}px;font-family:{PRESS};font-size:{size * 0.6:.0f}px;"
           f"visibility:hidden}}")
    js = (f"const A={at},G={stagger};const lw=document.querySelector('.lw'),vd=document.querySelector('.vd'),"
          "lp=[...document.querySelectorAll('.lp')];"
          "window.seek=t=>{const k=t-A;lw.style.visibility=k>=0?'visible':'hidden';"
          "lp.forEach((l,i)=>{const on=k>=(i+1)*G;l.querySelector('.on').style.display=on?'':'none';"
          "l.querySelector('.off').style.display=on?'none':'';});"
          "const q=k-4*G;vd.style.visibility=q>=0?'visible':'hidden';"
          "vd.style.transform='scale('+(q>=0&&q<0.1?1.25:1)+')';};window.seek(0);")
    body = (f"<div class='lw'><div class='lr'>{''.join(svg(c) for c in lights)}</div>"
            f"<div class='vd'>{escape(verdict.upper())}</div></div>")
    return _page(body, css, width, height, js), float(duration)


def pixel_odds(label: str = "ODDS OF A 600 SQUAT", value: int = 34, at: float = 0.0, roll: float = 1.0,
               palette: str = "fire", size: int = 48, y: float = 0.20, duration: float = 3.0,
               width: int = 1080, height: int = 1920):
    """Odds on screen: `label` over a percent that rolls through numbers for `roll` seconds like a slot
    reel, then lands on `value` with a bar filled to it (red under 40, yellow under 70, green above).
    For stakes (how likely the lift is) or a hook. His own honest guess; upper left of the frame."""
    if not label.strip() or not 0 <= value <= 100 or roll <= 0 or not 0 <= at < duration - roll:
        raise EditError("the odds need a label, a value 0 to 100, roll > 0 and 0 <= at < duration - roll")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.78)
    colour = "#e83828" if value < 40 else "#f8d030" if value < 70 else "#38a050"
    css = (_faces() + _box_css(".ob", p, u) +
           f".ob{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{y * 100:.1f}%;padding:{u * 1.6:.0f}px {u * 2:.0f}px;"
           f"box-sizing:border-box}}.ol{{font-family:{PRESS};font-size:{size * 0.5:.0f}px;color:{p['accent']}}}"
           f".on{{font-family:{PRESS};font-size:{size * 1.5:.0f}px;line-height:1.15;margin:{u * 1.8:.0f}px 0 {u * 1.4:.0f}px}}"
           f".ot{{height:{size * 0.6:.0f}px;background:#202028;padding:{u * 0.5:.0f}px;box-sizing:border-box}}"
           f".of{{height:100%;width:0;background:{colour}}}")
    js = (f"const A={at},R={roll},V={int(value)};const ob=document.querySelector('.ob'),on=document.querySelector('.on'),"
          "of=document.querySelector('.of');"
          "window.seek=t=>{const k=t-A;ob.style.visibility=k>=0?'visible':'hidden';"
          "if(k<R){const f=Math.floor(Math.max(k,0)/0.06);on.textContent=((f*37+11)%100)+'%';of.style.width='0%';}"
          "else{on.textContent=V+'%';of.style.width=(Math.min(Math.floor((k-R)/0.05)+1,4)/4*V)+'%';}};window.seek(0);")
    body = f"<div class='ob'><div class='ol'>{escape(label.upper())}</div><div class='on'>0%</div><div class='ot'><div class='of'></div></div></div>"
    return _page(body, css, width, height, js), float(duration)


_SPEAKER_BODY = [".....KK.", "....KWK.", "...KWWK.", "KKKWWWK.", "KWWWWWK.", "KWWWWWK.", "KWWWWWK.", "KWWWWWK.",
                 "KKKWWWK.", "...KWWK.", "....KWK.", ".....KK."]
_SPEAKER_WAVES = {"w1": [(8, 4), (9, 5), (9, 6), (8, 7)],
                  "w2": [(10, 2), (11, 3), (12, 4), (12, 5), (12, 6), (12, 7), (11, 8), (10, 9)],
                  "w3": [(13, 0), (14, 1), (15, 2), (15, 3), (15, 4), (15, 5), (15, 6), (15, 7), (15, 8), (15, 9),
                         (14, 10), (13, 11)],
                  "mute": [(9, 3), (10, 4), (11, 5), (12, 6), (13, 7), (14, 8), (14, 3), (13, 4), (12, 5),
                           (11, 6), (10, 7), (9, 8)]}


def _speaker_svg(px: float, light: str, dark: str) -> str:
    cols = {"K": dark, "W": light}
    rects = [f"<rect x='{x}' y='{y}' width='1.02' height='1.02' fill='{cols[c]}'/>"
             for y, row in enumerate(_SPEAKER_BODY) for x, c in enumerate(row) if c in cols]
    for cls, pts in _SPEAKER_WAVES.items():
        rects.append(f"<g class='{cls}'>" + "".join(f"<rect x='{x}' y='{y}' width='1.02' height='1.02' fill='{light}'/>"
                                                     for x, y in pts) + "</g>")
    return (f"<svg class='ic' width='{16 * px:.0f}' height='{12 * px:.0f}' viewBox='0 0 16 12' "
            f"shape-rendering='crispEdges'>{''.join(rects)}</svg>")


def pixel_volume(levels: list | None = None, audio: str | None = None, audio_start: float = 0.0, bpm: float = 120.0,
                 mode: str = "build", react: float = 0.3, low: float = 0.12, high: float = 1.0, at: float = 0.0,
                 segments: int = 10, label: str = "", palette: str = "fire", size: int = 48,
                 x: float | None = None, y: float | None = None, duration: float = 3.0,
                 width: int = 1080, height: int = 1920):
    """The volume slider in pixels: a pixel box of `segments` blocks stacked bottom to top with a pixel
    speaker above it, the blocks lighting with the song (green, then yellow, red at the top) and the
    speaker's waves growing with the level. Same levels as `volume_slider`: `levels`, else the song
    `audio` from `audio_start`, else a steady `bpm`. Pops in at `at` in steps, fades in the last 0.3 s.
    For a song drop, a build to the lift, or turning it up for the payoff. Beside him, left of the buttons."""
    if not 4 <= segments <= 20 or not 0 <= at < duration - 0.5:
        raise EditError("the pixel volume needs 4 to 20 segments and 0 <= at < duration - 0.5")
    lv = slider_levels(duration - at, levels, audio, audio_start, bpm, mode, low, high, react)
    p = _pal(palette)
    u = max(3.0, size / 8)
    sw, sh, _ = _stage(width, height)
    vertical = height > width
    seg_h, gap = size * 0.62, u
    bw = size * 2.4
    cx = (x if x is not None else (min(0.72, rail() - 0.03 - bw / 2 / sw) if vertical else 0.80)) * sw
    top = (y if y is not None else (0.34 if vertical else 0.22)) * sh
    colours = ["#e83828" if i >= segments * 0.8 else "#f8d030" if i >= segments * 0.55 else "#38a050"
               for i in range(segments)]
    css = (_faces() + _box_css(".mb", p, u) +
           f".pv{{position:absolute;left:{cx - bw / 2:.0f}px;top:{top:.0f}px;width:{bw:.0f}px}}"
           f".pv .ic{{display:block;margin:0 auto {u * 3:.0f}px}}"
           f".mb{{padding:{u * 1.5:.0f}px;box-sizing:border-box;display:flex;flex-direction:column-reverse;gap:{gap:.0f}px}}"
           f".sg{{height:{seg_h:.0f}px;background:#202028;opacity:.55}}.sg.on{{opacity:1}}"
           f".vl{{font-family:{PRESS};font-size:{size * 0.6:.0f}px;color:{p['accent']};text-align:center;"
           f"margin-top:{u * 3:.0f}px;text-shadow:{u * 0.6:.1f}px {u * 0.6:.1f}px 0 #000}}")
    segs = "".join(f"<div class='sg' data-c='{c}'></div>" for c in colours)
    body = ("<div class='pv'>" + _speaker_svg(size * 2.2 / 16, "#f8f8f8", "#202028") +
            f"<div class='mb'>{segs}</div>" + (f"<div class='vl'>{escape(label.upper())}</div>" if label.strip() else "") +
            "</div>")
    from .volume import level_script
    js = (level_script(lv, at, duration) +
          "const pv=document.querySelector('.pv'),sg=[...document.querySelectorAll('.sg')];"
          "window.seek=t=>{const k=t-A;pv.style.visibility=k>=0?'visible':'hidden';if(k<0)return;"
          "const st=Math.min(Math.floor(k/0.05)+1,4)/4;const out=Math.max(0,Math.min(1,(D-t)/0.3));"
          "pv.style.transform=`scale(${st})`;pv.style.transformOrigin='50% 100%';pv.style.opacity=out>0.5?1:0;"
          "const v=lvl(k),n=Math.round(v*sg.length);"
          "sg.forEach((s,i)=>{const on=i<n;s.classList.toggle('on',on);s.style.background=on?s.dataset.c:'#202028';});"
          "waves(pv,v);};window.seek(0);")
    return _page(body, css, width, height, js), float(duration)


SPRITES["note"] = ["....KKKK", "....KWWK", "....KKKK", "....K..K", "....K..K", ".KKKK..K", "KWWWK.KK",
                   "KWWWKKWK", ".KKK.KKK"]


def pixel_lyrics(lines: list | None = None, lrc: str | None = None, start: float = 0.0, palette: str = "fire",
                 size: int = 60, y: float | None = None, hold: float = 4.0, duration: float = 6.0,
                 width: int = 1080, height: int = 1920):
    """Song lyrics in a pixel text box with a bobbing music note, each letter lighting up in the palette's
    accent as it is sung, in steps like an old game's karaoke. Same lines as `lyric_captions`: `lines`
    [[song_seconds, "line"]] or `lrc` (an .lrc file or its text); `start` is the song time at the clip's
    first frame. In the text-box slot, left of the buttons."""
    from .lyrics import timed_lines
    tl = timed_lines(lines, lrc, start, duration, hold)
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.86)
    cy = (y if y is not None else dialogue_y(width, height))
    rows = "".join(f"<div class='ly' data-i='{i}'>" + "".join(f"<span>{escape(c)}</span>" for c in r["text"].upper()) + "</div>"
                   for i, r in enumerate(tl))
    css = (_faces() + _box_css(".lb", p, u) +
           f".lb{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%);"
           f"padding:{u * 2.4:.0f}px {u * 2.6:.0f}px {u * 2.4:.0f}px {size * 1.9:.0f}px;box-sizing:border-box;min-height:{size * 2.6:.0f}px;"
           f"visibility:hidden}}.lb .note{{position:absolute;left:{u * 2.4:.0f}px;top:50%;margin-top:{-size * 0.6:.0f}px}}"
           f".ly{{display:none;font-family:{PRESS};font-size:{size * 0.62:.0f}px;line-height:1.6;color:{p['text']}}}"
           f".ly span.on{{color:{p['accent']}}}")
    body = f"<div class='lb'><div class='note'>{sprite_svg('note', size * 1.2 / 9, {'K': p['accent'], 'W': p['text']})}</div>{rows}</div>"
    js = (f"const L={json.dumps(tl)};const lb=document.querySelector('.lb'),note=document.querySelector('.note'),"
          "ls=[...document.querySelectorAll('.ly')];"
          "window.seek=t=>{let any=false;ls.forEach((el,i)=>{const l=L[i];const on=t>=l.at&&t<l.end;el.style.display=on?'block':'none';"
          "if(!on)return;any=true;const cs=[...el.children];const span=Math.max(0.3,(l.end-l.sung)*0.85);"
          "const n=Math.floor(Math.max(0,Math.min(1,(t-l.sung)/span))*cs.length+0.001);"
          "cs.forEach((c,k)=>c.classList.toggle('on',k<n));});lb.style.visibility=any?'visible':'hidden';"
          "note.style.transform=`translateY(${(Math.floor(t*4)%2)*-6}px)`;};window.seek(0);")
    return _page(body, css, width, height, js), float(duration)


# His stat sheet: the one home for it (the save-screen template and the dashboard both read it).
SKILLS = [
    {"label": "LIFTING", "level": "ELITE", "value": 760, "target": 900, "unit": "KG"},
    {"label": "RUNNING", "level": "GOAL 12:00", "value": 805, "target": 720, "text": "13:25 2-MILE"},
    {"label": "FIGHTING", "level": "LV 3", "value": 3, "target": 10},
    {"label": "SHOOTING", "level": "LV 1", "value": 1, "target": 10},
    {"label": "LOCK PICKING", "level": "LV 1", "value": 1, "target": 10},
    {"label": "FPV", "locked": True},
    {"label": "NIGHT VISION", "locked": True}]


def pixel_skills(skills: list | None = None, title: str = "STAT MAXING", day: int | None = 1,
                 name: str = "MICHAEL", palette: str = "sea", size: int = 44, at: float = 0.3,
                 step: float = 0.25, cells: int = 12, y: float | None = None, duration: float = 4.5,
                 width: int = 1080, height: int = 1920):
    """The levelling save screen: a skill sheet with one row per skill. Each row shows the skill, its
    level word ("MAX", "LV 1") and a stepped bar from value toward target ("760 / 900 KG"); rows
    fill one after another from `at`, `step` seconds apart. A row with "locked": true is greyed with
    a lock and LOCKED (a skill not started yet, such as FPV). "text" replaces the numbers line (a run
    time such as "13:25 2-MILE", with value and target in seconds for the bar). "gain" pops "+gain" beside the numbers
    for the stat that moved today. The header reads "DAY 1 OF STAT MAXING" (his series name, 29 Nov 2026:
    his life as a monster-catching RPG, levelling up and exploring new areas); day=None shows the title alone.
    skills: [{"label", "level"?, "value"?, "target"?, "unit"?, "text"?, "gain"?, "locked"?}]. The default
    rows are his real numbers on 29 Nov 2026 (his official sanctioned meet total, 760 kg, toward 900; a 13:25 2-mile toward 12:00 flat,
    fighting at level 3, shooting and lock picking at level 1, FPV and night vision locked); the total was
    760 is the number he chose to go with on screen (his gym total is higher). Running never says GOOD (his words: "running is not
    good, even though I can max it"); its level word is open until he gives one. Keep MAX for a full bar (the target reached). Labels and numbers use Press Start 2P,
    where C and O can't be confused ("LOCK PICKING" read as "LOOK PIOKING" in Pixelify Sans)."""
    skills = skills if skills is not None else [dict(x) for x in SKILLS]
    if not skills or len(skills) > 8:
        raise EditError("pixel_skills takes 1 to 8 skills")
    if step < 0 or at < 0 or not 4 <= cells <= 24:
        raise EditError("at and step are 0 or more, cells 4 to 24")
    rows = []
    for s in skills:
        if not isinstance(s, dict) or not str(s.get("label", "")).strip():
            raise EditError("each skill needs a label")
        locked = bool(s.get("locked"))
        frac = 0.0
        if not locked and s.get("value") is not None and s.get("target") is not None:
            v, tg = float(s["value"]), float(s["target"])
            if tg == 0:
                raise EditError("a skill target can't be 0")
            frac = v / tg if v <= tg else tg / v  # a lower-is-better target (a run time) still fills toward it
            frac = max(0.0, min(1.0, frac))
        elif not locked and str(s.get("level", "")).upper() == "MAX":
            frac = 1.0
        rows.append({"label": str(s["label"]).strip().upper(), "level": str(s.get("level", "")).strip().upper(),
                     "value": s.get("value"), "target": s.get("target"), "unit": str(s.get("unit", "")).strip().upper(),
                     "gain": s.get("gain"), "locked": locked, "frac": frac, "text": str(s.get("text", "")).strip()})
    p = _pal(palette)
    u = max(3.0, size / 8)
    left, w = _side_box(width, height, 0.86)
    cy = y if y is not None else (0.40 if height > width else 0.5)

    def num(v):
        v = float(v)
        return f"{v:,.0f}" if v.is_integer() else f"{v:,.2f}".rstrip("0").rstrip(".")

    def nums(r):
        if r["locked"]:
            return ""
        if r["text"]:
            return escape(r["text"].upper())
        if r["value"] is None:
            return ""
        t = f" / {num(r['target'])}" if r["target"] is not None else ""
        un = f" {escape(r['unit'])}" if r["unit"] else ""
        return f"{num(r['value'])}{t}{un}"

    html_rows = []
    for i, r in enumerate(rows):
        t0 = at + i * step
        lvl = "&#128274; LOCKED" if r["locked"] else escape(r["level"])
        gain = (f"<b class='gn' style='animation-delay:{t0 + 0.5:.2f}s'>+{escape(str(r['gain']))}</b>"
                if r["gain"] not in (None, "") and not r["locked"] else "")
        html_rows.append(
            f"<div class='sk{' lk' if r['locked'] else ''}' style='animation-delay:{t0:.2f}s'>"
            f"<div class='hd'><span>{escape(r['label'])}</span><span class='lv'>{lvl}</span></div>"
            f"<div class='br' data-f='{r['frac']:.4f}' data-t='{t0:.3f}'>{'<i></i>' * cells}</div>"
            f"<div class='nm'>{nums(r)}{gain}</div></div>")
    head = f"DAY {int(day)} OF {title}" if day is not None else title
    css = (_faces() + _box_css(".sf", p, u) +
           f".sf{{position:absolute;left:{left:.0f}px;width:{w:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%);"
           f"box-sizing:border-box;padding:{2.2 * u:.0f}px {2.6 * u:.0f}px;font-family:{PIXEL};font-weight:700;"
           f"font-size:{size}px;line-height:1.2;animation:op .3s steps(5) both}}"
           "@keyframes op{from{transform:translateY(-50%) scaleY(0)}to{transform:translateY(-50%)}}"
           f".tp{{display:flex;justify-content:space-between;font-family:{PRESS};font-size:{size * 0.5:.0f}px;"
           f"color:{p['frame']};padding-bottom:{1.2 * u:.0f}px;margin-bottom:{1.6 * u:.0f}px;"
           f"border-bottom:{u * 0.7:.0f}px solid {p['frame2']}}}"
           f".sk{{margin-top:{1.4 * u:.0f}px;opacity:0;animation:in .2s steps(3) forwards}}"
           "@keyframes in{to{opacity:1}}"
           f".hd{{display:flex;justify-content:space-between;font-family:{PRESS};font-size:{size * 0.62:.0f}px;line-height:1.5}}"
           f".lv{{color:{p['accent']}}}"
           f".br{{display:flex;gap:{u * 0.5:.0f}px;height:{1.8 * u:.0f}px;margin-top:{0.6 * u:.0f}px}}"
           f".br i{{flex:1;background:{p['shadow']}}}.br i.on{{background:{p['accent']}}}"
           f".nm{{font-family:{PRESS};font-size:{size * 0.42:.0f}px;opacity:.9;margin-top:{0.4 * u:.0f}px;min-height:1em}}"
           f".gn{{margin-left:{1.4 * u:.0f}px;color:{p['accent']};opacity:0;animation:gp .9s steps(4) forwards}}"
           "@keyframes gp{0%{opacity:0}20%{opacity:1}100%{opacity:1}}"
           ".lk{filter:grayscale(1) brightness(.75)}.lk .lv{color:inherit}")
    js = ("const B=[...document.querySelectorAll('.br')];"
          "window.seek=t=>{for(const b of B){const f=+b.dataset.f,t0=+b.dataset.t;const k=Math.min(Math.max((t-t0)/0.6,0),1);"
          "const cs=b.children;const n=Math.round(f*cs.length*k);for(let i=0;i<cs.length;i++)cs[i].classList.toggle('on',i<n);}};"
          "window.seek(0);")
    body = (f"<div class='sf'><div class='tp'><span>{escape(head.upper())}</span>"
            f"<span>{escape(name.upper())}</span></div>{''.join(html_rows)}</div>")
    end = at + (len(rows) - 1) * step + 0.6 + 1.2
    return _page(body, css, width, height, js), float(max(duration, end))


def pixel_area(area: str = "SHOOTING RANGE", head: str = "NEW AREA UNLOCKED!", line: str = "",
               palette: str = "sea", size: int = 64, at: float = 0.2, y: float | None = None,
               duration: float = 3.6, width: int = 1080, height: int = 1920):
    """The new-area moment for the stat-maxing series: a padlock pops in at `at`, rattles, springs
    open with a white flash and sparkles, then a box opens under it with `head` over the area's name,
    typed in letter by letter, and an optional `line` (such as "SHOOTING LV 1" or "DAY 4"). Holds,
    then the box shuts in steps. For a first day at something new: the range, the mat, the trail.
    Our own lock sprite; never the franchise's name or logo."""
    if not area.strip() or not head.strip():
        raise EditError("pixel_area needs an area and a head")
    if not 0 <= at < duration - 1.6:
        raise EditError("at leaves at least 1.6 s for the unlock and the name")
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.86)
    cy = y if y is not None else (0.40 if height > width else 0.5)
    opn, box = at + 0.7, at + 0.85
    sub = f"<div class='al'>{escape(line.upper())}</div>" if line.strip() else ""
    css = (_faces() + _box_css(".ab", p, u) +
           f".ar{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%);"
           f"display:flex;flex-direction:column;align-items:center;gap:{u * 2:.0f}px}}"
           f".lk{{position:relative;height:{11 * u * 1.8:.0f}px}}.lk svg{{position:absolute;left:50%;bottom:0;transform:translateX(-50%)}}"
           f".ab{{box-sizing:border-box;width:100%;padding:{1.8 * u:.0f}px {2.4 * u:.0f}px;text-align:center;transform-origin:50% 0}}"
           f".ah{{font-family:{PRESS};font-size:{size * 0.42:.0f}px;color:{p['accent']}}}"
           f".an{{font-family:{PIXEL};font-weight:700;font-size:{size}px;margin-top:{u:.0f}px;min-height:1.2em}}"
           f".al{{font-family:{PRESS};font-size:{size * 0.34:.0f}px;margin-top:{u:.0f}px;opacity:.85}}"
           ".fl{position:absolute;inset:0;background:#fff;visibility:hidden}"
           ".sp{position:absolute;left:50%;top:50%;visibility:hidden}")
    sparks = "".join(f"<div class='sp' data-a='{k * 45}'>{sprite_svg('sparkle', u * 1.2)}</div>" for k in range(8))
    body = (f"<div class='fl'></div><div class='ar'><div class='lk'>"
            f"<span class='c'>{sprite_svg('lock', u * 1.8)}</span><span class='o'>{sprite_svg('unlock', u * 1.8)}</span>"
            f"{sparks}</div><div class='ab'><div class='ah'>{escape(head.upper())}</div>"
            f"<div class='an'></div>{sub}</div></div>")
    js = (f"const A={at},O={opn},B={box},D={duration},N={json.dumps(area.upper())};"
          "const lk=document.querySelector('.lk'),c=lk.querySelector('.c'),o=lk.querySelector('.o'),"
          "ab=document.querySelector('.ab'),an=document.querySelector('.an'),fl=document.querySelector('.fl'),"
          "sp=[...document.querySelectorAll('.sp')];"
          "window.seek=t=>{const on=t>=A&&t<D-0.05;lk.style.visibility=on?'visible':'hidden';"
          "const pop=Math.min(Math.floor((t-A)/0.05)+1,3)/3;lk.style.transform='scale('+(t<A+0.15?pop:1)+')';"
          "const sh=t>A+0.2&&t<O?((Math.floor(t*30)%2)?1:-1)*6:0;c.style.transform='translateX('+sh+'px)';"
          "c.style.visibility=on&&t<O?'visible':'hidden';o.style.visibility=on&&t>=O?'visible':'hidden';"
          "fl.style.visibility=(t>=O&&t<O+2/30)?'visible':'hidden';"
          "const k=(t-O)/0.6;sp.forEach(s=>{const a=+s.dataset.a*Math.PI/180,r=40+k*160;"
          "s.style.visibility=(k>0&&k<1)?'visible':'hidden';"
          "s.style.transform='translate(calc(-50% + '+(Math.cos(a)*r)+'px),calc(-50% + '+(Math.sin(a)*r)+'px))';});"
          "let sy;if(t<B)sy=0;else if(t<D-0.3)sy=Math.min(Math.floor((t-B)/0.05)+1,4)/4;"
          "else sy=Math.max(4-Math.floor((t-(D-0.3))/0.06)-1,0)/4;"
          "ab.style.visibility=sy>0?'visible':'hidden';ab.style.transform='scaleY('+sy+')';"
          "an.textContent=N.slice(0,Math.max(0,Math.floor((t-B-0.2)*20)));};window.seek(0);")
    return _page(body, css, width, height, js), float(duration)


def pixel_ladder(levels: list | None = None, you: int | None = 8, title: str = "LEVELS OF STRENGTH",
                 at: float = 0.2, step: float = 0.35, palette: str = "sea", size: int = 50, y: float | None = None,
                 duration: float | None = None, width: int = 1080, height: int = 1920):
    """The 'Levels of ...' ladder for the stat-maxing series: `title` over one rung per level, level 1
    at the bottom. Rungs appear from the bottom up, one every `step` seconds from `at`; his rung
    (`you`, counted from 1) lights up with a blinking YOU tag. A level with "locked": true is greyed
    with a lock (the level he hasn't reached yet, such as a 900 kg total or a 12:00 two-mile).
    levels: [{"label", "note"?, "locked"?}] or plain strings, level 1 first, 2 to 10 of them.
    The default is the strength ladder with his official 760 kg meet total and 900 locked."""
    levels = levels if levels is not None else [
        {"label": "EMPTY BAR"}, {"label": "FIRST PLATE"}, {"label": "BODYWEIGHT SQUAT"},
        {"label": "2 PLATE BENCH"}, {"label": "3 PLATE SQUAT"}, {"label": "4 PLATE DEADLIFT"},
        {"label": "FIRST MEET"}, {"label": "760 KG TOTAL", "note": "ELITE"}, {"label": "900 KG TOTAL", "locked": True}]
    if not levels or not 2 <= len(levels) <= 10:
        raise EditError("pixel_ladder takes 2 to 10 levels")
    rows = []
    for lv in levels:
        lv = {"label": lv} if isinstance(lv, str) else lv
        if not isinstance(lv, dict) or not str(lv.get("label", "")).strip():
            raise EditError("each level needs a label")
        rows.append({"label": str(lv["label"]).strip().upper(), "note": str(lv.get("note", "")).strip().upper(),
                     "locked": bool(lv.get("locked"))})
    if you is not None and not 1 <= you <= len(rows):
        raise EditError("you is a level number from 1 to the number of levels")
    if step < 0 or at < 0:
        raise EditError("at and step are 0 or more")
    end = at + step * len(rows) + 1.6
    duration = float(duration if duration is not None else max(end, 4.0))
    p = _pal(palette)
    u = max(3.0, size / 8)
    lft, w = _side_box(width, height, 0.86)
    cy = y if y is not None else (0.42 if height > width else 0.5)
    html = []
    for i in reversed(range(len(rows))):
        r, n = rows[i], i + 1
        me = you == n
        cls = "rg" + (" lk" if r["locked"] else "") + (" me" if me else "")
        tag = "<b class='yu'>&#9664; YOU</b>" if me else ""
        note = f" <span class='nt'>{escape(r['note'])}</span>" if r["note"] else ""
        lock = "&#128274; " if r["locked"] else ""
        html.append(f"<div class='{cls}' data-t='{at + i * step:.3f}'><span class='ln'>LV {n}</span>"
                    f"<span class='lb'>{lock}{escape(r['label'])}{note}</span>{tag}</div>")
    css = (_faces() + _box_css(".ld", p, u) +
           f".ld{{position:absolute;left:{lft:.0f}px;width:{w:.0f}px;top:{cy * 100:.1f}%;transform:translateY(-50%);"
           f"box-sizing:border-box;padding:{1.8 * u:.0f}px {2.2 * u:.0f}px}}"
           f".tt{{font-family:{PRESS};font-size:{size * 0.6:.0f}px;color:{p['accent']};margin-bottom:{1.2 * u:.0f}px}}"
           f".rg{{display:flex;align-items:center;gap:{1.4 * u:.0f}px;margin-top:{0.7 * u:.0f}px;padding:{0.5 * u:.0f}px {u:.0f}px;"
           f"border:{u * 0.5:.0f}px solid {p['shadow']};visibility:hidden}}"
           f".ln{{font-family:{PRESS};font-size:{size * 0.5:.0f}px;min-width:{size * 2.6:.0f}px;opacity:.8}}"
           f".lb{{font-family:{PRESS};font-size:{size * 0.5:.0f}px;flex:1}}"
           f".nt{{margin-left:{u:.0f}px;color:{p['accent']}}}"
           f".me{{background:{p['accent']};color:#f8f8f8;border-color:{p['frame']};text-shadow:none}}.me .nt{{color:#f8f8f8}}"
           f".yu{{font-family:{PRESS};font-size:{size * 0.42:.0f}px}}"
           ".lk{filter:grayscale(1) brightness(.75)}")
    js = ("const R=[...document.querySelectorAll('.rg')],Y=document.querySelector('.yu');"
          "window.seek=t=>{R.forEach(r=>{r.style.visibility=t>=+r.dataset.t?'visible':'hidden'});"
          "if(Y)Y.style.visibility=(Math.floor(t*3)%2===0)?'visible':'hidden';};window.seek(0);")
    body = f"<div class='ld'><div class='tt'>{escape(title.upper())}</div>{''.join(html)}</div>"
    return _page(body, css, width, height, js), duration

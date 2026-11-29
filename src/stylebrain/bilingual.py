"""Captions in two languages at once (Instagram Edits' bilingual captions): his words, word by word, with a
second line in another language under them.

The second line is given, not machine-made: `second` is one line per caption group (in order), timed
lines ([[clip_seconds, "line"], ...], each shown until the next), or an .srt file (its text or a path).
Claude can write the translations (no paid service); have a speaker of the language check them before
posting. Styles: "stack" (big word-by-word line, the translation smaller and dim under it), "edits" (both
lines on a white rounded card, the app's look), "subtitle" (film subtitles: sentence case, the second
line in yellow italics).
"""

from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path

from .edl import EditError
from .kinetic import _chunks, timed_words
from .pagekit import CAPTION_BAND, _page, _stage, font_faces
from .placement import rail

STYLES = ("stack", "edits", "subtitle")
_SRT_TIME = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")


def parse_srt(text: str) -> list[tuple[float, float, str]]:
    """(start, end, line) from .srt or .vtt text; several text rows of one cue are joined with a space."""
    out, cur, lines = [], None, []
    for raw in text.splitlines() + [""]:
        m = _SRT_TIME.search(raw)
        if m:
            g = [int(v) for v in m.groups()]
            cur = (g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000, g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000)
            lines = []
        elif not raw.strip():
            if cur and lines:
                out.append((cur[0], cur[1], " ".join(lines)))
            cur, lines = None, []
        elif cur is not None:
            lines.append(re.sub(r"<[^>]+>", "", raw.strip()))
    return sorted(out)


def _second_lines(second, groups) -> list[str]:
    """One translation per caption group."""
    if second is None:
        raise EditError("bilingual captions need the second line: one line per caption group, "
                        "[[seconds, \"line\"], ...] or an .srt file")
    if isinstance(second, str):
        text = second
        if "-->" not in second:
            if not Path(second).exists():
                raise EditError(f"no subtitle file at {second}")
            text = Path(second).read_text(encoding="utf-8", errors="replace")
        cues = parse_srt(text)
        if not cues:
            raise EditError("the subtitle file has no cues")
        timed = [(a, s) for a, _, s in cues]
    elif all(isinstance(s, str) for s in second):
        if len(second) != len(groups):
            raise EditError(f"there are {len(groups)} caption groups but {len(second)} second lines; give one per group "
                            "or timed lines")
        return [s.strip() for s in second]
    else:
        try:
            timed = sorted((float(t), str(s)) for t, s in second)
        except (TypeError, ValueError):
            raise EditError("second is a list of lines, [[seconds, \"line\"], ...] or an .srt file") from None
    out = []
    for g in groups:
        start = g[0][1] + 0.05
        pick = [s for t, s in timed if t <= start]
        out.append(pick[-1].strip() if pick else "")
    return out


def bilingual_captions(words: list[dict] | None = None, text: str | None = None, second=None, style: str = "stack",
                       lang: str = "", max_words: int = 4, size: int = 84, family: str = "montserrat",
                       color: str = "#ffffff", accent: str = "#ffd400", y: float | None = None,
                       uppercase: bool | None = None, duration: float | None = None, width: int = 1080, height: int = 1920):
    """His words word by word with a translation under each group. `words` are {"word","start","end"} (or
    `text`, spread over `duration`); `second` is one line per group, [[seconds, "line"], ...] or an .srt.
    `lang` (such as "ES") puts a small language tag before the second line. style "stack", "edits" or
    "subtitle"."""
    from .pagekit import EMBEDDED
    if style not in STYLES:
        raise EditError(f"bilingual style is one of {', '.join(STYLES)}")
    if family not in EMBEDDED:
        raise EditError(f"family is an embedded font: {', '.join(EMBEDDED)}")
    ws = timed_words(words, text, duration)
    groups = _chunks(ws, max(1, max_words))
    seconds = _second_lines(second, groups)
    total = max(float(duration or 0), ws[-1][2] + 0.4)
    upper = (style == "stack") if uppercase is None else uppercase
    tx = (lambda s: s.upper()) if upper else (lambda s: s)
    sw, sh, _ = _stage(width, height)
    vertical = height > width
    fam = EMBEDDED[family][0]
    left = sw * 0.06
    reach = (rail() - 0.02) * sw if vertical else sw * 0.94
    top = (y if y is not None else (CAPTION_BAND[0] - 0.08 if vertical else 0.72)) * sh
    if style == "subtitle":
        size = int(size * 0.8)
    tag = (f"<b class='tg'>{escape(lang.upper()[:3])}</b>" if lang else "")
    rows, spans = [], []
    for gi, (g, s2) in enumerate(zip(groups, seconds)):
        end = groups[gi + 1][0][1] if gi + 1 < len(groups) else total
        ws_html = " ".join(f"<span class='w' data-a='{a:.3f}'>{escape(tx(w))}</span>" for w, a, _ in g)
        sub = f"<div class='s2'>{tag}{escape(s2)}</div>" if s2 else ""
        rows.append(f"<div class='g'><div class='cd'><div class='s1'>{ws_html}</div>{sub}</div></div>")
        spans.append([round(g[0][1], 3), round(min(end, g[-1][2] + 1.2), 3)])
    if style == "edits":
        card = (f".cd{{display:inline-block;background:#fff;border-radius:{size * 0.32:.0f}px;padding:{size * 0.22:.0f}px {size * 0.4:.0f}px;"
                f"box-shadow:0 8px 24px rgba(0,0,0,.28)}}.s1{{color:#111}}.w.on{{color:{accent if accent.lower() not in ('#fff', '#ffffff') else '#111'};"
                f"text-shadow:none}}.s2{{color:#555;font-weight:600}}")
        ink = "-webkit-text-stroke:0"
    elif style == "subtitle":
        card = (f".cd{{display:inline-block}}.s1{{color:{color};font-weight:600}}.w.on{{color:{color}}}"
                f".s2{{color:#ffd84a;font-style:italic;font-weight:600;font-size:{size * 0.72:.0f}px}}")
        ink = "text-shadow:0 2px 6px rgba(0,0,0,.9),0 0 2px #000"
    else:
        card = (f".cd{{display:inline-block}}.s1{{color:{color}}}.w.on{{color:{accent}}}"
                f".s2{{color:{color};opacity:.8;font-weight:600;font-style:italic}}")
        ink = f"-webkit-text-stroke:{max(2, size // 22)}px rgba(0,0,0,.6);paint-order:stroke fill;text-shadow:0 3px 12px rgba(0,0,0,.45)"
    css = (font_faces(family) +
           f".g{{position:absolute;left:{left:.0f}px;width:{reach - left:.0f}px;top:{top:.0f}px;text-align:center;visibility:hidden}}"
           f".s1{{font-family:'{fam}';font-weight:800;font-size:{size}px;line-height:1.08;{ink}}}"
           f".w{{display:inline-block;transition:none}}"
           f".s2{{font-family:'{fam}';font-size:{size * 0.5:.0f}px;line-height:1.2;margin-top:{size * 0.18:.0f}px;{ink}}}"
           f".tg{{display:inline-block;font-style:normal;font-size:{size * 0.3:.0f}px;font-weight:800;letter-spacing:.08em;"
           f"padding:{size * 0.04:.0f}px {size * 0.12:.0f}px;margin-right:{size * 0.14:.0f}px;border-radius:{size * 0.1:.0f}px;"
           f"vertical-align:middle;background:{accent};color:#111;-webkit-text-stroke:0;text-shadow:none}}" + card)
    js = (f"(()=>{{const S={json.dumps(spans)};const gs=[...document.querySelectorAll('.g')];"
          "window.seek=t=>{gs.forEach((g,i)=>{const on=t>=S[i][0]&&t<S[i][1];g.style.visibility=on?'visible':'hidden';"
          "if(!on)return;const p=Math.min(1,(t-S[i][0])/0.12),q=Math.min(1,(S[i][1]-t)/0.1);g.style.opacity=Math.min(p,q);"
          "g.style.transform=`translateY(${(1-p)*14}px)`;"
          "g.querySelectorAll('.w').forEach(w=>{const a=+w.dataset.a;w.classList.toggle('on',t>=a);"
          "const k=Math.max(0,Math.min(1,(t-a)/0.12));w.style.transform=`scale(${t>=a?1+0.1*Math.sin(Math.PI*k):1})`;});"
          "const s2=g.querySelector('.s2');if(s2)s2.style.opacity=Math.max(0,Math.min(1,(t-S[i][0]-0.08)/0.18));});};window.seek(0);})();")
    return _page("".join(rows), css, width, height, js), float(total)

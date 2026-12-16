"""Lyric captions that follow the song (Instagram Edits' lyrics stickers, the phone's music-app lyrics).

Lines come from an .lrc file (the usual "[01:12.40] words" lyric format), typed times
([[song_seconds, "line"], ...]) or a draft made from the song by the local speech-to-text tool
(`stylebrain lyrics-lrc`, which needs checking by ear: singing transcribes worse than talking).
`start` is where the song is when the clip begins, so the same .lrc works wherever the song is cut in.
Styles: "karaoke" (one line, a colour fill sweeping across it as it is sung), "apple" (the music app's
lyric view: big left-aligned lines rolling up, the sung line bright, the rest dim), "pop" (each line
pops in word by word), "bigword" (one huge, widely spaced word at a time on its beat, over the lifter; some
words blurred or see-through, after temasever666's gym edit in the DM study of 7 Dec). The pixel version is `pixel.pixel_lyrics`.
"""

from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path

from .edl import EditError
from .pagekit import CAPTION_BAND, _page, _stage, font_faces
from .placement import rail

STYLES = ("karaoke", "apple", "pop", "bigword")
_TAG = re.compile(r"\[(\d{1,2}):(\d{1,2}(?:\.\d{1,3})?)\]")


def parse_lrc(text: str) -> list[tuple[float, str]]:
    """Timed lines from .lrc text: "[mm:ss.xx] words" (several tags on one line repeat it). Tag lines such
    as [ar:...] and empty lyric lines are skipped. Sorted by time."""
    out = []
    for raw in text.splitlines():
        tags = list(_TAG.finditer(raw))
        if not tags:
            continue
        words = _TAG.sub("", raw).strip()
        words = re.sub(r"<\d{1,2}:\d{1,2}(?:\.\d{1,3})?>", "", words).strip()   # enhanced LRC word stamps
        if not words:
            continue
        for m in tags:
            out.append((int(m.group(1)) * 60 + float(m.group(2)), words))
    return sorted(out)


def _fmt(t: float) -> str:
    m, s = divmod(max(0.0, t), 60)
    return f"[{int(m):02d}:{s:05.2f}]"


def lrc_from_words(words, gap: float = 0.6, max_words: int = 7) -> str:
    """An .lrc draft from timed words (a transcript of the song): a new line after a pause of `gap`
    seconds or `max_words` words."""
    lines, cur, last = [], [], None
    for w in words:
        if cur and (len(cur) >= max_words or (last is not None and w.start - last > gap)):
            lines.append(cur)
            cur = []
        cur.append(w)
        last = w.end
    if cur:
        lines.append(cur)
    return "\n".join(f"{_fmt(ln[0].start)} {' '.join(w.text.strip() for w in ln)}" for ln in lines) + "\n"


def timed_lines(lines: list | None = None, lrc: str | None = None, start: float = 0.0,
                duration: float = 6.0, hold: float = 4.0) -> list[dict]:
    """Lines as they fall in the clip: [{text, at, end}] in clip seconds, from `lines` ([[song_s, text]]) or
    `lrc` (a path or the text itself), shifted by `start` (the song time at the clip's first frame). A line
    ends when the next begins, or after `hold` seconds."""
    if lines is None and lrc is None:
        raise EditError("lyrics need lines ([[song seconds, \"line\"], ...]) or an .lrc file")
    if lines is None:
        if "\n" in lrc or lrc.lstrip().startswith("["):
            text = lrc                                   # the lyrics themselves
        elif Path(lrc).exists():
            text = Path(lrc).read_text(encoding="utf-8", errors="replace")
        else:
            raise EditError(f"no lyrics file at {lrc}")
        pairs = parse_lrc(text)
    else:
        try:
            pairs = sorted((float(t), str(s)) for t, s in lines)
        except (TypeError, ValueError):
            raise EditError("lines are [[song seconds, \"line\"], ...]") from None
    out = []
    for i, (t, s) in enumerate(pairs):
        nxt = pairs[i + 1][0] if i + 1 < len(pairs) else t + hold
        a, b = t - start, min(nxt, t + hold) - start
        if b <= 0 or a >= duration or not s.strip():
            continue
        out.append({"text": s.strip(), "at": round(max(a, 0.0), 3), "end": round(min(b, duration), 3),
                    "sung": round(a, 3)})
    if not out:
        raise EditError("no lyric line falls inside the clip; check start (the song time at the clip's first frame)")
    return out


def lyric_captions(lines: list | None = None, lrc: str | None = None, start: float = 0.0, style: str = "karaoke",
                   size: int = 84, family: str = "montserrat", color: str = "#ffffff", accent: str = "#ffd400",
                   dim: float = 0.35, y: float | None = None, uppercase: bool = False, hold: float = 4.0,
                   duration: float = 6.0, width: int = 1080, height: int = 1920):
    """Song lyrics on screen in time with the song. `lines` [[song_seconds, "line"], ...] or `lrc` (an .lrc
    file or its text); `start` is the song time at the clip's first frame. style "karaoke": one line with an
    `accent` fill sweeping across as it is sung; "apple": the music app's lyric view, lines rolling up, the
    sung line in `color` and the rest at `dim`; "pop": each line's words pop in one by one; "bigword": each
    word alone, huge and widely spaced across the middle of the frame (`y`, default 0.42), in `color`, every
    third word soft and see-through (`dim` sets how see-through). `family` is any
    embedded font key (see `stylebrain fonts`)."""
    from .pagekit import EMBEDDED
    if style not in STYLES:
        raise EditError(f"lyric style is one of {', '.join(STYLES)}")
    if family not in EMBEDDED:
        raise EditError(f"family is an embedded font: {', '.join(EMBEDDED)}")
    if not 0 <= dim <= 1:
        raise EditError("dim is 0 to 1")
    tl = timed_lines(lines, lrc, start, duration, hold)
    sw, sh, _ = _stage(width, height)
    vertical = height > width
    fam = EMBEDDED[family][0]
    tx = (lambda s: s.upper()) if uppercase else (lambda s: s)
    reach = (rail() - 0.06) * sw if vertical else sw * 0.9
    if style == "bigword":
        words = []
        for r in tl:
            ws = r["text"].split()
            span = max(0.2, r["end"] - max(r["sung"], r["at"]))
            for k, w in enumerate(ws):
                a = max(r["sung"], r["at"]) + k * span / len(ws)
                words.append({"w": w, "at": round(a, 3), "end": round(a + span / len(ws), 3)})
        top = (y if y is not None else 0.42) * sh
        big = lambda txt: min(size * 2.6, sw * 0.88 / max(len(txt), 1) / 0.95)  # noqa: E731  (letters ~0.95 em wide spaced)
        rows = "".join(f"<div class='bw{' soft' if i % 3 == 2 else ''}' style='font-size:{big(w['w']):.0f}px'>"
                       f"{escape(tx(w['w']))}</div>" for i, w in enumerate(words))
        body = rows
        css = (font_faces(family) +
               f".bw{{position:absolute;left:0;width:{sw:.0f}px;top:{top:.0f}px;transform:translateY(-50%);text-align:center;"
               f"font-family:'{fam}';font-weight:800;color:{color};letter-spacing:.28em;text-indent:.28em;line-height:1;"
               "white-space:nowrap;visibility:hidden;text-shadow:0 0 30px rgba(0,0,0,.35)}"
               f".soft{{filter:blur(4px);opacity:{max(0.2, 1 - dim):.2f}}}")
        js = (f"const W={json.dumps(words)};const bs=[...document.querySelectorAll('.bw')];"
              "window.seek=t=>{bs.forEach((el,i)=>{const w=W[i],on=t>=w.at&&t<w.end;el.style.visibility=on?'visible':'hidden';"
              "if(!on)return;const p=Math.min(1,(t-w.at)/0.08);"
              "el.style.transform=`translateY(-50%) scale(${1.12-0.12*p})`;});};window.seek(0);")
        return _page(body, css, width, height, js), float(duration)
    if style == "apple":
        top = (y if y is not None else 0.30) * sh
        rows = "".join(f"<div class='ln' data-i='{i}'>{escape(tx(r['text']))}</div>" for i, r in enumerate(tl))
        body = f"<div class='ap'><div class='rl'>{rows}</div></div>"
        css = (font_faces(family) +
               f".ap{{position:absolute;left:{sw * 0.07:.0f}px;width:{reach - sw * 0.07:.0f}px;top:{top:.0f}px;"
               f"height:{sh * 0.42:.0f}px;overflow:hidden;-webkit-mask-image:linear-gradient(transparent,#000 12%,#000 70%,transparent)}}"
               f".rl{{position:absolute;left:0;right:0;top:0}}"
               f".ln{{font-family:'{fam}';font-weight:800;font-size:{size:.0f}px;line-height:1.12;color:{color};"
               f"opacity:{dim};margin-bottom:{size * 0.45:.0f}px;transform-origin:0 50%;text-shadow:0 2px 14px rgba(0,0,0,.35)}}")
        js = (f"const L={json.dumps(tl)};const rl=document.querySelector('.rl'),ls=[...document.querySelectorAll('.ln')];"
              f"const DIM={dim};"
              "window.seek=t=>{let c=-1;L.forEach((l,i)=>{if(t>=l.sung)c=i;});"
              "const tops=ls.map(el=>el.offsetTop);let y=0;"
              "if(c>=0){const l=L[c],p=Math.min(1,(t-l.sung)/0.35),e=1-Math.pow(1-p,3);"
              "const prev=c>0?tops[c-1]:tops[0]-(tops[1]||0);y=prev+(tops[c]-prev)*e;}"
              "else{y=tops[0]-(ls[0].offsetHeight*1.5);}"
              f"rl.style.transform=`translateY(${{-y+{sh * 0.12:.0f}}}px)`;"
              "ls.forEach((el,i)=>{const on=i===c;el.style.opacity=on?1:DIM;el.style.transform=on?'scale(1.04)':'scale(1)';"
              "el.style.filter=on?'none':'blur(1.5px)';});"
              f"document.querySelector('.ap').style.opacity=Math.min(1,t/0.25,({duration}-t)/0.3);}};window.seek(0);")
    else:
        top = (y if y is not None else (CAPTION_BAND[0] - 0.06 if vertical else 0.78)) * sh
        if style == "karaoke":     # one row per line, shrunk to fit, so the fill sweeps it left to right
            fit = lambda txt: min(size, (reach - sw * 0.06) * 1.75 / max(len(txt), 1))  # noqa: E731
            rows = "".join(f"<div class='ln k' data-i='{i}' style='font-size:{fit(r['text']):.0f}px'><span class='wr'><span class='bg'>{escape(tx(r['text']))}</span>"
                           f"<span class='fg'>{escape(tx(r['text']))}</span></span></div>" for i, r in enumerate(tl))
        else:
            rows = "".join(f"<div class='ln' data-i='{i}'>" + " ".join(f"<span class='w'>{escape(tx(w))}</span>"
                           for w in r["text"].split()) + "</div>" for i, r in enumerate(tl))
        body = rows
        left = (sw - reach) / 2 if not vertical else sw * 0.06
        css = (font_faces(family) +
               f".ln{{position:absolute;left:{left:.0f}px;width:{reach - left:.0f}px;top:{top:.0f}px;text-align:center;"
               f"font-family:'{fam}';font-weight:800;font-size:{size:.0f}px;line-height:1.15;visibility:hidden}}"
               f".bg{{color:{color};opacity:.55;-webkit-text-stroke:{max(2, size // 22)}px rgba(0,0,0,.55);paint-order:stroke fill}}"
               f".fg{{position:absolute;left:0;right:0;top:0;color:{accent};-webkit-text-stroke:{max(2, size // 22)}px rgba(0,0,0,.55);"
               "paint-order:stroke fill;clip-path:inset(0 100% 0 0)}.k{white-space:nowrap}.wr{position:relative;display:inline-block}.k .fg{right:auto;white-space:nowrap}"
               f".w{{display:inline-block;color:{color};-webkit-text-stroke:{max(2, size // 22)}px rgba(0,0,0,.6);paint-order:stroke fill;"
               "opacity:0;transform:scale(.5)}")
        js = (f"const L={json.dumps(tl)};const ls=[...document.querySelectorAll('.ln')];const KAR={'true' if style == 'karaoke' else 'false'};"
              "window.seek=t=>{ls.forEach((el,i)=>{const l=L[i];const on=t>=l.at&&t<l.end;el.style.visibility=on?'visible':'hidden';"
              "if(!on)return;const span=Math.max(0.3,(l.end-l.sung)*0.85),p=Math.max(0,Math.min(1,(t-l.sung)/span));"
              "if(KAR){el.querySelector('.fg').style.clipPath=`inset(0 ${(1-p)*100}% 0 0)`;}"
              "else{const ws=[...el.querySelectorAll('.w')];ws.forEach((w,k)=>{const q=Math.max(0,Math.min(1,(t-l.sung-k*span/ws.length)/0.12));"
              "w.style.opacity=q;w.style.transform=`scale(${0.5+0.5*q+0.12*Math.sin(Math.PI*q)})`;});}"
              "el.style.opacity=Math.min(1,(t-l.at)/0.12,(l.end-t)/0.12);});};window.seek(0);")
    return _page(body, css, width, height, js), float(duration)

"""Motion-graphics text and cards of the kind the "made with Claude" reels Michael DMed show (DM reels #04 viashaan,
#07 withian.t, #08 sam.john.creates, 29 Nov 2026: intros and text animations built in code, not by hand in an app).

    word_swap       a fixed lead line with one word that keeps changing ("I'M A ... LIFTER / RUNNER / CODER")
    terminal_card   a code terminal that types its lines, cursor blinking (tool-building moments)
    tracking_title  a cinematic title whose letters drift apart as it fades out of a blur
    ui_card         an app-style card: a heading and rows that slide in one after another
    split_text      a word that splits along its middle, the halves sliding apart to show the next word

All are transparent pages laid over footage, sized for a frame whose short side is 1080 (see pagekit._stage), and
take `font` like every template. Words are parameters, never new effects (`--set words=...`).
"""

from __future__ import annotations

from html import escape

from .edl import EditError
from .pagekit import _page, _stage

EASE = "cubic-bezier(.2,.9,.2,1)"


def _fit(size: float, text: str, stage_w: float, em_per_char: float = 0.64, share: float = 0.9) -> float:
    """The font size, no bigger than `size`, at which `text` fits `share` of the frame width."""
    return min(size, share * stage_w / max(1.0, len(text) * em_per_char))


def _list(value, sep: str = ",") -> list[str]:
    items = value if isinstance(value, (list, tuple)) else str(value).split(sep)
    out = [str(v).strip() for v in items if str(v).strip()]
    if not out:
        raise EditError("give at least one word")
    return out


def word_swap(lead: str = "I'M A", words="LIFTER,RUNNER,CODER,CHESS NERD", every: float = 0.9,
              accent: str = "#ffe14a", color: str = "#ffffff", y: float = 0.32, size: float = 120,
              duration: float | None = None, width: int = 1080, height: int = 1920):
    """`lead` stays on screen; under it each of `words` rolls up out of a slot every `every` seconds, the last one stays."""
    ws = _list(words)
    if not 0.3 <= every <= 4:
        raise EditError("every is 0.3 to 4 seconds")
    sw, sh, _ = _stage(width, height)
    dur = float(duration or round(0.4 + every * len(ws) + 0.8, 2))
    size = _fit(size, max(ws, key=len), sw)
    css = (f".ws{{position:absolute;left:0;right:0;top:{y * sh:.0f}px;text-align:center;color:{color};font-weight:900;"
           f"line-height:1.05;animation:in .45s {EASE} both}}"
           f".lead{{font-size:{size * 0.55:.0f}px;letter-spacing:.04em;opacity:.92}}"
           f".slot{{position:relative;height:{size * 1.15:.0f}px;overflow:hidden;font-size:{size:.0f}px;color:{accent}}}"
           ".slot span{position:absolute;left:0;right:0;transform:translateY(110%)}"
           "@keyframes in{from{opacity:0;transform:translateY(30px)}to{opacity:1;transform:none}}"
           "@keyframes up{0%{transform:translateY(110%)}18%,82%{transform:translateY(0)}100%{transform:translateY(-110%)}}"
           "@keyframes last{from{transform:translateY(110%)}to{transform:translateY(0)}}")
    spans = []
    for i, w in enumerate(ws):
        at = 0.3 + i * every
        if i < len(ws) - 1:
            anim = f"animation:up {every * 1.2:.2f}s {EASE} {at:.2f}s both"
        else:
            anim = f"animation:last {every * 0.22:.2f}s {EASE} {at:.2f}s both"
        spans.append(f"<span style='{anim}'>{escape(w)}</span>")
    body = f"<div class='ws'><div class='lead'>{escape(lead)}</div><div class='slot'>{''.join(spans)}</div></div>"
    return _page(body, css, width, height), dur


def terminal_card(lines="$ uv run stylebrain build|building timeline v5 ...|done: 42 cuts, 0 problems", title: str = "terminal",
                  speed: float = 28.0, y: float = 0.3, accent: str = "#7CFFA0", duration: float | None = None,
                  width: int = 1080, height: int = 1920):
    """A dark terminal window that types `lines` (split on |) at `speed` characters a second, a line at a time,
    with a blinking block cursor. Lines starting with $ are the typed command (accent colour)."""
    ls = _list(lines, "|")
    if not 5 <= speed <= 120:
        raise EditError("speed is 5 to 120 characters a second")
    sw, sh, _ = _stage(width, height)
    cw = min(sw * 0.86, 940)
    t, rows, css_rows = 0.45, [], []
    for i, line in enumerate(ls):
        n = max(1, len(line))
        d = n / speed if line.startswith("$") else min(0.25, n / speed)       # output appears fast, commands are typed
        css_rows.append(f".l{i}{{width:0;animation:type{i} {d:.2f}s steps({n}) {t:.2f}s forwards}}"
                        f"@keyframes type{i}{{to{{width:{n}ch}}}}")
        cls = "cmd" if line.startswith("$") else "outp"
        rows.append(f"<div class='row'><span class='{cls} l{i}'>{escape(line)}</span></div>")
        t += d + (0.35 if line.startswith("$") else 0.12)
    dur = float(duration or round(t + 1.2, 2))
    css = (f".term{{position:absolute;left:50%;top:{y * sh:.0f}px;width:{cw:.0f}px;margin-left:-{cw / 2:.0f}px;"
           "background:rgba(13,15,19,.94);border:1px solid rgba(255,255,255,.12);border-radius:22px;overflow:hidden;"
           f"box-shadow:0 30px 80px rgba(0,0,0,.55);animation:pop .4s {EASE} both}}"
           ".bar{height:58px;display:flex;align-items:center;gap:12px;padding:0 24px;background:rgba(255,255,255,.05)}"
           ".dot{width:16px;height:16px;border-radius:50%}"
           ".ttl{flex:1;text-align:center;color:rgba(255,255,255,.55);font-size:24px;margin-right:64px}"
           ".code{padding:26px 30px 34px;font-family:'JetBrains Mono','SF Mono',Menlo,Consolas,monospace;font-size:31px;line-height:1.6}"
           ".row{white-space:pre}.row span{display:inline-block;overflow:hidden;vertical-align:bottom}"
           f".cmd{{color:{accent}}}.outp{{color:rgba(235,238,245,.86)}}"
           f".cur{{display:inline-block;width:.6em;height:1.1em;background:{accent};vertical-align:-.15em;"
           "animation:blink 1s steps(1) infinite}"
           "@keyframes blink{50%{opacity:0}}"
           "@keyframes pop{from{opacity:0;transform:translateY(40px) scale(.96)}to{opacity:1;transform:none}}"
           + "".join(css_rows))
    body = (f"<div class='term'><div class='bar'><i class='dot' style='background:#ff5f57'></i><i class='dot' style='background:#febc2e'></i>"
            f"<i class='dot' style='background:#28c840'></i><div class='ttl'>{escape(title)}</div></div>"
            f"<div class='code'>{''.join(rows)}<span class='cur'></span></div></div>")
    return _page(body, css, width, height), dur


def tracking_title(text: str = "STAT MAXING", sub: str = "", color: str = "#ffffff", y: float = 0.4, size: float = 110,
                   spread: float = 0.35, duration: float = 3.5, width: int = 1080, height: int = 1920):
    """A cinematic title: out of a blur and soft, its letter spacing grows slowly by `spread` em over the whole
    clip, then it fades. `sub` is a small line under it that arrives a beat later."""
    if not 0 <= spread <= 1.2:
        raise EditError("spread is 0 to 1.2 (em of extra letter spacing)")
    sw, sh, _ = _stage(width, height)
    size = _fit(size, text, sw, 0.66 + spread)            # still inside the frame once the letters have spread
    css = (f".tt{{position:absolute;left:0;right:0;top:{y * sh:.0f}px;text-align:center;color:{color}}}"
           f".big{{font-size:{size:.0f}px;font-weight:800;white-space:nowrap;letter-spacing:.02em;"
           f"animation:track {duration:.2f}s cubic-bezier(.25,.1,.25,1) both,blurin 1.1s ease-out both,"
           f"out .5s ease-in {duration - 0.5:.2f}s forwards}}"
           f".sub{{font-size:{size * 0.28:.0f}px;letter-spacing:.42em;margin-top:.9em;opacity:0;text-transform:uppercase;"
           f"animation:subin .8s ease-out .7s forwards,out .5s ease-in {duration - 0.5:.2f}s forwards}}"
           f"@keyframes track{{from{{letter-spacing:.02em}}to{{letter-spacing:{0.02 + spread:.2f}em}}}}"
           "@keyframes blurin{from{filter:blur(18px);opacity:0}to{filter:blur(0);opacity:1}}"
           "@keyframes subin{from{opacity:0;transform:translateY(12px)}to{opacity:.8;transform:none}}"
           "@keyframes out{to{opacity:0}}")
    s = f"<div class='sub'>{escape(sub)}</div>" if sub else ""
    body = f"<div class='tt'><div class='big'>{escape(text)}</div>{s}</div>"
    return _page(body, css, width, height), float(duration)


def ui_card(title: str = "TODAY", rows="Squat:330 kg|Bench:160 kg|Deadlift:270 kg|2-mile:13:25", accent: str = "#ffe14a",
            y: float = 0.22, stagger: float = 0.18, duration: float = 4.0, width: int = 1080, height: int = 1920):
    """An app-style card (dark, thin light border, rounded): `title`, then `rows` ("label:value" split on |)
    sliding in one after another every `stagger` seconds, each value in the accent colour."""
    items = []
    for r in _list(rows, "|"):
        label, _, value = r.partition(":")
        items.append((label.strip(), value.strip()))
    if not 0.05 <= stagger <= 1:
        raise EditError("stagger is 0.05 to 1 second")
    sw, sh, _ = _stage(width, height)
    cw = min(sw * 0.8, 860)
    css = (f".ui{{position:absolute;left:50%;top:{y * sh:.0f}px;width:{cw:.0f}px;margin-left:-{cw / 2:.0f}px;"
           "background:rgba(16,18,23,.86);border:1.5px solid rgba(255,255,255,.16);border-radius:34px;padding:38px 44px 30px;"
           f"box-shadow:0 30px 90px rgba(0,0,0,.5);color:#fff;animation:pop .45s {EASE} both,out .35s ease-in {duration - 0.35:.2f}s forwards}}"
           ".hd{font-size:30px;letter-spacing:.24em;opacity:.6;margin-bottom:18px}"
           ".r{display:flex;justify-content:space-between;align-items:baseline;padding:20px 0;border-top:1px solid rgba(255,255,255,.1);"
           f"font-size:44px;opacity:0;animation:slide .5s {EASE} forwards}}"
           f".r b{{color:{accent};font-weight:800;font-variant-numeric:tabular-nums}}"
           "@keyframes pop{from{opacity:0;transform:translateY(50px) scale(.95)}to{opacity:1;transform:none}}"
           "@keyframes slide{from{opacity:0;transform:translateX(-40px)}to{opacity:1;transform:none}}"
           "@keyframes out{to{opacity:0;transform:translateY(-20px)}}")
    rs = "".join(f"<div class='r' style='animation-delay:{0.35 + i * stagger:.2f}s'><span>{escape(a)}</span><b>{escape(b)}</b></div>"
                 for i, (a, b) in enumerate(items))
    body = f"<div class='ui'><div class='hd'>{escape(title)}</div>{rs}</div>"
    return _page(body, css, width, height), float(duration)


def split_text(words="BEFORE,AFTER", every: float = 1.1, color: str = "#ffffff", accent: str = "#ffe14a",
               y: float = 0.36, size: float = 170, duration: float | None = None, width: int = 1080, height: int = 1920):
    """Each word in turn splits along its middle: the top half slides left, the bottom half right, and the next
    word (accent colour) is underneath. The last word stays."""
    ws = _list(words)
    if len(ws) < 2:
        raise EditError("split_text needs two or more words")
    sw, sh, _ = _stage(width, height)
    dur = float(duration or round(0.5 + every * (len(ws) - 1) + 1.0, 2))
    size = _fit(size, max(ws, key=len), sw, 0.68)
    css = (f".sp{{position:absolute;left:0;right:0;top:{y * sh:.0f}px;height:{size * 1.2:.0f}px;font-size:{size:.0f}px;"
           f"font-weight:900;line-height:{size * 1.2:.0f}px;text-align:center;animation:in .4s {EASE} both}}"
           ".w{position:absolute;inset:0;white-space:nowrap}"
           ".top{clip-path:inset(0 0 50% 0)}.bot{clip-path:inset(50% 0 0 0)}"
           "@keyframes in{from{opacity:0;transform:scale(.9)}to{opacity:1;transform:none}}"
           f"@keyframes goL{{to{{transform:translateX(-{sw:.0f}px)}}}}@keyframes goR{{to{{transform:translateX({sw:.0f}px)}}}}"
           "@keyframes show{to{opacity:1}}")
    layers = []
    for i, w in enumerate(ws):
        col = color if i % 2 == 0 else accent
        z = len(ws) - i
        appear = "" if i == 0 else f"opacity:0;animation:show .01s linear {0.5 + every * (i - 1):.2f}s forwards;"
        if i < len(ws) - 1:
            at = 0.5 + every * i
            for half, anim in (("top", "goL"), ("bot", "goR")):
                layers.append(f"<div class='w {half}' style='color:{col};z-index:{z};{appear}'>"
                              f"<div style='animation:{anim} .55s cubic-bezier(.7,0,.2,1) {at:.2f}s forwards'>{escape(w)}</div></div>")
        else:
            layers.append(f"<div class='w' style='color:{col};z-index:{z};{appear}'>{escape(w)}</div>")
    body = f"<div class='sp'>{''.join(layers)}</div>"
    return _page(body, css, width, height), dur

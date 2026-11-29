"""The phone volume slider that moves with the song (from the iPhone edit Michael sent, 29 Nov 2026).

Studied frame by frame: Control Center slides in, then a tall rounded capsule sits beside the
subject with a speaker above it; its white fill climbs in steps toward full as the song builds,
jumping up on each hit and settling back a little between them. Then the panel collapses and the
video cuts to the action. `volume_slider` is that capsule (kind "capsule") or the small volume pill
that drops in at the top-left edge when the side buttons are pressed (kind "hud"); the pixel
version is `pixel.pixel_volume`. Both read their levels from `music.slider_levels`: given outright,
followed from the song (`audio`, `audio_start`) or a steady beat stand-in (`bpm`).
"""

from __future__ import annotations

import json
from html import escape

from .edl import EditError
from .music import slider_levels
from .pagekit import _page, _stage
from .placement import rail

KINDS = ("capsule", "hud")
ICONS = ("speaker", "sun")

SUN = ("<svg class='{cls}' viewBox='0 0 24 24' width='{w:.0f}' height='{w:.0f}'><circle cx='12' cy='12' r='4.6' fill='{c}'/>"
       + "".join(f"<rect x='11' y='1.2' width='2' height='4' rx='1' fill='{{c}}' transform='rotate({a} 12 12)'/>"
                 for a in range(0, 360, 45)) + "</svg>")

SPEAKER = ("<svg class='{cls}' viewBox='0 0 32 24' width='{w:.0f}' height='{h:.0f}'>"
           "<path d='M2 8h5l7-6v20l-7-6H2z' fill='{c}'/>"
           "<path class='w1' d='M18 8.5q2.5 3.5 0 7' stroke='{c}' stroke-width='2.4' fill='none' stroke-linecap='round'/>"
           "<path class='w2' d='M21.5 5.5q5 6.5 0 13' stroke='{c}' stroke-width='2.4' fill='none' stroke-linecap='round'/>"
           "<path class='w3' d='M25 2.5q7.5 9.5 0 19' stroke='{c}' stroke-width='2.4' fill='none' stroke-linecap='round'/>"
           "<path class='mute' d='M17 6l10 12M27 6L17 18' stroke='{c}' stroke-width='2.4' stroke-linecap='round'/></svg>")

LEVEL_JS = """
const L=__LEVELS__,A=__AT__,D=__DUR__;
function lvl(k){if(k<=L[0][0])return L[0][1];for(let i=1;i<L.length;i++){if(k<=L[i][0]){const a=L[i-1],b=L[i];
return a[1]+(b[1]-a[1])*(k-a[0])/((b[0]-a[0])||1);}}return L[L.length-1][1];}
function waves(root,v){const n=v<0.02?-1:v<0.34?1:v<0.67?2:3;root.querySelectorAll('.w1,.w2,.w3').forEach((w,i)=>
w.style.opacity=i<n?1:0.18);const m=root.querySelector('.mute');if(m)m.style.opacity=n<0?1:0;}
"""


def level_script(levels: list, at: float, duration: float) -> str:
    return (LEVEL_JS.replace("__LEVELS__", json.dumps(levels)).replace("__AT__", f"{at}")
            .replace("__DUR__", f"{duration}"))


def volume_slider(kind: str = "capsule", levels: list | None = None, audio: str | None = None,
                  audio_start: float = 0.0, bpm: float = 120.0, mode: str = "build", react: float = 0.3,
                  low: float = 0.12, high: float = 1.0, at: float = 0.0, x: float | None = None,
                  y: float | None = None, size: float = 1.0, accent: str = "#ffffff",
                  track: str = "rgba(44,44,48,.62)", icon: str = "speaker", dim: bool = False,
                  base: float | None = None, duration: float = 3.0, width: int = 1080, height: int = 1920):
    """A phone volume slider whose fill moves with the song. kind "capsule": the tall rounded bar beside
    him with a speaker above, its fill rising as the song builds and pulsing on each hit (the iPhone edit);
    kind "hud": the slim pill that drops in at the top-left edge, speaker inside. Levels come from `levels`
    ([[t, 0-1], ...] counted from `at`, or plain numbers spread over the time on screen), else from the
    song `audio` from `audio_start` (where the song is when the slider appears), else a steady `bpm`.
    mode "build" climbs low to high and dips by `react` between hits; "follow" is the loudness itself.
    Pops in at `at` with a small overshoot, stretches when it hits full, fades in the last 0.3 s.
    `accent` colours the fill (white like the phone, or the video's own colour). icon "sun" with dim
    makes it the brightness slider (see `brightness_slider`)."""
    if icon not in ICONS:
        raise EditError(f"the slider icon is one of {', '.join(ICONS)}")
    if kind not in KINDS:
        raise EditError(f"the volume slider kind is one of {', '.join(KINDS)}")
    if not 0 <= at < duration - 0.5 or not 0.4 <= size <= 2.5:
        raise EditError("the volume slider needs 0 <= at < duration - 0.5 and size 0.4 to 2.5")
    lv = slider_levels(duration - at, levels, audio, audio_start, bpm, mode, low, high, react)
    sw, sh, _ = _stage(width, height)
    vertical = height > width
    glyph = SPEAKER if icon == "speaker" else SUN
    if kind == "capsule":
        cw, ch, ic = 150 * size, 400 * size, 84 * size
        cx = (x if x is not None else (min(0.72, rail() - 0.03 - cw / 2 / sw) if vertical else 0.80)) * sw
        top = (y if y is not None else (0.36 if vertical else 0.24)) * sh
        css = (f".vs{{position:absolute;left:{cx - cw / 2:.0f}px;top:{top:.0f}px;width:{cw:.0f}px;"
               f"transform-origin:50% 100%}}.vs .ic{{display:block;margin:0 auto {22 * size:.0f}px;"
               f"filter:drop-shadow(0 2px 6px rgba(0,0,0,.45))}}"
               f".tr{{position:relative;width:{cw:.0f}px;height:{ch:.0f}px;border-radius:{cw / 2.4:.0f}px;"
               f"background:{track};overflow:hidden;box-shadow:0 10px 40px rgba(0,0,0,.35),"
               f"inset 0 0 0 1px rgba(255,255,255,.08);transform-origin:50% 100%}}"
               f".fl{{position:absolute;left:0;right:0;bottom:0;height:0;background:{accent}}}")
        body = ("<div class='vs'>" + glyph.format(cls="ic", w=ic, h=ic * 0.75, c="#ffffff") +
                "<div class='tr'><div class='fl'></div></div></div>")
    else:
        cw, ch, ic = 92 * size, 290 * size, 46 * size
        left = (x if x is not None else 0.035) * sw - (cw / 2 if x is not None else 0)
        top = (y if y is not None else 0.07) * sh
        css = (f".vs{{position:absolute;left:{left:.0f}px;top:{top:.0f}px;width:{cw:.0f}px;transform-origin:0 0}}"
               f".tr{{position:relative;width:{cw:.0f}px;height:{ch:.0f}px;border-radius:{cw / 2.2:.0f}px;"
               f"background:{track};overflow:hidden;box-shadow:0 8px 30px rgba(0,0,0,.35);transform-origin:50% 100%}}"
               f".fl{{position:absolute;left:0;right:0;bottom:0;height:0;background:{accent}}}"
               f".ic{{position:absolute;left:50%;bottom:{18 * size:.0f}px;transform:translateX(-50%);"
               f"mix-blend-mode:difference}}")
        body = ("<div class='vs'><div class='tr'><div class='fl'></div>" +
                glyph.format(cls="ic", w=ic, h=ic * 0.75, c="#ffffff") + "</div></div>")
    b0 = lv[0][1] if base is None else float(base)
    if dim:      # the phone dims the whole screen as the slider goes down: a black layer under the slider
        css += ".dm{position:absolute;inset:0;background:#000;opacity:0}"
        body = "<div class='dm'></div>" + body
    js = (level_script(lv, at, duration) + f"const DIM={'true' if dim else 'false'},B0={b0};" +
          "const vs=document.querySelector('.vs'),tr=document.querySelector('.tr'),fl=document.querySelector('.fl');"
          f"const HUD={'true' if kind == 'hud' else 'false'};"
          "window.seek=t=>{const k=t-A;vs.style.visibility=k>=0?'visible':'hidden';if(k<0)return;"
          "const p=Math.min(k/0.28,1),o=1+0.08*Math.sin(Math.PI*p)*(1-p);const out=Math.max(0,Math.min(1,(D-t)/0.3));"
          "const g=(0.82+0.18*(1-Math.pow(1-p,3)))*o*(0.92+0.08*out);"
          "vs.style.opacity=Math.min(1,k/0.12)*out;"
          "vs.style.transform=HUD?`translateX(${(1-Math.min(k/0.22,1))*-140}%) scale(${0.96+0.04*out})`:`scale(${g})`;"
          "const v=lvl(k);fl.style.height=(v*100)+'%';tr.style.transform=v>=0.98?'scaleY(1.035)':'none';"
          "waves(vs,v);if(DIM){document.querySelector('.dm').style.opacity=Math.max(0,B0-v)*0.85*Math.min(1,k/0.12)*out;}};"
          "window.seek(0);")
    return _page(body, css, width, height, js), float(duration)


def brightness_slider(levels: list | None = None, kind: str = "capsule", at: float = 0.0, dim: bool = True,
                      base: float | None = None, x: float | None = None, y: float | None = None, size: float = 1.0,
                      accent: str = "#ffffff", duration: float = 3.0, width: int = 1080, height: int = 1920):
    """The phone brightness slider (a sun over the bar). `levels` ([[t, 0-1], ...] from `at`, or numbers
    spread over the time) move the fill; with `dim` the picture under it darkens as the level drops below
    `base` (the level where the picture is as filmed; default the first level), like the phone's screen.
    To make the clip itself brighter as the slider goes up, bake it with `stylebrain brightness` using the
    same levels. Default: turned down, then all the way up."""
    lv = levels if levels is not None else [[0, 0.6], [0.5, 0.6], [1.1, 0.1], [1.7, 0.1], [2.3, 1.0]]
    return volume_slider(kind=kind, levels=lv, at=at, x=x, y=y, size=size, accent=accent, icon="sun", dim=dim,
                         base=base, duration=duration, width=width, height=height)


# ---- Control Center: the swipe-down panel with the song playing, brightness and volume ----

_I = {  # small white line icons, 24x24
    "plane": "<path d='M21 15.5v-2l-8-5V3.5a1.5 1.5 0 0 0-3 0V8.5l-8 5v2l8-2.5V19l-2 1.5V22l3.5-1 3.5 1v-1.5L13 19v-6z' fill='#fff'/>",
    "wifi": "<path d='M2 9a15 15 0 0 1 20 0M5.5 12.5a10 10 0 0 1 13 0M9 16a5 5 0 0 1 6 0' stroke='#fff' stroke-width='2.4' fill='none' stroke-linecap='round'/><circle cx='12' cy='19.5' r='1.7' fill='#fff'/>",
    "hotspot": "<circle cx='12' cy='12' r='2.4' fill='#fff'/><path d='M7.5 16.5a6.4 6.4 0 0 1 0-9M16.5 7.5a6.4 6.4 0 0 1 0 9M4.6 19.4a10.5 10.5 0 0 1 0-14.8M19.4 4.6a10.5 10.5 0 0 1 0 14.8' stroke='#fff' stroke-width='2' fill='none' stroke-linecap='round'/>",
    "bars": "<rect x='3' y='15' width='3.6' height='6' rx='1' fill='#fff'/><rect x='8.5' y='11' width='3.6' height='10' rx='1' fill='#fff'/><rect x='14' y='7' width='3.6' height='14' rx='1' fill='#fff'/><rect x='19.5' y='3' width='3.6' height='18' rx='1' fill='#fff' opacity='.5'/>",
    "bt": "<path d='M7 7l10 10-5 4V3l5 4L7 17' stroke='#fff' stroke-width='2' fill='none' stroke-linejoin='round'/>",
    "lock": "<path d='M19 12a7 7 0 1 1-3-5.7' stroke='#fff' stroke-width='2' fill='none'/><rect x='9' y='11' width='6' height='5' rx='1' fill='#fff'/><path d='M10.2 11V9.6a1.8 1.8 0 0 1 3.6 0V11' stroke='#fff' stroke-width='1.6' fill='none'/>",
    "mirror": "<rect x='3' y='5' width='13' height='10' rx='2' stroke='#fff' stroke-width='2' fill='none'/><rect x='8' y='9' width='13' height='10' rx='2' fill='#fff'/>",
    "moon": "<path d='M15 3a9 9 0 1 0 6 15A8 8 0 0 1 15 3z' fill='#fff'/>",
    "torch": "<path d='M8 2h8v4l-2 4v11a2 2 0 0 1-4 0V10L8 6z' fill='#fff'/>",
    "calc": "<rect x='5' y='2' width='14' height='20' rx='3' stroke='#fff' stroke-width='2' fill='none'/><rect x='8' y='5' width='8' height='4' fill='#fff'/>"
            "<circle cx='9' cy='13' r='1.2' fill='#fff'/><circle cx='15' cy='13' r='1.2' fill='#fff'/><circle cx='9' cy='17.5' r='1.2' fill='#fff'/><circle cx='15' cy='17.5' r='1.2' fill='#fff'/>",
    "camera": "<path d='M3 8a2 2 0 0 1 2-2h3l2-2h4l2 2h3a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z' fill='#fff'/><circle cx='12' cy='13' r='4' fill='#3a3a40'/>",
    "battery": "<rect x='2' y='7' width='18' height='10' rx='3' stroke='#fff' stroke-width='2' fill='none'/><rect x='4.5' y='9.5' width='5' height='5' rx='1' fill='#fff'/><rect x='21' y='10' width='1.6' height='4' rx='.8' fill='#fff'/>",
    "timer": "<circle cx='12' cy='13' r='8' stroke='#fff' stroke-width='2' fill='none'/><path d='M12 13V8M9 2h6' stroke='#fff' stroke-width='2' stroke-linecap='round'/>",
    "note": "<rect x='4' y='3' width='14' height='18' rx='2' stroke='#fff' stroke-width='2' fill='none'/><path d='M7 8h8M7 12h8M7 16h4' stroke='#fff' stroke-width='2' stroke-linecap='round'/>",
    "qr": "<path d='M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3z' stroke='#fff' stroke-width='2' fill='none'/><path d='M14 14h3v3h-3zM18 18h3v3h-3z' fill='#fff'/>",
    "airplay": "<path d='M5 17a9 9 0 1 1 14 0' stroke='#fff' stroke-width='2' fill='none' stroke-linecap='round'/><path d='M8.5 14a5 5 0 1 1 7 0' stroke='#fff' stroke-width='2' fill='none' stroke-linecap='round'/><path d='M12 15l4 6H8z' fill='#fff'/>",
    "prev": "<path d='M12 6v12L4 12zM20 6v12l-8-6z' fill='#fff'/>",
    "next": "<path d='M12 6v12l8-6zM4 6v12l8-6z' fill='#fff'/>",
    "pause": "<rect x='6' y='5' width='4' height='14' rx='1' fill='#fff'/><rect x='14' y='5' width='4' height='14' rx='1' fill='#fff'/>",
    "person": "<circle cx='12' cy='8' r='4' fill='#fff'/><path d='M4 21a8 8 0 0 1 16 0z' fill='#fff'/>",
    "gear": "<circle cx='12' cy='12' r='7' stroke='#fff' stroke-width='2.4' stroke-dasharray='3 2.5' fill='none'/><circle cx='12' cy='12' r='3' fill='#fff'/>",
    "badge": "<rect x='5' y='3' width='14' height='18' rx='2' fill='#fff'/><circle cx='12' cy='10' r='2.5' fill='#3a3a40'/><path d='M8 17a4 4 0 0 1 8 0z' fill='#3a3a40'/>",
}


def _icon(name: str, px: float, extra: str = "") -> str:
    return f"<svg class='i {extra}' viewBox='0 0 24 24' width='{px:.0f}' height='{px:.0f}'>{_I[name]}</svg>"


def song_info(audio: str | None) -> dict:
    """Title, artist and cover picture (as a data URL) read from a song file's tags, where it has them."""
    import base64
    import subprocess
    from pathlib import Path

    out = {"title": "", "artist": "", "art": ""}
    if not audio or not Path(audio).exists():
        return out
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags=title,artist", "-of", "json", audio],
                           capture_output=True, text=True, timeout=30)
        tags = {k.lower(): v for k, v in json.loads(r.stdout or "{}").get("format", {}).get("tags", {}).items()}
        out["title"], out["artist"] = tags.get("title", ""), tags.get("artist", "")
        pic = subprocess.run(["ffmpeg", "-v", "error", "-i", audio, "-an", "-frames:v", "1", "-vf", "scale=240:240",
                              "-f", "image2pipe", "-vcodec", "mjpeg", "-"], capture_output=True, timeout=30).stdout
        if pic:
            out["art"] = "data:image/jpeg;base64," + base64.b64encode(pic).decode()
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return out


def _art_url(art: str | None) -> str:
    import base64
    from pathlib import Path

    if not art:
        return ""
    if art.startswith("data:"):
        return art
    p = Path(art)
    if not p.exists():
        raise EditError(f"no cover picture at {art}")
    kind = "png" if p.suffix.lower() == ".png" else "jpeg"
    return f"data:image/{kind};base64," + base64.b64encode(p.read_bytes()).decode()


def control_center(title: str = "", artist: str = "", art: str | None = None, audio: str | None = None,
                   audio_start: float = 0.0, volume: list | None = None, brightness: list | None = None,
                   bpm: float = 120.0, mode: str = "build", react: float = 0.3, low: float = 0.25,
                   at: float = 0.0, close: float | None = None, focus_at: float | None = None,
                   focus: str = "Do Not Disturb", tilt: float = 0.0, dim: float = 0.35, accent: str = "#2f7dfb",
                   x: float | None = None, y: float | None = None, size: float = 0.9, duration: float = 4.0,
                   width: int = 1080, height: int = 1920):
    """The phone's swipe-down Control Center over the video (from the iPhone edit Michael sent): glass tiles
    drop in from the top, with the song that is playing (cover, `title`, `artist`, pause and skip), and the
    brightness and volume sliders moving. The volume follows the song (`audio` from `audio_start`, or
    `volume` levels, or a steady `bpm`); brightness follows `brightness` levels and dims the picture as it
    drops. With `audio`, the title, artist and cover come from the song's own tags unless given; `art` is
    a picture of the cover. `focus_at` (seconds from `at`) swaps to the Focus list and switches `focus` on
    with a flash of light ("Do Not Disturb" before a heavy set), then back. `tilt` turns the panel in 3D
    (degrees), like one tracked onto a wall. Slides back up at `close` (default the last 0.35 s)."""
    if not 0 <= at < duration - 1.0 or not 0.5 <= size <= 1.4 or not -30 <= tilt <= 30 or not 0 <= dim <= 0.9:
        raise EditError("the control center needs 0 <= at < duration - 1, size 0.5 to 1.4, tilt -30 to 30, dim 0 to 0.9")
    end = duration - 0.35 if close is None else float(close)
    if not at + 0.6 <= end <= duration:
        raise EditError("close must come at least 0.6 s after at, and within the length")
    if focus_at is not None and not 0.4 <= focus_at <= end - at - 1.0:
        raise EditError("focus_at must leave the panel 0.4 s first and 1 s after it before closing")
    info = song_info(audio)
    title, artist = title or info["title"] or "Now Playing", artist or info["artist"]
    art_url = _art_url(art) or info["art"]
    vol = slider_levels(duration - at, volume, audio, audio_start, bpm, mode, low, 1.0, react)
    bri = slider_levels(duration - at, brightness if brightness is not None else [0.62, 0.62])
    sw, sh, _ = _stage(width, height)
    U, G = 168 * size, 24 * size
    big = 2 * U + G
    pw = 4 * U + 3 * G
    left = (x * sw - pw / 2) if x is not None else max(40 * size, min(70.0, (rail() - 0.02) * sw - pw)) if height > width else sw * 0.62 - pw / 2
    top = (y if y is not None else (0.15 if height > width else 0.06)) * sh

    def tile(cx, cy, w, h, inner, cls="", round_=False):
        r = min(w, h) / 2 if round_ else 44 * size
        return (f"<div class='t {cls}' style='left:{cx:.0f}px;top:{cy:.0f}px;width:{w:.0f}px;height:{h:.0f}px;"
                f"border-radius:{r:.0f}px'>{inner}</div>")

    c = [0, U + G, 2 * (U + G), 3 * (U + G)]
    r = [0, big + G, big + G + U + G, big + G + 2 * (U + G), big + G + 3 * (U + G)]
    ic = 64 * size
    circ = 128 * size
    conn = "".join(f"<div class='cb' style='left:{px:.0f}px;top:{py:.0f}px;width:{circ:.0f}px;height:{circ:.0f}px;"
                   f"background:{bg}'>{_icon(n, ic * 0.9)}</div>"
                   for n, px, py, bg in (("plane", 30 * size, 30 * size, "rgba(120,120,128,.55)"),
                                         ("hotspot", big - circ - 30 * size, 30 * size, accent),
                                         ("wifi", 30 * size, big - circ - 30 * size, accent)))
    mini = "".join(f"<div class='cb' style='left:{px:.0f}px;top:{py:.0f}px;width:{circ * 0.48:.0f}px;height:{circ * 0.48:.0f}px;"
                   f"background:{bg}'>{_icon(n, ic * 0.45)}</div>"
                   for n, px, py, bg in (("bars", big - circ - 30 * size, big - circ - 30 * size, "#34c759"),
                                         ("bt", big - circ * 0.48 - 30 * size, big - circ - 30 * size, accent)))
    cover = (f"<img class='art' src='{art_url}'>" if art_url else
             f"<div class='art gen'>{escape((title or '?')[:1].upper())}</div>")
    now = (f"{cover}<div class='ap'>{_icon('airplay', 44 * size)}</div>"
           f"<div class='ti'>{escape(title)}</div><div class='ar'>{escape(artist)}</div>"
           f"<div class='pr'><div class='pf'></div></div>"
           f"<div class='ct'>{_icon('prev', 54 * size)}{_icon('pause', 60 * size)}{_icon('next', 54 * size)}</div>")
    slider = lambda cls, glyph: (f"<div class='fl {cls}'></div><div class='si'>{glyph}</div>")  # noqa: E731
    sun = SUN.format(cls="ic", w=58 * size, c="#ffffff")
    spk = SPEAKER.format(cls="ic", w=64 * size, h=48 * size, c="#ffffff")
    tiles = [
        tile(c[0], r[0], big, big, conn + mini, "conn"),
        tile(c[2], r[0], big, big, now, "now"),
        tile(c[0], r[1], U, U, _icon("lock", ic), round_=True), tile(c[1], r[1], U, U, _icon("mirror", ic), round_=True),
        tile(c[2], r[1], U, big, slider("fb", sun), "sl"), tile(c[3], r[1], U, big, slider("fv", spk), "sl"),
        tile(c[0], r[2], big, U, f"{_icon('moon', ic * 0.8)}<span class='fo'>Focus</span>", "focus", round_=True),
    ] + [tile(c[i], r[3], U, U, _icon(n, ic), round_=True) for i, n in enumerate(("torch", "calc", "camera", "battery"))] + [
        tile(c[i], r[4], U, U, _icon(n, ic), round_=True) for i, n in enumerate(("timer", "note", "qr"))] + [
        tile(c[3], r[4], U, U, "<div class='rec'></div>", "recb", round_=True)]
    rows = [(focus, "On", "moon"), ("Personal", "", "person"), ("Reduce Interruptions", "Only important notifications", "gear"),
            ("Work", "Get things done", "badge")]
    flist = "".join(f"<div class='fr{' on' if i == 0 else ''}' style='top:{i * (U * 0.82 + G):.0f}px;height:{U * 0.82:.0f}px'>"
                    f"{_icon(ico, 46 * size)}<div class='fx'><b>{escape(a)}</b><small>{escape(b)}</small></div></div>"
                    for i, (a, b, ico) in enumerate(rows))
    ph = r[4] + U
    css = (f".dm{{position:absolute;inset:0;background:#000;opacity:0}}"
           f".bd{{position:absolute;inset:0;background:#000;opacity:0}}"
           f".cc{{position:absolute;left:{left:.0f}px;top:{top:.0f}px;width:{pw:.0f}px;height:{ph:.0f}px;"
           f"transform-origin:50% 0;font-family:-apple-system,'SF Pro Display','Inter','Helvetica Neue',Arial,sans-serif;color:#fff}}"
           f".pn,.fl2{{position:absolute;inset:0}}"
           f".t{{position:absolute;background:rgba(58,58,64,.58);box-shadow:inset 0 0 0 1.5px rgba(255,255,255,.14),0 10px 30px rgba(0,0,0,.25);"
           f"overflow:hidden;display:flex;align-items:center;justify-content:center}}"
           f".cb{{position:absolute;border-radius:50%;display:flex;align-items:center;justify-content:center}}"
           f".now{{display:block}}.art{{position:absolute;left:{26 * size:.0f}px;top:{26 * size:.0f}px;width:{120 * size:.0f}px;"
           f"height:{120 * size:.0f}px;border-radius:{18 * size:.0f}px;object-fit:cover}}"
           f".gen{{background:linear-gradient(135deg,{accent},#1b1b22);display:flex;align-items:center;justify-content:center;"
           f"font-size:{64 * size:.0f}px;font-weight:800}}"
           f".ap{{position:absolute;right:{24 * size:.0f}px;top:{24 * size:.0f}px}}"
           f".ti,.ar{{position:absolute;left:{26 * size:.0f}px;right:{20 * size:.0f}px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}"
           f".ti{{top:{166 * size:.0f}px;font-size:{34 * size:.0f}px;font-weight:700}}"
           f".ar{{top:{208 * size:.0f}px;font-size:{30 * size:.0f}px;color:rgba(255,255,255,.6)}}"
           f".pr{{position:absolute;left:{26 * size:.0f}px;right:{26 * size:.0f}px;top:{258 * size:.0f}px;height:{5 * size:.0f}px;"
           f"border-radius:3px;background:rgba(255,255,255,.25)}}.pf{{height:100%;width:30%;border-radius:3px;background:#fff}}"
           f".ct{{position:absolute;left:0;right:0;bottom:{22 * size:.0f}px;display:flex;justify-content:space-evenly;align-items:center}}"
           f".sl{{display:block}}.fl{{position:absolute;left:0;right:0;bottom:0;height:0;background:#fff}}"
           f".si{{position:absolute;left:0;right:0;bottom:{30 * size:.0f}px;display:flex;justify-content:center;mix-blend-mode:difference}}"
           f".focus{{justify-content:flex-start;gap:{18 * size:.0f}px;padding-left:{32 * size:.0f}px;box-sizing:border-box}}"
           f".fo{{font-size:{36 * size:.0f}px;font-weight:600}}"
           f".rec{{width:{82 * size:.0f}px;height:{82 * size:.0f}px;border-radius:50%;background:#ff3b30;box-shadow:0 0 0 {14 * size:.0f}px #fff}}"
           f".recb{{background:rgba(255,255,255,.92)}}"
           f".fl2{{opacity:0}}.fr{{position:absolute;left:0;width:{big + U * 0.9:.0f}px;border-radius:{60 * size:.0f}px;"
           f"background:rgba(58,58,64,.58);box-shadow:inset 0 0 0 1.5px rgba(255,255,255,.14);display:flex;align-items:center;"
           f"gap:{24 * size:.0f}px;padding:0 {34 * size:.0f}px;box-sizing:border-box}}"
           f".fx{{display:flex;flex-direction:column;font-size:{32 * size:.0f}px}}.fx small{{font-size:{22 * size:.0f}px;opacity:.6}}"
           f".fr.lit{{background:#fff;color:#111}}.fr.lit svg path,.fr.lit svg circle{{fill:#5e5ce6}}"
           f".flare{{position:absolute;left:-30%;top:{-U * 0.6:.0f}px;width:160%;height:{U * 2:.0f}px;opacity:0;"
           f"background:radial-gradient(closest-side,rgba(255,255,255,.95),rgba(255,255,255,.35) 40%,transparent)}}")
    body = (f"<div class='dm'></div><div class='cc'><div class='pn'>{''.join(tiles)}</div>"
            f"<div class='fl2'>{flist}<div class='flare'></div></div></div><div class='bd'></div>")
    vol_js = json.dumps(vol)
    js = (level_script(bri, at, duration) +
          f"const V={vol_js},END={end},DIM={dim},TILT={tilt},FA={'null' if focus_at is None else focus_at},B0={bri[0][1]};"
          "function vl(k){if(k<=V[0][0])return V[0][1];for(let i=1;i<V.length;i++){if(k<=V[i][0]){const a=V[i-1],b=V[i];"
          "return a[1]+(b[1]-a[1])*(k-a[0])/((b[0]-a[0])||1);}}return V[V.length-1][1];}"
          "const cc=document.querySelector('.cc'),pn=document.querySelector('.pn'),fl2=document.querySelector('.fl2'),"
          "dm=document.querySelector('.dm'),bd=document.querySelector('.bd'),ts=[...document.querySelectorAll('.pn .t')],"
          "fb=document.querySelector('.fb'),fv=document.querySelector('.fv'),pf=document.querySelector('.pf'),"
          "on=document.querySelector('.fr.on'),fla=document.querySelector('.flare');"
          "const ease=p=>1-Math.pow(1-Math.min(Math.max(p,0),1),3);"
          "window.seek=t=>{const k=t-A;cc.style.visibility=k>=0&&t<=END+0.35?'visible':'hidden';"
          "const op=ease(k/0.35),cl=ease((t-END)/0.3);const shown=k<0?0:op*(1-cl);"
          "dm.style.opacity=DIM*shown;"
          "cc.style.transform=`perspective(1800px) rotateY(${TILT}deg) translateY(${(-(1-op)*14-cl*30)}%) scale(${0.94+0.06*op})`;"
          "cc.style.opacity=shown;"
          "ts.forEach((el,i)=>{const p=ease((k-0.03*(i%4))/0.3);el.style.transform=`translateY(${(1-p)*-40}px) scale(${0.9+0.1*p})`;});"
          "fv.style.height=(vl(Math.max(k,0))*100)+'%';const b=lvl(Math.max(k,0));fb.style.height=(b*100)+'%';"
          "bd.style.opacity=k<0?0:Math.max(0,B0-b)*0.85;"
          "pf.style.width=(30+Math.max(k,0)*1.2)+'%';"
          "let f=0;if(FA!==null){const q=k-FA;f=Math.min(ease(q/0.2),1-ease((q-1.6)/0.2));"
          "on.classList.toggle('lit',q>=0.7);fla.style.opacity=q>=0.6&&q<1.0?Math.sin(Math.PI*(q-0.6)/0.4):0;}"
          "pn.style.opacity=1-f;fl2.style.opacity=f;};window.seek(0);")
    return _page(body, css, width, height, js), float(duration)

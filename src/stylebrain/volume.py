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

from .edl import EditError
from .music import slider_levels
from .pagekit import _page, _stage
from .placement import rail

KINDS = ("capsule", "hud")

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
                  track: str = "rgba(44,44,48,.62)", duration: float = 3.0, width: int = 1080, height: int = 1920):
    """A phone volume slider whose fill moves with the song. kind "capsule": the tall rounded bar beside
    him with a speaker above, its fill rising as the song builds and pulsing on each hit (the iPhone edit);
    kind "hud": the slim pill that drops in at the top-left edge, speaker inside. Levels come from `levels`
    ([[t, 0-1], ...] counted from `at`, or plain numbers spread over the time on screen), else from the
    song `audio` from `audio_start` (where the song is when the slider appears), else a steady `bpm`.
    mode "build" climbs low to high and dips by `react` between hits; "follow" is the loudness itself.
    Pops in at `at` with a small overshoot, stretches when it hits full, fades in the last 0.3 s.
    `accent` colours the fill (white like the phone, or the video's own colour)."""
    if kind not in KINDS:
        raise EditError(f"the volume slider kind is one of {', '.join(KINDS)}")
    if not 0 <= at < duration - 0.5 or not 0.4 <= size <= 2.5:
        raise EditError("the volume slider needs 0 <= at < duration - 0.5 and size 0.4 to 2.5")
    lv = slider_levels(duration - at, levels, audio, audio_start, bpm, mode, low, high, react)
    sw, sh, _ = _stage(width, height)
    vertical = height > width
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
        body = ("<div class='vs'>" + SPEAKER.format(cls="ic", w=ic, h=ic * 0.75, c="#ffffff") +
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
                SPEAKER.format(cls="ic", w=ic, h=ic * 0.75, c="#ffffff") + "</div></div>")
    js = (level_script(lv, at, duration) +
          "const vs=document.querySelector('.vs'),tr=document.querySelector('.tr'),fl=document.querySelector('.fl');"
          f"const HUD={'true' if kind == 'hud' else 'false'};"
          "window.seek=t=>{const k=t-A;vs.style.visibility=k>=0?'visible':'hidden';if(k<0)return;"
          "const p=Math.min(k/0.28,1),o=1+0.08*Math.sin(Math.PI*p)*(1-p);const out=Math.max(0,Math.min(1,(D-t)/0.3));"
          "const g=(0.82+0.18*(1-Math.pow(1-p,3)))*o*(0.92+0.08*out);"
          "vs.style.opacity=Math.min(1,k/0.12)*out;"
          "vs.style.transform=HUD?`translateX(${(1-Math.min(k/0.22,1))*-140}%) scale(${0.96+0.04*out})`:`scale(${g})`;"
          "const v=lvl(k);fl.style.height=(v*100)+'%';tr.style.transform=v>=0.98?'scaleY(1.035)':'none';"
          "waves(vs,v);};window.seek(0);")
    return _page(body, css, width, height, js), float(duration)

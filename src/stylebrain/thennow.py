"""Then and now (the "Zyloh save file" series, 16 Dec 2026): an old clip (his 2021 Minecraft Bedwars TikToks, any
old phone clip) against what he does now, with a year tag on each.

    stack   the old clip boxed in the top half over a blurred copy of itself, softened like an old upload, the new
            clip filling the bottom half; both play at once
    swap    the old clip first (boxed over its blur), a white flash, then the new clip full frame

A landscape game clip is shown whole (fitted, never cropped), the new clip fills its space. Tags are drawn from a
text file so any words are safe. Sound: the old clip's, the new clip's, or both with the old one under.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from .edl import EditError
from .media import has_audio, info, run

FONT = Path(__file__).parent / "fonts" / "ArchivoBlack.ttf"


def _tag(label: str, path: Path, x: str, y: str, size: int, colour: str) -> str:
    path.write_text(label, encoding="utf-8")
    p = str(path).replace("\\", "/").replace(":", r"\:")
    f = str(FONT).replace("\\", "/").replace(":", r"\:")
    return (f"drawtext=fontfile='{f}':textfile='{p}':fontsize={size}:fontcolor={colour}:x={x}:y={y}:"
            "box=1:boxcolor=black@0.62:boxborderw=18")


def _old(src: str, w: int, h: int, soft: float) -> str:
    """The old clip fitted whole into w x h over a blurred, darker copy of itself; `soft` 0..1 makes it look like
    an old upload (fewer pixels, a little grain)."""
    low = max(160, int(w * (1 - 0.7 * soft)) // 2 * 2)
    grain = f",noise=alls={int(6 * soft)}:allf=t" if soft > 0 else ""
    return (f"[{src}]split[o1][o2];"
            f"[o1]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=24:2,eq=brightness=-0.12[ob];"
            f"[o2]scale={low}:-2,scale={w}:{h}:force_original_aspect_ratio=decrease:flags=bicubic{grain}[of];"
            f"[ob][of]overlay=(W-w)/2:(H-h)/2,setsar=1")


def then_now(old: str, new: str, out: str, mode: str = "stack", then_label: str = "2021", now_label: str = "NOW",
             old_start: float = 0.0, new_start: float = 0.0, duration: float | None = None, swap_at: float = 2.5,
             sound: str = "both", soft: float = 0.5, width: int = 1080, height: int = 1920, fps: float = 30.0) -> dict:
    """Write the then-and-now clip. Returns {out, length, mode}."""
    if mode not in ("stack", "swap"):
        raise EditError("mode is stack or swap")
    if sound not in ("old", "new", "both"):
        raise EditError("sound is old, new or both")
    if not 0 <= soft <= 1:
        raise EditError("soft is 0 to 1")
    io, inew = info(old), info(new)
    old_len = max(0.1, io.duration - old_start)
    new_len = max(0.1, inew.duration - new_start)
    size = max(28, width // 17)
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        if mode == "stack":
            half = height // 2
            length = min(duration or 1e9, old_len, new_len)
            graph = (_old("0:v", width, half, soft) + f",fps={fps}[top];"
                     f"[1:v]scale={width}:{half}:force_original_aspect_ratio=increase,crop={width}:{half},setsar=1,fps={fps}[bot];"
                     f"[top][bot]vstack,{_tag(then_label, t / 'a.txt', '40', str(int(height * 0.085)), size, 'white')},"
                     f"{_tag(now_label, t / 'b.txt', '40', str(half + 40), size, '#ffe14a')},"
                     f"drawbox=x=0:y={half - 3}:w={width}:h=6:color=white@0.9:t=fill[v]")
        else:
            if swap_at <= 0.2:
                raise EditError("swap_at is when the new clip comes in, after at least 0.2 s")
            a_len = min(swap_at, old_len)
            b_len = min((duration - a_len) if duration else new_len, new_len)
            if b_len <= 0.2:
                raise EditError("the clip ends before the new clip comes in")
            length = a_len + b_len - 0.25
            graph = (_old("0:v", width, height, soft) + f",fps={fps},trim=0:{a_len:.3f},setpts=PTS-STARTPTS,"
                     f"{_tag(then_label, t / 'a.txt', '(w-tw)/2', 'h*0.13', size, 'white')}[A];"
                     f"[1:v]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1,fps={fps},"
                     f"trim=0:{b_len:.3f},setpts=PTS-STARTPTS,{_tag(now_label, t / 'b.txt', '(w-tw)/2', 'h*0.13', size, '#ffe14a')}[B];"
                     f"[A][B]xfade=transition=fadewhite:duration=0.25:offset={a_len - 0.25:.3f}[v]")
        audio, amap = "", []
        ha, hb = has_audio(old), has_audio(new)
        if mode == "swap":
            if ha and hb and sound != "new" and sound != "old":
                audio = (f";[0:a]atrim=0:{a_len:.3f},asetpts=PTS-STARTPTS[a0];[1:a]atrim=0:{b_len:.3f},asetpts=PTS-STARTPTS[a1];"
                         "[a0][a1]acrossfade=d=0.25[a]")
                amap = ["-map", "[a]"]
            elif hb and sound in ("new", "both"):
                audio = f";[1:a]atrim=0:{b_len:.3f},asetpts=PTS-STARTPTS,adelay={int((a_len - 0.25) * 1000)}:all=1[a]"
                amap = ["-map", "[a]"]
            elif ha:
                amap = ["-map", "0:a"]
        else:
            if sound == "both" and ha and hb:
                audio = ";[0:a]volume=0.35[a0];[a0][1:a]amix=inputs=2:duration=shortest:normalize=0[a]"
                amap = ["-map", "[a]"]
            elif sound in ("old", "both") and ha and not hb or sound == "old" and ha:
                amap = ["-map", "0:a"]
            elif hb:
                amap = ["-map", "1:a"]
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{old_start}", "-i", old, "-ss", f"{new_start}", "-i", new,
             "-filter_complex", graph + audio, "-map", "[v]", *amap, "-t", f"{length:.3f}",
             "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", out])
    return {"out": out, "length": round(length, 2), "mode": mode}

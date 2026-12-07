"""Sound tools from Michael's checklist (7 Dec 2026): vocal cleanup, gym ambience enhancement, sidechain pump,
keyframed volume (swells and drops, silence before the attempt) and dynamic music layering. All ffmpeg filters,
run locally; each says the Fairlight way too (`RESOLVE`).
"""

from __future__ import annotations

import json
from pathlib import Path

from .edl import EditError

RESOLVE = {
    "voice": "Fairlight: Voice Isolation (Studio) 40-60, then the channel EQ: high-pass 80 Hz, -3 dB at 300 Hz, +2 dB at "
             "4 kHz; Dynamics: Compressor 3:1, threshold so it takes 4-6 dB; De-Esser; normalise to -14 LUFS.",
    "ambience": "Fairlight: a Transient shaper (ResolveFX/FairlightFX 'Dynamics' with a fast attack) or EQ +4 dB at 100 Hz "
                "and +3 dB at 3-5 kHz on the gym track, a Compressor 4:1 to pull the room up between clanks.",
    "sidechain": "Fairlight: on the music track's Dynamics, Compressor with Sidechain from the voice bus (Ratio 4:1, "
                 "Attack 5 ms, Release 150-250 ms) so the music ducks under every word.",
    "volume": "Fairlight: Volume automation (Latch/Touch) or keyframes on the clip's Volume in the Inspector.",
    "layers": "Fairlight: each stem on its own track, Volume keyframes per section; fade stems in for the build, "
              "all out for the silence before the lift.",
}

_A = ["-c:a", "aac", "-b:a", "192k"]


def _run(cmd: list[str]) -> None:
    from .media import run
    run(["ffmpeg", "-v", "error", "-y"] + cmd)


def _out_args(src: str, out: str) -> list[str]:
    """Copy the picture when there is one."""
    from .media import info
    try:
        has_v = bool(info(src).width)
    except Exception:
        has_v = False
    return (["-map", "0:v?", "-c:v", "copy"] if has_v and Path(out).suffix.lower() in (".mp4", ".mov", ".mkv") else ["-vn"])


def voice_clean_filter(strength: float = 0.6, loudness: float = -14.0) -> str:
    """High-pass the rumble, take out the hiss and the room's steady noise, tame the boxiness, lift presence,
    soften esses, compress gently and set the loudness."""
    nr = round(6 + 18 * max(0.0, min(1.0, strength)), 1)
    return ",".join([
        "highpass=f=80",
        f"afftdn=nr={nr}:nf=-42:tn=1",
        "equalizer=f=300:t=q:w=1.2:g=-3",
        "equalizer=f=4000:t=q:w=1.0:g=2.5",
        "deesser=i=0.4:m=0.5:f=0.5",
        "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=3",
        f"loudnorm=I={loudness:g}:TP=-1.5:LRA=9",
    ])


def voice_clean(src: str, out: str, strength: float = 0.6, loudness: float = -14.0) -> str:
    _run(["-i", src, "-map", "0:a", "-af", voice_clean_filter(strength, loudness)] + _out_args(src, out) + _A + [out])
    return out


def ambience(src: str, out: str, punch: float = 0.6, room: float = 0.4) -> str:
    """Make the gym sound bigger: the clank and the thud of the plates come forward (low and high shelves, a fast
    expander on the hits) and the room between them is lifted a little (gentle upward compression)."""
    lo = round(2 + 5 * punch, 1)
    hi = round(1.5 + 4 * punch, 1)
    up = round(1 + 3 * room, 1)
    af = ",".join([
        "highpass=f=35",
        f"lowshelf=f=110:g={lo}",
        f"highshelf=f=3500:g={hi}",
        "compand=attacks=0.002:decays=0.12:points=-80/-80|-30/-30|-12/-8|0/-1",       # the hits jump out
        f"acompressor=threshold=-28dB:ratio=2:attack=20:release=300:makeup={up}",       # the room comes up
        "alimiter=limit=0.95",
    ])
    _run(["-i", src, "-map", "0:a", "-af", af] + _out_args(src, out) + _A + [out])
    return out


def sidechain(music: str, voice: str, out: str, depth: float = 0.7, release: float = 0.2, voice_gain: float = 1.0,
              music_gain: float = 0.8) -> str:
    """The music pumps around the voice (and any hits on that track): it ducks on every word and swells back in
    the gaps. The output is the mix of both."""
    ratio = round(2 + 10 * max(0.0, min(1.0, depth)), 1)
    fc = (f"[0:a]volume={music_gain:g},aformat=channel_layouts=stereo[m];[1:a]volume={voice_gain:g},aformat=channel_layouts=stereo,asplit=2[v][sc];"
          f"[m][sc]sidechaincompress=threshold=0.02:ratio={ratio}:attack=5:release={int(release * 1000)}:makeup=1[d];"
          "[d][v]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.95[a]")
    _run(["-i", music, "-i", voice, "-filter_complex", fc, "-map", "[a]"] + _A + [out])
    return out


def _db(v: float) -> float:
    return 10 ** (v / 20)


def volume_expr(keys: list) -> str:
    """An ffmpeg volume expression from [[t, dB], ...], linear in dB between keys (holding the ends)."""
    if not keys:
        raise EditError("give at least one volume key")
    keys = sorted([float(t), float(v)] for t, v in keys)
    expr = f"{_db(keys[-1][1]):.6f}"
    for (t0, v0), (t1, v1) in reversed(list(zip(keys, keys[1:]))):
        if t1 <= t0:
            continue
        seg = f"pow(10,({v0:g}+({v1:g}-({v0:g}))*(t-{t0:g})/{t1 - t0:g})/20)"
        expr = f"if(lt(t,{t1:g}),{seg},{expr})"
    return f"if(lt(t,{keys[0][0]:g}),{_db(keys[0][1]):.6f},{expr})"


PRESETS = {
    # [time, dB] from the move's start
    "swell-drop": [[0, -18], [3.0, 0], [3.02, -60], [4.0, -60], [4.4, 0]],
    "silence-before": [[0, 0], [0.15, -60], [1.5, -60], [1.52, 0]],
    "fade-in": [[0, -60], [1.5, 0]],
    "fade-out": [[0, 0], [1.5, -60]],
    "duck-talk": [[0, 0], [0.3, -14]],
}


def volume(src: str, out: str, keys: list | str, at: float = 0.0) -> str:
    """Volume keyframes on a clip's sound: [[t, dB], ...] (t from `at`), or a preset name (swell-drop: build up
    for 3 s, cut to silence for the attempt, back after; silence-before; fade-in; fade-out; duck-talk)."""
    if isinstance(keys, str):
        if keys in PRESETS:
            keys = PRESETS[keys]
        else:
            try:
                keys = json.loads(keys)
            except json.JSONDecodeError:
                raise EditError(f"keys are JSON [[t, dB], ...] or one of {', '.join(PRESETS)}") from None
    keys = [[float(t) + at, float(v)] for t, v in keys]
    _run(["-i", src, "-map", "0:a", "-af", f"volume='{volume_expr(keys)}':eval=frame"] + _out_args(src, out) + _A + [out])
    return out


def layers(stems: list[str], plan: list, out: str, fade: float = 0.5) -> str:
    """Dynamic music layering: stems (drums, bass, melody... the same length and tempo) turned on and off by
    section. plan is [[t, [on stem indexes]], ...]: from t, those stems play; each fades in or out over `fade`."""
    if not stems:
        raise EditError("give the stems")
    plan = sorted([float(t), [int(k) for k in on]] for t, on in plan)
    parts = []
    for k, _ in enumerate(stems):
        keys, state = [], None
        for t, on in plan:
            now = 0.0 if k in on else -60.0
            if state is None:
                keys.append([t, now])
            elif now != state:
                keys += [[t, state], [t + fade, now]]
            state = now
        parts.append(f"[{k}:a]aformat=channel_layouts=stereo,volume='{volume_expr(keys)}':eval=frame[s{k}]")
    mix = "".join(f"[s{k}]" for k in range(len(stems)))
    fc = ";".join(parts) + f";{mix}amix=inputs={len(stems)}:duration=longest:normalize=0,alimiter=limit=0.95[a]"
    args = []
    for s in stems:
        args += ["-i", s]
    _run(args + ["-filter_complex", fc, "-map", "[a]"] + _A + [out])
    return out

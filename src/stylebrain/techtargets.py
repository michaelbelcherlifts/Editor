"""Measured editing targets per kind of Short (talk, music-montage, challenge, skit, lift, daily-log, explainer).

The numbers come from the browser-pane research rounds and live in `data/technique-research/targets.json`, each
with the round it came from. `check` holds a cut list (cut times and length) against the ones a cut list can show:
cuts a minute, the pacing shape (`pace_shape`), the last fifth, the length, a talk's mid-video burst and a skit's
setup shot. Sound lead, captions and colour are printed as targets to follow, not checked here.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from . import pace_shape as ps

MID_MIN_CUTS = 2   # cuts from 3 to 10 s in: the creator study's upper quarter (reach-drivers.md)
LONGEST_MAX = 13.0  # seconds: the study's median longest shot; longer goes with less reach at the same pace (round 115)
LONG_HOLD_OK = ("lift", "challenge")   # a lift is shown whole; a challenge attempt is one take (round 101)
TARGETS = Path(__file__).resolve().parents[2] / "data" / "technique-research" / "targets.json"


@dataclass
class Finding:
    check: str
    ok: bool
    text: str


def load(path: Path = TARGETS) -> dict:
    return json.loads(Path(path).read_text())["kinds"]


def kinds() -> list[str]:
    return list(load())


def target(kind: str) -> dict:
    t = load()
    if kind not in t:
        raise KeyError(f"no targets for {kind!r}; kinds: {', '.join(t)}")
    return t[kind]


def _range(t: dict, key: str):
    v = t.get(key)
    return (v[0], v[1], v[2] if len(v) > 2 else "") if isinstance(v, list) and len(v) >= 2 else None


def check(kind: str, cuts: list[float], seconds: float, fps: float = 30.0,
          beats: list[float] | None = None) -> tuple[ps.Profile, list[Finding]]:
    t = target(kind)
    p = ps.profile(cuts, seconds)
    out: list[Finding] = []
    r = _range(t, "length_seconds")
    if r:
        ok = r[0] * 0.85 <= seconds <= r[1] * 1.15
        out.append(Finding("length", ok, f"{seconds:g}s; measured {kind} Shorts run {r[0]:g}-{r[1]:g}s ({r[2]})"))
    r = _range(t, "cuts_per_minute")
    if r and p.shape != "one-take":
        cpm = p.cuts / seconds * 60
        ok = r[0] * 0.8 <= cpm <= r[1] * 1.2
        word = "" if ok else (" (slower)" if cpm < r[0] else " (faster)")
        out.append(Finding("pace", ok, f"{cpm:.0f} cuts a minute{word}; measured {r[0]:g}-{r[1]:g} ({r[2]})"))
    shapes = [s[0] for s in t.get("shapes", [])]
    if shapes:
        ok = p.shape in shapes
        why = "; ".join(f"{s}: {w}" for s, w in t["shapes"])
        out.append(Finding("shape", ok, f"your shape is {p.shape}; measured {kind} Shorts: {why}"))
    r = _range(t, "last_fifth")
    if r and p.cuts >= 5:
        ok = r[0] <= p.fifths[4] <= r[1]
        out.append(Finding("ending", ok, f"last fifth cuts {p.fifths[4]:g}x the average; measured {r[0]:g}-{r[1]:g}x ({r[2]})"))
    if kind == "talk" and seconds >= t.get("burst_from_seconds", 30):
        has = any(0.2 <= b["centre"] <= 0.7 for b in p.bursts)
        plan = ps.burst_plan(seconds, fps)
        text = ("a fast run sits in the middle, as in the long reference talks" if has else
                f"no fast run in the middle; the long reference talks have one. Try {plan['shots']} shots of "
                f"{plan['shot_seconds']:g}s from {plan['start']:g}s: {plan['command']}")
        out.append(Finding("burst", has, text))
    r = _range(t, "setup_shot_seconds")
    if r and p.cuts:
        ok = p.first_shot >= r[0] * 0.8
        out.append(Finding("setup", ok, f"first shot {p.first_shot:g}s; skits hold the setup {r[0]:g}-{r[1]:g}s ({r[2]})"))
    if kind != "lift" and seconds >= 12:
        # reach-drivers.md: a creator's Shorts with more cuts from 3 to 10 s in do better (1.30x per standard
        # deviation, 10 of 11 creators); the study's upper quarter has 2 or more there
        mid = sum(1 for c in cuts if 3 <= c < 10)
        out.append(Finding("3-10s", mid >= MID_MIN_CUTS, f"{mid} cut(s) from 3 to 10 s in; the creators' better Shorts change picture "
                                              "more there (1.30x per standard deviation, 10 of 11 creators; reach-drivers.md)"))
    if kind not in LONG_HOLD_OK and seconds >= 20:
        # reach-drivers.md round 115: with cuts a minute and length held, a longer longest shot goes with less reach
        edges = [0.0] + sorted(c for c in cuts if 0 < c < seconds) + [seconds]
        longest = max(b - a for a, b in zip(edges, edges[1:]))
        out.append(Finding("longest", longest <= LONGEST_MAX,
                           f"longest shot {longest:.1f}s; at the same pace and length the creators' Shorts with a shorter "
                           f"longest shot do better (0.83x per standard deviation longer; median {LONGEST_MAX:g}s; reach-drivers.md)"))
    if beats and p.cuts:
        hit, chance = beat_share(cuts, beats, fps)
        if kind == "music-montage":
            ok = hit >= max(chance * 1.5, 0.3)
            out.append(Finding("beat", ok, f"{hit * 100:.0f}% of cuts within a frame of a beat against {chance * 100:.0f}% by "
                                           "chance; music Shorts land 41% against 22% (r106), on the hit with no lead (r95)"
                                           + ("" if ok else ": `stylebrain music-snap` moves them onto the beats")))
        else:
            out.append(Finding("beat", True, f"{hit * 100:.0f}% of cuts on a beat ({chance * 100:.0f}% by chance); "
                                             f"{kind} cuts follow the words, not the beat (r101, r104, r107)"))
    return p, out


def follow(kind: str) -> list[tuple[str, str]]:
    """The targets a cut list cannot show (sound lead, captions, colour ...), to follow by hand."""
    t = target(kind)
    skip = {"what", "cuts_per_minute", "shapes", "last_fifth", "length_seconds", "setup_shot_seconds", "burst_from_seconds"}
    out = []
    for k, v in t.items():
        if k in skip:
            continue
        if isinstance(v, list):
            v = f"{v[0]:g}-{v[1]:g}" + (f" ({v[2]})" if len(v) > 2 else "")
        out.append((k.replace("_", " "), str(v)))
    return out


def to_json(p: ps.Profile, found: list[Finding]) -> dict:
    return {"profile": p.to_dict(), "checks": [asdict(f) for f in found]}


def beat_share(cuts: list[float], beats: list[float], fps: float = 30.0) -> tuple[float, float]:
    """Share of cuts within a frame of a beat, and the share chance would give with these beats (round 106
    measured 41% against 22% chance on Alex Eubank's music Shorts; round 95: within a frame, no lead)."""
    if not cuts or len(beats) < 2:
        return 0.0, 0.0
    beats = sorted(beats)
    tol = 1.0 / fps
    def near(t: float) -> bool:
        import bisect
        i = bisect.bisect_left(beats, t)
        return any(0 <= j < len(beats) and abs(beats[j] - t) <= tol for j in (i - 1, i))
    hit = sum(near(c) for c in cuts) / len(cuts)
    span = beats[-1] - beats[0]
    chance = min(1.0, (len(beats) - 1) / span * 2 * tol) if span > 0 else 0.0
    return round(hit, 2), round(chance, 2)

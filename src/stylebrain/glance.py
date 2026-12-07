"""Look at a render with a script first, and with eyes only where it matters.

Looking at frames is one of the biggest token costs in this project: a thread renders, pulls a dozen
full-size frames, reads them, fixes one thing, renders again and pulls a dozen more. Michael, 7 Dec 2026,
on the list of what uses the most tokens: "Many of those should be scripts that let you automate that and
reduce token usage".

`glance` answers first in text, from measurements: the file check (frame, length, loudness, black and
frozen stretches), the shots and how long each holds, how bright each is. Then it makes ONE small picture:
a frame from the middle of each shot, a few hundred pixels wide in all, in place of a pile of screenshots.

`glance NEW --against OLD` is for the second render onward. It compares the two versions frame by frame
at thumbnail size and names only the stretches that changed; the picture then shows just those, old
beside new. A fix to one caption costs one pair of small frames, not a fresh look at the whole video.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .edl import EditError

RATE = 5.0           # frames a second compared
SIZE = (36, 64)      # thumbnail (width, height) for comparing; shape does not matter
CHANGED = 0.035      # mean difference (0..1) that counts as a changed frame
JOIN = 0.8           # changed stretches closer than this are one
SHEET_WIDTH = 150    # each frame on the sheet
MAX_SHOTS = 15


def thumbs(video: str, rate: float = RATE, size: tuple[int, int] = SIZE):
    """The video as tiny grey frames: (n, h, w) floats 0..1."""
    import numpy as np
    w, h = size
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"fps={rate},scale={w}:{h},format=gray",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    n = len(raw) // (w * h)
    if not n:
        raise EditError(f"no frames could be read from {video}")
    return np.frombuffer(raw[:n * w * h], np.uint8).reshape(n, h, w).astype(np.float32) / 255


def shots(frames, rate: float = RATE, jump: float = 0.12) -> list[dict]:
    """Shots found from the thumbnails: where each starts and ends, and how bright it is (0..1)."""
    import numpy as np
    n = len(frames)
    step = np.abs(frames[1:] - frames[:-1]).reshape(n - 1, -1).mean(axis=1) if n > 1 else np.zeros(0)
    cuts = [0] + [i + 1 for i in range(n - 1) if step[i] > jump and (i == 0 or step[i - 1] <= jump)] + [n]
    return [{"start": round(a / rate, 2), "end": round(b / rate, 2), "bright": round(float(frames[a:b].mean()), 2)}
            for a, b in zip(cuts, cuts[1:]) if b > a]


def changed(old, new, rate: float = RATE, limit: float = CHANGED, join: float = JOIN) -> dict:
    """Where `new` differs from `old`, in seconds of `new`. If the length changed, the part after the first
    difference is also tried shifted by the difference in length, so a trim early on does not make
    everything after it read as changed."""
    import numpy as np
    shift = len(new) - len(old)

    def diff(offset_from: int | None):
        d = np.ones(len(new), bool)
        for i in range(len(new)):
            j = i - shift if offset_from is not None and i >= offset_from else i
            if 0 <= j < len(old):
                d[i] = float(np.abs(new[i] - old[j]).mean()) > limit
        return d

    plain = diff(None)
    best, moved_at = plain, None
    if shift and plain.any():
        first = int(np.argmax(plain))
        shifted = diff(first)
        if shifted.sum() < plain.sum():
            best, moved_at = shifted, first
    spans, i, n = [], 0, len(best)
    while i < n:
        if not best[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and (best[j + 1] or (j + 2 < n and best[j + 1:j + 1 + int(join * rate)].any())):
            j += 1
        spans.append((round(i / rate, 2), round((j + 1) / rate, 2)))
        i = j + 1
    return {"spans": spans, "length_change": round(shift / rate, 2),
            "moved_at": None if moved_at is None else round(moved_at / rate, 2),
            "changed_share": round(float(best.mean()), 3)}


def _grid(inputs: list[tuple[str, float, str]], out: str | Path, columns: int, width: int = SHEET_WIDTH) -> Path:
    from .media import run
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    for label in (True, False):
        cmd, parts = ["ffmpeg", "-v", "error", "-y"], []
        for i, (video, t, text) in enumerate(inputs):
            cmd += ["-ss", f"{max(t, 0):.3f}", "-i", str(video)]
            draw = (f",drawtext=text='{text}':fontcolor=white:fontsize=13:box=1:boxcolor=black@0.6:x=3:y=3" if label else "")
            parts.append(f"[{i}:v]trim=end_frame=1,scale={width}:-2,setsar=1{draw}[f{i}]")
        if len(inputs) == 1:
            graph, last = parts[0], "[f0]"
        else:
            layout = "|".join(f"{'+'.join(['w0'] * (i % columns)) or '0'}_{'+'.join(['h0'] * (i // columns)) or '0'}"
                              for i in range(len(inputs)))
            graph = ";".join(parts) + ";" + "".join(f"[f{i}]" for i in range(len(inputs))) \
                + f"xstack=inputs={len(inputs)}:layout={layout}:fill=black[o]"
            last = "[o]"
        try:
            run(cmd + ["-filter_complex", graph, "-map", last, "-frames:v", "1", "-q:v", "5", str(out)])
            return out
        except EditError:
            if not label:
                raise
    return out


def sheet(video: str, found: list[dict], out: str | Path, limit: int = MAX_SHOTS) -> Path:
    """One small picture: the middle frame of each shot (the longest ones when there are more than `limit`)."""
    keep = sorted(sorted(found, key=lambda s: s["start"] - s["end"])[:limit], key=lambda s: s["start"])
    return _grid([(video, (s["start"] + s["end"]) / 2, f"{s['start']:.1f}s") for s in keep], out, columns=5)


def pairs_sheet(old: str, new: str, spans: list[tuple[float, float]], out: str | Path, shift_from: float | None = None,
                length_change: float = 0.0, limit: int = 6) -> Path:
    """Old beside new at the middle of each changed stretch."""
    inputs = []
    for a, b in spans[:limit]:
        t = (a + b) / 2
        t_old = t - length_change if shift_from is not None and t >= shift_from else t
        inputs += [(old, t_old, f"old {t_old:.1f}s"), (new, t, f"NEW {t:.1f}s")]
    return _grid(inputs, out, columns=4)


def report(video: str, against: str | None = None, out: str | Path | None = None, check: bool = True) -> dict:
    """Everything `glance` says about a file, as data: facts, problems, shots, and (with `against`) what changed."""
    new = thumbs(video)
    result: dict = {"file": str(video), "seconds": round(len(new) / RATE, 1)}
    if check:
        from .export import check as file_check
        c = file_check(video)
        result.update({"facts": c.facts, "problems": c.problems, "notes": c.notes})
    found = shots(new)
    result["shots"] = found
    dark = [s for s in found if s["bright"] < 0.06 and s["end"] - s["start"] >= 0.4]
    result["dark"] = dark
    out = Path(out) if out else Path(".stylebrain") / "glance" / (Path(video).stem + ".jpg")
    if against:
        diff = changed(thumbs(against), new)
        result["against"] = {"file": str(against), **diff}
        if diff["spans"]:
            result["sheet"] = str(pairs_sheet(against, video, diff["spans"], out, diff["moved_at"], diff["length_change"]))
    else:
        result["sheet"] = str(sheet(video, found, out))
    return result


def text(r: dict) -> str:
    lines = []
    f = r.get("facts")
    if f:
        sound = "no sound" if f.get("lufs") is None else f"{f['lufs']:g} LUFS"
        lines.append(f"{Path(r['file']).name}: {f['width']}x{f['height']}, {f['fps']:g} fps, {f['seconds']:.1f}s, {sound}")
        lines += [f"  problem: {p}" for p in r["problems"]] + [f"  note: {n}" for n in r["notes"]]
    else:
        lines.append(f"{Path(r['file']).name}: {r['seconds']:.1f}s")
    s = r["shots"]
    holds = sorted(x["end"] - x["start"] for x in s)
    lines.append(f"  {len(s)} shots; a shot holds {holds[len(holds) // 2]:.1f}s in the middle, the longest {holds[-1]:.1f}s"
                 + (f" (from {max(s, key=lambda x: x['end'] - x['start'])['start']:.1f}s)" if len(s) > 1 else ""))
    lines += [f"  dark: {d['start']:.1f}-{d['end']:.1f}s is nearly black" for d in r["dark"]]
    a = r.get("against")
    if a:
        if not a["spans"]:
            lines.append(f"  against {Path(a['file']).name}: no frame differs. Nothing to look at.")
        else:
            lines.append(f"  against {Path(a['file']).name}: {len(a['spans'])} stretch(es) changed, {a['changed_share']:.0%} of the video"
                         + (f"; it is {abs(a['length_change']):.1f}s {'longer' if a['length_change'] > 0 else 'shorter'}"
                            f" from about {a['moved_at']:.1f}s on" if a["moved_at"] is not None else ""))
            lines += [f"    {x:.1f}-{y:.1f}s" for x, y in a["spans"][:12]]
            if len(a["spans"]) > 12:
                lines.append(f"    and {len(a['spans']) - 12} more")
    if r.get("sheet"):
        lines.append(f"  one picture to look at: {r['sheet']}")
    return "\n".join(lines)

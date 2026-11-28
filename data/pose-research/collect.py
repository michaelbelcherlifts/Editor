"""Download public lift and posing footage to test the lift reader and the pose recognizer.

Run on a computer that can reach YouTube (the cloud threads cannot):

    uv run --with yt-dlp python data/pose-research/collect.py OUT_FOLDER [--only lifts|posing]

It searches YouTube, keeps short results, and saves each as a small video (video only, 480p at most)
with English captions when there are any, plus `index.json` (id, title, channel, length, query, group).
Lift videos are cut to their first two minutes and posing videos to their first twelve. Nothing is
uploaded and nothing is posted; the files are for measuring, not for reuse in edits.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

LIFTS = {
    "squat": ["heavy squat set side view", "squat 5 reps powerlifting", "low bar squat set",
              "squat set front view", "squat PR powerlifting meet", "high bar squat reps"],
    "deadlift": ["conventional deadlift set", "conventional deadlift reps side view", "deadlift 5 reps powerlifting",
                 "conventional deadlift PR meet", "touch and go deadlift reps"],
    "sumo": ["sumo deadlift set", "sumo deadlift reps", "sumo deadlift PR meet", "sumo deadlift 5 reps"],
    "bench": ["bench press set side view", "bench press reps powerlifting", "paused bench press set",
              "bench press PR meet"],
}
POSING = {
    "prejudging": ["bodybuilding prejudging mandatory poses", "classic physique prejudging comparisons",
                   "olympia prejudging callout", "NPC prejudging mandatory poses", "IFBB pro show prejudging",
                   "classic physique prejudging olympia", "men's open prejudging comparisons"],
    "tutorial": ["how to hit the 8 mandatory bodybuilding poses", "classic physique mandatory poses tutorial",
                 "mandatory poses explained bodybuilding", "front double biceps pose tutorial",
                 "front lat spread pose tutorial", "side chest pose tutorial", "back double biceps pose tutorial",
                 "rear lat spread pose tutorial", "side triceps pose tutorial", "abs and thigh pose tutorial",
                 "most muscular pose tutorial", "vacuum pose tutorial bodybuilding", "classic physique favorite pose tutorial"],
    "routine": ["posing practice mandatory poses", "bodybuilding posing routine", "classic physique posing routine",
                "physique update posing", "david laid posing", "posing practice peak week"],
}
LIMITS = {"lifts": (8, 150, 6, 120), "posing": (30, 1500, 4, 720)}   # shortest, longest, per query, seconds kept


def search(ydl, query: str, shortest: float, longest: float, take: int) -> list[dict]:
    found = ydl.extract_info(f"ytsearch{take * 4}:{query}", download=False, process=False)
    out = []
    for e in found.get("entries") or []:
        d = e.get("duration") or 0
        if e.get("id") and shortest <= d <= longest:
            out.append({"id": e["id"], "title": e.get("title"), "channel": e.get("channel") or e.get("uploader"),
                        "duration": d, "query": query})
        if len(out) >= take:
            break
    return out


def main(argv: list[str]) -> None:
    import yt_dlp
    from yt_dlp.utils import download_range_func

    out = Path(argv[0])
    only = argv[argv.index("--only") + 1] if "--only" in argv else None
    index_path = out / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else []
    have = {e["id"] for e in index}
    quiet = {"quiet": True, "no_warnings": True, "ignoreerrors": True}
    for kind, groups in (("lifts", LIFTS), ("posing", POSING)):
        if only and kind != only:
            continue
        shortest, longest, take, keep = LIMITS[kind]
        folder = out / kind
        folder.mkdir(parents=True, exist_ok=True)
        with yt_dlp.YoutubeDL({**quiet, "extract_flat": True}) as ydl:
            picks = [dict(p, group=g, kind=kind) for g, qs in groups.items() for q in qs
                     for p in search(ydl, q, shortest, longest, take)]
        opts = {**quiet, "format": "bv*[height<=480][ext=mp4]/bv*[height<=480]/b[height<=480]",
                "outtmpl": str(folder / "%(id)s.%(ext)s"), "writeautomaticsub": True, "writesubtitles": True,
                "subtitleslangs": ["en", "en-orig"], "subtitlesformat": "vtt",
                "download_ranges": download_range_func(None, [(0, keep)]), "force_keyframes_at_cuts": False}
        with yt_dlp.YoutubeDL(opts) as ydl:
            for p in picks:
                if p["id"] in have:
                    continue
                print(f"{kind}/{p['group']}: {p['id']} {p['title']}", flush=True)
                ydl.download([f"https://www.youtube.com/watch?v={p['id']}"])
                if any(folder.glob(p["id"] + ".*")):
                    index.append(p)
                    have.add(p["id"])
                    index_path.write_text(json.dumps(index, indent=1))
    print(f"{len(index)} videos in {out}")


if __name__ == "__main__":
    main(sys.argv[1:])

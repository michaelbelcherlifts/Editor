"""Hook backtest: which things in the first three seconds go with a video beating its own creator's usual.

Michael, 18 Dec 2026: "Ok but how do you know if a hook is good?" and then "you can look at backtests on other
creators to see there hooks. This is what I dont think you understand."

So a hook is not judged by opinion. For every watched creator the script takes their outliers (3x their usual
and up) and, for each, an ordinary video of theirs posted nearest to it, downloads only the first seconds of
both, transcribes them, reads the on-screen text and the cuts, and writes down plain yes/no traits: is there a
question, a number, a stake, text on screen, does he speak in the first second, how soon is the first cut, does
it open on a lift, does the first loop close by six seconds. No model reads anything.

The backtest then asks, creator by creator, whether a trait sits on outliers more often than on that same
creator's ordinary videos. Comparing inside a creator is the point: a big channel's hooks are not better
because the channel is big. The answer for each trait is an odds ratio pooled across creators (Mantel-Haenszel),
with how many videos and creators it rests on and a rough range; a trait on too few videos is marked thin and
is not used to score.

`score` turns that into a number for a new hook: the traits it has and lacks, each weighted by what the
backtest found, with the evidence beside it.

The sample is outliers and ordinary videos in equal numbers, so the odds ratios are right but they are not
"this hook gets N times the views".
"""

from __future__ import annotations

import datetime as dt
import json
import math
import re
import time
from collections import defaultdict
from pathlib import Path

from . import outliers, outlierstudy, universe

HEAD_S = 12.0           # how much of each video is downloaded: the hook and the seconds that close its first loop
HEAD_HEIGHT = 1280      # a Short is upright: 720 wide is 1280 tall, and at 360x640 on-screen text is too small to read
LOOP_S = 6.0            # his rule: loop 1 closes by six seconds
ORDINARY = (0.5, 1.6)   # an ordinary video is between these multiples of its creator's usual
RETRY_PAUSE = 3.0       # seconds before the one second try at a download
SOLID_VIDEOS = 15       # a trait is solid when this many videos have it, this many lack it...
SOLID_CREATORS = 5      # ...and this many creators have both kinds of video studied
Z90 = 1.645

SCHEMA = "CREATE TABLE IF NOT EXISTS hooks (video TEXT PRIMARY KEY, traits TEXT, auto TEXT, source TEXT, at TEXT)"


def ready(db) -> None:
    db.execute(SCHEMA)


# ------------------------------------------------------------------ traits: yes, no or unknown

def loop_closes(segs: list[dict], vmap: dict | None = None, by: float = LOOP_S) -> bool | None:
    """Whether the question the hook opens gets its first answer by `by` seconds. A script's reading of his
    loop rule: after a question in the first three seconds, by six seconds someone else speaks, a number is
    said, or a number comes on screen. None when the hook asks nothing (there is no loop to close)."""
    words = outlierstudy._timed_words(segs)
    asked = next((t for t, w in words if t < outlierstudy.HOOK_S and "?" in w), None)
    if asked is None:
        said = " ".join(w for t, w in words if t < outlierstudy.HOOK_S)
        if not re.match(r"\s*(how|what|why|who|can|could|would|do|does|is|are|did)\b", said, re.IGNORECASE):
            return None
        asked = outlierstudy.HOOK_S
    for t, w in words:
        if asked < t <= by and (">>" in w or re.search(outlierstudy.NUMBER, w, re.IGNORECASE)):
            return True
    for lb in (vmap or {}).get("labels") or []:
        if asked < lb.get("start", 99) <= by and re.search(r"\d", lb.get("text", "")):
            return True
    return False


NOT_SPEECH = {"music", "applause", "laughter", "laughs", "laughing", "cheering", "silence", "inaudible", "sighs", "grunts", "grunting"}
SPEECH = ("speaks in the first second", "nothing said in the first 3 s", "6 words or fewer said in 3 s")
OVERLAP = (("first cut by 1.5 s", "no cut in the first 3 s"), SPEECH)         # the same fact twice: the score counts one


def spoken(text: str | None) -> str:
    """What was really said. A transcriber writes "Music", "!" or a note sign over a song, and that is not a
    hook line (first run on his Mac, 18 Dec 2026: 12 of 134 hooks were only that)."""
    text = re.sub(r"\([^)]*\)|\[[^\]]*\]|\*[^*]*\*", " ", text or "")
    words = [w for w in re.findall(r"[^\W\d_]+(?:['’-][^\W\d_]+)*|\d+", text) if w.lower() not in NOT_SPEECH]
    return " ".join(words)


def speech_traits(said: str | None, first_word_at) -> dict:
    said = spoken(said)
    return {"speaks in the first second": bool(said) and first_word_at is not None and first_word_at < 1.0,
            "nothing said in the first 3 s": not said,
            "6 words or fewer said in 3 s": 0 < len(said.split()) <= 6}


def traits(auto: dict, segs: list[dict] | None = None, vmap: dict | None = None) -> dict:
    """The yes/no facts of one hook from its measured breakdown. None means the source cannot say (no picture
    was read, or nobody was looked for), and that video is left out of that trait's count."""
    has_map = "map" in (auto.get("sources") or [])
    cut = auto.get("first_cut_at")
    shots = (vmap or {}).get("shots") or []
    lift_known = bool(shots) and any("lift" in s for s in shots)
    t = {
        **speech_traits(auto.get("hook_said"), auto.get("first_word_at")),
        "a question in the hook": bool(auto.get("question_in_hook")),
        "says you": bool(auto.get("you_in_hook")),
        "a number said or shown": bool(auto.get("number_in_hook")),
        "a stake named by 10 s": auto.get("stake_at") is not None,
        "text on screen in the first 3 s": bool(auto.get("hook_shown")) if has_map else None,
        "first cut by 1.5 s": (cut is not None and cut <= 1.5) if has_map else None,
        "no cut in the first 3 s": (cut is None or cut > 3.0) if has_map else None,
        "opens on the lift": bool((shots[0].get("lift") or {}).get("likely")) if lift_known else None,
        "loop 1 closes by 6 s": loop_closes(segs, vmap) if segs is not None else None,
    }
    for kind in auto.get("hook_types") or []:
        t[f"hook type: {kind}"] = True
    return t


def all_traits(rows: list[dict]) -> list[str]:
    names: dict[str, None] = {}
    for r in rows:
        names.update(dict.fromkeys(r["traits"]))
    return list(names)


# ------------------------------------------------------------------ the sample: each outlier and its ordinary twin

def sample(db, per_creator: int = 4, min_x: float = outliers.OUTLIER, kind: str = "short") -> list[dict]:
    """What to study next: for each watched creator, its biggest outliers not yet studied and, for each, the
    ordinary video of theirs nearest to it in time. Pairs come out together so a stopped run stays balanced."""
    ready(db)
    # a hook taken from a full study has no lift reading, so it is read again here
    done = {r["video"] for r in db.execute("SELECT video FROM hooks WHERE source='head'")}
    out = []
    for c in db.execute("SELECT * FROM creators WHERE status='watched' AND platform='youtube' ORDER BY pinned DESC, key"):
        rows = db.execute("SELECT * FROM videos WHERE creator=? AND kind=? AND x IS NOT NULL ORDER BY last_seen DESC, pos ASC LIMIT ?",
                          (c["key"], kind, universe.WINDOW)).fetchall()[outliers.FRESH:]
        ranked = list(enumerate(rows))
        cases = sorted((p for p in ranked if p[1]["x"] >= min_x), key=lambda p: -p[1]["x"])[:per_creator]
        plain = [p for p in ranked if ORDINARY[0] <= p[1]["x"] <= ORDINARY[1]]
        used = {r["key"] for r in rows if r["key"] in done and ORDINARY[0] <= r["x"] <= ORDINARY[1]}
        for n, case in cases:
            if case["key"] in done:           # read on an earlier run, with its twin
                continue
            free = [p for p in plain if p[1]["key"] not in used]
            twin = min(free, key=lambda p: abs(p[0] - n), default=None)
            for role, got in (("outlier", case), ("ordinary", twin[1] if twin else None)):
                if got is None or got["key"] in done:
                    continue
                handle = c["handle"] or f"channel/{c['channel_id']}"
                out.append({"key": got["key"], "id": got["id"], "title": got["title"], "x": got["x"], "role": role, "creator": c["key"],
                            "channel": c["name"] or handle, "seconds": got["seconds"],
                            "url": outliers._url("youtube", got["id"], kind == "short", handle)})
            if twin:
                used.add(twin[1]["key"])
    return out


def head_fetch(url: str, dest, max_height: int = 720):
    """Only the first HEAD_S seconds of a video: the hook is all the backtest reads, and it is a tenth of the download."""
    from . import reference
    try:
        return reference.fetch(url, dest, max_height=HEAD_HEIGHT, subs=False, seconds=HEAD_S)
    except Exception:           # the cut download fails now and then and works a moment later (4 of 140 on the first run)
        time.sleep(RETRY_PAUSE)
        return reference.fetch(url, dest, max_height=HEAD_HEIGHT, subs=False, seconds=HEAD_S)


def study_one(db, v: dict, work: str | Path, *, people: bool = True, fetch=None, transcribe=None, build=None, today: dt.date | None = None) -> dict:
    """Download the head of one video, read it by script, store its traits. The download is deleted."""
    ready(db)
    work = Path(work)
    try:
        got = outlierstudy.study({**v, "seconds": None}, work, people=people, fetch=fetch or head_fetch, transcribe=transcribe, build=build)
        segs = outlierstudy.segments(got["words"]) if got.get("words") else []
        vmap = json.loads(Path(got["map"]).read_text()) if got.get("map") else {}
        t = traits(got["auto"], segs, vmap)
    finally:            # the traits are the record; the text files are one-use, also when the read failed or found no speech
        for f in (work / f"{v['id']}.words.json", work / f"{v['id']}.map.json"):
            f.unlink(missing_ok=True)
    keep = {k: got["auto"].get(k) for k in ("hook_said", "hook_shown", "hook_types", "first_word_at", "first_cut_at", "stake_at")}
    db.execute("INSERT OR REPLACE INTO hooks VALUES (?, ?, ?, 'head', ?)",
               (v["key"], json.dumps(t), json.dumps(keep, ensure_ascii=False), (today or dt.date.today()).isoformat()))
    universe._set_words(db, v["key"], "hook", " / ".join([keep["hook_said"] or ""] + (keep["hook_shown"] or [])))
    db.commit()
    return {"traits": t, "auto": keep}


def _find(path: str | None, where: str | Path | None) -> Path | None:
    """A study's text file: as stored, or by name in the store's study folder (paths are stored relative to
    the checkout the study ran in)."""
    if not path:
        return None
    for f in (Path(path), *( [Path(where) / "study" / Path(path).name] if where else [])):
        if f.exists():
            return f
    return None


def from_studies(db, where: str | Path | None = None, today: dt.date | None = None) -> int:
    """Outliers already read in full give their hook traits for free (what the picture or the words cannot say stays unknown)."""
    ready(db)
    n = 0
    for r in db.execute("SELECT s.* FROM study s LEFT JOIN hooks h ON h.video=s.video WHERE h.video IS NULL").fetchall():
        auto = json.loads(r["auto"])
        segs, vmap = None, {}
        try:
            words, mapf = _find(r["words"], where), _find(r["map"], where)
            if words:
                segs = outlierstudy.segments(words)
            if mapf:
                vmap = json.loads(mapf.read_text())
        except (OSError, ValueError, KeyError, TypeError):
            pass
        keep = {k: auto.get(k) for k in ("hook_said", "hook_shown", "hook_types", "first_word_at", "first_cut_at", "stake_at")}
        db.execute("INSERT OR REPLACE INTO hooks VALUES (?, ?, ?, 'full', ?)",
                   (r["video"], json.dumps(traits(auto, segs, vmap)), json.dumps(keep, ensure_ascii=False), (today or dt.date.today()).isoformat()))
        n += 1
    db.commit()
    return n


# ------------------------------------------------------------------ the backtest

def repair(db) -> int:
    """Hooks read before `spoken` existed counted music as speech; their speech traits are worked out again
    from the stored words, so nothing has to be downloaded twice."""
    ready(db)
    n = 0
    for r in db.execute("SELECT video, traits, auto FROM hooks").fetchall():
        t, a = json.loads(r["traits"]), json.loads(r["auto"] or "{}")
        new = {**t, **speech_traits(a.get("hook_said"), a.get("first_word_at"))}
        if new != t:
            db.execute("UPDATE hooks SET traits=? WHERE video=?", (json.dumps(new), r["video"]))
            n += 1
    db.commit()
    return n


def studied(db, min_x: float = outliers.OUTLIER, paired: bool = True) -> list[dict]:
    """Every studied hook with its video's multiple and its group: outlier, ordinary, or between (not counted).
    `paired` keeps only hooks read by `hook-study`, where each outlier came with an ordinary twin; hooks taken
    from full studies are outliers alone and tilt every trait that outliers and that reader share."""
    ready(db)
    out = []
    for r in db.execute("SELECT h.*, v.x, v.creator, v.title, v.views FROM hooks h JOIN videos v ON v.key=h.video WHERE v.x IS NOT NULL"
                        + (" AND h.source='head'" if paired else "")):
        group = "outlier" if r["x"] >= min_x else "ordinary" if r["x"] <= ORDINARY[1] else "between"
        out.append({"key": r["video"], "x": r["x"], "creator": r["creator"], "title": r["title"], "group": group,
                    "traits": json.loads(r["traits"]), "auto": json.loads(r["auto"] or "{}")})
    return out


def backtest(rows: list[dict]) -> dict:
    """For each trait: on what share of outliers and of ordinary videos it sits, and the odds ratio pooled
    inside creators. `solid` says whether enough videos and creators stand behind it."""
    rows = [r for r in rows if r["group"] in ("outlier", "ordinary")]
    creators = {r["creator"] for r in rows}
    table = []
    for name in all_traits(rows):
        strata: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])      # a: outlier with, b: outlier without, c: ordinary with, d: ordinary without
        for r in rows:
            has = r["traits"].get(name, False if name.startswith("hook type: ") else None)
            if has is None:
                continue
            strata[r["creator"]][(0 if has else 1) + (0 if r["group"] == "outlier" else 2)] += 1
        a, b, c, d = (sum(s[i] for s in strata.values()) for i in range(4))
        if not (a + b) or not (c + d):
            continue
        num = sum(s[0] * s[3] / sum(s) for s in strata.values())
        den = sum(s[1] * s[2] / sum(s) for s in strata.values())
        pooled = ((a + 0.5) * (d + 0.5)) / ((b + 0.5) * (c + 0.5))
        odds = num / den if num and den else pooled          # no creator has both sides: fall back to all videos together
        se = math.sqrt(1 / (a + 0.5) + 1 / (b + 0.5) + 1 / (c + 0.5) + 1 / (d + 0.5))
        both = sum(1 for s in strata.values() if s[0] + s[1] and s[2] + s[3])
        solid = a + c >= SOLID_VIDEOS and b + d >= SOLID_VIDEOS and both >= SOLID_CREATORS
        table.append({"trait": name, "odds": round(odds, 2), "low": round(odds * math.exp(-Z90 * se), 2), "high": round(odds * math.exp(Z90 * se), 2),
                      "outliers_with": a, "outliers": a + b, "ordinary_with": c, "ordinary": c + d, "creators": both, "solid": solid,
                      "clear": solid and (odds * math.exp(-Z90 * se) > 1 or odds * math.exp(Z90 * se) < 1)})
    table.sort(key=lambda r: (not r["solid"], -abs(math.log(max(r["odds"], 0.01)))))
    return {"videos": len(rows), "outliers": sum(r["group"] == "outlier" for r in rows), "ordinary": sum(r["group"] == "ordinary" for r in rows),
            "creators": len(creators), "traits": table}


def backtest_text(bt: dict, thin: bool = True) -> str:
    if not bt["videos"]:
        return "No hooks studied yet. Run `hook-study` on his Mac (it reads the first 12 s of outliers and ordinary videos)."
    out = [f"{bt['videos']} hooks studied: {bt['outliers']} outliers and {bt['ordinary']} ordinary videos from {bt['creators']} creators.",
           "Odds of being an outlier with the trait against without it, compared inside each creator:"]
    solid = [r for r in bt["traits"] if r["solid"]]
    if not solid:
        out.append(f"  nothing is solid yet: a trait needs {SOLID_VIDEOS} videos with it, {SOLID_VIDEOS} without, from {SOLID_CREATORS} creators.")
    for r in solid + ([r for r in bt["traits"] if not r["solid"]] if thin else []):
        share = lambda n, m: f"{n / m:.0%}" if m else "-"      # noqa: E731
        mark = "" if r["solid"] else "  (thin)"
        lean = "helps" if r["clear"] and r["odds"] > 1 else "hurts" if r["clear"] else "no clear lean" if r["solid"] else ""
        out.append(f"  {r['odds']:>5.2f}x  ({r['low']:g} to {r['high']:g})  {r['trait']:<32} on {share(r['outliers_with'], r['outliers'])} of outliers, "
                   f"{share(r['ordinary_with'], r['ordinary'])} of ordinary; {r['outliers_with'] + r['ordinary_with']} videos, {r['creators']} creators  {lean}{mark}")
    return "\n".join(out)


# ------------------------------------------------------------------ a score for a new hook

def new_hook(said: str = "", shown: str = "", *, first_cut: float | None = None, speaks_at: float = 0.2, lift_first: bool | None = None,
             then: str = "") -> dict:
    """The same traits for a hook that has not been filmed: what he will say in the first three seconds, what
    is on screen, when the first cut comes, whether it opens on the lift, and (`then`) what is said next,
    by six seconds."""
    segs = []
    if said.strip():
        segs.append({"start": speaks_at, "end": outlierstudy.HOOK_S - 0.1, "text": said.strip()})
    if then.strip():
        segs.append({"start": outlierstudy.HOOK_S + 0.2, "end": LOOP_S, "text": then.strip()})
    shots = [{"start": 0.0, "end": first_cut}, {"start": first_cut, "end": HEAD_S}] if first_cut else [{"start": 0.0, "end": HEAD_S}]
    if lift_first is not None:
        shots[0]["lift"] = {"likely": lift_first}
    vmap = {"duration": HEAD_S, "shots": shots, "title": [{"text": s.strip(), "start": 0.0, "end": 3.0} for s in shown.split("/") if s.strip()]}
    auto = outlierstudy.measure({"title": ""}, segs, vmap)
    return traits(auto, segs, vmap)


def score(hook: dict, bt: dict) -> dict:
    """A new hook against the backtest. Each solid trait multiplies the odds by how much more often outliers
    have it (if the hook has it) or lack it (if it does not). Thin traits are listed, not counted."""
    total, parts, thin = 0.0, [], []
    for r in bt["traits"]:
        has = hook.get(r["trait"], False if r["trait"].startswith("hook type: ") else None)
        if has is None:
            continue
        if not r["solid"]:
            if has:
                thin.append(r["trait"])
            continue
        if not r["clear"]:              # solid sample, no lean either way: counting it only adds noise
            continue
        p_out = (r["outliers_with"] + 0.5) / (r["outliers"] + 1)
        p_ord = (r["ordinary_with"] + 0.5) / (r["ordinary"] + 1)
        ratio = p_out / p_ord if has else (1 - p_out) / (1 - p_ord)
        total += math.log(ratio)
        parts.append({"trait": r["trait"], "has": has, "ratio": round(ratio, 2), "videos": r["outliers_with"] + r["ordinary_with"], "clear": r["clear"]})
    parts.sort(key=lambda p: -abs(math.log(p["ratio"])))
    for family in OVERLAP:              # the same fact under two names counts once, by its stronger reading
        for extra in [p for p in parts if p["trait"] in family][1:]:
            parts.remove(extra)
            total -= math.log(extra["ratio"])
    return {"odds": round(math.exp(total), 2), "parts": parts, "thin": thin, "videos": bt["videos"], "creators": bt["creators"]}


def score_text(s: dict) -> str:
    if not s["parts"]:
        return (f"No score yet: the backtest has {s['videos']} hooks from {s['creators']} creators and no trait leans clearly either way. "
                "Run `hook-study` for more." + (f" This hook has: {', '.join(s['thin'])} (all thin)." if s["thin"] else ""))
    out = [f"{s['odds']:g}x the odds of beating a creator's usual, against a hook with none of this known "
           f"(from {s['videos']} hooks, {s['creators']} creators; traits counted as if independent, so read it as a lean, not a forecast)"]
    for p in s["parts"]:
        if abs(math.log(p["ratio"])) < 0.05:
            continue
        out.append(f"  {p['ratio']:>5.2f}x  {'has' if p['has'] else 'lacks'}: {p['trait']}  ({p['videos']} videos have it" + ("" if p["clear"] else "; lean not clear") + ")")
    if s["thin"]:
        out.append("  not counted, too few videos yet: " + ", ".join(s["thin"]))
    return "\n".join(out)

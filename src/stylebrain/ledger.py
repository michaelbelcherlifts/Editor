"""The hook ledger: which hook clips, hook lines and b-roll each post used, and how those posts did.

Michael reuses pieces across reels (one clip of him, shot so his clavicles look narrow, "goes viral
nearly every time" he puts it at the front). The ledger makes that a record instead of a feeling:

- Assets: every reusable piece gets a stable id (`h-narrow-clavicles`, `t-2-years-off`, `b-405-bench`)
  with its kind (hook_clip, hook_text, broll, audio) and, for clips, where it comes from.
- Uses: which assets each post used, in which role (hook = in the first seconds, body = later) and at
  what second. Posts are Instagram shortcodes, or `REEL/vN` for a trial version not yet linked.
- Results: views, reach, likes, shares, saves, follows (and skip rate and watch time for trials) from
  his insights export and from the trial records.

Uses can be typed in, come from trial specs (a version's `assets`), or be found in the videos: every
post is fingerprinted as tiny grey frames, four a second, so `find` can list the shots that recur across
posts (the reused hooks and b-roll he never logged) and `scan` can say where a registered clip appears.

Scoring. Reach on Instagram has a fat tail and drifts as the account grows, so each post is compared
with the posts around it in time (the nearest 40 of its own type; trials only with trials): its
percentile there, and whether it was a hit (top fifth). An asset's record is its hits out of its uses
against the 20% anyone gets by chance, shrunk toward 20% with a Beta(1, 4) prior so one lucky post
cannot make a rule, plus a fatigue check (does it do worse each time it is reused?). Trial versions
that differ only by one asset give the cleanest read and are listed on their own.

`predict` adds up the shrunk effects of a remix's assets on the log-odds scale and says how sure it can
be. With tens of posts this is a hint, not a law: the report says so with every number.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import re
import statistics
import subprocess
from pathlib import Path

from .edl import EditError

KINDS = {
    "hook_clip": "a shot of video reused at the front of reels",
    "hook_text": "an on-screen hook line",
    "hook_line": "a spoken first line",
    "broll": "a shot of video reused inside reels",
    "audio": "a sound or song",
}
ROLES = ("hook", "body")
HOOK_SECONDS = 2.0            # a use starting before this is the hook
FPS, W, H = 4, 18, 32         # fingerprint: tiny grey frames, four a second
WINDOW = 40                   # posts a post is compared with (nearest in posting order, same type)
TOP = 0.2                     # a hit is the top fifth of its window
PRIOR = (1.0, 4.0)            # Beta prior on an asset's hit chance: mean 0.2, worth 5 posts
METRICS = ("views", "reach", "likes", "comments", "shares", "saves", "follows", "skip_rate", "avg_watch")
TARGETS = {
    "reach": ("reach", "accounts reached (log scale)"),
    "views": ("views", "views (log scale)"),
    "shares": ("shares", "shares per 1,000 reached"),
    "saves": ("saves", "saves per 1,000 reached"),
    "follows": ("follows", "follows per 1,000 reached"),
    "likes": ("likes", "likes per 1,000 reached"),
    "watch": ("avg_watch", "average watch time as a share of the length (trials only)"),
    "comments": ("comments", "comments per 1,000 reached"),
    "viral": (None, "every metric together (each ranked against nearby posts, ranks averaged by the viral lens)"),
    "pull": (None, "every metric together per 1,000 reached (how hard it lands with whoever sees it)"),
}
# "Viral is some combination of followers gained, likes, comments, literally all of them" (Michael,
# 29 Nov 2026). Each metric's percentile among nearby posts, averaged with the weights of the `viral`
# lens in library/knowledge/intents.json (`outcome`): that file is their one home. Views are left out
# because they move with reach (0.99 on his 2026 reels) and would count it twice.
VIRAL = {"reach": 1.0, "likes": 1.0, "comments": 1.0, "shares": 1.0, "saves": 1.0, "follows": 2.0}   # if the file is missing


def viral_weights() -> dict[str, float]:
    try:
        from . import intent
        got = {m: float(w) for m, w in (intent.get("viral").get("outcome") or {}).items() if m in TARGETS and w}
        return got or dict(VIRAL)
    except Exception:  # the ledger still scores without the knowledge files
        return dict(VIRAL)


GROUPS = ("template", "series", "hook_type", "angle", "goal", "look")   # what a recipe says a post is


class LedgerError(EditError):
    pass


# ---------------------------------------------------------------- storage

def root(base: str | Path = ".") -> Path:
    return Path(base) / "library" / "ledger"


def empty() -> dict:
    return {"assets": {}, "posts": {}}


def load(base: str | Path = ".") -> dict:
    p = root(base) / "ledger.json"
    return json.loads(p.read_text()) if p.exists() else empty()


def save(led: dict, base: str | Path = ".") -> Path:
    p = root(base) / "ledger.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(led, indent=2, sort_keys=True) + "\n")
    return p


def asset_id(kind: str, about: str) -> str:
    prefix = {"hook_clip": "h", "hook_text": "t", "hook_line": "l", "broll": "b", "audio": "a"}[kind]
    s = re.sub(r"[^a-z0-9]+", "-", about.lower()).strip("-")[:40].strip("-")
    if not s:
        raise LedgerError("say what the asset is in a few words")
    return f"{prefix}-{s}"


def add_asset(led: dict, kind: str, about: str, *, aid: str | None = None, video: str | None = None,
              start: float | None = None, end: float | None = None, text: str | None = None) -> dict:
    if kind not in KINDS:
        raise LedgerError(f"kind is one of {', '.join(KINDS)}")
    aid = aid or asset_id(kind, text or about)
    if kind in ("hook_clip", "broll") and video is not None and (start is None or end is None or end <= start):
        raise LedgerError("a clip asset needs --start and --end in seconds (end after start)")
    a = led["assets"].setdefault(aid, {"kind": kind, "about": about, "added": dt.date.today().isoformat()})
    a.update({k: v for k, v in {"kind": kind, "about": about, "video": video, "start": start, "end": end,
                                "text": text}.items() if v is not None})
    return {"id": aid, **a}


def post(led: dict, pid: str) -> dict:
    return led["posts"].setdefault(pid, {"uses": [], "results": {}})


def add_use(led: dict, pid: str, aid: str, role: str | None = None, at: float | None = None,
            source: str = "typed") -> dict:
    if aid not in led["assets"]:
        raise LedgerError(f"no asset {aid!r}; add it with `stylebrain ledger-asset` first")
    role = role or ("hook" if at is None or at < HOOK_SECONDS else "body")
    if role not in ROLES:
        raise LedgerError(f"role is one of {', '.join(ROLES)}")
    p = post(led, pid)
    for u in p["uses"]:
        if u["asset"] == aid and u["role"] == role:
            u.update({"at": at if at is not None else u.get("at"), "source": source})
            return u
    u = {"asset": aid, "role": role, "at": None if at is None else round(float(at), 2), "source": source}
    p["uses"].append(u)
    return u


def drop_use(led: dict, pid: str, aid: str) -> int:
    p = led["posts"].get(pid) or {"uses": []}
    n = len(p["uses"])
    p["uses"] = [u for u in p["uses"] if u["asset"] != aid]
    return n - len(p["uses"])


# ---------------------------------------------------------------- results in

def import_export(led: dict, csv_path: str | Path) -> list[str]:
    """Results from his Instagram insights export (Meta Business Suite: Insights, Content, Export)."""
    from .learn import read_export
    done = []
    for row in read_export(csv_path):
        p = post(led, row["id"])
        p["results"].update({k: row[k] for k in METRICS if k in row})
        if row.get("seconds"):
            p["seconds"] = row["seconds"]
        if row.get("posted"):
            p["posted"] = row["posted"]
        if row.get("title"):
            p["about"] = row["title"][:100]
        p.setdefault("type", "reel")
        done.append(row["id"])
    return done


def shortcode(url: str | None) -> str | None:
    m = re.search(r"instagram\.com/(?:[^/]+/)?(?:reel|reels|p)/([A-Za-z0-9_-]+)", url or "")
    return m.group(1) if m else None


def import_trials(led: dict, trials: list[dict]) -> list[str]:
    """Every trial version as a post: its assets (the set's own plus the version's), its results.

    A version's id is its Instagram shortcode once its link is recorded, else REEL/vN. The control's
    assets are the set's `assets`; a version inherits them and overrides by role, so a hook_clip
    version that swaps the hook shows the new hook and the same body."""
    done = []
    for t in trials:
        base = dict(t.get("assets") or {})
        for v in t["variants"]:
            pid = shortcode(v.get("url")) or f"{t['reel']}/{v['id']}"
            old = f"{t['reel']}/{v['id']}"
            if pid != old and old in led["posts"]:
                led["posts"][pid] = led["posts"].pop(old)
            p = post(led, pid)
            p.update({"type": "trial", "trial": t["reel"], "version": v["id"], "kind": v["kind"],
                      "seconds": v.get("seconds"), "posted": v.get("posted"), "about": v.get("change", "")})
            p["results"].update({k: v["results"][k] for k in METRICS if k in (v.get("results") or {})})
            if "hours" in (v.get("results") or {}):
                p["age_hours"] = v["results"]["hours"]
            own = dict(v.get("assets") or {})
            text = (v.get("settings") or {}).get("text")
            if v["kind"] == "hook_text" and text and "hook" not in own:
                line = str(text).replace("|", " ")
                own["hook"] = add_asset(led, "hook_text", line, text=line)["id"]
            roles = {**base, **own}
            p["uses"] = [u for u in p["uses"] if u.get("source") != "trial"]
            for role, aids in roles.items():
                for aid in [aids] if isinstance(aids, str) else aids:
                    if aid not in led["assets"]:
                        raise LedgerError(f"{t['reel']} {v['id']} uses {aid!r}, which is not in the ledger: add it "
                                          "with `stylebrain ledger-asset`")
                    add_use(led, pid, aid, role if role in ROLES else "hook", source="trial")
            done.append(pid)
    return done


# ---------------------------------------------------------------- recipes in

def _recipe_post(led: dict, rid: str) -> str:
    """The post a recipe is filed under: the one already tied to it (by shortcode once posted), else its id."""
    for pid, p in led["posts"].items():
        if p.get("recipe") == rid:
            return pid
    return rid


KIND_OF = {"h-": "hook_clip", "t-": "hook_text", "l-": "hook_line", "b-": "broll", "a-": "audio"}


def _own(led: dict, kind: str, value: str | None) -> str | None:
    """A recipe's hook clip, line or song as an asset: the id if it names one, else an asset made for it.
    A song from the song library (`s-...`) is the audio asset `a-...` of the same name."""
    if not value:
        return None
    value = str(value)
    if kind == "audio" and re.fullmatch(r"s-[a-z0-9-]+", value):
        value = "a-" + value[2:]
    if value in led["assets"]:
        return value
    if re.fullmatch(r"[htlba]-[a-z0-9-]+", value):
        return add_asset(led, KIND_OF[value[:2]], value[2:].replace("-", " "), aid=value)["id"]
    if kind in ("hook_clip", "broll", "audio"):
        return add_asset(led, kind, Path(value).stem.replace("_", " "))["id"]
    line = value.replace("|", " ").replace(" / ", " ")
    return add_asset(led, kind, line, text=line)["id"]


def import_recipes(led: dict, recipes: list[dict]) -> list[str]:
    """Every recipe as a post, so a video built by script is in the ledger without typing.

    The post takes what the recipe says it is (template, series, hook type, angle, goal, look, parent)
    and its uses: the ids under the recipe's `assets` when it has them (the repost reels do), else an
    asset for its hook clip, hook line, first spoken line and song. Until the video is posted its id is
    the recipe's id; `posted` ties it to the Instagram link, and results then arrive with the export."""
    done = []
    for r in recipes:
        rid = r.get("id")
        if not rid:
            continue
        pid = _recipe_post(led, rid)
        p = post(led, pid)
        hook, song = r.get("hook") or {}, r.get("song") or {}
        said = {"recipe": rid, "template": r.get("template"), "series": r.get("series"), "hook_type": hook.get("type"),
                "angle": r.get("angle"), "goal": r.get("goal"), "look": r.get("look"), "parent": r.get("parent"),
                "seconds": r.get("length"), "made": r.get("made"), "source": (r.get("source") or {}).get("post"),
                "about": (hook.get("line") or r.get("idea") or "")[:100] or None}
        p.update({k: v for k, v in said.items() if v is not None})
        p.setdefault("type", "reel")
        roles: dict[str, list[str | None]] = {"hook": [], "body": []}
        given = r.get("assets") or {}
        for key, aids in given.items():
            role = "hook" if key in ("hook", "spoken") else "body"
            for aid in [aids] if isinstance(aids, str) else aids or []:
                kind = "audio" if key == "sound" else KIND_OF.get(str(aid)[:2], "hook_clip" if key == "hook" else "broll")
                roles[role].append(_own(led, kind, aid))
        if not given.get("hook"):
            roles["hook"] += [_own(led, "hook_clip", hook.get("clip")), _own(led, "hook_text", hook.get("line")),
                              _own(led, "hook_line", hook.get("spoken"))]
        if not given.get("sound"):
            roles["body"].append(_own(led, "audio", song.get("id") or (Path(song["url"]).stem if song.get("url") else None)))
        p["uses"] = [u for u in p["uses"] if u.get("source") != "recipe"]
        for role, aids in roles.items():
            for aid in dict.fromkeys(a for a in aids if a):
                add_use(led, pid, aid, role, source="recipe")
        done.append(pid)
    return done


def posted(led: dict, rid: str, url: str, when: str | None = None, kind: str | None = None) -> str:
    """Tie a recipe to the post it became: the post is filed under the Instagram shortcode from then on."""
    code = shortcode(url) or (url if re.fullmatch(r"[A-Za-z0-9_-]{5,}", url) else None)
    if not code:
        raise LedgerError("give the post's Instagram link (or its shortcode)")
    old = _recipe_post(led, rid)
    if old not in led["posts"]:
        raise LedgerError(f"no recipe {rid!r} in the ledger; run `stylebrain ledger-recipes` first")
    if old != code:
        was, p = led["posts"].pop(old), post(led, code)
        p["results"].update(was.get("results") or {})
        seen = {(u["asset"], u["role"]) for u in p["uses"]}
        p["uses"] += [u for u in was["uses"] if (u["asset"], u["role"]) not in seen]
        p.update({k: v for k, v in was.items() if k not in ("uses", "results")})
    p = led["posts"][code]
    if when:
        p["posted"] = when
    if kind:
        p["type"] = kind
    return code


def group_records(led: dict, by: str = "template", target: str = "viral") -> dict:
    """Posts grouped by what their recipes say they are (a template, a series, a hook type...): hits out of
    posts with results, shrunk like an asset's record. This is the count the proof rule reads."""
    if by not in GROUPS:
        raise LedgerError(f"group by one of {', '.join(GROUPS)}")
    stand = standings(led, target)
    pull = standings(led, "pull") if target == "viral" else {}
    groups: dict[str, list] = {}
    pulls: dict[str, list] = {}
    waiting: dict[str, int] = {}
    for pid, p in led["posts"].items():
        name = p.get(by)
        if not name:
            continue
        if pid in stand:
            groups.setdefault(name, []).append(stand[pid])
            if pid in pull:
                pulls.setdefault(name, []).append(pull[pid])
        else:
            waiting[name] = waiting.get(name, 0) + 1
    rows = []
    for name in sorted(set(groups) | set(waiting)):
        got = groups.get(name, [])
        n, k = len(got), sum(g["hit"] for g in got)
        a, b = PRIOR[0] + k, PRIOR[1] + n - k
        lo, hi = _beta_interval(a, b)
        rows.append({"name": name, "posts": n, "hits": k, "waiting": waiting.get(name, 0),
                     "hit_chance": round(a / (a + b), 3), "interval": [round(lo, 3), round(hi, 3)],
                     "median_pct": round(statistics.median(g["pct"] for g in got), 3) if got else None,
                     "pull_hits": sum(g["hit"] for g in pulls.get(name, [])) if pull else None,
                     "pull_median_pct": round(statistics.median(g["pct"] for g in pulls[name]), 3) if pulls.get(name) else None,
                     "enough": n >= 6 and lo >= TOP and k >= (4 if n < 12 else 5)})
    rows.sort(key=lambda r: (-r["interval"][0], r["name"]))
    return {"by": by, "target": target, "posts": len(stand), "groups": rows}


def format_groups(g: dict) -> str:
    lines = [f"Posts by {g['by'].replace('_', ' ')}, judged on {TARGETS[g['target']][1]}: {g['posts']} posts with results."]
    if not g["groups"]:
        lines.append(f"No post in the ledger has a {g['by'].replace('_', ' ')} yet (it comes from the recipe).")
    for r in g["groups"]:
        med = f"median {r['median_pct'] * 100:.0f}th pct" if r["median_pct"] is not None else "no results yet"
        if r.get("pull_median_pct") is not None:
            med += f"; pull {r['pull_hits']}/{r['posts']} hits, median {r['pull_median_pct'] * 100:.0f}th pct"
        wait = f", {r['waiting']} waiting on results" if r["waiting"] else ""
        mark = "  HITS ENOUGH (check topics, weeks and scripted builds before calling it proven)" if r["enough"] else ""
        lines.append(f"  {r['name']:<28}{r['hits']}/{r['posts']} hits, hit chance {r['hit_chance']:.0%} "
                     f"({r['interval'][0]:.0%}-{r['interval'][1]:.0%}), {med}{wait}{mark}")
    lines.append("Enough hits is 4 of 6, or 5 of 12 with the low end of the interval at 20% or more. The proof rule "
                 "also asks for 3 topics, 2 weeks and 3 videos built by script untouched (docs/template-plan.md).")
    return "\n".join(lines)


# ---------------------------------------------------------------- fingerprints

def thumbs(video: str | Path):
    """Tiny grey frames of a whole video, FPS a second: (frames, H, W) uint8."""
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-an", "-vf",
                        f"fps={FPS},scale={W}:{H}:flags=area,format=gray", "-f", "rawvideo", "-"], capture_output=True)
    if r.returncode:
        raise LedgerError(f"could not read {video}: {r.stderr.decode(errors='replace')[-200:]}")
    a = np.frombuffer(r.stdout, np.uint8)
    return a[: len(a) // (W * H) * W * H].reshape(-1, H, W)


def prints_path(base: str | Path = ".") -> Path:
    return root(base) / "prints.npz"


def load_prints(base: str | Path = ".") -> dict:
    import numpy as np
    p = prints_path(base)
    return dict(np.load(p)) if p.exists() else {}


def save_prints(prints: dict, base: str | Path = ".") -> None:
    import numpy as np
    p = prints_path(base)
    p.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(p, **prints)


def _norm(frames):
    """Each frame as a zero-mean unit vector (so brightness and contrast changes do not matter), and
    whether it has enough detail to match on (flat, black and white frames match everything)."""
    import numpy as np
    x = frames.reshape(len(frames), -1).astype(np.float32)
    x = x - x.mean(axis=1, keepdims=True)
    sd = np.linalg.norm(x, axis=1)
    ok = sd / math.sqrt(x.shape[1]) > 12.0
    return x / np.where(sd < 1e-6, 1.0, sd)[:, None], ok


def _runs(sim, ok_a, ok_b, thresh: float, min_len: int) -> list[tuple]:
    """Diagonal runs where frame i of A matches frame j of B for min_len frames in a row:
    (start_a, start_b, length, mean similarity)."""
    import numpy as np
    good = (sim >= thresh) & ok_a[:, None] & ok_b[None, :]
    if good.sum() < min_len:
        return []
    out = []
    n, m = good.shape
    for off in range(-(n - 1), m):
        d = np.diagonal(good, offset=off)
        if d.sum() < min_len:
            continue
        s = np.diagonal(sim, offset=off)
        k = 0
        while k < len(d):
            if not d[k]:
                k += 1
                continue
            j = k
            while j < len(d) and (d[j] or (j + 1 < len(d) and d[j + 1])):   # allow one-frame dropouts
                j += 1
            if j - k >= min_len:
                i0 = k if off >= 0 else k - off
                j0 = k + off if off >= 0 else k
                out.append((i0, j0, j - k, float(s[k:j].mean())))
            k = j + 1
    return out


def _distinct_motion(frames) -> bool:
    """A held still (a talking head in the same room) is not a reused shot: ask for some change."""
    if len(frames) < 2:
        return False
    import numpy as np
    f = frames.astype(np.float32)
    return float(np.abs(np.diff(f, axis=0)).mean()) > 1.5


def find_repeats(prints: dict, thresh: float = 0.92, min_seconds: float = 1.0) -> list[dict]:
    """Shots that appear in more than one post: groups of (post, start second, seconds), biggest first.

    Every pair of posts is compared frame by frame; a run of matching frames at least `min_seconds` long
    (with some movement, so the same empty room does not count) links the two stretches. Linked stretches
    are joined into groups."""
    keys = sorted(prints)
    normed = {k: _norm(prints[k]) for k in keys}
    min_len = max(2, int(round(min_seconds * FPS)))
    links, spans = [], {}
    for a_i, a in enumerate(keys):
        xa, oka = normed[a]
        if not len(xa):
            continue
        for b in keys[a_i + 1:]:
            xb, okb = normed[b]
            if not len(xb):
                continue
            for i0, j0, n, s in _runs(xa @ xb.T, oka, okb, thresh, min_len):
                if not _distinct_motion(prints[a][i0:i0 + n]):
                    continue
                sa, sb = (a, i0, i0 + n), (b, j0, j0 + n)
                links.append((sa, sb, s))
    # join overlapping stretches of the same post, then link groups
    parent: dict = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def node(span):
        k, i, j = span
        for other in spans.setdefault(k, []):
            if i < other[2] and other[1] < j:
                return other
        spans[k].append(span)
        return span

    for sa, sb, _ in links:
        na, nb = node(sa), node(sb)
        parent[find(na)] = find(nb)
    groups: dict = {}
    for k, lst in spans.items():
        for span in lst:
            groups.setdefault(find(span), []).append(span)
    out = []
    for members in groups.values():
        per_post: dict[str, tuple] = {}
        for k, i, j in members:
            if k not in per_post or i < per_post[k][0]:
                per_post[k] = (i, j)
        if len(per_post) < 2:
            continue
        uses = sorted(({"post": k, "at": round(i / FPS, 2), "seconds": round((j - i) / FPS, 2)}
                       for k, (i, j) in per_post.items()), key=lambda u: u["post"])
        out.append({"posts": len(uses), "front": sum(u["at"] < HOOK_SECONDS for u in uses), "uses": uses})
    return sorted(out, key=lambda g: (-g["posts"], -g["front"]))


def locate(clip, prints: dict, thresh: float = 0.88,
           min_seconds: float = 0.75) -> list[dict]:
    """Where a clip's frames appear in each fingerprinted post."""
    xc, okc = _norm(clip)
    min_len = max(2, min(int(round(min_seconds * FPS)), len(xc)))
    found = []
    for k, frames in sorted(prints.items()):
        xp, okp = _norm(frames)
        if not len(xp) or not len(xc):
            continue
        runs = _runs(xc @ xp.T, okc, okp, thresh, min_len)
        if runs:
            i0, j0, n, s = max(runs, key=lambda r: (r[2], r[3]))
            found.append({"post": k, "at": round(j0 / FPS, 2), "seconds": round(n / FPS, 2), "match": round(s, 3)})
    return found


def asset_frames(a: dict, prints: dict | None = None):
    """An asset clip's fingerprint: from its source file, or from a fingerprinted post it was cut from."""
    s, e = float(a["start"]), float(a["end"])
    if prints is not None and a.get("post") in prints:
        return prints[a["post"]][int(s * FPS):int(math.ceil(e * FPS))]
    if not a.get("video") or not Path(a["video"]).exists():
        raise LedgerError(f"cannot find the source of {a.get('about')}: give --video or --post")
    return thumbs(a["video"])[int(s * FPS):int(math.ceil(e * FPS))]


# ---------------------------------------------------------------- scoring

def viral_basis() -> str:
    """`totals` (size) or `per_reach` (pull) for the `viral` target: his choice, kept in intents.json."""
    try:
        from . import intent
        return intent.basis()
    except Exception:
        return "totals"


def _value(p: dict, target: str, basis: str = "per_reach") -> float | None:
    """A post's value on one target. Counts are per 1,000 reached, or on basis `totals` the count itself
    (log scale, so one huge post does not flatten the rest)."""
    r = p.get("results") or {}
    key = TARGETS[target][0]
    if basis == "totals" and target not in ("reach", "views", "watch"):
        return math.log10(float(r[key]) + 1.0) if r.get(key) is not None else None
    if target in ("reach", "views"):
        v = r.get(key) or (r.get("views") if target == "reach" else None)
        return math.log10(max(float(v), 1.0)) if v else None
    if target == "watch":
        return r["avg_watch"] / p["seconds"] if r.get("avg_watch") and p.get("seconds") else None
    base = r.get("reach") or r.get("views")
    return 1000.0 * r[key] / base if base and key in r else None


def _ranked(rows: list[tuple], window: int) -> dict[str, dict]:
    """(pid, post, value) rows of one type, each placed among the `window` rows nearest it in posting order."""
    rows = sorted(rows, key=lambda r: (r[1].get("posted") or "", r[0]))
    vals, out = [r[2] for r in rows], {}
    for n, (pid, p, v) in enumerate(rows):
        lo = max(0, min(n - window // 2, len(rows) - window - 1))
        near = [x for k, x in enumerate(vals[lo:lo + window + 1], lo) if k != n]
        if len(near) < 5:
            continue
        below = sum(x < v for x in near) + 0.5 * sum(x == v for x in near)
        pct = below / len(near)
        out[pid] = {"pct": round(pct, 3), "hit": pct >= 1 - TOP, "value": v, "posted": p.get("posted")}
    return out


def standings(led: dict, target: str = "reach", window: int = WINDOW, basis: str = "per_reach") -> dict[str, dict]:
    """Each post with a result: its percentile among the `window` posts nearest it in posting order
    (same type: reels with reels, trials with trials) and whether it was a hit (top fifth there).

    `viral` is every metric together: the post's percentile on each metric of the viral lens, averaged
    by weight, and that average placed among the same nearby posts. A post needs three of the metrics.
    Michael's choice (29 Nov 2026): `viral` ranks totals (size: how many of each thing the post got) and
    `pull` is the same score per 1,000 reached, shown beside it."""
    if target not in TARGETS:
        raise LedgerError(f"target is one of {', '.join(TARGETS)}")
    out = {}
    together = target in ("viral", "pull")
    if together:
        weights = viral_weights()
        how = "per_reach" if target == "pull" else viral_basis()
        each = {m: standings(led, m, window, how) for m in weights}
    for kind in ("reel", "trial"):
        posts = [(pid, p) for pid, p in led["posts"].items() if (p.get("type") or "reel") == kind]
        if together:
            rows = []
            for pid, p in posts:
                got = {m: each[m][pid]["pct"] for m in weights if pid in each[m]}
                if len(got) >= 3:
                    rows.append((pid, p, round(sum(weights[m] * v for m, v in got.items()) / sum(weights[m] for m in got), 4)))
        else:
            rows = [(pid, p, _value(p, target, basis)) for pid, p in posts]
            rows = [r for r in rows if r[2] is not None]
        out.update(_ranked(rows, window))
    return out


def _beta_interval(a: float, b: float, lo: float = 0.1, hi: float = 0.9) -> tuple[float, float]:
    xs = [(k + 0.5) / 2000 for k in range(2000)]
    logs = [(a - 1) * math.log(x) + (b - 1) * math.log(1 - x) for x in xs]
    top = max(logs)
    cdf, total = [], 0.0
    for v in logs:
        total += math.exp(v - top)
        cdf.append(total)
    first = next(x for x, c in zip(xs, cdf) if c >= lo * total)
    last = next(x for x, c in zip(xs, cdf) if c >= hi * total)
    return first, last


def _binom_tail(k: int, n: int, p: float) -> float:
    """Chance of k or more hits in n posts if each is a hit with chance p."""
    return float(sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1)))


def _logit(p: float) -> float:
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def asset_record(led: dict, aid: str, stand: dict, role: str | None = None) -> dict:
    """An asset's record: uses with results, hits, the shrunk hit chance with an 80% interval, the chance
    of doing this well by luck, the median percentile, and the trend across its reuses (fatigue)."""
    rows = []
    for pid, p in led["posts"].items():
        for u in p["uses"]:
            if u["asset"] == aid and (role is None or u["role"] == role) and pid in stand:
                rows.append((stand[pid]["posted"] or "", pid, stand[pid]))
                break
    rows.sort()
    n, k = len(rows), sum(r[2]["hit"] for r in rows)
    a, b = PRIOR[0] + k, PRIOR[1] + n - k
    lo, hi = _beta_interval(a, b)
    pcts = [r[2]["pct"] for r in rows]
    trend = None
    if n >= 4:
        mx = (n - 1) / 2
        my = statistics.fmean(pcts)
        trend = round(sum((i - mx) * (y - my) for i, y in enumerate(pcts)) / sum((i - mx) ** 2 for i in range(n)), 3)
    return {"asset": aid, "role": role or "any", "uses": n, "hits": k, "hit_chance": round(a / (a + b), 3),
            "interval": [round(lo, 3), round(hi, 3)], "luck": round(_binom_tail(k, n, TOP), 4) if n else None,
            "median_pct": round(statistics.median(pcts), 3) if pcts else None, "trend": trend,
            "posts": [r[1] for r in rows]}


def trial_pairs(led: dict, target: str = "reach") -> list[dict]:
    """Trial versions of the same reel that differ only in one asset: the clean comparisons."""
    sets: dict[str, list] = {}
    for pid, p in led["posts"].items():
        if p.get("type") == "trial" and _value(p, target) is not None:
            sets.setdefault(p["trial"], []).append((pid, p))
    out = []
    for reel, vs in sets.items():
        for i, (pa, a) in enumerate(vs):
            for pb, b in vs[i + 1:]:
                ua = {(u["asset"], u["role"]) for u in a["uses"]}
                ub = {(u["asset"], u["role"]) for u in b["uses"]}
                if len(ua ^ ub) not in (1, 2) or a.get("kind") not in ("control", "hook_clip", "hook_text") \
                        or b.get("kind") not in ("control", "hook_clip", "hook_text"):
                    continue
                va, vb = _value(a, target), _value(b, target)
                out.append({"reel": reel, "a": pa, "b": pb, "a_only": sorted(x[0] for x in ua - ub),
                            "b_only": sorted(x[0] for x in ub - ua), "a_value": round(va, 3), "b_value": round(vb, 3),
                            "winner": pa if va > vb else pb if vb > va else None})
    return out


def report(led: dict, target: str = "reach", min_uses: int = 1) -> dict:
    stand = standings(led, target)
    rows = []
    for aid, a in sorted(led["assets"].items()):
        for role in ROLES:
            r = asset_record(led, aid, stand, role)
            if r["uses"] >= min_uses:
                rows.append({**r, "kind": a["kind"], "about": a.get("about", "")})
    rows.sort(key=lambda r: (-r["interval"][0], -r["hit_chance"]))
    return {"target": target, "posts": len(stand), "assets": rows, "pairs": trial_pairs(led, target)}


def predict(led: dict, uses: list[tuple[str, str]], target: str = "reach", source: str | None = None) -> dict:
    """The chance a remix with these (asset, role) uses is a hit, from each asset's shrunk record added on
    the log-odds scale. `source` is the post the remix is cut from: its own standing counts, halved,
    because a repost of a hit does worse than the hit (regression to the mean)."""
    stand = standings(led, target)
    z, parts, n_min = _logit(TOP), [], None
    for aid, role in uses:
        if aid not in led["assets"]:
            raise LedgerError(f"no asset {aid!r}")
        r = asset_record(led, aid, stand, role)
        d = _logit(r["hit_chance"]) - _logit(TOP)
        if r["trend"] is not None and r["trend"] < 0:
            d += _logit(min(max(r["hit_chance"] + r["trend"], 0.02), 0.98)) - _logit(r["hit_chance"])  # one more reuse
        z += d
        n_min = r["uses"] if n_min is None else min(n_min, r["uses"])
        parts.append({**r, "effect": round(d, 3)})
    if source:
        s = stand.get(source)
        if s:
            d = 0.5 * (_logit(min(max(s["pct"], 0.05), 0.95)) - _logit(0.5))
            z += d
            parts.append({"asset": f"source {source}", "role": "body", "uses": 1, "effect": round(d, 3),
                          "median_pct": s["pct"]})
    p = 1 / (1 + math.exp(-z))
    sure = "no record" if not n_min else "a guess" if n_min < 5 else "a hint" if n_min < 12 else "a fair read"
    return {"target": target, "hit_chance": round(p, 3), "base": TOP, "sure": sure, "parts": parts}


def prescribe(led: dict, target: str = "reach", role: str = "hook", top: int = 5) -> dict:
    """Which assets to use next, like trades: `use` ranks by the low end of the 80% interval (a proven
    edge), `test` ranks by the high end among assets with few uses (worth a trial to find out)."""
    stand = standings(led, target)
    recs = [asset_record(led, aid, stand, role) for aid in led["assets"]]
    recs = [{**r, "about": led["assets"][r["asset"]].get("about", "")} for r in recs]
    use = sorted([r for r in recs if r["uses"] >= 3 and r["interval"][0] > TOP * 0.9],
                 key=lambda r: -r["interval"][0])[:top]
    test = sorted([r for r in recs if r["uses"] < 5 and r not in use], key=lambda r: -r["interval"][1])[:top]
    tired = [r for r in recs if r["trend"] is not None and r["trend"] <= -0.05]
    return {"target": target, "role": role, "use": use, "test": test, "tired": tired}


# ---------------------------------------------------------------- what he reads

def _line(r: dict) -> str:
    luck = f", {r['luck']:.0%} chance by luck" if r.get("luck") is not None and r["uses"] else ""
    trend = f", {r['trend'] * 100:+.0f} pts per reuse" if r.get("trend") is not None else ""
    med = f"median {r['median_pct'] * 100:.0f}th pct" if r.get("median_pct") is not None else "no results"
    return (f"{r['asset']:<28}{r['role']:<5} {r['hits']}/{r['uses']} hits, hit chance {r['hit_chance']:.0%} "
            f"({r['interval'][0]:.0%}-{r['interval'][1]:.0%}), {med}{luck}{trend}")


def format_report(rep: dict) -> str:
    lines = [f"Hook ledger, target {TARGETS[rep['target']][1]}: {rep['posts']} posts with results.",
             f"A hit is the top fifth of the {WINDOW} posts around it (20% by chance). Hit chance is shrunk toward "
             "20% (worth 5 posts), with an 80% interval."]
    if not rep["assets"]:
        lines.append("No asset has a use on a post with results yet.")
    for r in rep["assets"]:
        lines.append("  " + _line(r))
    if rep["pairs"]:
        lines.append("Trial versions that differ by one asset (the clean tests):")
        for p in rep["pairs"]:
            w = "tie" if not p["winner"] else f"{p['winner']} wins"
            lines.append(f"  {p['reel']}: {p['a']} ({', '.join(p['a_only']) or '-'}) {p['a_value']:.2f} vs "
                         f"{p['b']} ({', '.join(p['b_only']) or '-'}) {p['b_value']:.2f}: {w}")
    lines.append("Posts that share a hook often share a topic and a time too; only the trial pairs hold the rest "
                 "still. Treat anything under about 10 uses as a hint.")
    return "\n".join(lines)


def format_predict(p: dict) -> str:
    lines = [f"Chance of a hit (top fifth of nearby posts by {TARGETS[p['target']][1]}): {p['hit_chance']:.0%} "
             f"against {p['base']:.0%} for any post. How sure: {p['sure']}."]
    for r in p["parts"]:
        lines.append(f"  {r['asset']:<28}{r['role']:<5} {r['uses']} uses, effect {r['effect']:+.2f} (log-odds)")
    lines.append("Effects are added as if independent; assets used together a lot are counted twice.")
    return "\n".join(lines)


def format_prescribe(p: dict) -> str:
    lines = [f"For the {p['role']}, judged on {TARGETS[p['target']][1]}:"]
    lines.append("Use (a proven edge: the low end of its interval is near or above 20%):" if p["use"]
                 else "Use: nothing has a proven edge yet (needs 3+ uses with results).")
    lines += ["  " + _line(r) for r in p["use"]]
    if p["test"]:
        lines.append("Test next as a trial version (few uses, could be strong):")
        lines += ["  " + _line(r) for r in p["test"]]
    if p["tired"]:
        lines.append("Wearing out (worse with each reuse):")
        lines += ["  " + _line(r) for r in p["tired"]]
    return "\n".join(lines)

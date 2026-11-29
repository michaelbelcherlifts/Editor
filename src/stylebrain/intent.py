"""Intent lenses and tiers: the same video judged for what it is meant to do.

A reel made to travel is not judged like one made to earn follows, keep the cadence or send
people to coaching (Michael, 29 Nov 2026: "there's so many different lenses"). A lens is data
in `library/knowledge/intents.json`: how much each part of the rubric counts, which results
count afterwards, how such a video is cut, and the lowest tier worth posting.

`lens` re-reads a rubric score through one lens and gives it a tier, S to D. `outcome_score`
does the same for results after posting. The weights are proposals until his results and his
own verdicts (`verdicts.json`) set them; `calibration` shows how the two agree so far.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .edl import EditError
from .knowledge import ROOT

FILE = "intents.json"
VERDICTS = "verdicts.json"
# rubric part names in score.py, by the short key the lens file uses
PART_KEYS = {"Hook": "hook", "Pacing": "pacing", "Payoff": "payoff", "Value/emotion": "value", "Shareability": "share",
             "Trend fit": "trend", "Craft": "craft"}


def load(root: str | Path | None = None) -> dict:
    return json.loads((Path(root or ROOT) / FILE).read_text())


_DATA = load()
DEFAULT: str = _DATA["default"]
TIERS: list[str] = [t for t, _ in _DATA["tiers"]["ladder"]]
STORY_FOR_TOP: int = _DATA["tiers"]["story_for_top"]
METRICS: list[str] = _DATA["metrics"]


def basis(root: str | Path | None = None) -> str:
    """How results are ranked by default: `totals` (size) or `per_reach` (pull). His choice, in the file."""
    return load(root).get("outcome_basis", "totals")


def names(root: str | Path | None = None) -> list[str]:
    return list(load(root)["lenses"])


def get(name: str | None, root: str | Path | None = None) -> dict:
    data = load(root)
    name = name or data["default"]
    if name not in data["lenses"]:
        raise EditError(f"no intent named {name!r}; choose from {', '.join(data['lenses'])}")
    return {"id": name, **data["lenses"][name]}


def problems(root: str | Path | None = None) -> list[str]:
    """What is wrong with the lens file: weights that do not add to 100, unknown parts or metrics."""
    data, out = load(root), []
    tiers = [t for t, _ in data["tiers"]["ladder"]]
    floors = [f for _, f in data["tiers"]["ladder"]]
    if floors != sorted(floors, reverse=True) or floors[-1] != 0:
        out.append("the tier ladder runs from the highest floor down to 0")
    if data["default"] not in data["lenses"]:
        out.append("the default lens is not in the file")
    for name, lens in data["lenses"].items():
        if set(lens["parts"]) != set(PART_KEYS.values()):
            out.append(f"{name}: parts must be exactly {', '.join(PART_KEYS.values())}")
        elif round(sum(lens["parts"].values()), 6) != 100:
            out.append(f"{name}: part weights add to {sum(lens['parts'].values()):g}, not 100")
        out += [f"{name}: unknown metric {m!r}" for m in lens["outcome"] if m not in data["metrics"]]
        if lens.get("post_from") not in tiers:
            out.append(f"{name}: post_from is a tier")
        if not lens.get("edit"):
            out.append(f"{name}: no edit defaults")
    return out


def tier_of(total: float, root: str | Path | None = None) -> str:
    for name, floor in load(root)["tiers"]["ladder"]:
        if total >= floor:
            return name
    return load(root)["tiers"]["ladder"][-1][0]


def _cap(tier: str, at: str, tiers: list[str]) -> str:
    return at if tiers.index(tier) < tiers.index(at) else tier


def lens(score, intent: str | None = None, judge: dict | None = None, root: str | Path | None = None) -> dict:
    """A rubric score read through one intent.

    score: a `score.Score`. judge: the judgements it was scored with (for the gates).
    Returns {"intent", "total", "tier", "parts", "gates", "post", "edit"}: `gates` are the reasons
    the tier was held down, `post` whether it reaches the lens's lowest tier worth posting.
    """
    data = load(root)
    L = get(intent, root)
    judge = dict(judge or {})
    tiers = [t for t, _ in data["tiers"]["ladder"]]
    parts, total = [], 0.0
    for p in score.parts:
        weight = L["parts"][PART_KEYS[p.name]]
        points = round(weight * p.points / p.out_of, 1)
        total += points
        parts.append({"name": p.name, "points": points, "out_of": weight, "judged": p.judged})
    total -= sum(v for _, v in score.penalties)
    gates = []
    if score.cap:
        total = min(total, score.cap[0])
        gates.append(score.cap[1])
    total = max(0, min(100, round(total)))
    tier = tier_of(total, root)
    top = tiers[:2]
    if "story" not in judge:
        if tier in top:
            gates.append(f"the story was not judged, so it cannot be called above {data['tiers']['unjudged_cap']}")
        tier = _cap(tier, data["tiers"]["unjudged_cap"], tiers)
    elif float(judge["story"]) < data["tiers"]["story_for_top"] and tier in top:
        gates.append(f"story judged {float(judge['story']):g} of 5: good execution on a weak concept is a B")
        tier = _cap(tier, "B", tiers)
    unjudged = [p.name for p in score.parts if not p.judged]
    if unjudged and tier in top:
        gates.append(f"not judged or measured: {', '.join(unjudged)}")
        tier = _cap(tier, data["tiers"]["unjudged_cap"], tiers)
    for flag in L.get("needs", []):
        if not judge.get(flag):
            gates.append(f"a {L['name'].lower()} video needs `{flag}` and it is missing")
            tier = _cap(tier, "C", tiers)
    for key, least in L.get("wants", {}).items():
        if key in judge and float(judge[key]) < least and tier in top:
            gates.append(f"{key} judged {float(judge[key]):g} of 5; this intent wants {least} or more")
            tier = _cap(tier, "B", tiers)
    post = tiers.index(tier) <= tiers.index(L["post_from"])
    weakest = min(parts, key=lambda p: p["points"] / p["out_of"] if p["out_of"] else 1)
    return {"intent": L["id"], "name": L["name"], "total": total, "tier": tier, "parts": parts, "gates": gates,
            "post": post, "post_from": L["post_from"], "weakest": weakest["name"], "edit": L["edit"],
            "words": data["tiers"]["words"][tier]}


def all_lenses(score, judge: dict | None = None, root: str | Path | None = None) -> list[dict]:
    """The same score through every lens, best tier first: what this video is best used for."""
    tiers = [t for t, _ in load(root)["tiers"]["ladder"]]
    rows = [lens(score, name, judge, root) for name in names(root)]
    return sorted(rows, key=lambda r: (tiers.index(r["tier"]), -r["total"]))


def format_lens(r: dict) -> str:
    lines = [f"As {r['name']}: {r['total']} / 100, tier {r['tier']} ({r['words']})"]
    lines += [f"  {p['name']:<14} {p['points']:>5g} / {p['out_of']:g}" + ("" if p["judged"] else "  (not judged)") for p in r["parts"]]
    lines += [f"  held down: {g}" for g in r["gates"]]
    lines.append(f"  weakest for this intent: {r['weakest']}. Worth posting from tier {r['post_from']}: {'yes' if r['post'] else 'no'}.")
    lines.append("  cut for this intent: " + edit_text(r["edit"]))
    lines.append("  Tier lines are a proposal until his verdicts set them (`stylebrain intents --calibration`).")
    return "\n".join(lines)


def edit_text(edit: dict) -> str:
    def show(k, v):
        if k == "seconds":
            return f"{v[0]} to {v[1]} s"
        return f"{k.replace('_', ' ')}: {', '.join(v) or 'none'}" if isinstance(v, list) else f"{k}: {v}"
    return "; ".join(show(k, v) for k, v in edit.items())


def format_all(rows: list[dict]) -> str:
    return "\n".join(f"  {r['name']:<20} {r['total']:>3} / 100  tier {r['tier']}" + ("" if r["post"] else "  (below its posting line)")
                     for r in rows)


def listing(root: str | Path | None = None) -> str:
    data = load(root)
    lines = []
    for name, L in data["lenses"].items():
        lines.append(f"{name}{' (default)' if name == data['default'] else ''}: {L['for']}")
        lines.append("  counts most: " + ", ".join(f"{k} {v:g}" for k, v in sorted(L["parts"].items(), key=lambda kv: -kv[1])[:3])
                     + "; results that count: " + ", ".join(f"{k} x{v:g}" for k, v in sorted(L["outcome"].items(), key=lambda kv: -kv[1])[:3]))
        secs = L["edit"].get("seconds")
        lines.append(f"  cut: {secs[0]} to {secs[1]} s, {L['edit'].get('pace', '')}; ask: {L['edit'].get('cta', 'none')}; post from tier {L['post_from']}")
    lines.append("Tiers: " + ", ".join(f"{t} from {f}" for t, f in data["tiers"]["ladder"]) + ". " + data["tiers"]["about"])
    return "\n".join(lines)


# Results after posting ----------------------------------------------------------------------

def outcome_score(ranks: dict, intent: str | None = None, root: str | Path | None = None) -> float | None:
    """One number from 0 to 1 for a post's results through a lens.

    ranks: each metric's rank against the posts around it, 0 (worst) to 1 (best), as the
    ledger works them out. Metrics that are missing are left out, not counted as zero.
    """
    weights = get(intent, root)["outcome"]
    have = {m: w for m, w in weights.items() if ranks.get(m) is not None and w > 0}
    if not have:
        return None
    for m in have:
        if not 0 <= ranks[m] <= 1:
            raise EditError(f"{m} rank is from 0 to 1")
    return round(sum(ranks[m] * w for m, w in have.items()) / sum(have.values()), 4)


# His own verdicts ---------------------------------------------------------------------------

def verdicts(root: str | Path | None = None) -> list[dict]:
    p = Path(root or ROOT) / VERDICTS
    return list(json.loads(p.read_text()).get("verdicts", [])) if p.exists() else []


def add_verdict(video: str, tier: str, words: str = "", intent: str | None = None, machine: dict | None = None,
                said: str | None = None, root: str | Path | None = None) -> dict:
    """Log the tier he gave a finished video, in his words, beside what the score said."""
    root = Path(root or ROOT)
    tier = tier.upper()
    if tier not in [t for t, _ in load(root)["tiers"]["ladder"]]:
        raise EditError(f"a tier is one of {', '.join(TIERS)}")
    v = {"video": video, "tier": tier, "said": said or date.today().isoformat(), "intent": get(intent, root)["id"]}
    if words:
        v["words"] = " ".join(words.split())
    if machine:
        v["machine"] = {"total": machine["total"], "tier": machine["tier"]}
    p = root / VERDICTS
    data = json.loads(p.read_text()) if p.exists() else {"verdicts": []}
    data["verdicts"].append(v)
    p.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    return v


def calibration(root: str | Path | None = None) -> dict:
    """How the machine's tiers compare with his, on the videos that have both."""
    tiers = [t for t, _ in load(root)["tiers"]["ladder"]]
    rows = [v for v in verdicts(root) if v.get("machine")]
    same = sum(1 for v in rows if v["machine"]["tier"] == v["tier"])
    high = sum(1 for v in rows if tiers.index(v["machine"]["tier"]) < tiers.index(v["tier"]))
    return {"verdicts": len(verdicts(root)), "with_score": len(rows), "same": same, "machine_higher": high,
            "machine_lower": len(rows) - same - high,
            "ready": len(rows) >= 10}


def format_calibration(c: dict) -> str:
    if not c["with_score"]:
        return (f"{c['verdicts']} verdict(s) logged, none with a machine score beside it yet. "
                "Log the next ones with `stylebrain verdict NAME TIER --score-json FILE`.")
    return (f"{c['with_score']} videos have his tier and the machine's: same on {c['same']}, machine higher on "
            f"{c['machine_higher']}, lower on {c['machine_lower']}. "
            + ("Enough to move the tier lines." if c["ready"] else "Ten are needed before the tier lines are moved."))

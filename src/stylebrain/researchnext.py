"""The next research round, picked by script.

`data/technique-research/coverage.json` holds two lists. `cloud` is the rounds that need no browser (data already in
the repository, or web search); `cloud_pick()` takes the first not done, and `research-next` offers it by default.
`creators` records which creator was measured with which kit tool in which round; `pick()` takes the YouTube creator
with the fewest tools measured and the tools they lack, for a browser round (`research-next --browser`: a browser
that reaches YouTube, the Claude browser pane on the Mac; the Windows PC is gone). `steps()` prints the calls for
that round, so a round starts without re-reading the notes. Instagram-only creators are offered only with `--ig`.
"""
from __future__ import annotations

import json
from pathlib import Path

COVERAGE = Path(__file__).resolve().parents[2] / "data" / "technique-research" / "coverage.json"


def load(path: Path = COVERAGE) -> dict:
    return json.loads(Path(path).read_text())


def gaps(data: dict, ig: bool = False) -> list[tuple[str, list[str]]]:
    out = []
    for key, c in data["creators"].items():
        if not c.get("yt") and not ig:
            continue
        missing = [t for t in data["tools"] if t not in c.get("tools", {})]
        if missing:
            out.append((key, missing))
    order = {k: i for i, k in enumerate(data["creators"])}
    return sorted(out, key=lambda g: (-len(g[1]), order[g[0]]))


def pick(data: dict | None = None, ig: bool = False, n_tools: int = 2, creator: str | None = None) -> dict:
    data = data or load()
    found = gaps(data, ig)
    if creator:
        found = [g for g in found if g[0] == creator]
    if not found:
        return {}
    key, missing = found[0]
    c = data["creators"][key]
    return {"creator": key, "name": c["name"], "yt": c.get("yt"), "ig": c.get("ig"), "kind": c.get("kind"),
            "tools": missing[:n_tools], "missing": missing}


def cloud_pick(data: dict | None = None, which: str | None = None) -> dict:
    data = data or load()
    for r in data.get("cloud", []):
        if (which and r["id"] == which) or (not which and r.get("done") is None and r.get("method") != "mac"):
            return r
    return {}


def cloud_steps(r: dict, round_no: int | None = None) -> list[str]:
    n = f"round {round_no}" if round_no else "round N"
    out = [f"{n}: {r['question']}", f"1. {r['run']}"]
    if r["method"] == "web":
        out.append("2. read the sources (WebSearch, WebFetch on what it finds; free only); keep numbers with their source and date")
    out += [f"3. write the findings into {r['note']} with numbers and sources; a script or check where a finding shows a gap",
            f"4. set \"done\": {round_no or 'N'} on {r['id']} in data/technique-research/coverage.json; "
            "stylebrain research-log technique \"...\""]
    return out


def steps(p: dict, round_no: int | None = None) -> list[str]:
    tools = json.dumps(p["tools"])
    store = f"r{round_no}" if round_no else "rN"
    if p.get("yt"):
        find = (f"on youtube.com: const h=await (await fetch('/{p['yt']}/shorts')).text(); "
                "[...h.matchAll(/\"reelWatchEndpoint\":\\{\"videoId\":\"([\\w-]{11})\"/g)].map(m=>m[1]).slice(0,8)")
    else:
        find = f"on instagram.com/{p['ig']}/: the profile grid's first 12 /reel/ ids (signed-in burner; see data/technique-research/README.md)"
    return [
        f"uv run stylebrain research-kit --tools {','.join(p['tools'])}   (the loader line; --out FILE for Instagram)",
        "1. " + find,
        f"2. in the browser pane on the Mac, per video page: the loader line, then  await kit.batch({tools}, 60)  and  await kit.wait()  while it says running",
        f"3. at the end: kit.dump() -> data/technique-research/rounds/{store}.json; "
        f"uv run stylebrain research-digest data/technique-research/rounds/{store}.json --save",
        f"4. technique-targets {p['kind']}: add the new numbers to data/technique-research/targets.json with the round; "
        f"add the round to {p['creator']} in data/technique-research/coverage.json; kit.clear()",
    ]

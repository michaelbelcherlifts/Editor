"""A ranked list (listicle) planned as shots, timings and the graphic's params, in one command.

Why: listicles have the best breakout rate of any fitness format (Virlo, 6 Oct-16 Nov 2026: 40.2% of
listicle posts beat 2x the account's usual views, median 6.3x; Nippard's tier lists sit at a 3.6M
median), and Michael's loop rule says loop 1 closes within about 6 seconds and opens a second loop.
A countdown does both: the first reveal closes "what is on this list?" and opens "what is #1?".

`stylebrain listicle-plan "TITLE" "ITEM=NOTE" ...` takes the items ranked best first (#1 first) and
prints the shot list (one shot per item, revealed from the bottom of the list to #1), the length, the
on-screen text, and the params for the `countdown` template (or `pixel_tiers` with --tiers), so
`stylebrain render countdown --params @FILE` draws the graphic with every reveal on its shot.
"""

from __future__ import annotations

from .edl import EditError

LOOP1_MAX = 6.0      # Michael's rule (knowledge id loop1-closes-in-6s): the first loop closes by here
MAX_ITEMS = 10       # the countdown template's limit


def parse_items(raw: list[str]) -> list[dict]:
    items = []
    for r in raw:
        label, _, note = str(r).partition("=")
        if not label.strip():
            raise EditError(f"an item needs a label: {r!r}")
        items.append({"label": label.strip(), "note": note.strip()})
    if not 2 <= len(items) <= MAX_ITEMS:
        raise EditError(f"a listicle takes 2 to {MAX_ITEMS} items, best first")
    return items


def plan(title: str, items: list[dict], secs: float = 2.0, hook: float = 1.5, last: float = 1.5,
         tease: str = "WAIT FOR #1", tiers: str = "") -> dict:
    """items best first. Each item gets `secs` on screen, #1 gets `secs * last`; the hook card runs
    `hook` seconds before the first reveal. With `tiers` (such as "SABC") the items are spread over
    the tiers top to bottom and the params are for pixel_tiers instead of countdown."""
    if not title.strip():
        raise EditError("the listicle needs a title")
    if secs <= 0 or hook < 0 or last <= 0:
        raise EditError("secs and last must be above zero, hook zero or more")
    n = len(items)
    shots, picks, t = [], [], round(hook, 2)
    for i, item in enumerate(reversed(items)):
        rank = n - i
        dur = round(secs * (last if rank == 1 else 1.0), 2)
        shots.append({"rank": rank, "at": t, "secs": dur, "label": item["label"], "note": item["note"],
                      "text": f"#{rank} {item['label']}" + (f" ({item['note']})" if item["note"] else "")})
        picks.append({"at": t, "label": item["label"], **({"note": item["note"]} if item["note"] else {})})
        t = round(t + dur, 2)
    warnings = []
    if shots[0]["at"] > LOOP1_MAX:
        warnings.append(f"the first reveal lands at {shots[0]['at']} s: loop 1 should close by {LOOP1_MAX} s")
    if t > 30:
        warnings.append(f"{t} s is long for a {n}-item list: cut items or secs (most hits run 15-30 s)")
    if tiers:
        tiers = tiers.upper()
        per = max(1, -(-n // len(tiers)))
        rows = [[tiers[min(i // per, len(tiers) - 1)], it["label"]] for i, it in enumerate(items)]
        rows = list(reversed(rows))   # dropped in bottom-up, #1 last, same as the shots
        params = {"template": "pixel_tiers",
                  "params": {"title": title.upper(), "tiers": tiers, "picks": rows, "at": hook, "step": secs}}
    else:
        params = {"template": "countdown", "params": {"title": title.upper(), "tease": tease, "picks": picks}}
    return {"title": title, "length": t, "hook": hook, "shots": shots, "graphic": params, "warnings": warnings}


def text(p: dict) -> str:
    lines = [f"{p['title']}: {len(p['shots'])} items, {p['length']} s",
             f"  0.0 s   hook card: the title on frame 1 (loop 1: what is on the list?)"]
    for s in p["shots"]:
        tag = "  (loop 2 closes: #1)" if s["rank"] == 1 else ("  (loop 1 closes, loop 2 opens: what is #1?)"
                                                              if s is p["shots"][0] else "")
        lines.append(f"  {s['at']:>4} s  {s['secs']} s  {s['text']}{tag}")
    g = p["graphic"]
    lines.append(f"Graphic: `stylebrain render {g['template']} --params @FILE` with the JSON from --save.")
    lines += [f"WARNING: {w}" for w in p["warnings"]]
    return "\n".join(lines)

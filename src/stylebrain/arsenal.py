"""The arsenal: every effect, caption style, transition, cut and sound pairing the editor
can pull from, as data in `library/arsenal/*.json`.

Each entry has an id, a kind (text, caption, graphic, transition, cut, pairing), a style
("pixel" for the house look; none for the general set), the story beats it
serves (hook, stakes, setup, turn, payoff, value, list, number, joke, emotion, cta...),
an energy from 1 (quiet) to 5 (loud), the creators whose look it comes from, and the
sounds that go with it (`sfx`: tags with a time relative to the effect's start).
Visual entries name a template and its settings, so they render and place like a saved
effect (`effect-place ID`). Cut and pairing entries are recipes: `how` lists the
commands, with {at} and {end} for the times.

Pick by story first: find the beat, then the energy, then the look.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .edl import EditError

ROOT = Path("library/arsenal")
KINDS = ("text", "caption", "graphic", "transition", "cut", "pairing", "light", "look", "move", "vfx", "audio")
HOUSE_STYLE = "pixel"   # Michael's house look since 2026-11-28: the retro handheld RPG pixel style
NEEDED = ("id", "kind", "name", "beats", "energy", "about")

# Named looks (Michael, 29 Nov: each video gets its own palette, fonts and effects, so no two look
# alike). A video picks one look and takes its entries; an entry names its looks in "looks", and
# every pixel-style entry belongs to "pixel". Accents are suggestions: arsenal-tint gives the
# video's own colour.
LOOKS = {
    "pixel": {"about": "retro handheld RPG: pixel fonts, typing boxes, stepped pop-ups, battle transitions",
              "fonts": ["pixel", "press"], "accents": ["#3870b8", "#38a050", "#5848a0", "#e83828"]},
    "cinematic": {"about": "film-title calm: serif or tall type in warm off-white, slow fades, dips and light leaks",
                  "fonts": ["serif", "tall"], "accents": ["#f2e8d5", "#d9b26f", "#8fa9b8"]},
    "clean-teaching": {"about": "how-to clarity: Inter or Montserrat, soft sage or blue accents, checklists and boxed cues",
                       "fonts": ["clean", "heavy", "mono"], "accents": ["#9bd17a", "#7fb3ff", "#f4f4f4"]},
    "neon-night": {"about": "night gym energy: Anton with neon glow in cyan or magenta, glitch cuts",
                   "fonts": ["condensed", "tall"], "accents": ["#36c5d8", "#ff4fd8", "#b4ff5a"]},
    "editorial": {"about": "magazine minimal: spaced Bebas titles, black and white with one accent, hard cuts",
                  "fonts": ["tall", "condensed", "mono"], "accents": ["#ffffff", "#ff4d4d", "#ffd400"]},
    "field-report": {"about": "documentary/military: Anton and typed mono labels, olive and sand, day and time stamps, "
                              "objective/complete cards, shutter cuts (never real unit insignia or uniforms as graphics)",
                     "fonts": ["condensed", "mono"], "accents": ["#6f7d4a", "#d8c9a3", "#c9b37e"]},
}


def entry_looks(e: dict) -> list[str]:
    """The named looks an entry belongs to: its "looks", plus "pixel" for every pixel-style entry."""
    looks = list(e.get("looks", []))
    if e.get("style") == HOUSE_STYLE and "pixel" not in looks:
        looks.append("pixel")
    return looks


def looks_text(root: Path = ROOT) -> str:
    entries = load(root)
    lines = []
    for name, look in LOOKS.items():
        n = sum(1 for e in entries if name in entry_looks(e))
        lines.append(f"{name:<15} {n:>4} entries  fonts {', '.join(look['fonts'])}  accents "
                     f"{' '.join(look['accents'])}\n{'':<15} {look['about']}")
    return "\n".join(lines)


def load(root: Path = ROOT) -> list[dict]:
    entries, seen = [], set()
    for path in sorted(Path(root).glob("*.json")):
        for e in json.loads(path.read_text()):
            missing = [k for k in NEEDED if k not in e]
            if missing:
                raise EditError(f"{path.name}: entry {e.get('id', '?')} is missing {', '.join(missing)}")
            for i in [e["id"]] + [v["id"] for v in e.get("variants") or []]:
                if i in seen:
                    raise EditError(f"{path.name}: the id {i!r} is used twice")
                seen.add(i)
            entries.append({**e, "file": path.name})
    return entries


def aliases(root: Path = ROOT) -> dict[str, str]:
    """Old ids of entries merged into one effect (the same effect with other words) -> the id they live under
    now. Past videos' records and pairings that name an old id still find it."""
    return {v["id"]: e["id"] for e in load(root) for v in e.get("variants") or []}


def known_ids(root: Path = ROOT) -> set[str]:
    """Every id that resolves: the entries and their variants' old ids."""
    out = set()
    for e in load(root):
        out.add(e["id"])
        out.update(v["id"] for v in e.get("variants") or [])
    return out


def canonical(entry_id: str, root: Path = ROOT) -> str:
    """The id an entry lives under now (itself, or the effect a merged old id became part of)."""
    return aliases(root).get(entry_id, entry_id)


def variant(e: dict, v: dict) -> dict:
    """An entry as one of its examples: the same effect with that example's words and settings."""
    params = {k: x for k, x in (e.get("params") or {}).items() if k not in (v.get("unset") or [])}
    out = {**e, "id": v["id"], "name": v.get("name", e["name"]), "params": {**params, **v.get("params", {})},
           "variant_of": e["id"]}
    out.pop("variants", None)
    if v.get("about"):
        out["about"] = v["about"]
    if v.get("parody"):
        out["parody"] = True
    return out


# Settings that are the words, timing, place, size or colour of an effect, not the effect itself: two entries that
# differ only in these are one effect with different example text (Michael, 7 Dec 2026).
WORD_KEYS = {"text", "words", "lines", "title", "subtitle", "name", "label", "line", "prompt", "options", "items",
             "stats", "note", "reward", "speaker", "level", "hp_from", "hp_to", "max_hp", "exp", "start", "end",
             "value", "accent_words", "size", "y", "x", "duration", "cps", "drain_at", "drain", "moves", "pick_at",
             "columns", "scale", "color", "colour", "accent", "accent2", "palette", "max_words", "uppercase", "at",
             "scores", "new", "word", "count", "from", "to", "date", "day", "total", "tag", "caption", "question",
             "answer", "number", "numbers", "message", "body", "heading", "who", "what", "sub", "unit", "hold", "delay"}
WORD_KEYS_BY_TEMPLATE = {"pixel_emote": {"kind"}, "pixel_sprite": {"sprite"}}
TWIN_KINDS = ("text", "caption", "graphic", "transition")


def _effect_key(e: dict):
    t = e.get("template")
    if not t or e["kind"] not in TWIN_KINDS:
        return None
    free = WORD_KEYS | WORD_KEYS_BY_TEMPLATE.get(t, set())
    ident = {k: v for k, v in (e.get("params") or {}).items() if k not in free}
    return (e.get("file"), t, e["kind"], e.get("style"), json.dumps(ident, sort_keys=True))


def word_twins(root: Path = ROOT) -> list[list[str]]:
    """Groups of entries that are the same effect with other words (should be one entry with examples)."""
    groups: dict = {}
    for e in load(root):
        k = _effect_key(e)
        if k is not None:
            groups.setdefault(k, []).append(e["id"])
    return [g for g in groups.values() if len(g) > 1]


def merge_twins(root: Path = ROOT) -> dict:
    """Fold every group of word twins into its first plain (non-catchphrase) entry: the others become its
    `variants` (their own words and settings, their old ids), beats and creators are joined, and pairings that
    named an old id name the merged one. Returns {before, after, merged: {old: new}}."""
    root = Path(root)
    before = after = 0
    alias_of: dict[str, str] = {}
    files = sorted(root.glob("*.json"))
    for path in files:
        text = path.read_text()
        entries = json.loads(text)
        before += len(entries)
        groups: dict = {}
        for e in entries:
            k = _effect_key({**e, "file": path.name})
            groups.setdefault(k if k is not None else ("solo", e["id"]), []).append(e)
        out = []
        for g in groups.values():
            if len(g) == 1:
                out.append(g[0])
                continue
            canon = next((e for e in g if not e.get("parody")), g[0])
            c = dict(canon)
            variants = list(c.get("variants") or [])
            cp = canon.get("params") or {}
            for e in g:
                if e is canon:
                    continue
                ep = e.get("params") or {}
                v = {"id": e["id"], "name": e["name"], "params": {k: x for k, x in ep.items() if cp.get(k) != x}}
                drop = [k for k in cp if k not in ep]
                if drop:
                    v["unset"] = drop
                if e.get("parody"):
                    v["parody"] = True
                if e.get("about") and e["about"] != canon.get("about"):
                    v["about"] = e["about"]
                variants.append(v)
                variants.extend(e.get("variants") or [])
                alias_of[e["id"]] = canon["id"]
                for f in ("beats", "creators", "looks"):
                    if isinstance(e.get(f), list):
                        c[f] = list(dict.fromkeys((c.get(f) or []) + e[f]))
                c["energy"] = max(c.get("energy") or 0, e.get("energy") or 0)
            c["variants"] = variants
            about = re.sub(r" One effect, your words: .*?any old id still works\.", "", (c.get("about") or "").rstrip())
            note = (f" One effect, your words: {len(variants) + 1} examples kept as variants "
                    f"(arsenal-show {c['id']}); any old id still works.")
            c["about"] = (about[:-len("Offer it.")].rstrip() + note + " Offer it." if about.endswith("Offer it.")
                          else about + note)
            out.append(c)
        after += len(out)
        _save_entries(path, text, out)
    if alias_of:
        pat = re.compile(r"\b(" + "|".join(map(re.escape, sorted(alias_of, key=len, reverse=True))) + r")\b")
        for path in files:
            text = path.read_text()
            entries = json.loads(text)
            for e in entries:
                if e["kind"] == "pairing" and isinstance(e.get("how"), list):
                    e["how"] = [pat.sub(lambda m: alias_of[m.group(1)], h) for h in e["how"]]
            _save_entries(path, text, entries)
    return {"before": before, "after": after, "merged": alias_of}


def _save_entries(path: Path, text: str, entries: list) -> None:
    if json.loads(text) == entries:
        return
    lines = text.split("\n")
    indent = len(lines[1]) - len(lines[1].lstrip()) if len(lines) > 1 and lines[1].strip() else 2
    path.write_text(json.dumps(entries, indent=indent, ensure_ascii=False) + ("\n" if text.endswith("\n") else ""))


def get(entry_id: str, root: Path = ROOT) -> dict:
    """An entry by id; an old id of a merged entry gives the effect with that example's words."""
    for e in load(root):
        if e["id"] == entry_id:
            return e
        for v in e.get("variants") or []:
            if v["id"] == entry_id:
                return variant(e, v)
    raise EditError(f"nothing in the arsenal called {entry_id!r}; try `stylebrain arsenal --find WORD`")


def search(kind: str | None = None, beat: str | None = None, energy: str | None = None,
           creator: str | None = None, find: str | None = None, style: str | None = None,
           parody: bool = False, root: Path = ROOT, look: str | None = None) -> list[dict]:
    """Filter the arsenal. energy is one number or a range such as 3-5. style "pixel" is the
    house look; "any" or None gives everything. House-style entries come first.
    Parody entries (game-script catchphrases) are left out unless parody=True: Michael wants
    the games' look, not their lines, so those are opt-in and used rarely."""
    lo, hi = 1, 5
    if look and look not in LOOKS:
        raise EditError(f"look is one of {', '.join(LOOKS)}")
    if energy:
        try:
            parts = [int(p) for p in str(energy).split("-")]
        except ValueError:
            raise EditError("energy is a number from 1 to 5, or a range such as 3-5") from None
        lo, hi = parts[0], parts[-1]
    out = []
    for e in load(root):
        if kind and e["kind"] != kind:
            continue
        if beat and beat.lower() not in [b.lower() for b in e["beats"]]:
            continue
        if not lo <= int(e["energy"]) <= hi:
            continue
        if creator and creator.lower() not in [c.lower() for c in e.get("creators", [])]:
            continue
        if find and find.lower() not in json.dumps(e).lower():
            continue
        if e.get("parody") and not parody:
            continue
        if style and style != "any" and (e.get("style") or "general") != style:
            continue
        if look and look not in entry_looks(e):
            continue
        out.append(e)
    return out


def as_recipe(entry: dict) -> dict:
    """A visual arsenal entry in the saved-effect shape, so effect-render and effect-place take it."""
    if "template" not in entry:
        raise EditError(f"{entry['id']} is a recipe, not a graphic: {' / '.join(entry.get('how', []))}")
    return {"name": entry["id"], "template": entry["template"], "params": entry.get("params", {}),
            "about": entry["about"], "reference": entry.get("source", ""),
            "peak": float(entry.get("cut_at", entry.get("peak", 0.0)))}


def describe(e: dict) -> str:
    sounds = ", ".join(f"{s['tag']} at {s['at']:+g}s" for s in e.get("sfx", [])) or "none"
    lines = [f"{e['id']} ({e['kind']}): {e['name']}", f"  {e['about']}",
             f"  beats: {', '.join(e['beats'])}; energy {e['energy']}/5"
             + (f"; from {', '.join(e['creators'])}" if e.get("creators") else ""),
             f"  sounds: {sounds}"]
    if "template" in e:
        lines.append(f"  template {e['template']} {json.dumps(e.get('params', {}))[:200]}")
        words = [k for k in ("text", "word", "words", "line", "name", "title", "prompt", "items", "options")
                 if k in (e.get("params") or {})]
        if words:
            lines.append(f"  your words: --set {words[0]}=\"...\" (any template setting can be changed with --set)")
        lines.append(f"  place: stylebrain effect-place {e['id']} --at TIME"
                     + (" --hit (its covered frame lands on TIME: the cut or the music hit)"
                        if e["kind"] == "transition" else
                        " --hit (its peak lands on TIME: the lockout or the hit)" if e.get("cut_at") else ""))
    for step in e.get("how", []):
        lines.append(f"  how: {step}")
    if e.get("variants"):
        lines.append(f"  examples ({len(e['variants'])} more, each also placeable by its id):")
        for v in e["variants"]:
            p = v.get("params", {})
            sample = next((str(p[k]) for k in ("text", "word", "line", "name", "prompt", "title") if k in p), "")
            extra = ", ".join(f"{k}={p[k]}" for k in p if k not in ("text", "word", "line", "name", "prompt", "title", "words"))
            lines.append(f"    {v['id']}: {sample[:60]}" + (f" ({extra[:60]})" if extra else "")
                         + ("  [game catchphrase, opt-in]" if v.get("parody") else ""))
    if e.get("variant_of"):
        lines.append(f"  an example of {e['variant_of']}: the same effect, these words")
    mates = goes_with(e.get("variant_of") or e["id"])
    if mates:
        lines.append("  goes with: " + "; ".join(f"{', '.join(m['with']) or 'alone'} (in {m['pairing']})"
                                                 for m in mates))
    return "\n".join(lines)


_PLACED = re.compile(r"effect-place\s+([\w-]+)")


def goes_with(entry_id: str, root: Path = ROOT) -> list[dict]:
    """The pairings an entry is part of and the other entries placed with it there: a second index
    alongside beats and energy, so picking one effect brings up what it is used with."""
    out = []
    entry_id = canonical(entry_id, root)
    for e in load(root):
        if e["kind"] != "pairing" or e.get("parody"):
            continue
        placed = _PLACED.findall(" ".join(e.get("how", [])))
        if entry_id in placed:
            out.append({"pairing": e["id"], "with": [i for i in dict.fromkeys(placed) if i != entry_id]})
    return out


def sound_steps(e: dict, at: float) -> list[str]:
    """The sfx-place commands that pair with an entry placed at `at` seconds."""
    return [f"stylebrain sfx-place {s['tag']} --at {max(at + float(s['at']), 0):.2f}" for s in e.get("sfx", [])]


def _label_font() -> str:
    """The embedded Inter, written for an ffmpeg filter: ffmpeg builds without a fontconfig setup (the
    Windows gyan builds) crash on drawtext unless they are handed a font file."""
    path = (Path(__file__).parent / "fonts" / "Inter.ttf").resolve().as_posix()
    return path.replace(":", "\\:").replace("'", "")


def sheet(entries: list[dict], out: str | Path, width: int = 540, height: int = 960, columns: int = 5,
          backdrop: str = "0x2a2f36", scratch: str | Path = ".stylebrain/arsenal") -> Path:
    """A contact sheet: each visual entry rendered on a plain backdrop, the frame where it is fullest."""
    from .media import run
    from .templates import build
    from .render import render_html

    scratch = Path(scratch)
    scratch.mkdir(parents=True, exist_ok=True)
    tiles = []
    for e in entries:
        if "template" not in e:
            continue
        params = {**e.get("params", {})}
        if e["template"] != "html":
            params.update(width=width, height=height)
        html, duration = build(e["template"], params)
        when = duration * (0.3 if e["kind"] == "transition" else 0.62)
        mov = render_html(html, scratch / f"{e['id']}.mov", min(duration, when + 0.05), fps=20,
                          width=width, height=height)
        png = scratch / f"{e['id']}.png"
        label = e["id"].replace(":", " ")
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
             f"gradients=s={width}x{height}:c0={backdrop}:c1=0x15181c:x0=0:y0=0:x1={width}:y1={height}:d=1",
             "-sseof", "-0.05", "-i", mov.path, "-filter_complex",
             f"[0:v][1:v]overlay=format=auto,drawbox=x=0:y=ih-40:w=iw:h=40:color=black@0.6:t=fill,"
             f"drawtext=fontfile='{_label_font()}':text='{label}':x=12:y=h-31:fontsize=22:fontcolor=white",
             "-frames:v", "1", str(png)])
        tiles.append(png)
    if not tiles:
        raise EditError("no graphics among those entries to put on a sheet")
    while len(tiles) % columns:
        tiles.append(tiles[-1].with_name("_blank.png"))
        if not tiles[-1].exists():
            run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=0x101214:s={width}x{height}",
                 "-frames:v", "1", str(tiles[-1])])
    rows = len(tiles) // columns
    inputs = [x for t in tiles for x in ("-i", str(t))]
    layout = "|".join(f"{c * width}_{r * height}" for r in range(rows) for c in range(columns))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    scale = min(1.0, 3000 / (columns * width))
    run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex",
         f"xstack=inputs={len(tiles)}:layout={layout},scale=iw*{scale:.3f}:-2", "-frames:v", "1", str(out)])
    return out



# Story beats (story.BEATS and the arsenal's own words) to the arsenal beats that serve them,
# and the energy band each wants.
BEAT_PICKS = {
    "hook": (("hook",), "3-5"),
    "setup": (("setup", "chapter", "title"), "1-3"),
    "stakes": (("stakes", "number"), "2-4"),
    "escalation": (("stakes", "turn", "lift"), "3-5"),
    "turn": (("turn", "joke"), "3-5"),
    "low point": (("emotion", "turn"), "1-3"),
    "value": (("value", "list"), "1-3"),
    "lift": (("lift", "number"), "3-5"),
    "joke": (("joke",), "2-5"),
    "payoff": (("payoff", "number"), "4-5"),
    "next loop": (("cta", "loop"), "1-3"),
    "cta": (("cta",), "1-3"),
}


def plan(beats: list[dict], duration: float | None = None, style: str = "any", per: int = 3,
         transition_gap: float = 8.0, root: Path = ROOT, look: str | None = None) -> list[dict]:
    """Options from the arsenal for each story beat of an edit: beats are [{"label", "start"}] as
    `stylebrain beats` takes them (each runs to the next one's start). For each beat, up to `per`
    entries that serve it (an entry named for the beat, such as a hook box on the hook, leads; with
    style "any" the options alternate between looks, since each video gets its own look and pixel
    is one option among many, Michael 29 Nov), with no entry offered twice across the video, and a transition offered on
    a beat change at most once every `transition_gap` seconds (measured reels change scene on a
    chapter, not on every line). Nothing is placed: these are options for
    Michael (creative choices are his). Parody entries are never offered."""
    if not beats:
        raise EditError("give the beats, e.g. [{\"label\": \"hook\", \"start\": 0}, ...]")
    ordered = sorted(beats, key=lambda b: float(b["start"]))
    for b in ordered:
        if b.get("label") not in BEAT_PICKS:
            raise EditError(f"unknown beat {b.get('label')!r}; use {', '.join(BEAT_PICKS)}")
    end = float(duration) if duration is not None else float(ordered[-1]["start"]) + 5
    used, out, last_tr = set(), [], 0.0
    for i, b in enumerate(ordered):
        start = float(b["start"])
        stop = float(ordered[i + 1]["start"]) if i + 1 < len(ordered) else end
        wanted, energy = BEAT_PICKS[b["label"]]
        options = []
        for want in wanted:
            for e in search(beat=want, energy=energy, style=style, root=root, look=look):
                if e["id"] in used or e["kind"] == "transition" or any(o["id"] == e["id"] for o in options):
                    continue
                options.append(e)
        key = b["label"].split()[0]
        options = _mix_styles(sorted(options, key=lambda o: key not in o["id"]))[:per]
        used.update(o["id"] for o in options)
        row = {"label": b["label"], "start": start, "end": stop,
               "options": [{"id": o["id"], "kind": o["kind"], "name": o["name"],
                            "place": _place_step(o, start, stop)} for o in options]}
        if i > 0 and b["label"] != ordered[i - 1]["label"] and start - last_tr >= transition_gap:
            tr = [e for e in search(kind="transition", style=style, root=root, look=look) if e["id"] not in used]
            if tr:
                used.add(tr[0]["id"])
                last_tr = start
                row["transition"] = {"id": tr[0]["id"], "name": tr[0]["name"],
                                     "place": f"stylebrain effect-place {tr[0]['id']} --at {start:.2f} --hit"}
        out.append(row)
    return out


def _mix_styles(options: list[dict]) -> list[dict]:
    """Round-robin across looks (pixel, general, ...) keeping each look's own order."""
    groups: dict[str, list[dict]] = {}
    for o in options:
        groups.setdefault(o.get("style") or "general", []).append(o)
    out, queues = [], list(groups.values())
    while any(queues):
        for q in queues:
            if q:
                out.append(q.pop(0))
    return out


def _place_step(e: dict, start: float, end: float) -> str:
    if "template" in e:
        # A graphic at 0:00 has to be up on frame 1 (see frame1), so skip its entrance there.
        first = " --frame1" if start <= 0 and e["kind"] not in ("caption", "transition", "cut") else ""
        return f"stylebrain effect-place {e['id']} --at {start:.2f}{first}"
    return " / ".join(h.replace("{at}", f"{start:.2f}").replace("{end}", f"{end:.2f}") for h in e.get("how", []))


def plan_text(rows: list[dict]) -> str:
    lines = ["Options from the arsenal for each beat (nothing placed; pick what fits):"]
    for r in rows:
        lines.append(f"{r['start']:6.2f}s to {r['end']:.2f}s  {r['label']}")
        if r.get("transition"):
            t = r["transition"]
            lines.append(f"    into it: {t['id']} ({t['name']}): {t['place']}")
        for o in r["options"] or []:
            lines.append(f"    {o['id']} ({o['kind']}): {o['name']}\n        {o['place']}")
        if not r["options"]:
            lines.append("    nothing in the arsenal for this beat yet")
    return "\n".join(lines)


_BOX_JS = """() => {
  // The box around what is actually drawn: text by its glyphs (not its full-width line box),
  // boxes, bars and sprites by their own boxes.
  const W = window.innerWidth, H = window.innerHeight;
  let x0 = W, y0 = H, x1 = 0, y1 = 0;
  const seen = el => { for (let e = el; e && e.id !== 'stage'; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.display === 'none' || cs.visibility !== 'visible' || +cs.opacity < 0.05) return false; }
    return true; };
  const add = r => { const a = Math.max(r.left, 0), b = Math.max(r.top, 0), c = Math.min(r.right, W), d = Math.min(r.bottom, H);
    if (r.width < 1 || r.height < 1 || c <= a || d <= b) return;
    x0 = Math.min(x0, a); y0 = Math.min(y0, b); x1 = Math.max(x1, c); y1 = Math.max(y1, d); };
  for (const el of document.querySelectorAll('#stage *')) {
    if (!seen(el)) continue;
    const cs = getComputedStyle(el), tag = el.tagName.toLowerCase();
    const painted = tag === 'svg' || tag === 'img' || cs.backgroundColor !== 'rgba(0, 0, 0, 0)' ||
      cs.backgroundImage !== 'none' || parseFloat(cs.borderTopWidth) > 0 || cs.boxShadow !== 'none';
    if (painted && !el.closest('svg') ) add(el.getBoundingClientRect());
  }
  const walk = document.createTreeWalker(document.getElementById('stage'), NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    if (!n.textContent.trim() || !seen(n.parentElement) || n.parentElement.closest('style,script')) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    for (const q of r.getClientRects()) add(q);
  }
  return x1 > x0 ? [x0 / W, y0 / H, x1 / W, y1 / H] : null;
}"""


def check(entries: list[dict] | None = None, width: int = 540, height: int = 960, platform: str = "all",
          samples: tuple[float, ...] = (0.3, 0.6, 0.85)) -> list[dict]:
    """Every visual entry drawn on a vertical frame at a few moments, and where its pixels land
    against the apps' covered areas (placement.zones): a box per entry, and a problem for each one
    that runs under a button, a name line or a top bar on any app. Full-frame entries
    (transitions, weather) are skipped. One browser for the lot, so it takes a minute, not ten."""
    from .placement import _overlap, _platform_of, zones
    from .render import _SEEK, _browser
    from .templates import build
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise EditError("checking needs playwright; run `uv sync --all-extras`") from None
    full = ("pixel_weather", "pixel_flash", "wipe", "pixel_transition", "letterbox", "map_route")   # cover the frame on purpose
    entries = [e for e in (entries if entries is not None else load())
               if "template" in e and e["kind"] != "transition" and e["template"] not in full]
    hard = [z for z in zones(platform) if z.hard]
    out = []
    with sync_playwright() as p:
        browser = _browser(p)
        page = browser.new_page(viewport={"width": width, "height": height})
        for e in entries:
            params = {**e.get("params", {})}
            if e["template"] != "html":
                params.update(width=width, height=height)
            html, duration = build(e["template"], params)
            page.set_content(html, wait_until="load")
            page.evaluate("document.fonts.ready")
            boxes = []
            for f in samples:
                page.evaluate(_SEEK, f * duration * 1000.0)
                b = page.evaluate(_BOX_JS)
                if b:
                    boxes.append(b)
            row = {"id": e["id"], "box": None, "problems": []}
            if boxes:
                box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
                row["box"] = tuple(round(v, 3) for v in box)
                if (box[2] - box[0]) * (box[3] - box[1]) <= 0.85:
                    for z in hard:
                        if _overlap(box, z.box) > 0.08:
                            row["problems"].append(f"runs under {z.name} on {_platform_of(z)}")
            out.append(row)
        browser.close()
    return out


def _try_steps(entry: dict) -> list[tuple[str, bool, bool]]:
    """What an entry puts on screen, as (effect id, --hit, at the end): itself, or for a pairing
    each `effect-place` in its recipe."""
    import re
    if entry["kind"] != "pairing":
        return [(entry["id"], entry["kind"] in ("transition", "cut") and "cut_at" in entry, False)]
    steps = []
    for line in entry.get("how", []):
        for m in re.finditer(r"effect-place ([a-z0-9]+-[\w-]+)([^,;(]*)", line):
            rest = m.group(2)
            steps.append((m.group(1), "--hit" in rest, "{end}" in rest))
    return steps


def try_on(name: str, clip: str | Path, at: float, out: str | Path, before: float = 2.0, after: float = 3.0,
           hold: float = 1.5, root: Path = ROOT) -> tuple[Path, list[str]]:
    """See an arsenal entry (or every effect in a pairing) on real footage without touching the edit:
    a short MP4 of `clip` around `at` (seconds) with the effects laid over, placed as `effect-place`
    would (`--hit` lines its peak up on `at`; `{end}` is `hold` seconds later). Sounds are left out.
    Returns the file and one line per effect placed."""
    from .effects import render_effect
    from .media import has_audio, info, run
    entry = get(name, root)
    steps = _try_steps(entry)
    if not steps:
        raise EditError(f"{name} places no graphics to try on")
    v = info(str(clip))
    t0 = max(0.0, at - before)
    t1 = min(v.duration, at + after + (hold if any(s[2] for s in steps) else 0))
    if at < 0 or at > v.duration:
        raise EditError(f"--at {at} is outside the clip (0 to {v.duration:.1f} s)")
    inputs, chains, notes, last = [], [], [], "0:v"
    for k, (eid, hit, end) in enumerate(steps):
        r = render_effect(eid, None, None, v.fps, v.width, v.height)
        peak = float(get(eid, root).get("cut_at", 0.0)) if hit else 0.0
        start = (at + (hold if end else 0.0)) - peak * r.frames / v.fps
        inputs += ["-i", r.path]
        chains.append(f"[{k + 1}:v]setpts=PTS-STARTPTS+{max(start - t0, 0):.4f}/TB[e{k}];"
                      f"[{last}][e{k}]overlay=eof_action=pass:format=auto[o{k}]")
        last = f"o{k}"
        notes.append(f"{eid} from {start:.2f} s" + (" (peak on the hit)" if hit else ""))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    audio = ["-map", "0:a?", "-c:a", "aac"] if has_audio(str(clip)) else []
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.3f}", "-t", f"{t1 - t0:.3f}", "-i", str(clip), *inputs,
         "-filter_complex", ";".join(chains), "-map", f"[{last}]", *audio, "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-crf", "20", "-t", f"{t1 - t0:.3f}", str(out)])
    return out, notes


def settle_time(template: str, params: dict, width: int = 540, height: int = 960, step: float = 0.05,
                limit: float = 2.5, share: float = 0.9) -> float:
    """When a graphic has finished coming in: the first moment its drawn area reaches `share` of
    the most it reaches in the first `limit` seconds. A hook that has to be on frame 1 is rendered
    from here (`effect-place --frame1`), so the first frame already carries the words."""
    from .render import _SEEK, _browser
    from .templates import build
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise EditError("measuring needs playwright; run `uv sync --all-extras`") from None
    params = {**params}
    if template != "html":
        params.update(width=width, height=height)
    html, duration = build(template, params)
    areas = []
    with sync_playwright() as p:
        browser = _browser(p)
        page = browser.new_page(viewport={"width": width, "height": height})
        page.set_content(html, wait_until="load")
        page.evaluate("document.fonts.ready")
        t = 0.0
        while t <= min(limit, duration) + 1e-9:
            page.evaluate(_SEEK, t * 1000.0)
            b = page.evaluate(_BOX_JS)
            areas.append((t, (b[2] - b[0]) * (b[3] - b[1]) if b else 0.0))
            t = round(t + step, 4)
        browser.close()
    top = max(a for _t, a in areas)
    if top <= 0:
        return 0.0
    return next(t for t, a in areas if a >= share * top)


def frame1(entries: list[dict] | None = None, width: int = 540, height: int = 960) -> list[dict]:
    """Hook entries and whether they show anything on frame 1 as they stand. In the creator study,
    text on frame 1 went with the better half of a creator's clips (data/creator-study/hits_vs_flops.md),
    so a hook that only arrives after its entrance loses the first frame. Captions are left out:
    they follow his words."""
    entries = entries if entries is not None else [e for e in search(beat="hook", style=None)
                                                     if "template" in e and e["kind"] not in ("transition", "cut", "caption")]
    rows = check(entries, width, height, samples=(0.0,))
    out = []
    for e, r in zip(entries, rows):
        row = {"id": e["id"], "on_frame_1": r["box"] is not None, "settle": None}
        if r["box"] is None:
            row["settle"] = settle_time(e["template"], e.get("params", {}), width, height)
        out.append(row)
    return out


def gaps(style: str = "pixel", root: Path = ROOT) -> list[dict]:
    """Where the arsenal is thin: for each story beat (BEAT_PICKS), how many entries of each kind
    serve it in this style and energy band. The next rounds of the library fill the smallest."""
    entries = [e for e in load(root) if not e.get("parody") and (style in (None, "any") or
               (e.get("style") or "general") == style)]
    rows = []
    for beat, (serves, band) in BEAT_PICKS.items():
        lo, hi = (int(x) for x in band.split("-"))
        fit = [e for e in entries if lo <= int(e["energy"]) <= hi and
               {b.lower() for b in e["beats"]} & set(serves)]
        kinds = {k: sum(1 for e in fit if e["kind"] == k) for k in KINDS}
        rows.append({"beat": beat, "total": len(fit), **kinds})
    return sorted(rows, key=lambda r: r["total"])


def gaps_text(rows: list[dict]) -> str:
    head = f"{'beat':<11}{'total':>6}" + "".join(f"{k[:6]:>8}" for k in KINDS)
    lines = [head] + [f"{r['beat']:<11}{r['total']:>6}" + "".join(f"{r[k]:>8}" for k in KINDS) for r in rows]
    return "\n".join(lines)


def pick_accent(colours: list[dict]) -> str:
    """The colour from a frame's palette (ref-palette rows: hex, share) that can carry an accent: the
    most saturated one that is neither near-black nor near-white, weighted a little by how much of the
    frame it covers. Falls back to a muted steel blue if the frame is all greys."""
    import colorsys
    best, score = None, 0.0
    for c in colours:
        r, g, b = (int(c["hex"][i:i + 2], 16) / 255 for i in (1, 3, 5))
        h, light, sat = colorsys.rgb_to_hls(r, g, b)
        if not 0.18 <= light <= 0.85 or sat < 0.18:
            continue
        s = sat * (0.6 + 0.4 * min(1.0, c.get("share", 0) * 5))
        if s > score:
            best, score = c["hex"], s
    return (best or "#5a7a9a").lower()


def tint(entry_id: str, colours: list[dict], dark: bool = False, root: Path = ROOT) -> dict:
    """The settings that give an entry a video's own colours: `palette` for the box templates, `accent`
    for text and captions. colours are ref-palette rows. Returns {} for entries with no colour setting."""
    import inspect
    from .templates import TEMPLATES
    entry = get(entry_id, root)
    fn = TEMPLATES.get(entry.get("template") or "")
    if fn is None:
        return {}
    accent = pick_accent(colours)
    names = inspect.signature(fn).parameters
    if "palette" in names:
        return {"palette": accent + ("/dark" if dark else "")}
    if "accent" in names:
        return {"accent": accent}
    return {}

"""The knowledge base: everything Michael has told the editor, as data scripts read.

His rules, preferences and findings used to live in chat and in Claude's notes. Here each
one is a *directive*: an id, the day he said it, his words, the rule in one line, where it
applies, and how the software holds it (code, a check, a setting, data, a document, or
nothing yet). Three things read the file:

- `brief` gives the rules that apply to a job (an edit, a script, the calendar), so they are
  printed by a command instead of recalled from memory.
- `check_text` tests a hook line, a script, a caption or an idea against the rules that can be
  tested by machine (a name that must never be on screen, a line that has him struggle at a run).
- `verify` proves, in the test suite, that every rule said to be held by code really is: the
  constant has the value, the command exists. A rule nobody enforces shows up in `gaps`.

Public rules are in `library/knowledge/directives.json`, committed. Anything private (his
insights numbers, plans he has not made public) goes in `library/knowledge/private/*.json`,
which is not committed; both are read as one list.
"""

from __future__ import annotations

import importlib
import json
import re
from datetime import date
from pathlib import Path

from .edl import EditError

ROOT = Path(__file__).resolve().parents[2] / "library" / "knowledge"
FILE = "directives.json"
PRIVATE = "private"

WHO = ("michael", "finding", "research", "house")   # who it comes from: his words, his data, a study, a build default
SCOPES = ("dashboard", "process", "story", "hook", "edit", "text", "look", "grade", "sound", "music", "photo", "ps2", "brand",
          "calendar", "distribution", "trials", "remix", "templates", "model", "footage", "longform", "voice")
STATES = {"built": "held by code, a check or a setting, and proven by `know-verify`",
          "partial": "partly held; the gap line says what is missing",
          "recorded": "written down as data or a document; nothing stops it being broken",
          "gap": "nothing in the software holds it yet",
          "backlog": "asked for, not started"}
STATUSES = ("active", "superseded", "rejected")
CONTEXTS = ("on_screen", "script", "caption", "idea")
HOW = ("code", "check", "setting", "data", "doc", "skill")


def _read(path: Path) -> list[dict]:
    data = json.loads(path.read_text())
    return list(data.get("directives", data) if isinstance(data, dict) else data)


def load(root: str | Path | None = None, private: bool = True) -> list[dict]:
    """Every directive, public first, then the private ones when the folder is there."""
    root = Path(root) if root else ROOT
    out: list[dict] = []
    if (root / FILE).exists():
        out += _read(root / FILE)
    if private and (root / PRIVATE).is_dir():
        for p in sorted((root / PRIVATE).glob("*.json")):
            out += [{**d, "private": True} for d in _read(p) if isinstance(d, dict) and "rule" in d]
    return out


def get(did: str, root: str | Path | None = None) -> dict:
    for d in load(root):
        if d["id"] == did:
            return d
    raise EditError(f"no directive named {did!r}; `stylebrain know` lists them")


def param(did: str, key: str, default=None, root: str | Path | None = None):
    """A number or list a script needs from one rule, so the value has one home."""
    try:
        return get(did, root).get("params", {}).get(key, default)
    except EditError:
        return default


def problems(directives: list[dict]) -> list[str]:
    """What is wrong with the file itself: missing fields, unknown words, repeated ids."""
    out, seen = [], set()
    for d in directives:
        did = d.get("id", "?")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(did)):
            out.append(f"{did}: ids are lower-case words joined by hyphens")
        if did in seen:
            out.append(f"{did}: used twice")
        seen.add(did)
        for key in ("said", "who", "rule", "scope", "state"):
            if not d.get(key):
                out.append(f"{did}: no {key}")
        if d.get("said"):
            try:
                date.fromisoformat(d["said"])
            except ValueError:
                out.append(f"{did}: said is a date like 2026-11-29")
        if d.get("who") and d["who"] not in WHO:
            out.append(f"{did}: who is one of {', '.join(WHO)}")
        out += [f"{did}: unknown scope {s!r}" for s in d.get("scope", []) if s not in SCOPES]
        if d.get("state") and d["state"] not in STATES:
            out.append(f"{did}: state is one of {', '.join(STATES)}")
        if d.get("status", "active") not in STATUSES:
            out.append(f"{did}: status is one of {', '.join(STATUSES)}")
        for h in d.get("held", []):
            if h.split(":", 1)[0] not in HOW:
                out.append(f"{did}: held entries start with one of {', '.join(HOW)} (got {h!r})")
        if d.get("state") == "built" and not d.get("verify"):
            out.append(f"{did}: built needs a verify entry, so the claim is tested")
        if d.get("state") in ("partial", "gap", "backlog") and not d.get("gap"):
            out.append(f"{did}: say what is missing in gap")
        for c in d.get("check", {}).get("contexts", []):
            if c not in CONTEXTS:
                out.append(f"{did}: unknown check context {c!r}")
    return out


def select(directives: list[dict] | None = None, scope: str | None = None, state: str | None = None,
           who: str | None = None, intent: str | None = None, everything: bool = False) -> list[dict]:
    """The rules for one job. Superseded and rejected ones are left out unless asked for."""
    out = []
    for d in load() if directives is None else directives:
        if not everything and d.get("status", "active") != "active":
            continue
        if scope and scope not in d.get("scope", []):
            continue
        if state and d.get("state") != state:
            continue
        if who and d.get("who") != who:
            continue
        if intent and d.get("intents") and intent not in d["intents"]:
            continue
        out.append(d)
    return out


def brief(scope: str | None = None, intent: str | None = None, directives: list[dict] | None = None,
          quotes: bool = False) -> str:
    """The rules that apply, one line each, newest first: what a job reads before it starts."""
    rows = sorted(select(directives, scope=scope, intent=intent), key=lambda d: d["said"], reverse=True)
    if not rows:
        return "No rules recorded for that."
    lines = []
    for d in rows:
        mark = {"built": " ", "partial": "~", "recorded": "-", "gap": "!", "backlog": "!"}[d["state"]]
        lines.append(f"{mark} {d['id']:<28} {d['rule']}  ({d['said']})")
        if quotes and d.get("quote"):
            lines.append(f"    \"{d['quote']}\"")
    lines.append("Marks: blank = the software holds it, ~ partly, - written down only, ! not held yet.")
    return "\n".join(lines)


def gaps(directives: list[dict] | None = None) -> list[dict]:
    """Rules the software does not fully hold, the ones nothing holds first."""
    order = {"gap": 0, "backlog": 1, "partial": 2, "recorded": 3}
    rows = [d for d in select(directives) if d["state"] in order]
    return sorted(rows, key=lambda d: (order[d["state"]], d["said"]))


def summary(directives: list[dict] | None = None) -> dict:
    rows = select(directives)
    return {s: sum(1 for d in rows if d["state"] == s) for s in STATES} | {"total": len(rows)}


# Checks on words ---------------------------------------------------------------------------

def check_text(text: str, context: str = "script", directives: list[dict] | None = None,
               flags: set[str] | None = None) -> list[dict]:
    """Rule breaks in a piece of writing: [{"id", "rule", "found"}].

    A directive's `check` holds what to look for: `terms` (whole words or phrases), `patterns`
    (regular expressions), `together` (pairs that break the rule only on the same line) and
    `unless` (a flag that switches the check off, such as "parody" or "ad").
    """
    if context not in CONTEXTS:
        raise EditError(f"context is one of {', '.join(CONTEXTS)}")
    out, flags = [], set(flags or ())
    lines = [ln for ln in text.splitlines() if ln.strip()] or [text]
    for d in select(directives):
        c = d.get("check")
        if not c or context not in c.get("contexts", CONTEXTS) or (c.get("unless") and c["unless"] in flags):
            continue
        found = []
        for term in c.get("terms", []):
            if re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text, re.IGNORECASE):
                found.append(term)
        for pat in c.get("patterns", []):
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                found.append(m.group(0).strip())
        for a, b in c.get("together", []):
            for ln in lines:
                if re.search(a, ln, re.IGNORECASE) and re.search(b, ln, re.IGNORECASE):
                    found.append(ln.strip()[:80])
                    break
        if found:
            out.append({"id": d["id"], "rule": d["rule"], "found": found})
    return out


def recipe_texts(recipe: dict) -> list[tuple[str, str]]:
    """The words in a recipe that a viewer would read or hear: [(context, text)]."""
    out = []
    hook = recipe.get("hook") or {}
    if isinstance(hook, dict):
        out += [("on_screen", str(hook[k])) for k in ("line", "text") if hook.get(k)]
        out += [("script", str(hook["spoken"]))] if hook.get("spoken") else []
    elif hook:
        out.append(("on_screen", str(hook)))
    for e in recipe.get("effects") or []:
        if isinstance(e, dict):
            vals = [e.get("text"), *(e.get("set", {}) or {}).values()] if isinstance(e.get("set", {}), dict) else [e.get("text")]
            out += [("on_screen", str(v)) for v in vals if isinstance(v, str) and " " in v]
    post = recipe.get("post") or {}
    if isinstance(post, dict):
        out += [("caption", str(v)) for v in post.values() if isinstance(v, str)]
    return out


def check_recipe(recipe: dict, directives: list[dict] | None = None) -> list[dict]:
    flags = {f for f in ("parody", "ad") if recipe.get(f)}
    out = []
    for context, text in recipe_texts(recipe):
        out += [{**b, "context": context} for b in check_text(text, context, directives, flags)]
    return out


def format_breaks(breaks: list[dict]) -> str:
    if not breaks:
        return "No rule broken."
    return "\n".join(f"  {b['id']}: {b['rule']} (found: {', '.join(b['found'])})" for b in breaks)


# Proof that code holds what the file says it holds -----------------------------------------

def _attr(spec: str):
    module, _, path = spec.partition(":")
    obj = importlib.import_module(module)
    for part in path.split("."):
        obj = obj[part] if isinstance(obj, dict) else obj[int(part)] if isinstance(obj, (list, tuple)) else getattr(obj, part)
    return obj


def verify_one(d: dict, repo: Path | None = None) -> list[str]:
    """What fails for one directive (an empty list when its claims hold)."""
    repo = repo or ROOT.parents[1]
    out = []
    for v in d.get("verify", []):
        try:
            if "attr" in v:
                got = _attr(v["attr"])
                if "equals" in v and got != v["equals"]:
                    out.append(f"{v['attr']} is {got!r}, the rule says {v['equals']!r}")
                if "contains" in v and v["contains"] not in got:
                    out.append(f"{v['attr']} lacks {v['contains']!r}")
                if "lacks" in v and v["lacks"] in got:
                    out.append(f"{v['attr']} still has {v['lacks']!r}")
                if "at_most" in v and not got <= v["at_most"]:
                    out.append(f"{v['attr']} is {got!r}, over {v['at_most']!r}")
                if "at_least" in v and not got >= v["at_least"]:
                    out.append(f"{v['attr']} is {got!r}, under {v['at_least']!r}")
            elif "command" in v:
                if not re.search(rf'add\("{re.escape(v["command"])}"', (repo / "src/stylebrain/cli.py").read_text()):
                    out.append(f"no command named {v['command']}")
            elif "file" in v:
                if not (repo / v["file"]).exists():
                    out.append(f"{v['file']} is missing")
            else:
                out.append(f"verify entry not understood: {v}")
        except Exception as e:  # a moved module or renamed constant is exactly what this is for
            out.append(f"{v}: {type(e).__name__}: {e}")
    return out


def verify(directives: list[dict] | None = None) -> dict[str, list[str]]:
    """Every directive whose proof fails: {id: [what failed]}."""
    out = {}
    for d in select(directives):
        bad = verify_one(d)
        if bad:
            out[d["id"]] = bad
    return out


# Writing a new one down ---------------------------------------------------------------------

def slug(text: str) -> str:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return "-".join(words[:5]) or "rule"


def add(rule: str, *, quote: str = "", scope: list[str] | None = None, who: str = "michael", said: str | None = None,
        did: str | None = None, state: str = "gap", gap: str = "", private: bool = False,
        root: str | Path | None = None) -> dict:
    """Write down a rule the moment he gives it. It starts as a gap until something holds it."""
    root = Path(root) if root else ROOT
    rule = " ".join(rule.split())
    if not rule:
        raise EditError("the rule is empty")
    d = {"id": did or slug(rule), "said": said or date.today().isoformat(), "who": who, "scope": scope or ["process"],
         "rule": rule, "state": state}
    if quote:
        d["quote"] = " ".join(quote.split())
    if state in ("gap", "partial", "backlog"):
        d["gap"] = gap or "nothing reads this yet"
    if any(x["id"] == d["id"] for x in load(root)):
        raise EditError(f"there is already a directive named {d['id']}; pass --id")
    bad = problems([d])
    if bad:
        raise EditError("; ".join(bad))
    path = root / PRIVATE / "added.json" if private else root / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(path.read_text()) if path.exists() else {"directives": []}
    data["directives"].append(d)
    if not private:
        data["updated"] = date.today().isoformat()
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    return d

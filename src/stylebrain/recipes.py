"""Recipes: one video's filled-in variables, saved beside the file so it can be rebuilt or remixed by script.

A recipe is the record `docs/template-plan.md` builds on: what a video was made from (footage, hook,
look, song, effects, cuts) and the `stylebrain` commands that made it, in order. Templates are later
pulled out of the recipes of winners, and the virality model reads its inputs from them.

- Every command that changes a project is written to the project's journal (`journal`), so the steps
  are the commands that were really run, not a reconstruction.
- `build` reads the edit list and the journal into a recipe, in the format the repost reels use
  (`{project}` stands for the project name and `{source_end}` for the end of the edit so far).
- `export` writes the recipe beside the file it renders; `recipe-save` writes one at any time.
- `replay` runs a recipe's steps as a new project, with paths swapped (`--swap old=new`), which is
  how one recipe becomes another video.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from .edl import EditError, EditList
from .store import Store

JOURNAL = "commands.jsonl"
META = "recipe-meta.json"
# What Michael or Claude says about a video that the edit list cannot know.
META_FIELDS = ("goal", "intent", "series", "episode", "idea", "look", "grade", "fonts", "captions", "hook_line", "hook_type",
               "hook_clip", "hook_mode", "hook_spoken", "hook_draft", "angle", "hypothesis", "parent", "post", "template")
# Top-level keys compared with the parent to say what a remix changed.
COMPARED = ("source", "format", "goal", "intent", "series", "look", "grade", "fonts", "captions", "hook", "angle", "opening",
            "structure", "song", "effects", "cuts", "length", "pace")
NOT_REPLAYED = {"undo", "goto", "use", "export", "build", "recipe-save", "recipe-set"}


# ---- the journal ----------------------------------------------------------

def _strip_project(argv: list[str]) -> list[str]:
    out, skip = [], False
    for a in argv:
        if skip:
            skip = False
        elif a in ("-p", "--project"):
            skip = True
        elif not a.startswith("--project="):
            out.append(a)
    return out


def journal(store: Store, argv: list[str], before: int, after: int) -> None:
    """Note a command that moved the project from version `before` to `after`."""
    step = _strip_project([str(a) for a in argv])
    if not step:
        return
    if step[0] in ("new", "auto") and len(step) > 1 and step[1] == store.project:
        step[1] = "{project}"
    store.dir.mkdir(parents=True, exist_ok=True)
    with (store.dir / JOURNAL).open("a") as f:
        f.write(json.dumps({"argv": step, "from": before, "to": after}) + "\n")


def _chain(store: Store) -> set[int]:
    """The versions the current one was built from (undone branches are left out)."""
    seen, v = set(), store.head()
    while v and v not in seen:
        seen.add(v)
        v = json.loads((store.dir / f"v{v:04d}.json").read_text())["parent"]
    return seen


def steps(store: Store) -> list[list[str]]:
    """The commands that made the current version, in order."""
    path = store.dir / JOURNAL
    if not path.exists():
        return []
    chain = _chain(store)
    out = []
    for line in path.read_text().splitlines():
        entry = json.loads(line)
        if entry["to"] in chain and entry["argv"][0] not in NOT_REPLAYED:
            out.append(entry["argv"])
    return out


# ---- what is said about a video -------------------------------------------

def meta(store: Store) -> dict:
    path = store.dir / META
    return json.loads(path.read_text()) if path.exists() else {}


def set_meta(store: Store, **fields) -> dict:
    current = meta(store)
    for key, value in fields.items():
        if key not in META_FIELDS:
            raise EditError(f"a recipe has no field {key!r}; it has: {', '.join(META_FIELDS)}")
        if value is not None:
            current[key] = value
    store.dir.mkdir(parents=True, exist_ok=True)
    (store.dir / META).write_text(json.dumps(current, indent=2) + "\n")
    return current


# ---- building a recipe ----------------------------------------------------

def _song(edit: EditList, base: str | Path = ".") -> dict | None:
    if edit.music is None:
        return None
    m = edit.music
    out = {"id": None, "url": m.source, "start": m.start, "gain_db": m.gain_db, "duck_under_voice": m.duck}
    try:
        from . import songs
        for s in songs.load(base):
            cached = songs.cached(s, base)
            if cached and Path(cached).resolve() == Path(m.source).resolve():
                out["id"], out["url"] = s["id"], s["url"]
    except (OSError, ValueError):
        pass
    return out


def build(store: Store, out: str | Path | None = None, base: str | Path = ".", today: str | None = None) -> dict:
    """The current version of a project as a recipe."""
    edit = store.load()
    fps = edit.fps
    said = meta(store)
    sec = lambda frames: round(frames / fps, 3)  # noqa: E731
    structure, at = [], 0
    for s in edit.segments:
        structure.append({"beat": s.note or None, "at": sec(at), "seconds": sec(s.duration), "source": s.source,
                          "source_in": sec(s.src_in), "source_out": sec(s.src_out)})
        at += s.duration
    files = list(dict.fromkeys(s.source for s in edit.segments))
    cuts = [b["at"] for b in structure[1:]]
    length = sec(edit.duration)
    first = edit.segments[0] if edit.segments else None
    hook = {"line": said.get("hook_line"), "type": said.get("hook_type"), "clip": said.get("hook_clip"),
            "mode": said.get("hook_mode"), "spoken": said.get("hook_spoken"), "draft": bool(said.get("hook_draft", False))}
    assets = {}
    if hook["clip"]:
        assets["hook"] = [hook["clip"]]
    song = _song(edit, base)
    if song and song["id"]:
        assets["sound"] = song["id"]
    recipe = {
        "id": f"{store.project}-v{store.head()}",
        "made": today or dt.date.today().isoformat(),
        "project": store.project, "version": store.head(),
        "template": said.get("template"),
        "source": {"files": files, "post": said.get("post")},
        "format": edit.format or None,
        "goal": said.get("goal"), "intent": said.get("intent"), "series": said.get("series"), "episode": said.get("episode"), "idea": said.get("idea"),
        "look": said.get("look"),
        "grade": said.get("grade") or edit.finish or (Path(edit.look).stem if edit.look else None),
        "fonts": said.get("fonts") or [],
        "captions": said.get("captions"),
        "hook": hook, "angle": said.get("angle"),
        "opening": {"source": first.source, "in": sec(first.src_in), "out": sec(first.src_out)} if first else None,
        "structure": structure,
        "song": song,
        "effects": [{"id": o.name, "at": sec(o.at), "seconds": sec(o.duration), "track": o.track, "file": o.source}
                    for o in edit.overlays],
        "sounds": [{"tag": s.tag or s.name, "at": sec(s.at), "gain_db": s.gain_db} for s in edit.sounds],
        "cuts": cuts,
        "length": length,
        "pace": {"shots": len(structure), "cuts_per_minute": round(len(cuts) / length * 60, 1) if length else 0.0},
        "assets": assets,
        "steps": steps(store),
        "hypothesis": said.get("hypothesis"),
        "out": str(out) if out else None,
        "parent": said.get("parent"),
        "changed": [],
    }
    return recipe


def changed(recipe: dict, parent: dict) -> list[str]:
    """Which variables differ from the recipe this one was remixed from."""
    return [k for k in COMPARED if recipe.get(k) != parent.get(k)]


def find(recipe_id: str, folders: list[str | Path]) -> dict | None:
    """A recipe by id among the recipe files in some folders (single files and `{reel, recipes: [...]}` sets)."""
    for folder in folders:
        for path in sorted(Path(folder).glob("*.json")) if Path(folder).is_dir() else []:
            try:
                for r in read(path):
                    if r.get("id") == recipe_id:
                        return r
            except (ValueError, EditError):
                continue
    return None


def read(path: str | Path) -> list[dict]:
    """The recipes in a file: one recipe, or a reel's set as `{reel, recipes: [...]}`."""
    path = Path(path)
    if not path.exists():
        raise EditError(f"cannot find {path}")
    data = json.loads(path.read_text())
    if isinstance(data, dict) and isinstance(data.get("recipes"), list):
        return data["recipes"]
    if isinstance(data, dict) and "steps" in data:
        return [data]
    raise EditError(f"{path} is not a recipe (no steps)")


def save(store: Store, out: str | Path | None = None, video: str | Path | None = None, base: str | Path = ".") -> Path:
    """Write the project's recipe: beside `video` as NAME.recipe.json, or to `out`."""
    recipe = build(store, out=video, base=base)
    if out is None:
        out = Path(video).with_suffix(".recipe.json") if video else Path("exports") / f"{recipe['id']}.recipe.json"
    out = Path(out)
    if recipe["parent"]:
        parent = find(recipe["parent"], [out.parent, Path(base) / "exports"])
        if parent:
            recipe["changed"] = changed(recipe, parent)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(recipe, indent=1) + "\n")
    return out


# ---- running one again ----------------------------------------------------

def plan(recipe: dict, project: str, swap: dict[str, str] | None = None) -> list[list[str]]:
    """A recipe's steps made ready to run as `project`, with paths and words swapped. `{source_end}` is left
    for `replay` to fill, because it depends on the edit at that moment."""
    swap = swap or {}
    out = []
    for step in recipe.get("steps") or []:
        step = [str(a) for a in step]
        if not step or step[0] in NOT_REPLAYED or step[0] in ("placement-check", "rep-check"):
            continue
        row = []
        for a in step:
            a = a.replace("{project}", project)
            for old, new in swap.items():
                a = a.replace(old, new)
            row.append(a)
        out.append(row)
    if not out:
        raise EditError("this recipe has no steps to run")
    return out


def replay(recipe: dict, project: str, run, swap: dict[str, str] | None = None, log=print) -> int:
    """Run a recipe's steps as a new project. `run` takes a list of arguments (the `stylebrain` command itself)."""
    if Store(project).exists():
        raise EditError(f"a project named {project!r} already exists; pick another name")
    rows = plan(recipe, project, swap)
    for n, row in enumerate(rows, 1):
        if "{source_end}" in row:
            edit = Store(project).load()
            row = [f"{edit.duration / edit.fps:.3f}" if a == "{source_end}" else a for a in row]
        log(f"step {n} of {len(rows)}: {' '.join(row)}")
        run(row if row[0] in ("new", "auto") else ["-p", project, *row])
    return len(rows)


def describe(recipe: dict) -> str:
    hook = recipe.get("hook") or {}
    song = recipe.get("song") or {}
    lines = [f"{recipe['id']}  ({recipe.get('made')})",
             f"  {recipe.get('length')}s, {recipe.get('pace', {}).get('shots')} shots, "
             f"{len(recipe.get('effects') or [])} effects, {len(recipe.get('steps') or [])} steps"]
    for label, value in (("goal", recipe.get("goal")), ("look", recipe.get("look")), ("grade", recipe.get("grade")),
                         ("hook", hook.get("line")), ("hook clip", hook.get("clip")), ("angle", recipe.get("angle")),
                         ("song", song.get("id") or song.get("url")), ("parent", recipe.get("parent")),
                         ("changed", ", ".join(recipe.get("changed") or []))):
        if value:
            lines.append(f"  {label}: {value if isinstance(value, str) else json.dumps(value)}")
    return "\n".join(lines)

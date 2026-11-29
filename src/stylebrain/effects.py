"""The effect library: named, reusable animation recipes.

A recipe is a template plus the settings that make it yours, saved as JSON in
`library/effects/`. "Use the caption pop here" means: load the recipe, change
the text, render it, and place it on the timeline.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .edl import EditError
from .render import Rendered, render_html
from .templates import TEMPLATES, build

LIBRARY = Path("library/effects")
RENDERS = Path(".stylebrain/renders")


def save(name: str, template: str, params: dict, about: str = "", reference: str = "",
         library: Path = LIBRARY) -> Path:
    if template not in TEMPLATES:
        raise EditError(f"no template named {template!r}; there are: {', '.join(sorted(TEMPLATES))}")
    if not name.replace("-", "").replace("_", "").isalnum():
        raise EditError("effect names use letters, numbers, hyphens and underscores")
    library.mkdir(parents=True, exist_ok=True)
    path = library / f"{name}.json"
    path.write_text(json.dumps({"name": name, "template": template, "params": params,
                                "about": about, "reference": reference}, indent=2))
    return path


def load(name: str, library: Path = LIBRARY) -> dict:
    path = library / f"{name}.json"
    if not path.exists():
        from . import arsenal
        if library == LIBRARY and any(e["id"] == name for e in arsenal.load()):
            return arsenal.as_recipe(arsenal.get(name))   # an arsenal entry places like a saved effect
        have = ", ".join(e["name"] for e in list_effects(library)) or "none yet"
        raise EditError(f"no saved effect named {name!r} (saved: {have})")
    return json.loads(path.read_text())


def start_frame(name: str, at: int, frames: int, hit: bool = False, early: int = 0,
                library: Path = LIBRARY) -> int:
    """The frame an effect starts on. With hit, `at` is where its peak lands (a transition's fully
    covered frame, from `cut_at`/`peak` as a fraction of its length), so it can sit on a cut or a
    music hit. `early` moves it that many frames sooner: to-music cuts land on the hit or 1 frame
    early, never late, and a text box can come up to 3 frames before the line it shows."""
    peak = float(load(name, library).get("peak", 0.0)) if hit else 0.0
    start = at - round(peak * frames) - int(early)
    if start < 0:
        raise EditError(f"{name} would start {-start} frames before the edit begins; place it later")
    return start


def list_effects(library: Path = LIBRARY) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(library.glob("*.json"))]


def render_effect(name: str, overrides: dict | None = None, out: str | Path | None = None,
                  fps: float = 30.0, width: int = 1920, height: int = 1080,
                  library: Path = LIBRARY, skip: float = 0.0) -> Rendered:
    """Render a saved effect, with any settings overridden for this use. skip leaves out its
    first seconds (see settle_time) so it is already up on its first frame."""
    recipe = load(name, library)
    params = {**recipe["params"], **(overrides or {})}
    return render_template(recipe["template"], params, out, fps, width, height, label=name, skip=skip)


def render_template(template: str, params: dict, out: str | Path | None = None, fps: float = 30.0,
                    width: int = 1920, height: int = 1080, label: str | None = None, skip: float = 0.0) -> Rendered:
    if template != "html":
        params = {**params, "width": width, "height": height}
    html, duration = build(template, params)
    if out is None:
        key = hashlib.sha1(json.dumps([template, params, fps] + ([round(skip, 3)] if skip else []),
                                      sort_keys=True).encode()).hexdigest()[:10]
        out = RENDERS / f"{label or template}-{key}.mov"
    return render_html(html, out, duration, fps=fps, width=width, height=height, skip=skip)

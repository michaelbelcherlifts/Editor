"""PS2-style story cutscenes: a true story retold as a low-poly 3D animation.

The look is made the way the consoles made it, not by an AI model: blocky
characters with 32 px face textures, per-vertex light, fog, 15-bit colour with
dither, a small frame scaled up with nearest filtering, and scanlines
(`ps2_engine.js`). It runs free and offline in the headless browser that
`render.py` already uses. Free local AI video was tried on paper and ruled out
(minutes to hours per second of video on his Mac, and characters fall apart).

A scene is JSON (see `library/ps2/*.json`):

- `duration`, `internal` ([w, h], the console resolution; 400x300 by default)
- `cast`: characters (`id`, `name`, `build`, `height`, `skin`, `hair`, `shirt`,
  `pants`, `shoes`, `sleeves`, `cap`, `beard`, `glasses`, `chain`, `logo`), each
  with `path` keyframes (`t`, `at`, `face` degrees), `acts` (`t`, `do`, `expr`)
  and an optional `show` [start, end]
- `props`: boxes and cylinders (`size`, `at`, `rot`, `color`, `tex`, `glow`,
  `show`, `path`, `spin`); `sets` names ready-made rooms from SETS
- `shots`: camera cuts (`t`, `from`, `to`, `look`, `look2`, `fov`, `shake`, `flash`)
- `lines`: subtitles typed on like a game text box (`t`, `dur`, `who`, `text`)
- `captions`: "box" (default, a game text box under the picture) or "words" (big white words one at a
  time in the middle of the picture, as the PS2 reels on Instagram do)
- `pops`: big words (`t`, `dur`, `text`, `color`); `headline` and `headlineUntil`

Actions: idle, talk, walk, run, point, cheer, shock, shrug, facepalm, crossed,
flex, sit, drive, handout, wave, phone, sleep, laugh. Expressions: neutral,
happy, shock, angry, sad, smug.
"""

from __future__ import annotations

import json
from pathlib import Path

from .edl import EditError
from .pagekit import font_faces

ENGINE = Path(__file__).with_name("ps2_engine.js")
ACTIONS = ("idle", "talk", "walk", "run", "point", "cheer", "shock", "shrug", "facepalm", "crossed",
           "flex", "sit", "drive", "handout", "wave", "phone", "sleep", "laugh")
EXPRESSIONS = ("neutral", "happy", "shock", "angry", "sad", "smug")

# Vertical frame: the 4:3 picture sits in the middle of 1080x1920, the headline in the
# hook slot above it (10-30% down) and the text box in the caption slot below (63-78%).
W, H = 1080, 1920
PIC_W, PIC_H = 1080, 810
PIC_TOP = 470


def _box(at, size, color, **kw):
    return {"at": list(at), "size": list(size), "color": color, **kw}


def set_classroom(x0: float = 0.0, z0: float = 0.0) -> list[dict]:
    """A chemistry classroom: tiled floor, a board, lab desks with beakers, a door."""
    p = [
        _box((x0, -0.05, z0), (14, 0.05, 14), "#8d8a80", tex=["tiles", "#8d8a80", "#6f6c63"], repeat=[10, 10]),
        _box((x0, 0, z0 - 4), (14, 4, 0.2), "#b7b09c", tex=["noise", "#b7b09c", "#a29b88"], repeat=[6, 2]),
        _box((x0 - 5, 0, z0), (0.2, 4, 14), "#aaa38f"),
        _box((x0 + 5, 0, z0), (0.2, 4, 14), "#aaa38f"),
        _box((x0, 1.0, z0 - 3.88), (4.2, 1.6, 0.05), "#22392b", tex=["text", "#22392b", "#d9e6dc", "CHEM 101"], texFront=True),
        _box((x0, 0.98, z0 - 3.86), (4.4, 0.06, 0.12), "#6b5a43"),
        _box((x0 + 3.6, 0, z0 - 3.88), (1.1, 2.3, 0.08), "#5b4632"),
        _box((x0 + 3.95, 1.1, z0 - 3.82), (0.08, 0.08, 0.08), "#d4b04a"),
    ]
    for r in range(3):
        for c in (-1, 1):
            x, z = x0 + c * 1.7, z0 - 1.2 + r * 1.9
            p += [_box((x, 0.82, z), (2.2, 0.08, 0.9), "#2b2d31"),
                  _box((x - 1.0, 0, z), (0.1, 0.82, 0.8), "#4a4c52"),
                  _box((x + 1.0, 0, z), (0.1, 0.82, 0.8), "#4a4c52"),
                  {"shape": "cyl", "size": [0.06, 0.18], "at": [x + 0.7, 0.9, z - 0.2], "color": "#8fd1c9", "seg": 6, "glow": 0.25},
                  {"shape": "cyl", "size": [0.05, 0.24], "at": [x + 0.85, 0.9, z + 0.1], "color": "#c48ff0", "seg": 6, "glow": 0.25}]
    return p


def set_gym(x0: float = 0.0, z0: float = 0.0) -> list[dict]:
    """A college weight room at night: rubber floor, racks, plates, a clock on the wall."""
    p = [
        _box((x0, -0.05, z0), (16, 0.05, 16), "#26282c", tex=["noise", "#26282c", "#33363b"], repeat=[8, 8]),
        _box((x0, 0, z0 - 4.5), (16, 4, 0.2), "#3a3f4a", tex=["stripes", "#3a3f4a", "#1f2a44"], repeat=[1, 1]),
        _box((x0 - 6, 0, z0), (0.2, 4, 16), "#343944"),
        _box((x0, 2.6, z0 - 4.38), (0.5, 0.5, 0.05), "#e8e8e8", tex=["text", "#e8e8e8", "#111111", "11PM"], texFront=True),
    ]
    for i, x in enumerate((-3.2, 0.0, 3.2)):
        X = x0 + x
        p += [_box((X - 0.6, 0, z0 - 3.4), (0.1, 2.3, 0.1), "#9a9da3"), _box((X + 0.6, 0, z0 - 3.4), (0.1, 2.3, 0.1), "#9a9da3"),
              _box((X - 0.6, 0, z0 - 2.6), (0.1, 2.3, 0.1), "#9a9da3"), _box((X + 0.6, 0, z0 - 2.6), (0.1, 2.3, 0.1), "#9a9da3"),
              _box((X, 2.25, z0 - 3.0), (1.3, 0.06, 0.9), "#9a9da3"),
              _box((X, 1.4, z0 - 2.75), (2.0, 0.04, 0.04), "#c9ccd2"),
              {"shape": "cyl", "size": [0.22, 0.05], "at": [X - 0.85, 1.4, z0 - 2.75], "rot": [0, 0, 90], "color": "#b8282a", "seg": 10},
              {"shape": "cyl", "size": [0.22, 0.05], "at": [X + 0.8, 1.4, z0 - 2.75], "rot": [0, 0, 90], "color": "#b8282a", "seg": 10}]
    return p


def set_street(x0: float = 0.0, z0: float = 0.0) -> list[dict]:
    """A campus walk at night: stone path, grey buildings with lit windows, lamp posts."""
    p = [
        _box((x0, -0.05, z0), (30, 0.05, 30), "#2d3a2c"),
        _box((x0, -0.02, z0), (3, 0.03, 30), "#6c6a66", tex=["tiles", "#6c6a66", "#55534f"], repeat=[2, 20]),
    ]
    for side in (-1, 1):
        for k in range(4):
            p.append(_box((x0 + side * 7, 0, z0 - 12 + k * 7), (5, 7 + (k % 2) * 2, 5), "#7f8088",
                          tex=["windows", "#7f8088", "#f2d98a"], repeat=[2, 3]))
            p += [_box((x0 + side * 2, 0, z0 - 10 + k * 6), (0.08, 2.8, 0.08), "#222"),
                  _box((x0 + side * 2, 2.8, z0 - 10 + k * 6), (0.3, 0.2, 0.3), "#ffe9a8", glow=0.9)]
    return p


SETS = {"classroom": set_classroom, "gym": set_gym, "street": set_street}


def scene_props(scene: dict) -> list[dict]:
    props = []
    for s in scene.get("sets", []):
        name, at = (s, [0, 0]) if isinstance(s, str) else (s["name"], s.get("at", [0, 0]))
        if name not in SETS:
            raise EditError(f"no set called {name!r}; sets: {', '.join(SETS)}")
        props += SETS[name](*at)
    return props + list(scene.get("props", []))


def check_scene(scene: dict) -> list[str]:
    """Problems that would make a broken render, in plain words."""
    out = []
    if not scene.get("shots"):
        out.append("the scene has no camera shots")
    if float(scene.get("duration", 0)) <= 0:
        out.append("the scene needs a duration")
    ids = {c.get("id") for c in scene.get("cast", [])}
    for c in scene.get("cast", []):
        for a in c.get("acts", []):
            if a.get("do") not in ACTIONS:
                out.append(f"{c.get('id')}: unknown action {a.get('do')!r}")
            if a.get("expr") and a["expr"] not in EXPRESSIONS:
                out.append(f"{c.get('id')}: unknown expression {a['expr']!r}")
    for ln in scene.get("lines", []):
        if ln.get("who") and ln["who"] not in ids:
            out.append(f"line at {ln.get('t')}s is spoken by {ln['who']!r}, who is not in the cast")
    times = [s.get("t", 0) for s in scene.get("shots", [])]
    if times != sorted(times):
        out.append("shots must be in time order")
    return out


def scene_html(scene: dict) -> str:
    problems = check_scene(scene)
    if problems:
        raise EditError("; ".join(problems))
    s = dict(scene)
    s.setdefault("internal", [400, 300])
    s["props"] = scene_props(scene)
    head = s.get("headline", "")
    accent = s.get("accent", "#ffe14a")
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
{font_faces('pressstart', 'anton')}
html,body{{margin:0;width:{W}px;height:{H}px;background:#000;overflow:hidden}}
#gl{{position:absolute;left:0;top:{PIC_TOP}px;width:{PIC_W}px;height:{PIC_H}px;image-rendering:pixelated}}
#head{{position:absolute;left:70px;right:70px;bottom:{H - PIC_TOP + 36}px;
  text-align:center;font:64px/1.08 Anton,sans-serif;color:#fff;text-transform:uppercase;letter-spacing:1px;
  text-shadow:0 4px 0 #000,0 0 18px rgba(0,0,0,.8)}}
#head b{{color:{accent};font-weight:400}}
#sub{{position:absolute;left:70px;right:70px;top:{PIC_TOP + PIC_H + 40}px;min-height:150px;background:rgba(10,14,40,.92);
  border:5px solid #e9edf7;box-shadow:0 0 0 5px #1b2350;border-radius:10px;padding:26px 30px 24px;box-sizing:border-box;
  font:30px/1.6 'Press Start 2P',monospace;color:#fff}}
#who{{position:absolute;top:-30px;left:24px;background:{accent};color:#111;font:20px 'Press Start 2P',monospace;padding:10px 14px;
  border:4px solid #111}}
#word{{position:absolute;left:0;right:0;top:{PIC_TOP + int(PIC_H * 0.62)}px;text-align:center;font:84px/1 Anton,sans-serif;
  color:#fff;-webkit-text-stroke:5px #000;paint-order:stroke fill;text-shadow:0 6px 0 #000;opacity:0}}
#pop{{position:absolute;left:50%;top:{PIC_TOP + 150}px;font:110px/1 Anton,sans-serif;letter-spacing:2px;
  -webkit-text-stroke:6px #000;paint-order:stroke fill;text-shadow:0 8px 0 #000;white-space:nowrap}}
</style></head><body>
<canvas id="gl" width="{PIC_W}" height="{PIC_H}"></canvas>
<div id="head">{head}</div>
<div id="word"></div>
<div id="sub"><span id="who"></span><span id="txt"></span></div>
<div id="pop"></div>
<script>window.SCENE={json.dumps(s)};</script>
<script>{ENGINE.read_text()}</script>
</body></html>"""


def load_scene(path: str | Path) -> dict:
    try:
        return json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise EditError(f"could not read the scene {path}: {e}") from None


def render_scene(scene: dict, out: str | Path, fps: float = 30.0):
    """Render the scene to an .mp4 (1080x1920, no sound; `story_sound` makes the bed)."""
    from .render import render_html
    return render_html(scene_html(scene), out, float(scene["duration"]), fps=fps, width=W, height=H, transparent=False)


def story_sound(scene: dict, out: str | Path, rate: int = 32000) -> Path:
    """A sound bed made from the scene: text blips while lines type on, a whoosh on each cut,
    a low hit under each pop word. 32 kHz like the console's mixer. Needs numpy."""
    import wave

    import numpy as np

    dur = float(scene["duration"])
    n = int(dur * rate)
    mix = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(7)
    type_rate = float(scene.get("typeRate", 38))

    def add(at: float, sig: np.ndarray, gain: float):
        i = int(at * rate)
        if i >= n:
            return
        j = min(n, i + len(sig))
        mix[i:j] += gain * sig[: j - i]

    voiced = {int(k): v for k, v in (scene.get("voice_files") or {}).items()}
    for idx, path in voiced.items():
        ln = scene["lines"][idx]
        add(ln["t"], _read_wav(path, rate, np), 1.0)
    blip_t = np.arange(int(0.035 * rate)) / rate
    for idx, ln in enumerate(scene.get("lines", [])):
        if idx in voiced:          # a spoken line needs no typing blips
            continue
        pitch = 520 if ln.get("who") else 400
        chars = len(ln["text"])
        for k in range(0, chars, 2):
            if ln["text"][k] == " ":
                continue
            f = pitch * (1 + 0.06 * ((k * 7) % 5 - 2) / 2)
            sq = np.sign(np.sin(2 * np.pi * f * blip_t)) * np.exp(-blip_t * 60)
            add(ln["t"] + k / type_rate, sq.astype(np.float32), 0.06)
    w_t = np.arange(int(0.35 * rate)) / rate
    env = np.sin(np.pi * w_t / w_t[-1]) ** 2
    for sh in scene.get("shots", [])[1:]:
        noise = rng.standard_normal(len(w_t)).astype(np.float32)
        noise = np.convolve(noise, np.ones(12) / 12, mode="same")
        add(max(0.0, sh["t"] - 0.2), (noise * env).astype(np.float32), 0.35)
    h_t = np.arange(int(0.6 * rate)) / rate
    for pw in scene.get("pops", []):
        hit = np.sin(2 * np.pi * (55 + 90 * np.exp(-h_t * 25)) * h_t) * np.exp(-h_t * 6)
        add(pw["t"], hit.astype(np.float32), 0.5)
    t = np.arange(n) / rate
    mix += 0.025 * np.sin(2 * np.pi * 55 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.1 * t))
    peak = float(np.abs(mix).max()) or 1.0
    pcm = (mix / peak * 0.8 * 32767).astype(np.int16)
    out = Path(out)
    with wave.open(str(out), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(pcm.tobytes())
    return out


def _read_wav(path, rate: int, np):
    """A wav as float mono at `rate` (linear resampling is fine for speech)."""
    import wave
    with wave.open(str(path)) as f:
        sr, ch, sw = f.getframerate(), f.getnchannels(), f.getsampwidth()
        raw = f.readframes(f.getnframes())
    a = np.frombuffer(raw, {2: np.int16, 4: np.int32}[sw]).astype(np.float32) / (2 ** (8 * sw - 1))
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    if sr != rate and len(a):
        a = np.interp(np.arange(int(len(a) * rate / sr)) * sr / rate, np.arange(len(a)), a).astype(np.float32)
    return a


# Voices. Every line can be spoken: by a stock voice (Kokoro-82M, Apache-2.0) or, for Michael's own
# lines, a clone of his voice from a short clean clip of him talking (Chatterbox, MIT). Both run on
# his own computer; models download once from Hugging Face. A scene says who sounds like what:
#   "voices": {"teacher": {"engine": "kokoro", "voice": "am_onyx", "speed": 0.92},
#              "me": {"engine": "clone", "ref": "voice/michael-10s.wav"}}
# and a line spoken by nobody on screen uses "narrator" (defaults to "me": the story is his).
# `say` replaces the spoken words (the text box keeps `text`), `bleep: true` ends the line on a bleep.
def line_voice(scene: dict, line: dict) -> dict | None:
    voices = scene.get("voices") or {}
    key = line.get("voice") or line.get("who") or scene.get("narrator", "me")
    return voices.get(key)


def speak_lines(scene: dict, folder: str | Path, engines: dict | None = None) -> dict:
    """Write one wav per voiced line and return a copy of the scene that uses them: each line's
    `dur` grows to fit its audio and its text types on in time with the speech. `engines` maps an
    engine name to a function (text, voice_spec) -> (samples float32, sample_rate), for tests."""
    import wave

    import numpy as np
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    engines = engines or {"kokoro": _kokoro, "clone": _chatterbox}
    out = json.loads(json.dumps(scene))
    files = {}
    for i, ln in enumerate(out.get("lines", [])):
        spec = line_voice(out, ln)
        if not spec:
            continue
        if spec.get("engine") not in engines:
            raise EditError(f"line {i}: unknown voice engine {spec.get('engine')!r} (kokoro or clone)")
        audio, sr = engines[spec["engine"]](ln.get("say") or ln["text"].replace("*", ""), spec)
        audio = np.asarray(audio, dtype=np.float32)
        if ln.get("bleep"):
            bt = np.arange(int(0.32 * sr)) / sr
            audio = np.concatenate([audio, 0.35 * np.sin(2 * np.pi * 1000 * bt).astype(np.float32)])
        peak = float(np.abs(audio).max()) or 1.0
        path = folder / f"line-{i:02d}.wav"
        with wave.open(str(path), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(sr)
            f.writeframes((audio / peak * 0.9 * 32767).astype(np.int16).tobytes())
        secs = len(audio) / sr
        ln["dur"] = max(float(ln.get("dur", 2)), secs + 0.25)
        ln["typeRate"] = max(8.0, len(ln["text"]) / max(secs * 0.9, 0.3))
        files[str(i)] = str(path)
    out["voice_files"] = files
    return out


def _kokoro(text: str, spec: dict):
    try:
        from kokoro import KPipeline
    except ImportError:
        raise EditError("stock voices need Kokoro: `uv pip install kokoro soundfile` (and espeak-ng)") from None
    import numpy as np
    voice = spec.get("voice", "am_michael")
    pipe = _CACHE.setdefault(("kokoro", voice[0]), KPipeline(lang_code=voice[0]))
    parts = [np.asarray(a) for _, _, a in pipe(text, voice=voice, speed=float(spec.get("speed", 1.0)))]
    return np.concatenate(parts), 24000


def _chatterbox(text: str, spec: dict):
    try:
        from chatterbox.tts import ChatterboxTTS
    except ImportError:
        raise EditError("his cloned voice needs Chatterbox: `uv pip install chatterbox-tts`") from None
    import torch
    if "chatterbox" not in _CACHE:
        dev = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
        _CACHE["chatterbox"] = ChatterboxTTS.from_pretrained(device=dev)
    model = _CACHE["chatterbox"]
    wav = model.generate(text, audio_prompt_path=spec["ref"], exaggeration=float(spec.get("exaggeration", 0.5)),
                         cfg_weight=float(spec.get("cfg", 0.5)))
    return wav.squeeze().cpu().numpy(), model.sr


_CACHE: dict = {}


def render_story(scene: dict, out: str | Path, fps: float = 30.0) -> Path:
    """The scene as a postable 1080x1920 .mp4 with its sound bed, ready to cut against real footage."""
    import subprocess
    import tempfile

    out = Path(out)
    with tempfile.TemporaryDirectory() as tmp:
        pic = render_scene(scene, Path(tmp) / "pic.mp4", fps)
        snd = story_sound(scene, Path(tmp) / "bed.wav")
        out.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", pic.path, "-i", str(snd), "-c:v", "copy", "-c:a", "aac",
                            "-b:a", "192k", "-ar", "48000", "-shortest", str(out)], capture_output=True, text=True)
        if r.returncode != 0:
            raise EditError(f"ffmpeg could not write {out}: {r.stderr.strip()[-300:]}")
    return out


def stills(scene: dict, times: list[float], folder: str | Path) -> list[Path]:
    """PNG frames at the given times, to check shots before a full render."""
    from playwright.sync_api import sync_playwright

    from .render import _browser
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    with sync_playwright() as p:
        browser = _browser(p)
        page = browser.new_page(viewport={"width": W, "height": H})
        page.set_content(scene_html(scene), wait_until="load")
        page.evaluate("document.fonts.ready")
        for t in times:
            page.evaluate(f"window.seek({float(t)})")
            path = folder / f"still-{float(t):06.2f}.png"
            page.screenshot(path=str(path))
            out.append(path)
        browser.close()
    return out

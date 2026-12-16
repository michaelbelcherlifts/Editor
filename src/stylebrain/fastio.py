"""Speed helpers for the render scripts that make a reel's layers (cut-out, pop-ups, captions, backgrounds).

The slow steps of a reel were all the same shape: Python works out one frame at a time on one core of a
16-core Mac, and every round of fixes renders every frame again. These helpers fix that without changing
what a frame looks like:

- `render_frames` splits the frames into chunks of about two seconds and renders the chunks in parallel,
  one process per core, each into its own short file; the chunks are then joined without re-encoding.
  Give it `key` (what a chunk depends on) and a chunk whose key has not changed since the last render
  is reused, so fixing one pop-up re-renders two seconds, not the whole reel.
- `alpha_codec` writes ProRes 4444 with the Mac's ProRes hardware when ffmpeg has it (colours checked
  against the software encoder), and falls back to the software one.
- `mezzanine` decodes a camera file once into an edit-friendly ProRes copy at the working size. Camera
  files here are 4K 10-bit 4:2:2 H.264, which the Mac decodes in software only; every later render seeks
  straight into the copy instead of decoding the whole 4K file again.
- `seek_input` reads only the part of a file a piece uses (input seeking), instead of decoding the file
  from the start and throwing frames away with `trim`.
- `draft()` is on when STYLEBRAIN_DRAFT=1: render scripts check it to work at half size for a look-see,
  and render full size only for the final.
- Memory is capped. The number of workers is bounded by the RAM the Mac has free (each worker is counted as
  big as the script itself), and a watchdog stops the render, every worker and every ffmpeg it started,
  before it can push the Mac into swap: when the render's processes pass their share of RAM, when the
  Mac's free memory drops under 10 %, or when swap grows by 2 GB. Michael had to force-restart his Mac
  once after a job reached about 1 TB of swap; a render here stops with a message instead.
- `timed` logs how long each step took to `timings.jsonl` beside the reel, so the slow step is a number,
  not a guess.

docs/speed.md is the how-to for render scripts.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import math
import multiprocessing as mp
import os
import shutil
import subprocess
import sys
import threading
import time
from functools import lru_cache
from pathlib import Path
from typing import Callable

from .edl import EditError

CPUS = os.cpu_count() or 4


def draft() -> bool:
    """True when STYLEBRAIN_DRAFT is set (1, yes, true): render scripts work at half size for a quick look."""
    return os.environ.get("STYLEBRAIN_DRAFT", "").strip().lower() in ("1", "yes", "true", "on")


def size(width: int, height: int) -> tuple[int, int]:
    """The working size: full size, or half (rounded to even numbers) in draft mode."""
    if not draft():
        return width, height
    return max(2, width // 4 * 2), max(2, height // 4 * 2)


# ---------- timing ----------

@contextlib.contextmanager
def timed(step: str, log: str | Path | None = None):
    """Time a step. Prints it, and appends {"step", "seconds", "at", "draft"} to `log` (a timings.jsonl)."""
    t0 = time.perf_counter()
    try:
        yield
    finally:
        sec = time.perf_counter() - t0
        print(f"[time] {step}: {sec:.1f} s", flush=True)
        if log:
            log = Path(log)
            log.parent.mkdir(parents=True, exist_ok=True)
            with log.open("a") as f:
                f.write(json.dumps({"step": step, "seconds": round(sec, 2),
                                    "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "draft": draft()}) + "\n")


def timings(log: str | Path) -> list[dict]:
    """The steps in a timings.jsonl, slowest first (the latest run of each step)."""
    last: dict[str, dict] = {}
    p = Path(log)
    if p.exists():
        for line in p.read_text().splitlines():
            with contextlib.suppress(ValueError):
                e = json.loads(line)
                last[e["step"]] = e
    return sorted(last.values(), key=lambda e: -e["seconds"])


# ---------- memory caps ----------

GB = 1 << 30


def _sysctl(name: str) -> str:
    r = subprocess.run(["sysctl", "-n", name], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def total_ram() -> int:
    v = _sysctl("hw.memsize")
    if v.isdigit():
        return int(v)
    with contextlib.suppress(Exception):
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    return 16 * GB


def free_percent() -> int | None:
    """The share of RAM the Mac counts as free (kern.memorystatus_level), or None off a Mac."""
    v = _sysctl("kern.memorystatus_level")
    if v.isdigit():
        return int(v)
    with contextlib.suppress(Exception):
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(100 * int(line.split()[1]) * 1024 / total_ram())
    return None


def swap_used() -> int:
    """Bytes of swap in use (0 when unknown)."""
    v = _sysctl("vm.swapusage")  # "total = 12288.00M  used = 11052.50M  free = ..."
    with contextlib.suppress(Exception):
        num = v.split("used =")[1].split()[0]
        return int(float(num[:-1]) * {"K": 1 << 10, "M": 1 << 20, "G": GB}[num[-1]])
    return 0


def tree_rss(root: int | None = None) -> int:
    """Bytes of RAM used by `root` (this process) and everything it started, workers and ffmpeg included."""
    root = root or os.getpid()
    r = subprocess.run(["ps", "-Ao", "pid=,ppid=,rss="], capture_output=True, text=True)
    kids: dict[int, list[int]] = {}
    rss: dict[int, int] = {}
    for line in r.stdout.splitlines():
        with contextlib.suppress(ValueError):
            pid, ppid, kb = map(int, line.split())
            kids.setdefault(ppid, []).append(pid)
            rss[pid] = kb * 1024
    seen, todo, total = set(), [root], 0
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        total += rss.get(p, 0)
        todo += kids.get(p, [])
    return total


def mem_budget() -> int:
    """Bytes a render may use: STYLEBRAIN_MEM_GB, else what is free now (never over half the RAM, never under 2 GB)."""
    env = os.environ.get("STYLEBRAIN_MEM_GB")
    if env:
        return int(float(env) * GB)
    ram = total_ram()
    free = (free_percent() or 30) / 100 * ram
    return int(max(2 * GB, min(0.5 * ram, 0.8 * free)))


def safe_workers(want: int, per_worker: int | None = None) -> int:
    """How many workers fit in the memory budget. A forked worker is counted as big as this process
    (it can end up touching as much) plus 0.5 GB for its own frames and ffmpeg; STYLEBRAIN_MAX_WORKERS caps it."""
    per = per_worker or tree_rss(os.getpid()) + GB // 2
    fit = max(1, int((mem_budget() - tree_rss(os.getpid())) // max(per, 1)))
    cap = int(os.environ.get("STYLEBRAIN_MAX_WORKERS") or CPUS)
    return max(1, min(want, fit, cap))


class MemoryWatch:
    """A thread that stops a render before it swaps the Mac to a halt. Every `every` seconds it checks this
    process and everything it started; past the limit it kills them all and the render raises EditError.
    Limits: their RAM over `budget`, the Mac's free memory under `min_free` %, or swap grown by `swap_growth`."""

    def __init__(self, budget: int | None = None, min_free: int = 10, swap_growth: int = 2 * GB, every: float = 1.0):
        # RSS counts pages a forked worker still shares with its parent once per process, so it overstates use:
        # the sure signs are the Mac's own (free memory, swap); the RSS limit is only a backstop for a runaway.
        env = os.environ.get("STYLEBRAIN_MEM_GB")
        self.budget = budget or (int(float(env) * GB) if env else int(0.75 * total_ram()))
        self.min_free, self.swap_growth, self.every = min_free, swap_growth, every
        self.reason: str | None = None
        self.peak = 0
        self._stop = threading.Event()
        self._swap0 = swap_used()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _over(self) -> str | None:
        use = tree_rss(os.getpid())
        self.peak = max(self.peak, use)
        if use > self.budget:
            return f"the render used {use / GB:.1f} GB of RAM, over its {self.budget / GB:.1f} GB limit"
        free = free_percent()
        if free is not None and free < self.min_free:
            return f"the Mac was down to {free} % free memory"
        grew = swap_used() - self._swap0
        if grew > self.swap_growth:
            return f"swap grew by {grew / GB:.1f} GB while it ran"
        return None

    def _run(self):
        while not self._stop.wait(self.every):
            why = self._over()
            if why:
                self.reason = why
                _kill_tree(os.getpid())
                return

    def check(self):
        if self.reason:
            raise EditError(f"stopped to protect the Mac: {self.reason}. Render with fewer workers "
                            f"(STYLEBRAIN_MAX_WORKERS) or in draft (STYLEBRAIN_DRAFT=1), or free memory first")

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join(timeout=5)
        return False


def _kill_tree(root: int):
    """Kill every process `root` started (not root itself), deepest first."""
    r = subprocess.run(["ps", "-Ao", "pid=,ppid="], capture_output=True, text=True)
    kids: dict[int, list[int]] = {}
    for line in r.stdout.splitlines():
        with contextlib.suppress(ValueError):
            pid, ppid = map(int, line.split())
            kids.setdefault(ppid, []).append(pid)
    order, todo = [], list(kids.get(root, []))
    while todo:
        p = todo.pop()
        order.append(p)
        todo += kids.get(p, [])
    for p in reversed(order):
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.kill(p, 9)


# ---------- encoders ----------

@lru_cache(maxsize=None)
def _encoders() -> str:
    try:
        return subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    except FileNotFoundError:
        raise EditError("ffmpeg is not installed") from None


@lru_cache(maxsize=None)
def hardware_prores() -> bool:
    """True when ffmpeg can write ProRes 4444 with the Mac's ProRes hardware (and STYLEBRAIN_NO_HW is unset).
    Checked once with a two-frame test file, not only by name: the encoder is listed on Macs without it."""
    if os.environ.get("STYLEBRAIN_NO_HW") or "prores_videotoolbox" not in _encoders():
        return False
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=0xff2010@0.5:s=64x64:d=0.07,format=rgba",
                        *_VT_ALPHA, "-f", "null", "-"], capture_output=True)
    return r.returncode == 0


# ffmpeg converts to YUV itself, with the BT.709 matrix, and tags it: handed RGB, the hardware encoder uses the
# BT.601 matrix and colours shift (ff2010 came back ed0a13). This way they come back exact.
_VT_ALPHA = ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=ayuv64le", "-c:v", "prores_videotoolbox",
             "-profile:v", "4444", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
_KS_ALPHA = ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-vendor", "apl0"]


def alpha_codec() -> list[str]:
    """ffmpeg output arguments for ProRes 4444 with alpha (they include a -vf on the hardware path, so add
    no other output filter after them)."""
    return list(_VT_ALPHA if hardware_prores() else _KS_ALPHA)


def video_codec(crf: int = 14) -> list[str]:
    """ffmpeg output arguments for an opaque H.264 layer: libx264 at `crf`; in draft mode the fastest preset."""
    return ["-c:v", "libx264", "-crf", str(crf), "-preset", "ultrafast" if draft() else "veryfast", "-pix_fmt", "yuv420p"]


# ---------- reading less ----------

def seek_input(path: str | Path, start: float, end: float, pad: float = 0.0) -> list[str]:
    """ffmpeg input arguments that read only `start`..`end` (+`pad`) of a file. Put before the next -i.
    Input seeking is frame-accurate when ffmpeg re-encodes, and skips decoding everything before `start`."""
    start = max(0.0, float(start))
    return ["-ss", f"{start:.4f}", "-t", f"{max(0.0, float(end) - start + pad):.4f}", "-i", str(path)]


def mezzanine(src: str | Path, cache: str | Path, width: int | None = None, height: int | None = None,
              fps: float | None = None) -> Path:
    """An intra-frame ProRes 422 HQ copy of `src` in `cache`, at `width`x`height` (keeps the aspect when one is
    left out; both out = same size), made once and reused while `src` is unchanged. Later renders seek into it
    and decode it on the ProRes hardware, instead of decoding a 4K long-GOP camera file again. Sound is copied."""
    src = Path(src)
    if not src.exists():
        raise EditError(f"{src} not found")
    st = src.stat()
    tag = hashlib.sha1(f"{src.resolve()}|{st.st_size}|{st.st_mtime_ns}|{width}|{height}|{fps}".encode()).hexdigest()[:10]
    out = Path(cache) / f"{src.stem}.{tag}.mov"
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    vf = []
    if width or height:
        vf.append(f"scale={width or -2}:{height or -2}:flags=lanczos")
    if fps:
        vf.append(f"fps={fps:.6f}")
    hw = "prores_videotoolbox" in _encoders() and not os.environ.get("STYLEBRAIN_NO_HW")
    codec = (["-c:v", "prores_videotoolbox", "-profile:v", "hq", "-pix_fmt", "p210le"] if hw
             else ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le", "-vendor", "apl0"])
    tmp = out.with_suffix(".part.mov")
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(src), *(["-vf", ",".join(vf)] if vf else []), *codec,
           "-c:a", "pcm_s24le", "-map", "0:v:0", "-map", "0:a?", str(tmp)]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0 and hw:  # the hardware session can be refused: do it in software
        codec = ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le", "-vendor", "apl0"]
        r = subprocess.run(cmd[:cmd.index("-c:v")] + codec + cmd[cmd.index("-c:a"):], capture_output=True)
    if r.returncode != 0:
        tmp.unlink(missing_ok=True)
        raise EditError(f"ffmpeg could not make the mezzanine of {src.name}: {r.stderr.decode(errors='replace')[-400:]}")
    tmp.rename(out)
    return out


# ---------- parallel frames ----------

_JOB: dict = {}


def _chunk_name(cache: Path, k: int, key: str | None, sig: str, ext: str) -> Path:
    h = hashlib.sha1(f"{sig}|{key}".encode()).hexdigest()[:12] if key is not None else f"run{os.getpid()}"
    return cache / f"c{k:05d}.{h}{ext}"


def _render_chunk(k: int) -> tuple[int, str, float]:
    j = _JOB
    i0, i1 = k * j["chunk"], min(j["n"], (k + 1) * j["chunk"])
    path = Path(j["paths"][k])
    if j.get("threads1"):
        with contextlib.suppress(Exception):
            import cv2
            cv2.setNumThreads(1)
    t0 = time.perf_counter()
    tmp = path.with_name(path.stem + ".part" + path.suffix)
    fmt = (["-f", "image2pipe", "-c:v", "png"] if j["pix"] == "png"
           else ["-f", "rawvideo", "-pix_fmt", j["pix"], "-s", f"{j['w']}x{j['h']}"])
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", *fmt, "-r", j["rate"], "-i", "-", *j["codec"],
                            "-r", j["rate"], str(tmp)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    ctx = j["setup"]() if j["setup"] else contextlib.nullcontext()
    try:
        with ctx as c:
            for i in range(i0, i1):
                if j.get("watch") is not None and j["watch"].reason:
                    raise EditError("stopped by the memory watchdog")
                f = j["frame"](i, c) if j["setup"] else j["frame"](i)
                enc.stdin.write(f if isinstance(f, (bytes, bytearray, memoryview)) else f.tobytes())
    finally:
        enc.stdin.close()
        err = enc.stderr.read().decode(errors="replace")
        code = enc.wait()
    if code != 0:
        raise EditError(f"ffmpeg could not write chunk {k}: {err.strip()[-400:]}")
    tmp.rename(path)
    return k, str(path), time.perf_counter() - t0


def render_frames(frame: Callable, n: int, out: str | Path, fps: float, width: int, height: int, *,
                  pix: str = "rgba", codec: list[str] | None = None, key: Callable[[int, int], object] | None = None,
                  chunk: int = 60, workers: int | None = None, setup: Callable | None = None,
                  cache: str | Path | None = None, quiet: bool = False, mem_per_worker: int | None = None,
                  mem_limit: int | None = None) -> dict:
    """Render frames 0..n-1 with `frame(i)` into `out`, in parallel chunks of `chunk` frames.

    `frame(i)` returns the frame as bytes or anything with .tobytes() (a numpy array, a PIL image) in `pix`
    ("rgba", "rgb24", "gray"; "png" for PNG bytes). `codec` defaults to ProRes 4444 with alpha (`alpha_codec`).
    `key(i0, i1)`: what frames i0..i1-1 depend on (any JSON-able value, e.g. the cues on screen then). Given,
    chunks are kept in `cache` (default: a hidden folder beside `out`) and reused while their key is the same.
    `setup`: a context manager factory run once per chunk (open a browser, load a model); then `frame(i, ctx)`.

    Workers are forked, so `frame` can use the script's globals; set up what every frame needs (load footage,
    fonts, cards) before calling this, once, not per frame. Frames are streamed to ffmpeg one at a time, never
    held. Memory is capped: the worker count fits the free RAM (`safe_workers`; `mem_per_worker` overrides the
    estimate of one worker's size) and a watchdog (`MemoryWatch`, `mem_limit` bytes) kills the render and raises
    EditError before the Mac swaps. Returns {"chunks", "rendered", "reused", "seconds"}.
    """
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    n = int(n)
    if n <= 0:
        raise EditError("nothing to render (0 frames)")
    codec = list(codec) if codec is not None else alpha_codec()
    ext = out.suffix or ".mov"
    cache = Path(cache) if cache else out.parent / f".chunks-{out.stem}"
    cache.mkdir(parents=True, exist_ok=True)
    chunks = math.ceil(n / chunk)
    sig = json.dumps([width, height, f"{fps:.6f}", pix, codec, chunk, n if key is None else None], default=str)
    keys = [None if key is None else json.dumps(key(k * chunk, min(n, (k + 1) * chunk)), sort_keys=True, default=str)
            for k in range(chunks)]
    paths = [_chunk_name(cache, k, keys[k], sig, ext) for k in range(chunks)]
    todo = [k for k in range(chunks) if key is None or not paths[k].exists()]
    t0 = time.perf_counter()
    _JOB.clear()
    _JOB.update(frame=frame, n=n, chunk=chunk, paths=[str(p) for p in paths], pix=pix, w=width, h=height,
                rate=f"{fps:.6f}", codec=codec, setup=setup, threads1=True)
    workers = safe_workers(max(1, min(workers or CPUS, len(todo) or 1)), mem_per_worker)
    done = 0
    try:
        with MemoryWatch(budget=mem_limit) as watch:
            if todo and (workers == 1 or len(todo) == 1):
                _JOB.update(threads1=False, watch=watch)   # in this process: the frame loop checks the watchdog
                try:
                    for k in todo:
                        _render_chunk(k)
                        done += 1
                except Exception:
                    watch.check()
                    raise
            elif todo:
                pool = mp.get_context("fork").Pool(workers, maxtasksperchild=4)
                try:
                    for _k, _p, _s in pool.imap_unordered(_render_chunk, todo):
                        done += 1
                        if not quiet and (done % max(1, len(todo) // 10) == 0 or done == len(todo)):
                            print(f"chunks {done}/{len(todo)}", flush=True)
                except Exception:
                    watch.check()     # killed by the watchdog: say why, not "a worker died"
                    raise
                finally:
                    pool.terminate()
                    pool.join()
            watch.check()
    finally:
        _JOB.clear()
        for p in cache.glob("*.part*"):
            p.unlink(missing_ok=True)
    lst = cache / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in paths))
    tmp = out.with_name(out.stem + ".part" + ext)
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                        str(tmp)], capture_output=True)
    if r.returncode != 0:
        raise EditError(f"ffmpeg could not join the chunks: {r.stderr.decode(errors='replace')[-400:]}")
    tmp.replace(out)
    keep = {p.name for p in paths} | {lst.name}
    for p in cache.iterdir():  # old versions of chunks
        if p.name not in keep:
            p.unlink(missing_ok=True)
    if key is None:
        shutil.rmtree(cache, ignore_errors=True)
    sec = time.perf_counter() - t0
    if not quiet:
        print(f"{out.name}: {n} frames, {len(todo)} of {chunks} chunks rendered, {chunks - len(todo)} reused, "
              f"{sec:.1f} s on {workers} {'core' if workers == 1 else 'cores'}", flush=True)
    return {"chunks": chunks, "rendered": len(todo), "reused": chunks - len(todo), "seconds": round(sec, 2)}


def main(argv: list[str] | None = None) -> int:  # `python -m stylebrain.fastio timings FILE`
    a = argv if argv is not None else sys.argv[1:]
    if len(a) == 2 and a[0] == "timings":
        for e in timings(a[1]):
            print(f"{e['seconds']:8.1f} s  {e['step']}{'  (draft)' if e.get('draft') else ''}")
        return 0
    print("usage: python -m stylebrain.fastio timings timings.jsonl")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

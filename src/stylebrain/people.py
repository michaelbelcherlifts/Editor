"""Shots built around the person and the bar, as vertical clips to lay over the main track (`broll`).

- wide_clip: a landscape lift shown wide enough to see the bar and plates in a 9:16 frame, filled above and
  below with the same shot blurred ("blur") or with black film bars ("film", the cinematic strip)
- behind: big text placed behind the person: background, then the text layer, then the person cut back
  out on top (MediaPipe's multiclass selfie segmenter; `uv sync --extra people`)
- speech_only: a copy of a clip with its sound kept only where words are spoken, so a vlog's own music
  drops out between lines and a new song can sit under the edit
- react_clip: a reaction layout: a clip fills the frame and his face-cam sits in a framed box in a corner,
  above the caption band (the deadpan "react to a gym clip" format, e.g. Jack Overton PT, 100K subs,
  Shorts up to 23M views, Nov 2026)
- split_clip: two clips at once, stacked top and bottom or side by side, with a thin divider: the "these can
  coexist" split screen (SocialBee, 26 Nov 2026), day 1 against week 6 in the same light, lift against run

Michael asked for all three after round 1 of the practice reels: "put text behind people", "zoom out and
include the weights", and better music.
"""

from __future__ import annotations

import json
import subprocess
import urllib.request
from pathlib import Path

from .edl import EditError
from .media import run

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/image_segmenter/"
             "selfie_multiclass_256x256/float32/latest/selfie_multiclass_256x256.tflite")
MODEL = Path("library") / "models" / "selfie_multiclass_256x256.tflite"
W, H = 1080, 1920


def wide_filter(x: float = 0.5, share: float = 0.62, fill: str = "blur", width: int = W, height: int = H,
                fps: float | None = None, top: float = 0.0, bottom: float = 1.0) -> str:
    """The ffmpeg filter for `wide_clip`. The kept box is `share` of the source width centred at `x`, from
    `top` to `bottom` of its height. Set it to the box around the whole lifter and the whole bar, so both are
    in and as big as they fit (Michael: the whole weights and the whole person, a happy medium between a
    tight crop and the full frame shrunk down)."""
    if not 0.2 <= share <= 1 or not 0 <= x <= 1 or not 0 <= top < bottom <= 1 or bottom - top < 0.2:
        raise EditError("share is between 0.2 and 1 of the source width, x between 0 and 1, "
                        "and top < bottom between 0 and 1, at least 0.2 apart")
    crop_x = f"max(0\\,min(iw-iw*{share}\\,iw*{x}-iw*{share}/2))"
    box = f"crop=iw*{share}:ih*{bottom - top:.4f}:{crop_x}:ih*{top},"
    fit = f"scale={width}:{round(height * 0.9)}:force_original_aspect_ratio=decrease,"
    rate = f"fps={fps:g}," if fps else ""
    if fill == "blur":
        return (f"[0:v]{rate}split[a][b];"
                f"[a]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
                "boxblur=24:2,eq=brightness=-0.22:saturation=0.8[bg];"
                f"[b]{box}{fit}setsar=1[fg];"
                "[bg][fg]overlay=(W-w)/2:(H-h)/2-60,setsar=1[v]")
    if fill == "film":
        # The full height of the box is always kept: a lift's plates sit at the bottom of the frame, and a
        # 2:1 strip that cropped top and bottom cut them off (Michael, round 4: "weights were cut out").
        return (f"[0:v]{rate}{box}{fit}"
                "eq=contrast=1.18:saturation=0.78:brightness=-0.035:gamma=0.95,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2-80:black,setsar=1[v]")
    raise EditError("fill is 'blur' (the shot blurred above and below) or 'film' (black bars, a graded strip)")


def wide_clip(src: str, start: float, end: float, out: str, x: float = 0.5, share: float = 0.62,
              fill: str = "blur", fps: float | None = None, top: float = 0.0, bottom: float = 1.0) -> Path:
    """Render a vertical clip of src[start:end] that keeps the bar and plates in view."""
    if end <= start:
        raise EditError("end must come after start")
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start}", "-to", f"{end}", "-i", src, "-an",
         "-filter_complex", wide_filter(x, share, fill, fps=fps, top=top, bottom=bottom), "-map", "[v]",
         "-c:v", "libx264", "-crf", "15", "-preset", "veryfast", "-pix_fmt", "yuv420p", out])
    return Path(out)


CORNERS = ("bottom-left", "bottom-right", "top-left", "top-right")


def react_filter(corner: str = "bottom-left", size: float = 0.40, border: int = 6, width: int = W,
                 height: int = H, fps: float = 30.0) -> str:
    """The ffmpeg filter for `react_clip`: input 0 (the clip) fills the frame, input 1 (his face-cam) is cut
    to a 3:4 box `size` of the frame width, with a white border, in `corner`. A bottom box ends above the
    caption band so captions never cover his face; a top box sits below the app's top bar."""
    from .pagekit import CAPTION_BAND
    if corner not in CORNERS:
        raise EditError(f"corner is one of {', '.join(CORNERS)}")
    if not 0.2 <= size <= 0.6:
        raise EditError("size is between 0.2 and 0.6 of the frame width")
    bw = round(width * size) // 2 * 2
    bh = round(bw * 4 / 3) // 2 * 2
    margin = round(width * 0.04)
    x = margin if corner.endswith("left") else width - bw - margin - 2 * border
    y = (round(height * 0.10) if corner.startswith("top")
         else round(height * CAPTION_BAND[0]) - bh - 2 * border - margin)
    return (f"[0:v]fps={fps:g},scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},setsar=1[bg];"
            f"[1:v]fps={fps:g},scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},"
            f"pad={bw + 2 * border}:{bh + 2 * border}:{border}:{border}:white,setsar=1[face];"
            f"[bg][face]overlay={x}:{y}:shortest=1[v]")


def react_clip(clip: str, face: str, out: str, corner: str = "bottom-left", size: float = 0.40,
               clip_start: float = 0.0, face_start: float = 0.0, duration: float | None = None,
               sound: str = "face", fps: float = 30.0) -> Path:
    """Render the reaction layout: `clip` (the thing he reacts to) full frame, `face` (his face-cam) boxed
    in a corner. The result is as long as the shorter input, or `duration`. `sound` keeps the face-cam's
    audio ("face"), the clip's ("clip"), or both mixed ("both")."""
    audio = {"face": ["-map", "1:a?"], "clip": ["-map", "0:a?"]}
    if sound not in ("face", "clip", "both"):
        raise EditError("sound is face, clip or both")
    if duration is not None and duration <= 0:
        raise EditError("duration must be positive")
    graph = react_filter(corner, size, fps=fps)
    maps = audio.get(sound, ["-map", "[a]"])
    if sound == "both":
        graph += ";[0:a][1:a]amix=inputs=2:duration=shortest:normalize=0[a]"
    length = ["-t", f"{duration}"] if duration else []
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{clip_start}", "-i", clip, "-ss", f"{face_start}", "-i", face,
         *length, "-filter_complex", graph, "-map", "[v]", *maps, "-shortest",
         "-c:v", "libx264", "-crf", "15", "-preset", "veryfast", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", out])
    return Path(out)


def card_filter(y: float = 0.64, size: float = 0.9, border: int = 4, dim: float = 0.7, width: int = W,
                height: int = H, fps: float = 30.0) -> str:
    """The ffmpeg filter for `card_clip`: input 0 (him talking) fills the frame, darkened to `dim`; input 1
    (the screen card: a timeline recording, a chart, a phone screen) is scaled to `size` of the width with a
    thin white `border` and centred at `y` of the height. The card's bottom must stay above the apps' caption
    band."""
    if not 0.4 <= size <= 1.0 or not 0.3 <= y <= 0.8 or not 0 <= border <= 20 or not 0.2 <= dim <= 1:
        raise EditError("card size 0.4 to 1, y 0.3 to 0.8, border 0 to 20 px and dim 0.2 to 1")
    cw = round(width * size) // 2 * 2 - 2 * border
    return (f"[0:v]fps={fps:g},scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
            f"setsar=1,colorchannelmixer=rr={dim}:gg={dim}:bb={dim}[bg];"
            f"[1:v]fps={fps:g},scale={cw}:-2,setsar=1,pad=iw+{2 * border}:ih+{2 * border}:{border}:{border}:white[card];"
            f"[bg][card]overlay=(W-w)/2:{y}*H-h/2:shortest=1[v]")


def marks_over(clip: str, marks: str, out: str, colour: str = "#ffffff", stroke: float = 9.0) -> Path:
    """Hand-drawn arrows, circles and underlines (`marks.drawn_marks` text) drawn on over a finished clip, in one
    step: the marks are rendered at the clip's size and length with transparency, then laid on top. Sound kept."""
    from .effects import render_template
    from .media import info
    i = info(clip)
    w, h = i.width - i.width % 2, i.height - i.height % 2
    layer = render_template("drawn_marks", {"marks": marks, "colour": colour, "stroke": stroke,
                                            "duration": round(i.duration, 3)}, fps=i.fps or 30, width=w, height=h)
    path = getattr(layer, "path", layer)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-v", "error", "-y", "-i", clip, "-i", str(path), "-filter_complex",
         f"[0:v]scale={w}:{h}[b];[b][1:v]overlay=0:0:shortest=1:format=auto[v]", "-map", "[v]", "-map", "0:a?",
         "-c:v", "libx264", "-crf", "15", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "copy", out])
    return Path(out)


def card_clip(face: str, card: str, out: str, y: float = 0.64, size: float = 0.9, border: int = 4, dim: float = 0.7,
              face_start: float = 0.0, card_start: float = 0.0, duration: float | None = None,
              fps: float = 30.0) -> Path:
    """The breakdown layout (DM study 7 Dec, thisiszohair's editing breakdown, 64.2K): him talking full frame
    in a dimmed room with a screen card (`card`: a screen recording, chart or still clip) laid over the lower
    middle. His sound is kept. Point at the card with `drawn_marks` (hand-drawn arrows and circles)."""
    if duration is not None and duration <= 0:
        raise EditError("duration must be positive")
    graph = card_filter(y, size, border, dim, fps=fps)
    length = ["-t", f"{duration}"] if duration else []
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{face_start}", "-i", face, "-ss", f"{card_start}", "-i", card,
         *length, "-filter_complex", graph, "-map", "[v]", "-map", "0:a?",
         "-c:v", "libx264", "-crf", "15", "-preset", "veryfast", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", out])
    return Path(out)


LAYOUTS = ("stack", "side")


def split_filter(layout: str = "stack", gap: int = 8, colour: str = "white", width: int = W, height: int = H,
                 fps: float = 30.0, a_x: float = 0.5, b_x: float = 0.5) -> str:
    """The ffmpeg filter for `split_clip`: input 0 is the top (or left) half, input 1 the bottom (or right),
    each filled and centre-cropped to its half, with a `gap`-pixel divider in `colour`. `a_x`, `b_x` move each
    crop across its source (0 left, 1 right) so the person stays in frame."""
    if layout not in LAYOUTS:
        raise EditError(f"layout is one of {', '.join(LAYOUTS)}")
    if not 0 <= gap <= 40:
        raise EditError("gap is between 0 and 40 pixels")
    if not (0 <= a_x <= 1 and 0 <= b_x <= 1):
        raise EditError("a_x and b_x are between 0 and 1")
    if layout == "stack":
        pw, ph = width, (height - gap) // 2 // 2 * 2
    else:
        pw, ph = (width - gap) // 2 // 2 * 2, height
    def half(i, x):
        return (f"[{i}:v]fps={fps:g},scale={pw}:{ph}:force_original_aspect_ratio=increase,"
                f"crop={pw}:{ph}:(iw-{pw})*{x:g}:(ih-{ph})/2,setsar=1[p{i}]")
    pos = f"0:{height - ph}" if layout == "stack" else f"{width - pw}:0"
    return (f"color=c={colour}:s={width}x{height}:r={fps:g}[base];{half(0, a_x)};{half(1, b_x)};"
            f"[base][p0]overlay=0:0:shortest=1[t];[t][p1]overlay={pos}:shortest=1[v]")


def split_clip(a: str, b: str, out: str, layout: str = "stack", gap: int = 8, colour: str = "white",
               a_start: float = 0.0, b_start: float = 0.0, duration: float | None = None, sound: str = "a",
               fps: float = 30.0, a_x: float = 0.5, b_x: float = 0.5) -> Path:
    """Render two clips at once: `a` on top (or left), `b` below (or right). The result is as long as the
    shorter input, or `duration`. `sound` keeps a's audio, b's, or both mixed. Show each lift whole: pick
    starts with `reps` first. Put labels on with a text template over the top."""
    if sound not in ("a", "b", "both"):
        raise EditError("sound is a, b or both")
    if duration is not None and duration <= 0:
        raise EditError("duration must be positive")
    graph = split_filter(layout, gap, colour, fps=fps, a_x=a_x, b_x=b_x)
    maps = {"a": ["-map", "0:a?"], "b": ["-map", "1:a?"]}.get(sound, ["-map", "[a]"])
    if sound == "both":
        graph += ";[0:a][1:a]amix=inputs=2:duration=shortest:normalize=0[a]"
    length = ["-t", f"{duration}"] if duration else []
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a_start}", "-i", a, "-ss", f"{b_start}", "-i", b,
         *length, "-filter_complex", graph, "-map", "[v]", *maps, "-shortest",
         "-c:v", "libx264", "-crf", "15", "-preset", "veryfast", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", out])
    return Path(out)


def speech_spans(words: list[dict], pad: float = 0.12, join: float = 0.35) -> list[tuple[float, float]]:
    """Stretches where someone is talking: each word padded, words closer than `join` merged."""
    spans: list[list[float]] = []
    for w in sorted(words, key=lambda w: float(w["start"])):
        a, b = float(w["start"]) - pad, float(w["end"]) + pad
        if spans and a <= spans[-1][1] + join:
            spans[-1][1] = max(spans[-1][1], b)
        else:
            spans.append([max(a, 0.0), b])
    return [(a, b) for a, b in spans]


def speech_only(src: str, words_file: str, out: str, pad: float = 0.12) -> tuple[Path, int]:
    """Copy src with its sound muted wherever nobody is speaking (picture untouched)."""
    words = json.loads(Path(words_file).read_text(encoding="utf-8"))
    spans = speech_spans(words, pad)
    if not spans:
        raise EditError("the transcript has no words, so everything would be muted")
    expr = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in spans)
    script = Path(out).with_suffix(".mute.txt")
    script.write_text(f"volume='if({expr},1,0)':eval=frame", encoding="utf-8")
    try:
        run(["ffmpeg", "-v", "error", "-y", "-i", src, "-c:v", "copy", "-/filter:a", str(script),
             "-c:a", "aac", "-b:a", "192k", out])
    finally:
        script.unlink(missing_ok=True)
    return Path(out), len(spans)


def outline(alpha, width: int):
    """The rim of a shape: alpha minus alpha shrunk by `width` pixels (a square min filter, done in two
    passes so it stays quick on a full frame). Floats 0..1 in, floats 0..1 out."""
    import numpy as np
    a = np.asarray(alpha, dtype=np.float32)
    if width <= 0:
        return np.zeros_like(a)
    shrunk = a.copy()
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (width, width)
        p = np.pad(shrunk, pad, mode="constant")
        n = a.shape[axis]
        shrunk = np.min([np.take(p, range(k, k + n), axis=axis) for k in range(2 * width + 1)], axis=0)
    return np.clip(a - shrunk, 0, 1)


def composite(bg, text, mask, hollow: int = 0):
    """One frame: text (RGBA) over the background, then the person (where mask is 1) back on top.

    hollow > 0 is the hollow text effect (filianospyre's CapCut tutorial, Nov 2026): where the person
    covers the letters, their outline (`hollow` pixels wide) is still drawn over him, so the word reads
    as solid behind him and as an outline across his body."""
    import numpy as np
    out = bg.astype(np.float32)
    if text is not None:
        alpha = text[..., 3:4].astype(np.float32) / 255
        out = out * (1 - alpha) + text[..., :3].astype(np.float32) * alpha
    m = mask[..., None] if mask.ndim == 2 else mask
    out = out * (1 - m) + bg.astype(np.float32) * m
    if hollow and text is not None:
        rim = outline(text[..., 3].astype(np.float32) / 255, hollow)[..., None] * m
        out = out * (1 - rim) + text[..., :3].astype(np.float32) * rim
    return out.clip(0, 255).astype(np.uint8)


def _model() -> Path:
    if not MODEL.exists():
        MODEL.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(MODEL_URL, MODEL)
    return MODEL


def _frames(path: str, pix: str, channels: int):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", pix, "-s", f"{W}x{H}", "-"],
                         stdout=subprocess.PIPE)
    import numpy as np
    n = W * H * channels
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            return
        yield np.frombuffer(b, np.uint8).reshape(H, W, channels)


def behind(base: str, text: str, out: str, fps: float = 30.0, feather: float = 7.0, hollow: int = 0) -> Path:
    """Put a transparent text layer (a .mov from `render`, e.g. big_title) behind the person in `base`.
    Both are 1080x1920 and start together. The mask is smoothed over time so its edge does not flicker.
    hollow > 0 keeps the letters' outline (that many pixels) drawn across him: the hollow text effect."""
    try:
        import cv2
        import mediapipe as mp
        import numpy as np
        from mediapipe.tasks.python import BaseOptions, vision
    except ImportError:
        raise EditError("text behind a person needs MediaPipe; run `uv sync --extra people`") from None
    seg = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
        base_options=BaseOptions(model_asset_path=str(_model())), output_confidence_masks=True,
        running_mode=vision.RunningMode.VIDEO))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", f"{fps}", "-i", "-", "-c:v", "libx264", "-crf", "15", "-preset", "veryfast",
                            "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    layer, prev = _frames(text, "rgba", 4), None
    for i, bg in enumerate(_frames(base, "rgb24", 3)):
        small = np.ascontiguousarray(cv2.resize(bg, (W // 2, H // 2)))
        r = seg.segment_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=small), int(i * 1000 / fps))
        m = cv2.resize(1 - np.squeeze(r.confidence_masks[0].numpy_view()), (W, H))   # 1 = person
        if prev is not None:
            m = 0.6 * m + 0.4 * prev
        prev = m
        m = cv2.GaussianBlur(np.clip((m - 0.35) / 0.3, 0, 1).astype(np.float32), (0, 0), feather)
        enc.stdin.write(composite(bg, next(layer, None), m, hollow).tobytes())
    enc.stdin.close()
    if enc.wait() != 0:
        raise EditError(f"ffmpeg could not write {out}")
    return Path(out)


# ---- a person matte, for grading him and the room separately ----------------

def shape_matte(mask, grow: float = 0.03, feather: float = 0.012):
    """A raw person mask (0..1, 1 = person) made ready for grading: firmed up, grown by `grow` of
    the width so the bar or handle in his hands comes with him, and feathered so no edge shows."""
    import cv2
    import numpy as np
    m = np.clip((np.asarray(mask, dtype=np.float32) - 0.35) / 0.3, 0, 1)
    w = m.shape[1]
    k = max(int(round(w * grow)), 1) * 2 + 1
    m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    return cv2.GaussianBlur(m, (0, 0), max(w * feather, 1.0))


def _segmenter(video: bool):
    try:
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision
    except ImportError:
        raise EditError("a person mask needs MediaPipe; run `uv sync --extra people`") from None
    seg = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
        base_options=BaseOptions(model_asset_path=str(_model())), output_confidence_masks=True,
        running_mode=vision.RunningMode.VIDEO if video else vision.RunningMode.IMAGE))
    return mp, seg


def person_matte_raw(rgb):
    """The person mask of one picture as MediaPipe gives it (floats 0..1, 1 = person), not grown: for cutting
    him out tight, so what is behind him can show right up to his edge."""
    import cv2
    import numpy as np
    mp, seg = _segmenter(False)
    with seg:
        r = seg.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
        m = np.squeeze(r.confidence_masks[0].numpy_view()).copy()
    return cv2.resize(1 - m, (rgb.shape[1], rgb.shape[0]))


def person_matte_image(rgb):
    """The person matte of one picture (height x width x 3 uint8): floats 0..1, same size."""
    import cv2
    import numpy as np
    mp, seg = _segmenter(False)
    r = seg.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
    m = 1 - np.squeeze(r.confidence_masks[0].numpy_view())
    return shape_matte(cv2.resize(m, (rgb.shape[1], rgb.shape[0])))


def person_matte_video(src: str, out: str | Path, start: float, end: float, fps: float, width: int = 360) -> Path:
    """A grey video of the person matte for `src` between start and end seconds, one frame per
    edit frame (white = him and what he holds). Smoothed over time so the edge does not flicker."""
    import cv2
    import numpy as np
    from .media import info
    mp, seg = _segmenter(True)
    i = info(src)
    h = round(i.height * width / i.width / 2) * 2
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{start:.4f}", "-t", f"{max(end - start, 0.05):.4f}",
                            "-i", src, "-vf", f"fps={fps:g},scale={width}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{width}x{h}",
                            "-r", f"{fps:g}", "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast",
                            "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    prev, n, size = None, 0, width * h * 3
    while True:
        b = dec.stdout.read(size)
        if len(b) < size:
            break
        frame = np.frombuffer(b, np.uint8).reshape(h, width, 3)
        r = seg.segment_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(frame)),
                                  int(n * 1000 / fps))
        m = cv2.resize(1 - np.squeeze(r.confidence_masks[0].numpy_view()), (width, h))
        m = m if prev is None else 0.6 * m + 0.4 * prev
        prev = m
        enc.stdin.write((shape_matte(m) * 255 + 0.5).astype(np.uint8).tobytes())
        n += 1
    enc.stdin.close()
    dec.wait()
    if enc.wait() != 0 or n == 0:
        raise EditError(f"could not make a person matte for {src}")
    return out

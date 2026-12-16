"""Planar tracking and clean-up (Michael's DM reel #15, khan.ayan9: cards pinned to a wall that stay put while the
camera moves; checklist: 3D tracked text, screen replacement, camera tracking, object removal).

- `track-pin CLIP --card PICTURE --box x,y,w,h`: the box (shares of the frame on the first frame of the stretch) is
  a flat surface: a wall, a phone or laptop screen, a poster. Corners inside it are followed frame to frame (optical
  flow), a homography is fitted each frame (RANSAC), and the card (a picture with or without alpha, or text drawn
  with `--text`) is warped onto the surface, so it moves, scales and turns with it (`--perspective` also lets it
  tilt in depth: right for a screen filmed at an angle, but it can drift on a plain wall). `--fit fill` stretches the card
  to the whole box (screen replacement); `contain` keeps its shape.
- `remove CLIP --box x,y,w,h`: paint out a logo, a sign or a distraction in that box (OpenCV inpainting), optionally
  tracked with the camera (`--track`).

The path of the surface is printed too (corner positions per frame), so the same track can be used in Resolve:
Fusion's Planar Tracker (Track, then Corner Pin) does the same by hand.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .edl import EditError

RESOLVE = {
    "pin": "Fusion: Planar Tracker on the clip (draw the surface, Track to end), Operation Mode Corner Pin, connect the "
           "card to its Corner Pin input; or Planar Transform onto a Merge.",
    "remove": "Colour page: Object Removal (Studio, ResolveFX Revival) with a Magic Mask or a tracked window around it; "
              "or Fusion Paint Clone over a Planar-tracked patch.",
}


def _box(text: str) -> tuple[float, float, float, float]:
    try:
        x, y, w, h = (float(v) for v in text.split(","))
    except ValueError:
        raise EditError("--box is x,y,w,h in shares of the frame, like 0.2,0.3,0.4,0.2") from None
    if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 and 0 < h <= 1):
        raise EditError("--box values are shares of the frame (0 to 1)")
    return x, y, w, h


class Planar:
    """Follows a flat surface: corner points inside the box, a homography from the first frame each frame."""

    def __init__(self, first, box, max_points: int = 400, perspective: bool = False):
        import cv2
        import numpy as np
        h, w = first.shape[:2]
        x, y, bw, bh = box
        self.corners = np.float32([[x * w, y * h], [(x + bw) * w, y * h], [(x + bw) * w, (y + bh) * h], [x * w, (y + bh) * h]])
        grey = cv2.cvtColor(first, cv2.COLOR_RGB2GRAY)
        mask = np.zeros_like(grey)
        pad = 0.15
        cv2.rectangle(mask, (int((x - pad * bw) * w), int((y - pad * bh) * h)),
                      (int((x + bw * (1 + pad)) * w), int((y + bh * (1 + pad)) * h)), 255, -1)
        pts = cv2.goodFeaturesToTrack(grey, max_points, 0.005, 6, mask=mask)
        if pts is None or len(pts) < 6:
            pts = cv2.goodFeaturesToTrack(grey, max_points, 0.005, 6)          # a plain wall: use the whole frame
        if pts is None or len(pts) < 6:
            raise EditError("nothing to track: the frame has no detail")
        self.start = pts.reshape(-1, 2)
        self.prev_pts = self.start.copy()
        self.prev = grey
        self.H = np.eye(3, dtype=np.float64)
        self.max_points = max_points
        self.perspective = perspective

    def step(self, frame):
        """The surface's four corners in this frame."""
        import cv2
        import numpy as np
        grey = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
        nxt, ok, _ = cv2.calcOpticalFlowPyrLK(self.prev, grey, self.prev_pts.reshape(-1, 1, 2), None,
                                              winSize=(21, 21), maxLevel=3)
        ok = ok.reshape(-1) == 1
        nxt = nxt.reshape(-1, 2)
        if ok.sum() >= 6:
            if self.perspective:
                H, inl = cv2.findHomography(self.start[ok], nxt[ok], cv2.RANSAC, 3.0)
            else:                       # shift, turn and scale only: steadier, no drift into a skew
                A, inl = cv2.estimateAffinePartial2D(self.start[ok], nxt[ok], method=cv2.RANSAC, ransacReprojThreshold=3.0)
                H = None if A is None else np.vstack([A, [0, 0, 1]])
            if H is not None:
                self.H = H
            keep = ok.copy()
            if inl is not None:
                keep[np.nonzero(ok)[0]] = inl.reshape(-1).astype(bool)
            self.start, nxt = self.start[keep], nxt[keep]
        self.prev, self.prev_pts = grey, nxt
        quad = cv2.perspectiveTransform(self.corners.reshape(-1, 1, 2), self.H).reshape(-1, 2)
        if len(self.start) < 30:                       # running low: find fresh corners round where the surface is now
            mask = np.zeros_like(grey)
            cv2.fillConvexPoly(mask, np.int32(quad), 255)
            mask = cv2.dilate(mask, np.ones((25, 25), np.uint8))
            pts = cv2.goodFeaturesToTrack(grey, self.max_points, 0.005, 6, mask=mask)
            if pts is not None and len(pts) >= 6:
                pts = pts.reshape(-1, 2)
                back = cv2.perspectiveTransform(pts.reshape(-1, 1, 2), np.linalg.inv(self.H)).reshape(-1, 2)
                self.start = np.vstack([self.start, back]).astype(np.float32)
                self.prev_pts = np.vstack([self.prev_pts, pts]).astype(np.float32)
        return quad


def _card_rgba(card: str | None, text: str | None, box_px: tuple[int, int], colour: str = "#ffffff",
               bg: str = "rgba(0,0,0,0)"):
    """The card as an RGBA float image: a picture file, or text drawn big and centred."""
    import cv2
    import numpy as np
    if card:
        img = cv2.imread(card, cv2.IMREAD_UNCHANGED)
        if img is None:
            raise EditError(f"could not read {card}")
        if img.ndim == 2:
            img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGRA)
        if img.shape[2] == 3:
            img = np.dstack([img, np.full(img.shape[:2], 255, np.uint8)])
        rgba = img[..., [2, 1, 0, 3]].astype(np.float32) / 255
        return rgba
    if not text:
        raise EditError("give --card PICTURE or --text WORDS")
    w, h = max(64, box_px[0]) * 2, max(32, box_px[1]) * 2
    img = np.zeros((h, w, 4), np.float32)
    font = cv2.FONT_HERSHEY_DUPLEX
    scale = 1.0
    thick = max(2, h // 18)
    (tw, th), _ = cv2.getTextSize(text, font, scale, thick)
    scale = min(w * 0.9 / max(1, tw), h * 0.7 / max(1, th))
    (tw, th), _ = cv2.getTextSize(text, font, scale, thick)
    c = [int(colour.lstrip("#")[k:k + 2], 16) / 255 for k in (0, 2, 4)]
    layer = np.zeros((h, w), np.uint8)
    cv2.putText(layer, text, ((w - tw) // 2, (h + th) // 2), font, scale, 255, thick, cv2.LINE_AA)
    img[..., :3] = c
    img[..., 3] = layer.astype(np.float32) / 255
    return img


def pin(src: str, out: str, box: str, card: str | None = None, text: str | None = None, start: float = 0.0,
        end: float | None = None, fit: str = "contain", opacity: float = 1.0, colour: str = "#ffffff",
        max_width: int = 1080, perspective: bool = False) -> dict:
    """The card pinned to the tracked surface from `start` to `end`. Returns {out, path} (path: corners per frame)."""
    import cv2
    import numpy as np

    from .bake import _VIDEO_OUT
    from .media import has_audio, info
    if fit not in ("contain", "fill"):
        raise EditError("--fit is contain or fill")
    b = _box(box)
    i = info(src)
    fps = i.fps or 30
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    rgba = _card_rgba(card, text, (int(b[2] * w), int(b[3] * h)), colour)
    ch, cw = rgba.shape[:2]
    if fit == "contain":                                     # keep the card's shape, centred in the box
        bw, bh = b[2] * w, b[3] * h
        s = min(bw / cw, bh / ch)
        dw, dh = cw * s / w, ch * s / h
        b = (b[0] + (b[2] - dw) / 2, b[1] + (b[3] - dh) / 2, dw, dh)
    src_q = np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]])
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt",
                            "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}", "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n, tracker, path = w * h * 3, 0, None, []
    stop = end if end is not None else i.duration
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            t = n / fps
            n += 1
            if not start - 1e-6 <= t <= stop:
                enc.stdin.write(buf)
                continue
            if tracker is None:
                tracker = Planar(f, b, perspective=perspective)
                quad = tracker.corners
            else:
                quad = tracker.step(f)
            path.append([round(t, 3)] + [round(float(v), 1) for v in quad.reshape(-1)])
            M = cv2.getPerspectiveTransform(src_q, np.float32(quad))
            warped = cv2.warpPerspective(rgba, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            a = warped[..., 3:4] * opacity
            g = f.astype(np.float32) / 255 * (1 - a) + warped[..., :3] * a
            enc.stdin.write((np.clip(g, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0 or n == 0:
        raise EditError("could not write the pinned clip")
    return {"out": out, "path": path}


def remove(src: str, out: str, box: str, start: float = 0.0, end: float | None = None, follow: bool = False,
           grow: float = 0.1, max_width: int = 1080) -> str:
    """Paint out what is in the box (inpainting from the pixels round it), held still or tracked with the camera."""
    import cv2
    import numpy as np

    from .bake import _VIDEO_OUT
    from .media import has_audio, info
    b = _box(box)
    i = info(src)
    fps = i.fps or 30
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    gx, gy = b[2] * grow / 2, b[3] * grow / 2
    b = (max(0, b[0] - gx), max(0, b[1] - gy), min(1, b[2] + 2 * gx), min(1, b[3] + 2 * gy))
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt",
                            "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}", "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n, tracker = w * h * 3, 0, None
    stop = end if end is not None else i.duration
    still = np.int32([[b[0] * w, b[1] * h], [(b[0] + b[2]) * w, b[1] * h], [(b[0] + b[2]) * w, (b[1] + b[3]) * h],
                      [b[0] * w, (b[1] + b[3]) * h]])
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / fps
            n += 1
            if not start - 1e-6 <= t <= stop:
                enc.stdin.write(buf)
                continue
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3).copy()
            quad = still
            if follow:
                if tracker is None:
                    tracker = Planar(f, b)
                    quad = np.int32(tracker.corners)
                else:
                    quad = np.int32(tracker.step(f))
            mask = np.zeros((h, w), np.uint8)
            cv2.fillConvexPoly(mask, quad, 255)
            fixed = cv2.inpaint(f, mask, max(3, int(0.01 * w)), cv2.INPAINT_TELEA)
            enc.stdin.write(fixed.tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0 or n == 0:
        raise EditError("could not write the clip")
    return out

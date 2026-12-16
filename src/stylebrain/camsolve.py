"""3D camera solve from one moving shot, and text placed in the scene with it (3D tracked text).

How it works (a small structure-from-motion, no paid tools):
1. Corners are tracked through the shot (Lucas-Kanade, checked backwards), topped up as they are lost.
2. The camera's lens is assumed from its field of view (a phone's main camera is about 69 degrees across the long
   side; `--fov` for another lens).
3. Two frames far enough apart start it: the essential matrix gives their relative pose, and the shared corners
   are triangulated into 3D points. Every other frame's camera is found from the points it sees (PnP with RANSAC,
   refined), and new points are triangulated as the camera moves on.
4. The biggest flat surface in the points (the floor, a wall) is found with RANSAC; text is laid on it at the spot
   asked for and drawn into every frame through the solved cameras, so it sits in the scene as the camera moves.

The scale of the scene is unknown (only shape and motion are), so sizes are relative to the distance to the spot.
A shot where the camera only turns (no change of position) has no depth to find: use `track-pin` for those.

Outputs: the preview with the text in it, the camera path (.json), a Nuke-style .chan (frame, position, rotation,
field of view) and a Fusion .setting with a keyed Camera3D, the text as a Text3D on the plane, Merge3D and
Renderer3D, to paste on the clip's Fusion page. The Fusion and .chan exports are written to the formats as
documented; they have not been opened in his Resolve yet.
"""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

from .edl import EditError

WORK = 720            # the long side the tracking and solve run at


def intrinsics(w: int, h: int, fov: float = 69.0):
    """A pinhole camera matrix for a frame w x h whose long side spans `fov` degrees."""
    import numpy as np
    f = max(w, h) / 2 / math.tan(math.radians(fov) / 2)
    return np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]], np.float64)


def _frames(video: str, w: int, h: int, start: float = 0.0, end: float | None = None):
    import numpy as np
    span = ["-ss", f"{start:.4f}"] + (["-t", f"{end - start:.4f}"] if end else [])
    dec = subprocess.Popen(["ffmpeg", "-v", "error", *span, "-i", video, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        while True:
            b = dec.stdout.read(w * h)
            if len(b) < w * h:
                return
            yield np.frombuffer(b, np.uint8).reshape(h, w)
    finally:
        dec.stdout.close()
        dec.wait()


def _people_mask(seg_state, g, n: int, fps: float = 30.0):
    """Where people are in a grey frame (uint8 0/1, grown a little): they move on their own, so the camera solve
    must not follow them."""
    import cv2
    import numpy as np
    if seg_state.get("seg") is None:
        try:
            from .people import _segmenter
            seg_state["mp"], seg_state["seg"] = _segmenter(True)
        except Exception:
            seg_state["seg"] = False
    if not seg_state["seg"]:
        return None
    mp, seg = seg_state["mp"], seg_state["seg"]
    h, w = g.shape
    small = cv2.resize(cv2.cvtColor(g, cv2.COLOR_GRAY2RGB), (256, max(2, int(256 * h / w))))
    r = seg.segment_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(small)),
                              int(n * 1000 / fps))
    m = cv2.resize(1 - np.squeeze(r.confidence_masks[0].numpy_view()), (w, h)) > 0.3
    return cv2.dilate(m.astype(np.uint8), np.ones((15, 15), np.uint8))


def track(video: str, w: int, h: int, start: float = 0.0, end: float | None = None, want: int = 900,
          avoid_people: bool = True):
    """Corner tracks through the shot: {id: {frame: (x, y)}} at w x h, and the number of frames. Corners on
    people are left out (`avoid_people`), since people move by themselves."""
    import cv2
    import numpy as np
    tracks: dict[int, dict[int, tuple]] = {}
    seg_state: dict = {} if avoid_people else {"seg": False}
    prev, pts, ids, nxt, n = None, None, [], 0, 0
    lk = dict(winSize=(21, 21), maxLevel=3, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
    for n, g in enumerate(_frames(video, w, h, start, end)):
        pm = _people_mask(seg_state, g, n)
        if prev is not None and pts is not None and len(pts):
            p1, st, _ = cv2.calcOpticalFlowPyrLK(prev, g, pts, None, **lk)
            p0, st2, _ = cv2.calcOpticalFlowPyrLK(g, prev, p1, None, **lk)
            ok = (st.ravel() == 1) & (st2.ravel() == 1) & (np.abs(p0 - pts).reshape(-1, 2).max(1) < 1.0)
            if pm is not None:
                xy = np.clip(p1.reshape(-1, 2).astype(int), 0, [w - 1, h - 1])
                ok &= pm[xy[:, 1], xy[:, 0]] == 0
            pts = p1[ok]
            ids = [i for i, k in zip(ids, ok) if k]
        if pts is None or len(pts) < want * 0.5:
            mask = np.full(g.shape, 255, np.uint8)
            if pm is not None:
                mask[pm > 0] = 0
            for x, y in (pts.reshape(-1, 2) if pts is not None and len(pts) else []):
                cv2.circle(mask, (int(x), int(y)), 9, 0, -1)
            new = cv2.goodFeaturesToTrack(g, want - (0 if pts is None else len(pts)), 0.01, 9, mask=mask)
            if new is not None:
                pts = new if pts is None or not len(pts) else np.vstack([pts, new])
                ids = ids + list(range(nxt, nxt + len(new)))
                nxt += len(new)
        for i, (x, y) in zip(ids, pts.reshape(-1, 2)):
            tracks.setdefault(i, {})[n] = (float(x), float(y))
        prev = g
    if seg_state.get("seg"):
        seg_state["seg"].close()
    return tracks, n + 1


def _seen(tracks, f: int):
    return {i: t[f] for i, t in tracks.items() if f in t}


def _triangulate(K, pose_a, pose_b, xa, xb):
    import cv2
    import numpy as np
    Pa = K @ np.hstack([pose_a[0], pose_a[1].reshape(3, 1)])
    Pb = K @ np.hstack([pose_b[0], pose_b[1].reshape(3, 1)])
    X = cv2.triangulatePoints(Pa, Pb, xa.T.astype(np.float64), xb.T.astype(np.float64))
    return (X[:3] / X[3]).T


def _reproj(K, pose, X):
    import numpy as np
    c = (pose[0] @ X.T).T + pose[1]
    p = (K @ c.T).T
    return p[:, :2] / p[:, 2:3], c[:, 2]


def solve(tracks: dict, frames: int, K) -> dict:
    """Camera poses (R, t: world to camera) for the frames that could be solved, the 3D points, and the error."""
    import cv2
    import numpy as np
    if frames < 8:
        raise EditError("the shot is too short to solve (8 frames at least)")
    # 1. the starting pair: the first frame and the first one with enough parallax and a good essential matrix
    s0 = _seen(tracks, 0)
    best = None
    for k in range(6, min(frames, 90)):
        sk = _seen(tracks, k)
        common = [i for i in s0 if i in sk]
        if len(common) < 40:
            break
        a = np.array([s0[i] for i in common])
        b = np.array([sk[i] for i in common])
        par = float(np.median(np.linalg.norm(a - b, axis=1)))
        if par < 0.025 * K[0, 2] * 2:
            continue
        E, inl = cv2.findEssentialMat(a, b, K, cv2.RANSAC, 0.999, 1.0)
        if E is None or E.shape != (3, 3):
            continue
        n_in, R, t, inl2 = cv2.recoverPose(E, a, b, K, mask=inl)
        H, hin = cv2.findHomography(a, b, cv2.RANSAC, 2.0)
        h_ratio = (hin.sum() / len(a)) if hin is not None else 1.0
        score = n_in * (1.0 - min(0.95, h_ratio) * 0.8)            # prefer real depth over a flat or turning-only view
        if n_in >= 30 and (best is None or score > best[0]):
            best = (score, k, R, t, [c for c, m in zip(common, inl2.ravel()) if m], h_ratio)
        if best and k > best[1] + 20:
            break
    if best is None:
        raise EditError("no two frames show enough depth: the camera may only turn (no move of position). "
                        "Use track-pin for text on a flat surface in that shot.")
    _, k1, R1, t1, ids, h_ratio = best
    poses = {0: (np.eye(3), np.zeros(3)), k1: (R1, t1.ravel())}
    a = np.array([tracks[i][0] for i in ids])
    b = np.array([tracks[i][k1] for i in ids])
    X = _triangulate(K, poses[0], poses[k1], a, b)
    points: dict[int, np.ndarray] = {}
    for i, x in zip(ids, X):
        pa, za = _reproj(K, poses[0], x[None])
        pb, zb = _reproj(K, poses[k1], x[None])
        if za[0] > 0 and zb[0] > 0 and np.linalg.norm(pa[0] - tracks[i][0]) < 2 and np.linalg.norm(pb[0] - tracks[i][k1]) < 2:
            points[i] = x
    if len(points) < 20:
        raise EditError("too few points could be placed in 3D to solve this shot")

    def pnp(f):
        seen = _seen(tracks, f)
        common = [i for i in seen if i in points]
        if len(common) < 12:
            return None
        obj = np.array([points[i] for i in common])
        img = np.array([seen[i] for i in common])
        ok, rv, tv, inl = cv2.solvePnPRansac(obj, img, K, None, reprojectionError=2.0, iterationsCount=200,
                                             flags=cv2.SOLVEPNP_EPNP)
        if not ok or inl is None or len(inl) < 10:
            return None
        rv, tv = cv2.solvePnPRefineLM(obj[inl.ravel()], img[inl.ravel()], K, None, rv, tv)
        R, _ = cv2.Rodrigues(rv)
        return R, tv.ravel()

    def grow(f):
        """New points from tracks seen now and in a solved frame at least 8 earlier (wide enough a baseline)."""
        seen = _seen(tracks, f)
        for g_ in range(f - 6, max(-1, f - 40), -2):
            if g_ not in poses:
                continue
            other = _seen(tracks, g_)
            new = [i for i in seen if i in other and i not in points]
            if not new:
                continue
            X = _triangulate(K, poses[g_], poses[f], np.array([other[i] for i in new]), np.array([seen[i] for i in new]))
            for i, x in zip(new, X):
                pa, za = _reproj(K, poses[g_], x[None])
                pb, zb = _reproj(K, poses[f], x[None])
                if za[0] > 0 and zb[0] > 0 and np.linalg.norm(pa[0] - other[i]) < 2 and np.linalg.norm(pb[0] - seen[i]) < 2:
                    points[i] = x
            break

    for f in range(1, k1):
        p = pnp(f)
        if p:
            poses[f] = p
    lost = None
    for f in range(k1 + 1, frames):
        p = pnp(f)
        if p is None:
            lost = f
            break
        poses[f] = p
        if f % 2 == 0:
            grow(f)
    centres = np.array([-p[0].T @ p[1] for p in poses.values()])
    depth = float(np.median([np.linalg.norm(x) for x in points.values()])) or 1.0
    travel = float(np.linalg.norm(centres.max(0) - centres.min(0)))
    if travel < 0.02 * depth:
        raise EditError("the camera hardly moves in this shot (a locked-off or turning-only camera): there is no "
                        "depth to solve. Use track-pin for text on a surface.")
    errs = []
    for f, pose in poses.items():
        seen = _seen(tracks, f)
        common = [i for i in seen if i in points]
        if common:
            pr, _ = _reproj(K, pose, np.array([points[i] for i in common]))
            errs.append(float(np.median(np.linalg.norm(pr - np.array([seen[i] for i in common]), axis=1))))
    return {"poses": poses, "points": points, "error": float(np.median(errs)) if errs else None, "lost_at": lost,
            "start_pair": (0, k1), "flatness": round(float(h_ratio), 3)}


def fit_plane(points, iters: int = 400, seed: int = 1):
    """The biggest flat surface among the points: (centre, unit normal, share of points on it)."""
    import numpy as np
    P = np.array(list(points.values()))
    if len(P) < 10:
        raise EditError("too few 3D points to find a surface")
    scale = float(np.median(np.linalg.norm(P - np.median(P, 0), axis=1))) or 1.0
    thr = 0.03 * scale
    rng = np.random.default_rng(seed)
    best = None
    for _ in range(iters):
        a, b, c = P[rng.choice(len(P), 3, replace=False)]
        n = np.cross(b - a, c - a)
        if np.linalg.norm(n) < 1e-9:
            continue
        n /= np.linalg.norm(n)
        d = np.abs((P - a) @ n)
        inl = d < thr
        if best is None or inl.sum() > best[0].sum():
            best = (inl, n)
    inl, n = best
    Q = P[inl]
    centre = Q.mean(0)
    _, _, vt = np.linalg.svd(Q - centre)
    n = vt[2]
    return centre, n / np.linalg.norm(n), float(inl.mean())


def fit_planes(points, count: int = 3) -> list[tuple]:
    """Up to `count` flat surfaces, biggest first: [(centre, normal, share, inlier points)]."""
    import numpy as np
    left = dict(points)
    total = len(points)
    out = []
    for k in range(count):
        if len(left) < 12:
            break
        centre, n, share = fit_plane(left, seed=k + 1)
        P = np.array(list(left.values()))
        ids = list(left)
        scale = float(np.median(np.linalg.norm(P - np.median(P, 0), axis=1))) or 1.0
        on = np.abs((P - centre) @ n) < 0.03 * scale
        if on.sum() < 10:
            break
        out.append((centre, n, float(on.sum() / total), P[on]))
        for i, o in zip(ids, on):
            if o:
                left.pop(i)
    return out


def anchor_any(K, pose, planes: list, x: float, y: float, w: int, h: int):
    """The nearest surface the ray through (x, y) really hits (near points found on it): (point, distance, plane)."""
    import numpy as np
    best = None
    for pl in planes:
        centre, n, share, pts = pl
        try:
            P, dist = anchor(K, pose, centre, n, x, y, w, h)
        except EditError:
            continue
        spread = float(np.median(np.linalg.norm(pts - pts.mean(0), axis=1))) or 1.0
        near = float(np.min(np.linalg.norm(pts - P, axis=1)))
        if near > 0.6 * spread:
            continue                                          # the plane goes on there, but nothing was seen on it
        if best is None or dist < best[1]:
            best = (P, dist, pl)
    if best is None:
        raise EditError("no surface found at that spot: pick a point on the floor or a wall that has texture")
    return best


def anchor(K, pose, centre, normal, x: float, y: float, w: int, h: int):
    """Where the ray through screen point (x, y) (0..1) of a solved frame meets the plane (a world point)."""
    import numpy as np
    R, t = pose
    ray_c = np.linalg.inv(K) @ np.array([x * w, y * h, 1.0])
    C = -R.T @ t
    d = R.T @ ray_c
    den = d @ normal
    if abs(den) < 1e-9:
        raise EditError("the spot asked for looks along the surface: pick a point on it")
    s = ((centre - C) @ normal) / den
    if s <= 0:
        raise EditError("the surface is behind the camera at that spot: pick a point on it")
    return C + s * d, float(s * np.linalg.norm(d))


def basis(pose, normal):
    """Two directions on the plane for the text: right (along the image's x) and up (image up, or away from the
    camera when the plane is seen from above)."""
    import numpy as np
    R, _ = pose
    n = normal
    cam_x, cam_up, cam_fwd = R.T @ np.array([1.0, 0, 0]), R.T @ np.array([0, -1.0, 0]), R.T @ np.array([0, 0, 1.0])
    if n @ cam_fwd > 0:
        n = -n                                                    # the face of the plane toward the camera
    up = cam_up - (cam_up @ n) * n
    if np.linalg.norm(up) < 0.3:
        up = cam_fwd - (cam_fwd @ n) * n
    up /= np.linalg.norm(up)
    right = np.cross(up, n)
    if right @ cam_x < 0:
        right = -right
    return right, up, n


def _text_rgba(text: str, font: str | None, colour: str, px: int = 360):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    from .stinger import _font, _hex
    f = ImageFont.truetype(_font(font), px)
    box = ImageDraw.Draw(Image.new("RGBA", (8, 8))).textbbox((0, 0), text, font=f)
    im = Image.new("RGBA", (box[2] - box[0] + 40, box[3] - box[1] + 40), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((20 - box[0], 20 - box[1]), text, font=f, fill=_hex(colour) + (255,))
    return np.array(im)


def _euler_xyz(R):
    """Fusion's default XYZ rotation (degrees) of a rotation matrix R = Rz @ Ry @ Rx."""
    sy = -R[2, 0]
    y = math.asin(max(-1.0, min(1.0, sy)))
    if abs(math.cos(y)) > 1e-6:
        x = math.atan2(R[2, 1], R[2, 2])
        z = math.atan2(R[1, 0], R[0, 0])
    else:
        x, z = math.atan2(-R[1, 2], R[1, 1]), 0.0
    return [math.degrees(x), math.degrees(y), math.degrees(z)]


def _gl(pose):
    """A solved pose as a camera in a y-up world (OpenGL / Fusion / Nuke): position and rotation matrix."""
    import numpy as np
    F = np.diag([1.0, -1.0, -1.0])
    R, t = pose
    C = -R.T @ t
    return F @ C, F @ R.T @ F


def export(result: dict, K, w: int, h: int, fps: float, out_base: str, text_place: dict | None = None) -> dict:
    """The camera path as .json, .chan and a Fusion .setting. Returns their paths."""
    import numpy as np
    from .moves import _spline
    poses = result["poses"]
    fov_v = math.degrees(2 * math.atan(h / 2 / K[1, 1]))
    fov_h = math.degrees(2 * math.atan(w / 2 / K[0, 0]))
    rows = []
    for f in sorted(poses):
        C, Rg = _gl(poses[f])
        rows.append({"frame": f, "position": [round(float(v), 6) for v in C], "rotation": [round(v, 4) for v in _euler_xyz(Rg)]})
    base = Path(out_base)
    base.parent.mkdir(parents=True, exist_ok=True)
    js = base.with_suffix(".camera.json")
    js.write_text(json.dumps({"fps": fps, "width": w, "height": h, "fov_horizontal": round(fov_h, 3),
                              "fov_vertical": round(fov_v, 3), "frames": rows,
                              "error_px": result["error"], "text": text_place}, indent=1))
    chan = base.with_suffix(".chan")
    chan.write_text("".join(f"{r['frame']}\t" + "\t".join(f"{v:.6f}" for v in r["position"] + r["rotation"])
                            + f"\t{fov_v:.4f}\n" for r in rows))
    splines, keys = [], {}
    for name, idx, part in (("CamTX", 0, "position"), ("CamTY", 1, "position"), ("CamTZ", 2, "position"),
                            ("CamRX", 0, "rotation"), ("CamRY", 1, "rotation"), ("CamRZ", 2, "rotation")):
        splines.append(_spline(name, [(r["frame"], r[part][idx]) for r in rows]))
        keys[name] = f"Input {{ SourceOp = \"{name}\", Source = \"Value\", }}"
    cam = ("\t\tSolvedCamera = Camera3D {\n\t\t\tInputs = {\n"
           f"\t\t\t\t[\"Transform3DOp.Translate.X\"] = {keys['CamTX']},\n"
           f"\t\t\t\t[\"Transform3DOp.Translate.Y\"] = {keys['CamTY']},\n"
           f"\t\t\t\t[\"Transform3DOp.Translate.Z\"] = {keys['CamTZ']},\n"
           f"\t\t\t\t[\"Transform3DOp.Rotate.X\"] = {keys['CamRX']},\n"
           f"\t\t\t\t[\"Transform3DOp.Rotate.Y\"] = {keys['CamRY']},\n"
           f"\t\t\t\t[\"Transform3DOp.Rotate.Z\"] = {keys['CamRZ']},\n"
           f"\t\t\t\tAoV = Input {{ Value = {fov_v:.4f}, }},\n"
           "\t\t\t\tAovType = Input { Value = 1, },\n"
           "\t\t\t},\n\t\t},")
    tools = [cam]
    if text_place:
        p, rot = text_place["position_gl"], text_place["rotation_gl"]
        tools.append("\t\tSolvedText = Text3D {\n\t\t\tInputs = {\n"
                     f"\t\t\t\tStyledText = Input {{ Value = \"{text_place['text']}\", }},\n"
                     f"\t\t\t\tSize = Input {{ Value = {text_place['size']:.5f}, }},\n"
                     f"\t\t\t\t[\"Transform3DOp.Translate.X\"] = Input {{ Value = {p[0]:.6f}, }},\n"
                     f"\t\t\t\t[\"Transform3DOp.Translate.Y\"] = Input {{ Value = {p[1]:.6f}, }},\n"
                     f"\t\t\t\t[\"Transform3DOp.Translate.Z\"] = Input {{ Value = {p[2]:.6f}, }},\n"
                     f"\t\t\t\t[\"Transform3DOp.Rotate.X\"] = Input {{ Value = {rot[0]:.4f}, }},\n"
                     f"\t\t\t\t[\"Transform3DOp.Rotate.Y\"] = Input {{ Value = {rot[1]:.4f}, }},\n"
                     f"\t\t\t\t[\"Transform3DOp.Rotate.Z\"] = Input {{ Value = {rot[2]:.4f}, }},\n"
                     "\t\t\t},\n\t\t},")
    tools.append("\t\tSolvedMerge3D = Merge3D {\n\t\t\tInputs = {\n"
                 "\t\t\t\tSceneInput1 = Input { SourceOp = \"SolvedCamera\", Source = \"Output\", },\n"
                 + ("\t\t\t\tSceneInput2 = Input { SourceOp = \"SolvedText\", Source = \"Output\", },\n" if text_place else "")
                 + "\t\t\t},\n\t\t},")
    tools.append("\t\tSolvedRender = Renderer3D {\n\t\t\tInputs = {\n"
                 f"\t\t\t\tWidth = Input {{ Value = {w}, }},\n\t\t\t\tHeight = Input {{ Value = {h}, }},\n"
                 "\t\t\t\tSceneInput = Input { SourceOp = \"SolvedMerge3D\", Source = \"Output\", },\n"
                 "\t\t\t\tCameraSelector = Input { Value = FuID { \"SolvedCamera\" }, },\n"
                 "\t\t\t},\n\t\t},")
    setting = base.with_suffix(".setting")
    setting.write_text("{\n\tTools = ordered() {\n" + "\n".join(tools + splines) + "\n\t},\n\tActiveTool = \"SolvedRender\"\n}\n")
    return {"json": str(js), "chan": str(chan), "setting": str(setting)}


def tracked_text(clip: str, out: str, text: str, x: float = 0.5, y: float = 0.7, at: float | None = None,
                 size: float = 0.35, font: str | None = None, colour: str = "#ffffff", fov: float = 69.0,
                 shadow: float = 0.5, start: float = 0.0, end: float | None = None) -> dict:
    """Text laid on the biggest flat surface in the shot at screen point (x, y) of frame `at`, drawn into every
    solved frame. Writes `out` (preview) and the camera exports beside it. Returns a report."""
    import cv2
    import numpy as np

    from .media import has_audio, info
    i = info(clip)
    fps = i.fps or 30
    W, H = i.width - i.width % 2, i.height - i.height % 2
    s = WORK / max(W, H)
    w, h = int(round(W * s / 2) * 2), int(round(H * s / 2) * 2)
    K = intrinsics(w, h, fov)
    tracks, frames = track(clip, w, h, start, end)
    res = solve(tracks, frames, K)
    poses = res["poses"]
    planes = fit_planes(res["points"])
    f0 = int(round(((at or 0.0) - start) * fps))
    f0 = min(poses, key=lambda f: abs(f - f0))
    P, dist, (centre, normal, share, _) = anchor_any(K, poses[f0], planes, x, y, w, h)
    right, up, n = basis(poses[f0], normal)
    rgba = _text_rgba(text, font, colour)
    th, tw = rgba.shape[:2]
    width3d = size * dist
    height3d = width3d * th / tw
    corners3d = np.array([P - right * width3d / 2 + up * height3d / 2, P + right * width3d / 2 + up * height3d / 2,
                          P + right * width3d / 2 - up * height3d / 2, P - right * width3d / 2 - up * height3d / 2])
    src_quad = np.float32([[0, 0], [tw, 0], [tw, th], [0, th]])
    KF = K.copy()
    KF[:2] /= s                                                   # the full-size frame's camera
    span = ["-ss", f"{start:.4f}"] + (["-t", f"{end - start:.4f}"] if end else [])
    dec = subprocess.Popen(["ffmpeg", "-v", "error", *span, "-i", clip, "-vf", f"scale={W}:{H}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    tmp = str(Path(out).with_suffix(".video.mp4"))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", f"{fps:g}", "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "medium",
                            "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    alpha = rgba[..., 3].astype(np.float32) / 255
    col = rgba[..., :3].astype(np.float32)
    drawn, n_f = 0, 0
    try:
        while True:
            buf = dec.stdout.read(W * H * 3)
            if len(buf) < W * H * 3:
                break
            frame = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
            pose = poses.get(n_f)
            if pose is not None:
                pts, z = _reproj(KF, pose, corners3d)
                if (z > 0).all():
                    M = cv2.getPerspectiveTransform(src_quad, pts.astype(np.float32))
                    a = cv2.warpPerspective(alpha, M, (W, H), flags=cv2.INTER_LINEAR)
                    if a.max() > 0:
                        c = cv2.warpPerspective(col, M, (W, H), flags=cv2.INTER_LINEAR)
                        f = frame.astype(np.float32)
                        if shadow > 0:                             # a soft contact shadow so it sits on the surface
                            sh = cv2.GaussianBlur(a, (0, 0), max(2.0, W / 200)) * shadow
                            f = f * (1 - sh[..., None])
                        f = c * a[..., None] + f * (1 - a[..., None])
                        frame = np.clip(f, 0, 255).astype(np.uint8)
                        drawn += 1
            enc.stdin.write(np.ascontiguousarray(frame).tobytes())
            n_f += 1
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0 or n_f == 0:
        raise EditError("could not write the tracked text")
    if has_audio(clip):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, *span, "-i", clip, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
        Path(tmp).unlink(missing_ok=True)
    else:
        Path(tmp).replace(out)
    # the text in the y-up world, for the Fusion Text3D
    F = np.diag([1.0, -1.0, -1.0])
    Rt = np.stack([right, up, n], 1)                             # text x, y, z (z out of its face) in the cv world
    place = {"text": text, "size": float(width3d / max(1, len(text)) * 1.6), "position_gl": [float(v) for v in F @ P],
             "rotation_gl": _euler_xyz(F @ Rt @ F)}
    files = export(res, KF, W, H, fps, out, place)
    return {"out": out, "frames": n_f, "solved": len(poses), "drawn": drawn, "error_px": res["error"] and res["error"] / s,
            "lost_at": res["lost_at"], "plane_share": round(share, 3), "flatness": res["flatness"], **files}


def camera_only(clip: str, out_base: str, fov: float = 69.0, start: float = 0.0, end: float | None = None) -> dict:
    """Solve the camera only and write the exports (no preview)."""
    from .media import info
    i = info(clip)
    W, H = i.width - i.width % 2, i.height - i.height % 2
    s = WORK / max(W, H)
    w, h = int(round(W * s / 2) * 2), int(round(H * s / 2) * 2)
    K = intrinsics(w, h, fov)
    tracks, frames = track(clip, w, h, start, end)
    res = solve(tracks, frames, K)
    KF = K.copy()
    KF[:2] /= s
    files = export(res, KF, W, H, i.fps or 30, out_base)
    return {"frames": frames, "solved": len(res["poses"]), "error_px": res["error"] and res["error"] / s,
            "lost_at": res["lost_at"], "points": len(res["points"]), **files}

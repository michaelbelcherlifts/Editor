"""A creature that complements his pose: read how he stands in the still (MediaPipe pose landmarks), then pick
a real creature in an official pose that answers it, and say where it goes and which way it faces.

Michael (28 Nov 2026): "it needs to complement the pose that I'm doing". The answers, from couples posing
(matching or mirrored poses, eyelines that connect) and trainer-and-partner shots:
- double biceps or a flex: a strong creature in the same flex beside him, mirrored (Machamp, Buzzwole);
- back pose: a creature showing its back too (its back sprite), side by side;
- side pose: a creature in a side stance facing the same way, or facing him;
- arm out (pointing, commanding): a creature in an action pose on the side he points to, facing where he points;
- relaxed or playful: a playful creature beside him (Gengar's grin), facing in toward him.
Each pose is checked against his silhouette, so the one whose shape echoes his wins.
"""

from __future__ import annotations

import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .edl import EditError

POSE_MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/"
                  "float16/latest/pose_landmarker_lite.task")
POSE_MODEL = Path("library") / "models" / "pose_landmarker_lite.task"

KINDS = ("double-biceps", "flex-one", "back", "side", "arm-out", "relaxed")

# His pose -> creatures in official poses that answer it: (dex name, pose, relation). Relations:
# mirror (same pose, other side of him, mirrored), echo (same pose, same facing), face-him, point-to (on the side
# he points to, facing that way), back (its back to the camera too). Poses checked by eye on the official art.
PARTNERS = {
    "double-biceps": [("machamp", "art", "mirror"), ("machamp", "home", "mirror"), ("machamp", "dream", "mirror"),
                      ("buzzwole", "home", "mirror"), ("primeape", "dream", "mirror"),
                      ("bewear", "art", "mirror"), ("conkeldurr", "art", "mirror")],
    "flex-one": [("machamp", "dream", "mirror"), ("primeape", "art", "mirror"), ("buzzwole", "art", "mirror"),
                 ("infernape", "art", "mirror"), ("hitmonchan", "dream", "face-him")],
    "back": [("machamp", "back", "back"), ("buzzwole", "back", "back"), ("lucario", "back", "back"),
             ("charizard", "back", "back"), ("gengar", "back", "back"), ("snorlax", "back", "back")],
    "side": [("hitmonchan", "art", "echo"), ("hitmonchan", "home", "echo"), ("lucario", "home", "echo"),
             ("gallade", "dream", "echo"), ("pangoro", "art", "echo")],
    "arm-out": [("charizard", "dream", "point-to"), ("lucario", "dream", "point-to"), ("garchomp", "dream", "point-to"),
                ("pikachu", "front", "point-to"), ("blaziken", "dream", "point-to"), ("infernape", "dream", "point-to")],
    "relaxed": [("gengar", "art", "face-him"), ("gengar", "dream", "face-him"), ("snorlax", "art", "face-him"),
                ("pikachu", "front", "face-him"), ("machamp", "home", "mirror")],
}


# What he's doing in the still -> creatures that do the same thing (Michael: tongue out wants Lickitung,
# "that's some synergy there", not a creature "just kind of hanging out"). Poses checked by eye.
THEMES = {
    "tongue": [("lickitung", "art", "face-him"), ("lickitung", "dream", "echo"), ("lickitung", "home", "face-him"),
               ("lickilicky", "art", "face-him")],
    "flex": [("machamp", "art", "mirror"), ("machamp", "home", "mirror"), ("buzzwole", "home", "mirror"),
             ("primeape", "dream", "mirror"), ("conkeldurr", "art", "mirror")],
    "punch": [("machamp", "dream", "mirror"), ("hitmonchan", "art", "face-him"), ("hitmonchan", "home", "face-him"),
              ("pangoro", "art", "mirror")],
    "kick": [("hitmonlee", "art", "mirror"), ("hitmonlee", "dream", "mirror"), ("blaziken", "dream", "mirror")],
    "lift": [("gurdurr", "art", "echo"), ("gurdurr", "home", "echo"), ("conkeldurr", "art", "echo"),
             ("machamp", "art", "echo")],
    "eat": [("munchlax", "art", "face-him"), ("munchlax", "dream", "face-him"), ("snorlax", "art", "face-him")],
    "sleep": [("snorlax", "art", "echo"), ("snorlax", "dream", "echo")],
    "hype": [("annihilape", "art", "mirror"), ("primeape", "dream", "mirror"), ("primeape", "art", "mirror")],
    "run": [("rapidash", "art", "echo"), ("rapidash", "home", "echo"), ("arcanine", "art", "echo")],
}


@dataclass
class Pose:
    kind: str
    facing: str = "camera"          # which way his body or face turns on screen: left, right or camera
    points: str | None = None       # left or right: the side his extended arm points to
    hand: tuple[float, float] | None = None
    head: tuple[float, float] | None = None
    feet: tuple[float, bool] | None = None    # floor line under his feet, and whether it is in the picture
    reasons: list[str] = field(default_factory=list)

    def line(self) -> str:
        extra = f", pointing {self.points}" if self.points else ""
        return f"{self.kind} (facing {self.facing}{extra})"


def _model() -> Path:
    if not POSE_MODEL.exists():
        POSE_MODEL.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(POSE_MODEL_URL, POSE_MODEL)
    return POSE_MODEL


def landmarks(rgb):
    """The 33 body landmarks of the person in the picture as (x, y, visibility) in pixels, or None."""
    try:
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision
        import numpy as np
    except ImportError:
        raise EditError("reading his pose needs MediaPipe; run `uv sync --extra people`") from None
    det = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(_model())), running_mode=vision.RunningMode.IMAGE))
    H, W = rgb.shape[:2]
    with det:
        r = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
    if not r.pose_landmarks:
        return None
    return [(p.x * W, p.y * H, p.visibility if p.visibility is not None else 1.0) for p in r.pose_landmarks[0]]


# landmark numbers
NOSE, L_SH, R_SH, L_EL, R_EL, L_WR, R_WR, L_HIP, R_HIP = 0, 11, 12, 13, 14, 15, 16, 23, 24


def classify(lm) -> Pose:
    """His pose from the landmarks. Left and right are on screen."""
    import math
    nose, ls, rs, le, re_, lw, rw, lh, rh = (lm[i] for i in (NOSE, L_SH, R_SH, L_EL, R_EL, L_WR, R_WR, L_HIP, R_HIP))
    sh_w = abs(ls[0] - rs[0])
    torso = abs((ls[1] + rs[1]) / 2 - (lh[1] + rh[1]) / 2) or 1
    head = (nose[0], nose[1])
    why = []
    # his own left shoulder shows on the right of the picture when he faces the camera
    back = ls[0] < rs[0] - sh_w * 0.2 and nose[2] < 0.6
    if back:
        why.append("his left shoulder is on the left of the picture and his face is hidden")
        kind = "back"
    else:
        kind = None
    up = [w[1] < s[1] - torso * 0.05 for w, s in ((lw, ls), (rw, rs))]
    elbows_out = [abs(e[0] - s[0]) > sh_w * 0.35 for e, s in ((le, ls), (re_, rs))]
    out = []
    for w, e, s, side in ((lw, le, ls, "right"), (rw, re_, rs, "left")):
        reach = math.hypot(w[0] - s[0], w[1] - s[1])
        straight = reach > math.hypot(e[0] - s[0], e[1] - s[1]) * 1.6
        level = abs(w[1] - s[1]) < torso * 0.45
        far = abs(w[0] - s[0]) > torso * 0.7
        if straight and level and far:
            out.append("right" if w[0] > s[0] else "left")
    if kind is None:
        if all(up) and any(elbows_out):
            kind = "double-biceps"
            why.append("both hands above his shoulders, elbows out")
        elif out and not any(up):
            kind = "arm-out"
            why.append("one arm straight out at shoulder height")
        elif any(up):
            kind = "flex-one"
            why.append("one hand above his shoulder")
        elif sh_w < torso * 0.55:
            kind = "side"
            why.append("shoulders narrow against his torso: turned side on")
        else:
            kind = "relaxed"
    # which way he turns: the nose against the shoulder middle
    mid = (ls[0] + rs[0]) / 2
    turn = (nose[0] - mid) / max(sh_w, 1)
    facing = "camera" if abs(turn) < 0.12 or kind == "back" else ("right" if turn > 0 else "left")
    pose = Pose(kind, facing, reasons=why, head=head)
    if kind == "arm-out" and out:
        pose.points = out[0]
        w = lw if (lw[0] > ls[0]) == (out[0] == "right") else rw
        pose.hand = (w[0], w[1])
    return pose


def face_share(rgb) -> float | None:
    """How much of his head shows face rather than hair (the segmenter's face-skin and hair classes): low when
    his back is to the camera, which the body landmarks can't tell (they assume he faces the camera)."""
    try:
        import numpy as np
        from .people import _segmenter
        mp, seg = _segmenter(False)
        with seg:
            r = seg.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
            hair = (np.squeeze(r.confidence_masks[1].numpy_view()) > 0.5).sum()
            face = (np.squeeze(r.confidence_masks[3].numpy_view()) > 0.5).sum()
    except (EditError, IndexError):
        return None
    return float(face / max(face + hair, 1))


def floor_line(lm, height: int) -> tuple[float, bool]:
    """Where his feet meet the floor (the lowest of heels and toes), and whether that is in the picture. Points
    below the frame are still estimated by the landmarker, so a close shot gives the floor below the picture."""
    feet = [lm[i] for i in (27, 28, 29, 30, 31, 32)]
    y = max(p[1] for p in feet)
    seen = y < height * 0.995 and sum(p[2] for p in feet) / len(feet) > 0.5
    return float(y), bool(seen)


def read_pose(rgb, kind: str | None = None) -> Pose:
    """His pose in the picture; `kind` overrides what it reads (one of KINDS)."""
    if kind and kind not in KINDS:
        raise EditError(f"his pose is one of {', '.join(KINDS)}")
    lm = landmarks(rgb)
    if lm is None:
        return Pose(kind or "relaxed", reasons=["no body landmarks found"])
    pose = classify(lm)
    pose.feet = floor_line(lm, rgb.shape[0])
    share = face_share(rgb) if not kind else None
    if share is not None and share < 0.5 and pose.kind in ("side", "relaxed", "flex-one"):
        pose.kind, pose.facing = "back", "camera"
        pose.reasons.append("more hair than face shows: his back is to the camera")
    if kind:
        pose.kind = kind
        pose.reasons.append("pose given")
    return pose


def silhouette_match(creature_alpha, his_mask, mirror: bool = True) -> float:
    """How much the creature's outline echoes his (0 to 1): both scaled to the same box and overlaid, his
    mirrored when the creature stands as his mirror image."""
    import cv2
    import numpy as np
    ys, xs = np.nonzero(his_mask > 0.5)
    if len(xs) < 20:
        return 0.0
    his = his_mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1] > 0.5
    if mirror:
        his = his[:, ::-1]
    cy, cx = np.nonzero(creature_alpha)
    if len(cx) < 20:
        return 0.0
    cr = creature_alpha[cy.min():cy.max() + 1, cx.min():cx.max() + 1]
    # compare the top two thirds (head and arms say the pose; legs are usually cut or hidden)
    size = (24, 32)
    a = cv2.resize(his.astype(np.uint8), size, interpolation=cv2.INTER_AREA)[:22] > 0
    b = cv2.resize(cr.astype(np.uint8), size, interpolation=cv2.INTER_AREA)[:22] > 0
    inter, union = (a & b).sum(), (a | b).sum()
    return float(inter / union) if union else 0.0

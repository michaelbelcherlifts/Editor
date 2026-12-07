# Keyframed moves (`stylebrain keyframe`)

One engine for every keyframed move on Michael's checklist: scale, position, rotation, opacity, speed, masks and
effect parameters. Code: `src/stylebrain/moves.py`. Presets: `src/stylebrain/data/moves.json` (45). Arsenal kind
`move` (`library/arsenal/moves.json`), so the dashboard's Effects page shows each one with a hover preview.

## Use

    uv run stylebrain keyframe-list
    uv run stylebrain keyframe CLIP --out OUT.mp4 --preset crash-zoom --at 2.4
    uv run stylebrain keyframe CLIP --out OUT.mp4 --preset beat-pulse --beats auto
    uv run stylebrain keyframe A.mp4 --next B.mp4 --out OUT.mp4 --preset whip-in-right --at 3.1
    uv run stylebrain keyframe CLIP --out OUT.mp4 --preset freeze-zoom --at 1.8 --fusion freeze.setting
    uv run stylebrain keyframe CLIP --out OUT.mp4 --keys '{"scale": [[0, 1, "back"], ["5f", 1.25]], "rot": [[0, 0], ["5f", 3]]}'

- `--at` is when the move starts; `--stretch 2` makes its timing twice as long; `--strength 0.5` halves how far it
  goes (zoom, shake, tilt, blur...).
- `--beats 1.0,1.5,...` or `--beats auto` (read from the clip's own sound) for the moves that pulse.
- `--next CLIP` makes a move a transition: the first clip plays up to the move, the next clip shows under (or moves
  in over) it, then plays on. The sound switches clips at the move.
- A re-timed move (freeze, reverse, ramps, stutter) is silent through the move; the sound picks up in sync after it.
  Lay a hit, whoosh or riser over it (the arsenal entry names one).
- Moves with `follow` (crash-zoom-face, track-zoom, reframe-follow, freeze-zoom, spotlight-follow) find him with the
  person mask on every frame and smooth it. With two people in frame it sits between them (the centre of the mask).

## Keys

A track is a list of `[time, value, ease]`; time is seconds from the move's start or `"4f"` for frames. The ease
shapes the stretch from that key to the next: `linear`, `in`, `out`, `inout`, `back` (overshoot and settle), `hold`
(keep the value, then jump), `bezier:x1,y1,x2,y2` (Resolve's curve handles).

Tracks: `scale`, `x`, `y`, `rot`, `anchor_x`, `anchor_y`, `lock`, `mblur`, `blur`, `rgb`, `exposure`, `sat` (0..1:
never a saturation boost, the engine refuses one), `glow`, `flash`, `opacity`, `spot`, `spot_r`, `echo`, `speed`.

Generators: `shake` (amp, rot, freq, decay, from, to), `pulse` (track, amount, len, on the beats or `every`),
`stutter` (from, to, chunk, times).

## Shaped reveals into the next clip (round 94)

The `wipe` track (0..1) reveals the next clip through a `shape`: `luma` (brightest parts first), `circle` (from him
with `follow`), `diamond`, `star`, `heart`, `left`, `right`, `up`, `down`, `clock`, `bars`, `split` (a hard
divider with a `line` colour) or `person` (through his body first, then out from his edge). Presets: luma-fade,
iris-circle, iris-diamond, star-reveal, heart-reveal, wipe-left/right/up, clock-wipe, blinds, person-reveal,
split-slide, plus shake-blend (a decaying shake while it dissolves) and flash-cut (out of a white-out). They all
need `--next`. They have no Fusion paste: each preset's `resolve` names the Edit page transition that matches.

## Time-lapse and stabilising

    uv run stylebrain timelapse CLIP --out OUT --speed 8 [--blend 0..1]
    uv run stylebrain stabilise CLIP --out OUT [--mode lock] [--smooth 1.0] [--max-zoom 1.25]
    uv run stylebrain hyperlapse CLIP --out OUT --speed 8

Stabilising finds each shot (a cut starts a new one) and steadies it on its own, zoomed only as far as it must
(up to `--max-zoom`; past that the edges are mirrored and it says so).

## In DaVinci

`--fusion FILE.setting` (or `keyframe-fusion --preset ... --at ...` without a clip) writes the same keys as Fusion
tools, a key on every frame: TimeStretcher (speed), Trails (echo), Transform (scale, position, rotation, pivot,
motion blur), Blur, BrightnessContrast (exposure, saturation, flash, opacity), SoftGlow, and an inverted EllipseMask
spotlight. Open the clip's Fusion page, paste (Ctrl+V), wire MediaIn1 into the first Move node and the last one into
MediaOut1. RGB split has no Fusion tool here: key ResolveFX Chromatic Aberration on the colour page.

Not yet checked in his Resolve: the pasted comp. The baked clips were checked on his bench footage (7 Dec 2026).

## Checklist items this covers

Freeze-frame cuts, bezier time curves, reverse, freeze with zoom, stutter, crash zoom, virtual camera moves, tracking
zoom, zoom-out reset, beat pulse, ease-out and overshoot zooms, slide-ins, dutch tilt, spin, camera roll, flash
frames, cross-dissolve control, ghost echo, ramp into a whip, freeze-hold, rewind-replay, slow-mo snap, spotlight
following him, RGB split, blur, glow and grade ramps.

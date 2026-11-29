# Hook timing: what happens in the first second

Round 16. Measured on the creator study: 232 Shorts from 11 creators
(`data/creator-study/records/`). Each Short's reach is ranked against the same
creator's other Shorts, so a big channel doesn't outweigh a small one.

## The numbers

| first-second habit | how common | link with reach (within creator) |
|---|---|---|
| text on screen on frame 1 | 63% of Shorts | **rho +0.22, p 0.0009**: the clearest hook signal in the study |
| cuts in the first 3 s (more of them) | median 0 | rho +0.14, p 0.035 |
| first cut inside 1.5 s | 12% (27 Shorts) | median reach rank 0.62 against 0.50 for the rest, p 0.048 |
| first word after 0.5 s | 19% of the Shorts with speech (37 of 197) | none: median reach rank 0.52 against 0.52, p 0.88 |
| when the first word comes (as a number) | median 0.0 s, 90th percentile 3.4 s | none: rho -0.04, p 0.58 |

What it says:

- **Put text on frame 1.** This is the habit that goes with reach most
  clearly. It agrees with the hook research in `library/hooks/`.
- **A change in the first 1.5 s helps a little.** Only 1 in 8 reference
  Shorts cuts that early, so it stands out. This counts cuts only, not
  overlays (see `first_change_text`).
- **A short silence before the first word doesn't hurt.** Shorts whose first
  word comes after 0.5 s did as well as the rest. What usually fills that
  half second is a picture that is already doing something: a lift under
  way, or text on screen.

Limits: this shows things that go together, not cause and effect. There are
11 creators and 232 Shorts, and the timings come from the study's
frame-and-transcript scan (about 0.2 s resolution).

## What changed in the hook check

- `dead_air` is now a note, not a problem, when the first meaningful word
  comes by 1.0 s with nothing before it. Filler before the first word ("so
  um hey guys") or a wait over 1.0 s is still flagged as a problem.
- The "no text hook on frame 1" problem now cites this measurement.

## For his reels

1. Text hook on frame 1, 3 to 8 words, in the hook slot (`placement`).
2. Start mid-lift or mid-sentence. If the first word comes a beat late
   because the bar is already moving, leave it.
3. If the edit allows, put a cut or punch-in before 1.5 s. A text pop counts
   as a change for the viewer, though the study only measured cuts.

## The house look

Frame 1 in the pixel look is the dialogue box already open with the hook
typing, or a battle-start flash into the first shot. The box is the text
hook, so it needs to be readable on frame 1 (`step_pop` or a box that is
already open, not a slow `typewriter` build; see
[text-animation.md](text-animation.md)).

## Next to measure

- Hook text length (words on frame 1) against reach, from frame sheets.
- The same table on his own Instagram reels once there are 30 or more.

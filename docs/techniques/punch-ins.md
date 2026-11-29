# Punch-ins and zooms

How often do the reference creators punch in (a cut to the same shot scaled up) or zoom
slowly, and what do they do instead?

## Measured (round 10, 29 Nov 2026)

**Slow zooms**, from the creator study (229 Shorts; a "zoom" is a steady scale change
without a cut, sampled 8 times a second):

| creator | Shorts with any slow zoom |
|---|---|
| Good Good, Japes (golf) | 50 to 60% |
| Tren Twins, Solid Heaston | 35 to 40% |
| Alex Eubank, Chris Bumstead, MekLuvin, Noah Anderson, Jun Yuh | 8 to 15% |
| Vince Wilkinson, Luka Hocevar, Young Dalt | 0 to 4% |

Across all 229 Shorts, 19% have any slow zoom. A zoom lasts 1 s at the median (p90 3 s).
It starts a median of 3 s after the last cut, mostly in the second half. Within each
creator, zooms do not go with reach (rho -0.08, p 0.53, n 63).

**Punch-ins**: `data/technique-research/punchin.js` (new) compares each cut's new frame
with the last frame before it, scaled 1.1x to 2x and anchored at the centre or any edge,
in both directions. I checked it first on a made-up clip with a 1.5x punch-in, played in
headless Chromium. It found the punch-in as +1.5x (error 5.4 against 25 for a plain
cut), and it did not flag the two real cuts.

| Short | cuts | punch-ins | same-framing jump cuts | what replaces them |
|---|---|---|---|---|
| Jeff Nippard, "Everyone Is Confused About Shoulder Training" (12M) | 18 | 0 | about 7 | cuts to b-roll and graphics |
| Noah Anderson, "Can I eat 5,000 calories in one day?" | 20 | 0 | 0 | a new shot every 2 to 5 s |
| MekLuvin, "Testing if Gymbros Lie" (3.9M) | 7 | 0 clear (1 possible, +1.7x on a moving subject) | 0 | handheld street shots |

- **The digital punch-in is rare here.** None of the 45 cuts was a clear punch-in. The
  "punch in on every sentence" talking-head habit is not what these creators do.
- **They cut to a new picture instead**: b-roll, another angle, a new place.
- **Jump cuts in the same framing are fine under voice.** About 7 of Nippard's 18 cuts
  remove a pause without changing the framing. The voice carries the cut (round 1).
- **Slow zooms are a golf and storytelling tool.** Among the lifters, only a few Shorts
  use them.

Caveats: 3 Shorts for punch-ins. The detector misses a punch-in combined with a big
movement of the subject. The zoom counts come from the study's detector, which sees
only slow, steady zooms.

## What the editor does

`review` used to suggest "a punch-in, graphic or b-roll" to break up a long shot. It now
puts b-roll or another angle first, then a graphic, and says why. `reframe` still makes
punch-ins when Michael asks for one. Autopilot adds none.

## In the house pixel RPG look

A pixel zoom is a game-camera move, not a camera trick. Use it as the "encounter"
transition, where the picture snaps in by whole pixel steps, once per video at most.
For pacing, cut to a new shot as the reference creators do.

## Next to measure

- Punch-ins on Instagram Reels talking heads (Adam Yu), where the habit may be more common.
- Anchor each punch-in on the face (MediaPipe) to tell a deliberate punch-in from a
  reframe.

# Speed ramps

How fast, how slow, how long the change takes, and where the slow part lands.
Frames are at 30 fps.

## The numbers editors use (round 5, 28 Nov 2026)

These come from editing guides, not from measuring reference videos (no guide gives a
ramp length in frames, so those numbers are still to measure):

| part | value | source |
|---|---|---|
| slow section | 20 to 50% speed; 10 to 15% for extreme slow motion; toward 0% for a freeze | tryuncle (Resolve 21 guide) |
| fast section (whip into the next shot) | 300 to 600%; 1000%+ in velocity edits | tryuncle; Creative Video Tips |
| app range | 0.1x to 10x (CapCut curve), 0.25x to 4x (Kapwing) | CapCut; Kapwing |
| settling back to 100% after a whip | "a second or so" | tryuncle |
| approach to a freeze | a second or two before the frame | tryuncle |
| clean slow motion without repeated frames | speed ≥ timeline fps ÷ filmed fps (30 on 60 fps = 50%; 24 on 30 = 80%) | Creative Video Tips |

Shape and placement:

- Ease, never step. Resolve 21's retime curve uses Bézier easing, and the default
  speed points are already eased.
- Uneven ramps: drop into slow motion sharp and short, and come back out gently
  and long. A sharp drop makes the hit land; a slow return lets the moment breathe.
- The slow section starts just before the action, and the second speed point sits
  where the action peaks (the lockout, the pose, the catch). To music, put it on
  the beat or the drop.
- A speed-up loses natural motion blur. In Resolve, add Vector Motion Blur in
  Fusion and keyframe its blend to 1.0 in the fast parts and 0.0 in the slow ones.
  Pair a whip with a whoosh (see [sound-and-cut-timing.md](sound-and-cut-timing.md)
  for landing the sound's peak on the frame).

## What the editor does

`stylebrain speed --from A --to B --speed S --ramp R` bakes the stretch with the speed
easing from 1x to S over R source seconds, holding, then easing back. The speed
changes smoothly in source time, so there are no steps.

New: `--ramp-out` sets the way back separately. The editing guides' sharp-in,
gentle-out shape for a lift or a pose:

    uv run stylebrain speed --from 0:04.2 --to 0:06.0 --speed 0.35 --ramp 0.15 --ramp-out 0.5

Keep to the frame-rate rule above: on 60 fps footage, 0.5x is clean. Below that,
add `--smooth` (motion interpolation) or accept repeated frames.

A velocity edit (fast, slow on the hit, fast) is two or three commands: `--speed 2`
on the run-up, a sharp ramp into `--speed 0.3` at the peak, and back to 1x.

## In the house pixel RPG look

A slow-motion hit is the "critical hit" moment. Ramp in sharp (about 0.15 s), hold the
peak, and land the pixel pop-up or HP bar on the slowest frame. Then ease out over
about half a second while the text box types. A whip speed-up into the next shot works
like a battle transition: put the transition's covered frame on the fastest frame.

## Measured on Shorts (round 25, 29 Nov 2026): not found yet

- **Script:** `data/technique-research/rampfind.js`, pasted into a YouTube
  Shorts page in the browser pane. Run `await rfrun(36)`, then check each
  candidate by eye with `await rfstrip(t0, t1)`, which lays 8 frames across the
  top of the page for a screenshot.
- **What it reads:** how much the picture changes from one new frame to the
  next, inside each shot. A slow stretch is one where that falls under 40% of
  the shot's busy level for a quarter second or more. The ramp in is the time
  it takes to fall from 80% to 40%. The ramp out is the time to climb back to
  80%. Frames shown twice (slow motion made by doubling 30 fps frames) are
  counted separately, and player stalls are left out.
- **Check:** in headless Chromium, a texture ramping to 0.3x over 0.2 s,
  holding 0.8 s and easing back over 0.5 s read a ramp in of 0.15 to 0.20 s,
  a slow stretch of 0.80 s and a ramp out of 0.33 s (to 80% speed). One second
  of doubled frames was found, but read as 1.3 s long.

Three gym edits were read: "How I make CINEMATIC gym videos" (`gNrhEse-yrg`,
1.8M views), an aesthetic gym edit (`sUk5Tc4LLac`) and a deadlift motivation
edit (`CMUDOa5V-q4`). The script flagged 11 slow stretches. Three were checked
frame by frame, and none was a speed ramp:

- a cut into a calmer shot that the cut finder missed (two dark shots);
- a hand moving fast onto the bar, then settling;
- a fade to black under a text card.

So the picture alone cannot tell a ramp from a move that simply ends. The
cinematic B-roll Short plays its shots in steady slow motion from start to
cut (24 fps, shots 0.9 to 1.8 s), with no ramp inside them.

The ramp lengths above still come from editing guides, not from measurement.
The editor's defaults have not changed.

## Ramps in labelled velocity edits (round 71, 5 Dec 2026)

Round 25 could not tell a ramp from a move simply ending. This round ran
`rampfind.js` on edits whose titles say they are speed ramp or velocity edits,
and on two Shorts with no ramps as a control. Screenshots of the browser pane
come back grey while it is hidden, so nothing here is checked by eye; the
control stands in for that.

| video | read | candidates | entered in 0.2 s or less |
|---|---|---|---|
| "INNER BEAST, GYM, #Speedramp" (`QRAI5GHqx_w`) | 36 s | 5 | 4 |
| "Gym, Speedramp with Final Cut Pro" (`ThiZ6mGkuVI`) | 34 s | 2 | 2 |
| Aaron Vaisagano, velocity gym edit (`sLH9FVQs24s`) | 34 s | 5 | 3 |
| "Velocity style Jim" (`7byGDiK0P6g`) | 14 s | 1 | 0 |
| "velocity edit with some effects" (`pkM9hLo72AY`) | 21 s | 3 | 1 |
| control: Vince Wilkinson, "go to the gym" (`4G5xzjPOJvk`) | 36 s | 5 | 0 |
| control: Ryan Trahan, "awww" (`k_bIJIvZZoQ`) | 36 s | 2 | 1 (a freeze at the end) |

- **The slow-stretch test alone does not separate them:** the control had as
  many candidates a minute as the ramp edits.
- **How fast the picture slows does.** In the ramp edits, 10 of 16 candidates
  fall from full motion to under 40% in 0.2 s or less (4.3 a minute). In the
  controls, 1 of 7 does (0.8 a minute), and the natural ones take 0.25 to 1.2 s.
  `rfana()` now flags these as `fastIn`.
- **The fast-entry ramps:** in 0.04 to 0.19 s, median 0.12 s (about 4 frames at
  30 fps); slowed to about a quarter of full motion (depth 0.19 to 0.35, median
  0.26); held 0.26 to 2.6 s, median 0.35 s; and out again in 0 to 1.07 s, median
  0.12 s (9 with a measured way out).

So in velocity edits the way out is as sharp as the way in, unlike the guides'
"gentle and long" return (round 5). Both shapes are real choices: snap out for
a velocity edit cut to a beat, ease out for a single hit that should breathe.

For the editor: `--ramp 0.12 --speed 0.25` matches the measured drop, and
`--ramp-out 0.12` the velocity return. The pixel-look "critical hit" (in about
0.15 s, out over about 0.5 s) stays as written; it is the breathing version.

Caveats: 5 amateur edits, 25 to 30 fps uploads, not Michael's reference
creators; depth is motion, which only roughly tracks speed.

## Do the reference creators ramp? (round 72, 5 Dec 2026)

The round 71 `fastIn` test (motion falls to under 40% in 0.2 s or less) on 8
Shorts from three of Michael's reference creators, 36 s read each at most:

| creator | Shorts | seconds read | fastIn | a minute |
|---|---|---|---|---|
| Chris Bumstead (`YZ3VRRuEQvw`, `gxYvt0OHe5g`, `DrqOwpJEs0w`) | 3 | 85 | 5 | 3.5 |
| Alex Eubank (`2XL40ctpfzk`, `z4BtkXmcxvs`, `-Xqzehm_sQ4`) | 3 | 81 | 0 | 0 |
| Vince Wilkinson (`lZMthPkArhk`, `FaNQ3cC4hws`, plus `4G5xzjPOJvk` from round 71) | 3 | 85 | 0 | 0 |

For comparison: velocity edits 4.3 a minute, the no-ramp controls 0.8.

- **Only Chris Bumstead ramps**, at about the rate of a velocity edit. Alex
  Eubank and Vince Wilkinson cut between shots at normal speed.
- **His ramps are the cinematic shape:** in 0.10 to 0.17 s, to about a quarter
  to a third of full motion (depth 0.20 to 0.35), held 0.3 to 1.1 s, and out
  over 0 to 1.66 s, median 0.43 s. That is the guides' sharp-in, gentle-out
  shape, where the velocity edits in round 71 snapped out in 0.12 s.
- 3 of his 5 come with doubled frames (14 to 25% of new pictures held), the
  mark of slow motion made from 30 fps footage, which backs them being real.
  Still not checked by eye.

So for Michael's reels the editor's present default holds: `--ramp 0.15
--ramp-out 0.5` is the Bumstead shape for a single hit; `--ramp-out 0.12` is
for a velocity montage cut to a beat. A talking or skit reel in the style of
Vince or Alex needs no ramps at all.

House look: the critical-hit beat (in about 0.15 s, out over about 0.5 s)
matches the Bumstead shape, so it stays as written.

## Instagram: Dylan Turner and Adam Yu (round 74, 5 Dec 2026)

The same `fastIn` test on 6 Instagram reels, played at 1x in the browser pane:

| reel | seconds | cuts | slow candidates | fastIn |
|---|---|---|---|---|
| Dylan Turner `DgedrZMzqRx` (glasses-camera POV) | 36 | 5 | 2 (in over 0.33 and 0.79 s) | 0 |
| Dylan Turner `DgdPk1cBOvL` (to music) | 22 | 1 | 0 | 0 |
| Dylan Turner `DgbxFvShG9U` (glasses-camera POV) | 36 | 1 | 2 (in over 0.55 and 0.93 s) | 0 |
| Adam Yu `DgfblRlgwlY` (montage) | 13 | 12 | 0 | 0 |
| Adam Yu `DfkVT1jAiIM` (montage) | 12 | 6 | 0 | 0 |
| Adam Yu `DecvkXiOCsk` (montage) | 14 | 8 | 1 | 1 (in 0.08 s to 0.1 of full motion, held to the end of the shot: a freeze or a stop, not a ramp back out) |

- **Neither ramps.** Dylan's slow stretches all fall over 0.3 to 0.9 s, the
  natural slowing of a person moving (round 71's controls took 0.25 to 1.2 s).
- **Adam Yu's montages cut too often to ramp:** shots of about a second, and
  the test skips any shot under 1 s. His one fast drop is a stop at the end
  of a shot with nothing after it.

Across rounds 72 and 74, Chris Bumstead is the only one of five reference
creators who speed ramps. Michael's montages can ramp for a single lift
moment, and his talking or gym-moment reels need none.

## A powerlifter: Russel Orhii (round 96, 7 Dec 2026)

Does an elite powerlifter, the closest reference to Michael, slow his lifts down? The
`fastIn` test (`rampfind.js`, first 36 s) on five of Russel Orhii's latest lift Shorts:

| Short | kind | shots | fastIn | a minute | other slow stretches |
|---|---|---|---|---|---|
| "ALL TIME SQUAT PR!" (P6Yla6ymPNM, 37K) | one PR squat | 1 | 0 | 0 | 1, entered over 1.25 s (setup, the lifter pausing) |
| "Idk if 771lbs has ever moved this fast" (XkWSxLeX4lU, 45K) | one heavy squat | 1 | 0 | 0 | 1, entered over 0.95 s |
| "Pull game still strong" (hfzdcCferpY, 12K) | one deadlift | 1 | 0 | 0 | 1, entered over 0.42 s (lockout) |
| "Deadlift feels good again" (6IHdpgVpABo, 75K) | deadlift day montage | 16 | 5 | 8.4 | 2 |
| "Back on it!!" (5AHrs1yEQnY, 15K) | squat day montage | 17 | 2 | 3.3 | 1 |

For scale: velocity edits 4.3 a minute, Chris Bumstead 3.5, the no-ramp controls 0.8.

- **The PR itself plays at true speed, in one take.** None of the three single-lift
  Shorts slows down: the bar speed is the point ("has ever moved this fast"), and a
  slowed PR would hide it. Their slow stretches fall over 0.4 to 1.25 s, which is the
  lifter pausing or locking out, not a ramp.
- **The training-day montages ramp**, at or above velocity-edit rates. The candidates
  snap in (0.05 to 0.17 s) and mostly snap back out (0.08 s in 4 of 5 on the deadlift
  montage), the velocity shape of round 71, not the Bumstead cinematic ease-out. No
  doubled frames, so if real they were filmed at 60 fps or more. Not checked by eye
  (the pane draws grey while hidden), so read the montage numbers as candidates.
- A deadlift lockout did not trip `fastIn` (0.42 s fall), so the test is not simply
  catching bars stopping.

For the editor and Michael's reels: show a PR or a max attempt whole and at real speed
(the house rule already says a lift is shown whole); keep ramps for the training-day
montage around it, `--ramp 0.15 --ramp-out 0.12` for the snap shape. Caveat: one creator,
five Shorts, 2.2 minutes read.

House look: a PR stays plain footage under the pixel HUD (HP bar, level-up after the
lockout); the critical-hit ramp belongs to the montage hits, not the PR rep.

## Gym-challenge Shorts: MekLuvin (round 100, 7 Dec 2026)

`rampfind` on five MekLuvin stranger-challenge Shorts (first 60 s each, 4.1 minutes in
all; raw numbers in `data/technique-research/rounds/r100.json`):

- **5 fast-in candidates in 4.1 minutes** (about 1.2 a minute; 0, 0, 1, 1 and 3 per
  Short), against Chris Bumstead's 3.5 a minute (round 72). Not checked by eye; round 71
  found about 1 in 7 fast-in candidates on a no-ramp control is false. So at most a
  light ramp on a lift now and then, which fits round 74's finding that story
  creators barely ramp.
- **Three of the five (the 2.6M, 1M and 496K ones) repeat one frame in five** (held
  share 0.20 to 0.21, a doubled frame every 0.4 to 0.9 s through the whole Short). That
  is footage shot at 24 fps placed on a 30 fps timeline, not slow motion; the other
  two are a clean 30 fps. Don't read a steady 20% held share as a ramp: `rfana` now
  says so (`pulldown`).

## Next to measure

- Check the round 71 `fastIn` candidates by eye (rfstrip) once the browser
  pane is visible, and run `fastIn` on the reference creators' montages.
- The Tren Twins' Instagram montages (their handle is not @thetrentwins, which
  is a private placeholder; find the right one first).

## Sources

- tryuncle, How to speed ramp in DaVinci Resolve (updated for Resolve 21.0.2, July 2026).
  https://tryuncle.com/learn/davinci-resolve/how-to-speed-ramp-in-davinci-resolve
- Creative Video Tips, Speed ramp with motion blur in DaVinci Resolve.
  https://creativevideotips.com/tutorials/speed-ramp-with-motion-blur-in-davinci-resolve
- CapCut, How to do velocity on CapCut. https://www.capcut.com/resource/how-to-do-velocity-on-capcut
- Kapwing, How to use the speed ramp effect. https://www.kapwing.com/resources/how-to-use-the-speed-ramp-effect/

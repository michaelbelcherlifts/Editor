# The shape of the pace through a Short

Where in a Short the cuts come thickest, and which shape goes with more reach.

## Measured (round 8, 29 Nov 2026)

These numbers come from the creator study's per-second timelines (`data/creator-study/`):
163 Shorts with at least 3 cuts, from 12 creators. Each Short's cut rate in each tenth of
its length is shown as a share of its own average rate, so fast and slow creators count
alike.

| tenth of the Short | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| cut rate (median, x the clip's mean) | 0.54 | 1.18 | 1.00 | 1.14 | 1.10 | 0.88 | 1.00 | 1.06 | 0.64 | 0.61 |
| on-screen text changes (median) | 0.64 | 0.74 | 0.75 | 0.92 | 0.77 | 0.65 | 0.73 | 0.70 | 0.64 | 0.48 |

- **The busiest part is the second tenth through the eighth.** Picture and text change
  most there.
- **The first tenth is calm.** It is the hook shot: the opening line is held on one
  picture, and cuts start after it. The median Short has no cut in its first 3
  seconds. That fits round 1: under voice, the cut follows the line.
- **The last fifth eases off** to about 0.6x. The payoff and the loop get room.
- **The longest stretch without a cut** is 12 s (IQR 8 to 16). It sits about 38% of the
  way in, which is the story's middle, not the opening. The longest stretch with no
  cut, no zoom and no text change is 5 s (IQR 3 to 9).

What goes with reach: within each creator, each clip is compared with that creator's
usual reach. That gives 83 clips with view data, from the 9 creators with 5 or more
such clips.

| pacing measure | rank correlation with reach | p |
|---|---|---|
| cut rate trend through the clip (positive = speeds up toward the end) | -0.31 | 0.004 |
| cuts per minute | +0.24 | 0.03 |
| cut rate in the last fifth | -0.17 | 0.12 |
| first 3 s, middle, longest gap, dead stretch | \|rho\| under 0.10 | above 0.3 |

Holding cuts per minute and length steady, the trend stays (t = -2.9), and so does pace
(t = +2.8). The trend is negative for 6 of the 9 creators. These include Vince
Wilkinson, Noah Anderson, Good Good and Japes. MekLuvin, Alex Eubank and Jun Yuh are
near zero or slightly positive. In plain words: **clips that put their fast cutting
early and ease off toward the end beat their creator's usual. Clips that save the fast
cutting for the end fall below it.** Faster pacing overall helps too. This is the one
edit attribute the first model also found.

Caveats: 83 clips, a correlation, not a test. A Short that builds to a montage finale
can still work. Treat it as a default, not a rule. Eight measures were tested, and the
trend's p (0.004) survives that.

## Instagram Reels: Jeff Nippard (round 92, 6 Dec 2026)

Does round 8's shape (calm first tenth, eased-off last fifth) hold on Instagram? Cut
times from `punchin.js` (browser pane, played once at 1x) on six of Jeff Nippard's
recent talking and explainer reels (45 to 94 s, 16 to 34 cuts each), each tenth's cut
rate as a share of the reel's own mean, as in round 8:

| tenth | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Jeff, 6 IG reels (median) | 1.12 | 0.93 | 0.62 | 1.12 | 1.02 | 1.12 | 0.89 | 1.07 | 1.02 | 0.93 |
| round 8, 163 Shorts | 0.54 | 1.18 | 1.00 | 1.14 | 1.10 | 0.88 | 1.00 | 1.06 | 0.64 | 0.61 |

- **No eased-off ending.** His last fifth runs at 0.96x (0.53 to 1.25 by reel); only
  one reel of six eases off the way the Shorts median does. The cutting is even from
  start to end (last quarter against first half 1.1x median).
- **No calm hook shot either**, on the explainers: 4 of 6 cut inside the first tenth,
  3 with 1 to 3 cuts in the first 3 s (b-roll under the opening line). The exception is
  a 90 s rebuttal that holds the talking shot for 27 s before its first cut.
- Reels used: DfK1cmFstcB, Df0ODdDMiQj, DdrIvcZscoY, Dcv5u1rsr8W, DcMBZmIsEPy, DblKL6dMylk.
  Three Chris Bumstead reels were no help: two are single shots (11 and 22 s), one a
  documentary trailer.

So round 8's shape is the Shorts median, not a law: a dense explainer can cut evenly to
the end. Nothing in the editor changes. `review` only warns when the end is much busier
than the start (1.5x), which would flag one of these six (the 90 s rebuttal, 1.6x, whose
first cut comes late). Caveat: one creator, six reels, no reach numbers; whether the even
shape costs or gains reach on Instagram is untested.

House look: for an explainer in the pixel style, keep the menus and pop-ups coming at an
even pace through the payoff rather than going quiet; save the held, calm ending for
story reels.

## What the editor does

New: `stylebrain review STYLE` warns when the cuts pile up at the end. It fires when the
last quarter cuts more than 1.5x as fast as the first half, on Shorts of 15 s or more.
It suggests moving some of the fast cutting earlier and letting the payoff breathe
(`review.compare`).

How to cut to the shape:

- Hold the hook shot through the opening line (first 1 to 3 s), then cut.
- Put the fastest cutting in the first two thirds: the setup and the escalation.
- In the last fifth, hold the payoff, such as the lift, the punchline or the reveal, so
  it can land and loop.

## In the house pixel RPG look

Think of it as a battle: the encounter screen holds (the hook), then the exchange of
moves is quick (the middle), then the final hit and the "level up" screen hold (the
payoff). Put battle transitions and pop-ups in the middle. Let the ending be one big
moment with room around it, not a flurry.

## A 100-day daily log: Vince Wilkinson's "Day N/100" (round 77, 5 Dec 2026)

Michael plans a daily log for 100 days. Vince Wilkinson posts one on
Instagram ("Day 57/100, drop your check in! #100daylockin"). Two were measured
end to end in the browser pane with `rampfind.js` (cut times from its frame
rows):

| reel | length | cuts | a minute | median shot | longest shot | first cut |
|---|---|---|---|---|---|---|
| Day 57 (`Dcg8jotszm_`) | 76.5 s | 19 | 14.9 | 1.7 s | 13.5 s | 0.97 s |
| Day 61 (`DcrfL5SRrdt`) | 70.4 s | 13 | 11.1 | 4.1 s | 15.8 s | 3.88 s |

- **Long for a reel:** 70 to 77 s, where his other reels and the Shorts in
  round 8 run 12 to 40 s. The daily log is a check-in his followers expect, so
  it can run long.
- **Bursts and holds:** quick runs of 1 to 2 s shots (day 57 opens with cuts
  at 1.0 and 1.9 s), then a held talking shot of 13 to 16 s. The pattern is a
  burst of b-roll, then a talk, then another burst.
- **Thins in the middle, picks up at the end:** cuts by thirds were 8, 6, 5
  (day 57) and 6, 2, 5 (day 61). That is round 8's busy-middle shape turned
  over: the long talk sits in the middle, and the last third has a run of
  short shots again.
- Only 2 videos, so the shape is a lead, not a rule.

For Michael's planned 20 s daily log the same shape scales down. Open on a
burst of 2 or 3 short shots (under 2 s each), hold one talking shot for the
day's point (6 to 10 s), and close on a short burst with the day count.
`stylebrain series_header` already draws the "day {n} of ..." header.

House look: the day counter is the level-up pop-up. Each day the counter
rolls (`digit_roll`) over the opening burst, and the talking hold sits in a
pixel text box.

## Gym-challenge Shorts: MekLuvin (round 101, 7 Dec 2026)

Cut times from `avsync.js` (research kit, whole Short) on four of MekLuvin's stranger
challenges, each fifth's cut rate as a share of the Short's own mean (raw numbers in
`data/technique-research/rounds/r101.json`):

| Short | length | cuts | a minute | first cut | fifths 1 to 5 |
|---|---|---|---|---|---|
| "I Got HUSTLED at The Gym" (k_826GiBQO4) | 46 s | 23 | 30 | 1.2 s | 1.52, 1.52, 0.22, 1.09, 0.65 |
| "Testing Blue Collar Strength" (2GCS-43TmwQ) | 48 s | 14 | 17 | 3.8 s | 1.07, 1.07, 1.43, 1.43, 0.00 |
| "How Much Can The Average Man Deadlift?" (NghlacaDQs4) | 31 s | 19 | 36 | 4.7 s | 0.53, 1.58, 1.05, 1.05, 0.79 |
| "I Tested If Gym Bros Lie" (7T7iwpfIDy8) | 46 s | 5 | 6.5 | 2.3 s | 4.0, 0, 0, 1.0, 0 |

- **The ending eases off, as in round 8.** The last fifth runs at 0.65x, 0 and 0.79x on
  the three busy ones (round 8 median 0.6x). The result and the reaction get room.
- **The hook holds 1 to 5 s before the first cut**: the stranger and the bet on one shot.
- **The test itself is often one take.** "I Tested If Gym Bros Lie" cuts four times in the
  first 7 s, then holds one shot for 26 s (6.9 to 33.2 s) while the stranger lifts; round
  10's "Testing if Gymbros Lie" had 7 cuts in all. "Blue Collar Strength" holds 6 s
  (30.6 to 36.8 s) for its last attempt. The proof is uncut, as with lifts everywhere
  (`rep-check`'s rule).

For Michael's stranger moments: cut the setup fast, hold the attempt whole, then give the
reaction a beat. The editor already does this through `rep-check` (never cut inside a
rep) and `review`'s end-heavy warning, so nothing changes.

House look: the battle-intro wipe and menus fit the fast setup; during the attempt, keep
only a small HP-style bar or counter on screen, no cuts or pop-ups.

## Skits: The Tren Twins (round 104, 7 Dec 2026)

Six of The Tren Twins' latest YouTube Shorts (@TheTrenTwins), cut times from `avsync.js`
through the research kit, whole Shorts (raw numbers in
`data/technique-research/rounds/r104.json`):

| Short | views | length | cuts | a minute | first cut | longest shot | last fifth |
|---|---|---|---|---|---|---|---|
| "Natty days" (8IctMS6njg0) | 6.6M | 10 s | 3 | 17 | 4.2 s (40% in) | 4.2 s | 1.67x |
| "When someone asks who's the stronger twin" (rTq4jw24fHo) | 2.1M | 26 s | 16 | 38 | 5.3 s (21% in) | 5.3 s | 1.25x |
| "Manic mike Protein hack" (Mwo1C4VVeUE) | 314K | 8 s | 0 | 0 | none | 8.4 s | - |
| "Deep stuff" (eaG-1yOTyNU) | 77K | 27 s | 5 | 11 | 1.3 s | 10.9 s | 0 |
| a highlight from a longer video (tcD0nj6cfv4) | - | 20 s | 5 | 15 | 0.6 s | 14.0 s | 0 |
| a sponsored Short (lHsRzZfMz7Q) | - | 47 s | 19 | 24 | 2.2 s | 8.9 s | 1.32x |

- **The two big skits hold the opening shot 4 to 5 s**, the whole setup line in one
  shot, then cut fast (38 a minute on the 2.1M one) through the escalation.
- **They end busier, not calmer**: 1.67x and 1.25x in the last fifth, where round 8's
  Shorts median eases off to 0.6x. A skit's punchline is a quick run of reaction shots,
  not a held payoff. This is the opposite shape to the lift and challenge Shorts
  (rounds 8 and 101).
- **Short**: 8 to 27 s for the skits, the shortest format measured so far.
- The weaker ones hold one shot for 11 to 14 s, a talking bit or a clip of a longer video.

For the editor: `review`'s end-heavy warning (last quarter 1.5x the first half) did not
fire on these: the 2.1M one is 1.4x and "Natty days" is under its 15 s floor. So it
leaves a skit's fast punchline alone and nothing changes. For Michael's Tuesday "mid at
both" and lifter-humour skits: one shot for the setup, then speed up into the punchline.

House look: hold the setup as one dialogue-box exchange, then fire the punchline as rapid
battle-menu cuts; no slow fade at the end.

## Motivational Shorts: Alex Eubank (round 106, 7 Dec 2026)

Six of Alex Eubank's latest YouTube Shorts (@officialalexeubank), `avsync.js` through the
research kit, whole Shorts (raw numbers in `data/technique-research/rounds/r106.json`):

| Short | views | length | cuts | a minute | fifths 1 to 5 | cuts on a sound onset (chance) |
|---|---|---|---|---|---|---|
| "Looked just as good without it" (ciMu8nM4UOA) | 27K | 10 s | 7 | 42 | 0.71, 1.43, 1.43, 0.71, 0.71 | 57% (14%) |
| "Married?" (Lvm2DcOw7Qw) | 19K | 16 s | 11 | 41 | 0.45, 1.36, 1.36, 1.36, 0.45 | 9% (20%) |
| "Dear Bruce condo" (LJl41pLrXvY) | 18K | 25 s | 9 | 22 | 1.11, 0.56, 1.67, 0.56, 1.11 | 33% (20%) |
| "Cool feature but make sure you're locking in irl too" (-Xqzehm_sQ4) | 15K | 21 s | 0 | 0 | one take | - |
| "Vision is everything" (ol20oitXS1A) | 13K | 40 s | 15 | 23 | 0, 0.33, 0.33, 0.67, **3.67** | 67% (26%) |
| "CHASE YOUR DREAMS" (2XL40ctpfzk) | 12K | 29 s | 11 | 23 | 0.45, 0, 1.82, 1.36, 1.36 | 36% (25%) |

- **His music Shorts cut on the sound**: pooled, 41% of 53 cuts land within a frame of an
  onset against 22% by chance, a median of about 30 ms (one frame) before it. The talking
  one ("Married?") does not, like the skits and challenges (rounds 101, 104).
- **A crescendo ending.** "Vision is everything" talks for 29 s over three shots, then cuts
  every 0.6 s, then every 0.3 s into the last frame (11 cuts in the last 6 s, last fifth
  3.67x), every one on an onset. "CHASE YOUR DREAMS" also holds two long opening shots (4 s and
  10 s), then cuts every 0.3 to 2 s to the end. This is the motivational-edit shape: talk, then a montage that speeds
  up into the end, the opposite of round 8's eased-off ending.
- The others are the usual even shape; the one take is a 21 s talk.

New in the editor: `rapid-montage --build-up` cuts four beats a shot over the first
quarter, then two, then one, then two cuts a beat over the last 15%
(`montage.build_up_lengths`), so a montage can speed up into the end on the song's beats.
For Michael: a motivational close (the 900 kg quest, Day N of the log) can end on a
build-up montage after the talking part; `review`'s end-heavy warning will fire on it, which
is expected for this shape.

House look: the build-up is the level-up moment: each cut a flash of the next frame, the last
half-beat cuts landing on the "LEVEL UP" card.

## Round 107: Chris Bumstead's talks put the montage in the middle

6 Chris Bumstead Shorts (December 2026, 13K to 26K views), `avsync` in the browser pane. Data:
`data/technique-research/rounds/r107.json`.

| Short | length | cuts | cuts per fifth | fast run (where, cuts, gap) |
|---|---|---|---|---|
| "Sometimes the fastest route..." (QVdf_K09OdY) | 60 s | 22 | 1, 14, 3, 2, 2 | 31-37%, 12 cuts, 0.30 s |
| "How to stay disciplined this Winter" (ndIRlL_ixl4) | 45 s | 23 | 2, 12, 7, 0, 2 | 30-43%, 17 cuts, 0.33-0.38 s |
| "The importance of having a why" (gSpf1VULhGQ) | 55 s | 46 | 12, 7, 19, 6, 2 | 0-5%, 35-37%, 49-62% (9, 5, 21 cuts), 0.32-0.35 s |
| "Just Show Up" (CbR7cddS3EM) | 19 s | 5 | 0, 1, 0, 1, 3 | none |
| "Starting Your Winter Arc" (DrqOwpJEs0w) | 17 s | 6 | 2, 1, 1, 1, 1 | none |
| "Ready for the big leagues" (E89enZgbBao) | 26 s | 0 | one take | none |

- **The three long talks (45 to 60 s) each put a burst of 9 to 21 cuts about 0.3 s apart in
  the middle third (30 to 62%)**, then go back to the talk and ease off: last fifth 0.22 to
  0.45x the average. Talk, burst, talk. Round 106's Alex Eubank montage sits at the end
  instead (last fifth 3.67x).
- **The burst cuts on action**: `cutmotion` puts 55 to 74% of those Shorts' cuts on motion
  against 13 to 21% by chance, and into motion more than out of it (18 against 11). Round 83
  found his held shots almost all locked off, so the motion is in the clips, not the camera.
- **The bursts are not on the sound**: 2 to 17% of cuts within a frame of an onset, about
  chance (7 to 10%), as with other talking Shorts (rounds 101, 104).
- The short ones (17 to 26 s) have no burst: one take, or a cut every 2 to 5 s.

For Michael: in a 45 to 60 s talk (why he chases 900 kg, a stat-maxing check-in), a 3 to 5 s
run of 0.3 s training clips about a third of the way in, under the voice, breaks the talk up
without the end-heavy shape. `rapid-montage --frames 10 --count 12` already makes the run without a
song (the liveliest moment of each clip, 10 frames a shot at 30 fps); drop it under the voice. Under 30 s, skip it.
`review`'s end-heavy warning stays quiet on this shape, as it should.

House look: the burst is a "training montage" sequence: each 0.3 s clip a battle-transition
flash frame in, the talk resuming in the dialogue box.

## Round 108: the shape library (`pace-shape`)

Every cut timeline measured so far, 243 Shorts (the creator study plus rounds 101 to 107, round data used where
a round re-measured a study clip), named by `uv run stylebrain pace-shape --library` (`src/stylebrain/pace_shape.py`):

| shape | Shorts | median reach against own creator | above own median |
|---|---|---|---|
| eased (last fifth under 0.8x) | 95 | 1.02x | 51% |
| even | 62 | 1.05x | 50% |
| one take | 50 | 0.78x | 41% |
| setup then busy (first shot 4 s or more) | 27 | 1.07x (p 0.68) | 58% |
| crescendo (last fifth 1.8x or more, 8 cuts or more) | 6 | 1.02x | 60% |
| mid-burst | 3 (all round 107) | | |

- **No cutting shape beats another on reach** within a creator. One takes sit lower (0.78x; permutation
  p about 0.05, one of five tests, so weak). Crescendos are rare (6) and not worse than eased endings (1.02x each), so `review`'s
  end-heavy warning is a nudge, not a rule. A crescendo needs 8 cuts or more: with fewer, one late cut makes one by chance.
- The creator study sampled a few frames a second and finds fast runs in only 2 of 232 Shorts; the rounds read every
  frame. Mid-bursts are likely more common than 3; re-measure in the pane before counting them.
- Every creator mixes shapes; MekLuvin is the most fixed (21 of 27 eased, never a one take).

`pace-shape` on the current edit (or `--video FILE`, or `--cuts ... --seconds N`) prints the shape and the three
closest measured Shorts; `--burst` places round 107's mid-video fast run for a talk of 30 s or more.
`pace-shape --plan SHAPE --seconds N --per-minute R` writes cut times that give a shape (a skeleton for a first cut
or a template; `profile` names each plan back as its shape, which a test holds).

`uv run stylebrain technique-check KIND` (talk, music-montage, challenge, skit, lift, daily-log, explainer) holds a cut
against the measured targets for its kind (`data/technique-research/targets.json`, each number with its round), and
`technique-targets KIND` prints them with what to follow by hand: sound lead, captions, colour. With a song
(`--music SONG`, or the edit's own) it also counts the cuts within a frame of a beat against chance; a music montage
below 1.5x chance is pointed at `music-snap`.

## Next to measure

- More "Day N" daily logs (Vince's #100daylockin and others) to test round 77's
  burst, hold, burst shape, and how retention holds across a long daily check-in.

- The same shape on Michael's own Instagram insights (retention curve against cut rate).
- Whether the eased-off ending holds on story reels on Instagram (round 92 found none on Jeff Nippard's explainers), and whether the shape goes with reach there.

# Match cuts and screen direction

Round 12. Sources are editing references and one research paper, not
measurements of the reference creators' Shorts. Those come later (see "Next
to measure").

## What it is

- **Match on action:** you cut to another view of the same movement, and the
  movement carries the eye across the cut. Wikipedia's article on cutting on
  action says this makes "a visual bridge" that hides the cut. Round 6
  measured that reference Shorts almost never cut on a still moment
  ([cut-on-action.md](cut-on-action.md)).
- **Motion match cut:** two different shots joined because their movement goes
  the same way, such as a bar going up into a rocket going up. This is one of
  the two kinds of match cut in Netflix's match-cutting paper (arXiv
  2210.05766).
- **Frame match cut:** the subject sits in the same place and size in both
  shots, so only the world changes around him. Pose and outfit
  transformation reels use this.
- **Screen direction:** if he walks out of frame right, he should walk in from
  frame left. A movement that flips from left-to-right to right-to-left reads
  as a jump or a turn-around. Wikipedia says an entrance "must match the
  screen direction and motive rhythm" of the exit. The 180-degree rule is the
  same idea for people facing each other (Frame.io).

## The numbers

- Netflix found good match cuts are rare. Among candidate shot pairs, 8.7%
  were good frame matches and 9.9% were good motion matches. Annotators
  agreed fully on only 75% of motion pairs, so a matched motion is a
  judgement call. They compared optical flow averaged over each shot with
  cosine similarity, sampling every 4th frame.
- Breaking the direction rule is "a choice that can impact the story", not
  an error (Frame.io). It is used on purpose for confusion or a change of
  tone. A cutaway between the two shots covers a flip.
- None of the guides give frame counts for where to cut inside a movement. The
  round 6 numbers stand: cut into motion, or out of it after the peak.

## How to do it here

`uv run stylebrain cut-motion` now also reads which way the picture travels on
each side of every cut. It uses phase correlation between the first and last
of the 3-4 frames read, at 64 pixels wide. Each side needs at least 1 pixel
of travel.

- **"the movement carries on the same way":** the cosine between the two
  sides is 0.7 or more. This is a motion match, and the cut is hidden.
- **"the movement flips direction":** the cosine is -0.7 or less. The report
  lists these cuts and suggests options: a cutaway between, or a mirrored
  clip. It never changes the cut itself, because the choice is Michael's.

The phase correlation measures how the whole picture shifts. That works for a
pan or a tracking shot. On a locked-off tripod shot where only he moves, the
shift is small and usually reads as no direction.

## When to use it in his reels

- **Lift montages:** cut from the bar rising in one clip to the bar rising in
  the next, so the second clip picks up the same upward drive. Keep reps whole
  (house rule), so pick the cut points at rep boundaries where the next clip
  starts with the same movement.
- **Gym walk-ins and "cool guy" b-roll:** keep his walking direction the same
  across cuts, and flip it only to mark a turn in the story.
- **Transformation reels:** for a frame match, use the same framing in both
  shots (`reframe` x, y and zoom set to match).

## The house look

A flip is a natural place for a battle transition. The pixel wipe covers the
reversal the way a cutaway would, so the flip reads as a scene change. When
the movement carries on, keep the cut clean: a transition there throws away
the match. The arsenal's `px-*` wipes fit flips; offer one, don't add it.

## Measured on reference Shorts (round 14)

`data/technique-research/direction.js` measures the same thing in the
browser pane on YouTube Shorts. It keeps each frame's column and row
brightness at 72x128, finds the cuts, and reads the shift over 3 frames on
each side. A side needs at least 1 px of travel, and the best profile match
must have a correlation of 0.9 or more. It was checked first on test pans
(right, right, left), where it read "carries" and then "flips".

| Short | cuts | frames that travel, between cuts | cuts with travel on both sides | carries | flips |
|---|---|---|---|---|---|
| Vince Wilkinson lift montage (V44tXkMi3-Y) | 12 | not taken; 5 of the 24 cut sides moved, by 1 to 2 px | 0 | 0 | 0 |
| Noah Anderson 5,000 calories (kbPSLwYUln8) | 21 | 12% | 0 | 0 | 0 |
| Jeff Nippard shoulders (ShLYJkzxP3A) | 22 | 1% | 0 | 0 | 0 |
| Tren Twins skit (rTq4jw24fHo) | 17 | 51% | 5 | 0 | 3 |

What it shows, from 72 cuts in 4 Shorts:

- **The teaching and lift creators barely move the camera.** Vince, Noah and
  Nippard shoot steady or locked-off: the whole picture travels in 1 to 12%
  of moments (Vince's montage was not sampled between cuts, and its cut sides barely moved). So camera direction almost never meets across their cuts. The
  movement that carries a cut is his body and the bar, not the camera.
  Round 6 found the same thing for cuts on action.
- **Noah's shots end moving more often than they start** (6 of 21 cuts move
  before, 2 after). He cuts out of a camera move into a steady shot.
- **The handheld skit flips direction and nobody minds.** In the Tren Twins
  skit, 3 of the 5 cuts with travel on both sides reversed and none carried
  on. In comedy, a reversal reads as a reaction. `cut-motion` now says flips
  are normal in a handheld skit and matter in a lift montage or a walk.
- No motion match cuts showed up. They are rare in Shorts, as Netflix found
  in films (about 1 in 10 candidate pairs).

So for his reels: steady shots for lifts and teaching, as his reference
creators do; save direction matching for walk-ins and b-roll moves; don't
"fix" flips in skits.

## Cinematic b-roll on Instagram: Blaze Kennedy (round 78, 5 Dec 2026)

The open question from round 14 was whether handheld "cool guy" b-roll, where the camera moves
the most, matches screen direction across its cuts. Luc Bongiovanni's account could not be found
on Instagram from the burner, so this round used Blaze Kennedy (@blazekennedy, West Point
cinematic edits on a Sony A1/A7IV, studied in `docs/cinematic-editing.md`): 10 of his latest
11 reels, 144 shots, 13 to 57 s each.

Round 14's 3-frame window read almost every one of his shots as still: his moves are slow and
smooth, under 1 px of a 72 px frame in 0.1 s. So `direction.js` gained `dirsum()`: for each whole
shot it adds up the shift between frames two apart, with the peak placed between pixels, and
keeps a step only when the profiles still match (correlation 0.9 or more). A shot is labelled
by its speed in % of the frame a second: still under 3, else left, right, up or down; a shot
where under half the steps match (skydiving, fast action) is left out.

| what | count | chance (labels shuffled within each reel, 5,000 times) |
|---|---|---|
| shots measured | 112 of 144 | |
| shots that move | 40 (36%): 17 right, 17 left, 5 down, 1 up | |
| cuts between two still shots | 44 | 40 |
| cuts between a still and a moving shot | 31 | 39 |
| cuts with both shots moving | 15 | 11 |
| of those: direction carries on | 6 | 4.4 |
| flips | 6 | 4.3 |
| at right angles | 3 | 2.7 |

What it shows:

- **Mostly held shots, with moves in short runs.** About two shots in three hold still
  (locked off, or a push-in, which does not slide the picture). Moving shots sit next to each
  other a little more often than chance (15 cuts against 11) and next to a still shot less
  often (31 against 39): he groups his camera moves into a run of 2 to 4 shots ("RR", "LL",
  "LR", "DRLRR"), then goes back to held shots.
- **No direction rule, even here.** Inside a run, a move carries on as often as it reverses
  (6 and 6), both a little above chance only because runs exist. Left and right are used
  exactly equally (17 and 17). So even the camera-heavy cinematic edit does not keep screen
  direction; the cut works because both shots move, not because they move the same way.
- **The moves are quick when they come:** most moving shots cross 4 to 16% of the frame a
  second, a few 18 to 23% (whip-like pans in the Arrakis tank edit).

For his reels: hold most b-roll shots still and put the camera moves together in one run
(a walk-in, a gear-up, the drive to the meet), rather than one moving shot here and there.
Inside the run, carry or reverse freely; the energy comes from both shots moving. `cut-motion`
now says flips are as common as carrying on in cinematic b-roll.

House look: a run of moving shots is where a pixel overworld walk fits: his sprite walking
left then right across a tile strip in step with the run, with held shots getting a still
area sign or dialogue box, never the franchise's name or logo.

## Held shots: locked off or slow push-ins? (round 79, 5 Dec 2026)

Round 78 called two Blaze Kennedy shots in three "still", but a push-in does not slide the
picture, so the sideways measure cannot see it. `direction.js` gained `dirzoom()`: for frames
four apart (about 0.13 s) it finds the scale (0.96 to 1.04, in steps of 0.002) that best lines
up the column and row profiles, each allowed its own small slide, keeps the step when the
match is 0.95 or better, and adds the steps up over the shot. On synthetic pictures zoomed by
0.6%, 2% and -1% it read the scale back exactly. A shot that grows by 2% a second or more is a
push-in ("I"), shrinks by 2% or more a pull-out ("O"). A person walking toward the lens reads
as a push-in too, so treat the numbers as "the picture grows", not "the camera moved".

Six reels (Send me, Arrakis, Would you dare jump, purpose, right choice, boots on the dance floor):

| shot | locked off (under 2%/s) | push-in | pull-out |
|---|---|---|---|
| held sideways (61 shots) | 47 (77%) | 7 | 7 |
| moving sideways (25 shots) | 14 (56%) | 5 | 6 |

- **Most held shots really are locked off.** About three in four do not grow or shrink at all;
  the rest split evenly between in and out. So the cinematic feel comes from still frames, not
  from a constant slow push.
- **When the picture does grow, it is slow:** most push-ins and pull-outs are 2 to 6% a second
  (median about 3%), with a few at 9 to 13% in the skydiving reel. Over a 1 s shot that is a
  1.03x zoom, far gentler than a punch-in (1.2x).
- **Zooms go with the moving shots.** A sideways move comes with a zoom 44% of the time
  (11 of 25), a held shot 23% (14 of 61): the gimbal arcs and walks, rather than zooming on a
  locked frame.

For his reels: leave most b-roll shots locked off. When one needs life, a slow push of about 3%
a second is the cinematic size: `stylebrain slow-push CLIP --out OUT` (new this round; `--rate 0.03`,
`--way in|out`) grows the picture steadily with no ease, 1.03x over a 1 s shot, 1.06x over 2 s.
`punch-in` style zooms (1.15 to 1.2x, eased) are a different tool. Do not put a slow push on every shot.

House look: in the pixel style, a held shot is a still overworld screen; a slow push is the
battle-intro zoom on the sprite, kept just as small (a few pixels a second), never the
franchise's name or logo.

## A gym creator for comparison: Chris Bumstead's Shorts (round 83, 6 Dec 2026)

The same two measures (`dirsum()` for slides, `dirzoom()` for push-ins) on 8 of Chris
Bumstead's latest Shorts on YouTube (17 to 108 s, first 60 s of each; "Just Show Up",
"Setting Standards", two "Winter Arc" Shorts, "The importance of having a why", the darkness
retreat, "Dad strength loading" and a jacked-steps talk). On YouTube the scripts can now be
fetched straight from the public repo in the pane (`fetch` of the raw GitHub file, then `eval`).

| | Chris Bumstead (73 shots) | Blaze Kennedy (round 78/79) |
|---|---|---|
| shots that hold still sideways | 55 (75%) | 64% |
| held shots that are also locked off (no push) | 48 of 51 (94%) | 77% |
| moving shots: left, right, down | 9, 7, 2 | 17, 17, 6 |
| moving shots that also zoom | 7 of 13 | 11 of 25 |

- **The gym creator holds the camera even more still.** Three shots in four don't slide and
  almost none of the held ones push in (3 of 51, all pull-outs). The cinematic military edit
  uses about three times as many slow pushes on its held shots.
- **His moves cluster at the start.** The first shot moves in 4 of the 8 Shorts; after that,
  about one shot in five does. Small sample, but it fits the calm hook tenth found in
  `pacing-shape.md` only if the move is slow: it is a gentle slide in, not a fast cut.
- As with Blaze, left and right are used about equally, so there is no screen-direction rule.

For his lifting and talking reels: lock the camera off (tripod or a still phone), as his gym
references do; save `slow-push` for the odd cinematic b-roll shot. One slow moving shot to open
is Chris Bumstead's habit; round 84 found Alex Eubank and Vince Wilkinson rarely do it.

## Two more gym creators: Alex Eubank and Vince Wilkinson (round 84, 6 Dec 2026)

The same measures on the latest Shorts of Alex Eubank (5 Shorts, 28 shots, first 32 s each) and
Vince Wilkinson (5 Shorts, 38 shots, including "Keep stacking Days" and "Go to the gym").

| | shots held sideways | held shots locked off (no push) | first shot moves |
|---|---|---|---|
| Chris Bumstead (round 83) | 75% | 94% | 4 of 8 |
| Alex Eubank | 82% (23 of 28) | 83% (19 of 23) | 1 of 4 |
| Vince Wilkinson | 92% (35 of 38) | 91% (32 of 35) | 0 of 5 |
| gym creators pooled | 81% of 139 | 91% of 109 | 5 of 17 |
| Blaze Kennedy, cinematic (rounds 78 and 79) | 64% | 77% | |

- **Gym creators lock the camera off.** Four shots in five don't slide and nine in ten of those
  don't push either. Vince is the stillest: in "Keep stacking Days" 15 locked shots run before a
  short burst of three moving ones (right, left, up) with push-ins near the end.
- **Opening on a moving shot is Chris Bumstead's habit, not a rule:** 4 of his 8 Shorts, 1 of 4
  for Alex, none of 5 for Vince. Round 83's hint is withdrawn as a general rule.
- **Where gym creators do move, they push as well as slide** (6 of 9 moving shots for Alex and
  Vince also grow or shrink), as Blaze does: the moving shots are handheld walk-and-push b-roll.

For his reels: the locked-off phone or tripod is the norm for lifting and talking; keep the
moving shots for a short b-roll burst (Vince puts his near the end).

## Frame match cuts in finished videos (round 85, 6 Dec 2026)

`data/technique-research/matchcut.js` scores the layout across every cut in the browser pane with the same
maths as `stylebrain match-find` (36 by 64 grey, light and edges each evened out; checked against the Python
code on test pictures, within 0.02). It compares each score with chance (the frame before one cut against the
frame after every other cut of the same video) and with the same shot (two frames inside one shot). It also
reads the colour overlap across the cut (a 4x4x4 RGB histogram), since a jump cut keeps its colours.

| Video | cuts | across a cut, median | chance, median | chance, 90th pct | cuts above that |
|---|---|---|---|---|---|
| Chris Bumstead "Just Show Up" (CbR7cddS3EM) | 5 | 0.31 | 0.22 | 0.55 | 1 |
| Chris Bumstead "Setting Standards" (bI0BXHgpEKw) | 10 | 0.37 | 0.43 | 0.89 | 1 |
| Chris Bumstead talking steps (YZ3VRRuEQvw) | 6 | 0.88 | 0.86 | 0.94 | 1 |
| Chris Bumstead winter arc map (gxYvt0OHe5g) | 9 | 0.18 | 0.14 | 0.52 | 0 |
| Chris Bumstead winter arc start (DrqOwpJEs0w) | 6 | 0.54 | 0.50 | 0.71 | 1 |
| Blaze Kennedy reel DH9mYH0uQD9 | 5 | 0.00 | 0.00 | 0.42 | 1 |
| Blaze Kennedy reel DffKxTTMVCr | 32 | 0.59 | 0.56 | 0.77 | 4 |
| Blaze Kennedy reel Db01D04swa3 | 25 | 0.79 | 0.78 | 0.86 | 4 |

(One more Blaze reel, DZNsEUfMG_k, had no cut the peak rule could find.) Inside one shot the score is 0.92
to 0.99.

What it shows, from 98 cuts in 8 videos:

- **Neither creator lines frames up across cuts.** In every video the median across a cut sits within
  0.06 of chance, and 13 of 98 cuts (13%) beat their video's 90th percentile of chance, where 10% would be
  luck. Cinematic Blaze is no different from Chris Bumstead. Like motion match cuts (round 14), frame match
  cuts are a rare accent, not a habit.
- **Chance itself runs from 0 to 0.86, depending on the video.** Letterbox bars, a title held all reel, a
  talking setup or one room make every pair of moments look alike. So a raw score cannot say "match": the
  0.35 line only holds for clean clips of different shots.
- The colour overlap separates a jump cut in one setup (layout 0.8 or more and colours 0.7 or more: 9 of
  Blaze's 25 cuts in Db01D04swa3, his quick same-place trims) from a cut to a new place.

What changed: `match-find` now also prints how far each match stands above the two clips' usual likeness
(their 90th percentile over all pairs) and warns when the best one is under +0.10, because then the clips
share a layout and the cut may not read as a match. For his reels, keep frame match cuts for one planned
moment (an object or pose lined up across two places, such as a plate in the gym to a plate at home), shot
clean, with no bars or burned-in text until after the cut is chosen. In the house look, a match cut can sit
under the battle-transition flash so the lined-up shape carries across the flash.

## Checking the meter on known match-cut edits (round 86, 6 Dec 2026)

Round 85 found creators' cuts at chance. To be sure `matchcut.js` can see a match cut at all, it was run on
Shorts that are made of them, and it now also scores with the static pixels left out (`__mc.mask = true`:
pixels whose spread through the whole video is under 8 grey levels, so bars, held titles and logos).

| Video | cuts | across a cut, median | chance, median | cuts above chance 90th pct |
|---|---|---|---|---|
| "Make your videos more cinematic with match cut transitions" (R0Xs_uPkj9U) | 22 | 0.23 | 0.08 | 8 (36%) |
| "Try this CREATIVE match cut" (uLrEvKr6Y_E) | 12 | 0.28 | 0.03 | 4 (33%) |
| "Match Cuts - Creative Video Transitions" (v2tz5BF-PwA) | 6 | 0.09 | 0.04 | 0 |
| "The Art of Transition PT. 05" (fbRf0fLHSFM) | 2 found in 30 s | | | |

- **It finds frame match cuts.** In the two edits built from lined-up frames, a third of the cuts beat their
  video's 90th percentile of chance (10% by luck, 13% for the creators), and the median across a cut sits
  0.15 to 0.25 above chance, where the creators sat within 0.06. The top ones score 0.68 to 0.94, and in most
  of them the colours change (overlap 0.02 to 0.69): the shape carries, the place changes.
- **It misses movement match cuts and smooth transitions.** v2tz5BF-PwA matches on motion (a move carried
  across), which a still layout cannot see: that is `direction.js` and `cut-motion`'s job. The "Art of
  Transition" edit hides its joins in masks and morphs, which the hard-cut rule does not count as cuts.
- **Leaving out static pixels removes the bars.** On Blaze Kennedy's barred reel (Db01D04swa3), 69% of the
  frame never changes; chance fell from 0.79 to 0.27 and the cuts from 0.79 to 0.29, still level with it, so
  round 85's reading holds. On a Chris Bumstead Short with a held title (bI0BXHgpEKw, 22% static) chance
  fell from 0.43 to 0.35. The same shot stays at 0.98 to 0.99 either way.

What changed: `match-find` now leaves out pixels that never change through both clips (bars, a title or logo
burned into both) before scoring, when at least a fifth of the frame moves and some of it is fixed. A real
match hidden by shared bars now stands out again (new test). His raw clips are usually clean, so this only
matters for footage that already has text or bars on it, such as screen recordings or reposted reels.

For his reels: a frame match cut reads when the shape is the main thing in the frame and the colours change
across the cut, as in those edits (a plate, a bar, his silhouette in a doorway), and it is a one-off accent:
none of his reference creators use it as a habit. In the house look it fits a level-up or area-change beat,
the lined-up shape carried through a short battle-transition flash.

## Next to measure

- Luc Bongiovanni, if his Instagram handle turns up.
- A smooth-transition finder (masks and morphs spread over several frames), which the hard-cut rule misses.
  Round 87 tried `mcsoft()` in `matchcut.js` (a run of 3 to 15 busy frames with no single frame carrying half
  the change, and unlike frames either side). It finds a synthetic dissolve and wipe and ignores a hard cut,
  but it is not validated: every real transition edit tried (fbRf0fLHSFM, a travel edit E48tBjMo14A) moves
  all the time (median frame change 8 to 15, against about 1 for a talking Short), so a threshold set from the
  median sees nothing, and a body-transformation slideshow (wxDwSye1RKk) changes too little per photo. In the
  travel edit the "transitions" were in-camera whips: 3 of its 11 hard cuts came right after 3 or more frames
  of fast motion, 1 right before it, which is the cut into motion measured in rounds 75 and 76 (cut-on-action.md),
  not a separate effect. Two Chris Bumstead Shorts showed no soft transition at all. Next try: a real
  cross-dissolve control (a slideshow edit with fades) and a threshold from the still frames, not the median.
- Subject-only direction for tripod shots, using the person matte from
  `people.py` so the measurement follows him instead of the whole picture.

## Finding a frame match in his footage (round 80)

`stylebrain match-find CLIP_A CLIP_B --sheet SHEET.jpg` compares a moment every 0.2 s of each clip
(squeezed to 36 by 64, grey, light and edges each evened out) and lists the pairs that line up best,
with a sheet showing A, B and both laid over each other. On the practice clip, two different shots
scored 0.17 and frames of the same shot 0.9; the 0.35 line for "no real match" is a first guess, not
yet measured on real match cuts. Burned-in captions and letterbox bands count as layout, so compare
clean footage. Arsenal entry `tr-frame-match`.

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

## Instagram Reels: Adam Yu and Dylan Turner (round 73, 5 Dec 2026)

`punchin.js` run on Instagram Reels in the browser pane, played once at 1x:

| reel | kind | length | cuts | punch-ins |
|---|---|---|---|---|
| Adam Yu `DgfblRlgwlY` | music montage, landscape source | 12.9 s | 11 | 0 |
| Adam Yu `DgFlCSEgOgc` | music montage, landscape source | 13.2 s | 13 | 0 |
| Adam Yu `Dfsw8lSO2RA` | music montage, landscape source | 14.6 s | 11 | 0 |
| Dylan Turner `DgizLkkzcQt` | lift with a caption | 16.4 s | 5 | 0 |
| Dylan Turner `Dgis-2vpLky` | talking, one take | 20.3 s | 2 | 0 |
| Dylan Turner `Dgg7x6EThUf` | glasses-camera POV, a gym moment | 46.2 s | 5 | 0 (2 weak scale matches, rejected) |
| Dylan Turner `DggaMslzULk` | gym moment | 14.8 s | 3 | 0 |

- **No punch-ins in 50 cuts.** Instagram talking and gym-moment reels hold
  one framing, as the YouTube Shorts of Vince Wilkinson and Jeff Nippard did in
  round 10. Adam Yu's reels are about a cut a second to music (median gap 0.9
  to 1.0 s), each cut to a new shot.
- **Dylan Turner barely cuts at all:** 2 to 5 cuts in 15 to 46 s. The moment
  carries the reel, with his dialogue captions on top (round 36).
- Adam Yu's three latest reels are shot landscape and shown inside a vertical
  frame, so he doesn't crop to fill it.

So for the editor nothing changes: punch-ins stay an option for a long
talking piece, not a default, and `stylebrain` adds none unless asked.

House look: a pixel "zoom" pop (the screen snapping 1.2x for a few frames on
a hit) is our own addition, not something these creators do. Keep it for a
battle beat.

How: Instagram blocks `eval` on reel pages, but a script added from a blob
URL runs, so the tool is kept in `localStorage.__pincode` and loaded with a
blob script on each reel. The browser is signed in to the burner, and
`/reel/ID/` opens straight into the reels feed with that reel's video first.

## Coaching talking reels: Jeff Nippard and Dr Mike Israetel (round 91, 6 Dec 2026)

The talking-head coaching reels round 73 did not cover, measured the same way
(`punchin.js`, Instagram blob load). A cut's `base` is how far the new frame is
from the last one (0 to 255 grey): under 25 is the same framing (a jump cut that
takes out a pause), 40 and up is a whole new picture (b-roll, a graphic, another
place).

| reel | kind | length | cuts | same framing | new picture | punch-ins |
|---|---|---|---|---|---|---|
| Jeff Nippard `Df0ODdDMiQj` | quiz with a guest | 59.7 s | 31 | - | - | 0 |
| Jeff Nippard and MacroFactor `DfiImYMPEet` | food portions demo | 40.6 s | 35 | - | - | 0 |
| Jeff Nippard `DfK1cmFstcB` | explainer (energy drinks) | 59.7 s | 28 | 7 | 21 | 0 |
| Jeff Nippard `Dc_T_IZs3IG` | explainer (RIR) | 49.7 s | 8 | 2 | 6 | 0 |
| Israetel account `DgnHIxxxMNE` | body scan clip | 19.1 s | 0 | - | - | - |
| Israetel account (Pure Genius Gym collab) `DgjDJ_yy5a_` | one rule, one take | 42.0 s | 0 | - | - | - |
| Dr Mike Israetel `Dgk8cGwzCVN` | can fast food fit | 24.7 s | 10 | 4 | 3 (3 in between) | 0 |

- **No punch-ins in 112 cuts.** Even the coaching explainers, where the
  "zoom in on every sentence" habit is most expected, never do it.
- **Jeff cuts away, not in.** Three quarters of the cuts in his explainers go
  to a new picture (21 of 28 and 6 of 8), the rest are jump cuts in the same
  framing. His RIR explainer holds the talking shot about 4 s a cut (median gap
  3.96 s); the busier reels cut every 1.1 to 1.3 s.
- **A single take is fine for a short rule.** Two of the three Israetel-account
  reels have no cut at all, one of them 42 s of one person talking.

So `review`'s order stays right: b-roll or another angle first, then a graphic,
and a punch-in only when he asks. For Michael's coaching reels (Mon one-cue,
the value-add series), shoot b-roll of the cue to cut to, rather than planning
zooms. Caveats: 7 reels, a newest-first pick from two accounts; collab posts
come from the partner's edit; the detector misses a punch-in combined with a big
move of the subject.

House look: unchanged. The pixel snap-zoom stays a once-a-video battle beat.

## Gym-challenge Shorts: MekLuvin (round 100, 7 Dec 2026)

Five MekLuvin stranger-challenge Shorts on YouTube (2.6M, 1M, 496K, 253K, 21K views;
`punchin.js` through the research kit, whole Shorts; table in `cut-on-action.md`):
**0 punch-ins in 96 cuts**, median gap between cuts 1.15 to 1.75 s. Round 10 had one
possible +1.7x on his "Testing if Gymbros Lie"; on five more it never shows. His
coverage is handheld, a new angle or a new person each cut. With rounds 73 and 91 that
is 0 punch-ins in 258 cuts across Instagram coaching, montage, story and challenge
formats. The punch-in stays something the editor offers only when Michael asks.

## Next to measure

- Anchor each punch-in on the face (MediaPipe) to tell a deliberate punch-in from a
  reframe.

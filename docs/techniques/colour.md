# Colour of the reference Shorts

What the picture looks like in the creators Michael follows, and whether colour has
anything to do with views.

## Measured (round 7, 29 Nov 2026)

These numbers come from the creator study (`data/creator-study/`). It has 230 Shorts
from 12 creators, measured in the browser about 8 times a second. All values run
from 0 to 1. Saturation is the mean HSV saturation. Warmth is red minus blue.
Contrast is the 95th percentile of luma minus the 5th.

| group | brightness | contrast | saturation | warmth | black point | white point |
|---|---|---|---|---|---|---|
| Gym creators pooled (`gym` style, 124 clips: Alex Eubank, Chris Bumstead, Luka Hocevar, MekLuvin, Vince Wilkinson, Tren Twins) | 0.35 | 0.74 | 0.23 | 0.048 | 0.009 | 0.92 |
| Vince Wilkinson | 0.41 | 0.76 | 0.21 | 0.030 | 0.009 | 0.86 |
| Chris Bumstead | 0.28 | 0.68 | 0.26 | 0.060 | 0.007 | 0.86 |
| Tren Twins | 0.20 | 0.58 | 0.37 | 0.053 | 0.008 | 0.83 |
| Golf (Good Good, Japes) | 0.43 to 0.57 | 0.65 | 0.35 to 0.43 | 0.06 to 0.08 | 0.09 to 0.12 | 0.91 to 0.94 |
| Storytellers (Noah Anderson, Jun Yuh) | 0.46 | 0.71 to 0.74 | 0.21 to 0.29 | 0.01 to 0.06 | 0.005 to 0.04 | 0.92 to 0.94 |
| Phone footage as filmed (`look.PHONE_BASELINE`) | 0.40 | — | 0.28 | 0.03 | 0.03 | 0.92 |

What this shows:

1. **The gym look is muted, deep and a little warm.** Saturation is 0.21 to 0.26 for
   every lifting creator except the Tren Twins. That is about 15% less colour than
   phone footage straight off the camera. Blacks sit almost at zero (0.007 to
   0.017), so the shadows are crushed, not lifted. The picture is slightly warm
   (+0.03 to +0.06). It is darker than phone footage (0.35 against 0.40), because
   gyms are dark and the grade keeps them that way.
2. **The Tren Twins are the outlier.** Their picture is the darkest and lowest in
   contrast but the most colourful (0.37 saturation). That fits their anime and
   night-edit style.
3. **Outdoor creators are a different world.** Golf Shorts carry grass and sky: they
   are brighter, more saturated, have lifted blacks (0.09 to 0.12) and lean green.
   Do not use them as a colour reference for the gym.
4. **Colour does not go with views.** Within each creator, none of the nine colour
   numbers tracks reach against the creator's usual (all |rho| under 0.10, all
   p above 0.3, n = 117 clips with views data). The same held for most edit
   attributes in the first model (see the project memory note
   first-model-results). Grade for the brand, not for the algorithm.
5. **No "bright hook".** Brightness in the first 3 seconds is the same as the rest
   (median change -0.005).

## What the editor does

- New: `stylebrain style-from-study` also writes a pooled `gym` style from the six
  lifting creators (`creators.GROUPS`). Use it as a colour and pacing target:
  `uv run stylebrain look-from-style gym-look --style gym --footage CLIP` makes a LUT that moves his footage onto the
  shared gym look, and `uv run stylebrain review gym` compares a cut with it.
- The signature look is `neon` by default (his pick, 28 Nov), the calm night-city variant of `film` (`docs/signature-look.md`, `docs/grading-pipeline.md`).
  Michael rejected `blaze`, `iron-gold`, `night-ops` and `chalk-steel` as oversaturated
  and "not aesthetic". That fits the measurement above: every lifting creator grades
  below phone saturation, so a saturation boost moves away from the group. Check
  `film` on his footage (`signature-assess`) against the `gym` numbers.

## In the house pixel RPG look

The retro palette LUT (`look-pixel`) raises saturation (1.25x). That makes pixel
graphics pop against footage only if the footage stays muted. Grade the footage
toward the gym look (about 0.23 saturation, blacks near zero), and keep the bright
game colours for the overlays: the text box, the HP bar and the pop-ups. Do not put
the 1.25x palette on the footage underneath a pixel-heavy video. Save it for full
"battle screen" moments.

## Instagram Reels (round 41, 2 Dec 2026)

Thirteen of the newest reels of three creators were played signed out in the
browser pane and measured with the same numbers as `style.colour`
(`data/technique-research/igcolour.js`, one frame a second, 160 px wide,
letterbox bars left out; results in `data/technique-research/ig_colour.csv`).

| creator (reels) | brightness | contrast | saturation | warmth | black point | white point |
|---|---|---|---|---|---|---|
| Adam Yu (4) | 0.45 | 0.79 | 0.31 | +0.035 | 0.007 | 0.94 |
| Dylan Turner (5) | 0.39 | 0.73 | 0.19 | +0.031 | 0.034 | 0.98 |
| Vince Wilkinson (4) | 0.39 | 0.79 | 0.17 | +0.033 | 0.029 | 0.89 |
| all 13 | 0.39 | 0.76 | 0.25 | +0.031 | 0.024 | 0.93 |

(medians per creator)

- **The lifters on Instagram are more muted still.** Dylan and Vince sit at
  0.17 to 0.19 saturation, under the 0.23 of the YouTube gym group and well
  under phone footage (0.28). Vince's own YouTube Shorts measured 0.21, so his
  Instagram reels are a touch flatter, not graded differently in kind.
- **Warmth is the same everywhere:** +0.03 for all three creators, as on YouTube.
- **Blacks read higher on Instagram** (0.02 to 0.04 for Dylan and Vince against
  0.009 for Vince on YouTube). Part of that may be Instagram's encoding or the
  browser's decode rather than the grade, so do not lift his blacks to match.
- **Adam Yu is the exception:** brighter (0.45) and more colourful (0.27 to
  0.33 in daylight), and one neon-gym reel at 0.70 saturation and strongly
  cool (-0.15). His physique reels are lit and graded to look vivid, the
  opposite of the gym group, and only for posing with no text.

For Michael: the default `neon` look, with no saturation boost, already sits
with the lifters. For a pose or physique reel, an Adam Yu style brighter,
more colourful grade is a deliberate choice to offer him, not a default.
Nothing in the editor changed.

## Does the subject pop? Middle against edges (round 88, 6 Dec 2026)

`data/technique-research/colpop.js` reads about 8 frames a second in the browser pane and compares the middle
of the frame (an oval half way to the edges) with the rim (past 90%: corners and edges), black bars left out:
brightness as log2 of the luma ratio in code values (above 0, the middle is brighter, as a vignette or a
relight makes it) and HSV saturation, middle minus rim. Medians over the video:

| Short | middle against rim, stops | saturation, middle minus rim | brightness |
|---|---|---|---|
| Chris Bumstead "Just Show Up" (CbR7cddS3EM) | -1.05 | +0.07 | 0.14 |
| Chris Bumstead "Setting Standards" (bI0BXHgpEKw) | -0.77 | +0.06 | 0.29 |
| Chris Bumstead talking steps (YZ3VRRuEQvw) | +0.32 | +0.10 | 0.34 |
| Chris Bumstead winter arc start (DrqOwpJEs0w) | -1.44 | +0.09 | 0.23 |
| Vince Wilkinson "Keep stacking Days" (hs7S5QZRAE0) | +0.12 | 0.00 | 0.29 |
| Vince Wilkinson "Go to the gym" (4G5xzjPOJvk) | -0.01 | +0.09 | 0.48 |
| Vince Wilkinson chest exercises (QfK0IWQ-6A8) | -0.15 | +0.06 | 0.35 |

What it shows, from 7 Shorts (983 frames):

- **No light pop.** The middle is not brighter than the edges: median -0.15 stops, and in 3 of Chris
  Bumstead's 4 the middle is 0.8 to 1.4 stops *darker*: a lifter in dark clothes against lit gym walls and
  ceiling lights. Only his talking-to-camera Short, with a lit face, sits above 0 (+0.32). Neither creator
  vignettes or relights the room down in a way this can see.
- **The pop is colour.** In 6 of 7 the middle is more colourful than the edges (+0.06 to +0.10), from skin
  and his shirt against a grey gym. Vince's montage (hs7S5QZRAE0) is level.
- **The `neon` finish works the other way on a grey room.** Its light mask on a flat frame gives the middle
  +0.40 stops (`film` +0.28; ungraded footage 0) and, because the fallen room takes cyan on one side and
  magenta on the other, the edges come out 0.10 more colourful than the middle (`film`: level). On real
  footage his skin adds back roughly what the creators show, so a `neon` reel may end near level on colour,
  where the creators sit at +0.06 to +0.10.

What changed: `style.colour` (and so `style-measure`, `look` and every saved style) now reports `pop_stops` and
`pop_saturation`, and the style summary prints them beside the gym range, so a finished reel can be checked
against the creators. The grade itself is unchanged: `neon` and its room colour are his pick. If he wants him
to stand out more on colour, the levers are less `room_colour` or a little more `subject_lift`, checked with
this reading on his own footage.

In the house pixel look the same holds: let the creature, the HP bar and his skin carry the colour, and keep
the backdrop palette calmer than the sprites, as handheld battle screens do (a pale field, a coloured monster).

## A powerlifter's gym footage: Russel Orhii (round 98, 7 Dec 2026)

`colpop.js` (via the research kit) on five of Russel Orhii's latest lift Shorts, the closest
reference to Michael's own commercial-gym footage. Raw numbers in
`data/technique-research/rounds/r98.json`.

| Short | middle against edges (stops) | middle more colourful by | overall brightness |
|---|---|---|---|
| "ALL TIME SQUAT PR!" (P6Yla6ymPNM) | -0.03 | +0.10 | 0.29 |
| "Deadlift feels good again" (6IHdpgVpABo) | -0.29 | +0.20 | 0.25 |
| "Back on it!!" (5AHrs1yEQnY) | -0.62 | +0.14 | 0.29 |
| "Pull game still strong" (hfzdcCferpY) | -0.14 | +0.07 | 0.34 |
| "Idk if 771lbs has ever moved this fast" (XkWSxLeX4lU) | -0.29 | +0.18 | 0.26 |
| median | -0.29 | +0.14 | 0.29 |

- **Same pattern as round 88, stronger on colour.** The middle is never brighter than the
  edges (every one at or below 0), and it
  is more colourful in all five, by +0.07 to +0.20: skin and a coloured shirt against grey
  racks and walls.
- Pooled with round 88: 12 gym Shorts, the middle more colourful in 11, by +0.06 to +0.20;
  brightness from -1.4 to +0.3 stops.
- The frames are fairly dark overall (median brightness 0.29), with no black bars.

So the round 88 reading holds for a powerlifter: the lifter pops by colour, not light.
`neon`'s room light (rim +0.10 more colourful on a grey test frame) still works against that;
the grade stays his pick and is not changed here. `style.colour`'s summary line now quotes
the pooled range (+0.06 to +0.20 saturation).

House look: for pixel overlays on gym footage, put the colour on him (name plate, HP bar
near the body) and keep the HUD frame grey at the edges, matching how the footage pops.

## Handheld stranger footage: MekLuvin (round 103, 7 Dec 2026)

Does the pop hold when the camera is handheld and the middle of the frame is often a
stranger, not the creator? `colpop.js` (research kit) on four of MekLuvin's challenge
Shorts in commercial gyms (raw numbers in `data/technique-research/rounds/r103.json`):

| Short | middle against edges (stops) | middle more colourful by | overall brightness |
|---|---|---|---|
| "The Most INSANE Bench Challenge" (aao73NjQTdk) | -0.03 | +0.11 | 0.28 |
| "I Got HUSTLED at The Gym" (k_826GiBQO4) | -0.08 | +0.20 | 0.40 |
| "How Much Can The Average Man Deadlift?" (NghlacaDQs4) | -0.26 | +0.06 | 0.47 |
| "Testing Blue Collar Strength" (2GCS-43TmwQ) | -0.57 | +0.02 | 0.27 |
| median | -0.17 | +0.08 | 0.34 |

- **Same direction again**: the middle is a little darker than the edges in all four, and
  more colourful in all four, though "Blue Collar Strength" only just (+0.02; a worker in
  grey or dark work clothes is the subject).
- **Brighter than the lift Shorts**: overall brightness 0.27 to 0.47 against Russel's
  0.25 to 0.34, the lit floor of a big commercial gym rather than a garage or a moody
  training-day grade.
- Pooled with rounds 88 and 98: **16 gym Shorts, the middle more colourful in all 16**
  (+0.02 to +0.20) and never more than 0.3 stops brighter than the edges.

So colour, not light, is what separates the subject, even in run-and-gun footage where
nobody lit anything. For Michael's stranger moments the subject's own clothes and skin do
the work; the grade stays his `neon` pick and nothing in the editor changes.

House look: when a stranger is the subject, give them the coloured name plate (as a wild
encounter's name box) and keep his own HUD grey, so the colour follows whoever is lifting.

## Skits: The Tren Twins (round 105, 7 Dec 2026)

`colpop.js` (research kit) on four Tren Twins skit Shorts, first 30 s each (raw numbers in
`data/technique-research/rounds/r105.json`):

| Short | views | middle against edges (stops) | middle more colourful by | overall brightness |
|---|---|---|---|---|
| "Natty days" (8IctMS6njg0) | 6.6M | -0.34 | +0.06 | 0.45 |
| "When someone asks who's the stronger twin" (rTq4jw24fHo) | 2.1M | +0.70 | +0.01 | 0.26 |
| "Manic mike Protein hack" (Mwo1C4VVeUE) | 314K | +0.28 | +0.09 | 0.13 |
| "Deep stuff" (eaG-1yOTyNU) | 77K | +1.32 | -0.05 | 0.08 |

- **Unlike the 16 gym Shorts, three of four skits pop by light**: the middle is 0.3 to 1.3
  stops brighter than the edges, and barely more colourful (median +0.04). These are
  staged scenes: a lit face against a dark room, with "Deep stuff" at 0.08 overall, a
  near-black frame with one pool of light.
- The one shot in an ordinary bright room ("Natty days") behaves like the gym Shorts.
- So the subject pop follows how the scene is shot. Run-and-gun gym footage pops by
  colour (rounds 88, 98, 103); a staged skit can use a light on the face and let the room
  fall dark.

For the editor: nothing to change in the grade (`neon` stays his pick). For a staged skit,
a light on his face and a darker room does what these do; that is a filming note, not a
grade.

House look: a skit in the pixel style can mimic the pool of light with a dark vignette and
the dialogue box lit, like a night scene in an overworld.

## Alex Eubank (round 106, 7 Dec 2026)

`colpop.js` on the same six Shorts (table in `pacing-shape.md`): the middle is more colourful
than the edges in 5 of 6 (median +0.09, the exception -0.07), and about level in light
(median +0.08 stops, -0.38 to +0.30). Pooled with rounds 88, 98 and 103, **21 gym and lifestyle
Shorts, the middle more colourful in 20**. Staged skits (round 105) remain the exception
that pops by light.

## Next to measure

- Measure `film` on his real gym footage (`signature-assess`) against the `gym` numbers.
- `pop_stops` and `pop_saturation` on his own clips before and after `neon`, against the round 88 range.
- The same reel downloaded and measured with `style.colour`, to tell the
  grade from Instagram's encoding in the black point.

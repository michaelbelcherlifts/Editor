# Michael's signature look (neon, built on film)

Goal (Michael, 28 Nov 2026): one grade that is recognisably his on every reel, used wherever the
light allows and softened or skipped where it does not.

## Where it stands (29 Nov 2026)

**Default: `neon`.** Michael, 28 Nov 2026, after seeing both looks with depth on his gym stills:
"I like the calm neon as the default". `signature-use`, `signature-sheet` and `signature-trace` use
it when no look is named. `film` stays as the plain variant.

Michael rejected `blaze` v3: "there's crazy oversaturation ... I think you're just doing it without
structure. Don't try and copy Blaze if it's not possible." So the look was rebuilt from research on
how colourists structure a grade (`docs/grading-pipeline.md`, with sources) as `film`, in
`src/stylebrain/grade.py`. `blaze`, `iron-gold`, `night-ops` and `chalk-steel` stay in the code but
are rejected.

### What was wrong before

- Everything was done on finished Rec.709 values, with hue-band boosts (reds +40%).
- Halation started at half brightness, so skin and plates fed their own orange glow.
- The split tone coloured grey walls and floors, most of a gym frame.
- The relight spared highlights per channel, which raises saturation in the darkened room.
- Grain went onto the green channel only (coloured noise).
- Nothing faded colour toward white, so bright colours read as neon.

### The stages of `film` (the same order as a Resolve node tree)

| # | Stage | Space | What it does | Value |
|---|---|---|---|---|
| 1 | Input | camera to scene-linear DaVinci Wide Gamut | Rec.709, Sony S-Log3 or iPhone HLG all land in one working space | |
| 2 | Exposure, balance | linear gain | per-clip evening-out, then the look's exposure | -0.08 stops |
| 3 | Contrast | luminance only, ratios kept | deeper tone with no added colour | 1.2 around 18% grey |
| 4 | Saturation | around luminance | a little under the source | 0.95 |
| 5 | Density | | saturated colours get darker, reds a little more (no boost) | 0.12, reds +0.08 |
| 6 | Display | tone curve, Rec.709 gamma 2.4 | highlights roll off, colour fades toward white and black, a faint cool/warm split on greys only, strongest colours compressed, white at 97.5% | |
| 7 | Halation | linear light | a tight red-orange glow from the brightest 20% only (lamps, windows) | 0.5 |
| 8 | Relight | linear light | the room falls up to 0.65 stops around him, same on all channels; lamps keep their light | 0.65 + 0.2 corners |
| 9 | Grain | brightness only, last | fine | 0.3 |

Stages 1 to 6 are the LUT (`library/looks/sig-film.cube`; `sig-film-slog3.cube` and
`sig-film-hlg.cube` take camera log values). Stages 7 to 9 are baked on export.

### The colour budget

`uv run stylebrain signature-trace STILL.png` prints brightness and colourfulness after every
stage against the source, and flags any stage over 1.1x. The tests hold every gym colour (skin, red
plate, blue shirt, green, yellow) at or under its source strength at every stage.

### In Resolve, by hand (Studio 21)

Timeline colour space DaVinci Wide Gamut / Intermediate, output Rec.709 Gamma 2.4.

1. CST per camera into DWG / DaVinci Intermediate, tone mapping None.
2. Exposure and balance: node gamma Linear, Gain only.
3. Contrast 1.2, pivot 0.336, node Composite Mode Luminosity.
4. Saturation in an HSV node (channel 2 only), gain about 0.95. Color Slice: red Density up, no saturation.
5. Magic Mask on him; outside node Gain down 0.65 stops in linear.
6. Timeline: Lum vs Sat rolled off at both ends, Film Look Creator at partial blend.
7. Halation ResolveFX, high threshold, half strength.
8. CST to Rec.709 Gamma 2.4, DaVinci tone mapping, Saturation Compression.
9. Film Grain last, 35mm, about a third.

Builds put each clip's LUT on node 1, which covers 1 to 4, 6 and 8 for Rec.709 clips.

### Depth: him and the room graded apart (29 Nov 2026)

Michael: "bring myself and whatever object I'm interacting with forward ... edit myself separately so
I don't have this crazy redness or unnatural look ... the background and everything else has this
fake halation." In Resolve that is Magic Mask (Person) with the look on the outside node. Here:

- `signature-use` makes a person matte video for each clip (`people.person_matte_video`, the
  MediaPipe segmenter that `behind` uses; `uv sync --extra people`), saved beside the clip's LUT as
  `<lut>.matte.mp4`. The matte is grown 3% of the width, so a bar or handle in his hands comes with
  him, and feathered. A loaded bar's far plates and a bench are not part of it: only a depth map would
  find those (not built).
- On export the finish (room light, darkness, halation, bloom) goes on the room only. Wherever the
  matte or the skin matte says "him", the clean graded picture is put back and raised a little
  (`subject_lift`: film 0.1 stops, neon 0.12), so he sits in front of the look.
- Without MediaPipe the skin matte alone is used and `signature-use` says so on the clip's line.
- In Resolve by hand: Magic Mask 2 (Person) on him, Add Outside Node, put the room's Gain, the
  halation and the glow on the outside node; Depth Map can stand in for the mask on wide shots.

### `neon`: a calm night-city look in the same stages (29 Nov 2026)

Michael: "Can you research how to make it Cyberpunk 2077-esque?", then: "a little bit more subtle ...
We don't want to make things unnaturally colored. It should be like a LUT that you just slap on, and
it's calm and makes items pop in the foreground and not distract but complement the video."
Research (grading guides for the neon look; the game's own art notes give no grading numbers): shadows
cyan-blue, mid tones cool and quiet, highlights magenta-pink, amber only as an accent, skin pulled back
to natural on its own node, glow on lights, light chromatic aberration and grain last. Never the
game's name or logo on screen.

`neon` is `film` with: blacks and dark greys leaning cyan-blue and bright neutrals leaning magenta
(about 2 points on screen; skin and coloured things left out); the room falling 0.85 stops and taking
a little cyan light left of him and magenta right of him (half strength); a soft bloom from lamps and
windows only (above 91% on screen); fringing of one thousandth of the width; his lift 0.12 stops.
The first version was loud (full-strength room colour, bloom from 65%): it put colour on his skin and
blew daylight stills out pink. Keep it calm.

Glitch accents are edit effects, not grade: ask the effects library for them.

### Not done yet

- iPhone HLG clips in `export` and `build` are still skipped until converted; the HLG LUT exists for
  use by hand in Resolve. The HLG and S-Log3 decodes are checked on grey only, not against Resolve's
  CST on a chart.
- Values are starting points from the research and have been judged only on stand-in stills.

---

# History: the Blaze study and the rejected looks

## What the references do (measured)

11 latest reels each, about one frame a second (`data/signature-research/`).

| | Blaze Kennedy | Dylan Turner |
|---|---|---|
| Brightness (median of reel medians, 0-1) | 0.14, low key, many frames near black | 0.36, bright |
| Black point (1st percentile) | 0.00, crushed | 0.02, near black, not crushed |
| White point (99th percentile) | 0.63, highlights rolled off well below white | 0.97, clean whites |
| Saturation | 0.24, muted (0.07 to 0.5 by film) | 0.24, natural, with yellows strong |
| Shadows | neutral to slightly blue | neutral |
| Mid tones | slight green | warm (red up, blue down) |
| Highlights | green-teal | warm yellow-gold (blue -0.11) |
| Grain | fine (2.2) | moderate (6.9), partly compression |
| Frame | 2.39:1 bars inside vertical, widescreen B-roll | full vertical phone and camera |

Blaze reads as "dark, cool, highlights never hit white". Dylan reads as "clean, bright, golden
highlights" (part of that is his gym's yellow and navy colours) plus bold yellow captions.

## The look Michael chose: `blaze` (29 Nov 2026)

Michael on the first three candidates: "None of those, not aesthetic at all. Make it the same as
blaze kennedy." The earlier `iron-gold`, `night-ops` and `chalk-steel` stay in the code but are rejected.

### How Blaze's look is built (research)

- His own LUT pack ("Farshore | Cinematic Lut Pack", blazekennedy.com) is listed as "coming soon",
  so it can't be bought or studied. He shoots Sony cinema bodies on a gimbal (seen in his BTS reels),
  most likely log, graded with a LUT, and sells a Topaz upscale and export tutorial.
- Full-size frames of his gymnastics, cheer and military reels (looked at in the browser, not saved) show a
  print-film-style grade, the look colourists get from a Kodak 2383 print emulation
  (Resolve ships one: LUT > Film Looks > "Rec709 Kodak 2383 D65"):
  - deep inky blacks with teal-cyan in them (the arena dark is navy-teal, never neutral grey)
  - highlights that roll off softly, never a hard clipped white
  - warm golden skin, and dense crimson reds (red tights, red seats) that stay saturated but dark
  - greens turned teal and quiet; overall colour slightly under natural except skin and red
  - the subject lit and the background falling to near black (arena spot light, or a power window)
  - warm glow (halation) around stage lights, fine grain, a light vignette
- What a LUT cannot do: the light. Most of his look is lit arenas, a long lens (blurred background)
  and slow motion. See "Shooting for it" below.

### What `blaze` does

1. LUT (`library/looks/sig-blaze.cube`): exposure -0.2, a strong print-style S-curve on brightness
   (contrast 1.4, blacks near 0.01, whites rolled to 0.95), teal pushed into the shadows and a little
   warmth into the highlights, skin saturation up 12% and turned 2 degrees golden, reds 40% denser,
   greens turned teal, the rest at 90% colour.
2. Finish (export): relight (flat light on the subject's face and body, found per clip, the room
   falling smoothly to about 70% around it; lights and whites are spared so they stay lit), halation
   (the brightest part blurred, tinted warm and screened back), a light vignette, fine grain.

v3 (29 Nov 2026), after the Mac check of v2 (faces at 0.65 to 0.97 of the original, whites below
0.9, saturation about doubled, no glow): the light mask is wider and gentler with a flat top, bright
values are spared from it, the shadow tint is smaller and fades out toward black (tinting near-black
pixels is what doubled saturation), exposure is lowered at most 0.35 stops per clip, and the halation
threshold is lower and stronger.

### In Resolve, by hand (Studio 21)

Builds put each clip's LUT on node 1. For the finish in Resolve: Magic Mask (Person) or a tracked
circle window on the subject, then lower Gain/Offset outside by about 0.7 stops (relight); then the
Film Look Creator effect on the Timeline node graph with halation and bloom on, grain 35mm fine,
vignette light. Grab the still as a PowerGrade so every reel gets the same finish.

### Shooting for it

- Light from one side or above with the room behind him darker; avoid flat overhead fluorescent fill.
- A longer lens (or portrait mode on the iPhone) and distance, so the background blurs.
- 120 fps for lift moments (slowed in the edit), like his gymnastics.
- Expose for skin and let the background fall dark; the grade can't recover blown windows.

## How it works

1. Each clip is measured (`signature.assess`): a mild colour cast (over 4%) is evened out 40% of
   the way and the exposure moved half way toward the look's middle grey (at most 0.6 stops).
2. Hard light is softened, with the reason listed: strong coloured LEDs (look at 50%, their
   colour kept), heavy cast (70%), very dark clip (60%), blown windows or backlight (70%).
   HDR (iPhone HLG) files are skipped until converted to Rec.709.
3. Each clip gets its own LUT (evening-out plus the look) in `.stylebrain/<project>/looks/<look>/`,
   with `assessments.json` beside it.
4. `build` puts each clip's LUT on its first colour node. `export` bakes the LUTs and the finish
   (grain and vignette, ffmpeg `vignette` and `noise`).

Commands:

    uv run stylebrain signature-sheet STILL.png ... --out sheet.jpg     # before / after grid
    uv run stylebrain signature-use                                     # neon, his default, on the current edit
    uv run stylebrain signature-use film                                # the plain variant
    uv run stylebrain signature-trace STILL.png                         # colour after each stage
    uv run stylebrain signature-use none
    uv run stylebrain signature-make all                                # plain LUTs in library/looks/sig-*.cube

## In Resolve

Resolve's scripting can set a LUT but not add effects, so the finish is added by hand once and
saved: Color page, Timeline node graph (the node menu at top right, "Timeline"), add a serial node
with **Film Grain** (Studio; preset 35mm, strength about 0.25 for iron-gold, 0.4 for chalk-steel,
0.55 for night-ops) and **Vignette** (amount about 0.2, 0.3, 0.45). Right-click the still and
"Grab Still" to keep it as a PowerGrade. The plain LUTs in `library/looks/sig-*.cube` can be
copied into Resolve's LUT folder to use on any clip by hand.

## Limits

- A LUT cannot relight. A flat, evenly lit gym will not look like Blaze's backlit fields.
- The iPhone clips are HDR (HLG) and need converting to Rec.709 first (the Mac session used
  `zscale` to linear, `tonemap=mobius`, to bt709); the editor has no HLG step yet.
- Measured from compressed Instagram playback: grain numbers include compression noise.

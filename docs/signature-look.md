# Michael's signature look (blaze)

Goal (Michael, 28 Nov 2026): one grade that is recognisably his on every reel, like Dylan
Turner's, used wherever the light allows and softened or skipped where it does not. Started
from Blaze Kennedy, then Dylan Turner.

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
    uv run stylebrain signature-use night-ops                           # on the current edit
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

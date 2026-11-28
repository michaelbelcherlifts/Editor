# Michael's signature look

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

## The three candidates (`uv run stylebrain signature-list`)

- **iron-gold** (from Dylan): punchy contrast, clean whites, golden highlights, yellows lifted,
  skin natural. Light grain, light vignette. Best for bright commercial gyms.
- **night-ops** (from Blaze): darker by a quarter stop, crushed blacks, whites rolled off at 88%,
  colour down to 72% with skin held at 90%, greens turned teal, cool shadows. Heavier grain and
  vignette. Best for dark gyms, night sessions, heavy singles.
- **chalk-steel** (the middle): matte lifted blacks, softer contrast, teal shadows and warm
  highlights, colour turned down but skin left alone. Most forgiving in mixed gym light.

All three keep skin hue within a few degrees and greys grey (tested). The pixel RPG overlays go
on top of the grade, so their palette is untouched; the looks leave plain whites clean so white
dialogue boxes do not clash with a tinted picture.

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

# Skin tone: where the creators' skin sits after their grade

Round 23. Michael's rule for the `neon` look is "skin never tinted". This round
measures where skin sits on reference Shorts after the creators' own grades. It
gives `signature-trace` a range to flag against.

## How it was measured

- **Script:** `data/technique-research/skintone.js`, pasted into a YouTube
  Shorts page in the browser pane. Run `await skinrun(36)`.
- **Frames:** it seeks to one frame a second and draws each frame 90 px wide.
- **Skin:** every pixel is weighed by how much it is skin, with the editor's own
  rule (`grade.skin_weight`). The rule takes hue 0 to 60 degrees, saturation
  0.17 to 0.8, and nothing near black.
- **Reported:** the skin-weighted median hue and saturation, with the hue's
  middle half.
- **Check:** in headless Chromium, a flat test colour of hue 22.5 degrees and
  saturation 0.40 read 23.3 degrees and 0.40.

On how far to trust this:

- Tan floors, wood and warm walls pass the skin rule too. The share of the
  frame that reads as skin is listed so each row can be weighed.
- Hue here is HSV hue on the finished picture: 0 is red, 30 is orange, 60 is
  yellow. It is not the vectorscope angle.

## The numbers

Five Shorts were measured on 29 Nov 2026, up to 36 s each.

| Short | skin share of frame | hue (median, middle half) | saturation |
|---|---|---|---|
| Alex Eubank (`5P91lbPnT9k`) | 12% | 19 (13 to 22) | 0.39 |
| Chris Bumstead (`nIx3x_XTYsE`) | 4% | 15 (12 to 18) | 0.27 |
| Vince Wilkinson (`bP-IxpAmtck`) | 33% | 17 (13 to 23) | 0.48 |
| Jun Yuh (`2lpsj7eMtaI`) | 24% | 28 (25 to 31) | 0.35 |
| MekLuvin (`Nl5lx5r76wY`) | 20% | 30 (21 to 35) | 0.31 |

## What it shows

1. **Skin sits at hue 15 to 30, saturation 0.27 to 0.48.** That is
   orange-red to orange, never yellow and never pink.
2. **The gym creators run redder: 15 to 19 degrees.** CBum, Vince and Alex are
   all under 20. Jun's indoor talking Short and MekLuvin's gym sit warmer, at
   28 to 30. Part of that is probably wood and tan floors passing as skin.
3. **No one pushes skin saturation high.** The highest is Vince at 0.48.

## What changed in the editor

- **New:** `grade.skin_tone(pixels)` reads the skin-weighted median hue and
  saturation of a finished picture. It returns `skin_ok` when the skin sits in
  the band set from these Shorts:
  - hue 12 to 32 degrees (`SKIN_HUE`), a little wider than the 15 to 30
    measured.
  - saturation 0.22 to 0.52 (`SKIN_SAT`).
- **`signature-trace`:** each stage now prints the skin's hue and saturation,
  and marks a stage that moves skin out of the band. This is the check behind
  "skin never tinted". The rule `neon-stays-subtle` is now partly held in the
  knowledge base. Whether the look is calm, and whether the foreground pops,
  are still judged by eye.
- **What hasn't changed:** the looks themselves.
- **Test:** `tests/test_skin_tone.py`. A natural skin colour passes. A pushed,
  saturated orange is flagged. A picture with no skin gives no reading.

## House look

Pixel overlays don't touch skin, because the grade sits under them. When a
pixel palette is used for a full-frame effect, such as a battle transition or a
tinted flash, it passes over skin only for a few frames. Keep it off any shot
where he is held on screen.

## Next to measure

- Skin on Michael's own footage before and after `neon`, through
  `signature-trace`, once his clips are on hand.
- A stricter skin finder (a face or person matte) so floors and wood drop out.
- More creators, and light skin against dark skin. The range above is from
  five Shorts.

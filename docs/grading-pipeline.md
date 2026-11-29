# Building the cinematic gym grade properly: node tree, maths and sources

Researched 29 Nov 2026 for the rebuild of the `blaze` signature look. Written for DaVinci Resolve Studio 21 and for our numpy LUT plus ffmpeg finish.

How to read the confidence marks:

- **[sourced]** a cited page says it.
- **[derived]** I computed or tested it here (scripts described in section 10); not from a colourist source.
- **[suggested]** my starting value. The sources give the method but no number, so tune by eye and scope.
- **[uncertain]** I could not confirm it. Several Mixing Light and LowePost pages are behind a paywall, so their exact numbers were not readable.

---

## 1. Actionable summary

### 1.1 Why the rejected version oversaturated

I read `src/stylebrain/signature.py` and ran its maths on test colours. The findings, strongest first:

1. **The whole look is built in display-referred Rec.709.** There is no camera-log or scene-linear stage, so S-Log3 and HLG have to be flattened to Rec.709 first and every operation then acts on already tone-mapped, gamma-encoded values. Professional practice puts the grade in a scene-referred working space and the display transform last (section 2). [sourced]
2. **Halation is thresholded at 50% of the display signal, tinted 1 : 0.5 : 0.25 and screened at 72% opacity.** 50% display is only about 19% linear, close to mid grey, so skin and red plates feed their own glow. On my test patches this alone raised skin chroma 1.38x and red-plate chroma 1.18x, and it tints white and grey surfaces orange. Real halation comes only from the very brightest sources and is added in linear light before the display transform. [derived for the numbers, sourced for the principle]
3. **Reds are boosted on purpose (+40% saturation, with skin excluded).** Red plates and pads are the most saturated things in a gym already. A print stock makes reds denser (darker), not more chromatic. [derived: reds came out 1.12x chroma, HSV saturation 0.80 to 0.86]
4. **The split tone adds colour to neutrals.** Grey walls and floors, which are most of a gym frame, pick up teal or amber. A whole-frame mean saturation figure is dominated by exactly those pixels. [derived]
5. **Contrast is ratio-preserving all the way to white.** Scaling RGB by the luma ratio keeps every colour at full saturation into the shoulder; nothing desaturates toward white, which is the opposite of film and of every display transform (the "path to white"). Bright saturated colours therefore look neon even though the number does not rise. [derived plus sourced, section 3]
6. **The relight spares highlights per channel** (`_SPARE` applied to R, G and B separately), so a red object keeps its red channel while green and blue are darkened. That is a per-channel curve and it raises saturation in the darkened surround. Measured effect is small (HSV saturation 0.42 to 0.45 on skin) but it goes the wrong way. [derived]
7. **Grain is going onto the green channel only.** After `format=gbrp`, ffmpeg's `noise=c0s=...` hits plane 0, which is G. I confirmed it: noise std 1.37 on G, 0 on R and B. That is green/magenta chroma noise, not film grain, and it lifts measured saturation in dark areas. [derived, tested]
8. **The per-clip exposure curve `k*x/(1+(k-1)x)` is applied per channel**, so darkening a clip slightly raises saturation. Small (about 0.02 HSV). [derived]

**Honest caveat:** on flat Rec.709 test patches the current LUT alone does not reproduce 1.3 to 1.9x; most patches came out at or below 1.0x chroma. So the measured 1.3 to 1.9x most likely comes from a combination of the finish (items 2, 6, 7), tinted neutrals (4), and how saturation was measured. Two things to check before trusting that number: (a) mean HSV saturation explodes on dark, noisy pixels, so crushing and darkening a frame inflates it without the picture looking more colourful; (b) if the "source" was an S-Log3 clip, any correct rendering is 1.5 to 2x more saturated than the log file. Compare against a neutral technical transform (section 9.6), not against the camera file. [derived, uncertain as to which dominated]

For scale: Resolve's own Saturation knob at 70 is 1.4x, and a colourist writing for Frame.io uses exactly that setting as his example of the "video look". The client rejected the same range. [sourced: manual says 50 is unity and 100 doubles; https://blog.frame.io/2023/05/01/remove-video-look-using-davinci-resolve/]

### 1.2 The node tree (Resolve Studio 21)

Project: DaVinci YRGB (not RCM), timeline colour space **DaVinci Wide Gamut / DaVinci Intermediate**, output Rec.709 Gamma 2.4 (Gamma 2.2 is Cullen Kelly's suggestion for web and phone delivery). Colour management is done with CST nodes so we can reach both sides of each transform.

| # | Level | Node | Space | Tool and starting values | Purpose |
|---|---|---|---|---|---|
| 0 | Group pre-clip (one group per camera) | **IDT** | to DWG/DI | CST. Sony: S-Gamut3.Cine / S-Log3 to DWG / DaVinci Intermediate, Tone Mapping **None**. iPhone: Rec.2100 HLG to DWG/DI. Rec.709 clips: Rec.709 Gamma 2.4 to DWG/DI with Luminance Mapping (Kelly: max input about 120 nits, max output 2000 nits) so they sit with the log clips | Every camera lands in one working space |
| 1 | Clip | **NR** (only if needed) | DI | Temporal 2 frames, light. Before anything that amplifies noise | Clean chroma noise before contrast and density |
| 2 | Clip | **Exposure** | linear | Node gamma set to Linear, Gain only; or HDR palette Global wheel (stops). Start 0, typically -0.3 to -0.7 stop for the moody key | True exposure change, no colour shift |
| 3 | Clip | **Balance** | linear | Node gamma Linear, Gain per channel (or Temp/Tint in the HDR palette) | Neutralise fluorescent/LED casts. A cast removed in linear stays removed at every brightness |
| 4 | Clip | **Contrast ("Prime")** | DI log | Contrast 1.15 to 1.30, pivot 0.336 (18% grey in DI). Node Composite Mode **Luminosity**, or use the HDR palette contrast. Set Lum Mix 0 if you ever unlink channels | Tonal shape without saturation gain |
| 5 | Clip | **Saturation** | HSV node | Node colour space HSV, channel 2 only, Lum Mix 0. Gain 0.90 to 1.00, gamma to taste. Leave the Sat knob at 50 | Subtractive-feeling saturation: colour gets denser, not brighter |
| 6 | Clip, parallel | **Skin / reds** | DI | Color Slice: red vector Density +, Saturation 0 or slightly minus; skin vector untouched or Density slightly + . Or Hue vs Sat with a narrow dip on red | Hold red plates and pads down, leave skin alone |
| 7 | Clip, parallel | **Relight: subject** | linear | Magic Mask 2 on the lifter (own node), soft window as fallback. Gain +0.2 to +0.4 stop inside, if needed | Lit subject |
| 8 | Clip, outside node of 7 | **Relight: room** | linear | Same matte inverted (Add Outside Node). Gain only: -0.7 to -1.3 stops. Optional Sat 45 | Room falls dark with hue and saturation unchanged |
| 9 | Timeline | **Lum vs Sat / Sat vs Sat** | DI | Lum vs Sat: roll saturation off in the top two stops and in the deepest shadows. Sat vs Sat: compress only the top of the range | Path to white, clean blacks, no neon |
| 10 | Timeline | **Look** | DI | Film Look Creator in "3D LUT Compatible" mode: Contrast, Subtractive Sat, Richness only; Split Tone Amount low, Hue Angle about 23 (orange/teal), Color Blend 50 to 70% | The look itself, same on every clip |
| 11 | Timeline | **Halation** | scene (DI in, linear inside) | Halation ResolveFX or FLC halation. Threshold high (only lamps, speculars, windows), red/orange, small spread, start at half strength | Glow from light sources only |
| 12 | Timeline | **Gamut / roll-off + ODT** | DI to display | CST DWG/DI to Rec.709 Gamma 2.4: Tone Mapping DaVinci (or Luminance Mapping, 10000 in / 100 out as Kelly sets it), Gamut Mapping **Saturation Compression**, knee about 0.85 to 0.9, max 1.0, Apply Forward OOTF on | Soft shoulder, strong colours compressed instead of clipped |
| 13 | Timeline | **Grain** | display | Film Grain ResolveFX or FLC grain, 35mm preset, start near one third strength, monochrome-ish | Texture last, so nothing downstream sharpens or tints it |
| 14 | Timeline | **Vignette** (optional) | display or linear | Soft oval, outside Gain -0.2 to -0.4 stop | Only if the relight does not already do it |

If a 2383 print LUT is wanted instead of node 10: put a CST from DWG/DI to **Rec.709 / Cineon Film Log** in front of it, then the LUT, and drop node 12's tone mapping (the LUT is the display transform). Grade under it, never before it in the tree. Mix it at 50 to 70% with Key Output gain rather than at 100%.

Values in the table are [suggested] unless a section below cites them.

### 1.3 The same pipeline as maths (33-point LUT plus ffmpeg finish)

Order of operations. Everything up to step 9 goes in the LUT; steps 10 to 13 are spatial and stay in ffmpeg.

```
LUT input: camera code values (one LUT per source type: slog3, hlg, rec709)
1  decode to scene linear               (S-Log3, HLG or gamma 2.4 inverse)
2  camera gamut -> DaVinci Wide Gamut   (3x3 matrix)
3  exposure and white balance           x *= 2^stops * gains          (linear gain only)
4  contrast on luminance, ratio kept    Y' = 0.18*(Y/0.18)^c ; x *= Y'/Y        c = 1.15..1.30
5  saturation around luminance          x = Y + (x - Y)*s             s = 0.90..1.00
6  density (subtractive)                x *= 1 - d*S^1.5              d = 0.10..0.20, S = (max-min)/max
7  optional hue work in a narrow band   reds: density only, no saturation boost
8  tone map on luminance, ratio kept    Yt = m*Y^g/(Y^g + k^g) ; x *= Yt/Y
   then desaturate toward white         x = Yt + (x - Yt)*(1 - (Yt/m)^2)
   and toward black                     x = Yt + (x - Yt)*(0.6 + 0.4*sqrt(min(Yt/0.02,1)))
   optional split tone here, scaled by (1 - S) so it never adds to coloured pixels
9  DWG -> Rec.709 matrix, gamut compress (RGC curve), clip, encode ^(1/2.4)
--- ffmpeg, on the LUT output ---
10 linearise (^2.4)
11 halation: add  tint * blur(max(R - T, 0))  with T around 0.5 linear (about 75% display)
12 relight: multiply all three channels by the same mask value (no per-channel sparing)
13 re-encode (^(1/2.4)), then grain on luma only
```

Full formulas, constants and matrices are in section 9. A prototype of steps 1 to 9 with c = 1.25, s = 0.95, d = 0.15 gave chroma 0.83 to 0.96x of a neutral rendering at normal exposure, against 1.35 to 1.64x for a plain per-channel contrast of the same strength. [derived]

---

## 2. Node tree order and why it matters

**The order colourists agree on:** input transform, then balance and exposure, then contrast and saturation, then secondaries, then the look, then the display transform, with texture at the end.

- Juan Melara's order is Balance, Localised Exposure, Localised Colour, Look, Final Adjustments. Balance comes first "to create a neutral, correctly exposed and suitably saturated image, full of information which makes downstream adjustments such as keying easier". Exposure goes before the look because looks put colour into specific brightness ranges, and exposure applied after a look "won't yield the same natural looking results". LUTs and anything that can clip go on the last node. https://juan-melara.squarespace.com/blog/basic-resolve-node-structure-and-order-of-operations [sourced]
- Cullen Kelly's layout uses three levels. Group pre-clip: CST camera to DaVinci Wide Gamut / Intermediate, tone mapping None. Clip: all grading. Timeline: the look, then a CST to Rec.709 Gamma 2.4 with Luminance Mapping (custom max input 10,000 nits, max output 100 nits), Gamut Mapping set to Saturation Compression, and Apply Forward OOTF on. The look sits upstream of the output transform. He uses a single working space so the controls and any LUT behave the same on every camera. https://blog.frame.io/2024/01/08/color-management-nodes-davinci-resolve/ [sourced]
- Kelly's clip-level template: **Prime** (exposure by offset plus contrast, node Composite Mode set to Luminosity so "our saturations and colors don't change much"), **Balance** (node gamma Linear, gain), **Saturation** (node colour space HSV, channel 2 only, using gamma and gain), then a parallel branch for windows and qualifiers. He uses Lum vs Sat in that branch to reduce saturation into the highlights for a "more restrained and better rounded" look. https://blog.frame.io/2024/04/01/new-resolve-template-node-graphs-color-grading/ [sourced]
- Walter Volpatto works from a fixed node structure, with the input transform first (a DCTL on the media page, or an OFX colour transform, which acts before the primaries in the same node). A commenter reports him saying he never has to key skin if the balance and scene nodes are right. The rest of his process is behind LowePost's paywall. https://lowepost.com/insider/courses/hollywood-colorist-walter-csi-about-his-color-grading-process-r48/ [sourced for the visible part, uncertain beyond it]
- Kelly on print emulation: the creative print-style transform belongs at the tail of the node graph, applied once, and he would not impose technical constraints at the head. https://daejeonchronicles.com/2022/01/05/cullen-kelly-disentangles-pfe-befuddlement/ [sourced]

**Which operation in which space:**

| Operation | Space | Why | Source |
|---|---|---|---|
| Exposure | scene linear (gain) | "more photometric", uniform across shadows, mids and highlights; the HDR palette Global wheel is linear gain in stops | https://blog.frame.io/2024/08/05/when-should-you-color-grade-in-log-linear/ |
| White balance | scene linear (gain) | In log, a balance move acts unevenly across the tonal range and needs counter-corrections | same |
| Contrast, lift/gain shaping, look development | log (DI) | "Adjusting contrast is something I only ever want to do in log" | same |
| Saturation, density, hue work | log working space (or HSV node inside it) | Per-pixel colour decisions, before the display transform | Kelly template above |
| Halation, bloom, relight, blurs of light | scene linear | They model light adding up; ACES Central advice is also to keep spatial tools separate from per-pixel colour work | https://community.acescentral.com/t/hsv-and-hsl-subtractive-saturation-in-resolve-on-aces/5550 ; blurs in linear is [derived], see section 5 |
| Tone mapping, gamut compression | the display transform | Done once, last | Kelly, Melara |
| Grain, sharpening, vignette | after the look; grain usually display-side | [suggested]; Film Look Creator applies them inside one scene-space node, which also works |

To set a node to linear in Resolve: right-click the node, Gamma, Linear, then use Gain in the Primaries. [sourced: Frame.io article above]

---

## 3. Contrast without saturation gain

**Why contrast changes saturation.** A curve applied to R, G and B separately stretches the gaps between channels wherever its slope is above 1, and saturation is those gaps. In linear light a power of c raises every channel ratio to the power c. In my test a per-channel contrast of 1.25 raised chroma 1.24 to 1.64x on gym colours (skin 1.35x, red plate 1.58x, blue shirt 1.64x) and only fell back toward 1.0 in the shoulder. That is the same range the client rejected. [derived]

**The counters, with settings:**

1. **Luminosity composite mode on the contrast node.** Right-click the node, Composite Mode, Luminosity. Kelly's Prime node. [sourced, Frame.io template article]
2. **Lum Mix.** The manual: Lum Mix balances "YRGB contrast adjustments you've made using the Master Wheels or ganged Custom curves" against "Y-only adjustments ... made using the Y channel Lift/Gamma/Gain controls". Default 100. At 0, Y-only adjustments are off and single-channel adjustments no longer push the other channels to hold luma. Practical reading: Y-only contrast (the Y bars, Lum Mix 100) changes brightness and leaves chroma where it was, which looks *less* saturated as contrast rises; Lum Mix 0 is what you want when working channels independently or in an HSV/HSL node (Cary Knoop on LowePost: keep Luminance Mix at zero there). https://www.steakunderwater.com/VFXPedia/__man/Resolve18-6/DaVinciResolve18_Manual_files/part2714.htm , https://lowepost.com/forums/topic/1124-saturation-vs-luminance/ [sourced; this is the Resolve 18.6 manual, behaviour in 21 assumed unchanged]
3. **HDR palette (colour space aware).** The manual: "The HDR palette lets you make contrast adjustments without altering image saturation", and its controls "conform themselves to the range of each clip's image data" from the timeline colour space, so they behave the same in DWG as anywhere else. Set the timeline colour space correctly or they are wrong. https://www.steakunderwater.com/VFXPedia/__man/Resolve18-6/DaVinciResolve18_Manual_files/part2732.htm [sourced]
4. **Lum vs Sat curve.** Pull saturation down at the bottom ("try adding a point near the bottom and pushing down the saturation in your shadows"; the Alexa does this in camera) and at the top. https://blog.frame.io/2023/09/06/insider-tips-davinci-resolve-luminance-vs-saturation [sourced; no numbers given. Suggested: about 70% saturation at the darkest 5%, back to 100% by 15%; start falling two stops above grey, reach 30 to 50% at clip]
5. **Sat vs Sat by curve.** Anton Meleshkevich (LowePost): HSV or HSL node, channels 1 and 3 off, Lum Mix 0, then put a highlight soft roll-off on the custom curve; it then "act like SAT vs SAT curve" and compresses only the most saturated colours. Same thread: Hue vs Lum pulled down "will make saturated pixels darker", but it adds noise. https://lowepost.com/forums/topic/1124-saturation-vs-luminance/ [sourced]
6. **Subtractive saturation, "density".** Node colour space HSV, channels 1 and 3 off, adjust channel 2 with Gain (or Gamma, which lifts low and middle saturation more than already-saturated colour). More saturated areas get darker: "you'll get darker areas of this image as they become more colorful". https://blog.frame.io/2023/04/03/cinematic-color-saturation-resolve-hsv/ [sourced; no gain values given]. Known cost: it brings up chroma noise in thin, hazy colours; denoise first or use a density DCTL. https://community.acescentral.com/t/hsv-and-hsl-subtractive-saturation-in-resolve-on-aces/5550 . Third-party density DCTLs work the same way (RGB to HSV, density 0 to 2, with low-saturation and low-luminance limiters). https://colorculture.org/film-density-dctl-davinci-resolve/ [sourced]
7. **Color Slice (Resolve 19 and later).** Seven vectors (six hues plus skin), each with hue, saturation and density, plus global density, density depth, saturation, saturation balance and saturation depth. It "adds native subtraction saturation and density controls". Density sets how dark a colour is. https://mixinglight.com/color-grading-tutorials/deconstructing-davinci-resolve-colorslice/ , https://www.provideocoalition.com/davinci-resolve-19-newest-color-features/ [sourced for what it is; slider values are paywalled, so the amounts in 1.2 are suggested]
8. **Saturation knob and Color Boost.** Sat: 50 is unity, 0 is none, 100 is doubled. Color Boost: -100 to +100, acts more on low-saturation areas, so a small positive Color Boost with a small negative Sat evens colour out without pushing the already-strong reds. Manual page above. [sourced]

---

## 4. Film print emulation (Kodak 2383 / 2393)

**What a 2383 emulation does** (Mixing Light's test of Resolve's Kodak 2383 LUTs): [sourced: https://mixinglight.com/color-grading-tutorials/what-makes-film-print-emulation-luts-special-and-how-do-you-use-them]

- Tone: it "crushes the shadows and ramps then rolls off the highlights". Strong mid contrast, long shoulder.
- Hue: blues rotate toward cyan; reds move "away from the yellow edge toward red"; greens split, lime toward yellow and bluer greens toward teal.
- Saturation: skin gains "saturation and richness"; yellows brighten and saturate. So a PFE at 100% on top of an already-saturated grade *adds* saturation in the midtones.
- White point: D65, D60 and D55 versions. D65 is neutral at the top; D55 drops luminance and yellows the whites; D60 keeps "warmth in the highlights" with a blue push in the lower greys and shadows.
- Input: Cineon Film Log, with Rec.709 primaries in Mixing Light's setup (CST from DWG to Rec.709 in front). It is "designed to sit at the end of a digital intermediate chain" and you "grade underneath" it.

**Print stock in general** [my summary of well-known behaviour, not from a page fetched here, so treat as uncertain]: print film is a subtractive dye system. Strong colours are made by *more dye*, so they get darker as they get purer (density), and all three dyes thin out toward base white in the highlights, so colour falls away as brightness rises. Gamut is smaller than a camera's, and colours near its edge are compressed rather than clipped. 2393 is the higher-contrast, higher-density-black "Premier" variant of 2383; I found no source comparing them in detail.

**Kelly's warnings** [sourced: https://daejeonchronicles.com/2022/01/05/cullen-kelly-disentangles-pfe-befuddlement/]: a negative and a print were designed as one system and neither is pleasing alone; a 1:1 forensic copy is not the goal ("steal what's good and leave the rest"); do not inherit the early highlight roll-off or the "printy" lifted blacks unless you want them; start texture low: "drop it to like 35 percent grain and maybe like 50 percent halation". Resolve's legacy film LUTs expect a negative-style input and will not carry to HDR.

**Why PFEs oversaturate, and how to avoid it:**

- Feeding the LUT the wrong input (wide gamut, or camera log instead of Cineon) pushes colours far outside what it was built for. Put the correct CST in front. [sourced, Mixing Light]
- Stacking a PFE on top of a saturation boost. Grade under the LUT and leave saturation at or below unity. [sourced principle; suggested amount]
- Use it at partial strength: Film Look Creator has Film Look Blend and Color Blend faders for this. [sourced: https://davinciresolveclub.com/davinci-resolve-film-look-creator.md]
- Or skip the LUT and take only the four useful behaviours: density on strong colours, saturation falling toward white and toward black, a soft shoulder, and mild hue bends (blue toward cyan, red away from orange). That is what section 9 implements. [suggested]

---

## 5. Halation, bloom and grain in Resolve Studio 21

**Film Look Creator (Resolve 19 onward).** [sourced: https://blog.frame.io/2024/08/15/what-is-resolves-new-film-look-creator-plugin/ , https://davinciresolveclub.com/davinci-resolve-film-look-creator.md , https://www.provideocoalition.com/davinci-resolve-19-newest-color-features/]

- "It works in scene space, in color-managed workflows": place it on a node in the working space, before the display transform. In a manual YRGB project set its Color Space Overrides to the space reaching the node.
- Presets include Default 65mm, Default 35mm, Cinematic, and a clean-slate option. Start from clean slate or "Default No Effects".
- "3D LUT Compatible" turns off everything a LUT cannot hold (halation, bloom, grain, vignette, weave). Useful to us: build the colour part with it on, export, and compare with our numpy LUT.
- Colour sliders worth using: Contrast, Subtractive Sat, Richness. The Frame.io author avoids Exposure, Highlights, Fade, White Balance, Tint and Skin Bias inside it.
- Split Tone: Amount, Hue Angle (23 gives orange/teal, 63 a yellow/blue scheme), Pivot.
- Halation has Radius and Hue; there is a Highlights Only switch. Bloom brightens and softens highlights. Grain is improved over the older plugin. Vignette is a fixed darkening.
- Turn off Flicker, Gate Weave and Film Gate until the look is settled.
- Default slider values: not published in any page I could read. [uncertain]

**Halation ResolveFX (separate effect).** Parameters from the manual: Processing Color Space (defaults to the timeline's), Isolation (Threshold is the low clip, Normalization the high clip, Film Saturation Level, View Isolated Regions), and Dye Layer Reflections (Strength, Gamma for how the glow spreads, Saturation, Spread, Film Saturation Level). No defaults are given. https://www.steakunderwater.com/VFXPedia/__man/Resolve18-6/DaVinciResolve18_Manual_files/part3228.htm [sourced for names; values uncertain]. Use View Isolated Regions and raise Threshold until only lamps, windows and speculars remain.

**What halation physically is** [sourced: https://blog.dehancer.com/articles/halation/ , https://videovillage.com/learn/filmbox/full-guide/negative/halation]: light passes through the emulsion, reflects off the base and re-exposes the film from behind. The red-sensitive layer is deepest, so the halo is red; where the source is very bright the green layer is reached too and the halo goes orange near the edge, fading to red further out. It grows with source brightness and scene contrast. It appears at high-contrast edges and speculars, not across evenly lit skin. Smaller formats show larger halos relative to the frame. LEDs often show little because they have little red. It happens in the negative, so before the print and before any display transform.

**Doing it correctly by hand** [sourced outline: Mixing Light, method credited to Matthias Tomasi of Lift Gamma Gain, https://mixinglight.com/color-tutorial/emulating-film-halation-in-davinci-resolve ; values paywalled]: convert log to linear, isolate the highlights with a curve, blur the red channel (and a little green), recombine with a Layer Mixer. In practice:

- Threshold in linear light, well above diffuse white: about 2 to 3 stops over mid grey in scene linear. [suggested]
- Tint by channel weight, not by a colour wash: red 1.0, green 0.25 to 0.4, blue 0 to 0.05. [suggested, consistent with Dehancer's hue description]
- Spread: a small tight blur (about 0.3 to 0.6% of frame width for a 35mm feel) plus an optional wide faint one. Our current sigma is 3% of width, five to ten times too wide. [suggested]
- Combine by **adding in linear**, before the display transform. Screen blending in display space, as we do now, is not the same thing and washes the mids.
- Strength: start at half of what looks right in isolation (Kelly's 50%).

**Grain.** Film Grain ResolveFX or FLC grain. Kelly starts around 35% of full. Judge on a face and on a dark even area at 100% zoom [sourced: davinciresolveclub page]. Grain is a luminance texture with only slight colour variation; apply it to all channels together or to luma. [suggested]

---

## 6. Relighting the subject

- **Magic Mask 2** (Studio): no person/object switch, it works from clicks. Put it on its own node; one add click on a distinctive part of the subject, a subtract click if it grabs background; track forward and reverse; check the black-and-white matte over the whole range; fix from the last good frame. Refinement: Quality Better with Smart Refine; Consistency starts at 0 (high values lag); Clean Black / Clean White for specks and holes; smallest Blur Radius that blends. Apply the background change on an outside node or inverted key. Combine with a Power Window where plates or people cross the subject. https://davinciresolveclub.com/davinci-resolve-magic-mask.md [sourced]
- **Power window fallback:** a soft, tracked oval; a colourist's standard move is "a softened, inverted power-window vignette, lowering the offset on the outside". https://blog.frame.io/2023/05/01/remove-video-look-using-davinci-resolve/ [sourced]
- **Keeping the colour still while darkening.** In linear light an exposure change is one gain on all three channels, which leaves chromaticity untouched (Frame.io log-vs-linear article, section 2). In Resolve: outside node, gamma Linear, Gain down. Offset in log (DI) is the same operation to a close approximation, because a log offset is a linear gain. Curves, Lift and Gamma are not: they bend each channel differently. [sourced principle; the log-offset equivalence is standard maths]
- For our ffmpeg finish: Rec.709 gamma is a pure power law, so multiplying all three display-encoded channels by m is exactly a linear gain of m^2.4. A plain multiply is already correct and colour-neutral; the per-channel highlight-sparing curve is what breaks it. If highlights must be spared, compute one factor per pixel from luminance and apply it to all three channels. A mask value of 0.685 is 1.3 stops down. [derived]
- The Relight ResolveFX also exists (it estimates surface normals and adds a virtual light). It is slower and can look synthetic on skin; treat it as an option, not the default. https://davinciresolveclub.com/davinci-resolve-relight/ [uncertain: page found, not read]

---

## 7. Skin protection, hue moves, and how much is too much

- **Balance first.** Volpatto (reported): no skin key needed if balance and scene nodes are right. Most "skin problems" in gyms are an uncorrected green or magenta cast from fluorescent and LED fixtures. [sourced, second-hand]
- **Saturation scale.** Sat 50 is unity and 100 is double. 70 (1.4x) is a published example of the video look. Kelly calls saturation "a distraction" and gets depth from the HSV node's gamma and gain instead, warning that pushing the HSV gamma tears foliage. [sourced]
- **Separation over amount.** Create "more colorfulness in the frame" by separating colours (split toning by curves at low intensity) without touching the saturation control. [sourced, Frame.io video-look article]
- **Sat vs Lum / hue curves:** keep the curve "gentle but intentional"; aggressive curves turn yellows brown; protect skin with a hue qualifier and a Layer Mixer. https://mixinglight.com/color-grading-tutorials/global-sat-vs-lum-curves-davinci-resolve/ [sourced; amounts paywalled]
- **Hue vs Hue, Hue vs Sat amounts.** No source I could read gives numbers. [uncertain] Working limits I would hold us to: [suggested]
  - Hue rotations: 2 to 5 degrees on skin, up to 10 to 15 on greens. Our current 26 degrees on greens (0.75 x 35) is large; it is acceptable only because gyms have little green.
  - Hue vs Sat: within plus or minus 10 to 15% for any band. Reds in this footage: 0 to minus 10%, with density plus 10 to 20% instead of our plus 40% saturation.
  - Global saturation after the display transform: 0.85 to 1.0x of the neutral rendering for this look. Moody reads as slightly under, never over.
- **Scope practice.** [general practice, not from a page fetched here, so uncertain] On the vectorscope at 2x zoom, skin sits on the skin-tone line; keep skin excursion clearly inside the red and yellow targets (about a third to half way out for normally lit skin), keep red plates inside the 75% red target, and check that the trace of grey walls and floor stays a tight blob at the centre. A neutral that drifts off centre after the look is the split tone adding colour.
- **A better metric for us than mean HSV saturation:** chroma ratio against the neutral rendering, computed as Cb/Cr magnitude (what a vectorscope shows) or in a perceptual space, weighted by luminance or restricted to pixels above about 10% luma. Report it separately for skin, reds and near-neutrals. [suggested]

---

## 8. Gamut compression and highlight roll-off

- **Resolve CST tone mapping.** DaVinci: "a smooth luminance roll-off in the shadows and highlights", desaturating the brightest and darkest values. Luminance Mapping: the same, more accurate when all media share one standard space. Saturation Preserving: rolls off luminance without desaturating dark shadows, and adds Sat. Rolloff Start and Limit for oversaturated highlights. https://www.steakunderwater.com/VFXPedia/__man/Resolve18-6/DaVinciResolve18_Manual_files/part3188.htm [sourced]
- **Resolve gamut mapping.** Method Saturation Compression. "The Saturation Knee slider sets the image level at which saturation mapping begins"; Saturation Max sets the new maximum, 1.0 being the edge of the output gamut. Melara: enable it in the final CST, set the knee "at or just below the saturation level that is causing the issue", then trade knee against max until strong colours stop distracting without going white; BRAW's raw-tab gamut compression is cruder and can thin out rich colours. https://juan-melara.squarespace.com/blog/fixing-over-saturated-out-of-gamut-colours-in-resolve [sourced; he gives no numbers, 0.85 to 0.9 knee and 1.0 max is my suggested start]
- **ACES Reference Gamut Compression**, exact, usable in numpy. Per pixel, in the working RGB: [sourced: https://docs.acescentral.com/rgc/specification/]

```
A  = max(R, G, B)
d  = (A - RGB) / |A|          (per channel; 0 if A == 0)
limit      l = [1.147, 1.264, 1.312]      (applied to the R, G, B distances)
threshold  t = [0.815, 0.803, 0.880]
power      p = 1.2
s  = (l - t) / (((1 - t)/(l - t))^(-p) - 1)^(1/p)
dc = d                                   if d < t
dc = t + (d - t) / (1 + ((d - t)/s)^p)^(1/p)   otherwise
RGB' = A - dc * |A|
```

  The ACES numbers are tuned for ACEScg and for camera gamuts. For compressing DWG-graded colour into Rec.709, run the same curve after the matrix to Rec.709 with a threshold near 0.8 and a limit sized to how far out our colours actually land (I used 1.3). [suggested]
- Red LED strips and saturated red plates under LED light are the classic out-of-gamut case: they clip one channel and go flat neon. Compression before the clip is what keeps texture in them. [sourced principle, Melara]

---

## 9. The maths for a numpy LUT and ffmpeg finish

Build one LUT per source type. Sampling the LUT in the camera's own log encoding is a good shaper, so 33 points is adequate for S-Log3 and HLG input. For Rec.709 input 33 points is also fine. Check a grey ramp for banding either way.

### 9.1 Decode to scene linear

S-Log3 (code value v in 0..1, reflection out; 18% grey is 420/1023): [Sony's published S-Log3 formula, quoted from memory; my implementation returned exactly 0.18 for 420/1023]

```
if v >= 171.2102946929/1023:  x = 10^((v*1023 - 420)/261.5) * 0.19 - 0.01
else:                         x = (v*1023 - 95) * 0.01125 / (171.2102946929 - 95)
```

HLG (iPhone), inverse OETF to scene linear, per channel: [BT.2100 constants, from memory: uncertain until checked against Resolve's CST on a chart]

```
a = 0.17883277, b = 0.28466892, c = 0.55991073
x = v^2 / 3                      if v <= 0.5
x = (exp((v - c)/a) + b) / 12    otherwise
then scale so a grey card lands at 0.18 (HLG puts 18% grey near v = 0.38; multiply x by about 3.8 and confirm on real footage)
```

Rec.709 picture profiles: `x = v^2.4` treats them as display-referred, which is what Kelly's "Rec.709 Gamma 2.4 in" CST does. These clips are already tone-mapped, so use a lower contrast (c near 1.0 to 1.1) and skip most of the shoulder. [suggested]

### 9.2 Gamut to DaVinci Wide Gamut

Matrices computed here from the published primaries, D65 white, no adaptation needed. Verify against Resolve's CST on a colour chart before shipping. [derived]

DWG primaries: R (0.8000, 0.3130), G (0.1682, 0.9877), B (0.0790, -0.1155). https://documents.blackmagicdesign.com/at/InformationNotes/DaVinci_Resolve_17_Wide_Gamut_Intermediate.pdf

```
S-Gamut3.Cine -> DWG          Rec.709 -> DWG               Rec.2020 -> DWG
 0.852787 0.132476 0.014737    0.562767 0.323517 0.113716    0.892112 0.024369 0.083519
-0.014981 0.987029 0.027952    0.077755 0.749577 0.172668    0.032617 0.786138 0.181246
 0.037908 0.091679 0.870413    0.064669 0.191999 0.743332    0.069977 0.104749 0.825273

DWG -> Rec.709                          DWG luminance weights
 1.898615 -0.792176 -0.106439           Y = 0.274119 R + 0.873632 G - 0.147750 B
-0.168949  1.488976 -0.320027
-0.121539 -0.315676  1.437215
```

(S-Gamut3.Cine primaries used: R (0.766, 0.275), G (0.225, 0.800), B (0.089, -0.087).)

DaVinci Intermediate, only needed if we want to match Resolve node values or do contrast in log: [sourced: https://colour.readthedocs.io/en/latest/_modules/colour/models/rgb/transfer_functions/davinci_intermediate.html]

```
A = 0.0075, B = 7.0, C = 0.07329248, M = 10.44426855, LIN_CUT = 0.00262409, LOG_CUT = 0.02740668
encode: V = C*(log2(L + A) + B) if L > LIN_CUT else M*L        (0.18 -> 0.3360432)
decode: L = 2^(V/C - B) - A     if V > LOG_CUT else V/M
```

### 9.3 Grade in the working space (all on linear DWG values x)

```
exposure / balance   x = x * 2^stops * [gr, gg, gb]
luminance            Y = max(x . [0.274119, 0.873632, -0.147750], 1e-6)
contrast             Yc = 0.18 * (Y/0.18)^c ;  x = x * (Yc/Y)           c = 1.15..1.30
                     (a power in linear is a straight contrast slope around the pivot in log)
saturation           x = Yc + (x - Yc) * s                              s = 0.90..1.00
density              S = clip((max(x) - max(min(x),0)) / max(x), 0, 1)
                     x = x * (1 - d * S^1.5)                            d = 0.10..0.20
red control          for hues within about 20 degrees of red: add 0.05..0.10 to d, leave s alone
```

Contrast is applied to luminance with the ratio kept, so it adds no saturation; the highlight and shadow desaturation that a per-channel curve would have given is added back deliberately in 9.4, where we control it.

### 9.4 Display transform

Tone curve (the Naka-Rushton / Michaelis-Menten form used by open display transforms such as OpenDRT; chosen here because it is one line, not because Resolve uses it): [suggested, tested]

```
Yt = m * Y^g / (Y^g + k^g)        g = 1.2, m = 1.04, k = 1.1647
```

k is solved so 0.18 maps to 0.10 display linear (code value 0.383 at gamma 2.4): `k = 0.18 * (m/0.10 - 1)^(1/g)`. Resulting ladder: -4 stops 0.100, -2 stops 0.198, grey 0.383, +2 stops 0.664, +4 stops 0.900, +6 stops 0.991 (display code values). That is a long soft shoulder with no clip until six stops over grey. For a darker, moodier base lower the grey target to 0.085 to 0.09 instead of crushing afterwards.

```
ratio-preserving apply      y = x * (Yt / Y)
path to white               y = Yt + (y - Yt) * (1 - (Yt/m)^2)
shadow desaturation         y = Yt + (y - Yt) * (0.6 + 0.4*sqrt(min(Yt/0.02, 1)))
split tone (optional)       y = y + w(Yt) * (1 - S) * (tint - tint.Yweights)      keep |tint| <= 0.01..0.015
to Rec.709                  r = y . M(DWG->709)
gamut compress              RGC curve of section 8 on r, threshold 0.8, limit 1.3, power 1.2
encode                      out = clip(r, 0, 1)^(1/2.4)
```

The `(1 - S)` on the split tone is the important change from our current code: tint is added to near-neutrals at low strength and never stacked onto coloured pixels. Keep it at about a third of the current tint values.

### 9.5 ffmpeg finish

Linearise, add halation, relight with one factor for all channels, re-encode, then grain on luma. This graph runs (tested on a synthetic source for syntax and output only, not yet judged on footage): [derived]

```
[0:v]format=gbrp16le,
  lutrgb=r='65535*pow(val/65535,2.4)':g='65535*pow(val/65535,2.4)':b='65535*pow(val/65535,2.4)',split[lin][h0];
[h0]lutrgb=r='max(val-0.5*65535,0)/0.5':g=0:b=0,
  gblur=sigma=W*0.004,
  colorchannelmixer=rr=0.30:gr=0.10:br=0.02:gg=0:bb=0[hal];
[lin][hal]blend=all_mode=addition,
  <relight: multiply by the grey mask here, same value on all three planes>,
  lutrgb=r='65535*pow(val/65535,1/2.4)':g='65535*pow(val/65535,1/2.4)':b='65535*pow(val/65535,1/2.4)',
  format=yuv420p10le,noise=c0s=6:c0f=t+u,format=yuv420p
```

Notes:

- The halation source is the **red channel above 0.5 linear** (about 75% display). Because the LUT has already tone-mapped the picture, this is an approximation of a scene-linear threshold; raise it toward 0.7 if skin or white shirts start to glow. In Resolve the real thing is done before the display transform.
- `rr=0.30:gr=0.10:br=0.02` is strength times tint (red 1, green 0.33, blue 0.07). `W*0.004` stands for 0.4% of frame width; substitute the number.
- The relight mask multiply in this linear section is a true exposure change. Mask value m is log2(m) stops here (0.5 is one stop), unlike the display-space multiply we use now.
- Grain after `format=yuv420p10le` lands on Y, which fixes the green-only grain. If the chain must stay in gbrp, use `noise=alls=...:allf=t+u` so all three planes get it (that is independent per channel, so slightly coloured; luma-only is closer to film).

### 9.6 Checks to add

1. A **neutral rendering** LUT (9.1, 9.2, 9.4 with c = 1, s = 1, d = 0, no tint) is the baseline for every saturation comparison.
2. Chroma ratio look/neutral, reported for skin, reds and near-neutrals, luminance-weighted. Target 0.85 to 1.0. Fail above 1.1.
3. A grey ramp through the LUT must stay R = G = B within 1 code value apart from the split tone.
4. In Resolve, build the same look with Film Look Creator in 3D LUT Compatible mode, export a cube, and diff it against ours on the same frames.

---

## 10. What was tested here, and what was not

- Matrices: computed from primaries with a standard normalised-primary-matrix routine. S-Log3 decode returned 0.18 at 420/1023 and DaVinci Intermediate returned 0.33604 at 0.18, matching the published check values. Not yet compared with Resolve's CST output.
- Prototype of 9.1 to 9.4 on six gym colours at -2, 0 and +2 stops, c = 1.25, s = 0.95, d = 0.15. Chroma relative to the neutral rendering: skin 0.74 / 0.93 / 0.82, red plate 0.60 / 0.85 / 0.96, blue shirt 0.57 / 0.83 / 0.96, green 0.67 / 0.89 / 0.80. Per-channel contrast at 1.25 for comparison: skin 1.24 / 1.35 / 0.90, red plate 1.51 / 1.58 / 1.21, blue shirt 1.59 / 1.64 / 1.09. The -2 stop figures are low because the shadow desaturation and density stack; ease one of them if the dark surround looks grey.
- Current `signature.py` (`blaze`) on eight Rec.709 patches: results quoted in 1.1. Halation was modelled as a patch glowing with its own colour, which is the worst case (large flat areas), not a typical one.
- ffmpeg: green-only grain confirmed on a flat grey source; the 9.5 graph ran without error.
- Nothing here was judged by eye on the client's footage. All [suggested] values need a pass on real clips.

Not found or not readable: default values for Film Look Creator and Halation ResolveFX sliders; Color Slice amounts (Mixing Light, paywalled; the site says it has suspended operations); Volpatto's full node tree (LowePost, paywalled); a measured 2383 versus 2393 comparison; any colourist source giving hue-vs-sat amounts or vectorscope percentages as numbers; anything specific to Resolve 21 that differs from 19 and 20 for these tools.

---

## 11. Sources

Node order and colour management
- Juan Melara, basic node structure and order of operations: https://juan-melara.squarespace.com/blog/basic-resolve-node-structure-and-order-of-operations
- Cullen Kelly, colour management with nodes: https://blog.frame.io/2024/01/08/color-management-nodes-davinci-resolve/
- Cullen Kelly, template node graph: https://blog.frame.io/2024/04/01/new-resolve-template-node-graphs-color-grading/
- Cullen Kelly, log versus linear: https://blog.frame.io/2024/08/05/when-should-you-color-grade-in-log-linear/
- Walter Volpatto on his process (LowePost, mostly paywalled): https://lowepost.com/insider/courses/hollywood-colorist-walter-csi-about-his-color-grading-process-r48/
- Blackmagic, DaVinci Wide Gamut Intermediate note: https://documents.blackmagicdesign.com/at/InformationNotes/DaVinci_Resolve_17_Wide_Gamut_Intermediate.pdf
- DaVinci Intermediate formulas (colour-science): https://colour.readthedocs.io/en/latest/_modules/colour/models/rgb/transfer_functions/davinci_intermediate.html

Contrast and saturation
- Resolve manual, Lum Mix, Saturation, Color Boost: https://www.steakunderwater.com/VFXPedia/__man/Resolve18-6/DaVinciResolve18_Manual_files/part2714.htm
- Resolve manual, HDR palette: https://www.steakunderwater.com/VFXPedia/__man/Resolve18-6/DaVinciResolve18_Manual_files/part2732.htm
- HSV "cinematic" saturation: https://blog.frame.io/2023/04/03/cinematic-color-saturation-resolve-hsv/
- Lum vs Sat: https://blog.frame.io/2023/09/06/insider-tips-davinci-resolve-luminance-vs-saturation
- Removing the video look: https://blog.frame.io/2023/05/01/remove-video-look-using-davinci-resolve/
- LowePost thread, saturation versus luminance: https://lowepost.com/forums/topic/1124-saturation-vs-luminance/
- ACES Central, HSV subtractive saturation problems: https://community.acescentral.com/t/hsv-and-hsl-subtractive-saturation-in-resolve-on-aces/5550
- Film Density DCTL: https://colorculture.org/film-density-dctl-davinci-resolve/
- Mixing Light, saturation operations parts 1 and 2 (previews only): https://mixinglight.com/color-grading-tutorials/saturation-hsl-hsv-primary-wheels-part-1 , https://mixinglight.com/color-grading-tutorials/saturation-operations-part-2-color-warper-colorslice-dctl-plugins
- Mixing Light, Color Slice deconstructed (preview only): https://mixinglight.com/color-grading-tutorials/deconstructing-davinci-resolve-colorslice/
- Mixing Light, Sat vs Lum do's and don'ts (preview only): https://mixinglight.com/color-grading-tutorials/global-sat-vs-lum-curves-davinci-resolve/
- ProVideo Coalition, Resolve 19 colour features: https://www.provideocoalition.com/davinci-resolve-19-newest-color-features/

Print film, halation, grain
- Mixing Light, film print emulation LUTs: https://mixinglight.com/color-grading-tutorials/what-makes-film-print-emulation-luts-special-and-how-do-you-use-them
- Cullen Kelly on print film emulation (write-up): https://daejeonchronicles.com/2022/01/05/cullen-kelly-disentangles-pfe-befuddlement/
- Film Look Creator: https://blog.frame.io/2024/08/15/what-is-resolves-new-film-look-creator-plugin/ , https://davinciresolveclub.com/davinci-resolve-film-look-creator.md , https://mixinglight.com/color-grading-tutorials/film-look-creator-resolvefx-overview-workflow/ (preview only)
- Resolve manual, Halation ResolveFX: https://www.steakunderwater.com/VFXPedia/__man/Resolve18-6/DaVinciResolve18_Manual_files/part3228.htm
- Dehancer on halation: https://blog.dehancer.com/articles/halation/
- Filmbox on halation: https://videovillage.com/learn/filmbox/full-guide/negative/halation
- Mixing Light, emulating halation (preview only): https://mixinglight.com/color-tutorial/emulating-film-halation-in-davinci-resolve

Relight, gamut, roll-off
- Magic Mask 2 workflow: https://davinciresolveclub.com/davinci-resolve-magic-mask.md
- Resolve manual, CST tone and gamut mapping: https://www.steakunderwater.com/VFXPedia/__man/Resolve18-6/DaVinciResolve18_Manual_files/part3188.htm
- Juan Melara, fixing out-of-gamut colours: https://juan-melara.squarespace.com/blog/fixing-over-saturated-out-of-gamut-colours-in-resolve
- ACES Reference Gamut Compression specification: https://docs.acescentral.com/rgc/specification/

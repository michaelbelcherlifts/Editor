# PS2-style story animations

True stories from Michael's life, retold as a low-poly cutscene, then cut to real
footage of the result. Not lifting: an animated person lifting isn't impressive.
The animation carries the part nobody filmed (the classroom, the insult, the night
walks), and real footage proves the ending.

## What the format is (studied 29 Nov 2026)

TOGI fan channel @TogiVlogs (78K subs, 32 Shorts) retells real TOGI stories as 3D
cartoons. Its biggest: "Find the golden scoop and win $50,000" 11M, "Togi catches
$2,000,000 TUNA" 9.1M, "Mrbeast asks Togi for $100,000" 3.1M, "Togi caught his gf at the
christmas party" 3M. Measured from frames:

- **Title**: a money amount or a status flip, plus an emoji. The story is the premise.
- **Picture**: 16:9 band letterboxed in the 9:16 frame; a new shot every ~1.5 s
  (wide, close-up of a face reacting, insert of the object).
- **Text**: one or two words of dialogue at a time, small, in the middle of the picture.
  The characters speak (YouTube found speech to caption).
- **The blend**: the last 2 to 3 seconds whip or zoom-blur into **the real footage of the
  same event**, with the cartoon's outfit matching the real one (yellow rain gear on the
  tuna boat; the supplement brand's shirt). It lands as "this actually happened" and is
  the payoff. Nothing real is shown before it.
- Their look is Pixar-like 3D from paid cloud video models, which is not free.

Shorts tagged #ps2 #lowpoly are made as real low-poly 3D (not AI) and get 1K to 6K
views: the look alone doesn't carry, the story and the real-footage payoff do.

## Free tools: what works

| Route | Verdict |
|---|---|
| Local AI video (Wan 2.2 5B, LTX-2) on the Mac | No. Published runs: Wan 2.2 5B, 96 min for 5 s at 1280x704 on an M3 Max (57 GB); LTX-2 on an M1 Max, 3 to 14 min for 1 to 2 s, subjects "unidentifiable" or collapsing. Cartoon character consistency is untested. Fine to revisit when a faster distilled model lands. |
| Paid cloud models (Kling, Veo, Hailuo, Seedream) | What TOGI's editors use; out of bounds (free only). |
| **Our own low-poly 3D engine** (`ps2.py`, `ps2_engine.js`) | **Use this.** Real 3D in WebGL, rendered in the headless browser the editor already has. ~1 min to render 19 s on the cloud box. The PS2 look is built from the console's limits: blocky meshes, 32 px nearest-filtered face textures, per-vertex light, fog, 15-bit colour with dither, a 400x300 frame scaled up, scanlines. |
| Blender + a mocap from his footage | Possible later for better characters; heavier to set up and slower. |

Honest limits of the engine: the characters are simple (boxes, six expressions,
18 actions), crowds and complex props take hand-placed boxes, and there is no lip
sync beyond a flapping mouth. It reads as a stylised game cutscene, not a Pixar film.

## The low-poly rules (Michael's six, 29 Nov 2026)

1. Few triangles, flat shading: every body part is a faceted ring mesh (5 to 8 sides) with one normal per triangle, about 370 triangles a person (`window.PS2_TRIS` lists them; a test keeps them under 420). Not boxes: Michael, on v3, "boxes aren't low-poly".
2. 64 px textures: the whole face is one 64x64 picture (lids, catch-lights, nostrils, lips; 6 expressions, mouth open and shut), and so are the clothes (`shirtTex`/`pantsTex`: camo, cadet, stripe, tee, tank, jeans) and the sets (stone, grass, water, wood, windows, flag, periodic table).
3. Draw it tiny, don't smooth it: 256x192 by default, scaled up with nearest filtering.
4. Snap every corner: each vertex snaps to a half-resolution grid (`wobble`, 0 turns it off), which gives the wobble.
5. Slice it open when explaining a thing (a cutaway). Not built yet; worth doing for explainers, not for stories.
6. A new pose on every sentence: a character who speaks a line without a set action takes the next gesture (talk, point, shrug, hand out, arms crossed, facepalm); `pose` on a line picks one.

## From "How to make viral animated shorts using Claude" (Mr omi, 1.47M views)

That short is 2D characters in a 3D three.js world, the same build-it-in-code route as ours. What made it look premium after the first cheap version:
- Script: a paradox in the first sentence, escalate, flip with "You see,", payoff in one last line; about 4 words a second, no dead air.
- Black ink outlines on most edges (ours: back faces pushed out, `outline`, 0 turns it off).
- No pure black: shadows lifted to a cool blue or purple (`shadowLift`), warm highlights; light follows the story (warm setup, night blue at the explanation).
- The camera glides into the next moment (about 23 frames, slow in and out) instead of hard cutting; most frames push in slowly (`glide` on a shot).
- Check stills before rendering (`ps2-stills`): their first pass had cameras inside houses.
- Measure the reference, don't describe it.

## What the PS2 reels on Instagram do (burner scouting, 29 Nov)

Report: project files `trend-reports/2026-11-29-s2.md`. The tools they name are paid (Seedance, Higgsfield,
OpenArt), and most of these reels sell a course ("comment PS2"). Their method is three reference images
(character sheet, place, details), one video prompt, then a 4:3 480p export "so it looks like a PS2 game".
The look: night streets, warm lamp light, rain, low angles, big white words one at a time mid-screen
(`captions: "words"`). The biggest one seen (togi3d with Togi, 322K likes in 5 days) is smooth Pixar-like 3D
with Togi's real audio: the true story and the collab carried it, not the look.

## Look and sound after Michael's v3 notes (29 Nov)

v3 was "so dark, so dreary" with "terrible" voices. v4 rules: a bright day palette (blue sky, lifted lilac
shadows, `shadowLift` around `#3a3f6a`, never the old near-black), the real place (West Point, not a generic
street), someone reacting in every frame, the teacher in camouflage, and an upbeat song. `music: "chip"` (or
`{"style": "chip", "bpm": 152, "gain": 0.5, "duck": 0.3}`) plays a console-style loop made in code (I-V-vi-IV,
arpeggios, a hook, drums; nothing to license) that dips under every spoken line; `{"file": "song.wav", "start": 12}`
uses a real song instead.

## unemployed_corp composition (Michael's pick, 29 Nov)

@unemployed_corp (62K, PS2-look AI shorts: 6.1M, 4M, 3M views) is the model for layout and pacing.
Michael on v5: "so many glitches and stutters ... the pacing is off". Measured from their top reels:
- The picture fills the whole 9:16 frame: no letterbox, no headline bar, no text box (`layout: "full"`).
- Hook: small lowercase pixel text ("pov: your nephew at career day") about 13% down for about 4 s (`hook`, `hookUntil`).
- Subtitles: small ALL-CAPS pixel letters, 1 to 3 words at a time, about 64% down, white with a black
  outline; the other speaker in yellow or orange (`subColor`).
- A new shot every 2.5 to 3 s (career day: cuts at 2.4, 3.8, 5.2, 9.4, 12.1, 16.4, 20.4, 23.2 s); the camera
  barely moves inside a shot; characters talk straight to it. Straight cuts, no flash frames.
- Deadpan dialogue with a twist at the end, then the merch card (ours: the real footage).
- Stutter cause in v5: corner snapping on a coarse grid (a quarter of the console resolution) made the
  whole picture lurch every few frames. `wobble` 1 now snaps to the console's own pixel grid.

### Their sound (5 reels downloaded and measured on the Mac, 29 Nov)

- Lines are short back-and-forth replies: 0.4 to 2.3 s, 1 to 8 words, about 3.5 words a second, about 1 s
  of silence between lines (0.4 to 1.4 s), then a long 2.4 to 4.9 s pause right before the payoff line.
- Voices are acted: pitch moves about 6 semitones per line (1 to 28); questions swing wide, deadpan answers stay flat.
- No music under the dialogue in any of the 5. Only room sound 7 to 15 dB under the voices, a different room
  on every cut. Music arrives only after the payoff: a bass-heavy song (~144 bpm) at voice level or louder.
- No whooshes and no pops on text: just ambience changing on cuts and real scene sounds (doors, footsteps,
  an "Ow!"), within 0.15 s of a cut.
- So for our stories: no music bed under the talking (leave `music` off), room tone per shot, and the song
  starts at the payoff and runs into the real footage.

## Voices

`stylebrain ps2-voices SCENE --out DIR` speaks every line and writes `DIR/<scene>.voiced.json`, where each line lasts as long as its audio and types on in time with the speech. Then render that file with `ps2-story`.
- Other characters: Kokoro-82M (Apache-2.0), stock voices such as `am_onyx` (deep) or `am_michael`.
- Michael (narrator by default, and any line `who: "me"`): Chatterbox (MIT) cloning his voice from a clean 10 to 15 s clip of him talking (`voices.me.ref`). Keep the clip and model out of the public repo.
- `say` changes the spoken words; `bleep: true` ends the line on a bleep (the box can still show "b*tch").
- Both download models from Hugging Face once, so they run on his Mac (the cloud box can't reach it). Installed there 29 Nov (`uv pip install kokoro soundfile chatterbox-tts`, plus setuptools 80.10.2 and spaCy's en_core_web_sm); they are not in pyproject, so `uv sync` removes them: reinstall after a sync. Write numbers out in `say` ("one twenty-eight"); digits get misread. His own recorded voice beats any clone when he has time to record. Instagram asks for the AI label on realistic AI voices.

## How to make one

1. Write the story as 5 to 8 beats: premise and stakes in the first 2 s (numbers on
   screen), the line that starts it, the reaction, the grind, the time jump, the payoff.
2. Copy `library/ps2/west-point-chem-teacher.json` and change the cast, shots, lines
   and pops. Sets: `westpoint` (the Plain, granite barracks, clock tower, flag, Hudson, hills), `classroom` (sunny, wood benches), `gym` (Army weight room), `street` (night walk); more are boxes in `props`.
   Dress people with `uniform` (`cadet`, `camo` with the patrol cap, `pt`, `gym`) and fill every frame with `crowd`
   extras (`at`, `face`, `do`, `uniform`, `acts` for reactions), which get varied skin and hair.
   The dense full-frame version (9:16, subtitles, 438 props, 42 people each with an action) is
   `library/ps2/west-point-chem-teacher-v8.json`; `library/ps2/generators/west_point_v8.py` writes it from the
   voice line lengths, so the timing follows the voices. Start from the generator for a busy scene.
3. Check shots: `stylebrain ps2-stills SCENE --at 1,3,6 --out stills/`.
4. Render: `stylebrain ps2-story SCENE --out story.mp4` (picture plus a sound bed:
   text blips, whooshes on cuts, hits under the big words).
5. Cut it in front of real footage of the result with a zoom or whip `transition`,
   and label the real part ("REAL FOOTAGE").

Voice: his own voice reading the narrator lines beats an AI voice and needs no AI
label. If an AI voice is used for other characters, Instagram wants the AI label on
realistic AI voices (see the back-pocket tools verdict).

## The overworld look (DS-era monster-RPG)

Michael, 29 Nov 2026: "think of a more distinctive style ... Do these videos, but as like [a DS-era monster RPG]. Textures and stuff
like that. Oh, that fits perfectly." A scene with `"engine": "overworld"` is drawn by `overworld_engine.js` instead of the 3D engine,
through the same commands (`ps2-story`, `ps2-stills`). The art is ours, drawn in code; a scene that names the franchise fails `check_scene`.

- The world: 16 px tiles on maps (`maps`: `base`, `fills`, `objects`, `tint`, `outdoor` for drifting cloud shadows), seen from above
  at zoom 2 (wide), 3 (two people) or 4 (one face). 270x480 inside, shown at 4x.
- People: four-direction sprites built from a `look` (skin, hair, style, shirt, pants, build, hat, beard, glasses, tie, apron, chain,
  hold). Hats are part of the sprite, so they always sit on the head. They walk a `path`, and `acts` give an action and an emote bubble.
- Words: a dialogue box 63 to 78% down with the speaker's name tab and the line typing on (text blips instead of voices), an area
  sign when the place changes (`place` on a shot), pop-up banners (`pops`, with a `sub` line), the hook up top.
- Every person in frame does something: walks, chats, naps on a bench, reacts with a bubble on the story beat.
- Look at a still of every shot before showing him (`ps2-stills`); someone hidden behind a chair or a pop-up over a face only shows there.

Start from `library/ps2/generators/togi_flower_lady_overworld.py` (three maps, 36 people, 176 things, 35 s).
The two-screen `layout: "handheld"` of the 3D engine (big-head people on the top screen, the talk box on the bottom one) is the other take on the same idea.


## The pocket look (3DS-era handheld 3D)

`"look": "pocket"` in a scene switches the 3D engine to the look of the 3DS-era monster-RPG games, still our own models and
textures painted in code (no AI generator, never the franchise's name):

- smooth, chunky models with big heads (`chibi` 1.7), two-tone light with a thin rim, a soft round shadow under each person;
- 128 px textures with soft filtering: faces with large eyes and six expressions, hair strands, clothes with collars, hems, folds,
  zips, pockets, lapels and ties (`shirtTex`: tee, tank, hoodie, shirt, suit, apron, stripes, vest, dress), belts, shoe soles;
- set textures `cobble`, `meadow`, `leaves`, `plaster`, `tarmac`, `shingle`, `bricks`, `boards`, `diamond`, `glass`, `sign`
  (`["sign", paper, ink, "LINE|LINE"]`), and two new shapes, `ball` and `cone` (trees, bushes, clouds, lamps);
- hats `sun` and `fedora` (`hatColor`, `hatBand`), `hairLen` long, bun or tails, `fringe` side or long, `glasses` and `chain`
  drawn into the textures;
- a 540x960 frame with no wobble or scanlines, a rounded white talk box in the caption slot and pops in the top sixth.

The frame is 9:16, so the view is only about 23 degrees wide at a 40 degree lens: keep a close-up 2 to 3 m from a face and a
car or a group 10 m or more away. First piece: `library/ps2/generators/togi_flower_lady_pocket.py`.

## What the reference accounts do (study of 29 Nov 2026)

Measured on 5 unemployed_corp reels and the 6 most-viewed TOGI Vlogs animated shorts (numbers on the Mac in
`ps2/study/breakdown.json`). Write and check every story against these:

- a line or music from frame 1, and the number or premise inside the first 1 to 4 s;
- conversation, not narration: 3 to 6 words a line at about 3.5 words a second, speech in 36 to 54% of the length;
- one wordless stretch of 3 to 7 s: a montage under music (Togi) or a held reaction after the key line (unemployed_corp);
- the last line at 72 to 94% of the length, most often near 90%, and the payoff is a face, not a text card;
- Togi: a cut every 0.6 to 1.5 s, music 0 to 4 dB under the voices from the start, 8 to 71 effects tied to what is on screen,
  real footage for the last 2 to 3 s; unemployed_corp: shots of 2.2 to 3.2 s, room sound under the talk, the song after the last line.

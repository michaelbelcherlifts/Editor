# Sound and cut timing

Where a cut sits against the sound, to the frame. Frames are at 30 fps
(1 frame = 33 ms).

## Measured (round 1, 28 Nov 2026)

Four Shorts were played in the browser pane and measured with
`data/technique-research/avsync.js`: picture change and audio onsets every
5 ms, with the audio corrected for the player's output delay (50 ms on
Michael's computer). "On an onset" means a new sound starts within one frame
of the cut; "chance" is the same count with the cuts slid off by 0.2 to
1.8 s, so it shows how often that happens by accident.

| Short | views | kind | cuts a min | median shot | cuts on an onset | chance | cut to nearest onset (median) | cuts with sound running through |
|---|---|---|---|---|---|---|---|---|
| Vince Wilkinson, "Any questions?" (V44tXkMi3-Y) | 262K | wordless lifting to music | 33 | 1.0 s | 67% | 23% | about 1 frame early to on the frame | 12 of 12 |
| Vince Wilkinson, "Did you get the work done today?" (ybZ8Bn2Ky0g) | 125K | day montage to music | 17 | 3.6 s | 63% | 24% | +10 ms (on the frame) | 7 of 8 |
| Jeff Nippard, "Everyone Is Confused About Shoulder Training" (ShLYJkzxP3A) | 12M | talking, voice over cutaways | 23 | 1.6 s | 12% | 19% | +92 ms: the next sound starts about 3 frames after the cut | 15 of 17 |
| Jeff Nippard, "The Best & Worst Recovery Methods (Ranked)" (W9-m9PH6NTE) | 10M | talking, ranked list | 26 | 2.0 s | 18% | 22% | +101 ms: about 3 frames after the cut | 13 of 17 |

Four videos from two creators is a small sample; read these as the first
numbers, to be checked as more creators are measured. The measuring has
about a frame of error either way.

## What that means

1. **To music, cut on the hit, not near it.** Two thirds of Vince's cuts land
   within a frame of a beat or hit, nearly three times chance. Not one frame
   late: the median is on the frame or a frame early. A cut two or three
   frames after the beat reads as late.
2. **Under a voice, cut about 3 frames before the next phrase.** Nippard's
   cuts do not follow the sound at all (no better than chance). The voice
   runs straight through nearly every cut, and the next word or syllable
   starts a median of 3 frames after the new picture. The picture arrives
   first, then the line that goes with it. This is the "J-cut feel" without
   a visible J-cut: the voice is one continuous track, and the pictures
   are cut to land just ahead of the words they illustrate.
3. **Never cut in a gap of silence.** In all four, at least 13 of 17 cuts
   (and 19 of 20 in the music ones) had sound playing across the cut. A cut
   in a quiet gap reads as a stop.
4. **A sound effect's loudest moment goes on the frame, not its first
   sample.** Sound editors line up the transient (the peak) with the action
   frame and nudge one frame earlier if it reads late (Morphic's sync guide;
   Sound Ideas on layering, which also staggers the layers of one hit by
   1 to 3 frames: attack, body, tail). A whoosh swells: the house whoosh is
   loudest 0.25 s in, so starting it on the cut put its peak 8 frames late.
   `sfx-place` and `sfx-auto` now start each sound early so its loudest 10 ms
   lands on the frame (`--from-start` for the old behaviour).
5. **J and L cuts, in classic terms.** A J-cut lets the next shot's sound
   start before its picture; an L-cut lets this shot's sound carry over the
   next picture. Guides give the overlap as anything from a few frames to
   "a second or two" (Videomaker), longer for a scene change. In a 30 to 60 s
   reel keep it short: the measured Shorts lead with picture by 3 frames, and
   carry sound across nearly every cut.
6. **Why cuts land where they do.** Murch's rule of six ranks a cut's reasons:
   emotion first (he weights it 51%), then story (23%), rhythm (10%), eye
   trace (7%), the 2D plane (5%), 3D space (4%). He calls the weights
   rough. Rhythm (points 1 and 2) is the third reason, not the first: a cut on
   the beat that breaks the story is still wrong.

## Doing it here

- Music: `stylebrain music-snap` (moves cuts back onto the beat without
  clipping words) puts cuts on the beat; it trims to the beat at or before
  the cut, which matches point 1.
- Voice: when Michael talks over cutaways, place the cutaway 3 frames before
  the word it shows: `stylebrain broll FILE --on "four oh five" --transcript
  WORDS.json --duration 3` finds the words on the timeline (after any cuts)
  and starts the b-roll 3 frames ahead (`--lead N` to change it, `--which 2`
  when the words come up twice). Round 89 made this automatic.
- Sound effects: `stylebrain sfx-place TAG --at T` lands the hit on T;
  `sfx-auto` does the same for every cut, graphic and zoom.
- J and L cuts: `stylebrain jcut` and `lcut` (arsenal `cut-j`, `cut-l`).

## In the house pixel RPG look

- The 8-bit blips, selects and chimes are sharp (their loudest moment is in
  the first frame), so they land on the frame either way. The battle
  transitions (`px-tr-*`) should land their flash on the beat: put the
  transition's middle on the hit, not its start.
- A dialogue box that types out Michael's line should start typing on the
  first syllable of that line (point 2 says the picture of the box can come
  up to 3 frames early).

## Noah Anderson (round 93, 7 Dec 2026)

Does the 3-frame lead under a voice hold beyond Jeff Nippard? `avsync.js` on five of
Noah Anderson's latest Shorts (@noahanderson14), first 60 s of each, the same way:

| Short | kind | cuts a min | median shot | cuts with a sound within 0.2 s | cut to nearest onset (median) |
|---|---|---|---|---|---|
| "Can I eat 5,000 calories in one day?" (kbPSLwYUln8) | talking vlog over cutaways | 20 | 2.1 s | 9 of 20 | +58 ms |
| "Getting Back Into My Routine" (h6oo50Mhcdk) | talking vlog over cutaways | 21 | 2.4 s | 10 of 21 | +90 ms |
| "You're Only Limiting Your Own Potential" (kkczHKzkltw) | fast montage under a voice | 42 | 0.3 s | 32 of 42 | +10 ms, spread -180 to +190 |
| "Can I defend my Turkey Trot Title?" (pdK0bM6GxpU) | running, handheld | 2 | - | - | - |
| "An aggressively mid 5k incoming" (qWfVhx6QuwQ) | running, one take | 0 | - | - | - |

- **The lead holds on his talking vlogs.** Pooled, the next sound starts a median of
  77 ms after the cut (14 of 19 after it), about 2 frames at 30 fps, against Nippard's
  3. So the picture comes first under a voice for both creators, by 2 to 3 frames.
- **A fast montage under a voice has no lead.** At a cut every 0.3 s the offsets
  spread evenly around zero, and cuts land on an onset no more often than chance
  (17% against 20%). The cuts follow their own rhythm, not the words.
- His running Shorts are long handheld takes: no cut to measure.

So `broll --on` keeps its 3-frame lead (`CUTAWAY_LEAD`); `--lead 2` is just as close to
what Noah does. Caveat: two talking Shorts, 19 cuts with a sound nearby, a frame of
measuring error either way.

## Russel Orhii (round 94, 7 Dec 2026)

The same check on three of Russel Orhii's latest Shorts (@RusselOrhii), the gym-floor
powerlifter closest to Michael's own content:

| Short | kind | cuts a min | median shot | cuts on an onset (chance) | cut to nearest onset (median) |
|---|---|---|---|---|---|
| camera gear (jUtn_AqPbCA) | talking over cutaways | 31 | 1.5 s | 16% (17%) | +41 ms, 10 of 17 after the cut |
| enough protein (rkNVPrWkM_4) | voice over fast b-roll | 38 | 0.75 s | 10% (15%) | -80 ms, 5 of 12 after |
| "the curse of discipline" GRWM (8xB9mUJHleA) | lifting day to music | 57 | 0.44 s | 42% (16%) | +29 ms, 15 of 22 within 50 ms |

- **To music he cuts on the beat**, like Vince Wilkinson: 42% of cuts within a frame
  of a hit, 2.6x chance, the offsets packed inside about 1.5 frames.
- **Under a voice the lead is weaker than Nippard's or Noah's**: about 1 frame on the
  talking Short, and none on the fast b-roll one.
- Put with round 93: the picture-first lead belongs to cutaways at a talking pace
  (shots of about 1.5 to 2.5 s). Once the b-roll under a voice runs faster than a cut
  a second (Noah's 0.3 s montage, Russel's 0.75 s protein Short) the cuts keep their
  own rhythm and land anywhere against the words.

For the editor: `broll --on` is a cutaway at talking pace, so 3 frames stays the
default; for a fast b-roll run under a voice there is no word to lead, and cutting
to the music's beats (`music` skill, cuts moved onto the beat) is what Russel does.
Caveat: three Shorts, one creator, a frame of error either way.

## Cuts to music: on the frame, no lead (round 95, 7 Dec 2026)

Under a voice the picture leads by 1 to 3 frames (rounds 1, 93, 94). Does a cut to
music lead too? The three music edits measured so far, as the median time from the
cut to the next hit:

| Short | cuts on a hit (chance) | cut to hit (median) |
|---|---|---|
| Vince Wilkinson, "Any questions?" (V44tXkMi3-Y) | 67% (23%) | about 1 frame early to on the frame |
| Vince Wilkinson, "Did you get the work done today?" (ybZ8Bn2Ky0g) | 63% (24%) | +10 ms |
| Russel Orhii, "the curse of discipline" (8xB9mUJHleA) | 42% (16%) | +29 ms |

All three sit inside one frame (33 ms at 30 fps), which is the measuring error. So to
music the cut goes **on the hit's frame**, with no deliberate lead.

The editor's side: `music.snap_cuts` puts a cut on `round(beat x fps)`. That is only
right if the beat finder marks where a hit starts, not its loudest point. Checked on a
synthetic track of sharp hits at known times (120 bpm, 80 ms noise bursts): the beats
land a median of 1 ms from each hit's start, all within 7 ms. So a snapped cut falls on
the hit's own frame, as the creators' do. No change to the snap; a test now holds the
beat finder to that (`test_round95_beats_have_no_lean_on_sharp_hits`, and the steady-track
test checks the median lean is under 12 ms).

House look: a pixel transition or menu pop on a beat lands its first changed frame on
the hit, the same rule.


## Gym-challenge Shorts: MekLuvin (round 101, 7 Dec 2026)

`avsync.js` on four MekLuvin stranger challenges (whole Shorts, 61 cuts; table in
`pacing-shape.md`). Speech and gym noise give about 2 onsets a second.

| Short | cuts | cut within a frame of an onset (chance) | median offset to nearest onset |
|---|---|---|---|
| k_826GiBQO4 | 23 | 13% (20%) | +68 ms |
| 2GCS-43TmwQ | 14 | 14% (23%) | +40 ms |
| NghlacaDQs4 | 19 | 11% (17%) | -30 ms |
| 7T7iwpfIDy8 | 5 | 40% (24%) | -1 ms (2 offsets) |

- **No picture-first lead.** Pooled, the nearest onset is a median 9 ms after the cut,
  with as many sounds just before the cut as just after (8 against 9 within 3 frames).
  Noah Anderson's talking vlogs lead by about 77 ms (round 93); here the cut is not
  timed to the sound at all.
- **Cuts don't land on sounds more than chance** (3 of 4 Shorts under chance). The
  cuts follow the action and the dialogue lines, not syllables.

Put together with rounds 93 to 95: the 3-frame lead belongs to a cutaway under a
talking voice (`broll --on`); a cut inside a filmed scene with live sound needs no lead,
and a cut to music goes on the hit. Nothing in the editor changes.

## Skits: The Tren Twins (round 104, 7 Dec 2026)

`avsync.js` on six Tren Twins Shorts (48 cuts, table in `pacing-shape.md`): the nearest
sound onset is a median 0 ms from the cut, 11 just before and 11 just after within 3
frames. No lead, as with MekLuvin's challenges (round 101): in a filmed scene with live
dialogue the cut goes where the line or the reaction starts, not a few frames ahead of it.
The 3-frame lead stays for cutaways under a talking voice.

## Next to measure

- Whether the 3-frame lead holds for Dylan Turner (documentary Shorts). Noah Anderson: about 2 frames
  (round 93); Russel Orhii: about 1 frame on talking, none on fast b-roll (round 94).
- Caption timing against speech: how many frames before the word a caption
  appears.

## Sources

- Measured: the four Shorts above, 28 Nov 2026.
- Morphic, "How to sync sound effects to a video": align the transient, not
  the file start; a hair early reads better than late.
  https://morphic.com/resources/how-to/how-to-sync-sound-effects-to-video
- Sound Ideas, "Enhancing sound effects by slightly offsetting diverse sound
  elements": stagger layers by 1 to 3 frames.
  https://sound-ideas.com/blog/Enhancing-Sound-Effects-by-Slightly-Offsetting-Diverse-Sound-Elements
- Videomaker, "Tricks for J and L cuts".
  https://www.videomaker.com/article/13532-tricks-for-j-and-l-cuts/
- PremiumBeat on Murch's *In the Blink of an Eye* (rule of six weights).
  https://www.premiumbeat.com/blog/when-and-where-to-make-the-cut-inspired-by-walter-murchs-in-the-blink-of-an-eye/

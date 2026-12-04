# Voice and music: how far the music sits under the words

Round 22. When he talks over a song, how much quieter is the bed than his
voice? This note measures it on reference Shorts and adds a check to `export`.

## How it was measured

- **Script:** `data/technique-research/avgap.js`, pasted into a YouTube Shorts
  page in the browser pane. Run `await gaprun(36)`.
- **Recording:** the Short plays once at normal speed through a gain of almost
  zero, so nothing is heard. The loudness (RMS) is read about every 5 ms and
  pooled into 50 ms blocks.
- **Voice:** the 90th percentile of the blocks, the loud parts of the words.
- **Floor:** the 10th percentile, the moments between syllables and words
  where only the music or the room is left.
- **Gap:** voice minus floor.
- **Check:** in headless Chromium, synthetic "words" at -13 dB over pink noise
  at -48 dB read as -13.1 and -48.2. The same words with nothing under them
  read a floor under -55 dB.

This is a level measure, not source separation. In a loud gym, the floor
includes the room as well as the music. YouTube already loudness-normalises
playback, so compare gaps, not absolute levels.

## The numbers

Five talking Shorts were measured on 29 Nov 2026, the first 36 s of each.

| Short | what's under the voice | voice | floor | gap |
|---|---|---|---|---|
| Noah Anderson, triathlon (`MOHjcm46oeo`) | music and race sound | -17.4 | -33.5 | 16.1 dB |
| Jun Yuh, "you want money?" (`1TUqBo-GJDM`) | music | -12.3 | -33.9 | 21.6 dB |
| Alex Eubank, lowest point (`xY9J8F-168w`) | music | -13.2 | -30.9 | 17.6 dB |
| The Tren Twins, gym skit (`lHsRzZfMz7Q`) | gym and music | -14.2 | -26.6 | 12.4 dB |
| Vince Wilkinson, "how low can I get this?" (`bP-IxpAmtck`) | music | -13.2 | -33.2 | 20.0 dB |

## What it shows

1. **Something always sits under the voice.** None of the five has a dry
   voice: the floor stays at -27 to -34 dBFS. None of them leaves silence
   between words.
2. **The gap is 12 to 22 dB, with a median of 18.** Talking-head Shorts with a
   song (Jun, Vince, Alex) sit at 18 to 22 dB. Action and gym Shorts, where
   the room adds sound, sit at 12 to 16 dB.

## The editor

- **The bed:** `music-add` places the bed at -21 dB by default and dips it
  about 2 dB under speech. The small dip is Michael's choice: he wants the
  music consistent, not swinging. A mastered song at about -9 LUFS lands near
  -30 under a voice around -14 to -18, which is a gap of about 12 to 18 dB.
  That is inside the reference range, but it depends on the song. A loud,
  dense track can close the gap.
- **The new check:** `export` now reads the gap of the finished file
  (`export.voice_gap`) whenever the edit has music.
  - It writes `voice_db`, `floor_db` and `gap_db` into the check's facts.
  - Under 10 dB, it adds a note that the music may cover words on a phone
    speaker, and points to `music-add --gain`.
  - `export-check FILE --talking` does the same for a file from Resolve.
  - It is a note, not a problem. How loud the song sits is Michael's call.
- **What has not changed:** the duck amount and the default gain.

## House look

Chiptune beds are thin and bright, mostly square and pulse waves. They
should crowd the words less than a full mix at the same level, though this
was not measured, so a gap at the low end (12 to 14 dB) may still read
clearly. Text-box blips belong in the gaps between
lines, not over words ([voice-sound.md](voice-sound.md)).

## Their own mix or a sound from the app (round 29, 30 Nov 2026)

Each Short's page names its sound: "Original Sound" when the uploader's own
audio plays, or a track's title when the Short uses one from YouTube's sound
library. Those names were read for the 232 Shorts in the creator study
(`data/technique-research/shorts_sound.csv`).

- **226 of 232 use their own audio.** That includes every Short with music
  under the voice, so these creators mix the song in their editor and upload
  the finished sound.
- **6 use a library sound.** Five use "Dernière danse": three by Alex
  Eubank, one by Luka and one by MekLuvin. One more MekLuvin Short uses
  "MONTAGEM ALQUIMIA (ULTRA SLOWED)".
- **Reach:** the six sit at the creator's median, from -1.08 to +0.81 on the
  study's reach scale (median -0.04). Six is too few to say more.

The editor already works this way. `music-add` mixes the song into the
export, which uploads as the creator's own sound. YouTube's library is only
worth trying for a trend sound. Instagram's audio
page and trending sounds are a separate question, for the trend-scout thread.

## Does the bed come up between sentences? (round 68, 4 Dec 2026)

A true duck lowers the music under each line and lets it rise in the gaps
between sentences. A steady bed stays put. `duckana()` (added to
`data/technique-research/avgap.js`, run after `gaprun`) reads the same
recording two ways:

- **Speech floor:** in each 1 s window that holds a word, the 10th percentile
  block (the bed between syllables); the median over the windows.
- **Pause level:** stretches of 500 ms or more with no word peak (no block
  within 6 dB of the voice), first and last block dropped; the median block.
- **Duck:** pause level minus speech floor. On synthetic mixes (bed at -32,
  words at -14) it read 0.2, 4.1 and 8.1 dB for a bed that rose 0, 4 and 8 dB.
  On real speech the speech floor carries some of the voice (breaths, room
  tails), so the reading leans low: only a clear positive number means a duck.

| Short | pauses (s) | speech floor | pause level | duck |
|---|---|---|---|---|
| Jun Yuh (`1TUqBo-GJDM`) | 9.9 | -30.9 | -30.1 | +0.8 dB |
| Vince Wilkinson (`bP-IxpAmtck`) | 2.8 | -29.0 | -35.7 | -6.7 dB |
| Alex Eubank (`xY9J8F-168w`) | 9.4 | -26.5 | -29.1 | -2.7 dB |
| Noah Anderson (`MOHjcm46oeo`) | 3.6 | -32.1 | -31.2 | +1.0 dB |
| The Tren Twins (`lHsRzZfMz7Q`) | 3.3 | -24.6 | -25.7 | -1.0 dB |

None of the five lets the bed rise between sentences: the most is +1 dB, well
under the 3 dB a listener notices. Vince's pauses are quieter than his speech
floor, which fits a song that drops out on his beats, not a duck. So the bed
is set once, low enough for the words, and left there. That is what
`music-add` already does (a dip of about 2 dB, held across short gaps, his
choice for consistent music), so no change to the editor.

House look: in pixel RPG edits the chiptune bed stays at one level the same
way; a beat where the music cuts out (a text box, a level-up) is a choice for
a moment, not a duck.

## Hard silence before a hit (round 69, 4 Dec 2026)

Round 68 showed the music never rises between sentences. The other way to use
the bed is to take everything out for a beat, voice and music, just before a
punchline or a hit. `dropana()` (in `data/technique-research/avgap.js`, after
`gaprun`) finds runs of 150 ms to 1.5 s where every 50 ms block sits 8 dB or
more under the floor (the bed between words). A pause with the music still
under it is not counted. On a synthetic mix it found both planted drops (0.4
and 0.8 s) and ignored a 60 ms blip and the normal pauses between sentences.

| Short | seconds read | hard silences | lengths |
|---|---|---|---|
| Vince Wilkinson, "how low can I get this?" (`bP-IxpAmtck`) | 60 | 10 | 150 to 300 ms, median 200 |
| Vince Wilkinson, "go to the gym" (`4G5xzjPOJvk`) | 36 | 0 | |
| Vince Wilkinson, chest exercises (`QfK0IWQ-6A8`) | 12 | 0 | |
| The Tren Twins, gym skit (`lHsRzZfMz7Q`) | 36 | 1 | 600 ms, into a loud line |
| The Tren Twins, "deep stuff" (`eaG-1yOTyNU`) | 27 | 0 | |
| Jun Yuh (`1TUqBo-GJDM`) | 36 | 0 | |
| Alex Eubank (`xY9J8F-168w`) | 36 | 0 | |
| Noah Anderson (`MOHjcm46oeo`) | 36 | 0 | |

- **Hard silence is rare.** 2 of 8 Shorts use it at all. The bed stays on
  under nearly every pause.
- **When it is used, it is short:** 150 to 600 ms, median 200 ms (4 to 18
  frames at 30 fps). Half of Vince's land straight onto a loud moment (the
  next 300 ms within 6 dB of his voice level).
- **It belongs to a format, not a creator.** Vince's challenge Short (one
  attempt after another) has 10 a minute; his other two have none. The Tren
  Twins' one sits before the punchline of a skit.

So the arsenal entry `pair-silence-drop` now carries these numbers: one or
two beats in a video, 0.15 to 0.6 s, landing on the hit. No change to how
the editor cuts: `music-add` keeps a steady bed, and a silence beat stays a
choice for a moment Michael names.

House look: in pixel RPG edits the same beat is the pause before a battle
hit or a level-up jingle: cut the chiptune for 6 to 10 frames, then land the
hit sound and the pop-up together.

## Next to measure

- The gap on Michael's own exports, once he has a reel with talking and music.
- Hard silence on more challenge and skit Shorts (round 69 found it in 2 of
  8), and whether those Shorts hold viewers better at that moment.
- Instagram Reels from the same creators. Instagram normalises differently.

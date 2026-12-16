# Text hold: how long on-screen text stays whole

Round 20. This note measures how long text sits whole and still on reference
Shorts. Round 13 ([text-animation.md](text-animation.md)) set the editor's
floor from subtitle standards, but it was not measured on Shorts.

## How it was measured

`data/technique-research/texthold.js` is pasted into a YouTube Shorts page in
the browser pane. Run `thstart(maxSec)`, then `thana()` once `__th.done` is
true.

- **Playback:** it plays the Short once, muted.
- **Text mask:** on every frame it keeps a mask of the text, using the same
  detector as the creator study: bright, low-saturation pixels with dark
  pixels within 3 px on both sides.
- **Moving footage is dropped:** a pixel counts only if it was also there one
  and two frames earlier. Without this, a white shirt print moving through a
  bench press read as 64 text changes in 31 s.
- **Blocks:**
  - Frames whose masks overlap (IoU of at least 0.75) form a run.
  - A run that keeps 80% of the last one and adds to it is the same block
    still building, such as words popping in.
  - Otherwise a new block starts.
- **What it reports for each block:**
  - **build:** the time until its last addition.
  - **hold:** how long it then stays whole.
  - **how it ends:** replaced, cleared, or on a cut.
- **Test:** a synthetic video checks it in headless Chromium. Words built at
  1.0 s, replaced at 2.5 s, cleared at 3.2 s and back at 3.5 s were all found
  within 0.07 s.

## The numbers

Five Shorts were measured on 29 Nov 2026. The first 36 s were measured where a
Short runs longer.

| Short | kind of text | blocks | whole-text hold | built word by word |
|---|---|---|---|---|
| MekLuvin, `Nl5lx5r76wY` (31 s, music, no speech) | statement lines | 9 | median 2.7 s, 0.6 to 11 s | 2 |
| Jun Yuh, `2lpsj7eMtaI` (31 s) | sentence captions | 7 | median 5.4 s, shortest 1.7 s | 2, build 1.7 s |
| Alex Eubank, `5P91lbPnT9k` (19 s) | sentence captions | 4 | 4.2 to 4.4 s | 2 |
| Vince Wilkinson, `d-3F7IIXJKk` (13 s) | exercise labels | 3 clean | 3.1, 2.6, 1.3 s | 0 |
| Noah Anderson, `MOHjcm46oeo` (81 s, 233 words/min) | word-by-word captions | 75 | median 0.34 s | (each is a word) |

On how far to trust these:

- **Vince:** after 7 s, short blips that end on cuts are text-like edges in
  the footage, not text. They are left out of the table.
- **Noah:** the fast footage made the cut counter unreliable (622 "cuts"), so
  how his blocks end is not used. His block length matches his speech: at 233
  words a minute, a word lasts 0.26 s.

## What it means

1. **There are two kinds of text.**
   - **Statement and sentence text:** a hook line, a label, or a caption that
     carries a whole thought. Of the 20 blocks that ended before the
     Short did, the middle half held 1.8 to 4.8 s, with a median of about
     3 s. Only one held under the 5/6 s floor (0.6 s).
   - **Word-by-word speech captions:** these change every 0.3 s because they
     follow the voice. The rules in [caption-timing.md](caption-timing.md)
     cover them, not this note.
2. **Longer lines hold longer.** Jun and Alex hold full sentences 4 to 5 s. A
   5 s hold on a 60-character sentence works out to about 12 characters a
   second, slower than Netflix's limits (20 for adults, 17 for children; corrected in round 121). The 5/6 s floor alone would
   let a long sentence leave before it can be read.
3. **Building word by word is used, but not often.** 6 of 23 statement blocks
   built in two or more steps, over 0.1 to 1.7 s. Most text arrives whole.

## What changed in the editor

- `textfx.read_hold(text)` returns the longer of 5/6 s or the text's length at
  17 characters a second.
- `text_fx` holds the whole text at least that long before its exit. It
  stretches only the time it needs to. For example, a 60-character line asked
  for at 2 s now holds 3.5 s.
- Short text keeps the length that was asked for: "PR" at 2 s stays 2 s.
- This is a floor for reading, not a style choice. Michael can still ask for
  any length above it.

## House look

- **Pixel text box:** in the games, the box types its line and waits for a
  button. The same rule applies here: the line stays whole for its reading
  time before the box closes or the next line starts.
- **Speed:** `pixel` typing at 0.05 s a letter already builds slowly, so the
  hold is counted from the last letter.

## On Instagram Reels (round 80, 5 Dec 2026)

`texthold.js` was run on Instagram reels in the browser pane, loaded from the burner's
localStorage through a blob-URL script (eval is blocked there): 3 Dylan Turner reels (@dt.1k)
and 2 Vince Wilkinson reels (@vince.wilkinson).

| reel | length | white text on screen | blocks | hold, completed blocks |
|---|---|---|---|---|
| Dylan, quads cue (DglR5rQSk9A) | 17 s | 65% of frames | 14, 10 built word by word | median 0.42 s, longest 1.3 s |
| Dylan, "8 plates" (DgizLkkzcQt) | 16 s | 59% | 16, 4 built | median 0.58 s, longest 1.1 s |
| Dylan, "Nice gesture" (Dgg7x6EThUf) | 46 s | 19% | 2 | one 5.8 s line |
| Vince, Day 57/100 (Dcg8jotszm_) | 77 s | none | 0 | |
| Vince, "14 days to Xenom" (DglHynFg8eb) | 78 s | 32% | 35, mostly blips | a few lines held 1.6 to 4.2 s |

What it shows:

- **Dylan's talking reels use phrase captions**: chunks of 2 to 4 words that build in over
  about half a second (median 0.46 s, 14 of 30 blocks built) and then hold about half a second
  more (middle half 0.42 to 0.74 s once blips under 0.2 s are dropped). That sits between
  Noah Anderson's one-word captions (0.34 s) and the sentence captions on YouTube (3 to 5 s).
  It is the `caption-timing.md` rule (follow the voice), in short phrases.
- **Vince's Day 57 log showed no white burned-in text at all** (and none in any colour until its
  last 1.6 s, round 82); the day count is written in the post caption ("Day 57/100, drop your check in!"). His other reel holds a few
  lines for 1.6 to 4.2 s, inside the 1.8 to 4.8 s statement range found on YouTube.
- **The detector only sees white text with a dark edge**, so coloured or neon text is missed
  (as `textmap.js` was in round 36), and its cut counter over-counted on Instagram's fast
  footage (152 "cuts" on Day 57, where round 77 counted 19); fixed in round 81, below.

For his reels: on a talking reel, phrase captions of 2 to 4 words that hold about half a second
match Dylan; a statement or title line still wants 2 to 5 s. On his 100-day log, the day count
can live in the post caption, as Vince's does, or on screen with `series_header` for the first
second or two; both are used.

House look: phrase captions fit the typing dialogue box, two to four words typed in over about
0.4 s then held about 0.5 s, never the franchise's name or logo.

## Cut counter fixed (round 81, 5 Dec 2026)

`texthold.js` counted a cut whenever one frame's change beat 6 times the median of the last 30.
When the page hands over the same picture more than once (Instagram, about 44 reads a second
on 30 fps video), that median sits near zero and ordinary motion counts as a cut: 202 "cuts" on
Vince's Day 57 reel. It now keeps each frame's change and, in `thana()`, re-marks cuts with the
creator-study rule used by `avsync.js` and `direction.js` (a local peak above max(7, 6 x the
median of real changes), at least 0.25 s after the last cut). On the same reel it finds 23 cuts,
against 19 from `rfcut()` in round 77, with the first cut at 0.94 s (0.97 s there). The
"ends on a cut" column can now be trusted on Instagram and on fast footage like Noah Anderson's.

## Coloured and neon text (round 82, 6 Dec 2026)

`thstart(maxSec, true)` swaps the white-only mask for a colour-blind one: any pixel brighter than
150 with a pixel at least 70 darker within 3 px on both sides, a bright stroke on a darker ground
whatever its hue. The same stability filter and block logic follow. To find a title held through
a whole reel, count how often each text pixel is on and keep the screen bands where pixels are on
in 80% or more of frames.

- **Dylan Turner, quads cue (DglR5rQSk9A, 6 cuts):** text on screen in every frame (white-only:
  65%). One band is held in 80% or more of frames, 13 to 21% down the frame: his neon title, held
  the whole reel, as read by eye in round 36 (13 to 27%). Under it, phrase captions change about
  every 1.4 s (median hold 1.38 s with title and caption measured together).
- **Vince Wilkinson, Day 57/100 (Dcg8jotszm_, 20 cuts by the new counter):** text in only 3% of
  frames, all in the last 1.6 s. So his daily log really has no on-screen text until the very
  end, coloured or not; the day count is in the post caption.
- **Limit:** on a reel that is one locked-off shot (Dylan's "8 plates", DgizLkkzcQt), bright edges
  in the room (lights, plates) hold as long as a title does and fill six bands. The held-title read
  needs a few cuts to change the background; treat it as unreliable on a single shot.

For his reels: Dylan's pattern, a title held in the top band (13 to 21%) for the whole reel with
short phrase captions under it, fits a cue or teaching reel; the `placement` 'title' slot covers
the band. A daily log can run with no burned-in text, as Vince's does.

## A powerlifter's talking Shorts, and a meter fix (round 99, 7 Dec 2026)

**Fix first.** On youtube.com the page moves `currentTime` between video frames, so
`texthold.js` stored the same picture up to ten times over (it reported 243 "frames" a
second on a 30 fps Short). Its noise filter, "text that held still for 2 frames", then meant
a few milliseconds. It now keeps a row only for a new picture (or every 1/30 s on a truly
still one): the same Short reads 32 frames a second. This is the likely cause of the 622
"cuts" on Noah Anderson's Short in the first table above; Instagram plays frame by frame
and was not affected.

**Russel Orhii**, three of his talking Shorts, first 30 s each (raw numbers in
`data/technique-research/rounds/r99.json`):

| Short | text blocks | median hold | text on screen |
|---|---|---|---|
| "-20 aura" gym skit (IaWEJw3lryI) | 21 | 0.22 s | 45% of the time |
| enough protein (rkNVPrWkM_4) | 39 | 0.29 s | 57% |
| camera gear (jUtn_AqPbCA) | 40 | 0.16 s | 38% |

- **He captions speech word by word**, like Noah Anderson (0.34 s): blocks hold 0.16 to
  0.29 s, up to 40 in 30 s, which is a word at a time at a fast talking pace. None of the
  statement-line text of round 20 (holds of 2 to 5 s) shows up.
- Text is on screen 38 to 57% of the time, so the captions come and go with the speech
  rather than sitting under every frame.

For the editor: the word-by-word house captions are the right default for a talking lift
Short; nothing changes. Caveat: three Shorts, white-text detector only, not checked by eye.

House look: word-by-word captions in the pixel style type in one word at a time, which the
typing dialogue box can do as well.

## Gym-challenge Shorts: MekLuvin (round 102, 7 Dec 2026)

`texthold.js` (research kit) on three of MekLuvin's stranger challenges, first 30 s
each (summaries, and block starts and holds for the first two, in `data/technique-research/rounds/r102.json`):

| Short | text blocks | a second | median hold | text on screen | holds over 1.5 s |
|---|---|---|---|---|---|
| "I Got HUSTLED at The Gym" (k_826GiBQO4) | 58 | 1.9 | 0.21 s | 88% | 3.8 s at 11.2 s, 5.9 s at 23.4 s |
| "Testing Blue Collar Strength" (2GCS-43TmwQ) | 85 | 2.8 | 0.22 s | 84% | 3.5 s at 18.9 s |
| "How Much Can The Average Man Deadlift?" (NghlacaDQs4) | 114 | 3.8 | 0.18 s | 94% | none |

- **Word-by-word captions nearly all the time.** Holds of 0.18 to 0.22 s, the same as
  Russel Orhii (round 99) and Noah Anderson, but on screen 84 to 94% of the time against
  Russel's 38 to 57%: someone is always talking (him, the stranger, the bet), and the
  captions carry both sides of the conversation.
- **The long holds sit on the long shots.** Each hold over 1.5 s starts within 0.15 s of a
  cut into a shot of about 4 s or more (11.1 to 15.0 s, 23.2 to 29.2 s, 18.9 to 22.8 s),
  the longest shots in these Shorts; round 101 found the attempts are where he holds a
  shot. So on a held shot the word-by-word stream stops and one block stays up. Not checked by eye: it may be a label (the weight, the bet) or the
  last word left up while nobody talks.
- No title held through the Short (`thheld` found none on two of them).

For the editor: house captions already go word by word. One gap the numbers suggest: during
a held attempt, keep one short label up (the weight or the stake) instead of a caption
stream. That is a creative choice for Michael, so it is noted here, not built.

House look: during the attempt, a single pixel label box (the weight, like a move name in a
battle) holds still for the whole shot; the typing dialogue box goes back to word by word
after the lockout.

## Skits: The Tren Twins (round 105, 7 Dec 2026)

`texthold.js` on the same four skits (first 30 s; raw numbers in
`data/technique-research/rounds/r105.json`):

| Short | text blocks | median hold | text on screen |
|---|---|---|---|
| "Natty days" (8IctMS6njg0) | 6 | 0.18 s | 22% |
| "When someone asks who's the stronger twin" (rTq4jw24fHo) | 7 | 0.29 s | 15% |
| "Deep stuff" (eaG-1yOTyNU) | 43 | 0.18 s | 46% |
| "Manic mike Protein hack" (Mwo1C4VVeUE) | 9 | 0.83 s (6 build up) | 100% |

- **The big skits barely caption**: text on screen 15 to 22% of the time, against 84 to 94%
  for MekLuvin's challenges (round 102). The acting carries them; a few words flash up.
- The one talking bit ("Deep stuff") captions word by word, about half the time.
- The 8 s "hack" Short keeps phrase captions up the whole time, building a line over
  0.8 s holds. (Its frame count is high, 51 a second on a looping 8 s Short, so treat its
  numbers as rough.)

For the editor: captions stay his choice per video. For a skit, the reference is few or no
captions on the acted lines; word-by-word captions fit the talking and challenge formats.

## The reading-speed source, checked (round 121, web, 16 Dec 2026)

Netflix's English (USA) timed-text guide sets reading speed at "up to 20 characters per second" for adult
programmes and 17 for children's, at most 42 characters a line and two lines, and no subtitle under 20 frames
(4/5 s at 24 fps) ([style guide](https://partnerhelp.netflixstudios.com/hc/en-us/articles/217350977-English-USA-Timed-Text-Style-Guide),
[timing guidelines](https://partnerhelp.netflixstudios.com/hc/en-us/articles/360051554394-Timed-Text-Style-Guide-Subtitle-Timing-Guidelines)).
So `textfx.READ_CPS = 17` is Netflix's children's rate, not its adult one, as this note once said. It stays at 17
on purpose: on a phone the text competes with a moving picture and the reference creators hold long lines slower
still (about 12 a second, above). The 5/6 s floor matches Netflix's 20-frame minimum.

## Next to measure

- Hold time against word count, using YouTube's caption track for the words.
- A held-title read that works on single-shot reels (needs the room masked out).

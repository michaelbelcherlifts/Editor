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
   second, slower than Netflix's 17 for adults. The 5/6 s floor alone would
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
- **Vince's Day 57 log showed no white burned-in text at all** (coloured text would be missed,
  see below); the day count is written in the post caption ("Day 57/100, drop your check in!"). His other reel holds a few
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

## Next to measure

- Hold time against word count, using YouTube's caption track for the words.
- Coloured and neon text on Instagram (a colour-agnostic text mask).

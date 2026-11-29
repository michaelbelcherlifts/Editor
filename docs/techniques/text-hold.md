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

## Next to measure

- The cut counter in `texthold.js` misreads very fast footage. It could use
  the creator study's cut rule instead.
- Hold time against word count, using YouTube's caption track for the words.
- The same measurement on Instagram Reels.

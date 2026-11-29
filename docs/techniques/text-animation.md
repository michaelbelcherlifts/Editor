# Text animation timing

Round 13. Sources are interface-motion guides and readability guides, not
measurements of the reference creators' Shorts. Those come later (see "Next to
measure").

## The numbers

| what | number | source |
|---|---|---|
| an entrance on a phone screen | 225 ms (about 7 frames at 30 fps) | Material Design (M1), duration and easing |
| an exit | 195 ms, a little shorter than the entrance | Material Design (M1) |
| a full-screen move | up to 375 ms; "over 400ms may feel too slow" | Material Design (M1) |
| a short title (2 to 5 words) | "around a second or more, plus animation time" | Cursa, text animation for readability |
| the shortest subtitle event | 5/6 s (25 frames) | Netflix timed-text style guide, cited by OpenDesign |
| the slide distance for a word | 20 to 60 px | Cursa |
| the overshoot on a pop | 90 to 95%, or 105% | Cursa |

The idea that matters most comes from OpenDesign's two readability notes:
count only the *stable window*. That is the time the text is whole and still,
after the last letter has landed and before the exit starts. It is not the
layer's length. A 4 s scene with a 1 s build and a 1 s dissolve gives only 2 s
of reading. Neither note gives a fixed seconds-per-word rule. As a check,
divide words by stable seconds; a figure near 600 words a minute is far too
fast.

## What the editor does

- Most `text_fx` entrances run 0.22 to 0.45 s, which is in or near the
  Material range for a phone. `flicker` (0.6 s) and `bounce`, `drop`, `wipe`,
  `spin`, `blur_in` and `split` (0.45 s) are longer. Those are fine as one
  showpiece but slow for every caption.
- A staggered entrance adds up. `letters` waits 35 ms a letter, so a 32-letter
  line takes about 1.3 s to assemble. Before this round, a short `duration`
  could start the exit the moment the last letter landed, with no time to
  read.
- **Fixed in this round:** `text_fx` now always holds the whole text still
  for at least 5/6 s (`MIN_STABLE`) before its exit. It lengthens the overlay
  only when the duration asked for would cut that short.
  `textfx.assembled_at(text, entry)` says when the last unit lands.

## When to use what in his reels

- **Hook text in the first second:** use a fast entrance (`pop`, `slam`,
  `snap`, or `step_pop` in the house look), so the line is readable by about
  frame 10. A letter-by-letter build spends the hook's first second building
  instead of saying something.
- **Long lines:** stagger by word, not by letter. A 6-word line with `rise`
  lands in about 0.9 s; the same line with `letters` takes about 1.2 s, and
  the gap grows with every letter.
- **Exits:** keep them shorter than entrances. The exit is always 0.3 s here,
  and `snap` or `none` is fine on a cut.

## The house look

The RPG text box types its words, which is a letter build. Keep the type speed
about where the games keep it (1 to 2 frames a letter), and hold the full box
for at least 5/6 s, longer for a full sentence, before the next box. The
`pixelbox` look with `typewriter` now gets that hold automatically. The
stepped entrances (`step_pop` 0.24 s, `step_drop` 0.2 s) already sit inside
the phone range.

## Next to measure

- Entrance lengths and stable windows on reference Shorts, by frame stepping
  in the browser pane: how fast Vince Wilkinson and Noah Anderson build their
  on-screen text, and how long it holds whole.
- Words per stable second for hook text against reach in the creator study
  (`text_changes`, `text_share`).

Round 20 measured holds on Shorts and added a reading-time floor for long text: see [text-hold.md](text-hold.md).

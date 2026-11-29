# Loops: does a Short that runs back into itself do better?

Round 15. Measured on the creator study (232 Shorts from 11 creators,
`data/creator-study/records/`), plus the checks already in `story.loop_check`.

## What a loop is

A Short replays as soon as it ends. A *loop* hides the seam, so the replay
feels like one video. There are three ways to hide it:

- **Words:** the last line stops on a lead-in ("...and that's why") that the
  first line finishes, or echoes the hook's words. `loop-check` looks for
  this.
- **Sound:** keep room tone or music running to the last frame, so the
  replay doesn't open on silence.
- **Picture:** end in the opening shot, so the jump back to frame 1 doesn't
  show as a cut.

Editing advice usually says loops raise replays and so reach. This round
checks the picture part against real numbers.

## The numbers

`loop_gap` in the creator study is how different the last frame is from the
first: the difference in brightness plus the difference in red against blue.
0 means the same frame.

- **Most reference Shorts don't loop the picture.** The median gap is 22.
  Only 12% are under 5 (close to the same frame), and a quarter are over 40.
- **On its own, a bigger gap goes with slightly more reach.** Within each
  creator, rho is +0.14 (p 0.04, n 232). That matches the study README, where
  4 of 11 creators had more reach on clips that don't loop and none had
  less.
- **That comes from movement, not the ending.** Clips with a bigger gap also
  move more (rho +0.31), and movement goes with reach (rho +0.18). With
  movement, cuts per minute and length held equal, the link drops to rho
  +0.03 (p 0.62): nothing.
- **Creators differ,** with small samples per creator. Noah Anderson (+0.67,
  n 20) and Luka (+0.70, n 15) do better with no picture loop. MekLuvin
  (-0.27, n 27) and Vince Wilkinson (-0.23, n 26) lean a little towards a
  loop.

So a matching last frame is neither a win nor a loss in this data. The word
loop (an unfinished last line) isn't measured here, because the study's
transcripts are cut at 450 characters and have no timings.

## What changed

`loop-check`'s picture note now says that a matching last frame is only worth
it when the words loop too, and gives the numbers. It still lists the seam
problems first, which cost the replay its first second: a tail after the
last word, a fade to black, or the sound dying away.

## For his reels

- Cut the tail after the last word, and never fade to black (`loop-trim`).
  These cost the replay its opening.
- Use a word loop when the script allows it, such as a series hook he
  repeats each episode.
- Don't reshoot or reorder for a matching last frame. His reference creators
  rarely do it, and the data shows no gain.

## The house look

The pixel look has a natural loop: the last frame cuts back to the battle
start or the opening text box, like a game's attract mode starting over.
`px-rewind` (a clock runs back to 0:00) and `px-pair-deadpan-loop` from the
arsenal do this on purpose. Offer them for a series or a joke, not as a
default.

## Next to measure

- Word loops: whether the last line leads into the first, from full timed
  transcripts of reference Shorts.
- Replays: average view duration over 100% on his own Instagram insights,
  against `loop-check` findings on the same reels.

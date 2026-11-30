# Most replayed: where viewers watch long videos again

Round 32, 30 Nov 2026. YouTube's "most replayed" graph (the hill over the
progress bar) read from the watch pages of the creator study's 22 long
videos (`data/creator-study/clips.csv`: 13 Sam Sulek, 9 TOGI). 16 have a
graph; 11 of those have chapters. Measured with
`data/technique-research/heatmap.js` in the browser pane; per-video numbers in
`data/technique-research/longform_replayed.csv`.

The graph is 100 bins, one per 1% of the video, scored 0 to 1 against the
most replayed bin. It counts how often each moment is watched, seeks and
rewatches included. It is **not** a retention curve: a peak can be people
jumping to a moment as well as watching it twice. Sixteen videos from two
creators is a small sample, and nothing here was checked against reach.

## The numbers

| what | result |
|---|---|
| replay peaks (0.5 or more) within a bin of a chapter start | 25 of 58, against 16.9 by chance (1.5×) |
| the 2% after a chapter start, against the video's median bin | 2.2× (median of 11 videos; every one above 1.3×) |
| where the most replayed moment sits | Sam: median 40% of the way in (6 of 7 between 9% and 41%). TOGI: median 84% (7 of 9 at 67% or later) |
| the opening bin | 0.12 to 0.87 of the top, median 0.38: the start is watched more than the median bin (0.17) in all 16 |
| the last 5% | median 0.11, under the median bin in 12 of 16: endings are skipped or left |
| by tenth of the video (median score) | 0.20, 0.15, 0.20, 0.25, **0.29**, 0.24, 0.20, 0.20, 0.18, 0.14 |

What it shows:

- **Chapter starts pull viewers.** The first seconds of each chapter are
  watched about twice as much as an ordinary moment, so people use chapters
  to jump. A chapter title that names the moment ("Hitting 315", not "The
  workout") is where they land, which is why a chapter has to open on its
  own hook ([re-hooks.md](re-hooks.md)).
- **Story videos peak at the payoff, vlogs at the main event.** TOGI's
  most replayed moment is the result late in the video (a reveal, the final
  race, the verdict), in line with the long-form target of the payoff in the
  last 40% (`longform.py` `payoff_from` 0.6; Jeff Nippard at 73 and 75%,
  [long-form.md](../long-form.md)). Sam's vlogs peak earlier, median 40%; in
  two of them the top bin is the start of the workout chapter (36% and
  41%), so viewers skip the talk to reach the lifting. The payoff rule is
  for story videos; a training vlog's peak is the training.
- **The middle holds best and the end is left.** Scores rise to the middle
  tenth and fall at the end. The last 5% is the least watched: a long
  ending after the payoff is skipped, which supports `outro_max` (end within
  90 s of the payoff).

## When to use it in Michael's videos

- Long-form story videos (the 760 to 900 kg quest, a meet day): put the
  answer late, as now, and give every chapter a title that names its moment.
- A training-day vlog: viewers jump to the lifting, so give the workout its
  own chapter, reach it by about 40%, and do not pad the end.
- Once his own long videos have enough views for a graph, run
  `heatmap.js` on them: a peak at a moment is the clip to cut into a Short.

## How to do it here

- `uv run stylebrain longform-check ...` already checks the payoff share
  and the outro length. Chapter titles are his to write; offer titles that
  name the moment.
- The graph is in the page itself (`macroMarkersListEntity` with
  `MARKER_TYPE_HEATMAP`), so `hmget` reads it with an ordinary same-origin
  fetch, four pages at a time.

## The house look

A replay peak in his own video is the moment for the pixel treatment
(level-up pop-up, HP bar), because it is where viewers come back. Chapter
cards in the house look (an area sign as the chapter title) sit exactly
where viewers land.

## Next to measure

- More creators with long videos (Noah Anderson, Jun Yuh, Jeff Nippard) to
  see whether the story-against-vlog split holds.
- Whether the top moment's position goes with reach across 50 or more videos.

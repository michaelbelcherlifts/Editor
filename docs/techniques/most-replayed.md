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
| the last 5% | median 0.11; against each video's own median bin it is under in 8 of 16, so endings vary (corrected in round 33) |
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
- **The middle holds best.** Scores rise to the middle tenth and the last
  tenth scores lowest. The last 5% itself is mixed (under the video's
  median in 8 of 16), so this does not settle how long an ending can be;
  `outro_max` (end within 90 s of the payoff) stays as it is.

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

## Round 33: Jeff Nippard (30 Nov 2026)

The 14 newest long videos on his channel (12 to 38 minutes, 2.4 to 20
million views), same script. Jun Yuh and Noah Anderson were tried too: only
1 of 14 and 2 of 14 of their long videos have a graph (YouTube shows it
only past some number of views), so they are left out. Jeff's rows are at the end of
`longform_replayed.csv`. Only the top position and chapter columns are filled; the other columns were not saved this round.

| what | Jeff (14) | Sam and TOGI (16, round 32) |
|---|---|---|
| replay peaks at a chapter start | 59 of 96, chance 40.1 (1.5×) | 25 of 58, chance 16.9 (1.5×) |
| the 2% after a chapter start, against the median bin | 1.8× (12 with chapters) | 2.2× |
| most replayed moment, median position | 75% (10 of 14 at 59% or later) | Sam 40%, TOGI 84% |
| opening bin against the median bin | 2.4× | about 2.2× (0.38 against 0.17) |
| last 5% against the median bin | 0.81× | 1.0× (8 of 16 under) |

- **Chapters pull viewers on all three channels**, Jeff's list videos
  included: "The Only 25 Exercises" and "Best and Worst Glute Exercises"
  (26 chapters each) have 16 and 10 peaks at a chapter start, where viewers
  jump to the item they want.
- **The late payoff holds for Jeff too** (median 75%). His two transformation
  videos ("How ripped can I get my brother in 100 days", "How much muscle did
  I gain in 365 days") are the exceptions, with the top moment at 9% and 13%.
  Why was not checked: the frames there were not looked at.
- **Endings are mixed on all three channels** (Jeff 0.81× the median
  bin, Sam and TOGI 1.0×): no rule about ending length comes out of this.

So for Michael's long videos the payoff-late rule stands for story and
experiment videos, a list video should have a chapter per item, and a
training vlog's peak is the training.

## Round 34: what the early peaks in Jeff's transformation videos are

Both of Jeff's transformation videos peak early, unlike his other videos.
Frames were read at the top bins by seeking in the browser pane:

- "How Much Muscle Did I Gain In 365 Days?" (33 min, top bin 9%, 180 to
  200 s): the starting body scan. He lies on the scanner, then stands
  shirtless with a card reading "15.8% BODY FAT" and the lean mass beside it.
- "How Ripped Can I Get My Brother In 100 Days?" (38 min, bins 9 to 14% all
  0.56 to 1.0, 203 to 316 s): the brother's Day 1 cards (front and back
  poses with "30.5% BODY FAT", then "DAY 1: weight, height, body fat,
  target"), then the plan cards (calories 1,800, protein 164 g, the weekly
  split).

So the most replayed moment of a transformation video is **the starting
numbers and the plan**, not the reveal at the end. Viewers come back to the
"before" stats to compare against, and to the plan to copy it. (Two videos
from one creator; the final reveal is also replayed, but less.)

For Michael's stat maxing series this is the stat sheet: `pixel_skills`
(the levelling save screen, his real numbers, "DAY 1 OF STAT MAXING")
already draws it. On a Day 1 or a check-in video:

- show the sheet with a real still of him (front, then back, like Jeff), and
  hold it long enough to read every line (3 s at least; see
  [text-hold.md](text-hold.md));
- follow it with the plan as its own card (what changes this block), since
  that is the second most replayed part;
- in a long video, give the stats their own chapter so viewers can jump back
  to them.

## Round 35: powerlifting meet vlogs (2 Dec 2026)

Twelve long meet videos with a graph, found by a YouTube search for meet-day
and first-meet vlogs (`data/technique-research/meet_vlogs_replayed.csv`; the
same `heatmap.js`, ids in the file). Russel Orhii's channel was tried first:
none of his last 20 videos has a graph.

- **The most replayed moment is a lift in 9 of 12** (a deadlift in 5, a squat
  in 3, a bench in 1). The other 3 are the result: the award ceremony, the
  post-meet recap 11 s after its chapter starts, just after the final deadlift, and the results chapter of a
  100-day challenge. Not one top moment is in prep, weigh-in or travel.
- **The lifting section is replayed about twice as much as the prep before it**
  (median 2.0x across the 8 vlogs that have a prep section; 7 of 8 above 1x;
  the one below has a big cold open that lifts its prep average).
- **People skip the prep.** In these vlogs the lifting starts at a median of
  about 34% of the video, and as late as 69%. Three of the top moments sit
  within 11 s of a chapter start (deadlift warm-up, award ceremony, post-meet
  recap), which reads as viewers clicking the chapter to get to it.
- Competition coverage (two IPF Worlds class battles) peaks on the final
  squat and again on the final deadlift: the last attempt of a lift is the
  moment, not the opener.

### What it means for Michael's meet videos

- Keep the build-up short and give each attempt its own chapter with the
  weight in the title ("Deadlift 3: 320 kg"), so the jump-to lands on the bar
  and not on warm-ups (now said in `stylebrain outline challenge`, round 37). The `challenge` outline already puts the attempt at 58%
  to 88%; these graphs say the prep before it is the part to trim.
- The final attempt of each lift and the total are the two beats to slow down
  for: the pixel HP bar or level-up card on the total, the stat-card counter on
  the bar weight. Hold each card at least 3 s (round 34).
- Use the most replayed attempt as the flash-forward in the first seconds.
- Creative calls stay his; nothing in the editor's defaults changed.

## Round 45: "I tried X for 30 or 100 days" videos (3 Dec 2026)

Eleven challenge videos with a graph and chapters, found by a YouTube search
for skill and 100-day challenges (`data/technique-research/challenge_replayed.csv`,
the same `heatmap.js`). This is the shape of a stat maxing skill quest.

- **The test or the result is the most replayed moment in 6 of 11**: the final
  results card or scan (4: powerlifting, fake steroids, busy dad, dopamine
  detox, at 61% to 96%) or the test event itself (2: the boxing sparring
  night at 50%, the skate park challenges at 89%).
- **A lesson is the top moment in 3 of 11**, early (9% to 27%): the pro
  barista's training, the mountain bike day-3 drill, the aim routine. People
  come back for the one thing they can use.
- The other two are the opening (Wii Fit) and a mid-video talk (the diet).
- **The first moment is replayed above the video's median in 11 of 11**, as in
  every earlier set.

### What it means for stat maxing

Each skill (running, shooting, lock picking, FPV, and so on) is a quest with
the same three beats viewers come back for:

1. Day 1 stats on screen (round 34: the starting numbers are the replay in
   transformation videos).
2. One clear lesson early, the drill that made the difference, shown so it can
   be copied.
3. A real test at the end with the number: the timed run, the group size on
   paper, the lock opened against the clock, as a before-and-after stat card
   (the pixel level-up screen in the house look, held at least 3 s).

Nothing in the editor changed; the `challenge` outline already ends on the
attempt and the result.

## Round 46: timed runs and races (3 Dec 2026)

Fifteen videos of a timed run or race with a graph and chapters (a mile or
5K attempt, a bodybuilder against the mile, ultramarathons), found by YouTube
searches for mile and 5K attempts
(`data/technique-research/run_attempts_replayed.csv`, the same `heatmap.js`).
This is the shape of his 2-mile quest (13:25 now, 12:00 the target).

- **The finish is the most replayed moment in 8 of 15**: the line, the watch
  and the time, at 62% to 98% (median 88%). The four short mile and 5K
  videos with a finish peak sit at 62% to 95%.
- **A moment in the run is the top in 4 of 15**: the pace check halfway, the
  overtake for the lead, the first lap. In 3 of those 4 the result is the
  second highest peak (0.74 to 0.97 of the top).
- **The finish or result is in the top three peaks in 14 of 15**; the
  course-record film peaks at its cold open (its 88% peak has no chapter to
  confirm it is the finish).
- One personality bit tops a video: a bodybuilder styling his hair before
  the mile (43%), above the run itself.
- **The run starts at a median of 37% of the video** in the 8 short attempts
  with chapters (9% to 58%), close to the meet vlogs' 34% (round 35).
- **The first moment is replayed above the median in 15 of 15.**

### What it means for the 2-mile quest

- Put the time on screen at the finish and hold it: the clock is what people
  come back for. In the house look this is the stat card (2-MILE 13:25 to the
  new time, the bar filling), held at least 3 s.
- Show the split at halfway on screen: the mid-run pace check is the other
  moment that pulls replays.
- Get to the run by about a third of the video; the prep is the part people
  skip.
- Creative calls stay his.

Editor change: the `challenge` outline's last chapter now says to hold the
number on screen at the finish.

## Round 47: does the top moment's place go with views? (3 Dec 2026)

The newest 30 long videos each from Jeff Nippard, Will Tennyson and Jesse
James West, and 15 from Renaissance Periodization (105 with a graph;
`data/technique-research/channel_replayed.csv`, the same watch-page read as
`heatmap.js`). Views are compared only within a channel, after taking out the
video's age (log views on log days since posting, per channel), and each
link is tested by shuffling views within each channel 4,000 times.

| Graph feature | Link with views (Spearman, within channel) | p | Per channel (Jeff, Will, Jesse, RP) |
|---|---|---|---|
| Where the top moment sits | +0.08 | 0.43 | +0.19, -0.03, +0.35, -0.46 |
| Height of the first moment | -0.24 | 0.02 | -0.65, +0.11, -0.09, -0.39 |
| Last 5% (the ending) | +0.15 | 0.12 | +0.10, +0.25, +0.11, +0.14 |
| Has chapters | -0.04 | 0.72 | +0.15, -0.19, -0.26, +0.34 |
| Length | -0.07 | 0.49 | |

- **Where the most replayed moment sits does not go with views.** The
  channels disagree in sign, and a top moment in the last quarter (37 videos)
  sits at the same views rank as the rest (median 0.48 against 0.51). Rounds
  32 to 46 say what the top moment is (the payoff, the lift, the finish), not
  that putting it late earns more views.
- **A tall first moment goes with fewer views**, mostly on Jeff's channel.
  This is most likely a result, not a cause: when more people come for the
  payoff and skip to it, the opening is a smaller share of the replays. It is
  not a reason to make openings weaker.
- An ending replayed more leans the same way in all four channels (+0.10 to
  +0.25) but is not clear of chance with 105 videos.
- Chapters and length show nothing within a channel.

What it means: keep building long videos around the payoff (rounds 34 to 46),
but nothing here says to move it later or earlier to get more views. No
editor change.

## Round 48: the same test on 233 videos (3 Dec 2026)

Five more channels added to round 47's four: Matt Does Fitness (30),
Jujimufu (21), Larry Wheels (27), Mike Thurston (30) and Greg Doucette (20),
the newest 30 long videos each, those with a graph (233 videos, 9 channels;
same file). The test is now a script:
`uv run python data/technique-research/channel_replayed.py`.

| Graph feature | Link with views (within channel) | p | Channels positive |
|---|---|---|---|
| Where the top moment sits | +0.04 | 0.54 | 5 of 9 |
| Height of the first moment | -0.18 | 0.008 | 2 of 9 |
| Last 5% (the ending) | +0.14 | 0.046 | 7 of 9 |
| Ending against the median | +0.14 | 0.048 | 7 of 9 |
| Has chapters | -0.04 | 0.54 | 4 of 9 |
| Length | +0.07 | 0.26 | 5 of 9 |

- **Where the top moment sits still has nothing to do with views** (+0.04
  on 233). Settled for these channels.
- **The tall first moment going with fewer views holds** (7 of 9 channels
  negative). As in round 47, the likely reading is that a video many people
  come to for the payoff has a smaller share of replays at the start.
- **A replayed ending goes with more views, weakly**: +0.14 in 7 of 9
  channels. With 8 features tested, p 0.046 is not strong evidence on its
  own. A replayed ending is what a video with a payoff people rewatch looks
  like (rounds 32 to 46), so this agrees with ending on the result, and is
  not a reason to change the edit beyond that.

No editor change: the `challenge` outline already ends on the result held on
screen (round 46).

## Round 65: which chapter titles pull replays (3 Dec 2026)

The 161 videos with chapters in round 48's set (1,501 chapter starts after
the first; `data/technique-research/chapter_titles.csv`). For each chapter
start: the most replayed of the three bins from the start, against the
video's median. Each title is ranked among its own video's chapters, the
effect of position (first, middle, last third) is taken out, and each
wording feature is tested by shuffling it within each video 1,000 times.

- **A chapter start is replayed 1.94x the video's median** (median of
  1,501), close to round 32's 2.2x. Later chapters pull a little more than
  early ones (1.79x in the first third, 2.02x in the last).
- **The wording of the title barely matters.** Of 11 features, none is
  clear of chance once 11 tests are counted:
  - a number in the title (134 chapters): +0.04 of a rank, p 0.03, the
    biggest steady effect, and small;
  - a question (24): -0.11, p 0.08;
  - "results", "verdict", "final", "recap" (85): -0.06, p 0.10. People do
    not jump to the chapter called results any more than to the others;
  - first person, "how/why/what", all-caps words, short or long titles,
    sponsor chapters: nothing.
- So the break itself is what pulls the replay, not the words on it.

What it means: keep using chapters, one per beat (round 32), and put the
number in the title where there is one (the weight on the bar, the time,
the day), as the `challenge` outline already says (round 37). Don't spend
time polishing chapter wording, and don't title the payoff chapter
"results": name what happens in it.

## Round 66: more chapters, more views (3 Dec 2026)

The chaptered videos in round 48's set, in the 7 channels with at least 10
(154 videos; chapter counts in `data/technique-research/channel_chapters.csv`),
through the same test as round 48 (views within the channel after taking out
age, shuffled within channel).

| Feature | Link with views (within channel) | p | Per channel |
|---|---|---|---|
| Number of chapters | +0.27 | 0.001 | positive in 7 of 7 (+0.13 to +0.41) |
| Minutes per chapter | -0.15 | 0.05 | negative in 5 of 7 |
| Length | 0.00 | 0.97 | mixed |

- **Videos with more chapters got more views, in every channel.** The
  length of the video has nothing to do with it, so this is about how many
  beats the video has, not how long it runs.
- The median chapter is 2.6 minutes (quartiles 1.9 to 3.4). Jeff Nippard
  runs the shortest (1.6 minutes, often 20 or more chapters).
- This is a link, not proof: a video with more going on has more chapters
  and may get more views for that reason. Either way, it says the same
  thing as rounds 32 and 65: give every new beat its own chapter.

Editor change: `structure_check` now gives this finding when a long video has
fewer than 4 chapters, and no longer reads more than 10 as too many.

## Round 67: the round 48 test on story and vlog channels (3 Dec 2026)

Round 48 found a weak link between a replayed ending and views on 9 gym
channels. To see whether it holds outside gym teaching, the same script ran on
8 story and vlog channels: Yes Theory (29), Ryan Trahan (30), Airrack (30),
Mark Rober (30), Sam Sulek (18), Nick Bare (27), The Tren Twins (27) and Chris
Bumstead (29), the newest long videos with a graph, 220 in all
(`data/technique-research/story_replayed.csv`;
`uv run python data/technique-research/channel_replayed.py --csv data/technique-research/story_replayed.csv`).

| Graph feature | Link with views (within channel) | p | Channels positive |
|---|---|---|---|
| Where the top moment sits | +0.01 | 0.88 | 4 of 8 |
| Height of the first moment | -0.22 | 0.002 | 1 of 8 |
| First moment against the median | -0.23 | 0.001 | 1 of 8 |
| Last 5% (the ending) | -0.06 | 0.42 | 3 of 8 |
| Ending against the median | -0.04 | 0.57 | 3 of 8 |
| Has chapters | +0.03 | 0.67 | 3 of 8 |
| Length | +0.09 | 0.21 | 5 of 8 |

- **The replayed-ending link does not hold here** (-0.06, 3 of 8). With round
  48's p of 0.046 among 8 features, it was most likely chance. Ending on the
  result is still right for challenge videos (rounds 45 and 46 measured where
  people replay), but a replayed ending is not a sign of more views.
- **A tall first moment goes with fewer views again**: -0.22 here, -0.18 on
  the gym set, 453 videos and 17 channels in all, negative in 14 of 17. A first
  bin far above the rest of the graph means many people watched the start and
  few watched on, so this is the hook-to-body drop showing up in the graph, a
  result and not a cause. For an edit it says the same as the retention notes:
  the second beat has to start before the opening's promise wears off.
- **Where the top moment sits** still has no link (+0.01). Settled on both
  sets.
- **Chapters** can't be judged here: Mark Rober and Airrack use none, Ryan
  Trahan and Yes Theory only on some. Round 66's count test (gym channels)
  stays the one to go by.

House look: nothing new to draw. No editor change: no check used the
round 48 ending link.

## Next to measure

- Whether a short build-up (lifting before 30%) goes with more views across
  30 or more meet vlogs.
- Bigger channels with story vlogs (Noah and Jun have too few views for a
  graph on most videos).
- Whether the first-moment drop (rounds 48 and 67) can be read per video as a
  hook check, against a creator's own median graph.

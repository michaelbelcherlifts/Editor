# What goes with reach inside a creator

Round 108 (16 Dec 2026, cloud only). Script: `uv run stylebrain drivers` (`src/stylebrain/drivers.py`), run on the
creator study (232 YouTube Shorts, 12 creators, `data/creator-study/records/`).

## How it is measured

Views differ about 1,000x between creators, so a pooled comparison mostly finds who the creator is. Here every
attribute and the reach (log10 views against the creator's own median) are taken against the creator's own
average, the clip's age is held in a least-squares fit, and the p value comes from shuffling the attribute inside each
creator. "Creators the same way" counts creators (8 clips or more) whose own clips lean the same way. The effect is
the reach multiple for one standard deviation more of the attribute. 65 attributes are tested, so only p under about
0.0008 survives the number of tests.

## The numbers (2,000 to 5,000 shuffles)

| attribute | per standard deviation | p | creators the same way |
|---|---|---|---|
| cuts 3 to 10 s in | 1.30x | 0.0004 | 10 of 11 |
| cuts per minute | 1.30x | 0.0002 | 7 of 11 |
| median shot (longer) | 0.76x | 0.0002 | 7 of 11 |
| longest shot (longer) | 0.77x | 0.0002 | 7 of 11 |
| words per minute | 1.35x (1.30x with cuts held) | 0.0002 | 5 of 7 |
| cuts in the first 3 s | 1.26x | 0.003 | 6 of 10 |
| text on frame 1 | 1.23x (1.19x with cuts held) | 0.004 | 7 of 10 |
| movement in the picture | 1.22x (1.19x with cuts held) | 0.007 | 8 of 11 |
| movement in seconds with no cut | 1.20x (1.16x with cuts held, p 0.04) | 0.02 | 7 of 11 |

- **A creator's faster-cut Shorts do better than their slower ones**, mostly from 3 to 10 s in (10 of 11 creators).
  Shorter shots and no long held shot go the same way. This is the strongest, most shared lean in the data.
- **Faster speech goes with reach** on top of faster cutting.
- **Text on the first frame and a moving picture** lean the same way, weaker (they would not survive 65 tests alone).
- Round 108's pacing shapes do not: no shape beats another (`pace-shape --library`); one takes sit lower (0.78x).

## What does not go with reach (same test)

- Colour and light: saturation 1.05x (p 0.47), brightness 1.05x (p 0.50), warmth 1.13x (p 0.10). A more colourful
  grade buys nothing here, which fits his rule never to boost saturation.
- Zooms and punch-ins: 1.00x to 1.01x (p 0.93 to 0.97).
- Hook and title wording: a number, money, "you", "me", a superlative or a warning in the hook or the title, 0.88x to
  1.17x, none under p 0.03. A question in the spoken hook leans up (1.17x, p 0.03, 7 of 9 creators), too weak for 65 tests.
- Music, the share of the Short spent talking, the loop gap and where the text sits on screen: no clear lean.

## The spoken opening (round 109)

The same test on the words of the opening (the first ~450 characters of speech, `transcript_start`, 196 Shorts with
speech): first-sentence length, starting on "I"/"my" or on "so"/"today", the share of "you", a turn word (but,
actually, instead ...), a question, a number, a stakes word. None goes with reach: a number leans up (1.16x, p 0.05,
7 of 10 creators), everything else sits between 0.90x and 1.07x. This matches the blind story scores of 27 Nov: what
the opening says, measured this simply, does not separate a creator's better Shorts. How fast it is said does
(words per minute, above). `stylebrain drivers --attrs open_number,open_turn,...` reruns it.

## What it means, and what it does not

These are leans, not rules. The effects are steady but small next to everything else that sets a Short's views (the
first model fit, 27 Nov, found edit attributes explain about 4% of within-creator reach). A creator's faster Shorts
may also be their better ideas. Use them as tie-breakers: when two cuts tell the same story, take the one that
changes picture more often from 3 to 10 s in, drops the longest hold, keeps the words moving and puts text on frame
1. `review` and `technique-check` already point at long shots, slow pace and a late first cut.

House look: the 3 to 10 s stretch is where the pixel pop-ups and the battle-transition flash earn their keep. A
cutaway or a pop-up there changes the picture without cutting the line.

## Next to measure

- The same table on Michael's own Instagram insights (`drivers` reads any records folder in the study format), with
  reach, follows and saves as outcomes, once his records hold results.
- Whether the 3 to 10 s lean holds in the research rounds' full-frame cut times (rounds measure every frame).

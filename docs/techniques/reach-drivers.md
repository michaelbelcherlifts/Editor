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

## What published work says (round 110, web, 16 Dec 2026)

- **Feature films got faster, and moved more inside the shot.** Cutting and colleagues measured 160 Hollywood films,
  1935 to 2010. Average shot length fell from about 10 s to under 4 s after 2000 (r -0.75). Motion inside the shot
  rose (r 0.58), and in recent films shorter shots carry more motion (r -0.46). Camera moves fell, so the motion is
  in the subject. Source: "Quicker, faster, darker", *i-Perception* 2011,
  https://pmc.ncbi.nlm.nih.gov/articles/PMC3485803. A follow-up on 295 films, 1915 to 2015, finds the same trend:
  "Temporal fractals in movies and mind", *Cognitive Research* 2018, https://pmc.ncbi.nlm.nih.gov/articles/PMC5849648.
  Neither study has viewer data; the link to attention is the authors' inference.
- **No peer-reviewed study tying cut rate to Shorts retention turned up.** An arXiv preprint (Upfluence, 2024, 250
  creators) measures only views, likes and comments around a channel's first Short:
  https://arxiv.org/pdf/2402.18208. Vendor blogs ("one cut every 2-4 seconds", "captions raise retention 15-25%";
  OpusClip, https://www.opus.pro/blog/ideal-youtube-shorts-length-format-retention) give no data or method: unverified.
- **Against ours**: the creator study's median shot is 3.75 s (201 Shorts with a cut; median 9 cuts a minute at the
  study's frame rate, which misses fast runs), close to the films' under-4 s. The within-creator lean above, faster
  cutting and a moving picture going with reach, is the same direction as the films' century-long drift, and it is
  the only evidence in hand that ties pace to an outcome.

## Length (round 113, 16 Dec 2026)

Same test, 232 Shorts from 11 creators, age held, 2,000 shuffles:

| Attribute | Reach per SD more | p | Creators the same way |
|---|---|---|---|
| length in seconds | 1.04x | 0.60 | 5/11 |
| log length | 0.95x | 0.47 | 6/11 |
| log length, cuts per minute held | 0.97x | 0.67 | 6/11 |
| cuts per minute, log length held | 1.29x | 0.0005 | 7/11 |

Inside a creator, a longer or shorter Short does not reach more. The cut-rate lean is not a length effect in
disguise: it stays at 1.29x with length held. So pick length for the story, then keep cuts coming.
Run it again with `uv run stylebrain drivers --attrs log_length,cuts_per_minute --hold log_length`
(do not hold `log_length` while testing `length_s`: they are the same thing).

## Where the cuts sit (round 114, 16 Dec 2026)

Cuts per second in each stretch of the Short, from the per-second timeline (a stretch counts only when the Short
reaches its end), 3,000 shuffles, age held:

| Stretch | Alone | Overall cuts per minute also held | Creators the same way (alone) |
|---|---|---|---|
| seconds 0-3 | 1.26x, p 0.003 | 1.16x, p 0.05 | 6/10 |
| seconds 3-6 | 1.30x, p 0.0003 | 1.19x, p 0.013 | 11/11 |
| seconds 6-10 | 1.21x, p 0.007 | 0.99x, p 0.93 | 10/11 |
| seconds 10-20 | 1.33x, p 0.0003 | 1.12x, p 0.13 | 7/10 |
| after 20 s | 1.19x, p 0.03 | 0.81x, p 0.003 | 6/10 |

Alone, every stretch leans up, because a faster editor is faster everywhere. With the overall rate held, the
picture is front-loaded: for the same number of cuts, more of them in seconds 3-6 goes with more reach (every
creator leans that way), and more of them after 20 s goes with less. That agrees with round 8 (cuts thinning
toward the end go with reach) and the 0.6x last fifth in `technique-targets`. The late-cuts result is one test of
five and the creators' own leans were not refit with the rate held, so treat it as a lean, not a rule. Run:
`uv run stylebrain drivers --attrs cuts_0_3_rate,cuts_3_6_rate,cuts_6_10_rate,cuts_10_20_rate,cuts_20_on_rate --hold cuts_per_minute`.

## Text placement, text changes, shot variety, loops (round 115, 16 Dec 2026)

Same test, 3,000 shuffles, overall cuts per minute held (alone in brackets):

| Attribute | Reach per SD more | p |
|---|---|---|
| text changes per 10 s | 1.15x (1.17x) | 0.07 (0.05) |
| uneven shot lengths (shot_cv) | 1.08x (1.18x) | 0.29 (0.03) |
| loop gap | 1.06x (1.13x) | 0.38 (0.09) |
| text high on screen | 0.94x (0.93x) | 0.35 (0.30) |
| share of time with text | 1.01x (1.04x) | 0.85 (0.61) |
| caption lines per minute (106 clips) | 1.00x | 1.00 |

None passes the bar for six tests (p under 0.008). Uneven shot lengths only look good because they come with
faster cutting. How much text, where it sits and how a Short loops do not go with reach inside a creator: those
stay style choices, set by `placement` and his looks, not by reach.

## The longest shot, the first cut, the first word (round 116, 16 Dec 2026)

Same test, 3,000 shuffles, cuts per minute held (and length too for the first two rows):

| Attribute | Reach per SD more | p | Creators the same way |
|---|---|---|---|
| longest shot (s) | 0.83x | 0.005 | 7/11 |
| first cut at (s) | 0.86x | 0.03 | 5/11 |
| share of time with speech | 0.94x | 0.38 | 7/11 |
| first word at (s) | 0.95x | 0.52 | 4/10 |

At the same pace and length, the Short whose longest single shot is shorter does better: one long hold costs
even when the rest is cut fast. The study's longest shot runs 8 to 20 s (middle half, median 13 s).
`technique-check` now flags a longest shot over 13 s on Shorts of 20 s or more, except lifts (shown whole, his
rule) and challenge attempts (one take, round 101). A late first cut leans the same way but misses the bar; when
the first word lands does not matter here.

## Does the lean last? (round 117, 16 Dec 2026)

Each creator's Shorts split into the older and newer half, 2,000 shuffles, age held:

| Half | Cuts per minute | Cuts 3 to 10 s in |
|---|---|---|
| older (115 clips) | 1.20x, p 0.06, 5/9 creators | 1.21x, p 0.06, 7/9 |
| newer (117 clips) | 1.30x, p 0.002, 7/10 | 1.30x, p 0.005, 7/10 |

The lean points the same way in both halves and is a little stronger in the newer one, so it is not one old
run of luck. Creators did not all speed up over time either: 5 of 12 cut faster in their newer half (Jun Yuh 8.9
to 18.9 a minute; Alex Eubank and Noah Anderson slowed, 18.4 to 3.5 and 15.0 to 4.2). Run:
`uv run stylebrain drivers --halves`.

## Movement with pace held (round 119, 16 Dec 2026)

3,000 shuffles, age and cuts per minute held:

| Attribute | Reach per SD more | p | Creators the same way |
|---|---|---|---|
| motion (whole Short) | 1.19x | 0.015 | 8/11 |
| motion inside held shots | 1.16x | 0.04 | 7/11 |
| share of time zooming | 1.01x | 0.93 | 3/9 |

Movement keeps a lean of its own beyond cutting (just inside the bar for three tests), and some of it is movement
inside shots, not cuts. Zooms add nothing, so it is the subject or a moving camera, not a push-in. For his shoots:
film the moving part (walking in, the lift, the handheld follow) rather than adding digital zooms afterwards.

## Brightness and contrast (round 120, 16 Dec 2026)

3,000 shuffles, age, cuts per minute and motion held: contrast 0.91x (p 0.14), brightness change after 3 s 1.10x
(p 0.15), brightness in the first 3 s 0.95x (p 0.50), overall brightness 1.01x (p 0.91). None goes with reach
inside a creator. The grade stays his taste (calm `neon` by default), not a reach lever.

## Speech rate with pace held (round 122, 16 Dec 2026)

3,000 shuffles, age and cuts per minute held: words per minute 1.30x per SD (p 0.002, 5 of 7 creators with
enough talking clips, 135 clips); voice variation (speech_v) 1.08x (p 0.23). Faster speech goes with reach on its
own, not only because fast talkers cut fast. For his talking reels this backs cutting pauses and retakes tight
(the autopilot skill, `stylebrain tighten`) rather than slowing the delivery; it says nothing about speeding up the audio itself.

## Text on the first frame, with pace and motion held (round 123, 16 Dec 2026)

3,000 shuffles, age, cuts per minute and motion held: text on frame 1 1.20x (p 0.007, 7 of 10 creators); text
anywhere in the first second 1.09x (p 0.20). A title already up on the very first frame keeps its lean once pace
and movement are held; text that arrives a little later does not. When a reel has an on-screen hook, have it up
from frame 1 rather than animating it in.

## All together: how much do edit choices explain? (round 124, 16 Dec 2026)

One least-squares fit inside each creator with cuts 3 to 10 s in, motion, text on frame 1, the longest shot and
length (age held), 232 Shorts, 12 creators. Scored two ways: on the clips it was fitted on, and leaving each
creator out in turn and predicting that creator's Shorts from the other eleven.

| Fit | Explained, fitted clips | Explained, creator left out |
|---|---|---|
| age alone | 14% | 13% |
| age + the five edit attributes | 27% | 19% |
| age + cuts per minute only | 20% | 17% |

Inside each fit: cuts 3-10 s 1.18x, motion 1.19x, text on frame 1 1.20x, longest shot 0.85x, length 1.04x per
SD. On a creator the model never saw, the edit choices add about 6 points to what age alone explains, and about
four fifths of why one of a creator's Shorts beats another is still unexplained: the idea, the story, the topic
and luck, which this data cannot see. The edit levers are real but small; the idea comes first (matches
first-model results and his "story over visuals" rule). Run: `uv run stylebrain drivers --combined`
(add `--attrs a,b,c` to try another set).

## Topic words (round 125, 16 Dec 2026)

Each word (3+ letters, common words left out) in a Short's title or spoken opening that appears in 15 or more of
the 232 Shorts, 82 words, tested present or absent like an attribute (age held, 500 shuffles). None comes near the
bar for 82 tests (p under 0.0006): the lowest are "people" 0.85x (p 0.008), "make" 1.22x, "feel" 0.85x, "today"
1.18x (p 0.012-0.016), about what chance gives among 82. No topic word lifts a creator's Short in this data; the
idea matters (round 124) but not in a way single words can show. Run: `uv run stylebrain drivers --words`.

## Talking Shorts and music-led Shorts apart (round 126, 16 Dec 2026)

Split at speech over half the time; 2,000 shuffles, age held:

| Attribute | Talking (196) | Music-led (36, too few creators for a per-creator count) |
|---|---|---|
| cuts per minute | 1.29x, p 0.0005, 9/10 creators | 1.23x, p 0.32 |
| cuts 3 to 10 s in | 1.28x, p 0.0005, 10/10 | 1.55x, p 0.05 |
| motion | 1.23x, p 0.01, 7/10 | 1.01x, p 0.98 |
| text on frame 1 | 1.22x, p 0.008, 6/9 | 1.41x, p 0.007 |
| longest shot | 0.75x, p 0.0005, 6/10 | 1.00x, p 1.00 |

The levers come from the talking Shorts, which is most of the study and the kind of reel he makes most. In
talking Shorts one long hold costs the most (0.75x per SD longer). Music-led Shorts are too few to say much;
frame-1 text and early cuts lean the same way there. Run: `uv run stylebrain drivers --only talk` (or `music`).

## Where the longest shot sits (round 128, 16 Dec 2026)

The middle of each Short's longest uncut stretch, as a share of its length: 54 Shorts put it in the first third,
106 in the middle, 72 in the last (median 0.50). Against reach, age held, 3,000 shuffles: 0.91x per SD later
(p 0.20) in all Shorts; in talking Shorts, with the longest shot's length and cuts per minute also held, 0.88x
(p 0.07, 7 of 10 creators). Where the long hold goes barely matters; how long it is does (round 116). A slight
lean says a long hold late costs a little more, which fits the front-loaded cutting of round 114 only loosely.
Run: `uv run stylebrain drivers --only talk --attrs longest_place --hold longest_shot,cuts_per_minute`.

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

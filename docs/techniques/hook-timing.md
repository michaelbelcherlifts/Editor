# Hook timing: what happens in the first second

Round 16. Measured on the creator study: 232 Shorts from 11 creators
(`data/creator-study/records/`). Each Short's reach is ranked against the same
creator's other Shorts, so a big channel doesn't outweigh a small one.

## The numbers

| first-second habit | how common | link with reach (within creator) |
|---|---|---|
| text on screen on frame 1 | 63% of Shorts | **rho +0.22, p 0.0009**: the clearest hook signal in the study |
| cuts in the first 3 s (more of them) | median 0 | rho +0.14, p 0.035 |
| first cut inside 1.5 s | 12% (27 Shorts) | median reach rank 0.62 against 0.50 for the rest, p 0.048 |
| first word after 0.5 s | 19% of the Shorts with speech (37 of 197) | none: median reach rank 0.52 against 0.52, p 0.88 |
| when the first word comes (as a number) | median 0.0 s, 90th percentile 3.4 s | none: rho -0.04, p 0.58 |

What it says:

- **Put text on frame 1.** This is the habit that goes with reach most
  clearly. It agrees with the hook research in `library/hooks/`.
- **A change in the first 1.5 s helps a little.** Only 1 in 8 reference
  Shorts cuts that early, so it stands out. This counts cuts only, not
  overlays (see `first_change_text`).
- **A short silence before the first word doesn't hurt.** Shorts whose first
  word comes after 0.5 s did as well as the rest. What usually fills that
  half second is a picture that is already doing something: a lift under
  way, or text on screen.

Limits: this shows things that go together, not cause and effect. There are
11 creators and 232 Shorts, and the timings come from the study's
frame-and-transcript scan (about 0.2 s resolution).

## What changed in the hook check

- `dead_air` is now a note, not a problem, when the first meaningful word
  comes by 1.0 s with nothing before it. Filler before the first word ("so
  um hey guys") or a wait over 1.0 s is still flagged as a problem.
- The "no text hook on frame 1" problem now cites this measurement.

## For his reels

1. Text hook on frame 1, 3 to 8 words, in the hook slot (`placement`).
2. Start mid-lift or mid-sentence. If the first word comes a beat late
   because the bar is already moving, leave it.
3. If the edit allows, put a cut or punch-in before 1.5 s. A text pop counts
   as a change for the viewer, though the study only measured cuts.

## The house look

Frame 1 in the pixel look is the dialogue box already open with the hook
typing, or a battle-start flash into the first shot. The box is the text
hook, so it needs to be readable on frame 1 (`step_pop` or a box that is
already open, not a slow `typewriter` build; see
[text-animation.md](text-animation.md)).

## What the platforms say (round 111, web, 16 Dec 2026)

None of the platforms' own pages gives a measured lift; these are their stated practices.

- **TikTok For Business**, "Creative best practices for performance ads" (updated June 2025,
  https://ads.tiktok.com/help/article/creative-best-practices?lang=en): the hook in the first 6 s, the offer in the
  first 3 s, 9:16 at 720p or more, content inside the UI safe zone, sound on, text at "5-10 words per second". The page
  calls them practices that "have worked well for advertisers", with no data.
- **Instagram's Reels guide**, as reported by Social Media Today (28 Sep 2026,
  https://www.socialmediatoday.com/news/instagram-shares-reels-creation-tips-in-new-guide/): engaging "from the first
  second"; a text overlay as the hook; captions as well as overlays, for accessibility; 3-15 s for trends and one-liners,
  15-60 s "the sweet spot" for tutorials and day-in-my-life, 60 s-3 min for stories and how-tos. No numbers behind them.
- **YouTube Help**, "YouTube Shorts upload tips" (https://support.google.com/youtube/answer/12921536): Shorts run up to
  3 minutes; post on a schedule. Nothing on hooks, captions or pacing. In 2023 YouTube said no length is favoured and
  most Shorts thumbnails are never seen (TechCrunch, 25 Aug 2023).

Against ours:
- The first-seconds advice matches what the creators do: text on frame 1 leans up (1.23x, reach-drivers.md), and the
  first change of picture comes early.
- TikTok's "5-10 words per second" of text is far faster than the editor's reading rule (17 characters a second, about
  3 words; `textfx.READ_CPS`, from subtitle practice) and faster than the reference creators' word-by-word captions,
  which follow speech (a word every 0.16 to 0.29 s, about 3 to 6 a second, round 99). Ads with a few words flashing are a different job;
  the rule stays.
- Length bands are the guide's opinion; his own insights decide length (`backtest`).

## The opening metrics (round 118, web, 16 Dec 2026)

- **Instagram skip rate:** the share of a Reel's views where the viewer skips within the first 3 seconds. It
  replaced "view rate" (watched past 3 s) in Reels insights in 2025, beside a per-Reel retention chart, and joined
  the Insights API in December 2025 ([Meta for Developers](https://developers.facebook.com/blog/post/2025/12/03/instragram-api-updates/),
  [Social Media Today](https://www.socialmediatoday.com/news/instagram-adds-retention-insights-reels/758464/)).
  Meta says it shows how engaging the opening is. Instagram gives no "good" skip rate; tiers on third-party sites
  ([Metricool](https://metricool.com/instagram-reel-analytics/)) are their own opinion.
- **YouTube:** the Studio help page names "Stayed to watch", the share of times viewers stayed past the first
  seconds of a Short ([YouTube Help](https://support.google.com/youtube/answer/12220281)). A swipe past is not a
  view: a view needs a "meaningful threshold" of watching that YouTube does not publish, and Shorts recommendations
  run on the swipe feed. YouTube's Shorts lead also said length should fit the story, and that posting time,
  volume, and deleting and reposting are not ways up
  ([TechCrunch, 2023](https://techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions/)).

What it means for us: both platforms score the first 3 seconds on their own, which is why `hook-check` and the
round 114 result (cuts in seconds 3-6 go with reach) matter. Neither platform says what moves the number. When he
reads a reel's insights, log its skip rate (`trial-result REEL VERSION --skip-rate` for trial versions) so his own reels can answer that later.

## Next to measure

- Hook text length (words on frame 1) against reach, from frame sheets.
- The same table on his own Instagram reels once there are 30 or more.

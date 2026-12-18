---
name: content-calendar
description: Use when Michael wants to plan what to post, such as "plan next week", "what should I film", "add this idea", "move that reel to Friday", "what's on the calendar", "how did this week go" or "which posts get a coaching link".
---

# Planning the content

The plan lives in `library/content/plan.json` (not committed). It holds the idea
backlog, the series, the posts on the calendar and the settings. Nothing in it
posts anything: Michael presses post himself, then tells you, and you record it.

## The pieces

- **Idea**: one piece of content with a pillar, format, hook, where it is filmed,
  the shots, and its production status: idea, planned, recorded, edited,
  approved, posted, measured. An idea with `hold` set (a reason, such as "needs a
  runner friend") stays out of weekly plans.
- **Post**: an idea on a date and platforms with a call to action. A reel goes to
  Instagram, TikTok, YouTube Shorts and Facebook by default; long-form to YouTube.
- **Pillars** (weights in `plan-settings`): strength 0.5, run 0.2, humour 0.2,
  life 0.1. Life is the cool guy side (Army, range days, lock picking, FPV
  drones, food), always with a lifting angle in the hook.
- **Series**: `mid-at-both` and `strong-vs-runner` to start; episodes number
  themselves. Add more with `series-add`.

## Series days

A series can own a weekday (`"day": "Mon"` in its entry in plan.json, or
`"Sat (every other week...)"`; add `(odd)` to run on the other weeks, so two
fortnightly series can share a day, e.g. Fri teammate / Fri physique check). `plan-week` puts the series' next ready episode
on that day first, keeps the rest of its episodes for their day in later weeks,
and fills the other days from the backlog. Series marked `merged_into` have no
day of their own. Michael asked for series so people follow along (28 Nov).

## Batch filming

Michael films in one sitting on Sunday, about 4 hours, for ~70% of the week
(28 Nov). `shoot-list WEEK` puts every reel and carousel of that week in the
batch session the Sunday before it (settings `batch`: day, hours, target
share, minutes per piece) and says whether it fits in the hours. Ideas marked
`"one_off": true` (time-limited trends) and long-form keep their own film-by
date. Mark dated trend ideas `one_off` when you add them. Order the session by
location so he changes setup as few times as possible.

## Stories

Michael wants stories every day (28 Nov). `plan-stories WEEK` gives each day its
theme (Mon training, Tue run, Wed a normal day, Thu send me your lifts, Fri food,
Sat cool guy, Sun weekly check-in with the same-spot physique photo) plus, for
every post that day, a share frame and a sticker (poll, a question box for the
next series episode, or the coaching link on coaching posts: coaching asks
belong in stories). `story-add DATE TEXT` adds one by hand; hand-added stories
survive replanning. `stories --start DATE` shows them; they also appear on the
`calendar --html` page. Themes are editable in settings `story_days`.
Brackets in story text are his real numbers; never fill them in.

## Rules

- Protect the baseline (McKeaveney): each reel is judged against his recent
  average, and three weak reels in a row drag it down. Post the strongest
  finished reels, and when one looks weak say so and suggest holding it, or
  running it as a trial reel, rather than posting it to fill a slot. Trial reels
  are also the place to A/B test two hooks for the same video.
- Posting time, hashtags and posting every single day matter little; quality
  reels per week matter. Never suggest the promote / boost button for organic
  growth.
- Never frame anything around competing at worlds. Never invent his numbers in
  a hook: leave `[weight]`-style placeholders until he gives the real figure.
- Creative choices are his. Propose; he approves (`plan-approve`) or changes.
- Calls to action are planned on purpose: at most `coaching_per_week` coaching
  links (teaching strength posts), follow on series episodes, and at least
  `no_cta_share` of posts with no ask at all.
- Change one thing per command, and say what changed in one line.

## Commands

```
uv run stylebrain idea-add "TITLE" --pillar strength --hook "..." [--format reel] [--series KEY]
    [--location gym] [--shots "a;b"] [--cta save] [--score 77] [--draft PATH] [--hold "reason"]
uv run stylebrain idea-import FILE.json [--source trend|clip|analytics]   # a JSON list of ideas
uv run stylebrain idea-list [--status idea] [--pillar run]
uv run stylebrain idea-set ID --status recorded | --set hook="..." --set score=81 --set hold=none
uv run stylebrain plan-settings [--set volume.reel=7 --set volume.long-form=0.5 --set pillars.life=0.1]
uv run stylebrain plan-week [DATE|next-week]       # proposes; shows what is short in the backlog
uv run stylebrain plan-approve [DATE|next-week]
uv run stylebrain calendar [--start today --days 14] [--html page.html]
uv run stylebrain post-add IDEA DATE [--cta coaching] [--platforms instagram,tiktok]
uv run stylebrain post-set POST --date 2026-12-04 | --cta none | --status dropped
uv run stylebrain post-result POST --url URL --views N --sends N --saves N --follows N --enquiries N
uv run stylebrain shoot-list [DATE|next-week]      # what to film, by location, with the recording guide
uv run stylebrain week-report [DATE|this-week]     # planned versus posted, with results
uv run stylebrain social-import library/social/NAME/package.json --reel POST   # carousels and stories
uv run stylebrain crosspost POST [--video cut.mp4]          # captions, titles, hashtags per platform
uv run stylebrain crosspost-week this-week [--make]        # which reels are ready for every app
```

## Bets: every reel tests something

Michael treats posting like day trading: each reel is a bet, stated before it
goes out, and scored after. Tag ideas with `--hook-type` (the types in
`hooks`), `--topic` (one short tag, such as lift-teach, gym-joke, run-test,
food, army, range, lockpick, fpv), `--pace` (fast: 11 to 15 s; steady: 21 s+)
and `--goal` (reach: sendable, judged on reach or shares per 1,000; follows:
useful or who-he-is, judged on follows per 1,000). Set tags before seeing any
numbers. Targets are in `plan-settings` (`hit_reach`, `share_target`,
`follow_target`), taken from his 2026 insights.

Plan each week around one comparison (two hook types on the same topic, fast
against steady, one hook type across topics) so the results can say something.
`uv run stylebrain bets` scores measured posts and each tag; a group under five
posts is "too few to call", and nothing is a rule until it holds on a later export.

## Feeding the backlog

- `library/hooks/ideas.json` holds researched ideas, each built on a hook type
  that has proven itself on YouTube (the videos are named in its `note`). Import
  it once with `uv run stylebrain idea-import library/hooks/ideas.json --source trend`;
  ideas with `[weight]`-style gaps wait for his real numbers before filming.
  When the backlog runs short, write new ideas from `uv run stylebrain hooks
  --examples --niche NICHE` and the `for_michael` lines in `library/hooks/patterns.json`.

- Clip candidates (auto-clipping), trend reports and analytics ideas arrive as a
  JSON list: each item needs `title` and `pillar`; optional `format`, `hook`,
  `series`, `cta`, `location`, `shots`, `note`, `score`, `draft`, `status`,
  `hold`. Use `idea-import FILE --source clip` (or `trend`, `analytics`).
- When a draft is cut, `idea-set ID --status edited --set draft=PATH`, and add
  its virality score with `--set score=N` from `stylebrain score`.

## A week, start to finish

1. Friday or Saturday: `plan-week next-week`. Show him the plan, the shortfalls
   and the call-to-action mix. Change what he asks, then `plan-approve`.
2. `shoot-list next-week` and send it to him: grouped by gym, track, range,
   kitchen, with film-by dates (two days before posting by default).
3. As he films and cuts, move statuses along (`recorded`, `edited`, `approved`).
4. When a reel is cut, `crosspost POST` (see the cross-post skill) and show him
   each platform's text.
5. When he says he posted, `post-result POST --platform NAME --url ...`; add
   numbers later, per app.
6. End of the week: `week-report this-week`, and relay planned versus posted.

## The box check (16 Dec 2026)

Every reel idea is planned as a loop chain, not a premise. Write the note with
`uv run stylebrain idea-loop ID --premise ... --loop1 ... --close N --loop2 ... --rehook ... --length "40 to 50 s" --hook "first line"`
and before any push run `uv run stylebrain box-check --start DATE --days N`. It lists each planned reel whose
note has no loop chain, whose first loop closes after 6 s, whose hook leads with his physique or his
knowledge, or that leaves his program or fitness. A hook that opens on the lift is allowed and gets a note (his choice, 18 Dec). Fix what it lists; do not push around it.
`uv run stylebrain zyloh-ideas maybezyloh-tiktok.tsv` writes then-and-now ideas from his old Minecraft clips for `idea-import`.

His eleven content laws (16 Dec 2026, `content-laws`): give each idea a `laws` list in the `idea-loop` batch (or
`uv run stylebrain box-laws --tag ID=before,gap`), then run `uv run stylebrain box-laws --start DATE --days N`. It
counts the planned reels serving each law and names any law nothing serves. A law with nothing is a gap to raise
with him, not a reason to bend an idea.

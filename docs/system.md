# The system: one loop from idea to results and back

Written 29 Nov 2026 after Michael said the work was living in chat and in Claude's notes instead of in the software:
"my intent is to make this a automated machine so that you don't have to keep burning tokens ... I don't feel like
we're building a system right now". This is the map of the machine, what each part reads and writes, what is missing,
and the order it gets built in. `docs/PRD.md` lists requirements by workstream and `docs/template-plan.md` covers
templates, recipes and the projection in detail; this document ties them together and does not repeat them.

## The loop

```
          KNOW  ->  PLAN  ->  MAKE  ->  JUDGE  ->  DISTRIBUTE  ->  MEASURE  ->  LEARN
            ^                                                                     |
            +---------------------------------------------------------------------+
```

| Stage | Question it answers | Runs on | State |
| --- | --- | --- | --- |
| Know | What has he told us, and does the software hold it? | `library/knowledge/`, `know*` | built (phase 1) |
| Plan | What gets made this week, and what is each video for? | content calendar, hooks, intents | built; every post has an intent (`plan-intents`) |
| Make | How is it cut, styled, sounded and checked? | edit list, arsenal, looks, songs, checks, recipes | built piece by piece; assembled by hand or autopilot |
| Judge | Is it good, for what it is meant to do? | rubric score, intent lens, tier | built (phase 1); projection missing |
| Distribute | Where, when, how many versions, what follows? | trials, cross-post, publish, reposts, clips, PS2 stories | commands exist; nothing plans them together |
| Measure | What happened? | insights export, trial results, ledger | typed in or imported from a file |
| Learn | What should change next time? | `learn`, `backtest`, `trial-learn`, `ledger-*`, `bets` | separate tools, no shared record |

The rule that makes it a system and not a set of tools: **every stage reads and writes files, with stable ids, and no
stage depends on what Claude remembers.** Claude's job shrinks to the judgement calls listed at the end.

## Know: the knowledge base

`library/knowledge/` is where his input lives now.

- `directives.json`: every rule, preference and finding (72 public, 11 private at the start). Each has an id, the day,
  his words, the rule in one line, where it applies, and a `state`: **built** (code, a check or a setting holds it),
  **partial**, **recorded** (written down, nothing stops it being broken), **gap**, **backlog**.
- A built rule carries a `verify` entry (a constant's value, a command that must exist, a file). The test suite runs
  every one, so if someone changes `signature.DEFAULT` away from `neon` or drops `rep-check`, a test fails and names
  the rule and the day he said it.
- A rule that words can break carries a `check` (terms, patterns, pairs on one line). `know-check` tests hook lines,
  scripts, captions, ideas and whole recipes; `script-check` and `idea-add` run it already.
- `intents.json`, `distribution.json` and `verdicts.json` hold the lenses, the posting policy and his own tier calls.
- `library/knowledge/private/` is not committed (the repository is public). It holds rules built on his numbers or on
  plans he has not made public. The master copy is in the project files folder `knowledge/private/`.

Commands: `know --scope edit`, `know --gaps`, `know-add`, `know-check`, `know-verify`. The house rules a first cut
reads (`rules`) now print the standing rules for an edit as well.

How new input is handled from now on: `know-add` the same turn, as a gap. Then either build what holds it and mark it
built with a verify entry, or leave it in `know --gaps`, which is the honest backlog of things he said that nothing
enforces.

## Plan

| Piece | Where | Reads | Writes |
| --- | --- | --- | --- |
| Idea backlog, series, calendar, shoot lists, stories | `content.py` | plan.json, distribution policy | plan.json (private) |
| Hook types, proven examples, playbooks | `library/hooks/`, `story.py` | | |
| Scripts and hook checks | `story.py`, `script` skill | knowledge check | |
| Trend reports | burner account, `docs/trend-scout.md` | | ideas marked `one_off` |
| Bets | `content.py` (`bets`) | results | a score per bet |

Every idea can carry an `intent` from the lens file (`idea-add --intent`, `idea-set ID --set intent=NAME`). When none
is set it is read from what is known: a coaching ask is a coaching video, a goal of reach or follows is that lens,
anything else is the default. `plan-intents WEEK` shows the week's mix and lists the posts whose intent was only read.

Gap: there is no target mix yet (how many reach bets, follow builders and coaching asks a week should hold). That is
his call, and then results should move it.

## Make

One video, command by command, as it runs today:

1. Footage in: `footage-pull` (Drive inbox or card) into the footage library.
2. Read the footage by script: `transcribe`, `reps` and `lifts` (rep and lift times), `poses`, `bodypose`.
3. First cut: `auto` (retakes, pauses, captions) or by hand through the edit list. `rules` first.
4. Framing: `reframe`. Lifts: `rep-check`, `rep-trim`.
5. Style: a look (`arsenal-looks`), text and effects from the arsenal by story beat, a grade (`signature-use`, neon by
   default), a song (`song-get`, `music-add`), sounds (`sfx-auto`).
6. Checks: `rep-check`, `placement-check`, `hook-check`, `know-check`, `export-check`.
7. Out: `export`, which saves the recipe beside the file (`recipes.py`).

Picking footage is a lookup: `footage-index CLIPS` (or `--shoot NAME`) keeps one row per clip in
`library/footage-index.json` (length, frame, sound, whether he talks and how the line starts, lift and rep count, hand
tags, which finished videos used it), and `footage-find --lift squat --min-reps 3 --unused --vertical` answers from it.
`footage-index` with no clips lists what the readers have not been run on yet. `look-next` names the look for the next
video: never one of the last three videos' looks, the one used longest ago first. `auto --intent` sets captions and
checks the length against the lens.

Gaps: the index is filled when someone runs it, not yet at footage intake. Lift names come from the pose reader (Mac
only) or are typed. Template-fill and remix do not read the lens's cut defaults yet.

## Judge

- `score` gives the 0 to 100 rubric (hook, pacing, payoff, value, shareability, trend, craft, with the story gate).
- `score --intent NAME` re-reads it through a lens and gives a **tier**, S to D. `score --all-intents` shows what a
  finished video is best used for.
- Lenses (`intents`): `viral` (every metric, the default and the one a formula is proven on), `reach`, `follows`,
  `consistency`, `coaching`, `community`. Each lens holds how much each rubric part counts, which results count after
  posting, how such a video is cut (length, pace, ask, trial axes) and the lowest tier worth posting.
- Tier gates come from his own verdict on three-gyms v4: good execution on a weak concept is a B, so S and A need the
  story judged 4 or 5. A coaching or community video without an ask is held at C.
- `verdict NAME TIER --words "..."` logs his call beside the machine's. `intents --calibration` compares them; the tier
  lines move when ten videos have both.

Honest limits: every weight and tier line is a proposal. Six of the rubric's inputs are judgements Claude makes from
the transcript and frames, which is where tokens still go on every video. Nothing measured before posting has
predicted reach on his account yet, so a tier is a statement about quality against the rubric, not a view forecast.

## Distribute

| Piece | Command | State |
| --- | --- | --- |
| Five trial versions per reel | `trial-suggest`, `trial-make`, `trial-schedule` | built |
| Captions, titles, hashtags per app | `crosspost` | built |
| The one-button poster | `publish` | built, not yet run against the real APIs |
| Reposts of old reels | trial tooling plus the remix script | ranking was a one-off |
| Clips from long recordings | `clip-find`, `clip-cut` | built |
| Animated retellings | `ps2-story` | built, no version approved yet |
| Carousels, covers, stories | `social`, `plan-stories` | built |

Policy is data in `distribution.json`: ten reels a week, one carousel, stories daily, a long video every other week,
filming on Sunday, five trial versions, auto-share off, five trials a day at most, what to repost and how. The calendar
reads the weekly volume from it.

Gaps: nothing plans the follow-on life of a finished video in one go (its trial versions, a later repost, clips, an
animated version). Ten reels times five versions is past the five-a-day trial limit, so something has to choose which
versions go up; that is meant to be his pick from a projection. When and how often to post is untested: hour and
weekday showed no link to results in his 2026 export.

## Measure and learn

Today: a typed Instagram export (`clip-import`), trial results typed in (`trial-result`), the hook ledger (`ledger-*`),
bets (`bets`), a walk-forward backtest (`backtest`) and an attribute model (`learn`). They do not share a row.

The centre is the **video record** (`record.py`, `library/records/`, built 29 Nov): one row per video that joins everything. `record-add RECIPE` after an export, `record-post` when he posts, `record-result` at each age, `records` for the table, `learn --records` to fit on it.

```
record id = recipe id (+ post shortcode once posted)
  recipe      the recipe file, by reference (every variable: hook, look, song, effects, cuts, length, parent, changed)
  intent      the lens it was made for
  features    measured by script: shots, cuts, pace, first word, text on frame 1, colours, reps, poses, loudness
  judgements  the 1 to 5 scores and flags, who gave them and when (cached, so they are made once)
  score       rubric total, lens total, tier, and the projection with its range at build time
  verdict     his tier, when he gives one
  posts       per platform: url, time, trial or main
  results     per post at fixed ages (24 h, 72 h, 7 d): reach, shares, saves, follows, comments, likes, watch time
  outcome     the lens outcome score from ranked results
```

Everything downstream reads this one table: the ledger's hit rates, the model, the projection, the calibration of
tiers and lens weights, and the weekly report. The template thread builds the projection on it; the remix script
writes its candidates into it.

## Where the data lives

| Store | Committed | Where it is today |
| --- | --- | --- |
| Knowledge base, arsenal, hooks, looks, styles, PS2 scenes | yes | the repository |
| Private rules | no | project files `knowledge/private/`, copied to each machine |
| Calendar, trials, ledger, clips dataset, songs, sounds, house rule settings | no | whichever machine made them |
| Footage and finished videos | no | Mac, PC, Drive |
| Edit projects | no | `.stylebrain/` on the machine that cut them |

This is the weakest part of the system as it grows. Private stores sit on three machines (cloud, Mac, PC) with no
sync, so the ledger on one does not know the trials on another. The fix is one private data home that every machine
pulls and pushes (`data-pull`, `data-push` against a Drive or project folder), with the video record as its core
file. JSON files are fine up to a few thousand records; past that the record moves to SQLite behind the same commands.

## Roadmap

| Phase | What | Serves one good video now? | Owner |
| --- | --- | --- | --- |
| 1 | Knowledge base, lenses, tiers, verdicts, this map | yes: rules and the tier apply to the next cut | this thread, done |
| 2 | Video record, results at fixed ages, cached judgements (built); one private data home (not built) | yes: the first real video becomes row one | this thread |
| 3 | Lens-driven making: intent on every calendar post and recipe, look rotation, footage index, autopilot reads the lens (built); template-fill and remix read the lens's cut defaults (not built) | yes | this thread with the template and remix threads |
| 4 | Projection with a range on every version; three calls logged per video (model, Claude, his gut) | after about 20 recorded videos | template thread |
| 5 | Distribution planner: follow-on versions planned per video, the trial budget chosen by projection, posting time and frequency tested as bets | after posting starts | this thread |
| 6 | Insights pull and the learning pass: re-fit lens weights and tier lines, propose rule changes from results, weekly report | when his insights are connected | this thread |
| 7 | Dashboard over all of it | last | not started |

Order inside phase 2 and 3 follows his current focus: whatever the next real video touches gets built first.

## What still needs judgement

These are the places a script cannot decide yet, and so where tokens are still spent. Each should shrink.

| Judgement | Today | How it shrinks |
| --- | --- | --- |
| Six rubric scores (story, promise, payoff, value, share, trend) | Claude, every video | cached in the video record; later a small local model trained on the cached ones and his verdicts |
| Hook line wording | Claude drafts, he approves | hook library by type, ledger of lines that worked, drafts marked until he says yes |
| Which take, which footage | `footage-find`, then Claude looks at the few that fit | the index filled at intake; takes ranked by the readers |
| Which look and effects | `look-next` for the look, Claude picks effects | arsenal by beat and look, lens defaults |
| Concept strength | his verdict | verdict log, then the model |

What never moves to a script: creative direction and the click that posts.

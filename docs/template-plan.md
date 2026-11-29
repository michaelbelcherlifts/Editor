# Template library plan: scripted videos en masse

Status: proposed, waiting on Michael's review. Written 28 Nov 2026. Living copy (private): https://claude.ai/artifact/XTrUMoVK8kCu1NJETYXSmd

## The short version

A template is a proven formula saved as a file with blanks. Fill the blanks (footage, hook, look, song, effects, captions, format) and one command builds the finished video, its trial versions and its captions for each app. Nobody hand-builds it, so the cost per video drops from a whole editing session to filling a few blanks and checking a preview sheet.

Three words carry the whole plan:

- **Formula**: an idea of what makes one kind of video work. For example "teaching reel: number on frame 1, cold open on the lift, three cues, payoff rep, 21 to 30 seconds". A formula is a bet until trials say otherwise.
- **Template**: a formula that passed the proof rule below, frozen as a file with blanks.
- **Recipe**: one template with every blank filled, for one video. It is saved beside the finished file, so any video can be rebuilt, remixed or compared later.

The order of work matches what you said. Templates come after the formula is dialed in. One thing starts now, though, because it is cheap and everything later depends on it: **every reel made from today on saves its recipe**, even when it is built by hand. Templates are then pulled out of the recipes of winners instead of being invented, and the virality model has clean inputs from day one. The repost reels on the Mac are already writing recipe files, and this plan adopts that as the format.

What does not change: everything runs free and local, the edit list stays the single source of every cut, creative calls are yours, and nothing posts without your click.

One honest point up front. So far nothing has predicted raw reach on your account or in the creator study, while saves and follows on teaching reels were predictable. So this plan projects the **chance of a hit against your recent posts**, with a range, and it measures by skip rate, watch time, shares, saves and follows. It does not promise a view count.

## Template format

A template is one JSON file in `library/templates/`. It has five parts: what it is, its blanks, its beat map, the steps that build it, and its record.

```json
{
  "id": "one-cue-teach", "version": 2, "status": "testing",
  "about": "One cue that fixes a lift: number on frame 1, cold open on the lift, three cues, payoff rep",
  "formats": ["reel", "short"], "series": "one-cue", "goal": "follows",
  "length": [21, 30], "pace": "steady",

  "slots": {
    "lift":      {"type": "clip", "needs": {"lift": "any", "reps": ">=1"}},
    "talk":      {"type": "clip", "needs": {"speech": true}},
    "hook_line": {"type": "text", "max_words": 8, "hook_types": ["number", "mistake"]},
    "hook_clip": {"type": "asset", "kind": "hook_clip", "optional": true},
    "look":      {"type": "look", "choices": ["clean-teaching", "pixel", "editorial"]},
    "captions":  {"type": "preset", "default": "punchy"},
    "song":      {"type": "song", "needs": {"energy": [1, 3]}, "optional": true},
    "cta":       {"type": "cta", "default": "follow"}
  },

  "beats": [
    {"beat": "hook",   "seconds": [0, 3],  "picture": "{lift}:best_rep", "text": "{hook_line}"},
    {"beat": "value",  "seconds": [3, 20], "picture": "{talk}:cues", "cutaways": "{lift}:reps"},
    {"beat": "payoff", "seconds": [20, 27], "picture": "{lift}:last_rep"},
    {"beat": "cta",    "seconds": [27, 30], "text": "{cta}"}
  ],

  "steps": ["assemble", "retakes", "tighten", "rep-trim", "reframe", "captions",
            "effects", "song", "sounds", "grade neon", "export"],
  "checks": ["rep-check", "placement-check", "hook-check", "export-check"],
  "trial_axes": ["hook_line", "hook_clip", "opening"],
  "record": "filled from the ledger: uses, hits, trend"
}
```

How it runs:

1. `stylebrain template-fill TEMPLATE` takes a template and the blanks and writes a **recipe** (a JSON file). Blanks left empty are picked from the libraries by rule, and each pick is written into the recipe with its reason.
2. `stylebrain template-run RECIPE` turns the recipe into an ordinary editor project. Each step is one of the commands that already exist (`auto`, `rep-trim`, `reframe`, `effect-place`, `music-add`, `sfx-auto`, `signature-use`, `export`), and each is saved as its own version so any step can be undone alone.
3. The checks run. A video that fails one is listed with the reason and is not offered for approval.
4. `stylebrain batch RECIPES...` does this for a whole list, previews first and finals only for the ones you approve.

Four rules keep templates honest:

- **A template never bypasses the edit list.** It writes the same edit list a hand edit does, so undo, Resolve builds, the rep check and the placement check all still apply. Mass production renders with ffmpeg; a Resolve timeline is built only when you want to finish one by hand.
- **Effects are picked by beat, not hard-coded.** A template says "a hook text entrance in this look at energy 3 to 5" and the arsenal supplies it. That keeps videos from the same template from looking identical, which is your style-variety rule.
- **Judgement is a blank, not a hand edit.** Some things still need eyes: is the hook in your words, which take is best, does the joke land. Those are filled as blanks by Claude and shown to you. Everything after that is script.
- **Versions, not edits.** Changing a template makes version 3 beside version 2, and each keeps its own record. Otherwise results from two different formulas get mixed.

## Variable schema

These are the blanks a recipe fills. The same names are used in every template, in the recipe file, in the ledger and in the model, so a result can always be traced back to the choice that caused it.

| Variable | What it holds | Picked from | How a blank gets filled by rule |
| --- | --- | --- | --- |
| `footage` | Clips by role: lift, talk, b-roll | Footage library | Clips matching the template's needs (lift type, rep count, speech, pose), newest unused first |
| `hook.line` | On-screen or spoken first line | Hook library (18 types), ledger lines | Claude drafts 3 from the hook types the template allows; you pick or rewrite |
| `hook.clip` | A reused shot in front, with its mode (in front or over the opening) | Ledger hook clips | `ledger-prescribe`: proven ones, or one marked "test" |
| `opening` | Which moment starts the video | The footage itself | Best rep or pose, or the strongest spoken line |
| `structure` | Beat order and seconds | The template | Fixed by the template; a different order is a different template |
| `look` | Named look: fonts, accents, effect family | 6 named looks | Template's choices, rotated so the last 3 posts differ |
| `grade` | Colour grade | Signature looks | `neon` unless you say otherwise |
| `captions` | Caption preset and settings | 8 presets | Template default, house rules win |
| `effects` | Text entrances, transitions, cut recipes, pop-ups | Arsenal (about 400 entries) | By beat, look and energy; never the same entry two posts running |
| `song` | Song, start point, level | Song library | By tempo, energy and look; none for talk-led reels unless asked |
| `sounds` | Sound effects and how many per minute | Sound library | Arsenal pairings, capped per minute by house rule |
| `length`, `pace` | Target seconds, speed, cuts per 10 s | The template | Template range |
| `format` | reel, short, long-form, and which apps | Formats | From the calendar post |
| `cta` | Call to action | Calendar CTAs | From the calendar post |
| `post` | Caption, title, hashtags, chapters per app | Cross-post tool | Written from the transcript and the idea |
| `series`, `episode`, `idea` | Where it sits in the plan | Content calendar | From the calendar post |
| `trial` | Which variables the trial versions change | Trial kinds | The template's test list, one change per version |

Two fields make remixes traceable. `parent` names the recipe a video was remixed from, and `changed` lists the variables that differ. A trial set is then one parent with children that each change one variable, which is exactly the clean comparison the model needs.

## Libraries and one index

The libraries already exist, each with its own file and its own search. What is missing is one index over all of them and a results record on every item.

| Library | Holds today | Where | Gap |
| --- | --- | --- | --- |
| Arsenal | 402 entries: 64 text entrances, 21 caption styles, 37 transitions, 18 cut recipes, 11 sound pairings, 9 graphics, 242 pixel pieces; tagged by beat, energy, look, creator | `library/arsenal/` | No record of which posts used an entry |
| Looks | 6 named looks, 8 caption presets, signature grades (`neon` default), 20 colour files | `arsenal.py`, `presets.py`, `library/looks/` | Same |
| Hooks | 18 hook types, 73 proven examples, 40 ideas, one creator playbook | `library/hooks/` | Lines are not linked to ledger ids until used |
| Ledger | Hook clips, hook lines, b-roll and sounds with stable ids, uses and results | `library/ledger/` (private) | Tracks 5 kinds of piece; needs to track every recipe variable |
| Footage | Shoot days by device, checked copies | Footage library on the PC | No clip-level index: which lift, how many reps, poses, speech, already used |
| Sounds | Sound effects by tag | `library/sfx/` (private) | Fine as is |
| Songs | Nothing yet |  | New, see the next section |
| Templates and recipes | Nothing yet (repost recipes on the Mac are the first) |  | New |

The index is one command, `stylebrain library`, that answers "what can fill this blank" across all of them. Each item has four things: a stable id, tags (kind, beat, energy, look, tempo, lift), a **record** (uses, hits, trend, last used), and a status (new, testing, proven, wearing out, retired).

Built (29 Nov): `stylebrain ledger-recipes` files every recipe in the ledger, `ledger-posted` ties it to its Instagram link, `--target viral` scores on every metric together as totals (Size, his pick on 29 Nov) with `--target pull` (per 1,000 reached) shown beside it and `ledger-formulas` counts hits by template, series or hook type (`docs/hook-ledger.md`). The record comes for free once recipes exist. A recipe lists every piece a video used, so importing a recipe into the ledger logs all the uses at once. Nobody types them. The ledger grows from tracking hooks to tracking the look, the caption preset, the song, each effect and the template itself, using the same hit maths it already has.

The footage index is the other new piece. When a shoot is pulled in, a script runs the readers that already exist (rep finder, lift and pose readers, transcript) over each clip and saves the answer. A template blank that needs "a bench clip with 3 or more reps and no speech" is then filled by a lookup, with no one watching footage.

## Song library

The song library is a list of links, as you described: YouTube, SoundCloud, or an Instagram reel whose sound you want. It is built: `src/stylebrain/songs.py`. No audio is stored until a recipe asks for a song; then a script downloads it once and keeps it in a local cache.

```json
{
  "id": "s-press-start", "url": "https://youtube.com/watch?v=...",
  "title": "Press Start", "artist": "...", "kind": "chiptune",
  "tempo": 128, "energy": 4, "looks": ["pixel", "neon-night"],
  "starts": {"intro": 0.0, "drop": 31.4}, "use": "baked",
  "licence": "free to use, credit asked", "found": "trend report 28 Nov"
}
```

- `song-add URL --tags ...` adds a link. A whole YouTube playlist can be added in one go.
- `song-get ID` downloads the sound only, with the downloader the editor already uses for reference videos, into `library/songs/cache/` (not committed). On first download it measures the tempo and saves it on the entry. Start points such as the drop are named by hand with `song-set --mark drop=31.4`.
- `song-list --energy 4 --look pixel` lists songs that fit a blank, least recently used first, so each trial version can get a different free chiptune.
- `music-add SONG_ID` puts a library song under an edit, downloading it if needed, and counts the use.
- The list and the audio are both private (`library/songs/`, not committed).

Three things to know:

- **Licensing is yours**, as agreed: personal, non-commercial, you handle strikes. Each entry still carries a one-line licence note, and a `brand_safe` flag so paid work only draws from songs that are cleared.
- **Baked in or added in the app.** A song mixed into the file can be muted or limited when an app matches it, and it does not count as using a trending sound. So each entry says `baked` (mixed into the export, right for free chiptunes) or `in_app` (the export leaves room and the posting sheet tells you which sound to add in Instagram). This is general platform behaviour that I have not measured on your account; a trial pair would settle it.
- **Beat sync is not proven yet.** The one test of the beat finder on a real song missed. Before any template cuts to the beat by script, the finder needs a test set of about 20 real songs checked by ear.

## When a formula is proven

A formula becomes a template when it has won as trial reels often enough that luck is an unlikely explanation, on different topics, and when the script can build it without hand fixes. Until then it is a bet.

Two kinds of evidence answer two different questions:

- **Which piece is better** (hook A or hook B, song or no song) is answered inside one reel: trial versions that change one thing, posted at the same hour, read at the same age. The editor already does this and already refuses a version that changes two things.
- **Does the whole formula beat your normal** is answered across reels: every reel built from the formula, scored against the 40 trials posted nearest to it. A hit is the top fifth of those. This is the ledger's rule, used on the formula instead of on one hook.

The proof rule, all five parts:

1. **Enough reels.** At least 6 reels built from the formula and posted as trials.
2. **Enough hits.** 4 hits out of 6, or 5 out of 12. That is where the ledger's cautious estimate says the true hit chance is very likely above the 20% you would get by luck. One viral reel proves nothing: a few outliers carry most of a year's reach.
3. **Spread.** At least 3 different topics or shoot days, over at least 2 weeks. A piece that wins several times in one fortnight on one kind of joke is still "test", not "proven".
4. **On the combined score.** A hit is judged on one virality score that combines every metric: views, reach, follows, likes, comments, shares, saves, watch time and skip rate. Each is ranked against the 40 posts around it and the ranks are averaged, with follows counted double because 300K followers is the goal. The parts stay visible, so you can still see whether a template wins on reach or on follows.
5. **Built by script.** At least 3 of those reels came out of `template-run` with nothing changed by hand after the blanks were filled. This proves the template, not just the idea.

After that the status moves on its own:

| Status | Meaning | What it is allowed to do |
| --- | --- | --- |
| Draft | Written down from a reel you liked | Built by hand, recipe saved |
| Testing | Being posted as trials | Recommended only in test slots |
| Proven | Passed the five parts | Recommended by default, run in batches |
| Wearing out | Results falling with each reuse | Recommended less, flagged to you |
| Retired | Below luck over its last 12 uses | Kept for the record, not offered |

The trial budget is the real limit on how fast this goes. Creators report about 5 trials a day is safe, so 35 a week. Ten reels a week with 5 versions each is 50. Michael's call (28 Nov): every reel still gets all 5 versions, each version carries its projected hit chance, and he chooses which ones get uploaded. The sheet sorts versions by projection and shows how many uploads the week has left. Until the model exists, a version's projection is the ledger's hit chance for the pieces that have a record plus the rubric score, shown with how many posts it rests on.

## Scoring loop and virality projection

The loop is: recipe in, results back, model updated, next recommendation. Every part of it is logged so the model can be graded the way you would grade a trading strategy, only on posts it had not seen.

**What gets recorded for every post**

- The recipe: every variable, the template and version, the parent and what changed.
- Results at fixed ages (24 hours, 72 hours, 7 days), so posts are compared at the same age: views, reach, skip rate, average watch time, shares, saves, follows, likes, comments.
- Three predictions written down **before** posting: the model's hit chance, Claude's pick, and your own gut call (one tap: hit, average, flop). This is the only way to know when the model is better than us.

**What the projection is**

A hit chance with a range, for a stated goal, such as "reach: 34% (20 to 50%), base rate 20%". It starts as what the ledger does today: each piece's record shifts the odds, and pieces with few uses are pulled toward average. It then grows to use every recipe variable (template, hook type, hook clip, look, length, pace, song, topic, series), still fitted so that rare combinations do not get wild numbers. A plain regression of this kind is the right size for a few hundred posts; anything heavier would memorise noise.

**How it is graded**

Walk-forward only, with the `backtest` that already exists: fit on posts up to a date, predict the next ten, move on. Two numbers matter: do its top-fifth picks hit more than 20% of the time, and does it rank posts better than chance by more than the noise band.

**When it may pick on its own**

| Level | Who decides what | Gate to reach it |
| --- | --- | --- |
| 0. Today | You approve every recipe and every final file |  |
| 1. Batch approval | Claude fills recipes from templates; you approve a whole batch from one sheet | 2 proven templates and a working batch runner |
| 2. Model picks | The model chooses template and variables for proven templates; you see only the finished files | 100 or more posts with recipes; top picks hit at least 40% for 4 weeks running; it beats both Claude's and your logged calls |
| 3. Model steers | The model also sets the weekly mix of templates and tests | 8 more weeks at level 2 with no drop |

Posting stays your click at every level. A level is lost the same way it is earned: if the top picks fall back to the base rate for 4 weeks, it drops one level and says so.

**Keep testing forever**

A model that only repeats winners wears them out and learns nothing new. So a fixed share of each week, about 3 reels in 10, is reserved for tests: a new hook, a new template, a piece marked "test". Which tests get the slots is chosen by a simple rule that favours pieces with high upside and few uses, drawing from the same records.

**What will limit it**

Reach on your account is dominated by a few outliers, and the first two model fits found no edit attribute that predicts it. Expect the projection to be useful for saves, follows and early retention well before it is useful for reach. Retention numbers exist only for trials you type in or for posts pulled through Instagram's own insights connection, so that pull is worth setting up early.

## Recommendation and approval flow

A normal week at level 1 has two moments that need you: approving the recipes and approving the files. Everything between is script.

1. **Shoot.** Sunday's footage lands in the Drive inbox and is pulled into the library. The footage index runs over it (reps, lifts, poses, speech).
2. **Recommend.** For each post on the calendar, `template-recommend` offers up to three recipes. Each shows the template, the hook line, the look, the song, the hit chance with its range, and one line on why. Test slots are marked as tests and say what they are testing.
3. **You approve the recipes.** One sheet for the whole week. Per post you pick one of the three, change a blank in plain words ("use the other hook", "no song"), or skip it. You also tap your gut call, which is logged as your prediction.
4. **Build previews.** `batch` builds a small fast preview of every approved recipe and its trial versions, and runs the checks. Failures come back as a list with reasons.
5. **You approve the files.** A contact sheet shows frame 1 and the first three seconds of each. Every version shows its projected hit chance and the sheet sorts by it, so you choose which versions get uploaded. Approve, reject, or send one back with a note. A note that would apply again becomes a house rule or a new template version.
6. **Finish.** Approved recipes render at full quality, with captions, titles and hashtags for each app, and are copied to the Drive finals folder with a posting sheet.
7. **Post.** You post, or you press the one-button poster. Nothing posts on its own, at any level.
8. **Learn.** Results are pulled at 24 hours, 72 hours and 7 days into the ledger. Trial winners are named. Records, statuses and the model update, and the three predictions are scored. This feeds step 2 of the next week.

What a recommendation must always show: the base rate beside the hit chance, how many posts the estimate rests on, and whether the template is proven or testing. A number without those reads as more certain than it is.

## What exists and what is missing

Most of the hard parts are built. What is missing is the layer that ties them together: the recipe, the template runner, the song list, and automatic result pulls.

| Piece | State | Notes |
| --- | --- | --- |
| Edit list, undo, Resolve build, ffmpeg export | Exists | The base every template writes to |
| First cut in one command (`auto`: retakes, pauses, look, captions) | Exists | The seed of `template-run`; takes one source and a preset today |
| Rep, lift and pose readers; reframe; rep trim | Exists | Pose model: trust only "sure" poses until retrained |
| Arsenal, named looks, caption presets, `arsenal-plan` by beat | Exists | `arsenal-plan` suggests; it does not place. Needs an apply mode |
| Neon grade with depth | Exists |  |
| Hook library, hook check, script tools | Exists |  |
| Trial versions, scheduling, scoring, `trial-learn` | Exists | Results are typed in by hand |
| Hook ledger with `ledger-predict` and `ledger-prescribe` | Exists | Covers hooks, lines, b-roll, sounds only |
| Rubric score, `learn`, walk-forward `backtest`, `bets` | Exists | Not yet predictive of reach |
| Calendar, series, weekly plan, shoot list | Exists |  |
| Cross-post packages; one-button poster for 4 apps | Exists | Posts only on your click |
| Auto-clipper for long recordings | Exists | Feeds clips; could fill footage blanks |
| Long-form structure check, chapters, outline | Exists | No long-form template yet |
| Photo creatures, carousels, covers, stories | Exists | Can become still-image templates later |
| Recipe file saved with every video | Exists | `export` writes it beside the file; `recipe-set`, `recipe-save`, `recipe-show`, `recipe-run` (`src/stylebrain/recipes.py`). The ledger does not read recipes yet |
| **Template files, `template-fill`, `template-run`** | Missing | The core of this plan |
| **Batch runner and contact sheet** | Missing | Trial sets have a first-frames sheet to build on |
| Song library (`song-add`, `song-list`, `song-get`, `song-set`) | Exists | Links from YouTube, SoundCloud and Instagram, downloaded on first use |
| **Footage index by clip** | Missing | Readers exist; nothing saves their answers per clip |
| **One index across libraries (`library`)** | Missing |  |
| **Ledger for every recipe variable** | Missing | Extends the 5 asset kinds |
| **Automatic insights pull at 24 h, 72 h, 7 d** | Missing | Instagram's own connection is set up for posting; reading insights through it is not built |
| **`template-recommend` and the three-prediction log** | Missing |  |
| **Status changes by the proof rule** | Missing | The maths is in the ledger |
| **Beat finder tested on real songs** | Missing | Blocks beat-cut templates only |

## Roadmap

Five phases, each ending at a gate that is checked from the records and not from a date. Phase 0 is the only one that can start today, and it runs alongside the formula work already under way.

Record (now) -> Dial in -> Templates -> Projection -> Scale

Each diamond is the gate to the next phase. Phases 0 and 1 overlap: recording starts now while formulas are tested.

**Phase 0, record (start now).** Small, separate changes to the editor:

- Recipes: built. Every export writes a recipe beside the file, in the format the repost reels use; `recipe-run` rebuilds one as a new project with footage or words swapped.
- Song library: built (`song-add`, `song-list`, `song-get`, `song-set`).
- Results pulled automatically at 24 hours, 72 hours and 7 days, if you agree to connect insights (see open questions).
- Footage index: readers run on every pulled clip.
- Ledger takes a whole recipe and logs every variable as a use.

Gate: every post from a start date has a recipe and results.

**Phase 1, dial in formulas.** No new tooling. Each series gets one or two written formulas, built by hand or half by script, posted as trials within the 35-a-week budget, and scored by the proof rule. The proof rule needs at least 6 reels over at least 2 weeks, so this phase cannot end sooner than that.

Gate: the first formula is proven.

**Phase 2, templates.** `template-fill`, `template-run`, `batch` and the contact sheet, built around the first two proven formulas. `arsenal-plan` gets an apply mode. A template is extracted by lining up the recipes of a formula's winners: what they share becomes fixed, what differs becomes a blank.

Gate: one full week built by script, with 8 in 10 videos approved with no hand changes, and Claude's time per video down to filling blanks.

**Phase 3, projection.** `template-recommend`, the three-prediction log, the model on recipe variables, statuses that move by the proof rule, and the test-slot rule.

Gate: level 2 in the table above.

**Phase 4, scale.** Templates for long-form (from the auto-clipper and chapter tools), app-specific cuts for TikTok, Shorts and Facebook, and still-image templates for carousels, covers and stories. The model picks for proven templates.

## Open questions for you

None of these block Phase 0. Each has a default I will work to until you say otherwise.

- [ ] **Trial budget.** 10 reels a week times 5 versions is 50 trials, over the roughly 35 a week that creators report as safe. Decided 28 Nov: keep 5 versions per reel; you pick which get uploaded from their projections.
- [ ] **Which goal counts as "viral".** Your data says reach and follows come from different reels. Decided 29 Nov: viral is one combined score of every metric, described in the proof rule above.
- [ ] **Songs: baked in or added in the app.** Decided 29 Nov: songs come from YouTube, SoundCloud or Instagram and are baked in; a song can still be marked `in_app` and named on the posting sheet.
- [ ] **Reading insights automatically.** This means using the Instagram connection the poster already needs, to read your own posts' numbers. It is free and official, but it is a sign-in. Decided 29 Nov: you will connect it. Until the pull is built, results keep coming from exports and typed-in trial numbers.
- [ ] **First two formulas to dial in.** Default: the Monday one-cue teaching reel (your most predictable format for saves and follows) and a lift reel with the hook clip in front (your strongest reach signal, still unproven).
- [ ] **Gut calls.** Logging your one-tap prediction per video is what lets the model prove it beats us. Default: asked on the approval sheet, skippable.

A note on the repost reels: each version there changes hook, opening, cuts and song together. That is right for making a repost look fresh, but it tests a bundle, so those results will say which bundle won and not which piece did. Formula trials in Phase 1 should change one thing per version.

## The recipe file as it stands

The repost reels (29 Nov 2026) write one recipe per version with these top-level keys: `id`, `made`, `source` (files, post), `format`, `goal`, `series`, `look`, `grade`, `fonts`, `captions` (preset, params), `hook` (line, type from the hook library or null, clip, mode, spoken, draft), `angle` (what a remix version is going for), `opening` (source, in, out), `structure` (beats with `at`, `seconds`, `source_in`, `source_out`), `song` (id, url, start, gain_db, duck_under_voice), `effects` (arsenal id, at, settings), `cuts`, `length`, `pace`, `assets` (ledger ids by role), `steps` (each a `stylebrain` command as a list of arguments, with `{project}` and `{source_end}` left for the replayer), `hypothesis`, `out`, `parent`, `changed`. A reel's versions sit together in one file as `{reel, recipes: [...]}`. `recipe-save` and `recipe-run` should read and write exactly this.

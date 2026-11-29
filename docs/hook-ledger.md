# The hook ledger

Which hook clips, hook lines and b-roll each post used, joined to how the post did, so a reused piece
can be judged on its record instead of a feeling, and a remix can be prescribed before it is cut.
Code: `src/stylebrain/ledger.py`. Records: `library/ledger/` (not committed: his results are private).

## Words

- **Asset**: a reusable piece with a stable id. `h-` hook clip, `t-` on-screen hook line, `l-` spoken
  first line, `b-` b-roll, `a-` sound. Clip assets keep where they come from (file or post, start, end).
- **Use**: a post used an asset, as the **hook** (starts in the first 2 seconds) or in the **body**.
- **Post**: an Instagram shortcode, or `REEL/vN` for a trial version until its link is recorded.

## Filling it

1. Results: `stylebrain ledger-import EXPORT.csv` (his Meta Business Suite export: Insights, Content,
   Export data). The same command pulls in every trial set in `library/trials/` with its results.
2. Fingerprints: `stylebrain ledger-print REELS/*.mp4` (files named by shortcode). Tiny grey frames,
   four a second; about 5 seconds a reel. Then `ledger-find` lists every shot that appears in more than
   one post, how often at the front. Look at a group's frames before naming it.
3. Name the pieces: `stylebrain ledger-asset hook_clip "narrow clavicles" --id h-narrow-clavicles
   --post SHORTCODE --start 0 --end 1.8` (or `--video FILE`). `ledger-scan` then finds it in every
   fingerprinted post and records the uses. `ledger-use POST ASSET` adds one by hand.
4. Trials tag themselves: a trial spec's `"assets": {"hook": "...", "body": "..."}` are the control's
   pieces; a version's own `assets` replace them by role. A `hook_text` version's line becomes a `t-`
   asset on import.

## Recipes fill it without typing

Every export writes a recipe beside the file (`docs/template-plan.md`). `stylebrain ledger-recipes [FILES or FOLDERS]`
(default `exports/`) files each recipe as a post: what it is (template, series, hook type, angle, goal, look,
parent) and what it used (the ids under the recipe's `assets`, or an asset made for its hook clip, hook line,
first spoken line and song). Until the video is posted the post's id is the recipe's id. When it goes up,
`stylebrain ledger-posted RECIPE_ID LINK` (`--trial` for a trial reel, `--when` for the time) files it under the
Instagram shortcode, and the next `ledger-import EXPORT.csv` brings its results. Run both again at any time:
nothing doubles.

`stylebrain ledger-formulas --by template|series|hook_type|angle|goal|look` counts hits by what the recipes say the
posts are. This is the count the proof rule in `docs/template-plan.md` reads, and it says when a group has
enough hits (4 of 6, or 5 of 12); the topics, weeks and scripted-build checks are still by hand.

## Reading it

- `ledger-report --target reach|views|shares|saves|follows|likes|comments|watch|viral|pull`: per asset and role, hits out
  of uses. A hit is the top fifth of the 40 posts nearest in posting order (trials only against trials),
  because reach drifts as the account grows. The hit chance is shrunk toward 20% as if it had 5 average
  posts already (Beta(1, 4)), with an 80% interval, the chance of doing that well by luck, and the
  trend across reuses (percentile points per reuse: negative means it is wearing out).
- Trial pairs that differ by one asset are listed apart: they are the only clean test, because a hook
  that was used on big topics or in a good month looks good for reasons that are not the hook.
- `ledger-prescribe --role hook`: **use** (proven: 3+ uses and the low end of the interval near or
  above 20%), **test** (few uses, high upside: worth a trial version), **wearing out**.
- `ledger-predict --hook h-... --body b-... --source SHORTCODE`: the chance a remix is a hit. Asset
  effects add on the log-odds scale; the source reel's standing counts half (reposts regress).

`--target viral` is every metric together, which is how Michael defines viral ("followers gained, likes,
comments, literally all of them", 29 Nov 2026): the post's percentile on reach, likes, comments, shares, saves
and follows among the 40 posts around it, averaged (follows count twice: a proposal; the weights are the
`viral` lens's `outcome` in `library/knowledge/intents.json`), and that average placed among the same posts.

It ranks **Size**: how many of each thing the post got. `--target pull` is the same score per 1,000 reached:
how hard a post lands with whoever sees it. He chose Size as the main score with Pull shown beside it
(29 Nov 2026; `outcome_basis` in `intents.json`), because the two disagree: on his 2026 reels they share only
half their hits, and wide reels that people watch and leave rank high on Size and middling on Pull.
`ledger-formulas` judges on Size and prints the Pull hits beside it. A formula worth a template does well on both.

## Testing a hook in trials

A `hook_clip` trial version puts a clip in front of the reel (`"mode": "prepend"`) or over its opening
(`"mode": "over"`, the reel's sound continues). `"clip"` is a file or a ledger asset id:

```json
{"kind": "hook_clip", "clip": "h-narrow-clavicles", "hypothesis": "the clavicle shot in front beats the cold open"}
```

To learn which hook wins, keep everything else the same: control plus hook versions only (one per
hook), same caption and hour. Two hook versions of the same reel are a clean pair.

## Honest limits

- With his 2026 export (129 reels) a hook used 5 times is a hint and 10+ a fair read. The creator study
  found edit attributes add little to reach once the topic is known: expect the same here, except for
  pieces like his clavicle shot that he says carry reels on their own. The ledger is how to check.
- Retention (skip rate, watch time) exists only for trial versions he types in; the export has none.
- Fingerprints match the same footage, not the same idea: a re-shot version of a hook is a new asset.

# Measuring tools for the research rounds

Each `.js` file here measures one thing on a video playing in the browser pane (its header says what
and how). Do not paste, start, poll and read them one at a time: use the kit.

Start a round with `uv run stylebrain research-next --round N`. By default it picks a cloud round (data already here,
or web search; no browser). `--browser` picks the creator and tools with the biggest gap for a video round in the
Claude browser pane on the Mac (the Windows PC is gone) and prints every pane call. Add the round to `coverage.json`
at the end.

## A round in a few calls

1. Once, in the editor: `uv run stylebrain research-kit --tools avsync,rampfind` prints one line.
   (`--out kit.bundle.js` writes one file holding everything, for Instagram and other pages that block
   the fetch: keep it in `localStorage.__kitcode` and add it with a blob-URL script.)
2. On each video's page: run that line, then `kit.start(['avsync','rampfind'], 30)`. It returns at once.
   `kit.poll()` says `running rampfind (2 of 2)` or returns the short results. The tools play the video
   one after another, so allow about the video's length per tool. Or in one call: `await kit.batch(['avsync'], 60)`
   starts and waits up to 38 s (the pane's limit); while it says `running`, `await kit.wait()` again.
3. At the end of the round: `kit.dump()`. Save what it returns to a file, for example
   `data/technique-research/rounds/r97.json`, and run
   `uv run stylebrain research-digest data/technique-research/rounds/r97.json --save --title "Round 97"`.
   The table it prints (a row per number, a column per video, the median) is what goes in the note and
   the pull request. `--only cuts fastIn` keeps the rows you name. avsync keeps its cut times whole, so the
   digest also names each video's pacing shape (`stylebrain pace-shape`); add new numbers to `targets.json`.
4. `kit.clear()` before the next round.

Results live in `localStorage.__kit` per site, so they survive going from one video to the next.
Long lists are folded to their size, median, smallest and largest; the last run's whole answer is in
`kit.full` when a round needs the rows (read one field, not the whole thing).

Tools the kit runs: avsync (with cutmotion), avgap (gap, duck, drop), rampfind (ramps and cut on
action), punchin, direction (travel and zoom), matchcut, texthold, textmap, capword, colpop, igcolour,
skintone. `capsize`, `capsync` and `heatmap` need a band or a list of ids and are still run by hand.

## Growth rounds

After the same loader line (any tool will do), on a youtube.com page:
`kit.scout(['powerlifting meet day', 'first 5k lifter'], 'week')` (or `'month'`, `'all'`), `kit.poll()`,
then `kit.dump()` and `research-digest` as above: the five most viewed Shorts per search, with views,
channel and id. Check every idea's words with `stylebrain know-check "..." --context idea` before
`idea-add`.

Checked: the kit and the digest were run end to end on a local test video in a headless browser
(avsync, rampfind, punchin, colpop). `kit.scout` uses the same search call as
`data/hook-research/youtube_hooks.js` and has not been run on youtube.com from here.

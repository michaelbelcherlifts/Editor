# Outliers: the free outlier finder and remix studio

Michael, 16 Dec 2026: add creators with his target audience to a watch list, find what is ripping for them right
now (a video that did many times its creator's usual), work out why it blew up (hook, idea), and turn it into his
own video. A paid tool does this; this is the free version, inside the editor.

## The loop

1. **Watch list.** `stylebrain watch` lists it; `watch-add youtube @handle --niche gym --why "..."` adds one.
   It lives in `library/knowledge/watchlist.json` (public handles only). Instagram rows wait for the burner account.
2. **Scan.** On his Mac: `stylebrain outlier-scan --watch` reads each channel's Shorts tab (two pages, about 96
   videos) signed out through YouTube's own page API: no key, no cost. `--tab videos` reads long videos.
   A cloud thread cannot reach YouTube, so it uses the browser pane instead: paste
   `data/outliers/youtube_outliers.js` on any youtube.com page, `const s = await OF.scan([...handles])`, then
   `OF.json(OF.pack(s))` (small: baselines plus only the 3x videos) and `await OF.dates(ids)` for dates; save
   both as files and run `stylebrain outlier-ingest FILE ...`. Every scan is kept, so a video scanned on two
   days also shows views gained a day.
3. **Score.** `stylebrain outliers --days 60` ranks by x = views / the channel's median video of the same kind
   (Shorts against Shorts). The newest 3 are left out of the median because they are still growing. The median,
   not the mean, so one giant old video does not set the bar. 3x is an outlier; 10x and up is rare.
   A channel with fewer than 8 videos has no baseline. Old outliers are history; `--days` keeps what is current.
4. **Study, by script.** `stylebrain outlier-study --top 10` downloads each new outlier (yt-dlp), transcribes it
   with the local speech tool (YouTube's own captions when none is installed), reads the words burned into the
   picture and the cuts through the video map (the Mac's text recogniser), measures it, and deletes the download.
   What is measured, with no model asked: what is said and shown in the first 3 s, the hook types, whether the hook
   has a question, "you" or a number, when a stake is named (inside 10 s or it is not a hook stake), the first cut,
   cuts per 10 s, words a minute, the share that is talk, changes of speaker, and a format named by rule.
   From a cloud thread, `OF.captions(ids)` on a /watch page plus `outlier-captions FILE` gives the same from the
   transcript alone (no cuts, no on-screen text). `outlier-patterns` counts what the studied outliers share.
   `stylebrain outlier-run` does steps 2 to 4 in one command; that is the round to schedule.
5. **Break down.** `outlier-break ID` prints the card with what the scripts measured. `--why`, `--idea` and the
   rest are for what a script cannot see; they are optional.
6. **Remix, with his own spin.** `stylebrain outlier-remix ID --out FILE` prints what to keep and his rules, and
   writes blank items in the shape `idea-loop --file` reads, with an EVIDENCE line naming the outlier. Each item
   names its `spin` (what is his, in a line) and what it `changed`: at least three of stat, stake, people, setting,
   structure, payoff, frame, and one must be the structure or the frame. The rule is the same for every creator
   (his word, 16 Dec: "It shouldn't matter which lifters are my friends or not"). Its hook and title may not share a run of four words with the original's, and most
   of the hook's words must be its own. `stylebrain outlier-remix-check FILE` holds all of that, the box and his
   knowledge rules. With his OK, `idea-loop --file FILE` puts it on the calendar.

Steps 1 to 5 use no language model. Only writing the remix itself (step 6) is Claude's, in the thread, on his
subscription, and the check on it is a script. No paid model or API is called.

Two stores: his Mac's (`library/outliers/`) and the shared one. `outlier-merge OTHER/store.json` folds one into
the other and keeps both sides' scans, studies and breakdowns.

## Every creator, not only the watch list

Michael, 16 Dec 2026: "have everything be scripts that can be run to see literally all creators... The first
iterations can be just a small selection that we start with." The watch list is that small selection. The same
loop at any size is `src/stylebrain/universe.py`, still with no model in it:

- **The database.** `universe.db` (SQLite) beside `store.json`: every creator found, every video seen, a view
  reading for each day it was scanned, each study, and a search index of all the words (titles, what is said,
  what is on screen, descriptions). `stylebrain creators` says where it stands; `--list candidate` lists some.
- **Finding creators.** `stylebrain creator-discover` runs the searches and hashtag pages in
  `library/knowledge/creator-seeds.json` (searches and hashtags take turns, the ones run longest ago first) and
  reads the videos YouTube lists beside the current outliers of watched creators. Candidates found beside an
  outlier are scanned after those from a search or hashtag, because that page also lists general channels. Every channel linked from those pages is a candidate; one found again counts one
  more sighting. To widen the net, add a query, hashtag or term to that file.
- **Judging them.** Nobody reads a candidate. Its first scan counts the share of its titles that carry a word
  from the `terms` list: 30% or more and a usual video of 1,000 views or more makes it `watched`; otherwise it is
  `off-niche` or `small`. A small creator, and an off-niche one within 10 points of the bar, are judged again
  after 30 days; one far off-niche is not scanned again. His own watch list is pinned: always watched, never judged.
  A candidate is judged on a short scan (2 pages) and its back catalogue is read only once it is kept.
- **Scanning them.** `stylebrain creator-crawl` scans whoever is due, inside a budget (`--max 40` creators,
  `--minutes 20`), with a second between requests. A creator's first scan reads 6 pages (about 290 Shorts), a
  refresh 2. Each creator is saved as it is read, so a stopped round loses nothing. Next scan: tomorrow for his
  own list and for a creator with an outlier among its newest 20, in 3 days while it posts, in 7 or 14 when it
  is quiet. A failed scan backs off (2, 4, 8, 16, 30 days) and the creator is `gone` after five. Three refusals
  in a row from YouTube end the round.
- **The shortlist.** The crawl ends by writing the current outliers of watched creators (top 200) into
  `store.json`, so `outliers`, `outlier-study`, `outlier-break`, `outlier-remix` and the dashboard work as before.
- **Reading them.** `outlier-study` is the one heavy step (download, speech to text, on-screen text). It takes
  the one-edit lock while it runs and refuses while an edit holds his machine, checks free memory and 5 GB of
  free disk before each video, and `--minutes` stops it starting new ones.
- **Counting.** `stylebrain outlier-terms`: title words and phrases outliers carry more often than ordinary
  videos (lift), on at least 5 videos from at least 3 creators, counted over every scanned video with no
  download. `stylebrain outlier-search WORDS` searches every title, transcript and on-screen word
  (`--part said`, `--min 3`).
- **One command.** `stylebrain creator-round` does all of it in order and prints each step's numbers.

From a cloud thread (no route to YouTube): `stylebrain creators --due 40 --json` prints the handles to scan;
in the browser pane `OF.scan(handles, {pages: 2})` then `creator-crawl --file SCAN.json`, and
`OF.find({queries, hashtags, related})` then `creator-discover --file FOUND.json`.

Size: one creator's refresh is 3 requests; 1,000 watched creators on a 3-day rhythm is about 1,000 requests a
day at a second each, some 20 minutes. The database holds millions of rows; the studies are the limit (about a
minute a video on his Mac), which is why only the shortlist is read.

## The hook backtest

Michael, 18 Dec 2026: "how do you know if a hook is good?... you can look at backtests on other creators to see
there hooks." `src/stylebrain/hookbacktest.py` does that with scripts, no model:

1. `stylebrain hook-study` takes each watched creator's biggest outliers and, for each, the ordinary video of
   theirs posted nearest to it (0.5x to 1.6x their usual). It downloads only the first 12 seconds of both, makes
   the transcript, reads the on-screen text, the cuts and whether a lift is on screen, and stores yes/no traits:
   speaks in the first second, nothing said in 3 s, a question, "you", a number said or shown, a stake by 10 s,
   6 words or fewer, text on screen, first cut by 1.5 s, no cut in 3 s, opens on the lift, loop 1 closes by 6 s
   (after a question: another speaker, or a number said or shown, by 6 s), and each hook type. It runs under the
   one-edit lock with the memory and disk checks, `--max 60 --minutes 30`; `--dry` lists the sample.
2. `stylebrain hook-backtest` compares, inside each creator, how often a trait sits on outliers against ordinary
   videos, and pools the creators (a Mantel-Haenszel odds ratio), so a big channel's habit does not pass for a
   winning trait. Each line gives the odds, a rough 90% range, the videos and the creators. A trait needs 15
   videos with it, 15 without and 5 creators to be solid; the rest are marked thin.
3. `stylebrain hook-score --said "..." --shown "..." --then "..." --first-cut 1.2 --lift-first` scores a hook he
   has not filmed: each solid trait it has or lacks multiplies the odds, with the videos behind it.

First real run, his Mac, 18 Dec 2026: 134 hooks from 37 creators (66 outliers, 68 ordinary) in 40 minutes, 8
failed. What it showed, and what changed because of it:

- Music was counted as speech (12 hooks whose words were only "!", "Music" or a note sign), which made "nothing
  said" look like a winning trait. `spoken` drops those, and `repair` (run by `hook-backtest` and `hook-score`)
  works the speech traits out again from the stored words. A misheard song or a language the transcriber
  guesses at is still read as speech; nothing here catches that yet.
- Outliers taken from full studies have no ordinary twin, so they are left out of the backtest
  (`hook-backtest --unpaired` puts them back).
- The score counts only traits that are solid and lean clearly, and one of two names for the same fact
  (first cut by 1.5 s / no cut in 3 s; the three speech traits).
- A failed download is tried once more; a frame asked for on the last frame steps back a quarter second; the
  one-use text files are removed also when a read fails.
- Not fixed: on-screen text came back on 110 of 134 hooks because signs, plates and machine brands are read as
  text, so "text on screen" says little and "a number said or shown" is inflated by plates. The lift reading
  has not been checked by eye.

Second run, 18 Dec 2026: 271 paired hooks from 38 creators. Doubling the sample undid the first run's finding:
"opens on the lift" fell from 3.22x to 1.49x (0.97 to 2.28) and "a number" from 2.02x to 1.16x. The only clear
lean left is "no cut in the first 3 s" at 0.49x (0.32 to 0.74). Read a first-run lean as a hint until a second
batch repeats it. The lift reading fired on a talking video and still has to be checked by eye.

What it is not: the sample is half outliers by design, so the numbers are odds ratios, not view forecasts; the
traits are counted as if independent; and it sees what a script can see. It cannot tell whether a line is funny.

## Where things are

- Store: `/mnt/project-files/outliers/store.json` from a cloud thread, `library/outliers/store.json` on his Mac
  (not committed); `STYLEBRAIN_OUTLIERS` overrides. Scans in `scans/`, remix batches in `remixes/`.
- Dashboard: the Outliers page lists them with their breakdowns.
- First run (16 Dec 2026): 20 fitness channels scanned in about 5 s from the pane; 5 handles did not resolve
  or have no Shorts (Luka Hocevar, Hybrid TG, Sam Sulek, Sean Nalewanyj, a guess for Joey). Remixes in
  `/mnt/project-files/outliers/remixes/2026-12-16-first-remixes.json`.

## Not verified yet

- `outlier-scan` in Python has not run against YouTube (the cloud is blocked); its parsing is tested on the same
  JSON shapes the pane read on 16 Dec. If YouTube refuses a bare client, set `STYLEBRAIN_YT_CLIENT` to the
  current web client version from the pane (`ytcfg.get('INNERTUBE_CONTEXT').client.clientVersion`).
- `outlier-study` (download, whisper, Vision text reading) has not run on his Mac yet; it is tested with stand-in
  tools. The transcript-only route ran for real on 16 Dec (3 outliers).
- `creator-discover` and `creator-crawl` have not asked YouTube yet either. They are tested against stand-in pages
  in the shapes the pane read on 16 Dec. The search, hashtag and "next" pages were not among those, so discovery
  reads them by one rule only (any link to a channel id); if a page comes back empty the first Mac run will show it.
- First real run, his Mac, 18 Dec 2026: 6 searches, 6 related pages and 20 Shorts gave 139 candidates; 40 creators
  scanned (6,160 videos) with no refusal; of 25 new ones 3 kept, 15 off-niche (14 of them from related pages),
  6 too small; 5 outliers downloaded, transcribed and read. Hashtag pages were not reached in that run and are
  still unverified. The fixes above (turn-taking, related last, re-judging, short first scan) came from it.
- A creator with fewer than 8 Shorts has no usual and stays `small` however strong it is (Mitchell Hooper, 6 Shorts).
- On-screen text reading is noisy on gym footage ("315 1bs", signs on the wall read as titles).
- Shorts lists carry no dates; `outlier-scan` fetches them for the top outliers (`--details`).

## Fast growers against long-established creators

Michael, 18 Dec 2026: "We also want to see what differences between long established creators and people who
grew rapidly like nirvdoesfitness and milesanddmiles." No model; everything comes from the creator database.

- `uv run stylebrain growth --dates` (his Mac) reads the upload dates each watched creator still lacks, two light
  requests a creator, then prints every creator's group and the comparison. Without `--dates` it only reads the
  database, so it also runs in the cloud on a copy.
- Groups. `fast`: first upload inside 24 months and 10,000 subscribers or more, or recent videos running at twice
  the views of the older ones. `established`: first upload 36 months ago or more and no such climb. Everything
  else is `between` and is left out of the comparison. A creator with no upload date yet is listed as
  unknown, never guessed, and one whose scan stopped early shows "at least N months".
- The comparison counts creators, not videos, on each line (share of titles in a numbered series, median length,
  posts a week, hook traits from `hook-study`) and prints both counts, so a line resting on two or three creators can be read as that.
- `uv run stylebrain creator-card @nirvdoesfitness @milesanddmiles` prints one creator: group and why, the
  series found in the titles (numbers folded to N), the biggest outliers with what the hook said and showed when
  `hook-study` has read them, and the title words the outliers carry more than that creator's ordinary videos.
- First run, 18 Dec 2026: 8 fast, 22 established, 53 between. Fast creators post about 3 times as often (1.15
  against 0.35 Shorts a week); outlier rate, length and title length are near equal. @nirvdoesfitness has an
  empty YouTube channel, so he can only come from Instagram or TikTok. After that run a rising trend counts as
  fast only on a channel with 10,000 subscribers.
- What to take from a card is a structure (a counted series, a stake, a title shape), never a line. Anything
  built from it still passes `outlier-remix-check`.

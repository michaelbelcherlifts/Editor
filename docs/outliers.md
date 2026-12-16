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
- Shorts lists carry no dates; `outlier-scan` fetches them for the top outliers (`--details`).

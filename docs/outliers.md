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
4. **Break down.** Watch it (the pane reads its captions: `HR.one(id)` from `data/hook-research/youtube_hooks.js`
   on a /watch page), then `outlier-break ID --hook "..." --hook-type TYPE --idea "..." --format "..." --why "..."
   --payoff "..."`. The hook type is one of the 19 in `story.HOOK_TYPES`.
5. **Remix.** `stylebrain outlier-remix ID --out FILE` prints what to keep and his box rules, and writes blank items in
   the shape `idea-loop --file` reads, with an EVIDENCE line naming the outlier. Fill them (keep the premise
   shape and hook type; change the people, the stat and the payoff; never copy bar for bar), then
   `stylebrain outlier-remix-check FILE` (blanks, `box-check`, his knowledge rules). With his OK, `idea-loop --file FILE`
   puts them on the calendar.

The thinking in steps 4 and 5 is Claude's, in the thread, on his subscription. No paid model or API is called.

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
- Shorts lists carry no dates; `outlier-scan` fetches them for the top outliers (`--details`).

# Trend scout: the burner Instagram account

A burner Instagram account, made and signed in by Michael, browsed by Claude in
the Claude desktop app's built-in browser on his Windows PC. It exists to see
what Instagram is pushing right now in his niche: reels, hooks, jokes and audio.
Its notes become trend reports and calendar ideas. PRD workstream W10, rule C10.

## Hard rules

- **Never his main account.** If the browser pane is ever signed in as
  @michaelxbelcher, stop and tell him.
- **Read only.** Never post, comment, reply, DM, share, save to a public
  collection, change the profile or answer a story. No account settings changes
  without asking him.
- **Michael does sign-in and any check.** Claude never types the password or a
  verification code. If Instagram asks for a code, a captcha, a "confirm it's
  you" or shows a warning, stop the session and tell him.
- **Human pace.** One action, then a pause of several seconds; watch each reel
  you note to the end at 1x. No fetching Instagram's APIs from page JavaScript,
  no reading more than one reel page at a time. The one scripted scroll allowed
  is the reels scout below (Michael asked for it, 3 Dec 2026): it only reads and
  moves to the next reel, 7 to 18 seconds a reel, inside the session limits.
- **Free only.** No paid tools or trend services.

## Limits per session

| | Warm-up days 1 to 3 | After warm-up |
|---|---|---|
| Sessions per day | 2 | 2 to 3, at least 3 hours apart |
| Length | 10 to 15 min | 15 to 20 min |
| Follows | up to 10 | up to 3 |
| Likes | up to 15 | up to 10 |
| Searches | up to 5 | up to 5 |
| Reels noted | none needed | 5 to 10 |

If anything looks off (a warning, a logout, "try again later", a sudden captcha),
stop for 48 hours and halve every number above when restarting.

## Warming the feed

The goal is an Explore page and Reels tab that look like his audience's: lifting,
lifting humour, running, food and the cool-guy side. Instagram learns mostly
from **watch time**, then likes and follows, so watching relevant reels to the
end and skipping others fast does most of the work.

Day 1 to 3, a few follows per session from this list (find each by search, check
the handle and follower count before following; unverified ones say so):

- **Powerlifting:** Russel Orhii (`russelorhii`), Dylan Turner (`dt.1k`), the
  federations he lifts in, two or three meet-highlight pages.
- **Lifting humour and skits:** The Tren Twins (`thetrentwins`), Luke Elsman,
  Nicholas Thomas (military sketches).
- **Big fitness creators:** Sam Sulek (`sam_sulek`), Chris Bumstead (`cbum`),
  Vince Wilkinson (`vince.wilkinson`), Alex Eubank, Adam Yu (`adamkyu`),
  Jeff Nippard, Luka Hocevar, Laith Mekdad (MekLuvin).
- **Physique and aesthetic:** Breathedivinity, David Laid.
- **Running and hybrid:** Nick Bare, Hybrid TG, Chayse Byrd (`chaysembyrd`).
- **Army fitness:** Gritty Soldier (`gritty.soldier.fitness`), Blaze Kennedy
  (`blazekennedy`).
- **Cool guy:** Luc Bongiovanni, one or two each of FPV drones, lock picking and
  shooting creators found by search.
- **Food:** one or two meal-prep or high-calorie eating creators.
- **Editing tutorials** (Michael, 29 Nov): creators who teach CapCut and
  Instagram Edits tricks, text and font effects, and phone-UI effects (the
  iPhone Control Center swipe-down with the now-playing album art, volume and
  brightness sliders driving the video). Their techniques go to the effects
  library thread.

Searches to watch from (watch the top reels, like the good ones): powerlifting,
powerlifting meme, deadlift PR, bench press, gym humor, hybrid athlete, army
fitness, meal prep high protein, FPV drone, lock picking.

Skip fast: thirst traps, generic motivation, anything off-niche. Never use
"Not interested" in bulk; one tap on an obviously wrong reel is fine.

The warm-up is done when most of the first 20 reels on the Reels tab and the
Explore grid are in the niche. Note the share in each report.

## The reels scout (automatic scroll)

`data/trend-scout/reels_scout.js` scrolls the Reels tab by itself and logs every
reel it passes: creator, caption, audio, likes, comments, reposts, shares, the
time seen. It reads only what the page already shows, moves one reel at a time
(as a swipe would), waits 7 to 18 seconds a reel, and stops by itself at the reel
or time limit or on any warning, sign-in or check page. It never likes, follows,
comments or shares; do those by hand, within the limits.

1. Open https://www.instagram.com/reels/ in the pane (signed in as the burner).
2. Paste the file into the page with `javascript_tool`. Instagram loads only 2 reels
   on a fresh tab, and no scripted scroll loads more, so do one real mouse-wheel scroll
   first (the browser tool's `scroll` action over the reel).
3. Drive it from your side: call `await scoutStep(3)` again and again (each call is
   about 40 seconds, inside the tool's 45-second limit). While the pane is hidden the
   page's timers only run during a call, so the background `reelsScout(...)` stalls
   (tested 5 Dec 2026). When a step returns `end of feed`, do another real scroll and
   go on. `scoutRead()` logs every reel already loaded at once, with no scrolling and no
   watch time, if you're short of time.
4. The reel id comes from a link inside the reel when there is one. Reels are told
   apart by creator and caption, because the URL no longer follows the feed.
   `JSON.stringify(window.__scout)` holds the log; `window.__scout.stop()` ends a run.
5. If it stopped on a warning, follow the rule above (stop 48 hours, tell Michael).
6. Write the report from the log: sort by shares and likes, open the few worth
   noting by hand, and count the in-niche share from the creators and captions.

## The reels he DMs to the burner

Michael sends reels to the burner from @michaelbelcherr and @michaelxbelcher, as message requests (never accept,
reply or react). Every one is studied and what it teaches is built (rule `every-reel-he-dms-to`). The catalog is
private: `project-library/trend-reports/dm-study/dm-reels.json`, beside the study notes (`reels.md`, `*-batch*.md`).

1. Open https://www.instagram.com/direct/requests/ in the pane (signed in as the burner), then one sender's thread.
2. Inject `data/trend-scout/dm_scout.js` with `javascript_tool`; `await dmScout({rounds: 12})` scrolls up and lists
   every shared post; copy out `JSON.stringify(window.__dm.log)`.
3. `uv run stylebrain dm-log FILE --sender NAME` adds them to the catalog and prints the ones not studied yet.
4. Study each new one (frame sheet from the playing video, caption, top comments), write it into the next
   `YYYY-MM-DD-batchN.md`, build what it teaches (arsenal entry, effect, check or directive), then
   `uv run stylebrain dm-log --mark CODE --note batchN.md --built NAME`.

## A session

1. Check the pane is signed in as the burner (profile icon, not his main).
2. Reels tab: run the reels scout (above), or watch in order by hand. Note the
   reels that fit a row below.
3. Explore page: open the niche tiles with the biggest numbers.
4. One or two searches from the list, or a creator's profile to see their
   newest reels and what jumped.
5. Audio: open the audio page of any sound used by several noted reels (the
   arrow ↗ marks a trending sound); record its name and reel count.
6. Editing tricks (every session; Michael asked, 3 Dec 2026: "more cinematic
   transitions... cinematic effects, as in cinematography"): open one or two of
   #cinematictransition, #incameratransition, #transitiontutorial,
   #cinematographytips, #filmmakingtips, or an editing creator the burner follows,
   and note new transitions, in-camera tricks and shot lists. Skip what the arsenal
   already has (`stylebrain arsenal`). To see a reel, draw a frame sheet from the
   playing video onto a canvas in the page and screenshot it (screen-recorded
   tutorials are too small to read this way: note the link for the effects thread
   to download). Put them under "Editing techniques" and send that part to the
   effects thread ("Grow the animation and effect library").
7. Format arbitrage (DM reel #32, gannonbreslin): note one or two formats working in
   other niches (editing creators, finance, comedy: breakdowns, "5 effects", tier
   lists) that lifting does not use yet. Put each under "Jokes and formats" tagged
   `arbitrage`, with its source niche and the lifting spin, and make it one of the ideas.
8. Write the report, then close the tab.

For each noted reel, record what the page shows (do not infer):

- link, creator handle and follower count, date posted
- views (from the profile grid) or likes and comments (on the reel)
- hook: the first spoken line and the on-screen text in the first 2 seconds
- format (talking head, POV skit, wordless lift, list, react, before/after,
  day-in-life, meme) and length
- audio: original, or the sound's name and reel count
- the joke or trend, if it is one, and how old it seems
- why it works, in one line, and a niche spin for Michael

When the report is saved, log the run so the dashboard's Research page shows when the scroller last ran and what it
found: `uv run stylebrain research-log burner "the headline finding" --finding "..." --video IDEA_ID --report
YYYY-MM-DD-sN` (in the folder the dashboard reads, or hand the line to whoever refreshes it). A trending sound worth
keeping is filed with `uv run stylebrain asset-add --kind sound --title "..." --url LINK` (`docs/assets.md`).

## Trend report

Saved after every session as
`/mnt/project-files/trend-reports/YYYY-MM-DD-sN.md` (private, not committed;
the repo is public), with its ideas beside it as
`YYYY-MM-DD-sN-ideas.json`. Under two minutes to read:

```markdown
# Trend report 2026-11-29, session 1
Feed in niche: 14 of 20 reels. Warm-up: day 1. Actions: 8 follows, 11 likes.

## What's moving
- One line per trend, with the best reel link and its numbers.

## Hooks worth stealing
- "exact hook" (creator, views): why it works -> Michael's version.

## Jokes and formats
- The format, how old it is, the niche spin.

## Audio
- Sound name, reel count, trending arrow yes or no, which idea fits.

## Editing techniques
- Technique (creator, link): what it looks like, which app, the steps if shown,
  and which arsenal entry it would become.

## Ideas (also in the ideas JSON)
1. Title: hook, format, story arc, reference link.

## Reels noted
| link | creator | views or likes | hook | format | audio | why |
```

Each report has at least five ideas. The ideas JSON is a list ready for
`uv run stylebrain idea-import FILE --source trend`: each item has `title` and
`pillar` (strength, run, humour, life), plus `hook`, `format`, `shots`, `note`
(evidence with the date and numbers, and whether it is time-limited),
`hook_type`, `topic`, `pace` (fast or steady) and `goal` (reach or follows).
Only time-limited ideas go to the calendar thread straight away; the growth
research rounds pick up the rest. Editing techniques go to the effects library
thread ("Grow the animation and effect library") after each session.

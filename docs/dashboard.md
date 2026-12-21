# The dashboard

Michael, 29 Nov 2026: "start building the dashboard ... so that I can start seeing what videos I should
start working on." His requirements are in the knowledge base under scope `dashboard`
(`uv run stylebrain know --scope dashboard`). This is the design for the first version and the order of
what follows. Status: approved by him ("Go", 29 Nov 2026). The first version is built: `uv run stylebrain dashboard`.

## Why

Everything that says what to make next already exists, but it is spread over commands (`plan`,
`shoot-list`, `records --due`, `footage-find --unused`, `ledger-*`). The dashboard puts it on one screen he
opens every day. Success is that he opens it and knows what to film, edit, post or read within a minute.

## Goals, and what it is not

- One place to see what to work on next, on the PC first and the Mac later with no changes.
- Free and local: no paid service, no account, his private numbers never leave his machine.
- It shows what the editor already knows. It does not hold a second copy of anything.
- Not in the first version: chat, a view of Resolve, posting buttons, live platform stats, competitor and
  sound tracking, sprite styles.
- Would make it a failure: a page that needs upkeep by hand, numbers that disagree with the commands,
  anything posting without his click.

## Approaches

1. **A local page the editor serves** (`stylebrain dashboard` opens it in the browser and reads the
   library files each time a page loads). Always current, can take input (add an idea), no new
   dependencies (`http.server` is already used by `publish.py`), same on Windows and macOS. Chosen.
2. A static HTML file rebuilt by a command, like the calendar page. Simplest, but stale until rebuilt and
   it cannot take input, so the idea board would be read-only.
3. A hosted page (an Artifact). Reachable from the phone, but it cannot read the private library on his
   computer, so every number would have to be copied out of it. Wrong for private data.

Michael handed over the how ("build it on this computer first"); approach 1 is Claude's call.

## First version: four pages

**Next up (home).** In this order:
- Film: this week's shoot list (`content.shoot_list`).
- Edit: calendar posts whose footage is shot but have no export yet, and unused clips waiting.
- Post: finished videos (a record with no post) and trial versions ready.
- Read: posts that owe a 24h, 72h or 7d reading (`record.due`).
- Repost: old videos that did well and have not been reposted in a while (see below).
- His stat sheet beside it: 760 toward 900 kg, the 2-mile, each skill's level (from the private knowledge
  store; never typed into the public repo).

**Idea board.** The idea backlog (`library/content/plan.json`): his ideas and Claude's marked apart, with
intent, series and hook type; filter by those; a box to add an idea, which goes through the same code as
`idea-add` and the word check (`know-check`).

**Work in progress.** One row per video from the video record (`library/records/`): stage (idea, shot,
cut, exported, posted, readings in), intent, score and tier, what is missing (`record.missing`). Under it,
footage waiting: clips no video has used (`clipindex.find(unused=True)`), by shoot day.

**Calendar.** The existing calendar page (`content.to_html`) inside the dashboard, with the week's posts
by intent (`plan-intents`).

**Repost due** is a list, not a page, in the first version: his posted reels ranked by the Size score with
Pull beside it, minus any reposted in the last N days (N is a setting, default 180), top ten shown. It
uses the results already imported (2026). Videos older than that appear once he exports all-time insights.

## After the first version

2. **Stats**: official Instagram, YouTube, TikTok and Facebook numbers with our measures (Size, Pull, tier,
   intent) on the same page. Needs a regular import per platform.
3. **Going viral now** (similar creators), **trending sounds**, **sprite styles**: fed by the research
   rounds and the burner reports that already run.
4. Backlog: upload one video everywhere from the dashboard (over `publish.py`, on his click only), then
   chat and a view of Resolve.

## Build notes

- `src/stylebrain/dashboard.py`: pure functions that turn library data into page data (tested without a
  server), plus a small `http.server` handler bound to 127.0.0.1. `stylebrain dashboard [--port] [--no-open]`.
- Pages are plain HTML and CSS rendered in Python, no JavaScript framework, no build step.
- Every section degrades to a plain "nothing here yet, run X" line when its library file is missing, since
  the libraries are not committed and differ between the PC and the Mac.
- The only write in the first version is adding an idea, to the idea inbox. Everything else is read-only.
- Tests need no Resolve and no network. When built, each `dashboard-*` directive gets a `verify` entry.

## Left to the builder

Page styling (take colours and fonts from the house look, calm, not all orange), the exact stage names,
how many rows each Next up section shows.

## Using it

- `uv run stylebrain dashboard` opens it at http://127.0.0.1:8760/ and keeps serving until Ctrl+C. `--port`, `--no-open`.
- It reads `library/content/plan.json`, `library/records/`, `library/footage-index.json` and `library/ledger/ledger.json`
  from the folder it is started in, on every page load. A section whose file is missing says which command fills it.
- An idea added on the board goes to the idea inbox (`library/content/idea-inbox.json`), never straight into
  `plan.json`, and shows under "Just added by you". `uv run stylebrain idea-inbox --import` moves the inbox into the
  plan with source `michael`; every other source shows as Claude's.
- On his PC the plan and the ledger are copies of the live ones in the project's shared files. A daily refresh
  takes his inbox into the live plan, then copies the live plan and ledger over the PC's. The page itself never
  writes those two files, so a refresh cannot lose anything he typed.
- `uv run stylebrain repost-done ID [--date DAY]` notes a repost, which rests that reel again. The rest is
  `rest_days` on the `dashboard-repost-tracker` rule (180).

## The later pages (built 30 Nov 2026)

- **Stats** (`/stats`): per platform, the app's own numbers (all imported, last 30 days, the 30 before, by month) and
  our measures beside them (hits on Size, follows per 1,000 reached, top posts by Size with Pull). Posts come from the
  ledger (his insights export) and the video records. A platform with nothing imported says so. Follower counts are
  his to give: `stylebrain stats-set PLATFORM --followers N [--date DAY]` (`library/dashboard/accounts.json`, not
  committed); the bar toward his goal reads `followers` from the params of the private `goal-300k` rule.
- **Going viral** (`/viral`): the newest trend reports in `library/trends/*.md` (not committed; written by the
  trend-scouting sessions, `docs/trend-scout.md`): every reel they noted, biggest first, then each report's "What's
  moving", "Hooks worth stealing" and "Jokes and formats".
- **Sounds** (`/sounds`): the audio column of those reels, each report's "Audio" notes, and the song library.
- **Sprite styles** (`/styles`): the three story looks (overworld, pocket, PS2), the scenes in `library/ps2/` made in
  each, preview pictures from `library/dashboard/previews/` (a file is shown under the style its name starts with),
  and the pixel palettes.

## Upload, Resolve and notes (built 3 Dec 2026)

- **Upload** (`/upload`): every reel on the calendar with somewhere left to go, and where it stands on each platform:
  posted, ready, needs fixes (the same checks `publish` runs), not connected (`stylebrain connect PLATFORM`), not
  prepared (`stylebrain crosspost POST`) or not approved. "Check" runs the poster without sending. "Post everywhere"
  asks once more, then posts through `publish.py` to each platform that is ready. Nothing is sent by loading a page.
  Each form carries a token made when the dashboard starts, so a page on another site cannot press the button. Every
  upload is written to `library/dashboard/posted.json`; a platform listed there is never sent again, even when the
  plan on this computer is replaced by a refresh. The daily refresh carries those links to the live plan.
- **Resolve** (`/resolve`): the project, timeline and page open in Resolve when it runs on this computer (it says so
  when it does not), and each edit the editor holds in `.stylebrain/`: length, version, pieces, overlays, sounds,
  look and the last five changes. Read only.
- **Notes to Claude** (`/chat`): he leaves a note (`library/dashboard/notes.json`); Claude reads them at the daily
  refresh (`stylebrain notes`) and answers with `stylebrain note-reply ID "text"` (`replies.json`), shown under the
  note. It is not a live chat: that would need a paid API or a local model.

## Effects, media library, research and the game look (built 7 Dec 2026)

Michael, 7 Dec 2026: "I want it to be Pokemon themed, and it can use sprites and images because it's just for personal
use ... a viewable effects library so I can see what I've used in the past, what I have available ... the last time
that the auto scroller / research has been ran and what it's telling me about a video ... a way to organize all of the
stills ... B-roll ... trending sounds and then also songs ... background videos". And: "The dashboard should keep all
of the existing functionality as well and improve upon it."

- **The look**: the handheld monster-RPG menus (red top bar, white text boxes with a slate frame, pixel fonts, HP bars
  on the stat sheet). Each page has a partner sprite beside its heading and the stat sheet has one per stat. The sprites
  are the real ones, for his personal use only: they are downloaded once to `library/dashboard/sprites/` when the
  dashboard starts (not committed, never in the public repository) and a page simply shows none when offline. This is
  for the dashboard only; videos keep the rule of never showing the franchise's name or logo.
- **Effects** (`/effects`): every arsenal entry and saved effect, by kind, searchable by word, beat, creator or look,
  with the command that places it. The ones a video has used come first with a green frame, and "What past videos
  used" lists each video's effects in order. Uses come from the use log (`asset-use EFFECT VIDEO --how`) and from the
  recipes in the video records. `uv run stylebrain effect-previews` draws a small picture of each graphic into
  `library/dashboard/effects/` (needs playwright; drawn once, kept).
- **Media library** (`/assets`): the asset library (`docs/assets.md`): stills, B-roll, backgrounds, sounds and songs,
  filtered by kind, type, a search word or "never used", each with its picture, where it came from, where the file is,
  and when, where and how it was used. "What each video used" lists every video's assets, songs and effects.
- **Research** (`/research`): when the Instagram auto-scroller and each research stream last ran, the last runs'
  findings, and what research says about each video in the plan (its evidence note and any run that named it),
  scheduled videos first. The home page carries "Research last ran" and a count of what is in the libraries.
- Every page from before is still there, in the same order, with the new three after them.

## Moving effect previews and Analytics (built 7 Dec 2026)

- **Hover plays the effect.** "when I hover over an effect, I want to see the actual effect ... stills don't really
  help me". `uv run stylebrain effect-previews` now also renders each effect as a small silent clip
  (`library/dashboard/effects/ID.mp4`, 270 by 480, 12 frames a second, about 4 s) over two example clips,
  `library/dashboard/example-a.mp4` and `example-b.mp4` (any two vertical clips of a few seconds; a test picture
  stands in when they are missing). A graphic is drawn frame by frame over the footage; a graphic with a cut point
  changes shot on it; a baked transition (`transition --kind K`) and a one-command effect (`stylebrain X CLIP --out`)
  are run for real on the example clips. `--clips-only` skips the stills, `--only ID` renders one, `--all` renders
  again what is already there. The page fetches a clip only when the pointer is on its picture (a click or tap
  toggles it), and the server answers byte ranges so the video can loop. Clips are not committed; render them on
  the computer the dashboard runs on, or copy the folder there.
- **Analytics** (`/analytics`, `src/stylebrain/analytics.py`). "all those graphs of other people's trending videos
  versus mine ... solely in my niche or tangential to my niche". His side is the hook ledger (the Instagram
  insights export); the other side is the creator study (`data/creator-study/clips.csv`, YouTube Shorts) kept to
  the creators in `analytics.CREATORS`, each marked `niche` or `near`. `library/dashboard/niche.json`
  (`{"slug": ["Name", "niche"]}`) adds or moves one. Charts: views per video by creator (middle video and middle
  half, his row in red), views per follower, length against views for every video, share of videos by length, his
  reels over the year against the niche's middle Short, his middle reel by month, what niche hits have in common,
  and the niche reels the trend reports noted. The last card lists what the charts cannot show yet. Nothing is
  fetched: the page reads what is on the computer. Their numbers are YouTube views and his are Instagram views,
  and the page says so.

## Where the data lives (16 Dec 2026)

"There shouldn't be any PC-only items. I want everything to live either here or on the GitHub." The dashboard's
home is the Mac. Code and the committed libraries are on GitHub; everything else the dashboard reads is carried by
one command, `uv run stylebrain dashboard-data ACTION FOLDER` (`src/stylebrain/dashdata.py`), to and from a shared
folder. In the cloud that folder is project files `dashboard/data/`.

- `push FOLDER` writes what this computer has (follower counts, posted list, notes, niche list, reel measures,
  effect pictures and clips, example footage, style previews, asset pictures and clip previews, the research log,
  trend reports, the ledger, video records, private rules) and a manifest. The asset index and use log go as a
  bundle so rows from two computers merge. A file the shared folder holds newer is left alone and named.
- `pull FOLDER` takes it in: a new file is copied, of two different files the newer wins and the replaced one is
  kept under `library/dashboard/replaced/`, logs are joined, the asset bundle is merged. `--dry-run` only reports.
- `status FOLDER` says what differs. `pack FOLDER --out DIR --max-mb 20` makes zips small enough to hand over one
  at a time; `unpack FOLDER --zips ...` puts them back, then `pull`.
- Not carried: sprites (fetched again at start), the originals of photos and clips (they stay where `asset-add`
  filed them; the index says which computer), and the content plan (`plan-sync`).

A new computer is set up with: clone, `uv sync`, `dashboard-data unpack data --zips ...`, `dashboard-data pull data`,
`stylebrain dashboard`.

Also built on 16 Dec:

- **Media library clips play on hover.** `uv run stylebrain asset-previews` makes a small silent clip of every
  B-roll and background video whose file is on the computer (`library/assets/thumbs/ID.mp4`); the page plays it
  on hover the way the Effects page does, and `dashboard-data` carries the clips.
- **His reels measured.** `uv run stylebrain reel-measure FILES_OR_FOLDERS` reads each posted reel's length, cuts a
  minute and first cut with ffmpeg alone and keeps them by post id (`library/dashboard/reel-measures.json`; a file
  is matched by the post id in its name, or `--post ID`). The Analytics page then fills the "Your reels" column of
  "What niche hits have in common".
- **Moving now.** `uv run stylebrain creator-views` reads every niche and near-niche video's public view count
  again from its YouTube watch page (plain requests, one a second; `--limit N`, `--creator SLUG`) and keeps the
  reading in `data/creator-study/views.json`, which is committed. `--take FILE.json` keeps counts from a file
  instead. The Analytics page's "Moving now" chart ranks videos by views gained a day between two readings, beside
  his own recent reels' pace. The cloud cannot reach YouTube, so run it on the Mac (weekly is enough) and commit
  the file. Not yet run against the live site: the first run should confirm the counts read.

## Inspiration (built 21 Dec 2026)

"similar to the Instagram Edits app on how it has the inspiration that you can scroll through that are similar to
your niche, I'd like our app that we've built to have these viral reels that can help me structure my reels,
because I have a better understanding of storytelling flow and oration than you do, whereas you can see numbers
and virality quite a bit better."

`/inspiration` (`src/stylebrain/inspiration.py`) is a feed that snaps one reel to a screen (scroll, or J and K).
A reel is in it when a watched creator's video did 3 times that creator's usual or more. It reads only what the
outlier scripts already put on the computer: `store.json` and `universe.db` in the outlier store (`docs/outliers.md`),
the study files and the hook study. Nothing is fetched by the page; a click on the phone plays the reel from YouTube.

- Each card: the multiple of their usual, views, their usual, views a day, age, length, and for a studied reel the
  first cut, cuts per 10 s, words a minute, when the first word and the stake come, what is burned in, what was on
  screen in the first 3 s, the hook study's traits, and **what is said, by the clock** (hook 0 to 3 s, first loop
  3 to 6 s, middle, last 5 s). Those names are time windows, not a reading of the story.
- The read is his: "Your read of its structure" is a note kept with the reel, and Save keeps a reel in his list
  (`library/dashboard/inspiration.json`, carried by `dashboard-data`). The page never writes lines or judges a story.
- Sort by multiple, views, newest or pace; filter by saved, studied, length, age, format, hook type, creator and words
  (titles, what is said, his notes).
- `uv run stylebrain inspiration [--saved] [--q WORDS]` prints the feed with his notes for a planning thread;
  `--key ID --note TEXT | --save | --unsave` writes one.
- To fill it: `creator-round` (finds outliers), `outlier-study ID` and `hook-study` (what is said, the cuts). An
  unstudied reel shows its numbers only. Instagram reels appear once the outlier scripts can scan Instagram; until
  then the feed is YouTube Shorts from the same creators.

## Calendar and the idea view (built 21 Dec 2026)

His words: "when I click on calendar, it looks totally different. It's not Pokemon themed" and "when I click on an idea, it
doesn't give me like shots and it's super scripted. It should just give me ideas on what it is and then similar reels with
links ... and then give me possible hooks to use ... The stat should be backing it up ... based on facts and not just what
you think would do good."

- `/calendar` is drawn by the dashboard now (`calendar_rows`, `calendar_page`): four weeks from this week's Monday in the
  game look, one card per post with its pillar, series and status, and a virality badge when there is a number. No hook
  lines. `content.to_html` still makes the plain page for `stylebrain calendar --html`.
- A post, a Film row on Next up and a title on the idea board open `/idea?id=ID` (`ideaview.view`, `idea_page`):
  - **What it is**: the idea's `what`, else the PREMISE part of its note. Never the loops, shots, hook line or draft.
  - **Virality of the idea** (`ideascore`): the backtest stored on the idea (`backtest`, written by the calendar's
    `idea-backtest --write`), else a live one on the 30 closest scanned videos; the model's number beside it only when
    its test on unseen creators reaches 0.55. "No number" is an answer: nothing is guessed.
  - **Reels like this that worked**: the idea's `similar`, else outliers sharing its rarer words, two per creator at most.
  - **First 3 seconds of reels that worked**: what those reels said and showed, as measured, with links.
  - **Possible hooks**: the idea's `hooks` with their odds, when the calendar wrote them.
  - **What the hook test backs**: only traits the hook backtest marks clear, as a direction with what stands behind it;
    the next strongest as "leaning, not settled"; the rest named as free choice. Thin traits are not shown.
- `stylebrain idea-model` trains the model on the computer that holds the creator database (his Mac; seconds, no
  downloads). Train again after each `creator-round`. `stylebrain idea-score` lists every open idea, best first.
- The plan the dashboard reads is `library/content/plan.json` in its checkout. On a new computer it is empty until
  `stylebrain plan-sync pull --shared FOLDER` installs the shared plan; the calendar says so.

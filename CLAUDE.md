# Style Brain: rules for Claude Code

This folder lets Michael talk through a video edit in DaVinci Resolve Studio.
The edit is kept as an edit list in `.stylebrain/`; Resolve timelines are built
from it. Read `.claude/skills/talk-edit/SKILL.md` before editing, and
`.claude/skills/animate/SKILL.md` before making any animation, and
`.claude/skills/copy-effect/SKILL.md` before recreating an effect from a link or
screenshots, and `.claude/skills/script/SKILL.md` before writing a script or hooks, and
`.claude/skills/long-form/SKILL.md` before planning, cutting or checking a long YouTube video. Other skills in `.claude/skills/` cover styles, colour, autopilot, reviews,
sound, music, reframing, export, house rules, the content calendar, social posts, cross-posting and trend scouting on the burner Instagram account (`docs/trend-scout.md`; `data/trend-scout/reels_scout.js` scrolls the Reels tab and logs each reel).
`docs/aesthetic-shots.md` covers flex, pose and physique moments (light, angle, grade, pacing).
`docs/cinematic-editing.md` covers cinematic military and sports edits (Blaze Kennedy study: titles, captions, transitions, pacing).
`docs/techniques/` is the how-to-edit knowledge base (cut timing against sound and voice, J and L cuts, sound effects on the frame, where text and pop-ups go on screen, speed ramps, cutting on action; grows each research round). Read the matching note before timing cuts, sounds or text.
`docs/template-plan.md` is the plan for templates (a proven formula saved with blanks), recipes (one video's filled-in variables, saved beside every output), the proof rule and the virality projection. Read it before building anything that mass-produces videos.
`docs/creature-photos-playbook.md` is the template for creature photos (every step and rule as a script would follow it; his grades in `data/creature-photos/grades.json`): read it before making one, and log each grade he gives.
`docs/looks.md` covers the two caption looks Michael chooses between (`house`, `cinematic`), text behind people, wide lift shots and muting a source's music.

`docs/assets.md` is the media asset library (stills, B-roll, background videos, trending sounds, songs): before downloading any photo, clip, background or sound run `uv run stylebrain asset-find WORDS`; file every download the same turn with `asset-add`; when a video is finished log what it used and how with `asset-use ID VIDEO --how "..."` (assets, songs and effects) or `asset-import MANIFEST.json`. A research run ends with `uv run stylebrain research-log STREAM "what it found"` so the dashboard shows when it last ran.

`docs/system.md` is the map of the whole machine (what makes a good video, how it is edited, how it is distributed, how results come back) and the roadmap; read it before adding a new piece.

## His rules live in the software

- Michael's rules, preferences and findings are data in `library/knowledge/` (`directives.json`, `intents.json`,
  `distribution.json`, `verdicts.json`; private ones in `library/knowledge/private/`, not committed). Before any job, run
  `uv run stylebrain know --scope SCOPE` (edit, hook, story, text, look, grade, calendar, trials, remix, templates ...).
- When he gives a new preference, rule or finding, write it down the same turn with `uv run stylebrain know-add "the rule"
  --quote "his words" --scope SCOPE` (`--private` for his numbers or plans not public). A note in memory is not enough.
  Then build the check or setting that holds it, set its `state` to `built` and add a `verify` entry; `uv run stylebrain
  know-verify` (also a test) proves every such claim. `uv run stylebrain know --gaps` is the list of what is not held yet.
- Every video has an intent (`uv run stylebrain intents`). Score with `uv run stylebrain score ... --intent NAME` to get the
  tier, S to D, and put `intent` in its recipe. When he grades a finished video, log it: `uv run stylebrain verdict NAME TIER
  --words "..."`.
- Test any hook line, on-screen text, script, caption or idea with `uv run stylebrain know-check` before showing it to him.

## Rules

- Never edit a Resolve timeline in place to cut, trim or move clips. Change the
  edit list with `uv run stylebrain ...`, then `uv run stylebrain build`.
- Every build makes a new timeline. Never delete or rename Michael's timelines.
- Make one change per command so each can be undone on its own.
- After `build`, relay the report. If it lists problems, say so plainly and do
  not claim the edit landed.
- When a request is ambiguous about where ("cut this"), find out before cutting:
  run `uv run stylebrain markers` (his markers and playhead as edit times), or
  read them through the Resolve MCP, or ask.
- If `build` warns that a timeline was changed by hand, relay every line of the
  warning before anything else, and ask whether to carry those changes over by hand.
- Say what changed in one line, including the new length.
- Before a first cut, run `uv run stylebrain rules` and follow it. When Michael
  corrects a cut, save the lesson with the house-rules skill so it sticks.
- A lift is shown whole. Before cutting a clip of a lift, run `uv run stylebrain reps CLIP` (a local
  script that finds where each rep starts and ends; `--between` for a single, `--sheet` to check it)
  and never start or end a piece inside a rep. `build` and `rep-check` report any cut that does.
  Michael, on the first cut of his own footage: "you cut half of the bench press out".
- A lift piece ends at lockout, not after the re-rack. `rep-check` lists dead air after a piece's last
  rep and `uv run stylebrain rep-trim` cuts it. Michael, on three-gyms v3: "dead space where nothing
  seems to be happening". Keep a rack or walk-off only when it carries a story beat or a spoken line.
- Creative choices are Michael's. Offer options; do not add effects or cuts that
  were not asked for. Autopilot is the exception he asked for: it may cut retakes
  and pauses, and must list every cut it made.

## Layout

- `src/stylebrain/edl.py`: the edit list and its operations
- `src/stylebrain/transcript.py`: phrase search and pause finding
- `src/stylebrain/store.py`: saved versions and undo
- `src/stylebrain/resolve_builder.py`: builds and verifies a Resolve timeline
- `src/stylebrain/resolve_notes.py`: his markers and playhead read as edit times, review notes written as markers, and the check for hand-made changes before a rebuild
- `src/stylebrain/render.py`: HTML animation to transparent video
- `src/stylebrain/templates.py`, `anatomy.py`: animation templates and the body figure
- `src/stylebrain/kinetic.py`, `explainers.py`, `pagekit.py`: type templates (kinetic type, mid captions, counters, end cards, clipper), lift explainers (lift presets, form cues, tempo, charts), and the shared stage and caption safe zone
- `src/stylebrain/looks.py`: the house look templates (house captions, frame-1 hook, big title for behind the person, floating notification banner), fonts in `src/stylebrain/fonts/` (OFL; `stylebrain fonts` lists them, any template takes `--set font=`)
- `src/stylebrain/people.py`: wide lift shots in a vertical frame (`wide-clip`), text behind the person (`behind`, MediaPipe), a source's sound muted between spoken lines (`speech-only`), a face-cam reaction layout (`react`) and two clips at once, stacked or side by side (`split`)
- `src/stylebrain/effects.py`: the saved effect library (`library/effects/`)
- `src/stylebrain/arsenal.py`, `textfx.py`: the effects arsenal (`library/arsenal/*.json`, `stylebrain arsenal`): every text entrance, caption style, transition, cut recipe and sound pairing, indexed by story beat, energy and creator; `text_fx`, `caption_style` and `wipe` are its templates. Pick from it before building anything by hand
- `src/stylebrain/volume.py`: phone UI over the video: the swipe-down Control Center with the song playing (`control_center`), the volume slider that moves with the song (`volume_slider`) and the brightness slider (`brightness_slider`; `bake.brightness` / `stylebrain brightness` brighten the clip itself); levels from `music.slider_levels`
- `src/stylebrain/lyrics.py`: lyric captions in time with the song (`lyric_captions`; .lrc files, `lyrics-lrc` drafts timings from the song)
- `src/stylebrain/follow.py`: a label that follows him around the frame (`follow_label`, `follow-label`: body tracking from `bodypose`, tag, bubble or pixel name plate)
- `src/stylebrain/hud.py`: the HUD tracker (`hud`): green boxes on body points, dotted lines, a grey zoom panel and glitches on the beat, baked into a copy of the clip
- `src/stylebrain/bilingual.py`: captions in two languages (`bilingual_captions`: his words word by word, a translation under them from lines or an .srt)
- `src/stylebrain/maproute.py`: a route drawn across a map, stop by stop (`map_route`: drawn town or a map screenshot, atlas or night)
- `src/stylebrain/series.py`: the day-counter series header (`series_header`: "day {n} of ... until ...", the day rolling up) and the odometer digit roll (`digit_roll`)
- `src/stylebrain/statcard.py`: the stats card (`stats_card`): an app-style activity card for a meet result or a run, its numbers counting up
- `src/stylebrain/pixel.py`: the house look (retro handheld RPG pixels): text boxes, HP bars, level-up, menus, signs, emotes, our own sprites, battle transitions; fonts Pixelify Sans and Press Start 2P (OFL). Never the franchise's name or logo on screen
- `src/stylebrain/reference.py`: studying a reference video (frame sheets, motion timing, colours, side-by-side check)
- `src/stylebrain/style.py`: measuring a video's style (cuts, opening, speech pace, picture, sound) into `library/styles/`
- `src/stylebrain/look.py`: colour looks: a LUT made from a reference or a measured style, saved in `library/looks/`
- `src/stylebrain/signature.py`, `grade.py`: Michael's signature look. His default is `neon` (his pick, 28 Nov 2026), the calm night-city variant of `film`: a grade built in fixed stages like a colourist's node tree (input to scene light, exposure, contrast on luminance, saturation, density, display curve; then halation, relight and grain baked on export), with a colour budget per stage (`signature-trace`). Depth: a person matte per clip (MediaPipe) keeps the finish on the room and brings him forward. `neon` adds to the same stages (a little cyan and magenta room light, soft bloom; keep it subtle, skin never tinted). A LUT per clip, evened out first and softened in hard light (`signature-*`). `blaze`, `iron-gold`, `night-ops`, `chalk-steel` were rejected (oversaturated, "not aesthetic"). Read `docs/signature-look.md` and `docs/grading-pipeline.md`; never add a saturation boost
- `src/stylebrain/transcribe.py`: word-timing transcripts from a local speech-to-text tool
- `src/stylebrain/takes.py`, `cutcheck.py`, `gaze.py`, `mattescan.py`: the talking-reel tools (`docs/talking-reel-tools.md`, read it before cutting a talking reel): the word-for-word transcript document (`transcript-doc`), which take of each line (`takes`: a first pick list, or his pasted picks found in the footage, made into a project with J-cuts), the cut check for repeats, stutters, scraps, clipped words and rushed joins (`cut-check`), where he looks (`gaze`, `gaze-check`, `gaze-trim`: a local face model; look-aways trimmed off piece ends), his head in one place across cuts (`head-check`, `head-match`) and flicker in a cut-out (`matte-scan`)
- `src/stylebrain/autopilot.py`: first cut in one command (retakes, pauses, look, captions, build, review)
- `src/stylebrain/presets.py`: ready-made first-cut styles (caption treatment and pause length under one name) and their previews
- `src/stylebrain/autoclip.py`: auto-clipping a long recording into scored 9:16 reel candidates (`clip-find`, then judging, then `clip-cut` with a review sheet); read `.claude/skills/auto-clip/SKILL.md` first
- `src/stylebrain/review.py`: timestamped suggestions from comparing a cut with a style
- `src/stylebrain/story.py`: hook check, beat map, "and then" pass, hook types (sorting a line into a type, its hook layers, the researched examples in `library/hooks/`), reading a retention curve, script checks
- `library/hooks/`: researched hook patterns with proven YouTube examples and views, video ideas ready for `idea-import`, and creator playbooks in `library/hooks/playbooks/` (Robert McKeaveney's reel rules); `data/hook-research/youtube_hooks.js` refreshes them in the browser pane
- `src/stylebrain/score.py`: the virality rubric: a 0 to 100 score for a short clip, part by part
- `src/stylebrain/learn.py`: clip attributes, the private clip dataset (`library/clips/`, not committed) and the model that finds what goes with performance
- `src/stylebrain/sfx.py`: the sound library (`library/sfx/`, not committed), automatic placement with a cap per minute, and the mixes that go on audio tracks above the ones the clips use (A2 up)
- `src/stylebrain/music.py`: a music track under the edit: tempo and beats, cuts moved onto the beat, the bed lowered under speech
- `src/stylebrain/songs.py`: the song library: a list of links (YouTube, SoundCloud, an Instagram reel) with tags, energy and looks, downloaded only when an edit uses the song (`song-add`, `song-list`, `song-get`, `song-set`; `music-add SONG_ID`; `library/songs/`, not committed)
- `src/stylebrain/recipes.py`: recipes: every command that changes a project is journalled, `export` writes NAME.recipe.json beside the file (footage, hook, look, song, effects, cuts and the commands that made it), `recipe-set` adds what the edit cannot know (goal, hook line and type, hook clip, what it tests, parent), `recipe-run FILE NAME --swap OLD=NEW` rebuilds one with new footage or words. Set `recipe-set` before every export so the recipe is complete
- `src/stylebrain/rules.py`: house rules: his standing corrections as settings and notes (`library/house-rules.json`, not committed)
- `src/stylebrain/reframe.py`: finds the subject and sets each clip's framing (`x`, `y`, `zoom`) for vertical crops and punch-ins
- `src/stylebrain/export.py`: renders the edit list to a postable file with ffmpeg, and checks any finished file (frame, length, loudness, black frames)
- `src/stylebrain/summon.py`: a real creature (downloaded by name, several official poses) or any character image with him in a photo, pixelated in the house look: placed by its real size and how it moves (flies, floats or walks, from its body shape) with camera-height perspective (shoulder, at his feet, beside, behind, air, sky), never through his body (`docs/creature-photos.md`), with shared glow, shadow and rim light, and drawn pixel backgrounds (`summon`, `--options` for takes to pick from)
- `src/stylebrain/posematch.py`: his pose read from a still (MediaPipe pose landmarks) and real creatures in official poses that answer it (`summon-pose`: mirrored flex, backs, side stances, where he points; `--theme` for what he is doing, such as tongue or punch; feet on his floor line; the room carried on beside him when he fills the frame (`--room`); outline match; finished in his look with the depth matte)
- `src/stylebrain/compose.py`: composition for creature photos: the creature's body colour, picking creatures whose colour suits the photo (`summon-pick`, `summon PHOTO auto`), the composition score (balance, heads on a diagonal, thirds), room staging (`--stage pop|dusk|tint`) and groups (`--together`)
- `src/stylebrain/social.py`: stills for Instagram and YouTube: photo edits, carousels, covers, story suggestions, and the package a reel becomes
- `src/stylebrain/content.py`: the content plan: idea backlog, series, calendar, weekly plans, shoot lists, calls to action (`library/content/`, not committed; never posts)
- `src/stylebrain/cinematography.py`: camera angles and in-camera transitions for shoot days (`angles`, data in `src/stylebrain/data/cinematography.json`); `shoot-list` says when a batch covers fewer than 4 angles
- `src/stylebrain/formats.py`: formats (reel, short, longform): the frame, loudness and checks for where a video is posted
- `src/stylebrain/longform.py`: long-form YouTube: chapter rules, the structure check (opening, re-hooks, pace, payoff), chapter outlines; targets in `docs/long-form.md`
- `src/stylebrain/crosspost.py`: one reel made ready for each platform (Instagram, TikTok, Shorts, YouTube): captions, titles, hashtags, calls to action, chapters and checks, tied to calendar posts (`library/crosspost/`, not committed; never posts)
- `src/stylebrain/ledger.py`: the hook ledger: stable ids for reused hook clips, hook lines and b-roll, which posts used them (typed, from trial specs, or found by fingerprinting his reels), scored against the posts around them, with `ledger-prescribe` and `ledger-predict` for remixes; `ledger-recipes` files every recipe as a post, `ledger-posted` ties it to its link, `ledger-formulas` counts hits by template, series or hook type on the combined `viral` score (`library/ledger/`, not committed); read `docs/hook-ledger.md`
- `src/stylebrain/trials.py`: Instagram Trial Reels: every finished reel made into five versions (control plus one change each: hook text, opening, length, pace, audio or caption), labelled, scheduled, scored and learned from (`trial-*`; `library/trials/`, not committed); read `.claude/skills/trial-reels/SKILL.md` and `docs/trial-reels.md`
- `src/stylebrain/publish.py`: the one-button poster: a prepared reel to Instagram, TikTok, YouTube Shorts and Facebook Reels through their official APIs, only when Michael asks (`publish`, `connect`, `publish-shortcut`; sign-ins in `library/accounts/`, not committed; setup in `docs/publishing-setup.md`)
- `src/stylebrain/footage.py`: his own footage: the Google Drive inbox (`My Drive/Style Brain/Inbox`) and camera cards pulled into the footage library (PC, later the SSD), one folder per shoot day and device, every copy checked; finals back to Drive for the phone. Read `docs/footage.md` before touching his footage
- `src/stylebrain/placement.py`: where text goes on a vertical video: the apps' covered areas (Reels, TikTok, Shorts), the measured slots (hook, tracker, callout, pop-up, caption, text box), the guide picture and the check `build` and `export` run on overlays (`placement`, `placement-guide`, `placement-check`)
- `src/stylebrain/bodypose.py`: body joints in every frame (MediaPipe, local, `people` extra), the one person followed, saved in `.stylebrain/pose/`
- `src/stylebrain/lifts.py`: a lift read from the body: squat, bench, conventional or sumo deadlift, each rep's phases, and the idle time (walkout, setup, rests) to trim (`reps --method pose`; results in `data/pose-research/RESULTS.md`)
- `src/stylebrain/posing.py`: bodybuilding poses held in a clip (`poses`: mandatories, vacuum, classic, relaxed turns), from the model in `src/stylebrain/data/pose_model.json`; 66% right on unseen channels (double biceps and abs and thigh reliable, vacuum and relaxed side not); trust only `sure` poses
- `src/stylebrain/reps.py`: where each rep of a lift starts and ends in a clip, found by a local script (`reps`), the check that no cut lands inside a rep (`rep-check`, also run by `build` and `export`), and dead air after a lift listed and trimmed (`rep-trim`)
- `src/stylebrain/cutflow.py`: cut on action: how much the picture moves either side of each cut, the cuts made on a still moment, and which way the picture travels across each cut (`cut-motion`); frame match cuts found across two clips (`match-find`)
- `src/stylebrain/bake.py`: ffmpeg zooms and speed changes, a slow cinematic push-in or pull-out (`slow-push`), the ghost pose stack (`ghost-stack`), the rolling-shutter wobble on a hit (`rolling-shutter`), his colours flipped negative with the room left alone (`invert`), anamorphic lens streaks from the lights (`anamorphic`), a rack focus from the room onto him (`rack-focus`), the dolly zoom, the room swelling behind him (`dolly-zoom`), a still turned into a 2.5D camera move (`parallax`), a backlit silhouette with a rim light (`silhouette`), the slow drift of a handheld camera (`camera-float`), a tilt-shift miniature (`tilt-shift`) and a cut-out copy of him lifting off the frame (`pop-out`)
- `src/stylebrain/speed.py`: slow motion and speed ramps on part of the timeline (`speed`), baked as new clips
- `src/stylebrain/transitions.py`: transitions over a cut baked as new clips (`transition`: whip, zoom, spin, stretch, ripple, flip, glitch, displace, particles, pixel, `maskflash`, `slice` band slice, `burn` film burn, `invertglitch` inverted glitch, `blastoff` villain blast-off) and blackout cut points (`cover-find`)
- `src/stylebrain/maskglitch.py`: the mask glitch over a cut (`mask-glitch`): the next shot's subject, cut out by a person matte or GrabCut, blinks over the last frames before it
- `src/stylebrain/ps2.py`, `ps2_engine.js`: true stories retold as PS2-style low-poly cutscenes (`ps2-story`, `ps2-stills`; scenes in `library/ps2/`), made with our own WebGL engine, free and offline; read `docs/ps2-stories.md` (the format, and cutting to real footage at the end); a scene with `"look": "pocket"` is drawn in the 3DS-era handheld 3D look (smooth big-headed models, two-tone light, 128 px textures painted in code), and the same doc holds what the reference accounts do (pace, pauses, payoff, sound) to write stories against
- `src/stylebrain/overworld.py`, `overworld_engine.js`: stories told as a DS-era monster-RPG overworld (a scene with `"engine": "overworld"` through the same `ps2-story`, `ps2-stills` commands): top-down tile maps, small four-direction people with hats drawn into the sprite, emote bubbles, a typing dialogue box, area signs, pop-ups; our own pixel art, never the franchise's name; read the overworld section of `docs/ps2-stories.md`
- `src/stylebrain/knowledge.py`: the knowledge base (`library/knowledge/directives.json`): his rules as data, the brief for a job (`know`), the word check (`know-check`), the proof that code holds each rule (`know-verify`), and `know-add`
- `src/stylebrain/intent.py`: intent lenses and tiers (`library/knowledge/intents.json`): the rubric score re-read for reach, follows, consistency, coaching or community, a tier S to D, results weighed by intent, and his verdicts (`intents`, `score --intent`, `verdict`)
- `src/stylebrain/record.py`: the video record (`library/records/`, not committed): one row per video joining its recipe, intent, measured features, cached judgements, score and tier, his verdict, posts and results at 24h, 72h and 7d (`record-add RECIPE`, `record-post`, `record-result`, `records`, `learn --records`). After every export run `record-add`; when he posts, `record-post`; `records --due` lists the readings owed
- `src/stylebrain/clipindex.py`: the footage index (`library/footage-index.json`, not committed): one row per clip (length, frame, talking, lift, reps, tags, which videos used it). Before picking footage run `footage-find` (`--lift --min-reps --speech --unused --vertical`); after a pull run `footage-index --shoot NAME`. `look-next` (in `record.py`) names the look for the next video so the last three differ; `plan-intents WEEK` shows a week's posts by intent
- `src/stylebrain/dashboard.py`: the dashboard (`stylebrain dashboard`): one local page that says what to work on next (Next up: film, edit, post, read, repost, with his stat sheet), the idea board (ideas he types go to the idea inbox, `idea-inbox --import`), work in progress, the calendar, stats (the apps' numbers with Size and Pull beside them; `stats-set` for follower counts), going viral and sounds (from the trend reports in `library/trends/`) and sprite styles, upload (one prepared reel to every platform through `publish.py`, only on his confirmed click; `library/dashboard/posted.json` stops a second send), Resolve (what is open and each edit's versions), notes to Claude (`notes`, `note-reply`), the effects library with what past videos used (`effect-previews` draws its pictures), the media library (`assets.py`) and research (when each stream last ran, what it says about each video); themed as the handheld monster-RPG menus with the real sprites, downloaded to `library/dashboard/sprites/` for his personal use and never committed; read live from the plan, the video records, the footage index and the ledger; `repost-done` rests a reposted reel; design in `docs/dashboard.md`
- `src/stylebrain/assets.py`: the media asset library (`library/assets/`, not committed): stills, B-roll, background videos and sounds filed once by kind and type with an index, the use log shared with songs and effects (which video used what, when and how), manifests for a finished video, and the bundle that carries the index between the Mac and the PC (`asset-add`, `asset-find`, `asset-use`, `asset-import`, `asset-videos`, `asset-check`, `asset-export`, `asset-merge`); read `docs/assets.md`
- `src/stylebrain/research.py`: the research log (`library/research/runs.json`, not committed): when the Instagram auto-scroller and each research stream last ran and what it found (`research-log`, `research-runs`); older runs are read from the trend reports, the round commits and the plan
- `src/stylebrain/cli.py`: the `stylebrain` command

## Development

Run `uv run pytest` after any code change. Tests must not need Resolve; use
`tests/fake_resolve.py`.

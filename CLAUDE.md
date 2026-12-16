# Style Brain: rules for Claude Code

This folder lets Michael talk through a video edit in DaVinci Resolve Studio.
The edit is kept as an edit list in `.stylebrain/`; Resolve timelines are built
from it. Read `.claude/skills/talk-edit/SKILL.md` before editing, and
`.claude/skills/animate/SKILL.md` before making any animation, and
`.claude/skills/copy-effect/SKILL.md` before recreating an effect from a link or
screenshots, and `.claude/skills/script/SKILL.md` before writing a script or hooks (then run `.claude/skills/humanizer/SKILL.md` over every script, caption or line he will say), and
`.claude/skills/long-form/SKILL.md` before planning, cutting or checking a long YouTube video. Other skills in `.claude/skills/` cover styles, colour, autopilot, reviews,
sound, music, reframing, export, house rules, the content calendar, social posts, cross-posting and trend scouting on the burner Instagram account (`docs/trend-scout.md`; `data/trend-scout/reels_scout.js` scrolls the Reels tab and logs each reel).
`docs/aesthetic-shots.md` covers flex, pose and physique moments (light, angle, grade, pacing).
`docs/cinematic-editing.md` covers cinematic military and sports edits (Blaze Kennedy study: titles, captions, transitions, pacing).
`docs/techniques/` is the how-to-edit knowledge base (cut timing against sound and voice, J and L cuts, sound effects on the frame, where text and pop-ups go on screen, speed ramps, cutting on action; grows each research round). Read the matching note before timing cuts, sounds or text.
`docs/template-plan.md` is the plan for templates (a proven formula saved with blanks), recipes (one video's filled-in variables, saved beside every output), the proof rule and the virality projection. Read it before building anything that mass-produces videos.
`docs/creature-photos-playbook.md` is the template for creature photos (every step and rule as a script would follow it; his grades in `data/creature-photos/grades.json`): read it before making one, and log each grade he gives.
`docs/looks.md` covers the two caption looks Michael chooses between (`house`, `cinematic`), text behind people, wide lift shots and muting a source's music.
`docs/assets.md` is the media asset library (stills, B-roll, background videos, trending sounds, songs): before downloading any photo, clip, background or sound run `uv run stylebrain asset-find WORDS`; file every download the same turn with `asset-add`; when a video is finished log what it used and how with `asset-use ID VIDEO --how "..."` (assets, songs and effects) or `asset-import MANIFEST.json`. A research run ends with `uv run stylebrain research-log STREAM "what it found"` so the dashboard shows when it last ran.

Do not read these whole to find something. Two commands print only what a job needs:

- `uv run stylebrain brief JOB` (`brief` alone lists the jobs: edit, lift, hook, script, animation, effect, grade,
  export, calendar, trials, crosspost, photo, creature, story, longform, autoclip, technique-research,
  growth-research, trend-scout, dashboard, templates, code): what to read, the first commands, his rules for that
  job and what is owed afterwards.
- `uv run stylebrain where KEYWORD`: which module, command, document or skill covers something. The full list of
  modules is `docs/layout.md`; add a line there with every new module.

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

## Hard stops (14 Dec 2026; read `docs/hard-stops.md` before any edit, render or code change)

- One edit at a time on his machine. Before Resolve or any render: `uv run stylebrain edit-lock take NAME --resolve
  "Resolve project"`. If it refuses, stop and say who holds it; never work around it. Switch Resolve's project only
  with `resolve-open`. Release when finished or parked.
- Never fill his memory ("You just blew up my computer"). Heavy commands run under `stylebrain run-capped -- CMD`;
  pools take their size from `stylebrain workers`, never the core count; stream frames, never hold them.
- His markers are never lost and never asked for twice: `markers --everywhere` reads every timeline, and
  `markers-saved` is the copy on disk. Never tell him they may not have saved.
- Nothing reaches him unreviewed: `stylebrain preshow FILE ...` must pass on the exact file (blips, sync, pauses,
  grade against the source, overlays, a second reviewer). Not checked is not a pass; say "checked" only with it.
- Code is never changed in the checkout a running edit uses. Music is his: add no song he did not name.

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

## Rules that go with a part of the editor

- Pick an effect, text entrance, caption style or transition from the arsenal (`uv run stylebrain arsenal`) before
  building anything by hand. New words on an existing effect are `--set text=...`, never a new entry;
  `uv run stylebrain arsenal-twins` must list nothing (`--merge` folds twins, keeping old ids).
- The house pixel look never shows the franchise's name or logo on screen. Story scenes in the overworld look use
  our own pixel art, never the franchise's name.
- His default look is `neon`, kept subtle, skin never tinted. `blaze`, `iron-gold`, `night-ops` and `chalk-steel`
  were rejected (oversaturated, "not aesthetic"). Never add a saturation boost. Read `docs/signature-look.md` and
  `docs/grading-pipeline.md` before grading.
- Set `recipe-set` before every export so the recipe is complete. After every export run `record-add`; when he
  posts, `record-post`; `records --due` lists the readings owed. `uv run stylebrain finish` does the recipe check,
  export, check, record and preview in one command.
- Before picking footage run `footage-find`; after a pull run `footage-index --shoot NAME`. Read `docs/footage.md`
  before touching his footage. `look-next` names the look for the next video so the last three differ.
- Nothing is ever posted without his confirmed click: the calendar, cross-post and dashboard never post, and
  `publish` runs only when Michael asks.
- Trust only `sure` poses from the pose reader (`poses`).
- Read `docs/hook-ledger.md` before the ledger, `docs/trial-reels.md` and the trial-reels skill before trials,
  the auto-clip skill before clipping a long recording, `docs/ps2-stories.md` before a story scene, and
  `docs/dashboard.md` before the dashboard.


## Development

Run `uv run pytest` after any code change. Tests must not need Resolve; use
`tests/fake_resolve.py`.

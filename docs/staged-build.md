# The staged build: a talking reel in Resolve, one stage at a time

Michael watches the edit happen in DaVinci Resolve and gives fixes as markers. So a talking reel is
never one long render: each stage is a new timeline he can open, with every layer on its own named
track. These commands do each stage. Rules they hold: `uv run stylebrain know --scope edit`
(`resolve-staged-timelines`, `j-cuts-on-talking-cuts`, `fixes-come-as-markers`,
`resolve-calls-time-limited`, `layer-files-per-version`).

Not yet run against his real Resolve. Everything here is tested against the stand-in in
`tests/fake_resolve.py`; the first real run should start with `resolve-health`.

## The commands, in order

| Step | Command | What he sees in Resolve |
| --- | --- | --- |
| 0 | `stylebrain resolve-health [--fix]` | nothing; says if Resolve is answering |
| 1 | `stylebrain stage-takes plan.json` | `NAME v1 stage 1 raw takes`: his lines in order, J-cuts, a marker on every line |
| fixes | `stylebrain stage-fixes` | his marker notes as a numbered list |
| 2 | backgrounds first: `stylebrain bg-pick GAMEPLAY .stylebrain/NAME/lines.json --write DIR --vertical` (one sharp, moving stretch per line), then `stylebrain stage-layer background FILE`, `stage-layer cutout FILE --line N`, then `stylebrain stage-build 2` | `NAME v1 stage 2 background and cut-out` |
| 3 | `stylebrain stage-layer captions FILE` (and panels, cards, graphics, transitions, sfx, music), then `stylebrain stage-build 3` | `NAME v1 stage 3 graphics and captions` |
| any time | `stylebrain stage-status` | versions, layer files and the timelines built |

Every build is a new timeline. Nothing of his is renamed, replaced or deleted.

## Stage 1: the raw takes

The usual route: `stylebrain takes CLIPS --picks FILE --new NAME` makes the cut from his picked
lines (it ends lines on silence and shortens long pauses, see `docs/talking-reel-tools.md`) and
writes each line's place to `.stylebrain/NAME/lines.json`. Then `stylebrain stage-takes` with no
plan builds that project in Resolve with a marker on every line.

`stage-takes plan.json` is the other route, for a plan written by hand or by another tool. It reads
the plan and makes the project, the cut and the timeline in one go:

```json
{"name": "height-boosters", "fps": 29.97,
 "lines": [
  {"text": "I gained two inches for my deadlift", "source": "C0128.MP4", "start": 12.30, "end": 15.85, "section": "hook"},
  {"text": "let me tell you why", "source": "C0128.MP4", "start": 31.02, "end": 32.40},
  {"text": "trust me", "source": "C0129.MP4", "start": 8.10, "end": 8.95, "join": true}
 ],
 "unmatched": ["a line with no clean take"]}
```

- Times are seconds in the source clip (`in` and `out` are read as well as `start` and `end`). A
  source without a folder is looked for beside the plan.
- J-cuts: the next line is heard 5 frames before the picture changes (`--jcut`), 3 frames when the
  piece carries on the same line (`"join": true`, `--jump`). Never more than the clip has before
  the line.
- Two pieces of the same clip under a second apart (`--merge`) play as one clip, not a jump cut.
- One marker per line at its first frame, the line's words as the note. Blue, or green where a
  `section` starts. They are ours (`stylebrain-line`), so `stage-fixes` and `markers` never read
  them back as his.
- Look-aways and bad joins found by `gaze` and `cut-check` (with `--words`, word timings by source)
  are printed and put on the timeline as yellow `check:` markers. When those tools are not
  installed the stage is still built and the output says the check did not run.
- `unmatched` lines are printed as "no clean take", so he hears about them.
- `--no-build` makes the cut without touching Resolve. After stage 1 the project is a normal
  Style Brain project: `cut`, `split-edit`, `undo` and the rest all work on it.

## Stages 2 and 3: layers on their own tracks

The track layout is the one from his playbook:

| Track | Name | `stage-layer` key | Stage |
| --- | --- | --- | --- |
| V1 | Background | `background` | 2 |
| V2 | Panels | `panels` | 3 |
| V3 | Transition behind Michael | `behind` | 3 |
| V4 | Michael cut out | `cutout` | 2 |
| V5 | Shade | `shade` | 2 |
| V6 | Photo cards | `cards` | 3 |
| V7 | Graphics | `graphics` | 3 |
| V8 | Captions | `captions` | 3 |
| V9 | Pixel transitions | `transitions` | 3 |
| A1 | Voice | (the cut's own sound, J-cuts included) | 1 |
| A2 | Sound effects | `sfx` | 3 |
| A3 | Music | `music` | 3 |

`stage-layer TRACK FILE` puts one rendered file on one track: `--at TIME` or `--line N` (the start
of that line, wherever the cut has moved it), `--from` and `--length` for part of a file, `--name`
to name it. A still needs `--length`. A cut-out is scanned for matte flicker when the matte scan is
installed. One layer per command, so each can be changed on its own.

`stage-build 2` shows stage 2 tracks only; `stage-build 3` shows everything. Until there is a
cut-out, the raw takes stand in on V4 and the track is named "Michael (raw takes)". A camera clip
with several sound channels can fill A1 to A4; sound effects and music then go on the next free
tracks and are still named.

After placing, every layer is read back from its track (start and length), and the build works out
by itself whether this Resolve counts a clip's end frame as inclusive, as `build` does.

## A folder per version

`stage-layer` copies the file into `.stylebrain/NAME/stages/v1/TRACK/` and makes the copy
read-only (a free clone on the Mac, so ProRes layers cost no disk). The timeline is built from
that copy, never from the render's own path. Once a timeline has been built from v1 at that stage,
changing or removing a layer starts v2. v2 points at v1's files for everything that did not change,
so only the changed layer is new. A layer file that is missing or changed in size stops the build
before Resolve is touched.

Why: on the height boosters reel the v1 timeline pointed at files a later render overwrote, so
opening v1 showed v3's layers.

## Health and time limits

Resolve's scripting calls block. On the height boosters reel one call hung for 20 minutes because
Resolve was on the Deliver page, and went through when he clicked off it. So:

- `resolve-health` asks Resolve from a child process and gives up after 8 seconds (`--timeout`):
  healthy, on the Deliver page, rendering, no project, unreachable, or no answer.
- `build`, `markers` and every stage command ask first. On the Deliver page they move Resolve to
  the Edit page and say so. During a render they refuse and change nothing.
- A stage build that takes longer than 120 seconds (`--work-timeout`) is stopped with a message,
  since a hung call cannot be interrupted any other way. The timeline may be half built; run the
  command again and a fresh one is made.

## His notes back as a fix list

`stage-fixes` reads the open timeline (or `--timeline NAME`): his timeline markers and the markers
he put on clips. Each note comes back numbered with its time, the line it sits on, the source clip
and second, and the part of the build it is about (the cut, background and cut-out, or graphics,
captions and sound; sorted by the words in the note, "not sorted" when it cannot tell). A marker
with a length is his exact range: use its in and out points as they are, with no automatic trim.
A marker with no words is listed as "ask him". The list is saved in
`.stylebrain/NAME/stages/fixes/` (`--json` for the same data).

Lines and source times are read against the version of the cut that timeline was built from, so
they stay right after the cut has moved on.

Unverified until the first real run: where a clip marker's frame is counted from (taken as the
start of the clip's source, falling back to the clip's own start and flagged "approximate"), and
whether `SetTrackName` exists on his version (if not, the report says so).

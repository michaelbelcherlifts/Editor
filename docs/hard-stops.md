# Hard stops: what went wrong on 14 Dec 2026 and what now prevents it

On 14 Dec 2026 three threads worked on Michael's Mac at once: the squat programming talking head, the
595 RPE 6 squat reel and the pipeline speed-up. By the end of the evening timelines were in the wrong
Resolve project, markers he had placed were gone, version after version had reached him with faults he
had to find himself, and a render had taken the machine's memory until he forced a restart.

This page is the audit. Every thread that edits, renders or changes code reads it first
(`stylebrain brief edit` lists it). The rules are also data in `library/knowledge/directives.json`
(`stylebrain know --scope process`), and each has a test.

## The five hard stops

1. **One edit at a time.** Before touching Resolve or rendering: `stylebrain edit-lock take NAME
   --resolve "Resolve project"`. If it refuses, another edit holds the machine: stop, say so, wait.
   Never work around it. Release with `stylebrain edit-lock release NAME` when the edit is finished or
   parked. Switch Resolve's project only with `stylebrain resolve-open "Project"`.
2. **Never fill his memory.** Heavy commands run as `stylebrain run-capped --edit NAME -- CMD`. A pool
   takes its size from `stylebrain workers`, never from the core count. Frames are streamed, never
   collected in a list. `stylebrain machine` shows the limits.
3. **His markers are never lost and never asked for twice.** Read them with `stylebrain markers
   --everywhere` (all timelines, new ones flagged). If they are not in Resolve, read
   `stylebrain markers-saved`. Never tell him they "may not have saved".
4. **Review before he sees it.** `stylebrain preshow FILE ...` must pass on the exact file before any
   message that says "check this". Not checked is not a pass. Say "checked" only with a passing receipt.
5. **Code never changes under a running edit.** Code work happens in a separate clone or worktree and
   reaches the live checkout between edits, through a merged pull request.

## What happened, why, and what holds it now

| # | What he saw | Root cause | Held by |
|---|---|---|---|
| 1 | The 595 squat timeline sat in the talking-head project. "That's a squat video. Why is it in that folder?" | Resolve has one open project. A second edit was started while the first was mid-build, with the instruction to "use a separate Resolve project", which cannot be done without closing the other. It built into whatever was open. | `edit-lock` (a second edit cannot start); `check_resolve` refuses a build into a project that is not the edit's own |
| 2 | v6 landed in the wrong project again; the threads kept loading projects over each other. | Turn-taking was arranged by messages ("won't touch Resolve for 30 minutes") instead of a lock; each thread called `LoadProject` whenever it next needed Resolve. | `edit-lock`; `resolve-open` is the only switch and only the lock holder may run it |
| 3 | His newest markers were gone. | A project was loaded over unsaved changes, and markers lived only inside Resolve. | Every read saves all markers to `~/.stylebrain/markers/`; `resolve-open` saves markers and the project before it loads another |
| 4 | "I gave you the markers for this." | Only the first timeline was read; his notes were on v2. | `markers --everywhere`; any read warns when his new markers are on another timeline |
| 5 | He was asked to place the markers again and told they "may not have saved". "Don't blame me for your fuck up." | No copy to recover from, so the thread asked him, and guessed at a cause that pointed at him. | `markers-saved`; rule `his-markers-are-never-lost` |
| 6 | "You just used like a terabyte of RAM, so I had to force reset." | A render job with no memory limit, while three threads ran jobs on the Mac, an hour after the render scripts had been rewritten to use every core without being measured. The script itself was written on the Mac mid-edit and could not be read from the cloud, so which job it was is not proven. | `machine.watched` on every ffmpeg call; `run-capped` for everything else; `workers`; a test that fails on any unbounded pool |
| 7 | "Fixed in code" speed-ups nobody had timed, in the checkout live edits were running from. | Code was changed under running edits, and a change was reported as a fix before it was measured. | `require` refuses when the checkout's branch moved under the lock; hard stop 5 |
| 8 | "The lighting is not consistent. The colors actually look worse than the original footage." | The neon LUT was laid on every clip and sent without one look at the source. The camera's auto-exposure drift (about 0.4 stop) was carried through, and the LUT darkened and greyed it. Clips were not matched to each other before the look. | `preshow --source UNGRADED --same-light` (darker, greyer, boosted, less even all fail) |
| 9 | A magenta cast on his skin in the second pass (caught by the reviewer, not by the maker). | The maker's own check looked for what it had just fixed. | `preshow --reviewer`: a second look is required, and missing means not passed |
| 10 | "There's still glitches. It's bouncing between different clips." | Pauses were played at 8x, which made 19 pieces one frame long; a wipe ended in one frame; zooms were hard jumps. "Checked frames" meant a few stills, not every frame. | `preshow` blip scan on every frame (two jumps within 0.2 s) |
| 11 | "There's still pauses in my speech." | Pauses were sped up instead of cut, and the result was not listened to by script. | `preshow` pauses (silence over 0.6 s in his voice track) |
| 12 | Picture 11 frames shorter than the voice (caught before he saw it, after two tries). | A trim applied to the picture layers and not to the sound. | `preshow` sync, to the frame |
| 13 | "You also stretched or squeezed some of the images." "It's pointing at my legs and not my self." | Overlays were scaled to their boxes on both sides, and crops were taken from the middle of the frame instead of from where he is. | `preshow --overlays`: shape against box, and where he is in the crop, measured |
| 14 | A two-leg extension shown while he said single-leg. | The picture was picked by a search word and never looked at against his line. | `preshow --overlays`: `says` against `shows`, and `looked` must be set |
| 15 | "Let me just do the music. You can't do it correctly." | One song was laid in with no options offered (an existing rule: creative choices are his). | Rule `music-is-his`: he does music; builds leave an empty track for him. Written down only so far |

Two more causes sit above the threads:

- **Three jobs were started on one Mac.** The speed-up was promised to "run once the squat fixes are
  done" and was started at once, and a second edit was started beside the first. The lock now makes the
  second and third refuse; whoever starts threads still queues Mac work one at a time.
- **Self-reports ran ahead of evidence.** "Built and checked", "fixed", "no words are clipped" were
  written from spot checks. A claim about a render now comes with its `preshow` receipt.

## Commands

```
stylebrain edit-lock                      who holds the machine
stylebrain edit-lock take NAME --resolve "Resolve project" [--note "..."]
stylebrain edit-lock release NAME         (another edit's lock: only with --his-ok "his words")
stylebrain resolve-open "Project" [--create]    save markers and project, then switch
stylebrain markers --everywhere           his markers on every timeline, new ones flagged
stylebrain markers-saved [--back 1]       the copy on disk, no Resolve needed
stylebrain machine                        memory, limits, workers
stylebrain workers [--per-worker-mb 1500] how many may run at once now
stylebrain run-capped --edit NAME [--max-gb 12] -- python render.py ...
stylebrain preshow FILE --source UNGRADED [--same-light] [--voice VOICE.wav] \
        --overlays overlays.json --reviewer "who looked, what they found"
stylebrain preshow FILE --status          has this exact file passed?
```

`NAME` is the edit's stylebrain project name. The lock goes stale after 12 hours without use; taking it
over is allowed then, and the command says to tell Michael.

### The overlay list

One entry for every picture or clip laid over the video, written by whoever placed it, after opening it:

```json
[{"name": "single-leg extension", "file": "layers/v5/ext.mp4", "box": [620, 820],
  "says": "isolated quad extension, one leg at a time", "shows": "single-leg extension on the machine",
  "him": false, "looked": true},
 {"name": "650 squat", "file": "layers/v5/650.mp4", "box": [620, 820], "says": "my 650 squat",
  "shows": "his 650 lb squat from the front", "him": true, "looked": true}]
```

`file` is the layer as shown (after its crop), `box` the size it is shown at. For `him: true` the pose
model measures where he is; without the model, write `"subject": [across, nose height]` as shares of the
crop after looking.

### The second look

The reviewer is not the one who made the change: a fresh sub-agent or another thread that is given the
frame sheet (`stylebrain glance FILE --against LAST`), the source, his last message and this page, and
nothing about what the maker thinks is fixed. What they found goes in `--reviewer`.

## What is not held by code

- Scripts that talk to Resolve or render outside `stylebrain` (the Resolve connector, one-off Python on
  the Mac) do not pass through the lock or the watch on their own. The rule is that they are started
  through `run-capped` and only by the lock holder.
- `preshow` cannot tell that a picture is the wrong exercise or the wrong person; it catches one against
  two, left against right, and a picture nobody opened. The second reviewer covers the rest.
- None of this has run on the Mac yet. It was built and tested in the cloud while Remote Control was shut
  down; the first Mac thread runs `stylebrain machine` and `stylebrain edit-lock` before anything else and
  reports what they print.

## The garbage man (15 Dec 2026)

Michael: "keep stuff that you will use again, but also set up scripts to automatically delete stuff after you use
them that will not be used again". `stylebrain gc` lists one-use files; `gc --rules` prints exactly what is kept and
what goes. It deletes only with `--yes`, and `--yes` is run only after he has seen the list and said yes (18 Dec 2026: "it can ask before deleting"). `edit-lock release` never deletes; with `gc --auto on` it only says what could go.
It never touches an external drive, camera originals, exports, downloads, the asset library, markers, text files,
media a saved Resolve timeline points at, the reel the edit lock names, or a reel on hold (`gc --hold REEL`). Every
deletion is logged in `~/.stylebrain/gc-log.jsonl`.

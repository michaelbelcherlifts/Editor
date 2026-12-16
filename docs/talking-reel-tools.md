# Talking-reel tools: the hand work of a talking reel as commands

Michael, 7 Dec 2026: "audit everything that we've developed and try and make coding scripts to automate
processes ... So that way we use less tokens and we can just use that script/tool. For example ... it
couldn't tell that I was looking away."

The height boosters reel (6 to 7 Dec) took six versions. Most of the rounds were work a script can do:
reading transcripts to choose takes, re-transcribing a cut to hear its mistakes, looking for flicker,
lining his head up. These commands do that work. All are free, local and need no model beyond the
speech tool and MediaPipe (`uv sync --extra people`).

## The order to run them

1. `stylebrain transcript-doc C0128.MP4 C0129.MP4 C0130.MP4 --out transcripts.txt`
   The word-for-word document he reads: a line per breath, retakes and stumbles included.
2. `stylebrain takes CLIPS... --script script.txt --out plan.json`
   A first pick list made the way he made his: footage order, the last clean take of each idea, false
   starts, set-up talk and any take he said "nope" to left out, ad-libs kept. Every line left out is
   listed with the reason. It is a draft for him to edit, in the same format as the document.
3. He edits the list (or pastes his own). `stylebrain takes CLIPS... --picks picks.txt --new NAME`
   finds each of his lines in the footage (the take near its stamp, else the last take), drops restarts
   and doubled words inside them, and starts a project: lines end 0.2 s after the last word and on real
   silence, only pauses over 0.5 s are shortened (to 0.33 s), the voice leads the picture by 5 frames on
   each cut. It writes `.stylebrain/NAME/lines.json` (where each line starts, for markers and captions)
   and runs the cut check.
4. `stylebrain cut-check` : repeat, stutter, scrap, clipped, noise, tight, dead, each with its time.
   `--transcript words.json` checks a transcript of a finished file instead.
5. `stylebrain gaze CLIP [--transcript words.json] [--sheet sheet.jpg]` : when he looks at the camera
   and when he looks away; with a transcript, line by line, with when his eyes leave after the last word.
   `stylebrain gaze-check` lists the look-aways in each piece of the edit; `gaze-trim` cuts them off piece
   starts and ends, never into a word.
6. `stylebrain head-check` : how far his head moves across each cut. `head-match` sets each piece's
   framing so it stays the same size in the same place.
7. `stylebrain matte-scan cutout.mov --edit-cuts` : drop-outs, flicker and jumps in a cut-out, as frame
   ranges.

`stage-takes` and the other stage commands (docs/staged-build.md) put the result into Resolve.

## How the gaze reading works, and how far to trust it

MediaPipe's Face Landmarker gives head turn, eye turn, blinks and where the face sits. Head turn plus eye
turn is where he looks. "At the camera" is measured against where he looks most while talking, not
against zero, because nobody looks down the exact axis of the lens. More than 13 degrees off for a quarter
of a second is a look-away; one frame counts when it is far off (in a finished cut that is the tail of a
take). Up and down counts half, because the eyelids make that reading noisy.

Checked on the height boosters previews in project files: v3 held four look-aways at take ends (confirmed
by eye on the frame sheet) and the final he approved held none. Not yet checked: his raw clips on the Mac,
sunglasses, a second face in frame (the first face found is read).

## What was audited, ranked by tokens saved per video

| # | Hand work seen | Now | Where |
|---|---|---|---|
| 1 | Reading three transcripts to choose takes, twice wrong | `takes`, `takes --picks` | here |
| 2 | Re-transcribing each cut and reading it for repeats and glitches | `cut-check` | here |
| 3 | Not seeing look-aways at take ends | `gaze`, `gaze-check`, `gaze-trim` | here |
| 4 | Writing the transcript document by hand | `transcript-doc` | here |
| 5 | His head jumping between takes | `head-check`, `head-match` | here |
| 6 | Looking for flicker in the cut-out | `matte-scan` | here |
| 7 | Building each stage in Resolve by hand, a hung call, layer files overwritten | `stage-*`, `resolve-health` | docs/staged-build.md |
| 8 | Every thread loading the whole of CLAUDE.md and redoing the after-export chores | `where`, `brief`, `finish` | thread "Cut what every thread reads and repeats" |
| 9 | Research rounds measured step by step in a long session | one batch script and a digest per round | the research threads |

Not built yet, in order of worth: a background finder that fills the cut-out's background track from the
asset library (the dashboard thread owns that library); captions and name pop-ups placed from
`lines.json` without a render per try; picking the take by eye contact and delivery as well as words
(the gaze reading per line is there, the ranking is not).

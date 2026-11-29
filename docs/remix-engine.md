# The remix engine

One command that takes a finished video (or a raw shoot) and makes several re-edits of it, each a different
angle, scored before anything is rendered, so only the best few that are truly different reach Michael.
Plan and audit (29 Nov 2026): https://claude.ai/artifact/A27Z9P2nqDeVJPFrjm8Quu. Michael's terms: it runs on
the Mac, it does most of the work before he sees anything, he reviews only the scored picks, and nothing
posts without his click.

Stages: 1 video map, 2 plan, 3 generate, 4 place, 5 score, 6 pick, 7 render and check, 8 learn.

## Stage 1: the video map (`stylebrain video-map VIDEO --words WORDS.json`)

Reads a video into `.stylebrain/maps/NAME.json` (or `--out`). Nothing is changed. Fields:

| field | what |
| --- | --- |
| `video`, `width`, `height`, `fps`, `duration` | the file |
| `shots[]` | `start`, `end` (scene cuts), `colours` (main colours, `hex` and `share`), `faces[]` (boxes), `person` (box), `lift` (`reps[]`, `unsure`, `likely`) |
| `title[]` | the old burned-in title, one entry per stretch it shows: `text`, `start`, `end`, `box` grown to its plate (pill, tag, emoji) plus 2% |
| `caption_band` | where his burned-in word captions sit: `top`, `bottom`, `left`, `right`, `words` (how many were seen); captions are words that are said while they show |
| `insets[]` | pictures laid over the shot: `start`, `end`, `box` |
| `labels[]` | other text held on screen (a meme's words, a card, text in the room): `text`, `start`, `end`, `box` |
| `lines[]` | his spoken lines: `start`, `end`, `text`, `hook_types` (story.classify_hook) |

Boxes are [left, top, right, bottom] as shares of the frame; times are seconds in the video.

How it reads them: the Mac's own text reader (Apple Vision, through `ocrmac`, the `ocr` extra) five times a
second; words tracked across frames, joined into lines and blocks; the title is the longest-held block in
the top 40% outside the caption band, then grown out to its plate. Insets are solid rectangles of the
frame that change in one step with a hard seam round them; one that arrived on a cut is caught as it leaves.
Faces and the person's box come from MediaPipe; reps from the rep finder.

Measured on the five repost reels (29 Nov 2026), against what was found by hand:

- Old titles: 5 of 5, every stretch, start and end within 0.1 s. The cover box hides the whole title on 4;
  on the block reel it leaves about 2% of the pill's top-left edge.
- Caption bands: 5 of 5, within 1% of the frame.
- Insets: 7 of 10. Missed: two on the bench reel and one on the block reel, which arrive on a cut and leave
  on a cut (or with the title), so no single step shows them.
- Lifts: the rep finder reads a talking head's nods as reps, so `lift.likely` needs sure reps and no big
  face; on these five reels it marks none (the 405 is one partial rep; the RDL shot has his face cut-out).
  Not reliable yet.
- Time: 45 to 90 seconds a reel on this Mac.

Gaps carried to stage 4 (placement): the solver treats every face, inset, title stretch, caption band and
label as off limits, and checks the rendered frames, so a missed inset is caught after render.

---
name: export
description: Use when Michael wants a file to post or to watch on his phone, or wants a finished render checked, such as "export this", "render it for Instagram", "give me the file", "is this ready to post" or "check my export".
---

# Exporting a cut and checking it

There are two ways to a finished file. Ask which he wants if it is not clear.

- **Straight from the edit list** (no Resolve needed):
  `uv run stylebrain export` writes `exports/PROJECT-vN.mp4` at 1080x1920 with
  the look baked in, sounds mixed under the voice and loudness set to -14 LUFS,
  then checks it. Use this for a quick watch on a phone, or when the cut needs
  no hand polish.
- **From Resolve**, after he has polished the timeline by hand. He renders it
  in Resolve; then run `uv run stylebrain export-check FILE --seconds LENGTH`.

Wide footage: `--fit fill` (the default) crops to cover the vertical frame from
the centre. `--fit fit` keeps the whole picture with bars. Say which was used.

## One command

`uv run stylebrain finish` does the whole routine in order and stops at the first step that fails: it checks the
recipe is complete (intent, hook line, hook type, look), exports, checks the file and his rules, writes the video's
record and puts a preview under 20 MB in the project files. `--file FILE` does the same for a file he rendered in
Resolve. Steps 1 to 4 below are still yours: the command cannot look at the frame sheet.

## After every export

1. Relay the check. Problems (wrong frame size, wrong length, too quiet or too
   loud, peaks, black frames, opening on black, no sound) mean it is not ready;
   say so plainly. Notes are for him to judge.
2. Open the frame sheet (`exports/NAME.frames.jpg`) and look at it. Say what
   you see: captions cut off, a graphic off-centre, his head cropped, a frame
   that looks wrong. Numbers do not catch these.
3. Give the path and the length in one line. Never post or upload the file.
4. A finished reel gets its five trial versions next (`.claude/skills/trial-reels/SKILL.md`).

The straight export does not include anything he changed by hand in Resolve.
If he has polished the timeline there, say that before exporting this way.

## The recipe

Every export writes `NAME.recipe.json` beside the file: the footage, cuts, song, effects and the commands
that made the video, so it can be rebuilt or remixed by script (`docs/template-plan.md`). Before exporting,
say what the edit list cannot know:

`uv run stylebrain recipe-set --goal follows --hook-line "THIS ONE CUE" --hook-type how-to --hook-clip h-bench-405 --look clean-teaching --hypothesis "the number on frame 1 stops the scroll"`

A remix names its `--parent` (the recipe id it came from) and the recipe then lists what changed.
`uv run stylebrain recipe-run FILE NEWNAME --swap /old/clip.mp4=/new/clip.mp4` rebuilds a recipe as a new project.
After exporting, `uv run stylebrain ledger-recipes` files the recipes in the hook ledger, and once Michael has posted one,
`uv run stylebrain ledger-posted RECIPE_ID LINK` ties it to the post so its results are counted.

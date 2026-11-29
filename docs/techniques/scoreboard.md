# The scoreboard: which edit habits go with reach

Round 19. This puts every attribute the creator study measures side by side:
232 Shorts from 11 creators, with each Short's reach ranked against the same
creator's other Shorts. It sums up rounds 7 to 17 in one place. To rerun it:
`uv run --with numpy --with scipy python data/creator-study/scripts/scoreboard.py`.

## Read it with care

There are 55 attributes, so about 3 of them would show p < 0.05 by chance
alone. Ten do, so there is real signal. But only one survives a strict
correction for testing 55 things (Bonferroni, p < 0.0009): **text on frame 1**
(p 0.00088). The rest are hints that hang together:

- **Pacing:** more cuts from 3 to 10 s, shorter shots, more cuts per minute,
  more cuts in the first 3 s, and more movement. These are one idea seen
  several ways: a Short that keeps changing (rounds 8 and 9).
- **Text:** on frame 1, and lower on screen (rounds 16 and 17).
- **Loop gap:** only because of movement (round 15).
- **Length:** shorter is slightly better (rho -0.13, p 0.055).

Treat everything with p above about 0.1 as no evidence either way. That
covers:

- caption pace
- how much of the Short has text
- zooms
- brightness and contrast
- colour (round 7)
- speech share
- letterboxing
- most hook-word and title flags

## The table

rho is the within-creator rank correlation with reach.

| attribute | rho | p | n |
|---|---|---|---|
| `text_on_frame_1` | +0.22 | 0.001 | 232 |
| `cuts_3_10s` | +0.19 | 0.003 | 232 |
| `text_position` (0 top, 1 bottom) | +0.20 | 0.004 | 217 |
| `motion` | +0.18 | 0.007 | 232 |
| `mean_shot` | -0.17 | 0.010 | 232 |
| `longest_shot` | -0.16 | 0.012 | 232 |
| `median_shot` | -0.16 | 0.013 | 232 |
| `loop_gap` | +0.16 | 0.013 | 232 |
| `cuts_per_minute` | +0.15 | 0.019 | 232 |
| `cuts_in_first_3s` | +0.14 | 0.035 | 232 |
| `seconds` | -0.13 | 0.055 | 232 |
| `hook_you` | -0.12 | 0.062 | 232 |
| `warmth` | +0.11 | 0.109 | 232 |
| `hook_question` | +0.11 | 0.109 | 232 |
| `text_changes_per_10s` | +0.10 | 0.121 | 232 |
| `first_cut_at` | -0.10 | 0.124 | 232 |
| `hook_warning` | +0.10 | 0.130 | 232 |
| `brightness_change_after_3s` | +0.09 | 0.186 | 232 |
| `saturation` | +0.07 | 0.317 | 232 |
| `contrast` | -0.07 | 0.317 | 232 |
| `text_share` | +0.06 | 0.363 | 232 |
| `hook_number` | +0.06 | 0.375 | 232 |
| `caption_lines_per_minute` | +0.07 | 0.467 | 106 |
| `brightness` | +0.04 | 0.496 | 232 |
| `first_word_at` | -0.04 | 0.583 | 197 |
| `shot_cv` (how uneven shot lengths are) | +0.03 | 0.627 | 232 |
| `text_top_share` | -0.01 | 0.825 | 232 |
| `music_tags` | -0.01 | 0.868 | 197 |
| `letterbox_share` | -0.01 | 0.879 | 232 |
| `zoom_events_per_minute` | -0.01 | 0.920 | 232 |
| `speech_share` | -0.00 | 0.959 | 232 |

The script prints all 55. The ones left out above are colour channels, title
flags and other hook-word flags, all with p above 0.18.

## What it means for the editor

- **The checks that rest on evidence:**
  - `hook-check`: text on frame 1, the first change, and a short silence
    before the first word as a note.
  - `review`: pace shape, quiet stretches, and a cut rate that slows toward
    the end.
  - `placement`: `hook_low`.
- **Things not to push on Michael as rules:** caption speed, zooms and
  punch-ins, colour, and a matching last frame. These are his creative
  choices, and the data doesn't favour either side.
- **What the study can't see:** the story, the hook's full words, the sound,
  and anything about him. The first model fit (project memory) still stands:
  edit attributes explain little of reach within a creator. Story and hook
  come first.

## The house look

Nothing here favours the pixel look or rules it out. Its frame-1 text box
counts as text on frame 1, and its battle transitions count as a change.
What carries the reel is still the line in the box.

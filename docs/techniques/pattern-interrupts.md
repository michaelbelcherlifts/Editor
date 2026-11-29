# Pattern interrupts: how often something changes on screen

The common advice says "change something every 2 to 3 seconds". This note checks it.

## Measured (round 9, 29 Nov 2026)

These numbers come from the creator study's per-second timelines: 229 Shorts from 12
creators. A "change" is any second with a cut, a zoom starting, or the on-screen text
changing (2 or more text changes in that second). One second is the finest step the
timelines have.

| measure | median | middle half of clips |
|---|---|---|
| gap between one change and the next | 1 s (p75 2 s, p90 5 s) | |
| a clip's typical gap | 2 s | 1 to 4 s |
| seconds that hold a change | 35% | 17 to 59% |
| longest stretch with nothing new | 8 s | 5 to 14 s |
| gap between cuts alone | 3 s (p90 10 s) | |

By creator, the share of seconds with a change runs from 17% (Japes, Young Dalt) to
63 to 69% (Chris Bumstead, Noah Anderson). The longest quiet stretch runs from 4.5 s
(Chris Bumstead) to 14 s (Young Dalt).

- **"Every 2 to 3 seconds" holds, counting every kind of change.** Cuts alone come
  about every 3 s. Captions and zooms fill the gaps between them.
- **Most Shorts have one longer hold, of 5 to 14 s.** It is usually the story's middle
  (round 8 put the longest cut-free stretch about 38% in). Captions or a zoom usually
  keep the picture alive during it.
- **No fixed number goes with reach.** Within each creator (106 clips with views), the
  longest quiet stretch, the typical gap and the share of busy seconds have
  |rho| 0.06 to 0.12, all with p above 0.2. The sign leans the expected way: more change
  and shorter holds go with slightly more reach. But the number that does go with
  reach is cut pace and its shape (round 8), not interrupts counted on their own.

## What the editor does

Before this round, `review` flagged every long shot, even one with captions running
over it or graphics popping on it. New: it counts graphics appearing and running
captions as changes (`review.profile_of_edit` records `changes` and `busy`). It only
flags a long shot when the stretch with nothing new on screen is itself too long.
The suggestion says how long that quiet stretch is.

## In the house pixel RPG look

Pixel pop-ups, emotes and HP-bar ticks are cheap pattern interrupts. Use them to carry
a long held shot, such as a set or a walk-and-talk, instead of cutting a lift. Space
them about 2 s apart, put them in the pop-up slot (34 to 62% down, see placement.md),
and give each one a sound on its frame (sound-and-cut-timing.md).

## Next to measure

- Sub-second timing of interrupts on a few Shorts, with the browser-pane scripts.
- Whether captions alone are enough to hold a talking shot, or whether creators still
  punch in. Measure this on Noah Anderson's talking Shorts.

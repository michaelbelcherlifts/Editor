# Lift reader and pose recognizer: measured results

Everything here was measured on public YouTube clips downloaded with `collect.py` on Michael's PC. The
videos never left the PC; only the body-joint numbers (`export_tracks.py`) and hand labels did. Labels were
written by looking at one-frame-a-second contact sheets, so rep counts in edited clips are approximate.

## Lift reader (`stylebrain reps --method pose`, `lifts.py`), 2026-11-29

Two hand-labelled sets of the 96 lift clips (12 per searched lift each):

- `lift-truth/tuning.json`: 48 clips the reader was tuned on (37 show one lifter doing a set).
- `lift-truth/held-out.json`: 39 other clips, labelled before the reader was run on them (34 show one
  lifter). This is the honest number.

| | tuning set (37) | held-out set (34) |
|---|---|---|
| lift named right | 24 (24 of 28 where it named one) | 18 (18 of 31 where it named one) |
| lift right and rep count exact | 8 | 7 |
| lift right and rep count within one | 18 | 12 |
| clips that are not one set (montages, talks, no barbell) given no reps or marked unsure | 10 of 11 | 4 of 5 |

What that means: on internet footage the body model reads the lift about 6 times in 10 and the rep count
within one about 1 time in 3. Most of these clips are edited (cuts, title cards, replays), filmed at meets
with spotters and loaders in the way, or have plates hiding the lifter; 27 of 34 held-out clips were marked
UNSURE. The commonest misses:

- the pose model loses the lifter behind plates, the rack or spotters, so reps go missing;
- a sumo pull filmed side-on looks conventional (the reader then says it cannot tell);
- benches filmed from the head end or from above do not look like lying down.

It is not yet good enough to cut on without the check sheet. That is why `reps` (auto) reads the bar's
movement as well whenever the body is unsure or the lift is a bench (the bar method was right on Michael's
own side-on bench sets), and why `rep-check`, `build` and `export` keep flagging cuts inside reps marked
unsure as "check by eye". The next real test is his own raw sets (one lifter, no edits), which these public
clips mostly are not.

To re-run: `lift_eval.py predict TRACKS pred.json` then `lift_eval.py score pred.json lift-truth/held-out.json`.

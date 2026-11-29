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

## Bodybuilding poses (`stylebrain poses`)

Trained on 1,484 hand-labelled frames from 78 public posing videos (stage routines, guest posing, posing
practice, coaching, and some videos with no posing at all, which teach it what is not a pose). Measured by
leaving out whole channels (5 folds), so every number is for people and cameras the model never saw.

| | right |
|---|---|
| all frames | 66.0% of 1,484 |
| frames that hold a named pose | 59.6% of 877 |
| not posing ("other") | 75% of 607 |

| pose | right | | pose | right |
|---|---|---|---|---|
| front double biceps | 80/92 (87%) | | side chest | 46/91 (51%) |
| back double biceps | 59/70 (84%) | | side triceps | 23/48 (48%) |
| abs and thigh | 45/61 (74%) | | most muscular | 13/44 (30%) |
| relaxed front | 121/184 (66%) | | classic favourite | 6/22 (27%) |
| relaxed back | 35/54 (65%) | | single biceps | 2/11 (18%) |
| front lat spread | 60/96 (62%) | | vacuum | 2/23 (9%) |
| rear lat spread | 29/47 (62%) | | relaxed side | 2/34 (6%) |

The model is a forest of 60 decision trees (1.5 MB, runs on numpy). With the first 31 videos (630 frames)
a small neural network scored 57%; with all 78 the network scored 61% and the forest 66 to 68% (100 trees
scored 68% but the file was 4 MB). Tried and rejected: training also on the frames after a judge calls a pose
in the captions (worse: the athlete is often still moving, or it is commentary).

The double biceps poses and abs and thigh are reliable. The rest are not yet. The commonest mistakes are side
chest, side triceps and relaxed side read as not posing (from the side, the joints of a held pose look much
like standing), relaxed front vs not posing, vacuum read as abs and thigh (the arms are the same; only the
stomach differs, which joints cannot see), and front lat spread vs relaxed front. Vacuum, relaxed side,
single biceps and classic favourite need more examples, and vacuum probably needs the picture, not joints.
Until then, trust a pose name when it says "sure" above 0.8, and check the `--sheet` before cutting to it.

To re-run: `uv run --with scikit-learn python data/pose-research/train_poses.py TRACKS --labels
pose-truth/labels-part1.txt pose-truth/labels-part2.txt --requests label-requests-part1.json
label-requests-part2.json [--save]`.

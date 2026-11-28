# Cut on action

Does the picture move at the moment of a cut, and which way does the movement go?

## Measured (round 6, 28 Nov 2026)

`data/technique-research/cutmotion.js` (paste after `avsync.js` in a YouTube Short in
the browser pane) takes the picture change over the 3 frames before and the 3 after
each cut. It compares them with the video's median change between cuts, and with the
same windows at random moments (chance). "Still" means both sides are under 0.6x the
median. "On action" means both sides are over 1.5x.

| Short | views | cuts | on action | chance | still | chance | which way |
|---|---|---|---|---|---|---|---|
| Tren Twins, "When someone asks who's the stronger twin" (rTq4jw24fHo) | 2.1M | 16 | 31% | 15% | 6% | 18% | into motion: 9 of 16 cuts move more after the cut; median after 1.8x |
| Gym-humor squat Short "-20 aura" (IaWEJw3lryI) | — | 15 | 33% | 22% | 0% | 11% | even: 3 into, 3 out of |
| Vince Wilkinson, "Any questions?" (V44tXkMi3-Y), lifting to music | 262K | 13 | 15% | 23% | 0% | 17% | out of motion: 6 of 13 move less after, none more; median before 1.43x, after 0.97x |
| Russel Orhii, "ALL TIME SQUAT PR!" (P6Yla6ymPNM) | 36K | 0 | — | — | — | — | one unbroken take of the lift |

What holds across all three:

1. **Never cut on a still picture.** 1 of 44 cuts was still on both sides. At random
   moments it would be 11 to 18%. This was the clearest result of the round.
2. **Cutting on action is a style, not a rule.** The skit Shorts cut during movement
   about twice as often as chance. Vince's lifting montage does not.
3. **The direction tells the genre.** In the skit, cuts go into movement: the next
   shot starts on the action, such as a walk-in or a reaction. In Vince's montage,
   cuts come right after the peak of a movement: the bar locks out or the plate
   drops, then the cut lands on a calmer frame, on the beat (round 1). That matches
   the house rule that a lift piece ends at lockout.
4. **A max-effort lift is one take.** Russel's PR Short has no cut at all.

Caveats: three Shorts with cuts. Picture change also counts camera movement, and
very fast movement can be mistaken for a cut (Shorts 2's last three "cuts" sit at
4 to 7x the median on both sides). The numbers are a direction to follow, not a
standard.

## What the editor does

New: `uv run stylebrain cut-motion` reads 3 frames on each side of every cut on the
main track and labels each cut "still", "on action", "into motion", "out of motion"
or "steady" (`src/stylebrain/cutflow.py`). It lists still cuts so they can be trimmed
or moved onto a movement. It gives advice and never fails a build.

How to use it:

- Skit or story beats: start the next shot on its movement (a step, a turn, a laugh),
  not on the person standing still before it.
- Lift montages: end each piece at lockout (`rep-trim`), so the cut comes out of the
  movement and lands on the beat.
- Never cut inside a rep (`rep-check`). Cutting on action does not apply to the lift
  itself; a lift is shown whole.

## In the house pixel RPG look

A battle transition covers a cut, so place it as a cut on action: its fully covered
frame goes on the peak of the move (the lockout or the plate slam), then the new
scene opens on movement. A text box that pops on a still frame needs a sound to carry
it, because nothing in the picture does.

## Next to measure

- More montage Shorts (Vince, Dylan Turner on Instagram) to confirm "out of motion" on lifts.
- Match cuts: the same shape or movement direction on both sides of a cut (left-right
  movement from optical flow).

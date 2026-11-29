# Match cuts and screen direction

Round 12. Sources are editing references and one research paper, not
measurements of the reference creators' Shorts. Those come later (see "Next
to measure").

## What it is

- **Match on action:** you cut to another view of the same movement, and the
  movement carries the eye across the cut. Wikipedia's article on cutting on
  action says this makes "a visual bridge" that hides the cut. Round 6
  measured that reference Shorts almost never cut on a still moment
  ([cut-on-action.md](cut-on-action.md)).
- **Motion match cut:** two different shots joined because their movement goes
  the same way, such as a bar going up into a rocket going up. This is one of
  the two kinds of match cut in Netflix's match-cutting paper (arXiv
  2210.05766).
- **Frame match cut:** the subject sits in the same place and size in both
  shots, so only the world changes around him. Pose and outfit
  transformation reels use this.
- **Screen direction:** if he walks out of frame right, he should walk in from
  frame left. A movement that flips from left-to-right to right-to-left reads
  as a jump or a turn-around. Wikipedia says an entrance "must match the
  screen direction and motive rhythm" of the exit. The 180-degree rule is the
  same idea for people facing each other (Frame.io).

## The numbers

- Netflix found good match cuts are rare. Among candidate shot pairs, 8.7%
  were good frame matches and 9.9% were good motion matches. Annotators
  agreed fully on only 75% of motion pairs, so a matched motion is a
  judgement call. They compared optical flow averaged over each shot with
  cosine similarity, sampling every 4th frame.
- Breaking the direction rule is "a choice that can impact the story", not
  an error (Frame.io). It is used on purpose for confusion or a change of
  tone. A cutaway between the two shots covers a flip.
- None of the guides give frame counts for where to cut inside a movement. The
  round 6 numbers stand: cut into motion, or out of it after the peak.

## How to do it here

`uv run stylebrain cut-motion` now also reads which way the picture travels on
each side of every cut. It uses phase correlation between the first and last
of the 3-4 frames read, at 64 pixels wide. Each side needs at least 1 pixel
of travel.

- **"the movement carries on the same way":** the cosine between the two
  sides is 0.7 or more. This is a motion match, and the cut is hidden.
- **"the movement flips direction":** the cosine is -0.7 or less. The report
  lists these cuts and suggests options: a cutaway between, or a mirrored
  clip. It never changes the cut itself, because the choice is Michael's.

The phase correlation measures how the whole picture shifts. That works for a
pan or a tracking shot. On a locked-off tripod shot where only he moves, the
shift is small and usually reads as no direction.

## When to use it in his reels

- **Lift montages:** cut from the bar rising in one clip to the bar rising in
  the next, so the second clip picks up the same upward drive. Keep reps whole
  (house rule), so pick the cut points at rep boundaries where the next clip
  starts with the same movement.
- **Gym walk-ins and "cool guy" b-roll:** keep his walking direction the same
  across cuts, and flip it only to mark a turn in the story.
- **Transformation reels:** for a frame match, use the same framing in both
  shots (`reframe` x, y and zoom set to match).

## The house look

A flip is a natural place for a battle transition. The pixel wipe covers the
reversal the way a cutaway would, so the flip reads as a scene change. When
the movement carries on, keep the cut clean: a transition there throws away
the match. The arsenal's `px-*` wipes fit flips; offer one, don't add it.

## Next to measure

- Run the direction reading on the reference Shorts in the browser pane:
  extend cutmotion.js to record the phase-correlation shift. Then count how
  often lift montages carry direction across a cut against how often it would
  happen by chance.
- Subject-only direction for tripod shots, using the person matte from
  `people.py` so the measurement follows him instead of the whole picture.

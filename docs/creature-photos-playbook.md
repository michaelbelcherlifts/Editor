# Creature photo playbook: the template for mass production

Michael, 29 Nov 2026: "you're building a template or at least a markdown file of everything you're learning
from this process, so that we can mass produce them from video stills and images I upload. Eventually, we
want to make this into a script with some AI, so you don't have to use usage on building these. So that's
going to entail a lot of rules."

This page is that template: one still in, one finished carousel slide out, with every decision written as a
rule a script can follow. The reasons and sources for each rule are in `docs/creature-photos.md` (rules 1 to
31). Every sample he grades goes in `data/creature-photos/grades.json` so a model can later learn what he
likes. Status: **formula, not yet a proven template** (3 slides approved out of about 40 made; the sprite finish
picked as the house finish in round 10, 29 Nov).

## What he approved so far

| Slide | His pose | Creature | Why it works |
|---|---|---|---|
| Tongue out, standing relaxed | relaxed, tongue out | Lickitung, `dream` pose, tongue out, beside him | it does the same thing he does ("that's some synergy") |
| Front double biceps | double biceps | Machamp, `dream` pose, flexing, beside him at his size | same pose, same size, same floor |
| Front double biceps (2) | double biceps | Machamp, 2D drawn, flexing | as above |

Rejected along the way: creatures cut through him, floating with no floor under them, a creature "just
hanging out" (no link to what he does), the wrong kind of movement for the creature (a mouse flying, a
bird standing), glow spilling onto him, chunky blown-up pixels, blurred pixel edges, and 3D renders ("I
dont like the 3d sprites").

## The steps (one still)

Each step names the function or command that does it today. Steps marked **choice** are where Claude or
Michael picks; everything else is mechanical.

1. **Take the still.** A photo, or a frame from his video. Full body or thigh up, him clearly the subject.
   Best: posing stills with plain wall either side (a sign or logo on one side is fine; the room is
   carried on from the plain side). Skip stills with other people in them (a podium, a crowd): the
   creature lands on them and the pose reader reads the wrong person.
2. **Find him.** Person mask (MediaPipe selfie segmenter, `people.person_matte_raw`), pose landmarks
   (`posematch.landmarks`), his pose (`posematch.classify`: double-biceps, flex-one, back, side, arm-out,
   relaxed) and his floor line (`posematch.floor_line`: where his feet are, in the picture or below it).
3. **Name what he is doing. (choice)** `--theme`: tongue, flex, punch, kick, lift, eat, sleep, hype, run.
   A still can't show this reliably (a tongue, a punch), so Claude or Michael picks it. With no theme, his
   pose picks the partner list (`posematch.PARTNERS`).
4. **Pick the creature and pose.** Only real creatures, only 2D drawn poses (`art`, `dream`, the game
   sprites), never `home` (3D). It must do the same thing he does, or answer his pose: mirror it, echo it,
   face him, or go where he points. Every era's game sprite is tried, those looking the right way first
   (`composition.rank_gaze`, from `data/creature-photos/sprite-gaze.json`; label a new creature from
   `stylebrain summon-sprites NAME`). Score each candidate by outline match with his silhouette
   (`posematch.silhouette_match`). Keep 2 to 4 takes for him to pick from.
5. **Size it.** Its real height against his (1.8 m), clamped to 0.75 to 1.1 of his height for a partner.
   A creature under 1 m stays small, at his feet, and only when his feet are in the picture; never blown up,
   never perched by his shoulder.
6. **Place it.** Beside him or a step behind, on his floor line: its feet where his are, or below the frame
   if his are. Never through him, never in the space behind his head, its head never cut by the frame,
   facing him or the camera. It walks, floats or flies according to its body shape and kind, so a walker
   always stands. (`summon.plan` with `partner=True, feet=...`)
7. **Make room if needed.** If he fills the frame and no partner his size fits, carry the wall on beside
   him from the plainest side (`summon.widen_room`, `--room`), up to a square picture.
8. **Draw it without losing anything.** Never shrink the art to make pixels (it took the creatures' eyes).
   The house finish is `--finish sprite` (the default): the real game sprite blown up whole, hand-drawn
   pixels like his Lucario reference, mirrored so its eyes look where its part says. Not vector ("non
   pixelated so no good", round 10).
9. **Light it into the room.** A faint glow (0.3) from the creature's own colour onto the room, never onto him;
   a soft contact shadow under its feet; rim light only if asked (`summon.summon`).
9b. **Check the composition.** `composition.check` runs eight rules on every take (whole in frame, head in
    frame, clear of him, on his floor, size, looks right, faces him, together), saves them beside it as
    `<take>.json`, and ranks failing takes last. Show him only takes that pass.
10. **Grade the whole picture.** His signature look (`neon`) over him and the creature together, using a
    matte of both so they lead and the room calms (`signature.grade_image`). Lossless until this step,
    then JPEG 4:4:4 at quality 95.
11. **Make the slide.** 1080 x 1080 for a carousel of mixed shapes (Instagram crops every slide to the
    first one's shape). Use 1080 x 1350 only if every slide in the set is tall.
12. **Grade it. (choice, Michael)** Log his grade and words in `data/creature-photos/grades.json`.

One command does steps 2 to 10 today:

```
stylebrain summon-pose STILL --out DIR --count 3 [--theme tongue] [--room auto|none|0.33]
```

## What a script needs from AI (later)

Everything above is plain code except three calls, which is where a cheap model or a small classifier
would go:

- **What is he doing?** (the theme): tongue out, punching, eating, sleeping and so on, from the still.
- **Which take is best?** Ranking the 2 to 4 takes. Train on `grades.json` once it has enough graded
  samples (about 50 or more).
- **Where does it look?** The gaze of a new creature's sprites, labelled by hand today in
  `sprite-gaze.json`; a small image model could fill it in.
- **Is anything wrong?** Hard checks the code can't see yet (the composition check covers frame, cover,
  floor, size, gaze and distance): a face behind his head, a creature that looks
  stuck on, a seam in the carried-on wall. Until then Michael grades each set.

## Grading scale

Michael grades like school: A (post it), B (post with a small fix), C (right idea, not there yet), D or F
(wrong). Record the slide, the grade, his words and what was changed next.

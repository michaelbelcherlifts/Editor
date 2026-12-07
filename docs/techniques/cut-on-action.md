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

## Gym montages (round 75, 5 Dec 2026)

The same measure as round 6 (motion over the 3 frames either side of each cut,
against the video's median motion; "on action" when both sides are 1.5x or
more, "still" when both are under 0.6x), read from `rampfind.js` frame rows in
the browser pane, 36 s at most per video:

| video | cuts | on action | chance | still | into motion | out of motion |
|---|---|---|---|---|---|---|
| Chris Bumstead, "harder to get jacked" (`YZ3VRRuEQvw`) | 2 | 0 | 13% | 0 | 0 | 2 |
| Chris Bumstead, "Winter Arc" (`gxYvt0OHe5g`) | 10 | 0 | 3% | 0 | 4 | 2 |
| Alex Eubank, "CHASE YOUR DREAMS" (`2XL40ctpfzk`) | 10 | 4 (40%) | 23% | 0 | 5 | 3 |
| "INNER BEAST, #Speedramp" (`QRAI5GHqx_w`) | 17 | 4 (24%) | 33% | 0 | 9 | 6 |
| "velocity edit with some effects" (`pkM9hLo72AY`) | 15 | 6 (40%) | 21% | 0 | 11 | 3 |
| Aaron Vaisagano velocity edit (`sLH9FVQs24s`) | 10 | 7 (70%) | 17% | 0 | 4 | 2 |

("into" and "out of": the side after the cut moves 1.3x more, or less, than the side before.)

- **No montage cuts on a still frame:** 0 of 64 cuts, where chance would give
  about 1 in 7. Every one of these editors avoids cutting on a held moment.
- **Velocity and hype edits cut on action:** 21 of 52 cuts (40%) are moving on
  both sides, about twice chance; and they cut **into** motion 2 to 1 (24 into,
  11 out). The next shot starts mid-movement, often faster than the last.
- **Chris Bumstead does not:** 0 of 12 cuts on action. His cuts land between
  moves at about normal motion (median 0.9x before, 1.2x after), a calm,
  cinematic cut that suits his slow-motion ramps (round 72).
- Round 6 found Vince Wilkinson's lifting montage cutting **out of** motion
  (at lockout). So there are two montage styles: hype (cut into the next move)
  and lift-story (let the rep finish, then cut).

For the editor: no change to the rules. A lift piece already ends at lockout
(`rep-check`, `rep-trim`), which is the lift-story style. For a hype montage,
`cut-motion` shows which cuts land on a still moment and which way each one
travels, so a cut that sits still can be moved a few frames into the next move.

House look: in a pixel RPG montage the "into motion" cut is the battle
transition landing on the first frame of an attack; the lift-story cut is the
victory jingle after the rep is done.

## Vince Wilkinson on Instagram (round 76, 5 Dec 2026)

`rfcut()` on his 5 latest Instagram reels (the first 36 s of each), to check
round 6's "out of motion" against round 75's hype edits:

| reel | length | cuts | on action | chance | still | into | out of |
|---|---|---|---|---|---|---|---|
| `DggArp6AlI4` (to music) | 39 s | 5 | 0 | 26% | 0 | 1 | 4 |
| `DgfjP75R-jG` (to music) | 12 s | 4 | 0 | 3% | 0 | 4 | 0 |
| `Dcg8jotszm_` "Day 57/100" | 77 s | 10 | 1 | 29% | 2 | 3 | 3 |
| `DcobZBjsvAC` (a long carry) | 93 s | 11 | 0 | 25% | 0 | 4 | 5 |
| `DcrfL5SRrdt` "Day 61/100" | 70 s | 6 | 0 | 30% | 0 | 3 | 1 |

- **Vince almost never cuts on action:** 1 of 36 cuts (3%), where chance is
  about 25%. Like Chris Bumstead (round 75), he cuts between moves.
- **"Out of motion" isn't his rule after all:** 13 cuts out of motion and 15
  into it, about even. Round 6's 6-of-13 came from one lifting montage that
  ended each piece at lockout.
- 2 of 36 cuts land on a still frame (round 75's montages had none). Both are
  in a talking daily log, where a still frame is someone standing and talking.
- His "Day N/100, drop your check in" daily logs run 70 to 77 s with a cut
  every 7 s or so. That is the format Michael plans for his own 100 days.

So the reference creators split in two. Story creators (Vince, Chris
Bumstead) cut between moves at normal motion. Hype and velocity edits cut on
the move, into the next action. The editor's default (cut at lockout, then
the next piece) fits the story side. For a hype montage, `cut-motion` shows
which cuts to slide into the next move.

## A powerlifter's montages: Russel Orhii (round 97, 7 Dec 2026)

The same measure on five of Russel Orhii's latest Shorts (first 36 s each, via the new
research kit; raw numbers in `data/technique-research/rounds/r97.json`):

| Short | kind | cuts | on action (chance) | still (chance) | into | out of |
|---|---|---|---|---|---|---|
| "Deadlift feels good again" (6IHdpgVpABo, 75K) | deadlift day montage | 14 | 3, 21% (22%) | 1 (26%) | 7 | 6 |
| "Back on it!!" (5AHrs1yEQnY) | squat day montage | 16 | 4, 25% (8%) | 0 (12%) | 6 | 7 |
| "the curse of discipline" GRWM (8xB9mUJHleA) | day-in-the-life to music | 37 | 0 (13%) | 3, 8% (10%) | 20 | 15 |
| "2 rest days after this one" (tI6CsnpMZ6w) | one long set | 2 | - | - | - | - |
| "crazy off season" (zZyM4PowqaE) | one long set | 1 | - | - | - | - |

- **His lift montages sit between the two styles of round 75.** About a quarter of the
  cuts land on action (7 of 30), at or above chance, and they go into motion as often
  as out of it (13 into, 13 out). Only 1 of 30 cuts on a still frame. So: never on a
  held moment, sometimes mid-rep, no strong lean either way.
- **His day-in-the-life montage cuts on the beat between calm shots**: none on action,
  motion a little under normal either side (0.7x before, 0.95x after), a cut every
  0.9 s. The beat carries it (round 94: 42% of cuts on a hit), not the movement.
- Two of five are one long set with a cut or two, as round 96 found for his PR Shorts.

For the editor: nothing changes. The rule that holds across every creator measured is
"no cut on a still frame" (`cut-motion` flags those). Whether to cut into the next move
(hype) or after lockout (lift story) is a style choice; Russel mixes them in a training-day
montage, and his single lifts stay whole.

House look: the training-day montage can mix both cuts: the battle transition into the
first frame of a move, and the victory jingle after a lockout.

## Gym-challenge Shorts: MekLuvin (round 100, 7 Dec 2026)

MekLuvin (Laith Mekdad) films strangers in a commercial gym: "testing if gym bros
lie", bench battles, paying people to break their PRs. It is the closest format to
Michael's stranger-moment reels. Five of his Shorts, first 60 s each, via the research
kit (`rampfind` and `punchin`; raw numbers in `data/technique-research/rounds/r100.json`):

| Short | views | length | cuts (60 s) | on action (chance) | still (chance) | into | out of |
|---|---|---|---|---|---|---|---|
| "The Most INSANE Bench Challenge on YouTube" (aao73NjQTdk) | 2.6M | 134 s | 31 | 1 (30%) | 5 (14%) | 11 | 10 |
| "Paying Gymbros $200 to break their PR's" (_0COOleW_wE) | 1M | 98 s | 21 | 1 (11%) | 1 (7%) | 10 | 4 |
| "Testing Blue Collar Strength" (2GCS-43TmwQ) | 496K | 48 s | 15 | 3 (18%) | 1 (5%) | 9 | 2 |
| "I Got HUSTLED at The Gym" (k_826GiBQO4) | 253K | 46 s | 17 | 1 (33%) | 1 (15%) | 9 | 7 |
| "How Much Can The Average Man Deadlift?" (NghlacaDQs4) | 21K | 31 s | 19 | 1 (22%) | 0 (10%) | 7 | 7 |

- **He rarely cuts on action**: 7 of 103 cuts (7%), where chance is about 23%.
  (Round 101 check: `cutmotion` in `avsync.js`, a second detector on four of these
  Shorts, puts 12 of 61 cuts on action against 12 by chance. So at chance or under,
  never above it as in the hype edits.)
  Like Vince Wilkinson (round 76, 3%) and Chris Bumstead (round 75, 0%), a story
  creator cuts between moves, not through them. The lift itself plays out.
- **More cuts go into motion than out of it**: 46 into, 30 out of. The usual cut ends
  a calm beat (the bet, the setup, someone talking) and opens on the next thing moving:
  the bar leaving the rack, the reaction.
- **Fast all the same**: a cut every 1.2 to 1.8 s (median gap per Short), 19 to 37
  cuts a minute, even on the 2.6M one that runs over two minutes.
- No punch-ins in 96 cuts (`punch-ins.md`), and no clear speed ramps (`speed-ramps.md`).

For the editor: nothing changes. `cut-motion` already flags cuts on a still frame, and
for a lift or a stranger moment the rule is the same one his lifts follow: let the
move finish, cut on the calm beat after it, and open the next shot on movement.

House look: the battle transition covers the cut into the challenge (calm setup into
the first frame of the lift); the result screen comes after lockout, never mid-rep.

## Next to measure

- Retention on cut-on-action versus between-moves edits, once Michael's own trial reels
  test the two styles.
- Match cuts: the same shape or movement direction on both sides of a cut (left-right
  movement from optical flow).

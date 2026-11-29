# Speed ramps

How fast, how slow, how long the change takes, and where the slow part lands.
Frames are at 30 fps.

## The numbers editors use (round 5, 28 Nov 2026)

These come from editing guides, not from measuring reference videos (no guide gives a
ramp length in frames, so those numbers are still to measure):

| part | value | source |
|---|---|---|
| slow section | 20 to 50% speed; 10 to 15% for extreme slow motion; toward 0% for a freeze | tryuncle (Resolve 21 guide) |
| fast section (whip into the next shot) | 300 to 600%; 1000%+ in velocity edits | tryuncle; Creative Video Tips |
| app range | 0.1x to 10x (CapCut curve), 0.25x to 4x (Kapwing) | CapCut; Kapwing |
| settling back to 100% after a whip | "a second or so" | tryuncle |
| approach to a freeze | a second or two before the frame | tryuncle |
| clean slow motion without repeated frames | speed ≥ timeline fps ÷ filmed fps (30 on 60 fps = 50%; 24 on 30 = 80%) | Creative Video Tips |

Shape and placement:

- Ease, never step. Resolve 21's retime curve uses Bézier easing, and the default
  speed points are already eased.
- Uneven ramps: drop into slow motion sharp and short, and come back out gently
  and long. A sharp drop makes the hit land; a slow return lets the moment breathe.
- The slow section starts just before the action, and the second speed point sits
  where the action peaks (the lockout, the pose, the catch). To music, put it on
  the beat or the drop.
- A speed-up loses natural motion blur. In Resolve, add Vector Motion Blur in
  Fusion and keyframe its blend to 1.0 in the fast parts and 0.0 in the slow ones.
  Pair a whip with a whoosh (see [sound-and-cut-timing.md](sound-and-cut-timing.md)
  for landing the sound's peak on the frame).

## What the editor does

`stylebrain speed --from A --to B --speed S --ramp R` bakes the stretch with the speed
easing from 1x to S over R source seconds, holding, then easing back. The speed
changes smoothly in source time, so there are no steps.

New: `--ramp-out` sets the way back separately. The editing guides' sharp-in,
gentle-out shape for a lift or a pose:

    uv run stylebrain speed --from 0:04.2 --to 0:06.0 --speed 0.35 --ramp 0.15 --ramp-out 0.5

Keep to the frame-rate rule above: on 60 fps footage, 0.5x is clean. Below that,
add `--smooth` (motion interpolation) or accept repeated frames.

A velocity edit (fast, slow on the hit, fast) is two or three commands: `--speed 2`
on the run-up, a sharp ramp into `--speed 0.3` at the peak, and back to 1x.

## In the house pixel RPG look

A slow-motion hit is the "critical hit" moment. Ramp in sharp (about 0.15 s), hold the
peak, and land the pixel pop-up or HP bar on the slowest frame. Then ease out over
about half a second while the text box types. A whip speed-up into the next shot works
like a battle transition: put the transition's covered frame on the fastest frame.

## Measured on Shorts (round 25, 29 Nov 2026): not found yet

- **Script:** `data/technique-research/rampfind.js`, pasted into a YouTube
  Shorts page in the browser pane. Run `await rfrun(36)`, then check each
  candidate by eye with `await rfstrip(t0, t1)`, which lays 8 frames across the
  top of the page for a screenshot.
- **What it reads:** how much the picture changes from one new frame to the
  next, inside each shot. A slow stretch is one where that falls under 40% of
  the shot's busy level for a quarter second or more. The ramp in is the time
  it takes to fall from 80% to 40%. The ramp out is the time to climb back to
  80%. Frames shown twice (slow motion made by doubling 30 fps frames) are
  counted separately, and player stalls are left out.
- **Check:** in headless Chromium, a texture ramping to 0.3x over 0.2 s,
  holding 0.8 s and easing back over 0.5 s read a ramp in of 0.15 to 0.20 s,
  a slow stretch of 0.80 s and a ramp out of 0.33 s (to 80% speed). One second
  of doubled frames was found, but read as 1.3 s long.

Three gym edits were read: "How I make CINEMATIC gym videos" (`gNrhEse-yrg`,
1.8M views), an aesthetic gym edit (`sUk5Tc4LLac`) and a deadlift motivation
edit (`CMUDOa5V-q4`). The script flagged 11 slow stretches. Three were checked
frame by frame, and none was a speed ramp:

- a cut into a calmer shot that the cut finder missed (two dark shots);
- a hand moving fast onto the bar, then settling;
- a fade to black under a text card.

So the picture alone cannot tell a ramp from a move that simply ends. The
cinematic B-roll Short plays its shots in steady slow motion from start to
cut (24 fps, shots 0.9 to 1.8 s), with no ramp inside them.

The ramp lengths above still come from editing guides, not from measurement.
The editor's defaults have not changed.

## Next to measure

- Ramp lengths in frames on reference Shorts. Frame differences alone failed
  (round 25). Next, track one point, such as the bar end, through a lift with a
  known natural speed, and see whether its speed drops faster than a real lift
  slows. Or find Shorts whose description says "speed ramp" and step through
  them frame by frame.
- How often fitness creators ramp at all: Vince Wilkinson's montages and
  Dylan Turner's flex edits.

## Sources

- tryuncle, How to speed ramp in DaVinci Resolve (updated for Resolve 21.0.2, July 2026).
  https://tryuncle.com/learn/davinci-resolve/how-to-speed-ramp-in-davinci-resolve
- Creative Video Tips, Speed ramp with motion blur in DaVinci Resolve.
  https://creativevideotips.com/tutorials/speed-ramp-with-motion-blur-in-davinci-resolve
- CapCut, How to do velocity on CapCut. https://www.capcut.com/resource/how-to-do-velocity-on-capcut
- Kapwing, How to use the speed ramp effect. https://www.kapwing.com/resources/how-to-use-the-speed-ramp-effect/

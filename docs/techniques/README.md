# How to edit: the technique knowledge base

This folder is what has been learned about *how* to cut: where a cut goes to
the frame, how sound lines up with picture, how text is timed, how a speed
ramp is shaped. It is separate from the effects arsenal
(`library/arsenal/`, `stylebrain arsenal`), which lists *what* effects exist.
A technique note says when and how to use them.

It grows in research rounds (one an hour). Each round adds measured numbers
where it can, from reference creators' videos played in the browser pane, and
says plainly when a number comes from a guide or a single video.

## Notes

| note | covers | status |
|---|---|---|
| [sound-and-cut-timing.md](sound-and-cut-timing.md) | where a cut sits against sound: music hits, voice, J and L cuts, sound effects on cuts; `broll --on "words"` puts a cutaway 3 frames before the words it shows | round 1, measured on 4 Shorts; round 89, the lead made automatic; round 93, Noah Anderson leads by about 2 frames too; round 94, Russel Orhii about 1 frame, and cuts on the beat to music; round 95, music cuts sit on the hit's frame and the beat finder has no lean; round 101, MekLuvin challenges: no lead, cuts not timed to sound |
| [caption-timing.md](caption-timing.md) | when captions appear, how long they stay, gaps and cuts | rounds 3-4, subtitle standards; captions now snap to cuts in autopilot; rounds 24 and 26 measured captions against syllables (to the word, not the frame) |
| [speed-ramps.md](speed-ramps.md) | slow and fast speeds, ramp shape (sharp in, gentle out), where the slow part lands, frame rate, motion blur | round 5, editing guides; round 25 tried 3 gym edits with `rampfind.js`, no ramp confirmed; round 71, 5 velocity edits against 2 controls: real ramps fall in 0.2 s or less (median 0.12 s, to about 0.25x, out in 0.12 s), `fastIn`; round 72, 8 reference Shorts: only Chris Bumstead ramps (3.5 a minute, out over about 0.4 s); round 74, 6 Instagram reels: Dylan Turner and Adam Yu don't ramp; round 96, Russel Orhii: PRs at true speed in one take, training-day montages ramp; round 100, MekLuvin: about 1.2 fast-in candidates a minute, and 24 fps footage on a 30 fps timeline (`pulldown`) is not slow motion |
| [cut-on-action.md](cut-on-action.md) | movement on each side of a cut: still cuts, cutting into or out of motion, lift montages vs skits | round 6, 4 Shorts measured; round 75, 6 gym montages: no cut on a still frame in 64, hype edits cut into motion (40% on action), Chris Bumstead between moves; round 76, Vince's Instagram: 1 of 36 cuts on action, into and out of motion about even; round 97, Russel Orhii's lift montages: a quarter on action, into and out even, 1 of 30 on a still frame; round 100, 5 MekLuvin gym-challenge Shorts: 7 of 103 cuts on action (chance 23%), more into motion than out |
| [colour.md](colour.md) | the colour of the reference Shorts (muted, deep, slightly warm for gym creators), the pooled `gym` style, colour vs views | round 7, 230 Shorts from the creator study; round 41, 13 Instagram reels (`igcolour.js`): lifters 0.17 to 0.19 saturation, Adam Yu vivid; round 88, 7 gym Shorts: the middle is not brighter than the edges (median -0.15 stops) but more colourful (+0.06 to +0.10, skin); `neon` tints the edges, and `style.colour` now reports both; round 98, 5 Russel Orhii lift Shorts: middle -0.29 stops, +0.14 more colourful; round 103, 4 MekLuvin challenge Shorts: the middle is more colourful in 16 of 16 gym Shorts pooled |
| [pacing-shape.md](pacing-shape.md) | where in a Short the cuts come thickest (calm hook, busy middle, eased ending) and which shape goes with reach | round 8, 163 Shorts from the creator study; round 77, Vince's "Day N/100" logs: 70 to 77 s, bursts of short shots around a 13 to 16 s talk; round 92, 6 Jeff Nippard IG explainers: even cutting, no calm opening or eased ending; round 101, 4 MekLuvin challenges: last fifth eases off, the attempt is one take |
| [pattern-interrupts.md](pattern-interrupts.md) | how often something changes on screen (cut, zoom, text), the longest quiet stretch, and how review counts graphics and captions | round 9, 229 Shorts from the creator study |
| [punch-ins.md](punch-ins.md) | punch-ins and slow zooms: how rare they are among the reference creators, what replaces them, the punch-in detector | round 10, 229 Shorts plus 3 measured cut by cut; round 73, 7 Instagram reels (Adam Yu, Dylan Turner): no punch-ins in 50 cuts; round 91, 7 coaching reels (Jeff Nippard, Mike Israetel): none in 112 cuts, Jeff cuts to new pictures; round 100, 5 MekLuvin Shorts: 0 in 96 (0 in 258 across rounds 73, 91, 100) |
| [voice-sound.md](voice-sound.md) | cleaning up his voice: high-pass, EQ, de-esser, compression, loudness targets; the Fairlight tools; `export --voice-chain` | round 11, audio guides (Larry Jordan, Sage Audio, Audient, Fairlight manual); round 28, YouTube's loudness reading of 232 Shorts |
| [match-cuts.md](match-cuts.md) | match on action, motion and frame match cuts, screen direction; `cut-motion` reads which way the picture travels across each cut | rounds 12 and 14, references, the Netflix paper, and 72 cuts in 4 Shorts measured; round 78, 144 shots in 10 Blaze Kennedy reels: moves come in runs, carry and flip equally; round 79, 3 in 4 held shots locked off, push-ins about 3% a second; round 83, Chris Bumstead: 75% held, 94% of held shots locked off; round 84, Alex Eubank and Vince Wilkinson as still or stiller (81% of 139 gym shots held); round 85, 98 cuts in 8 videos: frame layout across cuts at chance level, `match-find` now scores a match against the clips' usual likeness; round 86, the meter finds a third of cuts matched in known match-cut edits, and `match-find` leaves out shared bars and titles |
| [text-animation.md](text-animation.md) | how long text entrances, staggers and exits last; the stable window (text whole and still); `text_fx` now always holds 5/6 s | round 13, Material Design, readability guides, Netflix minimum; not yet measured on Shorts |
| [text-hold.md](text-hold.md) | how long statement text stays whole on Shorts (median about 3 s, longer for longer lines) against word-by-word captions (0.3 s); `text_fx` now holds long text at 17 characters a second; `texthold.js` | round 20, 5 Shorts measured in the browser pane; round 80, Instagram: Dylan Turner phrase captions hold about 0.5 s, no on-screen text in Vince's Day 57 log; round 82, a colour-blind mask finds Dylan's neon title held at 13 to 21%; round 99, Russel Orhii captions speech word by word (holds 0.16 to 0.29 s), and texthold no longer counts a YouTube frame many times; round 102, 3 MekLuvin challenges: word by word 84 to 94% of the time, one block held through the attempt |
| [re-hooks.md](re-hooks.md) | how often long videos raise a new question or turn (every 10 to 17 s when talking, 90 s gaps almost never), and openings that promise instead of saying "stick around"; `longform-check` now counts the promise | round 21, 4 long videos (Jeff Nippard, Jun Yuh, Noah Anderson) from their transcripts |
| [voice-music-gap.md](voice-music-gap.md) | how far the music sits under the voice on talking Shorts (12 to 22 dB, median 18; never dry); `export` notes a gap under 10 dB; none of 5 lets the bed rise between sentences (a steady bed, not a duck); `avgap.js` | round 22, 5 Shorts measured in the browser pane; round 29, own mix or library sound in 232 Shorts; round 68, duck or steady bed; round 69, hard silence before a hit (2 of 8 Shorts, 0.15 to 0.6 s); round 70, 8 challenge and skit Shorts (3 of 8, clusters around one moment, half land on a hit) |
| [skin-tone.md](skin-tone.md) | where skin sits after the creators' grades (hue 15 to 30, saturation 0.27 to 0.48); `signature-trace` now flags a stage that moves skin out of that band; `skintone.js` | round 23, 5 Shorts measured in the browser pane |
| [loops.md](loops.md) | whether a Short that runs back into itself does better; seam problems first, a matching last frame shows no link with reach | round 15, 232 Shorts from the creator study |
| [hook-timing.md](hook-timing.md) | the first second: text on frame 1 (the clearest reach signal), an early cut, and why a short silence before the first word doesn't hurt | round 16, 232 Shorts from the creator study |
| [most-replayed.md](most-replayed.md) | YouTube's most-replayed graph on 16 long videos: chapter starts are watched 2.2x the median moment, story videos peak at the payoff (TOGI median 84%), Sam's vlogs earlier (40%); round 33 adds Jeff Nippard (14): chapters pull 1.5x chance again, his top moment at 75%; round 34: in transformation videos the most replayed moment is the Day 1 stat cards and the plan; round 35: in 12 meet vlogs the top moment is a lift in 9 (the result in 3), the lifting replayed about 2x the prep; round 45: in 11 "I tried X for N days" videos the test or result is the top moment in 6, an early lesson in 3; round 46: in 15 timed runs and races the finish and its clock is the top moment in 8 and in the top three in 14; round 47: within 4 channels (105 videos) where the top moment sits does not go with views; round 48: 233 videos in 9 channels confirm it, a replayed ending goes weakly with views (+0.14, 7 of 9); round 65: chapter starts pull 1.94x on 1,501 chapters, and title wording barely matters (a number helps slightly); round 66: within channel, more chapters go with more views (+0.27, 7 of 7 channels); round 67: on 220 videos from 8 story and vlog channels the replayed-ending link does not hold (-0.06), and a tall first moment goes with fewer views again (-0.22) | rounds 32 to 67, `heatmap.js` |
| [resolve-scripting.md](resolve-scripting.md) | what Resolve's scripting API can set (placing, framing, markers, LUTs), what it couldn't in 2022 (speed, transitions, volume, Fusion text) and how the editor bakes around it; round 30: 20.1 to 21.2 added speed, fades, transitions, effects, silence removal and loudness calls (not volume), and `stylebrain resolve-api` checks his version; round 31: `SetSpeed` is one constant speed, so ramps stay baked | rounds 18, 30 and 31, the API README, a 21.2 mirror |
| [scoreboard.md](scoreboard.md) | every creator-study attribute against reach in one table, with the multiple-comparisons caution: only text on frame 1 survives; pacing and text height are consistent hints | round 19, 232 Shorts, 55 attributes |
| [placement.md](placement.md) | where captions, pop-ups and graphics go on screen and when; the apps' covered areas; the template in `placement.py` | round 2, 7 Shorts and 5 safe-zone guides; round 17, text height against reach in 232 Shorts (`hook_low` slot); round 27, caption size in 4 Shorts; round 36, 9 Instagram Reels (Dylan Turner holds one title all reel: `title` slot; Adam Yu uses no text); round 40, Vince Wilkinson: a small label on frame 1, gone by 4 s |
| [apps-and-creators.md](apps-and-creators.md) | what CapCut and Instagram Edits can do, the signature effects of MrBeast, Hormozi, Ali Abdaal, documentary and vlog styles, what we already have and the gaps to build | 29 Nov 2026, app and editing-style guides (second-hand) |
| [saved-reels-nov-2026.md](saved-reels-nov-2026.md) | band slice, lens blackout and camera-flash transitions, the ghost pose stack, shotbysob's sound pairings, muffle and ear ring, gym montage pacing, serif type, hollow text, its.normss's three hook questions | 23 saved reels, frame sheets and transcripts |

Planned rounds: `resolve-api` on his Mac; ramp
lengths by tracking a point (frame differences failed, round 25); Resolve techniques
(Fusion, Fairlight); frame-by-frame breakdowns of each reference
creator (Vince Wilkinson, Jeff Nippard, Noah Anderson, Dylan Turner, TOGI,
Russel Orhii and others in project memory).

## How a note is written

Each technique has: what it is; the numbers (frames at 30 fps, with where
they come from and how many videos); when to use it in Michael's reels; how to
do it here (`stylebrain` commands, or Resolve by hand); and how it fits the
house pixel RPG look. Creative choices stay Michael's: these are options to
offer for the moment he names.

## Measuring a video

`data/technique-research/avsync.js` is pasted into a YouTube Shorts page in
the browser pane on Michael's computer (the cloud container cannot reach
YouTube). It plays the video once and records picture change, loudness and
sound onsets about every 5 ms, then `avana()` reports cuts a minute, how
often a cut lands within a frame of a sound onset against chance, and the
offset from each cut to the nearest onset. See the file's header.
`data/technique-research/textmap.js` grabs frames by seeking and shows them
with a line every 10% of the height, for reading where text sits.

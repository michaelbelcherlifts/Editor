# Voice sound: making his talking clear and even

Round 11. Sources are audio guides, not measurements of reference videos:
Larry Jordan (loudness for social video), Sage Audio and Audient (vocal EQ and
compression), and the DaVinci Resolve Fairlight manual and its defaults. Phone
and camera voice usually needs the same four fixes: rumble out, mud down,
presence up a little, loud and soft words brought closer.

## The numbers

| step | setting | where it comes from |
|---|---|---|
| high-pass | 80 Hz, steep (24 dB an octave) | Sage Audio 80 Hz; Audient 80-100 Hz. Takes out gym hum, HVAC, handling noise, plate thuds under speech |
| mud cut | -2.5 dB around 400 Hz, wide | Sage 300-800 Hz gentle; Audient 200-500 Hz |
| presence | +2 dB around 3.5 kHz | Audient 1-4 kHz. Helps words cut through music on a phone speaker |
| de-esser | 5-10 kHz, 1-2 dB of reduction, never more than 4 | Sage, Audient |
| compressor | 3:1, threshold about -24 dB, attack 5 ms, release 120 ms, soft knee, a few dB of reduction (at most 5-6) | Fairlight guides 2.5:1 to 3:1 for dialogue (default attack 1.4 ms, release 93 ms); Audient 3:1 to 4:1 up to 5 dB |
| loudness | -14 LUFS integrated for Reels, TikTok, Shorts; true peak -1 to -2 dBTP | Larry Jordan -14 LKFS, peaks -4 dB; Sage YouTube -15 to -13 LUFS, -2 dBTP. `export` already does this |

Order matters: high-pass first (so rumble doesn't drive the compressor), EQ,
de-ess, compress, then loudness and limiter last.

## How to do it here

- `uv run stylebrain export ... --voice-chain` runs the chain above
  (`VOICE_CHAIN` in `src/stylebrain/export.py`) on the voice before the music,
  sound effects and the -14 LUFS pass. It is off by default because it changes
  how he sounds; offer it, don't switch it on for him.
- The test feeds 50 Hz hum under a tone that drops 20 dB halfway: the chain
  takes the hum well down and brings the loud and soft halves more than 3 dB
  closer.

## In Resolve by hand (Fairlight, Studio)

- Voice Isolation on the clip: start at 70-80%, higher makes the voice sound
  processed. Good for gym noise; Studio only.
- Dialogue Leveler: evens out loud and soft words; output gain 0 to +6 dB.
- Track EQ: band 1 high-pass at 80 Hz, a wide cut near 400 Hz, a small lift
  near 3.5 kHz.
- Dynamics: compressor 2.5:1 to 3:1, a few dB of gain reduction on the meter.
- Bus limiter at -1 dBTP; check loudness with the Loudness meter (-14 LUFS).

## When to use it

- Talking-to-camera reels, voiceovers, "one cue" teaching reels where the
  words carry the value. Those are the reels that get saved.
- Skip it on a lift clip with no talking, or where the gym's own sound is the
  point (the bar, the crowd).

## The house look

The pixel RPG look is loud on screen, so the voice must stay plain and clear
under it: keep chiptune beds and text-blip sounds under the voice (`music`
already lowers the bed under speech), and don't put the blip sound on every
caption word while he talks. A clean voice is what makes the game sounds read
as jokes instead of noise.

## How loud the references are mastered (round 28, 30 Nov 2026)

YouTube measures every upload's loudness and stores it in the page as
`perceptualLoudnessDb`, next to its playback target (`loudnessTargetLkfs`,
-14). The page for each of the 232 Shorts in the creator study was read in the
browser pane. The results are in
`data/technique-research/shorts_loudness.csv`. The number is YouTube's own
reading of the whole mix, voice and music together, after its re-encode.

- **Across all 232:** median -15.7 LUFS, middle half -19.0 to -13.9.
  39% sit at -14.5 or louder, and 22% sit under -20.

| creator | Shorts | median | range |
|---|---|---|---|
| Vince Wilkinson | 26 | -12.4 | -30.1 to -9.2 |
| MekLuvin | 27 | -12.5 | -17.8 to -8.5 |
| Jun Yuh | 20 | -14.1 | -14.8 to -10.9 |
| Good Good | 20 | -15.3 | -23.6 to -10.9 |
| Chris Bumstead | 26 | -15.6 | -23.6 to -12.6 |
| Alex Eubank | 24 | -16.1 | -26.3 to -7.6 |
| The Tren Twins | 6 | -16.2 | -36.8 to -8.3 |
| Solid Easton | 20 | -16.6 | -28.0 to -12.0 |
| Japes | 20 | -17.2 | -33.3 to -12.6 |
| Noah Anderson | 20 | -17.3 | -21.1 to -10.8 |
| Luka | 15 | -20.1 | -40.0 to -13.8 |
| Young Dalt | 8 | -31.7 | -40.1 to -17.0 |

What it shows:

1. **Only one creator masters to a target.** 18 of Jun Yuh's 20 sit between
   -14.0 and -14.5, exactly YouTube's target. The others spread over 10 dB
   or more from one Short to the next.
2. **Louder does not reach further.** Within each creator, loudness and reach
   (views against the creator's median) are not linked: rank correlation
   -0.02 over 232 Shorts.
3. **Quiet uploads are common.** One Short in five sits under -20. Those
   play quieter than the Shorts around them, unless the viewer turns them up.

The editor's export already aims for -14 LUFS with a -1 dBTP ceiling, the
same as Jun Yuh, and `export-check` flags a file more than 1.5 dB off. That
matches YouTube's target and is unchanged. Mastering louder than -14 buys
nothing on YouTube, which turns loud uploads down to -14 (the
`loudnessTargetLkfs` in the page).

## Loudness, pace and reach (round 112, cloud, 16 Dec 2026)

Round 28's loudness (232 Shorts, `data/technique-research/shorts_loudness.csv`) joined to the creator study in
`stylebrain drivers` (`loudness_lufs`). Inside each creator, age held: a louder Short does no better (1.06x per
standard deviation, p 0.43; 1.07x with cuts a minute held, p 0.37), and louder Shorts do not cut faster (within-creator
correlation -0.02). Loudness is a delivery spec (`formats.py` targets), not a lever for reach.

## Next to measure

- Voice-to-music gap: measured in round 22 ([voice-music-gap.md](voice-music-gap.md)),
  12 to 22 dB on 5 talking Shorts.
- Run the chain on his own gym footage and compare by ear with Voice Isolation.

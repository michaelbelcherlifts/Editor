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

## Next to measure

- Loudness and voice-to-music gap on reference Shorts (Vince Wilkinson, Jeff
  Nippard) with the browser pane's audio, to set how far the bed sits under him.
- Run the chain on his own gym footage and compare by ear with Voice Isolation.

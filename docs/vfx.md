# VFX and sound tools (effects round 95)

    uv run stylebrain vfx-list
    uv run stylebrain vfx CLIP --out OUT --effect lightning [--at T] [--dur S] [--set strikes=4]
    uv run stylebrain vfx CLIP --out OUT --effect sparks --at 2.1 --set x=0.55 --set y=0.6
    uv run stylebrain greenscreen CLIP --bg PICTURE_OR_CLIP --out OUT [--colour blue]
    uv run stylebrain voice-clean CLIP --out OUT
    uv run stylebrain gym-sound CLIP --out OUT
    uv run stylebrain sidechain MUSIC VOICE --out OUT
    uv run stylebrain volume-keys CLIP --out OUT --keys swell-drop --at 4.0
    uv run stylebrain music-layers DRUMS BASS MELODY --plan '[[0,[0]],[8,[0,1]],[16,[0,1,2]],[24,[]]]' --out OUT

- lightning (round his outline, or `source="sky"`), sparks (a burst from x, y), chalk (a puff from his hands),
  smoke (wisps rising, screen-blended), embers, pump (warm sheen and rim light on him only), definition (local
  contrast and deeper shadows on him only). Each is seeded: the same command gives the same picture.
- No effect raises saturation. Pump and definition need the person mask (MediaPipe); with nobody found they leave
  the frame as it is.
- Every command prints how to do the same in Resolve (Fusion particles, 3D Keyer, Fairlight dynamics).
- Captions with emoji: `caption_style` takes `emoji=True` (map in `src/stylebrain/data/emoji.json`, at most one
  every 1.2 s; a dict adds words, `{"only": true, ...}` uses only yours). Arsenal entry `cap-emoji-pop`.

Checked on his bench footage (7 Dec 2026) for the look; sound tools checked by loudness and level only, not by ear.

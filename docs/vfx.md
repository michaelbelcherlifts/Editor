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

## Tracking, clean-up and montages (round 96)

    uv run stylebrain track-pin CLIP --out OUT --box 0.15,0.2,0.4,0.25 --text "LVL 99"     (or --card PICTURE)
    uv run stylebrain track-pin CLIP --out OUT --box 0.3,0.4,0.3,0.2 --card SCREEN.png --fit fill --perspective
    uv run stylebrain paint-out CLIP --out OUT --box 0.7,0.05,0.25,0.08 [--track]
    uv run stylebrain rapid-montage CLIP CLIP CLIP --out OUT --music SONG [--slow-every 4]
    uv run stylebrain crosscut A B --out OUT --every 1.5 [--sound both]
    uv run stylebrain interrupts CLIP --out OUT --every 3 [--fusion FILE.setting]

`track-pin` follows corners on the surface (re-finding fresh ones as they run out) and fits shift, turn and scale
each frame; `--perspective` fits a full homography for screens filmed at an angle. `--path FILE` saves the corners
per frame. It is a 2D planar track, not a 3D camera solve. Keyframe presets push-emotion, crane-up, tilt-reveal and
orbit-fake do DM reel #33's camera moves on footage already shot.

## From the burner (round 97)

- `vfx --effect depthflash` (_logans_lens): the shot flips into a tinted depth map on the beat. There is no depth
  model here: the map is him (person mask) nearest, then lower frame nearer than the top. Resolve's Depth Map
  (Studio) is the real one; the printed recipe says how.
- `fx --preset bw-halation` (canyonahika): black and white, strong halation, softened.
- `keyframe --preset flash-whip --next B` (studioznaak): a white flash right before the whip.
- `rapid-montage --frames 3 --zoom-out 1.5` (miracampschool): one smooth zoom-out across many 3-frame cuts.

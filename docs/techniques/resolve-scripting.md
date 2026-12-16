# What Resolve's scripting can and can't do for cutting

Round 18. Sources:

- The Resolve scripting API README (community mirror,
  resolvedevdoc.readthedocs.io, "Updated as of 29 March 2022"). The copy that
  ships with Resolve under Developer/Scripting is the current one.
- The same site's TimelineItem property list.
- A user-kept list of undocumented calls on the Blackmagic forum
  (viewtopic p=906257, 2020 to 2023; not official).

This is why the editor works the way it does. Every build makes a new
timeline from the edit list, and anything the API can't set is baked into a
new clip first.

## What the API can do (and the editor uses)

| need | API call | where the editor uses it |
|---|---|---|
| place pieces of a clip on a track at a frame | `MediaPool.AppendToTimeline([{mediaPoolItem, startFrame, endFrame, mediaType, trackIndex, recordFrame}])`. The README lists the first four; `trackIndex` and `recordFrame` are undocumented but work. | `resolve_builder._build_once`: the main track, J and L cut audio on A1, overlays on V2 and up |
| picture and sound apart (J and L cuts) | `mediaType` 1 for video, 2 for audio | `edit.audio_ranges()` |
| framing, punch-ins, vertical crops | `TimelineItem.SetProperty` with `ZoomX` and `ZoomY` (0 to 100), `Pan` (±4× width), `Tilt` (±4× height), plus `RotationAngle`, `Crop*` and `FlipX/Y` | `_apply_framing` (from `reframe`) |
| markers with notes | `Timeline.AddMarker(frame, colour, name, note, duration, customData)` | chapters, review notes (`resolve_notes`), his own markers read back |
| a colour look | a LUT set on the clip | `_apply_look` |
| how slow motion is made, *if* a clip is retimed | `RetimeProcess`: nearest, frame blend or optical flow; plus `MotionEstimation` | not needed, because speed is baked (below) |
| how an overlay blends | `CompositeMode` (about 40 modes) and `Opacity` (0 to 100) | overlays come with their own alpha |
| a zoom move's easing | `DynamicZoomEase`: linear, in, out, in and out | not used; punch-ins are baked or static |
| clip labels | `SetClipColor`, `AddFlag` | not used |

## What the API can't do, and the workaround

| can't | so the editor | command |
|---|---|---|
| change a clip's speed or add a speed ramp | renders the piece at its new speed with ffmpeg and places the new clip | `speed` (`speed.py`, ramps in and out) |
| add a transition (dissolve, whip, zoom blur) | renders the transition over the cut as a new clip | `transition` (`transitions.py`), and `wipe` overlays from the arsenal |
| set clip volume, keyframes or fades | mixes sound effects and music to a file and places it on A2 and up; the bed is lowered under speech in the mix | `sfx`, `music` |
| edit a Fusion title's text from outside | renders titles and captions as transparent video (HTML to alpha) and places them as overlays | `render.py`, `textfx`, `looks` |
| run Fairlight effects (Voice Isolation, Dialogue Leveler) | does the voice clean-up in ffmpeg on export | `export --voice-chain` (round 11); in Resolve, by hand |

`InsertFusionTitleIntoTimeline`, `CreateFusionClip` and `AddFusionComp` do
exist, so a Fusion comp can be added. But setting its text and animation
means driving Fusion's own scripting inside the comp. Rendered overlays stay
the same in Resolve and in `export`, so they are the safer route.

## What this means for Michael

- Anything baked (speed, transitions, mixes) shows in Resolve as its own clip.
  To change it, change the edit list and rebuild, rather than dragging in
  Resolve. CLAUDE.md's first rule exists for this reason.
- Fine adjustments by hand in Resolve stay his: Fairlight, Fusion, a retime
  with optical flow on one clip. `build` warns if a timeline was changed by
  hand before it rebuilds.

## Ideas this opens up (not built, his call)

- Colour the baked clips (`SetClipColor`), for example orange for speed and
  purple for transitions, so he can see at a glance what the editor
  rendered.
- Set `RetimeProcess` to optical flow when he retimes a clip by hand that was
  filmed at 30 fps (see [speed-ramps.md](speed-ramps.md) on when slow motion
  needs it).

## The house look

Pixel battle transitions and text boxes are always rendered overlays at the
frame size, so they look the same in Resolve and in the exported file. A
Fusion title rebuilt inside Resolve would need its own pixel font and stepped
animation set up by hand. If an overlay is ever scaled in Resolve, pick its sharpest
`ResizeFilter` (check the list in his version) so the pixels stay hard.

## What changed since the 2022 README (round 30, 30 Nov 2026)

Source: an unofficial mirror of the current README (wheheohu.github.io/bmd_doc,
"Version: 21.2", with a "New in" heading per release) and a copy of the 21.0.4
README (gist by X-Raym, "Last Updated: 24 Jul 2026"). Not checked on his Mac
yet: run `uv run stylebrain resolve-api` there with a timeline open and it
lists which of these calls his Resolve has.

Several things the table above says the API can't do now have calls:

| was a workaround | new call | added in |
|---|---|---|
| speed baked with ffmpeg (`speed`) | `TimelineItem.SetSpeed({speedOptions})`, `GetSpeed()` | 21.1 |
| transitions rendered as new clips (`transition`) | `TimelineItem.AddTransition({transitionOptions})` | 21.1 |
| fades only in the mix | `TimelineItem.SetFades({FadeIn, FadeOut})`, in frames | 21.1 |
| Voice Isolation by hand | `Timeline.SetVoiceIsolationState(track, {isEnabled, amount 0 to 100})` | 20.1 (track, not clip) |
| loudness only on export | `Timeline.NormalizeAudioLevel([items], {options})`; `TimelineItem.AnalyzeAudioLevels(standard)` reads it | 21.1, 21.1.2 |
| Fusion and Fairlight effects by hand | `TimelineItem.AddEffect(category, id)` with "fusion", "ofx" or "audio"; `GetEffects`, `DeleteEffects` | 21.1.2 |
| pause removal in our transcript | `TimelineItem.RippleDeleteSilence({options})` | 21.1.2 |

Also new: `Timeline.DetectSceneCuts()`, `CreateSubtitlesFromAudio()`,
`DeleteGaps()`, `MoveItems()`, `ExportFrame()` and `ExportThumbnails()`;
`TimelineItem.SetPosition()`, `SetLeftOffset()`/`SetRightOffset()`,
`CopyAttributes()`, `CreateMagicMask("F"|"B"|"BI")`, `SmartReframe()`,
`Stabilize()`, `ApplyAutoColor()` (21.2). `GetProperty`/`SetProperty` are
deprecated since 21.1 in favour of `GetProperties`/`SetProperties`.

Still missing: no call sets a clip's volume or keyframes a level, so the
sound-effect and music mixes stay on A2 and up. The keys inside
`speedOptions` and `transitionOptions` were not on the pages read, so
whether a ramp (speed changing inside a clip) can be set is unknown.

What it would change, once his version is known (not built, his call):

- Native speed and transitions would stay editable in Resolve (drag the
  speed point, swap the dissolve) instead of arriving as a baked clip. Baked
  clips still match `export` exactly, which native ones would not, so the
  switch would need `export` to read the same settings.
- `CreateMagicMask` could make the person matte for the depth grade inside
  Resolve, which he asked for in the colour-grade direction.
- The pixel look stays rendered either way: a native dissolve is the wrong
  look for a battle transition.

## The option keys (round 31, 30 Nov 2026)

Source: the same 21.2 mirror's settings pages (Speed Options, Transition
Options, Fade Info, Remove Silence Options, Normalize Audio Options). The
Timeline Item Properties page has a broken link, so the volume question is
still open.

| call | keys |
|---|---|
| `SetSpeed` | `Percentage` (float, 110.0 = 110%, 0.0 freezes), `PitchCorrection`, `StretchKeyframesToFit`, `RippleTimeline` (bools) |
| `AddTransition` | `type` (for example "Cross Dissolve"; no list of names), `category` ("simple", "fusion", "ofx", "audio"), `position` ("start", "end"), `alignment` ("left", "center", "right"), `duration` (frames, worked out when left out) |
| `SetFades` | `FadeIn`, `FadeOut` (whole frames; the video or audio fader, by the item's type) |
| `RippleDeleteSilence` | `threshold` (dB, -100 to 10, default -25), `preHead`, `postTail` (frames, default 0), `minimumToStrip` (frames, default one second), `crossFadeAudio` |
| `NormalizeAudioLevel` | `normalizationMode` (names from `GetNormalizeAudioModes()`; default "Sample Peak Program"), `targetLevel` (dBFS), `targetLoudness` (LKFS), `setLevelMode` (relative or independent) |

What it settles:

- **Speed ramps stay baked.** `SetSpeed` takes one percentage for the whole
  clip, with no speed points and no retime-process key. A ramp (fast to slow
  inside one shot, [speed-ramps.md](speed-ramps.md)) can only come from
  `speed` rendering it, or from splitting the clip into pieces at different
  speeds, which jumps instead of easing. A plain constant slow-motion piece
  could be set natively.
- **Native dissolves are possible, house transitions are not.** A "simple"
  cross dissolve can be placed with a frame length and alignment. The pixel
  battle transitions, whips and glitches stay rendered.
- **Resolve's silence cut works on level, ours on words.** It strips
  anything under -25 dB that lasts a second or more, with no padding unless
  set. The editor cuts gaps between transcribed words (0.35 to 0.6 s by
  preset, padded 0.12 s), so Resolve's default would leave the shorter
  pauses the presets cut. To use Resolve's beside it, set `minimumToStrip` to the
  preset's gap in frames (about 11 to 18 at 30 fps) and `preHead`/`postTail`
  to 4 frames (0.12 s at 30 fps) so the two agree.
- **Loudness:** `targetLoudness` -14 with a loudness mode would match
  `export`'s -14 LUFS, but the mode names have to be read from his Resolve.

## Next to check

- Run `stylebrain resolve-api` on the Mac to learn his version and which
  calls exist; then read `speedOptions` and `transitionOptions` in the README
  that ships with it (Developer/Scripting/README.txt).

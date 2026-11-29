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

## Next to check

- The README that ships with his Resolve Studio version on the Mac, for calls
  added since 2022 (for example in Resolve 19 and 20).

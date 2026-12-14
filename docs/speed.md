# Speed: render scripts that do not keep Michael waiting

Michael edits on an M4 Max (16 cores, ProRes hardware). The talking-head reels were slow because of how the
render scripts were written, not because of the Mac:

- **Every frame on one core.** The cut-out, pop-up, caption and background scripts worked out one frame
  at a time in Python. One core of sixteen did the work.
- **Every round renders everything again.** One moved pop-up re-rendered all 75 seconds of every layer.
- **The 4K camera files were decoded from the start, whole, every time.** His Sony files are 4K 10-bit
  4:2:2 H.264 at 140 Mbit/s. The Mac's video hardware does not decode that format, so it is software
  only. `prep.py` decoded both files in full (5 minutes of 4K) to keep the 75 seconds it used, and did
  it again on every round of fixes.

`src/stylebrain/fastio.py` holds the fixes. A render script for a reel should use them like this.

## The rules

1. **Time every step.** Wrap each step in `fastio.timed("step name", REEL / "timings.jsonl")`. Running
   `python -m stylebrain.fastio timings REEL/timings.jsonl` lists the steps, slowest first. Before saying a
   step is slow, look up its time there.
2. **Render frames in parallel, in chunks, with a key.** Do the setup once (load footage, fonts, cards,
   the matte) and write the frame function as `frame(i)`. Then call
   `fastio.render_frames(frame, N, out, FPS, W, H, key=...)`. The function forks one worker per core,
   so `frame` can use the script's globals. Each two-second chunk goes into its own short file, and the
   chunks are joined without re-encoding.
   - `key(i0, i1)` returns what those frames depend on: the cues on screen then, the words, the
     settings. A chunk whose key has not changed is reused from the last run. So a fix to one pop-up
     re-renders about two seconds of that layer.
   - Keep the key honest. If a frame depends on something the key leaves out, an old chunk comes back.
     When unsure, put the whole setting in the key. A script that edits its own constants should put
     them in the key too (for example `key=lambda a, b: [CUES_ON(a, b), ZOOM, FACE_Y]`).
   - In the frame function, turn off OpenCV's own threads (`render_frames` does this per worker).
     Sixteen workers that each start sixteen threads are slower, not faster.
3. **Make a mezzanine of the camera file once.** `fastio.mezzanine(SRC, REEL / "mezz", width=..., height=...)`
   makes an intra-frame ProRes 422 HQ copy at the size the script really uses, using the ProRes hardware.
   It is made once and reused while the camera file is unchanged. Later steps read the copy.
4. **Read only what a piece uses.** Use `fastio.seek_input(path, start, end)` as that piece's input,
   instead of `-i whole_file` followed by `trim`. With a mezzanine the seek is instant.
5. **Get the sound from the wav files.** The script that cuts the voice should read `audio/CLIP.wav`, not the
   camera file.
6. **Draft first, then full size.** When `STYLEBRAIN_DRAFT=1` is set, `fastio.draft()` is true and
   `fastio.size(W, H)` returns half size. Render the look-see rounds in draft. Render the 1080x1920 layers
   once he likes the edit, and before export. Never export a draft layer: the layer's size in Resolve shows
   whether it is one.
7. **ProRes 4444 through `fastio.alpha_codec()`.** It uses the hardware ProRes encoder when ffmpeg has one.
   ffmpeg first converts the frame to BT.709 YUV itself, because given RGB the hardware encoder uses the
   wrong matrix and colours shift. Otherwise it falls back to `prores_ks`.
8. **Do not run two heavy renders at once on his Mac.** Each one already uses every core. Run the next
   step when the last one ends.

## HTML animations

`render.render_html` splits a long animation into stretches. Each stretch runs in its own headless
browser (up to 8 at once), and the stretches are joined without re-encoding. Set
`STYLEBRAIN_RENDER_WORKERS=1` to use a single browser.

## A frame loop before and after

```python
# before: one core, all frames every time
for i in range(N):
    enc.stdin.write(draw(i).tobytes())

# after: every core; only chunks whose cues changed
from stylebrain import fastio
def on_screen(a, b):
    return [c[:2] for c in CUES if c[0] < b / FPS and c[1] > a / FPS]
with fastio.timed("graphics", HERE / "timings.jsonl"):
    fastio.render_frames(draw, N, HERE / "layers/v2_behind.mov", FPS, W, H,
                         key=lambda a, b: [on_screen(a, b), CARD_SCALE, CX, CY])
```

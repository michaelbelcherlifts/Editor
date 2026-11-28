# Signature look research (28 Nov 2026)

`reel-frames.json`: per-frame colour measurements of the latest 11 Instagram reels of
Blaze Kennedy (@blazekennedy) and Dylan Turner (@dt.1k), read signed out in the browser pane
from the playing `<video>` through a 270 px canvas, about one frame a second (first 18-45 s).

Each row: `[t, mean luma, p01, p05, p50, p95, p99, saturation, warmth (R-B), green-magenta,
shadow RGB, mid RGB, highlight RGB, shadow share, highlight share, vignette (corner/centre luma),
grain (flat-area residual x1000), 12 hue bins of saturated pixels]`.

Letterboxed and screen-recording frames pull Blaze's medians down; `vig` is unreliable on
letterboxed frames (corners are bars). Summary and the looks drawn from it: `docs/signature-look.md`.

// Does the middle of the frame pop against the edges? (colour, docs/techniques/colour.md, round 88)
// Run in a YouTube /shorts/ or Instagram /reel/ page in the browser pane: cpstart(maxSec); poll __cp.done;
// then cpana(). Self-contained. About 8 frames a second are drawn at 72x128. For each, the middle (an oval
// out to half way to the edges, about 20% of the frame) and the rim (beyond 90% of the way: the corners and
// edges, about 35%) are compared: brightness as stops (log2 of mean luma, middle over rim; above 0 means the
// middle is brighter, as with a vignette or a lit subject) and saturation (HSV, middle minus rim).
// Black bars (rows whose mean luma is under 6/255 through the video) are left out of the rim.
window.cpstart = async function (maxSec) {
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0);
  window.__cp = { rows: [], done: false, err: null, dur: v.duration };
  const W = 72, H = 128, c = document.createElement('canvas'); c.width = W; c.height = H;
  const x = c.getContext('2d', { willReadFrequently: true });
  let last = -1;
  v.loop = false; v.muted = true; v.playbackRate = 1; v.pause(); v.currentTime = 0;
  await new Promise(r => setTimeout(r, 400)); await v.play();
  const ch = new MessageChannel(), end = Math.min(v.duration, maxSec || 999) - 0.05;
  const step = () => {
    try {
      const t = v.currentTime;
      if (t - last >= 0.12) {
        last = t; x.drawImage(v, 0, 0, W, H); const p = x.getImageData(0, 0, W, H).data;
        const Y = new Float32Array(W * H), S = new Float32Array(W * H);
        for (let i = 0; i < W * H; i++) {
          const r = p[4 * i], g = p[4 * i + 1], b = p[4 * i + 2], mx = Math.max(r, g, b), mn = Math.min(r, g, b);
          Y[i] = 0.2126 * r + 0.7152 * g + 0.0722 * b; S[i] = mx ? (mx - mn) / mx : 0;
        }
        __cp.rows.push({ t, Y, S });
      }
    } catch (e) { __cp.err = String(e); }
    if (v.currentTime < end && !v.ended) ch.port2.postMessage(0); else { __cp.done = true; v.pause(); }
  };
  ch.port1.onmessage = step; ch.port2.postMessage(0);
};
window.cpana = function () {
  const W = 72, H = 128, R = __cp.rows;
  const rowMean = new Float32Array(H);
  R.forEach(f => { for (let y = 0; y < H; y++) { let s = 0; for (let x = 0; x < W; x++) s += f.Y[y * W + x]; rowMean[y] += s / W / R.length; } });
  const bar = y => rowMean[y] < 6;
  const kept = []; for (let y = 0; y < H; y++) if (!bar(y)) kept.push(y);
  const top = kept[0] || 0, bot = kept[kept.length - 1] || H - 1, cy = (top + bot) / 2, hy = (bot - top + 1) / 2;
  const zone = new Int8Array(W * H);   // 1 middle, 2 rim, 0 between or bar
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    if (bar(y)) continue;
    const r = Math.hypot((x + 0.5 - W / 2) / (W / 2), (y + 0.5 - cy) / hy);
    zone[y * W + x] = r < 0.5 ? 1 : r > 0.9 ? 2 : 0;
  }
  const stops = [], sat = [], lum = [];
  R.forEach(f => {
    let ym = 0, yr = 0, sm = 0, sr = 0, nm = 0, nr = 0, ya = 0, na = 0;
    for (let i = 0; i < W * H; i++) {
      if (zone[i] === 1) { ym += f.Y[i]; sm += f.S[i]; nm++; } else if (zone[i] === 2) { yr += f.Y[i]; sr += f.S[i]; nr++; }
      if (!bar(Math.floor(i / W))) { ya += f.Y[i]; na++; }
    }
    ym /= nm; yr /= nr;
    if (ym > 4 && yr > 4) { stops.push(Math.log2(ym / yr)); sat.push(sm / nm - sr / nr); lum.push(ya / na / 255); }
  });
  const q = (a, p) => { const s = [...a].sort((x, y) => x - y); return s.length ? +s[Math.min(s.length - 1, Math.floor(p * s.length))].toFixed(3) : null; };
  return {
    dur: +(+__cp.dur).toFixed(1), frames: R.length, used: stops.length, barRows: H - kept.length,
    stops: { med: q(stops, 0.5), p25: q(stops, 0.25), p75: q(stops, 0.75) },
    satDiff: { med: q(sat, 0.5), p25: q(sat, 0.25), p75: q(sat, 0.75) },
    brightness: q(lum, 0.5),
  };
};

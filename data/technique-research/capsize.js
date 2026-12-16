// Caption size on a reference Short: how tall the letters are and how wide a caption line runs.
// Paste into a YouTube /shorts/ page in the browser pane, look at a frame to find the caption band, then:
//   await csrun([0.38, 0.47], 12)     band as fractions of the height from the top, frames to read
// Seeks to `n` frames spread over the Short (paused), draws each 360 px wide and finds text pixels inside the
// band with capword.js's colour-agnostic rule, reaching 6 px at this width (3 px at capword's 160): the brightest
// channel stands out from both sides
// (bright fill with a dark outline, or dark letters on a light box). Rows with 3 or more text pixels make up
// the line; the tallest run of such rows is the letter height (cap height for capitals, more with
// descenders); the line width is the span of the densest cluster of text columns (gaps up to 18 px, a word space, bridged),
// so lights and clothes elsewhere in the band drop out.
// Frames with fewer than 40 text pixels in the band (no caption showing) are skipped.
// Reported: median letter height as a share of the frame height, median line width as a share of the frame
// width, how many lines, and how many frames had a caption.
// Test (headless, "HEAVY SQUAT" in yellow Anton with a black outline over noise, beside a white box): letter
// height 0.080 of the frame (fill alone 0.082), line width 0.74 (fill alone 0.73).
// Check: csdraw(t, band) draws the frame with the measured box, for a screenshot.
window.csmeasure = function (v, band, W) {
  W = W || 360; const H = Math.round(W * v.videoHeight / v.videoWidth);
  const c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d', { willReadFrequently: true });
  x.drawImage(v, 0, 0, W, H); const d = x.getImageData(0, 0, W, H).data, n = W * H, V = new Uint8Array(n);
  for (let i = 0, j = 0; j < n; i += 4, j++) V[j] = Math.max(d[i], d[i + 1], d[i + 2]);
  const y0 = Math.round(band[0] * H), y1 = Math.round(band[1] * H), hit = [];
  for (let y = y0; y < y1; y++) for (let xx = 6; xx < W - 6; xx++) {
    const j = y * W + xx, v0 = V[j]; if (v0 <= 190 && v0 >= 70) continue; const lit = v0 > 190;
    let l = 0, r = 0;
    for (let k = 1; k <= 6; k++) { if (lit ? V[j - k] < 90 : V[j - k] > 190) l = 1; if (lit ? V[j + k] < 90 : V[j + k] > 190) r = 1; }
    if (l && r) hit.push([xx, y]);
  }
  if (hit.length < 40) return null;
  // the caption is the densest cluster of columns (gaps of up to 18 px, a word space, are bridged); lights,
  // shirts and gym kit elsewhere in the band are left out
  const colN = new Array(W).fill(0); for (const [xx] of hit) colN[xx]++;
  let best = null, a = -1, last = -99, sum = 0;
  for (let xx = 0; xx <= W; xx++) {
    const on = xx < W && colN[xx] >= 2;
    if (on) { if (a < 0 || xx - last > 18) { if (a >= 0 && (!best || sum > best[2])) best = [a, last, sum]; a = xx; sum = 0; } last = xx; sum += colN[xx]; }
  }
  if (a >= 0 && (!best || sum > best[2])) best = [a, last, sum];
  if (!best || best[2] < 40) return null;
  const [x0, x1] = best, rows = new Array(y1 - y0).fill(0);
  for (const [xx, y] of hit) if (xx >= x0 && xx <= x1) rows[y - y0]++;
  const runs = []; let s = -1;
  for (let i = 0; i <= rows.length; i++) { const on = i < rows.length && rows[i] >= 3; if (on && s < 0) s = i; if (!on && s >= 0) { if (i - s >= 2) runs.push([s, i]); s = -1; } }
  if (!runs.length) return null;
  // join runs split by a row or two (the bar of an E, a thin stroke)
  const lines = [runs[0].slice()];
  for (const r of runs.slice(1)) { if (r[0] - lines.at(-1)[1] <= 2) lines.at(-1)[1] = r[1]; else lines.push(r.slice()); }
  const tall = Math.max(...lines.map(r => r[1] - r[0]));
  return { h: tall / H, w: (x1 - x0 + 1) / W, lines: lines.length, box: [x0, y0 + lines[0][0], x1, y0 + lines.at(-1)[1]], W, H };
};
window.csrun = async function (band, n) {
  n = n || 12; const v = [...document.querySelectorAll('video')].find(x => x.duration > 0 && x.videoHeight > 0); v.pause();
  const seek = t => new Promise(r => { v.addEventListener('seeked', r, { once: true }); v.currentTime = t; });
  const got = [];
  for (let i = 0; i < n; i++) { const t = v.duration * (i + 0.5) / n; await seek(t); const m = csmeasure(v, band); if (m) got.push({ t: +t.toFixed(1), ...m }); }
  const med = a => { const s = [...a].sort((p, q) => p - q); return s.length ? s[s.length >> 1] : null; };
  return { frames: n, withCaption: got.length, letterHeight: +(med(got.map(g => g.h)) || 0).toFixed(3),
    lineWidth: +(med(got.map(g => g.w)) || 0).toFixed(2), lines: med(got.map(g => g.lines)),
    each: got.map(g => [g.t, +g.h.toFixed(3), +g.w.toFixed(2), g.lines]) };
};
window.csdraw = async function (t, band) {
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0); v.pause();
  await new Promise(r => { v.addEventListener('seeked', r, { once: true }); v.currentTime = t; });
  const m = csmeasure(v, band), W = 360, H = Math.round(W * v.videoHeight / v.videoWidth);
  const c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d'); x.drawImage(v, 0, 0, W, H);
  x.strokeStyle = '#0f0'; x.strokeRect(0, band[0] * H, W, (band[1] - band[0]) * H);
  if (m) { x.strokeStyle = '#f0f'; x.strokeRect(m.box[0], m.box[1], m.box[2] - m.box[0], m.box[3] - m.box[1]); }
  document.getElementById('__cs')?.remove(); c.id = '__cs';
  Object.assign(c.style, { position: 'fixed', left: '0', top: '0', zIndex: 99999 }); document.body.appendChild(c);
  return m;
};

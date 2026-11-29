// Which way does the picture travel either side of each cut? (match cuts, docs/techniques/match-cuts.md)
// Paste into a YouTube /shorts/ page in the browser pane and run: dirstart(maxSec); then poll
// __dir.done and call dirana(). Self-contained (no avsync needed).
// Each frame is drawn at 72x128 and kept only as its column and row brightness profiles. The
// shift of the picture over two frames is the offset that best lines the profiles up (dx from
// columns, dy from rows); a best match under 0.9 correlation counts as no shift. A side "travels" when it shifts at least 1 px; across a cut the travel
// "carries" (cosine >= 0.7) or "flips" (<= -0.7), as in stylebrain.cutflow. Chance: the same
// cosine with each cut's after-side paired with another cut's.
window.dirstart = async function (maxSec) {
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0);
  window.__dir = { rows: [], done: false, err: null };
  const W = 72, H = 128, c = document.createElement('canvas'); c.width = W; c.height = H;
  const x = c.getContext('2d', { willReadFrequently: true });
  let prev = null, lastT = -1, maxT = 0;
  v.loop = false; v.muted = true; v.playbackRate = 1; v.pause(); v.currentTime = 0;
  await new Promise(r => setTimeout(r, 400)); await v.play();
  const ch = new MessageChannel(), end = Math.min(v.duration, maxSec || 999) - 0.05;
  const step = () => {
    try {
      const t = v.currentTime;
      if (t !== lastT) {
        x.drawImage(v, 0, 0, W, H); const p = x.getImageData(0, 0, W, H).data;
        const g = new Float32Array(W * H); for (let i = 0; i < W * H; i++) g[i] = (p[4 * i] + p[4 * i + 1] + p[4 * i + 2]) / 3;
        const col = new Float32Array(W), row = new Float32Array(H);
        for (let yy = 0; yy < H; yy++) for (let xx = 0; xx < W; xx++) { const q = g[yy * W + xx]; col[xx] += q / H; row[yy] += q / W; }
        let d = 0; if (prev) { for (let i = 0; i < g.length; i++) d += Math.abs(g[i] - prev[i]); d /= g.length; }
        if (t < maxT - 1) { __dir.done = true; v.pause(); return; }
        maxT = Math.max(maxT, t); lastT = t;
        // the loop runs many times a video frame: keep a sample only when a new picture arrived
        if (!prev || d > 0.05) __dir.rows.push({ t: +t.toFixed(3), d: +d.toFixed(2), col, row });
        prev = g;
      }
    } catch (e) { __dir.err = String(e); }
    if (v.currentTime < end && !v.ended) ch.port2.postMessage(0); else { __dir.done = true; v.pause(); }
  };
  ch.port1.onmessage = step; ch.port2.postMessage(0);
};
window.dirshift = function (a, b, maxS) {
  // the offset s that best matches b[i] to a[i - s]: positive s means the picture moved right/down
  const n = a.length, ma = a.reduce((p, q) => p + q, 0) / n, mb = b.reduce((p, q) => p + q, 0) / n;
  let best = 0, bv = -Infinity;
  for (let s = -maxS; s <= maxS; s++) {
    let num = 0, da = 0, db = 0;
    for (let i = Math.max(0, s); i < Math.min(n, n + s); i++) { const u = a[i - s] - ma, w = b[i] - mb; num += u * w; da += u * u; db += w * w; }
    const r = num / Math.sqrt(da * db + 1e-9); if (r > bv) { bv = r; best = s; }
  }
  // a weak best match means the profile changed rather than slid: no reliable shift
  return bv >= 0.9 ? best : 0;
};
window.dirana = function () {
  const fr = __dir.rows.slice(1), ds = fr.map(r => r.d).sort((a, b) => a - b), med = ds[Math.floor(ds.length / 2)] || 1;
  const th = Math.max(7, med * 6), cuts = [];
  for (let i = 1; i < fr.length - 1; i++)
    if (fr[i].d > th && fr[i].d >= fr[i - 1].d && fr[i].d >= fr[i + 1].d && (!cuts.length || fr[i].t - fr[cuts.at(-1)].t > 0.25)) cuts.push(i);
  const vec = (i, j) => [dirshift(fr[i].col, fr[j].col, 8), dirshift(fr[i].row, fr[j].row, 8)];
  const sides = cuts.filter(i => i >= 4 && i + 3 < fr.length).map(i => ({ t: fr[i].t, before: vec(i - 4, i - 1), after: vec(i, i + 3) }));
  const cos = (a, b) => { const na = Math.hypot(...a), nb = Math.hypot(...b); return na < 1 || nb < 1 ? null : (a[0] * b[0] + a[1] * b[1]) / (na * nb); };
  const kind = c => c === null ? '' : c >= 0.7 ? 'carries' : c <= -0.7 ? 'flips' : '';
  const rows = sides.map(s => ({ t: s.t, before: s.before, after: s.after, way: kind(cos(s.before, s.after)) }));
  const both = rows.filter(r => Math.hypot(...r.before) >= 1 && Math.hypot(...r.after) >= 1);
  let cc = 0, cf = 0, cn = 0;
  for (let i = 0; i < sides.length; i++) for (let j = 0; j < sides.length; j++) if (i !== j) {
    const k = kind(cos(sides[i].before, sides[j].after)); if (cos(sides[i].before, sides[j].after) === null) continue;
    cn++; if (k === 'carries') cc++; if (k === 'flips') cf++;
  }
  return {
    frames: fr.length, cuts: rows.length, bothTravel: both.length,
    carries: rows.filter(r => r.way === 'carries').length, flips: rows.filter(r => r.way === 'flips').length,
    carriesShareOfTravel: both.length ? +(rows.filter(r => r.way === 'carries').length / both.length).toFixed(2) : null,
    chanceCarries: cn ? +(cc / cn).toFixed(2) : null, chanceFlips: cn ? +(cf / cn).toFixed(2) : null,
    rows: rows.map(r => `${r.t}:${r.before.join(',')}>${r.after.join(',')}${r.way ? ' ' + r.way : ''}`),
  };
};

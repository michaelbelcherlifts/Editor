// Text build and hold: how on-screen text appears, how long it stays whole, and how it leaves.
// Paste into a YouTube /shorts/ page in the browser pane, then:
//   thstart(maxSec)   plays once, muted; every frame keeps a text mask (bright low-saturation pixels with
//                     dark pixels on both sides within 3 px, the creator-study detector) on a 160 px wide copy
//   thana()           once __th.done: text blocks, build time, whole-text hold, how each ends
// Text pixels count only when they held still for 2 frames (moving shirt prints and edges drop out).
// Runs: frames joined while the mask overlaps the last frame (IoU >= 0.75); runs under 0.07 s (2 frames) are noise.
// Two runs belong to one block when the second keeps >= 80% of the first and adds to it (words popping in).
// A block's build is the time until its last addition; its hold is the time it then stays whole.
// Round 82: thstart(maxSec, true) uses a colour-blind mask for coloured and neon text: any pixel brighter than 150
// with a pixel at least 70 darker within 3 px on both sides (a bright stroke on a darker ground, whatever its hue).
window.thstart = async function (maxSec, any) {
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0);
  window.__th = { fr: [], done: false, dur: v.duration };
  const vw = v.videoWidth, vh = v.videoHeight, W = 160, H = Math.max(16, Math.round(160 * vh / vw));
  const c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d', { willReadFrequently: true });
  const g = document.createElement('canvas'); g.width = 54; g.height = 96; const gx = g.getContext('2d', { willReadFrequently: true });
  let pg = null, hist = [], lastT = -1, maxT = 0;
  v.loop = false; v.muted = true; v.playbackRate = 1; v.pause(); v.currentTime = 0;
  await new Promise(r => setTimeout(r, 400)); await v.play();
  const end = Math.min(v.duration, maxSec || 999) - 0.05, ch = new MessageChannel();
  const step = () => {
    const t = v.currentTime;
    if (t !== lastT) {
      if (t < maxT - 1) { __th.done = true; v.pause(); return; }
      maxT = Math.max(maxT, t); lastT = t;
      x.drawImage(v, 0, 0, W, H); const d = x.getImageData(0, 0, W, H).data, n = W * H;
      const L = new Float32Array(n), ok = new Uint8Array(n);
      for (let i = 0, j = 0; j < n; i += 4, j++) { const r = d[i], gg = d[i + 1], b = d[i + 2]; L[j] = .2126 * r + .7152 * gg + .0722 * b;
        ok[j] = any ? (L[j] > 150 ? 1 : 0) : (L[j] > 200 && Math.max(r, gg, b) - Math.min(r, gg, b) < 50) ? 1 : 0; }
      const m = [];
      for (let y = 0; y < H; y++) for (let xx = 3; xx < W - 3; xx++) { const j = y * W + xx; if (!ok[j]) continue;
        let l = 0, rr = 0; for (let k = 1; k <= 3; k++) { const lo = any ? L[j] - 70 : 80; if (L[j - k] < lo) l = 1; if (L[j + k] < lo) rr = 1; } if (l && rr) m.push(j); }
      gx.drawImage(v, 0, 0, 54, 96); const gd = gx.getImageData(0, 0, 54, 96).data, gr = new Float32Array(54 * 96);
      for (let i = 0; i < gr.length; i++) gr[i] = (gd[i * 4] * 3 + gd[i * 4 + 1] * 6 + gd[i * 4 + 2]) / 10;
      let cut = 0, dd = 0;
      if (pg) { let s = 0; for (let i = 0; i < gr.length; i++) s += Math.abs(gr[i] - pg[i]); s /= gr.length; dd = s;
        const med = hist.length ? [...hist].sort((a, b) => a - b)[hist.length >> 1] : s;
        if (hist.length >= 5 && s >= 9 && s > 6 * med) cut = 1; hist.push(s); if (hist.length > 30) hist.shift(); }
      // round 99: YouTube moves currentTime between frames, so the same picture came back up to ten times
      // ("fps" 243) and the 2-frame stillness test meant a few milliseconds. Keep a row only for a new
      // picture, or every 1/30 s when the picture is truly still.
      if (pg && dd < 0.05 && t - (__th.lastKept || 0) < 1 / 30) { ch.port2.postMessage(0); return; }
      __th.lastKept = t; pg = gr; __th.fr.push({ t: +t.toFixed(3), m, cut, d: +dd.toFixed(2) });
    }
    if (t >= end || v.ended) { __th.done = true; v.pause(); return; }
    ch.port2.postMessage(0);
  };
  ch.port1.onmessage = step; step(); return 'started';
};
window.thana = function (minPix) {
  const fr = __th.fr, MIN = minPix || 40, W = 160;
  // round 81: the rolling rule above over-counts when the page shows a frame more than once (Instagram:
  // 152 "cuts" on a reel with 19). Re-mark cuts with the creator-study rule used by avsync and direction.js:
  // a local peak of the picture change, above max(7, 6 x the median), at least 0.25 s after the last cut.
  if (fr.length > 2 && fr[1].d !== undefined) {
    const ds = fr.map(f => f.d).filter(d => d > 0.05).sort((a, b) => a - b), med = ds[ds.length >> 1] || 1, th = Math.max(7, med * 6);
    let last = -1; fr.forEach(f => { f.cut = 0; });
    for (let i = 1; i < fr.length - 1; i++)
      if (fr[i].d > th && fr[i].d >= fr[i - 1].d && fr[i].d >= fr[i + 1].d && (last < 0 || fr[i].t - fr[last].t > 0.25)) { fr[i].cut = 1; last = i; }
  }
  // keep only text pixels that were there (within 1 px) 1 and 2 frames earlier: drops moving prints and edges in the footage
  const raw = fr.map(f => new Set(f.m)); let j1 = 0, j2 = 0;
  const near = (s, j) => s.has(j) || s.has(j - 1) || s.has(j + 1) || s.has(j - W) || s.has(j + W);
  const pm = fr.map((f, i) => {
    while (j1 + 1 < i && fr[j1 + 1].t <= f.t - 0.033) j1++;
    while (j2 + 1 < i && fr[j2 + 1].t <= f.t - 0.066) j2++;
    return f.t - fr[j2].t < 0.06 ? f.m : f.m.filter(j => near(raw[j1], j) && near(raw[j2], j));
  });
  const S = (f, i) => pm[i].length >= MIN ? new Set(pm[i]) : null;
  const inter = (a, b) => { let k = 0; for (const j of a) if (b.has(j)) k++; return k; };
  const sets = fr.map(S);
  // runs of frames whose masks overlap frame to frame (or are both empty)
  const runs = []; let cur = { a: 0, text: !!sets[0] };
  for (let i = 1; i < fr.length; i++) {
    const p = sets[i - 1], q = sets[i]; let same;
    if (!p && !q) same = true; else if (!p || !q) same = false;
    else { const k = inter(p, q); same = k / (p.size + q.size - k) >= 0.75; }
    if (!same) { cur.b = i; runs.push(cur); cur = { a: i, text: !!q }; }
  }
  cur.b = fr.length; runs.push(cur);
  const T = i => i < fr.length ? fr[i].t : __th.fr[fr.length - 1].t + 1 / 30;
  const clean = []; // fold runs under 2 frames (0.07 s) into the run before
  for (const r of runs) { if (clean.length && T(r.b) - T(r.a) < 0.07) clean[clean.length - 1].b = r.b; else clean.push({ ...r }); }
  const merged = []; for (const r of clean) { const l = merged[merged.length - 1]; if (l && !l.text && !r.text) l.b = r.b; else merged.push(r); }
  const mid = r => sets[Math.min(r.b - 1, r.a + ((r.b - r.a) >> 1))] || sets[r.a];
  const cutNear = i => fr.slice(Math.max(0, i - 2), i + 3).some(f => f.cut);
  const blocks = []; let blk = null;
  for (let k = 0; k < merged.length; k++) {
    const r = merged[k]; if (!r.text) { if (blk) { blk.endHow = cutNear(r.a) ? 'cut' : 'clears'; blocks.push(blk); blk = null; } continue; }
    const s = mid(r);
    if (blk) { const p = blk.last, kept = p && s ? inter(p, s) / p.size : 0;
      if (kept >= 0.8 && s.size > p.size * 1.1) { blk.adds++; blk.lastAdd = T(r.a); blk.last = s; blk.end = T(r.b); continue; }
      blk.endHow = cutNear(r.a) ? 'cut' : 'replaced'; blocks.push(blk); }
    blk = { start: T(r.a), lastAdd: T(r.a), end: T(r.b), adds: 0, last: s };
  }
  if (blk) { blk.endHow = 'end'; blocks.push(blk); }
  const out = blocks.map(b => ({ start: +b.start.toFixed(2), build: +(b.lastAdd - b.start).toFixed(2), hold: +(b.end - b.lastAdd).toFixed(2), adds: b.adds, ends: b.endHow }));
  const done = out.filter(b => b.ends !== 'end'), holds = done.map(b => b.hold).sort((a, b) => a - b);
  const q = p => holds.length ? holds[Math.min(holds.length - 1, Math.floor(holds.length * p))] : null;
  const fps = fr.length / Math.max(0.01, fr[fr.length - 1].t - fr[0].t);
  return { frames: fr.length, fps: +fps.toFixed(1), cuts: fr.filter(f => f.cut).length, blocks: out.length,
    built: out.filter(b => b.adds).length, holdMedian: q(0.5), holdP10: q(0.1), under5of6: holds.filter(h => h < 5 / 6).length,
    endsOnCut: done.filter(b => b.ends === 'cut').length, textShare: +(sets.filter(Boolean).length / fr.length).toFixed(2), list: out };
};
// Round 82: a title held through the reel. thheld(p) counts how often each text pixel is on and returns the
// screen bands (top and bottom as % of the height, pixel count) where pixels are on in at least p of frames
// (default 0.8). Needs a few cuts: on a single locked-off shot, bright edges in the room hold as long as a title.
window.thheld = function (p) {
  p = p || 0.8; const fr = __th.fr, W = 160, cnt = new Map();
  fr.forEach(f => f.m.forEach(j => cnt.set(j, (cnt.get(j) || 0) + 1)));
  const held = [...cnt].filter(([j, c]) => c >= p * fr.length).map(([j]) => j), rows = {};
  held.forEach(j => { const y = Math.floor(j / W); rows[y] = (rows[y] || 0) + 1; });
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0), H = Math.round(160 * v.videoHeight / v.videoWidth);
  const bands = []; Object.keys(rows).map(Number).sort((a, b) => a - b).forEach(y => { const l = bands.at(-1); if (l && y - l[1] <= 3) l[1] = y; else bands.push([y, y]); });
  return bands.map(b => [+(b[0] / H * 100).toFixed(1), +(b[1] / H * 100).toFixed(1),
    held.filter(j => { const y = Math.floor(j / W); return y >= b[0] && y <= b[1]; }).length]).filter(b => b[2] >= 20);
};

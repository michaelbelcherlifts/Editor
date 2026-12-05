// Punch-ins: cuts where the next shot is the same picture, scaled up (or back out).
// Paste into a YouTube /shorts/ page in the browser pane, then:
//   pinstart(maxSec)   plays once, muted; at each cut compares the new frame with the last
//                      frame before it scaled 1.1x to 2x, anchored at the centre or any edge (and the reverse)
//   pinana()           once __pin.done: cuts, punch-ins, punch-outs, scales and timing
// A cut is a jump in picture change (6x the running median, at least 9 of 255 on a 54x96 grey thumbnail).
// On Instagram reel pages eval is blocked but a blob-URL script runs: keep this file in localStorage.__pincode and
// add it with a <script src=URL.createObjectURL(new Blob([code]))> on each reel (round 73).
window.pinstart = async function (maxSec) {
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0);
  window.__pin = { cuts: [], done: false, dur: v.duration };
  const W = 54, H = 96, mk = () => { const c = document.createElement('canvas'); c.width = W; c.height = H; return c; };
  const cur = mk(), prev = mk(), tmp = mk();
  const cx = cur.getContext('2d', { willReadFrequently: true }), px = prev.getContext('2d', { willReadFrequently: true }),
    tx = tmp.getContext('2d', { willReadFrequently: true });
  const grey = ctx => { const d = ctx.getImageData(0, 0, W, H).data, g = new Float32Array(W * H); for (let i = 0; i < g.length; i++) g[i] = (d[i * 4] * 3 + d[i * 4 + 1] * 6 + d[i * 4 + 2]) / 10; return g; };
  const err = (a, b, m) => { let s = 0, n = 0; for (let y = m; y < H - m; y++) for (let x = m; x < W - m; x++) { s += Math.abs(a[y * W + x] - b[y * W + x]); n++; } return s / n; };
  const scaled = (src, s, ox, oy) => { tx.clearRect(0, 0, W, H); tx.drawImage(src, (W - W * s) * ox, (H - H * s) * oy, W * s, H * s); return grey(tx); };
  const AN = [0, 0.5, 1];
  const SC = [1.1, 1.2, 1.3, 1.4, 1.5, 1.7, 2.0];
  let pg = null, lastT = -1, maxT = 0, hist = [];
  v.loop = false; v.muted = true; v.playbackRate = 1; v.pause(); v.currentTime = 0;
  await new Promise(r => setTimeout(r, 400)); await v.play();
  const ch = new MessageChannel(), end = Math.min(v.duration, maxSec || 999) - 0.05;
  const step = () => {
    const t = v.currentTime;
    if (t !== lastT) {
      if (t < maxT - 1) { __pin.done = true; v.pause(); return; }
      maxT = Math.max(maxT, t); lastT = t;
      cx.drawImage(v, 0, 0, W, H); const g = grey(cx);
      if (pg) {
        const d = err(g, pg, 0);
        if (d > 0) {
          const med = hist.length ? [...hist].sort((a, b) => a - b)[Math.floor(hist.length / 2)] : 3;
          if (d > Math.max(9, med * 6) && (!__pin.cuts.length || t - __pin.cuts.at(-1).t > 0.25)) {
            const base = err(g, pg, 8);
            let best = { s: 1, e: base, dir: 'none' };
            for (const s of SC) for (const ox of AN) for (const oy of AN) {
              const a = err(g, scaled(prev, s, ox, oy), 8); if (a < best.e) best = { s, e: a, dir: 'in' };   // new = old scaled up
              const b = err(scaled(cur, s, ox, oy), pg, 8); if (b < best.e) best = { s, e: b, dir: 'out' };  // old = new scaled up
            }
            __pin.cuts.push({ t: +t.toFixed(3), jump: +d.toFixed(1), base: +base.toFixed(1), best });
          } else { hist.push(d); if (hist.length > 60) hist.shift(); }
        }
      }
      pg = g; px.drawImage(cur, 0, 0);
    }
    if (v.currentTime < end && !v.ended) ch.port2.postMessage(0); else { __pin.done = true; v.pause(); }
  };
  ch.port1.onmessage = step; ch.port2.postMessage(0);
  return 'started';
};
window.pinana = function (ratio, maxErr) {
  ratio = ratio || 0.55; maxErr = maxErr || 14;
  const cs = __pin.cuts, isPin = c => c.best.dir !== 'none' && c.best.e < c.base * ratio && c.best.e < maxErr;
  const ins = cs.filter(c => isPin(c) && c.best.dir === 'in'), outs = cs.filter(c => isPin(c) && c.best.dir === 'out');
  const all = [...ins, ...outs].sort((a, b) => a.t - b.t);
  const gaps = cs.slice(1).map((c, i) => c.t - cs[i].t);
  return { dur: +__pin.dur.toFixed(1), cuts: cs.length, punchIns: ins.length, punchOuts: outs.length,
    share: +(all.length / Math.max(1, cs.length)).toFixed(2),
    scales: all.map(c => (c.best.dir === 'in' ? '+' : '-') + c.best.s), times: all.map(c => c.t),
    medianGap: gaps.length ? +[...gaps].sort((a, b) => a - b)[Math.floor(gaps.length / 2)].toFixed(2) : null };
};

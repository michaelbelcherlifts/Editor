// How closely does the picture line up across each cut? (frame match cuts, docs/techniques/match-cuts.md)
// Paste or eval in a YouTube /shorts/ page (or an Instagram /reel/ page) in the browser pane, then run
// mcstart(maxSec); poll __mc.done and call mcana(). Self-contained.
// Each new frame is kept as a 36x64 grey picture, the shape `stylebrain match-find` uses. Cuts use the
// creator-study peak rule (a local peak of mean frame change above max(7, 6x the median), at least 0.25 s
// apart). Each cut is scored like cutflow.layout: blur, Sobel edges, light and edges each evened out, the dot
// product of the last frame before with the first frame after (and with the second, for a cut that lands
// mid-frame; the higher counts). Chance: each cut's before-frame with every other cut's after-frame.
// Same shot: two frames as far apart as a cut, inside one shot. Each cut is also sorted into jump (same setup),
// match (layout lines up, colours change) or new (neither), see mcana. Set __mc.mask = true before mcana() to
// leave out the pixels that never change (bars, held titles) and score only the moving picture.
window.mcstart = async function (maxSec) {
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0);
  window.__mc = { rows: [], done: false, err: null, dur: v.duration };
  const W = 36, H = 64, c = document.createElement('canvas'); c.width = W; c.height = H;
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
        const h = new Float32Array(64); for (let i = 0; i < W * H; i++) h[(p[4 * i] >> 6) * 16 + (p[4 * i + 1] >> 6) * 4 + (p[4 * i + 2] >> 6)] += 1 / (W * H);
        let d = 0; if (prev) { for (let i = 0; i < g.length; i++) d += Math.abs(g[i] - prev[i]); d /= g.length; }
        if (t < maxT - 1) { __mc.done = true; v.pause(); return; }
        maxT = Math.max(maxT, t); lastT = t;
        if (!prev || d > 0.05) __mc.rows.push({ t: +t.toFixed(3), d, g, h });
        prev = g;
      }
    } catch (e) { __mc.err = String(e); }
    if (v.currentTime < end && !v.ended) ch.port2.postMessage(0); else { __mc.done = true; v.pause(); }
  };
  ch.port1.onmessage = step; ch.port2.postMessage(0);
};
window.mclayout = function (g) {
  const W = 36, H = 64, K = [0.274, 0.452, 0.274];   // ~gaussian sigma 1, 3 taps
  const b = new Float32Array(W * H), tmp = new Float32Array(W * H);
  const at = (a, xx, yy) => a[Math.min(H - 1, Math.max(0, yy)) * W + Math.min(W - 1, Math.max(0, xx))];
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) tmp[y * W + x] = K[0] * at(g, x - 1, y) + K[1] * at(g, x, y) + K[2] * at(g, x + 1, y);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) b[y * W + x] = K[0] * at(tmp, x, y - 1) + K[1] * at(tmp, x, y) + K[2] * at(tmp, x, y + 1);
  const e = new Float32Array(W * H);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const gx = at(b, x + 1, y - 1) + 2 * at(b, x + 1, y) + at(b, x + 1, y + 1) - at(b, x - 1, y - 1) - 2 * at(b, x - 1, y) - at(b, x - 1, y + 1);
    const gy = at(b, x - 1, y + 1) + 2 * at(b, x, y + 1) + at(b, x + 1, y + 1) - at(b, x - 1, y - 1) - 2 * at(b, x, y - 1) - at(b, x + 1, y - 1);
    e[y * W + x] = Math.hypot(gx, gy);
  }
  const out = new Float32Array(2 * W * H);
  [b, e].forEach((p, k) => {
    let m = 0; for (const q of p) m += q; m /= p.length;
    let n = 0; for (const q of p) n += (q - m) ** 2; n = Math.sqrt(n) + 1e-6;
    for (let i = 0; i < p.length; i++) out[k * W * H + i] = (p[i] - m) / n / Math.SQRT2;
  });
  return out;
};
// the same layout with the static parts of the video left out: `keep` is 1 where the pixel changes through the
// video (its spread over all frames is at least 8 levels), 0 on letterbox bars, held titles, logos
window.mcmask = function (lay, keep) {
  const n = keep.length, out = new Float32Array(lay.length);
  for (let k = 0; k < 2; k++) {
    let m = 0, c = 0; for (let i = 0; i < n; i++) if (keep[i]) { m += lay[k * n + i]; c++; }
    m /= Math.max(1, c); let z = 0;
    for (let i = 0; i < n; i++) if (keep[i]) { const v = lay[k * n + i] - m; out[k * n + i] = v; z += v * v; }
    z = Math.sqrt(z) + 1e-6; for (let i = 0; i < n; i++) out[k * n + i] /= z * Math.SQRT2;
  }
  return out;
};
window.mcdot = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) s += a[i] * b[i]; return s; };
// colour overlap of two frames (4x4x4 RGB histogram intersection, 0..1): a jump cut inside one setup keeps
// its colours (~0.8+), a cut to a new place usually does not
window.mchist = (a, b) => { let s = 0; for (let i = 0; i < 64; i++) s += Math.min(a[i], b[i]); return s; };
window.mcana = function () {
  const R = __mc.rows, ds = R.map(r => r.d).slice(1), med = [...ds].sort((a, b) => a - b)[ds.length >> 1] || 0;
  const thr = Math.max(7, 6 * med), cuts = [];
  for (let i = 1; i < R.length - 2; i++) {
    const d = R[i].d;
    if (d > thr && d >= R[i - 1].d && d >= R[i + 1].d && (!cuts.length || R[i].t - R[cuts[cuts.length - 1]].t >= 0.25)) cuts.push(i);
  }
  const N = R[0].g.length, mean = new Float32Array(N), sq = new Float32Array(N);
  R.forEach(r => { for (let i = 0; i < N; i++) { mean[i] += r.g[i] / R.length; sq[i] += r.g[i] * r.g[i] / R.length; } });
  const keep = new Uint8Array(N); let kept = 0;
  for (let i = 0; i < N; i++) { keep[i] = Math.sqrt(Math.max(0, sq[i] - mean[i] * mean[i])) >= 8 ? 1 : 0; kept += keep[i]; }
  const masked = !!__mc.mask;
  const L = R.map(r => null), lay = i => L[i] || (L[i] = masked ? mcmask(mclayout(R[i].g), keep) : mclayout(R[i].g));
  const sc = cuts.map(i => ({ t: R[i].t, s: Math.max(mcdot(lay(i - 1), lay(i)), mcdot(lay(i - 1), lay(i + 1))),
    c: mchist(R[i - 1].h, R[i + 1].h) }));
  // kinds: a jump cut stays in one setup (layout >= 0.8 and colours >= 0.7); a frame match lines the layout
  // up (>= 0.5, above this video's chance p90) while the colours change (< 0.7), so the place changed
  const chance = [];
  for (const i of cuts) for (const j of cuts) if (i !== j) chance.push(mcdot(lay(i - 1), lay(j)));
  // same shot: frames 2 apart, away from any cut by at least 3 frames
  const same = [], near = new Set(); cuts.forEach(i => { for (let k = -3; k <= 3; k++) near.add(i + k); });
  for (let i = 2; i < R.length; i += 5) if (!near.has(i) && !near.has(i - 2)) same.push(mcdot(lay(i - 2), lay(i)));
  const q = (a, p) => { const s = [...a].sort((x, y) => x - y); return s.length ? +s[Math.min(s.length - 1, Math.floor(p * s.length))].toFixed(3) : null; };
  const share = (a, t) => a.length ? +(a.filter(x => x >= t).length / a.length).toFixed(3) : null;
  const S = sc.map(c => c.s), c90 = q(chance, 0.9);
  sc.forEach(c => { c.k = c.s >= 0.8 && c.c >= 0.7 ? 'jump' : c.s >= 0.5 && c.s > c90 && c.c < 0.7 ? 'match' : 'new'; });
  const kinds = { jump: 0, match: 0, new: 0 }; sc.forEach(c => kinds[c.k]++);
  return {
    masked, kept: +(kept / N).toFixed(2), dur: +(+__mc.dur).toFixed(1), frames: R.length, cuts: cuts.length, thr: +thr.toFixed(1),
    cut: { med: q(S, 0.5), p90: q(S, 0.9), max: q(S, 0.999), ge35: share(S, 0.35), ge50: share(S, 0.5) },
    chance: { med: q(chance, 0.5), p90: q(chance, 0.9), ge35: share(chance, 0.35), ge50: share(chance, 0.5) },
    same: { med: q(same, 0.5), p10: q(same, 0.1), n: same.length },
    kinds, colour: { med: q(sc.map(c => c.c), 0.5) },
    top: [...sc].sort((a, b) => b.s - a.s).slice(0, 4).map(c => [c.t, +c.s.toFixed(3)]),
    all: sc.map(c => [c.t, +c.s.toFixed(2), +c.c.toFixed(2), c.k]),
  };
};

// EXPERIMENTAL, not validated on real footage (round 87, see docs/techniques/match-cuts.md). Soft transitions: a change of place that happens over several frames instead of on one, such as
// a dissolve, a whip, a mask wipe or a morph. Run after mcstart finishes: mcsoft(). A run of 3 to 15 frames
// that each change more than max(3, 3x the median), where no one frame carries more than half of the run's
// change (that would be a hard cut with motion around it), and the frame before and the frame after the run
// are unlike each other (layout under 0.4), counts as one. `blend` says how well the
// middle frame is a mix of the two ends (a dissolve is near 1; a whip or wipe is lower).
window.mcsoft = function () {
  const R = __mc.rows, ds = R.map(r => r.d).slice(1), med = [...ds].sort((a, b) => a - b)[ds.length >> 1] || 0;
  const hard = Math.max(7, 6 * med), busy = Math.max(3, 3 * med), out = [];
  let i = 1;
  while (i < R.length - 1) {
    if (R[i].d > busy) {
      let j = i; while (j + 1 < R.length && R[j + 1].d > busy) j++;
      const n = j - i + 1;
      let tot = 0, top = 0; for (let k = i; k <= j; k++) { tot += R[k].d; top = Math.max(top, R[k].d); }
      if (n >= 3 && n <= 15 && top <= 0.5 * tot && j + 1 < R.length) {
        const s = mcdot(mclayout(R[i - 1].g), mclayout(R[j + 1].g));
        if (s < 0.4) {
          const A = R[i - 1].g, B = R[j + 1].g, M = R[(i + j) >> 1].g;
          // least-squares mix M ~ a*A + (1-a)*B, reported as the correlation of M with the best mix
          let num = 0, den = 0; for (let k = 0; k < A.length; k++) { const u = A[k] - B[k]; num += (M[k] - B[k]) * u; den += u * u; }
          const a = Math.min(1, Math.max(0, num / (den + 1e-6)));
          const mix = A.map((v, k) => a * v + (1 - a) * B[k]);
          const mm = M.reduce((p, q) => p + q, 0) / M.length, xm = mix.reduce((p, q) => p + q, 0) / mix.length;
          let c = 0, z1 = 0, z2 = 0; for (let k = 0; k < M.length; k++) { c += (M[k] - mm) * (mix[k] - xm); z1 += (M[k] - mm) ** 2; z2 += (mix[k] - xm) ** 2; }
          out.push({ t: R[i].t, frames: n, secs: +(R[j + 1].t - R[i - 1].t).toFixed(2), layout: +s.toFixed(2), blend: +(c / Math.sqrt(z1 * z2 + 1e-6)).toFixed(2), a: +a.toFixed(2) });
        }
      }
      i = j + 1;
    } else i++;
  }
  return { dur: +(+__mc.dur).toFixed(1), busy: +busy.toFixed(1), hard: +hard.toFixed(1), soft: out.length, perMin: +(out.length / (R[R.length - 1].t / 60)).toFixed(1), list: out };
};

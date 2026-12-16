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
// Round 78: slow, smooth camera moves (cinematic b-roll) shift under 1 px in 3 frames, so the
// 3-frame read above calls them still. dirsum(minV) measures each whole shot instead: the shift
// between frames two apart, with the peak placed between pixels (parabola), added up over the shot;
// a step counts only when the profiles still match (r >= 0.9). Speed is % of the frame a second.
// Labels: '0' still (under minV, default 3), L R U D, '.' unreliable (under half the steps match).
// On Instagram, eval is blocked: load this file's text from localStorage through a blob-URL script.
window.subshift = function (a, b, maxS) {
  const n = a.length, ma = a.reduce((p, q) => p + q, 0) / n, mb = b.reduce((p, q) => p + q, 0) / n, rs = [];
  for (let s = -maxS; s <= maxS; s++) {
    let num = 0, da = 0, db = 0;
    for (let i = Math.max(0, s); i < Math.min(n, n + s); i++) { const u = a[i - s] - ma, w = b[i] - mb; num += u * w; da += u * u; db += w * w; }
    rs.push(num / Math.sqrt(da * db + 1e-9));
  }
  let k = 0; for (let i = 1; i < rs.length; i++) if (rs[i] > rs[k]) k = i;
  if (rs[k] < 0.9) return null;
  let off = 0;
  if (k > 0 && k < rs.length - 1) { const den = rs[k - 1] - 2 * rs[k] + rs[k + 1]; if (den < 0) off = 0.5 * (rs[k - 1] - rs[k + 1]) / den; }
  return k - maxS + off;
};
window.dirshots2 = function (step) {
  step = step || 2;
  const fr = __dir.rows.slice(1), ds = fr.map(r => r.d).sort((a, b) => a - b), med = ds[Math.floor(ds.length / 2)] || 1;
  const th = Math.max(7, med * 6), cuts = [0];
  for (let i = 1; i < fr.length - 1; i++)
    if (fr[i].d > th && fr[i].d >= fr[i - 1].d && fr[i].d >= fr[i + 1].d && fr[i].t - fr[cuts.at(-1)].t > 0.25) cuts.push(i);
  cuts.push(fr.length);
  const shots = [];
  for (let n = 0; n + 1 < cuts.length; n++) {
    const a = cuts[n] + 1, b = cuts[n + 1] - 1;
    if (b - a < 4 || fr[b].t - fr[a].t < 0.3) { shots.push({ t: fr[cuts[n]].t, v: null }); continue; }
    let sx = 0, sy = 0, ok = 0, tot = 0;
    for (let i = a; i + step <= b; i += step) {
      tot++; const dx = subshift(fr[i].col, fr[i + step].col, 4), dy = subshift(fr[i].row, fr[i + step].row, 4);
      if (dx === null || dy === null) continue; ok++; sx += dx; sy += dy;
    }
    const dur = fr[b].t - fr[a].t;
    shots.push({ t: fr[cuts[n]].t, dur: +dur.toFixed(2), vx: +(sx / dur / 72 * 100).toFixed(1), vy: +(sy / dur / 128 * 100).toFixed(1), ok: +(ok / Math.max(1, tot)).toFixed(2) });
  }
  return shots;
};
window.dirsum = function (minV) {
  minV = minV || 3;
  const sh = dirshots2();
  const lab = s => s.v === null || s.ok < 0.5 ? '.' : Math.hypot(s.vx, s.vy) < minV ? '0'
    : Math.abs(s.vx) >= Math.abs(s.vy) ? (s.vx > 0 ? 'R' : 'L') : (s.vy > 0 ? 'D' : 'U');
  let carry = 0, flip = 0, perp = 0, pairs = 0, still = 0, mixed = 0;
  for (let i = 1; i < sh.length; i++) {
    const p = sh[i - 1], q = sh[i], lp = lab(p), lq = lab(q);
    if (lp === '.' || lq === '.') continue;
    if (lp === '0' && lq === '0') { still++; continue; }
    if (lp === '0' || lq === '0') { mixed++; continue; }
    pairs++; const c = (p.vx * q.vx + p.vy * q.vy) / (Math.hypot(p.vx, p.vy) * Math.hypot(q.vx, q.vy));
    if (c >= 0.7) carry++; else if (c <= -0.7) flip++; else perp++;
  }
  return { shots: sh.length, seq: sh.map(lab).join(''), bothMove: pairs, carry, flip, perp, oneMoves: mixed, bothStill: still,
    speeds: sh.filter(s => s.v !== null).map(s => s.vx + ',' + s.vy + '@' + s.ok) };
};
// Round 79: push-ins and pull-outs. dirzoom(step, minZ) finds, for frames `step` apart, the scale (0.96 to 1.04)
// that best lines up both profiles (each with its own small slide), keeps steps matching at 0.95 or better, and
// adds them up per shot as % growth a second. Labels: I push-in (>= minZ, default 2), O pull-out, 0 locked, . unreliable.
// Checked on synthetic pictures zoomed by 0.6%, 2% and -1%: read back exactly. A person walking at the lens also reads as I.
// zscore: b against a scaled by s about the centre and slid by dx (s > 1: b is zoomed in)
window.zscore = function (a, b, s, dx) {
  const n = a.length, c = (n - 1) / 2; let num = 0, da = 0, db = 0, m = 0, ua = [], ub = [];
  for (let i = 0; i < n; i++) { const src = c + (i - c) / s - dx; if (src < 0 || src > n - 1) continue; const f = Math.floor(src), w = src - f; const av = f + 1 < n ? a[f] * (1 - w) + a[f + 1] * w : a[f]; ua.push(av); ub.push(b[i]); }
  const k = ua.length, ma = ua.reduce((p, q) => p + q, 0) / k, mb = ub.reduce((p, q) => p + q, 0) / k;
  for (let i = 0; i < k; i++) { const u = ua[i] - ma, v = ub[i] - mb; num += u * v; da += u * u; db += v * v; }
  return num / Math.sqrt(da * db + 1e-9);
};
window.zstep = function (fa, fb) {
  // best scale shared by columns and rows, each profile with its own shift
  let best = 1, bv = -Infinity;
  for (let s = 0.96; s <= 1.0401; s += 0.002) {
    let rc = -Infinity, rr = -Infinity;
    for (let dx = -3; dx <= 3; dx += 0.5) { rc = Math.max(rc, zscore(fa.col, fb.col, s, dx)); rr = Math.max(rr, zscore(fa.row, fb.row, s, dx)); }
    const r = (rc + rr) / 2; if (r > bv) { bv = r; best = s; }
  }
  return bv >= 0.95 ? best : null;
};
window.dirzoom = function (step, minZ) {
  step = step || 4; minZ = minZ || 2;
  const fr = __dir.rows.slice(1), ds = fr.map(r => r.d).sort((a, b) => a - b), med = ds[Math.floor(ds.length / 2)] || 1;
  const th = Math.max(7, med * 6), cuts = [0];
  for (let i = 1; i < fr.length - 1; i++)
    if (fr[i].d > th && fr[i].d >= fr[i - 1].d && fr[i].d >= fr[i + 1].d && fr[i].t - fr[cuts.at(-1)].t > 0.25) cuts.push(i);
  cuts.push(fr.length);
  const shots = [];
  for (let n = 0; n + 1 < cuts.length; n++) {
    const a = cuts[n] + 1, b = cuts[n + 1] - 1;
    if (b - a < step + 1 || fr[b].t - fr[a].t < 0.3) { shots.push({ t: fr[cuts[n]].t, z: null }); continue; }
    let lz = 0, ok = 0, tot = 0;
    for (let i = a; i + step <= b; i += step) { tot++; const s = zstep(fr[i], fr[i + step]); if (s === null) continue; ok++; lz += Math.log(s); }
    const dur = fr[b].t - fr[a].t, zp = (Math.exp(lz / dur) - 1) * 100;
    shots.push({ t: fr[cuts[n]].t, dur: +dur.toFixed(2), z: +zp.toFixed(1), ok: +(ok / Math.max(1, tot)).toFixed(2) });
  }
  const lab = s => s.z === null || s.ok < 0.5 ? '.' : s.z >= minZ ? 'I' : s.z <= -minZ ? 'O' : '0';
  return { seq: shots.map(lab).join(''), shots };
};

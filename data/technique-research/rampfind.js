// Speed ramps on a reference Short: where the picture slows inside a shot, and how long the change takes.
// Paste into a YouTube /shorts/ page in the browser pane, then:  await rfrun(36)   (or rfstart / rfana)
//   per new picture: the mean difference from the last one (72 px wide, grey), and the time since it. A held
//   or doubled frame shows as a gap of 1.5 frame periods or more; the difference is scaled to one frame period
//   cuts: a difference over 4x the median of the 1 s around it and over 18
//   motion: the difference smoothed over 0.2 s, inside each shot (never across a cut)
//   slow stretch: inside a shot of 1 s or more, motion under 40% of the shot's 80th percentile for 0.25 s
//   or more, entered from 80% or more. Ramp in = the time motion takes to fall from 80% to 40%;
//   ramp out = the time to climb back to 80% (null when the shot ends slow).
//   dup = the share of held frames in the slow stretch. Slow motion made by doubling frames from 30 fps
//   repeats about half of them; a lifter simply pausing repeats few or none, but footage filmed at 60 fps and
//   slowed repeats none either. So every stretch is a candidate: check it by eye with rfstrip(t0, t1).
//   doubled = stretches where held frames recur (40% or more of new pictures over 0.3 s): slow motion by
//   frame doubling, which the motion test misses at 0.5x. An uneven upload cadence can also hold frames.
// rfstrip(t0, t1, n) seeks to n frames between t0 and t1 and draws them over the page for a screenshot.
// Test (headless Chromium, a scrolling texture at 1x, ramping to 0.3x over 0.2 s, holding 0.8 s, back over
// 0.5 s): read ramp in 0.15 to 0.20 s over two runs, slow 0.80 s, ramp out 0.33 s (to 80% speed). The same texture doubled frame by
// frame for 1.0 s (0.5x): read as doubled from 1.89 s for 1.33 s (true 2.0 s for 1.0 s).
// On real Shorts (round 25) most candidates were a missed cut into a calmer shot or a move simply ending, so
// read every one by eye with rfstrip before counting it.
// Round 71: a stretch entered in 0.2 s or less is flagged fastIn. On 5 edits labelled speed ramp or velocity
// that was 10 of 16 candidates (4.3 a minute); on 2 Shorts with no ramps, 1 of 7 (0.8 a minute). A lifter
// slowing down or a move ending takes 0.25 to 1.2 s to fall, so fastIn is the likely-real filter.
window.rfstart = async function (maxSec) {
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0);
  for (let i = 0; i < 50 && !v.videoHeight; i++) await new Promise(r => setTimeout(r, 100));
  const W = 72, H = Math.round(72 * v.videoHeight / v.videoWidth);
  const c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d', { willReadFrequently: true });
  window.__rf = { fr: [], done: false };
  let prev = null, lastT = -1, maxT = 0;
  v.loop = false; v.muted = true; v.playbackRate = 1; v.pause(); v.currentTime = 0;
  await new Promise(r => setTimeout(r, 400)); await v.play();
  const end = Math.min(v.duration, maxSec || 999) - 0.05, ch = new MessageChannel();
  const step = () => {
    const t = v.currentTime;
    if (t !== lastT) {
      if (t < maxT - 1) { __rf.done = true; v.pause(); return; }
      maxT = Math.max(maxT, t); lastT = t;
      x.drawImage(v, 0, 0, W, H); const d = x.getImageData(0, 0, W, H).data, g = new Float32Array(W * H);
      for (let i = 0, j = 0; j < g.length; i += 4, j++) g[j] = .2126 * d[i] + .7152 * d[i + 1] + .0722 * d[i + 2];
      if (!prev) prev = g;
      else { let s = 0; for (let j = 0; j < g.length; j++) s += Math.abs(g[j] - prev[j]); s /= g.length;
        if (s > 0.05) { __rf.fr.push([t, s]); prev = g; } }   // only a new picture counts
    }
    if (t >= end || v.ended) { __rf.done = true; v.pause(); return; }
    ch.port2.postMessage(0);
  };
  ch.port1.onmessage = step; step(); return 'started';
};
window.rfana = function (fr) {
  fr = fr || __rf.fr; const n = fr.length; if (n < 10) return 'too few frames';
  const med = a => { const s = [...a].sort((p, q) => p - q); return s[s.length >> 1] || 0; };
  const pct = (a, p) => { const s = [...a].sort((p1, q) => p1 - q); return s[Math.min(s.length - 1, Math.floor(s.length * p))] || 0; };
  // a held frame shows as a longer gap before the next new picture: motion per frame time = difference x period / gap
  const gaps = fr.map((f, i) => i ? f[0] - fr[i - 1][0] : 0).slice(1), period = med(gaps);
  const fps = 1 / period;
  // a gap of 1.5 to 2.5 periods is a held (doubled) frame; a longer one is the player stalling, which a hidden
  // browser pane does: it is left out of both the held count and the motion scale
  const isHeld = g => g > 1.5 * period && g <= 2.5 * period;
  const held = gaps.filter(isHeld).length, stalls = gaps.filter(g => g > 2.5 * period).length;
  fr = fr.map((f, i) => { const g = i ? f[0] - fr[i - 1][0] : period; return [f[0], f[1], isHeld(g) ? period / g : 1]; });
  // cuts
  const cutIdx = [];
  for (let i = 0; i < n; i++) {
    const win = fr.filter(f => Math.abs(f[0] - fr[i][0]) <= 0.5).map(f => f[1]);
    if (fr[i][1] > 18 && fr[i][1] > 4 * med(win) && (!cutIdx.length || fr[i][0] - fr[cutIdx.at(-1)][0] > 0.2)) cutIdx.push(i);
  }
  const bounds = [0, ...cutIdx, n];
  const slow = [];
  for (let b = 0; b + 1 < bounds.length; b++) {
    const a = bounds[b] + (b ? 1 : 0), z = bounds[b + 1]; if (z - a < 4) continue;
    const shot = fr.slice(a, z); if (shot.at(-1)[0] - shot[0][0] < 1) continue;
    const m = shot.map(f => { const w = shot.filter(q => Math.abs(q[0] - f[0]) <= 0.1); return w.reduce((s, q) => s + q[1] * q[2], 0) / w.length; });
    const hi = pct(m, 0.8); if (hi < 1.5) continue;              // a still shot: nothing to slow
    let i = 0, lastEnd = 0;
    while (i < m.length) {
      if (m[i] >= 0.4 * hi) { i++; continue; }
      let j = i; while (j < m.length && m[j] < 0.4 * hi) j++;
      const t0 = shot[i][0], t1 = shot[Math.min(j, m.length - 1)][0];
      let k = i; while (k > lastEnd && m[k] < 0.8 * hi) k--;
      const entered = m[k] >= 0.8 * hi;
      let e = j; while (e < m.length && m[e] < 0.8 * hi) e++;
      if (t1 - t0 >= 0.25 && entered) {
        const part = shot.slice(i, j), dup = part.filter(f => f[2] < 0.67).length / Math.max(1, part.length);
        slow.push({ at: +t0.toFixed(2), slowSec: +(t1 - t0).toFixed(2), rampIn: +(t0 - shot[k][0]).toFixed(2),
          rampOut: e < m.length ? +(shot[e][0] - t1).toFixed(2) : null, depth: +(med(m.slice(i, j)) / hi).toFixed(2), dup: +dup.toFixed(2), fastIn: t0 - shot[k][0] <= 0.2 });
      }
      lastEnd = j; i = Math.max(j, i + 1);
    }
  }
  // doubled-frame slow motion (30 fps footage at 0.5x or less): runs of 0.3 s or more where 40% of new
  // pictures came after a held frame. Motion per frame time only halves there, so the test above can miss it.
  const doubled = [];
  for (let i = 0; i < fr.length;) {
    let j = i; const w = () => fr.slice(i, j + 1);
    while (j + 1 < fr.length && fr[j + 1][0] - fr[i][0] < 0.3) j++;
    const share = w().filter(f => f[2] < 0.67).length / w().length;
    if (share >= 0.4) {
      let e = j; while (e + 1 < fr.length) { const q = fr.slice(e - 8 < i ? i : e - 8, e + 2); if (q.filter(f => f[2] < 0.67).length / q.length < 0.3) break; e++; }
      doubled.push({ at: +fr[i][0].toFixed(2), sec: +(fr[e][0] - fr[i][0]).toFixed(2) }); i = e + 1;
    } else i++;
  }
  const dur = fr[n - 1][0] - fr[0][0];
  // round 100: footage shot at 24 fps on a 30 fps timeline repeats one frame in five through the whole video
  // (held share ~0.2 in every fifth of it). That is not slow motion, so the doubled runs it makes are dropped.
  const fifths = [0, 1, 2, 3, 4].map(k => fr.filter(f => f[0] >= fr[0][0] + dur * k / 5 && f[0] < fr[0][0] + dur * (k + 1) / 5));
  const pulldown = fifths.every(p => p.length >= 10 && (s => s >= 0.12 && s <= 0.3)(p.filter(f => f[2] < 0.67).length / p.length));
  return { dur: +dur.toFixed(1), fps: +fps.toFixed(1), cuts: cutIdx.length, heldShare: +(held / n).toFixed(2), stalls, slow,
    fastIn: slow.filter(q => q.fastIn).length, pulldown, doubled: pulldown ? [] : doubled,
    ...(pulldown ? { note: `24 fps footage on a 30 fps timeline: ${doubled.length} doubled-frame runs are its pulldown, not slow motion` } : {}) };
};
window.rfrun = async function (maxSec) {
  await rfstart(maxSec); for (let i = 0; i < 38 && !__rf.done; i++) await new Promise(r => setTimeout(r, 1000));
  return __rf.done ? rfana() : 'running';
};
window.rfstrip = async function (t0, t1, n) {
  n = n || 8; const v = [...document.querySelectorAll('video')].find(x => x.duration > 0); v.pause();
  const seek = t => new Promise(r => { v.addEventListener('seeked', r, { once: true }); v.currentTime = t; });
  const w = 120, h = Math.round(120 * v.videoHeight / v.videoWidth);
  const c = document.createElement('canvas'); c.width = w * n; c.height = h + 14; const x = c.getContext('2d');
  x.fillStyle = '#000'; x.fillRect(0, 0, c.width, c.height); x.fillStyle = '#ff0'; x.font = '11px monospace';
  for (let i = 0; i < n; i++) { const t = t0 + (t1 - t0) * i / (n - 1); await seek(t); x.drawImage(v, i * w, 14, w, h); x.fillText(t.toFixed(2), i * w + 2, 11); }
  document.getElementById('__rfs')?.remove(); c.id = '__rfs';
  Object.assign(c.style, { position: 'fixed', left: '0', top: '0', zIndex: 99999, maxWidth: '100vw' }); document.body.appendChild(c);
  return 'drawn';
};
// rfcut(): cut on action from rfrun's frame rows (round 75), the same measure as cutmotion.js without avsync:
// motion over the 3 new pictures either side of each cut against the median between cuts; onAction when both
// sides are 1.5x or more, still when both are under 0.6x, into/outOf when one side is 1.3x the other.
window.rfcut = function () {
  const fr = __rf.fr, n = fr.length;
  const med = a => { const s = [...a].sort((p, q) => p - q); return s[s.length >> 1] || 0; };
  const cut = [];
  for (let i = 0; i < n; i++) {
    const w = fr.filter(f => Math.abs(f[0] - fr[i][0]) <= 0.5).map(f => f[1]);
    if (fr[i][1] > 18 && fr[i][1] > 4 * med(w) && (!cut.length || fr[i][0] - fr[cut.at(-1)][0] > 0.2)) cut.push(i);
  }
  const isC = new Set(cut), m = med(fr.filter((f, i) => !isC.has(i)).map(f => f[1])) || 1;
  const win = (i, d) => { const v = []; for (let k = 1; k <= 3; k++) { const j = i + d * k; if (fr[j] && !isC.has(j)) v.push(fr[j][1]); } return v.length ? v.reduce((a, b) => a + b, 0) / v.length / m : null; };
  const rows = cut.map(i => ({ t: +fr[i][0].toFixed(2), b: win(i, -1), f: win(i, 1) })).filter(r => r.b !== null && r.f !== null);
  const rnd = []; for (let i = 4; i < n - 4; i += 7) if (![...isC].some(c => Math.abs(c - i) < 6)) { const b = win(i, -1), f = win(i, 1); if (b && f) rnd.push([b, f]); }
  const mv = (b, f) => b >= 1.5 && f >= 1.5, st = (b, f) => b < 0.6 && f < 0.6, r2 = x => +x.toFixed(2);
  return { cuts: rows.length, onAction: rows.filter(r => mv(r.b, r.f)).length, still: rows.filter(r => st(r.b, r.f)).length,
    into: rows.filter(r => r.f > r.b * 1.3).length, outOf: rows.filter(r => r.b > r.f * 1.3).length,
    beforeMed: rows.length ? r2(med(rows.map(r => r.b))) : null, afterMed: rows.length ? r2(med(rows.map(r => r.f))) : null,
    chanceOn: rnd.length ? r2(rnd.filter(r => mv(r[0], r[1])).length / rnd.length) : null,
    chanceStill: rnd.length ? r2(rnd.filter(r => st(r[0], r[1])).length / rnd.length) : null };
};

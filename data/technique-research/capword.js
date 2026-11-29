// Caption against word: does each caption change land before, on or after the syllable it shows?
// Round 3's capsync.js was swamped by moving footage; this one keeps only text pixels that held still for
// 2 frames (texthold.js's filter) and finds syllable onsets from the loudness envelope, not spectral flux.
// Paste into a YouTube /shorts/ page in the browser pane, then:  await cwrun(maxSec)
//   per frame: the text mask (160 px wide) and the RMS loudness (~5 ms steps, moved later by the
//   player's output latency, as in avsync.js)
//   caption changes: frames where the still text mask changes (IoU < 0.75) to text that then holds 0.1 s
//   onsets: the 20 ms loudness envelope rising to 1.8x its minimum over the last 120 ms, above the
//   track's median (the crossing only), at least 0.12 s apart
//   offset = onset - change: positive means the caption shows before the sound (it leads)
// Reported: how many changes have an onset within 2 frames, against chance (changes moved by 0.2-1.8 s),
// and the median offset of those within 0.25 s.
// Test (headless Chromium, synthetic words 0.1 s before tone bursts): 7 of 8 changes found within 0.01 s;
// offsets read 0.16 s, which is 0.12 s once the headless 42 ms 'latency' (no real speaker) is taken off.
// Only white or near-white captions are seen: yellow, green or boxed captions are missed.
window.cwstart = async function (maxSec) {
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0 && x.videoHeight > 0);
  window.__cw = { fr: [], au: [], done: false };
  const ac = window.__ac || (window.__ac = new AudioContext()); await ac.resume();
  if (!v.__src) {
    v.__src = ac.createMediaElementSource(v); v.__an = ac.createAnalyser(); v.__an.fftSize = 256;
    const g = ac.createGain(); g.gain.value = 0.0001; v.__src.connect(v.__an); v.__an.connect(g); g.connect(ac.destination);
  }
  const an = v.__an, td = new Float32Array(an.fftSize);
  const W = 160, H = Math.round(160 * v.videoHeight / v.videoWidth);
  const c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d', { willReadFrequently: true });
  let lastT = -1, maxT = 0;
  v.loop = false; v.muted = false; v.volume = 1; v.pause(); v.currentTime = 0;
  await new Promise(r => setTimeout(r, 400)); await v.play();
  const ch = new MessageChannel(), end = Math.min(v.duration, maxSec || 999) - 0.05;
  const step = () => {
    const t = v.currentTime;
    an.getFloatTimeDomainData(td); let e = 0; for (const s of td) e += s * s; __cw.au.push([t, Math.sqrt(e / td.length)]);
    if (t !== lastT) {
      if (t < maxT - 1) { __cw.done = true; v.pause(); return; }
      maxT = Math.max(maxT, t); lastT = t;
      x.drawImage(v, 0, 0, W, H); const d = x.getImageData(0, 0, W, H).data, n = W * H, L = new Float32Array(n), ok = new Uint8Array(n);
      for (let i = 0, j = 0; j < n; i += 4, j++) { const r = d[i], gg = d[i + 1], b = d[i + 2]; L[j] = .2126 * r + .7152 * gg + .0722 * b;
        ok[j] = (L[j] > 200 && Math.max(r, gg, b) - Math.min(r, gg, b) < 50) ? 1 : 0; }
      const m = [];
      for (let y = 0; y < H; y++) for (let xx = 3; xx < W - 3; xx++) { const j = y * W + xx; if (!ok[j]) continue;
        let l = 0, rr = 0; for (let k = 1; k <= 3; k++) { if (L[j - k] < 80) l = 1; if (L[j + k] < 80) rr = 1; } if (l && rr) m.push(j); }
      __cw.fr.push({ t, m });
    }
    if (t >= end || v.ended) { __cw.done = true; v.pause(); return; }
    ch.port2.postMessage(0);
  };
  ch.port1.onmessage = step; step(); return 'started';
};
window.cwana = function () {
  const lat = (__ac.baseLatency || 0) + (__ac.outputLatency || 0), fr = __cw.fr, W = 160;
  const raw = fr.map(f => new Set(f.m)); let j1 = 0, j2 = 0;
  const near = (s, j) => s.has(j) || s.has(j - 1) || s.has(j + 1) || s.has(j - W) || s.has(j + W);
  const sets = fr.map((f, i) => {
    while (j1 + 1 < i && fr[j1 + 1].t <= f.t - 0.033) j1++;
    while (j2 + 1 < i && fr[j2 + 1].t <= f.t - 0.066) j2++;
    const p = f.t - fr[j2].t < 0.06 ? f.m : f.m.filter(j => near(raw[j1], j) && near(raw[j2], j));
    return p.length >= 40 ? new Set(p) : null;
  });
  const inter = (a, b) => { let k = 0; for (const j of a) if (b.has(j)) k++; return k; };
  const changes = [];
  for (let i = 1; i < fr.length; i++) {
    const p = sets[i - 1], q = sets[i]; if (!q) continue;
    const same = p && (() => { const k = inter(p, q); return k / (p.size + q.size - k) >= 0.75; })();
    // the still filter shows a change 2 frames late: date it from the frame the raw mask first changed
    if (same) continue;
    // the new text must hold 0.1 s (drops the in-between frame of a dissolve or a decoder blend)
    let k = i; while (k + 1 < fr.length && fr[k].t < fr[i].t + 0.1) k++;
    const later = sets[k]; if (!later) continue;
    const kk = inter(q, later); if (kk / (q.size + later.size - kk) < 0.75) continue;
    if (!changes.length || fr[i].t - 0.066 - changes.at(-1) > 0.15) changes.push(fr[i].t - 0.066);
  }
  // syllable onsets from the loudness envelope
  const au = __cw.au, env = [];
  for (let i = 0; i < au.length; i++) { let s = 0, n = 0; for (let k = i; k >= 0 && au[i][0] - au[k][0] < 0.02; k--) { s += au[k][1]; n++; } env.push([au[i][0] + lat, s / n]); }
  const med = [...env.map(e => e[1])].sort((a, b) => a - b)[env.length >> 1] || 1e-6, on = [];
  for (let i = 0, lo = 0; i < env.length; i++) {
    while (env[i][0] - env[lo][0] > 0.12) lo++;
    let mn = Infinity; for (let k = lo; k < i; k++) mn = Math.min(mn, env[k][1]);
    const up = env[i][1] > med && env[i][1] > 1.8 * mn, was = i > 0 && env[i - 1][1] > med && env[i - 1][1] > 1.8 * mn;
    if (up && !was && (!on.length || env[i][0] - on.at(-1) > 0.12)) on.push(env[i][0]);   // the crossing only
  }
  const nearest = (c, w) => { let b = null; for (const o of on) { const d = o - c; if (Math.abs(d) <= w && (b === null || Math.abs(d) < Math.abs(b))) b = d; } return b; };
  const W1 = 2 / 30, hit = sh => changes.filter(c => nearest(c + sh, W1) !== null).length / Math.max(1, changes.length);
  const shifts = []; for (let s = 0.2; s < 1.8; s += 0.05) shifts.push(s);
  const offs = changes.map(c => nearest(c, 0.25)).filter(x => x !== null).map(x => Math.round(x * 1000)).sort((a, b) => a - b);
  const dur = fr.at(-1).t;
  return { dur: +dur.toFixed(1), latencyMs: Math.round(lat * 1000), changes: changes.length, changesPerSec: +(changes.length / dur).toFixed(2),
    onsetsPerSec: +(on.length / dur).toFixed(2), within2f: +hit(0).toFixed(2), chance2f: +(shifts.map(hit).reduce((a, b) => a + b, 0) / shifts.length).toFixed(2),
    medianOffsetMs: offs.length ? offs[offs.length >> 1] : null, leads: offs.filter(o => o > 33).length, onTime: offs.filter(o => Math.abs(o) <= 33).length,
    lags: offs.filter(o => o < -33).length, offsets: offs };
};
window.cwrun = async function (maxSec) {
  await cwstart(maxSec); for (let i = 0; i < 38 && !__cw.done; i++) await new Promise(r => setTimeout(r, 1000));
  return __cw.done ? cwana() : 'running';
};

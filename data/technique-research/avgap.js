// Voice-to-music gap: how far the quiet floor under the talking sits below the voice.
// Paste into a YouTube /shorts/ page in the browser pane, then:
//   await gaprun(maxSec)   plays once at 1x (sound to a near-silent gain), records loudness every ~5 ms,
//                          and returns the analysis (or 'running' if it needs another call: then gapana())
// Loudness: RMS of the analyser's 1024-sample window, A-weighting skipped (both voice and bed are broadband).
// Per 50 ms block: dBFS. voice = 90th percentile of blocks; floor = 10th percentile (the gaps between
// words, where only the music or the room is left). gap = voice - floor.
// A floor under -55 dBFS means nothing sits under the voice (dry voice, or true silence between lines).
window.gapstart = async function (maxSec) {
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0);
  window.__gap = { rows: [], done: false };
  const ac = window.__ac || (window.__ac = new AudioContext()); await ac.resume();
  if (!v.__src) {
    v.__src = ac.createMediaElementSource(v); v.__an = ac.createAnalyser(); v.__an.fftSize = 1024;
    const g = ac.createGain(); g.gain.value = 0.0001; v.__src.connect(v.__an); v.__an.connect(g); g.connect(ac.destination);
  }
  const an = v.__an, td = new Float32Array(an.fftSize);
  let lastT = -1, maxT = 0;
  v.loop = false; v.muted = false; v.volume = 1; v.playbackRate = 1; v.pause(); v.currentTime = 0;
  await new Promise(r => setTimeout(r, 400)); await v.play();
  const ch = new MessageChannel(), end = Math.min(v.duration, maxSec || 999) - 0.05;
  const step = () => {
    const t = v.currentTime;
    if (t !== lastT) {
      if (t < maxT - 1) { __gap.done = true; v.pause(); return; }
      maxT = Math.max(maxT, t); lastT = t;
      an.getFloatTimeDomainData(td); let r = 0; for (const s of td) r += s * s; __gap.rows.push([t, Math.sqrt(r / td.length)]);
    }
    if (t >= end || v.ended) { __gap.done = true; v.pause(); return; }
    ch.port2.postMessage(0);
  };
  ch.port1.onmessage = step; step(); return 'started';
};
window.gapana = function () {
  const rows = __gap.rows, blocks = new Map();
  for (const [t, r] of rows) { const k = Math.floor(t / 0.05); const b = blocks.get(k) || [0, 0]; b[0] += r * r; b[1]++; blocks.set(k, b); }
  const db = [...blocks.values()].map(([s, n]) => 10 * Math.log10(s / n + 1e-12)).sort((a, b) => a - b);
  const pct = (a, p) => a.length ? a[Math.min(a.length - 1, Math.floor(a.length * p))] : null;
  const live = db.filter(d => d > -70), voice = pct(db, 0.9), floor = Math.max(-90, pct(db, 0.1));
  return { seconds: +(rows.length ? rows[rows.length - 1][0] : 0).toFixed(1), blocks: db.length,
    voice: +voice.toFixed(1), floor: +floor.toFixed(1), gap: +(voice - floor).toFixed(1),
    silentShare: +(1 - live.length / db.length).toFixed(2), dry: floor < -55 };
};
window.gaprun = async function (maxSec) {
  await gapstart(maxSec); for (let i = 0; i < 38 && !__gap.done; i++) await new Promise(r => setTimeout(r, 1000));
  return __gap.done ? gapana() : 'running';
};
// Round 68: does the bed rise between sentences (a true duck) or stay steady?
// duckana() reads the same recording (run gaprun first). 50 ms blocks in dBFS.
// Speech floor: for each 1 s window holding a word peak (a block within 6 dB of the voice level),
//   the window's 10th percentile, the bed heard between syllables; the median over windows.
// Pause level: runs of 500 ms or more with no block within 6 dB of the voice (no word), first and
//   last block of each run dropped (word tails); the median block. duck = pause - speech floor.
//   About 0 dB = a steady bed; 3 dB or more = the bed comes up when he stops talking.
window.duckana = function (rowsIn) {
  const rows = rowsIn || __gap.rows, blocks = new Map();
  for (const [t, r] of rows) { const k = Math.floor(t / 0.05); const b = blocks.get(k) || [0, 0]; b[0] += r * r; b[1]++; blocks.set(k, b); }
  const keys = [...blocks.keys()].sort((a, b) => a - b);
  const db = keys.map(k => { const [s, n] = blocks.get(k); return 10 * Math.log10(s / n + 1e-12); });
  const sorted = [...db].sort((a, b) => a - b), pct = (a, p) => a[Math.min(a.length - 1, Math.floor(a.length * p))];
  const med = a => { const s = [...a].sort((x, y) => x - y); return s.length ? s[s.length >> 1] : null; };
  const voice = pct(sorted, 0.9), word = d => d >= voice - 6;
  const floors = [];
  for (let i = 0; i + 20 <= db.length; i += 10) { const w = db.slice(i, i + 20); if (w.some(word)) floors.push(pct([...w].sort((a, b) => a - b), 0.1)); }
  const pause = []; let run = [], runs = 0;
  const close = () => { if (run.length >= 10) { pause.push(...run.slice(1, -1)); runs++; } run = []; };
  db.forEach(d => word(d) ? close() : run.push(d)); close();
  const sf = med(floors), pl = med(pause);
  return { voice: +voice.toFixed(1), speechFloor: sf === null ? null : +sf.toFixed(1), pauses: runs,
    pauseSeconds: +(pause.length * 0.05).toFixed(1), pauseLevel: pl === null ? null : +pl.toFixed(1),
    duck: pl === null || sf === null ? null : +(pl - sf).toFixed(1) };
};
// Round 69: hard silence, the beat where everything (voice and music) drops out before a punchline or hit.
// dropana() reads the same recording (run gaprun first). 50 ms blocks in dBFS. A drop-out is a run of
// 3 to 30 blocks (150 ms to 1.5 s), not at the very start or end, where every block sits 8 dB or more under
// the floor (the 10th percentile block, the bed between words). A dip to the floor itself is just a pause
// with the music still under it, so it is not counted. afterVsVoice: the next 300 ms against the voice level
// (0 or close = it lands on a loud moment).
window.dropana = function (rowsIn) {
  const rows = rowsIn || __gap.rows, blocks = new Map();
  for (const [t, r] of rows) { const k = Math.floor(t / 0.05); const b = blocks.get(k) || [0, 0]; b[0] += r * r; b[1]++; blocks.set(k, b); }
  const keys = [...blocks.keys()].sort((a, b) => a - b);
  const db = keys.map(k => { const [s, n] = blocks.get(k); return 10 * Math.log10(s / n + 1e-12); });
  const s = [...db].sort((a, b) => a - b), floor = s[Math.floor(s.length * 0.1)], voice = s[Math.floor(s.length * 0.9)];
  const thr = floor - 8, drops = [];
  for (let i = 0; i < db.length;) {
    let j = i; while (j < db.length && db[j] <= thr) j++;
    const n = j - i;
    if (n >= 3 && n <= 30 && i > 0 && j < db.length) {
      const after = db.slice(j, j + 6), a = after.reduce((x, y) => x + y, 0) / after.length;
      drops.push({ t: +(keys[i] * 0.05).toFixed(2), ms: n * 50, afterVsVoice: +(a - voice).toFixed(1) });
    }
    i = Math.max(i + 1, j);
  }
  const secs = db.length * 0.05, med = a => { const q = [...a].sort((x, y) => x - y); return q[q.length >> 1]; };
  return { seconds: +secs.toFixed(1), floor: +floor.toFixed(1), drops: drops.length, perMinute: +(drops.length / secs * 60).toFixed(1),
    medianMs: drops.length ? med(drops.map(d => d.ms)) : null, loudAfter: drops.filter(d => d.afterVsVoice >= -6).length, list: drops };
};

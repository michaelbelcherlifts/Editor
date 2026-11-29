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

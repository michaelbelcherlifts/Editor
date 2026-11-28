// When captions change against when words start. Paste into a YouTube /shorts/ page in the
// browser pane, then:
//   capstart(y0, y1, maxSec)   plays once, watching the band y0..y1 (shares of the height) where
//                              the captions sit (read it first with textmap.js txgrab/txshow)
//   capana()                   once __cap.done: caption changes, speech onsets and their offsets
// A caption change is a jump in which pixels of the band are white (r, g and b above 215).
// Speech onsets are spectral-flux peaks, moved later by the player's output delay as in avsync.js.
window.capstart = async function (y0, y1, maxSec) {
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0);
  window.__cap = { rows: [], done: false, band: [y0, y1] };
  const ac = window.__ac || (window.__ac = new AudioContext()); await ac.resume();
  if (!v.__src) {
    v.__src = ac.createMediaElementSource(v); v.__an = ac.createAnalyser();
    v.__an.fftSize = 512; v.__an.smoothingTimeConstant = 0;
    const g = ac.createGain(); g.gain.value = 0.0001;
    v.__src.connect(v.__an); v.__an.connect(g); g.connect(ac.destination);
  }
  const an = v.__an, fd = new Float32Array(an.frequencyBinCount); let pf = null;
  const W = 108, H = 192, c = document.createElement('canvas'); c.width = W; c.height = H;
  const x = c.getContext('2d', { willReadFrequently: true });
  const r0 = Math.floor(y0 * H), r1 = Math.ceil(y1 * H);
  let prev = null, lastT = -1, maxT = 0;
  v.loop = false; v.muted = false; v.playbackRate = 1; v.pause(); v.currentTime = 0;
  await new Promise(r => setTimeout(r, 400)); await v.play();
  const ch = new MessageChannel(); const end = Math.min(v.duration, maxSec || 999) - 0.05;
  const step = () => {
    const t = v.currentTime;
    if (t !== lastT) {
      an.getFloatFrequencyData(fd); let fl = 0;
      if (pf) for (let i = 0; i < fd.length; i++) { const a = 10 ** (fd[i] / 20), b = 10 ** (pf[i] / 20); if (a > b) fl += a - b; }
      pf = fd.slice();
      x.drawImage(v, 0, 0, W, H);
      const p = x.getImageData(0, r0, W, r1 - r0).data, m = new Uint8Array(p.length / 4);
      for (let i = 0; i < m.length; i++) m[i] = p[i * 4] > 215 && p[i * 4 + 1] > 215 && p[i * 4 + 2] > 215 ? 1 : 0;
      let xo = 0, on = 0; if (prev) for (let i = 0; i < m.length; i++) { xo += m[i] ^ prev[i]; on += m[i]; }
      prev = m;
      if (t < maxT - 1) { __cap.done = true; v.pause(); return; }
      maxT = Math.max(maxT, t); lastT = t;
      __cap.rows.push([+t.toFixed(3), xo, on, +fl.toFixed(3)]);
    }
    if (v.currentTime < end && !v.ended) ch.port2.postMessage(0); else { __cap.done = true; v.pause(); }
  };
  ch.port1.onmessage = step; ch.port2.postMessage(0);
  return 'started';
};
window.capana = function (minXor) {
  const lat = (__ac.baseLatency || 0) + (__ac.outputLatency || 0), rs = __cap.rows;
  const xs = rs.map(r => r[1]).filter(v => v > 0).sort((a, b) => a - b);
  const th = Math.max(minXor || 12, (xs[Math.floor(xs.length * 0.5)] || 0) * 5);
  const changes = [];
  for (let i = 1; i < rs.length - 1; i++)
    if (rs[i][1] >= th && rs[i][1] >= rs[i - 1][1] && rs[i][1] >= rs[i + 1][1] && (!changes.length || rs[i][0] - changes.at(-1) > 0.12)) changes.push(rs[i][0]);
  const fv = rs.map(r => r[3]).sort((a, b) => a - b);
  const fth = Math.max(fv[Math.floor(fv.length * 0.9)], fv[Math.floor(fv.length / 2)] * 4), on = [], W = 20;
  for (let i = W; i < rs.length - W; i++) {
    const f = rs[i][3]; if (f < fth) continue; let mx = true;
    for (let j = i - W; j <= i + W; j++) if (rs[j][3] > f) { mx = false; break; }
    if (mx && (!on.length || rs[i][0] + lat - on.at(-1) > 0.08)) on.push(rs[i][0] + lat);
  }
  const near = (c, w) => { let b = null; for (const o of on) { const d = o - c; if (Math.abs(d) <= w && (b === null || Math.abs(d) < Math.abs(b))) b = d; } return b; };
  const offs = changes.map(c => near(c, 0.25)).filter(v => v !== null).map(v => Math.round(v * 1000)).sort((a, b) => a - b);
  const hit = sh => changes.filter(c => near(c + sh, 0.05) !== null).length / Math.max(1, changes.length);
  const shifts = []; for (let s = 0.2; s < 1.8; s += 0.05) shifts.push(s);
  const holds = changes.slice(1).map((c, i) => c - changes[i]).sort((a, b) => a - b);
  const dur = rs.at(-1)[0];
  return {
    dur, latencyMs: Math.round(lat * 1000), threshold: th, changes: changes.length,
    changesPerSec: +(changes.length / dur).toFixed(2), onsetsPerSec: +(on.length / dur).toFixed(2),
    medianHold: holds.length ? +holds[Math.floor(holds.length / 2)].toFixed(2) : null,
    onOnset50ms: +hit(0).toFixed(2), chance50ms: +(shifts.map(hit).reduce((a, b) => a + b, 0) / shifts.length).toFixed(2),
    medianOffsetMs: offs.length ? offs[Math.floor(offs.length / 2)] : null,
    quartilesMs: offs.length ? [offs[Math.floor(offs.length / 4)], offs[Math.floor(offs.length * 3 / 4)]] : null,
    offsetsMs: offs, changeTimes: changes.map(c => +c.toFixed(2)),
  };
};

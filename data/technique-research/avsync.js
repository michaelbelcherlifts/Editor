// Paste into a YouTube /shorts/ or /watch page in the browser pane.
// Plays the video once at 1x and records, about every 5 ms: the media time,
// how much the picture changed since the last frame (48x86 thumbnail),
// the audio loudness (RMS) and the spectral flux (how suddenly new sound arrives).
// Then avana() finds cuts and sound onsets and says how they line up.
// Uses a MessageChannel loop so a hidden pane is not throttled.
// Run: await avrun(30)   -> returns the analysis after up to 30 s of video.
window.avsync = async function (maxSec) {
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0);
  window.__av = { rows: [], done: false, err: null };
  const ac = window.__ac || (window.__ac = new AudioContext()); await ac.resume();
  if (!v.__src) {
    v.__src = ac.createMediaElementSource(v); v.__an = ac.createAnalyser();
    v.__an.fftSize = 512; v.__an.smoothingTimeConstant = 0;
    const g = ac.createGain(); g.gain.value = 0.0001;
    v.__src.connect(v.__an); v.__an.connect(g); g.connect(ac.destination);
  }
  const an = v.__an, td = new Float32Array(an.fftSize), fd = new Float32Array(an.frequencyBinCount);
  let pf = null;
  const c = document.createElement('canvas'); c.width = 48; c.height = 86;
  const x = c.getContext('2d', { willReadFrequently: true });
  let prev = null, lastT = -1, maxT = 0;
  v.loop = false; v.muted = false; v.playbackRate = 1; v.pause(); v.currentTime = 0;
  await new Promise(r => setTimeout(r, 400)); await v.play();
  const ch = new MessageChannel(); const end = Math.min(v.duration, maxSec || 999) - 0.05;
  const step = () => {
    try {
      const t = v.currentTime;
      if (t !== lastT) {
        an.getFloatTimeDomainData(td); let r = 0; for (const s of td) r += s * s; r = Math.sqrt(r / td.length);
        an.getFloatFrequencyData(fd); let fl = 0;
        if (pf) for (let i = 0; i < fd.length; i++) { const a = 10 ** (fd[i] / 20), b = 10 ** (pf[i] / 20); if (a > b) fl += a - b; }
        pf = fd.slice();
        x.drawImage(v, 0, 0, 48, 86); const p = x.getImageData(0, 0, 48, 86).data; let d = 0;
        if (prev) { for (let i = 0; i < p.length; i += 4) d += Math.abs(p[i] - prev[i]) + Math.abs(p[i + 1] - prev[i + 1]) + Math.abs(p[i + 2] - prev[i + 2]); d /= (p.length / 4) * 3; }
        prev = p;
        if (t < maxT - 1) { window.__av.done = true; v.pause(); return; } // looped
        maxT = Math.max(maxT, t); lastT = t;
        window.__av.rows.push([+t.toFixed(3), +d.toFixed(1), +r.toFixed(4), +fl.toFixed(3)]);
      }
    } catch (e) { window.__av.err = String(e); }
    if (v.currentTime < end && !v.ended) ch.port2.postMessage(0); else { window.__av.done = true; v.pause(); }
  };
  ch.port1.onmessage = step; ch.port2.postMessage(0);
};
window.avana = function () {
  // The analyser hears audio before it leaves the speakers, and video.currentTime
  // follows what is audible, so onsets are moved later by the output latency.
  const lat = (__ac.baseLatency || 0) + (__ac.outputLatency || 0);
  const rs = __av.rows, fr = rs.filter(r => r[1] > 0);
  const dz = fr.map(r => r[1]).sort((a, b) => a - b), dmed = dz[Math.floor(dz.length / 2)] || 1;
  const th = Math.max(7, dmed * 6), cuts = [];
  for (let i = 1; i < fr.length - 1; i++)
    if (fr[i][1] > th && fr[i][1] >= fr[i - 1][1] && fr[i][1] >= fr[i + 1][1] && (!cuts.length || fr[i][0] - cuts.at(-1) > 0.25)) cuts.push(fr[i][0]);
  const fl = rs.map(r => [r[0], r[3]]), fv = fl.map(a => a[1]).sort((a, b) => a - b);
  const fth = Math.max(fv[Math.floor(fv.length * 0.95)], fv[Math.floor(fv.length / 2)] * 4), on = [], W = 30;
  for (let i = W; i < fl.length - W; i++) {
    const f = fl[i][1]; if (f < fth) continue; let mx = true;
    for (let j = i - W; j <= i + W; j++) if (fl[j][1] > f) { mx = false; break; }
    if (mx && (!on.length || fl[i][0] - on.at(-1) > 0.1)) on.push(fl[i][0] + lat);
  }
  const near = (c, w) => { let b = null; for (const o of on) { const d = o - c; if (Math.abs(d) <= w && (b === null || Math.abs(d) < Math.abs(b))) b = d; } return b; };
  const offs = cuts.map(c => near(c, 0.2)).filter(x => x !== null).map(x => Math.round(x * 1000)).sort((a, b) => a - b);
  const W1 = 0.042; // about one frame either side
  const hit = sh => cuts.filter(c => near(c + sh, W1) !== null).length / Math.max(1, cuts.length);
  const shifts = []; for (let s = 0.2; s < 1.8; s += 0.05) shifts.push(s);
  const chance = shifts.map(hit).reduce((a, b) => a + b, 0) / shifts.length;
  const rv = rs.map(r => r[2]).sort((a, b) => a - b), rmed = rv[Math.floor(rv.length / 2)] || 1e-6;
  const rmsAt = (t, w) => { const s = rs.filter(r => Math.abs(r[0] - t) <= w).map(r => r[2]); return s.length ? s.reduce((a, b) => a + b, 0) / s.length : 0; };
  const cont = cuts.map(c => +(rmsAt(c, 0.04) / rmed).toFixed(2));
  const dur = rs.at(-1)[0], shots = cuts.map((c, i) => c - (i ? cuts[i - 1] : 0)).sort((a, b) => a - b);
  return {
    dur, latencyMs: Math.round(lat * 1000), cuts: cuts.length, cutsPerMin: +(cuts.length / dur * 60).toFixed(1),
    medianShot: shots.length ? +shots[Math.floor(shots.length / 2)].toFixed(2) : null,
    onsetsPerSec: +(on.length / dur).toFixed(2),
    cutOnOnset1f: +hit(0).toFixed(2), chance1f: +chance.toFixed(2),
    medianOffsetMs: offs.length ? offs[Math.floor(offs.length / 2)] : null,
    nearestOnsetMs: offs, quietCuts: cont.filter(x => x < 0.35).length, soundLoudnessAtCut: cont,
    cutTimes: cuts.map(c => +c.toFixed(2)),
  };
};
window.avrun = async function (maxSec) {
  await avsync(maxSec);
  for (let i = 0; i < 400 && !__av.done; i++) await new Promise(r => setTimeout(r, 250));
  return avana();
};

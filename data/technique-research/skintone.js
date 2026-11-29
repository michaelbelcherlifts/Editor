// Skin tone on a reference Short: which hue and how much colour its skin has after the creator's grade.
// Paste into a YouTube /shorts/ page in the browser pane, then:  await skinrun(36)
// Seeks to one frame a second (paused), draws it 90 px wide and weighs every pixel by how much it is skin,
// the same rule as grade.skin_weight (hue 0-60 degrees around 30, saturation 0.17-0.8, not near black).
// Returns the skin-weighted median hue and saturation, the hue's spread (25th to 75th percentile) and the
// share of the frame that reads as skin. Gym walls, wood and tan floors also pass the rule: read the
// share, and trust Shorts where a person fills the frame.
window.skinrun = async function (maxSec) {
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0); v.pause(); v.muted = true;
  const W = 90, H = Math.round(90 * v.videoHeight / v.videoWidth);
  const c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d', { willReadFrequently: true });
  const seek = t => new Promise(r => { v.addEventListener('seeked', r, { once: true }); v.currentTime = t; });
  const hs = [], ss = [], ws = []; let total = 0, frames = 0;
  const clip = (a) => Math.max(0, Math.min(1, a));
  for (let t = 0.5; t < Math.min(v.duration, maxSec || 999); t += 1) {
    await seek(t); x.drawImage(v, 0, 0, W, H); const d = x.getImageData(0, 0, W, H).data; frames++;
    for (let i = 0; i < d.length; i += 4) {
      const r = d[i] / 255, g = d[i + 1] / 255, b = d[i + 2] / 255, mx = Math.max(r, g, b), mn = Math.min(r, g, b);
      total++; if (mx - mn < 1e-6) continue;
      const s = (mx - mn) / mx;
      let h = mx === r ? ((g - b) / (mx - mn)) % 6 : mx === g ? (b - r) / (mx - mn) + 2 : (r - g) / (mx - mn) + 4;
      h = (h * 60 + 360) % 360;
      const w = clip((32 - Math.abs(h - 30)) / 10) * clip((s - 0.17) / 0.1) * clip((0.8 - s) / 0.1) * clip((mx - 0.06) / 0.08);
      if (w > 0.5) { hs.push(h); ss.push(s); ws.push(w); }
    }
  }
  const wq = (vals, p) => { const o = vals.map((v, i) => [v, ws[i]]).sort((a, b) => a[0] - b[0]); const tot = o.reduce((a, q) => a + q[1], 0);
    let acc = 0; for (const [v, w] of o) { acc += w; if (acc >= tot * p) return v; } return null; };
  return { frames, skinShare: +(hs.length / total).toFixed(3), hue: +(wq(hs, 0.5) || 0).toFixed(1),
    hue25: +(wq(hs, 0.25) || 0).toFixed(1), hue75: +(wq(hs, 0.75) || 0).toFixed(1), sat: +(wq(ss, 0.5) || 0).toFixed(3) };
};

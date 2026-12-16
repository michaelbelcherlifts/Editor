// The picture's grade on an Instagram reel (or any page with a playing <video>), with the same
// numbers as stylebrain.style.colour: brightness (mean luma), black and white points (1st and 99th
// percentile of luma), contrast (95th minus 5th), saturation (mean of (max-min)/max), warmth (R minus B).
// Instagram seeks slowly, so it plays at 1x and samples a frame a second (160 px wide).
// Letterbox bars are left out: rows whose mean luma is under 0.03 in a frame do not count.
// In the browser pane:  await colstart(30)  then, when __col.done:  colana()
window.colstart = async function (maxSec) {
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0);
  const W = 160, H = Math.round(160 * v.videoHeight / v.videoWidth);
  const c = document.createElement('canvas'); c.width = W; c.height = H;
  const x = c.getContext('2d', { willReadFrequently: true });
  window.__col = { luma: [], sat: [], r: 0, g: 0, b: 0, n: 0, frames: 0, done: false, dur: v.duration };
  v.loop = false; v.muted = true; v.pause(); v.currentTime = 0;
  await new Promise(r => setTimeout(r, 400)); await v.play();
  const end = Math.min(v.duration, maxSec || 999) - 0.2, ch = new MessageChannel();
  let last = -1;
  const step = () => {
    const t = v.currentTime;
    if (t - last >= 1.0 && t > 0.3) {
      last = t; x.drawImage(v, 0, 0, W, H);
      const p = x.getImageData(0, 0, W, H).data;
      for (let y = 0; y < H; y++) {
        let rowL = 0;
        for (let i = 0; i < W; i++) { const k = (y * W + i) * 4; rowL += (0.2126 * p[k] + 0.7152 * p[k + 1] + 0.0722 * p[k + 2]) / 255; }
        if (rowL / W < 0.03) continue;
        for (let i = 0; i < W; i += 2) {
          const k = (y * W + i) * 4, r = p[k] / 255, g = p[k + 1] / 255, b = p[k + 2] / 255;
          const L = 0.2126 * r + 0.7152 * g + 0.0722 * b, mx = Math.max(r, g, b), mn = Math.min(r, g, b);
          __col.luma.push(L); __col.sat.push(mx > 0.02 ? (mx - mn) / mx : 0);
          __col.r += r; __col.g += g; __col.b += b; __col.n++;
        }
      }
      __col.frames++;
    }
    if (v.currentTime < end && !v.ended) ch.port2.postMessage(0); else { __col.done = true; v.pause(); }
  };
  ch.port1.onmessage = step; ch.port2.postMessage(0);
  return 'started';
};
window.colana = function () {
  const s = Float32Array.from(__col.luma).sort(), q = f => s[Math.floor(f * (s.length - 1))];
  const n = __col.n, mean = a => a.reduce((p, v) => p + v, 0) / a.length, r3 = v => +v.toFixed(3);
  return { frames: __col.frames, brightness: r3(mean(__col.luma)), black_point: r3(q(0.01)), white_point: r3(q(0.99)),
    contrast: r3(q(0.95) - q(0.05)), saturation: r3(mean(__col.sat)), warmth: r3((__col.r - __col.b) / n) };
};

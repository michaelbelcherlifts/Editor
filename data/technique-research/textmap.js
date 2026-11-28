// Where and when on-screen text appears in a Short. Paste into a YouTube /shorts/ page
// in the browser pane (the cloud container cannot reach YouTube), then:
//   txstart(60)            plays once from the start, sampling every ~100 ms
//   txana()                once __tx.done: the text heat map and the timeline
//   txsheet(cols, every)   draws a contact sheet over the page for a screenshot, to check by eye
// Text is found as "stroke" pixels: a bright, white or yellow pixel with a very dark pixel
// within two pixels of it (the outline or shadow every burned-in caption has), counted in a
// 9 x 16 grid. Faces and gym lights also make a few; a cell counts as text when it holds
// several times the video's usual amount. Check the map against the sheet.
window.txstart = async function (maxSec) {
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0);
  window.__tx = { rows: [], frames: [], done: false, W: 108, H: 192 };
  const W = 108, H = 192, c = document.createElement('canvas'); c.width = W; c.height = H;
  const x = c.getContext('2d', { willReadFrequently: true });
  const big = document.createElement('canvas'); big.width = 180; big.height = 320;
  const bx = big.getContext('2d');
  v.loop = false; v.muted = true; v.playbackRate = 1; v.pause(); v.currentTime = 0;
  await new Promise(r => setTimeout(r, 400)); await v.play();
  const end = Math.min(v.duration, maxSec || 999) - 0.1, ch = new MessageChannel();
  let last = -1, lastFrame = -9, maxT = 0;
  const step = () => {
    const t = v.currentTime;
    if (t < maxT - 1) { __tx.done = true; v.pause(); return; }
    maxT = Math.max(maxT, t);
    if (t - last >= 0.1) {
      last = t; x.drawImage(v, 0, 0, W, H);
      const p = x.getImageData(0, 0, W, H).data, L = new Uint8Array(W * H), B = new Uint8Array(W * H);
      for (let i = 0; i < W * H; i++) {
        const r = p[i * 4], g = p[i * 4 + 1], b = p[i * 4 + 2];
        L[i] = (r * 3 + g * 6 + b) / 10;
        // white, or yellow (red and green high, blue low)
        B[i] = (r > 205 && g > 205 && b > 205) || (r > 200 && g > 170 && b < 110) ? 1 : 0;
      }
      const grid = new Array(9 * 16).fill(0);
      for (let y = 2; y < H - 2; y++) for (let xx = 2; xx < W - 2; xx++) {
        const i = y * W + xx; if (!B[i]) continue;
        let dark = false;
        for (let dy = -2; dy <= 2 && !dark; dy++) for (let dx = -2; dx <= 2; dx++) if (L[i + dy * W + dx] < 55) { dark = true; break; }
        if (dark) grid[Math.floor(y / 12) * 9 + Math.floor(xx / 12)]++;
      }
      __tx.rows.push([+t.toFixed(2), grid]);
      if (t - lastFrame >= 1.0) { lastFrame = t; bx.drawImage(v, 0, 0, 180, 320); __tx.frames.push([+t.toFixed(1), big.toDataURL('image/jpeg', 0.6)]); }
    }
    if (v.currentTime < end && !v.ended) ch.port2.postMessage(0); else { __tx.done = true; v.pause(); }
  };
  ch.port1.onmessage = step; ch.port2.postMessage(0);
  return 'started';
};
window.txana = function () {
  const rows = __tx.rows, n = rows.length;
  // The usual count per cell, then a cell is "text" when well above it and above a floor.
  const all = rows.flatMap(r => r[1]).sort((a, b) => a - b), base = all[Math.floor(all.length * 0.6)] || 0;
  const th = Math.max(6, base * 4);
  const on = rows.map(r => r[1].map(v => v >= th ? 1 : 0));
  const heat = new Array(144).fill(0); on.forEach(g => g.forEach((v, i) => heat[i] += v));
  const map = []; for (let y = 0; y < 16; y++) map.push(heat.slice(y * 9, y * 9 + 9).map(v => Math.round(100 * v / n)).map(v => String(v).padStart(3)).join(''));
  // Rows of the frame (sixteenths, top = 0) and how often text sits there.
  const rowsOn = []; for (let y = 0; y < 16; y++) rowsOn.push(Math.round(100 * on.filter(g => g.slice(y * 9, y * 9 + 9).some(v => v)).length / n));
  const anyText = Math.round(100 * on.filter(g => g.some(v => v)).length / n);
  // Text appearing: a band of rows that had no text in the last 0.3 s and has it now.
  const events = [];
  const band = g => { const r = []; for (let y = 0; y < 16; y++) if (g.slice(y * 9, y * 9 + 9).filter(v => v).length >= 2) r.push(y); return r; };
  for (let i = 3; i < n; i++) {
    const now = band(on[i]), before = new Set([...band(on[i - 1]), ...band(on[i - 2]), ...band(on[i - 3])]);
    const fresh = now.filter(y => !before.has(y) && !before.has(y - 1) && !before.has(y + 1));
    if (fresh.length && (!events.length || rows[i][0] - events.at(-1)[0] > 0.25)) events.push([rows[i][0], fresh[0], fresh.at(-1)]);
  }
  const dur = rows.at(-1)[0];
  return { dur, samples: n, threshold: th, textOnScreenPct: anyText, rowsPct: rowsOn, map, appearances: events.length,
           appearancesPerMin: +(events.length / dur * 60).toFixed(1), events };
};
window.txsheet = function (cols, every) {
  cols = cols || 8; every = every || 2;
  const fr = __tx.frames.filter((f, i) => i % every === 0).slice(0, cols * 2);
  let el = document.getElementById('__txsheet'); if (el) el.remove();
  el = document.createElement('div'); el.id = '__txsheet';
  el.style.cssText = 'position:fixed;inset:0;z-index:999999;background:#222;display:grid;grid-template-columns:repeat(' + cols + ',1fr);gap:2px;padding:2px';
  for (const [t, url] of fr) {
    const d = document.createElement('div'); d.style.cssText = 'position:relative';
    const im = document.createElement('img'); im.src = url; im.style.cssText = 'width:100%;display:block';
    const lab = document.createElement('div'); lab.textContent = t + 's';
    lab.style.cssText = 'position:absolute;left:2px;top:2px;background:#f0f;color:#fff;font:bold 12px sans-serif;padding:1px 3px';
    // guide lines every quarter of the height
    for (const q of [0.25, 0.5, 0.75]) { const g = document.createElement('div'); g.style.cssText = 'position:absolute;left:0;right:0;top:' + (q * 100) + '%;border-top:1px dashed rgba(0,255,255,.7)'; d.appendChild(g); }
    d.append(im, lab); el.appendChild(d);
  }
  document.body.appendChild(el);
  return fr.length + ' frames';
};

// Quicker look by eye: grab frames by seeking (no playback), then show 6 at a time with
// guide lines every 10% of the height for a screenshot.
window.txgrab = async function (every, upto) {
  const v = [...document.querySelectorAll('video')].find(x => x.duration > 0); v.pause();
  const big = document.createElement('canvas'); big.width = 270; big.height = 480; const bx = big.getContext('2d');
  window.__tx = window.__tx || {}; __tx.frames = [];
  for (let t = 0.05; t < Math.min(v.duration, upto || 60); t += every || 3) {
    await new Promise(r => { v.addEventListener('seeked', r, { once: true }); v.currentTime = t; });
    bx.drawImage(v, 0, 0, 270, 480); __tx.frames.push([+t.toFixed(1), big.toDataURL('image/jpeg', 0.7)]);
  }
  return { frames: __tx.frames.length, dur: v.duration };
};
window.txshow = function (idx, h) {
  h = h || 440; let el = document.getElementById('__txsheet'); if (el) el.remove();
  el = document.createElement('div'); el.id = '__txsheet';
  el.style.cssText = 'position:fixed;inset:0;z-index:999999;background:#222;display:flex;flex-wrap:wrap;gap:3px;padding:2px;align-items:flex-start';
  for (const i of idx) {
    if (!__tx.frames[i]) continue; const [t, url] = __tx.frames[i];
    const d = document.createElement('div'); d.style.cssText = `position:relative;height:${h}px;width:${h * 9 / 16}px;flex:none`;
    const im = document.createElement('img'); im.src = url; im.style.cssText = 'height:100%;width:100%;display:block';
    const lab = document.createElement('div'); lab.textContent = t + 's';
    lab.style.cssText = 'position:absolute;left:2px;top:2px;background:#f0f;color:#fff;font:bold 12px sans-serif;padding:1px 3px';
    d.append(im, lab);
    for (let q = 1; q < 10; q++) { const g = document.createElement('div'); g.style.cssText = 'position:absolute;left:0;right:0;top:' + (q * 10) + '%;border-top:1px dashed rgba(0,255,255,.55)'; const n = document.createElement('span'); n.textContent = q * 10; n.style.cssText = 'position:absolute;right:2px;top:-13px;color:#0ff;font:10px sans-serif'; g.appendChild(n); d.appendChild(g); }
    el.appendChild(d);
  }
  document.body.appendChild(el); return idx.length;
};

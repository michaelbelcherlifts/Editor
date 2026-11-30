// The overworld engine: a story told as a DS-era monster-RPG overworld. A top-down tile world drawn in code
// (16 px tiles, our own pixel art, nothing copied from any game), small four-direction sprites, emote bubbles,
// a typing dialogue box, an area-name sign and pixel pop-ups. 270x480 internal, shown at 4x. window.seek(t) draws a frame.
(() => {
  const S = window.SCENE, IW = 270, IH = 480, TS = 16, CY = 200;
  const cv = document.getElementById('gl'), g = cv.getContext('2d');
  g.imageSmoothingEnabled = false;
  const INK = S.ink || '#2a2238';
  const FONT = "'Press Start 2P'";

  // ---------- small helpers ----------
  const mk = (w, h) => { const c = document.createElement('canvas'); c.width = Math.max(1, Math.ceil(w)); c.height = Math.max(1, Math.ceil(h)); const x = c.getContext('2d'); x.imageSmoothingEnabled = false; return [c, x]; };
  const rgb = h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
  const hexOf = a => '#' + a.map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('');
  const shade = (h, k) => { const c = rgb(h); return hexOf(k < 0 ? c.map(v => v * (1 + k)) : c.map(v => v + (255 - v) * k)); };
  const rnd = seed => { let s = seed >>> 0 || 1; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; };
  const ease = k => { k = Math.max(0, Math.min(1, k)); return k * k * (3 - 2 * k); };
  const pen = x => (a, b, w, h, c) => { x.fillStyle = c; x.fillRect(Math.round(a), Math.round(b), Math.round(w), Math.round(h)); };
  const blob = (R, cx, cy, rx, ry, c) => { for (let y = -ry; y <= ry; y++) { const w = Math.round(rx * Math.sqrt(Math.max(0, 1 - (y * y) / (ry * ry + 0.01)))); if (w > 0 || y === 0) R(cx - w, cy + y, w * 2 + 1, 1, c); } };
  function outline(c, col) {              // a dark pixel around every shape, like hand-drawn sprites
    const [o, x] = mk(c.width + 2, c.height + 2);
    const src = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, w = c.width, h = c.height;
    const a = (i, j) => i >= 0 && j >= 0 && i < w && j < h && src[(j * w + i) * 4 + 3] > 40;
    x.fillStyle = col || INK;
    for (let j = -1; j <= h; j++) for (let i = -1; i <= w; i++) if (!a(i, j) && (a(i - 1, j) || a(i + 1, j) || a(i, j - 1) || a(i, j + 1))) x.fillRect(i + 1, j + 1, 1, 1);
    x.drawImage(c, 1, 1); return o;
  }
  function edgeOf(c) {                     // a dark tone of the thing's own colour, so outlines are soft like that era's art
    const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let r = 0, gg = 0, b = 0, n = 0;
    for (let i = 0; i < d.length; i += 16) if (d[i + 3] > 40) { r += d[i]; gg += d[i + 1]; b += d[i + 2]; n++; }
    if (!n) return INK; return hexOf([r / n * 0.34 + 14, gg / n * 0.32 + 10, b / n * 0.4 + 30]);
  }
  const textCache = {};
  function text(str, px, col, edge, font, drop) {     // crisp pixel text: drawn small, alpha snapped, optional dark edge or soft shadow
    const key = [str, px, col, edge, font, drop].join('|'); if (textCache[key]) return textCache[key];
    const ff = `${px}px ${font || FONT}`;
    const [m, mx] = mk(4, 4); mx.font = ff; const w = Math.ceil(mx.measureText(str).width) + 3;
    const [c, x] = mk(w, px + 4); x.font = ff; x.textBaseline = 'top';
    if (drop) { x.fillStyle = drop; x.fillText(str, 2, 2); x.fillText(str, 2, 1); x.fillText(str, 1, 2); }
    x.fillStyle = col; x.fillText(str, 1, 1);
    const d = x.getImageData(0, 0, c.width, c.height); for (let i = 3; i < d.data.length; i += 4) d.data[i] = d.data[i] > 110 ? 255 : 0; x.putImageData(d, 0, 0);
    return (textCache[key] = edge ? outline(c, edge) : c);
  }
  function wrap(str, n) { const out = []; let cur = ''; for (const w of String(str).split(' ')) { if ((cur + ' ' + w).trim().length > n && cur) { out.push(cur); cur = w; } else cur = (cur + ' ' + w).trim(); } if (cur) out.push(cur); return out; }

  // ---------- ground tiles ----------
  const TILES = {
    grass(R, r, o, f, tx, ty) { R(0, 0, 16, 16, '#78d890'); R(0, 0, 16, 1, '#80e098');     // the regular tuft pattern of that era's grass
      const v = (x, y) => { R(x, y + 1, 1, 2, '#48b068'); R(x + 1, y, 1, 2, '#a8f0b0'); R(x + 2, y + 1, 1, 2, '#48b068'); };
      if ((tx + ty) % 2) { v(2, 3); v(10, 10); } else { v(9, 2); v(3, 11); } },
    tallgrass(R, r, o, f) { R(0, 0, 16, 16, '#58c078'); for (let i = 0; i < 4; i++) for (let j = 0; j < 2; j++) { const x = i * 4 + (j ? 2 : 0) + (f && j ? 1 : 0), y = 1 + j * 8; R(x, y + 2, 1, 5, '#309050'); R(x + 1, y, 1, 6, '#98e8a8'); R(x + 2, y + 2, 1, 5, '#389858'); } },
    flowers(R, r, o, f, tx, ty) { TILES.grass(R, r, o, f, tx, ty); const c = o.color || '#f85870'; [[2, 3], [10, 2], [6, 9], [12, 11]].forEach(([x, y], i) => { const b = (f + i) % 2; R(x, y + b, 3, 3, i % 2 ? '#ffffff' : c); R(x + 1, y + 1 + b, 1, 1, '#f8d848'); R(x + 1, y + 3 + b, 1, 2, '#48b068'); }); },
    asphalt(R, r, o, f, tx, ty) { R(0, 0, 16, 16, '#a0a8b8'); if ((tx * 3 + ty * 5) % 4 === 0) { R(3, 4, 2, 1, '#b0b8c8'); R(11, 12, 2, 1, '#9098a8'); } if ((tx + ty * 2) % 5 === 0) R(8, 7, 1, 1, '#9098a8'); },
    pavement(R, r) { R(0, 0, 16, 16, '#f0e4c0'); R(0, 15, 16, 1, '#d0c098'); R(15, 0, 1, 16, '#d0c098'); R(0, 0, 15, 1, '#fff8e0'); R(0, 0, 1, 15, '#fff8e0'); },
    kerb(R) { R(0, 0, 16, 16, '#f0e4c0'); R(0, 8, 16, 2, '#fff8e0'); R(0, 10, 16, 3, '#c8b890'); R(0, 13, 16, 3, '#788090'); },
    sand(R, r, o, f, tx, ty) { R(0, 0, 16, 16, '#f0e0a8'); if ((tx + ty) % 2) { R(3, 4, 2, 1, '#d8c888'); R(10, 11, 2, 1, '#d8c888'); } else R(8, 6, 2, 1, '#fff0c0'); },
    path(R, r, o, f, tx, ty) { R(0, 0, 16, 16, '#e8d098'); if ((tx + ty) % 2) { R(2, 3, 3, 1, '#d0b878'); R(11, 12, 2, 1, '#d0b878'); } else { R(9, 5, 2, 1, '#f8e8b8'); R(4, 12, 2, 1, '#d0b878'); } },
    wood(R, r, o, f, tx, ty) { R(0, 0, 16, 16, '#e8b878'); R(0, 7, 16, 1, '#c89050'); R(0, 15, 16, 1, '#c89050'); R(tx % 2 ? 5 : 11, 0, 1, 7, '#c89050'); R(tx % 2 ? 11 : 4, 8, 1, 7, '#c89050'); R(1, 1, 4, 1, '#f8d098'); R(8, 9, 3, 1, '#f8d098'); },
    darkwood(R, r, o, f, tx, ty) { R(0, 0, 16, 16, '#b890c0'); R(0, 7, 16, 1, '#9870a8'); R(0, 15, 16, 1, '#9870a8'); R(tx % 2 ? 5 : 11, 0, 1, 7, '#9870a8'); R(tx % 2 ? 11 : 4, 8, 1, 7, '#9870a8'); R(1, 1, 4, 1, '#d0b0d8'); },
    tile(R, r, o, f, tx, ty) { const a = o.color || '#e8e0d0', b = o.color2 || shade(a, -0.12); R(0, 0, 16, 16, (tx + ty) % 2 ? a : b); R(0, 15, 16, 1, shade(b, -0.1)); R(15, 0, 1, 16, shade(b, -0.1)); },
    carpet(R, r, o) { const c = o.color || '#b04858'; R(0, 0, 16, 16, c); for (let i = 0; i < 6; i++) R(Math.floor(r() * 15), Math.floor(r() * 15), 1, 1, shade(c, r() < 0.5 ? 0.12 : -0.12)); },
    water(R, r, o, f) { R(0, 0, 16, 16, '#58a0e8'); R((2 + f * 3) % 16, 4, 5, 1, '#a0d0f8'); R((9 + f * 3) % 16, 11, 4, 1, '#a0d0f8'); },
    void(R) { R(0, 0, 16, 16, '#14121c'); },
  };

  // ---------- things in the world (drawn in code; origin is the top-left of each little canvas) ----------
  const ROSE = ['#f05868', '#f890b0', '#f8d848', '#ffffff', '#e83850', '#f8a0c0'];
  const BOOK = ['#c84848', '#4878c8', '#e8c048', '#58a868', '#8858b8', '#e8e0d0', '#384868'];
  const THINGS = {
    tree: { w: 32, h: 46, draw(R) { R(12, 34, 8, 11, '#b08050'); R(12, 34, 2, 11, '#886038'); R(18, 34, 2, 11, '#c89868'); R(10, 44, 12, 2, '#886038');    // three round tiers, the way trees were drawn then
      blob(R, 16, 27, 15, 8, '#288850'); blob(R, 16, 25, 14, 7, '#40a868'); blob(R, 16, 17, 12, 7, '#288850'); blob(R, 16, 15, 11, 6, '#48b870'); blob(R, 16, 8, 8, 6, '#288850'); blob(R, 16, 6, 7, 5, '#58c880');
      [[11, 4], [8, 13], [20, 12], [6, 23], [14, 22], [23, 24]].forEach(([x, y]) => { R(x, y, 3, 1, '#a0f0b0'); R(x + 1, y + 1, 2, 1, '#78d890'); }); } },
    palm: { w: 36, h: 60, draw(R) { for (let i = 0; i < 9; i++) { R(16 + (i > 5 ? 1 : 0), 22 + i * 4, 5, 4, i % 2 ? '#a07848' : '#b88858'); R(16 + (i > 5 ? 1 : 0), 25 + i * 4, 5, 1, '#7a5830'); }
      [[-12, 4], [12, 4], [-9, -4], [9, -4], [0, -7]].forEach(([dx, dy], i) => { blob(R, 18 + dx, 18 + dy, 8, 4, i < 2 ? '#2c8848' : '#48a858'); R(18 + dx - 5, 17 + dy, 10, 1, '#78c878'); }); blob(R, 18, 20, 4, 3, '#207038'); } },
    bush: { w: 16, h: 14, draw(R) { blob(R, 8, 8, 7, 5, '#288850'); blob(R, 8, 7, 6, 4, '#48b870'); R(4, 4, 3, 1, '#a0f0b0'); R(9, 6, 2, 1, '#a0f0b0'); } },
    flowerbed: { size: o => [o.w * 16, 12], anim: true, draw(R, o, x, w, h, f) { R(0, 3, w, 9, '#b08050'); R(0, 3, w, 2, '#c89868'); R(1, 5, w - 2, 5, '#806040'); for (let i = 0; i * 6 + 2 < w - 3; i++) { const b = (i + f) % 2; R(i * 6 + 3, 4 + b, 1, 4, '#48b068'); R(i * 6 + 2, 1 + b, 3, 3, ROSE[i % 6]); R(i * 6 + 3, 2 + b, 1, 1, '#f8d848'); } } },
    fence: { size: o => [o.w * 16, 13], draw(R, o, x, w) { R(0, 4, w, 2, '#ffffff'); R(0, 9, w, 2, '#e0e0e8'); for (let i = 1; i < w; i += 5) { R(i, 1, 3, 12, '#ffffff'); R(i + 1, 0, 1, 1, '#ffffff'); R(i + 2, 2, 1, 11, '#d0d0d8'); } } },
    vending: { w: 16, h: 30, glow: true, draw(R, o) { const c = o.color || '#e84858'; R(0, 0, 16, 30, c); R(0, 0, 16, 2, shade(c, 0.4)); R(14, 0, 2, 30, shade(c, -0.3)); R(2, 4, 9, 14, '#d8f0ff'); for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) R(3 + j * 3, 5 + i * 4, 2, 3, ['#f8d848', '#58c880', '#f890b0', '#58a0e8'][(i + j) % 4]); R(12, 6, 2, 6, '#383848'); R(2, 21, 10, 5, '#383848'); R(3, 22, 8, 1, '#687080'); } },
    mailbox: { w: 10, h: 18, draw(R) { R(4, 8, 2, 10, '#886038'); R(0, 0, 10, 9, '#e84858'); R(0, 0, 10, 2, '#f87888'); R(2, 4, 6, 1, '#ffffff'); R(8, 2, 2, 3, '#f8d848'); } },
    post: { w: 22, h: 20, draw(R, o, x) { R(9, 10, 3, 10, '#886038'); R(0, 0, 22, 12, '#c89868'); R(0, 0, 22, 2, '#e8c088'); R(0, 10, 22, 2, '#886038'); R(3, 4, 16, 1, '#886038'); R(3, 7, 11, 1, '#886038'); } },
    tv: { w: 24, h: 26, glow: true, anim: true, draw(R, o, x, w, h, f) { R(0, 12, 24, 14, '#b08050'); R(0, 12, 24, 2, '#c89868'); R(2, 17, 9, 7, '#886038'); R(13, 17, 9, 7, '#886038'); R(2, 0, 20, 13, '#383848'); R(4, 2, 16, 9, f ? '#78c8f8' : '#68b8f0'); R(5, 3, 5, 2, '#d8f0ff'); R(14, 7 - f, 3, 3, '#f8d848'); R(8, 20, 3, 1, '#f8d848'); },
      },
    console: { w: 12, h: 6, draw(R) { R(0, 1, 12, 5, '#e8e8f0'); R(0, 1, 12, 1, '#ffffff'); R(2, 3, 3, 1, '#383848'); R(8, 3, 2, 2, '#e84858'); R(5, 0, 2, 1, '#383848'); } },
    bed: { w: 18, h: 30, draw(R, o) { const c = o.color || '#58a0e8'; R(0, 0, 18, 30, '#b08050'); R(1, 1, 16, 28, '#ffffff'); R(3, 2, 12, 6, '#f0f0f8'); R(3, 7, 12, 1, '#d0d0e0'); R(1, 10, 16, 19, c); R(1, 10, 16, 2, shade(c, 0.35)); R(1, 27, 16, 2, shade(c, -0.25)); } },
    pc: { w: 16, h: 22, glow: true, anim: true, draw(R, o, x, w, h, f) { R(0, 8, 16, 14, '#d8d8e0'); R(0, 8, 16, 2, '#f0f0f8'); R(2, 0, 12, 10, '#687080'); R(3, 1, 10, 7, f ? '#58d8a0' : '#48c890'); R(4, 2, 4, 1, '#d8fff0'); R(3, 14, 10, 2, '#a0a0b0'); R(11, 18, 3, 2, '#e84858'); } },
    mat: { flat: true, noEdge: true, size: o => [(o.w || 2) * 16, 10], draw(R, o, x, w) { const c = o.color || '#e84858'; R(0, 0, w, 10, shade(c, -0.25)); R(1, 1, w - 2, 8, c); for (let i = 3; i < w - 3; i += 4) R(i, 4, 2, 2, shade(c, 0.4)); } },
    hedge: { size: o => [o.w * 16, 14], draw(R, o) { R(0, 2, o.w * 16, 12, '#2c8848'); R(0, 2, o.w * 16, 4, '#48a858'); for (let x = 2; x < o.w * 16; x += 7) R(x, 3, 3, 1, '#78c878'); } },
    bollard: { w: 6, h: 12, draw(R, o) { const c = o.color || '#e83850'; R(0, 1, 6, 11, c); R(1, 0, 4, 1, c); R(1, 1, 1, 9, shade(c, 0.4)); R(0, 9, 6, 1, shade(c, -0.3)); } },
    lamp: { w: 14, h: 50, draw(R) { R(6, 6, 2, 44, '#8890a0'); R(5, 46, 4, 4, '#687080'); R(0, 2, 14, 4, '#687080'); R(1, 6, 4, 2, '#f8f0a0'); R(9, 6, 4, 2, '#f8f0a0'); } },
    car: { w: 24, h: 38, draw(R, o) { const c = o.color || '#e83850', d = shade(c, -0.25), l = shade(c, 0.3), up = o.face === 'up';
      R(1, 6, 22, 30, c); R(2, 4, 20, 2, c); R(2, 36, 20, 1, d); R(0, 9, 1, 7, '#22222a'); R(23, 9, 1, 7, '#22222a'); R(0, 26, 1, 7, '#22222a'); R(23, 26, 1, 7, '#22222a');
      R(3, 13, 18, 14, l); R(4, 14, 16, 12, c); R(3, up ? 9 : 26, 18, 4, '#88c8f0'); R(4, up ? 10 : 27, 5, 1, '#d8f0ff'); R(3, up ? 27 : 10, 18, 3, '#6898c0');
      R(2, up ? 4 : 34, 5, 2, up ? '#f8f0a0' : '#f8f0a0'); R(17, up ? 4 : 34, 5, 2, '#f8f0a0'); R(2, up ? 34 : 5, 4, 2, '#c83838'); R(18, up ? 34 : 5, 4, 2, '#c83838'); R(1, 20, 1, 12, d); R(22, 20, 1, 12, d); } },
    rosecart: { w: 22, h: 30, draw(R, o) { R(2, 12, 18, 12, '#c8ccd8'); for (let x = 4; x < 20; x += 3) R(x, 12, 1, 12, '#8890a0'); R(2, 17, 18, 1, '#8890a0'); R(2, 23, 18, 1, '#687080'); R(0, 10, 22, 2, '#e83850');
      R(3, 24, 2, 3, '#687080'); R(17, 24, 2, 3, '#687080'); R(2, 27, 4, 3, '#22222a'); R(16, 27, 4, 3, '#22222a');
      const r = rnd(7); for (let i = 0; i < 16; i++) { const x = 2 + (i % 8) * 2.4, y = 2 + Math.floor(i / 8) * 4 + Math.floor(r() * 2); R(x + 1, y + 3, 1, 7 - Math.floor(i / 8) * 3, '#3c9048'); R(x, y, 3, 3, ROSE[i % 6]); R(x + 1, y + 1, 1, 1, shade(ROSE[i % 6], -0.25)); } } },
    emptycart: { w: 22, h: 20, draw(R) { R(2, 2, 18, 12, '#c8ccd8'); for (let x = 4; x < 20; x += 3) R(x, 2, 1, 12, '#8890a0'); R(2, 7, 18, 1, '#8890a0'); R(0, 0, 22, 2, '#e83850'); R(3, 14, 2, 3, '#687080'); R(17, 14, 2, 3, '#687080'); R(2, 17, 4, 3, '#22222a'); R(16, 17, 4, 3, '#22222a'); } },
    bucket: { w: 12, h: 18, draw(R, o) { const c = o.color || '#4878c8'; R(2, 9, 8, 9, c); R(1, 8, 10, 2, shade(c, 0.3)); R(2, 16, 8, 2, shade(c, -0.3)); for (let i = 0; i < 4; i++) { R(2 + i * 2.5, 4, 1, 5, '#3c9048'); R(1 + i * 2.5, 1 + (i % 2) * 2, 3, 3, ROSE[(i + (o.k || 0)) % 6]); } } },
    rose: { w: 8, h: 4, draw(R) { R(0, 2, 5, 1, '#3c9048'); R(5, 0, 3, 3, '#e83850'); R(6, 1, 1, 1, '#a02038'); } },
    sign: { size: o => { const ls = String(o.text || '').split('|'); return [Math.max(...ls.map(l => l.length)) * 8 + 8, ls.length * 10 + 16]; }, draw(R, o, x, w, h) { const ls = String(o.text || '').split('|');
      R(w / 2 - 1, h - 10, 3, 10, '#8a6040'); R(0, 0, w, h - 8, o.color || '#f8f0d8'); R(0, h - 10, w, 2, shade(o.color || '#f8f0d8', -0.25)); ls.forEach((l, i) => x.drawImage(text(l, 8, o.ink || '#c83838'), 3, 2 + i * 10)); } },
    bench: { w: 30, h: 14, draw(R) { R(0, 0, 30, 4, '#b88858'); R(0, 4, 30, 1, '#8a6040'); R(0, 6, 30, 4, '#c89860'); R(2, 10, 3, 4, '#505868'); R(25, 10, 3, 4, '#505868'); } },
    bin: { w: 10, h: 14, draw(R) { R(1, 2, 8, 12, '#506858'); R(0, 0, 10, 3, '#384840'); R(3, 5, 1, 7, '#688870'); R(6, 5, 1, 7, '#688870'); } },
    carts: { w: 44, h: 18, draw(R) { for (let i = 0; i < 5; i++) { R(i * 7, 2, 14, 9, '#c8ccd8'); R(i * 7, 2, 1, 9, '#8890a0'); R(i * 7, 6, 14, 1, '#8890a0'); R(i * 7 + 12, 0, 2, 3, '#e83850'); R(i * 7 + 2, 11, 2, 3, '#687080'); R(i * 7 + 1, 14, 3, 3, '#22222a'); } R(38, 11, 2, 3, '#687080'); R(37, 14, 3, 3, '#22222a'); } },
    crate: { w: 14, h: 14, draw(R, o) { const c = o.color || '#c8a060'; R(0, 0, 14, 14, c); R(0, 0, 14, 4, shade(c, 0.25)); R(0, 4, 14, 1, shade(c, -0.3)); R(4, 7, 6, 3, '#f8f0d8'); } },
    building: { size: o => [o.w * 16, o.h * 16], draw(R, o, x, w, h) { const wall = o.wall || '#f8f0d8', roof = o.roof || '#e85860', band = o.band || roof, rh = Math.round(h * 0.42);
      // a shingled roof seen from above the eaves, a lit ridge on top, a shadow under the eave
      R(0, 0, w, rh, roof); for (let y = 2, k = 0; y < rh; y += 6, k++) { R(0, y + 5, w, 1, shade(roof, -0.28)); for (let bx = k % 2 ? 4 : 0; bx < w; bx += 8) R(bx, y, 1, 5, shade(roof, -0.16)); R(0, y, w, 1, shade(roof, 0.18)); }
      R(0, 0, w, 3, shade(roof, 0.45)); R(0, rh - 3, w, 3, shade(roof, -0.4)); R(0, 0, 2, rh, shade(roof, 0.3)); R(w - 2, 0, 2, rh, shade(roof, -0.3));
      R(0, rh, w, h - rh, wall); R(0, rh, w, 3, shade(wall, -0.28)); for (let y = rh + 9; y < h; y += 7) R(0, y, w, 1, shade(wall, -0.09)); R(0, h - 4, w, 4, shade(wall, -0.2)); R(w - 2, rh, 2, h - rh, shade(wall, -0.15));
      R(0, rh + 3, w, 13, band); R(0, rh + 15, w, 1, shade(band, -0.35)); R(0, rh + 3, w, 1, shade(band, 0.4));
      if (o.sign) { const t = text(o.sign, 8, o.signInk || '#ffffff'); const sx = Math.round((o.signAt != null ? o.signAt * 16 : w / 2) - t.width / 2); R(sx - 4, rh + 4, t.width + 8, 11, shade(band, -0.3)); x.drawImage(t, sx, rh + 5); }
      (o.windows || []).forEach(wx => { const X = wx * 16, Y = h - 30; R(X, Y, 32, 20, '#ffffff'); R(X + 2, Y + 2, 28, 16, '#78c0f0'); R(X + 15, Y + 2, 2, 16, '#ffffff'); R(X + 2, Y + 9, 28, 1, '#ffffff'); for (let k = 0; k < 5; k++) { R(X + 4 + k, Y + 7 - k, 1, 1, '#d8f0ff'); R(X + 19 + k, Y + 7 - k, 1, 1, '#d8f0ff'); } R(X - 1, Y + 20, 34, 2, shade(wall, -0.3)); });
      (o.posters || []).forEach(([px, c, ink]) => { R(px * 16 + 2, h - 30, 12, 18, c); R(px * 16 + 4, h - 27, 8, 2, ink); R(px * 16 + 4, h - 23, 6, 2, ink); R(px * 16 + 4, h - 19, 8, 2, ink); });
      if (o.door != null) { const dx = o.door * 16; R(dx - 3, h - 36, 38, 6, shade(band, -0.15)); R(dx - 3, h - 36, 38, 1, shade(band, 0.4)); R(dx, h - 30, 32, 30, '#505870'); R(dx + 2, h - 28, 13, 28, '#98d8f8'); R(dx + 17, h - 28, 13, 28, '#98d8f8'); for (let k = 0; k < 6; k++) { R(dx + 4 + k, h - 18 - k, 1, 1, '#e0f8ff'); R(dx + 19 + k, h - 18 - k, 1, 1, '#e0f8ff'); } R(dx + 13, h - 14, 2, 3, '#f8d848'); R(dx + 17, h - 14, 2, 3, '#f8d848'); } } },
    tower: { size: o => [o.w * 16, o.h * 16], draw(R, o, x, w, h) { const c = o.color || '#a8b8c8'; R(0, 0, w, h, c); R(0, 0, w, 3, shade(c, 0.3)); for (let y = 6; y < h - 6; y += 9) for (let wx = 4; wx < w - 6; wx += 9) R(wx, y, 5, 5, (wx + y) % 4 ? '#6888a8' : '#f8f0a0'); R(w - 3, 0, 3, h, shade(c, -0.2)); } },
    // ---- indoors ----
    wall: { size: o => [o.w * 16, (o.h || 3) * 16], draw(R, o, x, w, h) { const c = o.color || '#f0e4c8'; R(0, 0, w, h, c); R(0, 0, w, 5, shade(c, -0.4)); R(0, 5, w, 1, shade(c, 0.4));
      if (o.stripes) for (let px = 4; px < w; px += 8) R(px, 6, 3, h - 18, shade(c, 0.14)); if (o.panel) for (let px = 0; px < w; px += 16) R(px, 6, 1, h - 18, shade(c, -0.1));
      R(0, h - 13, w, 1, shade(c, -0.35)); R(0, h - 12, w, 8, shade(c, -0.18)); R(0, h - 12, w, 1, shade(c, 0.25)); R(0, h - 4, w, 4, shade(c, -0.45)); } },
    desk: { size: o => [o.w * 16, 22], draw(R, o, x, w) { const c = o.color || '#a87848'; R(0, 0, w, 10, shade(c, 0.2)); R(0, 0, w, 1, shade(c, 0.45)); R(0, 10, w, 12, c); R(0, 10, w, 1, shade(c, -0.3)); R(2, 13, 10, 7, shade(c, -0.15)); R(w - 12, 13, 10, 7, shade(c, -0.15)); R(6, 16, 2, 1, '#f8f0a0'); R(w - 8, 16, 2, 1, '#f8f0a0'); } },
    table: { size: o => [o.w * 16, 16], draw(R, o, x, w) { const c = o.color || '#a87848'; R(0, 0, w, 9, shade(c, 0.2)); R(0, 9, w, 3, shade(c, -0.2)); R(1, 12, 2, 4, shade(c, -0.3)); R(w - 3, 12, 2, 4, shade(c, -0.3)); } },
    monitor: { w: 20, h: 18, glow: true, draw(R, o, x, w, h, f) { const c = o.color || '#58e0a0'; R(0, 0, 20, 14, '#22222a'); R(1, 1, 18, 12, shade(c, -0.6)); if (o.text) x.drawImage(text(o.text, 8, c), 2, 3); else { for (let i = 0; i < 4; i++) R(3, 3 + i * 2 + 0, 6 + ((i * 5 + f * 3) % 8), 1, c); }
      R(8, 14, 4, 2, '#505868'); R(5, 16, 10, 2, '#505868'); } },
    bigscreen: { size: o => [o.w * 16, 26], glow: true, draw(R, o, x, w, h, f) { const c = o.color || '#f8d848'; R(0, 0, w, 22, '#22222a'); R(1, 1, w - 2, 20, '#1a1830'); R(2, 2, w - 4, 1, c); R(2, 19, w - 4, 1, c);
      String(o.text || '').split('|').forEach((l, i, a) => { const t = text(l, 8, i % 2 ? '#ffffff' : c); x.drawImage(t, Math.round(w / 2 - t.width / 2), 11 - a.length * 5 + i * 10 + 1); }); R(w / 2 - 3, 22, 6, 2, '#505868'); R(w / 2 - 8, 24, 16, 2, '#505868'); } },
    chair: { w: 14, h: 18, draw(R, o) { const c = o.color || '#c83848'; if (o.face === 'up') { R(1, 0, 12, 14, c); R(2, 1, 2, 12, shade(c, 0.3)); R(6, 2, 2, 10, shade(c, -0.3)); R(3, 14, 2, 4, '#22222a'); R(9, 14, 2, 4, '#22222a'); }
      else { R(1, 0, 12, 9, shade(c, -0.2)); R(1, 9, 12, 5, c); R(1, 9, 12, 1, shade(c, 0.3)); R(3, 14, 2, 4, '#22222a'); R(9, 14, 2, 4, '#22222a'); } } },
    couch: { w: 40, h: 22, draw(R, o) { const c = o.color || '#58a868'; R(0, 0, 40, 12, shade(c, -0.2)); R(0, 8, 40, 10, c); R(0, 8, 40, 1, shade(c, 0.3)); R(0, 4, 5, 15, shade(c, -0.1)); R(35, 4, 5, 15, shade(c, -0.1)); R(19, 9, 1, 8, shade(c, -0.25)); R(2, 19, 3, 3, '#22222a'); R(35, 19, 3, 3, '#22222a'); R(8, 5, 8, 5, '#f8d848'); } },
    plant: { w: 14, h: 26, draw(R) { R(3, 18, 8, 8, '#c87848'); R(2, 17, 10, 2, '#e09060'); blob(R, 7, 10, 6, 7, '#2c8848'); blob(R, 5, 7, 3, 4, '#48a858'); R(8, 4, 2, 6, '#78c878'); R(3, 11, 2, 4, '#78c878'); } },
    shelf: { size: o => [(o.w || 2) * 16, 40], draw(R, o, x, w) { R(0, 0, w, 40, '#8a6040'); R(1, 1, w - 2, 38, '#5a3c28'); const r = rnd(o.seed || 3); for (let s = 0; s < 3; s++) { R(1, 12 + s * 13, w - 2, 2, '#a87848'); let bx = 2; while (bx < w - 4) { const bw = 2 + Math.floor(r() * 2), bh = 7 + Math.floor(r() * 4); R(bx, 12 + s * 13 - bh, bw, bh, BOOK[Math.floor(r() * 7)]); bx += bw + (r() < 0.2 ? 2 : 0); } } } },
    cabinet: { w: 14, h: 32, draw(R, o) { R(0, 0, 14, 32, '#98a0b0'); R(0, 0, 14, 4, '#b8c0d0'); for (let i = 0; i < 3; i++) { R(1, 6 + i * 9, 12, 7, '#808898'); R(5, 8 + i * 9, 4, 2, '#d8dce8'); } if (o.open) { R(1, 15, 12, 9, '#b8c0d0'); R(2, 13, 10, 2, '#f8f0d8'); } } },
    board: { w: 44, h: 28, draw(R) { R(0, 0, 44, 28, '#8a6040'); R(2, 2, 40, 24, '#d0a868'); const P = [[5, 5, '#f890b0'], [18, 4, '#88c8f0'], [32, 6, '#f8d848'], [10, 16, '#f8f0d8'], [26, 15, '#f8f0d8'], [36, 17, '#e83850']];
      P.forEach(([px, py], i) => { if (i) { const [qx, qy] = P[i - 1]; const n = Math.max(Math.abs(px - qx), Math.abs(py - qy)); for (let k = 0; k <= n; k++) R(qx + 3 + (px - qx) * k / n, qy + 1 + (py - qy) * k / n, 1, 1, '#e83850'); } });
      P.forEach(([px, py, c]) => { R(px, py, 7, 7, c); R(px + 1, py + 2, 5, 1, shade(c, -0.3)); R(px + 3, py - 1, 1, 2, '#c83838'); }); } },
    window: { w: 26, h: 26, glow: true, draw(R, o) { const c = o.color || '#a0d8f8'; R(0, 0, 26, 26, '#f8f0d8'); R(2, 2, 22, 22, c); R(12, 2, 2, 22, '#f8f0d8'); R(2, 12, 22, 2, '#f8f0d8'); R(3, 3, 3, 7, shade(c, 0.5)); R(15, 3, 3, 7, shade(c, 0.5)); if (o.blinds) for (let y = 4; y < 24; y += 4) R(2, y, 22, 1, '#e8e0c8'); } },
    poster: { w: 16, h: 22, draw(R, o, x) { const c = o.color || '#f8f0d8', ink = o.ink || '#c83838'; R(0, 0, 16, 22, c); R(0, 0, 16, 1, shade(c, 0.4)); if (o.text) String(o.text).split('|').forEach((l, i) => x.drawImage(text(l, 8, ink), 0, 1 + i * 7)); else { R(3, 3, 10, 7, ink); R(3, 12, 10, 2, shade(c, -0.3)); R(3, 16, 7, 2, shade(c, -0.3)); } } },
    plaque: { w: 14, h: 10, draw(R, o) { const c = o.color || '#c8ccd8'; R(0, 0, 14, 10, c); R(0, 0, 14, 1, shade(c, 0.5)); R(5, 3, 4, 4, '#e83850'); R(6, 4, 2, 2, '#ffffff'); } },
    door: { w: 18, h: 32, draw(R, o) { R(0, 0, 18, 32, '#6a4830'); R(2, 2, 14, 30, '#a87848'); R(4, 4, 10, 10, o.glass ? '#d8f0ff' : '#b88858'); R(4, 18, 10, 10, '#b88858'); R(12, 16, 2, 2, '#f8d848'); if (o.glass) { R(5, 6, 8, 1, '#505868'); R(5, 9, 6, 1, '#505868'); } } },
    desklamp: { w: 10, h: 14, glow: true, draw(R) { R(3, 12, 5, 2, '#22222a'); R(5, 4, 1, 8, '#22222a'); R(1, 0, 9, 4, '#48a858'); R(2, 4, 7, 1, '#f8f0a0'); } },
    cash: { w: 9, h: 7, draw(R, o) { for (let i = 0; i < (o.n || 2); i++) { R(0, 4 - i * 2, 9, 3, '#58a868'); R(0, 4 - i * 2, 9, 1, '#a8e0a8'); R(4, 5 - i * 2, 1, 1, '#f8f0d8'); } } },
    trophy: { w: 10, h: 14, draw(R) { R(2, 0, 6, 6, '#f8d848'); R(0, 1, 2, 3, '#f8d848'); R(8, 1, 2, 3, '#f8d848'); R(3, 1, 1, 4, '#fff8c0'); R(4, 6, 2, 4, '#d0a830'); R(2, 10, 6, 2, '#d0a830'); R(1, 12, 8, 2, '#5a3c28'); } },
    coatstand: { w: 14, h: 36, draw(R) { R(6, 2, 2, 32, '#5a3c28'); R(2, 33, 10, 3, '#5a3c28'); R(2, 2, 10, 2, '#5a3c28'); R(1, 6, 9, 16, '#a89068'); R(1, 6, 3, 16, '#c0a880'); blob(R, 9, 2, 4, 2, '#6a5840'); } },
    clock: { w: 10, h: 10, draw(R) { blob(R, 5, 5, 4, 4, '#f8f0d8'); R(5, 2, 1, 4, '#22222a'); R(5, 5, 3, 1, '#22222a'); } },
    phone: { w: 10, h: 6, draw(R) { R(0, 2, 10, 4, '#22222a'); R(1, 0, 8, 2, '#383848'); R(3, 3, 4, 2, '#687080'); } },
    mug: { w: 6, h: 6, draw(R) { R(0, 1, 4, 5, '#f8f0d8'); R(4, 2, 2, 3, '#f8f0d8'); R(1, 1, 2, 1, '#6a4830'); } },
    folder: { w: 12, h: 8, draw(R, o) { R(0, 0, 12, 8, '#e8c878'); R(1, 1, 6, 6, o.color || '#f890b0'); R(8, 2, 3, 1, '#a08040'); R(8, 4, 3, 1, '#a08040'); } },
    can: { w: 4, h: 7, draw(R, o) { R(0, 0, 4, 7, o.color || '#58e0a0'); R(0, 0, 4, 1, '#d8dce8'); R(1, 2, 1, 4, '#ffffff'); } },
    keyboard: { w: 16, h: 5, draw(R) { R(0, 0, 16, 5, '#383848'); for (let i = 1; i < 15; i += 2) { R(i, 1, 1, 1, '#f890b0'); R(i, 3, 1, 1, '#88c8f0'); } } },
    // ---- flat on the ground (drawn under everyone) ----
    rug: { flat: true, size: o => [o.w * 16, o.h * 16], draw(R, o, x, w, h) { const c = o.color || '#8858b8'; R(0, 0, w, h, c); R(2, 2, w - 4, h - 4, shade(c, 0.2)); R(4, 4, w - 8, h - 8, c); for (let i = 8; i < w - 8; i += 8) R(i, h / 2 - 1, 3, 3, shade(c, 0.4)); }, noEdge: true },
    line: { flat: true, noEdge: true, size: o => [(o.w || 0) * 16 || 2, (o.h || 0) * 16 || 2], draw(R, o, x, w, h) { R(0, 0, w, h, o.color || '#f0f0f0'); } },
    light: { flat: true, noEdge: true, glow: true, size: o => [o.w * 16, o.h * 16], draw(R, o, x, w, h) { x.globalAlpha = 0.35; R(0, 0, w, h, o.color || '#fff0a0'); x.globalAlpha = 1; } },
    neon: { noEdge: true, glow: true, size: o => [o.w * 16, 3], draw(R, o, x, w) { R(0, 0, w, 3, shade(o.color || '#f858d8', -0.3)); R(0, 1, w, 1, o.color || '#f858d8'); } },
  };
  const thingCache = new Map();
  function thing(o, f) {
    const T = THINGS[o.type]; if (!T) return null;
    const key = JSON.stringify([o.type, o.w, o.h, o.color, o.text, o.face, o.sign, o.wall, o.roof, o.band, o.windows, o.posters, o.door, o.seed, o.k, o.open, o.n, o.blinds, o.glass, o.ink, o.panel, o.signAt, o.stripes, T.anim ? f : 0, (o.type === 'monitor' ? f : 0)]);
    if (thingCache.has(key)) return thingCache.get(key);
    const [w, h] = T.size ? T.size(o) : [T.w, T.h];
    const [c, x] = mk(w, h); T.draw(pen(x), o, x, w, h, f);
    const out = T.noEdge ? c : outline(c, edgeOf(c)); thingCache.set(key, out); return out;
  }

  // ---------- people: small four-direction sprites built from a look ----------
  const spriteCache = new Map();
  function sprite(L, dir, frame, pose) {
    const key = JSON.stringify([L, dir, frame, pose]); if (spriteCache.has(key)) return spriteCache.get(key);
    const flip = dir === 'right', d = flip ? 'left' : dir;
    const [c, x] = mk(28, 34), R = pen(x);
    const skin = L.skin || '#f0c098', sk2 = shade(skin, -0.2), hair = L.hair || '#40302a', shirt = L.shirt || '#4878c8', sh2 = shade(shirt, -0.25),
      pants = L.pants || '#384058', shoes = L.shoes || '#22222a', big = L.build === 'big', small = L.build === 'small';
    const bw = big ? 14 : small ? 8 : 10, sit = pose === 'sit', up = pose === 'cheer', cx = 14;
    const oy = (sit ? 4 : 0) + (small ? 1 : 0);
    const bodyY = 20 + oy, bodyH = 7, legY = 27 + oy, headY = 10 + oy + (small ? 1 : 0);
    // legs
    const pn2 = shade(pants, 0.25);
    if (!sit) {
      if (d === 'left') { const sp = frame === 1 ? 2 : frame === 2 ? -1 : 0; R(cx - 2 - sp, legY, 3, 5 - (frame === 2 ? 1 : 0), pants); R(cx - 3 - sp, legY + 4 - (frame === 2 ? 1 : 0), 4, 2, shoes); R(cx + sp - 1, legY, 3, 5 - (frame === 1 ? 1 : 0), shade(pants, -0.15)); R(cx + sp - 2, legY + 4 - (frame === 1 ? 1 : 0), 4, 2, shoes); }
      else { const g2 = big ? 2 : 1; const la = frame === 1 ? 1 : 0, lb = frame === 2 ? 1 : 0; R(cx - g2 - 3, legY, 3, 5 - la, pants); R(cx - g2 - 3, legY + 4 - la, 3, 2, shoes); R(cx + g2, legY, 3, 5 - lb, pants); R(cx + g2, legY + 4 - lb, 3, 2, shoes); }
    } else if (d !== 'up') { R(cx - 4, legY - 4, 3, 3, pants); R(cx + 1, legY - 4, 3, 3, pants); R(cx - 4, legY - 1, 3, 2, shoes); R(cx + 1, legY - 1, 3, 2, shoes); }
    if (!sit && d !== 'left') { const g2 = big ? 2 : 1; R(cx - g2 - 3, legY, 1, 3, pn2); R(cx + g2, legY, 1, 3, pn2); R(cx - g2 - 3, legY, 6 + g2 * 2, 1, shade(pants, -0.3)); if (shoes !== '#22222a') { R(cx - g2 - 3, legY + 4, 1, 1, '#ffffff'); R(cx + g2, legY + 4, 1, 1, '#ffffff'); } }
    // body and arms
    const bare = L.sleeves === 'none', armTop = bare ? skin : shirt;
    if (d === 'left') { const w = bw - 3; R(cx - w / 2, bodyY, w, bodyH, shirt); R(cx - w / 2, bodyY + bodyH - 1, w, 1, sh2); const sw = frame === 1 ? -2 : frame === 2 ? 2 : 0;
      if (up) { R(cx - 1, bodyY - 6, 3, 6, armTop); R(cx - 1, bodyY - 8, 3, 2, skin); } else { R(cx - 1 + sw, bodyY + 1, 3, 4, armTop); R(cx - 1 + sw, bodyY + 4, 3, 2, skin); } }
    else { R(cx - bw / 2, bodyY, bw, bodyH, shirt); R(cx - bw / 2, bodyY + bodyH - 1, bw, 1, sh2);
      const sh3 = shade(shirt, 0.3), bx0 = cx - bw / 2;
      R(bx0, bodyY, 1, bodyH - 1, sh3); R(bx0 + bw - 1, bodyY, 1, bodyH, sh2); R(bx0 + bw - 2, bodyY + 3, 1, bodyH - 3, sh2);
      if (L.pattern === 'stripes') for (let y = 1; y < bodyH - 1; y += 2) R(bx0, bodyY + y, bw, 1, L.pattern2 || sh2);
      if (L.pattern === 'plaid') { for (let y = 1; y < bodyH; y += 3) R(bx0, bodyY + y, bw, 1, sh2); for (let px = 1; px < bw; px += 3) R(bx0 + px, bodyY, 1, bodyH, sh2); }
      if (L.pattern === 'hoodie' && d === 'down') { R(cx - 3, bodyY, 6, 1, sh2); R(cx - 1, bodyY + 1, 1, 3, '#ffffff'); R(cx + 1, bodyY + 1, 1, 2, '#ffffff'); R(cx - 3, bodyY + 4, 6, 2, sh2); }
      if (L.pattern === 'vest') { R(bx0, bodyY, 2, bodyH, L.pattern2 || sh2); R(bx0 + bw - 2, bodyY, 2, bodyH, L.pattern2 || sh2); }
      if (d === 'down' && !L.tank && !L.pattern && !L.tie) { R(cx - 2, bodyY, 4, 1, sh3); R(cx - 1, bodyY + 1, 2, 1, skin); }
      if (d === 'up' && !L.tank) R(cx - 2, bodyY, 4, 1, sh2);
      if (L.tank && d !== 'up') { R(cx - bw / 2, bodyY, 2, 2, skin); R(cx + bw / 2 - 2, bodyY, 2, 2, skin); }
      if (L.logo && d === 'down') R(cx - 2, bodyY + 2, 4, 2, L.logo);
      if (L.apron && d === 'down') { R(cx - 3, bodyY + 2, 6, 5, L.apron); }
      if (L.tie && d === 'down') { R(cx - 1, bodyY, 2, 5, L.tie); }
      const aw = big ? 3 : 2, a1 = frame === 1 ? 1 : 0, a2 = frame === 2 ? 1 : 0;
      if (up) { R(cx - bw / 2 - aw, bodyY - 6, aw, 7, armTop); R(cx + bw / 2, bodyY - 6, aw, 7, armTop); R(cx - bw / 2 - aw, bodyY - 8, aw, 2, skin); R(cx + bw / 2, bodyY - 8, aw, 2, skin); }
      else { R(cx - bw / 2 - aw, bodyY + a1, aw, 4, armTop); R(cx - bw / 2 - aw, bodyY + 4 + a1, aw, 2, skin); R(cx + bw / 2, bodyY + a2, aw, 4, armTop); R(cx + bw / 2, bodyY + 4 + a2, aw, 2, skin); }
      if (L.chain && d === 'down') { R(cx - 2, bodyY, 4, 1, L.chain); R(cx - 1, bodyY + 1, 2, 1, L.chain); } }
    // head: big, like the sprites of that era
    const hw = 12, hh = 11, hx = cx - 6;
    R(hx + 1, headY, hw - 2, hh, skin); R(hx, headY + 1, hw, hh - 2, skin); R(hx + 1, headY + hh - 1, hw - 2, 1, sk2); R(hx + hw - 1, headY + 4, 1, hh - 6, sk2);
    const hr2 = shade(hair, -0.3), hr3 = shade(hair, 0.3);
    const style = L.style || 'short';
    if (d === 'up') { if (style !== 'bald') { R(hx + 1, headY, hw - 2, hh - 2, hair); R(hx, headY + 1, hw, hh - 4, hair); R(hx + 2, headY + 2, 4, 1, hr3); R(hx + 3, headY + 3, 2, 1, hr3); R(hx + 1, headY + hh - 3, hw - 2, 1, hr2); R(hx + hw - 3, headY + 2, 2, hh - 5, hr2); } if (style === 'long') R(hx, headY + 3, hw, hh + 1, hair); if (style === 'bun') blob(R, cx, headY - 1, 3, 2, hair); }
    else if (d === 'down') {
      if (style !== 'bald') { R(hx + 1, headY, hw - 2, 4, hair); R(hx, headY + 1, hw, 3, hair); R(hx, headY + 4, 1, 2, hair); R(hx + hw - 1, headY + 4, 1, 2, hair); R(hx + 2, headY + 1, 4, 1, hr3); R(hx + 3, headY + 2, 2, 1, hr3); R(hx + hw - 3, headY + 1, 2, 3, hr2); R(hx + 1, headY + 4, hw - 2, 1, sk2); R(hx + 6, headY + 3, 1, 1, hr2); if (style === 'fringe') R(hx + 1, headY + 4, hw - 2, 1, hair); }
      if (style === 'long') { R(hx - 1, headY + 2, 2, hh + 2, hair); R(hx + hw - 1, headY + 2, 2, hh + 2, hair); } if (style === 'bun') blob(R, cx, headY - 1, 3, 2, hair);
      R(hx + 3, headY + 5, 1, 3, '#22222a'); R(hx + 8, headY + 5, 1, 3, '#22222a'); R(hx + 3, headY + 5, 1, 1, '#ffffff'); R(hx + 8, headY + 5, 1, 1, '#ffffff');
      if (!L.beard) { R(hx + 1, headY + 8, 2, 1, '#f8a8a0'); R(hx + hw - 3, headY + 8, 2, 1, '#f8a8a0'); }
      if (L.beard) { R(hx + 1, headY + 8, hw - 2, 3, L.beard); R(hx, headY + 7, 1, 3, L.beard); R(hx + hw - 1, headY + 7, 1, 3, L.beard); }
      R(hx + 5, headY + 9, 2, 1, pose === 'talk' && frame % 2 ? '#22222a' : (L.beard ? '#f0b0a0' : sk2));
      if (L.glasses) { R(hx + 2, headY + 5, 3, 3, '#ffffff'); R(hx + 7, headY + 5, 3, 3, '#ffffff'); R(hx + 3, headY + 6, 1, 1, '#22222a'); R(hx + 8, headY + 6, 1, 1, '#22222a'); R(hx + 1, headY + 4, 10, 1, '#22222a'); R(hx + 5, headY + 6, 2, 1, '#22222a'); }
      if (pose === 'sad') { R(hx + 2, headY + 4, 2, 1, '#22222a'); R(hx + 8, headY + 4, 2, 1, '#22222a'); }
    } else {
      if (style !== 'bald') { R(hx + 1, headY, hw - 2, 4, hair); R(hx, headY + 1, hw, 3, hair); R(hx + 6, headY + 4, 6, 4, hair); R(hx + 3, headY + 1, 3, 1, shade(hair, 0.25)); }
      if (style === 'long') R(hx + 7, headY + 2, 6, hh + 2, hair); if (style === 'bun') blob(R, hx + 11, headY + 1, 3, 2, hair);
      R(hx + 2, headY + 5, 1, 3, '#22222a'); R(hx + 2, headY + 5, 1, 1, '#ffffff'); R(hx, headY + 7, 1, 1, sk2);
      if (L.beard) R(hx + 1, headY + 8, 6, 3, L.beard);
      if (L.glasses) { R(hx + 1, headY + 5, 3, 3, '#ffffff'); R(hx + 2, headY + 6, 1, 1, '#22222a'); R(hx + 1, headY + 4, 9, 1, '#22222a'); }
    }
    // hats sit on the head, drawn as part of the sprite
    if (L.hat === 'cap') { const hc = L.hatColor || '#e83850', h2 = shade(hc, -0.3); R(hx + 1, headY - 1, hw - 2, 4, hc); R(hx, headY, hw, 3, hc); R(hx + 2, headY, 4, 1, shade(hc, 0.35));
      if (d === 'down') { R(hx, headY + 3, hw, 2, h2); R(hx + 1, headY + 5, hw - 2, 1, h2); } else if (d === 'left') { R(hx - 3, headY + 2, 7, 2, h2); R(hx + 4, headY + 3, 8, 1, h2); } else R(hx + 3, headY + 2, 6, 1, h2); }
    if (L.hat === 'visor') { const hc = L.hatColor || '#ffffff'; R(hx, headY + 2, hw, 2, hc); if (d === 'down') R(hx + 1, headY + 4, hw - 2, 1, shade(hc, -0.3)); else if (d === 'left') R(hx - 3, headY + 3, 5, 1, shade(hc, -0.3)); }
    if (L.hat === 'sun') { const hc = L.hatColor || '#f8e8b0'; R(hx - 2, headY + 1, hw + 4, 2, hc); R(hx + 1, headY - 2, hw - 2, 3, hc); R(hx + 1, headY, hw - 2, 1, L.hatBand || '#e83850'); }
    if (L.hat === 'fedora') { const hc = L.hatColor || '#6a5840'; R(hx - 2, headY + 1, hw + 4, 2, hc); R(hx + 1, headY - 3, hw - 2, 4, hc); R(hx + 1, headY, hw - 2, 1, '#22222a'); R(hx + 3, headY - 3, hw - 6, 1, shade(hc, 0.3)); }
    if (L.hold && d !== 'up' && !up) { const hc = L.hold; R(d === 'left' ? cx - 5 : cx + bw / 2 + 1, bodyY + 2, 4, 5, hc); R(d === 'left' ? cx - 5 : cx + bw / 2 + 1, bodyY + 2, 4, 1, shade(hc, 0.4)); }
    let out = outline(c);
    if (flip) { const [f, fx] = mk(out.width, out.height); fx.translate(out.width, 0); fx.scale(-1, 1); fx.drawImage(out, 0, 0); out = f; }
    spriteCache.set(key, out); return out;
  }
  const emoteCache = {};
  function emote(kind) {
    if (emoteCache[kind]) return emoteCache[kind];
    const [c, x] = mk(16, 16), R = pen(x); R(1, 0, 14, 12, '#ffffff'); R(0, 1, 16, 10, '#ffffff'); R(6, 12, 4, 2, '#ffffff'); R(7, 14, 2, 1, '#ffffff');
    if (kind === '!') { R(7, 2, 2, 5, '#e83850'); R(7, 8, 2, 2, '#e83850'); }
    else if (kind === '?') { R(5, 2, 5, 2, '#4878c8'); R(9, 3, 2, 3, '#4878c8'); R(7, 5, 2, 2, '#4878c8'); R(7, 8, 2, 2, '#4878c8'); }
    else if (kind === '...') { R(3, 6, 2, 2, '#505868'); R(7, 6, 2, 2, '#505868'); R(11, 6, 2, 2, '#505868'); }
    else if (kind === 'heart') { R(4, 3, 3, 3, '#e83850'); R(9, 3, 3, 3, '#e83850'); R(4, 5, 8, 2, '#e83850'); R(5, 7, 6, 1, '#e83850'); R(6, 8, 4, 1, '#e83850'); R(7, 9, 2, 1, '#e83850'); }
    else if (kind === '$') { x.drawImage(text('$', 8, '#3c9048'), 3, 1); }
    else if (kind === 'note') { R(9, 2, 2, 6, '#8858b8'); R(6, 7, 4, 3, '#8858b8'); R(9, 2, 4, 2, '#8858b8'); }
    else if (kind === 'sweat') { R(7, 2, 2, 2, '#58a0e8'); R(6, 4, 4, 4, '#58a0e8'); R(7, 8, 2, 1, '#58a0e8'); }
    else if (kind === 'zzz') { x.drawImage(text('z', 8, '#4878c8'), 2, 2); x.drawImage(text('z', 8, '#4878c8'), 7, 0); }
    else if (kind === 'angry') { R(4, 2, 2, 5, '#e83850'); R(4, 8, 2, 2, '#e83850'); R(9, 2, 2, 5, '#e83850'); R(9, 8, 2, 2, '#e83850'); }
    else if (kind === 'laugh') { x.drawImage(text('HA', 8, '#e87820'), 0, 2); }
    return (emoteCache[kind] = outline(c));
  }

  // ---------- maps: the ground painted once per animation frame ----------
  const MAPS = {};
  function buildMap(name) {
    const m = S.maps[name], frames = [];
    for (let f = 0; f < 2; f++) {
      const [c, x] = mk(m.w * TS, m.h * TS);
      const put = (tile, tx, ty, o) => { const fn = TILES[tile] || TILES.grass; x.save(); x.translate(tx * TS, ty * TS); x.beginPath(); x.rect(0, 0, TS, TS); x.clip(); fn(pen(x), rnd(tx * 7919 + ty * 104729 + 13), o || {}, f, tx, ty); x.restore(); };
      for (let ty = 0; ty < m.h; ty++) for (let tx = 0; tx < m.w; tx++) put(m.base || 'grass', tx, ty, m);
      for (const fl of m.fills || []) for (let ty = fl.y; ty < fl.y + fl.h; ty++) for (let tx = fl.x; tx < fl.x + fl.w; tx++) put(fl.tile, tx, ty, fl);
      frames.push(c);
    }
    return (MAPS[name] = { frames, spec: m });
  }

  // ---------- the cast over time ----------
  const lerp = (a, b, k) => a + (b - a) * k;
  function actor(c, t) {
    if (c.show && (t < c.show[0] || t >= c.show[1])) return null;
    const P = c.path || [{ t: 0, x: c.x, y: c.y }];
    let x = P[0].x, y = P[0].y, moving = false, dx = 0, dy = 0;
    for (let i = 0; i + 1 < P.length; i++) if (t >= P[i].t) { const a = P[i], b = P[i + 1]; if (t < b.t) { const k = (t - a.t) / (b.t - a.t); x = lerp(a.x, b.x, k); y = lerp(a.y, b.y, k); dx = b.x - a.x; dy = b.y - a.y; moving = !!(dx || dy); } else { x = b.x; y = b.y; } }
    let act = { do: 'stand' }; for (const a of c.acts || []) if (t >= a.t) act = a;
    let face = act.face || c.face || 'down';
    if (moving) face = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'right' : 'left') : (dy > 0 ? 'down' : 'up');
    return { c, x, y, moving, face, act, at: t - (act.t || 0) };
  }

  // ---------- one frame ----------
  function shotAt(t) { let i = 0; S.shots.forEach((s, k) => { if (t >= s.t) i = k; }); return [S.shots[i], S.shots[i + 1], S.shots[i - 1]]; }
  function draw(t) {
    const [sh, next, prev] = shotAt(t), end = next ? next.t : S.duration;
    const M = MAPS[sh.map] || buildMap(sh.map), z = sh.zoom || 2, f = Math.floor(t * 2) % 2;
    const k = sh.to ? ease((t - sh.t) / Math.max(0.01, end - sh.t)) : 0;
    let cxw = (sh.to ? lerp(sh.at[0], sh.to[0], k) : sh.at[0]) * TS, cyw = (sh.to ? lerp(sh.at[1], sh.to[1], k) : sh.at[1]) * TS;
    const actors = S.cast.filter(c => (c.map || S.shots[0].map) === sh.map).map(c => actor(c, t)).filter(Boolean);
    if (sh.follow) { const a = actors.find(a => a.c.id === sh.follow); if (a) { cxw = (a.x + 0.5) * TS; cyw = (a.y + 0.2) * TS + (sh.followY || 0) * TS; } }
    if (sh.shake && t - sh.t < 0.4) cxw += Math.round(Math.sin(t * 60) * 2);
    const SX = wx => Math.round((wx - cxw) * z) + IW / 2, SY = wy => Math.round((wy - cyw) * z) + CY;
    g.globalAlpha = 1; g.globalCompositeOperation = 'source-over'; g.fillStyle = '#14121c'; g.fillRect(0, 0, IW, IH);
    g.drawImage(M.frames[f], SX(0), SY(0), M.spec.w * TS * z, M.spec.h * TS * z);
    const objs = (M.spec.objects || []).filter(o => !(o.show && (t < o.show[0] || t >= o.show[1])));
    const put = (img, wx, wy, lift) => g.drawImage(img, SX(wx), SY(wy) - Math.round((lift || 0) * z), img.width * z, img.height * z);
    const glows = [];
    const place = o => { const img = thing(o, f); if (!img) return null; let ox = o.x, oy = o.y;
      if (o.path) { for (let i = 0; i + 1 < o.path.length; i++) if (t >= o.path[i].t) { const a = o.path[i], b = o.path[i + 1], kk = Math.min(1, (t - a.t) / (b.t - a.t)); ox = lerp(a.x, b.x, kk); oy = lerp(a.y, b.y, kk); } }
      return { img, wx: ox * TS + (o.dx || 0) - (THINGS[o.type].noEdge ? 0 : 1), wy: (oy + 1) * TS - img.height + (o.dy || 0) + (THINGS[o.type].noEdge ? 0 : 1), sort: (oy + 1) * TS + (o.z || 0), o }; };
    for (const o of objs) if (THINGS[o.type] && THINGS[o.type].flat) { const p = place(o); if (p) { put(p.img, p.wx, p.wy); if (THINGS[o.type].glow) glows.push(p); } }
    const list = [];
    for (const o of objs) if (THINGS[o.type] && !THINGS[o.type].flat) { const p = place(o); if (p) list.push(p); }
    const speaking = (S.lines || []).find(l => t >= l.t && t < l.t + (l.dur || 2));
    for (const a of actors) {
      const L = a.c.look || {}, doing = a.act.do || 'stand';
      let pose = doing === 'sit' ? 'sit' : doing === 'cheer' ? 'cheer' : doing === 'sad' ? 'sad' : 'stand', frame = 0, lift = 0, dxp = 0, face = a.face;
      if (a.moving) frame = [0, 1, 0, 2][Math.floor(t * 7) % 4];
      if (doing === 'cheer') lift = Math.abs(Math.sin(a.at * 9)) * 5;
      if (doing === 'hop') lift = a.at < 0.35 ? Math.sin(a.at / 0.35 * Math.PI) * 6 : 0;
      if (doing === 'jump') lift = Math.abs(Math.sin(a.at * 7)) * 4;
      if (doing === 'shake') dxp = Math.round(Math.sin(a.at * 40)) * (a.at < 0.6 ? 1 : 0);
      if (doing === 'spin') face = ['down', 'left', 'up', 'right'][Math.floor(a.at * 8) % 4];
      if (doing === 'look') face = ['left', 'down', 'right', 'down'][Math.floor(a.at * 1.6) % 4];
      if (doing === 'laugh') { lift = Math.abs(Math.sin(a.at * 14)) * 2; }
      if (doing === 'walkinplace') frame = [0, 1, 0, 2][Math.floor(t * 7) % 4];
      if (speaking && speaking.who === a.c.id && pose === 'stand' && face === 'down') { pose = 'talk'; frame = Math.floor(t * 8) % 2; }
      const img = sprite(L, face, frame, pose), fx = (a.x + 0.5) * TS + dxp, fy = (a.y + 1) * TS - 2;
      list.push({ actor: a, img, wx: fx - 15, wy: fy - 35 + (doing === 'sit' ? (a.c.seat || 0) : 0), sort: fy + 0.5, lift, shadow: [fx, fy] });
    }
    list.sort((p, q) => p.sort - q.sort);
    for (const p of list) {
      if (p.shadow) { g.fillStyle = 'rgba(20,18,40,0.28)'; const w = (p.lift > 2 ? 8 : 10) * z; g.fillRect(SX(p.shadow[0]) - w / 2, SY(p.shadow[1]) - z, w, 3 * z); g.fillRect(SX(p.shadow[0]) - w / 2 + z, SY(p.shadow[1]) - 2 * z, w - 2 * z, 5 * z); }
      put(p.img, p.wx, p.wy, p.lift);
      if (p.o && THINGS[p.o.type].glow) glows.push(p);
    }
    // clouds drifting over outdoor maps, then the time-of-day tint; glowing things are put back on top untinted
    const tint = sh.tint || M.spec.tint;
    if (M.spec.outdoor) { g.fillStyle = 'rgba(30,30,70,0.13)'; for (let i = 0; i < 3; i++) { const bx = ((t * 9 + i * 170) % (IW + 240)) - 120, by = 90 + i * 130; for (let r = 0; r < 5; r++) g.fillRect(Math.round(bx + [10, 0, -6, 4, 16][r]), by + r * 9, [70, 96, 110, 92, 60][r], 9); } }
    if (tint) { g.globalCompositeOperation = 'multiply'; g.fillStyle = tint; g.fillRect(0, 0, IW, IH); g.globalCompositeOperation = 'source-over'; for (const p of glows) put(p.img, p.wx, p.wy); }
    // emotes above heads
    for (const p of list) if (p.actor) { const a = p.actor, e = a.act.emote; if (e && a.at < (a.act.emoteFor || 1.3)) { const img = emote(e), pop = a.at < 0.15 ? Math.sin(a.at / 0.15 * Math.PI) * 4 : 0; put(img, p.wx + 6, p.wy - 14 + (a.act.do === 'sit' ? 4 : 0), p.lift + pop); } }
    // sparkles and coins
    for (const fx of S.effects || []) if (fx.map === sh.map && t >= fx.t && t < fx.t + (fx.dur || 1.2)) { const r = rnd(fx.seed || 5), u = (t - fx.t) / (fx.dur || 1.2);
      for (let i = 0; i < (fx.n || 14); i++) { const ang = r() * 6.28, sp = 10 + r() * 26, px = fx.x * TS + 8 + Math.cos(ang) * sp * u, py = fx.y * TS + Math.sin(ang) * sp * u * 0.7 - 30 * u + 46 * u * u; g.fillStyle = fx.kind === 'coins' ? (i % 2 ? '#f8d848' : '#fff8c0') : ['#ffffff', '#f8d848', '#f890b0'][i % 3]; const s = (fx.kind === 'coins' ? 2 : 1) * z; g.fillRect(SX(px), SY(py), s, s); } }
    // fade through black between places
    let dark = 0; if (!prev || prev.map !== sh.map || sh.fade) dark = Math.max(dark, 1 - (t - sh.t) / 0.28); if (next && (next.map !== sh.map || next.fade)) dark = Math.max(dark, 1 - (next.t - t) / 0.2);
    if (dark > 0) { g.globalAlpha = Math.min(1, Math.round(dark * 5) / 5); g.fillStyle = '#000'; g.fillRect(0, 0, IW, IH); g.globalAlpha = 1; }
    ui(t, sh, prev);
  }

  function panel(x, y, w, h, edge, fill) {  // the rounded double-border box of that era
    const R = pen(g); R(x + 2, y, w - 4, h, INK); R(x, y + 2, w, h - 4, INK); R(x + 1, y + 1, w - 2, h - 2, INK);
    R(x + 2, y + 1, w - 4, h - 2, edge); R(x + 1, y + 2, w - 2, h - 4, edge); R(x + 2, y + 2, w - 4, 1, shade(edge, 0.45)); R(x + 2, y + 2, 1, h - 4, shade(edge, 0.45)); R(x + 2, y + h - 3, w - 4, 1, shade(edge, -0.25)); R(x + w - 3, y + 2, 1, h - 4, shade(edge, -0.25));
    R(x + 4, y + 4, w - 8, h - 8, fill || '#f8f8f8'); R(x + 5, y + 3, w - 10, 1, fill || '#f8f8f8'); R(x + 3, y + 5, 1, h - 10, fill || '#f8f8f8'); R(x + w - 4, y + 5, 1, h - 10, fill || '#f8f8f8'); R(x + 5, y + h - 4, w - 10, 1, fill ? fill : '#d8d8e0');
  }
  function ui(t, sh, prev) {
    // the area-name sign slides in when the place changes
    const first = S.shots.filter(s => s.map === sh.map && s.t <= sh.t).reduce((a, s) => (s.place ? s : a), null);
    const placeShot = S.shots.find(s => s.place && s.t <= t && t < s.t + 2.6);
    if (placeShot) { const u = t - placeShot.t, sl = u < 0.25 ? u / 0.25 : u > 2.3 ? (2.6 - u) / 0.3 : 1, img = text(placeShot.place, 8, '#f8f8f0'), w = img.width + 16, y = Math.round(-26 + 26 * ease(sl)) + (S.placeY || 92);
      const R = pen(g); R(4, y, w, 22, INK); R(5, y + 1, w - 2, 20, '#a87848'); R(5, y + 1, w - 2, 2, '#c89860'); R(5, y + 18, w - 2, 3, '#8a6040'); R(7, y + 4, 2, 2, '#e8d8a0'); R(w - 1, y + 4, 2, 2, '#e8d8a0'); g.drawImage(outline(img), 11, y + 6); }
    // the hook line up top
    if (S.hook && t < (S.hookUntil || 4)) { wrap(S.hook, 28).forEach((l, i) => { const img = text(l, 8, '#ffffff', INK); g.drawImage(img, Math.round(IW / 2 - img.width / 2), 50 + i * 13); }); }
    // dialogue box: the speaker's name on a tab, the words typing on
    const ln = (S.lines || []).find(l => t >= l.t && t < l.t + (l.dur || 2) + (l.hold == null ? 0.35 : l.hold));
    if (ln) { const who = S.cast.find(c => c.id === ln.who), col = (who && who.color) || S.accent || '#f8d030', bx = 9, by = 300, bw = IW - 18, rows = wrap(ln.text, 26), bh = 22 + Math.max(2, rows.length) * 14;
      panel(bx, by, bw, bh, col);
      if (who && who.name) { const nm = text(who.name, 8, '#ffffff'), nw = nm.width + 10; const R = pen(g); R(bx + 6, by - 11, nw, 14, INK); R(bx + 7, by - 10, nw - 2, 12, col); R(bx + 7, by - 10, nw - 2, 1, shade(col, 0.4)); g.drawImage(outline(nm), bx + 10, by - 8); }
      const shown = Math.floor((t - ln.t) * (S.typeRate || 30)); let used = 0;
      rows.forEach((r, i) => { const part = r.slice(0, Math.max(0, shown - used)); used += r.length + 1; if (part) g.drawImage(text(part, 8, '#484858', null, null, '#c8c8d8'), bx + 10, by + 10 + i * 14); });
      if (shown > ln.text.length + 4 && Math.floor(t * 3) % 2) { const R = pen(g); R(bx + bw - 16, by + bh - 12, 7, 2, '#e83850'); R(bx + bw - 15, by + bh - 10, 5, 2, '#e83850'); R(bx + bw - 14, by + bh - 8, 3, 1, '#e83850'); R(bx + bw - 13, by + bh - 7, 1, 1, '#e83850'); } }
    // pop-ups: a small item-style banner with big pixel words
    for (const p of S.pops || []) if (t >= p.t && t < p.t + p.dur) { const u = t - p.t, img = text(p.text, 16, p.color || '#f8d848', INK), w = img.width + 20, x = Math.round(IW / 2 - w / 2), y = (p.y || 118) - (u < 0.12 ? Math.round((0.12 - u) * 60) : 0);
      panel(x, y, w, 30, p.color || '#f8d848', '#2a2238'); g.drawImage(img, x + 10, y + 6); if (p.sub) { const s2 = text(p.sub, 8, '#ffffff', INK); g.drawImage(s2, Math.round(IW / 2 - s2.width / 2), y + 34); } }
  }

  window.PS2_TRIS = 0;
  window.seek = t => draw(Math.max(0, Math.min(S.duration - 1e-3, t)));
  Object.keys(S.maps).forEach(buildMap);
  const start = () => window.seek(0);
  (document.fonts && document.fonts.load ? document.fonts.load(`8px ${FONT}`).then(start, start) : start());
})();

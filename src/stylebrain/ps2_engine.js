// PS2-era cutscene engine: real low-poly 3D in WebGL, drawn small and scaled up.
// Gouraud (per-vertex) light, fog, 15-bit colour with ordered dither, 64 px face
// textures with nearest filtering, then scanlines. No AI and no network: the
// look comes from the same limits the old consoles had.
// window.SCENE is the scene (see ps2.py); window.seek(t) draws time t.
(function () {
  'use strict';
  const S = window.SCENE;
  const RW = S.internal[0], RH = S.internal[1];
  const cv = document.getElementById('gl');
  const gl = cv.getContext('webgl', { antialias: false, preserveDrawingBuffer: true });
  const D2R = Math.PI / 180;
  // look "pocket": the 3DS-era handheld 3D look (smooth chunky models, two-tone light, soft painted textures)
  const POCKET = S.look === 'pocket';

  // ---------- small matrix kit (column-major, like GL) ----------
  const M = {
    id: () => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
    s: (k) => [k, 0, 0, 0, 0, k, 0, 0, 0, 0, k, 0, 0, 0, 0, 1],
    mul(a, b) {
      const o = new Array(16);
      for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) {
        let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k]; o[c * 4 + r] = s;
      }
      return o;
    },
    t: (x, y, z) => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1],
    rx(a) { const c = Math.cos(a), s = Math.sin(a); return [1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1]; },
    ry(a) { const c = Math.cos(a), s = Math.sin(a); return [c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1]; },
    rz(a) { const c = Math.cos(a), s = Math.sin(a); return [c, s, 0, 0, -s, c, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]; },
    rot(v) { return M.mul(M.ry(v[1] * D2R), M.mul(M.rx(v[0] * D2R), M.rz(v[2] * D2R))); },
    persp(fov, asp, n, f) {
      const q = 1 / Math.tan(fov * D2R / 2);
      return [q / asp, 0, 0, 0, 0, q, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, 2 * f * n / (n - f), 0];
    },
    look(e, c, up) {
      let z = norm(sub(e, c)), x = norm(cross(up, z)), y = cross(z, x);
      return [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0,
        -dot(x, e), -dot(y, e), -dot(z, e), 1];
    },
  };
  function sub(a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; }
  function dot(a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
  function cross(a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; }
  function norm(a) { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; }
  function lerp(a, b, k) { return a + (b - a) * k; }
  function lerp3(a, b, k) { return [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)]; }
  function ease(k) { k = Math.min(1, Math.max(0, k)); return k * k * (3 - 2 * k); }
  function hex(h) { h = h.replace('#', ''); return [0, 2, 4].map(i => parseInt(h.substr(i, 2), 16) / 255); }

  // ---------- shaders ----------
  const VS = `attribute vec3 p; attribute vec3 n; attribute vec3 c; attribute vec2 uv;
  uniform mat4 mvp; uniform mat4 model; uniform vec3 L; uniform mediump vec3 Lc; uniform mediump vec3 amb; uniform vec3 eye;
  uniform mediump vec3 rimC; uniform vec2 snapRes; uniform float push;
  varying vec3 vc; varying vec2 vuv; varying float vd; varying vec3 vb; varying vec2 vl;
  void main(){ vec4 w = model*vec4(p,1.0); vec3 nn = normalize((model*vec4(n,0.0)).xyz);
    float d = max(dot(nn, normalize(L)), 0.0);
    float rim = pow(1.0-max(dot(nn, normalize(eye-w.xyz)),0.0), 3.0);
    vc = c*(amb + Lc*d) + rimC*rim; vb = c; vl = vec2(dot(nn, normalize(L)), rim); vuv = uv; vd = length(eye-w.xyz);
    vec4 cp = mvp*vec4(p + n*push, 1.0);
    if (snapRes.x > 0.0 && cp.w > 0.0) {   // never snap a corner behind the camera (it flung big floors away)
      vec2 q = cp.xy/cp.w; q = floor(q*snapRes + 0.5)/snapRes; cp.xy = q*cp.w; }
    gl_Position = cp; }`;
  const FS = `precision mediump float; varying vec3 vc; varying vec2 vuv; varying float vd; varying vec3 vb; varying vec2 vl;
  uniform float cel; uniform float alpha; uniform vec3 amb; uniform vec3 Lc; uniform vec3 rimC;
  uniform sampler2D tex; uniform float useTex; uniform vec3 fogC; uniform vec2 fog; uniform float emit; uniform vec3 ink; uniform float inkOn; uniform vec3 lift;
  float bayer(vec2 q){ q = mod(floor(q),4.0); float i = q.x + q.y*4.0;
    return mod(i*5.0+floor(i/4.0)*2.0, 16.0)/16.0; }
  void main(){ vec4 t = useTex > 0.5 ? texture2D(tex, vuv) : vec4(1.0);
    if (t.a < 0.5) discard;
    vec3 lit = vc;
    if (cel > 0.5) {      // two soft tones and a thin rim, the way the 3DS-era games lit their models
      float b = smoothstep(0.02, 0.16, vl.x) * 0.72 + smoothstep(0.55, 0.75, vl.x) * 0.28;
      lit = vb*(amb + Lc*b) + rimC*smoothstep(0.55, 0.8, vl.y); }
    vec3 col = mix(lit, vec3(1.0), emit) * t.rgb; col = lift + col*(1.0-lift);
    if (inkOn > 0.5) col = ink;
    float f = clamp((vd-fog.x)/(fog.y-fog.x), 0.0, 1.0); col = mix(col, fogC, f);
    if (cel < 0.5) { col += (bayer(gl_FragCoord.xy)-0.5)/32.0; col = floor(col*32.0)/32.0; }
    gl_FragColor = vec4(col, alpha); }`;
  const PVS = `attribute vec2 p; varying vec2 v; void main(){ v = p*0.5+0.5; gl_Position = vec4(p,0.0,1.0); }`;
  const PFS = `precision mediump float; varying vec2 v; uniform sampler2D tex; uniform vec2 out_; uniform float scan; uniform float vig;
  uniform float flash;
  void main(){ vec3 c = texture2D(tex, v).rgb;
    float line = mod(floor(v.y*out_.y/3.0), 2.0); c *= 1.0 - scan*line;
    vec2 q = v-0.5; c *= 1.0 - dot(q,q)*vig; c = mix(c, vec3(1.0), flash);
    gl_FragColor = vec4(c,1.0); }`;
  function prog(vs, fs) {
    const mk = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o);
      if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; };
    const p = gl.createProgram(); gl.attachShader(p, mk(gl.VERTEX_SHADER, vs)); gl.attachShader(p, mk(gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(p); return p;
  }
  const P = prog(VS, FS), PP = prog(PVS, PFS);
  const GP = prog(`attribute vec2 p; varying float y; void main(){ y = p.y*0.5+0.5; gl_Position = vec4(p,0.999,1.0); }`,
    `precision mediump float; varying float y; uniform vec3 top; uniform vec3 hor; uniform float lift; uniform float q;
     void main(){ float k = smoothstep(lift, 1.0, y); vec3 c = mix(hor, top, k);
       c += (mod(floor(gl_FragCoord.x)+floor(gl_FragCoord.y)*2.0, 4.0)/4.0-0.5)/48.0; gl_FragColor = vec4(floor(c*q)/q, 1.0); }`);
  const U = {}; ['mvp', 'model', 'L', 'Lc', 'amb', 'eye', 'tex', 'useTex', 'fogC', 'fog', 'emit', 'rimC', 'snapRes', 'push', 'ink', 'inkOn', 'lift', 'cel', 'alpha'].forEach(k => U[k] = gl.getUniformLocation(P, k));
  const A = { p: gl.getAttribLocation(P, 'p'), n: gl.getAttribLocation(P, 'n'), c: gl.getAttribLocation(P, 'c'), uv: gl.getAttribLocation(P, 'uv') };

  // ---------- textures (drawn on small canvases, nearest filter) ----------
  function texFrom(canvas) {
    const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, canvas);
    const f = POCKET ? gl.LINEAR : gl.NEAREST;       // pocket: soft filtered textures, as on the 3DS
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, f);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, f);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT);
    return t;
  }
  function canvasOf(w, h, draw) { const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h); return c; }
  function shadeHex(h, k) { return '#' + hex(h).map(v => Math.round(Math.min(1, v * k) * 255).toString(16).padStart(2, '0')).join(''); }
  function shade(h, k) { const c = hex(h); return 'rgb(' + c.map(v => Math.round(Math.min(1, v * k) * 255)).join(',') + ')'; }

  // A face is 64x64 ("this is my whole face"): eyes with lids and a catch-light, brows, nose with
  // nostrils, lips, cheek shading and stubble. Expressions change brows, eyes and mouth.
  function faceTex(ch, expr, open) {
    return canvasOf(64, 64, (g) => {
      const R = (x, y, w, h, c) => { g.fillStyle = c; g.fillRect(x, y, w, h); };
      R(0, 0, 64, 64, ch.skin);
      R(0, 0, 64, 6, shade(ch.hair, 1));                      // hairline
      R(0, 50, 64, 14, shade(ch.skin, 0.88));                  // jaw shadow
      R(2, 30, 8, 12, shade(ch.skin, 0.93)); R(54, 30, 8, 12, shade(ch.skin, 0.93));   // cheeks
      if (ch.beard) { g.globalAlpha = 0.5; R(6, 44, 52, 20, ch.beard); g.globalAlpha = 1; }
      const wide = expr === 'shock', eyeY = 25, eh = wide ? 9 : (expr === 'happy' || expr === 'smug' ? 5 : 7);
      [[14, 1], [37, -1]].forEach(([x]) => {
        R(x, eyeY, 13, eh, '#f2efe8');
        R(x + 3, eyeY + (wide ? 1 : 0), 7, Math.min(eh, 7), ch.eyes || '#4a3320');
        R(x + 5, eyeY + (wide ? 2 : 1), 3, Math.min(eh - 1, 4), '#0d0d0d');
        R(x + 5, eyeY + 1, 1, 1, '#ffffff');                     // catch-light
        R(x, eyeY - 1, 13, 2, shade(ch.skin, 0.7));              // upper lid
      });
      const brow = shade(ch.hair, 0.9), by = 19;
      if (expr === 'angry') { R(14, by, 5, 3, brow); R(19, by + 2, 8, 3, brow); R(37, by + 2, 8, 3, brow); R(45, by, 5, 3, brow); }
      else if (expr === 'shock' || expr === 'sad') { R(14, by - 3, 13, 3, brow); R(37, by - 3, 13, 3, brow);
        if (expr === 'sad') { R(22, by - 4, 5, 2, brow); R(37, by - 4, 5, 2, brow); } }
      else if (expr === 'smug') { R(14, by, 13, 3, brow); R(37, by - 3, 13, 3, brow); }
      else { R(14, by, 13, 3, brow); R(37, by, 13, 3, brow); }
      R(29, 28, 6, 12, shade(ch.skin, 0.84)); R(27, 39, 10, 3, shade(ch.skin, 0.72));   // nose
      R(27, 40, 3, 2, shade(ch.skin, 0.55)); R(34, 40, 3, 2, shade(ch.skin, 0.55));     // nostrils
      const lip = '#8e4a43', dark = '#2a0f0f';
      if (expr === 'shock') { R(25, 45, 14, 13, lip); R(27, 47, 10, 9, dark); }
      else if (open) { R(23, 46, 18, 8, lip); R(25, 48, 14, 4, dark); R(26, 48, 12, 1, '#e9e4da'); }
      else if (expr === 'happy') { R(21, 46, 22, 4, lip); R(19, 44, 3, 2, lip); R(42, 44, 3, 2, lip); R(23, 47, 18, 2, '#e9e4da'); }
      else if (expr === 'smug') { R(24, 47, 18, 3, lip); R(41, 45, 3, 2, lip); }
      else if (expr === 'sad' || expr === 'angry') { R(24, 48, 16, 3, lip); R(22, 50, 3, 2, lip); R(39, 50, 3, 2, lip); }
      else { R(24, 47, 16, 3, lip); }
    });
  }

  // ---------- pocket look: 128 px painted textures (soft shading, seams, trims), all drawn in code ----------
  function pocketFace(ch, expr, open) {
    return canvasOf(128, 128, (g) => {
      const E = (x, y, rx, ry, c) => { g.fillStyle = c; g.beginPath(); g.ellipse(x, y, rx, ry, 0, 0, 7); g.fill(); };
      const dark = shade(ch.hair, 0.55), lash = '#2a2028';
      g.fillStyle = ch.skin; g.fillRect(0, 0, 128, 128);
      const gr = g.createLinearGradient(0, 70, 0, 128); gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(1, 'rgba(90,30,20,0.16)');
      g.fillStyle = gr; g.fillRect(0, 70, 128, 58);
      if (!ch.bald) {             // hairline with a fringe cut into points
        g.fillStyle = ch.hair; g.fillRect(0, 0, 128, 20); g.beginPath(); g.moveTo(0, 20);
        const pts = ch.fringe === 'side' ? [[0, 44], [22, 30], [50, 40], [84, 26], [128, 34]] : ch.fringe === 'long' ? [[0, 50], [18, 34], [40, 46], [64, 32], [88, 46], [110, 34], [128, 50]]
          : [[0, 34], [16, 26], [32, 33], [48, 24], [64, 31], [80, 24], [96, 33], [112, 26], [128, 34]];
        pts.forEach(([x, y]) => g.lineTo(x, y)); g.lineTo(128, 20); g.fill();
        g.strokeStyle = shade(ch.hair, 1.35); g.lineWidth = 2; g.beginPath(); g.moveTo(20, 12); g.quadraticCurveTo(64, 4, 108, 12); g.stroke();
      } else { g.fillStyle = ch.skin; g.fillRect(0, 0, 128, 6); }
      if (ch.beard) { g.fillStyle = ch.beard; g.globalAlpha = 0.85; g.beginPath(); g.moveTo(8, 86); g.quadraticCurveTo(20, 112, 44, 106); g.quadraticCurveTo(64, 98, 84, 106);
        g.quadraticCurveTo(108, 112, 120, 86); g.lineTo(128, 128); g.lineTo(0, 128); g.fill(); g.globalAlpha = 1; }
      if (ch.blush || ch.fem) { g.globalAlpha = 0.3; E(24, 90, 11, 6, '#f06078'); E(104, 90, 11, 6, '#f06078'); g.globalAlpha = 1; }
      const ey = 68, iris = ch.eyes || '#4a3320';
      [[40, 1], [88, -1]].forEach(([x, sgn]) => {
        if (expr === 'happy') { g.strokeStyle = lash; g.lineWidth = 5; g.lineCap = 'round'; g.beginPath(); g.arc(x, ey + 6, 12, Math.PI * 1.12, Math.PI * 1.88); g.stroke(); return; }
        const wide = expr === 'shock', rx = wide ? 14 : 12, ry = wide ? 19 : 16;
        E(x, ey, rx, ry, '#fbfaf6');
        if (wide) { E(x, ey, 6, 7, iris); E(x, ey, 3, 4, '#101014'); E(x - 2, ey - 3, 1.6, 1.6, '#fff'); }
        else { E(x, ey + 2, 9.5, 13, iris); const ig = g.createLinearGradient(0, ey - 12, 0, ey + 14); ig.addColorStop(0, 'rgba(0,0,0,0.45)'); ig.addColorStop(1, 'rgba(255,255,255,0.18)');
          g.save(); g.beginPath(); g.ellipse(x, ey + 2, 9.5, 13, 0, 0, 7); g.clip(); g.fillStyle = ig; g.fillRect(x - 12, ey - 14, 24, 32); g.restore();
          E(x, ey + 3, 4.5, 7, '#101014'); E(x - 4, ey - 5, 3.6, 4.2, '#ffffff'); E(x + 4, ey + 9, 1.8, 1.8, '#ffffff'); }
        g.strokeStyle = lash; g.lineWidth = 4; g.lineCap = 'round'; g.beginPath(); g.ellipse(x, ey, rx, ry, 0, Math.PI * 1.05, Math.PI * 1.95); g.stroke();
        if (ch.fem) { g.lineWidth = 3; g.beginPath(); g.moveTo(x - sgn * (rx - 1), ey - 6); g.lineTo(x - sgn * (rx + 6), ey - 12); g.stroke(); }
        g.fillStyle = ch.skin;                       // lids: skin drawn back over the top of the eye
        if (expr === 'smug' || expr === 'sad') { g.fillRect(x - rx - 2, ey - ry - 3, rx * 2 + 4, ry * (expr === 'smug' ? 0.9 : 0.6));
          g.strokeStyle = lash; g.lineWidth = 4; g.beginPath(); g.moveTo(x - rx, ey - ry * (expr === 'smug' ? 0.12 : 0.42)); g.lineTo(x + rx, ey - ry * (expr === 'smug' ? 0.12 : 0.42)); g.stroke(); }
        if (expr === 'angry') { g.beginPath(); g.moveTo(x - 18, ey - 24); g.lineTo(x + 18, ey - 24); g.lineTo(x + 18 * sgn, ey - 3); g.lineTo(x - 18 * sgn, ey - 17); g.fill();
          g.strokeStyle = lash; g.lineWidth = 4; g.beginPath(); g.moveTo(x + 15 * sgn, ey - 4); g.lineTo(x - 15 * sgn, ey - 15); g.stroke(); }
      });
      g.strokeStyle = dark; g.lineWidth = 4; g.lineCap = 'round';        // brows
      const by = expr === 'shock' ? 36 : 44, B = (x0, y0, x1, y1) => { g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke(); };
      if (expr === 'angry') { B(26, 40, 52, 50); B(102, 40, 76, 50); }
      else if (expr === 'sad') { B(26, 48, 50, 40); B(102, 48, 78, 40); }
      else if (expr === 'smug') { B(27, by, 52, by + 1); B(76, by - 6, 101, by - 4); }
      else { B(27, by + 1, 52, by - 1); B(76, by - 1, 101, by + 1); }
      g.strokeStyle = shade(ch.skin, 0.72); g.lineWidth = 2.5; g.beginPath(); g.moveTo(62, 88); g.quadraticCurveTo(66, 92, 70, 88); g.stroke();   // nose
      const lip = '#a8463e', my = 104;
      g.strokeStyle = lip; g.lineWidth = 3;
      const mouth = (w, h) => { g.fillStyle = '#5a1c1c'; g.beginPath(); g.ellipse(64, my + 1, w, h, 0, 0, 7); g.fill(); g.fillStyle = '#e8606a'; g.beginPath(); g.ellipse(64, my + 1 + h * 0.45, w * 0.6, h * 0.45, 0, 0, 7); g.fill(); };
      if (expr === 'shock') mouth(7, 10);
      else if (expr === 'happy') { g.fillStyle = '#5a1c1c'; g.beginPath(); g.moveTo(48, my - 4); g.quadraticCurveTo(64, my + (open ? 22 : 16), 80, my - 4); g.closePath(); g.fill();
        g.fillStyle = '#fbfaf6'; g.fillRect(53, my - 4, 22, 3); g.fillStyle = '#e8606a'; g.beginPath(); g.ellipse(64, my + 6, 7, 3.5, 0, 0, 7); g.fill(); }
      else if (open) mouth(expr === 'angry' ? 11 : 8, expr === 'angry' ? 6 : 6.5);
      else if (expr === 'smug') { g.beginPath(); g.moveTo(54, my); g.quadraticCurveTo(68, my + 5, 78, my - 5); g.stroke(); }
      else if (expr === 'sad' || expr === 'angry') { g.beginPath(); g.moveTo(54, my + 4); g.quadraticCurveTo(64, my - 4, 74, my + 4); g.stroke(); }
      else { g.beginPath(); g.moveTo(55, my); g.quadraticCurveTo(64, my + 5, 73, my); g.stroke(); }
      if (ch.glasses) { g.strokeStyle = ch.glasses === true ? '#1a1a20' : ch.glasses; g.lineWidth = 4; [40, 88].forEach(x => { g.beginPath(); g.ellipse(x, ey, 17, 19, 0, 0, 7); g.stroke(); }); g.beginPath(); g.moveTo(57, ey - 2); g.lineTo(71, ey - 2); g.stroke(); }
    });
  }
  // Clothes: u runs round the body from the front centre (x = 0 and 128), v from the collar (top) down to the hem.
  function pocketCloth(kind, base, d) {
    d = d || {};
    return canvasOf(128, 128, (g) => {
      const N = 128, dk = shade(base, 0.72), lt = shade(base, 1.22), acc = d.accent || '#f4f0e6';
      const W = (fn) => { for (const o of [-N, 0, N]) { g.save(); g.translate(o, 0); fn(); g.restore(); } };   // drawn three times so the front wraps
      const F = (x, y, w, h, c) => { g.fillStyle = c; g.fillRect(x, y, w, h); };
      F(0, 0, N, N, base);
      const sg = g.createLinearGradient(0, 0, 0, N); sg.addColorStop(0, 'rgba(255,255,255,0.10)'); sg.addColorStop(0.45, 'rgba(0,0,0,0)'); sg.addColorStop(1, 'rgba(0,0,0,0.22)');
      g.fillStyle = sg; g.fillRect(0, 0, N, N);
      const side = g.createLinearGradient(0, 0, N, 0); [0, 0.25, 0.5, 0.75, 1].forEach((k, i) => side.addColorStop(k, i % 2 ? 'rgba(0,0,0,0.13)' : 'rgba(0,0,0,0)'));
      if (kind !== 'shoe') { g.fillStyle = side; g.fillRect(0, 0, N, N); }
      const fold = (x, y, len, lean) => { g.strokeStyle = 'rgba(0,0,0,0.16)'; g.lineWidth = 3; g.lineCap = 'round'; g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x + lean, y + len / 2, x + lean * 0.4, y + len); g.stroke(); };
      const torso = ['tee', 'tank', 'hoodie', 'shirt', 'suit', 'apron', 'stripes', 'vest', 'dress'].includes(kind);
      if (torso) {
        if (kind === 'stripes') for (let y = 20; y < N - 8; y += 20) F(0, y, N, 9, acc);
        W(() => { fold(22, 78, 30, 6); fold(-24, 80, 28, -6); fold(60, 70, 36, 4); });
        F(0, N - 8, N, 8, dk); F(0, N - 9, N, 1, lt);                                   // hem
        if (kind === 'tee' || kind === 'stripes' || kind === 'tank') { F(0, 0, N, 9, kind === 'tank' ? dk : shade(base, 0.86)); F(0, 9, N, 1, 'rgba(0,0,0,0.25)'); }
        if (kind === 'tank') W(() => { F(27, 0, 3, 60, dk); F(-30, 0, 3, 60, dk); });
        if (kind === 'hoodie') W(() => { F(-1, 8, 2, 112, dk);                                // zip, pocket, strings, hood
          g.strokeStyle = dk; g.lineWidth = 2.5; g.beginPath(); g.moveTo(-28, 112); g.lineTo(-22, 84); g.lineTo(22, 84); g.lineTo(28, 112); g.stroke();
          F(-9, 8, 2, 30, acc); F(7, 8, 2, 30, acc); F(-10, 38, 4, 4, acc); F(6, 38, 4, 4, acc);
          g.fillStyle = 'rgba(0,0,0,0.2)'; g.beginPath(); g.ellipse(64, 4, 34, 18, 0, 0, 7); g.fill(); F(-N, 0, 3 * N, 6, dk); });
        if (kind === 'shirt') W(() => { F(-5, 0, 10, N - 8, lt); F(-1, 0, 1, N - 8, dk); for (let y = 24; y < 112; y += 22) { g.fillStyle = acc; g.beginPath(); g.arc(0, y, 2.4, 0, 7); g.fill(); }
          g.fillStyle = lt; g.beginPath(); g.moveTo(-18, 0); g.lineTo(-3, 0); g.lineTo(-9, 20); g.fill(); g.beginPath(); g.moveTo(18, 0); g.lineTo(3, 0); g.lineTo(9, 20); g.fill();
          g.strokeStyle = dk; g.lineWidth = 2; g.strokeRect(12, 42, 14, 15); });
        if (kind === 'suit') W(() => { g.fillStyle = acc; g.beginPath(); g.moveTo(-14, 0); g.lineTo(14, 0); g.lineTo(0, 62); g.fill();            // shirt front, tie, lapels
          g.fillStyle = d.tie || '#c8303c'; g.beginPath(); g.moveTo(-4, 4); g.lineTo(4, 4); g.lineTo(6, 46); g.lineTo(0, 56); g.lineTo(-6, 46); g.fill();
          g.fillStyle = lt; g.beginPath(); g.moveTo(-14, 0); g.lineTo(-24, 0); g.lineTo(-20, 30); g.lineTo(-2, 62); g.fill(); g.beginPath(); g.moveTo(14, 0); g.lineTo(24, 0); g.lineTo(20, 30); g.lineTo(2, 62); g.fill();
          F(-1, 62, 2, 58, dk); [78, 98].forEach(y => { g.fillStyle = '#20202a'; g.beginPath(); g.arc(4, y, 2.6, 0, 7); g.fill(); }); F(14, 44, 14, 3, acc); });
        if (kind === 'apron') W(() => { const a = d.apron || '#f4f0e6'; F(-24, 30, 48, 92, a); F(-24, 30, 48, 3, shade(a, 0.8)); F(-22, 0, 4, 32, a); F(18, 0, 4, 32, a);
          g.strokeStyle = shade(a, 0.75); g.lineWidth = 2.5; g.strokeRect(-14, 76, 28, 22); F(-N, 58, 3 * N, 4, a); });
        if (kind === 'vest') W(() => { F(-22, 0, 44, N - 8, acc); F(-1, 0, 2, N - 8, shade(acc, 0.7)); F(-22, 0, 3, N - 8, dk); F(19, 0, 3, N - 8, dk); });
        if (kind === 'dress') W(() => { for (let x = -60; x < 64; x += 16) for (let y = 14; y < 120; y += 18) { g.fillStyle = acc; g.beginPath(); g.arc(x + (y % 36 ? 8 : 0), y, 2.6, 0, 7); g.fill(); } });
        if (d.logo && kind !== 'suit') W(() => { g.fillStyle = d.logo; g.beginPath(); g.arc(0, 44, 12, 0, 7); g.fill(); g.fillStyle = base; g.fillRect(-12, 42, 24, 4); });
        if (d.chain) W(() => { g.strokeStyle = d.chain; g.lineWidth = 3.5; g.beginPath(); g.moveTo(-16, 0); g.quadraticCurveTo(0, 40, 16, 0); g.stroke(); g.fillStyle = d.chain; g.fillRect(-4, 20, 8, 9); });
      } else if (kind === 'sleeve') { F(0, N - 14, N, 14, dk); F(0, N - 15, N, 1, lt); fold(40, 30, 40, 8); fold(96, 40, 36, -8); }
      else if (kind === 'hips') { F(0, 0, N, 14, '#2a2420'); W(() => { F(-7, 2, 14, 10, '#d8b048'); F(-4, 5, 8, 4, '#2a2420'); F(-1, 14, 2, 60, dk);
        g.strokeStyle = dk; g.lineWidth = 2.5; g.beginPath(); g.moveTo(-34, 16); g.quadraticCurveTo(-22, 34, -14, 16); g.stroke(); g.beginPath(); g.moveTo(34, 16); g.quadraticCurveTo(22, 34, 14, 16); g.stroke(); }); }
      else if (kind === 'thigh') { F(31, 0, 2, N, dk); F(95, 0, 2, N, dk); fold(54, 84, 30, 10); fold(10, 90, 26, -8); }
      else if (kind === 'shin') { F(31, 0, 2, N, dk); F(95, 0, 2, N, dk); fold(50, 6, 26, -10); F(0, N - 14, N, 14, dk); F(0, N - 15, N, 1, lt); }
      else if (kind === 'shoe') { F(0, 84, N, 44, d.sole || '#f4f2ec'); F(0, 82, N, 3, 'rgba(0,0,0,0.3)'); W(() => { for (let y = 14; y < 70; y += 16) F(-9, y, 18, 4, d.sole || '#f4f2ec'); F(-12, 0, 24, 8, dk); }); }
      else if (kind === 'hair') { g.strokeStyle = shade(base, 1.3); g.lineWidth = 3; for (let x = 6; x < N; x += 18) { g.beginPath(); g.moveTo(x, 6); g.quadraticCurveTo(x + 8, 60, x - 2, 122); g.stroke(); }
        g.strokeStyle = shade(base, 0.7); for (let x = 15; x < N; x += 18) { g.beginPath(); g.moveTo(x, 10); g.quadraticCurveTo(x - 6, 64, x + 3, 124); g.stroke(); } }
    });
  }
  function rnd(seed) { let x = seed >>> 0 || 1; return () => { x ^= x << 13; x >>>= 0; x ^= x >> 17; x ^= x << 5; x >>>= 0; return x / 4294967296; }; }
  // Set textures, 64 px, painted in code: [kind, base colour, second colour, (text)].
  function patternTex(spec) {
    const [kind, a, b] = spec, N = 64, r = rnd(kind.length * 977 + 13), K = POCKET ? 2 : 1;
    return canvasOf(N * K, N * K, (g) => {
      g.scale(K, K);
      g.fillStyle = a; g.fillRect(0, 0, N, N); g.fillStyle = b;
      const blob = (x, y, rx, ry, c) => { for (const [ox, oy] of [[0, 0], [-N, 0], [N, 0], [0, -N], [0, N]]) { g.fillStyle = c; g.beginPath(); g.ellipse(x + ox, y + oy, rx, ry, 0, 0, 7); g.fill(); } };
      if (kind === 'cobble') { g.fillStyle = b; g.fillRect(0, 0, N, N); for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) { const cx = x * 16 + (y % 2 ? 8 : 0) + 8, cy = y * 16 + 8, k = 0.9 + r() * 0.22;
          blob(cx, cy, 7.2, 6.6, shade(a, k)); blob(cx - 1.5, cy - 2, 4.2, 2.6, shade(a, k * 1.12)); } return; }
      if (kind === 'meadow') { for (let i = 0; i < 26; i++) blob(r() * N, r() * N, 5 + r() * 7, 3 + r() * 4, shade(a, r() < 0.5 ? 1.1 : 0.9));
        for (let i = 0; i < 40; i++) { const x = r() * N, y = r() * N; g.strokeStyle = shade(a, 0.72); g.lineWidth = 1; g.beginPath(); g.moveTo(x, y); g.lineTo(x - 1.5, y - 4); g.moveTo(x, y); g.lineTo(x + 1.5, y - 4); g.stroke(); }
        if (b) for (let i = 0; i < 7; i++) blob(r() * N, r() * N, 1.6, 1.6, i % 2 ? b : '#ffffff'); return; }
      if (kind === 'leaves') { for (let i = 0; i < 60; i++) { const x = r() * N, y = r() * N, k = 0.78 + r() * 0.5; blob(x, y, 5, 3.4, shade(a, k)); blob(x - 1, y - 1, 2.6, 1.4, shade(a, k * 1.15)); } return; }
      if (kind === 'plaster') { for (let i = 0; i < 14; i++) blob(r() * N, r() * 44, 8 + r() * 8, 4 + r() * 5, shade(a, r() < 0.5 ? 1.04 : 0.96));
        g.fillStyle = b; g.fillRect(0, 54, N, 10); g.fillStyle = shade(b, 1.25); g.fillRect(0, 54, N, 1.5); g.fillStyle = shade(a, 0.86); g.fillRect(0, 52.5, N, 1.5); return; }
      if (kind === 'tarmac') { for (let i = 0; i < 30; i++) blob(r() * N, r() * N, 4 + r() * 8, 2 + r() * 4, shade(a, r() < 0.5 ? 1.08 : 0.92)); for (let i = 0; i < 200; i++) { g.fillStyle = shade(a, 0.8 + r() * 0.5); g.fillRect(r() * N, r() * N, 0.8, 0.8); } return; }
      if (kind === 'shingle') { for (let y = 0; y < 8; y++) for (let x = -1; x < 5; x++) { const cx = x * 16 + (y % 2 ? 8 : 0), cy = y * 8; g.fillStyle = shade(a, 0.9 + ((x * 3 + y * 5) % 4) * 0.06);
          g.beginPath(); g.moveTo(cx, cy); g.lineTo(cx + 16, cy); g.lineTo(cx + 16, cy + 5); g.quadraticCurveTo(cx + 8, cy + 11, cx, cy + 5); g.fill(); g.strokeStyle = shade(a, 0.6); g.lineWidth = 0.8; g.stroke(); } return; }
      if (kind === 'bricks') { g.fillStyle = b; g.fillRect(0, 0, N, N); for (let y = 0; y < 8; y++) for (let x = -1; x < 4; x++) { const bx = x * 16 + (y % 2 ? 8 : 0), k = 0.9 + r() * 0.2;
          g.fillStyle = shade(a, k); g.fillRect(bx + 0.7, y * 8 + 0.7, 14.6, 6.6); g.fillStyle = shade(a, k * 1.14); g.fillRect(bx + 0.7, y * 8 + 0.7, 14.6, 1.4); } return; }
      if (kind === 'boards') { for (let x = 0; x < N; x += 16) { const k = 0.92 + r() * 0.16; g.fillStyle = shade(a, k); g.fillRect(x, 0, 15.2, N); g.fillStyle = shade(a, 0.62); g.fillRect(x + 15.2, 0, 0.8, N);
          g.strokeStyle = shade(a, k * 0.86); g.lineWidth = 0.7; for (let i = 0; i < 3; i++) { const gx = x + 3 + r() * 9; g.beginPath(); g.moveTo(gx, 0); g.quadraticCurveTo(gx + 3, N / 2, gx - 1, N); g.stroke(); }
          g.fillStyle = shade(a, 0.62); g.fillRect(x, ((x * 13) % 50) + 6, 15.2, 0.8); } return; }
      if (kind === 'diamond') { for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) { const cx = x * 16 + 8, cy = y * 16 + 8; g.fillStyle = b; g.beginPath(); g.moveTo(cx, cy - 6); g.lineTo(cx + 6, cy); g.lineTo(cx, cy + 6); g.lineTo(cx - 6, cy); g.fill();
          g.fillStyle = shade(a, 1.12); g.beginPath(); g.arc(cx, cy, 1.6, 0, 7); g.fill(); } return; }
      if (kind === 'glass') { const gg = g.createLinearGradient(0, 0, N, N); gg.addColorStop(0, shade(a, 1.25)); gg.addColorStop(1, shade(a, 0.8)); g.fillStyle = gg; g.fillRect(0, 0, N, N);
        g.fillStyle = 'rgba(255,255,255,0.45)'; g.beginPath(); g.moveTo(8, 50); g.lineTo(30, 6); g.lineTo(40, 6); g.lineTo(18, 50); g.fill(); g.beginPath(); g.moveTo(26, 50); g.lineTo(46, 10); g.lineTo(50, 10); g.lineTo(30, 50); g.fill();
        g.strokeStyle = b; g.lineWidth = 5; g.strokeRect(0, 0, N, N); g.fillStyle = b; g.fillRect(30.5, 0, 3, N); return; }
      if (kind === 'sign') { g.fillStyle = shade(a, 0.8); g.fillRect(0, 0, N, N); g.fillStyle = a; g.fillRect(2, 3, 60, 58); g.fillStyle = b; g.font = 'bold 12px sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
        String(spec[3] || '').split('|').forEach((w, i, all) => g.fillText(w, 32, 33 - (all.length - 1) * 7.5 + i * 15)); return; }
      const F = (x, y, w, h, c) => { if (c) g.fillStyle = c; g.fillRect(x, y, w, h); };
      if (kind === 'checker') { for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) if ((x + y) % 2) F(x * 16, y * 16, 16, 16); }
      else if (kind === 'windows') { for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) { F(x * 16 + 3, y * 16 + 3, 10, 11, '#2a3140'); F(x * 16 + 4, y * 16 + 4, 8, 9, ((x * 7 + y * 3) % 5) ? b : '#9fb7cf'); F(x * 16 + 7, y * 16 + 4, 1, 9, '#2a3140'); } }
      else if (kind === 'stripes') { for (let y = 0; y < N; y += 16) F(0, y, N, 6); }
      else if (kind === 'planks' || kind === 'wood') { for (let y = 0; y < N; y += 8) { F(0, y, N, 1, shade(a, 0.7)); for (let i = 0; i < 6; i++) F(Math.floor(r() * N), y + 2 + Math.floor(r() * 5), 6 + Math.floor(r() * 10), 1, shade(a, 0.86)); F(((y * 37) % N), y, 1, 8, shade(a, 0.65)); } }
      else if (kind === 'tiles') { for (let y = 0; y < N; y += 32) F(0, y, N, 2); for (let x = 0; x < N; x += 32) F(x, 0, 2, N); for (let i = 0; i < 90; i++) F(Math.floor(r() * N), Math.floor(r() * N), 1, 1, shade(a, 0.92)); }
      else if (kind === 'stone') {          // granite blocks, the grey of the academy's buildings
        for (let y = 0; y < N; y += 16) { const off = (y / 16) % 2 ? 0 : 12; for (let x = -24; x < N; x += 24) { F(x + off, y, 23, 15, shade(a, 0.9 + r() * 0.2)); } F(0, y + 15, N, 1, shade(a, 0.6)); }
        for (let i = 0; i < 160; i++) F(Math.floor(r() * N), Math.floor(r() * N), 1, 1, shade(a, 0.75 + r() * 0.4)); }
      else if (kind === 'grass') { for (let i = 0; i < 500; i++) F(Math.floor(r() * N), Math.floor(r() * N), 1, 2, shade(a, 0.8 + r() * 0.45)); }
      else if (kind === 'water') { for (let i = 0; i < 60; i++) F(Math.floor(r() * N), Math.floor(r() * N), 4 + Math.floor(r() * 8), 1, shade(a, 1.25)); }
      else if (kind === 'rubber') { for (let i = 0; i < 300; i++) F(Math.floor(r() * N), Math.floor(r() * N), 1, 1, r() < 0.5 ? b : shade(a, 1.3)); }
      else if (kind === 'noise') { for (let i = 0; i < 400; i++) F(Math.floor(r() * N), Math.floor(r() * N), 1, 1); }
      else if (kind === 'lines') { for (let y = 0; y < N; y += 12) F(0, y + 5, N, 1); F(8, 0, 1, N, '#e48a8a'); }
      else if (kind === 'text') { g.font = 'bold 13px monospace'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(spec[3] || '', 32, 34); }
      else if (kind === 'flag') { for (let y = 0; y < 13; y++) F(0, y * 5, N, 5, y % 2 ? '#f4f4f4' : '#c8202c'); F(0, 0, 28, 30, '#2b3a7a'); for (let i = 0; i < 20; i++) F(2 + (i % 5) * 5, 2 + Math.floor(i / 5) * 7, 2, 2, '#ffffff'); }
      else if (kind === 'poster' && spec[3]) { F(2, 2, 60, 60, b); F(5, 5, 54, 54, a); g.fillStyle = b; g.font = 'bold 11px monospace'; g.textAlign = 'center';
        String(spec[3]).split('|').forEach((w, i, all) => g.fillText(w, 32, 36 - (all.length - 1) * 7 + i * 14)); }
      else if (kind === 'poster') { F(6, 6, 52, 52, b); F(12, 14, 40, 6, '#ffffff'); F(12, 26, 30, 4, '#ffffff'); F(12, 36, 36, 4, '#ffffff'); }
      else if (kind === 'brick') { for (let y = 0; y < N; y += 8) { F(0, y, N, 1, b); for (let x = (y / 8) % 2 ? 8 : 0; x < N; x += 16) F(x, y, 1, 8, b); } }
      else if (kind === 'window') { [[4, 4], [34, 4], [4, 34], [34, 34]].forEach(([x, y]) => { F(x, y, 26, 26, b); F(x + 3, y + 3, 6, 14, spec[3] || '#ffffff'); F(x + 11, y + 3, 3, 8, spec[3] || '#ffffff'); }); }
      else if (kind === 'books') { const cols = ['#a33b2f', '#2f5fa3', '#e0b43a', '#3f8a4a', '#6b3fa3', '#d9d2c0', '#1f2a44'];
        for (let y = 0; y < N; y += 21) { F(0, y + 19, N, 2, b); let x = 0; while (x < N) { const w = 3 + Math.floor(r() * 4), h = 12 + Math.floor(r() * 6); F(x, y + 19 - h, w - 1, h, cols[Math.floor(r() * cols.length)]); x += w; } } }
      else if (kind === 'flowers') { for (let i = 0; i < 260; i++) F(Math.floor(r() * N), Math.floor(r() * N), 1, 2, shade(a, 0.82 + r() * 0.36));
        for (let i = 0; i < 10; i++) { const x = Math.floor(r() * 60), y = Math.floor(r() * 60), c = ['#f8f8f8', '#f8d048', '#f87890'][i % 3]; F(x + 1, y, 1, 3, c); F(x, y + 1, 3, 1, c); F(x + 1, y + 1, 1, 1, '#f8a030'); } }
      else if (kind === 'roof') { for (let y = 0; y < N; y += 8) { F(0, y + 7, N, 1, shade(a, 0.6)); for (let x = (y / 8) % 2 ? 0 : 8; x < N; x += 16) F(x, y, 1, 8, shade(a, 0.7)); F(0, y, N, 1, shade(a, 1.2)); } }
      else if (kind === 'fence') { F(0, 0, N, N, a); for (let x = 2; x < N; x += 10) { F(x, 8, 6, 56, b); F(x + 1, 6, 4, 2, b); } F(0, 20, N, 4, b); F(0, 44, N, 4, b); }
      else if (kind === 'hedge') { for (let i = 0; i < 120; i++) { const x = Math.floor(r() * N), y = Math.floor(r() * N); F(x, y, 4, 3, shade(a, r() < 0.5 ? 1.25 : 0.75)); } }
      else if (kind === 'periodic') { for (let y = 0; y < 7; y++) for (let x = 0; x < 16; x++) if (y > 0 || x === 0 || x === 15) F(x * 4, 8 + y * 6, 3, 5, ['#e0a84a', '#6fb3d9', '#9bd18a', '#e07a8a'][(x + y) % 4]); }
    });
  }
  // Clothes, 64 px: camo (the Army's tan, green and brown blotches), cadet grey, a tee, a tank, plain.
  function clothTex(kind, base) {
    const N = 64, r = rnd(kind.length * 131 + 7);
    return canvasOf(N, N, (g) => {
      const F = (x, y, w, h, c) => { g.fillStyle = c; g.fillRect(x, y, w, h); };
      F(0, 0, N, N, base);
      if (kind === 'camo') {
        const cols = ['#a39270', '#7a7c58', '#8c6f4e', '#5c5641', '#c9b994'];
        for (let i = 0; i < 70; i++) { const c = cols[Math.floor(r() * cols.length)], x = Math.floor(r() * N), y = Math.floor(r() * N);
          const w = 3 + Math.floor(r() * 9), h = 2 + Math.floor(r() * 6);
          for (const [dx, dy] of [[0, 0], [-N, 0], [0, -N], [-N, -N]]) { F(x + dx, y + dy, w, h, c); F(x + dx + 2, y + dy - 2, Math.max(2, w - 4), 2, c); } }
      } else if (kind === 'cadet') {
        for (let i = 0; i < 120; i++) F(Math.floor(r() * N), Math.floor(r() * N), 1, 1, shade(base, 0.9 + r() * 0.15));
        F(0, 0, N, 3, shade(base, 0.7));
      } else if (kind === 'stripe') {          // trousers with the black stripe down each side
        F(15, 0, 3, N, '#15161a'); F(47, 0, 3, N, '#15161a');
      } else if (kind === 'tee' || kind === 'tank') {
        for (let i = 0; i < 80; i++) F(Math.floor(r() * N), Math.floor(r() * N), 1, 1, shade(base, 0.92));
        F(0, N - 4, N, 4, shade(base, 0.75));
      } else if (kind === 'jeans') {
        for (let y = 0; y < N; y += 2) F(0, y, N, 1, shade(base, 0.92));
      }
    });
  }
  // ---------- meshes ----------
  // A box with its pivot at `piv` (0..1 on each axis; 0.5,1,0.5 hangs it from its top).
  // The front face (+z) can take its own texture region for faces and signs.
  function boxData(w, h, d, col, piv, tex) {
    const [px, py, pz] = piv || [0.5, 0.5, 0.5];
    const x0 = -w * px, x1 = w * (1 - px), y0 = -h * py, y1 = h * (1 - py), z0 = -d * pz, z1 = d * (1 - pz);
    const F = [ // [normal, 4 corners]
      [[0, 0, 1], [[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]]],
      [[0, 0, -1], [[x1, y0, z0], [x0, y0, z0], [x0, y1, z0], [x1, y1, z0]]],
      [[1, 0, 0], [[x1, y0, z1], [x1, y0, z0], [x1, y1, z0], [x1, y1, z1]]],
      [[-1, 0, 0], [[x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0]]],
      [[0, 1, 0], [[x0, y1, z1], [x1, y1, z1], [x1, y1, z0], [x0, y1, z0]]],
      [[0, -1, 0], [[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1]]],
    ];
    const out = { p: [], n: [], c: [], uv: [] };
    const c = hex(col);
    F.forEach(([n, q], fi) => {
      // tex: {front:true} maps the texture on the front only; {repeat:[u,v]} tiles it on every face
      let uvs;
      if (tex && tex.repeat) { const ru = tex.repeat[0], rv = tex.repeat[1]; uvs = [[0, 0], [ru, 0], [ru, rv], [0, rv]]; }
      else if (tex && tex.front && fi === 0) uvs = [[0, 1], [1, 1], [1, 0], [0, 0]];
      else uvs = [[0.02, 0.02], [0.02, 0.02], [0.02, 0.02], [0.02, 0.02]];  // the plain corner of the texture
      [0, 1, 2, 0, 2, 3].forEach(i => { out.p.push(...q[i]); out.n.push(...n); out.c.push(...c); out.uv.push(...uvs[i]); });
    });
    return out;
  }
  // A faceted body part: rings [y, rx, rz, cz] from bottom to top, `sides` around, closed at both ends.
  // Every triangle gets its own flat normal (flat shading), so each facet catches the light on its own.
  // uv: wraps round (u) and along (v) for clothes; `face` maps the front planar for a face texture.
  function ringsData(rings, sides, col, o) {
    o = o || {}; const out = { p: [], n: [], c: [], uv: [] }, c = hex(col);
    const ur = o.urep || 1, vr = o.vrep || 1, y0 = rings[0][0], y1 = rings[rings.length - 1][0];
    const pt = (ri, i) => { const [y, rx, rz, cz] = rings[ri], a = (i / sides) * 2 * Math.PI + (o.rot || 0);
      return [Math.sin(a) * rx, y, (cz || 0) + Math.cos(a) * rz]; };
    // smooth: each corner takes the normal of the rounded surface, so the part shades as one soft form
    const nOf = (ri, i) => { const [y, rx, rz] = rings[ri], a = (i / sides) * 2 * Math.PI + (o.rot || 0);
      const lo = rings[Math.max(0, ri - 1)], hi = rings[Math.min(rings.length - 1, ri + 1)];
      let ny = -((hi[1] + hi[2]) - (lo[1] + lo[2])) / 2 / Math.max(1e-4, hi[0] - lo[0]);
      if (o.round && ri === 0) ny = -2.5; if (o.round && ri === rings.length - 1) ny = 2.5;
      return norm([Math.sin(a) * rz, ny * Math.hypot(rx, rz) * 0.7, Math.cos(a) * rx]); };
    let SN = null;
    const tri = (A, B, C, uA, uB, uC) => {
      const nn = norm(cross(sub(B, A), sub(C, A)));
      let uvs = [uA, uB, uC];
      if (o.face) {
        const front = nn[2] > 0.3, hairline = o.face.hair;
        uvs = [A, B, C].map(P => front ? [(P[0] + o.face.w / 2) / o.face.w, 1 - (P[1] - y0) / (y1 - y0)]
          : (P[1] > hairline ? [0.5, 0.02] : [0.04, 0.62]));
      }
      [A, B, C].forEach((P, k) => { out.p.push(...P); out.n.push(...(SN ? SN[k] : nn)); out.c.push(...c); out.uv.push(...uvs[k]); });
    };
    for (let r = 0; r + 1 < rings.length; r++) for (let i = 0; i < sides; i++) {
      const a = pt(r, i), b = pt(r, i + 1), cc = pt(r + 1, i + 1), d = pt(r + 1, i);
      const na = o.smooth && nOf(r, i), nb = o.smooth && nOf(r, i + 1), nc = o.smooth && nOf(r + 1, i + 1), nd = o.smooth && nOf(r + 1, i);
      const u0 = i / sides * ur, u1 = (i + 1) / sides * ur, v0 = (1 - (rings[r][0] - y0) / (y1 - y0)) * vr, v1 = (1 - (rings[r + 1][0] - y0) / (y1 - y0)) * vr;
      SN = o.smooth ? [na, nb, nc] : null; tri(a, b, cc, [u0, v0], [u1, v0], [u1, v1]);
      SN = o.smooth ? [na, nc, nd] : null; tri(a, cc, d, [u0, v0], [u1, v1], [u0, v1]);
    }
    SN = null;
    const capT = rings.length - 1;
    for (let i = 1; i + 1 < sides; i++) {
      if (o.top !== false) tri(pt(capT, 0), pt(capT, i), pt(capT, i + 1), [0.1, 0.1], [0.1, 0.1], [0.1, 0.1]);
      if (o.bottom !== false) tri(pt(0, 0), pt(0, i + 1), pt(0, i), [0.1, 0.9], [0.1, 0.9], [0.1, 0.9]);
    }
    return out;
  }
  function cylData(r, h, col, seg, piv) {
    seg = seg || 7; const py = piv == null ? 0 : piv; const y0 = -h * py, y1 = h * (1 - py);
    const out = { p: [], n: [], c: [], uv: [] }; const c = hex(col);
    for (let i = 0; i < seg; i++) {
      const a0 = i / seg * 2 * Math.PI, a1 = (i + 1) / seg * 2 * Math.PI;
      const p0 = [Math.cos(a0) * r, Math.sin(a0) * r], p1 = [Math.cos(a1) * r, Math.sin(a1) * r];
      const n0 = [Math.cos(a0), 0, Math.sin(a0)], n1 = [Math.cos(a1), 0, Math.sin(a1)];
      // wound counter-clockwise seen from outside, so the ink outline draws behind, not over it
      const tri = (pts, ns) => [0, 2, 1].forEach((k) => { out.p.push(...pts[k]); out.n.push(...ns[k]); out.c.push(...c); out.uv.push(0.02, 0.02); });
      const nf = norm([n0[0] + n1[0], 0, n0[2] + n1[2]]);
      tri([[p0[0], y0, p0[1]], [p1[0], y0, p1[1]], [p1[0], y1, p1[1]]], POCKET ? [n0, n1, n1] : [nf, nf, nf]);
      tri([[p0[0], y0, p0[1]], [p1[0], y1, p1[1]], [p0[0], y1, p0[1]]], POCKET ? [n0, n1, n0] : [nf, nf, nf]);
      tri([[0, y1, 0], [p0[0], y1, p0[1]], [p1[0], y1, p1[1]]], [[0, 1, 0], [0, 1, 0], [0, 1, 0]]);
      tri([[0, y0, 0], [p1[0], y0, p1[1]], [p0[0], y0, p0[1]]], [[0, -1, 0], [0, -1, 0], [0, -1, 0]]);
    }
    return out;
  }
  function upload(d) {
    const b = {}; ['p', 'n', 'c', 'uv'].forEach(k => { b[k] = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b[k]); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(d[k]), gl.STATIC_DRAW); });
    b.count = d.p.length / 3; return b;
  }
  const WHITE = texFrom(canvasOf(4, 4, (g) => { g.fillStyle = '#fff'; g.fillRect(0, 0, 4, 4); }));

  // ---------- characters ----------
  // A blocky person: hips at the root, torso, head with a face texture, hair, arms and legs in two parts.
  // build: 1 is average; Michael's build is wider in the chest, shoulders and arms.
  // A low-poly person, about 300 triangles: tapered, faceted parts (6 to 8 sides) with flat shading,
  // a 64 px face on the front of the head and 64 px clothes. build: 1 is average; a lifter is 1.4+.
  // shirtTex / pantsTex: camo, cadet, stripe, tee, tank, jeans or plain; hat: 'patrol' (camo cap).
  function makeChar(def) {
    const b = def.build || 1, h = def.height || 1, fem = def.body === 'f';
    const skin = def.skin || '#d9a27a', shirt = def.shirt || '#30343c', pants = def.pants || '#22262e', hair = def.hair || '#2a1d14';
    const W = '#ffffff';
    const texCache = {};
    const PK = ['tee', 'tank', 'hoodie', 'shirt', 'suit', 'apron', 'stripes', 'vest', 'dress', 'sleeve', 'hips', 'thigh', 'shin', 'shoe', 'hair'];
    const cloth = (kind, base) => { const k = kind + base; return texCache[k] || (texCache[k] = texFrom(POCKET && PK.includes(kind) ? pocketCloth(kind, base, def) : clothTex(kind, base))); };
    const SM = POCKET, s5 = SM ? 9 : 5, s6 = SM ? 10 : 6, s8 = SM ? 14 : 8, sm = SM ? { smooth: true } : {};
    const O = (o) => Object.assign({}, sm, o), U1 = (n) => SM ? 1 : n;
    const shirtKind = def.shirtTex || 'tee', pk = SM && PK.includes(shirtKind);
    const shirtT = cloth(shirtKind, shirt), pantsT = cloth(SM ? 'hips' : (def.pantsTex || 'jeans'), pants);
    const sleeveT = pk ? cloth('sleeve', def.sleeveColor || shirt) : shirtT, thighT = SM ? cloth('thigh', pants) : pantsT, shinT = SM ? cloth('shin', pants) : pantsT;
    const bare = def.sleeves === false, long = def.sleeves === 'long';
    const sw = (0.17 + 0.07 * (b - 1)) * (fem ? 0.9 : 1), chestW = (0.215 + 0.09 * (b - 1)), shW = (0.235 + 0.1 * (b - 1));
    const dz = 0.115 + 0.035 * (b - 1), T = 0.56 * h;
    const tile = (len) => SM ? 1 : Math.max(1, len / 0.32);
    const P = {};
    P.hips = { parent: null, at: [0, 0.98 * h, 0], mesh: ringsData(SM ? [[-0.12, sw * 0.7, 0.085], [-0.08, sw, 0.112], [0.04, sw * 1.02, 0.116], [0.09, sw * 0.98, 0.11]] : [[-0.1, sw, 0.11], [0.04, sw * 1.02, 0.115], [0.09, sw * 0.98, 0.11]], s6, W, O({ urep: U1(2), vrep: SM ? 1 : 0.6 })), tex: pantsT };
    P.chest = { parent: 'hips', at: [0, 0.06, 0], tex: shirtT, mesh: ringsData(SM ? [[0, sw * 0.98, 0.11], [T * 0.3, sw * 1.04, 0.118], [T * 0.62, chestW, dz * 1.1], [T * 0.86, shW, dz * 1.02], [T * 0.96, shW * 0.8, dz * 0.86], [T, 0.1 + 0.03 * (b - 1), 0.075]] : [[0, sw * 0.98, 0.11], [T * 0.62, chestW, dz * 1.1], [T * 0.92, shW, dz], [T, 0.11 + 0.03 * (b - 1), 0.08]], s8, W, O({ urep: U1(3), vrep: tile(T), bottom: false, top: false })) };
    P.neck = { parent: 'chest', at: [0, T - 0.02, 0], mesh: ringsData([[0, 0.055 + 0.02 * (b - 1), 0.055], [0.09, 0.05 + 0.015 * (b - 1), 0.05]], s6, skin, O({ top: false, bottom: false })) };
    P.head = { parent: 'neck', at: [0, 0.07, 0.0], face: true, mesh: SM
      ? ringsData([[0, 0.045, 0.05, 0.02], [0.025, 0.088, 0.092, 0.014], [0.07, 0.118, 0.12, 0.006], [0.13, 0.13, 0.13, 0], [0.19, 0.127, 0.128, -0.003], [0.245, 0.108, 0.11, -0.006], [0.283, 0.07, 0.074, -0.008], [0.298, 0.03, 0.032, -0.008]], 14, W, O({ face: { w: 0.262, hair: 0.2 }, round: true }))
      : ringsData([[0, 0.055, 0.06, 0.025], [0.06, 0.105, 0.11, 0.01], [0.15, 0.118, 0.123, 0], [0.24, 0.108, 0.115, -0.005], [0.29, 0.06, 0.07, -0.01]], 8, W, { face: { w: 0.24, hair: 0.22 }, top: false, bottom: false }) };
    if (SM && !def.bald) {       // a rounded shell of hair set back from the face, with strands painted on; long hair falls behind the shoulders
      const long = def.hairLen === 'long', bun = def.hairLen === 'bun';
      P.hair = { parent: 'head', at: [0, 0, 0], tex: cloth('hair', hair), mesh: ringsData(long
        ? [[-0.16, 0.1, 0.05, -0.085], [-0.02, 0.132, 0.085, -0.07], [0.1, 0.142, 0.115, -0.045], [0.19, 0.14, 0.132, -0.022], [0.25, 0.122, 0.122, -0.012], [0.292, 0.082, 0.086, -0.01], [0.312, 0.035, 0.038, -0.01]]
        : [[0.1, 0.132, 0.1, -0.05], [0.16, 0.14, 0.122, -0.032], [0.215, 0.136, 0.132, -0.016], [0.262, 0.114, 0.116, -0.01], [0.298, 0.076, 0.08, -0.01], [0.314, 0.03, 0.034, -0.01]], 14, W, O({ round: true, bottom: false })) };
      if (bun) P.bun = { parent: 'head', at: [0, 0.3, -0.06], tex: cloth('hair', hair), mesh: ringsData([[0, 0.03, 0.03], [0.03, 0.062, 0.062], [0.075, 0.062, 0.062], [0.1, 0.03, 0.03]], 10, W, O({ round: true })) };
      if (def.hairLen === 'tails') for (const [k, x] of [['tailL', 1], ['tailR', -1]]) P[k] = { parent: 'head', at: [x * 0.15, 0.2, -0.04], rot: [0, 0, x * 18], tex: cloth('hair', hair), mesh: ringsData([[-0.2, 0.02, 0.02], [-0.12, 0.05, 0.05], [-0.03, 0.045, 0.045], [0, 0.02, 0.02]], 8, W, O({ round: true })) };
    } else if (!SM)
    P.hair = { parent: 'head', at: [0, 0, 0], mesh: ringsData(def.hairLen === 'long' ? [[0.0, 0.12, 0.11, -0.04], [0.22, 0.128, 0.128, -0.01], [0.315, 0.07, 0.08, -0.01]]
      : [[0.13, 0.112, 0.105, -0.035], [0.23, 0.128, 0.13, -0.008], [0.31, 0.07, 0.08, -0.01]], 8, hair, { bottom: false }) };
    const armLen = 0.31 * h, foreLen = 0.28 * h, A = 0.05 * b, sx = shW - 0.02;
    const upper = () => ringsData(SM ? [[-armLen, A * 0.85, A * 0.85], [-armLen * 0.45, A * 1.18, A * 1.1], [-0.02, A * 1.12, A * 1.05], [0.03, A * 0.6, A * 0.6]] : [[-armLen, A * 0.85, A * 0.85], [-armLen * 0.45, A * 1.18, A * 1.1], [0, A * 1.0, A * 0.95]], s5, bare ? skin : W, O({ urep: 1, vrep: tile(armLen), top: SM, round: SM }));
    const fore = () => ringsData([[-foreLen, A * 0.6, A * 0.55], [0, A * 0.92, A * 0.85]], s5, long ? W : skin, O({ vrep: tile(foreLen), top: false, bottom: false }));
    const hand = () => SM ? ringsData([[-0.105, 0.022, 0.02], [-0.085, 0.045, 0.04], [-0.04, 0.05, 0.045], [0, 0.036, 0.034]], 8, skin, O({ round: true })) : boxData(0.075, 0.1, 0.05, skin, [0.5, 1, 0.5]);
    for (const [side, x] of [['L', 1], ['R', -1]]) {
      P['arm' + side] = { parent: 'chest', at: [x * (sx + A * 0.4), T * 0.9, 0], mesh: upper(), tex: bare ? null : sleeveT };
      P['fore' + side] = { parent: 'arm' + side, at: [0, -armLen, 0], mesh: fore(), tex: long ? sleeveT : null };
      P['hand' + side] = { parent: 'fore' + side, at: [0, -foreLen, 0], mesh: hand() };
      const L1 = 0.46 * h, L2 = 0.44 * h, Lw = 0.075 * Math.max(1, b * 0.95);
      const shorts = SM && def.shorts;
      P['leg' + side] = { parent: 'hips', at: [x * 0.095, -0.05, 0], tex: thighT, mesh: ringsData([[-L1, Lw * 0.75, Lw * 0.75], [0, Lw * 1.12, Lw * 1.05]], s5, W, O({ vrep: tile(L1), top: false })) };
      P['shin' + side] = { parent: 'leg' + side, at: [0, -L1, 0], tex: shorts ? null : shinT, mesh: ringsData([[-L2, Lw * 0.6, Lw * 0.6], [-L2 * 0.6, Lw * 0.88, Lw * 0.9], [0, Lw * 0.78, Lw * 0.78]], s5, shorts ? skin : W, O({ vrep: tile(L2), top: false, bottom: false })) };
      P['foot' + side] = SM ? { parent: 'shin' + side, at: [0, -L2, 0.03], tex: cloth('shoe', def.shoes || '#e8e8e8'), mesh: ringsData([[-0.085, 0.058, 0.13, 0.04], [-0.05, 0.066, 0.145, 0.04], [-0.01, 0.058, 0.1, 0.012], [0.02, 0.04, 0.05, -0.01]], 10, W, O({ round: true })) }
        : { parent: 'shin' + side, at: [0, -L2, 0.03], mesh: boxData(0.11, 0.08, 0.26, def.shoes || '#e8e8e8', [0.5, 1, 0.38]) };
    }
    if (def.hat === 'patrol') {
      P.cap = { parent: 'head', at: [0, 0, 0], tex: cloth('camo', '#b5a47e'), mesh: ringsData([[0.2, 0.13, 0.135, -0.005], [0.34, 0.12, 0.125, -0.005]], 8, W, { urep: 2, bottom: false }) };
      P.brim = { parent: 'head', at: [0, 0.205, 0.12], mesh: boxData(0.2, 0.025, 0.09, '#8c7d5c', [0.5, 0, 0]) };
    } else if (def.cap) {
      P.cap = { parent: 'head', at: [0, 0, 0], mesh: ringsData(SM ? [[0.185, 0.142, 0.14, -0.012], [0.25, 0.136, 0.136, -0.012], [0.3, 0.1, 0.104, -0.012], [0.325, 0.04, 0.044, -0.012]] : [[0.19, 0.128, 0.134, -0.004], [0.27, 0.124, 0.128, -0.006], [0.325, 0.085, 0.09, -0.008]], s8, def.cap, O({ bottom: false, round: SM })) };
      if (def.capFront) P.capFront = { ink: false, parent: 'head', at: [0, 0.2, 0.118], rot: [-12, 0, 0], mesh: boxData(0.19, 0.1, 0.012, def.capFront, [0.5, 0, 0.5]) };
      P.brim = { parent: 'head', at: [0, 0.195, SM ? 0.12 : 0.11], rot: [8, 0, 0], mesh: boxData(0.21, 0.022, SM ? 0.13 : 0.12, def.brim || def.cap, [0.5, 0.5, 0]) };
    }
    if (def.hat === 'sun' || def.hat === 'fedora') { const hc = def.hatColor || '#e8d090', fd = def.hat === 'fedora';
      P.cap = { parent: 'head', at: [0, 0, 0], mesh: ringsData([[0.2, 0.14, 0.14, -0.01], [0.3, fd ? 0.128 : 0.12, fd ? 0.128 : 0.12, -0.01], [0.335, 0.06, 0.06, -0.01]], s8, hc, O({ bottom: false, round: SM })) };
      P.brim = { parent: 'head', at: [0, 0.2, -0.01], mesh: cylData(fd ? 0.2 : 0.26, 0.02, hc, 14, 0.5) };
      P.band = { ink: false, parent: 'head', at: [0, 0.215, -0.01], mesh: cylData(0.144, 0.035, def.hatBand || '#c8303c', 14, 0.5) }; }
    if (def.glasses && !SM) P.glasses = { ink: false, parent: 'head', at: [0, 0.145, 0.125], mesh: boxData(0.2, 0.035, 0.01, '#111111', [0.5, 0, 0]) };
    if (def.chain && !pk) P.chain = { ink: false, parent: 'chest', at: [0, T * 0.82, dz * 1.08], mesh: boxData(0.12, 0.02, 0.01, def.chain, [0.5, 0.5, 0]) };
    if (def.tab) P.tab = { ink: false, parent: 'armL', at: [A * 0.9, -0.04, 0], mesh: boxData(0.012, 0.03, 0.09, def.tab, [0, 1, 0.5]) };       // a shoulder tab
    if (def.nametape) P.name = { ink: false, parent: 'chest', at: [-chestW * 0.45, T * 0.72, dz * 1.1], mesh: boxData(0.1, 0.025, 0.01, def.nametape, [0.5, 0.5, 0]) };
    if (def.logo && !pk) P.logo = { ink: false, parent: 'chest', at: [0, T * 0.55, dz * 1.08], mesh: boxData(0.16, 0.07, 0.01, def.logo, [0.5, 0.5, 0]) };
    if (def.book) P.book = { parent: 'handR', at: [0, -0.08, 0.04], mesh: boxData(0.16, 0.2, 0.04, def.book, [0.5, 0.5, 0.5]) };
    if (def.beret) P.beret = { parent: 'head', at: [0.015, 0, 0], rot: [0, 0, -7], mesh: ringsData([[0.255, 0.128, 0.132, -0.008], [0.3, 0.135, 0.138, -0.008], [0.33, 0.1, 0.105, -0.008]], 8, def.beret, { bottom: false }) };
    if (def.barbell) {   // a loaded bar in his hands (bench, press); plates in the given colour
      const pc = def.barbell === true ? '#c8202f' : def.barbell;
      P.bar = { gear: true, ink: false, parent: 'handR', at: [sx + A * 0.4, -0.06, 0], mesh: boxData(1.9, 0.035, 0.035, '#bfc3c9', [0.5, 0.5, 0.5]) };
      P.plateL = { gear: true, parent: 'bar', at: [0.72, 0, 0], rot: [0, 0, 90], mesh: cylData(0.22, 0.09, pc, 10, 0.5) };
      P.plateR = { gear: true, parent: 'bar', at: [-0.72, 0, 0], rot: [0, 0, 90], mesh: cylData(0.22, 0.09, pc, 10, 0.5) };
    }
    if (def.plate) P.held = { gear: true, parent: 'handR', at: [sx * 0.9, -0.05, 0.12], rot: [0, 0, 90], mesh: cylData(0.22, 0.05, def.plate, 10, 0.5) };
    if (def.rod) P.rod = { gear: true, ink: false, parent: 'handR', at: [0, -0.06, 0], rot: [-35, 0, 0], mesh: boxData(0.025, 0.025, 2.2, def.rod, [0.5, 0.5, 0.05]) };   // a fishing rod, pointing out
    if (def.can) P.can = { gear: true, parent: 'handR', at: [0, -0.07, 0.03], mesh: cylData(0.035, 0.12, def.can, 8, 0.5) };
    if (def.bib) {        // fishing bib overalls: a front panel over the shirt and two straps
      P.bib = { gear: true, parent: 'chest', at: [0, T * 0.05, dz * 1.02], mesh: boxData(chestW * 1.5, T * 0.5, 0.02, def.bib, [0.5, 0, 0.5]) };
      for (const [k, x] of [['strapL', 1], ['strapR', -1]]) P[k] = { gear: true, parent: 'chest', at: [x * chestW * 0.55, T * 0.5, dz * 1.04], mesh: boxData(0.035, T * 0.48, 0.015, '#15161a', [0.5, 0, 0.5]) };
    }
    if (def.towel) P.towel = { gear: true, parent: 'handR', at: [0, -0.08, 0.02], mesh: boxData(0.14, 0.03, 0.22, def.towel, [0.5, 0.5, 0.5]) };
    if (def.dumbbells) for (const hd of ['handL', 'handR']) P['db' + hd] = { gear: true, parent: hd, at: [0, -0.07, 0.02], mesh: boxData(0.08, 0.08, 0.3, '#2a2c31', [0.5, 0.5, 0.5]) };
    const exprs = ['neutral', 'happy', 'shock', 'angry', 'sad', 'smug'];
    const faces = {};
    const fc = { skin, hair, eyes: def.eyes, beard: def.beard, fem, bald: def.bald, fringe: def.fringe, glasses: def.glasses, blush: def.blush };
    const FT = SM ? pocketFace : faceTex;
    exprs.forEach(e => { faces[e] = [texFrom(FT(fc, e, false)), texFrom(FT(fc, e, true))]; });
    Object.values(P).forEach(p => p.buf = upload(p.mesh));
    return { def, parts: P, faces, tris: Object.values(P).reduce((n, p) => n + (p.gear ? 0 : p.buf.count / 3), 0) };
  }

  // ---------- poses and actions ----------
  // A pose is joint -> [x, y, z] degrees. Actions are functions of local time.
  const R = (x, y, z) => [x || 0, y || 0, z || 0];
  const base = () => ({ hips: R(), chest: R(), neck: R(), head: R(), armL: R(0, 0, 8), armR: R(0, 0, -8), foreL: R(-8), foreR: R(-8),
    legL: R(), legR: R(), shinL: R(), shinR: R(), footL: R(), footR: R(), handL: R(), handR: R(), hair: R(), cap: R(), glasses: R(), chain: R(), logo: R(), earL: R(), earR: R(), brim: R(), tab: R(), name: R(), book: R() });
  const ACT = {
    idle(t, p) { const s = Math.sin(t * 2.2); p.chest[0] = s * 1.2; p.armL[2] = 8 + s; p.armR[2] = -8 - s; p.head[0] = s * 1.5; },
    talk(t, p) { ACT.idle(t, p); p.head[1] = Math.sin(t * 3.1) * 7; p.head[0] = Math.sin(t * 5) * 3; p.armR[0] = -20 + Math.sin(t * 4) * 10; p.foreR[0] = -55 + Math.sin(t * 6) * 15; },
    walk(t, p) { const s = Math.sin(t * 7.5), c = Math.cos(t * 7.5);
      p.legL[0] = s * 28; p.legR[0] = -s * 28; p.shinL[0] = Math.max(0, -c) * 35; p.shinR[0] = Math.max(0, c) * 35;
      p.armL[0] = -s * 25; p.armR[0] = s * 25; p.foreL[0] = -20; p.foreR[0] = -20; p.chest[1] = s * 4; p.bob = Math.abs(c) * 0.035; },
    run(t, p) { const s = Math.sin(t * 12), c = Math.cos(t * 12);
      p.legL[0] = s * 45; p.legR[0] = -s * 45; p.shinL[0] = 20 + Math.max(0, -c) * 60; p.shinR[0] = 20 + Math.max(0, c) * 60;
      p.armL[0] = -s * 50; p.armR[0] = s * 50; p.foreL[0] = -85; p.foreR[0] = -85; p.chest[0] = 10; p.bob = Math.abs(c) * 0.07; },
    point(t, p) { ACT.idle(t, p); const k = ease(t / 0.25); p.armR[0] = -85 * k; p.armR[2] = -8; p.foreR[0] = -5; p.head[0] = -3; },
    cheer(t, p) { const s = Math.sin(t * 9); p.armL[2] = 160; p.armR[2] = -160; p.foreL[2] = 10 + s * 10; p.foreR[2] = -10 - s * 10; p.bob = Math.abs(s) * 0.08; p.head[0] = -10; },
    shock(t, p) { const k = ease(t / 0.2); p.armL[0] = -140 * k; p.armR[0] = -140 * k; p.foreL[0] = -50 * k; p.foreR[0] = -50 * k; p.armL[2] = 25 * k; p.armR[2] = -25 * k; p.chest[0] = -8 * k; p.head[0] = -8 * k; },
    shrug(t, p) { ACT.idle(t, p); const k = ease(t / 0.3); p.armL[2] = 30 * k; p.armR[2] = -30 * k; p.foreL[0] = -70 * k; p.foreR[0] = -70 * k; p.foreL[1] = 40 * k; p.foreR[1] = -40 * k; p.head[2] = 10 * k; },
    facepalm(t, p) { const k = ease(t / 0.3); p.armR[0] = -100 * k; p.armR[2] = 25 * k; p.foreR[0] = -115 * k; p.head[0] = 18 * k; p.chest[0] = 8 * k; },
    crossed(t, p) { ACT.idle(t, p); p.armL[0] = -40; p.armR[0] = -40; p.armL[2] = 10; p.armR[2] = -10; p.foreL[0] = -100; p.foreR[0] = -100; p.foreL[1] = -60; p.foreR[1] = 60; },
    flex(t, p) { const k = ease(t / 0.3); p.armL[2] = 95 * k; p.armR[2] = -95 * k; p.foreL[2] = 100 * k; p.foreR[2] = -100 * k; p.chest[0] = -4 * k; p.head[1] = 15 * k; },
    sit(t, p) { ACT.idle(t, p); p.legL[0] = -90; p.legR[0] = -90; p.shinL[0] = 90; p.shinR[0] = 90; p.drop = 0.47; },
    drive(t, p) { ACT.sit(t, p); p.armL[0] = -60; p.armR[0] = -60; p.foreL[0] = -30; p.foreR[0] = -30; p.armL[2] = -5; p.armR[2] = 5; p.chest[1] = Math.sin(t * 1.3) * 3; },
    handout(t, p) { ACT.idle(t, p); const k = ease(t / 0.3); p.armR[0] = -70 * k; p.foreR[0] = -15 * k; p.foreR[1] = -80 * k; },
    wave(t, p) { ACT.idle(t, p); p.armR[2] = -150; p.foreR[2] = -20 + Math.sin(t * 12) * 25; },
    phone(t, p) { ACT.idle(t, p); p.armR[0] = -30; p.armR[2] = -20; p.foreR[0] = -140; p.foreR[1] = 30; p.head[2] = -6; },
    sleep(t, p) { p.lie = 1; },
    bench(t, p) {             // lying on a bench: 1.1 s down, a pause on the chest, 0.7 s press, a beat at lockout
      const c = t % 2.2, k = c < 1.1 ? 1 - ease(c / 1.1) : c < 1.3 ? 0 : c < 2.0 ? ease((c - 1.3) / 0.7) : 1;   // 1 locked out, 0 on the chest
      p.lie = 1; p.drop = -0.40;
      p.armL[0] = p.armR[0] = -90 + 62 * (1 - k); p.armL[2] = 58 * (1 - k) + 6; p.armR[2] = -58 * (1 - k) - 6;    // upper arms flare down and out
      p.foreL[0] = p.foreR[0] = -72 * (1 - k); p.foreL[2] = -30 * (1 - k); p.foreR[2] = 30 * (1 - k);              // forearms stay under the bar
      p.legL[0] = p.legR[0] = 8; p.legL[2] = 16; p.legR[2] = -16; p.shinL[0] = p.shinR[0] = 95; p.footL[0] = p.footR[0] = -95;   // feet planted
      p.chest[0] = -6; p.head[0] = -8; },
    curl(t, p) { ACT.idle(t, p); const k = (1 - Math.cos(t * 4)) / 2, j = (1 - Math.cos(t * 4 + Math.PI)) / 2; p.foreL[0] = -10 - 120 * k; p.foreR[0] = -10 - 120 * j; },
    press(t, p) { const k = (1 - Math.cos(t * 3)) / 2; p.armL[2] = 80 + 80 * k; p.armR[2] = -80 - 80 * k; p.foreL[2] = 90 * (1 - k); p.foreR[2] = -90 * (1 - k); },
    march(t, p) { const s = Math.sin(t * 7.5), c = Math.cos(t * 7.5);
      p.legL[0] = s * 30; p.legR[0] = -s * 30; p.shinL[0] = Math.max(0, -c) * 20; p.shinR[0] = Math.max(0, c) * 20;
      p.armL[0] = -s * 35; p.armR[0] = s * 35; p.foreL[0] = -5; p.foreR[0] = -5; p.bob = Math.abs(c) * 0.03; },
    clap(t, p) { ACT.idle(t, p); const s = (1 + Math.sin(t * 14)) / 2; p.armL[0] = p.armR[0] = -55; p.foreL[0] = p.foreR[0] = -50; p.armL[2] = -10 + 22 * s; p.armR[2] = 10 - 22 * s; p.head[0] = -6; },
    write(t, p) { ACT.sit(t, p); p.armR[0] = -55; p.foreR[0] = -40 + Math.sin(t * 9) * 6; p.armL[0] = -45; p.foreL[0] = -45; p.head[0] = 22; },
    jumpcheer(t, p) { ACT.cheer(t, p); p.bob = Math.abs(Math.sin(t * 6)) * 0.25; },
    salute(t, p) { ACT.idle(t, p); const k = ease(t / 0.25); p.armR[0] = -20 * k; p.armR[2] = -95 * k; p.foreR[2] = -125 * k; p.foreR[1] = -20 * k; p.head[0] = -3; },
    raisehand(t, p) { ACT.sit(t, p); const k = ease(t / 0.3); p.armR[2] = -165 * k; p.foreR[2] = -8 * k; p.head[0] = -8; p.chest[2] = -4 * k; },
    desksleep(t, p) { ACT.sit(t, p); p.chest[0] = 38; p.head[0] = 32 + Math.sin(t * 1.4) * 2; p.armL[0] = p.armR[0] = -62; p.foreL[0] = p.foreR[0] = -75;
      p.foreL[1] = -55; p.foreR[1] = 55; },
    lookout(t, p) { ACT.sit(t, p); p.chest[1] = -18; p.head[1] = -55; p.head[0] = -4; p.armL[0] = -50; p.foreL[0] = -60; p.armR[0] = -40; p.foreR[0] = -95; },
    whisper(t, p) { ACT.sit(t, p); p.chest[2] = 9; p.chest[1] = 14; p.head[2] = 14; p.head[1] = 20 + Math.sin(t * 7) * 3; p.armR[0] = -45; p.foreR[0] = -125; p.foreR[1] = 30; },
    covermouth(t, p) { ACT.sit(t, p); const s = Math.sin(t * 15); p.chest[0] = 10 + s * 4; p.head[0] = 10 + s * 4; p.armR[0] = -55; p.foreR[0] = -135; p.foreR[1] = 25; p.armL[0] = -40; p.foreL[0] = -70; },
    slapdesk(t, p) { ACT.sit(t, p); const s = Math.abs(Math.sin(t * 9)); p.chest[0] = -6 + s * 10; p.head[0] = -18 + s * 8; p.armR[0] = -75 + 35 * s; p.foreR[0] = -20; p.armL[0] = -40; p.foreL[0] = -60; },
    laughback(t, p) { ACT.sit(t, p); const s = Math.sin(t * 16); p.chest[0] = -22 + s * 4; p.head[0] = -24 + s * 6; p.armL[0] = -30; p.armR[0] = -30; p.foreL[0] = -80; p.foreR[0] = -80; },
    spot(t, p) { ACT.idle(t, p); p.chest[0] = 24; p.head[0] = 18; p.armL[0] = p.armR[0] = -70; p.foreL[0] = p.foreR[0] = -35; p.armL[2] = -6; p.armR[2] = 6;
      p.legL[0] = p.legR[0] = -12; p.shinL[0] = p.shinR[0] = 18; p.drop = 0.04; },
    carry(t, p) { ACT.walk(t, p); p.armL[0] = p.armR[0] = -38; p.foreL[0] = p.foreR[0] = -62; p.armL[2] = -12; p.armR[2] = 12; p.chest[0] = 6; },
    wipe(t, p) { ACT.idle(t, p); p.chest[0] = 42; p.head[0] = 10; p.armR[0] = -75; p.foreR[0] = -10; p.armR[2] = -10 + Math.sin(t * 8) * 22; p.legL[0] = p.legR[0] = -20; p.shinL[0] = p.shinR[0] = 30; p.drop = 0.1; },
    holdrod(t, p) { ACT.idle(t, p); const s = Math.sin(t * 1.3) * 3; p.armR[0] = -38 + s; p.foreR[0] = -48; p.armL[0] = -44 + s; p.foreL[0] = -40; p.armL[2] = -14; },
    drink(t, p) { ACT.sit(t, p); const k = (1 - Math.cos(t * 1.8)) / 2; p.armR[0] = -40 - 30 * k; p.foreR[0] = -60 - 60 * k; p.foreR[1] = 30; p.head[0] = -18 * k; },
    lever(t, p) { ACT.idle(t, p); const k = Math.max(0, Math.sin(t * 4)); p.armR[0] = -95 + 55 * k; p.foreR[0] = -10; p.chest[0] = 8 * k; p.head[0] = 6; },
    slump(t, p) { ACT.sit(t, p); p.chest[0] = 16; p.head[0] = 12 + Math.sin(t * 1.1) * 3; p.armL[0] = p.armR[0] = -10; p.foreL[0] = p.foreR[0] = -20; p.armL[2] = 18; p.armR[2] = -18; },
    deal(t, p) { ACT.idle(t, p); const k = (1 + Math.sin(t * 5)) / 2; p.chest[0] = 12; p.armR[0] = -70 + 20 * k; p.foreR[0] = -20; p.foreR[1] = -40 * k; },
    laugh(t, p) { ACT.idle(t, p); const s = Math.sin(t * 16); p.chest[0] = -8 + s * 4; p.head[0] = -14 + s * 6; p.armL[0] = -25; p.armR[0] = -25; p.foreL[0] = -60; p.foreR[0] = -60; },
  };

  function charTransforms(ch, track, t) {
    // position: keyframes [{t, at:[x,y,z], face:deg}] eased between
    const keys = track.path || [{ t: 0, at: track.at || [0, 0, 0], face: track.face || 0 }];
    let at = keys[0].at, face = keys[0].face || 0;
    for (let i = 0; i < keys.length; i++) {
      if (t >= keys[i].t) { at = keys[i].at; face = keys[i].face != null ? keys[i].face : face; }
      if (i + 1 < keys.length && t >= keys[i].t && t < keys[i + 1].t) {
        const k = (t - keys[i].t) / (keys[i + 1].t - keys[i].t), e = keys[i + 1].linear ? k : ease(k);
        at = lerp3(keys[i].at, keys[i + 1].at, e);
        const f0 = keys[i].face || 0, f1 = keys[i + 1].face != null ? keys[i + 1].face : f0;
        face = lerp(f0, f1, Math.min(1, k * 3));
      }
    }
    let act = 'idle', t0 = 0, expr = track.expr || 'neutral';
    (track.acts || []).forEach(a => { if (t >= a.t) { act = a.do; t0 = a.t; if (a.expr) expr = a.expr; } });
    const p = base(); (ACT[act] || ACT.idle)(t - t0, p);
    const mine = (S.lines || []).filter(l => l.who === track.id);
    const cur = mine.find(l => t >= l.t && t < l.t + (l.dur || 2) - 0.15);
    const talking = !!cur;
    if (cur && (act === 'idle' || act === 'talk') && !(track.acts || []).some(a => a.t >= cur.t - 0.05 && a.t <= t)) {
      const GEST = ['talk', 'point', 'shrug', 'handout', 'crossed', 'talk', 'facepalm'];
      const g = cur.pose || GEST[mine.indexOf(cur) % GEST.length];
      (ACT[g] || ACT.talk)(t - cur.t, p);
      if (g !== 'talk') { p.head[1] += Math.sin(t * 3.1) * 5; }
    }
    const mouth = talking && Math.floor(t * 9) % 2 === 0;
    const chibi = S.chibi || 0, body = chibi ? (S.chibiBody || 0.82) : 1;
    let root = M.mul(M.t(at[0], at[1] + ((p.bob || 0) - (p.drop || 0)) * body, at[2]), M.mul(M.ry(face * D2R), M.s(body)));
    if (p.lie) root = M.mul(root, M.mul(M.t(0, 0.15, 0), M.rx(-90 * D2R)));
    const W = {};
    const order = Object.keys(ch.parts);
    const world = (name) => {
      if (W[name]) return W[name];
      const part = ch.parts[name];
      const parentM = part.parent ? world(part.parent) : root;
      W[name] = M.mul(parentM, M.mul(M.t(...part.at), M.rot(p[name] || part.rot || [0, 0, 0])));
      if (name === 'head' && chibi) W[name] = M.mul(W[name], M.s(chibi));
      return W[name];
    };
    order.forEach(world);
    return { W, floor: at[1], face: ch.faces[expr] ? ch.faces[expr][mouth ? 1 : 0] : ch.faces.neutral[0] };
  }

  // ---------- the set ----------
  const props = (S.props || []).map(pr => {
    const piv = pr.pivot || [0.5, 0, 0.5];
    let mesh;
    if (pr.shape === 'ball') { const [rx, hh, rz] = pr.size, n = 7, rings = []; for (let i = 0; i <= n; i++) { const a = -Math.PI / 2 + Math.PI * i / n, c = Math.max(0.04, Math.cos(a)); rings.push([hh / 2 + Math.sin(a) * hh / 2, rx * c, (rz || rx) * c]); }
      mesh = ringsData(rings, pr.seg || 10, pr.tex ? '#ffffff' : pr.color, { smooth: true, round: true, urep: (pr.repeat || [2, 1])[0], vrep: (pr.repeat || [2, 1])[1] }); }
    else if (pr.shape === 'cone') mesh = ringsData([[0, pr.size[0], pr.size[0]], [pr.size[1] * 0.5, pr.size[0] * 0.55, pr.size[0] * 0.55], [pr.size[1], pr.size[0] * 0.04, pr.size[0] * 0.04]], pr.seg || 10, pr.tex ? '#ffffff' : pr.color, { smooth: true, urep: (pr.repeat || [2, 1])[0], vrep: (pr.repeat || [2, 1])[1] });
    else if (pr.shape === 'cyl') mesh = cylData(pr.size[0], pr.size[1], pr.color, pr.seg, 0);
    else mesh = boxData(pr.size[0], pr.size[1], pr.size[2], pr.tex && POCKET && !pr.tint ? '#ffffff' : pr.color, piv, pr.tex ? (pr.texFront ? { front: true } : { repeat: pr.repeat || [1, 1] }) : null);
    return { pr, buf: upload(mesh), tex: pr.tex ? texFrom(patternTex(pr.tex)) : WHITE };
  });
  const chars = (S.cast || []).map(c => ({ track: c, rig: makeChar(c) }));
  const BLOB = upload(cylData(0.3, 0.004, '#000000', 14, 0));
  window.PS2_TRIS = chars.map(c => [c.track.id, c.rig.tris]);

  // ---------- framebuffer at the console's resolution ----------
  const fb = gl.createFramebuffer(), fbTex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, fbTex);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, RW, RH, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  const rb = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, rb);
  gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_STENCIL, RW, RH);   // 24-bit depth: ground and paths 2 cm apart don't flicker
  gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, fbTex, 0);
  gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_STENCIL_ATTACHMENT, gl.RENDERBUFFER, rb);
  const quad = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, quad);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, -1, 1, 1, -1, 1, 1]), gl.STATIC_DRAW);

  const OUT = S.outline == null ? 0.012 : S.outline;
  function draw(buf, model, vp, tex, outline) {
    gl.uniformMatrix4fv(U.model, false, model); gl.uniformMatrix4fv(U.mvp, false, M.mul(vp, model));
    gl.bindTexture(gl.TEXTURE_2D, tex || WHITE); gl.uniform1f(U.useTex, tex ? 1 : 0);
    [['p', 3], ['n', 3], ['c', 3], ['uv', 2]].forEach(([k, n]) => { gl.bindBuffer(gl.ARRAY_BUFFER, buf[k]); gl.enableVertexAttribArray(A[k]); gl.vertexAttribPointer(A[k], n, gl.FLOAT, false, 0, 0); });
    gl.drawArrays(gl.TRIANGLES, 0, buf.count);
    if (OUT > 0 && outline !== false) {           // ink outline: the back faces pushed out, drawn flat
      gl.cullFace(gl.FRONT); gl.uniform1f(U.push, OUT); gl.uniform1f(U.inkOn, 1);
      gl.drawArrays(gl.TRIANGLES, 0, buf.count);
      gl.cullFace(gl.BACK); gl.uniform1f(U.push, 0); gl.uniform1f(U.inkOn, 0);
    }
  }

  function shotAt(t) {
    const shots = S.shots; let s = shots[0];
    for (const x of shots) if (t >= x.t) s = x;
    const i = shots.indexOf(s), end = i + 1 < shots.length ? shots[i + 1].t : S.duration;
    const k = s.ease === false ? (t - s.t) / (end - s.t) : ease((t - s.t) / (end - s.t));
    const eye = lerp3(s.from, s.to || s.from, k), look = lerp3(s.look, s.look2 || s.look, k);
    let fov = lerp(s.fov || 45, s.fov2 || s.fov || 45, k);
    // glide: instead of a hard cut, the camera travels from where the last shot ended (slow in, slow out)
    if (s.glide && i > 0) {
      const g = typeof s.glide === 'number' ? s.glide : 0.77, kk = (t - s.t) / g;
      if (kk < 1) { const p = shots[i - 1], e = ease(kk);
        eye.splice(0, 3, ...lerp3(p.to || p.from, eye, e)); look.splice(0, 3, ...lerp3(p.look2 || p.look, look, e));
        fov = lerp(p.fov2 || p.fov || 45, fov, e); }
    }
    if (s.shake) { eye[0] += Math.sin(t * 37) * s.shake; eye[1] += Math.cos(t * 29) * s.shake; }
    return { shot: s, fov,  eye, look, flash: Math.max(0, 1 - (t - s.t) / 0.12) * (s.flash && !s.glide ? 1 : 0) };
  }

  function render(t) {
    const cam = shotAt(t);
    const sh = cam.shot || {}, L = Object.assign({}, S.light || {}, sh.light || {});   // a shot can change the light
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.viewport(0, 0, RW, RH);
    const sky = hex(sh.sky || S.sky || '#1a1d2b'); gl.clearColor(sky[0], sky[1], sky[2], 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    const skyTop = sh.skyTop || (sh.sky ? null : S.skyTop);
    if (skyTop) {             // the gradient sky, drawn behind everything (dithered and 15-bit like the rest)
      gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE); gl.useProgram(GP);
      gl.uniform3fv(gl.getUniformLocation(GP, 'top'), hex(skyTop)); gl.uniform3fv(gl.getUniformLocation(GP, 'hor'), sky);
      gl.uniform1f(gl.getUniformLocation(GP, 'q'), POCKET ? 255 : 32);
      gl.uniform1f(gl.getUniformLocation(GP, 'lift'), sh.skyLift != null ? sh.skyLift : (S.skyLift != null ? S.skyLift : 0.25));
      const gp = gl.getAttribLocation(GP, 'p'); gl.bindBuffer(gl.ARRAY_BUFFER, quad); gl.enableVertexAttribArray(gp); gl.vertexAttribPointer(gp, 2, gl.FLOAT, false, 0, 0);
      gl.drawArrays(gl.TRIANGLES, 0, 6); gl.disableVertexAttribArray(gp);
    }
    gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE); gl.useProgram(P);
    gl.uniform3fv(U.L, L.dir || [0.4, 1, 0.6]); gl.uniform3fv(U.Lc, hex(L.color || '#fff4e0')); gl.uniform3fv(U.amb, hex(L.ambient || '#5a5f78'));
    gl.uniform3fv(U.rimC, hex(L.rim || '#000000'));
    gl.uniform3fv(U.eye, cam.eye); gl.uniform3fv(U.ink, hex(S.ink || '#14101e')); gl.uniform3fv(U.lift, hex(S.shadowLift || '#0c0818'));
    gl.uniform1f(U.push, 0); gl.uniform1f(U.inkOn, 0); gl.uniform1f(U.cel, POCKET ? 1 : 0); gl.uniform1f(U.alpha, 1);
    const wob = S.wobble == null ? 1 : S.wobble; gl.uniform2f(U.snapRes, wob > 0 ? RW / 2 / wob : 0, wob > 0 ? RH / 2 / wob : 0); gl.uniform3fv(U.fogC, sky); gl.uniform2fv(U.fog, sh.fog || S.fog || [12, 40]); gl.uniform1i(U.tex, 0);   // wobble 1: corners snap to the console's pixel grid
    const vp = M.mul(M.persp(cam.fov, RW / RH, 0.12, 120), M.look(cam.eye, cam.look, [0, 1, 0]));
    gl.uniform1f(U.emit, 0);
    props.forEach(({ pr, buf, tex }) => {
      if (pr.show && (t < pr.show[0] || t >= pr.show[1])) return;
      let at = pr.at, rot = pr.rot || [0, 0, 0];
      if (pr.path) { for (let i = 0; i + 1 < pr.path.length; i++) if (t >= pr.path[i].t && t < pr.path[i + 1].t) { at = lerp3(pr.path[i].at, pr.path[i + 1].at, ease((t - pr.path[i].t) / (pr.path[i + 1].t - pr.path[i].t))); } if (t >= pr.path[pr.path.length - 1].t) at = pr.path[pr.path.length - 1].at; }
      if (pr.spin) rot = [rot[0], rot[1] + t * pr.spin, rot[2]];
      gl.uniform1f(U.emit, pr.glow || 0);
      draw(buf, M.mul(M.t(...at), M.rot(rot)), vp, pr.tex ? tex : null, pr.outline != null ? pr.outline : Math.max(...(pr.size || [1])) < 3);
    });
    gl.uniform1f(U.emit, 0);
    const live = chars.filter(({ track }) => !(track.show && (t < track.show[0] || t >= track.show[1]))).map(c => Object.assign({ pose: charTransforms(c.rig, c.track, t) }, c));
    if (POCKET && S.shadows !== false) {         // a soft round shadow under each person, as the handheld games drew them
      gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false); gl.uniform1f(U.alpha, 0.3); gl.uniform1f(U.inkOn, 1);
      live.forEach(({ pose }) => { const m = pose.W.hips; draw(BLOB, M.t(m[12], (pose.floor || 0) + 0.025, m[14]), vp, null, false); });
      gl.uniform1f(U.inkOn, 0); gl.uniform1f(U.alpha, 1); gl.depthMask(true); gl.disable(gl.BLEND);
    }
    live.forEach(({ track, rig, pose }) => {
      const { W, face } = pose;
      Object.entries(rig.parts).forEach(([name, part]) => draw(part.buf, W[name], vp, part.face ? face : (part.tex || null), part.ink));
    });
    // up-scale with nearest filtering, scanlines and a vignette
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, cv.width, cv.height);
    gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE); gl.useProgram(PP);
    gl.bindTexture(gl.TEXTURE_2D, fbTex);
    gl.uniform2f(gl.getUniformLocation(PP, 'out_'), cv.width, cv.height);
    gl.uniform1f(gl.getUniformLocation(PP, 'scan'), S.scanlines == null ? 0.14 : S.scanlines);
    gl.uniform1f(gl.getUniformLocation(PP, 'flash'), cam.flash);
    gl.uniform1f(gl.getUniformLocation(PP, 'vig'), S.vignette == null ? 0.55 : S.vignette);
    const pl = gl.getAttribLocation(PP, 'p'); gl.bindBuffer(gl.ARRAY_BUFFER, quad); gl.enableVertexAttribArray(pl); gl.vertexAttribPointer(pl, 2, gl.FLOAT, false, 0, 0);
    gl.drawArrays(gl.TRIANGLES, 0, 6);
    overlays(t);
  }

  // ---------- text: headline, subtitles with the speaker's name, big pop words ----------
  function overlays(t) {
    const word = document.getElementById('word'), sub = document.getElementById('sub'), who = document.getElementById('who'), txt = document.getElementById('txt');
    const line = (S.lines || []).find(l => t >= l.t && t < l.t + (l.dur || 2));
    if (line) {
      sub.style.opacity = 1;
      const name = line.who ? ((S.cast || []).find(c => c.id === line.who) || {}).name || '' : '';
      who.textContent = name; who.style.display = name ? 'inline-block' : 'none';
      const n = Math.floor((t - line.t) * (line.typeRate || S.typeRate || 38));   // typed on, like a game text box
      txt.textContent = line.text.slice(0, n);
      if (S.captions === 'words') {     // big white words, one at a time, in the middle of the picture
        sub.style.opacity = 0;
        const words = line.text.split(/\s+/); let c = 0, i = 0;
        while (i < words.length - 1 && c + words[i].length < n) { c += words[i].length + 1; i++; }
        word.textContent = words[i]; word.style.opacity = 1;
      }
    } else sub.style.opacity = 0;
    if (!line || S.captions !== 'words') word.style.opacity = 0;
    const pop = document.getElementById('pop');
    const pw = (S.pops || []).find(x => t >= x.t && t < x.t + (x.dur || 1));
    if (pw) { const k = Math.min(1, (t - pw.t) / 0.08); pop.textContent = pw.text; pop.style.opacity = 1;
      pop.style.transform = 'translate(-50%,-50%) scale(' + (1.6 - 0.6 * k) + ') rotate(' + (pw.tilt || -4) + 'deg)'; pop.style.color = pw.color || '#ffe14a'; }
    else pop.style.opacity = 0;
    const place = document.getElementById('place');      // the handheld layout's location tab
    if (place) { const sh = shotAt(t).shot || {}; const nm = sh.place || S.place || ''; place.textContent = nm; place.style.opacity = nm ? 1 : 0; }
    const head = document.getElementById('head');
    head.style.opacity = (S.headlineUntil == null || t < S.headlineUntil) ? 1 : 0;
    const hook = document.getElementById('hook');
    if (hook) hook.style.opacity = S.hook && t < (S.hookUntil == null ? 4 : S.hookUntil) ? 1 : 0;
    const subs = document.getElementById('subs');
    if (subs) {
      const ch = line && S.captions === 'subs' ? subChunk(line, t) : '';
      subs.textContent = ch; subs.style.opacity = ch ? 1 : 0;
      if (ch) subs.style.color = subColor(line.who);
    }
  }
  // Subtitles the unemployed_corp way: 1 to 3 words at a time, each chunk on screen for its share of the line.
  function chunks(text) {
    const words = text.split(/\s+/).filter(Boolean), out = []; let cur = [];
    for (const w of words) { if (cur.length && (cur.length === 3 || (cur.join(' ') + ' ' + w).length > 14)) { out.push(cur.join(' ')); cur = []; }
      cur.push(w); if (/[.!?,]$/.test(w)) { out.push(cur.join(' ')); cur = []; } }
    if (cur.length) out.push(cur.join(' '));
    return out;
  }
  function subChunk(line, t) {
    const cs = chunks(line.text), total = cs.reduce((n, c) => n + c.length + 2, 0), k = (t - line.t) / (line.dur || 2);
    let acc = 0; for (const c of cs) { acc += (c.length + 2) / total; if (k < acc) return c; }
    return cs[cs.length - 1] || '';
  }
  const SUBCOL = ['#ffd23f', '#ff9a3c', '#7fe0ff', '#9cff7a'];
  function subColor(who) {
    const narr = S.narrator || 'me';
    if (!who || who === narr) return '#ffffff';
    const c = (S.cast || []).find(x => x.id === who);
    if (c && c.subColor) return c.subColor;
    const speakers = [...new Set((S.lines || []).map(l => l.who).filter(w => w && w !== narr))];
    return SUBCOL[Math.max(0, speakers.indexOf(who)) % SUBCOL.length];
  }

  window.seek = (t) => render(Math.max(0, Math.min(t, S.duration - 1e-4)));
  window.seek(0);
})();

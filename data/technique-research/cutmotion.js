// Is a cut made during movement (cut on action) or when the picture is still?
// Paste avsync.js and this file into a YouTube /shorts/ page in the browser pane, run
// avsync(maxSec), wait for __av.done, then cutmotion().
// Motion is the mean picture change between frames (48x86 thumbnail, 0-255), taken over
// the 3 frames before a cut and the 3 after it, against the video's median motion between
// cuts and against the same windows at random times (the chance level).
window.cutmotion = function () {
  const fr = __av.rows.filter(r => r[1] > 0), a = avana(), cuts = a.cutTimes;
  const idx = t => { let b = 0; for (let i = 0; i < fr.length; i++) if (Math.abs(fr[i][0] - t) < Math.abs(fr[b][0] - t)) b = i; return b; };
  const ci = cuts.map(idx), isCut = new Set(ci);
  const plain = fr.filter((r, i) => !isCut.has(i)).map(r => r[1]).sort((x, y) => x - y);
  const med = plain[Math.floor(plain.length / 2)] || 1;
  const win = (i, dir) => { const v = []; for (let k = 1; k <= 3; k++) { const j = i + dir * k; if (fr[j] && !isCut.has(j)) v.push(fr[j][1]); } return v.length ? v.reduce((x, y) => x + y, 0) / v.length : null; };
  const rows = ci.map((i, n) => { const b = win(i, -1), f = win(i, 1); return { t: cuts[n], before: b && +(b / med).toFixed(2), after: f && +(f / med).toFixed(2) }; })
    .filter(r => r.before !== null && r.after !== null);
  const mid = xs => { const s = [...xs].sort((x, y) => x - y); return s.length ? +s[Math.floor(s.length / 2)].toFixed(2) : null; };
  // chance: the same windows around frames away from any cut
  const rnd = []; for (let i = 4; i < fr.length - 4; i += 7) if (![...isCut].some(c => Math.abs(c - i) < 6)) { const b = win(i, -1), f = win(i, 1); if (b && f) rnd.push([b / med, f / med]); }
  const moving = (b, f) => b >= 1.5 && f >= 1.5, still = (b, f) => b < 0.6 && f < 0.6;
  return {
    cuts: rows.length, medianMotion: +med.toFixed(1),
    beforeMedian: mid(rows.map(r => r.before)), afterMedian: mid(rows.map(r => r.after)),
    chanceMedian: mid(rnd.map(r => (r[0] + r[1]) / 2)),
    onAction: +(rows.filter(r => moving(r.before, r.after)).length / Math.max(1, rows.length)).toFixed(2),
    onActionChance: +(rnd.filter(r => moving(r[0], r[1])).length / Math.max(1, rnd.length)).toFixed(2),
    onStill: +(rows.filter(r => still(r.before, r.after)).length / Math.max(1, rows.length)).toFixed(2),
    onStillChance: +(rnd.filter(r => still(r[0], r[1])).length / Math.max(1, rnd.length)).toFixed(2),
    intoMotion: rows.filter(r => r.after > 1.5 * r.before).length, outOfMotion: rows.filter(r => r.before > 1.5 * r.after).length,
    rows,
  };
};

// YouTube's "most replayed" graph for long videos, and where it peaks against the chapters.
// Paste into any youtube.com page in the browser pane (robots.txt is enough), then:
//   await hmget(['VIDEO_ID', ...])     fetches each watch page (same origin), four at a time, under 37 s
//   hmana({VIDEO_ID: seconds, ...})    summary per video and pooled
// The graph is 100 bins, each 1% of the video, scored 0 to 1 (1 = the most replayed bin). It counts how
// often each moment is watched, rewatches and seeks included, so it is not a retention curve: a peak
// can be people jumping to a moment as well as watching it twice. Shown only on videos with enough views.
// Peaks: bins of 0.5 or more that beat both neighbours. Near a chapter: from one bin before a
// chapter start to two after; chance is the share of bins that are near one.
window.__hm = window.__hm || {};
window.hmget = async function (ids) {
  const one = async id => {
    const t = await fetch('/watch?v=' + id).then(r => r.text());
    const i = t.indexOf('"markerType":"MARKER_TYPE_HEATMAP"');
    const hm = i < 0 ? null : [...t.slice(i, i + 20000).matchAll(
      /"startMillis":"(\d+)","durationMillis":"(\d+)","intensityScoreNormalized":([\d.e-]+)/g)].map(m => +(+m[3]).toFixed(3));
    const seen = new Set();
    const ch = [...t.matchAll(/"chapterRenderer":\{"title":\{"simpleText":"(.*?)"\},"timeRangeStartMillis":(\d+)/g)]
      .map(m => [+m[2] / 1000, m[1]]).filter(c => !seen.has(c[0]) && seen.add(c[0]));
    __hm[id] = { hm, ch };
  };
  const t0 = Date.now(), q = ids.filter(i => !__hm[i]);
  await Promise.all([0, 1, 2, 3].map(async w => {
    for (let k = w; k < q.length; k += 4) { if (Date.now() - t0 > 35000) break; try { await one(q[k]); } catch (e) { __hm[q[k]] = { err: String(e) }; } }
  }));
  return ids.map(i => [i, __hm[i] ? (__hm[i].hm ? 'graph' : 'no graph') : 'not yet', __hm[i]?.ch?.length || 0]);
};
window.hmana = function (dur) {
  const med = a => { const s = [...a].sort((p, q) => p - q); return s[s.length >> 1]; };
  const rows = [], pool = { peaks: 0, nearChapter: 0, chance: 0, afterStart: [] };
  for (const [id, D] of Object.entries(dur)) {
    const v = __hm[id]; if (!v || !v.hm) continue; const h = v.hm, n = h.length, m = med(h);
    const peaks = []; for (let i = 1; i < n - 1; i++) if (h[i] >= 0.5 && h[i] >= h[i - 1] && h[i] >= h[i + 1]) peaks.push(i);
    const row = { id, minutes: Math.round(D / 60), first: h[0], median: m, top: +(h.indexOf(Math.max(...h)) / n).toFixed(2),
      last5: +(h.slice(-5).reduce((a, b) => a + b, 0) / 5).toFixed(2), peaks: peaks.map(p => +(p / n).toFixed(2)), chapters: v.ch.length };
    if (v.ch.length > 1) {
      const starts = v.ch.slice(1).map(c => Math.floor(c[0] / D * n)), near = new Set();
      starts.forEach(b => { for (let k = b - 1; k <= b + 2; k++) near.add(k); });
      row.nearChapter = peaks.filter(p => near.has(p)).length;
      pool.peaks += peaks.length; pool.nearChapter += row.nearChapter; pool.chance += peaks.length * near.size / (n - 2);
      const after = starts.map(b => (h[b] + h[Math.min(n - 1, b + 1)]) / 2);
      row.afterStartVsMedian = +(after.reduce((a, b) => a + b, 0) / after.length / m).toFixed(2); pool.afterStart.push(row.afterStartVsMedian);
    }
    rows.push(row);
  }
  pool.chance = +pool.chance.toFixed(1); pool.afterStartMedian = med(pool.afterStart);
  return { rows, pool };
};

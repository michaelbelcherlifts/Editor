// The research kit: one script that runs several measuring tools on a video and keeps short results.
// Before the kit, every tool was pasted, started, polled and read by hand on every video, and its
// rows came back into the conversation. With the kit a round is, per video, two short calls:
//   kit.start(['avsync', 'rampfind'], 30)   starts the tools one after another, returns at once
//   kit.poll()                              'running rampfind (2 of 2)' or the short results
//   (or both at once: await kit.batch(['avsync'], 60), then await kit.wait() while it says 'running')
// and once at the end of the round:
//   kit.dump()                              every video's results as JSON, for `stylebrain research-digest`
// Results are kept in localStorage.__kit, so they survive moving from one video's page to the next.
// Long arrays are folded to {n, median, min, max}; the whole answer of the last run stays in kit.full.
// Loading: `uv run stylebrain research-kit --tools avsync,rampfind` prints one line for a YouTube page
// (it fetches this file and the tools from the repository at a fixed commit) and, with --out FILE,
// writes one file holding everything for pages that block the fetch (Instagram: keep it in
// localStorage.__kitcode and add it with a blob-URL script, as in round 73).
// kit.scout(['powerlifting meet', 'first 5k'], 'week') searches Shorts (week, month or all) for the
// growth rounds and keeps the top rows per query the same way.
(() => {
const K = window.kit = window.kit || {};
K.REPO = 'https://raw.githubusercontent.com/michaelbelcherlifts/Editor/';
K.DIR = '/data/technique-research/';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const safe = f => { try { return f(); } catch (e) { return { error: String(e) }; } };
// name -> [start(maxSec), state object's name (null: start returns the answer), answers once done]
K.tools = {
  avsync: [m => avsync(m), '__av', () => ({ sync: safe(() => avana()), motion: window.cutmotion ? safe(() => cutmotion()) : undefined })],
  avgap: [m => gapstart(m), '__gap', () => ({ gap: safe(() => gapana()), duck: safe(() => duckana()), drop: safe(() => dropana()) })],
  rampfind: [m => rfstart(m), '__rf', () => ({ ramps: safe(() => rfana()), cuts: safe(() => rfcut()) })],
  punchin: [m => pinstart(m), '__pin', () => safe(() => pinana())],
  direction: [m => dirstart(m), '__dir', () => ({ travel: safe(() => dirsum()), zoom: safe(() => dirzoom()) })],
  matchcut: [m => mcstart(m), '__mc', () => safe(() => mcana())],
  texthold: [m => thstart(m), '__th', () => safe(() => thana())],
  textmap: [m => txstart(m), '__tx', () => safe(() => txana())],
  capword: [m => cwstart(m), '__cw', () => safe(() => cwana())],
  colpop: [m => cpstart(m), '__cp', () => safe(() => cpana())],
  igcolour: [m => colstart(m), '__col', () => safe(() => colana())],
  skintone: [m => skinrun(m), null, r => r],
};
K.FILES = { cutmotion: 'cutmotion' };
// Raw rows worth keeping whole (slim folds arrays): avsync's cut times feed `stylebrain pace-shape`
K.RAW = { avsync: f => ({ cuts: f && f.sync && f.sync.cutTimes, title: document.title.replace(/ - YouTube$/, '') }) };   // tools that live in a file of another name go here
K.id = () => { const p = location.pathname.match(/\/(?:shorts|reels?|p)\/([\w-]+)/); return p ? p[1] : new URLSearchParams(location.search).get('v') || location.pathname; };
K.slim = (o, depth = 0) => {
  if (o === null || o === undefined || typeof o !== 'object') return typeof o === 'number' && !Number.isInteger(o) ? +o.toFixed(3) : o;
  if (Array.isArray(o)) {
    if (o.length <= 6 && o.every(x => typeof x !== 'object' || x === null)) return o.map(x => K.slim(x));
    const nums = o.filter(x => typeof x === 'number');
    if (nums.length === o.length && o.length) { const s = [...nums].sort((a, b) => a - b); return { n: s.length, median: +s[s.length >> 1].toFixed(3), min: +s[0].toFixed(3), max: +s[s.length - 1].toFixed(3) }; }
    return { n: o.length, first: depth < 3 ? o.slice(0, 3).map(x => K.slim(x, depth + 1)) : undefined };
  }
  const out = {}; for (const k in o) { const v = K.slim(o[k], depth + 1); if (v !== undefined) out[k] = v; } return out;
};
K.store = () => { try { return JSON.parse(localStorage.__kit || '{}'); } catch (e) { return {}; } };
K.save = s => { localStorage.__kit = JSON.stringify(s); };
K.keep = (kind, key, value) => { const s = K.store(); s[kind] = s[kind] || {}; s[kind][key] = Object.assign(s[kind][key] || {}, value); K.save(s); };
K.dump = () => JSON.stringify(K.store());
K.clear = () => { delete localStorage.__kit; return 'cleared'; };
K.inject = code => {
  const e = document.createElement('script');
  try {
    if (window.trustedTypes) e.text = trustedTypes.createPolicy('kit' + Date.now(), { createScript: x => x }).createScript(code);   // never a 'default' policy: it broke playback (round 85)
    else e.text = code;
    document.head.appendChild(e);
  } catch (err) { e.src = URL.createObjectURL(new Blob([code], { type: 'text/javascript' })); document.head.appendChild(e); }
};
K.load = async (sha, names) => {
  const got = [];
  for (const n of names) {
    const r = await fetch(K.REPO + sha + K.DIR + (K.FILES[n] || n) + '.js');
    if (!r.ok) { got.push(n + ': ' + r.status); continue; }
    K.inject(await r.text()); got.push(n);
  }
  return 'kit ready: ' + got.join(', ');
};
K.run = { done: true };
K.start = (names, maxSec, opts) => {
  if (!names || !names.length) return 'name the tools: ' + Object.keys(K.tools).join(', ');
  const bad = names.filter(n => !K.tools[n]); if (bad.length) return 'no tool named ' + bad.join(', ') + '; there are: ' + Object.keys(K.tools).join(', ');
  if (!K.run.done) return 'still ' + K.poll();
  const run = K.run = { id: K.id(), names, i: 0, done: false, out: {}, started: Date.now() };
  maxSec = maxSec || 36; K.full = {};
  (async () => {
    for (const n of names) {
      run.i = names.indexOf(n) + 1; run.now = n;
      const [start, state, ana] = K.tools[n];
      try {
        const answer = await start(maxSec);
        if (state) { const until = Date.now() + (maxSec * 1.6 + 15) * 1000; while (!window[state].done && Date.now() < until) await sleep(250); if (!window[state].done) throw new Error('did not finish in time'); }
        if (state && window[state].err) throw new Error(window[state].err);
        K.full[n] = ana(answer); run.out[n] = K.slim(K.full[n]);
      } catch (e) { run.out[n] = { error: String(e && e.message || e) }; }
      // YouTube keeps several <video> elements on a Shorts page; the first one is often an empty preload
      const v = [...document.querySelectorAll('video')].find(x => x.duration > 0) || document.querySelector('video');
      const raw = K.RAW[n] && K.full[n] ? safe(() => K.RAW[n](K.full[n])) : {};
      K.keep('videos', run.id, Object.assign({ url: location.href.split('?')[0], seconds: v && isFinite(v.duration) ? +v.duration.toFixed(1) : undefined, [n]: run.out[n] }, raw, (opts && opts.tags) || {}));
    }
    run.done = true;
  })();
  return 'started ' + names.join(', ') + ' on ' + run.id + '; call kit.poll()';
};
// One call per video: start, wait up to `waitSec` (the pane's calls time out near 45 s), return poll().
// If it says 'running', call kit.wait() again.
K.wait = async (waitSec) => { const until = Date.now() + (waitSec || 38) * 1000; while (!K.run.done && Date.now() < until) await sleep(500); return K.poll(); };
K.batch = async (names, maxSec, waitSec) => { const s = K.start(names, maxSec); if (!s.startsWith('started')) return s; return K.wait(waitSec); };
K.poll = () => K.run.done ? (K.run.out ? JSON.stringify({ id: K.run.id, ...K.run.out }) : 'nothing started') : 'running ' + K.run.now + ' (' + K.run.i + ' of ' + K.run.names.length + ')';
// Growth rounds: Shorts search by query. when: 'week', 'month' or 'all' (by relevance).
K.WHEN = { week: 'EgQIAxAJ', month: 'EgQIBBAJ', all: 'EgIQCQ==' };
K.num = s => { const m = String(s || '').replace(/,/g, '').match(/([\d.]+)\s*([KMB])?/); return m ? parseFloat(m[1]) * ({ K: 1e3, M: 1e6, B: 1e9 }[m[2]] || 1) : 0; };
K.walk = (o, key, out = []) => { if (!o || typeof o !== 'object') return out; if (Array.isArray(o)) { o.forEach(x => K.walk(x, key, out)); return out; } for (const k in o) { if (k === key) out.push(o[k]); else K.walk(o[k], key, out); } return out; };
K.search = async (query, when) => {
  const r = await fetch('/youtubei/v1/search?prettyPrint=false', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ context: ytcfg.get('INNERTUBE_CONTEXT'), query, params: K.WHEN[when || 'week'] }) }).then(r => r.json());
  const out = [];
  for (const v of K.walk(r, 'videoRenderer')) out.push({ id: v.videoId, title: (v.title?.runs || []).map(x => x.text).join(''), views: K.num(v.viewCountText?.simpleText), channel: v.ownerText?.runs?.[0]?.text, age: v.publishedTimeText?.simpleText });
  for (const v of K.walk(r, 'shortsLockupViewModel')) out.push({ id: v.onTap?.innertubeCommand?.reelWatchEndpoint?.videoId, title: v.overlayMetadata?.primaryText?.content, views: K.num(v.overlayMetadata?.secondaryText?.content) });
  return out.filter(x => x.id).sort((a, b) => b.views - a.views);
};
K.scout = (queries, when, top) => {
  if (!K.run.done) return 'still ' + K.poll();
  const run = K.run = { id: 'scout', names: queries, i: 0, done: false, out: {} };
  (async () => {
    for (const q of queries) {
      run.i = queries.indexOf(q) + 1; run.now = q;
      try { const rows = await K.search(q, when); run.out[q] = { when: when || 'week', found: rows.length, top: rows.slice(0, top || 5).map(x => ({ ...x, title: (x.title || '').slice(0, 90) })) }; }
      catch (e) { run.out[q] = { error: String(e) }; }
      K.keep('scout', q, run.out[q]); await sleep(600);
    }
    run.done = true;
  })();
  return 'searching ' + queries.length + ' queries; call kit.poll()';
};
})();
'kit ready'

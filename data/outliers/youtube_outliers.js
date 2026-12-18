// Outlier scan in the Claude desktop browser pane on any youtube.com page (signed out is fine; no API key, no cost).
// It reads each watched channel's own Shorts or Videos tab through the page's own API and prints one JSON scan
// that `stylebrain outlier-ingest FILE` reads. The outlier maths is in Python (src/stylebrain/outliers.py), not here.
//
//   paste this file, then:
//   const scan = await OF.scan(['@JeffNippard', '@RusselOrhii'], {tab: 'shorts', pages: 2});
//   OF.json(scan)              // the whole scan as text for outlier-ingest (large: about 1 KB a video)
//   OF.json(OF.pack(scan))     // small: each channel's baseline and only its videos at 3x or more
//   await OF.dates(['videoId'])  // publish date, length and description of a few videos (for a breakdown)
//   await OF.captions(['videoId'])  // on a /watch page only: each video's own captions as [[seconds, text], ...],
//                                   // for `stylebrain outlier-captions FILE` (the transcript with no download)
//
// tab: 'shorts' or 'videos'. pages: 1 page is about 48 Shorts or 30 videos, newest first.
window.OF = window.OF || {};
(() => {
const walk = (o, key, out = []) => { if (!o || typeof o !== 'object') return out;
  if (Array.isArray(o)) { o.forEach(x => walk(x, key, out)); return out; }
  for (const k in o) { if (k === key) out.push(o[k]); else walk(o[k], key, out); } return out; };
const post = (path, body) => fetch(path + '?prettyPrint=false', {method: 'POST', headers: {'content-type': 'application/json'},
  body: JSON.stringify({context: ytcfg.get('INNERTUBE_CONTEXT'), ...body})}).then(r => r.json());
const text = t => t ? (t.simpleText || t.content || (t.runs || []).map(r => r.text).join('')) : '';
// One grid item to {id, title, views (as the page writes it), age, seconds, short}.
const item = (v, short) => {
  if (short) {
    const id = v.onTap?.innertubeCommand?.reelWatchEndpoint?.videoId || (v.entityId || '').replace('shorts-shelf-item-', '');
    const acc = v.accessibilityText || '';
    return {id, title: text(v.overlayMetadata?.primaryText) || acc.split(',')[0], views: text(v.overlayMetadata?.secondaryText) || (acc.match(/,\s*([^,]*views?)/) || [])[1] || '', short: 1};
  }
  if (v.videoId) return {id: v.videoId, title: text(v.title), views: text(v.viewCountText), age: text(v.publishedTimeText), seconds: text(v.lengthText), short: 0};
  const id = v.contentId, md = v.metadata?.lockupMetadataViewModel;  // the newer lockup shape
  const rows = walk(md, 'metadataParts').flat().map(p => text(p.text));
  return {id, title: text(md?.title), views: rows.find(r => /view/.test(r)) || '', age: rows.find(r => /ago/.test(r)) || '', short: 0};
};
OF.channel = async (handle, {tab = 'shorts', pages = 2} = {}) => {
  const h = handle.startsWith('@') ? handle : '@' + handle;
  const res = await post('/youtubei/v1/navigation/resolve_url', {url: `https://www.youtube.com/${h}/${tab}`});
  const be = res.endpoint?.browseEndpoint;
  if (!be?.browseId) return {handle: h, tab, error: 'no such channel'};
  let b = await post('/youtubei/v1/browse', {browseId: be.browseId, params: be.params});
  const meta = b.metadata?.channelMetadataRenderer || {};
  const head = JSON.stringify(walk(b, 'pageHeaderViewModel')[0]?.metadata || {});
  const subs = (head.match(/([\d.,]+\s*[KMB]?) subscribers?/) || [])[1] || '';
  const items = [];
  const take = r => { const short = tab === 'shorts';
    const found = short ? walk(r, 'shortsLockupViewModel') : [...walk(r, 'videoRenderer'), ...walk(r, 'lockupViewModel')];
    for (const v of found) { const x = item(v, short); if (x.id && !items.some(y => y.id === x.id)) items.push({...x, pos: items.length}); } };
  take(b);
  for (let p = 1; p < pages; p++) {
    const token = walk(b, 'continuationItemRenderer')[0]?.continuationEndpoint?.continuationCommand?.token;
    if (!token) break;
    b = await post('/youtubei/v1/browse', {continuation: token}); take(b);
  }
  return {handle: h, channel_id: be.browseId, title: meta.title || '', subs, tab, items};
};
OF.scan = async (handles, opts = {}) => {
  const channels = [];
  for (const h of handles) { try { channels.push(await OF.channel(h, opts)); } catch (e) { channels.push({handle: h, error: String(e)}); } }
  return {platform: 'youtube', at: new Date().toISOString(), channels};
};
OF.dates = async ids => {
  const out = [];
  for (const id of ids) {
    const p = await post('/youtubei/v1/player', {videoId: id});
    const d = p.videoDetails || {}, m = p.microformat?.playerMicroformatRenderer || {};
    out.push({id, title: d.title, views: +d.viewCount || 0, seconds: +d.lengthSeconds || 0, published: (m.publishDate || '').slice(0, 10),
              description: (d.shortDescription || '').slice(0, 600), keywords: (d.keywords || []).slice(0, 12)});
  }
  return out;
};
// The same baseline as outliers.py: median views, newest FRESH left out, no baseline under MIN_ITEMS videos.
// Keep these two in step with FRESH and MIN_ITEMS there.
const FRESH = 3, MIN_ITEMS = 8;
OF.count = s => { const m = String(s || '').replace(/,/g, '').match(/([\d.]+)\s*(thousand|million|billion|[KMB])?/i); if (!m) return 0;
  return parseFloat(m[1]) * ({thousand: 1e3, k: 1e3, million: 1e6, m: 1e6, billion: 1e9, b: 1e9}[(m[2] || '').toLowerCase()] || 1); };
OF.baseline = items => { const v = items.filter(i => i.pos >= FRESH).map(i => OF.count(i.views)).filter(x => x > 0).sort((a, b) => a - b);
  if (v.length < MIN_ITEMS - FRESH) return null; const n = v.length; return n % 2 ? v[(n - 1) / 2] : (v[n / 2 - 1] + v[n / 2]) / 2; };
OF.pack = (scan, {min = 3} = {}) => ({...scan, packed: 1, channels: scan.channels.map(c => { if (c.error) return c;
  const base = OF.baseline(c.items || []);
  return {...c, baseline: base, videos: (c.items || []).length,
          items: (c.items || []).filter(i => base && OF.count(i.views) / base >= min).map(i => [i.id, i.title, OF.count(i.views), i.pos])}; })});
// Captions come from the player's own caption request (the transcript API refuses signed-out calls), so this
// needs the player of a /watch page. The pane throttles timers when hidden, so sleeps run on a MessageChannel.
let ch = null; const q = [];
const sleep = ms => new Promise(r => { if (!ch) { ch = new MessageChannel();
    ch.port1.onmessage = () => { const now = performance.now(); for (let i = q.length - 1; i >= 0; i--) if (q[i].at <= now) { q[i].r(); q.splice(i, 1); } if (q.length) ch.port2.postMessage(0); }; }
  q.push({at: performance.now() + ms, r}); ch.port2.postMessage(0); });
if (!OF.hooked && typeof XMLHttpRequest !== 'undefined') { OF.hooked = 1; OF.tt = [];
  const of = window.fetch; window.fetch = async function (...a) { const r = await of.apply(this, a);
    try { const u = (a[0] && a[0].url) || String(a[0]); if (u.includes('timedtext')) r.clone().text().then(t => OF.tt.push({u, t})); } catch (e) {} return r; };
  const oo = XMLHttpRequest.prototype.open; XMLHttpRequest.prototype.open = function (m, u) {
    if (String(u).includes('timedtext')) this.addEventListener('load', () => OF.tt.push({u: String(u), t: this.responseText})); return oo.apply(this, arguments); }; }
OF.lines = json => { let j; try { j = JSON.parse(json); } catch (e) { return []; }
  return (j.events || []).filter(e => e.segs).map(e => [(e.tStartMs || 0) / 1000, e.segs.map(s => s.utf8 || '').join('').replace(/\n/g, ' ').trim(), ((e.tStartMs || 0) + (e.dDurationMs || 0)) / 1000]).filter(x => x[1]); };
OF.caption = async id => {
  const p = document.getElementById('movie_player'); if (!p) return {id, error: 'open a /watch page first'};
  p.mute(); OF.tt = OF.tt.filter(x => !x.u.includes('v=' + id)); p.loadVideoById(id);
  for (let i = 0; i < 40; i++) { await sleep(400); const v = p.querySelector('video');
    if (document.querySelector('.ad-showing')) { document.querySelector('.ytp-skip-ad-button, .ytp-ad-skip-button-modern')?.click(); continue; }
    if (p.getVideoData().video_id === id && v && v.readyState >= 2) break; }
  const pr = p.getPlayerResponse(), vd = pr.videoDetails || {};
  const en = (pr.captions?.playerCaptionsTracklistRenderer?.captionTracks || []).find(t => /^en/.test(t.languageCode));
  let lines = [];
  if (en) { try { p.loadModule('captions'); p.setOption('captions', 'track', {languageCode: en.languageCode, kind: en.kind || ''}); } catch (e) {}
    p.playVideo(); for (let i = 0; i < 20; i++) { await sleep(400); const hit = OF.tt.find(x => x.u.includes('v=' + id) && x.t.length > 50); if (hit) { lines = OF.lines(hit.t); break; } } }
  p.pauseVideo();
  return {id, seconds: +vd.lengthSeconds || 0, captions: !!en, lines};
};
OF.captions = async ids => { const out = []; for (const id of ids) { try { out.push(await OF.caption(id)); } catch (e) { out.push({id, error: String(e)}); } } return out; };
// Creator discovery for `stylebrain creator-discover --file FILE`: every channel a search, a hashtag page or the
// videos beside a video link to. Any link whose target is a channel id counts, whatever the layout.
//   OF.json(await OF.find({queries: ['powerlifting shorts'], hashtags: ['powerlifting'], related: ['videoId']}))
const chans = (page, source, out) => { for (const be of walk(page, 'browseEndpoint')) { const id = be?.browseId || '';
  if (!/^UC[\w-]{22}$/.test(id)) continue; const h = (be.canonicalBaseUrl || '').startsWith('/@') ? be.canonicalBaseUrl.slice(1) : '';
  const key = id + '|' + source; if (!out.has(key)) out.set(key, {channel_id: id, handle: h, source}); else if (h) out.get(key).handle = h; } };
OF.find = async ({queries = [], hashtags = [], related = []} = {}) => { const out = new Map(), errors = [];
  const go = async (source, f) => { try { chans(await f(), source, out); } catch (e) { errors.push(source + ': ' + e); } await sleep(700); };
  for (const q of queries) await go('search:' + q, () => post('/youtubei/v1/search', {query: q}));
  for (const h of hashtags) await go('hashtag:' + h, async () => { const r = await post('/youtubei/v1/navigation/resolve_url', {url: 'https://www.youtube.com/hashtag/' + h});
    const be = r.endpoint?.browseEndpoint; return be?.browseId ? post('/youtubei/v1/browse', {browseId: be.browseId, params: be.params}) : {}; });
  for (const id of related) await go('related:' + id, () => post('/youtubei/v1/next', {videoId: id}));
  return {found: [...out.values()], errors}; };
OF.json = scan => JSON.stringify(scan);
})();
'OF ready'

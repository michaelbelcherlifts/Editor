// Outlier scan in the Claude desktop browser pane on any youtube.com page (signed out is fine; no API key, no cost).
// It reads each watched channel's own Shorts or Videos tab through the page's own API and prints one JSON scan
// that `stylebrain outlier-ingest FILE` reads. The outlier maths is in Python (src/stylebrain/outliers.py), not here.
//
//   paste this file, then:
//   const scan = await OF.scan(['@JeffNippard', '@RusselOrhii'], {tab: 'shorts', pages: 2});
//   OF.json(scan)              // the whole scan as text for outlier-ingest (large: about 1 KB a video)
//   OF.json(OF.pack(scan))     // small: each channel's baseline and only its videos at 3x or more
//   await OF.dates(['videoId'])  // publish date, length and description of a few videos (for a breakdown)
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
OF.json = scan => JSON.stringify(scan);
})();
'OF ready'

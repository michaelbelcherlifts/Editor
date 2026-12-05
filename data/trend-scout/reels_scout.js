// Reels scout: scrolls the Instagram Reels tab on the burner account and logs each reel.
//
// Paste or inject into the built-in browser pane while it shows https://www.instagram.com/reels/
// and is signed in as the burner (docs/trend-scout.md). It only reads what the page already shows
// and moves to the next reel (scrolls the feed by one reel, as a swipe would). It never likes, follows, comments, shares or calls
// Instagram's APIs. It stops by itself on any warning, sign-in or check page.
//
//   reelsScout({ reels: 30, minutes: 15 })   start in the background (defaults shown below)
//   await scoutStep(3)                        step 3 reels inside this call (about 40 s)
//   scoutRead()                               log every reel already loaded, no scrolling
//   window.__scout.log                        one entry per reel seen
//   window.__scout.status                     running, done, stopped: <reason>
//   window.__scout.stop()                     stop now
//   reelsScout({ ..., keep: true })           start again, keeping the reels already logged
//
// While the pane is hidden, the page's timers only run during a javascript call, so a background
// run stalls (5 Dec 2026). Drive it with scoutStep(3) calls instead, one after another. A fresh
// Reels tab loads only 2 reels and no scripted scroll loads more: do one real mouse-wheel scroll
// (the browser tool's scroll action) first, and again whenever a step returns 'end of feed'.
//
// Copy window.__scout.log out with get_page_text or JSON.stringify and write the trend report from it.
(function () {
  const STOP_WORDS = [
    'try again later', 'confirm it\'s you', 'confirm it’s you', 'suspicious', 'we restrict',
    'unusual activity', 'help us confirm', 'enter the code', 'log in to instagram', 'your account has been',
  ];
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const rand = (a, b) => a + Math.random() * (b - a);
  const NUM = /^[\d.,]+[KM]?$/;

  function currentReel() {
    // The reel on screen: the video nearest the middle of the viewport, and the smallest box
    // around it that also holds its Like button (creator, caption, audio and counts live there).
    const mid = innerHeight / 2;
    const vids = [...document.querySelectorAll('video')]
      .map((v) => { const r = v.getBoundingClientRect(); return { v, d: Math.abs((r.top + r.bottom) / 2 - mid), h: r.height }; })
      .filter((o) => o.h > 50)
      .sort((a, b) => a.d - b.d);
    if (!vids.length) return null;
    let el = vids[0].v;
    while (el && !el.querySelector('svg[aria-label="Like"], svg[aria-label="Unlike"]')) el = el.parentElement;
    if (!el) return null;
    const best = { el };
    const lines = best.el.innerText.split('\n').map((s) => s.trim()).filter(Boolean);
    const counts = [];
    while (lines.length && NUM.test(lines[lines.length - 1])) counts.unshift(lines.pop());
    const creator = lines.shift() || '';
    const audio = lines.find((l) => l.includes(' · ') || l === 'Original audio') || '';
    const caption = lines.filter((l) => l !== audio && l !== 'Follow' && l !== 'and' && l !== 'Verified').join(' ');
    const [likes, comments, reposts, shares] = counts.slice(-4).length === 4 ? counts.slice(-4) : [counts[0] || '', '', '', ''];
    // The URL does not follow the feed any more, so take the id from a link inside the reel if
    // there is one, and tell reels apart by creator and caption.
    const link = [...el.querySelectorAll('a[href*="/reel"]')].map((a) => a.getAttribute('href'))
      .find((h) => /\/reels?\/[A-Za-z0-9_-]{6,}/.test(h)) || '';
    return { id: (link.match(/\/reels?\/([^/]+)/) || [])[1] || '', key: creator + '|' + caption.slice(0, 80), creator, caption: caption.slice(0, 400), audio, likes, comments, reposts, shares };
  }

  async function next() {
    // A scripted click on "Navigate to next Reel" is ignored, and smooth scrolling stalls while the
    // pane is hidden, so jump the feed's scroller by one reel, which Instagram reads as a swipe.
    // At the end of what has loaded, scroll the feed to its very bottom and turn the wheel there:
    // that is what makes Instagram load more (tested 5 Dec 2026), then come back to where we were.
    let el = document.querySelector('video');
    while (el) {
      const st = getComputedStyle(el);
      if (/(auto|scroll)/.test(st.overflowY) && el.scrollHeight > el.clientHeight) break;
      el = el.parentElement;
    }
    if (!el) return false;
    const before = el.scrollTop;
    el.scrollTop = before + el.clientHeight;
    if (el.scrollTop > before + 1) return true;
    const height = el.scrollHeight;
    for (let tries = 0; tries < 3 && el.scrollHeight <= height; tries++) {
      el.dispatchEvent(new WheelEvent('wheel', { deltaY: 600, bubbles: true }));
      el.scrollTop = el.scrollHeight;
      await sleep(rand(3500, 5000));
    }
    el.scrollTop = before + el.clientHeight;
    return el.scrollTop > before + 1;
  }

  function warning() {
    if (/\/(challenge|accounts\/login|accounts\/suspended)/.test(location.pathname)) return 'left the Reels tab: ' + location.pathname;
    const text = (document.body.innerText || '').toLowerCase().slice(0, 20000);
    const hit = STOP_WORDS.find((w) => text.includes(w));
    return hit ? 'warning on page: "' + hit + '"' : null;
  }

  function readEl(el) {
    const lines = el.innerText.split('\n').map((x) => x.trim()).filter(Boolean);
    const counts = [];
    while (lines.length && NUM.test(lines[lines.length - 1])) counts.unshift(lines.pop());
    const creator = lines.shift() || '';
    const audio = lines.find((l) => l.includes(' · ') || l === 'Original audio') || '';
    const caption = lines.filter((l) => l !== audio && l !== 'Follow' && l !== 'and' && l !== 'Verified').join(' ');
    const [likes, comments, reposts, shares] = counts.slice(-4).length === 4 ? counts.slice(-4) : [counts[0] || '', '', '', ''];
    const link = [...el.querySelectorAll('a[href*="/reel"]')].map((a) => a.getAttribute('href'))
      .find((h) => /\/reels?\/[A-Za-z0-9_-]{6,}/.test(h)) || '';
    return { id: (link.match(/\/reels?\/([^/]+)/) || [])[1] || '', key: creator + '|' + caption.slice(0, 80), creator,
      caption: caption.slice(0, 400), audio, likes, comments, reposts, shares, seen: new Date().toISOString() };
  }

  function ensureLog() {
    if (!window.__scout) window.__scout = { log: [], status: 'stepping', started: new Date().toISOString(), stop() { this.status = 'stopped: by hand'; } };
    return window.__scout;
  }

  window.scoutRead = function () {
    const s = ensureLog();
    const w = warning();
    if (w) { s.status = 'stopped: ' + w; return s.status; }
    const done = new Set();
    for (const v of document.querySelectorAll('video')) {
      let el = v;
      while (el && !el.querySelector('svg[aria-label="Like"], svg[aria-label="Unlike"]')) el = el.parentElement;
      if (!el || done.has(el)) continue;
      done.add(el);
      const r = readEl(el);
      if (r.creator && !s.log.some((x) => x.key === r.key)) s.log.push(r);
    }
    return s.log.length;
  };

  window.scoutStep = async function (n = 3, dwell = [6, 10]) {
    const s = ensureLog();
    for (let i = 0; i < n; i++) {
      await sleep(rand(1500, 2500));
      const w = warning();
      if (w) { s.status = 'stopped: ' + w; return s.status; }
      const r = currentReel();
      if (r && r.creator && !s.log.some((x) => x.key === r.key)) { r.seen = new Date().toISOString(); s.log.push(r); }
      await sleep(rand(dwell[0], dwell[1]) * 1000);
      if (!(await next())) return 'end of feed (' + s.log.length + ' logged): do a real scroll';
    }
    return 'ok (' + s.log.length + ' logged)';
  };

  window.reelsScout = async function ({ reels = 30, minutes = 15, dwell = [7, 18], keep = false } = {}) {
    if (window.__scout && window.__scout.status === 'running') return 'already running';
    const old = keep && window.__scout ? window.__scout.log : [];
    const s = (window.__scout = { log: old, status: 'running', started: new Date().toISOString(), stop() { this.status = 'stopped: by hand'; } });
    const end = Date.now() + minutes * 60000;
    if (!location.pathname.startsWith('/reels')) { s.status = 'stopped: open https://www.instagram.com/reels/ first'; return s.status; }
    for (let n = 0; n < reels && s.status === 'running'; n++) {
      await sleep(rand(2500, 4000));
      const w = warning();
      if (w) { s.status = 'stopped: ' + w; break; }
      const r = currentReel();
      if (r && !s.log.some((x) => x.key === r.key)) { r.seen = new Date().toISOString(); s.log.push(r); }
      await sleep(rand(dwell[0], dwell[1]) * 1000);
      if (Date.now() > end) { s.status = 'done: time limit'; break; }
      if (!(await next())) { s.status = 'stopped: no more reels loaded'; break; }
    }
    if (s.status === 'running') s.status = 'done: ' + s.log.length + ' reels';
    s.ended = new Date().toISOString();
    return s.status;
  };
})();

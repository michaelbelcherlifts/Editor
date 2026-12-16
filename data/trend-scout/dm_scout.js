// DM scout: lists every reel or post Michael has sent to the burner account in its messages.
//
// Michael sends reels to the burner from @michaelbelcherr and @michaelxbelcher. They arrive as message
// requests (not accepted: never accept, reply, react or mark them). Open the conversation in the built-in
// browser pane (https://www.instagram.com/direct/requests/, then the sender's thread) and inject this file
// with javascript_tool. It only reads what the page shows and scrolls the message list upward to load older
// messages, at a human pace. It never clicks a message, never sends, never calls Instagram's APIs, and stops
// by itself on any warning, sign-in or check page.
//
//   await dmScout({ rounds: 12 })   scroll up up to 12 times (about 3 to 6 s each) and log every shared post
//   dmRead()                        log what is loaded now, no scrolling
//   window.__dm.log                 one entry per shared post: {code, kind, href, creator, text, seen}
//   JSON.stringify(window.__dm.log) copy it out, then: stylebrain dm-log FILE --sender NAME
//
// The log is keyed by the post's shortcode, so running it again or on the other sender's thread adds only
// what is new.
(function () {
  const STOP_WORDS = [
    'try again later', 'confirm it\'s you', 'confirm it’s you', 'suspicious', 'we restrict',
    'unusual activity', 'help us confirm', 'enter the code', 'log in to instagram', 'your account has been',
  ];
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const rand = (a, b) => a + Math.random() * (b - a);
  const POST = /\/(p|reel|reels|tv)\/([A-Za-z0-9_-]{6,})/;

  window.__dm = window.__dm || { log: [], codes: new Set(), status: 'idle' };
  const dm = window.__dm;

  function warned() {
    const t = (document.body.innerText || '').toLowerCase();
    return STOP_WORDS.find((w) => t.includes(w)) || (location.pathname.startsWith('/accounts/login') ? 'login page' : '');
  }

  function tileText(a) {
    // The shared-post bubble: climb until the box holds some text (creator and caption preview).
    let el = a;
    for (let i = 0; i < 6 && el; i += 1) {
      const t = (el.innerText || '').trim();
      if (t.length > 3) return t;
      el = el.parentElement;
    }
    return '';
  }

  function dmRead() {
    let added = 0;
    for (const a of document.querySelectorAll('a[href]')) {
      const m = (a.getAttribute('href') || '').match(POST);
      if (!m || dm.codes.has(m[2])) continue;
      const lines = tileText(a).split('\n').map((s) => s.trim()).filter(Boolean);
      dm.codes.add(m[2]);
      dm.log.push({
        code: m[2], kind: m[1] === 'p' ? 'post' : 'reel', href: 'https://www.instagram.com/' + m[1] + '/' + m[2] + '/',
        creator: lines[0] || '', text: lines.slice(1).join(' ').slice(0, 300), seen: new Date().toISOString(),
        thread: location.pathname,
      });
      added += 1;
    }
    return added;
  }

  function scroller() {
    // The message list: the tallest scrollable box on the page.
    return [...document.querySelectorAll('div')]
      .filter((d) => d.scrollHeight > d.clientHeight + 50 && /(auto|scroll)/.test(getComputedStyle(d).overflowY))
      .sort((a, b) => b.scrollHeight - a.scrollHeight)[0];
  }

  async function dmScout({ rounds = 12 } = {}) {
    dm.status = 'running';
    dmRead();
    let still = 0;
    for (let i = 0; i < rounds; i += 1) {
      const w = warned();
      if (w) { dm.status = 'stopped: ' + w; return dm.status; }
      const box = scroller();
      if (!box) { dm.status = 'stopped: no message list'; return dm.status; }
      const before = box.scrollHeight;
      box.scrollTop = 0; // older messages load above
      await sleep(rand(3000, 6000));
      const added = dmRead();
      still = box.scrollHeight === before && !added ? still + 1 : 0;
      if (still >= 2) break; // the start of the conversation
    }
    dm.status = 'done';
    return { status: dm.status, posts: dm.log.length };
  }

  window.dmRead = dmRead;
  window.dmScout = dmScout;
})();

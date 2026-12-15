/* ---------- App-wide search: one index over protocols, survival topics, tools, reports and app screens; overlay at #/search ---------- */
(() => {
  const FK = window.FK;
  const esc = FK.esc;
  const $ = id => document.getElementById(id);
  const MAX_RESULTS = 30;
  const SNIPPET = 90, LEAD = 30;   // characters of snippet, and how many of them may come before the first match
  const W = { title: 5, keywords: 4, summary: 3, body: 1 };
  const KINDS = ['Emergency', 'Advanced', 'Tool', 'Report', 'Checklist', 'Survival', 'App'];   // order is only the tie-break for groups with equal rank

  /* App screens and what each opens. Keywords are fixed here; protocol synonyms live in each protocol's own keywords. */
  const SCREENS = {
    map: { title: 'Map', keywords: 'offline topo layers satellite imagery crosshair mark track recording gpx' },
    position: { title: 'Position and compass', keywords: 'gps mgrs grid coordinates latitude longitude lat lon heading bearing declination north' },
    ballistics: { title: 'Ballistics', keywords: 'dope card rifle bullet wind elevation windage mil moa range shot drop' },
    areas: { title: 'Saved maps', keywords: 'offline map download tiles saved areas region storage' },
    waypoints: { title: 'Markers', keywords: 'mark waypoint waypoints target kml atak coordinates' },
    settings: { title: 'Settings and backup', keywords: 'backup restore export import data night red light update version storage' }
  };
  const TOOL_WORDS = {
    tq: 'tourniquet bleeding limb timer', cpr: 'metronome compressions breaths cardiac arrest', rate: 'pulse breathing respiration heart rate count',
    burn: 'burns percent body surface rule of nines', log: 'patient casualty notes vitals avpu', '9line': 'medevac casevac nine line evacuation helicopter', mist: 'casualty report mechanism injury signs treatment'
  };

  /* ---------- Text handling: lowercase, no diacritics, no punctuation, apostrophes dropped ---------- */
  const norm = s => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/['’]/g, '');
  /* Plain ASCII (most of the text) tokenises the same way without the Unicode work: nothing to decompose, and \p{L}\p{N} is just [A-Za-z0-9] there. */
  const ASCII = /^[\x00-\x7f]*$/;
  const tokens = s => {
    s = String(s);
    return (ASCII.test(s) ? s.toLowerCase().replace(/'/g, '').match(/[a-z0-9]+/g) : norm(s).match(/[\p{L}\p{N}]+/gu)) || [];
  };
  const WORD = /[\p{L}\p{N}]+(?:['’][\p{L}\p{N}]+)*/gu;   // words of the original text, with their positions
  const flat = s => String(s == null ? '' : s).replace(/\s+/g, ' ').trim();

  /* ---------- Index: built once, on first use ---------- */
  let docs = null;
  const field = (w, text) => ({ w, toks: [...new Set(tokens(text))] });
  /* Body text (steps, details, paragraphs, items) all weighs the same, so for ranking it is one field: the text itself, normalised the
     same way as the words are (norm), pieces joined by a space. A body word starting with w is an occurrence of w in it that follows
     something that is not a letter or digit. The pieces stay as written, in order, in doc.parts; one is tokenised and flattened only if a snippet needs it. */
  const bodyField = parts => ({ w: W.body, hay: norm(parts.join(' ')) });
  const ALNUM = /^[\p{L}\p{N}]$/u;
  function startsWord(hay, w) {
    for (let i = hay.indexOf(w); i >= 0; i = hay.indexOf(w, i + 1)) {
      if (i === 0) return true;
      let j = i - 1, c = hay.charCodeAt(j);
      if (c < 128) { if (!((c >= 97 && c <= 122) || (c >= 48 && c <= 57))) return true; continue; }
      if (c >= 0xDC00 && c <= 0xDFFF && j > 0) { const h = hay.charCodeAt(j - 1); if (h >= 0xD800 && h <= 0xDBFF) j--; }   // the letter before is an astral character
      if (!ALNUM.test(String.fromCodePoint(hay.codePointAt(j)))) return true;
    }
    return false;
  }
  /* The body field is never the title or keyword field, which the keyword-bonus and title checks rely on. */
  const withBody = (doc, parts) => { if (parts.length) doc.fields.push(bodyField(parts)); doc.parts = parts; return doc; };

  /* Tie order. At equal score the document indexed first wins, so the order of indexing decides ties (nothing else does). Every page
     from before the first pack (v7.3 and earlier) is indexed exactly as it was, in its old order. After them come the packs, one
     after the other in the order they shipped; a pack's pages are its protocols, then its hub, then its other topics, then its
     checklists, each in file order. So a tie between a pack page and an older page always goes to the older page, and between two
     packs to the earlier pack. A new pack is one more entry at the end of PACKS:
       topic      the category its topics carry (every topic of the pack, and only those, has this category)
       hub        the key of the pack's hub topic, indexed first among its topics
       protocols  ids of the pack's Emergency protocols (indexed before its hub)
       checklists ids of the pack's checklists (indexed after its topics)
       older      optional: keys ("s:" and the id, as for hub) of topics that carry the pack's category but were indexed before the pack
                  existed. They are indexed as a topic in no pack is, in their old place, so no search result moves when a topic changes
                  category; every other topic of the category is a pack page, after all older pages. */
  const PACKS = [
    { topic: 'radiation', hub: 's:surv-fallout-warning', protocols: ['radiation-decontamination', 'radiation-sickness'], checklists: ['fallout-shelter-kit'] },   // v7.4
    { topic: 'food', hub: 's:surv-food-power-out', protocols: [], checklists: ['pantry'] },   // v7.5
    { topic: 'land', hub: 's:surv-land-start', protocols: [], checklists: ['land-kit'], older: ['s:surv-traps-and-fishing', 's:surv-field-dressing-game', 's:surv-food-and-wild-plants'] },   // v7.7
    { topic: 'comms', hub: 's:surv-comms-start', protocols: [], checklists: [] },   // v7.13
  ];
  // The index of the pack a document belongs to, or -1 for a document that is in none (those keep the old order, before every pack).
  const packOfTopic = (category, id) => PACKS.findIndex(k => k.topic === category && !(k.older || []).includes('s:' + id));
  const packOfProtocol = id => PACKS.findIndex(k => k.protocols.includes(id));
  const packOfChecklist = id => PACKS.findIndex(k => k.checklists.includes(id));

  function build() {
    const out = [], packed = PACKS.map(() => ({ protocols: [], topics: [], checklists: [] }));
    for (const p of FK.protocols()) {   // well-formed protocols only (app.js)
      const adv = p.tier === 'advanced' || p.category === 'advanced';
      const f = [field(W.title, p.title)];
      if (Array.isArray(p.keywords)) f.push(field(W.keywords, p.keywords.join(' ')));
      if (typeof p.summary === 'string' && p.summary) f.push(field(W.summary, p.summary));
      if (Array.isArray(p.notes)) f.push(field(W.summary, p.notes.filter(n => typeof n === 'string').join(' ')));   // notes count as much as the summary
      const parts = [];
      for (const s of Array.isArray(p.steps) ? p.steps : []) {
        if (s && s.text) parts.push(s.text);
        if (s && s.detail) parts.push(Array.isArray(s.detail) ? s.detail.join(' ') : s.detail);
      }
      const k = packOfProtocol(p.id);
      (k >= 0 ? packed[k].protocols : out).push(withBody({ key: 'p:' + p.id, title: p.title, kind: adv ? 'Advanced' : 'Emergency', draft: p.draft === true, fields: f }, parts));
    }
    for (const t of (FK.tools && FK.tools.list ? FK.tools.list() : [])) {
      const report = t.segment === 'report';
      out.push({ key: (report ? 'r:' : 't:') + t.name, title: t.label, kind: report ? 'Report' : 'Tool', draft: false,
        fields: [field(W.title, t.label), field(W.keywords, TOOL_WORDS[t.name] || '')] });
    }
    for (const t of FK.survival ? FK.survival.topics() : []) {
      const k = t ? packOfTopic(t.category, t.id) : -1;
      (k >= 0 ? packed[k].topics : out).push(topicDoc(t));
    }
    for (const c of survList('checklists')) {
      if (!str(c && c.id) || !str(c.title)) continue;
      const f = [field(W.title, c.title)];
      const parts = [];
      for (const it of Array.isArray(c.items) ? c.items : []) if (it && str(it.text)) parts.push(it.text);
      const k = packOfChecklist(c.id);
      (k >= 0 ? packed[k].checklists : out).push(withBody({ key: 'c:' + c.id, title: c.title, kind: 'Checklist', draft: c.draft === true, fields: f }, parts));
    }
    for (const u of survList('tools')) {
      if (!str(u && u.name) || !str(u.label)) continue;
      out.push({ key: 'u:' + u.name, title: u.label, kind: 'Tool', draft: false, fields: [field(W.title, u.label), ...(str(u.keywords) ? [field(W.keywords, u.keywords)] : [])] });
    }
    for (const [id, s] of Object.entries(SCREENS)) {
      out.push({ key: 'a:' + id, title: s.title, kind: 'App', draft: false, fields: [field(W.title, s.title), field(W.keywords, s.keywords)] });
    }
    PACKS.forEach((k, i) => out.push(...packed[i].protocols, ...packed[i].topics.filter(d => d.key === k.hub), ...packed[i].topics.filter(d => d.key !== k.hub), ...packed[i].checklists));
    return out;
  }
  const str = v => typeof v === 'string' && v.trim() !== '';
  const strs = a => (Array.isArray(a) ? a.filter(x => typeof x === 'string') : []);
  /* Checklists and survival tools arrive with later tasks; until FK.survival offers them there is nothing to index. */
  const survList = name => { const r = FK.survival && typeof FK.survival[name] === 'function' ? FK.survival[name]() : null; return Array.isArray(r) ? r : []; };

  /* Every string a topic page shows, one piece per block: paragraphs, list and step items, warnings, table cells, captions, link labels. */
  function blockTexts(b) {
    if (!b || typeof b !== 'object') return [];
    if (typeof b.p === 'string') return [b.p];
    if (Array.isArray(b.list)) return strs(b.list);
    if (Array.isArray(b.steps)) return strs(b.steps);
    if (typeof b.warn === 'string') return [b.warn];
    if (b.table && typeof b.table === 'object') {
      const cells = r => (Array.isArray(r) ? r.filter(c => c != null).map(String) : []);
      return [cells(b.table.head).join(' '), ...(Array.isArray(b.table.rows) ? b.table.rows.map(r => cells(r).join(' ')) : [])];
    }
    if (typeof b.fig === 'string') return typeof b.cap === 'string' ? [b.cap] : [];
    if (typeof b.link === 'string') return typeof b.label === 'string' ? [b.label] : [];
    return [];
  }
  function topicDoc(t) {
    const f = [field(W.title, t.title)];
    if (strs(t.keywords).length) f.push(field(W.keywords, strs(t.keywords).join(' ')));
    if (typeof t.summary === 'string' && t.summary) f.push(field(W.summary, t.summary));
    if (strs(t.doFirst).length) f.push(field(W.summary, strs(t.doFirst).join(' ')));
    const parts = [];
    for (const s of t.sections) {
      if (!s || typeof s !== 'object') continue;
      if (typeof s.h === 'string' && s.h) parts.push(s.h);
      for (const b of Array.isArray(s.blocks) ? s.blocks : []) for (const x of blockTexts(b)) if (x) parts.push(x);
    }
    return withBody({ key: 's:' + t.id, title: t.title, kind: 'Survival', draft: t.draft === true, fields: f }, parts);
  }
  const index = () => docs || (docs = build());

  /* ---------- Matching and ranking ---------- */
  const hits = (f, w) => f.hay !== undefined ? startsWord(f.hay, w) : f.toks.some(t => t.startsWith(w));
  const COMMON = new Set('am an as at be by do go he if in is it me my no of on or so to up us we'.split(' '));   // little words that sit inside many keyword phrases
  /* A page's word t is the searched word w, allowing for an ending on the page's side: searching "collapse" finds
     "collapsed", "vomit" finds "vomiting", "burn" finds "burns". Without it a page with the exact word as a keyword
     outranked the protocol whose keyword is the longer form. Only this way round: "breathing" is not "breath". */
  const ENDINGS = new Set(['s', 'es', 'd', 'ed', 'ing']);
  const sameWord = (t, w) => t === w || (w.length > 2 && t.startsWith(w) && ENDINGS.has(t.slice(w.length)));
  const WHOLE_KEYWORD = W.title + 0.25;   // between a title prefix (5) and a whole title word (5.5)
  function score(doc, words) {
    let total = 0;
    for (const w of words) {
      let best = 0;
      for (const f of doc.fields) {
        if (f.w <= best) continue;
        if (hits(f, w)) best = f.w;
      }
      if (!best) return 0;   // every word must match something
      total += best;
      if (doc.fields[0].toks.some(t => sameWord(t, w))) total += 0.5;   // a whole title word beats a mere prefix
      // A word that is a whole keyword, and not a common English word, beats a title that merely starts with it:
      // "fall" is Head injury's keyword and only the start of "fallout". It still ranks under a whole title word.
      else if (!COMMON.has(w) && best < WHOLE_KEYWORD && doc.fields.some(f => f.w === W.keywords && f.toks.some(t => sameWord(t, w)))) total += WHOLE_KEYWORD - best;
    }
    return total;
  }

  /* Up to ~90 characters of body text around the first match, as safe markup: every piece goes through esc(). */
  function snippetFor(doc, words) {
    if (words.every(w => hits(doc.fields[0], w))) return '';   // the title already shows why it matched
    const isMatch = tok => { const n = norm(tok); return words.some(w => n.startsWith(w)); };
    const parts = doc.parts || [];
    for (let i = 0; i < parts.length; i++) {
      if (!tokens(parts[i]).some(t => words.some(w => t.startsWith(w)))) continue;
      const text = flat(parts[i]);
      let first = -1;
      for (const m of text.matchAll(WORD)) if (isMatch(m[0])) { first = m.index; break; }
      if (first < 0) continue;
      let a = Math.max(0, first - LEAD);
      if (a > 0 && text[a - 1] !== ' ') { const sp = text.indexOf(' ', a); a = sp >= 0 && sp < first ? sp + 1 : a; }
      let b = Math.min(text.length, a + SNIPPET);
      if (b < text.length && text[b] !== ' ') { const sp = text.lastIndexOf(' ', b); b = sp > first ? sp : b; }
      const piece = text.slice(a, b);
      let html = '', at = 0;
      for (const m of piece.matchAll(WORD)) {
        html += esc(piece.slice(at, m.index));
        html += isMatch(m[0]) ? '<mark>' + esc(m[0]) + '</mark>' : esc(m[0]);
        at = m.index + m[0].length;
      }
      return (a > 0 ? '…' : '') + html + esc(piece.slice(at)) + (b < text.length ? '…' : '');
    }
    return '';
  }

  const whereOf = doc => doc.kind;
  function query(q) {
    const words = [...new Set(tokens(q))];
    if (!words.length) return [];
    const scored = [];
    index().forEach((doc, i) => { const s = score(doc, words); if (s) scored.push({ doc, s, i }); });
    scored.sort((x, y) => y.s - x.s || x.i - y.i);
    return scored.slice(0, MAX_RESULTS).map(({ doc }) =>
      ({ key: doc.key, title: doc.title, where: whereOf(doc), snippet: snippetFor(doc, words), draft: doc.draft }));
  }

  /* What a stored key (pins, recent) shows as: { key, title, where, draft }, or null once the thing no longer exists. */
  function describe(key) {
    if (typeof key !== 'string' || key[1] !== ':') return null;
    const id = key.slice(2);
    switch (key[0]) {
      case 'p': {
        const p = FK.protocol && FK.protocol.get(id);
        return p ? { key, title: p.title, where: p.tier === 'advanced' || p.category === 'advanced' ? 'Advanced' : 'Emergency', draft: p.draft === true } : null;
      }
      case 't': case 'r': {
        const label = FK.tools && FK.tools.label(id);
        return label && FK.tools.segment(id) === (key[0] === 'r' ? 'report' : 'tool')
          ? { key, title: label, where: key[0] === 'r' ? 'Report' : 'Tool', draft: false } : null;
      }
      case 's': {
        const t = FK.survival && FK.survival.topic(id);
        return t ? { key, title: t.title, where: 'Survival', draft: t.draft === true } : null;
      }
      case 'c': {
        const c = survList('checklists').find(x => x && x.id === id && str(x.title));
        return c ? { key, title: c.title, where: 'Checklist', draft: c.draft === true } : null;
      }
      case 'u': {
        const u = survList('tools').find(x => x && x.name === id && str(x.label));
        return u ? { key, title: u.label, where: 'Tool', draft: false } : null;
      }
      case 'a':
        return Object.hasOwn(SCREENS, id) ? { key, title: SCREENS[id].title, where: 'App', draft: false } : null;
    }
    return null;
  }

  /* ---------- Opening a result the way a user would. Inside the overlay the address entry is replaced, so Back returns to where the user was. ---------- */
  function whenMap(fn, tries = 30) {
    if (FK.leafletMap && FK.leafletMap()) fn();
    else if (tries > 0) requestAnimationFrame(() => whenMap(fn, tries - 1));
    else FK.toast('Open the map to see saved maps');
  }
  function go(key) {
    const d = describe(key);
    if (!d) return false;
    const replace = FK.route.isSearch();
    const nav = path => FK.route.go(path, replace ? { replace: true } : undefined);
    const id = key.slice(2);
    if (!'scu'.includes(key[0])) FK.recent.add(key);
    switch (key[0]) {
      case 'p': FK.protocol.open(id, undefined, { replace }); break;   // an advanced one still shows its one-time acknowledgement
      case 't': case 'r': FK.tools.start(id, { replace }); break;
      case 's': case 'c': case 'u': return FK.survival.open(key, { replace });   // survival.js draws the page and adds it to Recent; false if it cannot open it
      case 'a':
        if (id === 'settings') { const open = () => $('menuBtn').click(); if (replace) FK.route.closeSearch(open); else open(); }
        else if (id === 'areas') { nav('/tactical/map'); whenMap(() => FK.map.openSave()); }   // the Saved maps list is in the Save map dialog
        else if (id === 'waypoints') { nav('/tactical/map'); FK.markers.openList(); }   // the marker list is a sheet on the map
        else nav('/tactical/' + id);
        break;
    }
    return true;
  }

  /* ---------- Overlay ---------- */
  const pane = $('searchPane'), input = $('searchInput'), clearBtn = $('searchClear'), bodyEl = $('searchBody'), live = $('searchLive'), magnifier = $('searchBtn');
  const BEHIND = ['.top', 'main', '.tabbar'];
  let opener = null;

  const item = r => '<button type="button" class="sr-item" data-key="' + esc(r.key) + '"><span>' + esc(r.title) +
    (r.draft ? ' <span class="sr-tag muted">Draft</span>' : '') + '</span><small>' + esc(r.where) + (r.snippet ? ' · ' + r.snippet : '') + '</small></button>';

  /* Results are shown in rank order, one list. Until v7.7 they were regrouped by kind with the leading kind's
     whole group first, which put a protocol ranked second as low as nineteenth on screen. Each row names its kind. */
  const ranked = results => results.map(item).join('');
  const CLEAR_RECENT = '<button type="button" class="em-clear" data-act="clear-recent" aria-label="Clear recent list">Clear</button>';
  function render() {
    const q = input.value;
    clearBtn.hidden = !q;
    if (!tokens(q).length) {
      const section = (title, keys, extra) => {
        const rs = keys.map(describe).filter(Boolean);
        const head = extra ? '<div class="em-hrow"><h3 class="sr-h">' + title + '</h3>' + extra + '</div>' : '<h3 class="sr-h">' + title + '</h3>';
        return rs.length ? head + rs.map(item).join('') : '';
      };
      const html = section('Pinned', FK.pins.all()) + section('Recent', FK.recent.all(), CLEAR_RECENT);
      bodyEl.innerHTML = html || '<p class="sr-empty">Type to find a protocol, survival topic, tool, report or screen.</p>';
      live.textContent = '';
      return;
    }
    const rs = query(q);
    bodyEl.innerHTML = rs.length ? ranked(rs) : '<p class="sr-empty">No matches for “' + esc(q.trim()) + '”.</p>';
    live.textContent = rs.length ? rs.length + (rs.length === 1 ? ' result' : ' results') : 'No matches';
  }

  function show() {
    if (!pane.hidden) return;
    opener = document.activeElement;
    index();
    BEHIND.forEach(s => document.querySelectorAll(s).forEach(n => { n.inert = true; }));
    document.body.classList.add('searching');
    input.value = '';
    render();
    pane.hidden = false;
    input.focus();
  }
  function hide() {
    if (pane.hidden) return;
    pane.hidden = true;
    document.body.classList.remove('searching');
    BEHIND.forEach(s => document.querySelectorAll(s).forEach(n => { n.inert = false; }));
    const back = magnifier.offsetParent ? magnifier : (opener && opener.isConnected && opener.offsetParent ? opener : null);   // the header is hidden behind a protocol or tool
    if (back) back.focus({ preventScroll: true });
    else FK.refocus(null);   // nothing to go back to: the screen heading
    opener = null;
  }

  FK.on('search', s => (s.open ? show() : hide()));
  magnifier.addEventListener('click', () => FK.route.go('/search'));
  $('searchClose').addEventListener('click', () => history.back());
  clearBtn.addEventListener('click', () => { input.value = ''; render(); input.focus(); });
  input.addEventListener('input', render);

  bodyEl.addEventListener('click', e => {
    if (e.target.closest('[data-act="clear-recent"]')) { FK.recent.clear(); input.focus(); return; }   // the 'recent' event redraws the list
    const b = e.target.closest('.sr-item');
    if (b) go(b.dataset.key);
  });
  pane.addEventListener('keydown', e => {
    if (e.key === 'Escape') { e.preventDefault(); history.back(); return; }
    const items = [...bodyEl.querySelectorAll('.sr-item')];
    if (e.key === 'Enter' && e.target === input) {
      e.preventDefault();
      if (items.length) go(items[0].dataset.key);
    } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      const at = items.indexOf(document.activeElement);
      const next = e.key === 'ArrowDown' ? at + 1 : at - 1;   // from the input (-1): Down goes to the first result
      e.preventDefault();
      if (next < 0) input.focus();
      else if (next < items.length) items[next].focus();
    }
  });

  FK.search = { query, describe, go, label: key => { const d = describe(key); return d ? d.title : null; } };
  FK.on('pins', () => { if (!pane.hidden) render(); });
  FK.on('recent', () => { if (!pane.hidden && !tokens(input.value).length) render(); });
})();

// Brand Box Studio: a visual flow (L1 made of → L2 box type & design → L4 look & order → L3 material & size → review) on the left,
// the live 3D / dieline / spec / quotes and the running price on the right. Typing is the fallback: the
// "Describe it" box at the foot of every level (ask.js) handles what the tiles don't show.
import * as T from './track.js';                  // first: wraps fetch so every API call carries the visitor and session ids
import { api } from '../shared/api.js';
import { el, svg, inr, num, dims, store, readImage, canHover, isPhone, WA_SVG, sizeText, setTypedSource } from '../shared/util.js';
import { createBoxViewer, PRINT_DEFAULT } from '../shared/box3d.js';
import { drawBox, boxArtViewer } from '../shared/boxart.js';
let artViewer = null;
import { renderDieline, dielineStats, rigidParts } from '../shared/dieline.js';
import { quoteBreakdown, statusPill } from '../shared/quote-view.js';
import { notMadePill } from './ask.js';           // the same module the chat bar loads

window.__qsBooted = true;                     // index.html's boot guard: the module graph loaded
try { sessionStorage.removeItem('qs.boot.retry'); } catch { /* private mode */ }
const MKEY = 'snaplogo.brand.factory';
const BKEY = 'snaplogo.brand.brief.';          // old key (+ factory id) from when a reload restored the brief; cleared once
// /b/<slug> (window.QS_LINK from the server): one factory, no picker, the logo stays on the link
const LINK = window.QS_LINK || null;
// 22 Dec: /market/ (window.QS_MODE from the server): the same flow, no single factory; prices are the lowest across manufacturers,
// and the last step lists the manufacturers to ask. /brand/ and /b/<slug> are unchanged.
const MARKET = window.QS_MODE === 'market';
let FRAMED = false;
try { FRAMED = window.top !== window.self; } catch { FRAMED = true; }
// two paths: box-type (the brand knows the box) and product (it only knows what it ships: "Your box")
// (founder, 6 Dec: Made of first, box type and design as one step, Look & order before Material & size)
const BOX_LEVELS = [['L1', 'Made of'], ['L2', 'Box type & design'], ['L4', 'Look & order'], ['L3', 'Material & size'], ['review', 'Review']];
const PROD_LEVELS = [['P', 'Your box'], ['L4', 'Look & order'], ['L3', 'Board'], ['review', 'Review']];
let LEVELS = BOX_LEVELS;
function syncFlow() {
  const want = S.brief?.usecase ? PROD_LEVELS : BOX_LEVELS;
  if (want === LEVELS) return;
  const was = LEVELS[S.reached]?.[0];
  if (S.booted && S.trigger !== 'new_box') T.track('path_switch', { to: want === PROD_LEVELS ? 'product' : 'box', trigger: S.trigger || 'tap' },
    { path: want === PROD_LEVELS ? 'product' : 'box' });
  LEVELS = want;
  if (!LEVELS.some(l => l[0] === S.level)) S.level = want === PROD_LEVELS ? 'P' : (unlocked('L2') ? 'L2' : 'L1');
  const at = LEVELS.findIndex(l => l[0] === S.level);
  S.reached = Math.max(at, LEVELS.findIndex(l => l[0] === was), 0);
  askLevel(S.level);
}
const S = { need: {}, changes: {}, reached: 0, brief: null, cat: null, health: null, level: 'L1', focus: null, tab: 'preview', fam: null, des: null,
            showLess: false, sizeForm: false, live: false, landing: false };
setTypedSource(() => S.brief?.typed);          // UNITS_MATRIX U3: sizes show back exactly as the brand typed them
const $ = id => document.getElementById(id);
// What the page shows as chosen (founder, Dec: no default picks unless we are sure): a value the brand gave (a tap,
// the chat, its photo, or a rule that follows from them), or the only option there is. Our guesses (preset,
// suggested) still price the box behind the scenes and carry "★ Recommended", but nothing shows selected for them.
const SURE = ['user', 'chat', 'rules', 'image', 'photo'];
const sure = k => SURE.includes(S.brief?.fields?.[k]?.source);
function mine(list, key) {
  if (!Array.isArray(list)) return list;
  const one = list.filter(o => !o.soon && !o.unavailable).length === 1;
  return list.map(o => ({ ...o, current: !!o.current && (one || Object.keys(o.set || { [key]: 1 }).every(sure)) }));
}
// the choices each step asks, as drawn: {key: {label, picked, single, set}}; Continue waits until each is picked
function need(step, key, label, list) {
  const n = (S.need[step] ||= {});
  if (typeof list === 'function') { n[key] = { label, check: list, single: false, set: null }; return; }   // a typed value (the size)
  const live = (list || []).filter(o => !o.soon && !o.unavailable);
  if (!live.length) return;
  const cur = live.find(o => o.current);
  n[key] = { label, picked: !!cur, single: live.length === 1, set: live.length === 1 ? (live[0].set || { [key]: live[0].value }) : null };
}
let viewer, levelSeq = 0;
const mods = {};

async function call(path, { method = 'GET', body } = {}) {
  const r = await fetch(path, { method, headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined });
  let data = null;
  try { data = await r.json(); } catch { /* empty */ }
  if (!r.ok) { const e = new Error((data && data.error) || `Request failed (${r.status})`); e.status = r.status; e.data = data; throw e; }
  return data;
}

function toast(msg) {
  const t = el('div', { class: 'toast', role: 'status' }, msg);
  document.body.append(t);
  setTimeout(() => t.remove(), 3200);
}

// ---------------------------------------------------------------- ctx: what the level modules get
const ctx = {
  onAsked: () => renderAskRec(),
  get brief() { return S.brief; },
  sizeSure: () => ownSize(),                    // the size is the brand's own (dielines show measurements only then)
  get level() { return S.level; },
  get focus() { return null; },                   // the page scrolls to sections itself (modules don't)
  get viewer() { return viewer; },
  get design() { return S.designs?.[S.brief?.effective?.design] || null; },   // catalogue record: art_recipe, art_dims, name
  api: call, toast, inr, el, svg, courierLine, orderTotal: e => orderTotal(e),
  // the one tag for our picks: "★ Recommended · <reason>" (reason: 2-3 words from backend/reasons.py, or none)
  sure, mine, need, resetNeed: step => { S.need[step] = {}; },
  // the reason sits on its own line in the badge, so the badge never breaks mid-phrase (Dec 9)
  recTag: reason => el('span', { class: 'rec' + (reason ? ' why2' : '') }, el('span', { class: 'rl' }, '★ Recommended'), ...(reason ? [el('span', { class: 'rr' }, reason)] : [])),
  async set(updates, label, { source, ...extra } = {}) {
    const how = source || S.source || 'tap'; S.source = null;
    try {
      const r = await call(`/api/briefs/${S.brief.id}/config`, { method: 'POST', body: { set: updates || {}, lite: true, ...extra } });
      const prev = S.brief;
      S.brief = r.brief; S.live = false;
      choices(prev, S.brief, how);
      track(prev, S.brief, false);
      render();
      // 22 Dec (live check 22): Review's own redraw waits for every step's data; its price lines follow the pick meanwhile
      if (updates && 'quantity' in updates && S.level === 'review' && mods.look) mods.look.then(m => m.syncReviewQty?.(document.querySelector('#level .rv-root'), ctx)).catch(() => {});
      document.dispatchEvent(new CustomEvent('snaplogo:set', { detail: { updates } }));   // the chat clears a stale answer
      return S.brief;
    } catch (e) { toast(e.message); throw e; }
  },
  async clear(fields) { return ctx.set({}, null, { clear: fields }); },
  preview: (updates, tag) => livePreview(updates, 120, tag),
  endPreview: () => endPreview(),
  go: (level, focus, opts) => go(level, focus, opts),     // opts.from 'review': that step shows "Back to review"
  // Review's Send and its headline price, for the phone bar and the right pane (both redraw: one price on Review)
  sendReady: st => { S.send = st; if (S.level === 'review') renderEstimate(); },
  openSheet: (tab, full) => openSheet(tab, full),
  isPhone, canHover, shortName: () => shortName(S.brief), market: MARKET,
  // the chosen design as the hero draws it: closed, real outside size, board or print colour, logo on the lid
  artFor: () => {
    const b = S.brief, eff = b.effective, g = b.geometry, d = eff.design && S.designs?.[eff.design];
    if (!g) return null;
    const printed = eff.print_look && eff.print_look !== 'none', feats = eff.features || [];
    const sized = ownSize();                      // our guessed size: no measurements on the picture
    return { name: d?.name || null, inner: sized ? g.inner_mm : null, outer: g.outer_mm, style: eff.style || 'mailer',
      art: d ? { ...d.art_recipe, closed: true, window: feats.includes('window') || d.art_recipe.window, handle: feats.includes('handle_holes') || d.art_recipe.handle } : null,
      opts: { colour: boxColour(b), logo: printed ? b.assets.logo : null, logoText: printed && !b.assets.logo ? 'YOUR LOGO' : null,
        finish: printed ? (eff.finish || 'none') : 'none', sw: 0.32 + (g.caliper_mm || 3) * 0.07, title: d?.name },
      box3d: { style: eff.style || 'mailer', dims: g.outer_mm, labelDims: g.inner_mm, hideLabels: !sized, colour: boxColour(b), logo: b.assets.logo || null,
        look: eff.print_look || 'none', finish: eff.finish || 'none', features: feats, flute: eff.flute, caliper: g.caliper_mm } };
  },
  pickPhoto: () => loadMod('ask').then(m => m?.pickPhoto?.()),
  leaveProduct: async () => {                     // "Pick a box type instead": the answers stay on the brief
    try {
      const r = await call(`/api/briefs/${S.brief.id}/product`, { method: 'DELETE' });
      const prev = S.brief;
      S.brief = r.brief; S.des = null;
      S.trigger = 'box_instead'; choices(prev, S.brief, 'tap');
      syncFlow(); S.trigger = null; S.level = 'L2'; S.reached = 1;
      render();
    } catch (e) { toast(e.message); }
  },
  refresh: async (brief, why, how) => {           // how: 'undo', 'send'… when it isn't the chat                // the chat's way in: its changes get marked on the page
    const prev = S.brief;
    S.brief = brief || await api.brief(S.brief.id); S.des = null;
    S.trigger = how || (why === 'from your photo' ? 'photo' : why === 'from your chat' ? 'text' : 'chat');
    choices(prev, S.brief, S.trigger === 'photo' ? 'photo' : S.trigger === 'text' ? 'chat' : S.trigger);
    // a fresh setup (a new product or path) marks nothing — Your box shows "From your photo" tags itself;
    // an update to what is already on screen marks each changed control with its reason
    track(prev, S.brief, (prev?.usecase?.id || null) === (S.brief.usecase?.id || null), why);
    // a box the chat named (no tile tapped): the same typical assumptions a design tap makes (1,000 boxes, the
    // purpose's print look), so the steps before Review show a price. Our assumption, not a chat change: no marker.
    const e2 = S.brief.effective;
    if (e2.design && !S.brief.usecase && (!e2.quantity || (!e2.print_look && !e2.print_method))) {
      try {
        S.brief = (await call(`/api/briefs/${S.brief.id}/config`, { method: 'POST',
          body: { set: {}, lite: true, assume: typicalFill({ dims: [250, 180, 80] }, {}) } })).brief;
      } catch { /* the price waits for the next choice */ }
    }
    render();
    S.trigger = null;
  },
  setBrief: brief => {                            // a tap that went through its own endpoint (e.g. "Your box")
    const prev = S.brief;
    S.brief = brief; S.des = null; S.live = false;
    choices(prev, S.brief, 'tap');
    track(prev, S.brief, false);
    render();
    document.dispatchEvent(new CustomEvent('snaplogo:set', { detail: {} }));
  },
  pickLogo: () => $('logoFile').click(),
  onLeave: fn => { S.leave = fn; },
  flash: fields => { S.flash = { fields: new Set(fields), at: Date.now() }; renderLevelStripOnly(); },
  // after the chat changed something: completing the open step moves on; anything else just lights its row
  // after a chat change. One change elsewhere: no scroll (the stepper dot and a "↓ section" button show where).
  // A change that completes the active step, or changes across 2+ steps (a setup): one smooth scroll.
  afterChat: (fields, goTo) => {
    const set = new Set(fields || []);
    if (set.size) chatFlash(set);
    const via = { via: 'chat_jump' };
    // the first page: something was understood -> the steps open on the first one still waiting on the brand
    // (nothing understood, or a photo still asking "Which one?": the page stays, with the answer under the box)
    if (S.landing) return set.size || goTo?.level ? go(firstMissing(), null, { via: 'describe' }) : undefined;
    if (goTo?.level && goTo.level !== S.level) {
      const order = LEVELS.map(l => l[0]), gap = firstMissing();
      const far = order.indexOf(goTo.level) > order.indexOf(gap) && order.indexOf(gap) > order.indexOf(S.level);
      return far ? go(gap, null, via) : go(goTo.level, goTo.focus, via);
    }
    // step 1: the chat's material (or a box it named) moves on to step 2. On step 2 a design the chat picked stays
    // in view (no jump past it): the answer line and its Undo stay with the card it lit up.
    if (S.level === 'L1' && ['material', 'family', 'design'].some(k => set.has(k)) && unlocked('L2')) return go('L2', null, via);
    if (S.level === 'L2' && set.has('design')) return;
    const lv = [...new Set([...set].map(levelOf).filter(Boolean))];
    if (lv.length > 1) {
      const first = LEVELS.map(l => l[0]).find(k => lv.includes(k));
      if (first) go(first, null, via);
    }
  },
  // steps with changes the brand hasn't seen yet and that are off screen (for the answer line's "↓ Step")
  offscreenChanges: () => {
    const host = $('level'), out = [];
    for (const [k] of LEVELS) {
      if (!Object.entries(S.changes).some(([f, c]) => !c.seen && levelOf(f) === k)) continue;
      const sec = document.getElementById('sec-' + k);
      if (!sec) continue;
      const r = sec.getBoundingClientRect(), hr = host.getBoundingClientRect();
      if (r.bottom < hr.top + 40 || r.top > hr.bottom - 40) out.push({ level: k, label: secTitle(k) });   // "Board" on the product path (QA B8)
    }
    return out;
  },
  // the next thing to settle, for the chat's "Next:" hint
  nextHint: () => {
    const e = S.brief.estimate || {}, rg = e.range;
    const where = { design: ['L2', null, 'pick a design'], size: ['L3', 'size', 'confirm the size'], quantity: ['review', 'quantity', 'pick how many'],
                    print: ['L4', 'look', 'choose the print'], board: ['L3', 'ply', 'confirm the board'] };
    const p = rg && !rg.final ? rg.pending.find(x => where[x] && unlocked(where[x][0])) : null;
    if (p) return { label: where[p][2], level: where[p][0], focus: where[p][1] };
    return unlocked('review') && S.level !== 'review' ? { label: 'review and send', level: 'review' } : null;
  },             // a level saves half-entered values before the brand moves on
  focusAsk: (text, pulse) => {                 // put the cursor in the bar, optionally with a starter; pulse it once
    const i = document.querySelector('#askdock textarea, #askdock input[type=text], #askdock input:not([type])');
    if (!i) return;
    if (text != null) { i.value = text; i.dispatchEvent(new Event('input')); }
    i.focus();
    const f = i.closest('.ak-form');
    if (pulse && f) { f.classList.remove('pulse'); void f.offsetWidth; f.classList.add('pulse'); }
  },
};
window.__studio = ctx;                       // handy when debugging in the console

// the chat changed something: the 3D thumbnail (phone bar) and the 3D stage (desktop) flash, and so does the head of each
// step it changed (the changed controls carry their own outline marker from track()). Reuses thumbPulse and .flash.
function chatFlash(fields) {
  thumbPulse = Date.now() + 1300; renderBar();
  S.flash = { fields: new Set(fields), at: Date.now() };          // a step head drawn from now on flashes too (sechead())
  const again = (n, cls) => { if (!n) return; n.classList.remove(cls); void n.offsetWidth; n.classList.add(cls); };
  again(document.querySelector('#tab-preview .stage'), 'chatflash');
  for (const k of new Set([...fields].map(levelOf).filter(Boolean))) again(document.querySelector(`#sec-${k} .sechead`), 'flash');
}

// ---------------------------------------------------------------- the brief in the URL (#b=<id>&L3/size) and on the device
// Founder (6 Dec): a refresh starts a NEW box, as before. The brief id is no longer kept in the URL or on the device;
// only an explicit ?brief=<id> link opens an existing brief.
function hashFor(level, focus) {
  return `#${level}${focus ? '/' + focus : ''}`;
}
function parseHash() {
  const out = { b: null, path: [] };
  for (const part of (location.hash || '').slice(1).split('&')) {
    if (part.startsWith('b=')) out.b = decodeURIComponent(part.slice(2));
    else if (part) out.path = part.split('/');
  }
  return out;
}
// a refresh still starts a new box, but the one it replaced is offered back on the first page ("Your earlier box"),
// as "New box" does (QA, 9 Dec: a reload on a phone lost the box with no way back)
const CUR_KEY = 'snaplogo.current';
function remember(_level) { try { if (S.brief?.id) sessionStorage.setItem(CUR_KEY, S.brief.id); } catch { /* private mode */ } }
async function keepLastBox() {
  let id = null;
  try { id = sessionStorage.getItem(CUR_KEY); } catch { return; }
  if (!id) return;
  try {
    const b = await api.brief(id);
    if (MARKET ? b?.market : b?.maker?.id === S.maker) keepBox(b);
  } catch { /* gone: nothing to offer */ }
}
function forgetSaved() {                      // one-time clean-up of the old "reload restores" keys
  try { Object.keys(localStorage).filter(k => k.startsWith(BKEY)).forEach(k => localStorage.removeItem(k)); } catch { /* private mode */ }
}
// Moving between steps replaces the history entry instead of adding one (QA 10 Dec): a buyer from an Instagram or
// WhatsApp link who presses Back to leave walked back through every step first ("Viewed Box type & design",
// "Viewed Made of", then left), which looked like the page resetting. Only a new box adds an entry, so Back from
// it still returns to the earlier box (popstate, QA 6); steps move with the stepper and Continue.
function setHash(level, focus, push) {
  history[push ? 'pushState' : 'replaceState']({ level, brief: S.brief?.id }, '', hashFor(level, focus));
  remember(level);
}

// ---------------------------------------------------------------- boot
async function init() {
  try {
    [S.cat, S.health] = await Promise.all([api.catalog(), api.health()]);
  } catch {
    $('level').replaceChildren(retryBox('Couldn\'t reach the studio. Check your connection.', () => location.reload()));
    return;
  }
  viewer = createBoxViewer($('preview3d'), { labels: true, toScale: true });
  try { S.designs = Object.fromEntries((await call('/api/designs')).designs.map(d => [d.code, d])); } catch { S.designs = {}; }
  $('artToggle').querySelectorAll('button').forEach(x => x.addEventListener('click', () => {
    S.artOpen = x.dataset.v === 'open'; renderPreview(S.brief);
    T.track('view', { art_open: S.artOpen });
  }));
  S.makers = MARKET ? [] : await api.makers().catch(() => []);      // market: no factory is picked
  const qs = new URLSearchParams(location.search);
  const want = LINK?.maker || qs.get('maker') || store(MKEY);
  S.maker = MARKET ? null : (S.makers.find(m => m.id === want) || S.makers[0] || {}).id || null;
  if (LINK || MARKET) document.documentElement.classList.add('locked');   // the factory picker hides (brand.css)
  if (MARKET) document.documentElement.classList.add('market');
  drawFactoryHead();
  if (!MARKET) {
    $('factory').replaceChildren(...S.makers.map(m => el('option', { value: m.id, selected: m.id === S.maker }, m.name)));
    $('factory').addEventListener('change', switchFactory);
  }
  // the brief: only an explicit ?brief=<id> link reopens one; a refresh (or #b= from older links) starts fresh
  forgetSaved();
  const hp = parseHash();
  const id = qs.get('brief');
  if (id) { try { S.brief = await api.brief(id); } catch { S.brief = null; } }
  if (S.brief?.maker && LINK && S.brief.maker.id !== LINK.maker) S.brief = null;   // a link stays on its own factory
  if (MARKET && S.brief && !S.brief.market) S.brief = null;                        // a factory's box does not open in the marketplace
  if (S.brief?.maker && !MARKET) { S.maker = S.brief.maker.id; $('factory').value = S.maker; }
  if (!S.brief) { await keepLastBox(); await newBrief(); }
  await loadMadeOf();                                           // which materials this factory makes (step 1)
  let h = id ? hp.path : (hp.path[0] === 'd' ? hp.path : []);   // a fresh box opens on step 1 (step 2 at a one-material factory)
  if (!id && S.level === 'L1') S.level = startLevel();
  syncFlow();
  T.setContext(() => ({ brief_id: S.brief?.id, step: S.level, path: S.brief?.usecase ? 'product' : 'box' }));
  T.sessionStart({ brief_id: S.brief.id });
  if (LEVELS.some(l => l[0] === h[0]) && unlocked(h[0])) { S.level = h[0]; S.focus = h[1] || null; }
  syncFlow();
  S.reached = Math.max(0, LEVELS.findIndex(l => l[0] === S.level));
  const code = qs.get('d') || (h[0] === 'd' ? h[1] : null);     // deep link to a design: ?d=0427
  if (id || code) S.landing = false;                            // a link to a brief or a design skips the first page
  bind();
  setHash(S.level, null);
  S.booted = true;
  document.body.classList.remove('booting');        // the first page is ready: no blank page with a stray "New box"
  if (code) await chooseDesign(code, true);
  else render();
  stepSeen(S.level, h[0] || code ? 'deeplink' : 'load');
  setInterval(poll, 6000);
}

// boxes set aside with "New box" this visit: the first page offers them back (QA 6: "This one stays saved" led nowhere)
const BOXES_KEY = 'snaplogo.boxes';
const savedBoxes = () => { try { return JSON.parse(sessionStorage.getItem(BOXES_KEY) || '[]'); } catch { return []; } };
function keepBox(b) {
  if (!b?.id || !entered(b)) return;               // an untouched box isn't worth offering back
  const name = (b.fields?.design?.text || b.fields?.family?.text || b.fields?.product_name?.value || 'Your box').replace(/ \(FEFCO [^)]*\)/, '');
  const d = b.effective?.inner_dims, own = ['user', 'chat', 'image', 'photo'].includes(b.fields?.inner_dims?.source);
  const size = d && own ? ` · ${sizeText(d)}` : '';
  const list = [{ id: b.id, label: name + size, at: Date.now() }, ...savedBoxes().filter(x => x.id !== b.id)].slice(0, 5);
  try { sessionStorage.setItem(BOXES_KEY, JSON.stringify(list)); } catch { /* private mode */ }
}
async function openBrief(id, lv) {
  let b;
  try { b = await api.brief(id); } catch { toast('Couldn\'t open that box'); return; }
  if (S.brief?.id !== b.id) keepBox(S.brief);
  S.brief = b; S.tab = 'preview'; S.des = null; S.changes = {};
  S.landing = false; S.l1Shut = true;
  await loadMadeOf();
  syncFlow();
  S.level = lv && lv !== 'L1' && unlocked(lv) ? lv : firstMissing();
  if (S.level === 'L1') S.landing = !S.brief.usecase;
  S.reached = Math.max(0, LEVELS.findIndex(l => l[0] === S.level), LEVELS.findIndex(l => l[0] === firstMissing()));
  S.focus = null;
  render(); askLevel(S.level);
}

async function newBrief() {
  keepBox(S.brief);
  S.brief = await call('/api/briefs', { method: 'POST', body: { session: T.ids.session, ...(MARKET ? { market: true } : { maker: S.maker }),
    ...(LINK ? { link: LINK.slug, via: LINK.via } : {}) } });
  S.level = startLevel(); S.focus = null; S.tab = 'preview'; S.des = null; S.changes = {};
  S.landing = true; S.l1Shut = false;             // a new box opens on the first page: describe it, or pick a material
  // the record of what they asked stays: it names its own box (asked.brief), so a new box asks again, and the box it
  // belongs to keeps its photo and "what we got" when it is opened again (QA 9 Dec: reopened after a reload, it had lost them)
  S.reached = Math.max(0, BOX_LEVELS.findIndex(l => l[0] === S.level));
  remember(S.level);
}

// Step 1 (Made of): the factory's materials, from /families (made_of: the switch at a 2+ material factory; single:
// the one material, pre-chosen). Kept per factory; step 1 and 2 re-read it when they draw.
async function loadMadeOf() {
  try { S.fam = await families(); } catch { S.fam = null; }
}
const singleMaterial = () => (S.fam && !S.fam.made_of ? S.fam.single || null : null);
// a fresh box opens on step 1, or on step 2 where the factory makes one material (step 1 shows done)
const startLevel = () => (singleMaterial() ? 'L2' : 'L1');
// the material the brand chose (a tap on step 1 or on Material & size, their chat words, their photo), or the
// factory's only one; never our own guess
function chosenMaterial() {
  const f = S.brief?.fields?.material;
  if (f && !['preset', 'suggested'].includes(f.source)) return { value: f.value, label: MATERIAL_LABEL[f.value] || f.text || f.value };
  return singleMaterial();
}
const MATERIAL_LABEL = { corrugated: 'Corrugated', carton: 'Mono carton', rigid: 'Rigid' };

// the top bar is the factory's own: its logo (set in admin) and name; its initials where it has no logo yet
const initials = n => String(n || '?').split(/\s+/).filter(Boolean).slice(0, 2).map(w => w[0].toUpperCase()).join('');
function drawFactoryHead() {
  if (MARKET) {                                    // 22 Dec: market: Snaplogo only, no factory logo, rating or GSTIN
    $('fmark').replaceChildren(el('span', {}, 'S')); $('fmark').classList.remove('img');
    $('fname').textContent = 'Snaplogo';
    document.querySelector('.top .logo')?.setAttribute('aria-label', 'Snaplogo box studio');
    return;
  }
  const m = S.makers.find(x => x.id === S.maker) || (LINK ? LINK : null);
  const name = m?.name || '';
  $('fmark').replaceChildren(m?.logo ? el('img', { src: m.logo, alt: '' }) : el('span', {}, initials(name)));
  $('fmark').classList.toggle('img', !!m?.logo);
  $('fname').textContent = name;
  document.querySelector('.top .logo')?.setAttribute('aria-label', name ? `${name} box studio` : 'Box studio');
  drawFactoryInfo(m);
}

// Beside the name: where the factory is, its Google rating (entered by Snaplogo's admin) and its GSTIN, each only
// when saved. Inline on wide screens; below 1100 px a "★ 4.6 · Peenya ▾" summary opens them in a small panel.
function drawFactoryInfo(m) {
  $('finfo')?.remove();
  if (!m) return;
  const place = [...new Set([m.area, m.city].filter(Boolean))].join(', ');
  const g = m.google;
  const pin = svg('svg', { viewBox: '0 0 16 16', width: 13, height: 13, 'aria-hidden': 'true' },
    svg('path', { d: 'M8 15s5-4.6 5-8.6A5 5 0 0 0 3 6.4C3 10.4 8 15 8 15z', fill: 'none', stroke: 'currentColor', 'stroke-width': 1.5 }),
    svg('circle', { cx: 8, cy: 6.4, r: 1.8, fill: 'currentColor' }));
  const rating = g && [el('b', { class: 'fstar' }, `★ ${g.rating.toFixed(1)}`), g.reviews ? ` (${num(g.reviews)})` : '', ' on Google'];
  const items = [
    place && el('span', { class: 'fitem floc' }, pin, place),
    g && (g.url ? el('a', { class: 'fitem frate', href: g.url, target: '_blank', rel: 'noopener noreferrer',
      title: 'Google rating · opens Google Maps' }, rating) : el('span', { class: 'fitem frate' }, rating)),
    m.gstin && el('span', { class: 'fitem fgst' }, 'GSTIN ', el('span', { class: 'mono' }, m.gstin)),
  ].filter(Boolean);
  if (!items.length) return;
  const sum = el('button', { type: 'button', class: 'fsum', 'aria-expanded': 'false', 'aria-controls': 'fdet',
    'aria-label': `About ${m.name || 'this factory'}` },
    g && el('b', {}, `★ ${g.rating.toFixed(1)}`), el('span', { class: 'fsarea' }, [g && ' · ', m.area || m.city || 'Details']),
    el('i', { 'aria-hidden': 'true' }, '▾'));
  const box = el('div', { class: 'finfo', id: 'finfo' }, sum, el('div', { class: 'fdet', id: 'fdet' }, items));
  sum.addEventListener('click', e => {
    e.stopPropagation();
    const open = box.classList.toggle('open');
    sum.setAttribute('aria-expanded', String(open));
    if (open) T.track('view', { factory_info: true });
  });
  document.querySelector('.top .logo')?.after(box);
}
document.addEventListener('click', e => {           // a tap outside closes the factory details
  const box = $('finfo');
  if (box?.classList.contains('open') && !box.contains(e.target)) {
    box.classList.remove('open'); box.querySelector('.fsum')?.setAttribute('aria-expanded', 'false');
  }
});

async function switchFactory(e) {
  T.track('factory_switch', { from: S.maker, to: e.target.value });
  S.maker = e.target.value;
  store(MKEY, S.maker);
  drawFactoryHead();
  // the server drops the material, box type and design this factory can't make (server.fit_to_maker); the product
  // path re-picks its box for the new factory. The brand lands on the earliest step left to choose.
  try {
    S.brief = await api.briefPatch(S.brief.id, { maker_id: S.maker });
    if (S.brief.usecase) S.brief = (await call(`/api/briefs/${S.brief.id}/product`, { method: 'POST', body: {} })).brief;
  } catch (err) { toast(err.message); }
  S.des = null; S.changes = {};
  await loadMadeOf();
  syncFlow();
  if (!unlocked(S.level)) {
    S.level = LEVELS.filter(l => unlocked(l[0])).pop()[0];          // L1 without a material, L2 without a design
    S.reached = LEVELS.findIndex(l => l[0] === S.level);
    S.pendingScroll = { level: S.level };
  }
  setHash(S.level, null);
  render();
}

function bind() {
  document.querySelectorAll('.tabs button').forEach(b => b.addEventListener('click', () => {
    if (S.tab !== b.dataset.tab) T.track('view', { tab: b.dataset.tab });
    S.tab = b.dataset.tab; renderStudio();
  }));
  // "New box": an in-page confirm (a native confirm() is blocked or looks foreign inside the snaplogo.in iframe)
  $('newBrief').addEventListener('click', async e => {
    if (!await confirmIn(e.currentTarget, 'Start a new box? This one stays saved.', 'Start a new box')) return;
    try { await newBrief(); } catch (err) { toast(err.message); return; }
    T.track('view', { new_box: true });
    S.trigger = 'new_box'; syncFlow(); S.trigger = null;
    setHash(S.level, null, true); render(); askLevel(S.level); stepSeen(S.level, 'new_box');
  });
  // the logo: inside the iframe or on a factory's link it never navigates away (that would drop the box); it goes to the top
  document.querySelector('.top .logo')?.addEventListener('click', e => {
    if (!LINK && !FRAMED) return;
    e.preventDefault();
    $('level').scrollTo({ top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  });
  $('closeStudio').addEventListener('click', closeSheet);
  $('sheetBg').addEventListener('click', closeSheet);
  $('logoFile').addEventListener('change', async e => {
    const f = e.target.files[0]; e.target.value = '';
    if (!f) return;
    try {
      const img = await readImage(f, 800);
      S.brief = await api.briefPatch(S.brief.id, { logo: img.data_url });
      T.track('logo_upload', { kb: Math.round((img.data_url?.length || 0) * 0.75 / 1024) });
      colourFor = null; render(); toast('Logo added to your box');
    } catch (err) { toast(err.message); }
  });
  addEventListener('popstate', e => {
    const lv = e.state?.level;
    if (e.state?.brief && S.brief && e.state.brief !== S.brief.id) { openBrief(e.state.brief, lv); return; }   // Back to the earlier box (QA 6)
    if (lv && unlocked(lv)) {
      S.landing = lv === 'L1' && !S.brief?.usecase;   // back to step 1: the first page
      if (!S.landing && lv !== 'L1') S.l1Shut = true;
      S.level = lv; S.focus = null; render(); askLevel(lv); stepSeen(lv, 'back_button');
    }
  });
  addEventListener('keydown', e => { if (e.key === 'Escape') { closeDrawer(); closeSheet(); } });
  bindKeyboard();
  // crossing the phone width (a turned tablet, a narrowed window): the open sections follow the new layout. On a phone
  // only the step in hand is open; without this, steps opened at desktop width stayed open under it, and the stepper
  // and the bottom bar named step 4 while Review was on screen (QA 23)
  matchMedia('(max-width: 767px)').addEventListener('change', () => {
    if (!S.brief || S.landing) return;
    S.pendingScroll = { level: S.level };
    render();
  });
}

// ---------------------------------------------------------------- the phone keyboard (research/mobile fix 3)
// A step's own field has the keyboard: the chat bar folds to a one-line pill and the bottom bar steps aside, the
// field scrolls into view above them, and the scroll spy ignores the resize (it used to jump steps).
function bindKeyboard() {
  const host = $('level');
  const isField = t => t?.matches?.('input:not([type=range]):not([type=file]):not([type=checkbox]):not([type=radio]), textarea, select');
  let blurT = 0;
  const reveal = t => {
    if (!t || !t.isConnected || !host.contains(t)) return;
    const r = t.getBoundingClientRect(), hr = host.getBoundingClientRect();
    const vv = window.visualViewport, bar = document.body.classList.contains('on-review') ? $('mbar')?.offsetHeight || 0 : 0;
    const bottom = Math.min(hr.bottom, vv ? vv.offsetTop + vv.height - bar : hr.bottom) - 12;   // above Review's bar too
    if (r.bottom > bottom || r.top < hr.top + 8) {
      S.lockActive = Date.now();
      host.scrollTop += r.bottom > bottom ? r.bottom - bottom + 24 : r.top - hr.top - 24;
    }
  };
  document.addEventListener('focusin', e => {
    if (!isPhone() || !isField(e.target)) return;
    clearTimeout(blurT);
    // the chat box itself is not a step field: folding it to its pill hid the very box being typed in (QA, 9 Dec:
    // tapping "describe your box" on a phone showed the camera pill and the brand could not type)
    const inStep = host.contains(e.target) && !e.target.closest('.ak');
    document.body.classList.add('kb');
    document.body.classList.toggle('kb-step', inStep);
    if (inStep) { S.lockActive = Date.now(); setTimeout(() => reveal(e.target), 320); }
  });
  document.addEventListener('focusout', () => {
    clearTimeout(blurT);
    blurT = setTimeout(() => { if (!isField(document.activeElement)) document.body.classList.remove('kb', 'kb-step'); }, 120);
  });
  // the keyboard's height over the page (iOS and Chrome's default only shrink the visual viewport): Review's bar
  // rides on top of it, so "WhatsApp <factory> →" stays in reach while a quantity is typed (founder, Dec 9)
  const lift = () => {
    const vv = window.visualViewport;
    const h = vv ? Math.max(0, Math.round(innerHeight - vv.height - vv.offsetTop)) : 0;
    document.documentElement.style.setProperty('--kb-lift', h + 'px');
  };
  window.visualViewport?.addEventListener('resize', lift);
  window.visualViewport?.addEventListener('scroll', lift);
  let rt = 0;
  const onResize = () => {
    S.lockActive = Date.now();                     // a resize is not the brand scrolling to another step
    clearTimeout(rt);
    rt = setTimeout(() => { S.lockActive = Date.now(); reveal(document.activeElement); }, 180);
  };
  window.visualViewport?.addEventListener('resize', onResize);
  addEventListener('resize', onResize);
}

// Step 2 opens once the material is settled (the brand chose one, or the factory makes only one), or the brief already
// has a box (a chat answer, a ?d= link, "Pick a box type instead" from the product path). Later steps need a design.
function unlocked(level) {
  const eff = S.brief?.effective || {};
  if (level === 'L1') return true;
  if (level === 'P') return !!S.brief?.usecase;
  if (level === 'L2') return !!(chosenMaterial() || eff.family || eff.design);
  return !!eff.design;
}

async function go(level, focus = null, opts = {}) {
  if (opts?.from === 'review' && level !== 'review') S.backTo = level;
  else if (level !== S.backTo) S.backTo = null;
  if (S.leave && level !== S.level) {
    const f = S.leave; S.leave = null;
    try { await f(); } catch { /* keep going: the value stays editable on that step */ }
  }
  syncFlow();
  if (!unlocked(level)) { toast(level === 'L2' ? 'Pick what it\'s made of first' : 'Pick a design first'); return; }
  // Review needs the brand's own size (box path): any way there (Continue, Next, Review and send, a chat or photo
  // jump) stops on Material & size first (founder, 7 Dec: a photo without a size went straight to Review)
  if (level === 'review' && !S.brief?.usecase && !ownSize()) {
    toast('Add your box size first');
    level = 'L3'; focus = 'size';
  }
  if (level === 'L1' && !S.brief?.usecase) {      // step 1 is the first page (founder, 7 Dec): picks stay as they are
    if (S.landing) return;
    S.landing = true; S.focus = null; spy?.disconnect();
    stepSeen('L1', opts?.via || 'nav');
    setHash('L1', null); closeDrawer(); render(); askLevel('L1');   // the describe box shows again
    return;
  }
  const fromLanding = S.landing;
  if (fromLanding) { S.landing = false; S.l1Shut = true; T.track('view', { landing: opts?.via === 'describe' ? 'describe' : 'material' }); }
  const was = S.level;
  S.level = level; S.focus = focus;
  stepSeen(level, opts?.via || (opts?.from === 'review' ? 'review_value' : 'nav'));
  setHash(level, focus);
  closeDrawer();
  const idx = LEVELS.findIndex(l => l[0] === level);
  const reopen = level === 'L1' && (singleMaterial() || S.l1Shut) && !document.querySelector('#sec-L1.open');   // one material: step 1 opens on a tap
  if (fromLanding || idx > S.reached || reopen || (folding() && (was !== level || !document.querySelector(`#sec-${level}.open`)))) {
    // a step not reached yet opens (earlier steps stay open); on a phone only the step in hand is open
    S.reached = Math.max(S.reached, idx);
    S.pendingScroll = { level, focus };
    render();
    return;
  }
  renderStepper();
  renderEstimate();
  drawBackPill();
  scrollToSection(level, focus);
}

// "Back to review": on the step a Review value jumped to, until the brand leaves that step or returns
function drawBackPill() {
  document.querySelectorAll('#level .backpill').forEach(n => n.remove());
  const sec = S.backTo && document.getElementById('sec-' + S.backTo);
  if (!sec || !sec.classList.contains('open')) return;
  sec.prepend(el('button', { type: 'button', class: 'backpill', onclick: () => { T.track('view', { back_to_review: true }); go('review', null, { via: 'back_to_review' }); } }, '↓ Back to review'));
}
function leftBackTo() {                            // the step the pill sits on has scrolled out of view
  const sec = S.backTo && document.getElementById('sec-' + S.backTo);
  if (!sec) return true;
  const r = sec.getBoundingClientRect(), hr = $('level').getBoundingClientRect();
  return r.bottom < hr.top + 40 || r.top > hr.bottom - 40;
}

// Phone: one decision per screen. Only the step in hand is open; steps before it fold to one line (tap to change).
const folding = () => isPhone();

// "moving ahead": one smooth scroll so the step's header sits just under the stepper
function scrollToSection(level, focus) {
  const host = $('level'), sec = document.getElementById('sec-' + level);
  if (!sec) { S.pendingScroll = { level, focus }; return; }
  const target = (focus && sec.querySelector(`[data-key="${focus}"]`)) || sec;
  const top = target.getBoundingClientRect().top - host.getBoundingClientRect().top + host.scrollTop - (target === sec ? 6 : 80);
  S.lockActive = Date.now();                       // don't let the scroll spy fight the scroll we started
  askLevel(level);                                 // the chat hint follows the step we move to
  host.scrollTo({ top: Math.max(0, top), behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  sec.classList.remove('arrive'); void sec.offsetWidth; sec.classList.add('arrive');
}

async function poll() {
  if (document.hidden || !S.brief) return;
  const waiting = (S.brief.quotes || []).some(q => q.status === 'estimate' || q.status === 'needs_review');
  if (!waiting) return;
  try {
    const b = await api.brief(S.brief.id);
    const before = JSON.stringify(S.brief.quotes.map(q => [q.id, q.status]));
    if (JSON.stringify(b.quotes.map(q => [q.id, q.status])) !== before) {
      S.brief = b; render();
      toast('Your factory replied: see Quotes');
    }
  } catch { /* offline */ }
}

// ---------------------------------------------------------------- render
function render() {
  syncFlow();
  applyLanding();
  renderStepper();
  renderLevel();
  renderStudio();
  renderAsk();
  renderAskRec();
  logoColour();
}

// what the brand typed or sent as a photo, pinned under the steps once it has gone through (founder, Dec): they see
// what we took from it and fill the rest below; the chat bar is gone for the session (ask.js askedRecord)
function renderAskRec() {
  const host = $('askrec');
  let r = null;
  try { r = JSON.parse(sessionStorage.getItem('snaplogo.asked') || 'null'); } catch { /* private mode */ }
  // shown on the steps after a description; not on Review, where the order is laid out in full (QA 11)
  if (!r || r.brief !== S.brief?.id || S.landing || S.level === 'review') { host.hidden = true; host.replaceChildren(); return; }
  host.hidden = false;
  const pic = r.imgs?.length > 1 ? 'Your photos' : 'Your photo';
  const said = r.text ? `“${r.text}”` : r.imgs?.length ? (r.line ? `${pic}: ${r.line.replace(/ · like your photo$/, '')}` : pic) : 'Your request';
  const eff = S.brief.effective || {};
  const inch = d => sizeText(d);                  // in the unit they size in (QA 20)
  const own = k => ['user', 'chat', 'rules', 'image', 'photo'].includes(S.brief.fields?.[k]?.source);
  const dims = own('inner_dims') ? eff.inner_dims : own('product_dims') ? eff.product_dims : S.brief.usecase ? eff.product_dims : eff.inner_dims;
  // [label, what we got (null: still to pick), the step it lives on]
  const rows = [
    ['Material', chosenMaterial()?.label || null, S.brief.usecase ? 'L3' : 'L1'],   // product path: on Board
    ['Box', sure('design') ? (fieldText('design') || eff.design).replace(/ \(FEFCO [^)]*\)/, '')
      : sure('family') ? S.cat.enums.family?.[eff.family] || eff.family : null, S.brief.usecase ? 'P' : 'L2'],
    ['Size', dims && ownSize() ? inch(dims) : null, S.brief.usecase ? 'P' : 'L3'],
    ['Quantity', sure('quantity') && eff.quantity ? `${Number(eff.quantity).toLocaleString('en-IN')} boxes` : null, 'review'],
    ['Print', sure('print_look') ? ({ none: 'Plain', logo: 'Logo print', full: 'Full colour' })[eff.print_look] || null : null, 'L4'],
    ['Board', sure('ply') ? `${eff.ply}-ply` : null, 'L3'],
  ].filter(([k]) => !(k === 'Board' && ['card', 'rigid'].includes(S.brief.made_of?.route)));
  const chip = ([k, v, lv]) => el('button', { type: 'button', class: 'ar-chip' + (v ? ' got' : ' todo'),
    title: v ? `Change ${k.toLowerCase()}` : `Pick ${k.toLowerCase()}`, onclick: () => go(lv, null, { via: 'asked_chip' }) },
    v ? [el('i', { 'aria-hidden': 'true' }, '✓'), v] : [el('i', { 'aria-hidden': 'true' }, '•'), k]);
  // "Still to pick" only what has no value yet: a pick of ours that is priced is not waiting on the brand (QA 11);
  // a box type settles the material ("shipping carton" is corrugated: step 1 shows done, QA 9 Dec)
  const has = { Material: eff.material || S.brief.made_of || eff.family, Box: eff.design || eff.family, Size: eff.inner_dims,
    Quantity: eff.quantity, Print: eff.print_look, Board: eff.ply };
  const got = rows.filter(x => x[1]), todo = rows.filter(x => !x[1] && !has[x[0]]);
  host.replaceChildren(...[
    r.imgs?.length ? el('span', { class: 'ar-pics' }, r.imgs.map(src => el('img', { src, alt: 'Your photo' }))) : null,
    el('div', { class: 'ar-txt' },
      el('span', { class: 'ar-k' }, 'Here\'s what we got from you'),
      el('b', { class: 'ar-said', title: r.text || null }, said),
      el('div', { class: 'ar-chips' }, ...got.map(chip),
        todo.length ? el('span', { class: 'ar-left' }, 'Still to pick:') : null, ...todo.map(chip)),
      r.no ? el('div', { class: 'ar-no' }, notMadePill(el, r.no)) : null)].filter(Boolean));   // what they asked for and this factory doesn't make
}

const fieldText = k => S.brief.fields[k]?.text;
function stepPick(level) {
  const eff = S.brief.effective;
  if (!unlocked(level)) return null;
  if (level === 'L1') return chosenMaterial()?.label || null;
  if (level === 'L2') return eff.design && sure('design') ? (fieldText('design') || eff.design).replace(/ \(FEFCO .*\)/, '')
    : eff.family && sure('family') ? S.cat.enums.family?.[eff.family] || eff.family : null;
  if (level === 'L3' && S.brief?.made_of?.route === 'card') return S.brief.made_of.text;
  if (level === 'L3' && S.brief?.made_of?.route === 'rigid') return S.brief.made_of.text.split(' · ').slice(0, 2).join(' · ');
  if (level === 'L3' && S.brief?.usecase) return eff.ply && sure('ply') ? `${eff.ply}-ply ${wallName(eff.ply, eff.flute)}`.trim() : null;   // Board, on the product path
  if (level === 'L3') {                            // the size, then the board (quantity is on Review now)
    const d = eff.inner_dims && ownSize() ? sizeText(eff.inner_dims).replace(/ × /g, '×') : null;
    return [d, S.brief?.made_of?.route === 'card' ? 'Mono carton' : eff.ply && sure('ply') ? `${eff.ply}-ply` : null].filter(Boolean).join(' · ') || null;
  }
  if (level === 'P') return secSummary('P') || null;
  if (level === 'L4') return sure('print_look') ? ({ none: 'Plain', logo: 'Logo print', full: 'Full colour' })[eff.print_look] || null : null;
  return null;
}

function renderStepper() {
  const host = $('stepper');
  const idx = LEVELS.findIndex(l => l[0] === S.level);
  host.replaceChildren(...LEVELS.map(([k, label], i) => {
    const ok = unlocked(k), pick = i < 4 ? stepPick(k) : null;
    const dot = Object.entries(S.changes || {}).some(([f, c]) => !c.seen && levelOf(f) === k);
    return el('button', { type: 'button', class: 'step' + (k === S.level ? ' on' : '') + (i < idx ? ' done' : '') + (dot ? ' dot' : ''),
      disabled: !ok, 'aria-current': k === S.level ? 'step' : null, onclick: () => go(k, null, { via: 'stepper' }),
      // read as "Step 2, Box type & design, done", never a bare "✓" or "5" (QA 22: the label hides on phones)
      'aria-label': `Step ${i + 1}, ${label}${i < idx && ok ? ', done' : ''}${pick ? `: ${pick}` : ''}` },
      el('span', { class: 'n' }, i < idx && ok ? '✓' : String(i + 1)), el('span', { class: 'lbl' }, label),
      pick ? el('span', { class: 'pick' }, pick) : null);
  }));
}

// Modules carry a content version through the page's import map (server.py), so the browser caches them. A failed
// load is retried once under a fresh URL (a failed module URL stays failed for the page); then it throws, and the
// step shows "Couldn't load this step · Retry".
async function loadMod(name) {
  if (!mods[name]) {
    mods[name] = import(`./${name}.js`)
      .catch(() => import(`./${name}.js?retry=${Date.now()}`))
      .catch(e => { delete mods[name]; throw e; });
  }
  return mods[name];
}
const retryBox = (msg, again) => el('div', { class: 'error-box retry' }, el('span', {}, msg),
  el('button', { type: 'button', class: 'btn sm line', onclick: again }, 'Retry'));

// ---------------------------------------------------------------- one vertical page: five sections, one open
// Decided after a research + debate round: the steps stack top to bottom; the open step shows its full body,
// finished steps fold to a one-line summary (tap to change), later steps show greyed with what's left. The stepper
// stays pinned on top; the chat bar stays pinned at the foot. Only the open step renders a body (same cost as before).
const secTitle = k => (S.brief?.usecase && k === 'L3' ? 'Board' : SEC_TITLE[k]);
const SEC_TITLE = { L1: 'Made of', L2: 'Box type & design', L3: 'Material & size', L4: 'Look & order', review: 'Review and send', P: 'Your box' };
// the fields each step owns (change markers, the stepper dot). Material stays with Material & size (its Made of row);
// step 1 is "done" by chosenMaterial(). Quantity is chosen on Review.
const SEC_KEYS = { L1: [], L2: ['family', 'design', 'usage', 'shape', 'weight_band', 'fragility'],
  L3: ['material', 'backing', 'carton_board', 'carton_gsm', 'inner_dims', 'product_dims', 'ply', 'flute', 'strength', 'board_colour',
    'greyboard_mm', 'wrap', 'wrap_gsm', 'closure', 'magnet_pairs', 'insert'],
  L4: ['print_look', 'print_colours', 'print_sides', 'finish', 'features'], review: ['quantity'],
  P: ['design', 'family', 'inner_dims', 'product_dims', 'items_per_box', 'product_name'] };
const levelOf = field => (S.brief?.usecase && SEC_KEYS.P.includes(field) ? 'P'
  : Object.keys(SEC_KEYS).find(k => k !== 'P' && SEC_KEYS[k].includes(field))) || null;

function secSummary(k) {
  const f = S.brief.fields, eff = S.brief.effective;
  if (k === 'review') return S.brief.quotes?.length ? `Sent · ${S.brief.quotes.length} quote${S.brief.quotes.length > 1 ? 's' : ''}` : '';
  const card = ['card', 'rigid'].includes(S.brief.made_of?.route);      // "Rigid · 2 mm greyboard · printed art wrap …"
  const boardBits = card ? [S.brief.made_of.text]
    : [eff.material === 'carton' ? 'Mono carton on flute' : null, eff.ply ? `${eff.ply}-ply ${wallName(eff.ply, eff.flute)}`.trim() : null, f.strength?.text?.replace(/^\d-ply · /, ''),   // the ply is just before
      eff.board_colour === 'white' && eff.material !== 'carton' ? 'white top' : null];
  if (k === 'L3' && S.brief.usecase) return boardBits.filter(Boolean).join(' · ');   // Board, on the product path
  if (k === 'L3') {
    const d = eff.inner_dims && ownSize() ? sizeText(eff.inner_dims) : null;
    return [d, ...boardBits].filter(Boolean).join(' · ');
  }
  if (k === 'L4') return [({ none: 'No print', logo: 'Logo print', full: 'Full colour' })[eff.print_look],
    eff.finish && eff.finish !== 'none' ? f.finish?.text : null].filter(Boolean).join(' · ');
  if (k === 'L2') return eff.design ? (fieldText('design') || eff.design) : '';
  if (k === 'L1') {
    const m = chosenMaterial();
    if (m) return m.label + (singleMaterial() ? ` · all ${shortName(S.brief)} makes` : '');
    // not picked, but the box type settled it and the price is for it: say so (QA 9 Dec: "Not chosen yet" beside a ✓)
    const mo = S.brief.made_of?.text?.split(' · ')[0];
    return mo ? `★ Recommended · ${mo}` : '';      // 16 Dec (BRAND_MATRIX G2)
  }
  if (k === 'P') return [(fieldText('design') || '').replace(/ \(FEFCO .*\)/, ''),
    eff.items_per_box > 1 ? `${eff.items_per_box} per box` : null].filter(Boolean).join(' · ');
  return stepPick(k) || '';
}

function secHead(k, i, state) {
  const f = S.brief.fields;
  const keys = SEC_KEYS[k] || [];
  const guess = keys.length && keys.every(x => !f[x] || ['suggested', 'preset'].includes(f[x].source)) && state === 'done';
  const fresh = S.flash && Date.now() - S.flash.at < 2500 && keys.some(x => S.flash.fields.has(x));
  const firstLocked = LEVELS.find(l => !unlocked(l[0]))?.[0];      // the lock line once, on the first locked step
  const lock = k !== firstLocked ? '' : { L2: 'Pick what it\'s made of first', L3: 'Pick a design first', L4: 'Pick a design first', review: 'Pick a design first' }[k];
  const done = (state === 'done' && !guess) || (state === 'open' && k !== 'review' && (keys.some(x => f[x] && !['suggested', 'preset'].includes(f[x].source))
    || (k === 'L1' && !!chosenMaterial())));
  return el('div', { class: 'sechead' + (fresh ? ' flash' : '') + (done ? ' isdone' : '') },
    done ? el('span', { class: 'secn', 'aria-hidden': 'true' }, '✓') : null,      // the stepper carries the numbers
    el('span', { class: 'sect' }, secTitle(k)),
    k === 'review' && state === 'open' && S.rvHint ? el('span', { class: 'sechint' }, S.rvHint) : null,   // "★ Recommended · tap any value to change"
    state === 'open' ? null : el('span', { class: 'secs' + (guess ? ' guess' : '') },
      state === 'locked' ? lock : guess ? (secSummary(k) ? `★ Recommended · ${secSummary(k)}` : 'Not chosen yet')
        : secSummary(k) || 'Not chosen yet'),     // our own pick says so: never a ✓ beside "not chosen" (QA 10)
    state === 'done' ? el('span', { class: 'secgo' }, 'Change') : null);
}

// "Continue": every choice this step shows must be the brand's (nothing is picked for them). A choice with one
// option only is taken as it is. Until then the button says what is left and the first open choice is shown.
function missingIn(k) {
  return Object.entries(S.need[k] || {}).filter(([, n]) => !(n.check ? n.check() : n.picked) && !n.single)
    .sort(([a], [b]) => (b === 'size') - (a === 'size'));          // the size is the step's first field: named and shown first
}
function showMissing(k) {
  const miss = missingIn(k);
  if (!miss.length) return false;
  const names = miss.map(([, n]) => n.label.toLowerCase());
  toast(`Pick ${names.length > 1 ? names.slice(0, -1).join(', ') + ' and ' + names.at(-1) : names[0]} to continue`);
  const g = document.querySelector(`#level [data-key="${miss[0][0]}"]`);
  if (g) {
    g.closest('details')?.setAttribute('open', '');
    g.scrollIntoView({ block: 'center', behavior: 'smooth' });
    g.classList.remove('needpick'); void g.offsetWidth; g.classList.add('needpick');
  }
  return true;
}
async function confirmAndGo(k, next) {
  if (showMissing(k)) return;
  const set = {};
  for (const [key, n] of Object.entries(S.need[k] || {})) if (n.single && !n.picked && n.set) Object.assign(set, n.set);
  const ms = T.msOnStep(), changed = changedOn(k);
  if (Object.keys(set).length) { S.source = 'recommended_accepted'; try { await ctx.set(set, 'Continue'); } catch { return; } }
  stepDone(k, 'continue', Object.keys(set), ms, changed);
  go(next, null, { via: 'next_button' });
}

// step_complete: which of the step's values were our picks the brand accepted, and which the brand changed
function changedOn(k) {
  const f = S.brief.fields;
  return (SEC_KEYS[k] || []).filter(x => f[x] && !['suggested', 'preset'].includes(f[x].source));
}
function stepDone(k, button, accepted = [], ms = T.msOnStep(), changed = changedOn(k).filter(x => !accepted.includes(x))) {
  T.track('step_complete', { button, keys_accepted: accepted, keys_changed: changed, ms_on_step: ms }, { step: k });
}

// scrolling past a step is not a visit: the spy's step counts once it has stayed in view for a second
let dwell = 0;
function seenAfterDwell(k) {
  clearTimeout(dwell);
  dwell = setTimeout(() => { if (S.level === k) stepSeen(k, 'scroll'); }, 1000);
}
// one step_view per step the brand arrives at (go, the scroll spy, load)
function stepSeen(level, via) {
  clearTimeout(dwell);
  T.stepView(level, LEVELS.findIndex(l => l[0] === level), via);
}

// a choice event for each field that changed, with where it came from (tap, chat, photo, recommended_accepted,
// filter, undo); our own assumptions (preset / suggested) are not the brand's choices
const short = v => (v == null ? null : (typeof v === 'string' ? v : JSON.stringify(v)).slice(0, 80));
function choices(prev, next, source) {
  if (!prev || !next || prev.id !== next.id) return;
  const pf = prev.fields || {}, nf = next.fields || {};
  const before = prev.estimate?.landed_min ?? null, after = next.estimate?.landed_min ?? null;
  for (const k of new Set([...Object.keys(pf), ...Object.keys(nf)])) {
    const a = pf[k], b = nf[k];
    if (JSON.stringify(a?.value) === JSON.stringify(b?.value) && a?.source === b?.source) continue;
    if (b && ['suggested', 'preset'].includes(b.source)) continue;
    let src = source;
    if (b && ['photo', 'image'].includes(b.source)) src = 'photo';
    const hide = k === 'pincode' || k === 'artwork';
    T.track('choice', { field: k, value: hide ? '•' : short(b?.value), prev_value: hide ? '•' : short(a?.value),
      prev_source: a?.source || 'none', source: src, field_source: b?.source || null,
      price_before: before, price_after: after }, { step: levelOf(k) || S.level });
  }
}

function secFoot(k) {
  const eff = S.brief.effective;
  const btn = (label, fn, on = true) => el('div', { class: 'secfoot' }, el('button', { type: 'button', class: 'btn', disabled: !on, onclick: fn }, label + ' →'));
  if (k === 'L1') return unlocked('L2') ? btn('Next: box type & design', () => { stepDone('L1', 'next'); go('L2', null, { via: 'next_button' }); }) : null;
  if (k === 'L2') return eff.design ? btn('Continue', () => confirmDesignAndGo()) : null;      // asks for a design first
  const after = LEVELS[LEVELS.findIndex(l => l[0] === k) + 1]?.[0];          // the next step in this path
  if (k === 'L3') return btn(after === 'review' ? 'Review' : 'Continue', () => confirmAndGo('L3', after), unlocked(after));
  if (k === 'P') return eff.design ? btn('Continue', () => confirmAndGo('P', 'L4')) : null;
  if (k === 'L4') return btn(after === 'review' ? 'Review' : 'Continue', () => confirmAndGo('L4', after), unlocked(after));
  return null;
}

// /families once per brief state (step 1, step 2 and the first page all read it): a draw that changed nothing asks
// nothing (mobile speed, 7 Dec: each tap fetched it two or three times, a round trip each on a phone network)
const famKey = () => S.brief ? S.brief.id + (S.brief.maker?.id || '') + JSON.stringify(Object.entries(S.brief.fields || {}).map(([k, f]) => [k, f.value, f.source])) : '';
function families() {
  const key = famKey();
  if (!S.famP || S.famKey !== key) {
    S.famKey = key;
    S.famP = call(`/api/briefs/${S.brief.id}/families`).then(f => (S.fam = f)).catch(e => { S.famP = null; throw e; });
  }
  return S.famP;
}
async function sectionBody(k) {
  if (!unlocked(k)) return null;
  if (k === 'L1') return madeOfView(await families());
  if (k === 'L2') {
    // the box-type filter: always one box type, the brief's (picked here, by the chat or by a design); with none
    // yet, the one that suits the product best (server families_view `recommended`), set as our pick (preset) with
    // its best design assumed, so the price and its range show at once (founder, 6 Dec: no "All")
    // the designs for the brief's own box type load alongside /families (one round trip, not two, per tap on a phone)
    const key0 = S.brief.effective.family;
    const desP = key0 && S.brief.effective.design
      ? call(`/api/briefs/${S.brief.id}/designs`, { method: 'POST', body: { family: key0 } }).catch(() => null) : null;
    const fam = await families();
    const has = k => k && fam.families.some(x => x.key === k);
    let key = S.brief.effective.family;
    if ((!has(key) || !S.brief.effective.design) && fam.families.length) {      // no box type, or one without a design (Rigid)
      const f = fam.families.find(x => x.key === (has(key) ? key : fam.recommended)) || fam.families[0];
      try {
        S.brief = (await call(`/api/briefs/${S.brief.id}/config`, { method: 'POST',
          body: { set: {}, lite: true, assume: typicalFill(f, { family: f.key, design: f.best || f.start }) } })).brief;
        S.redrawStudio = true;
      } catch { /* the grid still shows that box type */ }
      key = has(S.brief.effective.family) ? S.brief.effective.family : f.key;
    }
    const early = desP && key === key0 && !S.redrawStudio ? await desP : null;
    const des = early || await call(`/api/briefs/${S.brief.id}/designs`, { method: 'POST', body: { family: key } });
    S.des = des; return designsView(des, fam, key);
  }
  const [name, fn] = { P: ['product', 'renderProduct'], L3: ['board', 'renderBoard'], L4: ['look', 'renderLook'], review: ['look', 'renderReview'] }[k];
  const m = await loadMod(name);
  const box = el('div', { class: 'levelbody' });
  // on Review the product ("for candles in glass jars, 200 ml") leads the BOX line (backend/level_look.py)
  const res = m && m[fn] ? await m[fn](box, ctx) : null;
  if (k === 'review') S.rvHint = res?.hint || null;
  return box;
}

async function renderLevel() {
  const host = $('level');
  S.leave = null;
  const seq = ++levelSeq;
  if (S.landing) {
    const fam = await families().catch(() => null);
    if (seq !== levelSeq || !S.landing) return;
    host.replaceChildren(landingView(fam));
    host.scrollTop = 0;
    return;
  }
  const keep = host.scrollTop;
  const firstPaint = !host.querySelector('.sec');
  if (firstPaint) host.replaceChildren(skeleton(4));
  try {
    const fold = folding();
    // one material, or chosen on the first page: step 1 shows done (one line; a tap opens it)
    const shut = k => k === 'L1' && (singleMaterial() || S.l1Shut) && S.level !== 'L1';
    const isOpen = (k, i) => i <= S.reached && unlocked(k) && (!fold || k === S.level) && !shut(k);
    const failed = e => retryBox(/import|module|fetch|load/i.test(e?.message || '') ? 'Couldn\'t load this step. Check your connection.' : (e?.message || 'Something went wrong'),
      () => { renderLevel(); });
    const bodies = await Promise.all(LEVELS.map(([k], i) => isOpen(k, i) ? sectionBody(k).catch(failed) : null));
    if (seq !== levelSeq) return;
    const atIdx = LEVELS.findIndex(l => l[0] === S.level);
    const secs = LEVELS.map(([k], i) => {
      if (isOpen(k, i)) return el('section', { class: 'sec open', id: 'sec-' + k, 'data-step': k },
        secHead(k, i, 'open'), el('div', { class: 'secbody' }, ...[].concat(bodies[i]).filter(Boolean), secFoot(k)));
      // phone: a step already reached folds to one line with what was chosen; tap to change
      const st = shut(k) ? 'done' : unlocked(k) ? (fold && i <= Math.max(S.reached, atIdx) ? 'done' : 'later') : 'locked';
      return el('section', { class: `sec ${st}`, id: 'sec-' + k, 'data-step': k,
        onclick: st === 'locked' ? null : () => go(k, null, { via: 'section' }), role: st === 'locked' ? null : 'button', tabindex: st === 'locked' ? null : 0,
        onkeydown: e => { if (st !== 'locked' && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); go(k, null, { via: 'section' }); } } },
        secHead(k, i, st));
    });
    const rows = rowScrolls(host);
    host.replaceChildren(...secs);                 // built off-screen, swapped in one go: no jump
    host.scrollTop = keep;
    rows();                                         // a row scrolled sideways stays where it was after a pick
    applyMarkers();
    drawBackPill();
    if (S.pendingScroll) S.lockActive = Date.now();   // the spy's first call (at observe) must not undo the step we go to
    watchSections();
    if (S.redrawStudio) { S.redrawStudio = false; renderStepper(); renderStudio(); }   // step 2 assumed a box type
    if (S.pendingScroll) { const p = S.pendingScroll; S.pendingScroll = null; requestAnimationFrame(() => scrollToSection(p.level, p.focus)); }
    else if (firstPaint && S.level !== 'L1') requestAnimationFrame(() => scrollToSection(S.level, S.focus));
  } catch (e) {
    host.replaceChildren(retryBox(e.message || 'Something went wrong', () => renderLevel()));
  }
}

// ---------------------------------------------------------------- show, don't tell: what changed and where
// Every chat change is recorded (old value → new value). The control it changed gets an outline and its old value
// struck through; the step gets a dot in the stepper; both stay until the control has been on screen ~1.5 s.
// The price shows a short "▲ ₹x" chip after any change. No sentences to read.
const FIELD_KEY = { inner_dims: 'size', product_dims: 'size', print_colours: 'print_look', items_per_box: 'insert' };
const TRACKED = Object.values(SEC_KEYS).flat();
function track(prev, next, fromChat, why) {
  if (!prev || !next) return;
  // on Review before a pick the brand saw the headline price (S.send.dflt), not the 1,000-box fallback: compare to that
  const shown = S.level === 'review' && !qtyPicked(prev) ? S.send?.dflt?.per_box : null;
  const a = shown ?? prev.estimate?.landed_min, b = next.estimate?.landed_min;
  if (a != null && b != null && Math.abs(b - a) >= 0.01) { S.pdelta = { d: b - a, at: Date.now() }; setTimeout(() => renderEstimate(), 2700); }
  if (!fromChat) return;
  // QA B7: a newer change replaces an older marker (re-inserted, newest first below); a value that went away, and the
  // product size on Your box (its size row shows the box size), get no marker
  const at = Date.now();
  let ord = 0;
  for (const k of TRACKED) {
    const was = prev.effective?.[k], now = next.effective?.[k];
    if (JSON.stringify(was) === JSON.stringify(now)) continue;
    delete S.changes[k];
    if (now == null || (next.usecase && k === 'product_dims')) continue;
    S.changes[k] = { from: prev.fields?.[k]?.text || (was == null ? '—' : String(was)), to: next.fields?.[k]?.text, at, ord: ord++, seen: false, why };
  }
}
// the sideways rows (box types, print looks, finishes): remember how far each was scrolled, put it back after a redraw,
// so a card picked past the edge doesn't slide away (QA Dec 9)
const SIDE_ROWS = '.typerow, .lk-row3, .lk-swrow';
const rowId = (r, i) => `${r.closest('.sec')?.id}|${r.closest('[data-key]')?.dataset.key || ''}|${r.className}|${i}`;
function rowScrolls(host) {
  const at = new Map([...host.querySelectorAll(SIDE_ROWS)].map((r, i) => [rowId(r, i), r.scrollLeft]));
  return () => host.querySelectorAll(SIDE_ROWS).forEach((r, i) => {
    const x = at.get(rowId(r, i));
    if (x != null) { r.scrollLeft = x; return; }
    const on = r.querySelector(':scope > .on');                       // a row seen for the first time: its pick in view
    if (!on) return;
    const rr = r.getBoundingClientRect(), o = on.getBoundingClientRect();
    if (o.right > rr.right) r.scrollLeft += o.left - rr.left - parseFloat(getComputedStyle(r).paddingLeft || 0);
  });
}
function applyMarkers() {
  // newest first: when several fields share one row or the step head, the latest change is the one shown
  const order = Object.entries(S.changes).sort(([, x], [, y]) => (y.at - x.at) || ((x.ord ?? 0) - (y.ord ?? 0)));
  for (const [f, c] of order) {
    if (c.seen && Date.now() - c.seenAt > 6000) { delete S.changes[f]; continue; }
    const lv = levelOf(f);
    const sec = document.getElementById('sec-' + lv);
    if (!sec) continue;
    const t = sec.querySelector(`[data-key="${FIELD_KEY[f] || f}"]`) || sec.querySelector('.sechead');
    if (!t || t.classList.contains('chg')) continue;
    t.classList.add('chg');
    const was = c.from && c.from !== '—' && c.from !== c.to ? c.from.replace(/ \(FEFCO .*\)/, '') : null;
    // a quiet line under the changed row, in the flow: never on the border, never over the "Change" link (founder, Dec 9)
    if (was) t.after(el('div', { class: 'chgtag' }, 'Changed from ', el('s', {}, was)));
    if (!c.seen) seenWhenVisible(t, f);
  }
  renderStepper();
}
function seenWhenVisible(node, field) {
  let timer = 0;
  const io = new IntersectionObserver(([e]) => {
    clearTimeout(timer);
    if (e.isIntersecting) timer = setTimeout(() => {
      const c = S.changes[field];
      if (c && !c.seen) { c.seen = true; c.seenAt = Date.now(); renderStepper(); }
      io.disconnect();
    }, 1500);
  }, { root: $('level'), threshold: 0.4 });
  io.observe(node);
}
// the stepper follows the step in view (the "active" step: chat placeholder, Next hints)
let spy = null;
function watchSections() {
  spy?.disconnect();
  spy = new IntersectionObserver(entries => {
    if (S.landing || S.pendingScroll || Date.now() - (S.lockActive || 0) < 900) return;   // a step we are on the way to wins
    const vis = [...document.querySelectorAll('#level > .sec.open')].filter(sec => {
      const r = sec.getBoundingClientRect(), hr = $('level').getBoundingClientRect();
      return r.top < hr.top + hr.height * 0.45 && r.bottom > hr.top + 60;
    });
    const k = vis.length ? vis[vis.length - 1].dataset.step : null;
    if (k && k !== S.level && !folding()) { S.level = k; seenAfterDwell(k); renderStepper(); renderEstimate(); askLevel(k); setHash(k, null); }
    if (S.backTo && k !== S.backTo && leftBackTo()) { S.backTo = null; drawBackPill(); }
  }, { root: $('level'), threshold: [0, 0.25, 0.5, 0.75, 1] });
  document.querySelectorAll('#level > .sec').forEach(x => spy.observe(x));
}
function askLevel(k) { loadMod('ask').then(m => m?.setAskLevel?.(k)); }

function renderLevelStripOnly() { applyMarkers(); }

const skeleton = n => el('div', { class: 'skel' }, Array.from({ length: n }, () => el('div', { class: 'skc' })));

async function renderAsk() {
  const host = dockEl();
  if (host.childElementCount) return;              // one bar for the whole page; its placeholder follows the step in view
  host.dataset.level = S.level;
  const m = await loadMod('ask');
  host.replaceChildren();
  if (m?.askBox) m.askBox(host, ctx, S.level, S.focus);
}

async function describe(label) {
  const m = await loadMod('ask');
  if (m?.describeTile) return m.describeTile(ctx, S.level, label);
  return null;
}

// ---------------------------------------------------------------- the first page (founder, 7 Dec)
// A new box opens on one page with no step bar (the 3D, dieline and price stay beside it): pick what it's made of, or (below) describe the box
// (the chat, with a photo). A material tap opens the steps on step 2; a description the chat understood opens them on the
// first step still waiting on the brand, under a "what we got from you" line (renderAskRec).
const dockEl = () => (S.dock ||= $('askdock'));
function applyLanding() {
  const on = !!S.landing;
  if (on) { S.level = 'L1'; if (location.hash.split('/')[0] !== '#L1') setHash('L1', null); }   // the chat answers as on step 1
  document.body.classList.toggle('landing', on);
  const dock = dockEl();
  if (!on && dock.parentElement !== $('level').parentElement) $('level').after(dock);   // back to the foot of the steps
}
function earlierBoxes() {
  const list = savedBoxes().filter(x => x.id !== S.brief?.id);
  if (!list.length) return [];
  return [el('div', { class: 'ld-saved' }, el('span', { class: 'muted small' }, list.length > 1 ? 'Your earlier boxes:' : 'Your earlier box:'),
    ...list.slice(0, 3).map(x => el('button', { type: 'button', class: 'chip', onclick: () => { T.track('view', { reopen_box: true }); openBrief(x.id); } },
      x.label, ' · Open'))) ];
}
function landingView(fam) {
  const slot = el('div', { class: 'ld-ask' });
  slot.append(dockEl());
  const cards = fam ? madeOfView(fam).slice(1).filter(Boolean) : [];
  // the describe box always stays: a message that left the material open (e.g. "100 boxes") keeps the page, with
  // its answer under the box, and the brand can say more (QA, 7 Dec: the box vanished after one message)
  return el('div', { class: 'landing-pg' },
    el('h1', { class: 'ld-title' }, 'Get instant quotes for your custom box'),
    el('p', { class: 'ld-sub' }, 'Any design, any dimension'),
    ...earlierBoxes(),
    ...cards,
    el('div', { class: 'ld-or' }, el('span', {}, 'or describe it, and we\'ll suggest one')),
    slot,);
}
// after a description: the first step with something still to pick (our guesses don't count, as on Continue)
function firstMissing() {
  syncFlow();
  const route = S.brief?.made_of?.route;
  const open = k => {
    if (k === 'L1') return !unlocked('L2');
    if (k === 'L2') return !sure('design');
    if (k === 'P') return !sure('design') || !ownSize();          // the product path asks the size here
    if (k === 'L4') return !['print_look', 'finish'].every(sure);
    // Material & size: the size (a photo or words without one leave it to the brand), then the board
    if (k === 'L3') return (!S.brief?.usecase && !ownSize()) || (route !== 'card' && route !== 'rigid' && !sure('ply'));
    return true;                                   // Review: everything else is picked
  };
  const k = LEVELS.map(l => l[0]).find(open) || 'review';
  return unlocked(k) ? k : LEVELS.map(l => l[0]).filter(unlocked).pop() || 'L1';
}

// ---------------------------------------------------------------- L1: made of
// Step 1 asks only what the box is made of: large cards with a picture and a short line, only the materials this
// factory makes (Rigid "soon" where not made). A tap sets the material (twins move, a box not made in it gives way)
// and moves on to step 2; the chosen card again just moves on. A one-material factory shows that one, chosen.
const MO_ART = {
  corrugated: [{ r: 'slotted', closed: true }, [3, 2.2, 1.6], 'kraft', 1.3],
  carton: [{ r: 'carton' }, [1, 1, 2.4], 'duplex', 1.1],
  rigid: [{ r: 'rigid', kind: 'lid', lidDepth: 0.3, closed: true }, [2, 1.5, 0.75], '#3B4250', 1.1],
};
const MO_LINE = { corrugated: 'Strong for shipping', carton: 'Printed retail cartons', rigid: 'Premium gift boxes' };
function madeOfView(fam) {
  const mo = fam.made_of, one = !mo && fam.single;
  const card = (o, on, onclick, soon) => {
    const [art, dims, colour, sw] = MO_ART[o.value] || MO_ART.corrugated;
    let pic;
    try { pic = drawBox(art, dims, { colour, sw, title: o.label }); } catch { pic = null; }
    return el('button', { type: 'button', class: 'mocard' + (on ? ' on' : '') + (soon ? ' soon' : ''), 'aria-pressed': on ? 'true' : 'false', onclick },
      el('div', { class: 'art' }, pic), el('b', {}, o.label),
      el('span', { class: 'moline' }, soon ? 'Coming soon' : MO_LINE[o.value] || ''),
      on ? el('em', { class: 'motick', 'aria-hidden': 'true' }, '✓') : null);
  };
  const cards = mo ? [...mo.options.map(o => card(o, mo.current === o.value, () => pickMaterial(o, mo))),
    ...(mo.rigid ? [card(mo.rigid, false, () => toast(mo.rigid.line), true)] : [])]
    : one ? [card(one, true, () => go('L2'))] : [];
  return [
    el('div', { class: 'lhead' }, el('h2', {}, 'What is your box made of?')),
    el('div', { class: 'mocards' + (cards.length === 1 ? ' one' : ''), 'data-key': 'made_of', role: 'group', 'aria-label': 'Made of' }, cards),
    one ? el('p', { class: 'muted small' }, `${shortName(S.brief)} makes ${one.label.toLowerCase()} boxes only.`) : null,
    // founder (6 Dec): no "Easier: just type it" prompt on step 1; the chat bar below is enough
  ];
}

async function pickMaterial(o, mo) {
  const eff = S.brief.effective;
  if (mo.current === o.value) return go('L2');      // the chosen one again: just move on (nothing cleared)
  const clear = [];                                // a box not made in this material gives way (the brand picks again);
  const twin = eff.design && o.swaps?.[eff.design];  // one with a twin in it moves there (0300 -> R-LID; the server swaps)
  if (eff.design && !o.codes.includes(eff.design) && !twin) clear.push('design', 'style');
  if (eff.family && !o.families.includes(eff.family) && !twin) clear.push('family');
  // backing: our rules pick it for a mono carton (as on Material & size), unless the brand chose one
  try { await ctx.set({ material: o.value }, o.label, clear.length ? { clear } : {}); } catch { return; }
  S.des = null;
  go('L2');
}

function typicalFill(f, extra) {
  const eff = S.brief.effective, out = { ...extra };
  if (!eff.inner_dims && !eff.product_dims) out.inner_dims = f.dims;
  if (!eff.quantity) out.quantity = 1000;
  if (!eff.print_look && !eff.print_method) out.print_look = S.cat.typical?.[eff.usage]?.print_look || 'logo';   // gift, retail: full colour
  return out;
}

// the box-type filter on step 2: a box type sets the brief's family (with its typical design assumed, as the old
// Box type step did, so the price and its range keep working)
async function chooseFamily(f) {
  if (S.brief.effective.family === f.key && sure('family')) { S.des = null; return renderLevel(); }
  await ctx.set({ family: f.key }, f.label, { assume: typicalFill(f, { design: f.best || f.start }) }).catch(() => {});
  S.des = null;
}

// ---------------------------------------------------------------- L2: designs, filtered
const USE_ICON = {
  courier: 'M3 7h11v9H3zM14 10h4l3 3v3h-7zM6.5 18.5a1.5 1.5 0 1 0 0-.01M17.5 18.5a1.5 1.5 0 1 0 0-.01',
  retail: 'M3 20h18M5 20V9h14v11M3 9l2-5h14l2 5M9 20v-6h6v6',
  gift: 'M4 11h16v9H4zM3 7h18v4H3zM12 7v13M12 7c-2-4-6-3-5 0M12 7c2-4 6-3 5 0',
  bulk: 'M3 13h8v7H3zM13 13h8v7h-8zM8 5h8v7H8z',
};
const icon = (d, size = 22) => svg('svg', { viewBox: '0 0 24 24', width: size, height: size, fill: 'none', stroke: 'currentColor',
  'stroke-width': 1.6, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true' }, svg('path', { d }));

function filterRow(label, key, opts, kind = 'chip') {
  const cur = sure(key) ? S.brief.effective[key] : null;         // our guess for it shows nothing picked
  return el('div', { class: 'frow', 'data-key': key },
    el('span', { class: 'flabel' }, label),
    el('div', { class: 'fopts scrollrow' }, opts.map(([v, text, ic]) => el('button', {
      type: 'button', class: (kind === 'tile' ? 'ftile' : 'chip') + (cur === v ? ' on' : ''),
      'aria-pressed': cur === v, onclick: () => setFilter(key, v, text),
    }, ic ? icon(ic, kind === 'tile' ? 26 : 18) : null, el('span', {}, text)))));
}

async function setFilter(key, v, text) {
  const cur = S.brief.fields[key];
  S.source = 'filter';
  if (cur && cur.value === v && sure(key)) return ctx.clear([key]);   // a second tap switches it off, saved too (QA 2)
  await ctx.set({ [key]: v }, text);
}

// we never show a suggested size (founder, Dec): a size reads on the page only once the brand gave it
const ownSize = () => ['product_dims', 'inner_dims'].some(k => ['user', 'chat', 'image'].includes(S.brief?.fields?.[k]?.source));
// Step 2: one row of box types (each type this factory makes in the chosen material, a small picture and its name;
// one is always selected; one line, sideways scroll on a phone), "Used for" and "Packed weight" always in view under
// it (they rank the designs; shape and fragility come from the use-case preset), then the design grid.
function typeRow(fam, key) {
  const on = k => k === key && (sure('family') || sure('design') || fam.families.length === 1);   // not our guess
  const chip = (k, label, art, onclick) => el('button', { type: 'button', class: 'tchip' + (on(k) ? ' on' : ''), 'aria-pressed': on(k) ? 'true' : 'false', onclick },
    el('span', { class: 'art' }, art), el('span', { class: 'tl' }, label));
  // the change marker sits on the wrapper: the scrolling row would clip its tag
  return el('div', { class: 'typewrap', 'data-key': 'family' }, el('div', { class: 'typerow', role: 'group', 'aria-label': 'Box type' },
    fam.families.map(f => {
      let art;
      try { art = drawBox(f.art, f.art_dims || f.dims, { title: f.label, sw: 1 }); } catch { art = null; }
      const n = chip(f.key, f.label, art, () => chooseFamily(f));
      n.title = f.for || f.label;
      return n;
    })));
}

function designsView(des, fam, key) {
  const b = S.brief, eff = b.effective;
  const all = [...des.fits, ...des.less];
  const picked = c => c.current && (sure('design') || all.length === 1);      // our recommended design is not picked
  S.need.L2 = {};
  need('L2', 'design', 'A design', all.map(c => ({ value: c.code, set: { design: c.code }, current: picked(c) })));
  const filters = el('div', { class: 'pfilters' },
    filterRow('Used for', 'usage', [['courier', 'Courier', USE_ICON.courier], ['retail', 'Shelf', USE_ICON.retail], ['gift', 'Gift', USE_ICON.gift], ['bulk', 'Bulk', USE_ICON.bulk]]),
    filterRow('Packed weight', 'weight_band', Object.entries(S.cat.enums.weight_band)));
  const card = c => {
    const ad = c.art_dims;                       // the design's own proportions; the 3D preview shows your real size
    const mine = picked(c) && b.fields.design?.source === 'user';
    const ranged = c.price_high > c.price_low * 1.02;   // the label says the price the card shows (a range, or one price)
    const shown = (MARKET ? 'from ' : '') + (ranged ? `${inr(Math.floor(c.price_low), 0)} to ${inr(Math.ceil(c.price_high), 0)}` : inr(c.price, 2));
    const n = el('button', { type: 'button', class: 'dcard' + (picked(c) ? ' on' : '') + (c.why_not ? ' less' : ''), onclick: () => chooseDesign(c.code),
      'aria-label': `Choose ${c.name}, ${shown} a box` },
      el('div', { class: 'art' }, drawBox(c.art, ad, { title: c.name })),
      c.badge ? el('em', { class: 'badge-cheap' }, c.badge) : null,
      mine ? el('em', { class: 'tag' }, 'Your pick') : null,
      el('b', {}, c.name),
      c.recommended && !mine ? ctx.recTag(c.reason) : null,
      c.why_not ? el('span', { class: 'why' }, c.why_not) : null,
      ranged
        ? el('span', { class: 'price' }, el('b', { class: 'num' }, `${inr(Math.floor(c.price_low), 0)} – ${inr(Math.ceil(c.price_high), 0)}`), ' a box')
        : el('span', { class: 'price' }, MARKET ? 'from ' : null, el('b', { class: 'num' }, inr(c.price, 2)), ' a box'));
    hover(n, () => ({ design: c.code }));
    return el('div', { class: 'dwrap' }, n, el('button', { type: 'button', class: 'dinfo', 'aria-label': `Details of ${c.name}`,
      onclick: e => { e.stopPropagation(); openDesign(c, des); } }, el('span', { 'aria-hidden': 'true' }, 'Details')));
  };
  const out = [
    el('div', { class: 'lhead' }, el('h2', {}, 'Pick a box type and design')),
    typeRow(fam, key),
    filters,
    el('div', { class: 'dgrid', 'data-key': 'design' }, des.fits.map(card)),
  ];
  // 20 Dec (phone bug): "Closest below" only when something is below; nothing at all says so plainly
  if (!des.fits.length) out.push(el('div', { class: 'empty' }, des.less.length ? 'None fits every filter. Closest below.'
    : `${MARKET ? 'No manufacturer on Snaplogo' : (S.brief?.maker?.name || 'This factory')} makes no box like this yet. Try another box type or material.`));
  if (des.less.length) {
    const open = S.showLess || !des.fits.length;
    out.push(el('button', { type: 'button', class: 'linkbtn', 'aria-expanded': open, onclick: () => { S.showLess = !S.showLess; renderLevel(); } },
      `${open ? '▾' : '▸'} Less suited (${des.less.length})`));
    if (open) out.push(el('div', { class: 'dgrid' }, des.less.map(card)));
  }
  const foot = el('div', { class: 'lfoot' });
  describe('Not here? Describe your box').then(t => t && foot.prepend(t));
  out.push(foot);
  return out;
}

const stepAfter = k => LEVELS[LEVELS.findIndex(l => l[0] === k) + 1]?.[0];    // box path: L2 -> L4 (Look & order)
async function confirmDesignAndGo() {
  const f = S.brief.fields.design, ms = T.msOnStep();
  if (showMissing('L2')) return;                   // no design is picked for the brand
  const accept = f && !sure('design');             // the only design there is
  if (accept) { S.source = 'recommended_accepted'; await ctx.set({ design: f.value }, 'Design'); }
  stepDone('L2', 'continue', accept ? ['design'] : [], ms);
  go(stepAfter('L2'), null, { via: 'next_button' });
}

async function chooseDesign(code, deep = false) {
  try {
    const ms = T.msOnStep();
    await ctx.set({ design: code }, code, { assume: typicalFill({ dims: [250, 180, 80] }, {}) });
    S.des = null;
    if (!deep) stepDone('L2', 'tile', [], ms);
    go(deep ? 'L2' : stepAfter('L2'), null, { via: deep ? 'deeplink' : 'tile' });
  } catch { render(); }
}

// design detail: big drawing you can turn, open / closed, what it's good for, choose
function openDesign(c, des) {
  const d = $('drawer');
  const ad = des.own_size && des.inner_dims ? des.inner_dims : c.art_dims;
  let closed = false;
  const stage = el('div', { class: 'dstage' });
  const v = boxArtViewer(stage, c.art, ad, { title: c.name });
  const seg = el('div', { class: 'seg sm' }, [['open', 'Open'], ['closed', 'Closed']].map(([k, t]) => el('button', {
    type: 'button', class: (k === 'closed') === closed ? 'on' : '',
    onclick: e => { closed = k === 'closed'; seg.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === e.currentTarget)); v.set({ ...c.art, closed }); },
  }, t)));
  d.replaceChildren(el('div', { class: 'dpanel' },
    el('button', { type: 'button', class: 'iconbtn dclose', 'aria-label': 'Close', onclick: closeDrawer }, '✕'),
    stage, el('div', { class: 'dtools' }, seg, el('span', { class: 'muted small' }, 'Drag to turn')),
    el('h3', {}, c.name), el('div', { class: 'code' }, c.fefco ? `FEFCO ${c.code}` : 'Standard style'),
    el('p', {}, c.summary),
    el('div', { class: 'dfacts' },
      el('div', {}, el('span', { class: 'k' }, 'Good for'), el('span', {}, c.good_for || '—')),
      c.why_not ? el('div', {}, el('span', { class: 'k' }, 'Watch out'), el('span', { class: 'why' }, c.why_not)) : null,
      el('div', {}, el('span', { class: 'k' }, 'Pieces'), el('span', {}, c.pieces > 1 ? `${c.pieces} pieces` : 'One piece, ships flat')),
      c.approx ? el('div', {}, el('span', { class: 'k' }, 'Price'), el('span', { class: 'muted' }, 'From the closest standard die')) : null),
    el('div', { class: 'dbuy' }, el('div', {}, MARKET ? el('span', { class: 'muted small' }, 'from ') : null, el('b', { class: 'num big' }, inr(c.price, 2)), el('span', { class: 'muted small' }, ` a box, all-in · ${num(des.qty)} boxes`)),
      el('button', { type: 'button', class: 'btn lg', onclick: () => chooseDesign(c.code) }, c.current && S.brief.fields.design?.source === 'user' ? 'Keep this design →' : 'Use this design →'))));
  d.classList.remove('hidden');
  T.track('view', { design_drawer: c.code });
  d.onclick = e => { if (e.target === d) closeDrawer(); };
  livePreview({ design: c.code }, 0, 'Preview');
  d.querySelector('.btn.lg').focus();
}
function closeDrawer() {
  const d = $('drawer');
  if (d.classList.contains('hidden')) return;
  d.classList.add('hidden'); d.replaceChildren();
  endPreview();
}

// ---------------------------------------------------------------- hover / focus preview of an unsaved change
let previewSeq = 0, previewTimer = 0, previewTag = 'Preview';
function hover(node, updatesFn) {
  if (!canHover()) return node;                    // phones fire mouseenter/focus on a tap: no previews there
  const on = () => livePreview(updatesFn(), 140);
  node.addEventListener('mouseenter', on);
  node.addEventListener('focus', on);
  node.addEventListener('mouseleave', endPreview);
  node.addEventListener('blur', endPreview);
  return node;
}
function livePreview(updates, delay = 160, tag = 'Preview') {
  previewTag = tag;
  clearTimeout(previewTimer);
  previewTimer = setTimeout(async () => {
    const seq = ++previewSeq, id = S.brief.id;
    try {
      const r = await call(`/api/briefs/${id}/preview`, { method: 'POST', body: { set: updates } });
      if (seq !== previewSeq || S.brief.id !== id) return;
      const b = { ...S.brief, ...r, live: true };
      renderPreview(b); renderEstimate(b);
      if (S.tab === 'dieline') renderDl(b);
    } catch { /* half-typed values: keep the last good preview */ }
  }, delay);
}
function endPreview() {
  clearTimeout(previewTimer); previewSeq++;
  renderPreview(S.brief); renderEstimate();
  if (S.tab === 'dieline') renderDl(S.brief);
}

// ---------------------------------------------------------------- studio pane (3D, dieline, spec, quotes) and price
let colourFor = null;
function logoColour() {
  const b = S.brief, url = b.assets.logo;
  if (!url || b.brand_colour || colourFor === url) return;
  colourFor = url;
  const img = new Image();
  img.onload = () => {
    const c = document.createElement('canvas'), k = Math.min(1, 120 / Math.max(img.width, img.height));
    c.width = Math.max(1, Math.round(img.width * k)); c.height = Math.max(1, Math.round(img.height * k));
    const g = c.getContext('2d');
    g.drawImage(img, 0, 0, c.width, c.height);
    const px = g.getImageData(0, 0, c.width, c.height).data, bins = new Map();
    for (let i = 0; i < px.length; i += 4) {
      const [r, gr, bl, a] = [px[i], px[i + 1], px[i + 2], px[i + 3]];
      const mx = Math.max(r, gr, bl), mn = Math.min(r, gr, bl);
      if (a < 128 || mn > 225 || (mx - mn < 25 && mx > 60)) continue;
      const key = (r >> 4) << 8 | (gr >> 4) << 4 | (bl >> 4);
      const e = bins.get(key) || [0, 0, 0, 0];
      bins.set(key, [e[0] + 1, e[1] + r, e[2] + gr, e[3] + bl]);
    }
    if (!bins.size) return;
    const [n, r, gr, bl] = [...bins.values()].sort((x, y) => y[0] - x[0])[0];
    const hex = '#' + [r, gr, bl].map(v => Math.round(v / n).toString(16).padStart(2, '0')).join('').toUpperCase();
    api.briefPatch(b.id, { brand_colour: hex }).then(res => { if (S.brief.id === res.id) { S.brief = res; renderStudio(); } });
  };
  img.src = url;
}

function boxColour(b) {
  const eff = b.effective;
  if (eff.print_look === 'full') return b.brand_colour || PRINT_DEFAULT;
  // mono carton (QA fix 8): card shows its board (grey-back duplex: white face, grey inside; FBB / SBS / white-back:
  // white both sides; kraft board); on flute (litho-lam) the printed white top sheet over a kraft liner
  if (b.made_of?.route === 'card') return ({ kraft: 'kraft', gd2: 'duplex' })[b.made_of.carton_board] || 'card';
  if (b.made_of?.route === 'litholam') return 'white';
  // rigid: the wrap paper (art paper reads white under a logo, kraft brown, textured paper and velvet dark)
  if (b.made_of?.route === 'rigid') return ({ kraft: 'kraft', texture: '#3B4250', velvet: '#5A2232' })[b.made_of.wrap] || 'white';
  return eff.board_colour === 'white' ? 'white' : ({ golden: 'golden', black: '#2B2B2B', coloured: '#A8433A' })[eff.kraft_shade] || 'kraft';   // 20 Dec (K1)
}

function renderStudio() {
  const b = S.brief;
  if (isPhone() && (S.tab === 'spec' || (S.tab === 'quotes' && !b.quotes.length))) S.tab = 'preview';   // phone sheet: [3D | Dieline]
  document.body.classList.toggle('has-quotes', b.quotes.length > 0);
  const tp = document.querySelector('.tabpanels'), tpTop = tp ? tp.scrollTop : 0;
  requestAnimationFrame(() => { if (tp) tp.scrollTop = tpTop; });
  document.querySelectorAll('.tabs button').forEach(x => x.classList.toggle('on', x.dataset.tab === S.tab));
  ['preview', 'dieline', 'spec', 'quotes'].forEach(t => $('tab-' + t).classList.toggle('hidden', t !== S.tab));
  $('quoteCount').textContent = b.quotes.length || '';
  renderPreview(b);
  if (S.tab === 'dieline') renderDl(b);
  if (S.tab === 'spec') renderSpec(b);
  if (S.tab === 'quotes') renderQuotes(b);
  renderEstimate();
}

function renderDl(b) {
  const g = b.geometry;
  // a rigid box has two cut sheets (dielines/rigid.py): the printed wrap and the greyboard pieces under it, as tabs
  // [Board | Wrap], opening on the printed wrap; each piece's flat size and the parts line under the drawing
  const parts = g?.rigid?.board ? [['board', 'Board', g.rigid.board], ['wrap', 'Wrap', g]] : null;
  const part = parts ? (parts.find(p => p[0] === S.dlPart) || parts[1]) : null;
  const geo = part ? part[2] : g;
  const sized = ownSize();                         // no measurements until the size is the brand's own
  renderDieline($('dieline'), geo, { brand: true, zoom: true, sizes: sized,       // cm, text at least 12 px, pinch-zoom
    title: part ? (part[0] === 'board' ? `Board · ${g.rigid.greyboard_mm} mm greyboard` : 'Wrap · printed paper') : null });
  if (parts) {
    const pl = sized && rigidParts(g.rigid, part[0]);
    if (pl) $('dieline').append(pl);
    $('dieline').prepend(el('div', { class: 'seg sm dltabs', role: 'tablist', 'aria-label': 'Dieline part' },
      parts.map(([k, label]) => el('button', { type: 'button', role: 'tab', class: k === part[0] ? 'on' : '', 'aria-selected': String(k === part[0]),
        onclick: () => { S.dlPart = k; renderDl(S.brief); } }, label))));
  }
  $('dlStats').replaceChildren(sized ? dielineStats(geo) : el('p', { class: 'muted small' }, 'The flat size and sheet use show once you add your size.'));
  $('dlNote').textContent = !g ? ''
    : part?.[0] === 'wrap' ? `Printed wrap paper, turned in ${g.rigid.turn_in_mm || 15} mm over the board. Factory confirms the die.`
      : part?.[0] === 'board' ? `${g.rigid.greyboard_mm} mm greyboard pieces, cut on a guillotine and wrapped by hand.`
        : !sized ? 'The shape of this design. Factory draws the exact die once you add your size.'
        : g.exact ? 'Dieline at your size. Factory confirms the die.'
          : 'Closest standard dieline. Factory draws the exact die.';
}

function renderPreview(b) {
  const eff = b.effective, g = b.geometry;
  // the chosen design, drawn at the real outside size: board colour or print colour, logo on the lid, board edge by caliper
  const d = eff.design && S.designs?.[eff.design];
  const useArt = !!(d && g);
  // nothing chosen yet: a neutral outline, never a kraft mailer the brand didn't pick (QA fix 14)
  const none = !eff.design && !g;
  let ph = $('previewNone');
  if (!ph) { ph = el('div', { id: 'previewNone', class: 'stage3d stagenone hidden' }); $('preview3d').after(ph); }
  ph.classList.toggle('hidden', !none);
  document.querySelector('#tab-preview .stage-hint')?.classList.toggle('hidden', none);
  if (none) ph.replaceChildren(drawBox({ r: 'slotted', closed: true }, [3, 2, 1.6], { colour: 'card', stroke: '#A3ABBA', sw: 1, title: 'Your box' }),
    el('p', { class: 'muted small' }, b.usecase ? 'Your box shows here once you pick a box' : 'Your box shows here once you pick a design'));
  $('preview3d').classList.toggle('hidden', useArt || none);
  $('previewArt').classList.toggle('hidden', !useArt);
  $('artToggle').classList.toggle('hidden', !useArt);
  if (useArt) {
    const feats = eff.features || [];
    const open = S.artOpen ?? true;               // the same view on every step; the brand's Open / Closed choice sticks
    const art = { ...d.art_recipe, closed: d.art_recipe.closed || !open, window: feats.includes('window') || d.art_recipe.window, handle: feats.includes('handle_holes') || d.art_recipe.handle };
    const printed = eff.print_look && eff.print_look !== 'none';
    const opts = { colour: boxColour(b), logo: printed ? b.assets.logo : null, logoText: printed && !b.assets.logo ? 'YOUR LOGO' : null,
                   inside: printed && eff.print_sides === 'both' ? (b.brand_colour || PRINT_DEFAULT) : null,
                   finish: printed ? (eff.finish || 'none') : 'none',
                   sw: 0.32 + (g.caliper_mm || 3) * 0.07, title: d.name };
    if (!artViewer) artViewer = boxArtViewer($('previewArt'), art, g.outer_mm, opts);
    else artViewer.set(art, g.outer_mm, opts);
    $('artToggle').querySelectorAll('button').forEach(x => {
      x.classList.toggle('on', (x.dataset.v === 'open') === open);
      x.setAttribute('aria-pressed', String((x.dataset.v === 'open') === open));     // says which is shown (QA 22)
    });
  }
  viewer.set({ style: eff.style || 'mailer', dims: g ? g.outer_mm : [300, 220, 90], labelDims: g ? g.inner_mm : null, colour: boxColour(b),
    logo: b.assets.logo || null, look: eff.print_look || 'none', finish: eff.finish || 'none', features: eff.features || [], ghost: !g,
    hideLabels: !ownSize(),                       // no sizes on the box until they are the brand's own
    flute: eff.flute, caliper: g ? g.caliper_mm : null });
  const cap = $('stageCap');
  cap.replaceChildren();
  if (g) {
    const name = eff.design ? (S.designs?.[eff.design]?.name || eff.design) : S.cat.enums.style[eff.style];
    const cm = d => sizeText(d);     // in the unit the brand sizes in: inches until they type cm or mm (QA 20)
    const sized = ownSize();                      // our guessed size is never shown as a measurement (founder, 7 Dec)
    cap.append(...[el('span', {}, el('b', {}, name)),
      sized ? el('span', {}, 'Inside ', el('b', { class: 'num' }, cm(g.inner_mm))) : el('span', { class: 'muted' }, 'Add your size to see the measurements'),
      sized ? el('span', {}, 'Outside ', el('b', { class: 'num' }, cm(g.outer_mm))) : null,
      b.made_of?.route === 'card' ? el('span', {}, el('b', {}, b.made_of.text.replace('Mono carton · ', ''))) :
      b.made_of?.route === 'litholam' ? el('span', {}, el('b', {}, `Mono carton on ${eff.flute ? eff.flute + '-flute' : 'flute'}`)) :
      b.made_of?.route === 'rigid' ? el('span', {}, el('b', {}, b.made_of.text.split(' · ').slice(0, 2).join(' · '))) :
      eff.ply ? el('span', {}, el('b', {}, `${eff.ply}-ply ${wallName(eff.ply, eff.flute)}`)) : null,
      b.live ? el('span', { class: 'livetag' }, previewTag) : null].filter(Boolean));
    const c = b.courier;                          // box path: the product's weight isn't known here, so "at least"
    const cl = c && !b.usecase && sized ? courierLine(c, g.inner_mm, true, mm => ctx.set({ inner_dims: mm }, 'Trimmed for the courier')) : null;
    if (cl) cap.append(cl);
  }
  $('swatches').replaceChildren(b.assets.logo
    ? el('span', { class: 'logochip' }, el('img', { src: b.assets.logo, alt: 'Your logo' }),
      el('button', { type: 'button', class: 'btn ghost sm', onclick: () => api.briefPatch(b.id, { logo: null, brand_colour: null }).then(r => { S.brief = r; render(); }) }, 'Remove'))
    : el('button', { type: 'button', class: 'btn line sm', onclick: () => $('logoFile').click() }, '+ Add your logo'));
}

const SHOW_COURIER = false;
// What a courier bills for this box (slab kg, rounded up, on the real outside), and a chip when a few mm off one
// side drops a slab. No ₹ until a real courier rate card is checked (research/structure item 6).
function courierLine(c, inner, atLeast, trim) {
  if (!SHOW_COURIER) return null;                 // hidden (7 Dec 2026): brands found the courier line noise
  const kg = x => `${+x.toFixed(1)} kg`;
  const t = c.trim;
  const side = t ? ({ length: 'the length', width: 'the width', height: 'the height' })[t.side] : '';
  return el('span', { class: 'courier' },
    el('span', { class: 'cslab', title: `Courier volume weight ${kg(c.volume_kg)}: outside L×W×H cm ÷ ${c.divisor}, billed in ${c.slab_kg * 1000} g slabs` },
      `Courier bills ${atLeast ? 'at least ' : ''}`, el('b', {}, kg(c.kg))),
    t && inner ? el('button', { type: 'button', class: 'ctrim', title: `Take ${t.mm} mm off ${side} inside`,
      'aria-label': `Trim ${t.mm} mm off ${side} so the courier bills ${kg(t.kg)}`,
      onclick: () => trim(inner.map((x, i) => i === t.index ? Math.round((x - t.mm) * 10) / 10 : x)) },
    `Trim ${t.mm} mm → ${kg(t.kg)}`) : null);
}

const SPEC_GROUPS = [
  ['Product', ['product_name', 'category', 'shape', 'items_per_box', 'product_dims', 'weight_band', 'fragility', 'usage']],
  ['Box', ['family', 'design', 'style', 'inner_dims', 'material', 'backing', 'carton_board', 'carton_gsm', 'ply', 'flute', 'strength', 'stacking', 'board_colour', 'features']],
  ['Look', ['print_look', 'print_method', 'print_colours', 'print_sides', 'finish']],
  ['Order', ['quantity', 'quantity_breaks', 'design_status', 'city', 'pincode', 'needed_in_days', 'artwork', 'sample']],
];
const LEVEL_OF = { family: 'L2', quantity: 'review', design: 'L2', shape: 'L2', usage: 'L2', weight_band: 'L2', fragility: 'L2', product_dims: 'L2', inner_dims: 'L2',
                   ply: 'L3', flute: 'L3', strength: 'L3', board_colour: 'L3', stacking: 'L3',
                   material: 'L3', backing: 'L3', carton_board: 'L3', carton_gsm: 'L3' };
function renderSpec(b) {
  const host = $('spec');
  host.replaceChildren();
  for (const [title, keys] of SPEC_GROUPS) {
    const g = el('div', { class: 'specgroup' }, el('h3', {}, title));
    for (const k of keys) {
      if (k === 'material' && ['card', 'rigid'].includes(b.made_of?.route) && b.made_of.text) {
        // a mono carton or rigid box: what the engine prices it on, never the corrugated defaults (QA 5)
        g.append(el('div', { class: 'specrow' }, el('span', { class: 'k' }, 'Made of'), el('span', { class: 'v' }, b.made_of.text),
          el('span', { class: 'acts' }, el('button', { type: 'button', class: 'btn ghost sm', onclick: () => { closeSheet(); go('L3', 'material'); } }, 'Change'))));
        continue;
      }
      const f = b.fields[k];
      if (!f || specSkip(k, b)) continue;
      const ours = ['suggested', 'preset'].includes(f.source);      // only our picks get a badge; no badge = yours
      const lv = LEVEL_OF[k] || 'L4';
      const noSize = ours && ['inner_dims', 'product_dims'].includes(k);    // our guessed size is never shown as a size
      g.append(el('div', { class: 'specrow' }, el('span', { class: 'k' }, S.cat.fields[k] || k),
        el('span', { class: 'v' }, noSize ? el('span', { class: 'muted' }, 'Not given yet')
          : ['inner_dims', 'product_dims'].includes(k) && Array.isArray(f.value) && f.value.length === 3 ? sizeText(f.value) : f.text,   // 20 Dec (audit): as typed (in, cm or mm)
        ours && f.reason && !noSize && f.tag === 'typical' ? el('span', { class: 'why' }, f.reason) : null),
        el('span', { class: 'acts' }, ours && !noSize ? (f.tag === 'typical' ? el('span', { class: 'badge suggested' }, 'Typical') : ctx.recTag(f.reason)) : null,
          k === 'style' ? null : el('button', { type: 'button', class: 'btn ghost sm', onclick: () => { closeSheet(); go(unlocked(lv) ? lv : 'L1', k); } }, 'Change'))));
    }
    if (g.childElementCount > 1) host.append(g);
  }
}
// duplicates and internal fields stay out of the Spec tab
function specSkip(k, b) {
  const f = b.fields, eff = b.effective;
  if (k === 'category') return !!f.product_name;
  if (k === 'family' || k === 'style') return !!eff.design;
  if (k === 'print_method' || k === 'quantity_breaks') return true;
  const route = b.made_of?.route;
  if (['card', 'rigid'].includes(route) && ['ply', 'flute', 'strength', 'stacking', 'board_colour', 'backing', 'carton_board', 'carton_gsm'].includes(k)) return true;
  if (k === 'board_colour') return route === 'litholam';    // hidden under the printed top sheet
  if (k === 'design_status') return eff.design_status === 'new';
  return false;
}

function renderQuotes(b) {
  const host = $('quotes');
  host.replaceChildren();
  const list = b.quotes.length ? b.quotes : (b.estimate.quotes || []);
  if (!list.length) {
    host.append(el('div', { class: 'empty' }, b.missing.length ? 'Pick a design to see the price.' : `${MARKET ? 'No manufacturer on Snaplogo' : (b.maker?.name || 'This factory')} can't make this exact box. Change the design or board.`));
    return;
  }
  if (!b.quotes.length) host.append(el('p', { class: 'muted small' }, 'The factory\'s own price. Send it and they confirm within 6 hours.'));
  for (const q of list) {
    host.append(el('div', { class: 'quote' },
      el('div', { class: 'qh' },
        el('div', {}, el('div', { class: 'qn' }, q.maker.name), el('div', { class: 'qmeta' }, q.maker.city || ''), statusPill(q.status)),
        q.status === 'declined' ? el('div', { class: 'qp muted' }, 'Not available')
          : el('div', { class: 'qp' }, el('b', {}, inr(q.landed_per_box, 2)), el('div', { class: 'qmeta' }, ' a box, all-in'),
            el('div', { class: 'qmeta' }, `at ${num(q.qty)} · ${q.lead_days} days`))),
      q.note ? el('div', { class: 'note' }, el('b', {}, 'Factory note: '), q.note) : null,
      q.status === 'declined' ? null : el('details', {}, el('summary', {}, 'See the full breakdown'), quoteBreakdown(q, { allIn: true }))));
  }
}

// "▲ ₹2.86" beside the price for a moment after any change: the price itself tells what the change did
function deltaChip() {
  const p = S.pdelta;
  if (!p || Date.now() - p.at > 2500) return null;
  return el('span', { class: 'pdelta ' + (p.d > 0 ? 'up' : 'down') }, `${p.d > 0 ? '▲' : '▼'} ${inr(Math.abs(p.d), 2)}`);
}

// the order as the factory receives it (QA fixes 4, 5): the engine's exact total (boxes + die & plates, freight on its own
// line), plus the outer shipper when the brand added one (server attach_shipper adds it on submit)
const shipperOf = e => (e?.quotes || [])[0]?.shipper || null;
// the brand chose a quantity (a Review chip, a typed number or the chat); until then the price rests on a neutral
// basis (1,000, or a use-case preset) labelled "at 1,000" so it never reads as a recommendation (SPEC 3)
const qtyPicked = b => { const q = b?.fields?.quantity; return !!q && !['preset', 'suggested'].includes(q.source); };
function orderTotal(e) {
  const q = (e?.quotes || [])[0];
  // 20 Dec (audit): the total the factory's quote and WhatsApp say (boxes + one-time); the per-box × qty sum only when it isn't sent
  const boxes = e.order_min != null ? e.order_min : Math.round(Math.round(e.landed_min * 100) / 100 * e.qty);
  return boxes + (q?.shipper?.total || 0);
}
// 20 Dec (critic S6): a wall named as it is made: 7-ply "BC" is B + C + C, so BCC; 9-ply "BC" is BCBC
const wallName = (ply, f) => (!f ? '' : Number(ply) === 7 && f.length === 2 ? f + f[1] : Number(ply) === 9 && f.length === 2 ? f + f : f);
const needText = b => (b.usecase ? 'Pick a box to see the price' : 'Pick a design to see the price');   // step 2 lists every design (All)
// the factory's own GST rate (commercial.gst_pct), never a fixed 5%
const gstText = e => (e.gst_pct == null ? 'GST extra' : e.gst_pct ? `GST ${num(e.gst_pct)}% extra` : 'No GST');
// price_shown when the price the brand sees changes (not hover previews); cant_make once per reason set
function priceShown(b) {
  const e = b.estimate || {};
  if (!e.ready) return;
  if (!e.can_make) {
    const key = 'x' + (e.reasons || []).join('|');
    if (S.shownKey !== key) { S.shownKey = key; T.track('cant_make', { reasons: (e.reasons || []).slice(0, 5) }); }
    return;
  }
  const rg = e.range && !e.range.final && ['L1', 'L2'].includes(S.level) ? e.range : null;
  const p = rg ? { kind: 'range', low: Math.floor(rg.low), high: Math.ceil(rg.high) }
    : { kind: 'single', low: +(+e.landed_min).toFixed(2), high: +(+e.landed_min).toFixed(2) };
  const key = [p.kind, p.low, p.high, e.qty].join('|');
  if (S.shownKey === key) return;
  S.shownKey = key;
  T.track('price_shown', { ...p, unit: +(+e.landed_min).toFixed(2), total: Math.round(e.landed_min * e.qty), qty: e.qty,
    one_time: e.one_time_min, can_make: true, final: !!(e.range?.final ?? true),
    picks_left: rg ? rg.pending.length : (e.picks || []).length });
}

// nothing from the brand yet (a box just opened: no tap, words, photo or logo): no price anywhere (founder, 7 Dec)
const entered = b => !!b?.assets?.logo || Object.values(b?.fields || {}).some(f => SURE.includes(f?.source));
function renderEstimate(b = S.brief) {
  document.body.classList.toggle('blank', !entered(b));
  renderBar();                                     // the phone bar: always the committed price (never a preview)
  const e = b.estimate, host = $('estimate');
  host.replaceChildren();
  if (!entered(b)) return;
  if (!b.live) priceShown(b);
  if (!e.ready) {
    host.append(el('div', {}, el('div', { class: 'need' }, needText(b))));
    return;
  }
  if (!e.can_make) {
    host.append(el('div', {}, el('div', { class: 'need' }, `${MARKET ? 'No manufacturer on Snaplogo' : (b.maker?.name || 'This factory')} can't make this exact box`),
      el('div', { class: 'sub' }, (e.reasons || []).join(' · '))));
    return;
  }
  const has = b.quotes.length > 0 && !b.changed_since_submit;
  // a range on L1–L2 while the key values are open; from L3 on, one price (our recommendations fill the gaps)
  const rg = !b.live && e.range && !e.range.final && ['L1', 'L2'].includes(S.level) && !(MARKET && Math.abs(e.range.high - e.range.low) < 0.005) ? e.range : null;   // market: one price, no range
  const estimated = !rg && e.range && !e.range.final;
  const money = rg ? `${inr(Math.floor(rg.low), 0)} – ${inr(Math.ceil(rg.high), 0)}` : inr(e.landed_min, 2);
  const GO = { design: ['L2'], size: ['L3', 'size'], quantity: ['review'], print: ['L4', 'look'], board: ['L3', 'ply'] };
  const goTo = (lv, fo) => { closeSheet(); if (unlocked(lv)) go(lv, fo); };
  const picks = e.picks || [];
  const pend = rg ? null                           // no "Narrows as you confirm …" line (7 Dec 2026)
    : b.live ? el('div', { class: 'pending done' }, 'Preview')
      // what the price rests on, each one tap from its control (backend/reasons.py pick_text, largest price swing first)
      : estimated ? (picks.length ? el('div', { class: 'pending done est' }, '★ Recommended: ', ...picks.flatMap((p, i) => [i ? ' · ' : '',
          el('button', { type: 'button', class: 'linkbtn', onclick: () => goTo(...(p.go || GO[p.part] || [S.level])) }, p.text)])) : null)
        : el('div', { class: 'pending done' }, '✓ Final price for this spec');
  const onReview = S.level === 'review';           // Review has the one Send: the sidebar keeps only the price
  // Review before a quantity is picked: the same headline as Review's own price and the phone bar (its quantity named),
  // not the 1,000-box fallback the steps before price at (QA 9 Dec)
  const hd = onReview && !qtyPicked(b) ? S.send?.dflt : null;
  host.append(el('div', { class: 'estbody' },
    el('div', { class: 'sub' }, hd ? `From · at ${num(hd.qty)} boxes, all-in` : qtyPicked(b) ? `${num(e.qty)} boxes, all-in` : `at ${num(e.qty)} boxes, all-in`),
    el('div', { class: 'price' + (rg ? ' range' : '') }, MARKET ? el('span', { class: 'sub mfromw' }, 'from ') : null, hd ? inr(hd.per_box, 2) : money, el('span', { class: 'sub' }, ' a box'), hd ? null : deltaChip()),
    shipperOf(e) ? el('div', { class: 'sub shipline' }, `+ shipper ${inr(shipperOf(e).per_box, 2)} a box`,
      hd ? null : ' · ', hd ? null : el('b', { class: 'num' }, `${inr(orderTotal(e), 0)} total`)) : null,
    onReview ? (qtyPicked(b) ? null : el('div', { class: 'sub' }, 'Pick your quantity on the left to see your total')) : pend,
    onReview ? null : el('div', { class: 'sub' }, rg ? `Now ${inr(e.landed_min, 2)} with the recommended picks · ${gstText(e)}`
      : `All-in · ${e.lead_min} days · ${gstText(e)}`)),     // the words Review uses
    ...(onReview ? [] : [has && !MARKET ? el('button', { class: 'btn line lg', onclick: () => { S.tab = 'quotes'; renderStudio(); } }, 'View quote')
      : el('button', { class: 'btn lg', disabled: !unlocked('review'), onclick: () => { closeSheet(); go('review', null, { via: 'review_button' }); } }, 'Review and send')]));
}

// ---------------------------------------------------------------- the phone bar and the [3D | Dieline] sheet
// During the flow: "₹x a box · 1,000 [thumb] [Next →]". On Review: "[thumb] [Send to Kaveri →]" over
// "Kaveri confirms the price in 6 hrs". The thumbnail is the live box; it pulses when a choice changes it and opens
// the sheet. Every target is at least 44 px. The price is the committed one, the same as Quotes.
const shortName = b => (b.maker?.name || 'the factory').split(/\s+/)[0];
let thumbSig = null, thumbPulse = 0;
function mThumb() {
  const b = S.brief, eff = b.effective, g = b.geometry;
  const d = eff.design && S.designs?.[eff.design];
  const printed = eff.print_look && eff.print_look !== 'none';
  const sig = JSON.stringify([eff.design, g?.outer_mm, boxColour(b), eff.print_look, (b.assets.logo || '').length, eff.finish, eff.features]);
  if (thumbSig !== null && sig !== thumbSig) thumbPulse = Date.now() + 1300;
  thumbSig = sig;
  let art;
  try {
    art = d && g ? drawBox({ ...d.art_recipe, closed: true }, g.outer_mm, { colour: boxColour(b), logo: printed ? b.assets.logo : null,
      logoText: printed && !b.assets.logo ? 'LOGO' : null, sw: 1.4, title: d.name })
      : drawBox({ r: 'slotted', closed: true }, [3, 2, 1.6], { colour: 'card', stroke: '#A3ABBA', sw: 1.2, title: 'Box' });   // neutral until a box is chosen
  } catch { art = el('span', {}, '3D'); }
  return el('button', { type: 'button', class: 'mthumb' + (Date.now() < thumbPulse ? ' pulse' : '') + (g ? '' : ' ghost'),
    'aria-label': 'See your box in 3D and its dieline', onclick: () => openSheet('preview') }, art);
}
function renderBar() {
  const b = S.brief, e = b.estimate || {}, mbar = $('mbar');
  const onReview = S.level === 'review';
  document.body.classList.toggle('on-review', onReview && !!e.ready && !!e.can_make);
  document.body.classList.toggle('at-review', onReview);      // a hook for Review-only styling (the pane keeps its tabs)
  mbar.replaceChildren();
  // phone, step 1: no price bar until there is a price, so the chat gets the room
  document.body.classList.toggle('no-price', !e.ready && S.level === 'L1');
  if (!e.ready || !e.can_make) {
    mbar.append(el('span', { class: 'mprice muted small' }, !e.ready ? needText(b) : 'Can\'t make this exact box'), mThumb());
    return;
  }
  const rg = e.range && !e.range.final && ['L1', 'L2'].includes(S.level) && !(MARKET && Math.abs(e.range.high - e.range.low) < 0.005) ? e.range : null;
  const money = rg ? `${inr(Math.floor(rg.low), 0)} – ${inr(Math.ceil(rg.high), 0)}` : inr(e.landed_min, 2);
  if (onReview && MARKET) {                          // 22 Dec: market: "from ₹x a box" and Request quotes (N), pressed from the list's own button
    const st = S.send || {};
    mbar.append(el('div', { class: 'mrow' },
      el('div', { class: 'mprice' }, el('span', { class: 'mfrom' }, 'From'), el('b', { class: 'num' }, inr(e.landed_min, 2)), el('span', { class: 'small muted' }, 'a box')),
      mThumb(),
      el('button', { type: 'button', class: 'btn msend', disabled: st.disabled || !st.send ? true : null, onclick: () => st.send?.(), onpointerdown: ev => ev.preventDefault() },
        st.busy ? 'Sending…' : st.sent ? 'Sent ✓' : st.none ? 'Send to Snaplogo' : `Request quotes (${st.n || 0})`)));
    return;
  }
  if (onReview) {
    const st = S.send || {}, who = shortName(b);
    const sh = shipperOf(e);
    // no quantity picked yet (SPEC 3): "From ₹x a box" and "Pick a quantity", which scrolls to Review's chips
    const needQ = !!st.needQty && !st.sent;
    mbar.append(el('div', { class: 'mrow' },
      needQ || st.typed ? el('button', { type: 'button', class: 'mprice mtap', onclick: () => st.toQty?.(), 'aria-label': 'Pick a quantity' },
        ...(st.dflt ? [el('b', { class: 'num' }, inr(st.dflt.per_box, 2)), el('span', { class: 'mqty' }, `a box at ${num(st.dflt.qty)}`)]
          : [el('span', { class: 'mfrom' }, 'From'), el('b', { class: 'num' }, inr(st.from ?? e.landed_min, 2)), el('span', { class: 'small muted' }, 'a box')]))
        : el('button', { type: 'button', class: 'mprice mtap', onclick: () => st.breakdown?.(), 'aria-label': 'See the price breakdown' },
          el('b', { class: 'num' }, inr(e.landed_min, 2)), el('span', { class: 'small muted' }, sh ? `+ shipper · ${inr(orderTotal(e), 0)}` : 'a box')),
      mThumb(),
      needQ ? el('button', { type: 'button', class: 'btn msend needq', 'aria-disabled': 'true', onclick: () => st.toQty?.() }, 'Pick a quantity')
        : el('button', { type: 'button', class: 'btn msend', disabled: st.disabled || !st.send ? true : null, onclick: () => st.send?.(),
          onpointerdown: ev => ev.preventDefault() },     // the quantity box keeps focus: its blur would redraw under the tap
          b.maker?.whatsapp && !st.busy && (!st.sent || st.waAgain) ? el('span', { class: 'wa-i', html: WA_SVG }) : null,
          st.busy ? 'Sending…' : st.sent ? (st.waAgain ? `WhatsApp ${who} →` : `Sent to ${who} ✓`) : b.maker?.whatsapp ? (st.update ? `WhatsApp the update to ${who} →` : `WhatsApp ${who} →`)
            : st.update ? `Send the update to ${who} →` : `Send to ${who} →`)),
      // before sending, the page above says it once already (Dec 9: no repeated text)
      ...(st.sent ? [el('div', { class: 'mconf' }, `${who} confirms the price in 6 hrs · we'll show it here`)] : []));
    return;
  }
  const order = LEVELS.map(l => l[0]), nxt = order[order.indexOf(S.level) + 1];
  mbar.append(...[el('div', { class: 'mprice' }, MARKET ? el('span', { class: 'mfrom' }, 'From') : null, el('b', { class: 'num' }, money), deltaChip(),
    // the quantity this price is for stays on the narrowest phones (QA 9 Dec: ₹5.47 here, "From ₹4.43" on Review)
    rg ? el('span', { class: 'mqty' }, 'a box')
      : shipperOf(e) ? el('span', { class: 'small muted' }, ` + shipper · ${inr(orderTotal(e), 0)}`)
        : el('span', { class: 'mqty' }, `a box ${qtyPicked(b) ? 'for' : 'at'} ${num(e.qty)}`)),
    mThumb(),
    nxt && unlocked(nxt) ? el('button', { type: 'button', class: 'btn mnext', onclick: () => go(nxt, null, { via: 'phone_next' }) },
      nxt === 'review' ? 'Review →' : 'Next →') : null].filter(Boolean));   // DOM append prints a null as "null"
}

// an in-page confirm under its button: resolves true / false; Escape or a tap outside cancels
function confirmIn(anchor, text, okLabel) {
  document.querySelector('.qconfirm')?.remove();
  return new Promise(resolve => {
    const done = v => { box.remove(); removeEventListener('keydown', key, true); removeEventListener('pointerdown', out, true); anchor.focus?.(); resolve(v); };
    const ok = el('button', { type: 'button', class: 'btn sm', onclick: () => done(true) }, okLabel);
    const box = el('div', { class: 'qconfirm', role: 'alertdialog', 'aria-modal': 'false', 'aria-label': text },
      el('p', {}, text), el('div', { class: 'qcbtns' }, el('button', { type: 'button', class: 'btn line sm', onclick: () => done(false) }, 'Keep this one'), ok));
    const key = e => { if (e.key === 'Escape') { e.stopPropagation(); done(false); } };
    const out = e => { if (!box.contains(e.target)) done(false); };
    const r = anchor.getBoundingClientRect();
    box.style.top = `${Math.round(r.bottom + 8)}px`;
    box.style.right = `${Math.max(8, Math.round(innerWidth - r.right))}px`;
    document.body.append(box);
    addEventListener('keydown', key, true);
    setTimeout(() => addEventListener('pointerdown', out, true));
    ok.focus();
  });
}
function openSheet(tab, full) {
  if (tab) S.tab = tab;
  T.track('view', { tab: S.tab, phone_sheet: true });
  document.body.classList.add('show-studio');
  document.body.classList.toggle('sheet-full', !!full);
  renderStudio();
  $('closeStudio').focus({ preventScroll: true });
}
function closeSheet() {
  if (!document.body.classList.contains('show-studio')) return;
  document.body.classList.remove('show-studio', 'sheet-full');
}

init();

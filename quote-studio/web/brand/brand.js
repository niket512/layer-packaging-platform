// Brand Box Studio: a visual flow (L1 box type → L2 design → L3 board → L4 look & order → review) on the left,
// the live 3D / dieline / spec / quotes and the running price on the right. Typing is the fallback: the
// "Describe it" box at the foot of every level (ask.js) handles what the tiles don't show.
import * as T from './track.js';                  // first: wraps fetch so every API call carries the visitor and session ids
import { api } from '../shared/api.js';
import { el, svg, inr, num, dims, store, readImage } from '../shared/util.js';
import { createBoxViewer, PRINT_DEFAULT } from '../shared/box3d.js';
import { drawBox, boxArtViewer } from '../shared/boxart.js';
let artViewer = null;
import { renderDieline, dielineStats } from '../shared/dieline.js';
import { quoteBreakdown, statusPill } from '../shared/quote-view.js';

const MKEY = 'snaplogo.brand.factory';
// /b/<slug> (window.QS_LINK from the server): one factory, no picker, the logo stays on the link
const LINK = window.QS_LINK || null;
let FRAMED = false;
try { FRAMED = window.top !== window.self; } catch { FRAMED = true; }
// two paths: box-type (the brand knows the box) and product (it only knows what it ships: "Your box")
const BOX_LEVELS = [['L1', 'Box type'], ['L2', 'Design'], ['L3', 'Material & size'], ['L4', 'Look & order'], ['review', 'Review']];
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
const S = { changes: {}, reached: 0, brief: null, cat: null, health: null, level: 'L1', focus: null, tab: 'preview', fam: null, des: null,
            showLess: false, sizeForm: false, live: false };
const $ = id => document.getElementById(id);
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
  get brief() { return S.brief; },
  get level() { return S.level; },
  get focus() { return null; },                   // the page scrolls to sections itself (modules don't)
  get viewer() { return viewer; },
  get design() { return S.designs?.[S.brief?.effective?.design] || null; },   // catalogue record: art_recipe, art_dims, name
  api: call, toast, inr, el, svg,
  // the one tag for our picks: "★ Recommended · <reason>" (reason: 2-3 words from backend/reasons.py, or none)
  recTag: reason => el('span', { class: 'rec' }, el('span', { class: 'rl' }, '★ Recommended'), ...(reason ? [' ', el('span', { class: 'rr' }, '· ' + reason)] : [])),
  async set(updates, label, { source, ...extra } = {}) {
    const how = source || S.source || 'tap'; S.source = null;
    try {
      const r = await call(`/api/briefs/${S.brief.id}/config`, { method: 'POST', body: { set: updates || {}, lite: true, ...extra } });
      const prev = S.brief;
      S.brief = r.brief; S.live = false;
      choices(prev, S.brief, how);
      track(prev, S.brief, false);
      render();
      document.dispatchEvent(new CustomEvent('snaplogo:set', { detail: { updates } }));   // the chat clears a stale answer
      return S.brief;
    } catch (e) { toast(e.message); throw e; }
  },
  async clear(fields) { return ctx.set({}, null, { clear: fields }); },
  preview: (updates, tag) => livePreview(updates, 120, tag),
  endPreview: () => endPreview(),
  go: (level, focus, opts) => go(level, focus, opts),     // opts.from 'review': that step shows "Back to review"
  sendReady: st => { S.send = st; if (S.level === 'review') renderEstimate(); },   // Review's Send, for the phone bar
  pickPhoto: () => loadMod('ask').then(m => m?.pickPhoto?.()),
  leaveProduct: async () => {                     // "Pick a box type instead": the answers stay on the brief
    try {
      const r = await call(`/api/briefs/${S.brief.id}/product`, { method: 'DELETE' });
      const prev = S.brief;
      S.brief = r.brief; S.fam = S.des = null;
      S.trigger = 'box_instead'; choices(prev, S.brief, 'tap');
      syncFlow(); S.trigger = null; S.level = 'L2'; S.reached = 1;
      stepSeen('L2', 'box_instead');
      render();
    } catch (e) { toast(e.message); }
  },
  refresh: async (brief, why, how) => {           // how: 'undo', 'send'… when it isn't the chat                // the chat's way in: its changes get marked on the page
    const prev = S.brief;
    S.brief = brief || await api.brief(S.brief.id); S.fam = S.des = null;
    S.trigger = how || (why === 'from your photo' ? 'photo' : why === 'from your chat' ? 'text' : 'chat');
    choices(prev, S.brief, S.trigger === 'photo' ? 'photo' : S.trigger === 'text' ? 'chat' : S.trigger);
    // a fresh setup (a new product or path) marks nothing — Your box shows "From your photo" tags itself;
    // an update to what is already on screen marks each changed control with its reason
    track(prev, S.brief, (prev?.usecase?.id || null) === (S.brief.usecase?.id || null), why);
    render();
    S.trigger = null;
  },
  setBrief: brief => {                            // a tap that went through its own endpoint (e.g. "Your box")
    const prev = S.brief;
    S.brief = brief; S.fam = S.des = null; S.live = false;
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
    const via = { via: 'chat_jump' };
    if (goTo?.level && goTo.level !== S.level) return go(goTo.level, goTo.focus, via);
    if (S.level === 'L1' && set.has('family') && unlocked('L2')) return go('L2', null, via);
    if (S.level === 'L2' && set.has('design') && unlocked('L3')) return go('L3', null, via);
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
      if (r.bottom < hr.top + 40 || r.top > hr.bottom - 40) out.push({ level: k, label: SEC_TITLE[k] });
    }
    return out;
  },
  // the next thing to settle, for the chat's "Next:" hint
  nextHint: () => {
    const e = S.brief.estimate || {}, rg = e.range;
    const where = { design: ['L2', null, 'pick a design'], size: ['L3', 'size', 'confirm the size'], quantity: ['L3', 'quantity', 'confirm how many'],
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

// ---------------------------------------------------------------- boot
async function init() {
  try {
    [S.cat, S.health] = await Promise.all([api.catalog(), api.health()]);
  } catch {
    $('level').append(el('div', { class: 'error-box' }, 'Cannot reach the Quote Studio server. Start it with python3 backend/server.py.'));
    return;
  }
  viewer = createBoxViewer($('preview3d'), { labels: true, toScale: true });
  try { S.designs = Object.fromEntries((await call('/api/designs')).designs.map(d => [d.code, d])); } catch { S.designs = {}; }
  $('artToggle').querySelectorAll('button').forEach(x => x.addEventListener('click', () => {
    S.artOpen = x.dataset.v === 'open'; renderPreview(S.brief);
    T.track('view', { art_open: S.artOpen });
  }));
  S.makers = await api.makers().catch(() => []);
  const qs = new URLSearchParams(location.search);
  const want = LINK?.maker || qs.get('maker') || store(MKEY);
  S.maker = (S.makers.find(m => m.id === want) || S.makers[0] || {}).id || null;
  if (LINK) {                                       // the factory picker hides (brand.css); its name shows instead
    document.documentElement.classList.add('locked');
    const nm = S.makers.find(m => m.id === LINK.maker)?.name || LINK.name;
    if (nm) document.querySelector('.top .factory')?.after(el('span', { class: 'factoryname' }, nm));
  }
  $('factory').replaceChildren(...S.makers.map(m => el('option', { value: m.id, selected: m.id === S.maker }, m.name)));
  $('factory').addEventListener('change', switchFactory);
  renderFactoryInfo();
  const id = qs.get('brief');
  if (id) { try { S.brief = await api.brief(id); } catch { S.brief = null; } }
  if (S.brief?.maker && LINK && S.brief.maker.id !== LINK.maker) S.brief = null;   // a link stays on its own factory
  if (S.brief?.maker) { S.maker = S.brief.maker.id; $('factory').value = S.maker; renderFactoryInfo(); }
  if (!S.brief) await newBrief();
  T.setContext(() => ({ brief_id: S.brief?.id, step: S.level, path: S.brief?.usecase ? 'product' : 'box' }));
  T.sessionStart({ brief_id: S.brief.id });
  const h = (location.hash || '').slice(1).split('/');
  if (LEVELS.some(l => l[0] === h[0]) && unlocked(h[0])) { S.level = h[0]; S.focus = h[1] || null; }
  syncFlow();
  S.reached = Math.max(0, LEVELS.findIndex(l => l[0] === S.level));
  const code = qs.get('d') || (h[0] === 'd' ? h[1] : null);     // deep link to a design: ?d=0427
  bind();
  history.replaceState({ level: S.level }, '', `#${S.level}`);
  S.booted = true;
  if (code) await chooseDesign(code, true);
  else render();
  stepSeen(S.level, h[0] || code ? 'deeplink' : 'load');
  setInterval(poll, 6000);
}

async function newBrief() {
  S.brief = await call('/api/briefs', { method: 'POST', body: { session: T.ids.session, maker: S.maker,
    ...(LINK ? { link: LINK.slug, via: LINK.via } : {}) } });
  S.level = 'L1'; S.focus = null; S.tab = 'preview'; S.fam = S.des = null; S.reached = 0; S.changes = {};
}

// The factory's location, Google rating (entered by Snaplogo's admin) and GSTIN, beside its name in the header.
// Only what the factory has saved shows; on a phone a "★ 4.6 · Peenya" summary opens the full details.
function renderFactoryInfo() {
  $('finfo')?.remove();
  const m = S.makers.find(x => x.id === S.maker);
  if (!m) return;
  const place = [m.area, m.city].filter(Boolean).filter((x, i, a) => a.indexOf(x) === i).join(', ');
  const g = m.google;
  const pin = svg('svg', { viewBox: '0 0 16 16', width: 13, height: 13, 'aria-hidden': 'true' },
    svg('path', { d: 'M8 15s5-4.6 5-8.6A5 5 0 0 0 3 6.4C3 10.4 8 15 8 15z', fill: 'none', stroke: 'currentColor', 'stroke-width': 1.5 }),
    svg('circle', { cx: 8, cy: 6.4, r: 1.8, fill: 'currentColor' }));
  const reviews = g?.reviews ? ` (${num(g.reviews)})` : '';
  const rating = g && [el('b', { class: 'fstar' }, `★ ${g.rating.toFixed(1)}`), `${reviews} on Google`];
  const items = [
    place && el('span', { class: 'fitem floc' }, pin, place),
    g && (g.url ? el('a', { class: 'fitem frate', href: g.url, target: '_blank', rel: 'noopener noreferrer',
      title: 'Google rating, opens Google Maps' }, rating)
      : el('span', { class: 'fitem frate', title: 'Google rating' }, rating)),
    m.gstin && el('span', { class: 'fitem fgst' }, 'GSTIN ', el('span', { class: 'mono' }, m.gstin)),
  ].filter(Boolean);
  if (!items.length) return;
  const det = el('div', { class: 'fdet', id: 'fdet' }, items);
  const sum = el('button', { type: 'button', class: 'fsum', 'aria-expanded': 'false', 'aria-controls': 'fdet',
    'aria-label': `About ${m.name}` },
    LINK && el('b', { class: 'fsname' }, m.name),
    el('span', {}, [g && `★ ${g.rating.toFixed(1)}`, m.area || m.city, !g && !place && 'GSTIN'].filter(Boolean).join(' · '), ' ▾'));
  const box = el('div', { class: 'finfo', id: 'finfo' }, sum, det);
  sum.addEventListener('click', e => {
    e.stopPropagation();
    const open = box.classList.toggle('open');
    sum.setAttribute('aria-expanded', String(open));
    if (open) T.track('view', { factory_info: true });
  });
  (document.querySelector('.top .factoryname') || document.querySelector('.top .factory')).after(box);
}

document.addEventListener('click', e => {           // a tap outside closes the factory details (phones)
  const box = $('finfo');
  if (box?.classList.contains('open') && !box.contains(e.target)) {
    box.classList.remove('open'); box.querySelector('.fsum')?.setAttribute('aria-expanded', 'false');
  }
});

async function switchFactory(e) {
  T.track('factory_switch', { from: S.maker, to: e.target.value });
  S.maker = e.target.value;
  renderFactoryInfo();
  store(MKEY, S.maker);
  try { S.brief = await api.briefPatch(S.brief.id, { maker_id: S.maker }); } catch (err) { toast(err.message); }
  S.fam = S.des = null;
  if (!unlocked(S.level)) S.level = 'L1';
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
    history.pushState({ level: 'L1' }, '', '#L1'); render(); stepSeen('L1', 'new_box');
  });
  // the logo: inside the iframe or on a factory's link it never navigates away (that would drop the box); it goes to the top
  document.querySelector('.top .logo')?.addEventListener('click', e => {
    if (!LINK && !FRAMED) return;
    e.preventDefault();
    $('level').scrollTo({ top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  });
  $('closeStudio').addEventListener('click', () => document.body.classList.remove('show-studio'));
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
    if (lv && unlocked(lv)) { S.level = lv; S.focus = null; render(); stepSeen(lv, 'back_button'); }
  });
  addEventListener('keydown', e => { if (e.key === 'Escape') closeDrawer(); });
}

function unlocked(level) {
  const eff = S.brief?.effective || {};
  if (level === 'L1') return true;
  if (level === 'P') return !!S.brief?.usecase;
  if (level === 'L2') return !!eff.family;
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
  if (!unlocked(level)) { toast(level === 'L2' ? 'Pick a box type first' : 'Pick a design first'); return; }
  S.level = level; S.focus = focus;
  stepSeen(level, opts?.via || (opts?.from === 'review' ? 'review_value' : 'nav'));
  history.pushState({ level }, '', `#${level}${focus ? '/' + focus : ''}`);
  closeDrawer();
  const idx = LEVELS.findIndex(l => l[0] === level);
  if (idx > S.reached) {                           // a step not reached yet: open it (earlier steps stay open)
    S.reached = idx;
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
  renderStepper();
  renderLevel();
  renderStudio();
  renderAsk();
  logoColour();
}

const fieldText = k => S.brief.fields[k]?.text;
function stepPick(level) {
  const eff = S.brief.effective;
  if (!unlocked(level)) return null;
  if (level === 'L1') return eff.family ? S.cat.enums.family?.[eff.family] || eff.family : null;
  if (level === 'L2') return eff.design ? (fieldText('design') || eff.design).replace(/ \(FEFCO .*\)/, '') : null;
  if (level === 'L3' && S.brief?.usecase) return eff.ply ? `${eff.ply}-ply ${eff.flute || ''}`.trim() : null;   // Board, on the product path
  if (level === 'L3') {
    const q = eff.quantity ? `${num(eff.quantity)} boxes` : null;
    const d0 = eff.inner_dims ? eff.inner_dims.map(x => +(x / 10).toFixed(1)).join('×') + ' cm' : null;
    if (q || d0) return [d0, q].filter(Boolean).join(' · ');
    const d = eff.inner_dims ? eff.inner_dims.map(x => +(x / 10).toFixed(1)).join('×') + ' cm' : null;
    return [eff.ply ? `${eff.ply}-ply` : null, d].filter(Boolean).join(' · ') || null;
  }
  if (level === 'P') return secSummary('P') || null;
  if (level === 'L4') return ({ none: 'Plain', logo: 'Logo print', full: 'Full colour' })[eff.print_look] || null;
  return null;
}

function renderStepper() {
  const host = $('stepper');
  const idx = LEVELS.findIndex(l => l[0] === S.level);
  host.replaceChildren(...LEVELS.map(([k, label], i) => {
    const ok = unlocked(k), pick = i < 4 ? stepPick(k) : null;
    const dot = Object.entries(S.changes || {}).some(([f, c]) => !c.seen && levelOf(f) === k);
    return el('button', { type: 'button', class: 'step' + (k === S.level ? ' on' : '') + (i < idx ? ' done' : '') + (dot ? ' dot' : ''),
      disabled: !ok, 'aria-current': k === S.level ? 'step' : null, onclick: () => go(k, null, { via: 'stepper' }) },
      el('span', { class: 'n' }, i < 4 ? String(i + 1) : '✓'), el('span', { class: 'lbl' }, label),
      pick ? el('span', { class: 'pick' }, pick) : null);
  }));
}

async function loadMod(name) {
  if (!mods[name]) mods[name] = import(`./${name}.js?v=${Date.now() % 1e6}`).catch(() => null);
  return mods[name];
}

// ---------------------------------------------------------------- one vertical page: five sections, one open
// Decided after a research + debate round: the steps stack top to bottom; the open step shows its full body,
// finished steps fold to a one-line summary (tap to change), later steps show greyed with what's left. The stepper
// stays pinned on top; the chat bar stays pinned at the foot. Only the open step renders a body (same cost as before).
const secTitle = k => (S.brief?.usecase && k === 'L3' ? 'Board' : SEC_TITLE[k]);
const SEC_TITLE = { L1: 'Box type', L2: 'Design', L3: 'Material & size', L4: 'Look & order', review: 'Review and send', P: 'Your box' };
const SEC_KEYS = { L1: ['family'], L2: ['design', 'usage', 'shape', 'weight_band', 'fragility'],
  L3: ['inner_dims', 'product_dims', 'quantity', 'ply', 'flute', 'strength', 'board_colour'],
  L4: ['print_look', 'print_colours', 'print_sides', 'finish', 'features'], review: [],
  P: ['design', 'family', 'inner_dims', 'product_dims', 'items_per_box', 'quantity', 'product_name'] };
const levelOf = field => (S.brief?.usecase && SEC_KEYS.P.includes(field) ? 'P'
  : Object.keys(SEC_KEYS).find(k => k !== 'P' && SEC_KEYS[k].includes(field))) || null;

function secSummary(k) {
  const f = S.brief.fields, eff = S.brief.effective;
  if (k === 'review') return S.brief.quotes?.length ? `Sent · ${S.brief.quotes.length} quote${S.brief.quotes.length > 1 ? 's' : ''}` : 'Not sent yet';
  if (k === 'L3' && S.brief.usecase) return [eff.ply ? `${eff.ply}-ply ${eff.flute || ''}`.trim() : null, f.strength?.text,
    eff.board_colour === 'white' ? 'white top' : null].filter(Boolean).join(' · ');   // Board, on the product path
  if (k === 'L3') {
    const d = eff.inner_dims ? eff.inner_dims.map(x => +(x / 10).toFixed(1)).join(' × ') + ' cm' : null;
    return [d, eff.quantity ? `${num(eff.quantity)} boxes` : null, eff.ply ? `${eff.ply}-ply ${eff.flute || ''}`.trim() : null,
      f.strength?.text].filter(Boolean).join(' · ');
  }
  if (k === 'L4') return [({ none: 'No print', logo: 'Logo print', full: 'Full colour' })[eff.print_look],
    eff.finish && eff.finish !== 'none' ? f.finish?.text : null].filter(Boolean).join(' · ');
  if (k === 'L2') return eff.design ? (fieldText('design') || eff.design) : '';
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
  const lock = k !== firstLocked ? '' : { L2: 'Pick a box type first', L3: 'Pick a design first', L4: 'Pick a design first', review: 'Pick a design first' }[k];
  const done = state === 'done' || (state === 'open' && k !== 'review' && keys.some(x => f[x] && !['suggested', 'preset'].includes(f[x].source)));
  return el('div', { class: 'sechead' + (fresh ? ' flash' : '') + (done ? ' isdone' : '') },
    el('span', { class: 'secn' }, done || k === 'review' ? '✓' : String(i + 1)),
    el('span', { class: 'sect' }, secTitle(k)),
    k === 'review' && state === 'open' && S.rvHint ? el('span', { class: 'sechint' }, S.rvHint) : null,   // "★ Recommended · tap any value to change"
    state === 'open' ? null : el('span', { class: 'secs' + (guess ? ' guess' : '') },
      state === 'locked' ? lock : (guess ? 'Recommended: ' : '') + (secSummary(k) || 'Not chosen yet')),
    state === 'done' ? el('span', { class: 'secgo' }, 'Change') : null);
}

// "Looks right, continue": the brand accepts what we recommended in this step, so the quote firms up
const CONFIRM_KEYS = { P: ['design'], L3: ['ply', 'flute', 'strength', 'board_colour'], L4: ['print_look', 'print_colours', 'print_sides', 'finish'] };
async function confirmAndGo(k, next) {
  const f = S.brief.fields, eff = S.brief.effective, set = {};
  for (const key of CONFIRM_KEYS[k] || []) {
    if (eff[key] != null && (!f[key] || ['suggested', 'preset'].includes(f[key].source))) set[key] = eff[key];
  }
  const ms = T.msOnStep(), changed = changedOn(k);       // before the accept turns our picks into the brand's
  if (Object.keys(set).length) { S.source = 'recommended_accepted'; try { await ctx.set(set, 'Looks right'); } catch { return; } }
  stepDone(k, 'looks_right', Object.keys(set), ms, changed);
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
  if (k === 'L1') return eff.family ? btn('Next: designs', () => { stepDone('L1', 'next'); go('L2', null, { via: 'next_button' }); }) : null;
  if (k === 'L2') return eff.design ? btn('Continue', () => confirmDesignAndGo()) : null;
  const after = LEVELS[LEVELS.findIndex(l => l[0] === k) + 1]?.[0];          // the next step in this path
  if (k === 'L3') return btn(after === 'review' ? 'Looks right, review' : 'Looks right, continue', () => confirmAndGo('L3', after), unlocked(after));
  if (k === 'P') return eff.design ? btn('Looks right, continue', () => confirmAndGo('P', 'L4')) : null;
  if (k === 'L4') return btn(after === 'review' ? 'Looks right, review' : 'Looks right, continue', () => confirmAndGo('L4', after), unlocked(after));
  return null;
}

async function sectionBody(k) {
  if (!unlocked(k)) return null;
  if (k === 'L1') { const fam = await call(`/api/briefs/${S.brief.id}/families`); S.fam = fam; return familiesView(fam); }
  if (k === 'L2') {
    const des = await call(`/api/briefs/${S.brief.id}/designs`, { method: 'POST', body: { family: S.brief.effective.family } });
    S.des = des; return designsView(des);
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
  const keep = host.scrollTop;
  const firstPaint = !host.querySelector('.sec');
  if (firstPaint) host.replaceChildren(skeleton(4));
  try {
    const isOpen = (k, i) => i <= S.reached && unlocked(k);
    const bodies = await Promise.all(LEVELS.map(([k], i) => isOpen(k, i)
      ? sectionBody(k).catch(e => el('div', { class: 'error-box' }, e.message)) : null));
    if (seq !== levelSeq) return;
    const secs = LEVELS.map(([k], i) => {
      if (isOpen(k, i)) return el('section', { class: 'sec open', id: 'sec-' + k, 'data-step': k },
        secHead(k, i, 'open'), el('div', { class: 'secbody' }, ...[].concat(bodies[i]).filter(Boolean), secFoot(k)));
      const st = unlocked(k) ? 'later' : 'locked';   // not reached yet: a folded row; tap to open
      return el('section', { class: `sec ${st}`, id: 'sec-' + k, 'data-step': k,
        onclick: st === 'locked' ? null : () => go(k, null, { via: 'section' }), role: st === 'locked' ? null : 'button', tabindex: st === 'locked' ? null : 0,
        onkeydown: e => { if (st !== 'locked' && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); go(k, null, { via: 'section' }); } } },
        secHead(k, i, st));
    });
    host.replaceChildren(...secs);                 // built off-screen, swapped in one go: no jump
    host.scrollTop = keep;
    applyMarkers();
    drawBackPill();
    watchSections();
    if (S.pendingScroll) { const p = S.pendingScroll; S.pendingScroll = null; requestAnimationFrame(() => scrollToSection(p.level, p.focus)); }
    else if (firstPaint && S.level !== 'L1') requestAnimationFrame(() => scrollToSection(S.level, S.focus));
  } catch (e) {
    host.replaceChildren(el('div', { class: 'error-box' }, e.message));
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
  const a = prev.estimate?.landed_min, b = next.estimate?.landed_min;
  if (a != null && b != null && Math.abs(b - a) >= 0.01) { S.pdelta = { d: b - a, at: Date.now() }; setTimeout(() => renderEstimate(), 2700); }
  if (!fromChat) return;
  for (const k of TRACKED) {
    const was = prev.effective?.[k], now = next.effective?.[k];
    if (JSON.stringify(was) === JSON.stringify(now)) continue;
    S.changes[k] = { from: prev.fields?.[k]?.text || (was == null ? '—' : String(was)), to: next.fields?.[k]?.text, at: Date.now(), seen: false, why };
  }
}
function applyMarkers() {
  for (const [f, c] of Object.entries(S.changes)) {
    if (c.seen && Date.now() - c.seenAt > 6000) { delete S.changes[f]; continue; }
    const lv = levelOf(f);
    const sec = document.getElementById('sec-' + lv);
    if (!sec) continue;
    const t = sec.querySelector(`[data-key="${FIELD_KEY[f] || f}"]`) || sec.querySelector('.sechead');
    if (!t || t.classList.contains('chg')) continue;
    t.classList.add('chg');
    const was = c.from && c.from !== '—' && c.from !== c.to ? el('s', {}, c.from.replace(/ \(FEFCO .*\)/, '')) : null;
    if (was || c.why) t.prepend(el('span', { class: 'chgtag' }, was, c.why ? el('em', { class: 'chgwhy' }, (was ? ' · ' : '') + c.why) : null));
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
    if (Date.now() - (S.lockActive || 0) < 900) return;
    const vis = [...document.querySelectorAll('#level > .sec.open')].filter(sec => {
      const r = sec.getBoundingClientRect(), hr = $('level').getBoundingClientRect();
      return r.top < hr.top + hr.height * 0.45 && r.bottom > hr.top + 60;
    });
    const k = vis.length ? vis[vis.length - 1].dataset.step : null;
    if (k && k !== S.level) { S.level = k; seenAfterDwell(k); renderStepper(); renderEstimate(); askLevel(k); history.replaceState({ level: k }, '', `#${k}`); }
    if (S.backTo && k !== S.backTo && leftBackTo()) { S.backTo = null; drawBackPill(); }
  }, { root: $('level'), threshold: [0, 0.25, 0.5, 0.75, 1] });
  document.querySelectorAll('#level > .sec').forEach(x => spy.observe(x));
}
function askLevel(k) { loadMod('ask').then(m => m?.setAskLevel?.(k)); }

function renderLevelStripOnly() { applyMarkers(); }

const skeleton = n => el('div', { class: 'skel' }, Array.from({ length: n }, () => el('div', { class: 'skc' })));

async function renderAsk() {
  const host = $('askdock');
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

// ---------------------------------------------------------------- L1: box families
function familiesView(fam) {
  const tiles = fam.families.map(f => {
    const t = el('button', { type: 'button', class: 'famtile' + (f.current ? ' on' : ''), onclick: () => chooseFamily(f) },
      el('div', { class: 'art' }, drawBox(f.art, f.art_dims || f.dims, { title: f.label })),
      el('b', {}, f.label), el('span', { class: 'for' }, f.for),
      el('span', { class: 'prange' }, el('b', { class: 'num' }, f.price_high > f.price_low * 1.02
        ? `${inr(Math.floor(f.price_low), 0)} – ${inr(Math.ceil(f.price_high), 0)}` : inr(f.from_price, 2)), ' a box'));
    hover(t, () => typicalFill(f, { design: f.start }));
    return t;
  });
  const out = [
    el('div', { class: 'lhead' }, el('h2', {}, 'What kind of box?'),
      el('p', { class: 'muted' }, el('button', { type: 'button', class: 'typeit', onclick: () => ctx.focusAsk(null, true) }, 'Not sure? Type what you pack ↓'))),
    el('div', { class: 'famgrid', 'data-key': 'family' }, tiles),
  ];
  return out;
}

function typicalFill(f, extra) {
  const eff = S.brief.effective, out = { ...extra };
  if (!eff.inner_dims && !eff.product_dims) out.inner_dims = f.dims;
  if (!eff.quantity) out.quantity = 1000;
  if (!eff.print_look && !eff.print_method) out.print_look = S.cat.typical?.[eff.usage]?.print_look || 'logo';   // gift, retail: full colour
  return out;
}

async function chooseFamily(f) {
  const assume = typicalFill(f, { design: f.start });
  const ms = T.msOnStep();
  await ctx.set({ family: f.key }, f.label, { assume });
  S.des = null;
  stepDone('L1', 'tile', [], ms);
  go('L2', null, { via: 'tile' });
}

async function choosePreset(p) {
  await ctx.set({}, p.label, { preset: p.key });
  S.des = null;
  if (S.brief.effective.family) go('L2');
  else toast('Pick the box type that suits you');
}

// ---------------------------------------------------------------- L2: designs, filtered
const USE_ICON = {
  courier: 'M3 7h11v9H3zM14 10h4l3 3v3h-7zM6.5 18.5a1.5 1.5 0 1 0 0-.01M17.5 18.5a1.5 1.5 0 1 0 0-.01',
  retail: 'M3 20h18M5 20V9h14v11M3 9l2-5h14l2 5M9 20v-6h6v6',
  gift: 'M4 11h16v9H4zM3 7h18v4H3zM12 7v13M12 7c-2-4-6-3-5 0M12 7c2-4 6-3 5 0',
  bulk: 'M3 13h8v7H3zM13 13h8v7h-8zM8 5h8v7H8z',
};
const SHAPE_ICON = {
  flat: 'M3 14l9-4 9 4-9 4zM3 14v2l9 4 9-4v-2',
  cube: 'M12 3l8 4v10l-8 4-8-4V7zM4 7l8 4 8-4M12 11v10',
  tall: 'M10 2h4v3l2 3v13H8V8l2-3z',
  round: 'M5 9h14v10a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2zM6 5h12v4H6z',
  set: 'M2 12h6v8H2zM9 8h6v12H9zM16 14h6v6h-6z',
};
const icon = (d, size = 22) => svg('svg', { viewBox: '0 0 24 24', width: size, height: size, fill: 'none', stroke: 'currentColor',
  'stroke-width': 1.6, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true' }, svg('path', { d }));

function filterRow(label, key, opts, kind = 'chip') {
  const f = S.brief.fields[key], cur = S.brief.effective[key];
  const assumed = f && f.source !== 'user';
  const ours = f && ['suggested', 'preset'].includes(f.source);     // our guess from the product: "typical for candles"
  return el('div', { class: 'frow', 'data-key': key },
    el('span', { class: 'flabel' }, label, ours && cur && f.reason ? el('em', { class: 'assumed' }, f.reason) : null),
    el('div', { class: 'fopts scrollrow' }, opts.map(([v, text, ic]) => el('button', {
      type: 'button', class: (kind === 'tile' ? 'ftile' : 'chip') + (cur === v ? ' on' : '') + (cur === v && assumed ? ' dash' : ''),
      'aria-pressed': cur === v, onclick: () => setFilter(key, v, text),
    }, ic ? icon(ic, kind === 'tile' ? 26 : 18) : null, el('span', {}, text)))));
}

async function setFilter(key, v, text) {
  const cur = S.brief.fields[key];
  if (cur && cur.value === v && cur.source === 'user') return;
  S.source = 'filter';
  await ctx.set({ [key]: v }, text);
}

function sizeRow(des) {
  const eff = S.brief.effective, fp = S.brief.fields.product_dims, fi = S.brief.fields.inner_dims;
  const curP = eff.product_dims ? JSON.stringify(eff.product_dims) : null, curI = fi ? JSON.stringify(fi.value) : null;
  const own = (fp && fp.source === 'user') || (fi && fi.source === 'user');
  const chips = [...(des.size_presets || []), ...(des.size_presets?.length ? [] : des.box_sizes || [])].map(p => {
    const on = p.key === 'product_dims' ? curP === JSON.stringify(p.value) : curI === JSON.stringify(p.value);
    return el('button', { type: 'button', class: 'chip' + (on ? ' on' : '') + (on && !own ? ' dash' : ''),
      onclick: () => ctx.set({ [p.key]: p.value }, p.label) },
      el('span', {}, p.label), el('span', { class: 'to' }, ' ' + p.value.map(x => x / 10).join('×') + ' cm'));
  });
  const inputs = ['L', 'W', 'H'].map((l, i) => el('input', { type: 'number', min: 0.5, step: 'any', placeholder: l, 'aria-label': ['Length', 'Width', 'Height'][i] + ' in cm',
    value: (eff.product_dims || eff.inner_dims) ? ((eff.product_dims || eff.inner_dims)[i] / 10) : '' }));
  let mode = eff.product_dims ? 'product_dims' : 'inner_dims';
  const seg = el('div', { class: 'seg sm' }, [['product_dims', 'Product'], ['inner_dims', 'Box inside']].map(([k, t]) =>
    el('button', { type: 'button', class: mode === k ? 'on' : '', onclick: e => { mode = k; seg.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === e.currentTarget)); } }, t)));
  const save = () => {
    const v = inputs.map(i => Number(i.value) * 10);
    if (v.some(x => !(x > 0))) { toast('Enter length, width and height'); return; }
    ctx.set({ [mode]: v }, 'Size');
  };
  inputs.forEach(i => i.addEventListener('keydown', e => { if (e.key === 'Enter') save(); }));
  const form = el('div', { class: 'sizeform' + (S.sizeForm ? '' : ' hidden') }, seg, el('div', { class: 'row3' }, inputs, el('span', { class: 'muted small' }, 'cm')),
    el('button', { type: 'button', class: 'btn sm', onclick: save }, 'Use size'),
    el('p', { class: 'muted small' }, 'Product size: we add room around it for its fragility. Box inside: used as given.'));
  const now = des.inner_dims ? `Box inside ${des.inner_dims.map(x => +(x / 10).toFixed(1)).join(' × ')} cm` : '';
  return el('div', { class: 'frow' },
    el('span', { class: 'flabel' }, 'Product size', !own ? el('em', { class: 'assumed', title: 'A typical size until you give yours' }, 'typical') : null),
    el('div', { class: 'fopts scrollrow' }, chips, el('button', { type: 'button', class: 'chip' + (S.sizeForm ? ' on' : ''),
      onclick: () => { S.sizeForm = !S.sizeForm; form.classList.toggle('hidden'); } }, 'Enter size…')),
    form, now ? el('span', { class: 'fnote muted small' }, now) : null);
}

function designsView(des) {
  const b = S.brief, eff = b.effective;
  const size = des.inner_dims ? des.inner_dims.map(x => +(x / 10).toFixed(1)).join(' × ') + ' cm inside' : 'a typical size';
  const summary = [eff.usage && S.cat.enums.usage[eff.usage], eff.shape && S.cat.enums.shape?.[eff.shape],
    des.inner_dims && des.inner_dims.map(x => +(x / 10).toFixed(1)).join('×') + ' cm',
    eff.weight_band && S.cat.enums.weight_band[eff.weight_band]].filter(Boolean).join(' · ');
  const mobile = matchMedia('(max-width: 860px)').matches;
  const filters = el('details', { class: 'filters', open: S.filtersOpen ?? (!mobile && !b.fields.product_name), ontoggle: e => { S.filtersOpen = e.currentTarget.open; } },
    el('summary', {}, el('b', {}, 'Your product'), el('span', { class: 'muted' }, [b.fields.product_name?.value, summary].filter(Boolean).join(' · ') || 'Ranks the designs below'), el('span', { class: 'fedit' }, 'Edit')),
    filterRow('Used for', 'usage', [['courier', 'Courier', USE_ICON.courier], ['retail', 'Shelf', USE_ICON.retail], ['gift', 'Gift', USE_ICON.gift], ['bulk', 'Bulk', USE_ICON.bulk]]),
    filterRow('Product shape', 'shape', Object.entries(S.cat.enums.shape || {}).map(([k, t]) => [k, t, SHAPE_ICON[k]]), 'tile'),
    filterRow('Packed weight', 'weight_band', Object.entries(S.cat.enums.weight_band)),
    filterRow('Fragile?', 'fragility', [['low', 'Not fragile'], ['medium', 'Somewhat'], ['high', 'Very (glass)']]));
  const card = c => {
    const ad = c.art_dims;                       // the design's own proportions; the 3D preview shows your real size
    const mine = c.current && b.fields.design?.source === 'user';
    const n = el('button', { type: 'button', class: 'dcard' + (c.current ? ' on' : '') + (c.why_not ? ' less' : ''), onclick: () => chooseDesign(c.code),
      'aria-label': `Choose ${c.name}, ${inr(c.price, 2)} a box` },
      el('div', { class: 'art' }, drawBox(c.art, ad, { title: c.name })),
      c.badge ? el('em', { class: 'badge-cheap' }, c.badge) : null,
      mine ? el('em', { class: 'tag' }, 'Your pick') : null,
      el('b', {}, c.name),
      c.recommended && !mine ? ctx.recTag(c.reason) : null,
      c.why_not ? el('span', { class: 'why' }, c.why_not) : null,
      c.price_high > c.price_low * 1.02
        ? el('span', { class: 'price' }, el('b', { class: 'num' }, `${inr(Math.floor(c.price_low), 0)} – ${inr(Math.ceil(c.price_high), 0)}`), ' a box')
        : el('span', { class: 'price' }, el('b', { class: 'num' }, inr(c.price, 2)), ' a box'));
    hover(n, () => ({ design: c.code }));
    return el('div', { class: 'dwrap' }, n, el('button', { type: 'button', class: 'dinfo', 'aria-label': `Details of ${c.name}`,
      onclick: e => { e.stopPropagation(); openDesign(c, des); } }, 'Details'));
  };
  const out = [
    filters,
    el('div', { class: 'dgrid', 'data-key': 'design' }, des.fits.map(card)),
  ];
  if (!des.fits.length) out.push(el('div', { class: 'empty' }, 'None fits every filter. Closest below.'));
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

async function confirmDesignAndGo() {
  const f = S.brief.fields.design, ms = T.msOnStep();
  const accept = f && f.source !== 'user';
  if (accept) { S.source = 'recommended_accepted'; await ctx.set({ design: f.value }, 'Design'); }
  stepDone('L2', 'continue', accept ? ['design'] : [], ms);
  go('L3', null, { via: 'next_button' });
}

async function chooseDesign(code, deep = false) {
  try {
    const ms = T.msOnStep();
    await ctx.set({ design: code }, code, { assume: typicalFill({ dims: [250, 180, 80] }, {}) });
    S.des = null;
    if (!deep) stepDone('L2', 'tile', [], ms);
    go(deep ? 'L2' : 'L3', null, { via: deep ? 'deeplink' : 'tile' });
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
    el('div', { class: 'dbuy' }, el('div', {}, el('b', { class: 'num big' }, inr(c.price, 2)), el('span', { class: 'muted small' }, ` a box, all-in · ${num(des.qty)} boxes`)),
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
  return eff.board_colour === 'white' ? 'white' : 'kraft';
}

function renderStudio() {
  const b = S.brief;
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
  renderDieline($('dieline'), b.geometry);
  $('dlStats').replaceChildren(dielineStats(b.geometry));
  const g = b.geometry;
  $('dlNote').textContent = !g ? ''
    : g.exact ? 'Dieline at your size. Factory confirms the die.'
      : 'Closest standard dieline. Factory draws the exact die.';
}

function renderPreview(b) {
  const eff = b.effective, g = b.geometry;
  // the chosen design, drawn at the real outside size: board colour or print colour, logo on the lid, board edge by caliper
  const d = eff.design && S.designs?.[eff.design];
  const useArt = !!(d && g);
  $('preview3d').classList.toggle('hidden', useArt);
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
    $('artToggle').querySelectorAll('button').forEach(x => x.classList.toggle('on', (x.dataset.v === 'open') === open));
  }
  viewer.set({ style: eff.style || 'mailer', dims: g ? g.outer_mm : [300, 220, 90], labelDims: g ? g.inner_mm : null, colour: boxColour(b),
    logo: b.assets.logo || null, look: eff.print_look || 'none', finish: eff.finish || 'none', features: eff.features || [], ghost: !g,
    flute: eff.flute, caliper: g ? g.caliper_mm : null });
  const cap = $('stageCap');
  cap.replaceChildren();
  if (g) {
    const name = eff.design ? (S.designs?.[eff.design]?.name || eff.design) : S.cat.enums.style[eff.style];
    const cm = d => d.map(x => +(x / 10).toFixed(1)).join(' × ') + ' cm';     // cm, as the brand types it
    cap.append(...[el('span', {}, el('b', {}, name)),
      el('span', {}, 'Inside ', el('b', { class: 'num' }, cm(g.inner_mm))),
      el('span', {}, 'Outside ', el('b', { class: 'num' }, cm(g.outer_mm))),
      eff.ply ? el('span', {}, el('b', {}, `${eff.ply}-ply ${eff.flute || ''}`)) : null,
      b.live ? el('span', { class: 'livetag' }, previewTag) : null].filter(Boolean));
  }
  $('swatches').replaceChildren(b.assets.logo
    ? el('span', { class: 'logochip' }, el('img', { src: b.assets.logo, alt: 'Your logo' }),
      el('button', { type: 'button', class: 'btn ghost sm', onclick: () => api.briefPatch(b.id, { logo: null, brand_colour: null }).then(r => { S.brief = r; render(); }) }, 'Remove'))
    : el('button', { type: 'button', class: 'btn line sm', onclick: () => $('logoFile').click() }, '+ Add your logo'));
}

const SPEC_GROUPS = [
  ['Product', ['product_name', 'category', 'shape', 'items_per_box', 'product_dims', 'weight_band', 'fragility', 'usage']],
  ['Box', ['family', 'design', 'style', 'inner_dims', 'ply', 'flute', 'strength', 'stacking', 'board_colour', 'features']],
  ['Look', ['print_look', 'print_method', 'print_colours', 'print_sides', 'finish']],
  ['Order', ['quantity', 'quantity_breaks', 'design_status', 'city', 'pincode', 'needed_in_days', 'artwork', 'sample']],
];
const LEVEL_OF = { family: 'L1', design: 'L2', shape: 'L2', usage: 'L2', weight_band: 'L2', fragility: 'L2', product_dims: 'L2', inner_dims: 'L2',
                   ply: 'L3', flute: 'L3', strength: 'L3', board_colour: 'L3', stacking: 'L3' };
function renderSpec(b) {
  const host = $('spec');
  host.replaceChildren();
  for (const [title, keys] of SPEC_GROUPS) {
    const g = el('div', { class: 'specgroup' }, el('h3', {}, title));
    for (const k of keys) {
      const f = b.fields[k];
      if (!f || specSkip(k, b)) continue;
      const ours = ['suggested', 'preset'].includes(f.source);      // only our picks get a badge; no badge = yours
      const lv = LEVEL_OF[k] || 'L4';
      g.append(el('div', { class: 'specrow' }, el('span', { class: 'k' }, S.cat.fields[k] || k),
        el('span', { class: 'v' }, f.text, ours && f.reason ? el('span', { class: 'why' }, f.reason) : null),
        el('span', { class: 'acts' }, ours ? el('span', { class: 'badge suggested' }, f.tag === 'typical' ? 'Typical' : 'Recommended') : null,
          k === 'style' ? null : el('button', { type: 'button', class: 'btn ghost sm', onclick: () => { document.body.classList.remove('show-studio'); go(unlocked(lv) ? lv : 'L1', k); } }, 'Change'))));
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
  if (k === 'design_status') return eff.design_status === 'new';
  return false;
}

function renderQuotes(b) {
  const host = $('quotes');
  host.replaceChildren();
  const list = b.quotes.length ? b.quotes : (b.estimate.quotes || []);
  if (!list.length) {
    host.append(el('div', { class: 'empty' }, b.missing.length ? 'Pick a design to see the price.' : `${b.maker?.name || 'This factory'} can't make this exact box. Change the design or board.`));
    return;
  }
  if (!b.quotes.length) host.append(el('p', { class: 'muted small' }, 'From the factory\'s own rates. Send to confirm.'));
  for (const q of list) {
    host.append(el('div', { class: 'quote' },
      el('div', { class: 'qh' },
        el('div', {}, el('div', { class: 'qn' }, q.maker.name), el('div', { class: 'qmeta' }, q.maker.city || ''), statusPill(q.status)),
        q.status === 'declined' ? el('div', { class: 'qp muted' }, 'Not available')
          : el('div', { class: 'qp' }, el('b', {}, inr(q.landed_per_box, 2)), el('div', { class: 'qmeta' }, ' a box, all-in'),
            el('div', { class: 'qmeta' }, `at ${num(q.qty)} · ${q.lead_days} days`))),
      q.note ? el('div', { class: 'note' }, el('b', {}, 'Factory note: '), q.note) : null,
      q.status === 'declined' ? null : el('details', {}, el('summary', {}, 'See the full breakdown'), quoteBreakdown(q))));
  }
}

// "▲ ₹2.86" beside the price for a moment after any change: the price itself tells what the change did
function deltaChip() {
  const p = S.pdelta;
  if (!p || Date.now() - p.at > 2500) return null;
  return el('span', { class: 'pdelta ' + (p.d > 0 ? 'up' : 'down') }, `${p.d > 0 ? '▲' : '▼'} ${inr(Math.abs(p.d), 2)}`);
}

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

function renderEstimate(b = S.brief) {
  const e = b.estimate, host = $('estimate'), mbar = $('mbar');
  host.replaceChildren(); mbar.replaceChildren();
  const studioBtn = el('button', { type: 'button', class: 'btn line sm', onclick: () => { document.body.classList.add('show-studio'); T.track('view', { tab: S.tab, phone_sheet: true }); } }, '3D');
  if (!b.live) priceShown(b);
  if (!e.ready) {
    host.append(el('div', {}, el('div', { class: 'need' }, 'Pick a box type to see the price')));
    mbar.append(el('span', { class: 'muted small' }, 'Pick a box type to see the price'), studioBtn);
    return;
  }
  if (!e.can_make) {
    host.append(el('div', {}, el('div', { class: 'need' }, `${b.maker?.name || 'This factory'} can't make this exact box`),
      el('div', { class: 'sub' }, (e.reasons || []).join(' · '))));
    mbar.append(el('span', { class: 'small' }, 'Can\'t make this exact box'), studioBtn);
    return;
  }
  const has = b.quotes.length > 0 && !b.changed_since_submit;
  // a range on L1–L2 while the key values are open; from L3 on, one price (our recommendations fill the gaps)
  const rg = !b.live && e.range && !e.range.final && ['L1', 'L2'].includes(S.level) ? e.range : null;
  const estimated = !rg && e.range && !e.range.final;
  const money = rg ? `${inr(Math.floor(rg.low), 0)} – ${inr(Math.ceil(rg.high), 0)}` : inr(e.landed_min, 2);
  const GO = { design: ['L2'], size: ['L3', 'size'], quantity: ['L3', 'quantity'], print: ['L4', 'look'], board: ['L3', 'ply'] };
  const goTo = (lv, fo) => { document.body.classList.remove('show-studio'); if (unlocked(lv)) go(lv, fo); };
  const picks = e.picks || [];
  const pend = rg ? el('div', { class: 'pending' },
    el('span', { class: 'meter', title: `${rg.confirmed} of ${rg.parts} confirmed` },
      Array.from({ length: rg.parts }, (_, i) => el('i', { class: i < rg.confirmed ? 'on' : '' }))),
    el('span', {}, 'Narrows as you confirm '), ...rg.pending.flatMap((p, i) => [i ? ', ' : '',
      el('button', { type: 'button', class: 'linkbtn', onclick: () => goTo(...GO[p]) }, p)]))
    : b.live ? el('div', { class: 'pending done' }, 'Preview')
      // what the price rests on, each one tap from its control (backend/reasons.py pick_text, largest price swing first)
      : estimated ? (picks.length ? el('div', { class: 'pending done est' }, 'Our picks: ', ...picks.flatMap((p, i) => [i ? ' · ' : '',
          el('button', { type: 'button', class: 'linkbtn', onclick: () => goTo(...(p.go || GO[p.part] || [S.level])) }, p.text)])) : null)
        : el('div', { class: 'pending done' }, '✓ Final price for this spec');
  const onReview = S.level === 'review';           // Review has the one Send: the sidebar keeps only the price
  host.append(el('div', { class: 'estbody' },
    el('div', { class: 'sub' }, `${num(e.qty)} boxes, all-in`),
    el('div', { class: 'price' + (rg ? ' range' : '') }, money, el('span', { class: 'sub' }, ' a box'), deltaChip()),
    onReview ? null : pend,
    onReview ? null : el('div', { class: 'sub' }, rg ? `Now ${inr(e.landed_min, 2)} with our picks · GST 5% extra`
      : `Incl. ${inr(e.one_time_min, 0)} die & plates · ${e.lead_min} days · GST 5% extra`)),
    ...(onReview ? [] : [has ? el('button', { class: 'btn line lg', onclick: () => { S.tab = 'quotes'; renderStudio(); } }, 'View quote')
      : el('button', { class: 'btn lg', disabled: !unlocked('review'), onclick: () => { document.body.classList.remove('show-studio'); go('review', null, { via: 'review_button' }); } }, 'Review and send')]));
  if (onReview) {                                  // phone: "₹x a box [Send →]"; the price opens the breakdown
    const st = S.send || {};
    mbar.append(el('button', { type: 'button', class: 'mprice mtap', 'aria-label': 'Price breakdown', onclick: () => st.breakdown?.() },
      el('b', { class: 'num' }, money), el('span', { class: 'small muted' }, ' a box'), deltaChip()),
      studioBtn,
      el('button', { type: 'button', class: 'btn sm msend', disabled: st.disabled || !st.send ? true : null, onclick: () => st.send?.() },
        st.busy ? 'Sending…' : st.sent ? 'Sent ✓' : st.update ? 'Send update →' : 'Send →'));
    return;
  }
  const order = LEVELS.map(l => l[0]), nxt = order[order.indexOf(S.level) + 1];
  mbar.append(el('div', { class: 'mprice' }, el('b', { class: 'num' }, money), el('span', { class: 'small muted' }, rg ? ' a box · narrowing' : ` a box · ${num(e.qty)}`)),
    studioBtn, nxt && unlocked(nxt) ? el('button', { type: 'button', class: 'btn sm', onclick: () => go(nxt, null, { via: 'phone_next' }) }, 'Next →') : null);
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

init();

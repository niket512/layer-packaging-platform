// Factory workspace: Factory & capability (slow-changing) and Quotation (fast-changing rates), both autosaved
// in this browser and published to Snaplogo; box designs and dies the factory holds; quote a job;
// the quote-request inbox and review.
import '../shared/admin.js';               // admin key on every API call (ADMIN_KEY)
import { api } from '../shared/api.js';
import { el, inr, num, dims, store, debounce, ago, readImage, DRAW } from '../shared/util.js';
DRAW.unit = 'mm';                            // factories read sizes in mm; Quote a job follows its own mm / in toggle
import { createBoxViewer } from '../shared/box3d.js';
import { renderDieline, dielineStats, renderSheet, rigidParts } from '../shared/dieline.js';
import { quoteBreakdown, statusPill, routingTable } from '../shared/quote-view.js';
import { drawBox, boxArtViewer } from '../shared/boxart.js';

const S = { cat: null, makers: [], id: null, server: null, draft: null, view: 'factory', inbox: [], jump: null,
  filter: 'todo', open: null, test: null, testResult: null, edits: null,
  tab: null, samples: {}, commonFocus: false, essSkip: new Set(), errPaths: [], focusErr: false, steps: null, flowCache: null,
  anchor: null, scrollTo: null, liveNode: null, testType: null, tests: {}, testOpts: null, testOptsSig: null, testCal: null,
  makerApi: null, serverDesigns: null };     // tab: Quotation tab (box type); samples: live sample per tab     // makerApi: true once the designs / files / dies endpoints answer, false on 404
const VIEWS = ['factory', 'quote', 'monthly', 'test', 'designs', 'inbox'];
const OLD_STEPS = ['profile', 'capability', 'board', 'operations', 'making', 'finishing', 'commercial'];   // #view=ratecard&step=N
const $ = id => document.getElementById(id);
const clone = o => JSON.parse(JSON.stringify(o ?? null));
const get = (o, p) => p.split('.').reduce((a, k) => (a == null ? a : a[k]), o);
const setp = (o, p, v) => { const ks = p.split('.'); const last = ks.pop(); ks.reduce((a, k) => (a[k] ??= {}), o)[last] = v; };
const draftKey = () => `snaplogo.maker.draft.${S.id}`;
const FIXED_GRADES = ['standard', 'medium', 'heavy', 'extra_heavy'];

// ---------------------------------------------------------------- ⓘ field info
// The text is research/maker-ui-audit/field_info_v3.json, copied to web/maker/field_info.json (README:
// "Field info"). Keys are rate-card paths; grade, carton board and other-charge cells use wildcard keys.
let INFO = {}, infoOpen = null, infoSeq = 0;
async function loadInfo() {
  try {
    const r = await fetch('/maker/field_info.json');
    if (r.ok) INFO = Object.fromEntries((await r.json()).map(e => [e.key, e]));
  } catch { /* no ⓘ buttons, the form still works */ }
}
function infoKey(path) {
  if (INFO[path]) return path;
  let m;
  if ((m = path.match(/^materials\.grades\.[^.]+\.(top|medium|inner|middle|middle2)_(gsm|bf)$/))) return `materials.grades.*.${m[1]}_gsm/${m[1]}_bf`;
  if ((m = path.match(/^materials\.grades\.[^.]+\.(top_paper|offered|check)$/))) return `materials.grades.*.${m[1]}`;
  if ((m = path.match(/^carton\.boards\.[^.]+\.(gsm|per_kg|offered)$/))) return `carton.boards.*.${m[1]}`;
  if ((m = path.match(/^other_charges\.\d+\.(name|basis|inr)$/))) return `other_charges[].${m[1]}`;
  if ((m = path.match(/^commercial\.margin_by_qty\.\d+\.(min_qty|margin_pct)$/))) return `commercial.margin_by_qty[].${m[1]}`;
  if ((m = path.match(/^making\.corrugation_by_qty\.\d+\.(min_qty|per_kg)$/))) return `making.corrugation_by_qty[].${m[1]}`;
  if ((m = path.match(/^carton\.boards\.[^.]+\.gsm_prices/))) return 'carton.boards.*.gsm_prices';
  if ((m = path.match(/^materials\.papers_stocked\.prices/))) return 'materials.papers_stocked.prices';
  // rigid tables: thickness keys hold a dot ("2.0"), so the key is everything between the table and the cell
  if ((m = path.match(/^rigid\.greyboard\..+\.(gsm|per_kg)$/))) return `rigid.greyboard.*.${m[1]}`;
  if ((m = path.match(/^rigid\.wraps\.[^.]+\.(gsm|unit|rate|sheet_in|hand_factor)$/))) return `rigid.wraps.*.${m[1]}`;
  if ((m = path.match(/^rigid\.kappa\..+\.(gsm|per_kg)$/))) return `rigid.kappa.*.${m[1]}`;
  if ((m = path.match(/^rigid\.hand\.minutes\.[^.]+$/))) return 'rigid.hand.minutes.*';
  return null;
}
// The ⓘ text floats above the page (a portal on <body>, position: fixed), so opening it never moves the form.
// Hover (after 120 ms) or keyboard focus shows it; a tap or click pins it until a second tap, a tap outside or Escape.
const HOVER = window.matchMedia ? window.matchMedia('(hover: hover) and (pointer: fine)') : { matches: false };
let tipShow = null, tipHide = null;
function closeInfo(refocus) {
  clearTimeout(tipShow); clearTimeout(tipHide);
  if (!infoOpen) return;
  const { btn, pop } = infoOpen;
  infoOpen = null;
  pop.remove();
  btn.setAttribute('aria-expanded', 'false');
  btn.removeAttribute('aria-describedby');
  if (refocus && btn.isConnected) btn.focus();
}
function placeInfo() {
  if (!infoOpen) return;
  const { btn, pop } = infoOpen;
  if (!btn.isConnected) { closeInfo(); return; }
  const M = 8, r = btn.getBoundingClientRect(), vw = document.documentElement.clientWidth, vh = window.innerHeight;
  pop.style.maxWidth = `${vw < 480 ? vw - 32 : 320}px`;          // phone: the screen width less 16 px a side
  if (vw < 480) pop.style.width = pop.style.maxWidth;
  const w = pop.offsetWidth, h = pop.offsetHeight;
  const below = r.bottom + M + h <= vh - M || r.top - M - h < M;       // below unless only above fits
  const side = vw < 480 ? 16 : M;
  const left = Math.max(side, Math.min(vw - side - w, r.left + r.width / 2 - w / 2));
  pop.style.left = `${left}px`;
  pop.style.top = `${below ? r.bottom + M : r.top - M - h}px`;
  pop.classList.toggle('above', !below);
  pop.style.setProperty('--ax', `${Math.max(12, Math.min(w - 12, r.left + r.width / 2 - left))}px`);
}
function showInfo(btn, pinned) {
  clearTimeout(tipShow); clearTimeout(tipHide);
  if (infoOpen?.btn === btn) { infoOpen.pinned ||= pinned; return; }
  closeInfo();
  const { entries, id, label } = btn._info;
  // one plain paragraph per field: what it means
  const pop = el('div', { class: 'info-pop', id, role: 'tooltip', 'aria-label': `About ${label}` }, entries.map(en => [
    entries.length > 1 ? el('p', { class: 'ih' }, en.label) : null,
    el('p', { class: 'iw' }, en.text)]));
  pop.addEventListener('click', e => e.stopPropagation());
  pop.addEventListener('pointerenter', () => clearTimeout(tipHide));
  pop.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') hideInfoSoon(); });
  document.body.append(pop);
  btn.setAttribute('aria-expanded', 'true');
  btn.setAttribute('aria-describedby', id);
  infoOpen = { btn, pop, pinned };
  placeInfo();
}
function hideInfoSoon() {
  clearTimeout(tipShow); clearTimeout(tipHide);
  tipHide = setTimeout(() => { if (infoOpen && !infoOpen.pinned) closeInfo(); }, 160);
}
window.addEventListener('scroll', placeInfo, { capture: true, passive: true });
window.addEventListener('resize', placeInfo);
// keys: one key or several (one form row, e.g. "Flute and ups")
function infoBtn(keys, label) {
  const entries = [].concat(keys).map(k => INFO[infoKey(k)]).filter(Boolean);
  if (!entries.length) return null;
  const btn = el('button', { type: 'button', class: 'info-btn', 'aria-label': `About ${label}`, 'aria-expanded': 'false',
    'data-info': entries.map(e => e.key).join(' ') }, 'i');
  btn._info = { entries, label, id: `finfo-${++infoSeq}` };
  btn.addEventListener('pointerenter', e => {
    if (e.pointerType !== 'mouse') return;
    clearTimeout(tipHide);
    if (infoOpen?.btn !== btn) tipShow = setTimeout(() => showInfo(btn, false), 120);
  });
  btn.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') hideInfoSoon(); });
  btn.addEventListener('focus', () => { if (btn.matches(':focus-visible')) showInfo(btn, false); });
  btn.addEventListener('blur', () => { if (infoOpen?.btn === btn && !infoOpen.pinned) hideInfoSoon(); });
  btn.addEventListener('click', e => {
    e.preventDefault(); e.stopPropagation();          // a button inside a <label> must not tick its checkbox
    if (infoOpen?.btn === btn && (infoOpen.pinned || !HOVER.matches)) { closeInfo(); return; }
    showInfo(btn, true);
  });
  return btn;
}
// a field label with its ⓘ
// the common name, if we have one, goes in brackets after the official label: "Flexo plate (stereo)"
const lab = (text, keys, alias) => el('div', { class: 'lrow' },
  el('label', {}, text, alias ? el('span', { class: 'trade' }, ` (${alias})`) : null), infoBtn(keys, text));

function toast(msg) {
  const t = el('div', { class: 'toast', role: 'status' }, msg);
  document.body.append(t);
  setTimeout(() => t.remove(), 3000);
}

// the factory endpoints added with designs and dies (backend/maker_api.py)
async function req(method, path, body) {
  const r = await fetch(path, { method, headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined });
  let data = null;
  try { data = await r.json(); } catch { /* empty */ }
  if (!r.ok) { const e = new Error((data && data.error) || `Request failed (${r.status})`); e.status = r.status; throw e; }
  return data;
}

function readFile(file, max = 15) {
  return new Promise((resolve, reject) => {
    if (!/^(application\/pdf|image\/(png|jpe?g|webp))$/.test(file.type)) return reject(new Error('Use a PDF, PNG or JPG file'));
    if (file.size > max * 1024 * 1024) return reject(new Error(`The file is larger than ${max} MB`));
    const fr = new FileReader();
    fr.onerror = () => reject(new Error('Could not read the file'));
    fr.onload = () => resolve({ name: file.name, data_url: fr.result });
    fr.readAsDataURL(file);
  });
}

// a factory's own workspace (/f/<name>, signed in with its password): this factory only, no picker, no "New factory"
const OWN = window.QS_MAKER || null;

// ---------------------------------------------------------------- boot
async function init() {
  try {
    [S.cat, S.makers] = await Promise.all([api.catalog(), api.makers(), loadInfo()]);
  } catch {
    $('view').append(el('div', { class: 'error-box' }, 'Cannot reach the Quote Studio server. Start it with python3 backend/server.py.'));
    return;
  }
  const cur = store('snaplogo.maker.current');
  S.view = 'factory';                                            // the portal always opens on Factory & capability; a #view or #q link still wins
  S.tab = store('snaplogo.maker.tab') || null;
  const hash = readHash();
  if (OWN) {
    document.querySelector('.factory-pick')?.remove();
    $('newMaker')?.remove();
    document.querySelector('.top').append(
      el('button', { type: 'button', class: 'btn ghost sm', onclick: changePassword }, 'Change password'),
      el('button', { type: 'button', class: 'btn ghost sm', onclick: signOut }, 'Sign out'));
    document.querySelector('.top .logo')?.setAttribute('href', location.pathname);
    await loadMaker(OWN.id);
  } else await loadMaker(hash.get('maker') || (S.makers.some(m => m.id === cur) ? cur : S.makers[0]?.id));
  if (hash.get('q')) { S.view = 'inbox'; S.open = hash.get('q'); render(); }
  window.addEventListener('hashchange', async () => {           // a deep link opened while the page is up
    const h = readHash();
    if (!OWN && h.get('maker') && h.get('maker') !== S.id) await loadMaker(h.get('maker'));
    if (h.get('q')) { S.view = 'inbox'; S.open = h.get('q'); }
    render();
  });
  document.querySelectorAll('.side button').forEach(b => b.addEventListener('click', () => go(b.dataset.view)));
  $('makerSel')?.addEventListener('change', e => loadMaker(e.target.value));
  $('newMaker')?.addEventListener('click', newMaker);
  setInterval(() => { if (!document.hidden && S.view === 'inbox' && !S.open) refreshInbox(); }, 10000);
  document.addEventListener('click', e => { if (infoOpen && !infoOpen.pop.contains(e.target)) closeInfo(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && infoOpen) closeInfo(true); });
}

// deep links: #view=factory|quote|designs|test|inbox, &sec=<section id or family>, &tab=corrugated|carton|rigid, #q=QUOTE_ID, &maker=ID;
// old links #view=ratecard&step=N open the matching section of the split views
function readHash() {
  const hash = new URLSearchParams(location.hash.slice(1));
  let hv = hash.get('view');
  if (hv === 'ratecard') {
    const step = Math.max(0, Math.min(OLD_STEPS.length - 1, Number(hash.get('step')) || 0));
    hv = step < 2 ? 'factory' : 'quote';
    S.jump = OLD_STEPS[step];
  }
  if (VIEWS.includes(hv)) { S.view = hv; S.open = null; }
  if (hash.get('sec')) S.jump = hash.get('sec');
  if (hash.get('tab')) S.tab = hash.get('tab');
  return hash;
}

function go(view, jump) {
  S.view = view; S.open = null; S.jump = jump || null;
  try { history.replaceState(null, '', `#view=${view}${jump ? '&sec=' + jump : ''}`); } catch { /* file:// */ }
  render();
  if (!jump) window.scrollTo(0, 0);
}

async function loadMaker(id) {
  if (!id) return;
  S.id = id;
  store('snaplogo.maker.current', id);
  S.server = await api.maker(id);
  const local = store(draftKey());
  S.draft = local && local.data ? local.data : clone(S.server.data);
  for (const p of Object.keys(RIGID_TICK_DEFAULTS)) {   // a draft saved before rigid existed: take the server's ticks
    const cur = get(S.draft, p), srv = get(S.server.data, p);
    if ((!Array.isArray(cur) || !cur.length) && Array.isArray(srv) && srv.length) setp(S.draft, p, srv.slice());
  }
  syncServerOwned();
  S.open = null; S.testResult = null; S.testCal = null; S.testOpts = null; S.tests = store(testKey()) || {}; resetQuote(); S.errPaths = []; S.liveNode = null;
  renderHeader();
  await Promise.all([refreshInbox(false), loadServerDesigns()]);
  render();
}

// Dies and uploaded design files are saved on the server straight away (no publish), so the draft always
// takes them from the server: publishing a draft must never drop them.
function syncServerOwned() {
  const sd = S.server.data || {};
  S.draft.dies = clone(sd.dies || []);
  setp(S.draft, 'capability.design_files', clone(sd.capability?.design_files || []));
}

function applyMaker(r) {
  const data = r?.data || r;
  if (!data || typeof data !== 'object') return;
  S.server.data.dies = clone(data.dies || []);
  setp(S.server.data, 'capability.design_files', clone(data.capability?.design_files || []));
  syncServerOwned();
  if (store(draftKey())) store(draftKey(), { data: S.draft, saved_at: Date.now() });
}

async function loadServerDesigns() {
  try {
    S.serverDesigns = await req('GET', `/api/makers/${S.id}/designs`);
    S.makerApi = true;
  } catch (e) {
    S.serverDesigns = null;
    S.makerApi = e.status === 404 ? false : S.makerApi;
  }
}

async function newMaker() {
  const name = prompt('Factory name');
  if (!name) return;
  const m = await api.makerCreate(name.trim());
  S.makers = await api.makers();
  S.view = 'factory';
  await loadMaker(m.id);
  toast('Factory created. Fill in your factory and rates, then save.');
}

function isDirty() { return JSON.stringify(S.draft) !== JSON.stringify(S.server.data); }

// Which view has unpublished changes: Factory & capability owns profile, capability, every minimum order (corrugated,
// carton, rigid and the minimum job value), where the corrugated board comes from and which operations are switched on;
// Quotation owns everything else.
function viewParts(d) {
  d = clone(d) || {};
  const fac = { profile: d.profile, capability: d.capability, carton_min_qty: d.carton?.min_qty, rigid_min_qty: d.rigid?.min_qty, min_job_value: d.making?.min_job_value, board_source: d.board_source,
    ops: Object.fromEntries(Object.entries(d.operations || {}).map(([k, o]) => [k, !!o?.offered])) };
  delete d.profile; delete d.capability; delete d.dies;
  if (d.carton) delete d.carton.min_qty;
  if (d.rigid) delete d.rigid.min_qty;
  if (d.making) delete d.making.min_job_value;
  delete d.board_source;
  for (const o of Object.values(d.operations || {})) if (o) delete o.offered;
  return { factory: JSON.stringify(fac), quote: JSON.stringify(d) };
}
function dirtyViews() {
  const a = viewParts(S.draft), b = viewParts(S.server.data);
  return { factory: a.factory !== b.factory, quote: a.quote !== b.quote };
}

function saveDraft() {
  store(draftKey(), { data: S.draft, saved_at: Date.now() });
  renderHeader();
  updateSavebar();
}

async function publish() {
  try {
    const changed = changedSteps(), wasReady = !!S.server?.brand_link;
    S.server = await api.makerSave(S.id, S.draft);
    const f = flow(), now = Date.now();
    for (const id of changed) f.changed[id] = now;
    f.published = true;
    S.errPaths = [];
    saveFlow();
    S.draft = clone(S.server.data);
    syncServerOwned();
    store(draftKey(), null);
    S.makers = await api.makers();
    toast(S.server.brand_link && !wasReady ? 'Saved. Your box studio link is ready to share.' : 'Saved. New quotes use these rates.');
  } catch (e) {
    toast(e.message);
    S.errPaths = e.data?.fields || [];
    const bad = S.errPaths[0];
    const sec = bad && S.cat.rate_sections.find(sc => secPaths(sc).some(p => bad === p || bad.startsWith(p + '.')));
    if (bad && monthlyOn() && monthlyPaths().some(p => hit(p, bad))) openMonthly();
    else if (sec) { S.view = sec.view; S.focusErr = true; }
  }
  renderHeader(); render();
}

// the steps a publish changes, for "changed <date>" on the summary board (Essentials keys count for Essentials)
function changedSteps() {
  const ess = new Set(S.cat.essentials || []), mon = new Set(everPublished() ? S.cat.monthly || [] : []), out = new Set();
  for (const sec of S.cat.rate_sections) if (pathsDirty(finePaths(sec, ess).paths)) out.add(sec.id);
  for (const p of ess) {
    if (!pathsDirty([p])) continue;
    if (mon.has(p)) { out.add('monthly'); continue; }
    const x = essField(p);
    if (x && homeOf(x[1])) out.add('ess-' + homeOf(x[1]));
  }
  return out;
}

function discard() {
  if (!confirm('Discard the changes saved in this browser and go back to what you last saved?')) return;
  store(draftKey(), null);
  S.draft = clone(S.server.data);
  syncServerOwned();
  renderHeader(); render();
}

// password: the factory changes its own (the admin page gives the starting one); every other device signs out
function changePassword() {
  const field = (id, label, auto) => el('div', { class: 'field' }, el('label', { for: id }, label),
    el('input', { type: 'password', id, autocomplete: auto, required: true }));
  const err = el('p', { class: 'pw-err', role: 'alert' });
  const dlg = el('dialog', { class: 'pw-dlg', 'aria-labelledby': 'pwTitle' },
    el('form', { method: 'dialog', novalidate: true },
      el('h2', { id: 'pwTitle' }, 'Change password'),
      field('pwCur', 'Current password', 'current-password'),
      field('pwNew', 'New password (8+ characters)', 'new-password'),
      field('pwNew2', 'New password again', 'new-password'),
      err,
      el('div', { class: 'pw-btns' },
        el('button', { type: 'button', class: 'btn line', onclick: () => dlg.close() }, 'Cancel'),
        el('button', { type: 'submit', class: 'btn', value: 'save' }, 'Save password'))));
  dlg.querySelector('form').addEventListener('submit', async e => {
    e.preventDefault();
    const cur = $('pwCur').value, nw = $('pwNew').value, nw2 = $('pwNew2').value;
    err.textContent = '';
    if (!cur) { err.textContent = 'Enter your current password'; $('pwCur').focus(); return; }
    if (nw.length < 8) { err.textContent = 'Use at least 8 characters'; $('pwNew').focus(); return; }
    if (nw !== nw2) { err.textContent = 'The two new passwords are not the same'; $('pwNew2').focus(); return; }
    try {
      const r = await fetch('/api/f/password', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ current: cur, new: nw }) });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) { err.textContent = d.error || 'Could not change the password'; return; }
      dlg.close(); toast('Password changed. Other devices are signed out.');
    } catch { err.textContent = 'Cannot reach Snaplogo'; }
  });
  dlg.addEventListener('close', () => dlg.remove());
  document.body.append(dlg);
  dlg.showModal();
  $('pwCur').focus();
}
async function signOut() {
  try { await fetch('/api/f/logout', { method: 'POST' }); } catch { /* the page reloads to sign-in anyway */ }
  location.reload();
}

// the factory's box studio link for its brands: shown once its rates are published (server: rates_set)
function renderStudioLink() {
  const box = $('studioLink');
  if (!box || !S.server) return;
  const path = S.server.brand_link;
  const sig = path || (S.server.rates_set ? 'set' : 'none');
  if (box.dataset.sig === sig) return;
  box.dataset.sig = sig;
  box.hidden = false;
  if (!path) {
    box.replaceChildren(el('b', {}, 'Your box studio link'),
      el('span', { class: 'muted small' }, 'Save your rates to get the link you share with brands.'));
    return;
  }
  const url = location.origin + path;
  const name = S.server.data?.profile?.name || 'our factory';
  const wa = 'https://wa.me/?text=' + encodeURIComponent(`Design your box and see our price instantly: ${url}`);
  box.replaceChildren(el('b', {}, 'Your box studio link'),
    el('span', { class: 'muted small sl-why' }, 'Brands design a box and see your price; you confirm it here.'),
    el('a', { class: 'sl-url', href: url, target: '_blank', rel: 'noopener' }, url.replace(/^https?:\/\//, '')),
    el('div', { class: 'sl-btns' },
      el('button', { type: 'button', class: 'btn line sm', onclick: async () => {
        try { await navigator.clipboard.writeText(url); toast('Link copied'); } catch { prompt('Copy the link', url); }
      } }, 'Copy'),
      el('a', { class: 'btn line sm', href: wa, target: '_blank', rel: 'noopener', 'aria-label': `Share ${name}'s link on WhatsApp` }, 'WhatsApp')));
}

// the top bar is the factory's own (8 Dec): its logo (set in admin) or initials, and its name; "snaplogo" small after
const initials = n => String(n || '?').split(/\s+/).filter(Boolean).slice(0, 2).map(w => w[0].toUpperCase()).join('');
function drawFactoryHead() {
  const name = String(get(S.draft || {}, 'profile.name') || get(S.server?.data || {}, 'profile.name') || '').trim()
    || S.makers.find(m => m.id === S.id)?.name || 'Factory workspace';
  const logo = get(S.server?.data || {}, 'profile.logo');
  const mark = $('fmark');
  if (!mark) return;
  mark.replaceChildren(logo ? el('img', { src: logo, alt: '' }) : el('span', {}, initials(name)));
  mark.classList.toggle('img', !!logo);
  $('fname').textContent = name;
}

function renderHeader() {
  renderStudioLink();
  drawFactoryHead();
  $('makerSel')?.replaceChildren(...S.makers.map(m => el('option', { value: m.id, selected: m.id === S.id }, `${m.name}${m.city ? ' · ' + m.city : ''}`)));
  const dv = S.draft && S.server ? dirtyViews() : {};
  $('draftFactory').textContent = dv.factory ? 'Not saved' : '';
  $('draftQuote').textContent = dv.quote ? 'Not saved' : '';
  const todo = S.inbox.filter(q => q.status === 'estimate' || q.status === 'needs_review').length;
  $('inboxCount').textContent = todo || '';
  $('inboxCount').className = 'badge' + (todo ? ' hot' : '');
  const side = S.view === 'designs' ? 'factory' : S.view;
  const nav = document.querySelector('.side');
  document.querySelectorAll('.side button').forEach(b => {
    b.classList.toggle('on', b.dataset.view === side);
    b.hidden = b.dataset.view === 'monthly' && !monthlyOn();
    if (b.dataset.view === side) {
      b.setAttribute('aria-current', 'page');
      if (nav.scrollWidth > nav.clientWidth + 4) nav.scrollLeft = Math.max(0, b.offsetLeft - 8);   // phone: the row scrolls sideways
    } else b.removeAttribute('aria-current');
  });
}

function render() {
  if (S.view === 'monthly' && !monthlyOn()) S.view = 'quote';   // no monthly view before the first publish
  renderHeader();
  closeInfo();
  const v = $('view');
  const y = window.scrollY, same = v.dataset.view === S.view;
  v.replaceChildren();
  v.dataset.view = S.view;
  S.commonFocus = false;
  if (S.jump && (S.view === 'quote' || S.view === 'factory')) {      // a section in another tab opens that tab
    const sec = secById(S.jump);
    if (sec && sec.view === S.view) { S.jump = sec.id; const h = homeOf(sec); if (TABBED(h)) S.tab = h; }
  }
  if (S.view === 'factory' || S.view === 'quote') v.append(rateView(S.view));
  else if (S.view === 'monthly') { v.append(monthlyView()); monthlyEffect(); }
  else if (S.view === 'designs') v.append(designsView());
  else if (S.view === 'test') v.append(testView());
  else v.append(S.open ? reviewView() : inboxView());
  if (S.view === 'quote' || S.view === 'factory') layoutVars();
  if (S.jump) {
    const target = document.getElementById('sec-' + S.jump) || document.getElementById('fam-' + S.jump);
    S.jump = null;
    if (target) { if (target.classList.contains('famsec')) requestAnimationFrame(() => target.scrollIntoView({ block: 'start' })); else scrollToNode(target); }
  } else if (same) window.scrollTo(0, y);
  if (S.anchor) {                                       // a step opened or folded: its head stays where it was tapped
    const a = document.getElementById(S.anchor.el);
    if (a) window.scrollBy(0, a.getBoundingClientRect().top - S.anchor.top);
    S.anchor = null;
  }
  if (S.scrollTo) {                                     // "Looks right, next": the next head sits under the sticky bars
    const n = document.getElementById(S.scrollTo);
    S.scrollTo = null;
    if (n) scrollToNode(n);
  }
}

// ---------------------------------------------------------------- rate card fields
// A field shows only when its condition holds: "path=value", "path~value" (list contains), "path";
// "path!=value" (not equal); "a|b" = either; "a&b|c" = a and (b or c).
// "need:<op>": the designs ticked for the box types made imply that operation (catalog.shown, pricing.design_ops).
function impliedOps(d = S.draft) {
  const out = new Set();
  for (const mat of madeTypes(d).filter(m => m === 'corrugated' || m === 'carton'))
    for (const c of selectedDesigns(mat)) for (const op of S.cat.design_ops?.[c] || []) out.add(op);
  if (backings(d).includes('card')) out.add('die_cut');
  for (const [op, when] of Object.entries(S.cat.always_ops || {})) if (shown(when)) out.add(op);
  return out;
}
function shown(when) {
  if (!when) return true;
  return when.split('&').every(group => group.split('|').some(c => {
    if (c.startsWith('need:')) return impliedOps().has(c.slice(5));
    if (c.includes('~')) { const [p, v] = c.split('~'); return (get(S.draft, p) || []).map(String).includes(v); }
    if (c.includes('!=')) { const [p, v] = c.split('!='); return String(get(S.draft, p)) !== v; }
    if (c.includes('=')) { const [p, v] = c.split('='); return String(get(S.draft, p)) === v; }
    return !!get(S.draft, c);
  }));
}

const SELECTS = ['duplex_back', 'inside_paper', 'method', 'tooling', 'tooling_spread', 'board_source', 'board_unit', 'plate_unit', 'lam_unit', 'freight_unit', 'sample_unit', 'metallic_unit', 'rigid_make',
  'board_make', 'litholam_make', 'pasting_unit'];
// a cleared box is null (the server keeps the default); anything typed, 0 included, is kept as typed
const numOrNull = v => (v === '' ? null : Number(v));
// fields whose default depends on the box: an empty box means "the default", shown as a placeholder
const BLANK_MEANS = { 'geometry.blank_allowance_mm': '4 × thickness', 'materials.print_wastage_pct': 'Same as board',
  'materials.finish_wastage_pct': 'Same as print',
  'materials.lamination_wastage_pct': 'Same as print',
  'carton.die.base': 'Your die rate', 'carton.die.rule_per_inch': 'Your die rates', 'carton.hand_glue_per_box': 'Not offered',
  'commercial.freight.local': 'At actuals', 'commercial.freight.state': 'At actuals', 'commercial.freight.national': 'At actuals',
  'commercial.sample_inr': 'Not offered', 'commercial.sample_days': 'Days',
  'printing.digital_card_per_m2': 'Your digital rate', 'printing.digital_card_setup': 'Your digital set-up',
  'printing.digital_white_per_m2': 'No charge', 'making.sheet_pasting_per_m2': 'In corrugation',
  'materials.pasting_waste_pct': 'None', 'making.paster_sheets_hr': '1000', 'making.litholam_setup': 'None',
  'making.litholam_setup_sheets': 'None' };
// C6: what each ₹/kg is a kg of: paper bought, starch powder, board made, or finished boxes
const PER_KG_WHAT = { 'materials.white_top_per_kg': '₹/kg paper', 'materials.top_sheet_per_kg': '₹/kg paper',
  'materials.starch_per_kg': '₹/kg starch powder', 'materials.duplex_per_kg': '₹/kg paper',
  'materials.duplex_white_back_per_kg': '₹/kg paper', 'making.corrugation_per_kg': '₹/kg board made',
  'selling_rate_per_kg': '₹/kg of boxes' };
// a unit that follows another choice: the plate rate per plate or per m², freight per kg or per box
const lamSqin = () => (get(S.draft, 'finishing.lam_unit') || 'm2') === 'sqin';
const lamRs = v => lamSqin() ? `${rs(v, 4)}/sq in` : `${rs(v)}/m²`;
function liveUnit(path, unit) {
  if (unit === '₹/kg' && PER_KG_WHAT[path]) return PER_KG_WHAT[path];        // C6: say what the kg is
  if (path === 'printing.offset_plate') return get(S.draft, 'printing.offset_plate_unit') === 'm2' ? '₹/m²' : '₹/colour';
  if (path === 'making.pasting_per_m2') return get(S.draft, 'making.pasting_unit') === 'sheet' ? '₹/sheet' : '₹/m²';
  if (/^commercial\.freight\.(local|state|national)$/.test(path)) return get(S.draft, 'commercial.freight.unit') === 'box' ? '₹/box' : '₹/kg';
  if (path === 'commercial.sample_inr') return get(S.draft, 'commercial.sample_unit') === 'set' ? '₹/set' : '₹/box';
  if (unit === '₹/board_unit') return { m2: '₹/m²', sqft: '₹/sq ft', kg: '₹/kg' }[get(S.draft, 'board_rates.unit') || 'm2'] || '₹/m²';
  if (unit === '₹/lam_unit') return lamSqin() ? '₹/sq in' : '₹/m²';
  if (path === 'finishing.metallic_paper_premium') return get(S.draft, 'finishing.metallic_paper_unit') === 'kg' ? '₹/kg' : '₹/m²';
  return unit;
}
// the cutting run: per 1,000 sheets (digital: per sheet) or per kg of board, a choice for each operation (FIXES item 6)
const CUT_OPS = ['slot_crease', 'die_cut', 'rotary_die', 'digital_cut'];
const cutNoteKey = op => `snaplogo.maker.cutnote.${S.id}.${op}`;
function cutRunField(op, sheetKey, label, help) {
  const base = `operations.${op}`;
  const basis = get(S.draft, `${base}.basis`);
  const vS = get(S.draft, `${base}.${sheetKey}`), vK = get(S.draft, `${base}.per_kg`);
  const both = basis == null && Number(vK) > 0 && Number(vS) > 0;      // a card saved before the choice: the sum
  const cur = basis || (Number(vK) > 0 && !(Number(vS) > 0) ? 'kg' : 'sheets');
  const sheetUnit = sheetKey === 'per_sheet' ? '₹/sheet' : '₹/1,000 sheets';
  const pick = b => { setp(S.draft, `${base}.basis`, b); saveDraft(); livePreview(); render(); };
  const seg = el('div', { class: 'seg cutbasis', role: 'group', 'aria-label': `${label}: charged per` },
    [['sheets', sheetKey === 'per_sheet' ? 'Per sheet' : 'Per 1,000 sheets'], ['kg', 'Per kg of board']].map(([b, t]) =>
      el('button', { type: 'button', class: !both && cur === b ? 'on' : '', 'aria-pressed': String(!both && cur === b), onclick: () => pick(b) }, t)));
  const num_ = (p, unit, aria) => el('div', { class: 'unit' + (S.errPaths.includes(p) ? ' bad' : '') }, el('input', { type: 'number', step: 'any', min: 0,
    value: get(S.draft, p) ?? '', 'aria-label': aria,
    oninput: e => { setp(S.draft, p, numOrNull(e.target.value)); saveDraft(); livePreview(); } }), el('em', {}, unit));
  const inputs = both ? [num_(`${base}.${sheetKey}`, sheetUnit, `${label}, ${sheetUnit}`), num_(`${base}.per_kg`, '₹/kg', `${label}, rupees per kg`)]
    : [cur === 'kg' ? num_(`${base}.per_kg`, '₹/kg', `${label}, rupees per kg`) : num_(`${base}.${sheetKey}`, sheetUnit, `${label}, ${sheetUnit}`)];
  let dismissed = false;
  try { dismissed = localStorage.getItem(cutNoteKey(op)) === '1'; } catch { /* shown */ }
  const note = both && !dismissed ? el('div', { class: 'gnote cutnote', role: 'note' },
    el('span', {}, `Both rates are added today: ${rs(vS)} ${sheetKey === 'per_sheet' ? 'a sheet' : 'per 1,000 sheets'} + ${rs(vK)} per kg. Quotes keep the sum until you pick one.`),
    el('button', { type: 'button', class: 'btn ghost sm', onclick: e => {
      try { localStorage.setItem(cutNoteKey(op), '1'); } catch { /* shows again next time */ }
      e.target.closest('.cutnote').remove();
    } }, 'Got it')) : null;
  const node = el('div', { class: 'field cutrun' }, lab(label, [`${base}.basis`, `${base}.${cur === 'kg' && !both ? 'per_kg' : sheetKey}`]),
    seg, el('div', { class: 'cutinputs' }, inputs), note, help ? el('div', { class: 'help' }, help) : null);
  node.addEventListener('input', () => [`${base}.${sheetKey}`, `${base}.per_kg`].forEach(clearErr));
  return node;
}
const BASIS = () => S.cat.choices.other_basis || { box: 'per box', sheet: 'per sheet', kg: 'per kg of board', m2: 'per m² of sheet', job: 'per job' };

function fieldInput(path, label, unit, help) {
  const cm = path.match(/^operations\.(slot_crease|die_cut|rotary_die|digital_cut)\.(per_1000|per_sheet)$/);
  if (cm) return cutRunField(cm[1], cm[2], label, help);
  unit = liveUnit(path, unit);
  if (path === 'capability.max_colours' && (get(S.draft, 'capability.print_methods') || []).includes('offset')
      && Number(get(S.draft, path)) < 4) help = `Full-colour (4-colour) offset jobs won't reach you at ${num(get(S.draft, path))}. Most offset presses print 4 or more.`;
  const val = get(S.draft, path);
  // choices that can show or hide other fields re-draw the form; typed numbers don't (keeps focus)
  const change = (v, redraw) => {
    if (path === 'finishing.lam_unit' && v !== (get(S.draft, path) || 'm2')) {       // the rates follow the unit
      const k = 1e6 / 645.16 * (v === 'sqin' ? 1 : -1);                               // sq inches in a m²
      for (const p of ['finishing.gloss_lam_per_m2', 'finishing.matte_lam_per_m2']) {
        const r = get(S.draft, p);
        if (typeof r === 'number') setp(S.draft, p, Number((k > 0 ? r / k : r * -k).toPrecision(3)));
      }
    }
    setp(S.draft, path, v);
    if (path.startsWith('commercial.freight.')) delete S.draft.commercial.freight.mode;   // an early shape, never priced
    saveDraft(); livePreview(); if (redraw) render();
  };
  let input;
  if (unit.startsWith('multi:')) {
    const choices = S.cat.choices[unit.slice(6)];
    const cur = new Set((val || []).map(String));
    // What you make: toggle cards in each tab's colour (they create the tabs); other multi-selects: tick chips
    input = el('div', { class: unit === 'multi:material' ? 'chips typecards' : 'chips tick', role: 'group', 'aria-label': label }, Object.entries(choices).map(([k, t]) =>
      el('button', {
      type: 'button', class: 'chip' + (cur.has(k) ? ' on' : ''), 'aria-pressed': cur.has(k) ? 'true' : 'false', 'data-k': k,
      onclick: () => {
        // at least one box type, and a way to make mono cartons while they are on
        const left = [...cur].filter(x => x !== k);
        if (cur.has(k) && unit === 'multi:material' && !left.some(x => x === 'corrugated' || x === 'carton')) {
          toast('Keep at least one box type: your quotes are priced from it.'); return;
        }
        if (cur.has(k) && unit === 'multi:backing' && !left.length) {
          toast('Pick card, flute or both while you make mono cartons.'); return;
        }
        // a rigid box needs a board and a wrap: keep one of each while rigid is on
        if (cur.has(k) && !left.length && (unit === 'multi:rigid_greyboard' || unit === 'multi:rigid_wrap')) {
          toast(unit === 'multi:rigid_wrap' ? 'Keep at least one wrap paper while you make rigid boxes.' : 'Keep at least one greyboard thickness while you make rigid boxes.'); return;
        }
        cur.has(k) ? cur.delete(k) : cur.add(k);
        // switching mono cartons on with no way chosen yet: the carton line (card)
        if (unit === 'multi:material' && k === 'carton' && cur.has(k) && !(get(S.draft, 'capability.carton_backings') || []).length)
          setp(S.draft, 'capability.carton_backings', ['card']);
        // a new card that starts printing offset: 4 colours, so full-colour offset isn't blocked (saved cards keep theirs)
        if (unit === 'multi:print_method' && k === 'offset' && cur.has(k) && !everPublished() && !(Number(get(S.draft, 'capability.max_colours')) >= 4))
          setp(S.draft, 'capability.max_colours', 4);
        change(Object.keys(choices).filter(x => cur.has(x)).map(x => unit === 'multi:ply' ? Number(x) : x), true);
      },
    }, t)));
  } else if (unit === 'bool') {
    input = el('label', { class: 'toggle' }, el('input', { type: 'checkbox', checked: !!val, onchange: e => change(e.target.checked, true) }), 'Yes');
  } else if (unit === 'mm×mm') {
    // width × length: a cleared (or 0) half never saves 0; it keeps its last value until a size is typed
    const keep = () => { const cur = get(S.draft, path); return Array.isArray(cur) ? cur : (get(S.cat.rate_card_defaults, path) || []); };
    const a = el('input', { type: 'number', min: 1, value: val?.[0] ?? '', 'aria-label': label + ' width' });
    const b = el('input', { type: 'number', min: 1, value: val?.[1] ?? '', 'aria-label': label + ' length' });
    const msg = el('div', { class: 'help pairmsg', 'aria-live': 'polite' });
    const ch = () => {
      const prev = keep(), out = [a, b].map((x, i) => (x.value === '' || !(Number(x.value) > 0) ? prev[i] : Number(x.value)));
      const blank = [a, b].filter(x => x.value === '' || !(Number(x.value) > 0));
      msg.textContent = blank.length ? `Enter both sizes. Until then we keep ${out.map(x => num(x)).join(' × ')} mm.` : '';
      [a, b].forEach(x => x.classList.toggle('bad', blank.includes(x)));
      change(out);
    };
    a.oninput = b.oninput = ch;
    a.onblur = b.onblur = () => { const v = keep(); if (a.value === '' || !(Number(a.value) > 0)) a.value = v[0] ?? ''; if (b.value === '' || !(Number(b.value) > 0)) b.value = v[1] ?? ''; a.classList.remove('bad'); b.classList.remove('bad'); msg.textContent = ''; };
    input = el('div', { class: 'pairwrap' }, el('div', { class: 'pair' }, a, el('span', { class: 'muted' }, '×'), b), msg);
  } else if (SELECTS.includes(unit)) {
    input = el('select', { onchange: e => change(e.target.value, true) },
      Object.entries(S.cat.choices[unit]).map(([k, t]) => el('option', { value: k, selected: val === k }, t)));
  } else if (unit === 'colours') {
    input = el('select', { onchange: e => change(Number(e.target.value)) },
      [0, 1, 2, 3, 4, 5, 6].map(n => el('option', { value: n, selected: val === n }, n)));
  } else if (unit === 'table:paper_bf') {          // C4: the factory's own BF list, saved whole (+ Add BF, × remove)
    input = paperBfEditor(path, val);
  } else if (unit === 'table:white_top_bf') {      // C3: white-top ₹/kg by BF; blank = the flat white-top rate
    const flat = get(S.draft, 'materials.white_top_per_kg');
    const bfs = Object.keys(get(S.draft, 'materials.paper_bf') || {}).sort((x, y) => x - y);
    input = el('div', { class: 'bfgrid' }, bfs.map(bf => el('label', { class: 'bfcell' },
      el('span', {}, `${bf} BF`),
      el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val?.[bf] ?? '', placeholder: flat ?? '', class: cellBad(`${path}.${bf}`),
        'aria-label': `${bf} BF white-top, rupees per kg of paper`,
        oninput: e => { const v = numOrNull(e.target.value); const t = { ...(get(S.draft, path) || {}) };
          if (v == null) delete t[bf]; else t[bf] = v; setp(S.draft, path, t); saveDraft(); livePreview(); } }),
      el('em', {}, '₹/kg paper')))));
  } else if (unit === 'table:gsm_extra') {          // extra ₹/kg for light kraft: two cells, 0 = none
    const ch = S.cat.choices.gsm_extra || { lt120: 'Below 120 GSM', lt140: '120–139 GSM' };
    input = el('div', { class: 'bfgrid' }, Object.entries(ch).map(([k, t]) => el('label', { class: 'bfcell' },
      el('span', {}, t),
      el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val?.[k] ?? '', placeholder: '0', class: cellBad(`${path}.${k}`),
        'aria-label': `Extra for paper ${t}, rupees per kg`,
        oninput: e => { setp(S.draft, `${path}.${k}`, numOrNull(e.target.value)); saveDraft(); livePreview(); } }),
      el('em', {}, '+₹/kg')))));
  } else if (unit === 'table:kraft_shades') {       // kraft shades stocked: natural always on, others tick on/off
    const ch = S.cat.choices.kraft_shade || { natural: 'Natural (NS)', golden: 'Golden (GY)' };
    const cur = new Set(['natural', ...(Array.isArray(val) ? val : [])]);
    input = el('div', { class: 'chips tick', role: 'group', 'aria-label': label }, Object.entries(ch).map(([k, t]) => k === 'natural'
      ? el('button', { type: 'button', class: 'chip on', 'aria-pressed': 'true', 'aria-disabled': 'true', title: 'Always stocked: your BF price',
        onclick: () => toast('Natural is always on: it is your BF price.') }, t)
      : el('button', { type: 'button', class: 'chip' + (cur.has(k) ? ' on' : ''), 'aria-pressed': cur.has(k) ? 'true' : 'false', 'data-k': k,
        onclick: () => { cur.has(k) ? cur.delete(k) : cur.add(k); change(Object.keys(ch).filter(x => cur.has(x)), true); } }, t)));
  } else if (unit === 'table:shade_extra') {        // let the factory enter the premium before enabling the shade
    const ch = S.cat.choices.kraft_shade || { natural: 'Natural (NS)', golden: 'Golden (GY)' };
    const stocked = get(S.draft, 'materials.kraft_shades') || [];
    input = el('div', { class: 'bfgrid' }, Object.entries(ch).filter(([k]) => k !== 'natural').map(([k, t]) => el('label', { class: 'bfcell' },
      el('span', {}, stocked.includes(k) ? t : `${t} · not stocked`),
      el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val?.[k] ?? '', placeholder: '0', class: cellBad(`${path}.${k}`),
        'aria-label': `Extra for ${t} kraft, rupees per kg`,
        oninput: e => { setp(S.draft, `${path}.${k}`, numOrNull(e.target.value)); saveDraft(); livePreview(); } }),
      el('em', {}, '+₹/kg')))));
  } else if (unit === 'table:caliper') {
    const rows = caliperKeys();                         // one row per ticked combination (and 7/9-ply as made)
    input = el('div', { class: 'bfgrid' }, Object.keys(val || {}).filter(k => rows.has(k)).map(k => el('label', { class: 'bfcell' },
      el('span', {}, k.startsWith('ply_') ? `${k.slice(4)}-ply` : `${k}-flute`),
      el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val[k] ?? '', 'aria-label': `${k} board thickness, mm`, class: cellBad(`${path}.${k}`),
        oninput: e => { setp(S.draft, `${path}.${k}`, numOrNull(e.target.value)); saveDraft(); livePreview(); } }),
      el('em', {}, 'mm')))));
  } else if (unit === 'table:rigid_greyboard') {
    input = rigidGreyboard(path);
  } else if (unit === 'table:rigid_wraps') {
    input = rigidWraps(path);
  } else if (unit === 'table:rigid_kappa') {
    input = rigidKappa(path);
  } else if (unit === 'table:rigid_minutes') {
    input = rigidMinutes(path);
  } else if (unit === 'table:rigid_bands') {           // wrapping per piece by size band: three cells, ₹/piece
    const ch = S.cat.choices.rigid_band || { s: 'Small piece', m: 'Medium piece', l: 'Large piece' };
    input = el('div', { class: 'bfgrid bands' }, Object.entries(ch).map(([k, t]) => el('label', { class: 'bfcell' },
      el('span', {}, t),
      el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val?.[k] ?? '', class: cellBad(`${path}.${k}`),
        'aria-label': `${label}, ${t.toLowerCase()}, rupees per piece`,
        oninput: e => { setp(S.draft, `${path}.${k}`, numOrNull(e.target.value)); saveDraft(); livePreview(); } }),
      el('em', {}, '₹/piece')))));
  } else if (unit === 'table:other') {
    input = otherCharges(path);
  } else if (unit === 'table:grades') {
    input = gradesSheet(path);
  } else if (unit === 'sizes_in') {                  // mono carton board sheets bought: "20x30, 23x36" (inches)
    const txt = Array.isArray(val) ? val.map(p => p.join('x')).join(', ') : '';
    input = el('div', { class: 'unit' }, el('input', { type: 'text', value: txt, placeholder: 'e.g. 20x30, 23x36', 'aria-label': `${label}, inches`,
      onchange: e => {
        const parts = e.target.value.split(/[,;]+/).map(x => x.trim()).filter(Boolean);
        const out = parts.map(x => x.split(/\s*[x×*]\s*/i).map(Number)).filter(p => p.length === 2 && p.every(n => n > 0));
        if (out.length < parts.length) toast('Write each size as width x length in inches, e.g. 20x30');
        change(out.length ? out : null, true);
      } }), el('em', {}, 'in'));
  } else if (unit === 'table:offset_slabs') {         // offset run by job size: three cells, ₹ per 1,000 sheets a colour
    const ch = { 1000: 'Up to 1,000 sheets', 3000: 'Up to 3,000', 5000: '5,000 and over' };
    input = el('div', { class: 'bfgrid bands' }, Object.entries(ch).map(([k, t]) => el('label', { class: 'bfcell' },
      el('span', {}, t),
      el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val?.[k] ?? '', class: cellBad(`${path}.${k}`),
        placeholder: String(get(S.draft, 'printing.offset_per_1000') ?? ''), 'aria-label': `${label}, ${t.toLowerCase()}, rupees per 1,000 sheets a colour`,
        oninput: e => { setp(S.draft, `${path}.${k}`, numOrNull(e.target.value)); saveDraft(); livePreview(); } }),
      el('em', {}, '₹/1,000')))));
  } else if (unit === 'table:carton_boards') {
    input = cartonBoards(path);
  } else if (unit === 'combos') {
    input = comboTicks(path, label);
  } else if (unit === 'table:papers') {
    input = papersStocked(path);
  } else if (unit === 'table:margin_slabs') {
    input = marginSlabs(path);
  } else if (unit === 'table:corr_slabs') {
    input = qtySlabs(path, SLAB_CFG.corr);
  } else if (unit === 'date') {
    input = el('input', { type: 'date', value: val || '', oninput: e => change(e.target.value) });
  } else if (unit === '' || typeof val === 'string' && isNaN(Number(val))) {
    input = el('input', { type: 'text', value: val ?? '', oninput: e => change(e.target.value) });
  } else {
    input = el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val ?? '',
      placeholder: BLANK_MEANS[path] || null, 'aria-label': `${label}${unit ? ', ' + unit : ''}`,
      oninput: e => change(numOrNull(e.target.value)) }), el('em', {}, unit));
  }
  const wide = unit.startsWith('multi:') || unit.startsWith('table:') || unit === 'combos';
  // first setup only: a rate still at our default says so (no per-field note once the factory has published)
  const d = get(S.cat.rate_card_defaults, path);
  const typical = S.view === 'quote' && typeof d === 'number' && typeof val === 'number' && val === d && !everPublished()
    ? el('span', { class: 'typtag', title: 'Our typical rate: change it if yours differs' }, 'Typical') : null;
  if (typical) input.addEventListener('input', () => typical.remove(), { once: true });
  const head = lab(label, path, (S.cat.trade_names || {})[path]);
  if (typical) head.append(typical);                    // one look for "Typical": a small tag beside the label
  // a table marks only its refused cell (the inputs below); a plain field turns red as a whole
  // rarely changed: tucked under Advanced (open when it holds a value or a refused cell)
  const adv = unit === 'table:gsm_extra';
  const node = adv ? el('details', { class: 'field wide advfield', open: Object.values(val || {}).some(x => Number(x) > 0) || S.errPaths.some(b => hit(path, b)) || null },
    el('summary', {}, el('span', { class: 'muted small' }, 'Advanced · '), label), input, help ? el('div', { class: 'help' }, help) : null)
    : el('div', { class: 'field' + (wide ? ' wide' : '') + (!unit.startsWith('table:') && S.errPaths.some(b => hit(path, b)) ? ' bad' : '') },
    head, input, help ? el('div', { class: 'help' }, help) : null);
  node.addEventListener('input', () => { clearErr(path); node.classList.remove('bad'); });
  node.addEventListener('change', () => clearErr(path));
  return node;
}

// a refused table cell: only that input turns red (FIXES 10b); typing in it clears the mark
const cellBad = p => (S.errPaths.includes(p) ? 'bad' : null);
document.addEventListener('input', e => { if (e.target.matches?.('input.bad, select.bad')) e.target.classList.remove('bad'); }, true);

// ---------------------------------------------------------------- GSM chips (carton boards and papers stocked)
// No comma typing: each GSM is a chip with ✕; "+ Add GSM" opens quick picks of common GSMs plus an "Other" box (Enter
// adds). Tapping a chip opens a small panel for its own ₹/kg (blank = the row's rate). Chips with a price show it.
function gsmChips({ gsms, prices = {}, base, quick, range, label, onChange, minOne = false }) {
  const host = el('div', { class: 'gsmchips' });
  let list = [...new Set((gsms || []).map(Number).filter(x => x > 0))].sort((a, b) => a - b);
  let own = { ...(prices || {}) };
  let adding = false, priced = null, msg = '';
  const commit = () => onChange(list, Object.fromEntries(Object.entries(own).filter(([g, v]) => v != null && list.includes(Number(g)))));
  const tryAdd = v => {
    const g = Number(v);
    if (!(g > 0) || !Number.isFinite(g)) { msg = 'Type a GSM number.'; return draw(); }
    if (g < range[0] || g > range[1]) { msg = `GSM must be ${range[0]}–${range[1]}.`; return draw(); }
    if (list.includes(g)) { msg = `${g} GSM is already in the list.`; return draw(); }
    list = [...list, g].sort((a, b) => a - b); msg = ''; commit(); draw();
    host.querySelector('.gadd input')?.focus();
  };
  function draw() {
    const chips = list.map(g => {
      const p = own[String(g)];
      return el('span', { class: 'gchip' + (p != null ? ' priced' : '') + (priced === g ? ' open' : '') },
        el('button', { type: 'button', class: 'gtap', 'aria-label': `${g} GSM${p != null ? `, own price ₹${p} a kg` : ''}. Set its own price`,
          'aria-expanded': String(priced === g), onclick: () => { priced = priced === g ? null : g; adding = false; msg = ''; draw(); } },
        el('b', {}, String(g)), p != null ? el('span', { class: 'gp' }, ` · ₹${num(p)}`) : null),
        el('button', { type: 'button', class: 'gx', 'aria-label': `Remove ${g} GSM`, onclick: () => {
          if (minOne && list.length === 1) { msg = 'Keep at least one GSM, or untick the board.'; return draw(); }
          list = list.filter(x => x !== g); delete own[String(g)]; if (priced === g) priced = null; msg = ''; commit(); draw();
        } }, '✕'));
    });
    const addBtn = el('button', { type: 'button', class: 'gaddbtn', 'aria-expanded': String(adding),
      onclick: () => { adding = !adding; priced = null; msg = ''; draw(); if (adding) host.querySelector('.gadd input')?.focus(); } }, '+ Add GSM');
    let panel = null;
    if (adding) {
      const other = el('input', { type: 'number', min: range[0], max: range[1], step: 1, 'aria-label': `Add a GSM to ${label}`,
        onkeydown: e => { if (e.key === 'Enter') { e.preventDefault(); tryAdd(e.target.value); } } });
      panel = el('div', { class: 'gpanel gadd' },
        el('div', { class: 'gquick' }, quick.filter(q => !list.includes(q)).map(q => el('button', { type: 'button', class: 'gq', onclick: () => tryAdd(q) }, `${q}`))),
        el('div', { class: 'grow' }, el('span', { class: 'muted small' }, 'Other'), el('div', { class: 'unit' }, other, el('em', {}, 'GSM')),
          el('button', { type: 'button', class: 'btn sm', onclick: () => tryAdd(other.value) }, 'Add')));
    } else if (priced != null) {
      const cur = own[String(priced)];
      const inp = el('input', { type: 'number', step: 'any', min: 0, value: cur ?? '', placeholder: base != null ? `blank = use ₹${num(base)}` : 'blank = row rate',
        'aria-label': `Rupees per kg for ${priced} GSM`, onkeydown: e => { if (e.key === 'Enter') { e.preventDefault(); save(); } } });
      const save = () => { const v = inp.value.trim(); if (v === '') delete own[String(priced)]; else if (Number(v) >= 0) own[String(priced)] = Number(v); priced = null; commit(); draw(); };
      panel = el('div', { class: 'gpanel gprice' }, el('label', { class: 'small' }, `₹/kg for ${priced} GSM · blank = use ${base != null ? '₹' + num(base) : 'the row rate'}`),
        el('div', { class: 'grow' }, el('div', { class: 'unit' }, inp, el('em', {}, '₹/kg')),
          el('button', { type: 'button', class: 'btn sm', onclick: save }, 'Save'),
          cur != null ? el('button', { type: 'button', class: 'btn ghost sm', onclick: () => { delete own[String(priced)]; priced = null; commit(); draw(); } }, 'Clear') : null));
      setTimeout(() => inp.focus(), 0);
    }
    host.replaceChildren(...[el('div', { class: 'gchiprow' }, ...chips, addBtn), panel,
      msg ? el('div', { class: 'help gmsg', role: 'alert' }, msg) : null].filter(Boolean));
  }
  draw();
  return host;
}
const CARTON_QUICK = [200, 230, 250, 280, 300, 350, 400];
const KRAFT_QUICK = [100, 120, 140, 150, 180, 200];

// ---------------------------------------------------------------- mono carton boards (8 Dec)
// A row per board: its ₹/kg and Offered; under it a line per GSM stocked with that GSM's own ₹/kg in plain view
// (blank shows and uses the board's rate) and ₹ a sheet as a check, then "+ Add GSM".
const SHEET_IN = [28, 40], SHEET_M2 = SHEET_IN[0] * SHEET_IN[1] * 0.0254 * 0.0254;
function cartonBoards(path) {
  const boards = get(S.draft, path) || {};
  const host = el('div', { class: 'cboards' });
  const save = () => { saveDraft(); livePreview(); };
  const listOf = v => [...new Set((Array.isArray(v) ? v : String(v ?? '').split(/[,\s]+/)).map(Number).filter(x => x > 0))].sort((a, b) => a - b);
  const open = S.cbAdd = S.cbAdd || {};
  const board = (k, b) => {
    const lab = b.label || k;
    const gsms = listOf(b.gsm), own = { ...(b.gsm_prices || {}) };
    const setGsms = (list, prices) => {
      setp(S.draft, `${path}.${k}.gsm`, list);
      const p = Object.fromEntries(Object.entries(prices).filter(([g, v]) => v != null && list.includes(Number(g))));
      if (Object.keys(p).length || b.gsm_prices) setp(S.draft, `${path}.${k}.gsm_prices`, p);
      save();
    };
    const sheetOf = (g, rate) => (rate > 0 ? `₹${(SHEET_M2 * g / 1000 * rate).toFixed(2)}` : '–');
    const lines = gsms.map(g => {
      const out = el('span', { class: 'cbsheet' }, sheetOf(g, own[String(g)] ?? b.per_kg));
      return el('div', { class: 'cbgsm' },
        el('b', {}, `${g} GSM`),
        el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: own[String(g)] ?? '',
          placeholder: b.per_kg != null ? String(b.per_kg) : '', class: cellBad(`${path}.${k}.gsm_prices`),
          'aria-label': `${lab}, ${g} GSM, rupees per kg (blank: the board's rate)`,
          oninput: e => {
            const v = numOrNull(e.target.value);
            if (v == null) delete own[String(g)]; else own[String(g)] = v;
            out.textContent = sheetOf(g, v ?? b.per_kg);
            setGsms(gsms, own);
          } }), el('em', {}, '₹/kg')),
        out,
        el('button', { type: 'button', class: 'gx', 'aria-label': `Remove ${g} GSM from ${lab}`, onclick: () => {
          if (gsms.length === 1) { open[k] = 'Keep at least one GSM, or untick the board.'; return draw(); }
          delete own[String(g)]; setGsms(gsms.filter(x => x !== g), own); draw();
        } }, '✕'));
    });
    const tryAdd = v => {
      const g = Math.round(Number(v));                // whole GSMs only (a GSM's own price is keyed by it)
      if (!(g > 0)) open[k] = 'Type a GSM number.';
      else if (g < 150 || g > 600) open[k] = 'GSM must be 150–600.';
      else if (gsms.includes(g)) open[k] = `${g} GSM is already in the list.`;
      else { setGsms([...gsms, g].sort((a, c) => a - c), own); open[k] = true; }
      draw();
      host.querySelector(`[data-cbadd="${k}"] input`)?.focus();
    };
    const other = el('input', { type: 'number', min: 150, max: 600, step: 1, 'aria-label': `Add a GSM to ${lab}`,
      onkeydown: e => { if (e.key === 'Enter') { e.preventDefault(); tryAdd(e.target.value); } } });
    const adder = open[k] ? el('div', { class: 'gpanel gadd', 'data-cbadd': k },
      el('div', { class: 'gquick' }, CARTON_QUICK.filter(q => !gsms.includes(q)).map(q => el('button', { type: 'button', class: 'gq', onclick: () => tryAdd(q) }, `${q}`))),
      el('div', { class: 'grow' }, el('span', { class: 'muted small' }, 'Other'), el('div', { class: 'unit' }, other, el('em', {}, 'GSM')),
        el('button', { type: 'button', class: 'btn sm', onclick: () => tryAdd(other.value) }, 'Add')),
      typeof open[k] === 'string' ? el('div', { class: 'help gmsg', role: 'alert' }, open[k]) : null) : null;
    const kg = el('input', { type: 'number', step: 'any', min: 0, value: b.per_kg ?? '', 'aria-label': `${lab}, rupees per kg`, class: cellBad(`${path}.${k}.per_kg`),
      oninput: e => {
        setp(S.draft, `${path}.${k}.per_kg`, numOrNull(e.target.value)); b.per_kg = numOrNull(e.target.value); save();
        e.target.closest('.cbboard').querySelectorAll('.cbgsm').forEach((row, i) => {      // blank GSMs follow the board rate
          const g = gsms[i], inp = row.querySelector('input');
          inp.placeholder = b.per_kg ?? '';
          if (own[String(g)] == null) row.querySelector('.cbsheet').textContent = sheetOf(g, b.per_kg);
        });
      } });
    const on = el('input', { type: 'checkbox', checked: b.offered !== false, 'aria-label': `Offer ${lab}`,
      onchange: e => { setp(S.draft, `${path}.${k}.offered`, e.target.checked); save(); e.target.closest('.cbboard').classList.toggle('off', !e.target.checked); } });
    return el('div', { class: 'cbboard' + (b.offered === false ? ' off' : '') + (S.errPaths.includes(`${path}.${k}.gsm`) ? ' bad' : '') },
      el('div', { class: 'cbhead' }, el('b', {}, lab),
        el('label', { class: 'cbrate' }, el('span', { class: 'muted small' }, 'Board rate'), el('div', { class: 'unit' }, kg, el('em', {}, '₹/kg'))),
        el('label', { class: 'toggle small' }, on, 'Offered')),
      gsms.length ? el('div', { class: 'cbgsm head muted small' }, el('span', {}, 'GSM'), el('span', {}, '₹/kg (blank = board rate)'),
        el('span', {}, `₹ a sheet, ${SHEET_IN[0]} × ${SHEET_IN[1]} in`), el('span', {})) : null,
      ...lines,
      el('button', { type: 'button', class: 'gaddbtn', 'aria-expanded': String(!!open[k]), onclick: () => { open[k] = open[k] ? false : true; draw(); } }, '+ Add GSM'),
      adder);
  };
  function draw() {
    host.replaceChildren(
      el('div', { class: 'cbtop muted small' }, el('span', { class: 'lrow' }, 'GSM you stock, each at its own ₹/kg', infoBtn(`${path}.*.gsm_prices`, 'GSM price'))),
      ...Object.entries(get(S.draft, path) || boards).map(([k, b]) => board(k, b)));
  }
  draw();
  return host;
}

// ---------------------------------------------------------------- rigid: greyboard by thickness and wrap papers
// One row per thickness / paper ticked under Factory & capability (rows not ticked keep their values and still price
// if a brief asks). Thickness keys hold a dot ("2.0"), so cells are written on the row object, never through setp().
const sameKey = (a, b) => String(a) === String(b) || Number(a) === Number(b);
// the engine's defaults (pricing.DEFAULT_RATE_CARD capability.rigid): a factory that has just switched Rigid on, or a
// draft saved before rigid existed, has no ticks yet, so the tables showed no inputs (founder, 6 Dec). Seed them.
const RIGID_TICK_DEFAULTS = { 'capability.rigid.greyboard': ['1.5', '2.0', '2.5'], 'capability.rigid.wraps': ['art', 'kraft', 'texture'],
  'capability.rigid.closures': ['magnet', 'ribbon'], 'capability.rigid.inserts': ['eva', 'foam', 'paperboard', 'satin'] };
function seedRigidTicks() {
  for (const [p, def] of Object.entries(RIGID_TICK_DEFAULTS)) {
    const cur = get(S.draft, p);
    if (!Array.isArray(cur) || !cur.length) setp(S.draft, p, def.slice());
  }
}
function rigidRows(path, tickPath, choicesKey) {
  const table = get(S.draft, path) || {};
  if (!(get(S.draft, tickPath) || []).length && RIGID_TICK_DEFAULTS[tickPath]) seedRigidTicks();
  const ticks = (get(S.draft, tickPath) || []).map(String);
  const order = Object.keys(S.cat.choices[choicesKey] || {});
  return ticks.slice().sort((a, b) => (order.indexOf(a) + 1 || 99) - (order.indexOf(b) + 1 || 99) || Number(a) - Number(b))
    .map(t => {
      const k = Object.keys(table).find(x => sameKey(x, t)) ?? t;
      const lab = (S.cat.choices[choicesKey] || {})[t] || Object.entries(S.cat.choices[choicesKey] || {}).find(([x]) => sameKey(x, t))?.[1] || t;
      return { k, lab, row: table[k] || {} };
    });
}
function rigidPut(path, k, prop, v) {
  let t = get(S.draft, path);
  if (!t || typeof t !== 'object') { setp(S.draft, path, {}); t = get(S.draft, path); }
  (t[k] && typeof t[k] === 'object' ? t[k] : (t[k] = {}))[prop] = v;
  saveDraft(); livePreview();
}
// a refused row (the server names the row, e.g. rigid.greyboard.2.0) marks its inputs; a refused cell only itself
const rowBad = (path, k, prop) => (S.errPaths.includes(`${path}.${k}`) || S.errPaths.includes(`${path}.${k}.${prop}`) ? 'bad' : null);
function rigidGreyboard(path) {
  const rows = rigidRows(path, 'capability.rigid.greyboard', 'rigid_greyboard');
  const head = (t, k, a) => el('span', { class: 'lrow' }, t, infoBtn(`${path}.*.${k}`, a));
  const cell = (r, prop, unit, aria) => el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: r.row[prop] ?? '',
    class: rowBad(path, r.k, prop), 'aria-label': `${r.lab} greyboard, ${aria}`,
    oninput: e => rigidPut(path, r.k, prop, numOrNull(e.target.value)) }), el('em', {}, unit));
  if (!rows.length) return el('p', { class: 'muted small' }, 'Tick the greyboard you stock under Factory & capability first.');
  return el('div', { class: 'rtable rgb' },
    el('div', { class: 'rrow head muted small' }, el('span', {}, 'Thickness'), head('GSM', 'gsm', 'greyboard GSM'), head('₹/kg', 'per_kg', 'greyboard rate, ₹/kg')),
    rows.map(r => el('div', { class: 'rrow' }, el('b', {}, r.lab), cell(r, 'gsm', 'GSM', 'GSM'), cell(r, 'per_kg', '₹/kg', 'rupees per kg'))));
}
// kappa board (R1, 12 Dec): optional, one row per thickness; a blank row means kappa isn't offered at that thickness
function rigidKappa(path) {
  const ths = Object.keys(S.cat.choices.rigid_greyboard || { '1.5': '1.5 mm', '2.0': '2 mm', '2.5': '2.5 mm', '3.0': '3 mm' });
  const table = get(S.draft, path) || {};
  const head = (t, k, a) => el('span', { class: 'lrow' }, t, infoBtn(`${path}.*.${k}`, a));
  const cell = (k, lab, prop, unit, aria) => el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0,
    value: (table[Object.keys(table).find(x => sameKey(x, k)) ?? k] || {})[prop] ?? '', class: rowBad(path, k, prop),
    'aria-label': `${lab} kappa board, ${aria}`, oninput: e => {
      const v = numOrNull(e.target.value);
      const t2 = get(S.draft, path) && typeof get(S.draft, path) === 'object' ? get(S.draft, path) : (setp(S.draft, path, {}), get(S.draft, path));
      const key = Object.keys(t2).find(x => sameKey(x, k)) ?? k;
      const row = t2[key] && typeof t2[key] === 'object' ? t2[key] : (t2[key] = {});
      if (v === null) delete row[prop]; else row[prop] = v;
      if (!Object.keys(row).length) delete t2[key];          // a cleared row: kappa not offered at this thickness
      saveDraft(); livePreview();
    } }), el('em', {}, unit));
  const lab = k => (S.cat.choices.rigid_greyboard || {})[k] || `${k} mm`;
  return el('div', { class: 'rtable rgb' },
    el('div', { class: 'rrow head muted small' }, el('span', {}, 'Thickness'), head('GSM', 'gsm', 'kappa GSM'), head('₹/kg', 'per_kg', 'kappa rate, ₹/kg')),
    ths.map(k => el('div', { class: 'rrow' }, el('b', {}, lab(k)), cell(k, lab(k), 'gsm', 'GSM', 'GSM'), cell(k, lab(k), 'per_kg', '₹/kg', 'rupees per kg'))));
}
// labour minutes a box by rigid design (R7.2): one cell per rigid design the factory makes; blank = per-piece rates
function rigidMinutes(path) {
  const made = [...selectedDesigns('rigid')];
  const ds = S.cat.designs.filter(d => isRigid(d) && made.includes(d.code));
  if (!ds.length) return el('p', { class: 'muted small' }, 'Pick your rigid designs under Factory & capability first.');
  const val = get(S.draft, path) || {};
  return el('div', { class: 'bfgrid bands' }, ds.map(d => el('label', { class: 'bfcell' },
    el('span', {}, d.name.replace(/^Rigid /, '')),
    el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val[d.code] ?? '', class: cellBad(`${path}.${d.code}`),
      'aria-label': `${d.name}, minutes a box`,
      oninput: e => { const v = numOrNull(e.target.value); const cur = { ...(get(S.draft, path) || {}) };
        if (v === null) delete cur[d.code]; else cur[d.code] = v;
        setp(S.draft, path, cur); saveDraft(); livePreview(); } }),
      el('em', {}, 'min')))));
}
function rigidWraps(path) {
  const host = el('div', { class: 'rtable rwr' });
  const units = S.cat.choices.wrap_unit || { kg: '₹ per kg', m2: '₹ per m²', sheet: '₹ per sheet' };
  const short = { kg: 'Per kg', m2: 'Per m²', sheet: 'Per sheet' };
  function draw() {
    const rows = rigidRows(path, 'capability.rigid.wraps', 'rigid_wrap');
    if (!rows.length) { host.replaceChildren(el('p', { class: 'muted small' }, 'Tick the wrap papers you use under Factory & capability first.')); return; }
    const head = (t, k, a) => el('span', { class: 'lrow' }, t, infoBtn(`${path}.*.${k}`, a));
    host.replaceChildren(el('div', { class: 'rrow head muted small' }, el('span', {}, 'Paper'), head('GSM', 'gsm', 'wrap GSM'),
      head('Priced', 'unit', 'how the wrap is priced'), head('Rate', 'rate', 'wrap rate'), head('Time ×', 'hand_factor', 'wrapping time factor')),
    ...rows.map(r => {
      const u = ['m2', 'sheet'].includes(r.row.unit) ? r.row.unit : 'kg';
      const seg = el('div', { class: 'seg wunit', role: 'group', 'aria-label': `${r.lab}: priced` }, Object.keys(units).map(x =>
        el('button', { type: 'button', class: x === u ? 'on' : '', 'aria-pressed': String(x === u), title: units[x],
          onclick: () => { if (x !== u) { rigidPut(path, r.k, 'unit', x); draw(); } } }, short[x] || units[x])));
      const num_ = (prop, unit, aria) => el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: r.row[prop] ?? '',
        class: rowBad(path, r.k, prop), 'aria-label': `${r.lab}, ${aria}`, oninput: e => rigidPut(path, r.k, prop, numOrNull(e.target.value)) }), el('em', {}, unit));
      // per sheet: the sheet size bought (inches), e.g. 20 × 30
      const sz = u === 'sheet' ? el('div', { class: 'unit' }, el('input', { type: 'text', value: (r.row.sheet_in || [20, 30]).join('x'),
        class: rowBad(path, r.k, 'sheet_in'), 'aria-label': `${r.lab}, sheet size in inches`, placeholder: '20x30',
        onchange: e => { const p_ = e.target.value.split(/\s*[x×*]\s*/i).map(Number);
          if (p_.length === 2 && p_.every(n => n > 0)) rigidPut(path, r.k, 'sheet_in', p_); else toast('Write the sheet as width x length in inches, e.g. 20x30'); } }),
        el('em', {}, 'in'), infoBtn(`${path}.*.sheet_in`, 'sheet size')) : null;
      const rateUnit = { m2: ['₹/m²', 'rupees per square metre'], sheet: ['₹/sheet', 'rupees per sheet'], kg: ['₹/kg', 'rupees per kg'] }[u];
      return el('div', { class: 'rrow' }, el('b', {}, r.lab), num_('gsm', 'GSM', 'GSM'), seg,
        el('div', {}, num_('rate', rateUnit[0], rateUnit[1]), sz), num_('hand_factor', '×', 'wrapping time factor, blank is 1'));
    }));
  }
  draw();
  return host;
}

// ---------------------------------------------------------------- papers you stock (TAB3 item 1): GSMs per paper, own ₹/kg
function papersStocked(path) {
  const ps = () => get(S.draft, path) || {};
  const bfs = [...new Set([...Object.keys(get(S.draft, 'materials.paper_bf') || {}), ...Object.keys(ps().kraft || {})])].sort((a, b) => a - b);
  const write = (paper, bf, gsms, prices) => {
    const cur = clone(ps()) || {};
    cur.prices ||= {};
    if (paper === 'kraft') {
      (cur.kraft ||= {})[bf] = gsms;
      (cur.prices.kraft ||= {})[bf] = prices;
    } else { cur[paper] = gsms; cur.prices[paper] = prices; }
    setp(S.draft, path, cur);
    saveDraft(); livePreview();
    const w = document.getElementById('stockwarn'); if (w) w.replaceWith(stockWarnings());
  };
  const row = (title, paper, bf, base) => el('div', { class: 'psrow' }, el('b', { class: 'pst' }, title),
    gsmChips({ gsms: paper === 'kraft' ? (ps().kraft || {})[bf] || [] : ps()[paper] || [],
      prices: paper === 'kraft' ? ps().prices?.kraft?.[bf] || {} : ps().prices?.[paper] || {}, base,
      quick: KRAFT_QUICK, range: [60, 500], label: title, onChange: (g, p) => write(paper, bf, g, p) }));
  const pb = get(S.draft, 'materials.paper_bf') || {};
  return el('div', { class: 'papers' },
    el('div', { class: 'psgroup muted small' }, 'Kraft, by BF'),
    bfs.map(bf => row(`${bf} BF`, 'kraft', bf, pb[bf])),
    el('div', { class: 'psgroup muted small' }, 'Top papers'),
    row('White-top', 'white_top', null, get(S.draft, 'materials.white_top_per_kg')),
    row('Duplex', 'duplex', null, get(S.draft, 'materials.top_sheet_per_kg')),
    el('p', { class: 'muted small' }, 'A GSM\'s own ₹/kg replaces the BF price and the light-paper extra for that GSM.',
      infoBtn(`${path}.prices`, 'own price for a GSM')));
}

// grade layers whose paper isn't stocked: a warning, never a block (mirrors pricing.stock_warnings)
function stockWarnings() {
  const ps = get(S.draft, 'materials.papers_stocked');
  const box = el('div', { id: 'stockwarn' });
  if (!ps || typeof ps !== 'object') return box;
  const grades = get(S.draft, 'materials.grades') || {}, plies = plyMade(), white = (get(S.draft, 'capability.board_colours') || ['kraft', 'white']).includes('white');
  const out = [];
  for (const [key, g] of Object.entries(grades)) {
    if (!g || g.offered === false || g.top_gsm == null) continue;
    const top = g.top_paper || 'kraft', title = layup(g, 3) + ' GSM';
    const papers = [[top === 'kraft' ? 'kraft' : top, g.top_bf, g.top_gsm, 'top liner']];
    if (white && top === 'kraft') papers.push(['white_top', g.top_bf, g.top_gsm, 'top liner (white board)']);
    papers.push(['kraft', g.medium_bf, g.medium_gsm, 'flute paper'], ['kraft', g.inner_bf, g.inner_gsm, 'inner liner']);
    if (plies.some(p => p >= 5)) papers.push(['kraft', midVal(g, 'middle', 'bf'), midVal(g, 'middle', 'gsm'), 'middle liner']);
    if (plies.some(p => p >= 7)) papers.push(['kraft', midVal(g, 'middle2', 'bf'), midVal(g, 'middle2', 'gsm'), '2nd middle liner']);
    for (const [paper, bf, gsm, layer] of papers) {
      if (gsm === '' || gsm == null) continue;
      const have = paper === 'kraft' ? (ps.kraft || {})[String(Number(bf))] || [] : ps[paper] || [];
      const what = `${gsm} GSM ${paper === 'kraft' ? bf + ' BF kraft' : paper === 'duplex' ? 'duplex' : 'white-top'}`;
      if (!have.map(Number).includes(Number(gsm))) {
        const k = `${title}|${what}`, hit_ = out.find(x => x.k === k);
        hit_ ? hit_.layers.push(layer) : out.push({ k, title, what, layers: [layer] });
      }
    }
  }
  const lines = out.map(x => `${x.title} uses ${x.what} (${x.layers.join(', ')})`);
  if (out.length) box.append(el('div', { class: 'gnote warn', role: 'note' }, el('span', {}, el('b', {}, 'Not in your stocked papers: '),
    lines.slice(0, 4).join('; ') + (lines.length > 4 ? `; +${lines.length - 4} more` : '') + '. Quotes still price; add the GSM under Papers you stock or change the grade.')));
  return box;
}

// ---------------------------------------------------------------- wall construction (TAB3 item 2): explicit combination ticks
// Single wall = 3-ply, double = 5-ply, triple = 7-ply; plies and flutes are written out from the ticks (pricing.full_rate_card).
const comboPly = c => (S.cat.combo_ply || {})[c] || (2 * c.length + 1);
function comboTicks(path, label) {
  const cur = new Set(get(S.draft, path) || []);
  const ticks = S.cat.combo_ticks || { single: ['A', 'B', 'C', 'E', 'F'], double: ['BC', 'EB', 'AC', 'AB', 'BE', 'BB'], triple: ['ABC', 'BBC'] };
  const listed = new Set(Object.values(ticks).flat());
  const legacy = [...cur].filter(c => !listed.has(c));          // an old card's other combinations (e.g. 7-ply BCC)
  const set = (c, on) => {
    on ? cur.add(c) : cur.delete(c);
    const order = Object.keys(S.cat.combo_ply || {});
    const list = [...cur].sort((a, b) => order.indexOf(a) - order.indexOf(b));
    setp(S.draft, path, list);
    setp(S.draft, 'capability.plies', [...new Set(list.map(comboPly))].sort((a, b) => a - b));
    setp(S.draft, 'capability.flutes', ['E', 'B', 'C', 'A', 'F'].filter(f => list.some(x => x.includes(f))));
    saveDraft(); livePreview(); render();
  };
  const group = (title, ply, list) => el('div', { class: 'cgroup' }, el('div', { class: 'cgt muted small' }, title, ply ? el('span', {}, ` · ${ply}-ply`) : null),
    el('div', { class: 'chips tick', role: 'group', 'aria-label': `${title} combinations` }, list.map(c => el('button', { type: 'button', class: 'chip' + (cur.has(c) ? ' on' : ''),
      'aria-pressed': String(cur.has(c)), 'data-k': c, onclick: () => set(c, !cur.has(c)) }, ply ? (c === 'E' || c === 'F' ? `${c} (micro)` : c) : `${c} · ${comboPly(c)}-ply`))));   // C14: E and F are micro-flute
  return el('div', { class: 'combos' }, group('Single wall', 3, ticks.single), group('Double wall', 5, ticks.double), group('Triple wall', 7, ticks.triple),
    legacy.length ? group('Also on your card', null, legacy) : null,
    !cur.size ? el('div', { class: 'help gmsg' }, 'Tick at least one, or your flute board can\'t be quoted.') : null);
}
// board thickness rows: one per ticked combination; 7/9-ply rows for the old 7/9-ply codes (catalog.caliper_rows)
function caliperKeys() {
  const out = new Set();
  for (const c of get(S.draft, 'capability.flute_combos') || []) {
    const p = comboPly(c);
    if (p <= 5) out.add(c); else if (p === 7 && (c === 'ABC' || c === 'BBC')) out.add(c); else out.add(`ply_${p}`);
  }
  return out;
}

// ---------------------------------------------------------------- MOQ-wise margin (TAB3 item 8): optional quantity slabs
// quantity slabs: [{min_qty, <val>}], the row with the largest "from" at or below the quantity wins; empty = the one rate
// corrugation has one input, this ladder: its first row is from 1 box, so every order has a rate (fixedFirst)
const SLAB_CFG = {
  margin: { val: 'margin_pct', unit: '%', head: 'Margin', base: 'commercial.margin_pct', info: 'commercial.margin_by_qty[]',
    below: (q, b) => `Below ${q} boxes: your margin of ${b}%.`, first: 5000 },
  corr: { val: 'per_kg', unit: '₹/kg', head: 'Corrugation', info: 'making.corrugation_by_qty[]', fixedFirst: true, first: 5000 },
};
function marginSlabs(path) { return qtySlabs(path, SLAB_CFG.margin); }
function qtySlabs(path, c) {
  const host = el('div', { class: 'slabs' });
  const rows = () => get(S.draft, path) || [];
  const below = () => { if (!c.below) return ''; const m = Math.min(...rows().map(r => Number(r.min_qty) || Infinity)); return m > 1 && m < Infinity ? c.below(num(m), num(get(S.draft, c.base))) : ''; };
  let note = null;                                   // the "Below N boxes" line follows typing without a redraw (keeps focus)
  const save = redraw => { saveDraft(); livePreview(); if (redraw) draw(); else if (note) note.textContent = below(); };
  function draw() {
    const list = rows();
    note = list.length ? el('div', { class: 'help' }, below()) : null;
    host.replaceChildren(...[
      list.length ? el('div', { class: 'slrow head muted small' }, el('span', { class: 'lrow' }, 'From', infoBtn(`${c.info}.min_qty`, 'from quantity')),
        el('span', { class: 'lrow' }, c.head, infoBtn(`${c.info}.${c.val}`, `${c.head.toLowerCase()} at that quantity`)), el('span')) : null,
      ...list.map((r, i) => el('div', { class: 'slrow' },
        c.fixedFirst && i === 0
          ? el('div', { class: 'unit' }, el('input', { type: 'number', value: 1, disabled: true, 'aria-label': 'Slab 1, from boxes' }), el('em', {}, 'boxes'))
          : el('div', { class: 'unit' }, el('input', { type: 'number', min: 1, step: 1, value: r.min_qty ?? '', 'aria-label': `Slab ${i + 1}, from boxes`, class: cellBad(`${path}.${i}`),
              oninput: e => { r.min_qty = numOrNull(e.target.value); save(); } }), el('em', {}, 'boxes')),
        el('div', { class: 'unit' }, el('input', { type: 'number', min: 0, step: 'any', value: r[c.val] ?? '', 'aria-label': `Slab ${i + 1}, ${c.head.toLowerCase()} ${c.unit}`, class: cellBad(`${path}.${i}`),
          oninput: e => { r[c.val] = numOrNull(e.target.value); save(); } }), el('em', {}, c.unit)),
        c.fixedFirst && i === 0 ? el('span') :
          el('button', { type: 'button', class: 'btn ghost sm', 'aria-label': `Remove slab ${i + 1}`, onclick: () => { list.splice(i, 1); setp(S.draft, path, list); save(true); } }, 'Remove'))),
      note,
      el('button', { type: 'button', class: 'btn line sm', onclick: () => {
        const last = list[list.length - 1];
        setp(S.draft, path, [...list, { min_qty: last ? Number(last.min_qty || 1000) * 2 : c.first, [c.val]: c.base ? Number(get(S.draft, c.base)) || 0 : Number(last?.[c.val]) || 0 }]); save(true);
      } }, '+ Add a quantity slab')].filter(Boolean));
  }
  draw();
  return host;
}

// ---------------------------------------------------------------- other charges: name, basis, ₹ (margin applies)
function otherCharges(path) {
  const rows = () => get(S.draft, path) || [];
  const host = el('div', { class: 'others' });
  const save = (redraw) => { saveDraft(); livePreview(); if (redraw) draw(); };
  function draw() {
    const list = rows();
    host.replaceChildren(...[             // replaceChildren would print a null as "null"
      list.length ? el('div', { class: 'orow head' }, ...[['Name', 'name', 'charge name'], ['Charged', 'basis', 'how it is charged'], ['Amount', 'inr', 'charge amount']]
        .map(([t, k, a]) => el('span', { class: 'lrow' }, t, infoBtn(`other_charges[].${k}`, a))), el('span')) : null,
      ...list.map((c, i) => el('div', { class: 'orow' },
        el('input', { type: 'text', value: c.name ?? '', placeholder: 'e.g. Misc', 'aria-label': `Charge ${i + 1} name`,
          oninput: e => { c.name = e.target.value; save(); } }),
        el('select', { 'aria-label': `Charge ${i + 1} basis`, onchange: e => { c.basis = e.target.value; save(true); } },
          Object.entries(BASIS()).map(([k, t]) => el('option', { value: k, selected: c.basis === k }, t))),
        el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: c.inr ?? '', 'aria-label': `Charge ${i + 1}, rupees`, class: cellBad(`other_charges.${i}`),
          oninput: e => { c.inr = numOrNull(e.target.value); save(); } }), el('em', {}, c.basis === 'pct' ? '%' : '₹')),
        el('button', { type: 'button', class: 'btn ghost sm', 'aria-label': `Remove charge ${i + 1}`,
          onclick: () => { list.splice(i, 1); setp(S.draft, path, list); save(true); } }, 'Remove'),
        /freight|cartage|transport/i.test(c.name || '') ? el('div', { class: 'help onote' }, 'Inward freight on bought sheets has its own rate under Board and paper. Keep this row only if it is a different cost.') : null)),
      el('button', { type: 'button', class: 'btn line sm', onclick: () => {
        setp(S.draft, path, [...rows(), { name: '', basis: 'box', inr: 0 }]); save(true);
      } }, '+ Add a charge')].filter(Boolean));
  }
  draw();
  return host;
}

// ---------------------------------------------------------------- board grades (any number; the first four keep their names)
const GRADE_LAYERS = [['top', 'Top liner', 'liner'], ['medium', 'Flute paper', null], ['inner', 'Inner liner', 'liner']];
// 5- and 7-ply middle liners (shown only when the factory runs them). A blank one prices as the layer it falls back
// to (middle: the inner liner; 2nd middle: the middle liner), the engine's rule (pricing.grade_layers).
const GRADE_MIDDLE = [['middle', 'Middle liner'], ['middle2', '2nd middle liner']];
const midVal = (g, layer, what) => g[`${layer}_${what}`] ?? (layer === 'middle2' ? midVal(g, 'middle', what)
  : g[`inner_${what}`] ?? g[`liner_${what}`] ?? '');
// the layup at a ply, outside to inside: "150/120/120/120/150"
function layup(g, ply, what = 'gsm') {
  const lin = (l) => (l === 'top' || l === 'inner') ? (g[`${l}_${what}`] ?? g[`liner_${what}`] ?? '–') : (midVal(g, l, what) || '–');
  const liners = ply >= 9 ? ['top', 'middle', 'middle2', 'middle2', 'inner'] : ply >= 7 ? ['top', 'middle', 'middle2', 'inner']
    : ply >= 5 ? ['top', 'middle', 'inner'] : ['top', 'inner'];
  return liners.map(lin).join(`/${g[`medium_${what}`] ?? '–'}/`);
}
const plyMade = () => (get(S.draft, 'capability.plies') || []).map(Number);

// Board grades (8 Dec): one table per ply the factory makes (3-ply; "5-ply and up"). A grade's 5-ply papers may
// differ from its 3-ply ones (stored in the grade's `ply5`, blank = the 3-ply paper: pricing.grade_at). Each table
// has one Liner column (top = inner) unless "Inner liner differs" is ticked, and its flute paper typed once unless
// "Flute paper differs by grade" is ticked. Beside each row, the board it makes (POST …/grades/check).
const G5 = ['top_gsm', 'top_bf', 'medium_gsm', 'medium_bf', 'inner_gsm', 'inner_bf', 'medium2_gsm', 'medium2_bf'];   // + 2nd flute (5-ply up)
function gradeAt(g, ply) {                                    // pricing.grade_at + the old liner_ fallback
  const b = { ...g };
  for (const w of ['gsm', 'bf']) for (const l of ['top', 'inner']) if (b[`${l}_${w}`] == null && b[`liner_${w}`] != null) b[`${l}_${w}`] = b[`liner_${w}`];
  if (ply >= 5 && g.ply5) for (const k of G5) if (g.ply5[k] != null) b[k] = g.ply5[k];
  return b;
}
const gradeCheck = debounce(async () => {
  const sig = JSON.stringify([S.draft.materials, S.draft.capability?.plies]);
  if (S.gradeCheckSig === sig) return;
  try { S.gradeCheck = await req('POST', `/api/makers/${S.id}/grades/check`, { data: S.draft }); S.gradeCheckSig = sig; }
  catch { return; }
  paintGradeCheck();
}, 300);
function paintGradeCheck() {
  const c = S.gradeCheck;
  document.querySelectorAll('[data-gchk]').forEach(td => {
    const [k, p] = td.dataset.gchk.split(' ');
    const r = c?.grades?.[k]?.[p];
    td.replaceChildren(...(r ? [el('b', {}, `${num(r.gsm)} GSM`), el('span', {}, `burst ${r.burst} · holds ~${num(Math.round(r.holds_kg))} kg`), el('span', {}, `₹${num(r.inr_m2)}/m² of paper`)]
      : [el('span', { class: 'muted' }, '–')]));
    td.title = r ? `Papers ${r.layup}. Burst in kg/cm² (trade rule); holds = product weight a 300 × 200 × 200 mm box of it carries; ₹/m² = paper and starch.` : '';
  });
  const host = document.getElementById('gorder');
  if (host) host.replaceWith(gradeOrderNote());
}
// named grades should rise in strength: Standard the weakest, Extra heavy-duty the strongest
function gradeOrderNote() {
  const o = S.gradeCheck?.order || {};
  const bad = Object.entries(o).flatMap(([p, l]) => l.map(x => ({ ...x, ply: p })));
  if (!bad.length) return el('div', { id: 'gorder', hidden: true });
  const nm = k => gradeName(k);
  return el('div', { id: 'gorder', class: 'gnote warn', role: 'note' },
    el('span', {}, bad.slice(0, 2).map(x => `${nm(x.grade)} is weaker than ${nm(x.weaker_than)} at ${x.ply}-ply.`).join(' '),
      ' Brands pick by these names, so they should rise in strength.'),
    el('button', { type: 'button', class: 'btn ghost sm', onclick: sortGrades }, 'Sort by strength'));
}
const gradeName = k => (get(S.draft, `materials.grades.${k}`) || {}).label
  || (FIXED_GRADES.includes(k) ? k.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase()) : k);
// swap the papers of the four named grades so they rise in burst (at the first ply that is out of order); names stay
function sortGrades() {
  const gr = get(S.draft, 'materials.grades') || {}, c = S.gradeCheck?.grades || {};
  const p = Object.keys(S.gradeCheck?.order || {})[0] || '3';
  const keys = FIXED_GRADES.filter(k => gr[k] && c[k]?.[p]);
  const sorted = [...keys].sort((a, b) => c[a][p].burst - c[b][p].burst);
  const papers = sorted.map(k => { const { label, offered, ...rest } = gr[k]; return rest; });
  keys.forEach((k, i) => { const { label, offered } = gr[k]; gr[k] = { ...papers[i], ...(label != null ? { label } : {}), ...(offered != null ? { offered } : {}) }; });
  S.gradeCheckSig = null; saveDraft(); livePreview(); render();
}

// C4: Paper by BF as chips the factory adds and removes. The list is saved whole (materials.paper_bf_whole), so a BF
// removed stays removed; a grade still using it prices at the next BF up and says so.
function paperBfEditor(path, val) {
  const tab = { ...(val || {}) };
  const save = t => { setp(S.draft, path, t); setp(S.draft, 'materials.paper_bf_whole', true); saveDraft(); livePreview(); };
  const used = new Set();
  Object.values(get(S.draft, 'materials.grades') || {}).forEach(g => {
    if (g && g.offered !== false) ['top_bf', 'medium_bf', 'inner_bf', 'middle_bf', 'middle2_bf'].forEach(k => { if (g[k] != null) used.add(String(g[k])); });
  });
  const bfs = Object.keys(tab).sort((x, y) => x - y);
  const cells = bfs.map(bf => el('label', { class: 'bfcell' },
    el('span', {}, `${bf} BF `, bfs.length > 1 ? el('button', { type: 'button', class: 'linkbtn', 'aria-label': `Remove ${bf} BF`, title: 'Remove this BF',
      onclick: e => { e.preventDefault(); const t = { ...tab }; delete t[bf]; save(t); render(); } }, '×') : null),
    el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: tab[bf] ?? '', 'aria-label': `${bf} BF kraft, rupees per kg of paper`, class: cellBad(`${path}.${bf}`),
      oninput: e => { const t = { ...(get(S.draft, path) || {}) }; t[bf] = numOrNull(e.target.value); save(t); } }),
      el('em', {}, '₹/kg paper'))));
  const add = el('input', { type: 'number', min: 10, max: 45, step: 1, placeholder: 'BF', 'aria-label': 'BF to add', style: { width: '5em' } });
  const addBtn = el('button', { type: 'button', class: 'chip', onclick: () => {
    const b = Math.round(Number(add.value));
    if (!(b >= 10 && b <= 45)) { toast('BF between 10 and 45'); return; }
    if (tab[b] != null) { toast(`${b} BF is already listed`); return; }
    save({ ...tab, [b]: null }); render();
  } }, '+ Add BF');
  const missing = [...used].filter(b => !(b in tab)).sort((x, y) => x - y);
  const next = b => { const up = bfs.filter(x => Number(x) >= Number(b)); return up.length ? up[0] : bfs[bfs.length - 1]; };
  return el('div', {}, el('div', { class: 'bfgrid' }, cells),
    el('div', { class: 'chips', style: { marginTop: '6px' } }, add, addBtn),
    missing.length ? el('p', { class: 'muted small warn' }, missing.map(b => `${b} BF in your grades is priced at your ${next(b)} BF rate`).join('; ') + '. Add it, or change the grade.') : null);
}

function gradesSheet(path) {
  const grades = get(S.draft, path) || {};
  const keys = [...FIXED_GRADES.filter(k => grades[k]), ...Object.keys(grades).filter(k => !FIXED_GRADES.includes(k))];
  const plies = plyMade();
  const tables = [...(plies.includes(3) || !plies.some(p => p >= 5) ? [3] : []), ...(plies.some(p => p >= 5) ? [5] : [])];
  const big = Math.max(...plies, 3);
  S.gradeUi = S.gradeUi || {};
  const name = (key, i) => (grades[key] || {}).label || (FIXED_GRADES.includes(key)
    ? key.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase()) : `Grade ${i + 1}`);
  const stocked = (g, layer, bf) => {
    const paper = layer === 'top' && (g.top_paper || 'kraft') !== 'kraft' ? g.top_paper : 'kraft';
    const ps = get(S.draft, 'materials.papers_stocked') || {};
    return (paper === 'kraft' ? (ps.kraft || {})[String(Number(bf))] : ps[paper]) || [];
  };
  const done = () => { saveDraft(); livePreview(); gradeCheck(); const w = document.getElementById('stockwarn'); if (w) w.replaceWith(stockWarnings()); };
  // write one paper field of a grade at a ply: 3-ply on the grade, 5-ply in its ply5 (middle liners on the grade)
  const write = (key, ply, field, v) => {
    const g = get(S.draft, `${path}.${key}`) || {};
    for (const w of ['gsm', 'bf']) for (const l of ['top', 'inner'])        // an old card's liner_ written out
      if (g[`${l}_${w}`] == null && g[`liner_${w}`] != null) g[`${l}_${w}`] = g[`liner_${w}`];
    if (ply >= 5 && G5.includes(field)) {
      g.ply5 = { ...(g.ply5 || {}) };
      if (v == null || v === g[field]) delete g.ply5[field]; else g.ply5[field] = v;
      if (!Object.keys(g.ply5).length) delete g.ply5;
    } else g[field] = v;
    setp(S.draft, `${path}.${key}`, g);
  };
  const addGrade = () => {
    let n = 1;
    while (grades[`custom_${n}`]) n++;
    const base = grades.standard || {};
    const g = { top_paper: base.top_paper || 'kraft' };
    const b3 = gradeAt(base, 3);
    for (const k of G5) g[k] = b3[k] ?? null;
    for (const [layer] of GRADE_MIDDLE) for (const what of ['gsm', 'bf']) if (base[`${layer}_${what}`] != null) g[`${layer}_${what}`] = base[`${layer}_${what}`];
    if (base.ply5) g.ply5 = { ...base.ply5 };
    setp(S.draft, `${path}.custom_${n}`, g);
    done(); render();
  };
  const remove = key => { delete get(S.draft, path)[key]; done(); render(); };

  const sheet = ply => {
    const at = key => gradeAt(grades[key] || {}, ply);
    const ui = S.gradeUi[ply] = S.gradeUi[ply] || {
      inner: keys.some(k => { const g = at(k); return g.top_gsm !== g.inner_gsm || g.top_bf !== g.inner_bf; }),
      flute: keys.some(k => at(k).medium_gsm !== at(keys[0]).medium_gsm || at(k).medium_bf !== at(keys[0]).medium_bf),
      flute2: ply >= 5 && keys.some(k => at(k).medium2_gsm != null || at(k).medium2_bf != null) };
    const mids = ply >= 5 ? GRADE_MIDDLE.filter(([l]) => l === 'middle' || big >= 7) : [];
    const first = ply === tables[0];
    // a paper cell: GSM or BF of one layer. `also` = fields written with it (the liner column: top and inner)
    const cell = (key, i, layer, what, title, also = []) => {
      const g = at(key), mid = layer.startsWith('middle');
      const own = (l, w) => g[`${l}_${w}`] ?? (l === 'medium2' ? g[`medium_${w}`] : null);   // 2nd flute blank = the flute paper
      const value = mid ? midVal(grades[key] || {}, layer, what) : own(layer, what) ?? '';
      const dl = what === 'gsm' ? el('datalist', { id: `dl${ply}-${key}-${layer}` }, stocked(g, layer, own(layer, 'bf')).map(x => el('option', { value: x }))) : null;
      const f = `${layer}_${what}`;
      return el('td', { class: 'num' + (what === 'gsm' ? ' gfirst' : '') },
        el('input', { type: 'number', step: 'any', min: what === 'gsm' ? 60 : 10, max: what === 'gsm' ? 500 : 45, inputmode: 'decimal',
          value, placeholder: what === 'gsm' ? 'GSM' : 'BF', ...(dl ? { list: dl.id } : {}),
          class: cellBad(`${path}.${key}.${f}`) || cellBad(`${path}.${key}.ply5.${f}`) || cellBad(`${path}.${key}`),
          'aria-label': `${name(key, i)}, ${ply === 3 ? '3-ply' : '5-ply'} ${title} ${what.toUpperCase()}`,
          oninput: e => {
            const v = numOrNull(e.target.value);
            if (mid) {                                  // shown fallbacks written out so the others stay as seen
              const gg = get(S.draft, `${path}.${key}`) || {};
              for (const [l] of GRADE_MIDDLE) for (const w of ['gsm', 'bf']) if (gg[`${l}_${w}`] == null && midVal(gg, l, w) !== '') gg[`${l}_${w}`] = Number(midVal(gg, l, w));
              gg[f] = v; setp(S.draft, `${path}.${key}`, gg);
            } else for (const ff of [f, ...also.map(l => `${l}_${what}`)]) write(key, ply, ff, v);
            done();
          } }), dl);
    };
    const pair = (key, i, layer, title, also) => ['gsm', 'bf'].map(w => cell(key, i, layer, w, title, also));
    // outside to inside, as the board is built: liner, 1st flute, middle liner, 2nd flute, (2nd middle), inner liner
    const midCols = mids.map(([l, t]) => [l === 'middle' && big >= 7 && !plies.includes(5) ? 'Middle liner (7-ply)' : t, (k, i) => pair(k, i, l, t.toLowerCase())]);
    const cols = [[ui.inner ? 'Top liner' : 'Liner', (k, i) => pair(k, i, 'top', ui.inner ? 'top liner' : 'liner', ui.inner ? [] : ['inner'])],
      ...(ui.flute ? [[ui.flute2 ? '1st flute paper' : 'Flute paper', (k, i) => pair(k, i, 'medium', ui.flute2 ? '1st flute paper' : 'flute paper')]] : []),
      ...midCols.slice(0, 1),
      ...(ui.flute2 ? [['2nd flute paper', (k, i) => pair(k, i, 'medium2', '2nd flute paper')]] : []),
      ...midCols.slice(1),
      ...(ui.inner ? [['Inner liner', (k, i) => pair(k, i, 'inner', 'inner liner')]] : [])];
    // the flute paper once for the table: typing it writes every grade's flute paper at this ply
    const f0 = at(keys[0] || 'standard');
    const shared = what => el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: what === 'gsm' ? 60 : 10, max: what === 'gsm' ? 500 : 45,
      value: f0[`medium_${what}`] ?? '', 'aria-label': `${ply === 3 ? '3-ply' : '5-ply'} flute paper ${what.toUpperCase()}, every grade`,
      class: keys.some(k => S.errPaths.includes(`${path}.${k}.medium_${what}`) || S.errPaths.includes(`${path}.${k}.ply5.medium_${what}`)) ? 'bad' : null,
      oninput: e => { const v = numOrNull(e.target.value); keys.forEach(k => write(k, ply, `medium_${what}`, v)); done(); } }), el('em', {}, what.toUpperCase()));
    const toggle = (k, t) => el('label', { class: 'toggle small' }, el('input', { type: 'checkbox', checked: ui[k],
      onchange: e => {
        ui[k] = e.target.checked;
        if (!e.target.checked) for (const key of keys) {     // back to one value: the first grade's flute / top = inner
          const g = at(key);
          if (k === 'inner') for (const w of ['gsm', 'bf']) write(key, ply, `inner_${w}`, g[`top_${w}`]);
          else if (k === 'flute2') for (const w of ['gsm', 'bf']) write(key, ply, `medium2_${w}`, null);   // = the flute paper
          else for (const w of ['gsm', 'bf']) write(key, ply, `medium_${w}`, f0[`medium_${w}`]);
        }
        done(); render();
      } }), t);
    // the BS the factory sells each grade at (blank = our estimate in "Board it makes"); a lead's BS picks the grade by it
    const bsPlies = ply === 3 ? [3] : [5, 7].filter(p => plies.includes(p));
    const rows = keys.map((key, i) => {
      const g = grades[key] || {};
      return el('tr', { class: g.offered === false ? 'off' : '' },
        el('th', { scope: 'row', class: 'gname' }, name(key, i)),
        first ? el('td', {}, el('select', { 'aria-label': `${name(key, i)}, top paper`,
          onchange: e => { write(key, 3, 'top_paper', e.target.value); done(); } },
          Object.entries(S.cat.choices.top_paper).map(([k, t]) => el('option', { value: k, selected: (g.top_paper || 'kraft') === k }, t)))) : null,
        ...cols.flatMap(([, f]) => f(key, i)),
        ...bsPlies.map(p => el('td', { class: 'num gfirst' }, el('input', { type: 'number', step: 'any', min: 1, max: 60, inputmode: 'decimal',
          value: (g.bs || {})[p] ?? '', placeholder: 'BS', class: cellBad(`${path}.${key}.bs.${p}`),
          'aria-label': `${name(key, i)}, bursting strength at ${p}-ply, kg per cm²`,
          oninput: e => { const gg = get(S.draft, `${path}.${key}`) || {}; const bs = { ...(gg.bs || {}) }; const v = numOrNull(e.target.value);
            if (v == null) delete bs[p]; else bs[p] = v; gg.bs = Object.keys(bs).length ? bs : null; setp(S.draft, `${path}.${key}`, gg); done(); } }))),
        el('td', { class: 'gchk', 'data-gchk': `${key} ${ply}` }),
        first ? el('td', { class: 'gcheck' }, el('input', { type: 'checkbox', checked: g.offered !== false, 'aria-label': `Offer ${name(key, i)} to brands`,
          onchange: e => { write(key, 3, 'offered', e.target.checked); done(); render(); } })) : null,
        first ? el('td', {}, FIXED_GRADES.includes(key) ? null : el('button', { type: 'button', class: 'btn ghost sm', 'aria-label': `Remove ${name(key, i)}`, onclick: () => remove(key) }, 'Remove')) : null);
    });
    const title = ply === 3 ? '3-ply' : big > 5 ? (plies.includes(5) ? '5-ply and up' : `${big}-ply`) : '5-ply';
    return el('div', { class: 'gply' },
      el('div', { class: 'gplyhead' }, el('b', {}, title),
        ply >= 5 ? el('span', { class: 'muted small' }, ' Starts as your 3-ply papers; change any paper you run differently on 5-ply.') : null),
      el('div', { class: 'gopts' },
        ui.flute ? null : el('div', { class: 'gflute' }, el('span', {}, ui.flute2 ? '1st flute paper, every grade' : 'Flute paper, every grade'), shared('gsm'), shared('bf'),
          infoBtn(`${path}.standard.medium_gsm`, 'Flute paper GSM and BF')),
        toggle('flute', 'Flute paper differs by grade'), ply >= 5 ? toggle('flute2', '2nd flute runs a different paper') : null,
        toggle('inner', 'Inner liner differs from top')),
      el('div', { class: 'gtwrap' }, el('table', { class: 'gtable gedit-table' },
        el('thead', {},
          el('tr', {}, el('th', { rowspan: 2 }, 'Grade'), first ? el('th', { rowspan: 2 }, 'Top paper') : null,
            cols.map(([t]) => el('th', { colspan: 2, class: 'gfirst' }, t)),
            bsPlies.map(p => el('th', { rowspan: 2, class: 'gfirst' }, bsPlies.length > 1 ? `Your BS ${p}-ply` : 'Your BS', infoBtn(`${path}.standard.bs`, 'Bursting strength'))),
            el('th', { rowspan: 2, class: 'gfirst' }, 'Board it makes', infoBtn(`${path}.standard.check`, 'Board it makes')),
            first ? el('th', { rowspan: 2 }, 'Offered', infoBtn(`${path}.standard.offered`, 'Offered')) : null, first ? el('th', { rowspan: 2 }) : null),
          el('tr', {}, cols.flatMap(() => [el('th', { class: 'num gfirst' }, 'GSM'), el('th', { class: 'num' }, 'BF')]))),
        el('tbody', {}, rows))));
  };
  const node = el('div', { class: 'gsheet' }, gradeOrderNote(), stockWarnings(), ...tables.map(sheet),
    el('button', { type: 'button', class: 'btn line sm', onclick: addGrade }, '+ Add a grade'));
  setTimeout(() => { paintGradeCheck(); gradeCheck(); }, 0);
  return node;
}

// ---------------------------------------------------------------- operations
const opName = k => (S.cat.operations.find(o => o.key === k) || {}).label || k;

// Factory & capability: the on/off switches of a section's operations (slotting and joints in the Corrugated tab,
// cutting and extras for every box type). Switches in a hidden tab keep their value.
function opsToggles(keys) {
  const ops = S.draft.operations || {};
  return el('div', { class: 'ops optoggles wide' }, S.cat.operations.filter(o => !keys || keys.includes(o.key)).map(o => {
    const on = !!ops[o.key]?.offered;
    return el('label', { class: 'opcard optoggle' + (on ? ' on' : '') },
      el('input', { type: 'checkbox', checked: on, 'aria-label': `We do ${o.label}`,
        onchange: e => { setp(S.draft, `operations.${o.key}.offered`, e.target.checked); saveDraft(); livePreview(); render(); } }),
      el('span', {}, el('span', { class: 'lrow' }, el('b', {}, o.label), infoBtn(`operations.${o.key}.offered`, o.label)),
        el('span', { class: 'muted small' }, ' ', o.what, ' Used for: ', o.used_for, '.')));
  }));
}

// an operation's rate inputs: a cutting run's per-kg rate is part of its run field (per sheets or per kg)
const opFields = o => o.fields.filter(([k]) => !(CUT_OPS.includes(o.key) && k === 'per_kg'));
function opsRates(keys) {
  // only the operations the factory's ticked designs imply (catalog.op_card_shown), each open with its "I run this"
  // switch; its rates show while it is on. Operations no design needs are not asked (their values are kept).
  const ops = S.draft.operations || {}, need = impliedOps();
  const toggle = (o, v) => { setp(S.draft, `operations.${o.key}.offered`, v); saveDraft(); livePreview(); render(); };
  const list = S.cat.operations.filter(o => (!keys || keys.includes(o.key)) && need.has(o.key));
  if (!list.length) return null;
  return el('div', { class: 'ops wide' }, list.map(o => {
    const on = !!ops[o.key]?.offered;
    const fields = on ? opFields(o).filter(([k]) => !S.essSkip.has(`operations.${o.key}.${k}`)) : [];
    return el('div', { class: 'opcard' + (on ? ' on' : ' offop') },
      el('div', { class: 'ophead' }, el('b', {}, o.label),
        on && o.placeholder ? el('span', { class: 'badge warn', title: 'No public Indian rate was found. The default is our estimate.' }, 'Estimate, please confirm') : null,
        el('label', { class: 'toggle small opswitch', title: on ? 'Untick if you stop running this' : 'Tick if you run this' },
          el('input', { type: 'checkbox', checked: on, onchange: e => toggle(o, e.target.checked) }), 'I run this'),
        infoBtn(`operations.${o.key}.offered`, `I run ${o.label.toLowerCase()}`)),
      !on ? el('div', { class: 'muted small' }, `Your designs use it. Tick "I run this" to give its rate; until then quotes needing it don't reach you.`)
        : fields.length ? el('div', { class: 'formgrid' }, fields.map(([k, lab, unit]) => fieldInput(`operations.${o.key}.${k}`, lab, unit, '')))
          : el('div', { class: 'muted small' }, 'Its rate is under Essentials.'));
  }));
}

// ---------------------------------------------------------------- wastage (applied per box route)
// Wastage (7 Dec 2026): simple only. One % on the board, plus its own % for print and for finishing (blank: the
// board's sheets for print, the print sheets for finishing). The server saves mode "flat" on every publish.
function wastageBlock() {
  return el('div', { class: 'wide wastage' },
    el('div', { class: 'formgrid three' },
      fieldInput('materials.wastage_pct', 'Board wastage', '%',
        'Board sheets spoiled in set-up and running, on every job. Edge trim is set under Blank and sheet sizes, so leave it out here'),
      fieldInput('materials.print_wastage_pct', 'Print wastage', '%',
        'Running loss on print runs. Blank: print on the same sheets as the board'),
      fieldInput('materials.finish_wastage_pct', 'Finishing wastage', '%',
        'Running loss on lamination, varnish, UV, foil and other finishing. Blank: the same sheets as print')));
}

// ---------------------------------------------------------------- designs
const famLabel = k => (S.cat.families.find(f => f.key === k) || {}).label || k;
const codeLabel = c => (/^\d/.test(c) ? `FEFCO ${c}` : c);
const designByCode = c => S.cat.designs.find(d => d.code === String(c));

// Can this factory make the design with the operations switched on in the draft? The server's answer
// (GET /api/makers/<id>/designs) is used while the draft's operations match what is published.
function canMake(d) {
  if (isRigid(d)) return { ok: true, why: '' };             // rigid boxes are cut and wrapped by hand or a line, no die or slotter
  const draftOps = S.draft.operations || {};
  if (S.serverDesigns && JSON.stringify(draftOps) === JSON.stringify(S.server.data.operations || {})) {
    for (const f of S.serverDesigns.families || []) {
      const s = (f.designs || []).find(x => x.code === d.code);
      if (s) return { ok: s.can_make !== false, why: s.why || '' };
    }
  }
  const on = k => !!draftOps[k]?.offered;
  const dieRoutes = ['die_cut', 'rotary_die', 'digital_cut'];
  if (!(d.cut === 'slotter' ? on('slot_crease') || dieRoutes.some(on) : dieRoutes.some(on)))
    return { ok: false, why: d.cut === 'slotter' ? 'Needs slotting or die-cutting' : 'Needs die-cutting (flat, rotary or digital)' };
  const joint = S.cat.joint_ops[d.joint] || [];
  if (joint.length && !joint.some(on)) return { ok: false, why: `Needs ${joint.map(k => opName(k).toLowerCase()).join(' or ')}` };
  if (d.family === 'insert' && !S.draft.capability?.inserts) return { ok: false, why: 'Switch on partitions and inserts' };
  return { ok: true, why: '' };
}

// Designs are ticked per box type (capability.designs_by_material): corrugated lists what can be made on corrugated
// board; carton lists card designs, plus on-flute (litho-lam) ones when the factory laminates onto flute
// (pricing.split_designs / design_material). capability.designs stays the union, for older readers.
// Rigid designs have their own list (designs_by_material.rigid; missing = all of them). It is written on its own and
// never changes the folded lists, capability.designs or the box styles.
const DESIGN_MATS = ['corrugated', 'carton'];
const MAT_TITLE = { corrugated: 'Corrugated designs you make', carton: 'Carton designs you make', rigid: 'Rigid designs you make' };
const isRigid = d => (d.materials || []).includes('rigid');
// Parcel designs are never mono carton, even on flute: a courier outer, mailer, lid and base or insert stays off the carton tab.
const CARTON_NOT_ON_FLUTE = new Set(['shipping', 'mailer', 'lidbase', 'insert']);
function makeableIn(d, mat) {
  const m = d.materials || ['corrugated', 'litholam'];
  if (mat === 'rigid') return m.includes('rigid');
  if (mat === 'corrugated') return m.includes('corrugated');
  if (d.carton_hidden) return false;                 // window carton (a feature now), drawer (pasted, not mono): off the carton list
  return m.includes('card') || (m.includes('litholam') && backings().includes('flute') && !CARTON_NOT_ON_FLUTE.has(d.family));
}
const designsChosen = (mat) => Array.isArray(S.draft.capability?.designs_by_material?.[mat]) || (mat !== 'rigid' && Array.isArray(S.draft.capability?.designs));
function selectedDesigns(mat) {
  const c = S.draft.capability || {};
  const by = c.designs_by_material?.[mat];
  if (!mat) return new Set(DESIGN_MATS.flatMap(m => [...selectedDesigns(m)]));       // every folded type's ticks
  if (Array.isArray(by)) return new Set(by.map(String));
  if (mat === 'rigid') return new Set(S.cat.designs.filter(isRigid).map(d => d.code));   // not chosen yet: all rigid designs
  if (Array.isArray(c.designs)) return new Set(c.designs.map(String).filter(x => { const d = designByCode(x); return d && makeableIn(d, mat); }));
  const styles = new Set(c.styles || []);            // not chosen yet: what the box styles and operations allow
  return new Set(S.cat.designs.filter(d => styles.has(d.base) && canMake(d).ok && makeableIn(d, mat)).map(d => d.code));
}

// Saves one box type's list (the other type's current list is written out too), and keeps the older single list
// and "box styles" in step: a design prices on its base style.
function setDesigns(set, mat) {
  const prev = S.draft.capability?.designs_by_material;
  const by = prev && typeof prev === 'object' && !Array.isArray(prev) ? { ...prev } : {};    // the rigid list (and any other) is kept
  if (mat === 'rigid') {
    by.rigid = S.cat.designs.filter(d => set.has(d.code) && isRigid(d)).map(d => d.code);
    setp(S.draft, 'capability.designs_by_material', by);
    saveDraft(); livePreview();
    return;
  }
  for (const m of DESIGN_MATS) by[m] = m === mat ? S.cat.designs.filter(d => set.has(d.code)).map(d => d.code) : [...selectedDesigns(m)];
  setp(S.draft, 'capability.designs_by_material', by);
  const all = new Set(Object.values(by).flat());
  setp(S.draft, 'capability.designs', S.cat.designs.filter(d => all.has(d.code)).map(d => d.code));
  set = all;
  const bases = new Set(S.cat.designs.filter(d => set.has(d.code)).map(d => d.base));
  if (bases.size) setp(S.draft, 'capability.styles', Object.keys(S.cat.enums.style).filter(k => bases.has(k)));
  saveDraft(); livePreview();
}

// The designs most factories make for a box type (catalog common_designs): ranked first on the factory tab.
const commonSet = mat => new Set(S.cat.common_designs?.[mat] || []);
// Mono carton groups by the carton families (tuck end, lock bottom, crash-lock ...; catalog carton_families); a design
// with none set keeps its own family. Corrugated and rigid group as before.
const famOf = (d, mat) => (mat === 'carton' && d.carton_family) || d.family;
function familiesWithDesigns(mat) {
  const common = commonSet(mat);
  const groups = mat === 'carton' ? [...(S.cat.carton_families || []), ...S.cat.families] : S.cat.families;
  const fams = groups.map(f => ({ ...f, designs: S.cat.designs.filter(d => famOf(d, mat) === f.key && (!mat || makeableIn(d, mat)))
    .sort((a, b) => (common.has(b.code) ? 1 : 0) - (common.has(a.code) ? 1 : 0)) }))
    .filter(f => f.designs.length);
  // a family that holds a common design comes first (catalogue order kept within each group)
  const holds = f => f.designs.some(d => common.has(d.code));
  return [...fams.filter(holds), ...fams.filter(f => !holds(f))];
}

function boxArt(d, cls = 'box-icon') {
  const host = el('div', { class: cls, 'aria-hidden': 'true' });
  try { host.append(drawBox(d.art_recipe, d.art_dims || [3, 2, 1.2])); } catch { /* drawing is decoration */ }
  return host;
}

function uploadControl(label = 'Upload a PDF of your designs') {
  if (S.makerApi === false) return null;
  const inp = el('input', { type: 'file', accept: 'application/pdf,image/png,image/jpeg', class: 'hidden', 'aria-hidden': 'true',
    onchange: async e => {
      const file = e.target.files[0];
      if (!file) return;
      try {
        const body = await readFile(file);
        applyMaker(await req('POST', `/api/makers/${S.id}/files`, body));
        toast('Uploaded. Snaplogo maps these to designs for you within a day.');
        render();
      } catch (err) { toast(err.status === 404 ? 'Uploads are not open yet.' : err.message); if (err.status === 404) { S.makerApi = false; render(); } }
    } });
  return el('span', {}, inp, el('button', { type: 'button', class: 'btn line', onclick: () => inp.click() }, label));
}

function uploadedFiles() {
  const files = S.draft.capability?.design_files || [];
  if (!files.length) return null;
  return el('div', { class: 'files' },
    el('div', { class: 'muted small' }, 'Snaplogo maps these to designs for you within a day.'),
    el('ul', {}, files.map(f => el('li', {},
      f.url ? el('a', { href: f.url, target: '_blank', rel: 'noopener' }, f.name || 'File') : el('span', {}, f.name || 'File'),
      el('span', { class: 'muted small' }, f.at ? ago(f.at) : ''),
      el('span', { class: 'pill ' + (f.status === 'mapped' ? 'ok' : 'wait') }, f.status === 'mapped' ? 'Mapped' : 'Being mapped')))));
}

function designsBlock(mat) {
  const sel = selectedDesigns(mat);
  const fams = familiesWithDesigns(mat);
  const blocked = S.cat.designs.filter(d => sel.has(d.code) && !canMake(d).ok);
  return el('div', { class: 'wide designs-block' },
    designsChosen(mat) ? null : el('div', { class: 'readiness' }, notChosenText(mat, sel)),
    el('div', { class: 'famgrid' }, fams.map(f => {
      const n = f.designs.filter(d => sel.has(d.code)).length;
      const hero = designByCode(f.hero) || f.designs[0];
      return el('button', { type: 'button', class: 'famcard' + (n ? ' on' : ''), onclick: () => { S.designMat = mat; go('designs', f.key); },
        'aria-label': `${f.label}: ${n} of ${f.designs.length} designs selected. Choose designs` },
        boxArt(hero), el('b', {}, f.label), el('span', { class: 'cnt' }, `${n} of ${f.designs.length} selected`));
    })),
    blocked.length ? el('div', { class: 'flags' }, el('div', { class: 'flag' },
      `${blocked.length} selected design${blocked.length > 1 ? 's need' : ' needs'} an operation you haven't switched on (tick "I run this" under Quotation): `,
      blocked.slice(0, 4).map(d => d.name).join(', '), blocked.length > 4 ? '…' : '')) : null,
    el('div', { class: 'brow' },
      el('button', { type: 'button', class: 'btn', onclick: () => { S.designMat = mat; go('designs'); } }, 'Choose designs'),
      infoBtn('capability.designs', MAT_TITLE[mat] || 'Box designs you make'),
      S.makerApi === false ? null : el('span', { class: 'muted small or' }, 'or'),
      uploadControl(), S.makerApi === false ? null : infoBtn('capability.design_files', 'Upload a PDF of your designs')),
    uploadedFiles());
}

// "Not chosen yet": the count is this box type's designs only; mono carton says how many are on card and on flute
function notChosenText(mat, sel) {
  if (mat === 'rigid') return `Not chosen yet. Until you do, we assume all ${sel.size} rigid designs.`;
  const onCard = [...sel].filter(c => (designByCode(c)?.materials || []).includes('card')).length;
  const split = mat === 'carton' && backings().includes('flute') && onCard < sel.size ? ` (${onCard} on card, ${sel.size - onCard} on flute)` : '';
  return `Not chosen yet. Until you do, we assume the ${sel.size} ${mat === 'carton' ? 'carton' : 'corrugated'} designs${split} that match the box styles you set up earlier.`;
}

function designsView() {
  const mat = [...DESIGN_MATS, 'rigid'].includes(S.designMat) ? S.designMat : (madeTypes().includes('corrugated') ? 'corrugated' : 'carton');
  const back = { carton: 'designs_carton', rigid: 'designs_rigid' }[mat] || 'designs';
  const fams = familiesWithDesigns(mat);
  let sel = selectedDesigns(mat);
  const common = commonSet(mat);
  const counters = [];
  const total = el('span', { class: 'state' });
  const refresh = () => {
    for (const c of counters) c();
    total.textContent = `${sel.size} design${sel.size === 1 ? '' : 's'} selected · ` +
      (isDirty() ? 'not saved yet' : 'saved');
    pub.disabled = !isDirty();
  };
  const toggle = (codes, on) => {
    sel = new Set(sel);
    for (const c of codes) on ? sel.add(c) : sel.delete(c);
    setDesigns(sel, mat);
    refresh();
  };
  const pub = el('button', { type: 'button', class: 'btn', onclick: publish }, 'Save');
  const wrap = el('div', { class: 'dview' },
    el('button', { type: 'button', class: 'btn ghost sm', onclick: () => go('factory', back) }, '← Factory & capability'),
    el('h1', { style: { marginTop: '8px' } }, MAT_TITLE[mat]),
    el('p', { class: 'lead' }, 'Tick every design you make. Brands only see the designs you tick. Rather not go through them? Upload a PDF of your boxes and Snaplogo maps them for you within a day.'),
    designsChosen(mat) ? null : el('div', { class: 'readiness', style: { marginBottom: '12px' } },
      mat === 'rigid' ? 'All rigid designs are ticked until you change one. Change anything to save your own list.'
        : 'Preselected from the box styles you set up earlier. Change anything to save your own list.'),
    el('div', { class: 'chips famjump' }, fams.map(f => el('button', { type: 'button', class: 'chip',
      onclick: () => document.getElementById('fam-' + f.key)?.scrollIntoView({ block: 'start', behavior: 'smooth' }) }, f.label))));
  for (const f of fams) {
    const codes = f.designs.map(d => d.code);
    const cnt = el('span', { class: 'cnt' });
    const all = el('button', { type: 'button', class: 'btn line sm' });
    counters.push(() => {
      const n = codes.filter(c => sel.has(c)).length;
      cnt.textContent = `${n} of ${codes.length} selected`;
      all.textContent = n === codes.length ? 'Clear all' : 'Select all';
    });
    all.onclick = () => toggle(codes, !codes.every(c => sel.has(c)));
    const cards = f.designs.map(d => {
      const can = canMake(d);
      const box = el('input', { type: 'checkbox', checked: sel.has(d.code), 'aria-label': `${d.name}, ${codeLabel(d.code)}` });
      const card = el('label', { class: 'dcard' + (sel.has(d.code) ? ' on' : '') + (can.ok ? '' : ' blocked'), title: d.summary || '' },
        box, boxArt(d, 'box-icon'),
        el('b', {}, d.name), el('span', { class: 'code' }, codeLabel(d.code)),
        common.has(d.code) ? el('span', { class: 'common' }, 'Common') : null,
        can.ok ? null : el('span', { class: 'need' }, can.why, '. ',
          el('button', { type: 'button', class: 'linkish', onclick: e => { e.preventDefault(); go('quote', d.cut === 'slotter' || (S.cat.joint_ops[d.joint] || []).some(k => ['side_glue', 'stitch', 'tape_joint', 'lock_bottom'].includes(k)) ? 'joints' : 'cutting'); } }, 'Tick it under Quotation')));
      box.onchange = () => { card.classList.toggle('on', box.checked); toggle([d.code], box.checked); };
      counters.push(() => { box.checked = sel.has(d.code); card.classList.toggle('on', box.checked); });
      return card;
    });
    wrap.append(el('section', { class: 'panel-card famsec', id: 'fam-' + f.key },
      el('div', { class: 'famhead' }, el('div', {}, el('h2', {}, f.label), el('div', { class: 'muted small' }, f.for)), cnt, all),
      el('div', { class: 'dgrid' }, cards)));
  }
  wrap.append(el('section', { class: 'panel-card famsec' }, el('h2', {}, 'Or send us your designs'),
    el('p', { class: 'muted small' }, 'A PDF or photos of the boxes you make. Snaplogo maps these to designs for you within a day.'),
    S.makerApi === false ? el('p', { class: 'muted small' }, 'Uploads are not open yet.') : uploadControl(), uploadedFiles()));
  wrap.append(el('div', { class: 'savebar sticky' }, total,
    el('button', { type: 'button', class: 'btn line', onclick: () => go('factory', back) }, 'Done'), pub));
  refresh();
  return wrap;
}

// ---------------------------------------------------------------- dies the factory holds
const FLUTES = () => [...(S.draft.capability?.flutes || ['E', 'B', 'C']), 'BC', 'EB'];

// Die type is not asked any more (stored values stay): rotary when the factory runs only a rotary die-cutter.
const dieKind = () => (!S.draft.operations?.die_cut?.offered && S.draft.operations?.rotary_die?.offered ? 'rotary' : 'flat');

function diesBlock() {
  const dies = S.draft.dies || [];
  const list = dies.length ? el('div', { class: 'dies dies6' },
    el('div', { class: 'die head', 'aria-hidden': 'true' }, ['Design', 'Inside L × W × H', 'Flute', 'Ups', 'Note', ''].map(t => el('span', {}, t))),
    dies.map(d => {
      const ds = designByCode(d.design);
      const note = [d.client ? `Client: ${d.client}` : '', d.note || ''].filter(Boolean).join(' · ');
      return el('div', { class: 'die' },
        el('span', { class: 'dname' }, el('b', {}, ds ? ds.name : d.design), el('span', { class: 'muted small' }, ' ', codeLabel(d.design || ''), ' · ', d.id)),
        el('span', { 'data-l': 'Inside' }, dims(d.inner_mm)),
        el('span', { 'data-l': 'Flute' }, d.flute || '–', d.kind === 'rotary' ? ' · rotary' : ''),
        el('span', { 'data-l': 'Ups' }, d.ups || '–'),
        note || d.file_url ? el('span', { 'data-l': 'Note' }, note, d.file_url ? el('a', { href: d.file_url, target: '_blank', rel: 'noopener', class: 'small' }, ' Dieline PDF') : null) : el('span'),
        S.makerApi === false ? el('span') : el('button', { type: 'button', class: 'btn ghost sm', 'aria-label': `Remove die ${d.id}`, onclick: async () => {
          if (!confirm(`Remove die ${d.id}? Quotes for this box will include a die charge again.`)) return;
          const path = `/api/makers/${S.id}/dies/${encodeURIComponent(d.id)}`;
          try {
            applyMaker(await req('POST', path + '/delete'));     // same as DELETE …/dies/<id>, which the server may not route
            toast('Die removed'); render();
          } catch (e) { toast(e.message); }
        } }, 'Remove'));
    })) : el('div', { class: 'empty-note' }, 'No dies yet. Add the dies you made for earlier orders.');
  return el('div', { class: 'wide' }, el('p', { class: 'wnote' }, 'Quotes that match a die you hold skip the die charge.'), list,
    S.makerApi === false ? el('p', { class: 'muted small' }, 'Adding dies is not open yet.') : [dieForm(), dieUpload()]);
}

function dieForm() {
  // rigid designs (their wrap dies) only at a factory that makes rigid
  const fams = familiesWithDesigns().map(f => ({ ...f, designs: f.designs.filter(d => !isRigid(d) || madeTypes().includes('rigid')) })).filter(f => f.designs.length);
  const design = el('select', { 'aria-label': 'Design' }, fams.map(f => el('optgroup', { label: f.label },
    f.designs.map(d => el('option', { value: d.code }, `${d.name} · ${codeLabel(d.code)}`)))));
  const sel = selectedDesigns();
  const first = S.cat.designs.find(d => sel.has(d.code));
  if (first) design.value = first.code;
  const n = ph => el('input', { type: 'number', min: 1, placeholder: ph, 'aria-label': `Inside ${ph}, mm` });
  const L = n('L'), W = n('W'), Hh = n('H');
  const flute = el('select', { 'aria-label': 'Flute' }, el('option', { value: '' }, '–'), FLUTES().map(f => el('option', { value: f }, f)));
  const ups = el('input', { type: 'number', min: 1, max: 48, value: 1, 'aria-label': 'Ups on the die' });
  const note = el('input', { type: 'text', placeholder: 'Optional', 'aria-label': 'Note' });
  const file = el('input', { type: 'file', accept: 'application/pdf,image/png,image/jpeg', 'aria-label': 'Dieline PDF (optional)' });
  const add = async () => {
    const inner = [L, W, Hh].map(i => Number(i.value));
    if (!inner.every(x => x > 0)) { toast('Enter the inside size L × W × H in mm'); return; }
    const body = { design: design.value, inner_mm: inner, flute: flute.value || undefined, ups: Number(ups.value) || 1, kind: dieKind(),
      note: note.value.trim() || undefined };
    try {
      if (file.files[0]) body.file = await readFile(file.files[0]);
      applyMaker(await req('POST', `/api/makers/${S.id}/dies`, body));
      toast('Die saved. Matching quotes skip the die charge.');
      render();
    } catch (e) { toast(e.status === 404 ? 'Adding dies is not open yet.' : e.message); }
  };
  return el('details', { class: 'dieform', open: !(S.draft.dies || []).length && !DIE_UP },
    el('summary', {}, '+ Add a die'),
    el('div', { class: 'formgrid', style: { marginTop: '10px' } },
      el('div', { class: 'field wide' }, lab('Design', 'dies.design'), design),
      el('div', { class: 'field' }, lab('Inside size, mm (L × W × H)', 'dies.inner_mm'), el('div', { class: 'row3' }, L, W, Hh)),
      el('div', { class: 'field' }, lab('Flute and ups', ['dies.flute', 'dies.ups']), el('div', { class: 'row2' }, flute, ups)),
      el('div', { class: 'field wide' }, lab('Note', 'dies.note'), note),
      el('div', { class: 'field wide' }, lab('Dieline PDF (optional)', 'dies.file'), file)),
    el('button', { type: 'button', class: 'btn', style: { marginTop: '12px' }, onclick: add }, 'Save die'));
}

// Upload dies from a sheet (backend/dies_import.py via POST /api/makers/<id>/dies/import): the server reads the
// file and checks each row; the preview shows every row with its problems, and "Add N dies" saves the good ones.
let DIE_UP = null;          // { name, rows, ready, errors, duplicates } while a preview is open

function readSheet(file) {
  return new Promise((resolve, reject) => {
    if (!/\.(xlsx|csv|txt)$/i.test(file.name)) return reject(new Error(/\.xls$/i.test(file.name) ? 'Save the sheet as .xlsx or .csv and upload again' : 'Use an Excel (.xlsx) or CSV file'));
    if (file.size > 2 * 1024 * 1024) return reject(new Error('The file is larger than 2 MB'));
    const fr = new FileReader();
    fr.onerror = () => reject(new Error('Could not read the file'));
    fr.onload = () => resolve({ name: file.name, data_url: fr.result });
    fr.readAsDataURL(file);
  });
}

async function dieTemplate(kind) {
  try {
    const t = await req('POST', `/api/makers/${S.id}/dies/import`, { template: kind });
    const a = el('a', { href: t.data_url, download: t.name, style: { display: 'none' } });
    document.body.append(a); a.click(); a.remove();
  } catch (e) { toast(e.status === 404 ? 'Uploading dies is not open yet.' : e.message); }
}

function dieUpload() {
  const file = el('input', { type: 'file', accept: '.xlsx,.csv,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'aria-label': 'Dies sheet (.xlsx or .csv)' });
  file.addEventListener('change', async () => {
    const f = file.files[0];
    if (!f) return;
    try {
      DIE_UP = await req('POST', `/api/makers/${S.id}/dies/import`, { file: await readSheet(f) });
      render();
    } catch (e) { file.value = ''; toast(e.status === 404 ? 'Uploading dies is not open yet.' : e.message); }
  });
  return el('details', { class: 'dieform dieup', open: !!DIE_UP },
    el('summary', {}, '+ Upload dies (Excel or CSV)'),
    el('div', { class: 'dieup-body' },
      el('div', { class: 'lrow' }, el('label', {}, 'Your list of dies'), infoBtn('dies.upload', 'Upload dies')),
      el('p', { class: 'muted small dieup-cols' }, 'One die a row: design code, inside L, W, H in mm, flute, ups, notes. Get the template: ',
        el('button', { type: 'button', class: 'diepv-link', onclick: () => dieTemplate('xlsx') }, 'Excel'), ' · ',
        el('button', { type: 'button', class: 'diepv-link', onclick: () => dieTemplate('csv') }, 'CSV')),
      DIE_UP ? diePreview() : file));
}

function diePreview() {
  const P = DIE_UP;
  const good = P.rows.filter(r => !r.errors.length && !r.duplicate);
  const status = r => r.errors.length ? el('span', { class: 'diepv-bad' }, r.errors.join(' · '))
    : r.duplicate ? el('span', { class: 'muted' }, /^row /.test(r.duplicate) ? `Same as ${r.duplicate}, skipped` : `You hold this die (${r.duplicate}), skipped`)
      : el('span', { class: 'diepv-ok' }, 'Ready');
  const summary = [`${P.rows.length} row${P.rows.length === 1 ? '' : 's'} in ${P.name || 'the file'}`, `${P.ready} ready`,
    P.errors ? `${P.errors} with problems` : '', P.duplicates ? `${P.duplicates} already held` : ''].filter(Boolean).join(' · ');
  const add = async e => {
    e.currentTarget.disabled = true;
    try {
      const r = await req('POST', `/api/makers/${S.id}/dies/import`, { save: true,
        rows: good.map(({ design, inner_mm, flute, ups, note }) => ({ design, inner_mm, flute, ups, note })) });
      applyMaker(r);
      DIE_UP = null;
      const n = r.import?.added || 0;
      toast(`${n} die${n === 1 ? '' : 's'} added. Matching quotes skip the die charge.`);
      render();
    } catch (err) { e.currentTarget.disabled = false; toast(err.message); }
  };
  return el('div', { class: 'diepv' },
    el('p', { class: 'small diepv-sum' }, summary),
    el('div', { class: 'diepv-table', role: 'table', 'aria-label': 'Dies in the file' },
      el('div', { class: 'diepv-row head', role: 'row' }, ['Row', 'Design', 'Inside L × W × H', 'Flute', 'Ups', 'Notes', 'Check'].map(t => el('span', { role: 'columnheader' }, t))),
      P.rows.map(r => el('div', { class: 'diepv-row' + (r.errors.length ? ' err' : r.duplicate ? ' dup' : ''), role: 'row' },
        el('span', { 'data-l': 'Row', role: 'cell' }, String(r.row)),
        el('span', { class: 'dname', role: 'cell' }, r.design_name ? el('b', {}, r.design_name) : null, r.design ? el('span', { class: 'muted small' }, ' ', codeLabel(r.design)) : '–'),
        el('span', { 'data-l': 'Inside', role: 'cell' }, r.inner_mm ? dims(r.inner_mm) : '–'),
        el('span', { 'data-l': 'Flute', role: 'cell' }, r.flute || '–'),
        el('span', { 'data-l': 'Ups', role: 'cell' }, r.ups || '–'),
        el('span', { 'data-l': 'Notes', role: 'cell' }, r.note || '–'),
        el('span', { class: 'chk', role: 'cell' }, status(r))))),
    P.errors ? el('p', { class: 'muted small' }, 'Rows with problems are left out. Fix them in the sheet and upload again, or add them one by one.') : null,
    el('div', { class: 'diepv-actions' },
      el('button', { type: 'button', class: 'btn', disabled: !good.length, onclick: add }, good.length ? `Add ${good.length} die${good.length === 1 ? '' : 's'}` : 'Nothing new to add'),
      el('button', { type: 'button', class: 'btn line', onclick: () => { DIE_UP = null; render(); } }, 'Cancel')));
}

// ---------------------------------------------------------------- box types and Quotation tabs
// What the factory makes: the same rule as pricing.materials_offered() / backings_offered() (old cards with no
// capability.materials: corrugated, plus mono carton on flute when it prints offset). Rigid is a tab of its own.
const TAB_LABEL = { corrugated: 'Corrugated', carton: 'Mono carton', rigid: 'Rigid' };
function madeTypes(d = S.draft) {
  const cap = d?.capability || {};
  if (Array.isArray(cap.materials)) return ['corrugated', 'carton', 'rigid'].filter(x => cap.materials.includes(x));
  return ['corrugated', ...((cap.print_methods || []).includes('offset') ? ['carton'] : [])];
}
function backings(d = S.draft) {
  if (!madeTypes(d).includes('carton')) return [];
  const cap = d?.capability || {};
  if (Array.isArray(cap.carton_backings)) return ['card', 'flute'].filter(x => cap.carton_backings.includes(x));
  return (cap.print_methods || []).includes('offset') ? ['flute'] : ['card'];
}
const quoteTabs = (d = S.draft) => (S.cat.quote_tabs || []).map(t => t[0]).filter(t => madeTypes(d).includes(t));
// the tab a quote section shows in (catalog.section_home): flute-board sections move to Mono carton for a factory
// that makes litho-lam but not corrugated; null = not shown for this factory
function homeOf(sec, d = S.draft) {
  if (!sec.tab) return 'top';
  if (sec.tab === 'common') return 'common';
  const tabs = quoteTabs(d);
  if (sec.line === 'flute' && !tabs.includes('corrugated') && backings(d).includes('flute')) return 'carton';
  if (!tabs.includes(sec.tab) && sec.also && tabs.includes(sec.also)) return sec.also;   // offset press and printing for the rigid wrap
  return tabs.includes(sec.tab) ? sec.tab : null;
}
// The Monthly prices view (top-level, beside Quotation) appears once the factory has published. Before that its mill
// prices stay in each box type's Essentials (buildSteps), so a new factory sees one flow.
function monthlyOn() { return everPublished() && keyFields(S.cat.monthly || []).length > 0; }
function monthlyPaths() { return keyFields(S.cat.monthly || []).map(m => m.f[0]); }
function openMonthly() { S.view = 'monthly'; S.open = null; store('snaplogo.maker.view', 'monthly'); S.scrollTo = 'mupd'; }
function curTab() {
  const tabs = quoteTabs();
  if (!tabs.includes(S.tab)) S.tab = tabs[0] || null;
  return S.tab;
}
function setTab(t) {                                   // one active box type for both views and the test
  S.tab = t;
  store('snaplogo.maker.tab', t);
  try { history.replaceState(null, '', `#view=${S.view}&tab=${t}`); } catch { /* file:// */ }
}
const viewSecs = (view = S.view) => S.cat.rate_sections.filter(s => s.view === view);
const SEC_ALIAS = { operations: 'cutting', making: 'price' };          // sections of the old single Quotation page
const TABBED = home => home === 'corrugated' || home === 'carton' || home === 'rigid';
const secById = id => S.cat.rate_sections.find(s => s.id === (SEC_ALIAS[id] || id));

// the rate-card paths a section owns (for the unpublished dot): its operations' switches in Factory & capability,
// their rates (without the switch) under Quotation
function secPaths(sec) {
  return [...sec.fields.map(f => f[0]), ...(sec.op_keys || []).map(k => `operations.${k}${sec.ops === 'toggle' ? '.offered' : ''}`),
    ...(sec.special === 'wastage' ? ['materials.wastage', 'materials.wastage_pct', 'materials.print_wastage_pct', 'materials.finish_wastage_pct', 'materials.lamination_wastage_pct'] : [])];
}
function dirtyIn(where, view = S.view) {
  const norm = (p, v) => { if (p.startsWith('operations.') && v && typeof v === 'object') { v = { ...v }; delete v.offered; } return JSON.stringify(v ?? null); };
  return viewSecs(view).filter(s => homeOf(s) === where).flatMap(secPaths)
    .some(p => norm(p, get(S.draft, p)) !== norm(p, get(S.server.data, p)));
}

// ---------------------------------------------------------------- the two rate views
const VIEW_TEXT = {
  factory: ['Factory & capability', 'What you make, for whom, and how. Set it once; change it when you add a machine, a design or a die.'],
  quote: ['Quotation', 'Your rates. Update them when mill rates change: every new quote uses what you last saved.'],
};
const TAB_INTRO = {
  quote: { corrugated: 'Board, flexo and slotting. Update when the mill rate changes.',
    carton: 'Carton board, offset and folder-gluer. Die-cutting, finishing and margin are under For every box type.',
    rigid: 'Greyboard, wrap paper, hand work and fittings. Offset, finishing, die-cutting and margin are shared: see Also in your rigid price.' },
  factory: { corrugated: 'The board you run, your largest sheet and your corrugated designs.',
    carton: 'Your offset press, carton orders and carton designs. Card or on flute is set under What you make.',
    rigid: 'How you make rigid boxes, what you stock and fit, and your rigid designs.' },
};
const COMMON_INTRO = { quote: 'One press, one die-cutter: these rates price every box you make.',
  factory: 'What you print and finish, your order size, and the dies you hold.' };

// A section's inputs: [intro, body], or null when none of them applies to this factory (e.g. no finishes offered).
// Inputs shown in Essentials or the Monthly price update card (S.essSkip) are left out of their own section.
function secBody(sec) {
  if (sec.when && !shown(sec.when)) return null;
  const inCarton = homeOf(sec) === 'carton' && sec.tab !== 'carton';    // flute board, litho-lam only
  const skip = new Set(inCarton ? sec.corrugated_only || [] : []);
  if (!sec.ess) S.essSkip.forEach(p => skip.add(p));
  const fields = list => list.filter(f => shown(f[4]) && !skip.has(f[0])).map(f => fieldInput(...f));
  const body = el('div', { class: 'formgrid' }, fields(sec.fields));
  if (sec.id === 'board') { const d = duplexRate(); if (d) body.append(d); }
  if (sec.ops === 'toggle') body.append(opsToggles(sec.op_keys));
  if (sec.ops === 'rates') { const r = opsRates(sec.op_keys); if (r) body.append(r); }
  if (sec.special === 'designs') body.append(designsBlock(sec.material));
  if (sec.special === 'dies') body.append(diesBlock());
  if (sec.special === 'wastage') body.append(wastageBlock());
  if (!body.childElementCount) return null;
  // the basis note: a section the weight method skips says so before its inputs, and the price section names the basis
  const intro = get(S.draft, 'method') === 'weight' && sec.intro_weight ? sec.intro_weight : sec.intro;
  return [intro ? el('p', { class: 'muted small intro' }, intro) : null, body];
}

// The litho-lam top sheet ₹/kg also prices a duplex top liner on board grades. Board and paper shows it read-only
// when that input is on screen elsewhere, or as its only input when the factory has no litho-lam.
function duplexRate() {
  const grades = Object.values(get(S.draft, 'materials.grades') || {});
  if (!grades.some(g => g && g.top_paper === 'duplex')) return null;
  const litho = secById('litholam');
  const f = litho.fields.find(x => x[0] === 'materials.top_sheet_per_kg');
  if (shown(f[4]) && homeOf(litho)) {
    const moved = S.view === 'quote' && S.essSkip.has(f[0]);
    const where = !moved ? 'Litho-lam on flute' : everPublished() && (S.cat.monthly || []).includes(f[0]) ? 'Monthly prices' : 'Mono carton · Essentials';
    return el('div', { class: 'roline wide' }, 'Duplex top paper: ', el('b', {}, `${inr(get(S.draft, f[0]), 0)}/kg`),
      ', set under ', el('button', { type: 'button', class: 'linkish', onclick: () => jumpToPath(f[0]) }, where), '.');
  }
  return fieldInput(f[0], f[1], f[2], 'Prices the duplex top liner on your board grades');
}

// ---------------------------------------------------------------- steps (research/maker-ui-audit/sections/DECISION.md)
// Never folded: the title, the three group bands, What you make, the type tabs, the Also-in card and the save bar.
// Everything else is a step card in the brand UI's step look. Founder decision (6 Dec): every step starts OPEN on both
// pages, phones too, first setup and returning; its chevron folds it (remembered per factory) to a one-line summary.
// "More rates" stays one closed row inside a tab. "Looks right, next: X →" marks a step done and scrolls to the next.
// A factory that has published before also gets a header strip: "What needs attention" and the Monthly price update.
const PHONE = window.matchMedia ? window.matchMedia('(max-width: 760px)') : { matches: false };
const SCOPE_TAG = { corrugated: 'Corrugated', carton: 'Mono carton', rigid: 'Rigid', common: 'All types' };
const GROUP_TITLE = { top: 'Your factory', common: 'For every box type' };
const ALSO_RIGID = {
  carton_line: { title: 'Offset press', intro: 'The press your rigid wraps print on.' },
  offset: { intro: 'Prints your rigid wraps. Set-up is paid once per order; run cost is per 1,000 sheets.' },
  press: { intro: 'How wrap blanks are laid on your press sheet.' },
};
const REQUIRED = [['profile.name', 'Factory name'], ['profile.phone', 'Mobile / WhatsApp'], ['profile.city', 'City']];
const NO_TYPICAL = new Set(['', 'date', 'calibration', 'table:other']);
const KRAFT_PREMIUM = 'materials.kraft_shade_extra';  // keep next to the stock selector, even when editable in Monthly prices
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const flowKey = () => `snaplogo.maker.flow.${S.id}`;
// per factory, in this browser: done steps, the open step per view, each tab's own cursor, open "More rates",
// the date each step last changed (set on publish)
function flow() {
  if (S.flowCache?.id === S.id) return S.flowCache.f;
  let f = {};
  try { f = JSON.parse(localStorage.getItem(flowKey()) || '{}') || {}; } catch { f = {}; }
  for (const k of ['done', 'cur', 'tabCur', 'more', 'changed', 'closed']) if (!f[k] || typeof f[k] !== 'object') f[k] = {};
  S.flowCache = { id: S.id, f };
  return f;
}
function saveFlow() { try { localStorage.setItem(flowKey(), JSON.stringify(flow())); } catch { /* remembered for this visit only */ } }
// published before = this browser saw a publish, or what the server holds is a filled-in card: a new card has no city
// or phone yet (the API returns the full card with defaults, so box types and rates can't tell)
function everPublished() {
  const sd = S.server?.data || {};
  return !!(flow().published || String(sd.profile?.city || '').trim() || String(sd.profile?.phone || '').trim());
}
const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
const dflt = p => get(S.cat.rate_card_defaults, p);
const missing = () => REQUIRED.filter(([p]) => !String(get(S.draft, p) ?? '').trim());
const noTypes = () => Array.isArray(S.draft.capability?.materials) && !S.draft.capability.materials.some(m => m === 'corrugated' || m === 'carton');
const hit = (x, p) => p === x || p.startsWith(x + '.') || x.startsWith(p + '.');
const errIn = paths => S.errPaths.some(p => paths.some(x => hit(x, p)));
const pathsDirty = paths => paths.some(p => !same(get(S.draft, p), get(S.server.data, p)));
function fmtDate(v) {
  if (!v) return '';
  const d = typeof v === 'number' ? new Date(v < 1e12 ? v * 1000 : v) : new Date(String(v) + (String(v).length === 10 ? 'T00:00:00' : ''));
  return Number.isNaN(d.getTime()) ? '' : `${d.getDate()} ${MONTHS[d.getMonth()]}`;
}

// an Essentials / monthly path as a form row [path, label, unit, help, when] with the section it belongs to
function essField(path) {
  const m = path.match(/^operations\.([a-z_]+)\.([a-z_0-9]+)$/);
  if (m) {
    const o = S.cat.operations.find(x => x.key === m[1]), f = o?.fields.find(x => x[0] === m[2]);
    const sec = viewSecs('quote').find(x => (x.op_keys || []).includes(m[1]) && x.ops === 'rates');
    return o && f && sec ? [[path, `${o.label}: ${f[1].toLowerCase()}`, f[2], '', `operations.${m[1]}.offered&need:${m[1]}`], sec] : null;
  }
  for (const sec of viewSecs('quote')) {
    const f = sec.fields.find(x => x[0] === path);
    if (f) return [[f[0], f[1], f[2], f[3], f[4] || ''], sec];
  }
  return null;
}
// the paths of a list that show for this factory, each with the group its own section shows in
function keyFields(paths) {
  return paths.map(essField).filter(x => x && homeOf(x[1]) && (!x[1].when || shown(x[1].when)) && shown(x[0][4]))
    .map(([f, sec]) => ({ f, sec, home: homeOf(sec) }));
}

// the paths a step owns (unpublished dot, refused fields) and the ones that count for "Typical"
function finePaths(sec, skip) {
  const inCarton = homeOf(sec) === 'carton' && sec.tab !== 'carton';
  const hide = new Set(inCarton ? sec.corrugated_only || [] : []);
  const paths = [], vals = [];
  for (const f of sec.fields) {
    if (skip.has(f[0]) || hide.has(f[0]) || !shown(f[4])) continue;
    paths.push(f[0]);
    if (!NO_TYPICAL.has(f[2])) vals.push(f[0]);
  }
  for (const k of sec.op_keys || []) {
    if (sec.ops === 'toggle') { paths.push(`operations.${k}.offered`); vals.push(`operations.${k}.offered`); continue; }
    if (!impliedOps().has(k)) continue;
    paths.push(`operations.${k}.offered`);
    if (!S.draft.operations?.[k]?.offered) continue;
    for (const [fk] of S.cat.operations.find(o => o.key === k)?.fields || []) {
      const p = `operations.${k}.${fk}`;
      if (!skip.has(p)) { paths.push(p); vals.push(p); }
    }
  }
  if (sec.special === 'wastage') paths.push('materials.wastage', 'materials.wastage_pct', 'materials.print_wastage_pct', 'materials.finish_wastage_pct', 'materials.lamination_wastage_pct');
  return { paths, vals };
}
function typicalOf(st) {
  const n = st.vals.filter(p => same(get(S.draft, p), dflt(p))).length;
  return { n, all: st.vals.length > 0 && n === st.vals.length };
}

// Every step of a view, in every group (other tabs too, for the hand-offs). Quotation: Essentials first in each
// group, the rest flagged "more"; a returning factory's mill prices go to the Monthly prices view instead.
function buildSteps(view) {
  const ret = everPublished();
  const groups = ['top', ...quoteTabs(), 'common'];
  const mon = view === 'quote' && ret ? keyFields(S.cat.monthly || []) : [];
  const ess = {};
  if (view === 'quote') {
    for (const x of keyFields(S.cat.essentials || [])) if (x.f[0] !== KRAFT_PREMIUM && !mon.some(m => m.f[0] === x.f[0])) (ess[x.home] ||= []).push(x.f);
    // the Rigid tab lists its own rates before the offset ones it borrows (a factory with rigid but no mono cartons)
    if (ess.rigid) ess.rigid = [...ess.rigid.filter(f => essField(f[0])?.[1].tab === 'rigid'), ...ess.rigid.filter(f => essField(f[0])?.[1].tab !== 'rigid')];
  }
  S.essSkip = new Set([...Object.values(ess).flat().map(f => f[0]), ...mon.map(m => m.f[0]).filter(p => p !== KRAFT_PREMIUM)]);
  const byId = new Map(), lists = {};
  for (const g of groups) {
    const secs = viewSecs(view).filter(s => homeOf(s) === g && !(view === 'factory' && s.id === 'make'));
    const native = secs.filter(s => !TABBED(g) || s.tab === g);
    // offset press and printing shown in the Rigid tab (no mono cartons): titled and introduced for the wrap
    const moved = secs.filter(s => !native.includes(s)).map(s => (g === 'rigid' && ALSO_RIGID[s.id] ? { ...s, ...ALSO_RIGID[s.id] } : s));
    const ordered = [...native.filter(s => !s.collapsed), ...moved.filter(s => !s.collapsed),
      ...native.filter(s => s.collapsed), ...moved.filter(s => s.collapsed)];
    const weightEss = g === 'corrugated' && get(S.draft, 'method') === 'weight';
    if (ess[g]?.length) ordered.unshift({ id: 'ess-' + g, ess: true, view, tab: g, title: 'Essentials', fields: ess[g],
      intro: weightEss ? 'Priced by box weight: the board and corrugation rates here are not used. Printing and finishing rates still apply.'
        : 'The rates that move your price most. The sections below hold the rest.' });
    // the basis (by material or by box weight) comes before the rates it decides, Essentials included
    const pi = ordered.findIndex(s => s.id === 'price');
    if (pi > 0) ordered.unshift(ordered.splice(pi, 1)[0]);
    lists[g] = [];
    for (const sec of ordered) {
      const body = secBody(sec);
      if (!body) continue;
      const { paths, vals } = finePaths(sec, sec.ess ? new Set() : S.essSkip);
      const st = { id: sec.id, sec, group: g, title: sec.title, ess: !!sec.ess, body, paths, vals,
        // founder, 6 Dec: no closed "More rates" row; every section shows open after Essentials
        moved: TABBED(g) && !sec.ess && sec.tab !== g, more: false };
      lists[g].push(st);
      byId.set(st.id, st);
    }
  }
  return { view, ret, groups, lists, byId, mon, main: groups.flatMap(g => lists[g].filter(s => !s.more)) };
}
const inView = st => st && (st.group === 'top' || st.group === 'common' || st.group === S.tab);

// "Looks right, next": inside More rates the next More section, else the next main step; across groups the next tab
function nextOf(R, st) {
  const list = R.lists[st.group], rest = list.slice(list.indexOf(st) + 1);
  const n = st.more ? rest.find(s => s.more) : rest.find(s => !s.more);
  if (n) return n;
  for (const g of R.groups.slice(R.groups.indexOf(st.group) + 1)) { const m = R.lists[g].find(s => !s.more); if (m) return m; }
  return null;
}
function nextLabel(R, st, n) {
  if (!n) return R.view === 'factory' ? 'Looks right, next →' : 'Looks right, ready to save';
  if (n.group === st.group) return `Looks right, next: ${n.title} →`;
  return `Looks right, next: ${n.group === 'common' ? 'For every box type' : TAB_LABEL[n.group]} →`;
}

// Founder decision (6 Dec, after DECISION.md): every step starts open; a factory may fold one with its chevron and
// that is remembered per factory. The cursor is only "where you are" (● in the step list, each tab's own cursor).
const closedKey = id => `${S.view}:${id}`;
const isClosed = id => !!flow().closed[closedKey(id)];
function setCur(id) {                                    // go to a step: it opens (and its More rates)
  const f = flow(), st = S.steps?.byId.get(id);
  f.cur[S.view] = id;
  if (id) delete f.closed[closedKey(id)];
  if (st && TABBED(st.group)) f.tabCur[`${S.view}:${st.group}`] = id;
  if (st?.more) f.more[`${S.view}:${st.group}`] = true;
  saveFlow();
}
function switchTab(t) {
  if (t === S.tab) return;
  const f = flow(), cur = S.steps?.byId.get(f.cur[S.view]);
  setTab(t);
  if (!cur || TABBED(cur.group)) { f.cur[S.view] = f.tabCur[`${S.view}:${t}`] ?? null; saveFlow(); }   // each tab keeps its own cursor
  render();
}
function toggleStep(id, anchorEl) {
  S.anchor = { el: anchorEl.id || anchorEl.closest('[id]')?.id, top: anchorEl.getBoundingClientRect().top };
  const f = flow(), k = closedKey(id);
  if (f.closed[k]) { delete f.closed[k]; f.cur[S.view] = id; } else f.closed[k] = true;
  saveFlow();
  render();
}
function confirmStep(R, st, nx) {
  const f = flow();
  f.done[st.id] = true;
  if (!nx) {
    saveFlow();
    if (R.view === 'factory') { go('quote'); return; }
    S.scrollTo = 'savebar';
    render();
    document.querySelector('[data-publish]')?.focus({ preventScroll: true });
    return;
  }
  if (TABBED(nx.group) && nx.group !== S.tab) setTab(nx.group);
  setCur(nx.id);
  S.scrollTo = 'sec-' + nx.id;
  render();
}
// scroll to a step; one in another tab switches tab; one under More rates opens it; a section with no inputs left of
// its own (all in Essentials) opens its group's Essentials; a section of the other view goes there
function jumpTo(id) {
  if (id === 'common' || id === 'make') { const n = $('sec-' + id); if (n) scrollToNode(n); return; }
  id = SEC_ALIAS[id] || id;
  const R = S.steps;
  let st = R?.byId.get(id);
  if (!st) {
    const sec = secById(id);
    if (sec && sec.view !== S.view) { go(sec.view, sec.id); return; }
    const g = sec && homeOf(sec);
    st = g && (R?.byId.get('ess-' + g) || R?.lists[g]?.[0]);
  }
  if (!st) return;
  if (TABBED(st.group) && st.group !== S.tab) setTab(st.group);
  setCur(st.id);
  S.scrollTo = 'sec-' + st.id;
  render();
}
function jumpToPath(p) {
  if (S.steps?.mon.some(m => m.f[0] === p)) { openMonthly(); render(); return; }
  const st = S.steps && [...S.steps.byId.values()].find(s => s.paths.includes(p));
  if (st) jumpTo(st.id);
}
// under the sticky header (and the type tabs, inside the By box type band)
function scrollToNode(n) {
  const head = n.closest('.band.type')?.querySelector('.tabhead');
  const off = 56 + (head && n !== head.closest('.band') ? head.offsetHeight : 0) + 8;
  window.scrollTo({ top: Math.max(0, n.getBoundingClientRect().top + window.scrollY - off), behavior: 'auto' });
}
function layoutVars() {
  const band = document.querySelector('.band.type'), head = band?.querySelector('.tabhead');
  if (band && head) band.style.setProperty('--headtop', `${56 + head.offsetHeight}px`);
  stuckEdge();
}
// the sticky type tabs get an edge once they are stuck under the header
function stuckEdge() {
  const head = document.querySelector('.band.type .tabhead');
  if (head) head.classList.toggle('stuck', head.getBoundingClientRect().top <= 57 && head.closest('.band').getBoundingClientRect().top < 56);
}
window.addEventListener('scroll', stuckEdge, { passive: true });

// a refused publish: its tab, its step (and More rates) open
function focusError(R) {
  if (!S.focusErr) return;
  S.focusErr = false;
  const p = S.errPaths[0];
  if (!p) return;
  const st = [...R.byId.values()].find(s => s.paths.some(x => hit(x, p)));
  if (!st) return;
  if (TABBED(st.group)) setTab(st.group);
  setCur(st.id);
  S.scrollTo = 'sec-' + st.id;
}
function jumpPrep(R) {
  const id = SEC_ALIAS[S.jump] || S.jump;
  let st = R.byId.get(id);
  if (!st) {
    const sec = secById(id);
    const g = sec && sec.view === R.view && homeOf(sec);
    st = g && (R.byId.get('ess-' + g) || R.lists[g]?.[0]);
  }
  if (!st) return;
  if (TABBED(st.group)) setTab(st.group);
  setCur(st.id);
  S.jump = st.id;
}
function clearErr(path) {
  const n = S.errPaths.length;
  S.errPaths = S.errPaths.filter(b => !hit(path, b));
  if (S.errPaths.length !== n) updateSavebar();
}

// ---------------------------------------------------------------- summaries of folded steps
const rs = (v, dp) => (v == null || v === '' ? '–' : inr(Number(v), dp ?? (Number(v) % 1 ? 2 : 0)));
const range = (list, unit) => {
  const v = list.map(Number).filter(x => x > 0);
  if (!v.length) return null;
  const lo = Math.min(...v), hi = Math.max(...v);
  return `${rs(lo)}${lo === hi ? '' : '–' + rs(hi)}${unit}`;
};
const ESS_SHORT = {
  'materials.paper_bf': v => { const r = range(Object.values(v || {}), '/kg'); return r && `Paper ${r}`; },
  'board_rates.ply_3': v => `3-ply sheet ${rs(v)}`, 'board_rates.ply_5': v => `5-ply sheet ${rs(v)}`,
  'board_rates.ply_7': v => `7-ply sheet ${rs(v)}`,
  'selling_rate_per_kg': v => `sell ${rs(v)}/kg`, 'making.corrugation_by_qty': v => { const r = range((v || []).map(s => s?.per_kg), '/kg'); return r && `corrugation ${r}`; },
  'printing.flexo_makeready': v => `flexo ${rs(v)}/colour`, 'operations.slot_crease.per_1000': v => `slotting ${rs(v)}/1,000`,
  'carton.boards': v => { const r = range(Object.values(v || {}).filter(b => b && b.offered !== false).map(b => b.per_kg), '/kg'); return r && `Board ${r}`; },
  'materials.top_sheet_per_kg': v => `top sheet ${rs(v)}/kg`,
  'printing.offset_plate': v => `offset plate ${rs(v)}`, 'printing.offset_per_1000': v => `run ${rs(v)}/1,000`,
  'carton.folder_gluer.per_1000': v => `folder-gluer ${rs(v)}/1,000`,
  'commercial.margin_pct': v => `Margin ${num(v)}%`, 'making.min_job_value': v => `min job ${rs(v)}`,
  'operations.die_cut.per_1000': v => `die-cut ${rs(v)}/1,000`, 'finishing.gloss_lam_per_m2': v => `gloss ${lamRs(v)}`,
  'printing.digital_per_m2': v => `digital ${rs(v)}/m²`,
  'rigid.greyboard': v => { const r = range(rigidTicked(v, 'greyboard').map(b => b?.per_kg), '/kg'); return r && `Greyboard ${r}`; },
  'rigid.wraps': v => { const w = rigidTicked(v, 'wraps').filter(Boolean); const k = range(w.filter(x => x.unit !== 'm2').map(x => x.rate), '/kg');
    const m = range(w.filter(x => x.unit === 'm2').map(x => x.rate), '/m²'); return [k, m].filter(Boolean).length ? `wrap ${[k, m].filter(Boolean).join(', ')}` : null; },
  'rigid.hand.assembly_per_box': v => `assembly ${rs(v)}/box`,
};
// the rows of a rigid table that are ticked under Factory & capability
const rigidTicked = (table, what) => (get(S.draft, `capability.rigid.${what}`) || []).map(t => Object.entries(table || {}).find(([k]) => sameKey(k, t))?.[1]);
function shortList(paths, n = 4) {
  const out = [];
  for (const p of paths) {
    if (out.length >= n || !ESS_SHORT[p]) continue;
    const t = ESS_SHORT[p](get(S.draft, p));
    if (t) out.push(t);
  }
  return out.join(' · ');
}
// one line of what a folded step holds, e.g. "Plate ₹1.5/cm² · ₹500/colour · ₹250/1,000"
function secSummary(st) {
  const sec = st.sec, d = S.draft, cap = d.capability || {}, ops = d.operations || {};
  const lab = (k, v) => (S.cat.choices[k] || {})[v] || v;
  const many = (list, n = 3) => list.length > n ? `${list.slice(0, n).join(', ')} +${list.length - n}` : list.join(', ');
  const has = p => st.paths.includes(p);
  if (st.ess) return shortList(st.paths) || genericSummary(st);
  switch (sec.id) {
    case 'profile': return [d.profile?.name, d.profile?.city, d.profile?.phone].filter(Boolean).join(' · ') || 'Not filled in yet';
    case 'corrugated': return [(cap.flute_combos || []).length ? many(cap.flute_combos, 6) : (cap.plies || []).length ? `${(cap.plies || []).join(', ')}-ply` : null,
      { reels: 'paper reels', sheets: 'bought sheets', both: 'reels and sheets' }[d.board_source || 'reels']].filter(Boolean).join(' · ');
    case 'designs': case 'designs_carton': case 'designs_rigid': {
      const n = selectedDesigns(sec.material).size;
      return designsChosen(sec.material) ? `${n} design${n === 1 ? '' : 's'}` : `${n} designs, from your box styles`;
    }
    case 'dies': return (d.dies || []).length ? `${d.dies.length} die${d.dies.length > 1 ? 's' : ''} held` : 'None yet · optional';
    case 'capability': return [many((cap.print_methods || []).filter(x => x !== 'none').map(x => lab('print_method', x))) || 'Plain only',
      (cap.finishes || []).filter(x => x !== 'none').length ? many(cap.finishes.filter(x => x !== 'none').map(x => lab('finish', x)).map(s => s.replace(' lamination', ' lam'))) : null,
      `min ${num(cap.min_qty)} boxes`].filter(Boolean).join(' · ');
    case 'price': return d.method === 'weight' ? `By box weight · sell ${rs(d.selling_rate_per_kg)}/kg` : 'By material';
    case 'board': {
      const grades = Object.values(get(d, 'materials.grades') || {}).filter(g => g && g.offered !== false);
      const bfs = grades.flatMap(g => [g.top_bf, g.medium_bf, g.inner_bf].filter(x => x != null)).map(Number);
      const out = has('materials.grades') ? [`${grades.length} grade${grades.length === 1 ? '' : 's'}`] : [];
      if (has('materials.grades') && bfs.length) out.push(`BF ${Math.min(...bfs)}–${Math.max(...bfs)}`);
      if (has('materials.paper_bf')) { const r = range(Object.values(get(d, 'materials.paper_bf') || {}), '/kg'); if (r) out.push(`paper ${r}`); }
      if (has('materials.starch_per_kg')) out.push(`starch ${rs(get(d, 'materials.starch_per_kg'))}/kg`);
      if (has('board_rates.inward_freight_pct')) out.push(`freight ${num(get(d, 'board_rates.inward_freight_pct'))}%`);
      return out.join(' · ') || genericSummary(st);
    }
    case 'flexo': return [has('printing.flexo_plate_per_cm2') && `Plate ${rs(get(d, 'printing.flexo_plate_per_cm2'))}/cm²`,
      has('printing.flexo_makeready') && `${rs(get(d, 'printing.flexo_makeready'))}/colour`,
      has('printing.flexo_per_1000') && `${rs(get(d, 'printing.flexo_per_1000'))}/1,000`].filter(Boolean).join(' · ');
    case 'carton': { const b = Object.values(get(d, 'carton.boards') || {}).filter(x => x && x.offered !== false);
      return [`${b.length} board${b.length === 1 ? '' : 's'}`, range(b.map(x => x.per_kg), '/kg')].filter(Boolean).join(' · '); }
    case 'finishing': {
      const lam = [['finishing.gloss_lam_per_m2', 'Gloss'], ['finishing.matte_lam_per_m2', 'matte']]
        .filter(([p]) => has(p)).map(([p, n]) => `${n} ${lamRs(get(d, p))}`);
      const fin = [['finishing.varnish_per_m2', 'varnish'], ['finishing.spot_uv_per_m2', 'spot UV']]
        .filter(([p]) => has(p)).map(([p, n]) => `${n} ${rs(get(d, p))}/m²`);
      return lam.length || fin.length ? [...lam, ...fin].join(' · ') : genericSummary(st);
    }
    case 'rigid_board': return has('rigid.greyboard') ? ESS_SHORT['rigid.greyboard'](get(d, 'rigid.greyboard')) || genericSummary(st) : genericSummary(st);
    case 'rigid_wrap': return has('rigid.wraps') ? ESS_SHORT['rigid.wraps'](get(d, 'rigid.wraps')) || genericSummary(st) : genericSummary(st);
    case 'wastage': return [`${num(get(d, 'materials.wastage_pct'))}% board`,
      get(d, 'materials.print_wastage_pct') != null ? `${num(get(d, 'materials.print_wastage_pct'))}% print` : null,
      get(d, 'materials.finish_wastage_pct') != null ? `${num(get(d, 'materials.finish_wastage_pct'))}% finishing` : null].filter(Boolean).join(' · ');
    case 'other': { const oc = (d.other_charges || []).filter(c => c && c.name); return oc.length ? many(oc.map(c => c.name)) : 'None'; }
    case 'commercial': return [has('commercial.margin_pct') && `Margin ${num(get(d, 'commercial.margin_pct'))}%`,
      has('making.min_job_value') && `min job ${rs(get(d, 'making.min_job_value'))}`,
      `GST ${num(get(d, 'commercial.gst_pct'))}%`, `valid ${num(get(d, 'commercial.validity_days'))} days`].filter(Boolean).join(' · ');
  }
  if (sec.ops) { const on = (sec.op_keys || []).filter(k => ops[k]?.offered).map(opName); return on.length ? many(on) : 'None switched on'; }
  return genericSummary(st);
}
// any other step: its first few values as typed
function genericSummary(st) {
  const d = S.draft, lab = (k, v) => (S.cat.choices[k] || {})[v] || v, vals = [];
  for (const [path, label, unit, , when] of st.sec.fields) {
    if (!st.paths.includes(path) || !shown(when) || vals.length >= 3) continue;
    const v = get(d, path);
    let t = null;
    if (unit.startsWith('multi:')) { const l = (v || []).map(x => lab(unit.slice(6), String(x))); t = l.length ? l.slice(0, 4).join(', ') : null; }
    else if (unit.startsWith('table:') || unit === 'calibration' || unit === 'date') t = null;
    else if (SELECTS.includes(unit)) t = lab(unit, v);
    else if (unit === 'bool') t = `${label}: ${v ? 'yes' : 'no'}`;
    else if (unit === 'mm×mm') t = Array.isArray(v) ? `${v[0]} × ${v[1]} mm` : null;
    else if (v == null || v === '') t = BLANK_MEANS[path] ? `${label}: ${BLANK_MEANS[path].toLowerCase()}` : null;
    else if (typeof v === 'string' && isNaN(Number(v))) t = v;
    else if (unit.startsWith('₹')) t = `${label} ${rs(v)}${unit.slice(1)}`;
    else t = `${label} ${num(v)}${unit === '%' ? '%' : unit ? ' ' + unit : ''}`;
    if (t) vals.push(t);
  }
  return vals.join(' · ');
}
function changedOf(st) {
  const ts = flow().changed[st.id] || 0;
  return ts ? `changed ${fmtDate(ts)}` : '';
}

// ---------------------------------------------------------------- one step (the brand's folded-step look)
function stepCard(R, st, state, n) {
  const f = flow(), err = errIn(st.paths), typ = typicalOf(st);
  const sum = state === 'open' ? null : state === 'locked' ? el('span', { class: 'sts' }, 'Pick what you make first')
    : el('span', { class: 'sts' }, typ.all ? el('span', { class: 'typtag' }, 'Typical') : null, ' ', secSummary(st));
  const meta = state === 'next' ? el('span', { class: 'stnext' }, 'Next')
    : state === 'done' && R.ret ? (changedOf(st) ? el('span', { class: 'stdate' }, changedOf(st)) : null) : null;
  const head = el('button', { type: 'button', class: 'sthead', id: 'hb-' + st.id, 'aria-expanded': String(state === 'open'),
    'aria-controls': 'sb-' + st.id, disabled: state === 'locked', onclick: () => toggleStep(st.id, head) },
  el('span', { class: 'stn' + (!err && (state === 'done' || (state === 'open' && (R.ret || f.done[st.id]))) ? ' ok' : ''), 'aria-hidden': 'true' },
    err ? '!' : state === 'done' || (state === 'open' && (R.ret || f.done[st.id])) ? '✓' : String(n)),
  el('span', { class: 'stt' }, st.title),
  TABBED(st.group) || st.group === 'common' ? el('span', { class: 'scopetag ' + st.group }, SCOPE_TAG[st.group]) : null,
  sum, meta, el('i', { class: 'dot', title: 'Changes not saved here', 'aria-label': 'Not saved' }),
  state === 'done' || state === 'later' ? el('span', { class: 'stgo' }, 'Open') : null,
  el('span', { class: 'chev', 'aria-hidden': 'true' }));
  const node = el('section', { class: `stp ${state}` + (err ? ' err' : '') + (pathsDirty(st.paths) ? ' dirty' : ''),
    id: 'sec-' + st.id, 'data-step': st.id, 'aria-labelledby': 'hb-' + st.id }, el('h2', { class: 'sth' }, head));
  node._st = st;
  if (state !== 'open') return node;
  const nx = nextOf(R, st);
  const need = () => (st.id === 'profile' ? missing() : []);
  const btn = el('button', { type: 'button', class: 'btn', onclick: () => confirmStep(R, st, nx) });
  const nudge = el('span', { class: 'typnudge' });
  const paint = () => {
    const nd = need(), t = typicalOf(st);
    btn.disabled = nd.length > 0;
    btn.textContent = nd.length ? `Fill ${nd.map(x => x[1]).join(' / ')} to continue` : nextLabel(R, st, nx);
    nudge.textContent = t.n ? `✓ Typical values · ${t.n} unchecked` : '';
  };
  paint();
  const body = el('div', { class: 'stbody', id: 'sb-' + st.id }, ...st.body, el('div', { class: 'stfoot' }, nudge, btn));
  body.addEventListener('input', paint);
  // editing a field and leaving it valid also counts as done
  body.addEventListener('change', () => { paint(); if (!need().length) { f.done[st.id] = true; saveFlow(); } });
  node.append(body);
  return node;
}

function stateOf(R, st) {
  if (noTypes() && st.group !== 'top') return 'locked';
  if (!isClosed(st.id)) return 'open';
  return R.ret || flow().done[st.id] ? 'done' : 'later';
}

// "More rates": the sections after Essentials, one closed row until opened
function moreGroup(R, g, steps, nodes) {
  if (!steps.length) return null;
  const key = `${R.view}:${g}`, f = flow(), open = !!f.more[key];
  const typ = steps.every(s => typicalOf(s).all);
  const btn = el('button', { type: 'button', class: 'moretoggle', id: 'mb-' + g, 'aria-expanded': String(open), onclick: () => {
    f.more[key] = !open;
    if (open && steps.some(s => s.id === f.cur[R.view])) f.cur[R.view] = null;
    saveFlow();
    S.anchor = { el: 'mb-' + g, top: btn.getBoundingClientRect().top };
    render();
  } },
  el('span', { class: 'mt' }, `More rates (${steps.length}) ${open ? '▾' : '▸'}`),
  el('span', { class: 'sts' }, (typ ? 'All Typical · ' : '') + steps.map(s => s.title).join(', ')),
  el('i', { class: 'dot', 'aria-label': 'Not saved' }), el('span', { class: 'chev', 'aria-hidden': 'true' }));
  return el('div', { class: 'moregroup' + (open ? ' open' : '') + (steps.some(s => pathsDirty(s.paths)) ? ' dirty' : '')
    + (steps.some(s => errIn(s.paths)) ? ' err' : ''), id: 'more-' + g }, btn, open ? el('div', { class: 'morebody' }, nodes) : null);
}


// ---------------------------------------------------------------- returning factory: Monthly price update
const pubCache = new Map();
async function priceOf(rc, spec, qty) {
  try {
    const q = await api.price({ rate_card: rc, spec, breaks: [qty] });
    return q.can_make ? q.breaks[0].per_box : null;
  } catch { return null; }
}
function pricePublished(smp, qty) {
  const key = `${S.id}|${S.server.updated}|${smp.id}|${qty}`;
  if (!pubCache.has(key)) pubCache.set(key, priceOf(S.server.data, smp.spec, qty));
  return pubCache.get(key);
}
const pct = (a, b) => (a && b != null ? (b - a) / a * 100 : null);
const deltaText = d => (d == null || Math.abs(d) < 0.05 ? '—' : `${d > 0 ? '+' : ''}${d.toFixed(1)}%`);
function otherDirtyNames(R) {
  const mon = R.mon.map(m => m.f[0]);
  const names = [];
  for (const g of R.groups) for (const st of R.lists[g]) if (pathsDirty(st.paths.filter(p => !mon.includes(p)))) names.push(st.title);
  if (dirtyViews().factory) names.push('Factory & capability');
  return names;
}
function monthlyFoot(R) {
  const others = otherDirtyNames(R);
  return [el('button', { type: 'button', class: 'btn', 'data-mpublish': '1', disabled: !isDirty(), onclick: publish }, 'Save new prices'),
    el('span', { class: 'muted small' }, !isDirty() ? 'Nothing changed yet.' : others.length ? `Also saves: ${others.join(', ')}.` : 'Nothing else changed.')];
}
// the Monthly prices view: a top-level view beside Quotation, so the monthly variables sit apart from the box-type tabs
function monthlyView() {
  const R = S.steps = buildSteps('quote');
  const wrap = el('div');
  wrap.append(el('div', { class: 'vhead' }, el('h1', {}, 'Monthly prices'), el('span', { class: 'badge warn' }, 'Update when mill prices move')),
    monthlyCard(R) || el('p', { class: 'muted' }, 'No monthly prices for this factory yet.'));
  return wrap;
}
// the mill prices (each under its box type's scope), what they do to the quotes, publish
function monthlyCard(R) {
  if (!R.mon.length) return null;
  const paths = R.mon.map(m => m.f[0]);
  const last = fmtDate(flow().changed.monthly);
  const head = el('button', { type: 'button', class: 'mhead', 'aria-expanded': String(open), onclick: () => {
    S.monthlyOpen = !open;
    const f = flow();
    if (open) f.closed[closedKey('monthly')] = true; else delete f.closed[closedKey('monthly')];
    saveFlow();
    S.anchor = { el: 'mupd', top: head.getBoundingClientRect().top };
    render();
  } },
  el('span', { class: 'mt' }, 'Monthly price update'),
  open ? null : el('span', { class: 'sts' }, shortList(paths, 3)),
  last ? el('span', { class: 'stdate' }, `last: ${last}`) : null,
  el('i', { class: 'dot', 'aria-label': 'Not saved' }), el('span', { class: 'chev', 'aria-hidden': 'true' }));
  const card = el('section', { class: 'mupd' + (open ? ' open' : '') + (pathsDirty(paths) ? ' dirty' : '') + (errIn(paths) ? ' err' : ''),
    id: 'mupd', 'aria-label': 'Monthly price update' }, head);
  if (!open) return card;
  card.append(el('p', { class: 'muted small intro' }, 'Your mill prices. Change what moved this month and see what it does to your quotes.'),
    ...R.groups.map(g => {
      const list = R.mon.filter(m => m.home === g);
      return list.length ? el('div', { class: 'mgroup' }, el('span', { class: 'scopetag ' + g }, SCOPE_TAG[g]),
        el('div', { class: 'formgrid' }, list.map(m => fieldInput(...m.f)))) : null;
    }).filter(Boolean),
    // no "Effect on your quotes" box (founder, Dec)
    el('div', { class: 'mfoot', id: 'mfoot' }, monthlyFoot(R)));
  card.addEventListener('focusin', e => { if (e.target.matches('input')) livePreview(); });
  card.addEventListener('input', monthlyEffectSoon);
  return card;
}
async function monthlyEffect() {
  const host = $('meffect');
  if (!host) return;
  const rows = await Promise.all(quoteTabs().map(async t => {
    const smp = sampleOf(t);
    if (!smp) return null;
    const qty = smp.spec.quantity || 1000;
    const [a, b] = await Promise.all([pricePublished(smp, qty), priceOf(S.draft, smp.spec, qty)]);
    return { t, smp, qty, a, b };
  }));
  if (!$('meffect')) return;
  $('meffect').replaceChildren(...rows.filter(Boolean).map(({ t, smp, qty, a, b }) => {
    const d = pct(a, b);
    return el('div', { class: 'erow' }, el('span', { class: 'el' }, el('span', { class: 'scopetag ' + t }, SCOPE_TAG[t]), ` ${smp.label} ×${num(qty)}`),
      el('span', { class: 'ev num' }, a == null ? '–' : inr(a, 2), ' → ', el('b', {}, b == null ? 'can\'t make' : inr(b, 2))),
      el('span', { class: 'ed' + (d > 0.05 ? ' up' : d < -0.05 ? ' down' : '') }, deltaText(d)));
  }));
}
const monthlyEffectSoon = debounce(monthlyEffect);
// the monthly card and its publish row: the Monthly view has no savebar, so updateSavebar hands them over here
function refreshMonthly() {
  const R = S.steps, m = $('mupd');
  if (!R || !m) return;
  m.classList.toggle('dirty', pathsDirty(R.mon.map(x => x.f[0])));
  $('mfoot')?.replaceChildren(...monthlyFoot(R));
}

function savebarState() {
  return isDirty() ? 'Not saved yet: live quotes still use your last saved rates.'
    : 'Saved. Snaplogo uses these rates for your quotes.';
}
function stateNodes() {
  const n = S.errPaths.length;
  if (n) return [`${n} field${n === 1 ? ' needs' : 's need'} a fix · `,
    el('button', { type: 'button', class: 'linkish', onclick: () => { S.focusErr = true; render(); } }, 'Go to first →')];
  return [savebarState()];
}
function updateSavebar() {
  refreshMonthly();
  const bar = document.querySelector('.savebar[data-rate]');
  if (!bar) return;
  const st = bar.querySelector('.state');
  st.replaceChildren(...stateNodes());
  st.classList.toggle('dirty', isDirty());
  st.classList.toggle('err', S.errPaths.length > 0);
  bar.querySelector('[data-discard]').classList.toggle('hidden', !isDirty());
  bar.querySelector('[data-publish]').disabled = !isDirty();
  if (S.view !== 'quote' && S.view !== 'factory') return;
  // unpublished dots on the tabs, the band heads, the steps and the step list
  document.querySelectorAll('.qtabs [data-tab]').forEach(b => b.classList.toggle('dirty', dirtyIn(b.dataset.tab)));
  document.querySelector('.band.common')?.classList.toggle('dirty', dirtyIn('common'));
  document.querySelectorAll('.stp').forEach(n => n._st && n.classList.toggle('dirty', pathsDirty(n._st.paths)));
  document.querySelectorAll('.moregroup').forEach(n => {
    const g = n.id.slice(5);
    n.classList.toggle('dirty', (S.steps?.lists[g] || []).some(s => s.more && pathsDirty(s.paths)));
  });
  const R = S.steps;
  if (!R) return;
  const m = $('mupd');
  if (m) m.classList.toggle('dirty', pathsDirty(R.mon.map(x => x.f[0])));
  // no "What needs attention" strip (founder, Dec)
  if ($('mfoot')) $('mfoot').replaceChildren(...monthlyFoot(R));
}

function tabBar(tabs) {
  if (!tabs.length) {
    return el('div', { class: 'qtabs-empty' }, 'Pick what you make first. ',
      el('button', { type: 'button', class: 'linkish', onclick: () => go('factory', 'make') }, 'What you make →'));
  }
  const all = tabs;
  const errT = t => (S.steps?.lists[t] || []).some(s => errIn(s.paths));
  const bar = el('div', { class: 'qtabs ftabs', role: 'tablist', 'aria-label': 'Box type' }, all.map(t =>
    el('button', { type: 'button', role: 'tab', 'data-tab': t, id: 'tab-' + t, 'aria-selected': t === S.tab ? 'true' : 'false',
      'aria-controls': 'tabpanel', class: `ftab ${t}` + (t === S.tab ? ' on' : '') + (dirtyIn(t) ? ' dirty' : '') + (errT(t) ? ' err' : ''),
      title: errT(t) ? 'A field in this tab needs a fix' : dirtyIn(t) ? 'Changes not saved in this tab' : null,
      onclick: () => switchTab(t) },
    TAB_LABEL[t], el('i', { class: 'dot', 'aria-hidden': 'true' }), el('b', { class: 'bang', 'aria-hidden': 'true' }, '!'))));
  bar.addEventListener('keydown', e => {                // arrow keys move between tabs
    const i = all.indexOf(S.tab), j = e.key === 'ArrowRight' ? i + 1 : e.key === 'ArrowLeft' ? i - 1 : -1;
    if (j >= 0 && j < all.length) { switchTab(all[j]); document.getElementById('tab-' + all[j])?.focus(); }
  });
  return el('div', { class: 'tabhead' }, bar, tabs.length === 1
    ? el('button', { type: 'button', class: 'linkish small addtype', onclick: () => go('factory', 'make') }, '+ Add a box type') : null);
}

// What a tab's price also uses from For every box type, read live from the draft, with a link down to edit it.
// On a phone it is one line.

function savebar(view) {
  return el('div', { class: 'savebar sticky', 'data-rate': '1', id: 'savebar' },
    el('span', { class: 'state' + (isDirty() ? ' dirty' : '') + (S.errPaths.length ? ' err' : '') }, stateNodes()),
    el('button', { type: 'button', class: 'btn ghost sm' + (isDirty() ? '' : ' hidden'), 'data-discard': '1', onclick: discard,
      'aria-label': 'Discard changes', title: 'Discard changes' },
      el('span', { class: 'dicon', 'aria-hidden': 'true' }, '↺'), el('span', { class: 'dtext' }, 'Discard'), el('span', { class: 'long' }, 'changes')),
    el('button', { type: 'button', class: 'btn line viewswitch', onclick: () => go(view === 'factory' ? 'quote' : 'factory') },
      view === 'factory' ? 'Next →' : '← Factory & capability'),
    el('button', { type: 'button', class: 'btn', 'data-publish': '1', disabled: !isDirty(), onclick: publish },
      'Save'));
}

// the hand-off at the end of a tab: the next tab, or the shared rates
function handoff(R, g) {
  const nextTab = R.groups.slice(R.groups.indexOf(g) + 1).find(x => TABBED(x) && R.lists[x].length);
  if (nextTab) return el('button', { type: 'button', class: 'handoff', onclick: () => { switchTab(nextTab); scrollToNode(document.querySelector('.band.type')); } },
    `Next: ${TAB_LABEL[nextTab]} →`);
  const first = R.lists.common.find(s => !s.more);
  return first ? el('button', { type: 'button', class: 'handoff', onclick: () => { setCur(first.id); S.scrollTo = 'sec-' + first.id; render(); } },
    'Next: For every box type →') : null;
}

// Both views: three bands that never fold (Your factory · By box type · For every box type); in them, steps.
function rateView(view) {
  const [title, lead] = VIEW_TEXT[view];
  const R = S.steps = buildSteps(view);
  focusError(R);
  if (S.jump) jumpPrep(R);
  const tab = curTab(), tabs = quoteTabs();
  const cards = list => list.map((st, i) => [st, stepCard(R, st, stateOf(R, st), i + 1)]);
  const groupNodes = g => {
    const all = cards(R.lists[g] || []);
    const main = all.filter(([s]) => !s.more), more = all.filter(([s]) => s.more);
    const firstMoved = main.findIndex(([s]) => s.moved);
    return [main.map(([, n], i) => [i === firstMoved ? el('h3', { class: 'tabsub' }, g === 'rigid' ? 'Offset printing for the wrap' : 'Flute board for litho-lam') : null, n]),
      moreGroup(R, g, more.map(([s]) => s), more.map(([, n]) => n))];
  };
  const wrap = el('div');
  wrap.append(el('div', { class: 'vhead' }, el('h1', {}, title),
    view === 'quote' ? el('span', { class: 'badge warn' }, 'Update when mill rates change') : null),
  el('p', { class: 'lead' }, lead));
  const left = el('div', { class: 'secs' });
  if (view === 'quote') left.append(...[monthlyCard(R)].filter(Boolean));
  // simple workspace (7 Dec 2026): no "On this page", "Jump to" or live sample quote, in either view
  if (view === 'factory') {
    const make = secBody(secById('make'));
    left.append(el('section', { class: 'band fac', 'aria-labelledby': 'bh-top' },
      el('div', { class: 'bandhead' }, el('h2', { id: 'bh-top' }, 'Your factory'),
        el('p', { class: 'muted small' }, 'Who you are, and the box types you make.')),
      groupNodes('top'),
      make ? el('section', { class: 'makestrip', id: 'sec-make', 'aria-labelledby': 'h-make' },
        el('h3', { id: 'h-make' }, 'What you make'), ...make) : null));
  }
  const panel = el('div', { class: `tabpanel ${tab || ''}`, id: 'tabpanel', role: 'tabpanel', 'aria-labelledby': tab ? 'tab-' + tab : null },
    tab ? el('p', { class: 'muted small tabintro' }, TAB_INTRO[view][tab]) : null,
    tab ? groupNodes(tab) : null,
    null,                          // no "Also in your … price" card (founder, Dec)
    tab && !(R.lists[tab] || []).filter(x => !x.more).slice(-1).some(x => !isClosed(x.id)) ? handoff(R, tab) : null);
  left.append(el('section', { class: `band type ${tab || ''}`, 'aria-labelledby': 'bh-type' },
    // no "By box type / You make …" heading (founder, Dec): the tabs say it
    el('h2', { id: 'bh-type', class: 'sr-only' }, 'By box type'),
    tabBar(tabs), tabs.length ? panel : null));
  const common = el('section', { class: 'band common' + (dirtyIn('common', view) ? ' dirty' : ''), id: 'sec-common', 'aria-labelledby': 'bh-common' },
    el('div', { class: 'bandhead' }, el('h2', { id: 'bh-common' }, 'For every box type',
      el('i', { class: 'dot', title: 'Changes not saved here', 'aria-hidden': 'true' })),
    el('p', { class: 'muted small' }, COMMON_INTRO[view])),
    groupNodes('common'));
  // while a shared rate has focus, the live quote shows one sample per type
  common.addEventListener('focusin', () => { if (!S.commonFocus) { S.commonFocus = true; livePreview(); } });
  common.addEventListener('focusout', () => setTimeout(() => {
    if (S.commonFocus && !common.contains(document.activeElement)) { S.commonFocus = false; livePreview(); }
  }, 0));
  left.append(common, savebar(view));
  wrap.append(el('div', { class: 'rc solo' }, left));
  setTimeout(livePreview, 0);
  return wrap;
}

// ---------------------------------------------------------------- live sample quote
// It follows the active tab, in both views: that type's samples (mono carton: only the routes the factory runs).
// While a common field has focus: one sample per type.
function samplesFor(tab) {
  const bk = backings();
  return [...S.cat.samples, ...(S.cat.rigid_samples || [])].filter(s => (!tab || s.tab === tab) && quoteTabs().includes(s.tab) && (!s.backing || bk.includes(s.backing)));
}
function sampleOf(tab) {
  const list = samplesFor(tab);
  const want = S.samples[tab];
  return list.find(s => s.id === want) || list[0] || null;
}

const livePreview = debounce(async () => {
  monthlyEffect();                                   // the monthly card's effect on quotes still updates
  const host = $('live');
  if (!host) return;
  const bar = $('pricebar');
  const tab = S.tab;
  if (S.commonFocus && quoteTabs().length > 1) {
    const rows = await Promise.all(quoteTabs().map(async t => {
      const smp = sampleOf(t);
      if (!smp) return null;
      try {
        const q = await api.price({ rate_card: S.draft, spec: smp.spec, breaks: [1000] });
        return [t, smp, q.can_make ? q.breaks[0].per_box : null];
      } catch { return [t, smp, null]; }
    }));
    const ok = rows.filter(Boolean);
    if (!$('live') || !S.commonFocus) return;
    host.replaceChildren(el('h3', {}, 'Live sample quote'),
      el('div', { class: 'big' }, 'You are editing a rate every box type uses, so here is one sample of each.'),
      el('table', { class: 'mini' }, ok.map(([t, smp, p]) => el('tr', {}, el('td', {}, el('b', {}, TAB_LABEL[t]), el('div', { class: 'muted small' }, smp.label)),
        el('td', { class: 'num' }, p == null ? 'Can\'t make' : `${inr(p, 2)} a box`)))),
      el('div', { class: 'muted small' }, 'At 1,000 boxes, using the rates you have typed (not saved yet).'));
    if (bar) bar.textContent = ok.map(([t, , p]) => `${TAB_LABEL[t]} ${p == null ? '–' : inr(p, 2)}`).join(' · ') + ' at 1,000';
    return;
  }
  const sample = sampleOf(tab);
  if (!sample) {
    host.replaceChildren(el('h3', {}, 'Live sample quote'), el('p', { class: 'muted small' }, 'Pick what you make to see a sample quote.'));
    if (bar) bar.textContent = 'No sample yet';
    return;
  }
  const head = [el('h3', {}, 'Live sample quote', tab && quoteTabs().length > 1 ? el('span', { class: 'ttag ' + tab }, TAB_LABEL[tab]) : null),
    el('div', { class: 'big' }, 'Updates as you type, before you save.'),
    el('div', { class: 'seg samplesw', role: 'group', 'aria-label': 'Sample box' }, samplesFor(tab).map(s => el('button', { type: 'button', class: s.id === sample.id ? 'on' : '', 'aria-pressed': String(s.id === sample.id),
      onclick: () => { S.samples[tab] = s.id; livePreview(); } }, s.label))),
    el('div', { class: 'muted small' }, sample.detail)];
  let body;
  try {
    const q = await api.price({ rate_card: S.draft, spec: sample.spec, breaks: [500, 1000, 2000, 5000] });
    if (!q.can_make) {
      body = [el('div', { class: 'flags' }, q.cannot.map(c => el('div', { class: 'flag no' }, c))),
        el('p', { class: 'muted small' }, 'You can\'t make this sample with your current capabilities, so such briefs won\'t reach you.')];
      if (bar) bar.textContent = `${sample.label}: can't make`;
    } else {
      body = [el('table', { class: 'mini' }, q.breaks.map(b => el('tr', {}, el('td', {}, `${num(b.qty)} boxes`),
        el('td', { class: 'num' }, inr(b.per_box, 2) + ' a box')))),
      q.review.length ? el('div', { class: 'flags' }, q.review.map(c => el('div', { class: 'flag' }, c))) : null,
      el('details', { style: { marginTop: '10px' } }, el('summary', { class: 'small' }, 'Breakdown at 1,000'), quoteBreakdown(q.selected))];
      const at = q.breaks.find(b => b.qty === 1000) || q.breaks[0];
      // unpublished rates: the change against what brands are quoted today ("₹12.31 a box +2.9%")
      const was = isDirty() ? await pricePublished(sample, at.qty) : null;
      const d = was ? pct(was, at.per_box) : null;
      const moved = d != null && Math.abs(d) >= 0.05;
      if (moved) body.splice(1, 0, el('div', { class: 'muted small pubdelta' }, `At ${num(at.qty)}: saved ${inr(was, 2)} → now ${inr(at.per_box, 2)} (${deltaText(d)})`));
      if (bar) bar.replaceChildren(el('span', {}, sample.label), ' ', el('b', {}, inr(at.per_box, 2)), ' a box',
        moved ? el('span', { class: 'bdelta' + (d > 0 ? ' up' : ' down') }, deltaText(d)) : el('span', { class: 'bat' }, ` at ${num(at.qty)} ▲`));
    }
  } catch (e) {
    body = [el('div', { class: 'error-box' }, e.message)];
  }
  if (S.commonFocus && quoteTabs().length > 1) return;     // focus moved to a shared rate meanwhile
  host.replaceChildren(...head, ...body.filter(Boolean));
}, 350);

// ---------------------------------------------------------------- inbox
async function refreshInbox(rerender = true) {
  if (!S.id) return;
  try { S.inbox = await api.makerQuotes(S.id); } catch { return; }
  renderHeader();
  if (rerender && S.view === 'inbox' && !S.open) render();
}

const TODO = ['estimate', 'needs_review'];
function inboxView() {
  const wrap = el('div');
  wrap.append(el('h1', {}, 'Quote requests'),
    el('p', { class: 'lead' }, 'Every brief your factory can make arrives here already priced from your rate card. Check it, adjust if needed, and send.'));
  const groups = { todo: q => TODO.includes(q.status), sent: q => ['confirmed', 'adjusted'].includes(q.status), declined: q => q.status === 'declined' };
  const counts = Object.fromEntries(Object.entries(groups).map(([k, f]) => [k, S.inbox.filter(f).length]));
  wrap.append(el('div', { class: 'filters' }, [['todo', 'To review'], ['sent', 'Sent'], ['declined', 'Declined']].map(([k, t]) =>
    el('button', { type: 'button', class: 'chip' + (S.filter === k ? ' on' : ''), onclick: () => { S.filter = k; render(); } }, `${t} ${counts[k] || ''}`))));
  const list = S.inbox.filter(groups[S.filter]);
  if (!list.length) {
    wrap.append(el('div', { class: 'panel-card empty' }, S.filter === 'todo'
      ? 'No requests waiting. Open the brand studio in another tab, describe a box and tap "Get quotes" to see one arrive.'
      : 'Nothing here yet.'));
    return wrap;
  }
  wrap.append(el('div', { class: 'qlist' }, list.map(q => {
    const f = q.brief?.fields || {};
    const title = [f.product_name?.text || f.category?.text, f.style?.text].filter(Boolean).join(' · ') || q.brief_id;
    return el('button', { type: 'button', class: 'qitem' + (q.sample_request ? ' sample' : ''), onclick: () => { S.open = q.id; S.edits = null; render(); } },
      el('div', {}, el('div', { class: 't' }, q.sample_request ? el('span', { class: 'badge hot sampletag' }, 'Sample request') : null, title),
        el('div', { class: 'm' }, `${num(q.qty)} boxes · inside ${dims(f.inner_dims?.value)} · ${q.spec ? printText(q.spec) : f.print_method?.text || ''}` +
          `${f.city?.value ? ' · ' + f.city.value : ''} · ${ago(q.created)}`),
        (q.review || []).length ? el('div', { class: 'm', style: { color: 'var(--ask)' } }, '⚠ ' + q.review.join(' · ')) : null),
      el('div', { class: 'p' }, el('b', {}, inr(q.per_box, 2)), el('div', { class: 'm' }, 'per box'), statusPill(q.status)));
  })));
  return wrap;
}

// the print as priced: "Offset, 4 colours" (a rigid wrap or card carton prints offset straight on the sheet)
const printText = sp => (sp.print_method === 'none' ? 'No print'
  : `${printLabels(sp.route === 'rigid' ? 'rigid' : sp.material, sp.backing)[sp.print_method] || sp.print_method}, ${sp.print_colours} colour${sp.print_colours > 1 ? 's' : ''}`);

// The Brief panel: the brand's own details, then the box as priced. "our pick" marks what the brand didn't choose.
const BRAND_OWN = new Set(['user', 'chat', 'rules', 'image', 'photo']);
function briefRows(sp, f) {
  const E = S.cat.enums, C = S.cat.choices || {}, F = S.cat.fields;
  const pick = (...keys) => keys.length && keys.every(k => !f[k] || !BRAND_OWN.has(f[k].source));
  const row = (label, text, ours) => text ? [el('dt', {}, label), el('dd', {}, text, ours
    ? el('span', { class: 'badge suggested', style: { marginLeft: '6px' } }, 'our pick') : null)] : null;
  const own = k => f[k] ? row(F[k], f[k].text, !BRAND_OWN.has(f[k].source)) : null;
  if (!sp) return ['style', 'inner_dims', 'product_dims', 'material', 'print_method', 'finish', 'quantity', 'city', 'notes'].map(own);
  const r = sp.route, d = (S.cat.designs || []).find(x => x.code === sp.design);
  const pm = printText(sp);
  const extras = (sp.extras || []).map(x => C.extras?.[x] || E.extras?.[x] || x).join(', ');
  const made = r === 'rigid' ? 'Rigid' : r === 'card' ? 'Mono carton' : r === 'litholam' ? 'Carton on flute (litho-lam)' : 'Corrugated';
  return [
    own('product_name'), own('category'),
    row('Box', d ? (/^\d/.test(d.code) ? `${d.code} · ${d.name}` : d.name) : E.style[sp.style] || sp.style, pick('design', 'style')),
    own('inner_dims'), own('product_dims'), own('items_per_box'),
    row('Made of', made, pick('material', 'backing', 'design')),     // a rigid design chosen = rigid chosen
    ...(r === 'rigid' ? [row('Greyboard', `${sp.greyboard_mm} mm`, pick('greyboard_mm')), row('Wrap paper', E.wrap?.[sp.wrap] || sp.wrap, pick('wrap')),
      sp.closure && sp.closure !== 'none' ? row('Closure', E.closure?.[sp.closure] || sp.closure, pick('closure')) : null]
      : r === 'card' ? [row('Carton board', `${E.carton_board?.[sp.carton_board] || sp.carton_board} ${sp.carton_gsm} GSM`, pick('carton_board', 'carton_gsm'))]
        : [row('Board', `${sp.ply}-ply ${sp.flute}-flute${r === 'litholam' ? '' : ', ' + (E.board_colour?.[sp.board_colour] || sp.board_colour)}`, pick('ply', 'flute', 'strength'))]),
    row('Print', pm + (sp.print_method !== 'none' && sp.print_sides === 'both' ? ', both sides' : ''), pick('print_method', 'print_look', 'print_colours')),
    sp.finish && sp.finish !== 'none' ? row('Finish', E.finish?.[sp.finish] || sp.finish, pick('finish')) : null,
    extras ? row('Extras', extras, pick('extras')) : null,
    sp.insert && sp.insert !== 'none' ? row('Insert', E.insert?.[sp.insert] || sp.insert, pick('insert')) : null,
    ...['quantity', 'quantity_breaks', 'city', 'pincode', 'needed_in_days', 'outer_shipper', 'artwork', 'sample', 'notes'].map(own),
  ].filter(Boolean);
}

function reviewView() {
  const q = S.inbox.find(x => x.id === S.open);
  if (!q) { S.open = null; return inboxView(); }
  const b = q.brief || {}, f = b.fields || {}, eff = b.effective || {};
  const wrap = el('div');
  wrap.append(el('button', { type: 'button', class: 'btn ghost sm', onclick: () => { S.open = null; render(); } }, '← All requests'),
    el('h1', { style: { marginTop: '8px' } }, `${f.product_name?.text || f.category?.text || 'Box'} · ${num(q.qty)} boxes`),
    el('p', { class: 'lead' }, `Request ${q.brief_id} · received ${ago(q.created)}`, ' ', statusPill(q.status)));

  // left: spec card + visuals + routing. The box itself is listed from what was priced (q.spec), so every item in the
  // price shows here, and only the fields of its route (no ply or flute on a rigid box) (QA factory 3, 4)
  const rows = briefRows(q.spec, f);
  const v3 = el('div'), vd = el('div', { class: 'dl' });
  const left = el('div', {},
    el('div', { class: 'panel-card speccard' }, el('h2', { style: { fontSize: '17px', marginBottom: '10px' } }, 'Brief'),
      el('dl', {}, rows), b.assets?.logo ? el('div', { style: { marginTop: '10px' } }, el('div', { class: 'muted small' }, 'Logo supplied'),
        el('img', { class: 'logo-img', src: b.assets.logo, alt: 'Brand logo' })) : null),
    el('div', { class: 'viz' }, v3, vd),
    b.geometry ? el('div', { style: { marginTop: '10px' } }, dielineStats(b.geometry, q.layout)) : null,
    el('h3', { class: 'section-h' }, 'Production routing (from your rates)'), routingTable(q.routing || []),
    el('ul', { class: 'explain' }, (q.explain || []).map(x => el('li', {}, x))));
  setTimeout(() => {
    DRAW.unit = 'mm';
    const viewer = createBoxViewer(v3);
    viewer.set({ style: eff.style, dims: b.geometry?.outer_mm || [300, 200, 100], logo: b.assets?.logo,
      colour: b.box_colour || (eff.board_colour === 'white' ? 'white' : 'kraft'), look: eff.print_look });
    renderDieline(vd, b.geometry);
  }, 0);

  // right: editable draft + actions
  let edits = { lines: null, one: null };
  const editable = TODO.includes(q.status);
  const lead = el('input', { type: 'number', value: q.lead_days, min: 1, 'aria-label': 'Lead time in days', style: { maxWidth: '90px' } });
  // die and plates are never priced from rates (founder, 8 Dec): the factory types its die price here if it charges one
  const dieIn = el('input', { type: 'number', min: 0, step: 1, inputmode: 'numeric', placeholder: 'Optional', 'aria-label': 'Die price in rupees, one-time',
    style: { maxWidth: '140px' } });
  const dieVal = () => (dieIn.value === '' ? 0 : Math.max(0, Math.round(Number(dieIn.value) || 0)));
  const note = el('textarea', { rows: 2, placeholder: 'Note to the brand (optional), e.g. "Board upgraded to 5-ply for this size"' });
  const reason = el('select', {}, ['Quantity too small', 'No capacity right now', 'Cannot make this spec', 'Price would be too high', 'Other']
    .map(r => el('option', {}, r)));
  const doAct = async (action) => {
    const body = { action, note: note.value.trim() || undefined };
    if (action === 'adjust') Object.assign(body, { lines: edits.lines, one_time: edits.one, lead_days: Number(lead.value), die_inr: dieVal() || undefined });
    if (action === 'decline') body.reason = reason.value;
    try { await api.quoteAction(q.id, body); toast(action === 'decline' ? 'Declined' : 'Sent to the brand'); }
    catch (e) { toast(e.message); if (e.status === 409) { S.open = null; await refreshInbox(false); render(); } return; }
    S.open = null; await refreshInbox(false); render();
  };
  const changed = () => {
    const orig = q.lines.map(l => l.per_box).join() + q.one_time.map(o => o.inr).join() + q.lead_days;
    const now = (edits.lines ? q.lines.map(l => edits.lines[l.key]).join() : q.lines.map(l => l.per_box).join()) +
      (edits.one ? q.one_time.map(o => edits.one[o.key]).join() : q.one_time.map(o => o.inr).join()) + lead.value;
    return orig !== now || dieVal() > 0;
  };
  let pb = q.per_box;
  const sendBtn = el('button', { type: 'button', class: 'btn lg', onclick: () => doAct(changed() ? 'adjust' : 'approve') });
  const label = () => {
    const die = dieVal();
    sendBtn.textContent = changed() ? `Send ${inr(pb, 2)} a box${die ? ` + die ${inr(die, 0)}` : ''}` : `Approve and send ${inr(pb, 2)}`;
  };
  dieIn.addEventListener('input', label);
  const breakdown = quoteBreakdown(q, {
    editable, onChange: (lines, one, total) => { edits = { lines, one }; pb = total; label(); },
  });
  lead.addEventListener('input', label);
  label();
  const right = el('div', { class: 'panel-card' },
    el('h2', { style: { fontSize: '17px', marginBottom: '4px' } }, editable ? 'Draft quote from your rate card' : 'Quote sent',
      editable ? infoBtn('review.lines', 'the draft quote lines') : null),
    (q.review || []).length ? el('div', { class: 'flags' }, q.review.map(r => el('div', { class: 'flag' }, r))) : null,
    q.sample_request ? el('div', { class: 'gnote samplenote', role: 'note' }, el('span', {}, el('b', {}, 'Sample first. '),
      `Your sample rate: ${inr(q.sample_request.inr, 0)} ${q.sample_request.unit === 'set' ? 'a set' : 'a box'}`
      + (q.sample_request.days != null ? `, ready in ${q.sample_request.days} days` : '') + '. The order below is what follows if the sample is approved.')) : null,
    breakdown,
    q.shipper ? el('div', { class: 'muted small shipline' }, `Also: ${num(q.shipper.qty)} outer shippers (plain RSC, ${q.shipper.board}, inside `
      + `${q.shipper.inner_mm.join(' × ')} mm, ${q.shipper.n} carton${q.shipper.n > 1 ? 's' : ''} each) at ${inr(q.shipper.per_shipper, 2)} each, ${inr(q.shipper.total, 0)} in the total.`) : null,
    editable ? el('div', { class: 'actions' },
      el('div', { class: 'field' }, lab('Lead time (working days)', 'review.lead_days'), lead),
      el('div', { class: 'field' }, el('label', {}, 'Die price, one-time (₹)'), dieIn,
        el('div', { class: 'muted small' }, 'Only if you charge for a new die. Leave empty if not.')),
      el('div', { class: 'field' }, lab('Note to the brand', 'review.note'), note),
      sendBtn,
      el('details', {}, el('summary', { class: 'small' }, 'Decline this request'),
        el('div', { class: 'row', style: { marginTop: '8px' } }, reason, el('button', { type: 'button', class: 'btn danger', onclick: () => doAct('decline') }, 'Decline'),
          infoBtn('review.decline_reason', 'the decline reason'))))
      : el('p', { class: 'muted small' }, q.status === 'declined' ? `Declined: ${q.decline_reason || ''}` : `Sent ${q.responded_at ? ago(q.responded_at) : ''}.`),
    saveDieButton(q));
  wrap.append(el('div', { class: 'review' }, left, right));
  return wrap;
}

// A confirmed quote that paid for a new die: offer to keep the die so repeat orders skip the charge.
function holdsDie(design, inner) {
  const s = a => [...a.slice(0, 2)].sort((x, y) => y - x).concat(a.slice(2));
  return (S.draft.dies || []).some(d => String(d.design) === String(design) && d.inner_mm &&
    s(d.inner_mm).every((x, i) => Math.abs(x - s(inner)[i]) <= 3));
}

function saveDieButton(q) {
  if (!['confirmed', 'adjusted'].includes(q.status) || S.makerApi === false) return null;
  const eff = q.brief?.effective || {}, f = q.brief?.fields || {};
  const die = (q.final?.one_time || q.one_time || []).find(o => o.key === 'die' && !o.reused && o.inr > 0);
  const design = eff.design || f.design?.value, inner = eff.inner_dims || f.inner_dims?.value;
  if (!die || !design || !Array.isArray(inner)) return null;
  if (holdsDie(design, inner)) return el('p', { class: 'muted small' }, 'You hold this die: repeat orders skip the die charge.');
  return el('button', { type: 'button', class: 'btn line sm', style: { marginTop: '10px' }, onclick: async e => {
    e.currentTarget.disabled = true;
    const body = { design, inner_mm: inner.map(Number), flute: q.board?.flute || eff.flute || undefined, ups: q.layout?.ups || 1,
      kind: /rotary/i.test(die.label || '') ? 'rotary' : 'flat',
      note: `Made for request ${q.brief_id}${f.product_name?.text ? ' (' + f.product_name.text + ')' : ''}` };
    try { applyMaker(await req('POST', `/api/makers/${S.id}/dies`, body)); toast('Die saved. Repeat orders skip the die charge.'); render(); }
    catch (err) { toast(err.status === 404 ? 'Saving dies is not open yet.' : err.message); if (err.status === 404) { S.makerApi = false; render(); } }
  } }, 'Save this die for repeat orders');
}

// ---------------------------------------------------------------- quote a job (was Test and calibrate)
// research/maker-quote-tool/BUILD.md. A lead (pasted text, up to 3 photos) is read by POST …/leads/read (rules first,
// "Read with AI" only for what they miss); what it filled turns amber and one Undo reverts the whole read. The fast
// form (Box / Board / Print / Order) is the same brand brief the old test sent: POST …/test prices it on this page's
// draft rates, exactly as a brand's instant quote. The right panel fills in order: 3D (as soon as there is a size),
// dieline and sheet, price and breaks, cost split, quote text. Outputs and My jobs come from jobs.js (agent J).
// "Compare with your quote" sits under the price: "This quote only" (adjust_pct, outputs only, never rates). The
// form is kept per factory in this browser; the lead text and photos stay in memory only.
const TEST_SIZE = { corrugated: [250, 180, 80, 1000], carton: [60, 60, 150, 2000], rigid: [200, 150, 60, 500] };
const TEST_FIRST = { corrugated: ['0427', '0201'], carton: ['TUCK', '0427'], rigid: ['R-LID', 'R-BOOK'] };
const TEST_STYLES = { corrugated: ['mailer', 'rsc', 'tuck_end', 'crash_lock', 'hsc', 'fol', 'telescope', 'tray', 'sleeve'],
  carton: ['tuck_end', 'crash_lock', 'sleeve', 'tray', 'mailer', 'telescope'] };
const testKey = () => `snaplogo.maker.test.${S.id}`;
const saveTests = () => store(testKey(), S.tests);
const gapPct = (a, b) => (a - b) / b * 100;
const signed = (x, d = 1) => `${x >= 0 ? '+' : '−'}${Math.abs(x).toFixed(d)}%`;
const MM_IN = 25.4;

// the job on screen beyond the form: the lead, its read (amber keys, Undo), the per-quote adjustment, outputs
const Q = { lead: '', photos: [], amber: new Set(), undo: null, read: null, busy: false, api: null, adjust: 0, applied: null,
  text: '', seq: 0, cmpOpen: false, jobs: undefined, from: null, prefilled: {} };
function resetQuote(keepPrefill = true) {
  Object.assign(Q, { lead: '', photos: [], amber: new Set(), undo: null, read: null, busy: false, adjust: 0, applied: null, text: '', cmpOpen: false, from: null,
    jobId: null, jobName: '' });
  if (!keepPrefill) Q.prefilled = {};
}

async function loadTestOpts() {
  const sig = JSON.stringify([S.id, S.draft.capability, S.draft.carton?.boards, S.draft.materials?.grades, S.draft.rigid?.greyboard, S.draft.rigid?.wraps]);
  if (S.testOpts && S.testOptsSig === sig) return;
  S.testOpts = await req('POST', `/api/makers/${S.id}/test/options`, { data: S.draft });
  S.testOptsSig = sig;
}

function greyDefault(offered, dims) {                 // pricing.rigid_greyboard_default: by the longest side
  const m = Math.max(...dims), want = m <= 150 ? 1.5 : m <= 300 ? 2 : m <= 450 ? 2.5 : 3;
  return offered.length ? offered.reduce((a, b) => (Math.abs(b - want) < Math.abs(a - want) || (Math.abs(b - want) === Math.abs(a - want) && b > a) ? b : a)) : want;
}
const keep = (v, list, dflt) => (list.map(String).includes(String(v)) ? v : dflt ?? list[0]);

// the designs a brand can pick in this box type (a mono carton: those made the chosen way, card or on flute)
function testDesigns(type, t) {
  const all = S.testOpts[type]?.designs || [];
  if (type !== 'carton') return all;
  return all.filter(d => d.routes.includes(t.backing === 'card' ? 'card' : 'litholam'));
}

// keeps every pick valid for this factory (its lists change under Factory & capability) and returns the job
function testState() {
  const o = S.testOpts, tabs = o.types;
  if (!tabs.includes(S.testType)) S.testType = tabs.includes(S.tab) ? S.tab : tabs[0];
  const type = S.testType, to = o[type];
  const [l, w, h, q] = TEST_SIZE[type];
  const t = S.tests[type] ||= { l, w, h, quantity: q, breaks: '', print_sides: 'outside', coverage: type === 'corrugated' ? 'logo' : 'full',
    finish: 'none', extras: [], insert: 'none', items_per_box: 1, features: [], design_status: 'new', actual: '', yours: {}, oneYours: {} };
  t.yours ||= {}; t.oneYours ||= {}; t.extras ||= []; t.features ||= []; t.unit = t.unit === 'in' ? 'in' : 'mm';
  t.side = t.side === 'outside' ? 'outside' : 'inside';
  if (type === 'carton') t.backing = keep(t.backing, to.backings, to.backings[0] || 'flute');
  const ds = testDesigns(type, t), codes = ds.map(d => d.code);
  if (codes.length) t.design = keep(t.design, codes, TEST_FIRST[type].find(c => codes.includes(c)) || codes[0]);
  else { t.design = null; t.style = keep(t.style, TEST_STYLES[type] || ['telescope']); }
  const base = t.design ? ds.find(d => d.code === t.design).base : t.style;
  if (type === 'rigid') {
    t.greyboard_mm = to.greyboards.includes(Number(t.greyboard_mm)) ? Number(t.greyboard_mm) : greyDefault(to.greyboards, [t.l, t.w, t.h]);
    t.wrap = keep(t.wrap, to.wraps, to.wraps.includes('art') ? 'art' : to.wraps[0]);
    const clos = to.closures.filter(c => c !== 'magnet' || t.design === 'R-BOOK');
    t.closure = keep(t.closure, clos, keep({ 'R-BOOK': 'magnet', 'R-DRAW': 'ribbon' }[t.design] || 'none', clos, 'none'));
    t.insert = keep(t.insert, to.inserts, 'none');
    t.prints = to.prints;
  } else {
    const b = to.boards[base] || Object.values(to.boards)[0] || { plies: [3], flutes: { 3: ['E'] }, grades: ['standard'], colours: ['kraft'] };
    const plies = type === 'carton' ? [3] : (b.plies.length ? b.plies : [3]);
    t.ply = Number(keep(t.ply, plies, plies[0]));
    const fl = b.flutes[t.ply] || b.flutes[String(t.ply)] || [];
    t.flute = keep(t.flute, fl, fl[0] || null);
    t.strength = keep(t.strength, to.grades.map(g => g.key), 'standard');
    t.board_colour = keep(t.board_colour, to.colours, 'kraft');
    t.kraft_shade = keep(t.kraft_shade, to.shades || ['natural'], 'natural');   // corrugated only; natural = BF price
    t.insert = keep(t.insert, to.inserts, 'none');
    if (type === 'carton') {
      const cbs = to.carton_boards;
      t.carton_board = keep(t.carton_board, cbs.map(c => c.key), cbs[0]?.key);
      const gs = cbs.find(c => c.key === t.carton_board)?.gsm || [];
      t.carton_gsm = Number(keep(t.carton_gsm, gs, gs.includes(300) ? 300 : gs[0]));
      t.prints = to.prints_by_backing[t.backing] || ['offset'];
    } else t.prints = to.prints;
    t._flutes = fl; t._plies = plies; t._usual = b.usual ? (b.usual[t.ply] || b.usual[String(t.ply)] || []) : null;
  }
  t.print_method = keep(t.print_method, t.prints, t.prints.find(p => p !== 'none') || 'none');
  t._maxCol = t.print_method === 'digital' ? 4 : Math.max(1, Math.min(6, o.max_colours || 4));
  if (t.print_method === 'none') t.print_colours = 0;
  else t.print_colours = Math.min(t._maxCol, Math.max(1, Number(t.print_colours) || (type === 'corrugated' ? 1 : 4)));
  t.finish = keep(t.finish, o.finishes, 'none');
  t.extras = t.extras.filter(x => o.extras.includes(x));
  return t;
}

// "2,000, 5k, 1.5k 10000": commas inside a number are thousands; k = thousand. A minus, a fraction or a number out of
// range is reported (QA factory 10-12), never silently changed. The quantity itself is always kept in the table.
function readBreaks(text) {
  const bad = [], out = [];
  for (const raw of String(text || '').replace(/(\d),(?=\d{2,3}\b)/g, '$1').split(/[\s,;\/]+/).filter(Boolean)) {
    const m = raw.match(/^(\d+(?:\.\d+)?)\s*(k|K|l|L|lakh)?$/);
    const n = m ? Math.round(Number(m[1]) * ({ k: 1e3, K: 1e3, l: 1e5, L: 1e5, lakh: 1e5 }[m[2]] || 1) * 1000) / 1000 : NaN;
    if (!Number.isInteger(n) || n < 10 || n > 1e6) bad.push(raw); else out.push(n);
  }
  return { out, bad };
}
function parseBreaks(text, q) {
  const v = readBreaks(text).out.filter(n => n !== q);      // the quantity itself is always in the table (QA factory 12)
  return v.length ? [...new Set([q, ...v])].sort((a, b) => a - b).slice(0, 5) : null;
}
const QTY_MAX = 1e6;
// what stops a price, in words an owner can act on (QA factory 1, 9); null when the job can be priced
function testProblem(t) {
  const dims = [t.l, t.w, t.h].map(v => (v === '' || v == null ? NaN : Number(v)));
  if (dims.some(v => !(v > 0))) return 'Enter the length, width and height';
  if (dims.some(v => v < 20)) return 'Each side must be at least 20 mm';
  if (dims.some(v => v > 1500)) return 'Each side can be up to 1,500 mm';
  const q = t.quantity === '' || t.quantity == null ? NaN : Number(t.quantity);
  if (!Number.isFinite(q)) return 'Enter the number of boxes';
  if (!Number.isInteger(q)) return 'Boxes must be a whole number';
  if (q < 10) return 'Boxes must be at least 10';
  if (q > QTY_MAX) return `Boxes can be up to ${num(QTY_MAX)}`;
  const bad = readBreaks(t.breaks).bad;
  if (bad.length) return `Also price at: ${bad.map(x => `"${x}"`).join(', ')} isn't a whole number of boxes from 10 to ${num(QTY_MAX)}`;
  return null;
}

// the brief sent to the server: every field a brand brief carries for this box type
function testFields() {
  const type = S.testType, t = S.tests[type];
  const f = { material: type, inner_dims: [t.l, t.w, t.h].map(Number), quantity: Number(t.quantity), design_status: t.design_status,
    print_method: t.print_method, print_colours: t.print_method === 'none' ? 0 : t.print_colours,
    print_sides: t.print_sides, coverage: t.coverage, finish: t.finish, extras: t.extras };
  if (t.side === 'outside') f.dims_side = 'outside';      // the server takes off this factory's board (8 Dec)
  if (t.design) f.design = t.design; else f.style = t.style;
  const br = parseBreaks(t.breaks, f.quantity);
  if (br) f.quantity_breaks = br;
  if (type === 'rigid') return Object.assign(f, { greyboard_mm: t.greyboard_mm, wrap: t.wrap, closure: t.closure, insert: t.insert });
  Object.assign(f, { insert: t.insert, items_per_box: Number(t.items_per_box) || 1, features: t.features });
  if (type === 'carton') f.backing = t.backing;
  if (type === 'carton' && t.backing === 'card') return Object.assign(f, { carton_board: t.carton_board, carton_gsm: t.carton_gsm });
  Object.assign(f, { ply: t.ply, strength: t.strength });
  if (t.flute) f.flute = t.flute;
  if (type === 'corrugated') f.board_colour = t.board_colour;
  if (type === 'corrugated' && t.board_colour !== 'white' && t.kraft_shade && t.kraft_shade !== 'natural') f.kraft_shade = t.kraft_shade;
  return f;
}
const sizeOk = t => !testProblem(t);

// ---- fields (a lead read or a saved job) into the form. Returns the form keys it set (the amber ones) and notes.
// Keys follow POST …/test (BUILD.md contract); inner_dims → size, quantity_breaks → breaks, material → type.
// "Lead asks for art card. You don't offer it, so this is priced on grey-back duplex." (8 Dec: was "carton board
// art … so it is gd2"): option names, never internal keys; a dropped extra says it is left out, and where to turn it on.
const leadWord = (k, v) => S.cat.choices?.[k]?.[v] ?? S.cat.enums?.[k]?.[v] ?? (k === 'ply' ? `${v}-ply` : k === 'flute' ? `${v}-flute`
  : k === 'print_colours' ? `${v} colours` : String(v).replace(/_/g, ' '));
const LEAD_WHERE = { extras: 'Factory & capability, Finishing techniques', finish: 'Factory & capability, Finishes',
  carton_board: 'Quotation, Mono carton boards', ply: 'Factory & capability', flute: 'Factory & capability',
  print_method: 'Factory & capability', design: 'Factory & capability, designs' };
function leadMiss(k, v, got) {
  const low = t => (/^[A-Z]{2}/.test(t) ? t : t.charAt(0).toLowerCase() + t.slice(1));
  const asked = [].concat(v).filter(x => !(Array.isArray(got) && got.map(String).includes(String(x))));
  const say = asked.map(x => low(leadWord(k, x))).join(', ');
  const where = LEAD_WHERE[k] ? ` To quote it, turn it on under ${LEAD_WHERE[k]}.` : '';
  if (Array.isArray(v)) return `Lead asks for ${say}. You don't offer it, so it's left out.${where}`;
  return `Lead asks for ${say}. You don't offer it, so this is priced with ${got == null || got === '' ? 'none' : low(leadWord(k, got))}.${where}`;
}
const FORM_KEYS = ['design', 'style', 'quantity', 'ply', 'flute', 'strength', 'board_colour', 'kraft_shade', 'print_method', 'print_colours', 'print_sides',
  'coverage', 'finish', 'extras', 'insert', 'items_per_box', 'features', 'design_status', 'backing', 'carton_board', 'carton_gsm',
  'greyboard_mm', 'wrap', 'closure'];
const NOT_FORM = new Set(['board', 'material', 'type', 'inner_dims', 'quantity_breaks', 'dims_unit', 'units', 'dims_side', 'board_gsm', 'gsm', 'bf', 'board_bf', 'gsm_layers', 'bf_layers']);
const gsmList = v => (Array.isArray(v) ? v : String(v ?? '').split(/[^\d.]+/)).map(Number).filter(n => n >= 60 && n <= 600);
function closestGrade(gsms, grades) {
  if (!gsms.length) return null;
  let best = null;
  for (const g of grades) {
    const m = String(g.label).match(/(\d+)\/(\d+)\/(\d+)/);
    if (!m) continue;
    const layers = m.slice(1).map(Number);
    const want = gsms.length === 1 ? [gsms[0], gsms[0], gsms[0]] : gsms.length === 2 ? [gsms[0], gsms[1], gsms[0]] : gsms.slice(0, 3);
    const d = layers.reduce((a, x, i) => a + Math.abs(x - want[i]), 0);
    if (!best || d < best.d) best = { key: g.key, label: g.label, d };
  }
  return best;
}
function applyFields(f, { amber = true } = {}) {
  const set = new Set(), notes = [];
  if (!f || typeof f !== 'object') return { set, notes };
  const o = S.testOpts, mat = f.material || f.type;
  if (mat) {
    if (o.types.includes(mat)) { if (mat !== S.testType) { S.testType = mat; } set.add('type'); }
    else notes.push(`The lead asks for ${TAB_LABEL[mat] || mat}, which you don't make.`);
  }
  const t = testState();
  const want = {};
  if (Array.isArray(f.inner_dims) && f.inner_dims.length === 3 && f.inner_dims.every(v => Number(v) > 0)) {
    [t.l, t.w, t.h] = f.inner_dims.map(v => Math.round(Number(v) * 10) / 10);
    if (f.dims_unit === 'in' || f.units === 'in') t.unit = 'in';
    t.side = f.dims_side === 'outside' ? 'outside' : 'inside';
    set.add('size');
  }
  for (const k of FORM_KEYS) if (f[k] != null && f[k] !== '') { want[k] = f[k]; t[k] = Array.isArray(f[k]) ? f[k].slice() : f[k]; }
  if (want.design) t.style = undefined;
  if (Array.isArray(f.quantity_breaks)) {
    const q = Number(t.quantity);
    t.breaks = f.quantity_breaks.map(Number).filter(n => n > 0 && n !== q).join(', ');
    if (t.breaks) set.add('breaks');
  }
  const gs = gsmList(f.board_gsm ?? f.gsm_layers ?? f.gsm);
  if (gs.length && S.testType !== 'rigid' && !(S.testType === 'carton' && t.backing === 'card') && f.strength == null) {
    const g = closestGrade(gs, o[S.testType].grades || []);
    if (g) {
      want.strength = g.key; t.strength = g.key;
      notes.push(`Lead says ${gs.join('/')} GSM${f.bf || f.board_bf ? `, ${[].concat(f.bf ?? f.board_bf).join('/')} BF` : ''}: closest grade is ${g.label}.`);
    }
  }
  testState();                                         // anything this factory doesn't offer falls back to a valid pick
  for (const [k, v] of Object.entries(want)) {
    const got = t[k];
    if (Array.isArray(v) ? JSON.stringify(v) === JSON.stringify(got) : String(v) === String(got)) set.add(k);
    else notes.push(leadMiss(k, v, got));
  }
  if (amber) {
    const extra = Object.entries(f).filter(([k, v]) => !FORM_KEYS.includes(k) && !NOT_FORM.has(k) && v != null && v !== '' && typeof v !== 'object');
    if (extra.length) notes.push('Also in the lead: ' + extra.map(([k, v]) => `${k.replace(/_/g, ' ')} ${v}`).join(' · '));
  }
  saveTests();
  return { set, notes };
}

// ---- jobs.js (agent J): outputs and My jobs; null when it isn't there yet
async function jobsMod() {
  if (Q.jobs !== undefined) return Q.jobs;
  try { Q.jobs = await import('./jobs.js'); if (typeof Q.jobs.renderOutputs !== 'function') Q.jobs = null; } catch { Q.jobs = null; }
  return Q.jobs;
}
const jobsCtx = () => ({ makerId: S.id, req, toast, el, inr });

// first visit for a factory (nothing kept in this browser): start from its last saved job, else the rate card
async function prefillFromJobs() {
  if (Q.prefilled[S.id]) return false;
  Q.prefilled[S.id] = true;
  if (Object.keys(S.tests || {}).length) return false;
  try {
    const r = await req('GET', `/api/makers/${S.id}/jobs`);
    const j = (r?.jobs || [])[0];
    if (!j) return false;
    const full = j.form ? j : await req('GET', `/api/makers/${S.id}/jobs/${j.id}`);
    if (!full?.form) return false;
    applyFields(full.form, { amber: false });
    Q.from = full.name || j.name || 'your last job';
    return true;
  } catch { return false; }
}

async function openJob(job) {
  try {
    const full = job?.form ? job : await req('GET', `/api/makers/${S.id}/jobs/${job.id}`);
    resetQuote();
    applyFields(full.form || {}, { amber: false });
    Q.adjust = Number(full.adjust_pct) || 0;
    Q.lead = full.lead_text || '';
    Q.from = full.name || null;
    Q.jobId = full.id || null; Q.jobName = full.name || '';
    S.testResult = null;
    render();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  } catch (e) { toast(e.message); }
}

function newJob() {
  if (S.tests[S.testType]) delete S.tests[S.testType];
  resetQuote();
  S.testResult = null;
  saveTests();
  render();
}

// ---------------------------------------------------------------- the view
function testView() {
  const wrap = el('div', { class: 'qj' });
  const head = el('div', { class: 'qjhead' },
    el('div', {}, el('h1', {}, 'Quote a job'), el('p', { class: 'lead qjsub' }, 'For leads from WhatsApp, calls or IndiaMART.')));
  wrap.append(head);
  if (!S.testOpts || S.testOptsBusy) {
    if (!S.testOptsBusy) {
      S.testOptsBusy = true;
      loadTestOpts().then(prefillFromJobs).catch(e => toast(e.message)).finally(() => { S.testOptsBusy = false; if (S.view === 'test') render(); });
    }
    return wrap.append(el('div', { class: 'panel-card empty' }, 'Loading your box types and designs…')), wrap;
  }
  // the lists follow Factory & capability: reload them when the card changed since
  const sig = JSON.stringify([S.id, S.draft.capability, S.draft.carton?.boards, S.draft.materials?.grades, S.draft.rigid?.greyboard, S.draft.rigid?.wraps]);
  if (sig !== S.testOptsSig) { S.testOpts = null; return testView(); }
  if (!S.testOpts.types.length) return wrap.append(el('div', { class: 'panel-card empty' }, 'Tick the box types you make under Factory & capability first.')), wrap;
  const t = testState();
  head.append(el('div', { class: 'qjtools' }, jobsMenu(), el('button', { type: 'button', class: 'btn line sm', onclick: newJob }, '+ New')));
  wrap.append(...[
    leadBox(),
    el('div', { class: 'qjgrid' }, testForm(t), resultsPanel()),
    stickyBar()].filter(Boolean));
  requestAnimationFrame(() => { fill3d(); if (S.testResult) fillResult(); else priceSoon(); });
  return wrap;
}

function jobsMenu() {
  const host = el('div', { class: 'qjjobsbody' });
  const d = el('details', { class: 'qjjobs' }, el('summary', { class: 'btn line sm' }, 'My jobs'), host);
  d.addEventListener('toggle', async () => {
    if (!d.open) return;
    host.replaceChildren(el('div', { class: 'muted small' }, 'Loading…'));
    const m = await jobsMod();
    if (!m || typeof m.renderJobs !== 'function') { host.replaceChildren(el('div', { class: 'muted small' }, 'Saved jobs are coming.')); return; }
    host.replaceChildren();
    try { await m.renderJobs(host, jobsCtx(), { onOpen: job => { d.open = false; openJob(job); } }); }
    catch (e) { host.replaceChildren(el('div', { class: 'muted small' }, e.message)); }
  });
  return d;
}

// ---- paste lead + photos
function leadBox() {
  const ta = el('textarea', { rows: 3, class: 'qjta', placeholder: 'e.g. 1000 mailer boxes, 10 × 8 × 4 in, logo print, 1 colour', 'aria-label': 'Lead message',
    maxlength: 2000, oninput: e => { Q.lead = e.target.value; } });
  ta.value = Q.lead;
  const file = el('input', { type: 'file', accept: 'image/png,image/jpeg,image/webp', multiple: true, hidden: true,
    onchange: async e => {
      const fs = [...e.target.files].slice(0, 3 - Q.photos.length);
      for (const fl of fs) { try { Q.photos.push(await readImage(fl)); } catch (err) { toast(err.message); } }
      if (e.target.files.length > fs.length) toast('Up to 3 photos');
      e.target.value = '';
      redrawLead();
    } });
  const thumbs = Q.photos.length ? el('div', { class: 'qjthumbs' }, Q.photos.map((p, i) => el('div', { class: 'qjthumb' },
    el('img', { src: p.data_url, alt: `Photo ${i + 1}` }),
    el('button', { type: 'button', 'aria-label': `Remove photo ${i + 1}`, onclick: () => { Q.photos.splice(i, 1); redrawLead(); } }, '×')))) : null;
  const photoBtn = el('button', { type: 'button', class: 'btn line sm qjphoto', disabled: Q.photos.length >= 3, onclick: () => file.click(),
    title: 'A photo gives style and print, not size.' }, '📷 Photo', Q.photos.length ? ` ${Q.photos.length}/3` : '');
  const readBtn = el('button', { type: 'button', class: 'btn sm', disabled: Q.busy, onclick: () => readLead(false) }, Q.busy ? 'Working…' : 'Generate the quote');
  return el('div', { class: 'panel-card qjlead', id: 'qjlead' },
    el('div', { class: 'lrow' }, el('label', {}, 'Write the requirements of the lead'), infoBtn('test.lead', 'Lead requirements')),
    ta, thumbs,
    el('div', { class: 'qjleadbar' }, photoBtn, infoBtn('test.photo', 'Photo'), file,
      Q.photos.length ? el('span', { class: 'muted small qjhint' }, 'A photo gives style and print, not size.') : null,
      el('span', { class: 'grow' }), readBtn),
    leadStatus());
}
function redrawLead() { const n = $('qjlead'); if (n) n.replaceWith(leadBox()); }

function leadStatus() {
  if (Q.api === false) return el('div', { class: 'qjstat muted small' }, 'Lead reading is coming. Fill the form for now.');
  const r = Q.read;
  if (!r) return null;
  const n = Q.amber.size, miss = (r.missing || []).map(k => FIELD_NAME[k] || String(k).replace(/_/g, ' '));
  const canAi = miss.length && !r.capped && !r.aiDone;
  return el('div', { class: 'qjstat small' },
    el('div', { class: 'qjstatrow' },
      el('span', {}, n ? `Read ${n} field${n > 1 ? 's' : ''}. Check the amber ones.` : 'Nothing in the lead matched the form.'),
      Q.undo ? el('button', { type: 'button', class: 'linkish small', onclick: undoRead }, 'Undo') : null),
    miss.length ? el('div', { class: 'qjstatrow' }, el('span', { class: 'qjmiss' }, `Not in the lead: ${miss.join(', ')}`),
      canAi ? el('button', { type: 'button', class: 'btn line sm', disabled: Q.busy, onclick: () => readLead(true) }, 'Read with AI') : null) : null,
    r.capped ? el('div', { class: 'muted' }, 'AI reads used up for today. Rules still read.') : null,
    r.masked ? el('div', { class: 'muted' }, 'Phone numbers and emails were hidden before the AI read.') : null,
    ...(r.notesAll || []).map(x => el('div', { class: 'qjnote' }, x)));
}
const FIELD_NAME = { inner_dims: 'size', design: 'box design', style: 'box style', quantity: 'quantity', ply: 'ply', flute: 'flute', strength: 'board grade',
  print_method: 'print', print_colours: 'colours', material: 'box type', finish: 'finish', board_colour: 'board colour', kraft_shade: 'kraft shade' };

async function readLead(ai) {
  const text = (Q.lead || '').trim();
  if (!text && !Q.photos.length) { toast('Paste the lead or add a photo'); return; }
  Q.busy = true; redrawLead();
  let r;
  try {
    r = await req('POST', `/api/makers/${S.id}/leads/read`, { text: text.slice(0, 2000), images: Q.photos.map(p => ({ data_url: p.data_url })), ai: !!ai });
    Q.api = true;
  } catch (e) {
    Q.busy = false;
    if (e.status === 404 || e.status === 405 || e.status === 501) { Q.api = false; redrawLead(); return; }
    redrawLead(); toast(e.message); return;
  }
  Q.busy = false; Q.from = null;
  if (!ai || !Q.undo) Q.undo = { tests: clone(S.tests), type: S.testType };       // one Undo for the whole read (AI included)
  const flds = { ...(r.fields || {}) };
  if (r.size?.unit === 'in' && flds.inner_dims) flds.dims_unit = 'in';             // show the size the way the lead gave it
  const outer = r.size?.side === 'outer' && Array.isArray(r.size.outer_mm) && flds.inner_dims;
  if (outer) { flds.inner_dims = r.size.outer_mm; flds.dims_side = 'outside'; }   // priced on this factory's own board
  const { set, notes } = applyFields(flds);
  if (!ai) Q.amber = new Set();
  set.forEach(k => Q.amber.add(k));
  Q.amberType = S.testType;                       // "from lead" marks the box type the lead was read into
  Q.read = { ...r, aiDone: !!ai || Q.read?.aiDone, notesAll: [...(r.notes || []).filter(x => !(outer && /^Outside size /.test(x))),
    ...(outer ? ['The lead gives the outside size. Priced on your own board, inside size shown under the price.'] : []), ...notes] };
  S.testResult = null;
  render();
}

function undoRead() {
  if (!Q.undo) return;
  S.tests = Q.undo.tests; S.testType = Q.undo.type;
  Q.undo = null; Q.amber = new Set(); Q.read = null;
  saveTests(); S.testResult = null;
  render();
}

// ---- the fast form: Box / Board / Print / Order, the rest under More
function changed(key, redraw) {
  saveTests();
  if (key && Q.amber.delete(key)) {            // checked: no longer amber
    document.querySelectorAll(`.qjform [data-k="${key}"]`).forEach(n => n.classList.remove('amber'));
  }
  if (redraw) { const n = document.querySelector('.qjform'); if (n) n.replaceWith(testForm(testState())); }
  fill3d();
  staleResult();
  priceSoon();
}

function testForm(t) {
  const type = S.testType, o = S.testOpts, to = o[type], card = type === 'carton' && t.backing === 'card';
  const E = S.cat.enums, C = S.cat.choices || {};
  const sel = (k, opts, { num: numeric, redraw, aria } = {}) => el('select', { 'aria-label': aria,
    onchange: e => { t[k] = numeric ? Number(e.target.value) : e.target.value; changed(k, redraw); } },
  (Array.isArray(opts) ? opts : Object.entries(opts)).map(([v, l]) => el('option', { value: v, selected: String(t[k]) === String(v) }, l)));
  const inp = (k, attrs = {}) => el('input', { type: 'number', inputmode: 'numeric', value: t[k], ...attrs,
    oninput: e => { t[k] = e.target.value === '' ? '' : Number(e.target.value); changed(k); } });
  const amb = k => Q.amber.has(k) && (!Q.amberType || Q.amberType === S.testType);     // not on another tab's form
  const tag = k => (amb(k) ? el('span', { class: 'qjtag' }, 'from lead') : null);
  const fld = (text, info, input, k) => el('div', { class: 'field' + (k && amb(k) ? ' amber' : ''), 'data-k': k || null },
    el('div', { class: 'lrow' }, el('label', {}, text), infoBtn(info, text), tag(k)), input);
  const labels = (keys, dict) => keys.map(k => [k, dict?.[k] || String(k).replace(/_/g, ' ')]);
  const chips = (k, list, dict) => el('div', { class: 'chips' }, list.map(x => el('button', { type: 'button', class: 'chip' + (t[k].includes(x) ? ' on' : ''),
    'aria-pressed': t[k].includes(x) ? 'true' : 'false',
    onclick: e => { t[k] = t[k].includes(x) ? t[k].filter(y => y !== x) : [...t[k], x]; e.currentTarget.classList.toggle('on'); e.currentTarget.setAttribute('aria-pressed', String(t[k].includes(x))); changed(k); } }, dict?.[x] || x)));
  const tabs = o.types;
  const typeSeg = el('div', { class: 'qtabrow' + (Q.amber.has('type') ? ' amber' : ''), 'data-k': 'type' }, el('div', { class: 'seg qtabs', role: 'group', 'aria-label': 'Box type' },
    tabs.map(x => el('button', { type: 'button', class: x === type ? 'on' : '', 'aria-pressed': x === type ? 'true' : 'false',
      onclick: () => { if (x !== type) { S.testType = x; Q.amber.delete('type'); Q.adjust = 0; S.testResult = null; saveTests(); render(); } } }, TAB_LABEL[x]))),
  tabs.length === 1 ? el('button', { type: 'button', class: 'linkish small addtype', onclick: () => go('factory', 'make') }, '+ Add a box type') : null);

  // box: design (grouped by family) or, before any designs are ticked, a bare style
  const ds = testDesigns(type, t);
  const fams = [...new Set(ds.map(d => d.family))];
  const designSel = el('select', { 'aria-label': 'Design', onchange: e => { t.design = e.target.value; changed('design', true); } },
    fams.map(fm => el('optgroup', { label: (S.cat.families || []).find(x => x.key === fm)?.label || fm }, ds.filter(d => d.family === fm).map(d =>
      el('option', { value: d.code, selected: d.code === t.design }, /^\d/.test(d.code) ? `${d.code} · ${d.name}` : d.name)))));
  const inch = t.unit === 'in';
  const show = v => (v === '' || v == null ? '' : inch ? Math.round(Number(v) / MM_IN * 100) / 100 : v);
  const dimIn = (k, name) => el('input', { type: 'number', inputmode: 'decimal', step: 'any', value: show(t[k]), 'aria-label': `${name}, ${inch ? 'inches' : 'mm'}`,
    oninput: e => { const v = e.target.value; t[k] = v === '' ? '' : Math.round(Number(v) * (inch ? MM_IN : 1) * 10) / 10; changed('size'); } });
  const unitSeg = el('div', { class: 'seg qjunit', role: 'group', 'aria-label': 'Size unit' }, ['mm', 'in'].map(u => el('button', { type: 'button',
    class: t.unit === u ? 'on' : '', 'aria-pressed': t.unit === u ? 'true' : 'false', onclick: () => { if (t.unit !== u) { t.unit = u; changed(null, true); } } }, u)));
  const sideSeg = el('div', { class: 'seg qjunit', role: 'group', 'aria-label': 'Inside or outside size' }, [['inside', 'Inside'], ['outside', 'Outside']].map(([v, l]) =>
    el('button', { type: 'button', class: t.side === v ? 'on' : '', 'aria-pressed': t.side === v ? 'true' : 'false',
      onclick: () => { if (t.side !== v) { t.side = v; changed('size', true); } } }, l)));
  const boxGroup = [
    type === 'carton' && to.backings.length ? fld('Made as', 'capability.carton_backings', sel('backing', labels(to.backings, { card: 'Card only', flute: 'On flute (litho-lam)' }), { redraw: true }), 'backing') : null,
    ds.length ? fld('Design', 'test.design', designSel, 'design')
      : el('div', {}, fld('Box style', 'test.style', sel('style', labels(TEST_STYLES[type] || ['telescope'], E.style), { redraw: true }), 'style'),
        el('p', { class: 'muted small' }, 'No designs ticked yet. ', el('button', { type: 'button', class: 'linkish small', onclick: () => go('designs') }, 'Tick your designs'))),
    el('div', { class: 'field' + (Q.amber.has('size') ? ' amber' : ''), 'data-k': 'size' },
      el('div', { class: 'lrow' }, el('label', {}, 'Size'), infoBtn('test.inner_dims', 'Size'), tag('size'),
        el('span', { class: 'grow' }), sideSeg, unitSeg, infoBtn('test.unit', 'Size unit')),
      el('div', { class: 'row3' }, dimIn('l', 'Length'), dimIn('w', 'Width'), dimIn('h', 'Height')),
      inch ? el('div', { class: 'muted small' }, `${[t.l, t.w, t.h].map(v => Math.round(Number(v) || 0)).join(' × ')} mm`) : null),
  ];
  let boardGroup;
  if (type === 'rigid') {
    const clos = to.closures.filter(c => c !== 'magnet' || t.design === 'R-BOOK');
    boardGroup = [
      el('div', { class: 'row2' }, fld('Greyboard', 'test.greyboard_mm', sel('greyboard_mm', to.greyboards.map(g => [g, `${g} mm`]), { num: true }), 'greyboard_mm'),
        fld('Wrap paper', 'test.wrap', sel('wrap', labels(to.wraps, E.wrap)), 'wrap')),
      el('div', { class: 'row2' }, fld('Closure', 'test.closure', sel('closure', labels(clos, E.closure)), 'closure'),
        fld('Insert', 'test.insert', sel('insert', labels(to.inserts, E.insert)), 'insert')),
    ];
  } else if (card) {
    const cb = to.carton_boards.find(c => c.key === t.carton_board);
    boardGroup = [el('div', { class: 'row2' },
      fld('Carton board', 'carton.boards.*.per_kg', sel('carton_board', to.carton_boards.map(c => [c.key, c.label]), { redraw: true }), 'carton_board'),
      fld('GSM', 'carton.boards.*.gsm', sel('carton_gsm', (cb?.gsm || []).map(g => [g, `${g} GSM`]), { num: true }), 'carton_gsm'))];
  } else {
    boardGroup = [
      el('div', { class: 'row2' },
        type === 'corrugated' ? fld('Ply', 'test.ply', sel('ply', t._plies.map(p => [p, `${p}-ply`]), { num: true, redraw: true }), 'ply') : null,
        fld('Flute', 'test.flute', t._flutes.length ? sel('flute', t._flutes.map(x => [x, (x.length > 1 ? `${x} (double wall)` : `${x}-flute`)
          + (t._usual && !t._usual.includes(x) ? ' · unusual for this box' : '')]))
          : el('div', { class: 'muted small' }, 'None ticked for this ply'), 'flute')),
      fld('Board grade (GSM)', 'test.strength', sel('strength', to.grades.map(g => [g.key, g.by_ply?.[String(t.ply)] || g.label])), 'strength'),
      type === 'corrugated' && to.colours.length > 1 ? fld('Board colour', 'test.board_colour', sel('board_colour', labels(to.colours, E.board_colour), { redraw: true }), 'board_colour') : null,
      type === 'corrugated' && (to.shades || []).length > 1 && t.board_colour !== 'white'
        ? fld('Kraft shade', 'test.kraft_shade', sel('kraft_shade', labels(to.shades, C.kraft_shade || E.kraft_shade)), 'kraft_shade') : null,
    ];
  }
  const pr = t.print_method !== 'none';
  const printGroup = [
    fld('Printing', 'test.print_method', printSeg(t, type, changed), 'print_method'),
    el('div', { class: 'row2' },
      pr ? fld('Colours', 'test.print_colours', sel('print_colours', Array.from({ length: t._maxCol }, (_, i) => [i + 1, i + 1 === 4 ? '4 (CMYK)' : String(i + 1)]), { num: true }), 'print_colours') : null),
    o.finishes.length > 1 ? fld('Finish', 'test.finish', sel('finish', labels(o.finishes, E.finish)), 'finish') : null,
  ];
  const orderGroup = [
    el('div', { class: 'row2' }, fld('Quantity', 'test.quantity', inp('quantity', { min: 10, max: QTY_MAX, step: 1, 'aria-label': 'Quantity' }), 'quantity'),
      fld('Also price at', 'test.quantity_breaks', el('input', { type: 'text', inputmode: 'numeric', value: t.breaks, placeholder: 'e.g. 2000, 5k',
        'aria-label': 'Also price at these quantities', oninput: e => { t.breaks = e.target.value; changed('breaks'); } }), 'breaks')),
    fld('Die price, one-time (₹)', 'test.die', el('input', { type: 'number', min: 0, step: 1, inputmode: 'numeric', value: t.die ?? '', placeholder: 'Optional',
      'aria-label': 'Die price in rupees, one-time', oninput: e => { t.die = e.target.value === '' ? '' : Math.max(0, Math.round(Number(e.target.value) || 0)); saveTests(); fillResult(); } }), 'die'),
  ];
  const moreKeys = ['coverage', 'print_sides', 'extras', 'insert', 'items_per_box', 'features', 'design_status'];
  const more = [
    pr ? el('div', { class: 'row2' }, fld('Print coverage', 'test.coverage', sel('coverage', labels(['logo', 'partial', 'full'], E.coverage)), 'coverage'),
      fld('Print sides', 'test.print_sides', sel('print_sides', labels(['outside', 'both'], E.print_sides)), 'print_sides')) : null,
    o.extras.length ? fld('Extras', 'test.extras', chips('extras', o.extras, C.extras), 'extras') : null,
    type === 'rigid' ? null : el('div', { class: 'row2' }, fld('Insert', 'test.insert', sel('insert', labels(to.inserts, E.insert)), 'insert'),
      fld('Items per box', 'test.items_per_box', inp('items_per_box', { min: 1, max: 48 }), 'items_per_box')),
    type === 'rigid' ? null : fld('Cut into the box', 'test.features', chips('features', Object.keys(S.cat.features), S.cat.features), 'features'),
  ];
  const grp = (title, kids) => el('div', { class: 'tgrp' }, el('h3', { class: 'tgh' }, title), ...kids.filter(Boolean));
  const moreOpen = moreKeys.some(k => Q.amber.has(k)) || S.testMoreOpen;
  const moreBox = el('details', { class: 'tgrp qjmore', open: moreOpen || null }, el('summary', { class: 'tgh' }, 'More: coverage, extras, insert, cut-outs'), ...more.filter(Boolean));
  moreBox.addEventListener('toggle', () => { S.testMoreOpen = moreBox.open; });
  return el('div', { class: 'panel-card testform qjform' }, typeSeg,
    Q.from ? el('div', { class: 'muted small qjfrom' }, `Started from ${Q.from}.`) : null,
    grp('Box', boxGroup),
    grp(type === 'rigid' ? 'Board, wrap and fittings' : 'Board', boardGroup),
    grp('Print', printGroup),
    grp('Order', orderGroup),
    moreBox);
}

// ---- live results: placeholders that fill in order
const ph = (text, cls = '') => el('div', { class: 'qjph ' + cls }, text);
function resultsPanel() {
  return el('div', { class: 'qjres', id: 'testres' },
    el('div', { class: 'panel-card qjviz' },
      el('div', { class: 'qjcell' }, el('div', { class: 'qjk' }, '3D'), el('div', { id: 'qj3d', class: 'qj3d' }, ph('3D appears when the size is in'))),
      el('div', { class: 'qjcell' }, el('div', { class: 'qjk' }, 'Dieline and sheet'), el('div', { id: 'qjdl', class: 'qjdl' }, ph('Dieline appears when the box and board are in')))),
    el('div', { id: 'qjprice' }, el('div', { class: 'panel-card' }, el('div', { class: 'qjk' }, 'Price'), ph('Price appears when the size and quantity are in'))),
    el('div', { id: 'qjsplit' }, el('div', { class: 'panel-card' }, el('div', { class: 'qjk' }, 'Cost split'), ph('Cost split appears with the price', 'short'))),
    el('div', { id: 'qjtext' }, el('div', { class: 'panel-card' }, el('div', { class: 'qjk' }, 'Quote text'), ph('Quote text appears with the price', 'short'))),
    el('div', { id: 'qjmore' }));
}

let viewer3d = null;
const drawUnit = () => { DRAW.unit = S.tests[S.testType]?.unit === 'in' ? 'in' : 'mm'; };
function fill3d() {
  const host = $('qj3d');
  if (!host) return;
  const t = S.tests[S.testType];
  drawUnit();
  if (!t || ![t.l, t.w, t.h].every(v => Number(v) > 0)) { viewer3d = null; host.replaceChildren(ph('3D appears when the size is in')); return; }
  const q = S.testResult, outer = q?.can_make && q.geometry?.outer_mm ? q.geometry.outer_mm : [t.l, t.w, t.h].map(Number);
  const inside = (t.side === 'outside' && q?.test?.spec?.inner_dims) || [t.l, t.w, t.h].map(Number);
  const d = t.design ? designByCode(t.design) : null;
  const colour = S.testType === 'corrugated' && t.board_colour !== 'white' ? (t.kraft_shade === 'golden' ? 'golden' : 'kraft') : 'white';
  const key = JSON.stringify([d?.code || t.style, colour]);
  try {
    if (d?.art_recipe) {
      if (viewer3d?.key === key && viewer3d.host === host && host.isConnected) viewer3d.v.set(null, outer, { inner: inside });
      else { host.replaceChildren(); viewer3d = { key, host, v: boxArtViewer(host, d.art_recipe, outer, { colour, inner: inside, yaw: -0.62, pitch: 0.42 }) }; }
    } else {
      if (!(viewer3d?.key === key && viewer3d.host === host)) { host.replaceChildren(); viewer3d = { key, host, v: createBoxViewer(host, { autoRotate: false }) }; }
      viewer3d.v.set({ style: t.style || 'mailer', dims: outer, colour, look: t.print_method === 'none' ? 'none' : 'logo' });
    }
  } catch { host.replaceChildren(ph('No 3D for this box yet')); viewer3d = null; }
}

function staleResult() {
  ['qjdl', 'qjprice', 'qjsplit', 'qjtext'].forEach(id => $(id)?.classList.add('qjstale'));
  const bar = $('qjbar'); if (bar) bar.classList.add('qjstale');
}

const priceSoon = debounce(() => runTest(), 250);
async function runTest() {
  const t = S.tests[S.testType];
  if (!t || S.view !== 'test') return;
  const problem = testProblem(t);
  if (problem) { ++Q.seq; S.testResult = null; fillResult(problem); return; }
  const seq = ++Q.seq;
  saveTests();
  let r;
  // the rate card goes along only when it has unpublished edits: the server prices the saved one in ~2 ms, so the
  // wait an owner feels is the upload and the network (QA factory 17)
  const body = { fields: testFields(), methods: t.prints };
  if (JSON.stringify(S.draft) !== JSON.stringify(S.server?.data)) body.data = S.draft;
  try { r = await req('POST', `/api/makers/${S.id}/test`, body); }
  catch (e) {
    if (seq !== Q.seq) return;
    S.testResult = null;
    fillResult(e.message);
    return;
  }
  if (seq !== Q.seq) return;
  S.testResult = r;
  fillResult();
}

const adj = x => Math.round(Number(x) * (1 + (Q.adjust || 0) / 100) * 100) / 100;
// the factory's own die price (Quote a job, Order): the quote's only one-time line. Never worked out from rates.
const dieOf = () => Math.max(0, Math.round(Number(S.tests[S.testType]?.die) || 0));
function withDie(q) {
  const die = dieOf(), one = die ? [{ key: 'die', label: 'Die', inr: die }] : [];
  const put = b => ({ ...b, one_time: one, one_time_total: die, landed_per_box: Math.round((b.per_box + die / b.qty) * 100) / 100 });
  return { ...q, selected: put(q.selected), breaks: (q.breaks || []).map(put) };
}
function fillResult(problem) {
  const q = S.testResult;
  fillMethods(q);
  ['qjdl', 'qjprice', 'qjsplit', 'qjtext'].forEach(id => $(id)?.classList.remove('qjstale'));
  if (!q) {
    Q.text = '';                                   // nothing left to copy: a stale quote can't be sent (QA factory 1)
    $('qjdl')?.replaceChildren(ph('Dieline appears when the box and board are in'));
    $('qjprice')?.replaceChildren(el('div', { class: 'panel-card' }, el('div', { class: 'qjk' }, 'Price'),
      problem ? el('div', { class: 'flag no', role: 'alert' }, problem) : ph('Price appears when the size and quantity are in')));
    $('qjsplit')?.replaceChildren(el('div', { class: 'panel-card' }, el('div', { class: 'qjk' }, 'Cost split'), ph('Cost split appears with the price', 'short')));
    $('qjtext')?.replaceChildren(el('div', { class: 'panel-card' }, el('div', { class: 'qjk' }, 'Quote text'), ph('Quote text appears with the price', 'short')));
    $('qjmore')?.replaceChildren();
    fillBar();
    return;
  }
  if (!q.can_make) {
    $('qjdl')?.replaceChildren(ph('—'));
    $('qjprice')?.replaceChildren(el('div', { class: 'panel-card' }, el('div', { class: 'qjk' }, 'Price'),
      el('h2', { class: 'qjno' }, 'You can\'t make this box with your current setup'),
      el('div', { class: 'flags' }, q.cannot.map(c => el('div', { class: 'flag no' }, c)))));
    $('qjsplit')?.replaceChildren(); $('qjtext')?.replaceChildren(); $('qjmore')?.replaceChildren();
    fillBar();
    return;
  }
  fill3d();
  fillDieline(q);
  const qd = withDie(q);
  $('qjprice')?.replaceChildren(priceCard(qd));
  $('qjsplit')?.replaceChildren(splitCard(q));
  $('qjmore')?.replaceChildren(buildDetails(q));
  fillText(qd);
  fillBar();
}

function fillDieline(q) {
  const host = $('qjdl');
  if (!host) return;
  drawUnit();
  const rigid = q.spec.route === 'rigid';
  const vd = el('div', { class: 'dl' }), sheet = el('div', { class: 'qjsheet' });
  host.replaceChildren(vd, rigid ? rigidParts(q.geometry?.rigid, 'wrap') : sheet);
  try { renderDieline(vd, q.geometry); } catch { vd.replaceChildren(ph('No dieline for this box')); }
  if (!rigid) try { renderSheet(sheet, q.layout, q.geometry.blank_mm); } catch { sheet.remove(); }
}

// ---- price: per box (with this quote's adjustment), order, one-time, breaks; then Compare with your quote
function priceCard(q) {
  const sel = q.selected, T = q.test || {}, terms = q.terms;
  const pb = adj(sel.per_box), oneT = sel.one_time_total || 0;
  const order = pb * sel.qty, before = order + oneT;
  const inSize = (T.assumed || []).find(a => a.key === 'inner_dims'), rest = (T.assumed || []).filter(a => a !== inSize);
  const assumed = [inSize ? el('div', { class: 'tassumed small' }, el('b', {}, `Inside size ${inSize.value}. `), `${inSize.why}.`) : null,
    rest.length ? el('div', { class: 'tassumed small' }, el('b', {}, 'We assumed: '),
      rest.map((a, i) => el('span', { title: a.why }, `${i ? ' · ' : ''}${a.label.toLowerCase()} ${a.value}`))) : null];
  return el('div', { class: 'panel-card tprice qjpricecard' },
    el('div', { class: 'qjk' }, 'Price'),
    el('div', { class: 'tp-top' },
      el('div', {}, el('div', { class: 'tp-big num' }, inr(pb, 2), el('small', {}, ' a box')),
        el('div', { class: 'muted small' }, `${num(sel.qty)} boxes · ${terms.lead_days} working days`),
        Q.adjust ? el('div', { class: 'small qjadjnote' }, `This quote ${signed(Q.adjust)} · rates give ${inr(sel.per_box, 2)}`) : null),
      el('dl', { class: 'tp-sum' },
        el('dt', {}, 'Boxes'), el('dd', { class: 'num' }, inr(order, 0)),
        oneT ? el('dt', {}, 'Die (one-time)') : null, oneT ? el('dd', { class: 'num' }, inr(oneT, 0)) : null,
        el('dt', {}, `Before GST (${terms.gst_pct}%)`), el('dd', { class: 'num' }, el('b', {}, inr(before, 0))))),
    q.breaks?.length > 1 ? el('table', { class: 'tbreaks' },
      el('thead', {}, el('tr', {}, el('th', {}, 'Quantity'), el('th', {}, 'Per box'), el('th', {}, 'Order (before GST)'))),
      el('tbody', {}, q.breaks.map(b => el('tr', { class: b.qty === sel.qty ? 'sel' : '' }, el('td', {}, num(b.qty)),
        el('td', { class: 'num' }, inr(adj(b.per_box), 2)), el('td', { class: 'num' }, inr(adj(b.per_box) * b.qty + (b.one_time_total || 0), 0)))))) : null,
    assumed,
    q.review.length ? el('div', { class: 'flags' }, q.review.map(r => el('div', { class: 'flag' }, r))) : null,
    el('p', { class: 'muted small' }, `${terms.freight != null ? `Freight ${inr(terms.freight, 0)}` : 'Ex-works'} · ${terms.payment} · valid ${terms.validity_days} days`),
    compareBox(q));
}

// offset is litho-laminated only on flute: a card carton and a rigid wrap print offset straight onto the sheet
// Quote a job's Printing row: the methods this factory runs for the box type, ★ = the brand studio's pick for the
// look, each with its job-total difference (filled when the price comes back: fillMethods)
const PM_HINT = { none: 'Plain board', flexo: 'Cheapest for logos', offset: 'Sharp full colour', digital: 'Best under 500', screen: 'Bold single colour' };
function printSeg(t, type, changed) {
  const lab = printLabels(type, t.backing);
  return el('div', { class: 'seg qjpm', id: 'qjpm', role: 'group', 'aria-label': 'Printing' }, t.prints.map(m => el('button', {
    type: 'button', class: t.print_method === m ? 'on' : '', 'data-m': m, 'aria-pressed': t.print_method === m ? 'true' : 'false',
    onclick: () => { if (t.print_method !== m) { t.print_method = m; changed('print_method', true); } } },
    el('b', {}, el('span', { class: 'qjstar' }), type === 'corrugated' && m === 'offset' ? 'Litho-lam' : (lab[m] || m).split(',')[0]),
    el('small', {}, PM_HINT[m] || ''), el('span', { class: 'qjpmd' }))));
}
function fillMethods(q) {
  const host = $('qjpm'), T = q?.test || {};
  if (!host) return;
  const cur = (T.methods || []).find(x => x.method === S.tests[S.testType]?.print_method);
  host.querySelectorAll('button').forEach(b => {
    const m = b.dataset.m, it = (T.methods || []).find(x => x.method === m);
    b.querySelector('.qjstar').textContent = T.method_star === m ? '★ ' : '';
    const d = b.querySelector('.qjpmd');
    if (!it || it.total == null) { d.textContent = it ? 'can\u2019t make' : ''; return; }
    const diff = cur && cur.total != null ? it.total - cur.total : null;
    d.textContent = m === cur?.method || diff == null ? '' : `${diff > 0 ? '+' : '−'}₹${Math.abs(diff).toLocaleString('en-IN')} job`;
  });
}
const printLabels = (type, backing) => ({ ...S.cat.enums.print_method, ...(type === 'rigid' || (type === 'carton' && backing === 'card') ? { offset: 'Offset' } : {}) });

function briefLine(q) {
  const s = q.spec || {}, E = S.cat.enums, d = (S.cat.designs || []).find(x => x.code === s.design);
  const box = d ? (/^\d/.test(d.code) ? `${d.code} ${d.name}` : d.name) : E.style[s.style] || s.style;
  const board = s.route === 'rigid' ? `${s.greyboard_mm} mm greyboard, ${E.wrap[s.wrap] || s.wrap}`
    : s.route === 'card' ? `${E.carton_board[s.carton_board] || s.carton_board} ${s.carton_gsm} GSM`
      : q.board?.label || `${s.ply}-ply ${s.flute}`;
  const print = s.print_method === 'none' ? 'no print' : `${printLabels(s.route === 'rigid' ? 'rigid' : s.material, s.backing)[s.print_method] || s.print_method}, ${s.print_colours} colour${s.print_colours > 1 ? 's' : ''}`;
  const extra = [s.finish && s.finish !== 'none' ? E.finish[s.finish] : null, ...(s.extras || []).map(x => S.cat.choices?.extras?.[x] || x),
    s.closure && s.closure !== 'none' ? E.closure[s.closure] : null, s.insert && s.insert !== 'none' ? E.insert[s.insert] : null].filter(Boolean);
  const od = (q.test?.assumed || []).some(a => a.key === 'inner_dims') && q.geometry?.outer_mm;   // buyer gave the outside
  const size = od ? `${od.map(Math.round).join('×')} mm outside (${s.inner_dims.map(Math.round).join('×')} inside)` : `${s.inner_dims.map(Math.round).join('×')} mm inner`;
  return `${box}, ${size}, ${board}, ${print}${extra.length ? ', ' + extra.join(', ') : ''}`;
}

// "Compare with your quote": your price → gap → This quote only; line by line folded inside
function compareBox(q) {
  const t = S.tests[S.testType], sel = q.selected;
  const gap = el('span', { class: 'tgap' });
  const onlyBtn = el('button', { type: 'button', class: 'btn sm', onclick: () => thisQuoteOnly(q) }, 'This quote only');
  const paint = () => {
    const v = Number(t.actual), ok = v > 0;
    onlyBtn.disabled = !ok;
    gap.className = 'tgap';
    if (!ok) { gap.textContent = ''; return; }
    const p = gapPct(sel.per_box, v);
    gap.textContent = Math.abs(p) < 0.5 ? '≈ same as ours' : `ours is ${signed(p)}`;
    gap.classList.add(Math.abs(p) < 2 ? 'ok' : Math.abs(p) <= 5 ? 'near' : 'far');
  };
  const yours = yoursInput(t.actual, 'price a box', v => { t.actual = v; saveTests(); paint(); });
  paint();
  const status = [];
  if (Q.adjust) status.push(el('div', { class: 'qjok small' }, `This quote at ${inr(adj(sel.per_box), 2)} a box (${signed(Q.adjust)}). Your rates are unchanged. `,
    el('button', { type: 'button', class: 'linkish small', onclick: () => { Q.adjust = 0; fillResult(); } }, 'Clear')));
  const lines = el('details', { class: 'qjlines' }, el('summary', {}, 'Line by line'));
  lines.addEventListener('toggle', () => { if (lines.open && lines.children.length === 1) lines.append(compareCard(q, t)); });
  const d = el('details', { class: 'qjcmp', open: Q.cmpOpen || null },
    el('summary', {}, 'Compare with your quote'),
    el('div', { class: 'qjcmpbody' },
      el('div', { class: 'qjyours' }, el('div', { class: 'lrow' }, el('label', {}, 'Your price a box'), infoBtn('test.actual', 'Your price')), yours, gap),
      el('div', { class: 'qjacts' },
        el('span', { class: 'qjact' }, onlyBtn, infoBtn('test.adjust_pct', 'This quote only'))),
      ...status,
      lines));
  d.addEventListener('toggle', () => { Q.cmpOpen = d.open; });
  return d;
}

function thisQuoteOnly(q) {
  const t = S.tests[S.testType], v = Number(t.actual);
  if (!(v > 0)) return;
  Q.adjust = Math.round(gapPct(v, q.selected.per_box) * 100) / 100;
  fillResult();
  toast(`This quote: ${inr(adj(q.selected.per_box), 2)} a box. Rates unchanged.`);
}


function gapCell(ours, yours) {
  const c = el('td', { class: 'tgap' });
  const paint = y => {
    c.className = 'tgap';
    const v = Number(y);
    if (!(v > 0)) { c.textContent = ''; return; }
    const p = gapPct(ours, v);
    c.textContent = Math.abs(p) < 0.5 ? '≈ same' : signed(p);
    c.classList.add(Math.abs(p) < 2 ? 'ok' : Math.abs(p) <= 5 ? 'near' : 'far');
    c.title = Math.abs(p) < 0.5 ? 'Same as yours' : `Ours is ${Math.abs(p).toFixed(1)}% ${p > 0 ? 'higher' : 'lower'} than yours`;
  };
  paint(yours);
  return [c, paint];
}

function yoursInput(val, label, onval, step = 'any') {
  return el('input', { type: 'number', step, min: 0, inputmode: 'decimal', value: val ?? '', placeholder: '—', class: 'tyours', 'aria-label': `Your ${label}`,
    oninput: e => onval(e.target.value === '' ? '' : Number(e.target.value)) });
}

// the engine's cost split in the groups an estimator's sheet uses; rows keep their own parts as the detail line
const SPLIT_GROUP = { paper: 'board', starch: 'board', bought: 'board', weight: 'board', carton_board: 'board', greyboard: 'board', wrap_paper: 'board',
  corrugation: 'conv', sheet_pasting: 'conv', pasting: 'conv', cutting: 'conv', joining: 'conv', packing: 'conv', features: 'conv', insert: 'conv',
  print: 'print', finishing: 'finish', hand_work: 'hand', closures: 'hand', other: 'other', margin: 'margin', min_job: 'min_job', tooling: 'tooling' };
const GROUP_LABEL = { board: { corrugated: 'Paper and board', carton: 'Board', rigid: 'Greyboard and wrap paper' }, conv: 'Conversion',
  print: 'Print', finish: 'Finish', hand: 'Hand work and fittings', other: 'Other charges' };
function splitGroups(rows, type) {
  const out = [], by = {};
  for (const r of rows || []) {
    const g = SPLIT_GROUP[r.key] || 'other';
    if (['margin', 'min_job', 'tooling'].includes(g)) { out.push({ key: g, label: r.label, per_box: r.per_box, parts: [] }); continue; }
    if (!by[g]) {
      const L = GROUP_LABEL[g];
      by[g] = { key: g, label: typeof L === 'object' ? L[type] || L.corrugated : L, per_box: 0, parts: [] };
      out.push(by[g]);
    }
    by[g].per_box += Number(r.per_box || 0);
    by[g].parts.push(r);
  }
  const core = new Set(['board', 'conv', 'print', 'margin']);
  return out.filter(g => core.has(g.key) || g.per_box >= 0.005).map(g => ({ ...g, per_box: Math.round(g.per_box * 100) / 100 }));
}

const SPLIT_TONE = { board: '#B98550', conv: '#5B6478', print: '#2D4F7C', finish: '#7A5BA8', hand: '#3E8A6E', other: '#A9AFBC', margin: '#17794F', min_job: '#8F5B00', tooling: '#A8432B' };
function splitCard(q) {
  const groups = splitGroups(q.selected.cost_split, S.testType).filter(g => g.per_box > 0);
  const tot = groups.reduce((a, g) => a + g.per_box, 0) || 1;
  return el('div', { class: 'panel-card qjsplitcard' },
    el('div', { class: 'qjk' }, 'Cost split', el('span', { class: 'muted' }, ` · a box at ${num(q.selected.qty)}`)),
    el('div', { class: 'qjbarviz', role: 'img', 'aria-label': groups.map(g => `${g.label} ${Math.round(g.per_box / tot * 100)}%`).join(', ') },
      groups.map(g => el('span', { style: { width: `${g.per_box / tot * 100}%`, background: SPLIT_TONE[g.key] || '#A9AFBC' } }))),
    el('div', { class: 'qjlegend' }, groups.map(g => {
      // profit reads as the owner sets it: % on cost, not its share of the price (QA factory: "12%" showed as 11%)
      const prof = g.key === 'margin' && tot > g.per_box;
      return el('div', { class: 'qjlrow' },
        el('i', { style: { background: SPLIT_TONE[g.key] || '#A9AFBC' } }), el('span', {}, prof ? 'Profit' : g.label),
        el('span', { class: 'num' }, inr(g.per_box, 2)),
        el('span', { class: 'muted num', title: prof ? 'Profit on cost' : 'Share of the price' },
          prof ? `${Math.round(g.per_box / (tot - g.per_box) * 100)}% on cost` : `${Math.round(g.per_box / tot * 100)}%`));
    })));
}

// ---- quote text (POST …/quote-text from agent J; a local draft until it answers) and outputs
function localQuoteText(q) {
  const sel = q.selected, terms = q.terms, name = get(S.draft, 'profile.name') || 'Quote';
  const breaks = (q.breaks?.length ? q.breaks : [sel]).map(b => `${num(b.qty)} pcs: ${inr(adj(b.per_box), 2)}/box`).join(' · ');
  const tool = sel.one_time_total ? `Die ${inr(sel.one_time_total, 0)} one-time · ` : '';
  return `*${name}* quote · ${briefLine(q)}\n${breaks}\n${tool}GST ${terms.gst_pct}% extra · ${terms.freight != null ? 'freight ' + inr(terms.freight, 0) : 'ex-works'} · ${terms.lead_days} working days · valid ${terms.validity_days} days`;
}
async function fillText(q) {
  const host = $('qjtext');
  if (!host) return;
  const seq = Q.seq, form = testFields();
  Q.text = localQuoteText(q);
  const outs = el('div', { class: 'qjouts' });
  const card = el('div', { class: 'panel-card' }, el('div', { class: 'qjk' }, 'Quote text'), outs);
  host.replaceChildren(card);
  const m = await jobsMod();
  if (!outs.isConnected) return;
  // the text the sticky Copy uses: the server's (J's quote-text, asked once, by jobs.js), else the local draft
  const useText = text => { if (seq === Q.seq && text) { Q.text = text; if (pre?.isConnected) pre.textContent = text; } };
  let pre = null;
  if (m) {
    try {
      m.renderOutputs(outs, jobsCtx(), { form, result: q, adjustPct: Q.adjust || 0, leadText: Q.lead || '', jobId: Q.jobId, name: Q.jobName,
        onSaved: job => { Q.jobId = job.id; Q.jobName = job.name; }, onText: useText });
      return;
    } catch { /* fall through to the basic buttons */ }
  }
  req('POST', `/api/makers/${S.id}/quote-text`, { form, result: q, adjust_pct: Q.adjust || 0 }).then(r => useText(r?.text)).catch(() => {});
  pre = el('pre', { class: 'qjquote' }, Q.text);
  outs.before(pre);
  outs.replaceChildren(
    el('button', { type: 'button', class: 'btn sm', onclick: copyQuote }, 'Copy for WhatsApp'),
    el('button', { type: 'button', class: 'btn line sm', disabled: true, title: 'Coming soon' }, 'PDF / Share'),
    el('button', { type: 'button', class: 'btn line sm', disabled: true, title: 'Coming soon' }, 'Save'));
}
async function copyQuote() {
  if (!Q.text || !S.testResult?.can_make) { toast('Fix the inputs first: there is no price to send'); return; }
  try { await navigator.clipboard.writeText(Q.text); toast('Copied. Paste it in WhatsApp.'); }
  catch { toast('Copy did not work: select the text and copy it'); }
}

// phone: price and Copy stay at the bottom once there is a price
function stickyBar() { return el('div', { class: 'qjbar', id: 'qjbar', hidden: true }); }
function fillBar() {
  const bar = $('qjbar');
  if (!bar) return;
  bar.classList.remove('qjstale');
  const q = S.testResult;
  if (!q?.can_make) { bar.hidden = true; return; }
  const sel = q.selected;
  bar.hidden = false;
  bar.replaceChildren(
    el('button', { type: 'button', class: 'qjbarprice', onclick: () => $('qjprice')?.scrollIntoView({ behavior: 'smooth', block: 'start' }) },
      el('b', { class: 'num' }, inr(adj(sel.per_box), 2)), el('span', {}, ` a box · ${num(sel.qty)}`)),
    el('button', { type: 'button', class: 'btn sm', onclick: copyQuote }, 'Copy quote'));
}

function compareCard(q, t) {
  const sel = q.selected, groups = splitGroups(sel.cost_split, S.testType);
  const rows = [], sumEl = el('div', { class: 'muted small tsum' });
  const sumLines = () => {
    const ys = groups.map(g => Number(t.yours[g.key])).filter(v => v > 0);
    sumEl.textContent = ys.length ? `Your lines add up to ${inr(ys.reduce((a, b) => a + b, 0), 2)}${ys.length < groups.length ? ` (${ys.length} of ${groups.length} lines)` : ''}.` : '';
  };
  for (const g of groups) {
    const [gc, paint] = gapCell(g.per_box, t.yours[g.key]);
    const detail = g.parts.length > 1 ? el('div', { class: 'tdet' }, g.parts.map(p => `${p.label} ${inr(p.per_box, 2)}`).join(' · '))
      : g.parts.length === 1 && g.parts[0].label !== g.label ? el('div', { class: 'tdet' }, g.parts[0].label) : null;
    rows.push(el('tr', { class: g.key === 'margin' ? 'marg' : '' }, el('td', {}, g.label, detail), el('td', { class: 'num' }, inr(g.per_box, 2)),
      el('td', {}, yoursInput(t.yours[g.key], g.label.toLowerCase(), v => { t.yours[g.key] = v; paint(v); sumLines(); saveTests(); })), gc));
  }
  const one = sel.one_time.map(o => {
    const [oc, opaint] = gapCell(o.inr, t.oneYours[o.key]);
    return el('tr', {}, el('td', {}, o.label), el('td', { class: 'num' }, o.included ? 'in box price' : inr(o.inr, 0)),
      el('td', {}, o.included ? null : yoursInput(t.oneYours[o.key], o.label.toLowerCase(), v => { t.oneYours[o.key] = v; opaint(v); saveTests(); }, 1)), o.included ? el('td') : oc);
  });
  sumLines();
  return el('div', { class: 'tcompare' },
    el('p', { class: 'muted small' }, 'Type your costing-sheet lines to see which rate to check first. + means ours is higher.'),
    el('table', { class: 'tcmp' },
      el('thead', {}, el('tr', {}, el('th', {}, `Per box at ${num(sel.qty)}`), el('th', {}, 'Ours'), el('th', {}, 'Yours'), el('th', {}, 'Gap'))),
      el('tbody', {}, rows)),
    sumEl,
    one.length ? el('table', { class: 'tcmp tone' },
      el('thead', {}, el('tr', {}, el('th', {}, 'One-time'), el('th', {}, 'Ours'), el('th', {}, 'Yours'), el('th', {}, 'Gap'))),
      el('tbody', {}, one)) : null);
}

// how the price is built: sizes, machine steps (opened on demand)
function buildDetails(q) {
  const body = el('div', { class: 'tdetails' });
  const box = el('details', { class: 'panel-card tmore' }, el('summary', {}, 'How this price is built'), body);
  let drawn = false;
  box.addEventListener('toggle', () => {
    if (!box.open || drawn) return;
    drawn = true;
    const rigid = q.spec.route === 'rigid';
    body.append(...[el('p', { class: 'muted small' }, `Priced as: ${briefLine(q)}.`),
      rigid ? null : el('div', {}, dielineStats(q.geometry, q.layout)),
      el('h3', { class: 'section-h' }, 'Production routing'), routingTable(q.routing),
      el('ul', { class: 'explain' }, q.explain.map(x => el('li', {}, x)))].filter(Boolean));
  });
  return box;
}

init();

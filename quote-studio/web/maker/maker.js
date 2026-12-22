// Factory workspace: Factory & capability (slow-changing) and Quotation (fast-changing rates), both autosaved
// in this browser and published to Snaplogo; box designs and dies the factory holds; quote a job (with calibration);
// the quote-request inbox and review.
import '../shared/admin.js';               // admin key on every API call (ADMIN_KEY)
import { api } from '../shared/api.js';
import { el, inr, num, dims, store, debounce, ago, readImage, readVideo, mmIn } from '../shared/util.js';
import { createBoxViewer } from '../shared/box3d.js';
import { renderDieline, dielineStats, renderSheet, rigidParts } from '../shared/dieline.js';
import { quoteBreakdown, statusPill, routingTable } from '../shared/quote-view.js';
import { drawBox, boxArtViewer } from '../shared/boxart.js';

const S = { cat: null, makers: [], id: null, server: null, draft: null, view: 'inbox', inbox: [], jump: null,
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
const getArr = (o, ks) => ks.reduce((a, k) => (a == null ? a : a[k]), o);                                   // path as a list (keys may hold a dot, like "2.0")
const setArr = (o, ks, v) => { const last = ks[ks.length - 1]; ks.slice(0, -1).reduce((a, k) => (a[k] ??= {}), o)[last] = v; };
const draftKey = () => `snaplogo.maker.draft.${S.id}`;
const FIXED_GRADES = ['standard', 'medium', 'heavy', 'extra_heavy'];
const WASTE_DEFAULT = {
  // a fallback only (the form reads pricing.py's defaults first); kept equal to DEFAULT_RATE_CARD.materials.wastage
  setup_sheets: { slot_crease: 10, die_cut: 15, rotary_die: 60, digital_cut: 3, flexo_per_colour: 20, offset_per_colour: 15, digital: 5, lamination: 10, screen_per_colour: 15 },
  run_pct: { plain: 2.0, flexo: 3.0, offset: 2.0, digital: 1.5, die_cut: 1.0, complex_die: 1.5, screen: 3.0 },
};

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
  if ((m = path.match(/^materials\.grades\.[^.]+\.(top_paper|inner_paper|offered)$/))) return `materials.grades.*.${m[1]}`;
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
  if (!r.ok) { const e = new Error((data && data.error) || `Request failed (${r.status})`); e.status = r.status; e.data = data; throw e; }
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
      const r = await fetch('/api/f/password', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ current: cur, new: nw, maker: OWN?.id }) });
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
  try { await fetch('/api/f/logout', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ maker: OWN?.id }) }); } catch { /* the page reloads to sign-in anyway */ }      // this factory only (16 Dec)
  location.reload();
}

// ---------------------------------------------------------------- boot
async function init() {
  try {
    [S.cat, S.makers] = await Promise.all([api.catalog(), api.makers(), loadInfo()]);
  } catch {
    $('view').append(el('div', { class: 'error-box' }, 'Cannot reach the Quote Studio server. Start it with python3 backend/server.py.'));
    return;
  }
  const cur = store('snaplogo.maker.current');
  S.view = store('snaplogo.maker.view') || 'inbox';
  S.tab = store('snaplogo.maker.tab') || null;
  if (S.view === 'ratecard') S.view = 'factory';
  if (!VIEWS.includes(S.view)) S.view = 'inbox';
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

// 17 Dec (user: "make the scroll of screens separate"): each screen keeps its own scroll place, for each factory, for this visit
const scrollPos = new Map();
const scrollKey = v => `${S.id}|${v}`;
function go(view, jump) {
  if (S.view && S.view !== view) scrollPos.set(scrollKey(S.view), window.scrollY);
  S.view = view; S.open = null; S.jump = jump || null;
  store('snaplogo.maker.view', view === 'designs' ? 'factory' : view);
  try { history.replaceState(null, '', `#view=${view}${jump ? '&sec=' + jump : ''}`); } catch { /* file:// */ }
  render();
  if (!jump) { const y = scrollPos.get(scrollKey(view)) || 0; window.scrollTo(0, y); requestAnimationFrame(() => window.scrollTo(0, y)); }
}

async function loadMaker(id) {
  if (!id) return;
  S.id = id;
  store('snaplogo.maker.current', id);
  S.server = await api.maker(id);
  let local = store(draftKey());
  const sd = S.server.draft;                               // 17 Dec (F1): a draft saved on Snaplogo, newer than this browser's own copy
  if (sd && sd.data && (!local || !local.data || (local.saved_at || 0) < (sd.saved_at || 0) * 1000)) local = { data: sd.data, saved_at: (sd.saved_at || 0) * 1000 };
  S.draft = local && local.data ? local.data : clone(S.server.data);
  for (const p of Object.keys(RIGID_TICK_DEFAULTS)) {   // a draft saved before rigid existed: take the server's ticks
    const cur = get(S.draft, p), srv = get(S.server.data, p);
    if (everPublished() && (!Array.isArray(cur) || !cur.length) && Array.isArray(srv) && srv.length) setp(S.draft, p, srv.slice());     // 16 Dec (FIXLIST D3)
  }
  for (const p of ['capability.rigid.kappa', 'capability.rigid.linings', 'capability.finishes_by_type', 'capability.extras_by_type', 'capability.inserts_by_type', 'capability.pantone_by_type',
    'carton.strip_offered', 'carton.hand_paste', 'carton.folder_gluer.crash_lock', 'commercial.charges_tools'])      // 15 Dec (Factory matrix): an old draft
    if (get(S.draft, p) == null && get(S.server.data, p) != null) setp(S.draft, p, clone(get(S.server.data, p)));
  if (!Array.isArray(get(S.draft, 'carton.cut_methods')) && Array.isArray(get(S.server.data, 'carton.cut_methods')))      // a draft saved before the list was written out
    setp(S.draft, 'carton.cut_methods', get(S.server.data, 'carton.cut_methods').slice());
  const coc = get(S.draft, 'carton.other_charges');      // 15 Dec (panel matrix M4): a carton-only list saved earlier joins the one list, "applies to: Mono carton"
  if (Array.isArray(coc) && coc.length) {
    setp(S.draft, 'other_charges', [...(get(S.draft, 'other_charges') || []), ...coc.map(c => ({ ...c, applies: 'carton' }))]);
    setp(S.draft, 'carton.other_charges', []);
  }
  if (!get(S.draft, 'capability.print_methods_by_type') || typeof get(S.draft, 'capability.print_methods_by_type') !== 'object') {
    // 15 Dec: a draft saved before printing was per box type: each type starts with the one list it had (the engine reads it the same way)
    const one = get(S.draft, 'capability.print_methods') || get(S.server.data, 'capability.print_methods') || [];
    setp(S.draft, 'capability.print_methods_by_type', { corrugated: [...one], carton: [...one], rigid: [...one] });
  }
  blankifyNewCard();
  syncServerOwned();
  S.onb = null; refreshOnboarding();
  S.open = null; S.testResult = null; S.testCal = null; S.testOpts = null; S.tests = store(testKey()) || {}; resetQuote(); S.errPaths = []; S.liveNode = null;
  renderHeader();
  await Promise.all([refreshInbox(false), loadServerDesigns()]);
  render();
}

// N3 (13 Dec): a factory that has not published answers its own numbers. The server sends the typical values filled in (so a blank still prices);
// S.server.blank lists the ones nobody has answered. The draft shows them blank until typed or confirmed ("Looks right"); an untouched one
// stays blank on a publish, which the server refuses until the needed ones are in. A value the factory already changed is left alone.
function blankifyNewCard() {
  const bl = S.server?.blank;
  if (!Array.isArray(bl) || everPublished()) return;
  for (const [ks, repl] of bl) {
    if (isConfirmed(ks.join('.'))) continue;
    if (!same(getArr(S.draft, ks), getArr(S.server.data, ks))) continue;      // typed already
    setArr(S.draft, ks, clone(repl));
  }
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
  toast('Factory created. Fill in your factory and rates, then publish.');
}

function isDirty() { const { _confirmed, ...d } = S.draft || {}; return JSON.stringify(d) !== JSON.stringify(S.server.data); }      // R2: the marks are not a change

// Which view has unpublished changes. 22 Dec (live check N1): the split is the server's own (catalog.merge_part): the Factory paths it
// sends (S.cat.factory_paths) less the parts Quotation prices (quote_subpaths); carton boards' offered/GSM and rigid board rows are
// Factory's, their ₹/kg Quotation's. A hand-kept list here drifted from the server, and edits counted on the wrong page were lost.
function viewParts(d) {
  d = clone(d) || {};
  delete d._confirmed; delete d.dies;
  const fps = S.cat.factory_paths || [], qsub = S.cat.quote_subpaths || [];
  const del = (o, path) => { const ks = path.split('.'), last = ks.pop(), par = ks.reduce((a, k) => (a == null ? a : a[k]), o); if (par && typeof par === 'object') delete par[last]; };
  const fac = {};
  for (const p of fps) {
    const v = clone(get(d, p));
    if (v === undefined) continue;
    const box = { v };
    for (const q of qsub) if (q.startsWith(p + '.')) del(box, 'v.' + q.slice(p.length + 1));
    fac[p] = box.v;
  }
  fac['carton.boards'] = Object.fromEntries(Object.entries(d.carton?.boards || {}).map(([k, b]) => [k, [b?.offered, b?.gsm]]));
  const rkey = r => `${r?.kind}|${r?.mm}|${r?.gsm}`;
  const rb = Array.isArray(d.rigid?.boards) ? d.rigid.boards : null;
  fac['rigid.boards'] = rb && rb.map(r => { const { per_kg, ...rest } = r || {}; return rest; });
  const qkeep = qsub.map(q => [q, clone(get(d, q))]);
  for (const p of fps) del(d, p);
  for (const [q, v] of qkeep) if (v != null) setp(d, q, v);
  for (const b of Object.values(d.carton?.boards || {})) if (b) { delete b.offered; delete b.gsm; }
  if (rb) d.rigid.boards = Object.fromEntries(rb.filter(r => r?.per_kg != null).map(r => [rkey(r), r.per_kg]));      // a row with no price yet is Factory's only
  return { factory: JSON.stringify(fac), quote: JSON.stringify(d) };
}
// 17 Dec (F11): the leaves where the draft differs from what is published and that belong to one page (arrays count as one leaf)
function otherPageEdits(draft, srv, part) {
  const out = [];
  const walk = (a, b, path) => {
    if (same(a, b)) return;
    if (a && b && typeof a === 'object' && typeof b === 'object' && !Array.isArray(a) && !Array.isArray(b)) {
      for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) walk(a[k], b[k], [...path, k]);
    } else if (path.length) out.push(path);
  };
  walk(draft, srv, []);
  const base = viewParts(srv)[part];
  return out.filter(ks => { const t = clone(srv); setArr(t, ks, clone(getArr(draft, ks))); return viewParts(t)[part] !== base; });     // key lists: a key may hold a dot ("1.5")
}
function dirtyViews() {
  const a = viewParts(S.draft), b = viewParts(S.server.data);
  return { factory: a.factory !== b.factory, quote: a.quote !== b.quote };
}

// "Prices updated <date>": written when any mill price changes against what is published (the factory never types it)
function stampMillDate() {
  if (!S.draft || !S.server || !everPublished()) return;
  const paths = (S.cat.monthly || []).filter(p => p !== 'materials.rates_updated');
  if (!pathsDirty(paths)) return;
  const d = new Date(), today = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  if (get(S.draft, 'materials.rates_updated') !== today) setp(S.draft, 'materials.rates_updated', today);
}
function saveDraft() {
  stampMillDate();
  store(draftKey(), { data: S.draft, saved_at: Date.now() });
  renderHeader();
  updateSavebar();
  refreshOnboarding();
}

// N4 (13 Dec): the new-factory progress line. The server says which needed answers are still missing in what this draft would publish
// (POST /onboarding, nothing saved); the page shows the count, a jump to the next one, the badge on each section and the Publish label.
let onbTimer = null;
function refreshOnboarding() {
  if (!S.id || !S.draft) { S.onb = null; S.problems = []; return; }
  const pub = everPublished();
  if (pub) S.onb = null;
  clearTimeout(onbTimer);
  onbTimer = setTimeout(async () => {
    let r;
    try { r = await req('POST', `/api/makers/${S.id}/onboarding`, { data: publishPayload() }); } catch { return; }
    S.problems = r.problems || [];             // 22 Dec (live check No. 3, No. 4): a box type with no design, designs an unticked step rules out
    S.onb = pub ? null : r;
    paintOnboarding();
  }, 350);
}
function visiblePaths() {                              // the fields this factory shows now, in both views
  const out = new Set();
  for (const sec of S.cat.rate_sections) {
    if (sec.tab && homeOf(sec) == null) continue;
    if (sec.when && !shown(sec.when)) continue;
    for (const f of sec.fields) if (shown(f[4])) out.add(f[0]);
    if (sec.ops === 'rates') for (const o of S.cat.operations) if ((sec.op_keys || []).includes(o.key) && impliedOps().has(o.key) && S.draft.operations?.[o.key]?.offered)
      for (const [fk] of o.fields) out.add(`operations.${o.key}.${fk}`);
  }
  return out;
}
const typicalLeft = () => { const vis = visiblePaths(); return Object.entries(S.cat.start || {}).filter(([p, st]) => st === 'check' && vis.has(p)
  && typeof get(S.cat.rate_card_defaults, p) === 'number' && unconfirmed(p, get(S.draft, p))).length; };
function problemLines() {                    // what brands can't order as the draft stands; said on Factory & capability, where it is fixed
  const ps = S.view === 'factory' ? (S.problems || []) : [];
  return ps.length ? el('div', { class: 'onbprob' }, ps.map(p => el('p', { class: 'small' }, '⚠ ' + p.message))) : null;
}
function onbBar() {
  const box = el('div', { class: 'onbbar' });
  if (everPublished() || !S.onb) { const pl = problemLines(); if (pl) { box.classList.add('on'); box.append(pl); } return box; }
  const n = S.onb.needed.length, done = S.onb.total - n, typ = typicalLeft();
  box.classList.add('on');
  box.append(el('div', { class: 'onbline' },
    el('b', {}, n ? 'Your quotes go live when the needed answers are in.' : 'Every needed answer is in. You can publish.'),
    ` ${done} of ${S.onb.total} done` + (typ ? ` · ${typ} typical rates to check` : '') + '.'),
  el('div', { class: 'onbbtns' },
    n ? el('button', { type: 'button', class: 'btn sm', onclick: goNextNeeded }, 'Next needed') : null,
    typ ? el('button', { type: 'button', class: 'btn line sm', onclick: () => { go('quote'); setTimeout(() => jumpTo('ess-' + (curTab() || 'common')), 60); } }, 'Check typical rates') : null), problemLines());
  return box;
}
// the section holding a path: on the page asked for first (Factory stock and Quotation prices share carton.boards, rigid.boards)
function secOfPath(path, view) {
  const has = sc => secPaths(sc).some(p => hit(p, path) || path === p || path.startsWith(p + '.'));
  const order = view === 'factory' ? ['factory'] : view === 'monthly' ? ['monthly', 'quote'] : ['quote', 'monthly'];      // this page's own section first
  for (const v of order) { const sc = S.cat.rate_sections.find(x => x.view === v && has(x)); if (sc) return sc; }
  return S.cat.rate_sections.find(has);
}
function goNextNeeded() {
  // 17 Dec (F10): the next needed answer on this page; the other page only when this one has none left, and it says so
  const items = S.onb?.needed || [], here = items.find(n => (n.view || 'quote') === viewPart());
  const first = here || items[0];
  if (!first) return;
  if (!here && (S.view === 'factory' || S.view === 'quote')) toast(`All done here: next is on ${first.view === 'factory' ? 'Factory & capability' : 'Quotation'}.`);
  const sec = secOfPath(first.path, first.view || viewPart());      // 17 Dec (user): carton / rigid boards sit on both pages: the needed one's page
  S.flashPath = first.path;
  if (sec && sec.view !== S.view) go(sec.view, sec.id); else jumpToPath(first.path, true);
}
function paintOnboarding() {
  const ob = document.querySelector('.onbbar');
  if (ob) ob.replaceWith(onbBar());
  else if (S.view === 'factory' && (S.problems || []).length) document.querySelector('.vhead')?.parentElement?.querySelector('.lead, .vhead')?.after(onbBar());   // 22 Dec: a published factory's page has no bar until there is something to say
  const need = S.onb?.needed || [];
  document.querySelectorAll('.stp').forEach(n => {
    const st = n._st; if (!st) return;
    const c = st.ess ? 0 : need.filter(x => st.paths.some(p => hit(p, x.path))).length;
    let b = n.querySelector('.needbadge');
    if (!c) { b?.remove(); return; }
    if (!b) { b = el('span', { class: 'needbadge' }); n.querySelector('.sthead')?.insertBefore(b, n.querySelector('.sthead .chev')); }
    b.textContent = `${c} needed`;
  });
  document.querySelector('.savebar[data-rate] .state')?.replaceChildren(...stateNodes());
  const pub = document.querySelector('[data-publish]');
  if (pub && !everPublished()) {                          // a published factory's button is written by updateSavebar ("Publish N changes")
    const mine = needIn(viewPart());                       // 17 Dec (F11): this page's own needed answers
    pub.disabled = !mine.length && !!partsPublished()[viewPart()] && !partDirty(viewPart());      // this page is live and unchanged
    pub.replaceChildren(mine.length ? `Fill ${mine.length} more to publish ${partName(viewPart())}` : factoryFirst() ? 'Publish factory first' : `Publish ${partName(viewPart())}`);
  }
}

// N3: what a first publish sends. A needed field the factory has not answered (a tick, a choice or a size still at our typical value and
// not confirmed) goes out blank, so the server can list what is missing; a published factory sends its draft as it is.
const STOCK_TABLES = new Set(['carton.boards', 'rigid.boards', 'rigid.wraps']);
function publishPayload() {
  const out = clone(S.draft);
  delete out._confirmed;                     // R2d: the marks are never published
  if (everPublished()) return out;
  for (const [p, st] of Object.entries(S.cat.start || {})) if (st === 'needed') {
    if (STOCK_TABLES.has(p)) continue;      // 17 Dec (BLOCKERS R1a): the stock goes as it is; the server asks each unpriced row itself (R1b)
    const v = get(out, p);
    if (v != null && unconfirmed(p, v)) setp(out, p, null);
  }
  return out;
}
async function publish() {
  const part = viewPart(), mine = needIn(part);
  if (!everPublished() && mine.length) { goNextNeeded(); toast(`Fill ${mine.length} more before you publish ${partName(part)}.`); return; }
  if (factoryFirst()) { go('factory'); toast('Publish Factory & capability first: your prices need to know what you make.'); return; }
  try {
    if (!get(S.draft, 'materials.rates_updated')) {          // a first publish dates the mill prices too (the factory no longer types it)
      const d = new Date();
      setp(S.draft, 'materials.rates_updated', `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`);
    }
    const changed = changedSteps();
    const other = part === 'factory' ? 'quote' : 'factory', oldDraft = S.draft, oldSrv = S.server.data;
    const keep = otherPageEdits(oldDraft, oldSrv, other);        // 17 Dec (F11): the other page's own unpublished edits, leaf by leaf
    S.server = await req('PUT', `/api/makers/${S.id}`, { data: publishPayload(), part, first_publish: !everPublished() });     // F11: this page only
    const f = flow(), now = Date.now();
    for (const id of changed) f.changed[id] = now;
    if (S.server.rates_set) f.published = true;
    S.errPaths = [];
    saveFlow();
    S.draft = clone(S.server.data);                              // what was saved, plus the other page's edits on top
    for (const ks of keep) if (ks[0] !== '_confirmed') setArr(S.draft, ks, clone(getArr(oldDraft, ks)));
    if (!everPublished() && oldDraft._confirmed) S.draft._confirmed = clone(oldDraft._confirmed);     // R2c: kept until the prices are published
    syncServerOwned();
    store(draftKey(), keep.length ? { data: S.draft, saved_at: Date.now() } : null);
    S.makers = await api.makers();
    toast(part === 'factory' && !S.server.rates_set ? 'Factory published. Brands see your box studio once you publish your prices under Quotation.'
      : part === 'factory' ? 'Factory published.' : 'Prices published. New quotes use these rates.');
  } catch (e) {
    toast(e.message);
    S.errPaths = e.data?.fields || [];
    const bad = S.errPaths[0];
    const sec = bad && secOfPath(bad, S.view);          // a refused field on this page first (a path on both pages)
    // 17 Dec (user): a refusal on Quotation stays on Quotation (every monthly price is on it too); Monthly prices only from Monthly prices
    if (bad && S.view === 'monthly' && monthlyOn() && monthlyPaths().some(p => hit(p, bad))) openMonthly();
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
  if (!confirm('Discard the changes saved in this browser and go back to what you last published?')) return;
  store(draftKey(), null);
  S.draft = clone(S.server.data);
  syncServerOwned();
  renderHeader(); render();
}

function renderHeader() {
  $('makerSel')?.replaceChildren(...S.makers.map(m => el('option', { value: m.id, selected: m.id === S.id }, `${m.name}${m.city ? ' · ' + m.city : ''}`)));
  const dv = S.draft && S.server ? dirtyViews() : {};
  $('draftFactory').textContent = dv.factory ? 'Unpublished' : '';
  $('draftQuote').textContent = dv.quote ? 'Unpublished' : '';
  $('draftMonthly').textContent = S.draft && S.server && monthlyOn() && pathsDirty(monthlyPaths()) ? 'Unpublished' : '';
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
  if (S.view === 'quote' || S.view === 'factory') { layoutVars(); if (S.onb) paintOnboarding(); }
  paintRowEdits(v);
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
  if (S.flashPath) {                                    // T2: "Edit ›" from Essentials lands on the rate itself
    const f = document.querySelector(`[data-path="${S.flashPath}"]`);
    S.flashPath = null;
    if (f) { f.classList.add('flashf'); setTimeout(() => f.classList.remove('flashf'), 1600); f.querySelector('input,select')?.focus({ preventScroll: true }); scrollToNode(f); }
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
  if (out.has('slot_crease')) for (const k of [...SLOT_MACH, 'hole_punch']) out.add(k);          // the machines come with slotted designs
  for (const [op, when] of Object.entries(S.cat.always_ops || {})) if (shown(when)) out.add(op);
  return out;
}
// a mono-carton backing left saved after Mono carton is unticked is not "made" (13 Dec bug fix: it kept carton fields asked)
const listedOf = p => (p === 'capability.carton_backings' && !madeTypes().includes('carton') ? [] : (get(S.draft, p) || [])).map(String);
// 17 Dec (F5): a blank answer is read as the value it is priced on (catalog.shown reads the full card): blank board source = reels
const condVal = p => { const v = get(S.draft, p); return v == null ? get(S.cat.rate_card_defaults, p) ?? v : v; };
function shown(when) {
  if (!when) return true;
  const one = c => {
    if (c.startsWith('!')) return !one(c.slice(1));                // 15 Dec (R3): "!path" is true when the value is blank
    if (c.startsWith('need:')) return impliedOps().has(c.slice(5));
    if (c.includes('!~')) { const [p, v] = c.split('!~'); return !listedOf(p).includes(v); }
    if (c.includes('~')) { const [p, v] = c.split('~'); return listedOf(p).includes(v); }
    if (c.includes('!=')) { const [p, v] = c.split('!='); return String(condVal(p)) !== v; }
    if (c.includes('=')) { const [p, v] = c.split('='); return String(condVal(p)) === v; }
    return !!get(S.draft, c);
  };
  return when.split('&').every(group => group.split('|').some(one));
}

const SELECTS = ['conversion_mode', 'duplex_back', 'inside_paper', 'method', 'tooling', 'tooling_spread', 'board_source', 'board_unit', 'plate_unit', 'freight_unit', 'sample_unit', 'metallic_unit', 'rigid_make',
  'board_make', 'litholam_make', 'pasting_unit', 'insert_unit', 'wrap_printed', 'cost_base', 'spot_uv_unit', 'stitch_unit', 'pin_unit'];      // 19 Dec (UNITS_FIX)
// a cleared box is null (the server keeps the default); anything typed, 0 included, is kept as typed
const numOrNull = v => (v === '' ? null : Number(v));
// fields whose default depends on the box: an empty box means "the default", shown as a placeholder
const BLANK_MEANS = { 'geometry.blank_allowance_mm': '4 × thickness',
  'rigid.corner_tab_mm': '10', 'rigid.sleeve_overlap_mm': '15', 'rigid.cover_overhang_len_mm': '3', 'rigid.cover_overhang_dep_mm': '3', 'rigid.hinge_play_mm': '1',      // 17 Dec: today's values
  'rigid.lid_depth_min_mm': '20', 'rigid.lid_depth_pct': '30', 'rigid.liner_inset_mm': '3', 'rigid.neck_show_mm': '8', 'rigid.neck_glue_mm': '10',
  'rigid.hinge_strip_mm': '30', 'rigid.ribbon_tie_mm': '250', 'rigid.ribbon_pull_mm': '80', 'materials.print_wastage_pct': 'Same as board',
  'materials.lamination_wastage_pct': 'Same as print',
  'carton.die.base': 'Your die rate', 'carton.die.rule_per_inch': 'Your die rates', 'carton.hand_glue_per_box': 'Not offered',
  'commercial.freight.local': 'At actuals', 'commercial.freight.state': 'At actuals', 'commercial.freight.national': 'At actuals',
  'commercial.sample_inr': 'Not offered', 'commercial.sample_days': 'Days',
  'printing.digital_white_per_m2': 'No charge', 'making.sheet_pasting_per_m2': 'In corrugation',
  'materials.pasting_waste_pct': 'None', 'making.paster_sheets_hr': '1000', 'making.litholam_setup': 'None',
  'making.litholam_setup_sheets': 'None' };
// 15 Dec (mono v3, S1): the carton's three sheet margins are one row: Trim [3] Gap [0] Gripper [10] mm
function cartonMargins() {
  const set = (path, v) => { setp(S.draft, path, v); saveDraft(); livePreview(); };
  const lit = k => get(S.draft, `geometry.press_${k}_mm`);
  const cell = (k, label) => { const path = `carton.layout.${k}_mm`, v = get(S.draft, path);
    return el('label', { class: 'marg1' }, el('span', {}, label), el('input', { type: 'number', min: 0, step: 'any', value: v ?? '', placeholder: lit(k) != null ? `uses ${num(lit(k))}` : '',
      'aria-label': `${label}, mm`, 'data-path': path, oninput: e => set(path, numOrNull(e.target.value)) })); };
  return el('div', { class: 'field row marginsrow', 'data-path': 'carton.layout.trim_mm' },
    el('div', { class: 'lrow' }, el('label', {}, quoteTabs().includes('carton') ? 'Sheet margins for cartons' : 'Sheet margins'), infoBtn('carton.layout.gap_mm', 'the gap between cartons')),
    el('div', { class: 'marg' }, cell('trim', 'Trim'), cell('gap', 'Gap'), el('em', {}, 'mm')),
    el('div', { class: 'help equiv' }, 'Carton dies share cut lines, so the gap is usually 0. Blank: the value in grey. The gripper is your Offset press gripper.'));
}
// 15 Dec (mono v3): a blank carton die rate prices on the factory's corrugated die-cutting rate: the grey placeholder says which number
const CARTON_DIE_FROM = { die_base: 'die_base', cut_per_inch: 'cut_per_inch', crease_per_inch: 'crease_per_inch', setup: 'setup', per_1000: 'per_1000' };
function blankMeans(path) {
  if (path === 'rigid.make_small_x' || path === 'rigid.make_large_x') return path.endsWith('small_x') ? '0.85' : '1.25';      // 21 Dec (critic R3-S1): pricing.RIGID_MINUTE_BAND
  const xm = path.match(/^(printing|rigid\.print)\.(offset_makeready|flexo_makeready|board_offset_setup)_extra$/);     // MAKEREADY_EXTRA_COLOUR_MATRIX X2
  if (xm) {                                         // blank: its own first colour; with that blank too, the shared rate's extra (or first)
    const own = get(S.draft, `${xm[1]}.${xm[2]}`);
    const sharedX = get(S.draft, 'printing.offset_makeready_extra'), sharedF = get(S.draft, 'printing.offset_makeready');
    const borrows = xm[2] === 'board_offset_setup' || xm[1] === 'rigid.print';
    const v = typeof own === 'number' ? own : borrows ? (typeof sharedX === 'number' ? sharedX : sharedF) : null;
    return typeof v === 'number' ? `uses ${num(v)}` : null; }
  const m = path.match(/^carton\.die_cut\.(die_base|cut_per_inch|crease_per_inch|setup|per_1000)$/);
  if (m && quoteTabs().includes('corrugated')) { const v = get(S.draft, `operations.die_cut.${CARTON_DIE_FROM[m[1]]}`); if (typeof v === 'number') return `uses ${num(v)}`; }
  const own = path.match(/^(?:carton|rigid)\.(finish|minimums)\.(\w+)$/);    // 15 Dec (mono v4, rigid v1): a blank own rate prices on the shared one
  const rp = path.match(/^rigid\.print\.(\w+)$/);
  const shared = own ? (own[1] === 'finish' ? `finishing.${own[2]}` : `step_minimums.${own[2]}`) : rp ? `printing.${rp[1]}`
    : { 'carton.packing_per_box': 'making.packing_per_box', 'rigid.packing_per_box': 'making.packing_per_box', 'carton.insert_fit_per_box': 'operations.hand_assembly.per_box', 'carton.strip_per_1000': 'operations.strip.per_1000',
      'carton.die_cut.perf_per_inch': 'operations.die_cut.perf_per_inch', 'carton.die_cut.segregation_per_1000': 'operations.die_cut.segregation_per_1000',
      'printing.digital_card_white_per_m2': 'printing.digital_white_per_m2' }[path];
  // R4: an own rate falls back to Corrugated's only where the factory can see it (it makes corrugated); else the row is needed
  if (shared && /^(carton|rigid)\.(finish|minimums|packing_per_box)/.test(path) && !quoteTabs().includes('corrugated')) return null;
  if (shared) { const v = get(S.draft, shared); return typeof v === 'number' && v > 0 ? `uses ${num(v)}` : null; }
  const fb = { 'printing.digital_card_per_m2': 'printing.digital_per_m2', 'printing.digital_card_setup': 'printing.digital_setup', 'printing.screen_card_setup': 'printing.screen_setup',
    'printing.screen_card_per_1000': 'printing.screen_per_1000', 'printing.screen_card_min_sheets': 'printing.screen_min_sheets' }[path];        // a card carton's own printing rate: blank prices on the corrugated one until it is typed
  if (fb) { const v = quoteTabs().includes('corrugated') ? get(S.draft, fb) : null; return typeof v === 'number' ? `uses ${num(v)}` : null; }
  if (path === 'carton.wastage.cost_pct' || path === 'rigid.wastage.cost_pct') { const v = get(S.draft, 'materials.wastage.cost_pct'); return typeof v === 'number' ? `uses ${num(v)}` : null; }
  // 15 Dec (PANEL_MATRIX 8.4, O2): a blank box-type overlay row uses the shared one, with its ranges
  const ov = { 'carton.margin_pct': 'commercial.margin_pct', 'rigid.margin_pct': 'commercial.margin_pct',
    'carton.min_job_value': 'making.min_job_value', 'rigid.min_job_value': 'making.min_job_value' }[path];
  if (ov) { const v = get(S.draft, ov), lad = ov === 'commercial.margin_pct' && (get(S.draft, 'commercial.margin_by_qty') || []).length;
    return typeof v === 'number' ? `uses ${num(v)}${lad ? ' + its ranges' : ''}` : null; }
  if (path.startsWith('carton.packing.') && ['labour_per_box', 'shrink_per_bundle', 'shipper_inr'].every(k => get(S.draft, `carton.packing.${k}`) == null)) {
    const v = get(S.draft, 'carton.packing_per_box') ?? get(S.draft, 'making.packing_per_box');       // all blank: the Quick rate prices
    if (path === 'carton.packing.labour_per_box' && typeof v === 'number') return `uses ${num(v)}`;
  }
  const ci = path.match(/^carton\.bought_inserts\.(\w+)$/);      // 15 Dec: a carton's blank bought-insert price uses Corrugated's
  if (ci && ci[1] !== 'unit') { const v = quoteTabs().includes('corrugated') ? get(S.draft, `bought_inserts.${ci[1]}`) : null; return typeof v === 'number' ? `uses ${num(v)}` : null; }
  const bo = { 'printing.board_offset_setup': 'printing.offset_makeready', 'printing.board_offset_per_1000': 'printing.offset_per_1000',
    'printing.board_offset_plate': 'printing.offset_plate', 'printing.board_offset_extra_pass': 'printing.offset_extra_pass',
    'printing.board_offset_pantone_setup': 'printing.pantone_setup', 'printing.board_offset_min_sheets': 'printing.offset_min_sheets' }[path];
  if (bo) { const v = get(S.draft, bo); return typeof v === 'number' ? `uses ${num(v)}` : null; }
  const cl = { 'rigid.extras.magnet_each': ['magnet', 'rigid.extras.magnet_pair'], 'rigid.extras.magnet_fit': ['magnet', 'rigid.extras.magnet_pair'],
    'rigid.extras.ribbon_per_m': ['ribbon', 'rigid.extras.ribbon'], 'rigid.extras.ribbon_fit': ['ribbon', 'rigid.extras.ribbon'] }[path];
  if (cl) {                                 // 15 Dec (rigid v1): both Full rows blank: the fitted rate prices (a saved card's rule)
    const [k, pair] = cl, both = ['each', 'fit', 'per_m'].map(x => get(S.draft, `rigid.extras.${k}_${x}`)).every(x => x == null), v = get(S.draft, pair);
    if (both && typeof v === 'number') return `uses ${num(v)} fitted`;
  }
  return BLANK_MEANS[path] || null;
}
// C6: what each ₹/kg is a kg of: paper bought, starch powder, board made, or finished boxes
const PER_KG_WHAT = { 'materials.white_top_per_kg': '₹/kg paper', 'materials.top_sheet_per_kg': '₹/kg paper',
  'materials.starch_per_kg': '₹/kg starch powder', 'materials.duplex_per_kg': '₹/kg paper',
  'materials.duplex_white_back_per_kg': '₹/kg paper', 'making.corrugation_per_kg': '₹/kg board made',
  'selling_rate_per_kg': '₹/kg of boxes' };
// a unit that follows another choice: the plate rate per plate or per m², freight per kg or per box
function liveUnit(path, unit) {
  if (unit === '₹/kg' && PER_KG_WHAT[path]) return PER_KG_WHAT[path];        // C6: say what the kg is
  if (path === 'printing.offset_plate') return get(S.draft, 'printing.offset_plate_unit') === 'm2' ? '₹/m²' : '₹/colour';
  if (path === 'making.pasting_per_m2') return get(S.draft, 'making.pasting_unit') === 'sheet' ? '₹/sheet' : '₹/m²';
  if (/^commercial\.freight\.(local|state|national)$/.test(path)) return get(S.draft, 'commercial.freight.unit') === 'box' ? '₹/box' : '₹/kg';
  if (path === 'commercial.sample_inr') return get(S.draft, 'commercial.sample_unit') === 'set' ? '₹/set' : '₹/box';
  if (unit === '₹/board_unit') return { m2: '₹/m²', sqft: '₹/sq ft', kg: '₹/kg' }[get(S.draft, 'board_rates.unit') || 'm2'] || '₹/m²';
  if (path === 'finishing.metallic_paper_premium') return get(S.draft, 'finishing.metallic_paper_unit') === 'kg' ? '₹/kg' : '₹/m²';
  const cf = path.match(/^(carton|rigid)\.finish\.(\w+)_per_m2$/);            // 15 Dec: a box type's own lamination and coating rates, in its unit
  if (cf && (FIN_LAM.includes(cf[2]) || FIN_COAT.includes(cf[2]))) { const u = finUnits(`${cf[1]}.finish`), x = FIN_LAM.includes(cf[2]) ? u.l : u.c;
    return { sqin100: '₹/100 sq in', sqin: '₹/sq in', m2: '₹/m²' }[x] || '₹/m²'; }
  return unit;
}
// the cutting run: per 1,000 sheets (digital: per sheet) or per kg of board, a choice for each operation (FIXES item 6)
const SLOT_MACH = ['cutter_creaser', 'slotter', 'creaser', 'printer_slotter'];     // the slotting line, machine by machine (Q3)
const CUT_OPS = ['slot_crease', 'die_cut', 'rotary_die', 'digital_cut', ...SLOT_MACH, 'hole_punch'];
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
  const node = el('div', { class: 'field cutrun' + (gridView() ? ' row' : '') }, lab(label, [`${base}.basis`, `${base}.${cur === 'kg' && !both ? 'per_kg' : sheetKey}`]),
    seg, el('div', { class: 'cutinputs' }, inputs), note, help ? el('div', { class: 'help' }, help) : null);
  node.addEventListener('input', () => [`${base}.${sheetKey}`, `${base}.per_kg`].forEach(clearErr));
  return cur === 'sheets' && !both ? withTiers(node, `${base}.${sheetKey}`, sheetUnit) : node;
}
const BASIS = () => S.cat.choices.other_basis || { box: 'per box', sheet: 'per sheet', kg: 'per kg of board', m2: 'per m² of sheet', job: 'per job' };

// N2 (13 Dec): how a field starts for a factory that has not published (catalog START): needed (amber, empty), check (empty with a
// grey "Typical x" until the factory types or presses "Looks right"), once, optional. A published factory sees today's page.
const startOf = p => {
  if ((S.view !== 'quote' && S.view !== 'factory') || everPublished()) return null;
  if (p === 'capability.carton_backings' && !madeTypes().includes('carton')) return null;      // the litho-lam tick under Corrugated board is optional; the mono carton list is needed
  return (S.cat.start || {})[p] || null;
};
// 17 Dec (BLOCKERS R2): a "Looks right" mark is kept in this browser and in the draft itself (draft._confirmed), so Save draft carries it
// to any device; it is never published (publishPayload strips it) and never counts as an unpublished change (viewParts, isDirty)
const isConfirmed = p => !!flow().confirmed[p] || !!(S.draft?._confirmed || {})[p];
const confirmPath = p => {
  if (isConfirmed(p) && (S.draft?._confirmed || {})[p]) return;
  flow().confirmed[p] = true; saveFlow();
  if (S.draft && !everPublished()) { (S.draft._confirmed ||= {})[p] = true; store(draftKey(), { data: S.draft, saved_at: Date.now() }); }
  refreshOnboarding();
};
const blankVal = v => v == null || v === '' || (Array.isArray(v) && !v.length) || (v && typeof v === 'object' && !Array.isArray(v) && !Object.keys(v).length);
// still the factory's unanswered field: blank, or still exactly our typical value and not confirmed
const hasBlankLeaf = v => (v && typeof v === 'object' ? Object.values(v).some(hasBlankLeaf) : v == null);     // an unanswered number, or a table row without its price
// 16 Dec (PUBLISH_BLOCKERS B1, B2): Carton boards and Wrap papers are answered by the rows the factory stocks; rows it doesn't never count
const stockedRows = (p, v) => {
  if (!v || typeof v !== 'object' || Array.isArray(v)) return v;
  if (p === 'materials.paper_bf' && Object.values(v).some(x => x != null))      // 20 Dec (user): one BF priced answers it; a blank BF is not used
    return Object.fromEntries(Object.entries(v).filter(([, x]) => x != null));
  if (p === 'carton.boards') return Object.fromEntries(Object.entries(v).filter(([, b]) => b && b.offered !== false && (Array.isArray(b.gsm) ? b.gsm.length : b.gsm))
    .map(([k, b]) => [k, b.price_by === 'gsm' ? { gsm_prices: Object.fromEntries((b.gsm || []).map(g => [g, (b.gsm_prices || {})[g] ?? null])) } : { per_kg: b.per_kg ?? null }]));      // 17 Dec (PRICE_BASIS): the switch's side only
  if (p === 'rigid.wraps') { const t = (get(S.draft, 'capability.rigid.wraps') || []).map(String), wg = get(S.draft, 'capability.rigid.wrap_gsms') || {};
    return Object.fromEntries(Object.entries(v).filter(([k]) => t.includes(String(k))).map(([k, w]) => [k, (wg[k] || []).length > 1      // 17 Dec: by GSM, each GSM's rate
      ? { gsm_rates: Object.fromEntries(wg[k].map(g => [g, (w?.gsm_rates || {})[g] ?? null])) } : { rate: w?.rate ?? null }])); }
  return v;
};
const unconfirmed = (p, v) => {
  v = stockedRows(p, v);
  if (v && typeof v === 'object' && hasBlankLeaf(v)) return true;
  const d = get(S.cat.rate_card_defaults, p);
  return !isConfirmed(p) && (blankVal(v) || (d != null && same(v, d)));
};
// 15 Dec (R3): other rows show or hide by whether this number is blank, so the page redraws when the box loses focus
const REDRAW_ON_BLUR = new Set(['rigid.printed_wrap_per_sheet']);
function fieldInput(path, label, unit, help) {
  const cm = path.match(/^operations\.(slot_crease|die_cut|rotary_die|digital_cut|cutter_creaser|slotter|creaser|printer_slotter|hole_punch)\.(per_1000|per_sheet)$/);
  if (cm) return cutRunField(cm[1], cm[2], label, help);
  unit = liveUnit(path, unit);
  let warnHelp = false;                                 // a help line that is a warning about the value typed stays on screen
  if (path === 'capability.max_colours' && (get(S.draft, 'capability.print_methods') || []).includes('offset')
      && Number(get(S.draft, path)) < 4) { help = `Full-colour (4-colour) offset jobs won't reach you at ${num(get(S.draft, path))}. Most offset presses print 4 or more.`; warnHelp = true; }
  const val = get(S.draft, path);
  // choices that can show or hide other fields re-draw the form; typed numbers don't (keeps focus)
  const change = (v, redraw) => {
    setp(S.draft, path, v);
    if (path.startsWith('commercial.freight.')) delete S.draft.commercial.freight.mode;   // an early shape, never priced
    const byM = path.match(/^capability\.(finishes|extras|inserts|pantone)_by_type\./);       // 15 Dec (Factory matrix D1): the one value follows the per-type ones
    if (byM) {
      const by = get(S.draft, `capability.${byM[1]}_by_type`) || {};
      if (byM[1] === 'pantone') setp(S.draft, 'capability.pantone', Object.values(by).some(v => v === true) ? true : Object.values(by).every(v => v === false) ? false : null);
      else if (byM[1] === 'inserts') setp(S.draft, 'capability.inserts', Object.values(by).some(v => Array.isArray(v) && v.length));
      else { const all = [...new Set(Object.values(by).flatMap(v => v || []))];
        if (byM[1] === 'extras' && (get(S.draft, 'capability.extras') || []).includes('metallic_paper') && !all.includes('metallic_paper')) all.push('metallic_paper');   // 16 Dec (FIXLIST 4.3): the metallic tick stays
        setp(S.draft, `capability.${byM[1]}`, byM[1] === 'finishes' && !all.includes('none') ? ['none', ...all] : all); }
    }
    if (path.startsWith('capability.print_methods_by_type.')) {                           // 15 Dec: each box type's methods; the one list stays their union
      const by = get(S.draft, 'capability.print_methods_by_type') || {}, all = new Set(['corrugated', 'carton', 'rigid'].flatMap(k => by[k] || []));
      setp(S.draft, 'capability.print_methods', ['none', ...['flexo', 'offset', 'digital', 'screen'].filter(m => all.has(m))]);
    }
    if ((S.server?.blank || []).some(([ks]) => ks.join('.') === path)) confirmPath(path);     // 17 Dec: a picked answer stays picked after a reload
    saveDraft(); livePreview(); if (redraw) render();
  };
  let input, rowOK = false;        // T1: a plain number, text, choice or tick is one grid row (label | cell | unit) in Quotation
  // NEW_FACTORY_START_MATRIX (16 Dec): a "None" chip where a factory may offer none. 'keep' lists hold a 'none' member meaning plain / no
  // finish is allowed (always kept); "None" = only that member. 'empty' lists: "None" = an empty list. Untouched (blank) = unanswered.
  const noneMode = NONE_CHIP[unit];
  const withNone = list => (noneMode && noneMode[1] === 'keep' && !everPublished() && !list.includes('none') ? ['none', ...list] : list);     // a published card's list stays as it was
  const noneOn = noneMode && Array.isArray(val) && (noneMode[1] === 'keep' ? val.length > 0 && val.every(x => x === 'none') : !val.length);
  const noneChip = () => (noneMode ? el('button', { type: 'button', class: 'chip nonechip' + (noneOn ? ' on' : ''), 'aria-pressed': String(!!noneOn), 'data-k': 'none',
    onclick: () => change(noneMode[1] === 'keep' ? ['none'] : [], true) }, noneMode[0]) : null);
  if (unit.startsWith('multi:')) {
    const choices = S.cat.choices[unit.slice(6)];
    const cur = new Set((val || []).map(String));
    // What you make: toggle cards in each tab's colour (they create the tabs); other multi-selects: tick chips
    input = el('div', { class: unit === 'multi:material' ? 'chips typecards' : 'chips tick', role: 'group', 'aria-label': label }, noneChip(),
      Object.entries(choices).filter(([k]) => !(unit === 'multi:rigid_wrap' && k === 'speciality' && !cur.has(k))).map(([k, t]) =>
      el('button', {
      type: 'button', class: 'chip' + (cur.has(k) ? ' on' : ''), 'aria-pressed': cur.has(k) ? 'true' : 'false', 'data-k': k,
      onclick: () => {
        if (cur.has(k) && k === 'kraft' && (unit === 'multi:outside_faces' || unit === 'multi:inside_faces')) { toast('Brown kraft is always offered.'); return; }
        // at least one box type, and a way to make mono cartons while they are on
        const left = [...cur].filter(x => x !== k);
        if (cur.has(k) && unit === 'multi:material' && !left.some(x => x === 'corrugated' || x === 'carton' || x === 'rigid')) {
          toast('Keep at least one box type: your quotes are priced from it.'); return;
        }
        if (cur.has(k) && unit === 'multi:backing' && !left.length) {
          toast('Pick card, flute or both while you make mono cartons.'); return;
        }
        // a rigid box needs a board and a wrap: keep one of each while rigid is on
        if (cur.has(k) && !left.length && (unit === 'multi:rigid_greyboard' && path !== 'capability.rigid.kappa' || unit === 'multi:rigid_wrap')) {      // kappa is optional: none is fine
          toast(unit === 'multi:rigid_wrap' ? 'Keep at least one wrap paper while you make rigid boxes.' : 'Keep at least one greyboard thickness while you make rigid boxes.'); return;
        }
        cur.has(k) ? cur.delete(k) : cur.add(k);
        // switching mono cartons on with no way chosen yet: the carton line (card)
        if (unit === 'multi:material' && k === 'carton' && cur.has(k) && everPublished() && !(get(S.draft, 'capability.carton_backings') || []).length)      // a new factory picks its own (NEW_FACTORY_START_MATRIX S5)
          setp(S.draft, 'capability.carton_backings', ['card']);
        // a new card that starts printing offset: 4 colours, so full-colour offset isn't blocked (saved cards keep theirs)
        if (unit === 'multi:print_method' && k === 'offset' && cur.has(k) && !everPublished() && !(Number(get(S.draft, 'capability.max_colours')) >= 4))
          setp(S.draft, 'capability.max_colours', 4);
        change(withNone([...Object.keys(choices).filter(x => cur.has(x)), ...[...cur].filter(x => !(x in choices))].map(x => unit === 'multi:ply' ? Number(x) : x)), true);   // members the picker doesn't list stay
      },
    }, t)));
  } else if (unit.startsWith('groups:')) {
    // Q6: one saved list shown as labelled groups (films and coatings; closures and add-ons; inserts and linings)
    const name = unit.slice(7), choices = S.cat.choices[name] || {}, groups = (S.cat.choice_groups || {})[name] || [];
    const cur = new Set((val || []).map(String));
    input = el('div', { class: 'chipgroups' }, noneMode ? el('div', { class: 'chipgroup' }, el('span', { class: 'muted small cgtitle' }, ''),
      el('div', { class: 'chips tick', role: 'group', 'aria-label': `${label}: none` }, noneChip())) : null, groups.map(([title, keys]) => el('div', { class: 'chipgroup' },
      el('span', { class: 'muted small cgtitle' }, title),
      el('div', { class: 'chips tick', role: 'group', 'aria-label': `${label}: ${title}` }, keys.filter(k => k in choices).map(k =>
        el('button', { type: 'button', class: 'chip' + (cur.has(k) ? ' on' : ''), 'aria-pressed': String(cur.has(k)), 'data-k': k,
          onclick: () => {
            cur.has(k) ? cur.delete(k) : cur.add(k);
            const order = Object.keys(choices);
            change(withNone([...order.filter(x => cur.has(x)), ...[...cur].filter(x => !order.includes(x))]), true);   // 'none' and anything unlisted stay
          } }, choices[k]))))));
  } else if (unit.startsWith('backing_tick:')) {
    rowOK = true;
    // T5: litho-lam is a tick under Corrugated board. It adds flute to the mono carton backings, and Mono carton to the box types
    // (the engine reads litho-lam as mono carton on flute); unticking drops Mono carton again when no backing is left.
    const k = unit.slice(13), have = backings().includes(k);
    input = el('label', { class: 'toggle' }, el('input', { type: 'checkbox', checked: have, onchange: e => {
      const cur = new Set(backings()), mats = new Set(madeTypes());
      if (e.target.checked) { cur.add(k); mats.add('carton'); }
      else { cur.delete(k); if (!cur.size) mats.delete('carton'); }
      if (!mats.size) { toast('Keep at least one box type: your quotes are priced from it.'); e.target.checked = true; return; }
      setp(S.draft, 'capability.carton_backings', ['card', 'flute'].filter(x => cur.has(x)));
      setp(S.draft, 'capability.materials', ['corrugated', 'carton', 'rigid'].filter(x => mats.has(x)));
      saveDraft(); livePreview(); render();
    } }), 'Yes');
  } else if (unit.startsWith('extra_tick:')) {
    rowOK = true;
    // metallic paper is a material, not an effect: a tick that adds or removes it in the same capability.extras list
    const k = unit.slice(11), list = get(S.draft, 'capability.extras') || [];
    input = el('label', { class: 'toggle' }, el('input', { type: 'checkbox', checked: list.includes(k), onchange: e => {
      const cur = new Set(get(S.draft, 'capability.extras') || []);
      e.target.checked ? cur.add(k) : cur.delete(k);
      setp(S.draft, 'capability.extras', [...cur]); saveDraft(); livePreview(); render();
    } }), 'Yes');
  } else if (unit === 'bool') {
    rowOK = true;
    input = el('label', { class: 'toggle' }, el('input', { type: 'checkbox', checked: !!(val ?? get(S.cat.rate_card_defaults, path)), onchange: e => change(e.target.checked, true) }), 'Yes');   // a card saved before the setting shows today's default
  } else if (unit === 'mm×mm') {
    // width × length: a cleared (or 0) half never saves 0; it keeps its last value until a size is typed
    const keep = () => { const cur = get(S.draft, path); return Array.isArray(cur) ? cur : (get(S.cat.rate_card_defaults, path) || []); };
    const a = el('input', { type: 'number', min: 1, value: val?.[0] ?? '', 'aria-label': label + ' width' });
    const b = el('input', { type: 'number', min: 1, value: val?.[1] ?? '', 'aria-label': label + ' length' });
    const msg = el('div', { class: 'help pairmsg', 'aria-live': 'polite' });
    const ch = () => {
      const prev = keep(), out = [a, b].map((x, i) => (x.value === '' || !(Number(x.value) > 0) ? prev[i] : Number(x.value)));
      const blank = [a, b].filter(x => x.value === '' || !(Number(x.value) > 0));
      msg.textContent = blank.length ? `Enter both sizes. Until then we keep ${out.map(x => num(x)).join(' × ')} mm.` : sizeClash(path, out);
      [a, b].forEach(x => x.classList.toggle('bad', blank.includes(x)));
      change(out);
    };
    a.oninput = b.oninput = ch;
    a.onblur = b.onblur = () => { const v = keep(); if (a.value === '' || !(Number(a.value) > 0)) a.value = v[0] ?? ''; if (b.value === '' || !(Number(b.value) > 0)) b.value = v[1] ?? ''; a.classList.remove('bad'); b.classList.remove('bad'); msg.textContent = sizeClash(path, keep()); };
    msg.textContent = sizeClash(path, val);
    rowOK = true;
    input = el('div', { class: 'pairwrap' }, el('div', { class: 'pair' }, el('span', { class: 'pairin' }, a, el('span', { class: 'muted' }, '×'), b), el('em', { class: 'pairunit' }, 'mm')), msg);
  } else if (unit === 'yes_no') {                    // 15 Dec (mono v3): do you charge plates and a die on a new design? No writes 0 to both
    rowOK = true;
    const setTools = v => { setp(S.draft, path, v); saveDraft(); livePreview(); render(); };     // 15 Dec (D3): the engine prices plates and dies at 0 on "No", every type
    input = el('div', { class: 'seg', role: 'group', 'aria-label': label },
      [[true, 'Yes'], [false, 'No']].map(([k, tx]) => el('button', { type: 'button', class: val === k ? 'on' : '', 'aria-pressed': String(val === k), onclick: () => setTools(k) }, tx)));
  } else if (unit === 'spot_uv_unit') {            // 20 Dec (audit): shows the unit it prices in (a type's blank = the shared one); a typed rate converts
    rowOK = true;
    const now = val ?? get(S.draft, 'finishing.spot_uv_unit') ?? 'm2', ratePath = path.replace(/spot_uv_unit$/, 'spot_uv_per_m2');
    const k = x => (FIN_UNITS.find(u => u[0] === x) || [0, 0, 0, 1])[3];
    input = el('select', { onchange: e => { const to = e.target.value, r = get(S.draft, ratePath);
        if (typeof r === 'number') setp(S.draft, ratePath, Math.round(r * k(now) / k(to) * 10000) / 10000);
        change(to, true); toast('Spot UV rate converted to the new unit, so the price stays the same.'); } },
      Object.entries(S.cat.choices[unit]).map(([kk, t]) => el('option', { value: kk, selected: now === kk }, t)));
  } else if (SELECTS.includes(unit)) {
    rowOK = true;
    // 20 Dec (regression): an answer never given shows "Choose…", not the first option as if chosen (board source on a new factory)
    const unanswered = val == null && unit === 'board_source';
    input = el('select', { onchange: e => change(e.target.value, true) },
      unanswered ? el('option', { value: '', selected: true, disabled: true }, 'Choose…') : null,
      Object.entries(S.cat.choices[unit]).map(([k, t]) => el('option', { value: k, selected: val === k }, t)));
  } else if (unit === 'press_units') {             // colour units on the offset press; blank = not said (no extra pass priced)
    rowOK = true;
    input = el('select', { onchange: e => change(e.target.value === '' ? null : Number(e.target.value)) },
      [['', 'Not set'], ...[1, 2, 3, 4, 5, 6, 8, 10].map(n => [n, n])].map(([k, t]) => el('option', { value: k, selected: (val ?? '') === k }, t)));
  } else if (unit === 'colours') {
    rowOK = true;
    input = el('select', { onchange: e => change(Number(e.target.value)) },
      [0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map(n => el('option', { value: n, selected: val === n }, n)));
  } else if (unit === 'table:paper_bf') {          // C4: the factory's own BF list, saved whole (+ Add BF, × remove)
    input = paperBfEditor(path, val);
  } else if (BF_TABLES[unit]) {      // C3: a paper's ₹/kg by BF (white-top, duplex grey back, duplex white back); blank = that paper's flat rate
    const [flatPath, what] = BF_TABLES[unit];
    const flat = get(S.draft, flatPath);              // 16 Dec (DUPLEX_KINDS K4): each paper's own price, never another's
    const wtb = Object.keys(get(S.draft, 'materials.papers_stocked.white_top_bf') || {});      // 17 Dec (TOP_PAPERS W2): white-top's own BFs
    const bfs = (unit === 'table:white_top_bf' && wtb.length ? wtb : Object.keys(get(S.draft, 'materials.paper_bf') || {})).sort((x, y) => x - y);
    input = el('div', {}, el('div', { class: 'bfgrid' }, bfs.map(bf => el('label', { class: 'bfcell', 'data-rk': [...path.split('.'), bf].join('|') },
      el('span', {}, `${bf} BF`),
      el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val?.[bf] ?? '', placeholder: flat ?? '', class: cellBad(`${path}.${bf}`),
        'aria-label': `${bf} BF ${what}, rupees per kg of paper`,
        oninput: e => { const v = numOrNull(e.target.value); const t = { ...(get(S.draft, path) || {}) };
          if (v == null) delete t[bf]; else t[bf] = v; setp(S.draft, path, t); saveDraft(); livePreview(); } }),
      el('em', {}, '₹/kg paper'))))));
  } else if (unit === 'table:duplex_grey_gsm' || unit === 'table:duplex_white_gsm') {      // 17 Dec (TOP_PAPERS D2): duplex ₹/kg by GSM band; blank = the flat price
    const white = unit === 'table:duplex_white_gsm', flat = get(S.draft, white ? 'materials.duplex_white_back_per_kg' : 'materials.duplex_grey_per_kg');
    const old = Object.values(get(S.draft, white ? 'materials.duplex_white_by_bf' : 'materials.duplex_grey_by_bf') || {}).filter(v => typeof v === 'number');
    const avg = old.length ? Math.round(old.reduce((a, b) => a + b, 0) / old.length * 100) / 100 : null;
    input = el('div', {}, el('div', { class: 'bfgrid' }, Object.entries(DUPLEX_BANDS).map(([k, t]) => el('label', { class: 'bfcell', 'data-rk': [...path.split('.'), k].join('|') },
      el('span', {}, t),
      el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val?.[k] ?? '', placeholder: avg ?? flat ?? '', class: cellBad(`${path}.${k}`),
        'aria-label': `Duplex, ${white ? 'white' : 'grey'} back, ${t}, rupees per kg`,
        oninput: e => { const v = numOrNull(e.target.value); const t2 = { ...(get(S.draft, path) || {}) };
          if (v == null) delete t2[k]; else t2[k] = v; setp(S.draft, path, t2); saveDraft(); livePreview(); } }),
      el('em', {}, '₹/kg'))))),
      avg != null ? el('p', { class: 'help' }, `Your prices by BF from before price at their average, ₹${num(avg)}/kg, until you fill these. Duplex has no BF.`) : null);
  } else if (unit === 'table:allowance_ply') {      // C10: what the blank grows by, by ply (blank = 4 × board thickness)
    const plies = (get(S.draft, 'capability.plies') || [3, 5]).map(Number);
    const rowsP = [3, 5, 7].filter(p => p === 3 || plies.some(x => x >= p));
    const cellA = (p, k, t) => el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val?.[p]?.[k] ?? '', placeholder: 'auto',
      class: cellBad(`${path}.${p}.${k}`), 'aria-label': `${p}-ply blank allowance, ${t}, millimetres`,
      oninput: e => { setp(S.draft, `${path}.${p}.${k}`, numOrNull(e.target.value)); saveDraft(); livePreview(); } }), el('em', {}, 'mm'));
    input = el('div', { class: 'slabs' }, el('div', { class: 'slrow allow head muted small' }, el('span', {}, 'Board'), el('span', {}, 'Along the length'), el('span', {}, 'Across the width')),
      ...rowsP.map(p => el('div', { class: 'slrow allow' }, el('span', { class: 'slrange' }, `${p}-ply`), cellA(p, 'length', 'length'), cellA(p, 'deckle', 'width'))),
      el('div', { class: 'help' }, 'Blank shows "auto": 4 × your board thickness. 9-ply uses the 7-ply row.'));
  } else if (unit === 'table:allowance_family') {   // 13 Dec: per-side allowance by design family and ply; blank = board thickness
    const plies = (get(S.draft, 'capability.plies') || [3, 5]).map(Number);
    const pl = [3, 5, 7].filter(p => p === 3 || plies.some(x => x >= p));
    const fams = [['mailer', 'Mailer boxes'], ['tray', 'Trays'], ['tuck', 'Tuck-end and crash-lock'], ['sleeve', 'Sleeves']];
    const cellF = (f, p) => el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val?.[f]?.[p] ?? '', placeholder: 'thickness',
      class: cellBad(`${path}.${f}.${p}`), 'aria-label': `${f}, ${p}-ply, allowance per side in mm`,
      oninput: e => { setp(S.draft, `${path}.${f}.${p}`, numOrNull(e.target.value)); saveDraft(); livePreview(); } }), el('em', {}, 'mm'));
    input = el('div', { class: 'slabs famallow' }, el('div', { class: 'slrow allow head muted small', style: { gridTemplateColumns: `160px repeat(${pl.length}, minmax(0, 1fr))` } },
      el('span', {}, 'Design'), ...pl.map(p => el('span', {}, `${p}-ply`))),
      ...fams.map(([f, t]) => el('div', { class: 'slrow allow', 'data-rk': [...path.split('.'), f].join('|'), style: { gridTemplateColumns: `160px repeat(${pl.length}, minmax(0, 1fr))` } },
        el('span', { class: 'slrange' }, t), ...pl.map(p => cellF(f, p)))));
  } else if (unit === 'table:gsm_extra') {          // extra ₹/kg for light kraft: two cells, 0 = none
    const ch = S.cat.choices.gsm_extra || { lt120: 'Below 120 GSM', lt140: '120–139 GSM' };
    input = el('div', { class: 'bfgrid' }, Object.entries(ch).map(([k, t]) => el('label', { class: 'bfcell', 'data-rk': [...path.split('.'), k].join('|') },
      el('span', {}, t),
      el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val?.[k] ?? '', placeholder: '0', class: cellBad(`${path}.${k}`),
        'aria-label': `Extra for paper ${t}, rupees per kg`,
        oninput: e => { setp(S.draft, `${path}.${k}`, numOrNull(e.target.value)); saveDraft(); livePreview(); } }),
      el('em', {}, '+₹/kg')))));
  } else if (unit === 'table:kraft_shades' && gridView()) {       // V3: folded into the shade table below (a Stocked tick per shade)
    return null;
  } else if (unit === 'table:kraft_shades') {       // kraft shades stocked: natural always on, others tick on/off
    const ch = S.cat.choices.kraft_shade || { natural: 'Natural (NS)', golden: 'Golden (GY)', black: 'Black', coloured: 'Coloured (red, blue…)' };
    const cur = new Set(['natural', ...(Array.isArray(val) ? val : [])]);
    input = el('div', { class: 'chips tick', role: 'group', 'aria-label': label }, Object.entries(ch).map(([k, t]) => k === 'natural'
      ? el('button', { type: 'button', class: 'chip on', 'aria-pressed': 'true', 'aria-disabled': 'true', title: 'Always stocked: your BF price',
        onclick: () => toast('Natural is always on: it is your BF price.') }, t)
      : el('button', { type: 'button', class: 'chip' + (cur.has(k) ? ' on' : ''), 'aria-pressed': cur.has(k) ? 'true' : 'false', 'data-k': k,
        onclick: () => { cur.has(k) ? cur.delete(k) : cur.add(k); change(Object.keys(ch).filter(x => cur.has(x)), true); } }, t)));
  } else if (unit === 'table:shade_extra') {        // let the factory enter the premium before enabling the shade
    const ch = S.cat.choices.kraft_shade || { natural: 'Natural (NS)', golden: 'Golden (GY)', black: 'Black', coloured: 'Coloured (red, blue…)' };
    // 16 Dec (FACTORY_FIRST F3): golden is an outside paper chosen in Factory → What you stock; here only its premium
    const outs = get(S.draft, 'capability.outside_faces');
    const stocked = Array.isArray(outs) ? SHADE_FACES.filter(k => outs.includes(k)) : (get(S.draft, 'materials.kraft_shades') || []);   // 20 Dec (K1)
    input = el('div', { class: 'bfgrid shades' }, Object.entries(ch).filter(([k]) => k !== 'natural' && stocked.includes(k)).map(([k, t]) => el('label', { class: 'bfcell', 'data-rk': [...path.split('.'), k].join('|') },
      el('span', {}, t),
      el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val?.[k] ?? '', placeholder: '0', class: cellBad(`${path}.${k}`),
        'aria-label': `Extra for ${t} kraft, rupees per kg`,
        oninput: e => { setp(S.draft, `${path}.${k}`, numOrNull(e.target.value)); saveDraft(); livePreview(); } }),
      el('em', {}, '+₹/kg')))));
  } else if (unit === 'table:caliper') {
    const rows = caliperKeys();                         // one row per ticked combination (and 7/9-ply as made)
    input = el('div', { class: 'bfgrid' }, Object.keys(val || {}).filter(k => rows.has(k)).map(k => el('label', { class: 'bfcell', 'data-rk': [...path.split('.'), k].join('|') },
      el('span', {}, k.startsWith('ply_') ? `${k.slice(4)}-ply board` : `${k.length * 2 + 1}-ply ${k} board`),   // whole board, liners included, not the flute
      el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, ...calCell(path, k, val[k]), 'aria-label': `${k} board thickness, liners included, mm`, class: cellBad(`${path}.${k}`),
        oninput: e => { setp(S.draft, `${path}.${k}`, numOrNull(e.target.value)); saveDraft(); livePreview(); } }),
      el('em', {}, 'mm')))));
  } else if (unit === 'calibration') {
    // set in Quote a job (Compare with your quote); shown here so a factor never hides in the price (1 = none)
    const f = Number(val ?? 1);
    input = el('div', { class: 'calrow' }, el('b', { class: 'num' }, `×${(Number.isFinite(f) ? f : 1).toFixed(3)}`),
      el('span', { class: 'muted small' }, f === 1 ? 'None applied' : `Your prices are ${f > 1 ? 'raised' : 'lowered'} ${Math.abs((f - 1) * 100).toFixed(1)}%`),
      f === 1 ? null : el('button', { type: 'button', class: 'btn line sm', onclick: () => change(1, true) }, 'Reset to ×1'),
      el('button', { type: 'button', class: 'linkish small', onclick: () => go('test') }, 'Quote a job'));
  } else if (unit === 'table:wrap_gsms') {      // 17 Dec (RIGID_WRAPS W1): the GSMs kept for each wrap paper ticked
    input = wrapGsms(path);
  } else if (unit === 'table:rigid_wraps') {
    input = rigidWraps(path);
  } else if (unit === 'table:rigid_minutes') {
    input = rigidMinutes(path);
  } else if (unit === 'table:rigid_make_by_design') {      // 15 Dec (rigid v1): making ₹ a box, one row per design made
    input = rigidMinutes(path, { unit: '₹ a box', aria: '₹ a box', ph: rigidMakeQtyRate() });
  } else if (unit === 'table:rigid_bands') {           // wrapping per piece by size band: three cells, ₹/piece
    const ch = S.cat.choices.rigid_band || { s: 'Small piece', m: 'Medium piece', l: 'Large piece' };
    input = el('div', { class: 'bfgrid bands' }, Object.entries(ch).map(([k, t]) => el('label', { class: 'bfcell', 'data-rk': [...path.split('.'), k].join('|') },
      el('span', {}, t),
      el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val?.[k] ?? '', class: cellBad(`${path}.${k}`),
        'aria-label': `${label}, ${t.toLowerCase()}, rupees per piece`,
        oninput: e => { setp(S.draft, `${path}.${k}`, numOrNull(e.target.value)); saveDraft(); livePreview(); } }),
      el('em', {}, '₹/piece')))));
  } else if (unit === 'table:other') {
    input = otherCharges(path);
  } else if (unit === 'table:grades') {
    input = gradesEditor(path);
  } else if (unit === 'corr_sheet_mode' || unit === 'reel_choice') {      // 16 Dec (SHEETS_MATRIX C2): the corrugated three-way choice; rule or list of reels
    const ch = (S.cat.choices || {})[unit] || {};
    input = el('div', { class: 'seg sheetmode', role: 'group', 'aria-label': label },
      Object.entries(ch).map(([k, tx]) => el('button', { type: 'button', class: (val || (unit === 'reel_choice' ? 'rule' : null)) === k ? 'on' : '',      // 17 Dec: a blank sheet choice shows none picked
        'aria-pressed': String((val || (unit === 'reel_choice' ? 'rule' : null)) === k), onclick: () => change(k, true) }, tx)));
    rowOK = true;
  } else if (unit === 'table:reels_in') {
    input = reelsTable(path, label, change);
  } else if (unit === 'sheet_mode') {                // 16 Dec (SHEETS_MATRIX S6): fixed sizes or any size between limits; the other choice's fields hide, their values stay
    const ch = S.cat.choices.sheet_mode || { fixed: 'Fixed sizes', range: 'Any size' };
    input = el('div', { class: 'seg sheetmode', role: 'group', 'aria-label': label },
      Object.entries(ch).map(([k, tx]) => el('button', { type: 'button', class: val === k ? 'on' : '', 'aria-pressed': String(val === k), onclick: () => change(k, true) }, tx)));
    rowOK = true;
  } else if (unit === 'table:sheet_sizes_in' || unit === 'table:sheet_sizes_mm') {
    input = sheetSizesTable(path, label, unit, val, change);
  } else if (unit === 'table:rigid_boards') {        // RIGID_BOARDS_MATRIX R1: one row a board; 16 Dec (FACTORY_FIRST F7): Factory holds the rows, no price
    input = rigidBoardsTable(path, label);
  } else if (unit === 'table:rigid_board_prices') {  // FACTORY_FIRST F7: Quotation prices each board Factory lists
    input = rigidBoardPrices(path, label);
  } else if (unit.startsWith('table:print_rules:')) {  // 17 Dec (FACTORY_SCREEN_MATRIX F3): colours and Pantone for each print method
    input = printRulesTable(unit.slice(18));
  } else if (unit === 'sizes_in') {                  // mono carton board sheets bought: "20x30, 23x36" (inches)
    rowOK = true;
    const txt = Array.isArray(val) ? val.map(p => p.join('x')).join(', ') : '';
    input = el('div', { class: 'unit' }, el('input', { type: 'text', value: txt, placeholder: 'e.g. 20x30, 23x36', 'aria-label': `${label}, inches`,
      onchange: e => {
        const parts = e.target.value.split(/[,;]+/).map(x => x.trim()).filter(Boolean);
        const out = parts.map(x => x.split(/\s*[x×*]\s*/i).map(Number)).filter(p => p.length === 2 && p.every(n => n > 0));
        if (out.length < parts.length) toast('Write each size as width x length in inches, e.g. 20x30');
        change(out.length ? out : null, true);
      } }), el('em', {}, 'in'));
  } else if (unit === 'table:offset_slabs') {         // offset run: one rate, then breaks by sheets (the shared slab table); a card with saved three-size slabs keeps them
    const slabs = val && typeof val === 'object' ? val : {};
    const legacy = ['1000', '3000', '5000'].some(k => slabs[k] != null);
    if (!legacy) {
      const flat = el('input', { type: 'number', step: 'any', min: 0, value: get(S.draft, 'printing.offset_per_1000') ?? '', class: cellBad('printing.offset_per_1000'),
        'aria-label': `${label}, rupees per 1,000 sheets a colour`, oninput: e => { setp(S.draft, 'printing.offset_per_1000', numOrNull(e.target.value)); saveDraft(); livePreview(); } });
      const one = el('div', { class: 'unit' }, flat, el('em', {}, '₹/1,000 sheets a colour'));
      input = S.tab === 'rigid' ? one : withTiers(el('div', {}, one), 'printing.offset_per_1000', '₹/1,000 sheets a colour');   // a rigid wrap's sheets are not counted by quantity yet
    } else {
    const base = get(S.draft, 'printing.offset_per_1000');
    const hasFirstSlab = val?.['1000'] != null;                     // a card that saved a 1,000-sheet slab keeps it (it bills at least 1,000 sheets)
    const rowsO = [['1000', 'Up to 1,000 sheets', hasFirstSlab ? `${path}.1000` : 'printing.offset_per_1000'],
                   ['3000', '1,001 – 3,000 sheets', `${path}.3000`], ['5000', '3,001 sheets and over', `${path}.5000`]];
    input = el('div', { class: 'slabs' }, el('div', { class: 'slrow head muted small' }, el('span', { class: 'lrow' }, 'Job size'), el('span', { class: 'lrow' }, 'Run, per colour'), el('span')),
      ...rowsO.map(([k, t, p], i) => el('div', { class: 'slrow' }, el('div', { class: 'slqty' }, el('span', { class: 'slrange' }, t)),
        el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: get(S.draft, p) ?? '', class: cellBad(i === 0 ? 'printing.offset_per_1000' : p),
          placeholder: i === 0 ? '' : String(base ?? ''), 'aria-label': `${label}, ${t.toLowerCase()}, rupees per 1,000 sheets a colour`,
          oninput: e => { setp(S.draft, p, numOrNull(e.target.value)); saveDraft(); livePreview(); } }), el('em', {}, '₹/1,000')), el('span'))),
      el('div', { class: 'help' }, 'The first row is your offset run. A blank row below uses it.'));
      // a card whose 1,000-sheet slab is blank can move to quantity breaks with the same prices
      if (slabs['1000'] == null && S.tab !== 'rigid') input.append(el('button', { type: 'button', class: 'linkbtn', onclick: () => {
        const flatV = get(S.draft, 'printing.offset_per_1000');
        const rows = [{ min_qty: 1001, rate: slabs['3000'] ?? flatV }, { min_qty: 3001, rate: slabs['5000'] ?? flatV }];
        (S.draft.qty_rates ||= {})['printing.offset_per_1000'] = rows;
        setp(S.draft, 'printing.offset_slabs', null); saveDraft(); livePreview(); render();
      } }, 'Move these to quantity breaks'));
    }
  } else if (unit === 'table:carton_boards' || unit === 'table:carton_stock') {
    input = cartonBoards(path);                          // 15 Dec (Factory matrix D2): Factory → What you stock
  } else if (unit === 'table:carton_prices') {
    input = cartonBoardPrices(path);                     // Quotation → Board: the price of each board you stock
  } else if (unit === 'combos') {
    input = comboTicks(path, label);
  } else if (unit === 'table:papers') {
    input = papersStocked(path);
  } else if (unit === 'table:margin_slabs') {
    input = marginSlabs(path);
  } else if (unit === 'table:corr_slabs') {
    input = qtySlabs(path, SLAB_CFG.corr);
  } else if (unit === 'date') {
    // mill prices are dated by the page itself (stampMillDate); the factory no longer types it
    input = path === 'materials.rates_updated' ? el('p', { class: 'muted' }, val ? `Updated ${fmtDateLong(val)}. Set automatically when you change a mill price.` : 'Set automatically when you change a mill price.')
      : el('input', { type: 'date', value: val || '', oninput: e => change(e.target.value) });
  } else if (unit === '' || typeof val === 'string' && isNaN(Number(val))) {
    rowOK = true;
    input = el('input', { type: 'text', value: val ?? '', oninput: e => change(e.target.value) });
  } else {
    rowOK = true;
    input = el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val ?? '',
      placeholder: blankMeans(path), 'aria-label': `${label}${unit ? ', ' + unit : ''}`,
      oninput: e => change(numOrNull(e.target.value)),
      ...(REDRAW_ON_BLUR.has(path) ? { onchange: () => render() } : {}) }), el('em', {}, unit));
  }
  const wide = unit.startsWith('multi:') || unit.startsWith('table:') || unit === 'combos';
  // first setup only: a rate still at our default says so (no per-field note once the factory has published)
  const d = get(S.cat.rate_card_defaults, path);
  const st = startOf(path), unconf = !!st && (st === 'needed' || st === 'check') && unconfirmed(path, val);
  const reqEmpty = !unconf && gridView() && path.startsWith('profile.') && missing().some(([p]) => p === path);      // a published factory with a required answer still empty
  const needTag = (unconf && st === 'needed') || reqEmpty ? el('span', { class: 'req', 'aria-label': 'needed', title: "Your own answer: we don't guess this one" }, '*') : null;      // V1: a * after the label, no coloured cell
  const asRow = rowOK && gridView();
  const foldHelp = gridView() && !!help && !warnHelp;       // Quotation and Monthly prices: a help line moves behind the label's ⓘ (tables too)
  if (foldHelp && !INFO[infoKey(path)]) INFO[path] = { key: path, label, text: help };
  const head = lab(label, path, (S.cat.trade_names || {})[path]);
  if (needTag) (head.querySelector('label') || head).append(needTag);
  if (unconf) {                                         // a plain number or text box still at our typical value shows empty: needed = bare, check = grey "Typical x"
    const box = input.matches?.('input') ? input : input.querySelector?.('input[type=number], input[type=text]');
    if (box && !wide && !Array.isArray(val) && (val == null || typeof val !== 'object')) {
      if (!blankVal(val)) box.value = '';
      if (st === 'check' && typeof d === 'number') box.placeholder = `Typical ${d}`;
      if (asRow && st === 'needed' && box.type === 'number') box.placeholder = `your ${unit.replace(/^₹\/?/, '₹/')}`.trim();
    }
    const sel = st === 'needed' ? (input.matches?.('select') ? input : input.querySelector?.('select')) : null;
    if (sel) { const o = document.createElement('option'); o.value = ''; o.textContent = 'Choose…'; o.disabled = true; sel.prepend(o); sel.value = ''; }   // no answer yet: no option looks picked
  }
  // a table marks only its refused cell (the inputs below); a plain field turns red as a whole
  const chipRow = gridView() && (unit.startsWith('multi:') || unit.startsWith('groups:') || unit === 'combos');
  const sheetTable = gridView() && unit.startsWith('table:');
  if (sheetTable) {                                     // V2: a header row inside the small label | cell | unit tables
    const g = input.matches?.('.bfgrid') ? input : input.querySelector?.('.bfgrid');
    if (g && TABLE_HEADS[unit] && !g.querySelector(':scope > .sheethead')) g.prepend(sheetHeadRow(TABLE_HEADS[unit]));
  }
  const node = el('div', { 'data-path': path, class: 'field' + (wide ? ' wide' : '') + (sheetTable ? ' sheettable' : '') + (chipRow ? ' chiprow' : '') + (asRow ? ' row' : '') + (!unit.startsWith('table:') && S.errPaths.some(b => hit(path, b)) ? ' bad' : '') },
    head, input, help && !foldHelp ? el('div', { class: 'help' }, help) : null);
  node.addEventListener('input', () => { clearErr(path); node.classList.remove('bad'); });
  node.addEventListener('change', () => clearErr(path));
  if (reqEmpty) {
    node.classList.add('start-needed');
    node.addEventListener('input', () => { if (String(get(S.draft, path) ?? '').trim()) { node.classList.remove('start-needed'); needTag?.remove(); } });
  }
  if (unconf) {                                         // any answer, even the same number, confirms it
    if (st === 'needed') node.classList.add('start-needed');
    const done = () => { confirmPath(path); node.classList.remove('start-needed'); needTag?.remove(); };
    node.addEventListener('input', done, { once: true });
    node.addEventListener('change', done, { once: true });
    if (wide && !(val && typeof val === 'object' && hasBlankLeaf(val))) node.addEventListener('click', done, { once: true });      // chips confirm on a tap; a table waits for its prices
    else if (!wide && typeof unit === 'string' && unit.startsWith('groups:')) node.addEventListener('click', done, { once: true });
  }
  if (asRow) {                                          // (after the confirm listeners above, so a first answer counts) yellow while the draft differs from what is published (a still-unanswered cell isn't edited yet)
    const edited = () => node.classList.toggle('edited', (!unconf || isConfirmed(path)) && !same(get(S.draft, path), get(S.server?.data, path)));
    node.addEventListener('input', edited); node.addEventListener('change', edited);
    edited();
  }
  return !wide && typeof unit === 'string' && unit && !unit.startsWith('table:') ? withTiers(node, path, unit) : node;
}

// Q4: "By quantity" under a run rate. Row 1 is the rate above; tiers from the second row up are saved in qty_rates[<rate path>].
const qtyBasis = p => (S.cat.qty_rate_paths || {})[p];
let tiersOff = false;           // T1: no "By quantity" in Essentials or Monthly prices; it belongs under the run rates in the step sections
function withTiers(node, path, unit) {
  const basis = qtyBasis(path);
  if (!basis) return node;
  const tiers = () => (S.draft.qty_rates || {})[path] || [];
  if (tiersOff && !tiers().length) return node;
  const host = el('div', { class: 'tiers' });
  let open = tiers().length > 0;
  const toggle = el('button', { type: 'button', class: 'linkbtn tiertoggle', onclick: () => { open = !open; paint(); } });
  const cfg = { val: 'rate', unit, head: 'Rate', info: 'qty_rates[]', fixedFirst: true, flat: path, first: 5000,
    qtyUnit: basis === 'boxes' ? 'boxes' : 'sheets',
    get: tiers, set: list => { const q = S.draft.qty_rates ||= {}; if (list.length) q[path] = list; else delete q[path]; } };
  function paint() {
    toggle.textContent = `${open ? '▾' : '▸'} By quantity${tiers().length ? ` (${tiers().length + 1} rates)` : ''}`;
    toggle.setAttribute('aria-expanded', String(open));
    node.classList.toggle('wide', open);                   // the table needs the full width of the form
    host.replaceChildren(...(open ? [qtySlabs(`qty_rates.${path}`, cfg)] : []));
  }
  node.append(el('div', { class: 'tierrow' }, toggle, infoBtn('qty_rates', 'a different rate by quantity')), host);
  paint();
  return node;
}

// T1: like a sheet. Enter goes to the next cell (Shift+Enter back); a column of numbers pasted into a cell fills the cells below it.
const rowInputs = from => [...from.closest('.stbody, .stp, #view')?.querySelectorAll('.field.row input:not([type=checkbox]):not(:disabled), .field.row select') || []];
document.addEventListener('keydown', e => {
  const t = e.target;
  if (e.key !== 'Enter' || !t.matches?.('.field.row input')) return;
  const all = rowInputs(t), i = all.indexOf(t), nx = all[i + (e.shiftKey ? -1 : 1)];
  if (nx) { e.preventDefault(); nx.focus(); nx.select?.(); }
});
document.addEventListener('paste', e => {
  const t = e.target, text = e.clipboardData?.getData('text') || '';
  if (!t.matches?.('.field.row input[type=number]') || !/[\r\n\t]/.test(text.trim())) return;
  const vals = text.trim().split(/[\r\n\t]+/).map(v => v.replace(/[,₹\s]/g, '')).filter(v => v !== '');
  if (vals.length < 2 || vals.some(v => isNaN(Number(v)))) return;
  e.preventDefault();
  const all = rowInputs(t).filter(x => x.type === 'number'), i = all.indexOf(t);
  vals.forEach((v, k) => { const c = all[i + k]; if (c) { c.value = v; c.dispatchEvent(new Event('input', { bubbles: true })); } });
});

// V1: a changed, unpublished table row has a dot before its label. A row carries data-rk (its keys in the card, joined by |); the dot is on while
// the draft's value there differs from the published card. Painted after a draw, repainted on every typed or chosen change.
const rowChanged = r => {
  const k = r.dataset.rk.split('|'), now = getArr(S.draft, k);
  if (!everPublished() && blankVal(now)) return false;        // a new factory's still-empty cell is not an edit (the bar counts what is needed)
  return !same(now, getArr(S.server?.data, k));
};
function paintRowEdits(root = document) { root.querySelectorAll?.('[data-rk]').forEach(r => r.classList.toggle('edited', rowChanged(r))); }
for (const ev of ['input', 'change']) document.addEventListener(ev, e => { const r = e.target.closest?.('[data-rk]'); if (r) r.classList.toggle('edited', rowChanged(r)); });

// a refused table cell: only that input turns red (FIXES 10b); typing in it clears the mark
// 17 Dec (AUDIT_FIX R13): a smallest sheet bigger than the largest it must fit says why it is refused (either way round)
function sizeClash(path, v) {
  const two = x => (Array.isArray(x) && x.length === 2 && x.every(n => Number(n) > 0) ? x.map(Number).sort((p, q) => p - q) : null);
  const me = two(v), fmt = x => x.map(n => num(n)).join(' × ');
  if (!me) return '';
  const press = get(S.draft, 'capability.press_max_mm'), mine = get(S.draft, 'carton.sheet_max_mm');
  const made = get(S.draft, 'capability.materials') || [], cprint = get(S.draft, 'capability.print_methods_by_type.carton') || [];
  const lims = path === 'capability.press_min_mm' ? [[press, "your press's largest sheet"]]
    : path === 'carton.sheet_min_mm' ? [...((made.includes('rigid') || cprint.includes('offset')) ? [[press, "your press's largest sheet"]] : []), [mine, 'your largest sheet you can get']] : [];
  for (const [lim, name] of lims) {
    const l = two(lim);
    if (l && (me[0] > l[0] + 0.05 || me[1] > l[1] + 0.05)) return `Bigger than ${name} (${fmt(lim)} mm), even turned round. Make it smaller, or change that size.`;
  }
  return '';
}
const cellBad = p => (S.errPaths.includes(p) ? 'bad' : null);
document.addEventListener('input', e => { if (e.target.matches?.('input.bad, select.bad')) e.target.classList.remove('bad'); }, true);

// ---------------------------------------------------------------- GSM chips (carton boards and papers stocked)
// No comma typing: each GSM is a chip with ✕; "+ Add GSM" opens quick picks of common GSMs plus an "Other" box (Enter
// adds). Tapping a chip opens a small panel for its own ₹/kg (blank = the row's rate). Chips with a price show it.
function gsmChips({ gsms, prices = {}, base, quick, range, label, onChange, minOne = false, ownPrice = true, suggest = false }) {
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
        ownPrice
          ? el('button', { type: 'button', class: 'gtap', 'aria-label': `${g} GSM${p != null ? `, own price ₹${p} a kg` : ''}. Set its own price`,
              'aria-expanded': String(priced === g), onclick: () => { priced = priced === g ? null : g; adding = false; msg = ''; draw(); } },
              el('b', {}, String(g)), p != null ? el('span', { class: 'gp' }, ` · ₹${num(p)}`) : null)
          : el('span', { class: 'gtap static', title: p != null ? `Own price ₹${num(p)} a kg, set earlier and still used` : null },   // Q2: GSM ticks only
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
    // T6: a new factory starts with no GSM; the common ones show as dashed toggles to tap (a saved list keeps its own chips)
    const hints = suggest ? quick.filter(q => !list.includes(q)).map(q => el('button', { type: 'button', class: 'gsuggest', 'aria-label': `Add ${q} GSM`,
      onclick: () => { list = [...list, q].sort((a, b) => a - b); msg = ''; commit(); draw(); } }, `+ ${q}`)) : [];
    host.replaceChildren(...[el('div', { class: 'gchiprow' }, ...chips, ...hints, addBtn), panel,
      msg ? el('div', { class: 'help gmsg', role: 'alert' }, msg) : null].filter(Boolean));
  }
  draw();
  return host;
}
// T6: once per factory, a factory that has not published starts with empty GSM lists (the common GSMs are suggestions to tap).
// A published factory, and any draft already past this, keeps what it has. Not a price change: stocked papers only raise a warning.
function blankFirst(what, apply) {
  const f = flow();
  if (everPublished() || f['blank_' + what]) return;
  f['blank_' + what] = true; saveFlow();
  apply(); saveDraft();
}
const CARTON_QUICK = [200, 230, 250, 280, 300, 350, 400];
const KRAFT_QUICK = [100, 120, 140, 150, 180, 200, 230, 250];      // 20 Dec (GSM_ALL_ON A1): 230 and 250 too (Extra heavy-duty needs them); a new BF starts with all
const DUPLEX_QUICK = [200, 230, 250, 280, 300, 350, 400];      // 17 Dec (TOP_PAPERS D1): duplex board is sold about 200-400 GSM

// ---------------------------------------------------------------- mono carton boards: GSM chips (own ₹/kg), ₹/kg, offered
// 15 Dec (Factory matrix D2): Quotation holds only the prices of the boards stocked in Factory: ₹/kg a board, and a GSM's own ₹/kg
function cartonBoardPrices(path) {
  const boards = Object.entries(get(S.draft, path) || {}).filter(([, b]) => b && b.offered !== false && (b.gsm || []).length);
  if (!boards.length) return el('p', { class: 'muted small' }, 'Tick the boards you stock under ',
    el('button', { type: 'button', class: 'linkish small', onclick: () => go('factory', 'carton_stock') }, 'Factory & capability → Mono carton → What you stock'), ' first.');
  const save = () => { saveDraft(); livePreview(); };
  const row = ([k, b]) => {
    const gsms = (Array.isArray(b.gsm) ? b.gsm : String(b.gsm ?? '').split(/[,\s]+/)).map(Number).filter(x => x > 0).sort((a, c) => a - c);
    const kg = el('input', { type: 'number', step: 'any', min: 0, value: b.per_kg ?? '', 'aria-label': `${b.label || k}, rupees per kg`, class: cellBad(`${path}.${k}.per_kg`),
      oninput: e => { setp(S.draft, `${path}.${k}.per_kg`, numOrNull(e.target.value)); save(); } });
    const mode = b.price_by === 'gsm' ? 'gsm' : 'one';      // 17 Dec (PRICE_BASIS S1): One rate | By GSM
    const pick = to => {
      if (to === mode) return;
      if (to === 'gsm' && typeof b.per_kg === 'number') { const gp = { ...(b.gsm_prices || {}) }; for (const g of gsms) if (typeof gp[g] !== 'number') gp[g] = b.per_kg; setp(S.draft, `${path}.${k}.gsm_prices`, gp); }
      setp(S.draft, `${path}.${k}.price_by`, to); save(); render();
    };
    const sw = el('div', { class: 'seg sheetmode cbsw', role: 'group', 'aria-label': `${b.label || k}: price` }, [['one', 'One rate'], ['gsm', 'By GSM']].map(([m_, t]) =>
      el('button', { type: 'button', class: mode === m_ ? 'on' : '', 'aria-pressed': String(mode === m_), onclick: () => pick(m_) }, t)));
    const own = mode === 'one' ? [el('span', { class: 'muted small' }, 'One rate for every GSM')] : gsms.map(g => el('label', { class: 'gsmown' }, el('span', { class: 'muted small' }, `${g} GSM`),
      el('input', { type: 'number', step: 'any', min: 0, value: (b.gsm_prices || {})[g] ?? '', class: cellBad(`${path}.${k}.gsm_prices.${g}`), 'aria-label': `${b.label || k} ${g} GSM, own rupees per kg`,
        oninput: e => { const cur = { ...(get(S.draft, `${path}.${k}.gsm_prices`) || {}) }; const v = numOrNull(e.target.value);
          if (v == null) delete cur[g]; else cur[g] = v; setp(S.draft, `${path}.${k}.gsm_prices`, cur); save(); } })));
    return el('div', { class: 'cbrow' }, el('div', { class: 'cbname' }, el('b', {}, b.label || k), sw), el('div', { class: 'gsmowns' }, own),
      mode === 'one' ? el('div', { class: 'unit' }, kg, el('em', {}, '₹/kg')) : el('span', { class: 'muted' }, '–'));
  };
  return el('div', { class: 'cboards' }, el('div', { class: 'cbrow head muted small' },
    el('span', {}, 'Board'), el('span', { class: 'lrow' }, '₹/kg by GSM', infoBtn(`${path}.*.gsm_prices`, 'GSM price')), el('span', { class: 'lrow' }, '₹/kg, one rate', infoBtn(`${path}.*.per_kg`, 'board rate, ₹/kg'))),
    boards.map(row), el('p', { class: 'muted small' }, 'Each board: one rate for every GSM, or a rate for each GSM. Which boards and GSMs you stock: Factory & capability → Mono carton.'));
}
function cartonBoards(path) {
  blankFirst('boards', () => {                       // T6: a new factory ticks its own GSMs; a board with none is not offered yet
    const b = get(S.draft, path) || {};
    for (const bd of Object.values(b)) if (bd && typeof bd === 'object') { bd.gsm = []; bd.offered = false; delete bd.gsm_prices; }
  });
  const fresh = !everPublished();
  const boards = get(S.draft, path) || {};
  const save = () => { saveDraft(); livePreview(); };
  const head = (t, k) => el('span', { class: 'lrow' }, t, infoBtn(`${path}.*.${k}`, t === '₹/kg' ? 'board rate, ₹/kg' : t));
  const rowOf = ([k, b]) => {
    // a saved comma list (or a string) becomes chips
    const listOf = v => (Array.isArray(v) ? v : String(v ?? '').split(/[,\s]+/)).map(Number).filter(x => x > 0);
    const own = Object.keys(b.gsm_prices || {}).length > 0;
    const chips = gsmChips({ gsms: listOf(b.gsm), prices: {}, base: null, quick: CARTON_QUICK, range: [150, 600],
      label: b.label || k, minOne: b.offered !== false, ownPrice: false, suggest: fresh, onChange: (gsms) => {
        const first = !listOf(b.gsm).length && gsms.length && b.offered === false;
        setp(S.draft, `${path}.${k}.gsm`, gsms);
        if (first) { setp(S.draft, `${path}.${k}.offered`, true); on.checked = true; }
        save();
      } });
    if (S.errPaths.includes(`${path}.${k}.gsm`)) chips.classList.add('bad');
    const kg = el('input', { type: 'number', step: 'any', min: 0, value: b.per_kg ?? '', 'aria-label': `${b.label || k}, rupees per kg`, class: cellBad(`${path}.${k}.per_kg`),
      oninput: e => { setp(S.draft, `${path}.${k}.per_kg`, numOrNull(e.target.value)); save(); } });
    const on = el('input', { type: 'checkbox', checked: b.offered !== false, 'aria-label': `Offer ${b.label || k}`,
      onchange: e => {
        if (e.target.checked && !listOf(get(S.draft, `${path}.${k}.gsm`)).length) { e.target.checked = false; toast(`Tick a GSM for ${b.label || k} first.`); return; }
        setp(S.draft, `${path}.${k}.offered`, e.target.checked); save(); } });
    void kg; void own;
    return el('div', { class: 'cbrow stock' }, el('b', {}, b.label || k), chips, el('label', { class: 'toggle' }, on));
  };
  // Q6: PE coating is for food contact, whatever the board under it: its row sits in its own group, not among the duplex and FBB boards
  const all = Object.entries(boards), plain = all.filter(([k]) => k !== 'pe'), food = all.filter(([k]) => k === 'pe');
  return el('div', { class: 'cboards' }, el('div', { class: 'cbrow head muted small' },
    el('span', {}, 'Board'), head('GSM you stock', 'gsm'), head('Offered', 'offered')),
  plain.map(rowOf),
  food.length ? el('div', { class: 'psgroup muted small' }, 'Food contact: PE-coated board') : null, food.map(rowOf),
  el('p', { class: 'muted small' }, 'Tap the GSMs you stock. A board with no GSM is not offered yet. Prices: Quotation → Mono carton → Board.'));
}

// ---------------------------------------------------------------- rigid: greyboard by thickness and wrap papers
// One row per thickness / paper ticked under Factory & capability (rows not ticked keep their values and still price
// if a brief asks). Thickness keys hold a dot ("2.0"), so cells are written on the row object, never through setp().
const sameKey = (a, b) => String(a) === String(b) || Number(a) === Number(b);
// the engine's defaults (pricing.DEFAULT_RATE_CARD capability.rigid): a factory that has just switched Rigid on, or a
// draft saved before rigid existed, has no ticks yet, so the tables showed no inputs (founder, 6 Dec). Seed them.
const NONE_CHIP = { 'multi:print_method_corr': ['No printing', 'keep'], 'multi:print_method_card': ['No printing', 'keep'], 'multi:print_method_rigid': ['No printing', 'keep'],
  'groups:finish': ['None', 'keep'], 'multi:insert_kind': ['None', 'empty'], 'groups:rigid_closure': ['None', 'empty'], 'groups:rigid_insert': ['None', 'empty'] };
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
  if (!(get(S.draft, tickPath) || []).length && RIGID_TICK_DEFAULTS[tickPath] && everPublished()) seedRigidTicks();      // a new factory ticks its own (S6-S8)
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
// labour minutes a box by rigid design (R7.2): one cell per rigid design the factory makes; blank = per-piece rates
// 15 Dec (rigid v1): a saved "Making, all in" rate by quantity: the grey placeholder of a design with no rate of its own
function rigidMakeQtyRate() {
  const sl = get(S.draft, 'rigid.make_per_box_by_qty');
  const v = Array.isArray(sl) && sl.length ? sl[0]?.value : null;
  return typeof v === 'number' ? `uses ${num(v)}` : '';
}
function rigidMinutes(path, o = { unit: 'min', aria: 'minutes a box', ph: '' }) {
  const made = [...selectedDesigns('rigid')];
  const ds = S.cat.designs.filter(d => isRigid(d) && made.includes(d.code));
  if (!ds.length) return el('p', { class: 'muted small' }, 'Pick your rigid designs under Factory & capability first.');
  const val = get(S.draft, path) || {};
  return el('div', { class: 'bfgrid bands' }, ds.map(d => el('label', { class: 'bfcell', 'data-rk': [...path.split('.'), d.code].join('|') },
    el('span', {}, d.name.replace(/^Rigid /, '')),
    el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: val[d.code] ?? '', class: cellBad(`${path}.${d.code}`),
      'aria-label': `${d.name}, ${o.aria}`, placeholder: o.ph || '',
      oninput: e => { const v = numOrNull(e.target.value); const cur = { ...(get(S.draft, path) || {}) };
        if (v === null) delete cur[d.code]; else cur[d.code] = v;
        setp(S.draft, path, cur); saveDraft(); livePreview(); } }),
      el('em', {}, o.unit)))));
}
function wrapGsms(path) {
  const ticked = get(S.draft, 'capability.rigid.wraps') || [];
  if (!ticked.length) return el('p', { class: 'muted small' }, 'Tick the wrap papers you use above first.');
  const labs = S.cat.enums?.wrap || S.cat.choices?.rigid_wrap || {};
  return el('div', { class: 'papers' }, ticked.map(w => el('div', { class: 'psrow' }, el('b', { class: 'pst' }, labs[w] || w),
    gsmChips({ gsms: (get(S.draft, path) || {})[w] || [], prices: {}, base: null, quick: [100, 120, 128, 157, 170, 200], range: [40, 600], label: labs[w] || w,
      ownPrice: false, suggest: true, onChange: g => { const cur = { ...(get(S.draft, path) || {}) }; if (g.length) cur[w] = g; else delete cur[w]; setp(S.draft, path, cur); saveDraft(); livePreview(); } }))),
    el('p', { class: 'muted small' }, 'No GSM ticked: the wrap keeps the one GSM under Quotation → Rigid → Wrap papers.'));
}
function rigidWraps(path) {
  const host = el('div', { class: 'rtable rwr' });
  const units = S.cat.choices.wrap_unit || { kg: '₹ per kg', m2: '₹ per m²', sheet: '₹ per sheet' };
  const short = { kg: 'Per kg', m2: 'Per m²', sheet: 'Per sheet' };
  function draw() {
    const rows = rigidRows(path, 'capability.rigid.wraps', 'rigid_wrap');
    if (!rows.length) { host.replaceChildren(el('p', { class: 'muted small' }, 'Tick the wrap papers you use under Factory & capability → Rigid → What you stock first.')); return; }
    const head = (t, k, a) => el('span', { class: 'lrow' }, t, infoBtn(`${path}.*.${k}`, a));
    host.replaceChildren(el('div', { class: 'rrow head muted small' }, el('span', {}, 'Paper'), head('GSM', 'gsm', 'wrap GSM'),
      head('Priced', 'unit', 'how the wrap is priced'), head('Rate', 'rate', 'wrap rate'), head('Time ×', 'hand_factor', 'wrapping time factor')),
    ...rows.map(r => {
      const u = ['m2', 'sheet'].includes(r.row.unit) ? r.row.unit : 'kg';
      const seg = el('select', { class: 'wunitsel', 'aria-label': `${r.lab}: priced`, onchange: e => { rigidPut(path, r.k, 'unit', e.target.value); draw(); } },
        Object.keys(units).map(x => el('option', { value: x, selected: x === u }, units[x])));      // V3: three buttons became one choice
      const num_ = (prop, unit, aria) => el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: r.row[prop] ?? '',
        class: rowBad(path, r.k, prop), 'aria-label': `${r.lab}, ${aria}`, oninput: e => rigidPut(path, r.k, prop, numOrNull(e.target.value)) }), el('em', {}, unit));
      // per sheet: the sheet size bought (inches), e.g. 20 × 30
      const sz = u === 'sheet' ? el('div', { class: 'unit' }, el('input', { type: 'text', value: (r.row.sheet_in || [20, 30]).join('x'),
        class: rowBad(path, r.k, 'sheet_in'), 'aria-label': `${r.lab}, sheet size in inches`, placeholder: '20x30',
        onchange: e => { const p_ = e.target.value.split(/\s*[x×*]\s*/i).map(Number);
          if (p_.length === 2 && p_.every(n => n > 0)) rigidPut(path, r.k, 'sheet_in', p_); else toast('Write the sheet as width x length in inches, e.g. 20x30'); } }),
        el('em', {}, 'in'), infoBtn(`${path}.*.sheet_in`, 'sheet size')) : null;
      const rateUnit = { m2: ['₹/m²', 'rupees per square metre'], sheet: ['₹/sheet', 'rupees per sheet'], kg: ['₹/kg', 'rupees per kg'] }[u];
      // 17 Dec (RIGID_WRAPS W1 / W2; user: "assume the users will input by GSM"): a wrap kept in several GSMs is priced by GSM, one rate a GSM
      const gsms = ((get(S.draft, 'capability.rigid.wrap_gsms') || {})[r.k] || []).slice().sort((a, b) => a - b);
      const byG = gsms.length > 1;
      const gsmCell = byG ? el('span', { class: 'muted small wgl' }, gsms.join(' · ') + ' GSM') : num_('gsm', 'GSM', 'GSM');
      const rateCell = byG ? el('div', { class: 'wgrates' }, gsms.map(g => el('label', { class: 'unit wgr' }, el('span', { class: 'muted small' }, `${g} GSM`),
        el('input', { type: 'number', step: 'any', min: 0, value: (r.row.gsm_rates || {})[g] ?? '', class: rowBad(path, r.k, 'gsm_rates'), 'aria-label': `${r.lab} ${g} GSM, ${rateUnit[1]}`,
          oninput: e => { const gr = { ...(get(S.draft, `${path}.${r.k}.gsm_rates`) || {}) }; const v = numOrNull(e.target.value); if (v == null) delete gr[g]; else gr[g] = v; rigidPut(path, r.k, 'gsm_rates', gr); } }),
        el('em', {}, rateUnit[0])))) : num_('rate', rateUnit[0], rateUnit[1]);
      return el('div', { class: 'rrow', 'data-rk': [...path.split('.'), r.k].join('|') }, el('b', {}, r.lab), gsmCell, seg,
        el('div', {}, rateCell, sz), num_('hand_factor', '×', 'wrapping time factor, blank is 1'));
    }));
    paintRowEdits(host);
  }
  draw();
  return host;
}

// ---------------------------------------------------------------- papers you stock (TAB3 item 1): GSMs per paper, own ₹/kg
function papersStocked(path) {
  // 20 Dec (GSM_ALL_ON A1 / A3): a new factory starts with every GSM on for each BF it buys (and duplex 200-400); it unticks what it can't get
  blankFirst('papers', () => setp(S.draft, path, { kraft: Object.fromEntries(Object.keys(get(S.draft, 'materials.paper_bf') || {}).map(b => [b, [...KRAFT_QUICK]])),
    white_top: [], white_top_bf: {}, duplex: [...DUPLEX_QUICK], prices: {} }));
  const fresh = !everPublished();
  const ps = () => get(S.draft, path) || {};
  // 20 Dec (user, on screen only): a saved factory whose kraft rows are all empty sees every GSM ticked once and only unticks;
  // nothing is priced differently until it publishes. papers_answered keeps "None" on every row from filling again.
  if (!get(S.draft, 'materials.papers_answered') && !Object.values(ps().kraft || {}).some(l => (l || []).length)) {
    const bfsAll = [...new Set([...Object.keys(get(S.draft, 'materials.paper_bf') || {}), ...Object.keys(ps().kraft || {})])];
    if (bfsAll.length) {
      setp(S.draft, path, { ...(clone(ps()) || {}), kraft: Object.fromEntries(bfsAll.map(b => [b, [...KRAFT_QUICK]])) });
      setp(S.draft, 'materials.papers_answered', true); saveDraft();
    }
  }
  const bfs = [...new Set([...Object.keys(get(S.draft, 'materials.paper_bf') || {}), ...Object.keys(ps().kraft || {})])].sort((a, b) => a - b);
  const write = (paper, bf, gsms, prices) => {
    const cur = clone(ps()) || {};
    cur.prices ||= {};
    if (paper === 'kraft') {
      (cur.kraft ||= {})[bf] = gsms;
      (cur.prices.kraft ||= {})[bf] = prices;
    } else if (paper === 'white_top_bf') {                 // 17 Dec (TOP_PAPERS W1): white-top by its own BF; priced by BF under Quotation
      (cur.white_top_bf ||= {})[bf] = gsms;
    } else { cur[paper] = gsms; if (!paper.startsWith('duplex_')) cur.prices[paper] = prices; }      // a back's own GSM prices are not kept (M6: the old ones show in Quotation)
    setp(S.draft, path, cur);
    saveDraft(); livePreview();
    const w = document.getElementById('stockwarn'); if (w) w.replaceWith(stockWarnings());
  };
  const faces = new Set([...(get(S.draft, 'capability.outside_faces') || []), ...(get(S.draft, 'capability.inside_faces') || [])]);
  const dupKinds = [['duplex_grey', 'Duplex, grey back', 'materials.duplex_grey_per_kg'], ['duplex_white', 'Duplex, white back', 'materials.duplex_white_back_per_kg']].filter(([k]) => faces.has(k));
  // 20 Dec (GSM_ALL_ON A4): "All" and "None" on each row
  const allNone = (paper, bf) => { const q = paper.startsWith('duplex') ? DUPLEX_QUICK : KRAFT_QUICK;
    const cur = paper === 'kraft' ? (ps().kraft || {})[bf] || [] : paper === 'white_top_bf' ? (ps().white_top_bf || {})[bf] || [] : ps()[paper] || [];
    const keep = paper === 'kraft' ? ps().prices?.kraft?.[bf] || {} : paper === 'white_top_bf' ? {} : ps().prices?.[paper] || {};
    return el('span', { class: 'psall small' },
      el('button', { type: 'button', class: 'linkish small', disabled: q.every(g => cur.map(Number).includes(g)) || null,
        onclick: () => { write(paper, bf, [...new Set([...cur.map(Number), ...q])].sort((a, b) => a - b), keep); render(); } }, 'All'), ' · ',
      el('button', { type: 'button', class: 'linkish small', disabled: !cur.length || null, onclick: () => { write(paper, bf, [], {}); render(); } }, 'None')); };
  const row = (title, paper, bf, base) => el('div', { class: 'psrow' }, el('b', { class: 'pst' }, title, ' ', allNone(paper, bf)),
    gsmChips({ gsms: paper === 'kraft' ? (ps().kraft || {})[bf] || [] : paper === 'white_top_bf' ? (ps().white_top_bf || {})[bf] || [] : ps()[paper] || (paper.startsWith('duplex_') ? ps().duplex : null) || [],      // a back's own list, else the old one duplex list
      prices: paper === 'kraft' ? ps().prices?.kraft?.[bf] || {} : paper === 'white_top_bf' ? {} : ps().prices?.[paper] || {}, base,
      quick: paper.startsWith('duplex') ? DUPLEX_QUICK : KRAFT_QUICK, range: [60, 500], label: title, ownPrice: false, suggest: fresh, onChange: (g, p) => write(paper, bf, g, p) }));
  const pb = get(S.draft, 'materials.paper_bf') || {};
  const ownPrices = () => Object.entries(ps().prices || {}).some(([k, v]) => k === 'kraft'
    ? Object.values(v || {}).some(o => Object.keys(o || {}).length) : Object.keys(v || {}).length);   // a GSM priced on its own, from before
  // 16 Dec (FACTORY_FIRST_MATRIX F1): the BFs bought are added and removed here; Quotation → Paper prices prices each one
  const bfSave = (pbNew, kraftNew) => {
    setp(S.draft, 'materials.paper_bf', pbNew); setp(S.draft, 'materials.paper_bf_whole', true);
    const cur = clone(ps()) || {}; cur.kraft = kraftNew; if (cur.prices?.kraft) cur.prices.kraft = Object.fromEntries(Object.entries(cur.prices.kraft).filter(([b]) => b in kraftNew));
    setp(S.draft, path, cur); saveDraft(); livePreview(); render();
  };
  const removeBf = bf => { const pbNew = { ...(get(S.draft, 'materials.paper_bf') || {}) }, k = { ...(ps().kraft || {}) }; delete pbNew[bf]; delete k[bf]; bfSave(pbNew, k); };
  const addIn = el('input', { type: 'number', min: 10, max: 45, step: 1, placeholder: 'BF', 'aria-label': 'BF to add', style: { width: '5em' } });
  const addBf = () => {
    const b = Math.round(Number(addIn.value));
    if (!(b >= 10 && b <= 45)) { toast('BF between 10 and 45'); return; }
    if (bfs.includes(String(b))) { toast(`${b} BF is already listed`); return; }
    bfSave({ ...(get(S.draft, 'materials.paper_bf') || {}), [b]: null }, { ...(ps().kraft || {}), [b]: [...KRAFT_QUICK] });      // A2: every GSM on
    toast(`${b} BF added. Price it under Quotation → Paper prices.`);
  };
  addIn.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); addBf(); } });
  // 17 Dec (TOP_PAPERS W1): white-top by its own BF, like kraft (a GSM list saved before stays as "any BF" until emptied)
  const wtSet = next => { const cur = clone(ps()) || {}; cur.white_top_bf = next; setp(S.draft, path, cur); saveDraft(); livePreview(); render(); };
  const wtIn = el('input', { type: 'number', min: 10, max: 45, step: 1, placeholder: 'BF', 'aria-label': 'White-top BF to add', style: { width: '5em' } });
  const addWt = v => {
    const b = Math.round(Number(v ?? wtIn.value));
    if (!(b >= 10 && b <= 45)) { toast('BF between 10 and 45'); return; }
    if (String(b) in (ps().white_top_bf || {})) { toast(`White-top ${b} BF is already listed`); return; }
    wtSet({ ...(ps().white_top_bf || {}), [b]: [...KRAFT_QUICK] });      // A3: every GSM on
  };
  wtIn.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); addWt(); } });
  const wtRows = () => {
    if (!faces.has('white_top') && !Object.keys(ps().white_top_bf || {}).length) return [];
    const wb = ps().white_top_bf || {}, keys = Object.keys(wb).sort((a, b) => a - b);
    const quick = [16, 18, 20, 22].filter(b => !(String(b) in wb));
    return [
      ...keys.map(bf => { const r = row(`White-top ${bf} BF`, 'white_top_bf', bf, get(S.draft, `materials.white_top_by_bf.${bf}`) ?? get(S.draft, 'materials.white_top_per_kg'));
        r.classList.add('bfx');
        r.append(el('button', { type: 'button', class: 'iconbtn psx', title: 'Remove this BF', 'aria-label': `Remove white-top ${bf} BF`, onclick: () => { const n = { ...wb }; delete n[bf]; wtSet(n); } }, '✕'));
        return r; }),
      (ps().white_top || []).length ? row('White-top, any BF (from before)', 'white_top', null, get(S.draft, 'materials.white_top_per_kg')) : null,
      el('div', { class: 'chips bfbar psadd' }, wtIn, el('button', { type: 'button', class: 'chip', onclick: () => addWt() }, '+ Add white-top BF'),
        ...quick.map(b => el('button', { type: 'button', class: 'chip sug', onclick: () => addWt(b) }, `+ ${b} BF`))),
    ];
  };
  return el('div', { class: 'papers' }, stockWarnings(),      // 20 Dec (critic S4): "No GSMs ticked" shows here (it lived on the removed grades table)
    el('div', { class: 'psgroup muted small' }, 'Kraft, by BF. We use every GSM shown; untick any you can\'t get'),
    bfs.map(bf => { const r = row(`${bf} BF`, 'kraft', bf, pb[bf]);
      r.classList.add('bfx');                                // the ✕ sits at the end of the row (its own column)
      r.append(bfs.length > 1 ? el('button', { type: 'button', class: 'iconbtn psx', title: 'Remove this BF', 'aria-label': `Remove ${bf} BF`, onclick: () => removeBf(bf) }, '✕') : el('span'));
      return r; }),
    el('div', { class: 'chips bfbar psadd' }, addIn, el('button', { type: 'button', class: 'chip', onclick: addBf }, '+ Add BF')),
    // 20 Dec (user): the flute paper is capped, said where the GSMs are ticked
    el('p', { class: 'muted small' }, 'Flute paper: we use up to 180 GSM. Heavier GSMs go on the top and inner liners.'),
    // 20 Dec (GSM_ALL_ON A5): light kraft on and no extra for it: say where it is set (Quotation → Paper prices → Paper extras)
    Object.values(ps().kraft || {}).some(l => (l || []).some(g => Number(g) < 140))
      && !Object.values(get(S.draft, 'materials.paper_gsm_extra') || {}).some(v => Number(v) > 0)
      ? el('p', { class: 'muted small' }, 'Light kraft (under 140 GSM) costs more a kg at your mill? Add that under Quotation → Paper prices → Paper extras, or untick those GSMs.') : null,
    el('div', { class: 'psgroup muted small' }, 'Top papers'),
    ...wtRows(),
    ...dupKinds.map(([k, t, flatP]) => row(t, k, null, get(S.draft, flatP))),      // 16 Dec (DUPLEX_KINDS M1): a row for each duplex back offered
    dupKinds.length ? null : el('p', { class: 'muted small' }, 'Duplex: tick a grey or white back under Outside / Inside papers to stock it.'),
    ownPrices() ? el('p', { class: 'muted small' }, 'A GSM shown with a ₹ price carries its own price from before and still uses it.',
      infoBtn(`${path}.prices`, 'own price for a GSM')) : null);
}

// note shown until the factory taps the GSMs of the papers it stocks
function stockWarnings() {
  const ps = get(S.draft, 'materials.papers_stocked');
  const box = el('div', { id: 'stockwarn' });
  if (!ps || typeof ps !== 'object') {               // never ticked at all (critic round 2): the same note
    box.append(el('div', { class: 'gnote plain', role: 'note' }, 'No GSMs ticked. Until you tick some ("All" on a row), boards are priced on our typical papers.'));
    return box;
  }
  const stocked = [...Object.values(ps.kraft || {}), ...Object.values(ps.white_top_bf || {}), ps.white_top || [], ps.duplex || [], ps.duplex_grey || [], ps.duplex_white || []].some(l => (l || []).length);
  if (!stocked) box.append(el('div', { class: 'gnote plain', role: 'note' }, 'No GSMs ticked. Until you tick some ("All" on a row), boards are priced on our typical papers.'));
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
    setp(S.draft, 'capability.flutes', ['E', 'B', 'C', 'A', 'F', 'G'].filter(f => list.some(x => x.includes(f))));     // 16 Dec (FIXLIST 2.1): G too
    saveDraft(); livePreview(); render();
  };
  const group = (title, ply, list) => el('div', { class: 'cgroup' }, el('div', { class: 'cgt muted small' }, title, ply ? el('span', {}, ` · ${ply}-ply`) : null),
    el('div', { class: 'chips tick', role: 'group', 'aria-label': `${title} combinations` }, list.map(c => el('button', { type: 'button', class: 'chip' + (cur.has(c) ? ' on' : ''),
      'aria-pressed': String(cur.has(c)), 'data-k': c, onclick: () => set(c, !cur.has(c)) }, ply ? (c === 'E' || c === 'F' ? `${c} (micro)` : c) : `${c} · ${comboPly(c)}-ply`))));   // C14: E and F are micro-flute
  return el('div', { class: 'combos' }, group('Single wall', 3, ticks.single), group('Double wall', 5, ticks.double), group('Triple wall', 7, ticks.triple),
    legacy.length ? group('Also on your card', null, legacy) : null,
    !cur.size ? el('div', { class: 'help gmsg' }, 'Tick at least one, or your flute board can\'t be quoted.') : null);
}
// 13 Dec: our recommended thickness shows grey (placeholder) until the factory types its own; a blank cell prices at it
function calCell(path, k, v) {
  const d = dflt(`${path}.${k}`);
  return v == null || (d != null && Number(v) === Number(d)) ? { value: '', placeholder: d != null ? `${d}` : '' } : { value: v };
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
  margin: { val: 'margin_pct', unit: '%', head: 'Margin', base: 'commercial.margin_pct', info: 'commercial.margin_by_qty[]', qtyUnit: 'boxes',
    below: (q, b) => `Below ${q} boxes: your margin of ${b}%.`, first: 5000 },
  corr: { val: 'per_kg', unit: '₹/kg', head: 'Corrugation', info: 'making.corrugation_by_qty[]', fixedFirst: true, qtyUnit: 'boxes', kg: true, first: 5000 },
};
function marginSlabs(path) { return qtySlabs(path, SLAB_CFG.margin); }
// D1 (13 Dec 2026): one "rate by quantity" table. Each row shows its range ("1 – 4,999 boxes"); the factory types where each break
// starts. Rows must start above the one before: a bad start goes red and is not saved. The next break defaults to the next round step.
const SLAB_STEPS = [1000, 2000, 5000, 10000, 25000, 50000, 100000, 250000, 500000, 1000000];
const nextSlabStart = (last, floor) => SLAB_STEPS.find(x => x > last && x >= floor) || last * 2;
const slabRange = (from, to, unit) => to == null ? `${num(from)} and over` : `${num(from)} – ${num(to)} ${unit}`;
function qtySlabs(path, c) {
  const host = el('div', { class: 'slabs' + (c.anyOrder ? ' rq' : '') });
  // Q4 tiers: row 1 IS the rate field the table sits under (c.flat); only tiers from the second row up are stored (c.get / c.set)
  const stored = () => (c.get ? c.get() : get(S.draft, path)) || [];
  let pend = null;                                    // an added range with no rate yet: kept here, saved once it has one
  const rows = () => (c.flat ? [{ min_qty: 1, [c.val]: get(S.draft, c.flat) }, ...stored()] : stored().length || !c.seed ? stored() : [{ min_qty: 1, [c.val]: null }]).concat(pend ? [pend] : []);
  const putRows = list => { const out = (c.flat ? list.slice(1) : list).filter(x => x !== pend); if (c.set) c.set(out); else setp(S.draft, path, out); };
  const startOf = (r, i) => (c.fixedFirst && i === 0 ? 1 : Number(r.min_qty) || null);
  const below = () => { if (!c.below) return ''; const m = Math.min(...rows().map(r => Number(r.min_qty) || Infinity)); return m > 1 && m < Infinity ? c.below(num(m), num(get(S.draft, c.base))) : ''; };
  let note = null, msg = null, rangeEls = [], kgEls = [];
  const paint = () => {                                // range and kg labels follow typing without a redraw (keeps focus)
    const list = rows();
    rangeEls.forEach((e, i) => {
      const from = startOf(list[i], i) ?? 1, nxt = list[i + 1] ? startOf(list[i + 1], i + 1) : null;
      e.textContent = c.anyOrder && from === 1 ? (nxt ? `Up to ${num(nxt - 1)}` : 'Any order') : slabRange(from, nxt ? nxt - 1 : null, c.qtyUnit);
    });
    kgEls.forEach((e, i) => {
      const kg = S.sampleKg, from = startOf(list[i], i) ?? 1, nxt = list[i + 1] ? startOf(list[i + 1], i + 1) : null;
      const kgf = x => (x < 10 ? Math.round(x * 10) / 10 : Math.round(x));
      e.textContent = !kg || (from === 1 && !nxt) ? '' : from === 1 ? `≈ up to ${num(kgf((nxt - 1) * kg))} kg of board`
        : nxt ? `≈ ${num(kgf(from * kg))} – ${num(kgf((nxt - 1) * kg))} kg of board` : `≈ ${num(kgf(from * kg))} kg of board and over`;
    });
    if (note) note.textContent = below();
  };
  const save = redraw => { saveDraft(); livePreview(); if (redraw) draw(); else paint(); };
  const bad = (inp, text) => { inp.classList.add('bad'); msg.textContent = text; };
  const clear = inp => { inp.classList.remove('bad'); msg.textContent = ''; };
  function draw() {
    const list = rows();
    rangeEls = []; kgEls = [];
    note = list.length && c.below ? el('div', { class: 'help' }, below()) : null;
    msg = el('div', { class: 'help slerr', role: 'alert' });
    host.replaceChildren(...[
      list.length ? el('div', { class: 'slrow head muted small' }, el('span', { class: 'lrow' }, c.qtyHead || 'Quantity', infoBtn(`${c.info}.min_qty`, 'from quantity')),
        el('span', { class: 'lrow' }, c.head, infoBtn(`${c.info}.${c.val}`, `${c.head.toLowerCase()} at that quantity`)), el('span')) : null,
      ...list.map((r, i) => {
        const range = el('span', { class: 'slrange' }), kg = el('span', { class: 'slkg muted small' });
        rangeEls.push(range); kgEls.push(kg);
        const fromBox = c.fixedFirst && i === 0
          ? (c.anyOrder ? null : el('input', { type: 'number', value: 1, disabled: true, 'aria-label': 'Break 1, from boxes' }))
          : el('input', { type: 'number', min: 1, step: 1, value: r.min_qty ?? '', 'aria-label': `Break ${i + 1}, from ${c.qtyUnit}`, class: cellBad(`${path}.${i}`),
              oninput: e => {
                const v = numOrNull(e.target.value), prev = i > 0 ? startOf(list[i - 1], i - 1) : 0, next = list[i + 1] ? startOf(list[i + 1], i + 1) : Infinity;
                if (v == null || !Number.isInteger(v) || v < 1) return bad(e.target, 'Type the quantity where this break starts');
                if (v <= prev || v >= next) return bad(e.target, 'Each break must start above the one before and below the one after');
                clear(e.target); r.min_qty = v; save();
              },
              onblur: e => { if (e.target.classList.contains('bad')) { e.target.value = r.min_qty ?? ''; clear(e.target); } } });
        return el('div', { class: 'slrow' },
          el('div', { class: 'slqty' }, range, fromBox ? el('div', { class: 'unit' }, fromBox, el('em', {}, c.qtyUnit)) : null),
          el('div', { class: 'unit' }, el('input', { type: 'number', min: 0, step: 'any', value: r[c.val] ?? '', disabled: !!(c.anyOrder && c.flat && i === 0), title: c.anyOrder && c.flat && i === 0 ? 'This is the rate in the row above' : null, 'aria-label': `Break ${i + 1}, ${c.head.toLowerCase()} ${c.unit}`, class: cellBad(`${path}.${i}`),
            placeholder: i === 0 ? (c.ph0 || '') : String(list[i - 1]?.[c.val] ?? ''),
            oninput: e => {
              const v = numOrNull(e.target.value);
              if (c.flat && i === 0) setp(S.draft, c.flat, v);
              else {
                if (c.seed && !stored().length && r !== pend) putRows(list);
                r[c.val] = v;
                if (r === pend && v != null) { pend = null; putRows(list); }
              }
              if (i === 0) c.onFirst?.();
              save();
            } }), el('em', {}, c.unit)),
          c.fixedFirst && i === 0 ? el('span') :
            el('button', { type: 'button', class: 'iconbtn', title: c.anyOrder ? 'Remove this range' : 'Remove this break', 'aria-label': `Remove break ${i + 1}`,
              onclick: () => { list.splice(i, 1); if (r === pend) pend = null; else putRows(list); save(true); } }, '✕'),
          c.kg ? kg : null);
      }),
      msg, note,
      el('button', { type: 'button', class: 'btn line sm', onclick: () => {
        if (pend) return;                                  // finish the range being added first
        const last = list[list.length - 1], lastStart = last ? startOf(last, list.length - 1) || 1 : 1;
        if (c.anyOrder) { pend = { min_qty: nextSlabStart(lastStart, c.first || 1), [c.val]: null }; draw(); return; }      // Quotation's ranges: a range with no rate is not saved
        putRows([...list, { min_qty: nextSlabStart(lastStart, c.first || 1), [c.val]: c.base ? Number(last?.[c.val] ?? get(S.draft, c.base)) || 0 : Number(last?.[c.val]) || 0 }]); save(true);
      } }, c.anyOrder ? '+ Add a range' : '+ Add a break'),
      c.kg ? el('div', { class: 'help' }, 'Kilograms are for your live sample box.') : null].filter(Boolean));
    paint();
  }
  draw();
  slabHosts.add(host);                                 // the live sample's board weight refreshes the kg labels
  host.refreshKg = paint;
  return host;
}
const slabHosts = new Set();
function refreshSlabKg() { for (const h of slabHosts) { if (h.isConnected) h.refreshKg?.(); else slabHosts.delete(h); } }

// ---------------------------------------------------------------- other charges: name, basis, ₹ (margin applies)
// 16 Dec (SHEETS_MATRIX S3a, S4): sheet sizes a factory buys, a small spreadsheet table. Inch table: width, length (in) and the mm shown; mm table: the inches shown.
// Rows with both numbers > 0 are saved as [w, l]; an incomplete row stays on screen (kept in SHEET_ROWS so typing survives a redraw), amber, never saved.
const SHEET_ROWS = {};
function sheetSizesTable(path, label, unit, val, change) {
  const inch = unit === 'table:sheet_sizes_in', u = inch ? 'in' : 'mm';
  const saved = () => (Array.isArray(get(S.draft, path)) ? get(S.draft, path) : []).filter(p => Array.isArray(p) && p.length === 2);
  const key = JSON.stringify(saved());
  let rows = SHEET_ROWS[path] && SHEET_ROWS[path].key === key ? SHEET_ROWS[path].rows : saved().map(p => ({ w: p[0], l: p[1] }));
  SHEET_ROWS[path] = { key, rows };
  const ok = r => Number(r.w) > 0 && Number(r.l) > 0;
  const toMm = n => (inch ? n * 25.4 : n);
  const pressMax = path === 'capability.press_sheets_in' ? get(S.draft, 'capability.press_max_mm') : null;
  const sorted = r => [toMm(Number(r.w)), toMm(Number(r.l))].sort((a, b) => a - b);
  const conv = r => (!ok(r) ? '' : inch ? `${Math.round(r.w * 25.4).toLocaleString('en-IN')} × ${Math.round(r.l * 25.4).toLocaleString('en-IN')}`
    : `${+(r.w / 25.4).toFixed(2)} × ${+(r.l / 25.4).toFixed(2)} in`);      // UNITS_MATRIX U4: trailing zeros dropped
  const host = el('div', { class: 'sheetsz' });
  const persist = () => {
    const out = rows.filter(ok).map(r => [Number(r.w), Number(r.l)]);
    SHEET_ROWS[path].key = JSON.stringify(out);
    change(out.length ? out : null);
  };
  const noteFor = (r, i) => {
    if (!ok(r)) return '';
    const [a, b] = sorted(r);
    const q = x => Math.round(x * 100);
    if (rows.some((o, j) => j !== i && ok(o) && sorted(o).map(q).join() === [a, b].map(q).join())) return 'Already listed';
    if (Array.isArray(pressMax) && Number(pressMax[0]) > 0 && Number(pressMax[1]) > 0) {
      const [pa, pb] = [Number(pressMax[0]), Number(pressMax[1])].sort((x, y) => x - y);
      if (a > pa + 0.5 || b > pb + 0.5) return 'Larger than your press: not used';
    }
    return '';
  };
  const paint = () => host.querySelectorAll('.szrow').forEach((n, i) => {
    const r = rows[i]; if (!r) return;
    n.classList.toggle('partial', !ok(r));
    const c = n.querySelector('.szmm'); if (c) c.textContent = conv(r);
    const msg = noteFor(r, i), nt = n.querySelector('.sznote');
    if (nt) { nt.textContent = msg; nt.hidden = !msg; }
  });
  const cell = (r, k, aria) => el('input', { type: 'number', step: 'any', min: 0, value: r[k] ?? '', 'aria-label': aria, 'data-k': k,
    oninput: e => { r[k] = e.target.value === '' ? '' : Number(e.target.value); persist(); paint(); } });
  function draw() {
    host.replaceChildren(...[
      rows.length ? sheetHeadRow(TABLE_HEADS[unit]) : null,
      ...rows.map((r, i) => el('div', { class: 'szrow', 'data-rk': [...path.split('.'), String(i)].join('|') },
        cell(r, 'w', `${label}, size ${i + 1}, width in ${u}`), cell(r, 'l', `${label}, size ${i + 1}, length in ${u}`),
        el('span', { class: 'muted szmm' }, conv(r)),
        el('button', { type: 'button', class: 'btn ghost sm', 'aria-label': `Remove size ${i + 1}`, onclick: () => { rows.splice(i, 1); persist(); draw(); } }, 'Remove'),
        el('div', { class: 'help onote sznote', hidden: true }))),
      el('button', { type: 'button', class: 'btn line sm', onclick: () => {
        rows.push({ w: '', l: '' }); draw();
        const last = host.querySelectorAll('.szrow input[data-k=w]'); last[last.length - 1]?.focus();
      } }, '+ Add a size')].filter(Boolean));
    paint();
  }
  draw();
  return host;
}

// RIGID_BOARDS_MATRIX R1: the boards a rigid factory stocks, one row each. Rows with a kind and a thickness are saved (a blank GSM or ₹/kg stays on file; the price ignores it until filled).
// Exactly one default per kind + thickness; a half-typed row lives in SHEET_ROWS so a redraw keeps it.
function rigidBoardsTable(path, label) {
  const saved = () => (Array.isArray(get(S.draft, path)) ? get(S.draft, path) : []).filter(r => r && typeof r === 'object');
  const key = JSON.stringify(saved());
  let rows = SHEET_ROWS[path] && SHEET_ROWS[path].key === key ? SHEET_ROWS[path].rows
    : saved().map(r => ({ kind: r.kind || 'greyboard', mm: r.mm ?? '', gsm: r.gsm ?? '', per_kg: r.per_kg ?? '', name: r.name || '', default: !!r.default }));
  SHEET_ROWS[path] = { key, rows };
  const host = el('div', { class: 'sheetsz' });
  const hasMm = r => Number(r.mm) > 0;
  const filled = r => Number(r.gsm) > 0;                // the price is entered in Quotation (FACTORY_FIRST F7)
  const same = (a, b) => a.kind === b.kind && hasMm(a) && hasMm(b) && Number(a.mm) === Number(b.mm);
  const kinds = (S.cat.choices || {}).rigid_board_kind || { greyboard: 'Greyboard', kappa: 'Kappa' };
  const tidy = () => {            // one default for each kind + thickness: none ticked -> the first row; several -> the first ticked
    const seen = [];
    for (const r of rows) {
      if (!hasMm(r)) continue;
      const g = seen.find(x => same(x.r, r));
      if (!g) seen.push({ r, d: r.default ? r : null });
      else if (r.default && g.d) r.default = false;
      else if (r.default) g.d = r;
    }
    for (const g of seen) if (!g.d) g.r.default = true;
    for (const g of seen) rows.filter(r => same(r, g.r) && r !== g.d).forEach(r => { r.default = false; });
  };
  const persist = () => {
    tidy();
    const out = rows.filter(r => r.kind && hasMm(r)).map(r => ({ kind: r.kind, mm: Number(r.mm),
      gsm: Number(r.gsm) > 0 ? Number(r.gsm) : null, per_kg: Number(r.per_kg) > 0 ? Number(r.per_kg) : null, name: String(r.name || '').trim(), default: !!r.default }));
    SHEET_ROWS[path].key = JSON.stringify(out);
    setp(S.draft, path, out.length ? out : null); saveDraft(); livePreview();
  };
  const noteFor = (r, i) => {
    if (hasMm(r) && (Number(r.mm) < 0.5 || Number(r.mm) > 6)) return '0.5–6 mm';
    if (hasMm(r) && Number(r.gsm) > 0 && rows.some((o, j) => j !== i && same(o, r) && Number(o.gsm) === Number(r.gsm))) return 'Already listed';
    return '';
  };
  const paint = () => host.querySelectorAll('.szrow').forEach((n, i) => {
    const r = rows[i]; if (!r) return;
    n.classList.toggle('partial', !filled(r));
    const dr = n.querySelector('input[type=radio]'); if (dr) dr.checked = !!r.default;
    const msg = noteFor(r, i), nt = n.querySelector('.sznote');
    if (nt) { nt.textContent = msg; nt.hidden = !msg; }
  });
  const ncell = (r, k, aria, attrs = {}) => el('input', { type: 'number', step: 'any', min: 0, value: r[k] ?? '', 'aria-label': aria, 'data-k': k, ...attrs,
    oninput: e => { r[k] = e.target.value === '' ? '' : Number(e.target.value); persist(); paint(); } });
  function draw() {
    tidy();
    host.replaceChildren(...[
      rows.length ? sheetHeadRow(TABLE_HEADS['table:rigid_boards'], 'rbhead') : null,
      ...rows.map((r, i) => el('div', { class: 'szrow rbrow', 'data-rk': [...path.split('.'), String(i)].join('|') },
        el('select', { 'aria-label': `${label}, board ${i + 1}, kind`, 'data-k': 'kind', onchange: e => { r.kind = e.target.value; persist(); draw(); } },
          Object.entries(kinds).map(([v, l]) => el('option', { value: v, selected: r.kind === v }, l))),
        ncell(r, 'mm', `${label}, board ${i + 1}, thickness in mm`, { step: 0.1, onchange: () => draw() }),
        ncell(r, 'gsm', `${label}, board ${i + 1}, GSM`),
        el('input', { type: 'text', maxlength: 40, value: r.name || '', 'aria-label': `${label}, board ${i + 1}, name (optional)`, 'data-k': 'name',
          oninput: e => { r.name = e.target.value; persist(); } }),
        el('input', { type: 'radio', checked: !!r.default, 'aria-label': `Board ${i + 1} is the default for its kind and thickness`,
          onclick: () => { if (!hasMm(r)) { draw(); return; } rows.forEach(o => { if (same(o, r)) o.default = o === r; }); persist(); paint(); } }),
        el('button', { type: 'button', class: 'btn ghost sm', 'aria-label': `Remove board ${i + 1}`, onclick: () => { rows.splice(i, 1); persist(); draw(); } }, 'Remove'),
        el('div', { class: 'help onote sznote', hidden: true }))),
      el('button', { type: 'button', class: 'btn line sm', onclick: () => {
        rows.push({ kind: 'greyboard', mm: '', gsm: '', per_kg: '', name: '', default: false }); draw();
        const last = host.querySelectorAll('.szrow input[data-k=mm]'); last[last.length - 1]?.focus();
      } }, '+ Add a board'),
      rows.length ? el('p', { class: 'muted small' }, 'Price each board under Quotation → Board.') : null].filter(Boolean));
    paint();
  }
  draw();
  return host;
}

// 17 Dec (FACTORY_SCREEN_MATRIX F3): each print method ticked on this box type: colours at most and Pantone. A saved card's one value for the
// box type shows in each row (the engine falls back to it), so nothing moves until a row is changed. Digital: full colour, no question.
const RULE_METHODS = ['flexo', 'offset', 'screen'];
function printRulesTable(type) {
  const meths = (get(S.draft, `capability.print_methods_by_type.${type}`) || []).filter(m => RULE_METHODS.includes(m));
  const host = el('div', { class: 'sheetsz prules' });
  const oldCol = type === 'carton' ? get(S.draft, 'carton.max_colours') ?? get(S.draft, 'capability.max_colours')
    : type === 'rigid' ? get(S.draft, 'rigid.max_colours') ?? get(S.draft, 'capability.max_colours') : get(S.draft, 'capability.max_colours');
  const oldPan = get(S.draft, `capability.pantone_by_type.${type}`) ?? get(S.draft, 'capability.pantone');
  const label = { flexo: 'Flexo', offset: type === 'corrugated' ? 'Offset on board' : 'Offset', screen: 'Screen' };
  const digital = (get(S.draft, `capability.print_methods_by_type.${type}`) || []).includes('digital');
  if (!meths.length) {
    host.append(el('p', { class: 'muted small' }, digital ? 'Digital prints full colour: no colour limit or Pantone question.' : 'Tick a print method above to set its colours.'));
    return host;
  }
  host.append(sheetHeadRow(['Method', 'Colours at most', 'Pantone (exact colour)'], 'prhead'),
    ...meths.map(m => {
      const cp = `capability.max_colours_by_method.${type}.${m}`, pp = `capability.pantone_by_method.${type}.${m}`;
      const cv = get(S.draft, cp) ?? oldCol, pv = get(S.draft, pp) ?? oldPan;
      return el('div', { class: 'szrow prrow', 'data-path': cp },
        el('b', {}, label[m]),
        el('div', { class: 'unit' }, el('input', { type: 'number', min: 1, max: 12, step: 1, value: cv ?? '', placeholder: 'colours', 'aria-label': `${label[m]}: colours at most`,
          oninput: e => { const v = numOrNull(e.target.value); setp(S.draft, cp, v != null && v >= 1 ? Math.round(v) : null); saveDraft(); livePreview(); } }), el('em', {}, 'colours')),
        el('select', { class: 'prpan', 'aria-label': `${label[m]}: Pantone`, onchange: e => { setp(S.draft, pp, e.target.value === 'yes'); saveDraft(); livePreview(); } },
          el('option', { value: 'yes', selected: pv === true }, 'Yes'), el('option', { value: 'no', selected: pv !== true }, 'No')));
    }),
    ...(digital ? [el('p', { class: 'muted small prnote' }, 'Digital prints full colour: no colour limit or Pantone question.')] : []));      // 17 Dec: nothing when Digital isn't ticked
  return host;
}

// 16 Dec (FACTORY_FIRST_MATRIX F7): Quotation → Rigid → Board: one ₹/kg for each board listed in Factory → Rigid → What you stock
function rigidBoardPrices(path, label) {
  const kinds = (S.cat.choices || {}).rigid_board_kind || { greyboard: 'Greyboard', kappa: 'Kappa' };
  const rows = (Array.isArray(get(S.draft, path)) ? get(S.draft, path) : []).filter(r => r && typeof r === 'object' && Number(r.mm) > 0);
  const host = el('div', { class: 'sheetsz' });
  if (!rows.length) {
    host.append(el('p', { class: 'muted small' }, 'No boards listed yet. ',
      el('button', { type: 'button', class: 'linkbtn small', onclick: () => go('factory', 'rigid_stock') }, 'Add your boards in Factory → Rigid → What you stock')));
    return host;
  }
  const name = r => `${kinds[r.kind] || r.kind} ${num(r.mm)} mm${Number(r.gsm) > 0 ? ` · ${Number(r.gsm).toLocaleString('en-IN')} GSM` : ''}${r.name ? ' · ' + r.name : ''}${r.default ? ' (default)' : ''}`;
  host.append(sheetHeadRow(TABLE_HEADS['table:rigid_board_prices'], 'rbphead'),
    ...rows.map((r, i) => el('div', { class: 'szrow rbprow' + (Number(r.per_kg) > 0 ? '' : ' partial'), 'data-rk': [...path.split('.'), String(i)].join('|') },
      el('span', {}, name(r)),
      el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: r.per_kg ?? '', 'aria-label': `${name(r)}, rupees per kg`, 'data-k': 'per_kg',
        oninput: e => { const list = clone(get(S.draft, path)); const t = list.filter(x => x && typeof x === 'object' && Number(x.mm) > 0)[i];
          t.per_kg = Number(e.target.value) > 0 ? Number(e.target.value) : null; setp(S.draft, path, list); saveDraft(); livePreview();
          e.target.closest('.szrow').classList.toggle('partial', !(t.per_kg > 0)); } }), el('em', {}, '₹/kg')))),
    el('p', { class: 'muted small' }, 'Add or remove a board in Factory → Rigid → What you stock.'));
  return host;
}

// SHEETS_MATRIX C2: the reel widths a corrugated factory stocks, one row each (inches), the same look as the sheet sizes table
function reelsTable(path, label, change) {
  const saved = () => (Array.isArray(get(S.draft, path)) ? get(S.draft, path) : []).filter(x => Number(x) > 0);
  const key = JSON.stringify(saved());
  let rows = SHEET_ROWS[path] && SHEET_ROWS[path].key === key ? SHEET_ROWS[path].rows : saved().map(w => ({ w }));
  SHEET_ROWS[path] = { key, rows };
  const host = el('div', { class: 'sheetsz' });
  const ok = r => Number(r.w) > 0;
  const persist = () => { const out = rows.filter(ok).map(r => Number(r.w)); SHEET_ROWS[path].key = JSON.stringify(out); change(out.length ? out : null); };
  const dup = (r, i) => ok(r) && rows.some((o, j) => j !== i && ok(o) && Number(o.w) === Number(r.w));
  function draw() {
    host.replaceChildren(...[
      rows.length ? sheetHeadRow(TABLE_HEADS['table:reels_in'], 'reelhead') : null,
      ...rows.map((r, i) => {
        const mmc = el('span', { class: 'muted szmm' }, ok(r) ? `${Math.round(r.w * 25.4).toLocaleString('en-IN')} mm` : '');
        const note = el('div', { class: 'help onote sznote', hidden: !dup(r, i) }, 'Already listed');
        const row = el('div', { class: 'szrow reelrow' + (ok(r) ? '' : ' partial'), 'data-rk': [...path.split('.'), String(i)].join('|') },
          el('input', { type: 'number', step: 'any', min: 0, value: r.w ?? '', 'aria-label': `${label}, reel ${i + 1}, width in inches`, 'data-k': 'w',
            oninput: e => { r.w = e.target.value === '' ? '' : Number(e.target.value); persist();
              row.classList.toggle('partial', !ok(r)); mmc.textContent = ok(r) ? `${Math.round(r.w * 25.4).toLocaleString('en-IN')} mm` : ''; note.hidden = !dup(r, i); } }),
          mmc,
          el('button', { type: 'button', class: 'btn ghost sm', 'aria-label': `Remove reel ${i + 1}`, onclick: () => { rows.splice(i, 1); persist(); draw(); } }, 'Remove'),
          note);
        return row;
      }),
      el('button', { type: 'button', class: 'btn line sm', onclick: () => {
        rows.push({ w: '' }); draw(); const last = host.querySelectorAll('.reelrow input'); last[last.length - 1]?.focus(); } }, '+ Add a reel')].filter(Boolean));
  }
  draw();
  return host;
}

function otherCharges(path) {
  const rows = () => get(S.draft, path) || [];
  const host = el('div', { class: 'others' });
  const save = (redraw) => { saveDraft(); livePreview(); if (redraw) draw(); };
  function draw() {
    const list = rows();
    host.replaceChildren(...[             // replaceChildren would print a null as "null"
      list.length ? el('div', { class: 'orow head' }, ...[['Name', 'name', 'charge name'], ['Charged', 'basis', 'how it is charged'], ['Amount', 'inr', 'charge amount']]
        .map(([t, k, a]) => el('span', { class: 'lrow' }, t, infoBtn(`other_charges[].${k}`, a))), el('span')) : null,
      ...list.map((c, i) => el('div', { class: 'orow', 'data-rk': [...path.split('.'), String(i)].join('|') },
        el('input', { type: 'text', value: c.name ?? '', placeholder: 'e.g. Misc', 'aria-label': `Charge ${i + 1} name`,
          oninput: e => { c.name = e.target.value; save(); } }),
        el('select', { 'aria-label': `Charge ${i + 1} basis`, onchange: e => { c.basis = e.target.value; save(true); } },
          Object.entries(BASIS()).map(([k, t]) => el('option', { value: k, selected: c.basis === k }, t))),
        quoteTabs().length > 1 ? el('select', { 'aria-label': `Charge ${i + 1} applies to`, onchange: e => { c.applies = e.target.value === 'all' ? null : e.target.value; save(); } },
          [['all', 'Every box type'], ...quoteTabs().map(k => [k, { corrugated: 'Corrugated', carton: 'Mono carton', rigid: 'Rigid' }[k]])]
            .map(([k, tx]) => el('option', { value: k, selected: (c.applies || 'all') === k }, tx))) : null,      // 15 Dec (panel matrix M4): one list, "applies to"
        el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: c.inr ?? '', 'aria-label': `Charge ${i + 1}, rupees`, class: cellBad(`other_charges.${i}`),
          oninput: e => { c.inr = numOrNull(e.target.value); save(); } }), el('em', {}, c.basis === 'pct' ? '%' : '₹')),
        el('button', { type: 'button', class: 'btn ghost sm', 'aria-label': `Remove charge ${i + 1}`,
          onclick: () => { list.splice(i, 1); setp(S.draft, path, list); save(true); } }, 'Remove'),
        /freight|cartage|transport/i.test(c.name || '') ? el('div', { class: 'help onote' }, 'Inward freight on bought sheets has its own rate under Board and paper. Keep this row only if it is a different cost.') : null)),
      el('button', { type: 'button', class: 'btn line sm', onclick: () => {
        setp(S.draft, path, [...rows(), { name: '', basis: 'box', inr: 0 }]); save(true);
      } }, '+ Add a charge')].filter(Boolean));
    paintRowEdits(host);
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
const middleNote = () => { try { return localStorage.getItem(`snaplogo.maker.midnote.${S.id}`) === '1'; } catch { return false; } };

// C5: a grade's bursting strength (BS kg/cm²) per ply. Our estimate (GSM × BF / 1000 per liner, flute paper at half)
// shows as the placeholder; the factory's own figure names the grade. Soft warning above +25%; "Suggest papers".
const SUGGEST_GSMS = [100, 120, 140, 150, 180, 200, 230, 250, 300];
const DUPLEX_STRENGTH_BF = 12;
// 17 Dec (TOP_PAPERS G1 / G3): a grade's top ('o') or inner ('i') liner in each other paper offered. Blank = our pick from stock (grey):
// the lightest stocked GSM at or above the grade's, else the heaviest stocked; white-top BF: the nearest stocked (tie: the higher)
const LINER_FACES = ['white_top', 'duplex_grey', 'duplex_white'];
function linerPick(g, side, face) {
  const ps = get(S.draft, 'materials.papers_stocked') || {}, gsm = Number(side === 'o' ? g.top_gsm : g.inner_gsm), bf0 = Number(side === 'o' ? g.top_bf : g.inner_bf);
  const cell = {};      // JOB_LINER L6: a grade's old per-paper cells are not read
  if (face === 'kraft' || SHADE_FACES.includes(face) || !face) return { gsm, bf: bf0 };      // L3: kraft starts at the grade's own liner
  let bf = null;
  if (face === 'white_top') {
    const wtb = Object.keys(ps.white_top_bf || {}).map(Number).sort((a, b) => a - b);
    bf = typeof cell.bf === 'number' ? cell.bf : wtb.length ? wtb.reduce((b, x) => (Math.abs(x - bf0) < Math.abs(b - bf0) || (Math.abs(x - bf0) === Math.abs(b - bf0) && x > b) ? x : b)) : bf0;
  }
  const lst = ((face === 'white_top' ? (ps.white_top_bf || {})[String(bf)] : ps[face]) || []).map(Number).sort((a, b) => a - b);
  const up = lst.filter(x => x >= gsm);
  return { gsm: typeof cell.gsm === 'number' ? cell.gsm : lst.length ? (up.length ? up[0] : lst[lst.length - 1]) : gsm, bf };
}
      // pricing.DUPLEX_STRENGTH_BF (17 Dec, TOP_PAPERS D4)
function gradeLiners(g, val, ply) {
  const bfOf = (side, layer) => (gradeFace(g, side).startsWith('duplex') ? DUPLEX_STRENGTH_BF : Number(val(g, layer, 'liner', 'bf')));
  const top = [Number(val(g, 'top', 'liner', 'gsm')), bfOf('o', 'top')];
  const inner = [Number(val(g, 'inner', 'liner', 'gsm')), bfOf('i', 'inner')];
  const mid = [Number(g.middle_gsm ?? inner[0]), Number(g.middle_bf ?? inner[1])];
  const mid2 = [Number(g.middle2_gsm ?? mid[0]), Number(g.middle2_bf ?? mid[1])];
  const n = Math.floor((ply - 1) / 2);
  const mids = n === 1 ? [] : n === 2 ? [mid] : n === 3 ? [mid, mid2] : [mid, ...Array(n - 2).fill(mid2)];
  return [top, ...mids, inner];
}
function estBs(g, val, ply) {
  const liners = gradeLiners(g, val, ply).reduce((a, [gs, bf]) => a + gs * bf / 1000, 0);
  const fl = Math.floor((ply - 1) / 2) * Number(g.medium_gsm) * Number(g.medium_bf) / 1000 * 0.5;
  const v = Math.round((liners + fl) * 10) / 10;
  return Number.isFinite(v) && v > 0 ? v : null;
}
function suggestPapers(bs, ply) {
  const pb = get(S.draft, 'materials.paper_bf') || {}, ps = get(S.draft, 'materials.papers_stocked') || {};
  const bfs = Object.keys(pb).map(Number).filter(Number.isFinite).sort((a, b) => a - b);
  const rate = b => { const up = bfs.filter(x => x >= b); return Number(pb[up.length ? up[0] : bfs[bfs.length - 1]]) || 0; };
  const gsms = b => ((ps.kraft || {})[String(b)] || []).length ? ps.kraft[String(b)] : SUGGEST_GSMS;
  const nf = Math.floor((ply - 1) / 2), liners = nf + 1;
  const out = [];
  for (const lb of bfs) for (const lg of gsms(lb)) for (const mb of bfs) for (const mg of gsms(mb)) {
    if (mg > lg) continue;
    const est = Math.round((liners * lg * lb / 1000 + nf * mg * mb / 1000 * 0.5) * 10) / 10;
    if (est < bs) continue;
    out.push({ lg, lb, mg, mb, est, inr: (liners * lg * rate(lb) + nf * mg * 1.35 * rate(mb)) / 1000 });
  }
  out.sort((a, b) => a.inr - b.inr || a.est - b.est);
  return out.slice(0, 3);
}
// 13 Dec: a grade's BS sits in its own row as one cell per ply (our estimate in grey); "Suggest" opens a line under the
// grade only when tapped, and a BS far above what the papers give shows there too. Returns { tds, sub, link }.
function bsRow(path, key, g, val, plies) {
  const made = [3, 5, 7].filter(p => plies.includes(p));
  if (!made.length) return { tds: [], sub: null, link: null };
  const warn = el('div', { class: 'bswarn small' });
  const out = el('div', { class: 'bssuggest small' });
  const ask = el('input', { type: 'number', min: 1, max: 60, step: 'any', placeholder: 'BS', 'aria-label': 'BS to suggest papers for', class: 'bsask' });
  const tool = el('div', { class: 'bstool', hidden: true }, el('span', { class: 'muted' }, `Papers for BS`), ask,
    el('span', { class: 'muted' }, `kg/cm² at ${made[0]}-ply`),
    el('button', { type: 'button', class: 'btn line sm', onclick: () => {
      const bs = Number(ask.value), p = made[0];
      if (!(bs > 0)) { toast('Enter a BS in kg/cm²'); return; }
      const sug = suggestPapers(bs, p);
      out.replaceChildren(...(sug.length ? sug.map(x => el('div', {}, `${x.lg}/${x.mg}/${x.lg} GSM · BF ${x.lb}/${x.mb}/${x.lb} ≈ BS ${x.est} · ₹${x.inr.toFixed(2)}/m² paper `,
        el('button', { type: 'button', class: 'linkbtn', onclick: () => {
          const gg = get(S.draft, `${path}.${key}`) || {};
          Object.assign(gg, { top_gsm: x.lg, top_bf: x.lb, inner_gsm: x.lg, inner_bf: x.lb, medium_gsm: x.mg, medium_bf: x.mb, bs: { ...(gg.bs || {}), [p]: bs } });
          setp(S.draft, `${path}.${key}`, gg); saveDraft(); livePreview(); render();
        } }, 'Use'))) : [el('div', {}, `No mix of your listed BFs reaches BS ${bs} at ${p}-ply.`)]));
      sync();
    } }, 'Suggest'), out);
  const sub = el('div', { class: 'gbs' }, tool, warn);
  const sync = () => { sub.closest('tr, .gsubrow')?.toggleAttribute('hidden', tool.hidden && !warn.textContent); };
  const check = () => {
    const gg = get(S.draft, `${path}.${key}`) || {};
    const bad = made.filter(p => { const v = Number((gg.bs || {})[p]), e = estBs(gg, val, p); return v > 0 && e && v > e * 1.25; });
    warn.textContent = bad.length ? bad.map(p => `${p}-ply BS ${gg.bs[p]} is more than 25% above what these papers give (about ${estBs(gg, val, p)})`).join('; ') : '';
    sync();
  };
  const tds = made.map(p => el('td', { class: 'gc gbsc' }, el('input', { type: 'number', step: 'any', min: 1, max: 60, value: (g.bs || {})[p] ?? '',
    placeholder: estBs(g, val, p) != null ? `${estBs(g, val, p)}` : '', title: 'Grey = our estimate from these papers', class: cellBad(`${path}.${key}.bs.${p}`),
    'aria-label': `Bursting strength at ${p}-ply, kg per cm²`,
    oninput: e => { const gg = get(S.draft, `${path}.${key}`) || {}; const bs = { ...(gg.bs || {}) }; const v = numOrNull(e.target.value);
      if (v == null) delete bs[p]; else bs[p] = v; gg.bs = Object.keys(bs).length ? bs : null; setp(S.draft, `${path}.${key}`, gg);
      saveDraft(); livePreview(); check(); } })));
  const link = el('button', { type: 'button', class: 'linkbtn small', title: 'Suggest papers for a BS', onclick: () => { tool.hidden = !tool.hidden; sync(); if (!tool.hidden) ask.focus(); } }, 'Suggest');
  setTimeout(check, 0);
  return { tds, sub, link, made };
}

// C4: Paper by BF as chips the factory adds and removes. The list is saved whole (materials.paper_bf_whole), so a BF
// removed stays removed; a grade still using it prices at the next BF up and says so.
function paperBfEditor(path, val) {
  const tab = { ...(val || {}) };
  const save = t => { setp(S.draft, path, t); setp(S.draft, 'materials.paper_bf_whole', true); saveDraft(); livePreview(); };
  const used = new Set();
  Object.keys(get(S.draft, 'materials.papers_stocked.kraft') || {}).forEach(bf => used.add(String(bf)));      // 19 Dec (BOARD_FROM_STOCK): boards are built from the stocked BFs
  // 22 Dec (No. 9): only the BFs the factory stocks (Factory → Papers you stock) get a price row, plus any BF an offered board grade is built from
  const gradeBf = new Set();
  for (const g of Object.values(get(S.draft, 'materials.grades') || {})) if (g && g.offered !== false)
    for (const lay of [g, g.ply5, g.ply7, g.ply9]) if (lay)      // the 3-ply layup, then the 5-, 7- and 9-ply ones
      for (const l of ['top', 'medium', 'inner', 'middle', 'middle2']) if (typeof lay[`${l}_bf`] === 'number') gradeBf.add(String(lay[`${l}_bf`]));
  const bfs = Object.keys(tab).filter(bf => !used.size || used.has(bf) || gradeBf.has(bf)).sort((x, y) => x - y);
  const rows = bfs.map(bf => {
    const warn = el('span', { class: 'bfwarn small' });
    const inp = el('input', { type: 'number', step: 'any', min: 0, value: tab[bf] ?? '', placeholder: '–', 'aria-label': `${bf} BF kraft, rupees per kg of paper`, class: cellBad(`${path}.${bf}`),
      oninput: e => { const t = { ...(get(S.draft, path) || {}) }; t[bf] = numOrNull(e.target.value); save(t); mark(e.target.closest('.bfrow'), t[bf]); } });
    // 20 Dec (user): a BF left without a price is not used (only the priced BFs build boards); said in grey, never an error
    const mark = (row, v) => { row.classList.toggle('unpriced', v == null); };      // 20 Dec (critic): said once above the list, never per row
    const row = el('div', { class: 'bfrow' + (tab[bf] == null ? ' unpriced' : ''), 'data-rk': [...path.split('.'), bf].join('|') },
      el('span', { class: 'bfname' }, `${bf} BF`),
      el('div', { class: 'unit' }, inp, el('em', {}, '₹/kg paper')),
      el('span'),                                           // 16 Dec (FACTORY_FIRST F1): BFs are added and removed in Factory
      warn);
    return row;
  });
  const addBtn = el('button', { type: 'button', class: 'linkbtn small', onclick: () => go('factory', 'corr_stock') }, 'Add or remove a BF in Factory → What you stock');      // F1
  const missing = [...used].filter(b => !(b in tab)).sort((x, y) => x - y);
  const next = b => { const up = bfs.filter(x => Number(x) >= Number(b)); return up.length ? up[0] : bfs[bfs.length - 1]; };
  const upd = fmtDateLong(get(S.draft, 'materials.rates_updated'));
  const bulk = d => { const t = { ...(get(S.draft, path) || {}) }; for (const k of bfs) if (t[k] != null) t[k] = Math.max(0, Math.round((Number(t[k]) + d) * 100) / 100); save(t); render(); };
  const bulkBar = gridView() && bfs.length ? el('span', { class: 'bulk', role: 'group', 'aria-label': 'Change every BF price' },
    el('span', { class: 'muted small' }, 'All BF'), [[-1, '−₹1'], [1, '+₹1']].map(([d, t]) => el('button', { type: 'button', class: 'chip', onclick: () => bulk(d) }, t))) : null;
  const bfHead = gridView() ? sheetHeadRow(['Grade', 'Price', 'Unit', ''], 'bfhead') : null;
  const anyBlank = bfs.some(bf => tab[bf] == null);
  return el('div', {}, anyBlank ? el('p', { class: 'muted small' }, 'A BF left blank is not used until you price it.') : null,   // 20 Dec: said once
    el('div', { class: 'bfrows' }, bfHead, rows),
    el('div', { class: 'chips bfbar', style: { marginTop: '6px' } }, addBtn, bulkBar, upd && S.view !== 'monthly' ? el('span', { class: 'muted small bfupd' }, `Prices updated ${upd}`) : null),
    missing.length ? el('p', { class: 'muted small warn' }, missing.map(b => `${b} BF you stock is priced at your ${next(b)} BF rate`).join('; ') + '. Add its row here to give it its own price.') : null);
}

// 14 Dec: the papers on a grade's top and inner liner. What a brand can pick (Outside / Inside paper) is worked out from these:
// capability.outside_faces / inside_faces are kept in step by syncGradeFaces(); a paper listed there that no grade uses is an "extra".
const FACE_ORDER = { o: ['kraft', 'golden', 'black', 'coloured', 'white_top', 'duplex_grey', 'duplex_white'], i: ['kraft', 'white_top', 'duplex_grey', 'duplex_white'] };
const FACE_LIST = { o: 'capability.outside_faces', i: 'capability.inside_faces' };
const gradeFace = (g, side) => {
  let p = (g || {})[side === 'o' ? 'top_paper' : 'inner_paper'] || 'kraft';
  if (p === 'duplex') p = get(S.draft, 'materials.duplex_back') === 'white' ? 'duplex_white' : 'duplex_grey';     // an old card's one duplex back
  return p;
};
function usedFaces() {
  const out = { o: new Set(['kraft']), i: new Set(['kraft']) };
  for (const g of Object.values(get(S.draft, 'materials.grades') || {})) if (g && g.offered !== false) for (const k of ['o', 'i']) out[k].add(gradeFace(g, k));
  return out;
}
const faceExtras = () => { const u = usedFaces(); return { o: (get(S.draft, FACE_LIST.o) || []).filter(f => !u.o.has(f)), i: (get(S.draft, FACE_LIST.i) || []).filter(f => !u.i.has(f)) }; };
function syncGradeFaces(before) {
  return;                // 16 Dec (FACTORY_FIRST_MATRIX F2): the papers offered are chosen in Factory → What you stock; a grade never changes them
  const after = usedFaces();
  for (const k of ['o', 'i']) {
    const cur = get(S.draft, FACE_LIST[k]);
    if (!Array.isArray(cur)) continue;
    setp(S.draft, FACE_LIST[k], FACE_ORDER[k].filter(f => after[k].has(f) || (cur.includes(f) && !before[k].has(f))));
  }
}
const faceName = f => (S.cat.choices.top_paper || {})[f] || (S.cat.choices.inner_paper || {})[f] || f;

function gradesEditor(path) {
  const grades = get(S.draft, path) || {};
  const keys = [...FIXED_GRADES.filter(k => grades[k]), ...Object.keys(grades).filter(k => !FIXED_GRADES.includes(k))];
  const val = (g, layer, legacy, what) => g[`${layer}_${what}`] ?? (legacy ? g[`${legacy}_${what}`] : null) ?? '';
  const plies = plyMade();
  const mids = GRADE_MIDDLE.filter(([l]) => l === 'middle' ? plies.some(p => p >= 5) : plies.some(p => p >= 7));
  const edit = (key, prop, v) => {
    const before = usedFaces();
    const g = get(S.draft, `${path}.${key}`) || {};
    for (const [layer, , legacy] of GRADE_LAYERS) for (const what of ['gsm', 'bf'])    // old cards: liner = top and inner
      if (legacy && g[`${layer}_${what}`] == null && g[`${legacy}_${what}`] != null) g[`${layer}_${what}`] = g[`${legacy}_${what}`];
    if (prop.startsWith('middle')) for (const [layer] of GRADE_MIDDLE) for (const what of ['gsm', 'bf'])   // shown values, written out
      if (g[`${layer}_${what}`] == null && midVal(g, layer, what) !== '') g[`${layer}_${what}`] = Number(midVal(g, layer, what));
    g[prop] = v;
    setp(S.draft, `${path}.${key}`, g);
    if (prop === 'top_paper' || prop === 'inner_paper' || prop === 'offered') syncGradeFaces(before);
    saveDraft(); livePreview();
  };
  const newKey = () => { let n = 1; while (get(S.draft, path)[`custom_${n}`]) n++; return `custom_${n}`; };
  const addGrade = () => {
    const before = usedFaces(), base = grades.standard || {}, g = { top_paper: gradeFace(base, 'o'), inner_paper: gradeFace(base, 'i') };
    for (const [layer, , legacy] of GRADE_LAYERS) for (const what of ['gsm', 'bf']) g[`${layer}_${what}`] = Number(val(base, layer, legacy, what)) || null;
    for (const [layer] of GRADE_MIDDLE) for (const what of ['gsm', 'bf'])        // Standard's own middle liners, if set
      if (base[`${layer}_${what}`] != null) g[`${layer}_${what}`] = base[`${layer}_${what}`];
    setp(S.draft, `${path}.${newKey()}`, g);
    syncGradeFaces(before); saveDraft(); livePreview(); render();
  };
  const copyGrade = key => {                                  // a copy to change one thing (a white-top version of Medium)
    const before = usedFaces(), g = JSON.parse(JSON.stringify(get(S.draft, `${path}.${key}`) || {}));
    delete g.label;
    setp(S.draft, `${path}.${newKey()}`, g);
    syncGradeFaces(before); saveDraft(); livePreview(); render();
  };
  const remove = key => {
    const before = usedFaces(), g = get(S.draft, path);
    delete g[key];
    syncGradeFaces(before); saveDraft(); livePreview(); render();
  };
  // a grade is known by its papers when it has no name: "150/120/150 GSM · BF 18"
  const gradeTitle = g => {
    const v = (layer, legacy, what) => val(g, layer, legacy, what);
    const gsm = GRADE_LAYERS.map(([l, , lg]) => v(l, lg, 'gsm') || '–').join('/');
    const bfs = GRADE_LAYERS.map(([l, , lg]) => v(l, lg, 'bf') || '–');
    const bs = Object.entries(g.bs || {}).filter(([, x]) => x != null && x !== '').sort((a, b) => a[0] - b[0])[0];
    return `${bs ? `BS ${bs[1]} kg/cm² · ` : ''}${gsm} GSM · BF ${new Set(bfs).size === 1 ? bfs[0] : bfs.join('/')}`;
  };
  // a grade is known by its papers, not by a name: "150/120/150 GSM" over "BF 18 · BS 6.5" (each factory's grades differ)
  const gradeLines = g => {
    const v = (layer, legacy, what) => val(g, layer, legacy, what);
    const gsm = GRADE_LAYERS.map(([l, , lg]) => v(l, lg, 'gsm') || '–').join('/');
    const bfs = GRADE_LAYERS.map(([l, , lg]) => v(l, lg, 'bf') || '–');
    const bs = Object.entries(g.bs || {}).filter(([, x]) => x != null && x !== '').sort((a, b) => a[0] - b[0])[0];
    return [`${gsm} GSM`, `BF ${new Set(bfs).size === 1 ? bfs[0] : bfs.join('/')}${bs ? ` · BS ${bs[1]}` : ''}`];
  };
  const gname = (k, g) => gradeLines(g || {}).join(' ');
  // 14 Dec: a grade is a row again (add a grade = add a row). Top and inner liners carry a paper; the flute and middle liners are
  // kraft. Order is the board's own: top, flute, middle liners, inner. Same edit(), same paths as before.
  const midTitle = (l, t) => (l === 'middle' && !plies.includes(5) ? 'Middle liner (7-ply)' : t);
  const byLayer = Object.fromEntries([...GRADE_LAYERS.map(([layer, title, legacy]) => [layer, { layer, title, legacy, mid: false }]),
    ...mids.map(([layer, title]) => [layer, { layer, title: midTitle(layer, title), legacy: null, mid: true }])]);
  const layerCols = ['top', 'medium', ...mids.map(([l]) => l), 'inner'].map(l => byLayer[l]);
  const bsPlies = [3, 5, 7].filter(p => plies.includes(p));
  const nCols = 1 + layerCols.length * 2 + 2 + bsPlies.length + 2;
  const gradeBody = key => {
    const g = grades[key] || {};
    const fixed = FIXED_GRADES.includes(key);
    const name = el('div', { class: 'gname' }, el('b', { class: 'gn1' }, gradeLines(g)[0]), el('span', { class: 'gn2 muted small' }, gradeLines(g)[1]));
    const offered = el('input', { type: 'checkbox', checked: g.offered !== false, 'aria-label': `${gname(key, g)} offered`,
      onchange: e => { edit(key, 'offered', e.target.checked); e.target.closest('.grade').classList.toggle('off', !e.target.checked); } });
    const refresh = target => {
      const gg = get(S.draft, `${path}.${key}`) || {}, box = target.closest('.grade');
      const nm = box.querySelector('.gname'); if (nm) { const [a, b] = gradeLines(gg); nm.children[0].textContent = a; nm.children[1].textContent = b; }
      box.querySelectorAll('.gbsc input').forEach((i, n) => { const e = estBs(gg, val, bsPlies[n]); i.placeholder = e != null ? `${e}` : ''; });
      box.querySelectorAll('input[data-mid]').forEach(i => {         // a middle liner not set yet follows its fallback
        const [l, w] = i.dataset.mid.split(' ');
        if (i !== target && gg[`${l}_${w}`] == null) i.value = midVal(gg, l, w);
      });
    };
    const stocked = (layer, bf) => { const ps = get(S.draft, 'materials.papers_stocked') || {};
      const f = layer === 'top' ? gradeFace(g, 'o') : layer === 'inner' ? gradeFace(g, 'i') : 'kraft';
      const kind = f.startsWith('duplex') ? 'duplex' : f === 'white_top' ? 'white_top' : 'kraft';
      if (kind === 'white_top' && Object.keys(ps.white_top_bf || {}).length) return (ps.white_top_bf || {})[String(Number(bf))] || [];      // 17 Dec (W3)
      return (kind === 'kraft' ? (ps.kraft || {})[String(Number(bf))] : ps[kind]) || []; };
    const faceOf = layer => (layer === 'top' ? gradeFace(g, 'o') : layer === 'inner' ? gradeFace(g, 'i') : 'kraft');
    const paperSel = (layer, side) => {
      const prop = side === 'o' ? 'top_paper' : 'inner_paper', cur = gradeFace(g, side), choices = S.cat.choices[prop] || {};
      // 16 Dec (FACTORY_FIRST F2, decision 4): only the papers Factory offers on that face; one it doesn't stays listed, amber, and still prices
      const offered = new Set(['kraft', ...(get(S.draft, FACE_LIST[side]) || [])]), off = !offered.has(cur);
      return el('td', { class: 'gpaper' + (cur !== 'kraft' ? ' nk' : '') + (off ? ' amber' : ''), title: off ? `${faceName(cur)} is not among your ${side === 'o' ? 'outside' : 'inside'} papers in Factory → What you stock. This grade still prices with it.` : null },
        el('select', { 'aria-label': `${gname(key, g)} ${layer === 'top' ? 'top' : 'inner'} paper`,
        onchange: e => { edit(key, prop, e.target.value); render(); } },
        Object.entries(choices).filter(([k]) => offered.has(k) || k === cur).map(([k, t]) => el('option', { value: k, selected: cur === k }, off && k === cur ? `${t} (not in Factory)` : t))));
    };
    const cells = ({ layer, title, legacy, mid }) => {
      const value = what => (mid ? midVal(g, layer, what) : val(g, layer, legacy, what));
      const dl = el('datalist', { id: `dl-${key}-${layer}` }, stocked(layer, value('bf')).map(x => el('option', { value: x })));
      // 17 Dec (TOP_PAPERS D3, W3): a duplex layer has no BF ("–", not asked); a white-top layer's BF lists white-top's stocked BFs
      const face = faceOf(layer), noBf = face.startsWith('duplex');
      const wtl = face === 'white_top' ? el('datalist', { id: `dlb-${key}-${layer}` }, Object.keys(get(S.draft, 'materials.papers_stocked.white_top_bf') || {}).map(x => el('option', { value: x }))) : null;
      const nums = ['gsm', 'bf'].map(what => (what === 'bf' && noBf) ? el('td', { class: 'gc nobf', title: 'Duplex has no BF: priced by GSM, its strength is a fixed duplex value' }, '–') : el('td', { class: 'gc' }, el('input', { type: 'number', step: 'any', min: what === 'gsm' ? 60 : 10, max: what === 'gsm' ? 500 : 45,
        value: value(what), placeholder: what === 'gsm' ? 'GSM' : 'BF', ...(mid ? { 'data-mid': `${layer} ${what}` } : {}),
        ...(what === 'gsm' ? { list: dl.id } : wtl ? { list: wtl.id } : {}),
        class: cellBad(`${path}.${key}.${layer}_${what}`) || cellBad(`${path}.${key}`),
        'aria-label': `${gname(key, g)} ${title} ${what.toUpperCase()}`, oninput: e => {
          edit(key, `${layer}_${what}`, numOrNull(e.target.value)); refresh(e.target);
          if (what === 'bf') dl.replaceChildren(...stocked(layer, e.target.value).map(x => el('option', { value: x })));
          const w = document.getElementById('stockwarn'); if (w) w.replaceWith(stockWarnings());
        } }), what === 'gsm' ? dl : wtl));
      return [layer === 'top' ? paperSel(layer, 'o') : layer === 'inner' ? paperSel(layer, 'i') : null, ...nums].filter(Boolean);
    };
    const bs = bsRow(path, key, g, val, plies);
    return el('tbody', { class: 'grade' + (g.offered === false ? ' off' : ''), 'data-key': key, 'data-rk': [...path.split('.'), key].join('|') },
      el('tr', { class: 'grow' },
        el('td', { class: 'gnm' }, name),
        ...layerCols.flatMap(cells), ...bs.tds,
        el('td', { class: 'goff' }, offered),
        el('td', { class: 'gact' }, bs.link,
          el('button', { type: 'button', class: 'iconbtn', title: 'Copy this grade as a new row', 'aria-label': `Copy grade ${gname(key, g)}`, onclick: () => copyGrade(key) }, '⧉'),
          fixed ? null : el('button', { type: 'button', class: 'iconbtn', title: 'Remove this grade', 'aria-label': `Remove grade ${g.label || gradeTitle(g)}`, onclick: () => remove(key) }, '✕'))),
      bs.sub ? el('tr', { class: 'gsubrow', hidden: true }, el('td', { colspan: nCols }, bs.sub)) : null,
      );      // 17 Dec (JOB_LINER L1): no "liner in other papers" line under a grade; the liner is set per job in Quote a job
  };
  const midFor = plies.includes(5) && plies.some(p => p >= 7) ? '5- and 7-ply' : plies.includes(5) ? '5-ply' : '7-ply';
  const hasPaper = c => c.layer === 'top' || c.layer === 'inner';
  const gthead = el('thead', {},
    el('tr', {}, el('th', { rowspan: 2, class: 'gnm' }, 'Grade'),
      ...layerCols.map(c => el('th', { colspan: hasPaper(c) ? 3 : 2, class: 'gl' }, el('span', { class: 'glt' }, c.title, infoBtn(`${path}.standard.${c.layer}_gsm`, `${c.title} GSM and BF`)), c.mid ? el('span', { class: 'gmidfor' }, midFor) : null)),
      bsPlies.length ? el('th', { colspan: bsPlies.length, class: 'gl' }, 'BS kg/cm²', infoBtn(`${path}.standard.bs`, 'Bursting strength')) : null,
      el('th', { rowspan: 2 }, 'Offered', infoBtn(`${path}.standard.offered`, 'Offered')), el('th', { rowspan: 2, class: 'gact' })),
    el('tr', {}, ...layerCols.flatMap(c => [hasPaper(c) ? el('th', { class: 'gs gpl' }, 'Paper') : null, el('th', { class: 'gs' }, 'GSM'), el('th', { class: 'gs' }, 'BF')]), ...bsPlies.map(p => el('th', { class: 'gs' }, `${p}-ply`))));
  const colw = [160, ...layerCols.flatMap(c => [...(hasPaper(c) ? [150] : []), hasPaper(c) ? 56 : 68, hasPaper(c) ? 46 : 56]), ...bsPlies.map(() => 56), 64, 96];
  const rows = el('div', { class: 'gtablewrap' }, el('table', { class: 'gtable', style: `--gw:${colw.reduce((x, y) => x + y, 0)}px;width:${colw.reduce((x, y) => x + y, 0)}px` },
    el('colgroup', {}, colw.map(w => el('col', { style: { width: `${w}px` } }))), gthead, keys.map(gradeBody)));
  const paintGradeDots = () => keys.forEach(k => rows.querySelector(`tbody.grade[data-key="${k}"]`)?.classList.toggle('edited',
    JSON.stringify(get(S.draft, `${path}.${k}`) ?? null) !== JSON.stringify(get(S.server?.data, `${path}.${k}`) ?? null)));
  for (const ev of ['input', 'change']) rows.addEventListener(ev, () => setTimeout(paintGradeDots, 0));
  setTimeout(paintGradeDots, 0);
  // papers offered with no grade of their own (a card saved before grades carried papers): each is priced by swapping it onto the grade asked for
  const ex = faceExtras();
  const extras = [['o', 'outside'], ['i', 'inside']].flatMap(([k, w]) => ex[k].filter(f => f !== 'kraft').map(f => ({ k, w, f })));
  const extraNote = extras.length ? el('div', { class: 'gnote plain gextras', role: 'note' }, el('span', {}, 'Also offered without a grade of their own: '),
    ...extras.map(({ k, w, f }) => el('span', { class: 'gchip' }, `${faceName(f)} ${w}`,
      el('button', { type: 'button', class: 'iconbtn', 'aria-label': `Stop offering ${faceName(f)} ${w}`, title: 'Stop offering it',
        onclick: () => { setp(S.draft, FACE_LIST[k], (get(S.draft, FACE_LIST[k]) || []).filter(x => x !== f)); saveDraft(); livePreview(); render(); } }, '✕')))) : null;
  // one-time note on a card saved before middle liners existed: they price as the inner liner until changed
  const old = mids.length && !middleNote() && keys.some(k => (grades[k] || {}).middle_gsm == null);
  const std = grades.standard || {};
  const note = old ? el('div', { class: 'gnote', role: 'note' },
    el('span', {}, `5-ply now has its own middle liner. We're using your inner liner (${std.inner_gsm ?? std.liner_gsm ?? 150} GSM) until you change it. Most factories use a lighter paper: check each grade.`),
    el('button', { type: 'button', class: 'btn ghost sm', onclick: e => {
      try { localStorage.setItem(`snaplogo.maker.midnote.${S.id}`, '1'); } catch { /* shows again next time */ }
      e.target.closest('.gnote').remove();
    } }, 'Got it')) : null;
  return el('div', { class: 'grades' }, note, stockWarnings(), rows, extraNote,
    el('button', { type: 'button', class: 'btn line sm', onclick: addGrade }, '+ Add a grade'));
}

// ---------------------------------------------------------------- operations
const opName = k => (S.cat.operations.find(o => o.key === k) || {}).label || k;

// Factory & capability: the on/off switches of a section's operations (slotting and joints in the Corrugated tab,
// cutting and extras for every box type). Switches in a hidden tab keep their value.
// Die punching is always offered in the Corrugated machines (a mailer or any shaped box is punched on a flat die); when the factory
// makes corrugated it is not repeated under For every box type.
const ALWAYS_CORR = new Set(['die_cut']);
const RATE_ONLY_OPS = new Set(['hand_assembly']);
// 15 Dec: "Machines you run" is the same card on every tab (catalog.MACHINES): a tick, the machine's name, what it is and what it is
// used for, and its size limits inside the card once ticked. Corrugated shows the machines its designs need (or already ticked).
function machineOn(m) {
  const tk = m.tick, v = get(S.draft, tk.path);
  if ('member' in tk) return Array.isArray(v) && v.includes(tk.member);
  if ('make' in tk) return v === tk.make || v === 'both';
  return v === true;
}
function setMachine(m, on) {
  const tk = m.tick;
  if ('member' in tk) {
    const order = [...new Set(Object.values(S.cat.machines).flat().filter(x => x.tick.path === tk.path).map(x => x.tick.member))], cur = new Set(get(S.draft, tk.path) || []);
    on ? cur.add(tk.member) : cur.delete(tk.member);
    setp(S.draft, tk.path, order.filter(x => cur.has(x)));
  } else if ('make' in tk) {
    const v = get(S.draft, tk.path), hand = tk.make === 'hand' ? on : (v === 'hand' || v === 'both'), mach = tk.make === 'machine' ? on : (v === 'machine' || v === 'both');
    if (!hand && !mach) { toast('Keep hand wrapping or the machine line: one of them makes your rigid boxes.'); render(); return; }
    setp(S.draft, tk.path, hand && mach ? 'both' : hand ? 'hand' : 'machine');
  } else setp(S.draft, tk.path, on);
  saveDraft(); livePreview(); render();
}
const SHEET_LIMIT_OPS = ['cutter_creaser', 'slotter', 'creaser', 'printer_slotter'];      // the operations whose "Largest sheet" the catalogue lists under Quotation
function machineCards(type, secId) {
  const need = impliedOps(), ops = S.draft.operations || {}, carton = madeTypes().includes('carton');
  // 16 Dec (user: "only one machine is coming"): every machine is a tick the factory answers, not only the ones its designs need
  // 22 Dec (No. 25): a slotting machine's largest sheet is a capability: asked here on its card, not under Quotation
  const list = S.cat.machines[type].filter(m => type !== 'corrugated' || !(m.key === 'window_patch' && carton))
    .map(m => type === 'corrugated' && SHEET_LIMIT_OPS.includes(m.key) && !m.limits.length ? { ...m, limits: [`operations.${m.key}.max_sheet_mm`] } : m);
  const bk = get(S.draft, 'capability.carton_backings') || [];
  if (type === 'carton' && !bk.includes('card') && bk.includes('flute'))           // 16 Dec: card-carton machines don't apply to cartons on flute
    for (let i = list.length - 1; i >= 0; i--) if (String(list[i].tick.path).startsWith('carton.')) list.splice(i, 1);
  if (type === 'carton' && bk.includes('flute') && !madeTypes().includes('corrugated')) {      // 16 Dec (PUBLISH_BLOCKERS D1): the same tick, no new setting
    for (const key of ['die_cut', 'side_glue']) {                // punched and side-glued on the corrugated machines
      const dc = S.cat.machines.corrugated.find(m => m.key === key);
      if (dc) list.push({ ...dc, label: `${dc.label}, for cartons on flute` });
    }
  }
  const fieldOf = p => (S.cat.rate_sections.flatMap(s => s.fields).find(x => x[0] === p)) || [p, p, 'mm×mm', ''];
  const box = el('div', { class: 'ops optoggles wide' }, list.map(m => {
    const on = machineOn(m);
    const limits = on && m.limits.length ? el('div', { class: 'oplimit', onclick: e => { if (e.target.tagName !== 'INPUT') e.preventDefault(); } },     // inside the label: never toggles it
      m.limits.map(p => { const f = fieldOf(p); return fieldInput(p, f[1].replace(/^(Machine line|Folder-gluer|Flat die|Board cutter|V-groover|Guillotine|Digital cutter|Cutter-creaser \\(rotary\\)|Slotter|Creaser|Printer-slotter): /, ''), f[2], f[3]); })) : null;
    return el('label', { class: 'opcard optoggle' + (on ? ' on' : ''), 'data-machine': m.key, 'data-path': m.tick.path },
      el('input', { type: 'checkbox', checked: on, 'aria-label': `We run ${m.label}`, onchange: e => setMachine(m, e.target.checked) }),
      el('span', {}, el('span', { class: 'lrow' }, el('b', {}, m.label), infoBtn(m.tick.path, m.label)),
        el('span', { class: 'muted small' }, ' ', m.what, ' Used for: ', m.used_for, '.'), limits));
  }));
  if (type === 'corrugated' && carton) box.append(el('p', { class: 'tnote' }, 'Window patcher: under Mono carton → Machines you run.'));
  return box;
}

// an operation's rate inputs: a cutting run's per-kg rate is part of its run field (per sheets or per kg)
const opFields = o => o.fields.filter(([k]) => !(CUT_OPS.includes(o.key) && k === 'per_kg'));
// Q4: the optional "Minimum" slot on a step: set-up and run together are at least this much a job
const MIN_ON_CARD = { slot_crease: 'slot_crease', die_cut: 'die_cut', rotary_die: 'rotary_die', digital_cut: 'digital_cut' };
function stepMin(op) {
  const k = MIN_ON_CARD[op];
  return k ? fieldInput(`step_minimums.${k}`, 'Minimum for a job', '₹/job', 'Blank: no minimum') : null;
}
// D4: slotting is priced as one combined rate (a creaser-slotter) or machine by machine; only the chosen side's cards show,
// and switching keeps both sides' values. The engine already prices whichever machines are ticked (pricing.slot_lines).
const slotMode = () => (SLOT_MACH.some(k => (S.draft.operations || {})[k]?.offered) ? 'machines' : 'combined');
function slotSwitch() {
  const mode = slotMode();
  if (mode === 'combined') return null;          // T1: one combined rate only; machine by machine stays for a card already set up that way
  const pick = m => {
    if (m === mode) return;
    const ops = S.draft.operations ||= {};
    const set = (k, v) => { (ops[k] ||= {}).offered = v; };
    if (m === 'machines') { set('slot_crease', false); set('slotter', true); set('creaser', true); }
    else { SLOT_MACH.forEach(k => set(k, false)); set('slot_crease', true); }
    saveDraft(); livePreview(); render();
  };
  return el('div', { class: 'wide slotswitch' }, el('div', { class: 'lrow' }, el('label', {}, 'Slotting and creasing (machine by machine)'), infoBtn('operations.slot_crease.offered', 'how you slot')),
    el('button', { type: 'button', class: 'linkbtn small', onclick: () => go('factory', 'machines_corrugated') }, 'Change your slotting machines in Factory → Machines you run'),      // 16 Dec (FACTORY_FIRST F10): machines are switched in Factory
    mode === 'machines' ? fieldInput('step_minimums.slot_crease', 'Minimum for the whole slotting line', '₹/job', 'Blank: no minimum') : null);
}
function opsRates(keys) {
  // only the operations the factory's ticked designs imply (catalog.op_card_shown), each open with its "I run this"
  // switch; its rates show while it is on. Operations no design needs are not asked (their values are kept).
  const ops = S.draft.operations || {}, need = impliedOps();
  const toggle = (o, v) => { setp(S.draft, `operations.${o.key}.offered`, v); saveDraft(); livePreview(); render(); };
  let list = S.cat.operations.filter(o => (!keys || keys.includes(o.key)) && need.has(o.key));
  if (!list.length) return null;
  const asRows = gridView();
  if (asRows) {                                         // V5: the "I run this" ticks live in Factory & capability; here only the machines you run, with their rates
    list = list.filter(o => ops[o.key]?.offered);
    if (!list.length) return el('p', { class: 'muted small' }, 'Tick the machines you run under ',
      el('button', { type: 'button', class: 'linkish small', onclick: () => go('factory', S.tab === 'carton' ? 'machines_carton' : 'machines_corrugated') }, 'Factory & capability'), '.');
  }
  const constConv = asRows && get(S.draft, 'making.conversion_mode') === 'constant' && (S.tab === 'corrugated' || (keys || []).includes('slot_crease'));
  const constNote = constConv ? el('p', { class: 'muted small' }, 'Your one conversion rate covers these set-up and run rates on corrugated boxes; die and plate costs still apply.') : null;
  return el('div', { class: 'ops wide' }, constNote, ...list.map(o => {
    const on = !!ops[o.key]?.offered;
    const fields = on || asRows ? opFields(o) : [];       // Quotation: the rates stay in view, greyed, while "I run this" is off
    return el('div', { class: 'opcard' + (on ? ' on' : ' offop') },
      el('div', { class: 'ophead' }, el('b', {}, o.label),
        on && o.placeholder ? el('span', { class: 'badge warn', title: 'No public Indian rate was found. The default is our estimate.' }, 'Estimate, please confirm') : null,
        asRows ? null : el('label', { class: 'toggle small opswitch', title: on ? 'Untick if you stop running this' : 'Tick if you run this' },
          el('input', { type: 'checkbox', checked: on, onchange: e => toggle(o, e.target.checked) }), 'I run this'),
        asRows ? null : infoBtn(`operations.${o.key}.offered`, `I run ${o.label.toLowerCase()}`)),
      !on && !asRows ? el('div', { class: 'muted small' }, `Your designs use it. Tick "I run this" to give its rate; until then quotes needing it don't reach you.`)
        : fields.length ? (() => {
          const kids = [...fields.map(([k, lab, unit]) => fieldInput(`operations.${o.key}.${k}`, lab, unit, '')), stepMin(o.key)].filter(Boolean);
          const g = asRows ? rowsGrid(kids, 'opgrid') : el('div', { class: 'formgrid' }, kids);
          if (!on) g.querySelectorAll('input, select, button').forEach(i => { i.disabled = true; });
          return g;
        })()
          : on && !asRows ? el('div', { class: 'muted small' }, 'Its rate is under Essentials.') : null);
  }));
}

// ---------------------------------------------------------------- Q5: the price curve (D5)
// The sample box's price at 500 / 1,000 / 2,000 / 5,000 / 10,000, as bars. Not how you quote? Check it against two of your prices.
const CURVE_QTYS = [500, 1000, 2000, 5000, 10000];
const curveHosts = new Set();
function curveBlock(tab) {
  const host = el('div', { class: 'curve' });
  let seq = 0;
  host.refresh = async () => {
    const mine = ++seq, sample = sampleOf(tab);
    if (!sample) { host.replaceChildren(el('p', { class: 'muted small' }, 'Switch this box type on to see its price curve.')); return; }
    let q;
    try { q = await api.price({ rate_card: S.draft, spec: sample.spec, breaks: CURVE_QTYS }); }
    catch (e) { if (mine === seq) host.replaceChildren(el('div', { class: 'error-box' }, e.message)); return; }
    if (mine !== seq) return;                                   // a newer draw is on its way
    if (!q.can_make) { host.replaceChildren(el('p', { class: 'muted small' }, `You can't make the sample box (${sample.label}) with your current capabilities.`)); return; }
    const top = Math.max(...q.breaks.map(b => b.per_box));
    host.replaceChildren(
      el('div', { class: 'muted small' }, `${sample.label}: ${sample.detail}`),
      el('div', { class: 'curverows', role: 'table', 'aria-label': 'Price a box by quantity' }, q.breaks.map(b => el('div', { class: 'crow', role: 'row' },
        el('span', { class: 'cq' }, `${num(b.qty)} boxes`), el('div', { class: 'cbar', 'aria-hidden': 'true' }, el('i', { style: { width: `${Math.max(4, b.per_box / top * 100)}%` } })),
        el('b', { class: 'cp' }, inr(b.per_box, 2))))),
      el('div', { class: 'help' }, 'Is this how your price really falls? If not, type two of your own prices and we will say what to change.'),
      el('button', { type: 'button', class: 'btn line sm', onclick: () => { checkPrices(tab, false); } }, 'Check against two of your prices →'));
  };
  curveHosts.add(host);
  host.refresh();
  return host;
}
function refreshCurves() { for (const h of curveHosts) { if (h.isConnected) h.refresh(); else curveHosts.delete(h); } }

// ---------------------------------------------------------------- Q5: two-point check (D6), in Quote a job
// Your real price at two quantities against ours, and ONE suggestion. Nothing is applied until a button is pressed.
function twoPointBlock() {
  const t = S.tests[S.testType];
  const two = Q.two ||= { pts: [{ qty: 1000, price: '' }, { qty: 5000, price: '' }], res: null, err: '' };
  const host = el('div', { class: 'qjtwo' });
  const run = async () => {
    const pts = two.pts.map(p => [Number(p.qty), Number(p.price)]);
    if (pts.some(([q, p]) => !(q >= 1) || !(p > 0))) { two.err = 'Type a quantity and your price at both.'; two.res = null; return draw(); }
    if (pts[0][0] === pts[1][0]) { two.err = 'Use two different quantities.'; two.res = null; return draw(); }
    two.err = '';
    try { two.res = await api.twoPoint(S.id, { fields: testFields(), data: S.draft, points: pts }); }
    catch (e) { two.err = e.message; two.res = null; }
    draw();
  };
  const addMarginBreak = r => {
    const rows = [...(get(S.draft, 'commercial.margin_by_qty') || [])].filter(x => Number(x.min_qty) !== r.at);
    rows.push({ min_qty: r.at, margin_pct: r.margin_pct });
    rows.sort((a, b) => a.min_qty - b.min_qty);
    setp(S.draft, 'commercial.margin_by_qty', rows); saveDraft(); livePreview();
    toast(`Margin ${r.margin_pct}% from ${num(r.at)} boxes added to your draft. Publish to use it.`);
    two.res = null; Q.cmpOpen = true; draw();
  };
  const useFactor = r => {
    if (!window.confirm(`This changes the ${TAB_LABEL[S.testType].toLowerCase()} prices brands see from you. Apply calibration ×${r.factor.toFixed(3)}?`)) return;
    const a = r.points[0];
    Q.adjust = 0; Q.applied = { prev: testFactor(), factor: r.factor };
    setFactor(r.factor, { qty: a.qty, actual_per_box: a.yours, model_per_box: a.ours });
  };
  function draw() {
    const r = two.res;
    const row = i => el('div', { class: 'qjtwo-row' },
      el('div', { class: 'unit' }, el('input', { type: 'number', min: 1, step: 1, value: two.pts[i].qty, 'aria-label': `Quantity ${i + 1}`, oninput: e => { two.pts[i].qty = e.target.value; } }), el('em', {}, 'boxes')),
      el('div', { class: 'unit' }, el('input', { type: 'number', min: 0, step: 'any', value: two.pts[i].price, 'aria-label': `Your price a box at quantity ${i + 1}`,
        placeholder: 'your price', oninput: e => { two.pts[i].price = e.target.value; } }), el('em', {}, '₹/box')));
    const out = [];
    if (two.err) out.push(el('div', { class: 'qjtwo-err small', role: 'alert' }, two.err));
    if (r && !r.ok) out.push(el('div', { class: 'qjtwo-err small', role: 'alert' }, (r.cannot || []).join(', ') || 'Cannot price this box'));
    if (r && r.ok) {
      out.push(el('table', { class: 'qjtwo-res' }, el('tr', {}, ['Boxes', 'Ours', 'Yours', 'Gap'].map(h => el('th', {}, h))),
        ...r.points.map(p => el('tr', {}, el('td', {}, num(p.qty)), el('td', {}, inr(p.ours, 2)), el('td', {}, inr(p.yours, 2)), el('td', {}, signed(p.gap_pct))))));
      out.push(el('p', { class: 'small qjtwo-msg' }, r.message));
      if (r.kind === 'calibration') out.push(el('button', { type: 'button', class: 'btn line sm', onclick: () => useFactor(r) }, `Apply as calibration ×${r.factor.toFixed(3)}`));
      if (r.kind === 'margin_break') out.push(el('button', { type: 'button', class: 'btn line sm', onclick: () => addMarginBreak(r) }, `Add a margin break: ${r.margin_pct}% from ${num(r.at)} boxes`));
      if (r.kind === 'step') out.push(el('button', { type: 'button', class: 'btn line sm', onclick: () => { S.tab = S.testType; go('quote'); } }, 'Open Quotation'));
    }
    // 15 Dec (mono v3): a carton's price moves 16% with the sheet alone, so a fair check names the sheet, the ups and the board price
    const tc = S.tests[S.testType];
    const fair = S.testType === 'carton' && tc.backing === 'card' ? (() => {
      const b = get(S.draft, `carton.boards.${tc.carton_board}`) || {}, gsmRate = (b.gsm_prices || {})[String(tc.carton_gsm)], kg = typeof gsmRate === 'number' ? gsmRate : b.per_kg;
      return el('div', { class: 'qjtwo-fair' },
        el('p', { class: 'muted small' }, `For a fair check, use the sheet and ups you used on that job (under the dieline above${tc.sheet_override ? `: ${tc.sheet_override.ups ? tc.sheet_override.ups + ' up on ' : ''}${tc.sheet_override.sheet_mm.map(Math.round).join(' × ')} mm` : ': ours'}).`),
        el('p', { class: 'muted small' }, `Board: ${b.label || tc.carton_board} ${tc.carton_gsm} GSM at ${typeof kg === 'number' ? '₹' + num(kg) + '/kg' : 'no price yet'}, from Quotation. `,
          el('button', { type: 'button', class: 'linkish small', onclick: () => { S.tab = 'carton'; go('quote'); } }, 'Change in Quotation')));
    })() : null;
    host.replaceChildren(el('div', { class: 'lrow' }, el('b', {}, 'Check against two of your prices'), infoBtn('qty_rates', 'a different rate by quantity')),
      el('p', { class: 'muted small' }, 'Type what you really charge for this box at two quantities. We compare, and suggest one change; nothing is applied until you press it.'),
      ...[fair, row(0), row(1), el('button', { type: 'button', class: 'btn sm', onclick: run }, 'Check'), ...out].filter(Boolean));      // 21 Dec (critic R3-S2): no stray "null"
  }
  draw();
  return host;
}

// ---------------------------------------------------------------- wastage (applied per box route)
function wastageVal(group, k) {
  const def = S.cat.rate_card_defaults?.materials?.wastage || WASTE_DEFAULT;
  return get(S.draft, `materials.wastage.${group}.${k}`) ?? def[group]?.[k] ?? WASTE_DEFAULT[group][k];
}

function wastageExample() {
  const pm = S.draft.capability?.print_methods || [];
  const ops = S.draft.operations || {};
  const print = pm.includes('flexo') ? 'flexo' : pm.includes('offset') ? 'offset' : pm.includes('digital') ? 'digital' : 'plain';
  const cut = ['die_cut', 'rotary_die', 'digital_cut'].find(k => ops[k]?.offered) || 'die_cut';
  const colours = print === 'offset' ? 4 : 1;
  const setup = Number(wastageVal('setup_sheets', cut)) +
    (print === 'flexo' ? colours * wastageVal('setup_sheets', 'flexo_per_colour') : print === 'offset' ? colours * wastageVal('setup_sheets', 'offset_per_colour')
      : print === 'digital' ? Number(wastageVal('setup_sheets', 'digital')) : 0);
  const run = Number(wastageVal('run_pct', print)) + (cut === 'digital_cut' ? 0 : Number(wastageVal('run_pct', 'die_cut')));
  const what = { flexo: '1-colour flexo', offset: '4-colour offset', digital: 'digital print', plain: 'plain' }[print];
  const sheets = Math.round(1000 * (1 + run / 100) + setup);
  return `For a 1,000-box printed mailer (${what}, ${opName(cut).toLowerCase()}): ${num(Math.round(setup))} sheets + ${run.toFixed(1)}%, so about ${num(sheets)} sheets at one box a sheet.`;
}

function wastageBlock() {
  const mode = get(S.draft, 'materials.wastage.mode');
  const cost = mode === 'cost', flat = mode === 'flat';     // 13 Dec: one % of the box cost; old cards may still hold one flat % of sheets
  const setMode = m => { setp(S.draft, 'materials.wastage.mode', m); saveDraft(); livePreview(); render(); };
  const btn = (on, label, m) => el('button', { type: 'button', class: on ? 'on' : '', 'aria-pressed': on ? 'true' : 'false', onclick: () => setMode(m) }, label);
  const seg = el('div', { class: 'seg', role: 'group', 'aria-label': 'How wastage is worked out' },
    btn(cost, '% of box cost', 'cost'), flat ? btn(true, 'Old: % of sheets', 'flat') : null, btn(!cost && !flat, 'Per job (detailed)', 'dynamic'));
  const segRow = el('div', { class: 'lrow' }, seg, infoBtn('materials.wastage.mode', 'how wastage is worked out'));
  if (cost) {
    return el('div', { class: 'wide wastage' }, segRow,
      el('div', { class: 'formgrid' }, fieldInput('materials.wastage.cost_pct', 'Wastage', '%', '')));
  }
  if (flat) {
    return el('div', { class: 'wide wastage' }, segRow,
      el('p', { class: 'wnote', style: { marginTop: '10px' } }, 'One percentage added to every job, whatever the box. Per job is fairer: short runs carry their set-up sheets, long runs don\'t pay for them.'),
      el('div', { class: 'formgrid' }, fieldInput('materials.wastage_pct', 'Wastage', '%',
        'Board sheets spoiled in set-up and running. Edge trim is set under Blank and sheet sizes, so leave it out here'), printWaste(), lamWaste()));
  }
  const ex = el('div', { class: 'wexample', 'aria-live': 'polite' }, wastageExample());
  // a row read for one box type only carries its tag when the factory makes both
  const tag = type => type && quoteTabs().length > 1 ? el('span', { class: 'ttag ' + type }, TAB_LABEL[type]) : null;
  const cell = (group, [k, label, when, type], unit) => shown(when) ? el('div', { class: 'field' },
    el('div', { class: 'lrow' }, el('label', {}, label), tag(type), infoBtn(`materials.wastage.${group}.${k}`, label)),
    el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: wastageVal(group, k), 'aria-label': `${label}, ${unit}`,
      oninput: e => {
        setp(S.draft, `materials.wastage.${group}.${k}`, numOrNull(e.target.value));
        setp(S.draft, 'materials.wastage.mode', 'dynamic');
        saveDraft(); livePreview(); ex.textContent = wastageExample();
      } }),
    el('em', {}, unit))) : null;
  return el('div', { class: 'wide wastage' }, segRow,
    el('p', { class: 'wnote', style: { marginTop: '10px' } }, 'Applied per box route: each quote adds the set-up sheets of every step that box goes through, plus the running loss for its print method and die.'),
    ex,
    el('h3', { class: 'subh' }, 'Set-up sheets, per operation'),
    el('div', { class: 'formgrid three' }, S.cat.wastage.setup_sheets.filter(f => !f[3]).map(f => cell('setup_sheets', f, 'sheets'))),
    el('h3', { class: 'subh' }, 'Running wastage, by process'),
    el('div', { class: 'formgrid three' }, S.cat.wastage.run_pct.filter(f => !f[3]).map(f => cell('run_pct', f, '%'))),
    lamWaste() ? el('div', { class: 'formgrid' }, lamWaste()) : null,
    printWasteLegacy());
}

// T7: the rows a box type alone reads (flexo and slotting for corrugated; offset for carton and the rigid wrap) sit in that type's
// own Wastage, with the same keys; the Simple % / Per job switch stays in For every box type, and these rows follow it.
function wastageRows(type) {
  if (['flat', 'cost', 'stage'].includes(get(S.draft, 'materials.wastage.mode'))) return null;
  const asRows = gridView();
  const cell = (group, [k, label, when], unit) => shown(when) ? el('div', { class: 'field' + (asRows ? ' row' : '') },
    el('div', { class: 'lrow' }, el('label', {}, label), infoBtn(`materials.wastage.${group}.${k}`, label)),
    el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: wastageVal(group, k), 'aria-label': `${label}, ${unit}`,
      oninput: e => { setp(S.draft, `materials.wastage.${group}.${k}`, numOrNull(e.target.value)); saveDraft(); livePreview(); } }),
    el('em', {}, unit))) : null;
  const setRows = S.cat.wastage.setup_sheets.filter(f => f[3] === type).map(f => cell('setup_sheets', f, 'sheets')).filter(Boolean);
  const runRows = S.cat.wastage.run_pct.filter(f => f[3] === type).map(f => cell('run_pct', f, '%')).filter(Boolean);
  if (!setRows.length && !runRows.length) return null;
  return el('div', { class: 'wide wastage' },
    setRows.length ? [el('h3', { class: 'subh' }, 'Set-up sheets'), (asRows ? rowsGrid(setRows) : el('div', { class: 'formgrid three' }, setRows))] : null,
    runRows.length ? [el('h3', { class: 'subh' }, 'Running wastage'), (asRows ? rowsGrid(runRows) : el('div', { class: 'formgrid three' }, runRows))] : null);
}

// Per job: the print rows of the running % above are the one print setting (FIXES item 7). A card saved with its own
// print and finishing % keeps it (its prices hold) until the factory chooses the table.
function printWasteLegacy() {
  const v = get(S.draft, 'materials.print_wastage_pct');
  if (v == null) return null;
  return el('div', { class: 'gnote', role: 'note' },
    el('span', {}, `Print and finishing still run on your older setting: their own ${num(v)}% running. The print rows above now cover this.`),
    el('button', { type: 'button', class: 'btn ghost sm', onclick: () => {
      setp(S.draft, 'materials.print_wastage_pct', null); saveDraft(); livePreview(); render();
    } }, 'Use the rows above'), infoBtn('materials.print_wastage_pct', 'Wastage on print and finishing'));
}

// lamination's own running % (TAB3 item 7), shown while a lamination finish is ticked; blank = today's sheets
function lamWaste() {
  if (!shown('capability.finishes~gloss_lam|capability.finishes~matte_lam|capability.finishes~soft_touch|capability.finishes~thermal')) return null;
  return fieldInput('materials.lamination_wastage_pct', 'Lamination wastage', '%',
    'Leave blank to laminate the same sheets as print and finishing');
}
// print and finishing can run on fewer sheets than the board: its own running %, or blank for the board's sheets
function printWaste() {
  return fieldInput('materials.print_wastage_pct', 'Wastage on print and finishing', '%',
    'Running loss charged on print and lamination runs. Leave blank to charge them on the same sheets as the board');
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
      `${blocked.length} selected design${blocked.length > 1 ? 's need' : ' needs'} a machine you haven't ticked (Factory & capability → Machines you run): `,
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
  if (mat === 'rigid') return `Not chosen yet. Tick the rigid designs you make; until you do, all ${sel.size} are offered.`;     // 16 Dec (FIXLIST 5.3)
  const onCard = [...sel].filter(c => (designByCode(c)?.materials || []).includes('card')).length;
  const split = mat === 'carton' && backings().includes('flute') && onCard < sel.size ? ` (${onCard} on card, ${sel.size - onCard} on flute)` : '';
  return `Not chosen yet. Tick the ${mat === 'carton' ? 'carton' : 'corrugated'} designs you make; until you do, the ${sel.size}${split} your machines can make are offered.`;     // 16 Dec (FIXLIST 5.3)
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
      (isDirty() ? 'saved in this browser, not published yet' : 'published');
    pub.disabled = !isDirty();
  };
  const toggle = (codes, on) => {
    sel = new Set(sel);
    for (const c of codes) on ? sel.add(c) : sel.delete(c);
    setDesigns(sel, mat);
    refresh();
  };
  const pub = el('button', { type: 'button', class: 'btn', onclick: publish }, 'Publish to Snaplogo');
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
          el('button', { type: 'button', class: 'linkish', onclick: e => { e.preventDefault(); go('factory', S.designMat === 'rigid' ? 'rigid_make' : S.designMat === 'carton' ? 'machines_carton' : 'machines_corrugated'); } }, 'Tick it under Machines you run')));     // 16 Dec (FIXLIST 5.2)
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
  if (!tabs.includes(sec.tab)) { const a = [].concat(sec.also || []).find(t => tabs.includes(t)); if (a) return a; }   // offset press and printing for the rigid wrap
  return tabs.includes(sec.tab) ? sec.tab : null;
}
// The Monthly prices view (top-level, beside Quotation) appears once the factory has published. Before that its mill
// prices stay in each box type's Essentials (buildSteps), so a new factory sees one flow.
function monthlyOn() { return everPublished() && keyFields(S.cat.monthly || []).length > 0; }
function monthlyPaths() { return keyFields(S.cat.monthly || []).map(m => m.f[0]); }
const gridView = () => S.view === 'quote' || S.view === 'monthly' || S.view === 'factory';       // T1/T4/T5: these tabs take their answers as grid rows
// V2: a sheet reads as a sheet: a light-grey column header row on top of its rows, and a grey title band over each table
const sheetHeadRow = (cols, cls = '') => el('div', { class: 'sheethead' + (cls ? ' ' + cls : ''), role: 'row' }, cols.map(c => el('span', { role: 'columnheader' }, c)));
const rowsHeadCols = () => ['Item', S.view === 'factory' ? 'Answer' : 'Rate', 'Unit'];
function rowsGrid(kids, cls = '') {                       // a run of plain rows, under one header row
  const g = el('div', { class: 'formgrid rows' + (cls ? ' ' + cls : '') }, kids);
  // 16 Dec: at the top of the rows (a choice row first, e.g. 'Printing on corrugated', had the header under it); Factory's answers read from the left
  const first = [...g.children].find(c => c.matches('.field.row, .field.chiprow'));      // not a table that has its own header
  // 17 Dec (user): the Item / Answer / Unit header only over rows with a box to type or pick in; rows of ticks alone have no answer column or unit
  const boxRow = c => c.matches('.field.row:not(.chiprow):not(.sheettable)') && c.querySelector('input:not([type=checkbox]):not([type=radio]), select');
  if ([...g.children].some(boxRow)) first?.before(sheetHeadRow(rowsHeadCols(), S.view === 'factory' ? 'answers' : ''));
  return g;
}
const DUPLEX_BANDS = { lt250: 'Below 250 GSM', '250_350': '250–350 GSM', gt350: 'Above 350 GSM' };      // pricing.DUPLEX_BANDS
const BF_TABLES = { 'table:white_top_bf': ['materials.white_top_per_kg', 'white-top'], 'table:duplex_grey_bf': ['materials.duplex_grey_per_kg', 'duplex, grey back'],
  'table:duplex_white_bf': ['materials.duplex_white_back_per_kg', 'duplex, white back'] };
const TABLE_HEADS = { 'table:white_top_bf': ['Grade', 'Price', 'Unit'], 'table:duplex_grey_bf': ['Grade', 'Price', 'Unit'], 'table:duplex_white_bf': ['Grade', 'Price', 'Unit'], 'table:duplex_grey_gsm': ['GSM', 'Price', 'Unit'], 'table:duplex_white_gsm': ['GSM', 'Price', 'Unit'], 'table:gsm_extra': ['Paper', 'Extra', 'Unit'], 'table:shade_extra': ['Shade you stock', 'Extra', 'Unit'],
  'table:caliper': ['Board', 'Thickness', 'Unit'], 'table:sheet_sizes_in': ['Width (in)', 'Length (in)', 'In mm', ''], 'table:sheet_sizes_mm': ['Width (mm)', 'Length (mm)', 'In inches', ''], 'table:reels_in': ['Reel width (in)', 'In mm', ''], 'table:rigid_boards': ['Board', 'Thickness (mm)', 'GSM', 'Name', 'Default', ''], 'table:rigid_board_prices': ['Board', 'Price'], 'table:rigid_bands': ['Piece size', 'Rate', 'Unit'], 'table:rigid_minutes': ['Design', 'Minutes', 'Unit'], 'table:rigid_make_by_design': ['Design', 'Rate', 'Unit'] };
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
    ...(sec.special === 'wastage' ? ['materials.wastage', 'materials.wastage_pct', 'materials.print_wastage_pct', 'materials.lamination_wastage_pct'] : [])];
}
function dirtyIn(where, view = S.view) {
  const norm = (p, v) => { if (p.startsWith('operations.') && v && typeof v === 'object') { v = { ...v }; delete v.offered; } return JSON.stringify(v ?? null); };
  return viewSecs(view).filter(s => homeOf(s) === where).flatMap(secPaths)
    .some(p => norm(p, get(S.draft, p)) !== norm(p, get(S.server.data, p)))
    || (view === 'quote' && TREE_LIVE.includes(where) && !!S.cat.quote_tree && treeDirty(where));
}

// ---------------------------------------------------------------- the two rate views
const VIEW_TEXT = {       // the headings (T3/T5: their lead lines are gone, the Quotation and Factory views show each fact once)
  factory: ['Factory & capability'],
  quote: ['Quotation'],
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

// ---------------------------------------------------------------- Quotation as a tree (13 Dec, P2)
// research/factory-feedback/QUOTATION_TREE_2026-12-13.md. A tick node shows its summary rows, then "In detail" with the detail below,
// open but greyed while the summary is in use (and the other way round). A group is a heading whose rows are always in use. The
// tick never deletes a value: the side not in use keeps what the factory typed. Corrugated and the "For every box type" band are
// drawn from the tree; Mono carton and Rigid keep their sections until P5.
const TREE_LIVE = ['corrugated', 'carton', 'rigid', 'common'];
const nodeModeOf = (n, data) => (n.id === 'rigid_hand' ? (typeof get(data, 'rigid.hand.labour_day_inr') === 'number' || (data === S.draft && S.rigidHandMode === 'labour') ? 'detail' : 'simple') : n.mode ? (get(data, n.mode.path) === n.mode.simple ? 'simple' : 'detail') : (get(data, `modes.${n.id}`) === 'simple' ? 'simple' : 'detail'));
const nodeMode = n => nodeModeOf(n, S.draft);
function setNodeMode(n, m) {
  if (n.id === 'rigid_hand') {                       // per piece (summary) or labour time (detail): the engine's own rule is "a day's wage is set"
    if (m === 'detail') S.rigidHandMode = 'labour';
    else {
      if (typeof get(S.draft, 'rigid.hand.labour_day_inr') === 'number' && !confirm("Stop using labour time? Your day's wage will be cleared.")) { render(); return; }
      S.rigidHandMode = null; setp(S.draft, 'rigid.hand.labour_day_inr', null);
    }
    saveDraft(); livePreview(); render(); return;
  }
  if (n.mode) setp(S.draft, n.mode.path, m === 'simple' ? n.mode.simple : n.mode.detail);
  else setp(S.draft, `modes.${n.id}`, m);
  saveDraft(); livePreview(); render();
}
// every leaf of a node as [leaf, idle]: idle = the side of its tick that is not pricing (a leaf marked always is priced on both)
function* treeWalk(node, anc = false) {
  if (!node.kind) { yield [node, anc]; return; }
  if (node.when && !shown(node.when)) return;
  if (node.kind === 'group') { for (const c of node.children) yield* treeWalk(c, anc); return; }
  const det = nodeMode(node) === 'detail';
  for (const c of node.summary) { if (c.kind) yield* treeWalk(c, anc || det); else yield [c, anc || (det && !c.always)]; }
  for (const c of node.detail) { if (c.kind) yield* treeWalk(c, anc || !det); else yield [c, anc || !det]; }
}
let TREE_CACHE = null;
function treeMeta() {
  if (TREE_CACHE?.src === S.cat.quote_tree) return TREE_CACHE;
  const bases = new Set(), qty = [];
  const walk = n => {
    if (!n.kind) { if (n.qty) { qty.push(n); if (n.base) bases.add(n.base); } return; }
    for (const c of n.kind === 'tick' ? [...n.summary, ...n.detail] : n.children) walk(c);
  };
  (S.cat.quote_tree || []).forEach(walk);
  return (TREE_CACHE = { src: S.cat.quote_tree, bases, qty });
}
// the quantity columns: the factory's own, plus any quantity a saved row already holds
// breaks come from the factory's minimum order (MOQ) until it sets its own; a factory that has already published keeps today's 1 / 1,000 / 5,000 / 10,000
function moqOf() {
  const n = [get(S.draft, 'capability.min_qty'), ...(quoteTabs().includes('carton') ? [get(S.draft, 'carton.min_qty')] : []), ...(quoteTabs().includes('rigid') ? [get(S.draft, 'rigid.min_qty')] : [])].map(Number).filter(x => x >= 1);
  return n.length ? Math.min(...n) : null;
}

// 15 Dec (mono v3): a node another tab of this factory already draws shows one grey line instead (asked once); the Corrugated printing
// sheet already holds the screen rows, so the Screen printing node is drawn for Mono carton only
const SHEET_DRAWN = new Set(['screen']);
const ALSO_AFTER = { corrugated: { carton_window: 'punching' } };      // 15 Dec (rigid cutting): Rigid has its own Cutting card         // a node another tab owns sits after this one of the tab's own
// 15 Dec: the Mono carton tab reads as its ten components in order; a component whose rates are one shared set (finishing, packing, other
// charges) shows a one-line pointer in its place, so each is still asked once
const SHARED_POINTERS = {};       // 15 Dec (mono v5): Mono carton has its own Other charges card
function treeSecsFor(g) {
  // 15 Dec (mono v5): with no corrugated, each box type has its own Finishing, Packing and fitting: the shared cards would ask them twice
  const nodes = (S.cat.quote_tree || []).filter(n => (n.tab === g || (n.also || []).includes(g)) && !n.hidden && !(n.tab === g && SHEET_DRAWN.has(n.id) && g === 'corrugated'));
  const own = nodes.filter(n => n.tab === g), alien = nodes.filter(n => n.tab !== g), after = ALSO_AFTER[g] || {};
  const order = [...own];
  for (const n of alien) { const i = order.findIndex(x => x.id === after[n.id]); order.splice(i >= 0 ? i + 1 : order.length, 0, n); }
  const secs = order.map(n => {
    const pointer = n.tab !== g && n.pointer && quoteTabs().includes(n.tab) ? n.pointer : null;
    return { id: n.tab === g ? n.id : `${n.id}@${g}`, view: 'quote', tab: g, title: n.title, tree: n, when: n.when || null, pointer,
      fields: pointer ? [] : [...treeWalk(n)].filter(([l, idle]) => !l.op && !idle && !treeMeta().bases.has(l.path)).map(([l]) => [l.path, l.label, l.unit, '', l.when || '']) };
  });
  const placed = {};
  for (const sp of SHARED_POINTERS[g] || []) {
    const mk = { id: `ptr-${sp.title.toLowerCase().replace(/\W+/g, '-')}`, view: 'quote', tab: g, title: sp.title, pointer: sp.text, when: null, fields: [],
      tree: { id: `ptr-${sp.title}`, kind: 'group', tab: g, title: sp.title, children: [], summary: [], detail: [] } };
    const anchor = sp.after.find(a => secs.some(x => x.id === a));
    const k = placed[anchor || '__end'] = (placed[anchor || '__end'] || 0) + 1;          // several pointers after the same component keep their order
    secs.splice(anchor ? secs.findIndex(x => x.id === anchor) + k : secs.length, 0, mk);
  }
  return secs;
}
function treePaths(sec) {
  const paths = [], vals = [];
  if (sec.pointer) return { paths, vals };
  for (const [l, idle] of treeWalk(sec.tree)) {
    if (l.op ? !(impliedOps().has(l.op) && (S.draft.operations?.[l.op]?.offered || RATE_ONLY_OPS.has(l.op))) : !shown(l.when)) continue;
    if (!paths.includes(l.path)) paths.push(l.path);
    const v = l.base || l.path;
    if (!idle && !NO_TYPICAL.has(l.unit) && !vals.includes(v)) vals.push(v);
  }
  return { paths, vals };
}
function treeDirty(where) {
  const mine = (S.cat.quote_tree || []).filter(n => n.tab === where || (n.also || []).includes(where));
  const paths = new Set(['rates_by_qty']);
  for (const n of mine) { for (const [l] of treeWalk(n)) paths.add(l.path); const w = m => { if (m.mode) paths.add(m.mode.path); else if (m.kind === 'tick') paths.add(`modes.${m.id}`); (m.kind === 'tick' ? [...m.summary, ...m.detail] : m.children || []).forEach(c => c.kind && w(c)); }; w(n); }
  return [...paths].some(p => JSON.stringify(get(S.draft, p) ?? null) !== JSON.stringify(get(S.server?.data, p) ?? null));
}
function greyOut(e) {                       // the side not in use: values stay, nothing is typed here, nothing is needed
  e.classList.add('idle'); e.classList.remove('start-needed');
  e.querySelectorAll('.req').forEach(x => x.remove());
  e.querySelectorAll('input, select, textarea, button').forEach(i => { if (!i.classList.contains('info-btn')) i.disabled = true; });
  e.querySelectorAll('input[type=number], input[type=text]').forEach(i => { if (i.value === '') i.placeholder = '—'; });      // 15 Dec: an idle empty value reads as a dash, not an empty box
  return e;
}
const slabList = l => (Array.isArray(get(S.draft, l.path)) ? get(S.draft, l.path) : []).filter(s => s && typeof s === 'object');
// one quantity row: label | one cell per column | unit. The first column writes the leaf's single value (base) when it has one; the
// others write slabs [{min_qty, <key>}]. A blank cell takes the value to its left, shown grey.
// ---------------------------------------------------------------- sheets (14 Dec): machines, joints and dies as one table, one row each
// Rows are the things the factory pays for, columns the parts of a rate. A rate that can change with the order size takes the same range
// lines everywhere: "1+" and "+ range" on its row, grey "from [n] and over" lines under it. Boxes (rates_by_qty); a card's older sheet
// tiers (qty_rates) are shown the same way, labelled sheets.
const pendRange = new Map();
// 16 Dec (user: "ranges are getting updated randomly on pressing enter"): a range's start box. It used to commit only on blur and redraw
// the page in the same moment focus moved, so Enter lost focus, the rate typed next went nowhere and "+ range" reopened the same
// range (its start then overwritten). Enter now commits and moves to this range's rate box; a click elsewhere commits, then redraws once
// focus has landed and puts focus back on the box that was clicked.
function rangeStartBox(x, aria, rateLabel, takenBy, apply) {
  const commit = (input, toRate) => {
    const old = Number(x.min_qty), to = Math.round(Number(input.value)), ok = to >= 2 && !takenBy(to);
    if (ok && to !== old) apply(to);
    setTimeout(() => {
      const a = document.activeElement, lab = toRate ? rateLabel(ok ? to : old) : a?.getAttribute?.('aria-label');
      const want = ok && lab === rateLabel(old) ? rateLabel(to) : lab;
      render();
      let tries = 0;                                   // the redraw may land a frame later: wait for the new box
      const put = () => {
        const n = want && [...document.querySelectorAll('input, select, button')].find(z => z.isConnected && z.getAttribute('aria-label') === want);
        if (n) { n.focus(); n.select?.(); } else if (tries++ < 10) requestAnimationFrame(put);
      };
      put();
    }, 0);
  };
  return el('input', { class: 'qfromi', type: 'number', min: 2, step: 1, value: x.min_qty, 'aria-label': aria,
    onkeydown: e => { if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); e.target.dataset.done = '1'; commit(e.target, true); } },
    onchange: e => { if (e.target.dataset.done) { delete e.target.dataset.done; return; } commit(e.target, false); } });
}
// 17 Dec: one range a start (a list saved with the same range twice, by the bug fixed today, keeps one)
const uniqRanges = arr => { const seen = new Set(); return arr.filter(x => { const k = Number(x?.min_qty); if (seen.has(k)) return false; seen.add(k); return true; }); };
// "+ range" while the new range still waits for its rate: go to that range's rate box (it never adds a second one)
function focusPendingRange(label, x, word) {
  const want = `${label}, from ${num(x.min_qty)} ${word}`;
  const n = [...document.querySelectorAll('input')].find(z => z.getAttribute('aria-label') === want);
  if (n) { n.scrollIntoView({ block: 'center' }); n.focus(); toast('Type this range\'s rate first, then add the next one.'); }
}
function rangeSpec(path) {
  const legacy = q4Tiers(path), key = legacy ? 'rate' : 'value', rk = `rates_by_qty.${bqKey(path)}`;
  const raw = () => (legacy ? (S.draft.qty_rates || {})[path] : get(S.draft, rk)) || [];
  return { legacy, key, word: legacy && qtyBasis(path) !== 'boxes' ? 'sheets' : 'boxes',
    get: () => raw().filter(x => x && x[key] != null).sort((a, b) => a.min_qty - b.min_qty),
    set: list => { list = uniqRanges(list); if (legacy) { const q = S.draft.qty_rates ||= {}; if (list.length) q[path] = list; else delete q[path]; } else setp(S.draft, rk, list); saveDraft(); livePreview(); } };
}
const rangeable = path => (S.cat.box_rate_roots || []).some(r => path.startsWith(r)) && !/plate|block|setup|makeready|die_|_die|minimum|pantone|labour|_day|segregation|step_minimums|film/.test(path) || q4Tiers(path);
// the lines under a row: [{from, val, rm}] as elements given a builder; plus the note and the "+ range" button
function rangeLines(path, label, build) {
  const sp = rangeSpec(path), items = sp.get().map(x => [x, false]), pend = pendRange.get(path);
  if (pend) items.push([pend, true]);
  items.sort((a, b) => Number(a[0].min_qty) - Number(b[0].min_qty));      // 22 Dec (No. 16): labels follow the sorted order
  const note = items.length ? `up to ${num(Number(items[0][0].min_qty) - 1)}` : '1+';
  const prevOf = i => (i ? items[i - 1][0][sp.key] : get(S.draft, path));
  const plus = el('button', { type: 'button', class: 'linkbtn qplus', 'aria-label': `Add a range to ${label}`, onclick: () => {
    if (pendRange.has(path)) { focusPendingRange(label, pendRange.get(path), sp.word); return; }
    const last = items.length ? Number(items[items.length - 1][0].min_qty) : 1;
    pendRange.set(path, { min_qty: nextSlabStart(last, 2), [sp.key]: null }); render();
  } }, '+ range');
  const lines = items.map(([x, isPend0], i) => {
    let isPend = isPend0;                              // 17 Dec: new only until its first save
    const from = rangeStartBox(x, `Range ${i + 2} starts at, ${sp.word}`, n => `${label}, from ${num(n)} ${sp.word}`,
      to => items.some(([y]) => y !== x && Number(y.min_qty) === to), to => { x.min_qty = to; if (!isPend) sp.set(sp.get()); });
    const val = el('input', { type: 'number', step: 'any', min: 0, value: x[sp.key] ?? '', placeholder: prevOf(i) != null ? String(prevOf(i)) : '', 'aria-label': `${label}, from ${num(x.min_qty)} ${sp.word}`,
      oninput: e => {
        const v = numOrNull(e.target.value);
        x[sp.key] = v;
        if (isPend) { if (v != null) { isPend = false; pendRange.delete(path); sp.set([...sp.get(), x]); } } else { saveDraft(); livePreview(); }
      } });
    const rm = el('button', { type: 'button', class: 'iconbtn qrm', title: 'Remove this range', 'aria-label': `Remove the range from ${num(x.min_qty)}`,
      onclick: () => { if (isPend) pendRange.delete(path); else sp.set(sp.get().filter(y => y !== x)); render(); } }, '✕');
    const nx = items[i + 1] ? Number(items[i + 1][0].min_qty) : null;
    return build({ from, val, rm, to: `${nx ? `to ${num(nx - 1)}` : 'and over'}${sp.word === 'sheets' ? ' sheets' : ''}` });
  });
  return { note, plus, lines };
}
// a number cell: value, "Typical x" until confirmed, the needed star, the edited dot on its row
function numCell(path, aria, rowEl, unit) {
  const st = startOf(path), cur = get(S.draft, path), d = get(S.cat.rate_card_defaults, path);
  const unconf = !!st && (st === 'needed' || st === 'check') && unconfirmed(path, cur);
  const inp = el('input', { type: 'number', step: 'any', min: 0, 'data-path': path, value: unconf && cur != null && same(cur, d) ? '' : (cur ?? ''), 'aria-label': aria,
    placeholder: unconf && !isConfirmed(path) ? (st === 'check' && typeof d === 'number' ? `Typical ${d}` : '') : (cur == null ? blankMeans(path) || '' : ''),   // R4: "uses X"
    class: cellBad(path) || '',
    oninput: e => { setp(S.draft, path, numOrNull(e.target.value)); saveDraft(); livePreview(); if (unconf) { confirmPath(path); inp.closest('.stc')?.classList.remove('start-needed'); } rowEl()?.classList.add('edited'); } });
  return el('div', { class: 'stc' + (unconf && st === 'needed' ? ' start-needed' : '') + (unit ? ' hasun' : '') }, inp, unit ? el('em', { class: 'stun' }, unit) : null);
}
// one table: cols [{k, title}], rows [{label, info, cells: {k: element}, range: {path, run: k}, paths}]
function sheetTable(cols, rows, { first = 'Item' } = {}) {
  const tpl = `minmax(210px, 1fr) ${cols.map(c => (c.k === 'per' ? 'minmax(130px, 150px)' : 'minmax(104px, 124px)')).join(' ')}`;
  const out = el('div', { class: 'stwrap' });
  const tbl = el('div', { class: 'stbl', style: `--stcols:${tpl};min-width:${210 + cols.reduce((n, c) => n + (c.k === 'per' ? 130 : 104), 0)}px` });
  tbl.append(el('div', { class: 'strow sthd' }, el('div', { class: 'stl' }, first), ...cols.map(c => el('div', { class: 'stc', 'data-col': c.k }, c.title))));      // sthd, not sthead (the card header's class: its gap and padding pushed the columns off)
  for (const r of rows) {
    const rowEl = el('div', { class: 'strow' + (r.idle ? ' idle' : '') });
    const dirty = (r.paths || []).some(p => !same(get(S.draft, p), get(S.server?.data, p)));
    if (dirty) rowEl.classList.add('edited');
    const rl = r.range && !r.idle ? rangeLines(r.range.path, r.label, ln => {
      const lineEl = el('div', { class: 'strow sline' }, el('div', { class: 'stl' }, el('span', { class: 'qxl' }, 'from'), ln.from, el('span', { class: 'qxu muted small' }, ln.to), ln.rm),
        ...cols.map(c => (c.k === r.range.run ? el('div', { class: 'stc' }, ln.val) : el('div', { class: 'stc blank' }))));
      return lineEl;
    }) : null;
    rowEl.append(el('div', { class: 'stl' }, el('span', { class: 'stname' }, r.label), r.info ? infoBtn(r.info, r.label) : null, rl ? el('span', { class: 'qany muted small' }, rl.note) : null, rl ? rl.plus : null),
      ...cols.map(c => r.cells[c.k] || el('div', { class: 'stc blank' }, '')));
    tbl.append(rowEl, ...(rl ? rl.lines : []));
    r.rowEl = rowEl;
  }
  out.append(tbl);
  if (rows.some(r => r.idle)) out.classList.add('idle');
  return out;
}
// a table from a list of configured rows: {label, when, cells: {col: [path, unit?, when?]}, per, run: col, min: path, info}
function cfgSheet(cols, defs, { first = 'Item', minOnce = new Set() } = {}) {
  const rows = [];
  for (const d of defs) {
    if (d.when && !shown(d.when)) continue;
    const row = { label: d.label, cells: {}, paths: [], info: d.info };
    const rowEl = () => row.rowEl;
    for (const [col, [path, unit, when]] of Object.entries(d.cells)) {
      if (when && !shown(when)) continue;
      row.cells[col] = numCell(path, `${d.label}, ${(cols.find(c => c.k === col)?.title || col)}`, rowEl, unit); row.paths.push(path);
    }
    if (d.per) row.cells.per = el('div', { class: 'stc stfix' }, d.per);
    if (d.min && !minOnce.has(d.min)) { minOnce.add(d.min); row.cells.min = numCell(d.min, `${d.label}, minimum for a job`, rowEl); row.paths.push(d.min); }
    if (d.run && d.cells[d.run] && rangeable(d.cells[d.run][0])) row.range = { path: d.cells[d.run][0], run: d.run };
    row.info = d.info || (d.cells[d.run || Object.keys(d.cells)[0]] || [])[0];
    rows.push(row);
  }
  if (!rows.length) return null;
  const used = new Set(rows.flatMap(r => Object.keys(r.cells)));
  return sheetTable(cols.filter(c => used.has(c.k)), rows, { first });
}
// 15 Dec (PANEL_MATRIX 8.3): "Bill at least" a print method: short runs are billed as this many sheets a colour (blank = off)
const PRINT_COLS = [{ k: 'plate', title: 'Plate ₹' }, { k: 'ready', title: 'Make-ready, first colour ₹' }, { k: 'readyx', title: 'Each extra colour ₹' }, { k: 'run', title: 'Run ₹' }, { k: 'per', title: 'per' },
  { k: 'billmin', title: 'Bill at least, a colour' }, { k: 'min', title: 'Minimum ₹/job' }, { k: 'other', title: 'Other ₹' }];
function printSheet() {
  return cfgSheet(PRINT_COLS, [
    { label: 'Flexo', when: 'capability.print_methods_by_type.corrugated~flexo',     // 16 Dec (FIXLIST 4.2): this box type's own run: 'run', per: '1,000 sheets, a colour', min: 'step_minimums.flexo',
      cells: { plate: ['printing.flexo_plate_per_cm2', '₹/cm²'], ready: ['printing.flexo_makeready', '₹'], readyx: ['printing.flexo_makeready_extra', '₹/colour'], run: ['printing.flexo_per_1000'], billmin: ['printing.flexo_min_sheets', 'sheets'], other: ['printing.flexo_pantone_setup', 'Pantone ₹/job', 'capability.pantone_by_type.corrugated'] } },
    { label: 'Offset on board', when: 'capability.print_methods_by_type.corrugated~offset', run: 'run', per: '1,000 sheets, a colour',     // 16 Dec (C1): the one control
      cells: { plate: ['printing.board_offset_plate', '₹/colour'], ready: ['printing.board_offset_setup', '₹'], readyx: ['printing.board_offset_setup_extra', '₹/colour'], run: ['printing.board_offset_per_1000'], billmin: ['printing.board_offset_min_sheets', 'sheets'],
        other: ['printing.board_offset_pantone_setup', 'Pantone ₹/job', 'capability.pantone_by_type.corrugated'] } },
    { label: 'Digital', when: 'capability.print_methods_by_type.corrugated~digital', run: 'run', per: 'm² of sheet',
      cells: { ready: ['printing.digital_setup', '₹/job'], run: ['printing.digital_per_m2'], other: ['printing.digital_white_per_m2', 'white ₹/m²'] } },
    { label: 'Screen', when: 'capability.print_methods_by_type.corrugated~screen', run: 'run', per: '1,000 sheets, a colour', min: 'step_minimums.screen',
      cells: { ready: ['printing.screen_setup', '₹/colour'], run: ['printing.screen_per_1000'], billmin: ['printing.screen_min_sheets', 'sheets'] } },
  ], { first: 'Method' });
}
// 15 Dec (mono v5): Mono carton printing reads as Corrugated's: one table, a row a method, the carton's own keys. The offset extras that
// don't fit a column (run by sheet count, plate unit, second pass, coverage, UV inks, inline coating) and the proof are rows under it.
// the rows of a node not drawn in its table: drawn under it as plain rows (one header), never a second copy of a table cell
function restRows(n, inTable, keep = () => true) {
  const fields = [...treeWalk(n)].map(([l]) => l).filter(l => l.path && !inTable.has(l.path) && shown(l.when) && keep(l)).flatMap(l => [].concat(l.qty ? treeQty(l, false) : treeField(l, false))).filter(Boolean);      // 21 Dec (critic R3-M1): a qty leaf keeps its "+ range"
  return fields.length ? rowsGrid(fields) : null;
}
const cellPaths = defs => new Set(defs.flatMap(d => [...Object.values(d.cells).map(c => c[0]), ...(d.min ? [d.min] : [])]));
function printTable(n, type, pr, mins) {
  const CT = `capability.print_methods_by_type.${type}~`;
  const here = type === 'rigid' ? '&rigid.wrap_printed!=bought|!rigid.printed_wrap_per_sheet' : '';      // 15 Dec (R3): same condition as quote_tree.RIGID_PRINTS_HERE
  const defs = [
    { label: 'Offset', when: CT + 'offset' + here, run: 'run', per: '1,000 sheets, a colour', min: `${mins}.offset`,
      cells: { plate: [`${pr}.offset_plate`, '₹/colour'], ready: [`${pr}.offset_makeready`, '₹'], readyx: [`${pr}.offset_makeready_extra`, '₹/colour'], run: [`${pr}.offset_per_1000`], billmin: [`${pr}.offset_min_sheets`, 'sheets'],
        other: [`${pr}.pantone_setup`, 'Pantone ₹/job', `capability.pantone_by_type.${type}`] } },
    { label: 'Digital', when: CT + 'digital' + here, run: 'run', per: 'm² of sheet',
      cells: { ready: [`${pr}.digital_card_setup`, '₹/job'], run: [`${pr}.digital_card_per_m2`], ...(type === 'carton' ? { other: [`${pr}.digital_card_white_per_m2`, 'white ₹/m²'] } : {}) } },
    { label: 'Screen', when: CT + 'screen' + here, run: 'run', per: '1,000 sheets, a colour', min: `${mins}.screen_card`,
      cells: { ready: [`${pr}.screen_card_setup`, '₹/colour'], run: [`${pr}.screen_card_per_1000`], billmin: [`${pr}.screen_card_min_sheets`, 'sheets'] } },
  ];
  const sheet = cfgSheet(PRINT_COLS, defs, { first: 'Method' });
  if (!sheet) return [];
  const slabs = get(S.draft, 'printing.offset_slabs');      // breaks by sheet count: only a card that saved them (the Run cell's "+ range" does it now)
  return [sheet, restRows(n, cellPaths(defs), l => l.path !== 'printing.offset_slabs' || (Array.isArray(slabs) && slabs.length))];
}
// 15 Dec (panel matrix): Surface finish and Effects are each box type's own rate table, the same on every tab (pre: the rate keys, mins: the minimums)
const FIN_ROWS = [['gloss_lam', 'Gloss lamination'], ['matte_lam', 'Matte lamination'], ['soft_touch', 'Soft-touch lamination'], ['thermal', 'Thermal lamination'],
  ['pet_lam', 'PET lamination'], ['varnish', 'Water-based coating'], ['uv_varnish', 'UV varnish'], ['drip_off', 'Drip-off UV'], ['uv_matte', 'UV matte coating'], ['food_grade', 'Food-grade coating']];
const TYPE_OF_PRE = { finishing: 'corrugated', 'carton.finish': 'carton', 'rigid.finish': 'rigid' };
function finishTable(n, pre, mins) {
  const ty = TYPE_OF_PRE[pre];          // 15 Dec (Factory matrix D1): the finishes this box type offers
  const defs = FIN_ROWS.map(([k, label]) => ({ label, when: `capability.finishes_by_type.${ty}~${k}`, run: 'm2', min: `${mins}.${FIN_LAM.includes(k) ? 'laminate' : 'varnish'}`,
    cells: { m2: [`${pre}.${k}_per_m2`] } }));
  const sheet = cfgSheet(finCols(pre), defs, { first: 'Finish' });
  return sheet ? [finishUnitRow(pre), sheet, restRows(n, cellPaths(defs))] : [];
}
function effectsTable(n, pre, mins, foilId, depth, anc) {
  const ty = TYPE_OF_PRE[pre];
  const eff = (label, ext, cells, min, run) => ({ label, when: `capability.extras_by_type.${ty}~${ext}`, run, min: `${mins}.${min}`, cells });
  // 20 Dec (critic S2): the spot UV run cell and its column say the unit it is priced in (Spot UV run priced), not always m²
  const uvU = get(S.draft, `${pre}.spot_uv_unit`) ?? get(S.draft, 'finishing.spot_uv_unit') ?? 'm2';
  const uvT = `₹/${(FIN_UNITS.find(u => u[0] === uvU) || [0, 'm²'])[1]}`;
  const defs = [
    eff('Spot UV', 'spot_uv', { m2: [`${pre}.spot_uv_per_m2`, uvT], block: [`${pre}.spot_uv_block`] }, 'spot_uv', 'm2'),
    eff('Cold foil', 'cold_foil', { block: [`${pre}.cold_foil_block`], run1000: [`${pre}.cold_foil_per_1000`] }, 'foil', 'run1000'),
    eff('Emboss', 'emboss', { block: [`${pre}.emboss_block`], run1000: [`${pre}.emboss_per_1000`] }, 'emboss', 'run1000'),
    eff('Deboss', 'deboss', { block: [`${pre}.deboss_block`], run1000: [`${pre}.deboss_per_1000`] }, 'emboss', 'run1000'),
    eff('Metallic ink', 'metallic_ink', { block: [`${pre}.metallic_ink_setup`], run1000: [`${pre}.metallic_ink_per_1000`] }, 'metallic_ink', 'run1000'),
    eff('Raised UV', 'raised_uv', { block: [`${pre}.raised_uv_block`], run1000: [`${pre}.raised_uv_per_1000`] }, 'spot_uv', 'run1000'),
    eff('Textured effect', 'textured', { block: [`${pre}.textured_block`], run1000: [`${pre}.textured_per_1000`] }, 'emboss', 'run1000'),
  ];
  const sheet = cfgSheet([{ k: 'block', title: 'Block / set-up ₹' }, { k: 'run1000', title: 'Run ₹/1,000' }, { k: 'm2', title: `Run ${uvT}` }, { k: 'min', title: 'Minimum ₹/job' }], defs, { first: 'Effect' });
  const hf = findIn(n, c => c.id === foilId);
  const foil = hf ? treeNode(hf, (depth || 0) + 1, anc) : null;
  const rest = restRows({ kind: 'group', children: n.children.filter(c => !c.kind) }, new Set([...cellPaths(defs), ...['spot_uv', 'foil', 'emboss', 'metallic_ink'].map(k => `${mins}.${k}`)]));
  return [sheet, rest, foil];
}
// 15 Dec (panel matrix R6): Mono carton's cutting methods drawn as Corrugated's machine table (one row a method, the same columns)
const CUT_TABLE = {
  carton_flat: { label: 'Flat die', run: 'run', per: '1,000 sheets', min: 'step_minimums.carton_die_cut',
    cells: { die: ['carton.die_cut.die_base'], cutr: ['carton.die_cut.cut_per_inch'], crease: ['carton.die_cut.crease_per_inch'], perf: ['carton.die_cut.perf_per_inch'],
      setup: ['carton.die_cut.setup'], run: ['carton.die_cut.per_1000'], seg: ['carton.die_cut.segregation_per_1000'] } },
  carton_rotary: { label: 'Rotary die', run: 'run', per: '1,000 sheets',
    cells: { die: ['carton.rotary_die.die_base'], cutr: ['carton.rotary_die.rule_per_inch'], setup: ['carton.rotary_die.setup'], run: ['carton.rotary_die.per_1000'] } },
  carton_digital_cut: { label: 'Digital cutting', run: 'run', per: 'sheet',
    cells: { setup: ['carton.digital_cut.setup'], run: ['carton.digital_cut.per_sheet'] } },
};
const CUT_OP = { carton_flat: 'die_cut', carton_rotary: 'rotary_die', carton_digital_cut: 'digital_cut' };
function cutTable(n) {
  const d = { ...CUT_TABLE[n.id], label: opName(CUT_OP[n.id]) };      // the machine's name from the one list Corrugated reads too
  const sheet = cfgSheet(OP_ORDER.map(k => ({ k, title: OP_COLS[k] })), [d], { first: 'Machine' });
  return [sheet, restRows(n, cellPaths([d]))];
}
// Inserts (M2): a rate table by kind. On Mono carton the bought kinds are Corrugated's rows: drawn inside the card, or one line when the
// factory makes corrugated (they are asked there)
const MADE_INSERTS = { partition: 'Partition grid', divider: 'Single divider', insert: 'Die-cut holder', diecut_tray: 'Die-cut tray', paperboard: 'Paperboard insert' };
function insertsTable(n, depth) {
  // 15 Dec: one price a bought kind (each type its own), and the made kinds named: they price from the board and Cutting, by their size
  const rows = treeKids(n.children, depth + 1, { anc: false, side: false });
  const ty = { corr_inserts: 'corrugated', carton_inserts: 'carton' }[n.id];
  if (!ty) return rows;
  const made = (get(S.draft, `capability.inserts_by_type.${ty}`) || []).filter(k => MADE_INSERTS[k]).map(k => MADE_INSERTS[k]);
  return [].concat(rows, made.length ? el('p', { class: 'tnote' }, `${made.join(', ')}: made from your ${ty === 'carton' ? 'carton board' : 'board'} and Cutting rates; the price follows each insert's size.`) : []);
}
const CORR_PRINT_CELLS = new Set(['printing.flexo_plate_per_cm2', 'printing.flexo_makeready', 'printing.flexo_makeready_extra', 'printing.board_offset_setup_extra', 'printing.flexo_per_1000', 'printing.flexo_pantone_setup', 'step_minimums.flexo',
  'printing.board_offset_plate', 'printing.board_offset_setup', 'printing.board_offset_per_1000', 'printing.board_offset_pantone_setup', 'printing.digital_setup', 'printing.digital_per_m2', 'printing.digital_white_per_m2',
  'printing.screen_setup', 'printing.screen_per_1000', 'step_minimums.screen', 'printing.flexo_min_sheets', 'printing.board_offset_min_sheets', 'printing.screen_min_sheets']);
// 15 Dec (mono v3): lamination and coating rates are quoted per 100 sq in, per sq in or per m² of sheet: one choice, written to both units
const SQIN_PER_M2 = 1e6 / 645.16;
const FIN_UNITS = [['sqin100', '100 sq in', 'Run ₹/100 sq in', SQIN_PER_M2 / 100], ['sqin', 'sq in', 'Run ₹/sq in', SQIN_PER_M2], ['sqft', 'sq ft', 'Run ₹/sq ft', SQIN_PER_M2 / 144], ['m2', 'm²', 'Run ₹/m²', 1]];   // 19 Dec (UNITS_FIX U3): sq ft
const FIN_LAM = ['gloss_lam', 'matte_lam', 'soft_touch', 'thermal', 'pet_lam'], FIN_COAT = ['varnish', 'uv_varnish', 'drip_off', 'food_grade', 'uv_matte'];
const finUnits = (pre = 'finishing') => { const own = k => get(S.draft, `${pre}.${k}`) ?? get(S.draft, `finishing.${k}`);
  const l = own('lam_unit') || 'm2', c = own('coat_unit') || 'm2'; return { l, c, mixed: l !== c }; };
const finCols = (pre = 'finishing') => { const u = finUnits(pre), row = FIN_UNITS.find(x => x[0] === u.l);
  return [{ k: 'm2', title: u.mixed ? 'Run ₹' : row[2] }, { k: 'block', title: 'Block / set-up ₹' }, { k: 'run1000', title: 'Run ₹/1,000' }, { k: 'min', title: 'Minimum ₹/job' }]; };
function setFinUnits(to, convert, pre = 'finishing') {
  const k = x => FIN_UNITS.find(u => u[0] === x)[3], u = finUnits(pre);
  for (const [list, from] of [[FIN_LAM, u.l], [FIN_COAT, u.c]]) {
    if (convert) for (const f of list) { const v = get(S.draft, `${pre}.${f}_per_m2`); if (typeof v === 'number') setp(S.draft, `${pre}.${f}_per_m2`, Math.round(v * k(from) / k(to) * 10000) / 10000); }
  }
  setp(S.draft, `${pre}.lam_unit`, to); setp(S.draft, `${pre}.coat_unit`, to);
  S.finUnitAsk = null; saveDraft(); livePreview(); render();
}
function finishUnitRow(pre = 'finishing') {
  const u = finUnits(pre), any = [...FIN_LAM, ...FIN_COAT].some(f => typeof get(S.draft, `${pre}.${f}_per_m2`) === 'number');
  const pick = to => { if (!u.mixed && u.l === to) return; if (any) { S.finUnitAsk = to; S.finUnitPre = pre; render(); } else setFinUnits(to, false, pre); };
  const seg = el('div', { class: 'seg', role: 'group', 'aria-label': 'Finishing rates are per' },
    FIN_UNITS.map(([k, tx]) => el('button', { type: 'button', class: !u.mixed && u.l === k ? 'on' : '', 'aria-pressed': String(!u.mixed && u.l === k), onclick: () => pick(k) }, tx)));
  const ask = S.finUnitAsk && (S.finUnitPre || 'finishing') === pre && !(S.finUnitAsk === u.l && !u.mixed) ? el('div', { class: 'gnote', role: 'note' },
    el('span', {}, `Switch all finishes to per ${FIN_UNITS.find(x => x[0] === S.finUnitAsk)[1]}? Your rates are converted, so your prices don't change.`),
    el('button', { type: 'button', class: 'btn sm', onclick: () => setFinUnits(S.finUnitAsk, true, pre) }, 'Convert'),
    el('button', { type: 'button', class: 'btn line sm', onclick: () => setFinUnits(S.finUnitAsk, false, pre) }, 'Change the unit only'),
    el('button', { type: 'button', class: 'linkish small', onclick: () => { S.finUnitAsk = null; render(); } }, 'Cancel')) : null;
  const eq = (() => {                                   // one grey line: the first finish with a rate, in ₹/m² too
    if (u.mixed || u.l === 'm2') return null;
    const f = [...FIN_LAM, ...FIN_COAT].find(x => typeof get(S.draft, `${pre}.${x}_per_m2`) === 'number');
    if (!f) return null;
    const v = get(S.draft, `${pre}.${f}_per_m2`), name = { gloss_lam: 'Gloss lamination', matte_lam: 'Matte lamination', soft_touch: 'Soft-touch', thermal: 'Thermal', pet_lam: 'PET lamination',
      varnish: 'Water-based coating', uv_varnish: 'UV varnish', drip_off: 'Drip-off UV', food_grade: 'Food-grade coating', uv_matte: 'UV matte' }[f];
    return el('p', { class: 'muted small' }, `${name}: ₹${num(v)} = ₹${num(Math.round(v * FIN_UNITS.find(x => x[0] === u.l)[3] * 100) / 100)}/m²`);
  })();
  return el('div', { class: 'wide slotswitch finunit' }, el('div', { class: 'lrow' }, el('label', {}, 'Rates are per'), infoBtn('finishing.lam_unit', 'the area your rates are for'),
    u.mixed ? el('span', { class: 'muted small' }, 'Mixed units') : null), seg, eq, ask);
}
const OP_COLS = { die: 'Die ₹', cutr: 'Cutting rule ₹/inch', crease: 'Creasing rule ₹/inch', perf: 'Perforation ₹/inch', setup: 'Set-up ₹/job', run: 'Run ₹', per: 'per', seg: 'Segregation ₹/1,000', film: 'Film ₹/m²', min: 'Minimum ₹/job' };
const OP_ORDER = ['die', 'cutr', 'crease', 'perf', 'setup', 'run', 'per', 'seg', 'film', 'min'];
const FIELD_COL = { die: 'die', die_base: 'die', cut_per_inch: 'cutr', rule_per_inch: 'cutr', crease_per_inch: 'crease', perf_per_inch: 'perf', setup: 'setup', segregation_per_1000: 'seg', film_per_m2: 'film' };
const PER_WORD = { per_1000: '1,000 sheets', per_sheet: 'sheet', per_kg: 'kg of board', per_box: 'box' };
function opSheet(run) {
  const by = [];
  for (const [l, idle] of run) { const g = by.find(x => x.op === l.op); if (g) g.items.push([l, idle]); else by.push({ op: l.op, items: [[l, idle]] }); }
  const ops = S.draft.operations || {}, need = impliedOps(), rows = [], more = [], used = new Set(), notes = [];
  let missing = false;
  for (const g of by) {
    if (!need.has(g.op)) continue;
    if (!ops[g.op]?.offered && !RATE_ONLY_OPS.has(g.op)) { missing = true; continue; }
    const o = S.cat.operations.find(x => x.key === g.op), base = `operations.${g.op}`;
    const F = {}; g.items.forEach(([l]) => { F[l.field] = l; });
    const idle = g.items.every(([, i]) => i);
    const row = { label: o.label, cells: {}, paths: [], idle };
    const rowEl = () => row.rowEl;
    for (const [field, col] of Object.entries(FIELD_COL)) if (F[field]) { row.cells[col] = numCell(`${base}.${field}`, `${o.label}, ${F[field].label}`, rowEl); used.add(col); row.paths.push(`${base}.${field}`); }
    // the run: per 1,000 sheets or sheet, or per kg (a choice), or per box
    let runPath = null, sheetKey = F.per_sheet ? 'per_sheet' : F.per_1000 ? 'per_1000' : null;
    if (F.per_box) { runPath = `${base}.per_box`; row.cells.per = el('div', { class: 'stc stfix' }, g.op === 'stitch'
      ? ({ pin: 'pin', inch: 'inch of height' }[get(S.draft, 'operations.stitch.unit')] || 'joint') : 'box'); }      // 19 Dec (UNITS_FIX U1)
    else if (sheetKey && CUT_OPS.includes(g.op) && F.per_kg) {
      const basis = get(S.draft, `${base}.basis`), vS = get(S.draft, `${base}.${sheetKey}`), vK = get(S.draft, `${base}.per_kg`);
      const both = basis == null && Number(vK) > 0 && Number(vS) > 0;
      const cur = basis || (Number(vK) > 0 && !(Number(vS) > 0) ? 'kg' : 'sheets');
      runPath = cur === 'kg' && !both ? `${base}.per_kg` : `${base}.${sheetKey}`;
      const opts = [['sheets', PER_WORD[sheetKey]], ['kg', PER_WORD.per_kg], ...(both ? [['both', `${PER_WORD[sheetKey]} + kg`]] : [])];
      row.cells.per = el('div', { class: 'stc' }, el('select', { 'aria-label': `${o.label}, charged per`, onchange: e => { if (e.target.value === 'both') return; setp(S.draft, `${base}.basis`, e.target.value); saveDraft(); livePreview(); render(); } },
        opts.map(([v, t]) => el('option', { value: v, selected: (both ? 'both' : cur) === v }, t))));
      if (both) notes.push(`${o.label}: both rates are added today (${rs(vS)} ${PER_WORD[sheetKey]} + ${rs(vK)} per kg). Pick one under "per" to use only that.`);
      row.paths.push(`${base}.basis`, `${base}.per_kg`);
    } else if (sheetKey) { runPath = `${base}.${sheetKey}`; row.cells.per = el('div', { class: 'stc stfix' }, g.op === 'strip' ? 'cut-out ×1,000 boxes' : PER_WORD[sheetKey]); }
    if (runPath) { row.cells.run = numCell(runPath, `${o.label}, run`, rowEl); used.add('run'); used.add('per'); row.paths.push(runPath); if (rangeable(runPath)) row.range = { path: runPath, run: 'run' }; }
    const mk = MIN_ON_CARD[g.op];
    if ((F.setup || runPath) && mk) { row.cells.min = numCell(`step_minimums.${mk}`, `${o.label}, minimum for a job`, rowEl); used.add('min'); row.paths.push(`step_minimums.${mk}`); }
    row.info = `${base}.${runPath ? runPath.split('.').pop() : (F.setup ? 'setup' : Object.keys(F)[0])}`;
    for (const [l, i] of g.items) if (!FIELD_COL[l.field] && !['per_1000', 'per_sheet', 'per_kg', 'per_box'].includes(l.field) && l.field !== 'max_sheet_mm') more.push([l, i]);      // 22 Dec (No. 25): the largest sheet lives on the machine card in Factory
    rows.push(row);
  }
  const out = [];
  if (rows.length) {
    const cols = OP_ORDER.filter(k => used.has(k)).map(k => ({ k, title: OP_COLS[k] }));
    out.push(sheetTable(cols, rows, { first: 'Machine' }));
    notes.forEach(t => out.push(el('p', { class: 'tnote' }, t)));
  }
  if (more.length) out.push(rowsGrid(more.map(([l, idle]) => treeField(l, idle)).filter(Boolean)));
  if (!out.length && missing) out.push(el('p', { class: 'muted small' }, 'Tick the machines you run under ',
    el('button', { type: 'button', class: 'linkish small', onclick: () => go('factory', 'machines_corrugated') }, 'Factory & capability'), '.'));
  return out;
}
// operation leaves: only the machines the ticked designs need and the factory runs, one block each (the minimum and the per-sheet / per-kg run field as before)
function opBlocks(run) {
  const by = [];
  for (const [l, idle] of run) { const g = by.find(x => x.op === l.op); if (g) g.items.push([l, idle]); else by.push({ op: l.op, items: [[l, idle]] }); }
  const ops = S.draft.operations || {}, need = impliedOps(), out = [];
  let missing = false;
  for (const g of by) {
    if (!need.has(g.op)) continue;
    if (!ops[g.op]?.offered && !RATE_ONLY_OPS.has(g.op)) { missing = true; continue; }
    const o = S.cat.operations.find(x => x.key === g.op);
    const items = g.items.filter(([l]) => !(CUT_OPS.includes(g.op) && l.field === 'per_kg') && l.field !== 'max_sheet_mm');      // 22 Dec (No. 25): the largest sheet lives on the machine card in Factory
    const kids = items.map(([l, idle]) => { const f = fieldInput(l.path, l.label.replace(`${o.label}: `, ''), l.unit, ''); return f && idle ? greyOut(f) : f; }).filter(Boolean);
    if (items.some(([l]) => ['setup', 'per_1000', 'per_sheet'].includes(l.field))) { const m = stepMin(g.op); if (m) kids.push(items.every(([, i]) => i) ? greyOut(m) : m); }
    if (kids.length) out.push(el('div', { class: 'opcard on' }, o.label === grpTitle ? null : el('div', { class: 'ophead' }, el('b', {}, o.label)), rowsGrid(kids, 'opgrid')));
  }
  if (!out.length && missing) out.push(el('p', { class: 'muted small' }, 'Tick the machines you run under ',
    el('button', { type: 'button', class: 'linkish small', onclick: () => go('factory', 'machines_corrugated') }, 'Factory & capability'), '.'));
  return out;
}
// the per-job wastage cells (set-up sheets per machine, running % per process): corrugated and untyped rows; Mono carton and Rigid keep theirs in their tab
function wastageCells(idle) {
  if (get(S.draft, 'materials.wastage.mode') === 'flat') { const f = fieldInput('materials.wastage_pct', 'Wastage', '%', ''); return rowsGrid([f && idle ? greyOut(f) : f].filter(Boolean)); }
  const tag = type => type && quoteTabs().length > 1 ? el('span', { class: 'ttag ' + type }, TAB_LABEL[type]) : null;
  const cell = (group, [k, label, when, type], unit) => shown(when) ? el('div', { class: 'field row' },
    el('div', { class: 'lrow' }, el('label', {}, label), tag(type), infoBtn(`materials.wastage.${group}.${k}`, label)),
    el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: wastageVal(group, k), 'aria-label': `${label}, ${unit}`,
      oninput: e => { setp(S.draft, `materials.wastage.${group}.${k}`, numOrNull(e.target.value)); if (get(S.draft, 'materials.wastage.mode') === 'flat') setp(S.draft, 'materials.wastage.mode', 'dynamic'); saveDraft(); livePreview(); } }),
    el('em', {}, unit))) : null;
  const mine = f => !f[3] || f[3] === 'corrugated';
  const a = S.cat.wastage.setup_sheets.filter(mine).map(f => cell('setup_sheets', f, 'sheets')).filter(Boolean);
  const b = S.cat.wastage.run_pct.filter(mine).map(f => cell('run_pct', f, '%')).filter(Boolean);
  const box = el('div', { class: 'wastcells' }, a.length ? [el('h4', { class: 'tsub' }, 'Set-up sheets, per machine'), rowsGrid(a)] : null,
    b.length ? [el('h4', { class: 'tsub' }, 'Running wastage, by process'), rowsGrid(b)] : null);
  return idle ? greyOut(box) : box;
}
// a node's rows: runs of plain rows share one sheet (with its header row), quantity rows another, operations are blocks; nested nodes break a run
// 14 Dec: any per-sheet / per-box / per-kg rate can be given by order size (boxes). The first break is the single value; the others are
// saved in rates_by_qty["<path with ~ for .>"] = [{min_qty, value}]. Each rate keeps its own ranges (treeQty).
const bqKey = p => p.replaceAll('.', '~');
const byQEligible = l => !l.op && !l.qty && typeof l.unit === 'string' && l.unit.startsWith('₹/') && l.unit !== '₹/job'
  && (S.cat.box_rate_roots || []).some(r => l.path.startsWith(r)) && !/plate|block|setup|makeready|die_|_die|minimum|pantone|labour|_day/.test(l.path);
const q4Tiers = p => ((S.draft.qty_rates || {})[p] || []).length > 0;       // a saved card's older sheet-based tiers keep their own table
// one rate that can change with the order size. Its row is the first range ("any order"); "+ range" adds a line under it, in the same
// columns: "from [n] boxes" | rate | unit. A line is saved once it has a rate. One value for every quantity = leave it at one line.
const pendQ = new Map();
function treeQty(l, idle) {
  const store = l.qty ? l.path : `rates_by_qty.${bqKey(l.path)}`, base = l.qty ? l.base : l.path, key = l.qty ? l.key : 'value';
  if (!l.qty && q4Tiers(l.path)) { const f = fieldInput(l.path, l.label, l.unit, ''); return f && idle ? greyOut(f) : f; }      // a saved card's older sheet tiers keep their table
  const slabsNow = () => (Array.isArray(get(S.draft, store)) ? get(S.draft, store) : []).filter(x => x && x[key] != null).sort((a, b) => a.min_qty - b.min_qty);
  const saveSlabs = arr => { arr = uniqRanges(arr); setp(S.draft, store, arr.length ? arr : (Array.isArray(dflt(store)) || !l.qty ? [] : null)); saveDraft(); livePreview(); };     // 17 Dec: never one range twice
  const unitEm = () => el('em', {}, l.unit);
  // ---- the first range
  let first, extras = slabsNow();
  if (base) {
    const keep = tiersOff; tiersOff = true;
    try { first = fieldInput(base, l.label, l.unit, ''); } finally { tiersOff = keep; }
  } else {
    const anchor = l.path, st = startOf(anchor), cur = get(S.draft, anchor), d = get(S.cat.rate_card_defaults, anchor);
    const unconf = !!st && (st === 'needed' || st === 'check') && unconfirmed(anchor, cur);
    const needTag = unconf && st === 'needed' ? el('span', { class: 'req', 'aria-label': 'needed', title: "Your own answer: we don't guess this one" }, '*') : null;
    const head = lab(l.label, l.path);
    if (needTag) (head.querySelector('label') || head).append(needTag);
    const s0 = extras[0] && Number(extras[0].min_qty) <= 1 ? extras[0] : null;
    const inp = el('input', { type: 'number', step: 'any', min: 0, value: s0 ? s0[key] : '', 'aria-label': `${l.label}, any order`,
      placeholder: unconf && !isConfirmed(anchor) ? (st === 'check' && typeof d === 'number' ? `Typical ${d}` : 'your rate') : '',
      oninput: e => {
        const v = numOrNull(e.target.value), arr = slabsNow().filter(x => Number(x.min_qty) > 1);
        if (v != null) arr.unshift({ min_qty: 1, [key]: v });
        saveSlabs(arr);
        if (unconf) { confirmPath(anchor); first.classList.remove('start-needed'); needTag?.remove(); }
      } });
    first = el('div', { class: 'field row', 'data-path': l.path }, head, el('div', { class: 'unit' }, inp, unitEm()));
    if (unconf && st === 'needed') first.classList.add('start-needed');
    extras = extras.filter(x => !(Number(x.min_qty) <= 1));
  }
  if (!first) return null;
  if (idle) return greyOut(first);
  // ---- the lines under it
  const lines = extras.map(x => [x, false]);
  const pend = pendQ.get(l.path);
  if (pend) lines.push([pend, true]);
  lines.sort((a, b) => Number(a[0].min_qty) - Number(b[0].min_qty));      // 22 Dec (No. 16): labels follow the sorted order; the saved list is sorted the same way
  const nextFrom = i => (lines[i + 1] ? Number(lines[i + 1][0].min_qty) : null);
  const lab1 = first.querySelector('.lrow');
  if (lab1) {
    const n1 = lines[0] ? Number(lines[0][0].min_qty) : null;
    lab1.append(el('span', { class: 'qany muted small' }, n1 ? `up to ${num(n1 - 1)}` : '1+'));
    lab1.append(el('button', { type: 'button', class: 'linkbtn qplus', 'aria-label': `Add a range to ${l.label}`, onclick: () => {
      if (pendQ.has(l.path)) { focusPendingRange(l.label, pendQ.get(l.path), 'boxes'); return; }      // 17 Dec: the new range waiting for its rate
      const last = lines.length ? Number(lines[lines.length - 1][0].min_qty) : 1;
      pendQ.set(l.path, { min_qty: nextSlabStart(last, 2), [key]: null }); render();
    } }, '+ range'));
  }
  const rows = lines.map(([x, isPend0], i) => {
    let isPend = isPend0;                              // 17 Dec (user: "2 subsequent ranges are linked"): new only until its first save
    const prev = i ? lines[i - 1][0][key] : (base ? get(S.draft, base) : (extras[0] ? null : null));
    const from = rangeStartBox(x, `Range ${i + 2} starts at, boxes`, n => `${l.label}, from ${num(n)} boxes`,
      to => lines.some(([y]) => y !== x && Number(y.min_qty) === to), to => { x.min_qty = to; if (!isPend) saveSlabs(slabsNow()); });
    const val = el('input', { type: 'number', step: 'any', min: 0, value: x[key] ?? '', placeholder: prev != null ? String(prev) : '', 'aria-label': `${l.label}, from ${num(x.min_qty)} boxes`,
      oninput: e => {
        const v = numOrNull(e.target.value);
        x[key] = v;
        if (isPend) { if (v != null) { isPend = false; pendQ.delete(l.path); saveSlabs([...slabsNow(), x]); } } else { saveDraft(); livePreview(); }
      } });
    const rm = el('button', { type: 'button', class: 'iconbtn qrm', title: 'Remove this range', 'aria-label': `Remove the range from ${num(x.min_qty)}`,
      onclick: () => { if (isPend) pendQ.delete(l.path); else saveSlabs(slabsNow().filter(y => y !== x)); render(); } }, '✕');
    const to = nextFrom(i);
    return el('div', { class: 'field row qxrow' }, el('div', { class: 'lrow' }, el('span', { class: 'qxl' }, 'from'), from, el('span', { class: 'qxu muted small' }, to ? `to ${num(to - 1)}` : 'and over'), rm),
      el('div', { class: 'unit' }, val, unitEm()));
  });
  return [first, ...rows];
}
// Quote a job: the faces a brief names also set the older colour fields, for the look of the box and for old rate cards
const WHITE_OUT = ['white_top', 'duplex_grey', 'duplex_white'];
const SHADE_FACES = ['golden', 'black', 'coloured'];          // 20 Dec (PINS_AND_PAPERS K1): kraft shades offered as outside papers
const SHADE_TINT = { golden: 'golden', black: '#2B2B2B', coloured: '#A8433A' };
function syncFaces(t) {
  if (!t.outside_face) return;
  t.board_colour = WHITE_OUT.includes(t.outside_face) ? 'white' : 'kraft';
  t.kraft_shade = SHADE_FACES.includes(t.outside_face) ? t.outside_face : 'natural';
  t.inside_colour = t.inside_face && t.inside_face !== 'kraft' ? 'white' : 'brown';
}
// 15 Dec (mono v3): a plate or die the factory said it doesn't charge shows "Not charged" in place of its input
const NOT_CHARGED = new Set(['printing.offset_plate', 'carton.die_cut.simple_die']);
// the same rate in the units a shop also says it in: one grey line under the row, kept live as the number is typed
const EQUIV = {
  'printing.offset_quick_per_sheet': v => `= ₹${num(Math.round(v * 1000 * 100) / 100)} per 1,000 sheets`,
};
function treeField(l, idle) {
  if (NOT_CHARGED.has(l.path) && get(S.draft, 'commercial.charges_tools') === false)
    return el('div', { class: 'field row notcharged', 'data-path': l.path }, el('div', { class: 'lrow' }, el('label', {}, l.label)), el('div', { class: 'unit' }, el('em', { class: 'muted' }, 'Not charged')));
  const keep = tiersOff; tiersOff = true;
  let f; try { f = fieldInput(l.path, l.label, l.unit, ''); } finally { tiersOff = keep; }
  if (f && EQUIV[l.path]) {
    const hint = el('div', { class: 'help equiv' });
    const draw = () => { const v = get(S.draft, l.path); hint.textContent = typeof v === 'number' && v > 0 ? EQUIV[l.path](v) : ''; hint.hidden = !hint.textContent; };
    draw(); f.append(hint); f.addEventListener('input', draw);
  }
  return f && idle ? greyOut(f) : f;
}
// 14 Dec: one conversion rate covers punching and joining unless the factory unticks it; those rows are then idle ("inside your conversion rate")
const convOne = () => get(S.draft, 'making.conversion_mode') === 'constant' && get(S.draft, 'board_source') === 'reels';
const glueInside = () => !!get(S.draft, 'carton.glue_includes_cutting') && get(S.draft, 'modes.carton_glue') === 'simple' && Array.isArray(get(S.draft, 'carton.glue_per_box_by_qty')) && get(S.draft, 'carton.glue_per_box_by_qty').some(x => x && typeof x.value === 'number');
const punchInside = () => convOne() && get(S.draft, 'making.conversion_includes_cutting') !== false;
const joinInside = () => convOne() && get(S.draft, 'making.conversion_includes_joining') !== false;
const PUNCH_OPS = ['die_cut', 'rotary_die', 'digital_cut', 'strip'], DIE_FIELDS = ['die_base', 'cut_per_inch', 'crease_per_inch', 'perf_per_inch', 'rule_per_inch'];
const JOIN_OPS = ['side_glue', 'tape_joint', 'lock_bottom', 'stitch'];
const insideConv = c => (punchInside() && ((c.op && PUNCH_OPS.includes(c.op) && !DIE_FIELDS.includes(c.field)) || c.path === 'operations.die_cut.simple_per_sheet_by_qty'))
  || (joinInside() && ((c.op && JOIN_OPS.includes(c.op) && c.field === 'per_box') || c.path === 'making.joint_per_box'));
let grpTitle = '';
// 14 Dec: the papers a factory buys besides plain kraft: one row each for the papers it offers as an outside or inside face
const PAPER_LEAVES = new Set(['materials.white_top_by_bf', 'materials.duplex_grey_by_bf', 'materials.duplex_white_by_bf', 'materials.duplex_grey_by_gsm', 'materials.duplex_white_by_gsm', 'materials.kraft_shades', 'materials.kraft_shade_extra', 'materials.white_top_per_kg', 'materials.duplex_per_kg', 'materials.duplex_back',
  'materials.duplex_white_back_per_kg', 'materials.duplex_grey_per_kg']);
function paperRows(idle) {
  const u = usedFaces(), offered = new Set([...(get(S.draft, 'capability.outside_faces') || []), ...(get(S.draft, 'capability.inside_faces') || []), ...u.o, ...u.i]);
  const rows = [], add = (path, label, unit) => { const f = treeField({ path, label, unit }, idle); if (f) rows.push(f); };
  for (const [k, n] of [['golden', 'Golden'], ['black', 'Black'], ['coloured', 'Coloured']])      // 20 Dec (K1): each shade offered, its own extra
    if (offered.has(k)) add(`materials.kraft_shade_extra.${k}`, `${n} kraft, extra over natural`, '+₹/kg');
  // 16 Dec (DUPLEX_KINDS_MATRIX K3, M10): each paper offered: its own ₹/kg (needed), then by BF (optional; a blank BF uses that price)
  // 17 Dec (PRICE_BASIS S1-S4): each paper's switch, One rate | By BF / By GSM; only the chosen way is shown
  const basis = (paper, name, flat, tab, unit, by) => {
    const mode = get(S.draft, `materials.price_by.${paper}`) || 'one';
    const rowsOf = () => (paper === 'white_top' ? (Object.keys(get(S.draft, 'materials.papers_stocked.white_top_bf') || {}).length ? Object.keys(get(S.draft, 'materials.papers_stocked.white_top_bf')) : Object.keys(get(S.draft, 'materials.paper_bf') || {})) : Object.keys(DUPLEX_BANDS));
    const pick = to => {
      if (to === mode) return;
      if (to !== 'one') { const one = get(S.draft, flat), t = { ...(get(S.draft, tab) || {}) };      // S4: every row starts at the one rate
        if (typeof one === 'number') for (const r of rowsOf()) if (typeof t[r] !== 'number') t[r] = one;
        setp(S.draft, tab, t); }
      setp(S.draft, `materials.price_by.${paper}`, to); saveDraft(); livePreview(); render();
    };
    rows.push(el('div', { class: 'field row basisrow', 'data-path': `materials.price_by.${paper}` }, el('div', { class: 'lrow' }, el('label', {}, `${name}: price`)),
      el('div', { class: 'seg sheetmode', role: 'group', 'aria-label': `${name}: price` }, [['one', 'One rate'], [by, by === 'bf' ? 'By BF' : 'By GSM']].map(([k, t]) =>
        el('button', { type: 'button', class: mode === k ? 'on' : '', 'aria-pressed': String(mode === k), onclick: () => pick(k) }, t)))));
    if (mode === 'one') add(flat, name, '₹/kg'); else add(tab, `${name}, ${by === 'bf' ? 'by BF' : 'by GSM'}`, unit);
  };
  if (offered.has('white_top')) basis('white_top', 'White-top kraft', 'materials.white_top_per_kg', 'materials.white_top_by_bf', 'table:white_top_bf', 'bf');
  if (offered.has('duplex_grey')) basis('duplex_grey', 'Duplex, grey back', 'materials.duplex_grey_per_kg', 'materials.duplex_grey_by_gsm', 'table:duplex_grey_gsm', 'gsm');
  if (offered.has('duplex_white')) basis('duplex_white', 'Duplex, white back', 'materials.duplex_white_back_per_kg', 'materials.duplex_white_by_gsm', 'table:duplex_white_gsm', 'gsm');
  const own = get(S.draft, 'materials.papers_stocked.prices.duplex') || {}, ownG = Object.keys(own).filter(g => own[g] != null);
  if ((offered.has('duplex_grey') || offered.has('duplex_white')) && ownG.length)        // M6: an own GSM price from before, still used until cleared
    rows.push(el('div', { class: 'field row' }, el('div', { class: 'lrow' }, el('label', {}, 'Duplex, your own GSM prices from before')),
      el('div', { class: 'chips' }, ownG.map(g => el('span', { class: 'chip' }, `${g} GSM: ₹${num(own[g])}/kg `,
        el('button', { type: 'button', class: 'linkbtn small', 'aria-label': `Clear the ${g} GSM duplex price`, onclick: () => {
          const ps = clone(get(S.draft, 'materials.papers_stocked')); delete ps.prices.duplex[g]; setp(S.draft, 'materials.papers_stocked', ps); saveDraft(); livePreview(); render();
        } }, 'Clear')))), el('p', { class: 'help' }, 'Used for both backs at that GSM, before the prices above. Clear one to use the price above.')));
  if (!rows.length) rows.push(el('p', { class: 'tnote' }, 'Only brown kraft is offered. Tick more papers under Factory → What you stock → Outside / Inside papers to price them here.'));
  return rows;
}
function treeKids(list, depth, ctx) {
  const out = [], meta = treeMeta();
  let run = [], kind = null, paperIn = false;
  const flush = () => {
    if (!run.length) return;
    if (kind === 'plain') { const kids = run.flatMap(([l, idle]) => [].concat(l.paper ? paperRows(idle) : l.qty || byQEligible(l) ? treeQty(l, idle) : treeField(l, idle))).filter(Boolean); if (kids.length) out.push(rowsGrid(kids)); }
    else if (kind === 'op') out.push(...opSheet(run));
    run = []; kind = null;
  };
  for (const c of list) {
    if (c.kind) { flush(); const e = treeNode(c, depth, ctx.anc || ctx.side); if (e) out.push(e); continue; }
    if (c.when && !shown(c.when)) continue;
    if (meta.bases.has(c.path) || c.path === 'materials.wastage.run_pct') continue;
    if (PAPER_LEAVES.has(c.path)) {
      if (!paperIn) { paperIn = true; if (kind !== 'plain') { flush(); kind = 'plain'; } run.push([{ paper: true, path: '__papers' }, ctx.anc || (ctx.side && !c.always)]); }
      continue;
    }
    const idle = ctx.anc || (ctx.side && !c.always) || insideConv(c);
    if (c.path === 'materials.wastage.setup_sheets') { flush(); out.push(wastageCells(idle)); continue; }
    const k = c.op ? 'op' : 'plain';
    if (k !== kind) { flush(); kind = k; }
    run.push([c, idle]);
  }
  flush();
  return out;
}
function tickRow(n, det, anc) {
  const row = el('label', { class: 'tickrow' + (anc ? ' idle' : '') }, el('input', { type: 'checkbox', checked: det, disabled: !!anc, 'aria-label': `${n.title}: in detail`,
    onchange: e => setNodeMode(n, e.target.checked ? 'detail' : 'simple') }), el('span', {}, 'In detail'), infoBtn(`node.${n.id}`, n.title));
  if (nodeModeOf(n, S.server?.data) !== nodeModeOf(n, S.draft)) row.classList.add('edited');
  return row;
}
function tickContent(n, depth, anc) {
  const det = nodeMode(n) === 'detail';
  const sum = treeKids(n.summary, depth + 1, { anc, side: det }), dtl = treeKids(n.detail, depth + 1, { anc, side: !det });
  const note = n.note && !n.summary.length ? el('p', { class: 'tnote' + (det ? ' idle' : '') }, n.note) : null;
  if (!sum.length && !dtl.length && !note) return null;
  return [sum.length || note ? el('div', { class: 'tside tsum' + (det ? ' off' : '') }, note, ...sum) : null,
    dtl.length ? tickRow(n, det, anc) : null,
    dtl.length ? el('div', { class: 'tside tdet' + (det ? '' : ' off') }, ...dtl) : null];
}
// groups drawn as one sheet (14 Dec): Printing and Finishing; the leaves the sheet doesn't hold follow it as plain rows
const findIn = (n, test) => { for (const c of (n.kind === 'tick' ? [...n.summary, ...n.detail] : n.children || [])) { if (test(c)) return c; const r = c.kind ? findIn(c, test) : null; if (r) return r; } return null; };
const SHEET_NODES = {                 // 15 Dec (panel matrix R2): the components drawn as one rate table
  printing: n => [printSheet(), restRows(n, CORR_PRINT_CELLS)],      // 15 Dec: rows that don't fit a column (board offset's own settings, the proof) under the table
  carton_print: n => printTable(n, 'carton', 'printing', 'step_minimums'),
  rigid_print: n => printTable(n, 'rigid', 'rigid.print', 'rigid.minimums'),
  corr_finish: n => finishTable(n, 'finishing', 'step_minimums'),
  carton_finish: n => finishTable(n, 'carton.finish', 'carton.minimums'),
  rigid_finish: n => finishTable(n, 'rigid.finish', 'rigid.minimums'),
  corr_effects: (n, d, a) => effectsTable(n, 'finishing', 'step_minimums', 'hot_foil', d, a),
  carton_effects: (n, d, a) => effectsTable(n, 'carton.finish', 'carton.minimums', 'carton_foil', d, a),
  rigid_effects: (n, d, a) => effectsTable(n, 'rigid.finish', 'rigid.minimums', 'rigid_foil', d, a),
  carton_flat: n => cutTable(n),
  carton_rotary: n => cutTable(n),
  carton_digital_cut: n => cutTable(n),
  corr_inserts: (n, d) => insertsTable(n, d || 0),
  carton_inserts: (n, d) => insertsTable(n, d || 0),
  rigid_inserts: (n, d) => insertsTable(n, d || 0),
};
function treeNode(n, depth, anc) {
  if (n.hidden || (n.when && !shown(n.when))) return null;
  const keep = grpTitle; grpTitle = n.title;
  let body;
  try {
    body = [].concat((SHEET_NODES[n.id] ? SHEET_NODES[n.id](n, depth, anc) : n.kind === 'group' ? treeKids(n.children, depth + 1, { anc, side: false }) : tickContent(n, depth, anc)) || []).filter(Boolean);
    if (n.id === 'carton_die' && glueInside()) {              // 15 Dec: Gluing covers punching: one line, and only the die stays
      const die = findIn(n, c => c.path === 'carton.die_cut.simple_die');
      body = [el('p', { class: 'tnote' }, 'Punching is inside your pasting rate (Gluing).'), die ? rowsGrid([treeField(die, false)].filter(Boolean)) : null].filter(Boolean);
    }
  } finally { grpTitle = keep; }
  if (!body.length) return null;
  const inside = n.id === 'punching' && punchInside() ? 'Punching is inside your conversion rate. Untick it under Conversion to price punching on its own. The die stays a separate line.'
    : n.id === 'joining' && joinInside() ? 'Joining is inside your conversion rate. Untick it under Conversion to price joining on its own.'
    : n.id === 'carton_die' ? 'Cartons on flute (litho-lam) use your Corrugated punching rates. Card cartons and rigid wraps are priced here.' : null;
  return el('div', { class: `tnode t${n.kind} d${Math.min(depth + 1, 3)}`, 'data-node': n.id }, el('div', { class: 'ttitle' }, n.title), inside ? el('p', { class: 'tnote' }, inside) : null, ...body);
}
// 15 Dec: "Same as Corrugated": copy another box type's rates into this one, once. They become this type's own numbers (nothing is linked), and a
// row already typed is left alone unless the factory says to replace it
const SAME_AS = {
  carton_print: [{ from: 'corrugated', label: 'Same as Corrugated', pairs: [['printing.digital_white_per_m2', 'printing.digital_card_white_per_m2'], ['printing.screen_setup', 'printing.screen_card_setup'], ['printing.screen_per_1000', 'printing.screen_card_per_1000'],
    ['step_minimums.screen', 'step_minimums.screen_card'], ['printing.digital_per_m2', 'printing.digital_card_per_m2'], ['printing.digital_setup', 'printing.digital_card_setup']] }],
  carton_finish: [{ from: 'corrugated', label: 'Same as Corrugated', pairs: [...['gloss_lam', 'matte_lam', 'soft_touch', 'thermal', 'pet_lam', 'varnish', 'uv_varnish', 'drip_off', 'uv_matte', 'food_grade']
      .map(f => [`finishing.${f}_per_m2`, `carton.finish.${f}_per_m2`]), ['finishing.lam_unit', 'carton.finish.lam_unit'], ['finishing.coat_unit', 'carton.finish.coat_unit'],
    ['step_minimums.laminate', 'carton.minimums.laminate'], ['step_minimums.varnish', 'carton.minimums.varnish']] }],
  carton_effects: [{ from: 'corrugated', label: 'Same as Corrugated', pairs: [...['spot_uv_block', 'spot_uv_unit', 'spot_uv_per_m2', 'cold_foil_block', 'cold_foil_per_1000', 'emboss_block', 'emboss_per_1000',
      'deboss_block', 'deboss_per_1000', 'metallic_ink_setup', 'metallic_ink_per_1000', 'raised_uv_block', 'raised_uv_per_1000', 'textured_block', 'textured_per_1000',
      'foil_per_1000', 'foil_block', 'foil_per_sq_in', 'foil_block_per_sq_in', 'foil_min_block'].map(f => [`finishing.${f}`, `carton.finish.${f}`]),
    ...['spot_uv', 'foil', 'emboss', 'metallic_ink'].map(f => [`step_minimums.${f}`, `carton.minimums.${f}`])] }],
  carton_packing: [{ from: 'corrugated', label: 'Same as Corrugated', pairs: [['making.packing_per_box', 'carton.packing_per_box']] }],
  carton_inserts: [{ from: 'corrugated', label: 'Same as Corrugated', pairs: [['operations.hand_assembly.per_box', 'carton.insert_fit_per_box'],
    ...['unit', 'foam', 'epe', 'eva', 'pulp', 'honeycomb'].map(k => [`bought_inserts.${k}`, `carton.bought_inserts.${k}`])] }],
  carton_die: [{ from: 'corrugated', label: 'Same as Corrugated', pairs: [['operations.die_cut.perf_per_inch', 'carton.die_cut.perf_per_inch'],
    ['operations.die_cut.segregation_per_1000', 'carton.die_cut.segregation_per_1000'], ['operations.strip.per_1000', 'carton.strip_per_1000'],['operations.die_cut.die_base', 'carton.die_cut.die_base'], ['operations.die_cut.cut_per_inch', 'carton.die_cut.cut_per_inch'],
    ['operations.die_cut.crease_per_inch', 'carton.die_cut.crease_per_inch'], ['operations.die_cut.setup', 'carton.die_cut.setup'], ['operations.die_cut.per_1000', 'carton.die_cut.per_1000'],
    ['operations.rotary_die.die_base', 'carton.rotary_die.die_base'], ['operations.rotary_die.rule_per_inch', 'carton.rotary_die.rule_per_inch'], ['operations.rotary_die.setup', 'carton.rotary_die.setup'],
    ['operations.rotary_die.per_1000', 'carton.rotary_die.per_1000'], ['operations.digital_cut.setup', 'carton.digital_cut.setup'], ['operations.digital_cut.per_sheet', 'carton.digital_cut.per_sheet']] }],
  rigid_print: [
    { from: 'corrugated', label: 'Same as Corrugated', pairs: [['printing.screen_setup', 'rigid.print.screen_card_setup'], ['printing.screen_per_1000', 'rigid.print.screen_card_per_1000'],
      ['printing.digital_per_m2', 'rigid.print.digital_card_per_m2'], ['printing.digital_setup', 'rigid.print.digital_card_setup']] },
    { from: 'carton', label: 'Same as Mono carton', pairs: [['printing.offset_quick_per_sheet', 'rigid.print.offset_quick_per_sheet'], ['printing.offset_plate', 'rigid.print.offset_plate'],
      ['printing.offset_min_1000', 'rigid.print.offset_min_1000'], ['printing.offset_makeready', 'rigid.print.offset_makeready'], ['printing.offset_per_1000', 'rigid.print.offset_per_1000'],
      ['printing.pantone_setup', 'rigid.print.pantone_setup'], ['printing.offset_extra_pass', 'rigid.print.offset_extra_pass'],
      ['printing.screen_card_setup', 'rigid.print.screen_card_setup'], ['printing.screen_card_per_1000', 'rigid.print.screen_card_per_1000'],
      ['printing.digital_card_per_m2', 'rigid.print.digital_card_per_m2'], ['printing.digital_card_setup', 'rigid.print.digital_card_setup']] }],
};
// 15 Dec (rigid v1): rigid's own Surface finish, Effects and Packing copy from Corrugated (the shared rates) or from Mono carton (its own)
const RIGID_FIN = ['gloss_lam', 'matte_lam', 'soft_touch', 'thermal', 'pet_lam', 'varnish', 'uv_varnish', 'drip_off', 'uv_matte', 'food_grade'], RIGID_EFF = ['spot_uv_block', 'spot_uv_unit', 'spot_uv_per_m2', 'cold_foil_block', 'cold_foil_per_1000', 'emboss_block', 'emboss_per_1000', 'deboss_block', 'deboss_per_1000', 'metallic_ink_setup', 'metallic_ink_per_1000', 'raised_uv_block', 'raised_uv_per_1000', 'textured_block', 'textured_per_1000', 'foil_per_1000', 'foil_block', 'foil_per_sq_in', 'foil_block_per_sq_in', 'foil_min_block'];
const finPairs = (from, to) => [...RIGID_FIN.map(f => [`${from}.${f}_per_m2`, `${to}.finish.${f}_per_m2`]), [`${from}.lam_unit`, `${to}.finish.lam_unit`], [`${from}.coat_unit`, `${to}.finish.coat_unit`]];
const minKey = (pre, k) => pre === 'shared' ? `step_minimums.${k}` : `${pre}.minimums.${k}`;
Object.assign(SAME_AS, {
  rigid_finish: [{ from: 'corrugated', label: 'Same as Corrugated', pairs: [...finPairs('finishing', 'rigid'), ...['laminate', 'varnish'].map(k => [minKey('shared', k), minKey('rigid', k)])] },
    { from: 'carton', label: 'Same as Mono carton', pairs: [...finPairs('carton.finish', 'rigid'), ...['laminate', 'varnish'].map(k => [minKey('carton', k), minKey('rigid', k)])] }],
  rigid_effects: [{ from: 'corrugated', label: 'Same as Corrugated', pairs: [...RIGID_EFF.map(f => [`finishing.${f}`, `rigid.finish.${f}`]), ...['spot_uv', 'foil', 'emboss', 'metallic_ink'].map(k => [minKey('shared', k), minKey('rigid', k)])] },
    { from: 'carton', label: 'Same as Mono carton', pairs: [...RIGID_EFF.map(f => [`carton.finish.${f}`, `rigid.finish.${f}`]), ...['spot_uv', 'foil', 'emboss', 'metallic_ink'].map(k => [minKey('carton', k), minKey('rigid', k)])] }],
  rigid_packing: [{ from: 'corrugated', label: 'Same as Corrugated', pairs: [['making.packing_per_box', 'rigid.packing_per_box']] },
    { from: 'carton', label: 'Same as Mono carton', pairs: [['carton.packing_per_box', 'rigid.packing_per_box']] }],
});
function copyBar(n) {
  const defs = (SAME_AS[n.id] || []).filter(d => quoteTabs().includes(d.from));
  if (!defs.length) return null;
  const blank = v => v == null || v === '';
  return el('div', { class: 'samebar' }, defs.map(d => el('button', { type: 'button', class: 'btn line sm', onclick: () => {
    const todo = d.pairs.filter(([src]) => !blank(get(S.draft, src)));
    if (!todo.length) { toast(`Nothing to copy: your ${d.from === 'corrugated' ? 'Corrugated' : 'Mono carton'} rates for these rows are blank.`); return; }
    const fill = todo.filter(([, dst]) => blank(get(S.draft, dst)));
    const replace = todo.length > fill.length && window.confirm(`Replace the ${todo.length - fill.length} row${todo.length - fill.length === 1 ? '' : 's'} you already typed too? OK replaces them, Cancel keeps them.`);
    const doit = replace ? todo : fill;
    for (const [src, dst] of doit) setp(S.draft, dst, clone(get(S.draft, src)));
    saveDraft(); livePreview(); render();
    toast(doit.length ? `Copied ${doit.length} rate${doit.length === 1 ? '' : 's'} from ${d.from === 'corrugated' ? 'Corrugated' : 'Mono carton'}. They are now this box type's own.` : 'Every row was already filled.');
  } }, d.label)));
}
const PRINT_NODES = { carton_print: 'mono cartons', rigid_print: 'rigid wraps' };
function treeSecBody(sec) {
  const n = sec.tree;
  if (sec.pointer) return [null, el('div', { class: 'tree wide', 'data-node': n.id }, el('p', { class: 'tnote' }, sec.pointer))];
  let kids = [].concat((SHEET_NODES[n.id] ? SHEET_NODES[n.id](n, 0, false) : n.kind === 'group' ? treeKids(n.children, 0, { anc: false, side: false }) : tickContent(n, 0, false)) || []).filter(Boolean);
  if (n.id === 'carton_die' && glueInside() && kids.length) {          // 15 Dec: Gluing covers punching: one line, and only the die stays
    const die = findIn(n, c => c.path === 'carton.die_cut.simple_die');
    kids = [el('p', { class: 'tnote' }, 'Punching is inside your pasting rate (Gluing).'), die ? rowsGrid([treeField(die, false)].filter(Boolean)) : null].filter(Boolean);
  }
  if (!kids.length && n.id === 'rigid_print' && get(S.draft, 'rigid.wrap_printed') === 'bought' && get(S.draft, 'rigid.printed_wrap_per_sheet'))   // 15 Dec (R3)
    return [null, el('div', { class: 'tree wide', 'data-node': n.id }, el('p', { class: 'tnote' },
      'Your wraps are bought printed, so no printing rates apply. Your price for a printed sheet is under Wrap paper above.'))];
  if (!kids.length && PRINT_NODES[n.id]) {          // 15 Dec: a component never drops out of its place; no method ticked says so
    return [null, el('div', { class: 'tree wide', 'data-node': n.id }, el('p', { class: 'tnote' },
      `No printing on ${PRINT_NODES[n.id]}. Tick the methods you run under Factory & capability → ${n.id === 'carton_print' ? 'Mono carton → Printing' : 'Rigid → Printing'}.`))];
  }
  if (!kids.length) return null;
  const box = el('div', { class: 'tree wide', 'data-node': n.id }, copyBar(n), ...kids);
  [...box.querySelectorAll('.formgrid.rows > .sheethead')].forEach((h, i) => { if (i && /^Item\s*Rate\s*Unit$/i.test(h.textContent.replace(/\s+/g, ' ').trim().replace(/ /g, ''))) h.remove(); });     // one header row a section
  return [null, box];      // 17 Dec (user): no second "Looks right" inside the section; the step's own "Looks right, next" is the one
}
function leafText(l) {
  const v = l.qty ? (l.base && get(S.draft, l.base) != null ? get(S.draft, l.base) : (slabList(l).filter(x => x[l.key] != null).sort((a, b) => a.min_qty - b.min_qty)[0] || {})[l.key])
    : (get(S.draft, l.path) != null && get(S.draft, l.path) !== '' ? get(S.draft, l.path) : null);
  if (v == null || typeof v === 'boolean' || typeof v === 'object') return null;
  return `${num(v)}${l.unit && l.unit !== 'bool' ? (l.unit === '%' ? '%' : ' ' + l.unit) : ''}`;
}
function treeSummary(st) {
  const n = st.sec.tree;
  if (n.kind === 'tick') {
    if (nodeMode(n) === 'detail') return 'In detail';
    const t = n.summary.filter(l => !l.kind && !(l.when && !shown(l.when))).map(leafText).filter(Boolean).slice(0, 2);
    return t.join(' · ') || n.note || 'Summary';
  }
  return genericSummary(st);
}
// A section's inputs: [intro, body], or null when none of them applies to this factory (e.g. no finishes offered).
// Essentials holds no inputs (T2): it links to the rates, which stay in their own sections.
function secBody(sec) {
  if (sec.when && !shown(sec.when)) return null;
  if (sec.tree) return treeSecBody(sec);
  if (sec.machines) return [sec.intro && !gridView() ? el('p', { class: 'muted small intro' }, sec.intro) : null, machineCards(sec.machines, sec.id)];   // 15 Dec: one machine card on every tab
  const inCarton = homeOf(sec) === 'carton' && sec.tab !== 'carton';    // flute board, litho-lam only
  const skip = new Set(inCarton ? sec.corrugated_only || [] : []);
  const handOff = sec.id === 'rigid_hand' ? (handMode() === 'labour' ? HAND_PIECE : HAND_LABOUR) : [];
  const MARG = ['carton.layout.trim_mm', 'carton.layout.gap_mm'];        // 16 Dec (OFFSET_CORRUGATED_SHEET_MATRIX M4): the gripper is the offset press's own row
  const fields = list => list.filter(f => shown(f[4]) && !skip.has(f[0]) && !handOff.includes(f[0]) && !(sec.id === 'carton_line' && MARG.slice(1).includes(f[0])))
    .map(f => { tiersOff = !!sec.ess; try { return sec.id === 'carton_line' && f[0] === MARG[0] ? cartonMargins() : fieldInput(...f); } finally { tiersOff = false; } });
  const body = sec.ess ? essLinks(sec.fields.filter(f => shown(f[4]))) : (gridView() ? rowsGrid(fields(sec.fields)) : el('div', { class: 'formgrid' }, fields(sec.fields)));

  if (sec.id === 'rigid_hand' && body.childElementCount) body.prepend(handSwitch());
  // 17 Dec (user): the in-section "Looks right: keep these typical rates" removed; the step's "Looks right, next" is the one button
  if (sec.id === 'geometry' && sec.tab === 'corrugated') {          // 16 Dec (SHEETS_MATRIX S2): the offset press is one machine; its limits live on Mono carton
    const by = get(S.draft, 'capability.print_methods_by_type.corrugated'), meths = Array.isArray(by) ? by : (get(S.draft, 'capability.print_methods') || []);
    const tabs = quoteTabs(), pr = k => { const v = get(S.draft, k); return Array.isArray(v) && Number(v[0]) > 0 && Number(v[1]) > 0 ? `${num(v[0])} × ${num(v[1])} mm` : null; };
    if (madeTypes(S.draft).includes('corrugated') && meths.includes('offset') && (tabs.includes('carton') || tabs.includes('rigid'))) {
      const g = get(S.draft, 'geometry.press_gripper_mm');
      body.append(el('div', { class: 'help sheetpressnote' }, `Offset press: largest ${pr('capability.press_max_mm') || 'not set'}, ${pr('capability.press_min_mm') ? 'smallest ' + pr('capability.press_min_mm') : 'no smallest sheet'}, gripper ${g != null && g !== '' ? num(g) + ' mm' : 'none'}. Set in Mono carton → Sheets and settings. `,
        el('button', { type: 'button', class: 'linkish small', onclick: () => go('factory', 'carton_line') }, 'Open')));
    }
  }
  if (sec.id === 'rigid_extras') {                                  // T3: a fitting set earlier is still added; say so under the one rate
    const fit = get(S.draft, 'rigid.extras.handle_fit');
    const n = body.querySelector('[data-path="rigid.extras.rope_handle_pair"]');
    if (n && typeof fit === 'number' && fit > 0) n.append(el('div', { class: 'help' }, `Plus ₹${num(fit)} a box for fitting, set earlier and still added.`));
  }
  if (sec.ops === 'rates') {
    const slotted = (sec.op_keys || []).includes('slotter');
    if (slotted && impliedOps().has('slot_crease')) { const sw = slotSwitch(); if (sw) body.append(sw); }             // D4: one combined rate | machine by machine (null: combined only; append(null) printed "null")
    const r = opsRates(slotted ? sec.op_keys.filter(k => (slotMode() === 'machines' ? k !== 'slot_crease' : !SLOT_MACH.includes(k))) : sec.op_keys);
    if (r) body.append(r);
  }
  if (sec.special === 'designs') body.append(designsBlock(sec.material));
  if (sec.special === 'dies') body.append(diesBlock());
  if (sec.special === 'wastage') body.append(wastageBlock());
  if (sec.rows) { const r = wastageRows(sec.rows); if (r) body.append(r); }
  if (sec.special === 'curve') body.append(curveBlock(sec.tab));
  if (!body.childElementCount) return null;
  // the basis note: a section the weight method skips says so before its inputs, and the price section names the basis
  const intro = get(S.draft, 'method') === 'weight' && sec.intro_weight ? sec.intro_weight : sec.intro;
  return [intro && !gridView() ? el('p', { class: 'muted small intro' }, intro) : null, body];
}

// T3: rigid hand work is priced per piece or by labour time. The mode is the engine's own rule: a day's wage set = labour time.
// Picking "Labour time" with no wage yet is held in the page until one is typed.
const HAND_PIECE = ['rigid.hand.wrap_per_shell', 'rigid.hand.corner_stay_per_shell', 'rigid.hand.assembly_per_box'];
const HAND_LABOUR = ['rigid.hand.labour_day_inr', 'rigid.hand.minutes'];
const handMode = () => (typeof get(S.draft, 'rigid.hand.labour_day_inr') === 'number' || S.rigidHandMode === 'labour' ? 'labour' : 'piece');
function handSwitch() {
  const mode = handMode();
  const pick = m => {
    if (m === mode) return;
    if (m === 'labour') S.rigidHandMode = 'labour';
    else {
      if (typeof get(S.draft, 'rigid.hand.labour_day_inr') === 'number' && !confirm("Stop using labour time? Your day's wage will be cleared.")) return;
      S.rigidHandMode = null; setp(S.draft, 'rigid.hand.labour_day_inr', null); saveDraft(); livePreview();
    }
    render();
  };
  return el('div', { class: 'wide slotswitch' }, el('div', { class: 'lrow' }, el('label', {}, 'Priced by'), infoBtn('rigid.hand.labour_day_inr', 'how you price hand work')),
    el('div', { class: 'seg', role: 'group', 'aria-label': 'How hand work is priced' },
      [['piece', 'Per-piece rates'], ['labour', 'Labour time']].map(([k, t]) =>
        el('button', { type: 'button', class: mode === k ? 'on' : '', 'aria-pressed': String(mode === k), onclick: () => pick(k) }, t))));
}

// T2 "Check these first": one row a rate (label, what it is now, Edit ›). Nothing is typed here; Edit opens the rate in its own section.
function essValue(path, unit) {
  const v = get(S.draft, path), d = dflt(path);
  const money = (x, u) => (u === '%' || u === 'sheets' || u === 'days' ? `${num(x)} ${u}`.replace(' %', '%') : `${inr(x, x % 1 ? 2 : 0)} ${(u || '').replace(/^₹\/?/, '/').replace(/^\/$/, '')}`.trim());
  if (unit === 'table:offset_slabs' && typeof get(S.draft, 'printing.offset_per_1000') === 'number') return [money(get(S.draft, 'printing.offset_per_1000'), '₹/1,000 sheets a colour'), false];
  if (typeof unit === 'string' && unit.startsWith('table:')) {
    const n = Array.isArray(v) ? v.length : v && typeof v === 'object' ? Object.values(v).filter(x => x != null && x !== '' && x.offered !== false).length : 0;
    const noun = { 'table:paper_bf': 'BF', 'table:corr_slabs': 'break', 'table:offset_slabs': 'rate' }[unit] || 'row';
    return n ? [`${n} ${noun}${n === 1 ? '' : 's'} set`, false] : ['Not set', true];
  }
  if (typeof v === 'number') return [money(v, unit), false];
  if (v == null || v === '') return typeof d === 'number' ? [`Typical ${money(d, unit)}`, true] : ['Not set', true];
  return [String(v), false];
}
function essLinks(list) {
  const fresh = !everPublished();
  const open = f => fresh && !!startOf(f[0]) && (startOf(f[0]) === 'needed' || startOf(f[0]) === 'check') && unconfirmed(f[0], get(S.draft, f[0]));
  const rank = f => (open(f) ? (startOf(f[0]) === 'needed' ? 0 : 1) : 2);                       // N4: the unanswered needed rows first, then typical ones
  if (fresh) list = [...list].sort((a, b) => rank(a) - rank(b));
  const set = list.filter(f => { const [, soft] = essValue(f[0], f[2]); return !soft && !open(f); }).length;
  return el('div', { class: 'wide esslinks' },
    el('div', { class: 'esshead muted small' }, `Check these first · ${set} of ${list.length} set`),
    list.map(f => { const [txt, soft] = essValue(f[0], f[2]); const need = open(f) && startOf(f[0]) === 'needed';
      return el('div', { class: 'essrow' + (need ? ' needrow' : '') }, el('span', { class: 'esslab' }, f[1]), el('span', { class: 'essval' + (soft || open(f) ? ' soft' : '') }, need ? 'Needed' : open(f) && /^₹|^\d/.test(txt) ? `Typical ${txt}` : txt),
        el('button', { type: 'button', class: 'linkbtn', 'aria-label': `Edit ${f[1]}`, onclick: () => jumpToPath(f[0], true) }, 'Edit ›')); }));
}

// N2: one button per section confirms every typical value in it (new factories only)
function looksRight(sec) {
  if ((S.view !== 'quote' && S.view !== 'factory') || everPublished()) return null;
  const paths = [];
  for (const f of sec.fields || []) if (shown(f[4]) && (S.cat.start || {})[f[0]] === 'check') paths.push(f[0]);
  if (sec.ops === 'rates') for (const o of S.cat.operations) if ((sec.op_keys || []).includes(o.key) && impliedOps().has(o.key) && S.draft.operations?.[o.key]?.offered)
    for (const [fk] of o.fields) { const p = `operations.${o.key}.${fk}`; if ((S.cat.start || {})[p] === 'check') paths.push(p); }
  const todo = paths.filter(p => typeof get(S.cat.rate_card_defaults, p) === 'number' && unconfirmed(p, get(S.draft, p)));
  if (!todo.length) return null;
  return el('div', { class: 'looksright wide' },
    el('button', { type: 'button', class: 'btn line sm', onclick: () => { todo.forEach(p => { setp(S.draft, p, get(S.cat.rate_card_defaults, p)); confirmPath(p); }); saveDraft(); livePreview(); render(); } }, `Looks right: keep these ${todo.length} typical rate${todo.length === 1 ? '' : 's'}`),
    el('span', { class: 'muted small' }, 'Or type your own above.'));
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
const PRINT_ORDER = { corrugated: ['flexo', 'board_offset', 'digital', 'screen', 'litholam', 'offset'], carton: ['offset', 'digital_card', 'screen', 'digital'], rigid: ['offset', 'digital_card', 'digital'] };
const MAKE_BORROW = { rigid: ['carton_cutter'], carton: ['bought_inserts'] };
const PRINT_BORROW = { corrugated: [], carton: ['screen'], rigid: ['offset', 'digital_card'] };
const ALSO_CORRUGATED = { offset: { title: 'Offset press', intro: 'Prints corrugated board offset. Set-up is paid once per order; run cost is per 1,000 sheets.' } };
const ALSO_RIGID = {
  carton_cutter: { title: 'Die-cutting, wraps', intro: 'Your die-cutter for rigid wraps. Blank uses your corrugated die-cutting rates.' },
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
  for (const k of ['done', 'cur', 'tabCur', 'more', 'changed', 'closed', 'confirmed']) if (!f[k] || typeof f[k] !== 'object') f[k] = {};
  S.flowCache = { id: S.id, f };
  return f;
}
function saveFlow() { try { localStorage.setItem(flowKey(), JSON.stringify(flow())); } catch { /* remembered for this visit only */ } }
// published before = this browser saw a publish, or what the server holds is a filled-in card: a new card has no city
// or phone yet (the API returns the full card with defaults, so box types and rates can't tell)
// N1 (13 Dec): "published before" is what the server recorded (rates_set: the factory's first publish; demos ship set). The admin
// always gives a new factory a mobile number, so the old test (a phone or a city on the profile) made every admin-created factory
// look returning on day one. An older server without the field keeps the old test.
function everPublished() {
  if (typeof S.server?.rates_set === 'boolean') return S.server.rates_set || !!flow().published;
  const sd = S.server?.data || {};
  return !!(flow().published || String(sd.profile?.city || '').trim() || String(sd.profile?.phone || '').trim());
}
const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
const dflt = p => get(S.cat.rate_card_defaults, p);
const missing = () => REQUIRED.filter(([p]) => !String(get(S.draft, p) ?? '').trim());
const noTypes = () => Array.isArray(S.draft.capability?.materials) && !S.draft.capability.materials.some(m => m === 'corrugated' || m === 'carton' || m === 'rigid');     // 16 Dec (PUBLISH_BLOCKERS B3): rigid counts
const hit = (x, p) => p === x || p.startsWith(x + '.') || x.startsWith(p + '.');
const errIn = paths => S.errPaths.some(p => paths.some(x => hit(x, p)));
const pathsDirty = paths => paths.some(p => !same(get(S.draft, p), get(S.server.data, p)));
function fmtDateLong(v) {
  const d = v ? new Date(String(v).length === 10 ? v + 'T00:00:00' : v) : null;
  return d && !Number.isNaN(d.getTime()) ? `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}` : '';
}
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
  if (sec.special === 'wastage') paths.push('materials.wastage', 'materials.wastage_pct', 'materials.print_wastage_pct', 'materials.lamination_wastage_pct');
  return { paths, vals };
}
function typicalOf(st) {
  const n = st.vals.filter(p => dflt(p) != null && same(get(S.draft, p), dflt(p)) && !isConfirmed(p)).length;     // a blank-by-default field is not a typical value      // N2: "Looks right" or a typed answer ends "typical"
  return { n, all: st.vals.length > 0 && n === st.vals.length };
}

// Every step of a view, in every group (other tabs too, for the hand-offs). Quotation: Essentials first in each
// group, the rest flagged "more"; a returning factory's mill prices are also kept in the Monthly prices view (a mirror).
// T3: Essentials was a second copy of rates that every section already edits; Quotation no longer shows it (set true to bring it back)
const QUOTE_ESSENTIALS = false;
// V4: the "Price by quantity" step repeated the live sample card's prices; its two-point check moved to the foot of that card (set true to bring the step back)
const QUOTE_CURVE = false;
// V4b: the Live sample quote card (and the price in the phone save bar) repeated what the rate rows already say (set true to bring it back)
const QUOTE_LIVE = false;
// V4b: sections that left Quotation (their saved values are kept; only the editing is hidden): freight and samples, other charges
const QUOTE_HIDDEN = new Set(['delivery', 'other', 'litholam']);
function buildSteps(view) {
  const ret = everPublished();
  const groups = ['top', ...quoteTabs(), 'common'];
  const mon = view === 'quote' && ret ? keyFields(S.cat.monthly || []) : [];
  const ess = {};
  if (view === 'quote') {
    for (const x of keyFields(S.cat.essentials || [])) if (x.f[0] !== KRAFT_PREMIUM) (ess[x.home] ||= []).push(x.f);
    // the Rigid tab lists its own rates before the offset ones it borrows (a factory with rigid but no mono cartons)
    if (ess.rigid) ess.rigid = [...ess.rigid.filter(f => essField(f[0])?.[1].tab === 'rigid'), ...ess.rigid.filter(f => essField(f[0])?.[1].tab !== 'rigid')];
  }
  // Q7: the mill prices stay in Quotation (section 1 of each tab) and are mirrored in Monthly prices; only Essentials lifts a field out
  if (ess.rigid) {                                    // T3: Essentials follows the hand-work mode
    const drop = handMode() === 'labour' ? ['rigid.hand.wrap_per_shell', 'rigid.hand.assembly_per_box'] : HAND_LABOUR;
    ess.rigid = ess.rigid.filter(f => !drop.includes(f[0]));
    if (handMode() === 'labour') for (const p of HAND_LABOUR) { const x = keyFields([p])[0]; if (x && !ess.rigid.some(f => f[0] === p)) ess.rigid.splice(Math.min(2, ess.rigid.length), 0, x.f); }
  }
  S.essSkip = new Set();      // T2: Essentials links to rates, never moves them; every rate stays in its own section
  const byId = new Map(), lists = {};
  for (const g of groups) {
    const secs = viewSecs(view).filter(s => homeOf(s) === g && !(view === 'factory' && s.id === 'make') && (QUOTE_CURVE || s.special !== 'curve') && !(view === 'quote' && QUOTE_HIDDEN.has(s.id)));
    const native = secs.filter(s => !TABBED(g) || s.tab === g);
    // offset press and printing shown in the Rigid tab (no mono cartons): titled and introduced for the wrap
    const moved = secs.filter(s => !native.includes(s)).map(s => (g === 'rigid' && ALSO_RIGID[s.id] ? { ...s, ...ALSO_RIGID[s.id] } : s));
    // T4: every tab lists the printing methods its box type uses, whichever tab owns the section; a borrowed copy has its own
    // step id and the same rate paths, and "Edit" jumps to the copy in the current tab
    const borrowed = view === 'quote' && TABBED(g) ? (PRINT_BORROW[g] || []).map(id => secById(id)).filter(s => s && homeOf(s) !== g && homeOf(s) && (!s.when || shown(s.when)) && (g !== 'corrugated' || backings().includes('flute')))
      .map(s => ({ ...s, id: `${s.id}@${g}`, tab: g, borrowedFrom: s.id, ...(g === 'rigid' && ALSO_RIGID[s.id] ? ALSO_RIGID[s.id] : g === 'corrugated' ? ALSO_CORRUGATED[s.id] || {} : {}) })) : [];
    const makeBorrowed = view === 'quote' && TABBED(g) ? (MAKE_BORROW[g] || []).map(id => secById(id)).filter(sc => sc && homeOf(sc) && homeOf(sc) !== g && (!sc.when || shown(sc.when)))
      .map(sc => ({ ...sc, id: `${sc.id}@${g}`, tab: g, borrowedFrom: sc.id, ...(g === 'rigid' ? ALSO_RIGID[sc.id] : {}) })) : [];     // T7, T8: steps another tab owns that this box type also uses
    let ordered = [...native.filter(s => !s.collapsed), ...moved.filter(s => !s.collapsed), ...borrowed,
      ...native.filter(s => s.collapsed), ...moved.filter(s => s.collapsed)];
    if (view === 'quote' && PRINT_ORDER[g]) {              // the printing steps sit together, in this order
      const baseId = s => s.borrowedFrom || s.id;
      if (g === 'rigid' && get(S.draft, 'rigid.wrap_printed') === 'bought') ordered = ordered.filter(s => !['offset', 'digital_card', 'digital'].includes(baseId(s)));   // T8: bought printed wraps skip our press rates
      const pr = PRINT_ORDER[g].map(id => ordered.find(s => baseId(s) === id)).filter(Boolean);
      if (makeBorrowed.length) { const hi = ordered.findIndex(s => s.id === (g === 'rigid' ? 'rigid_hand' : 'wastage_' + g)); ordered.splice(hi >= 0 ? hi : ordered.length, 0, ...makeBorrowed); }
      if (pr.length) { ordered = ordered.filter(s => !pr.includes(s)); const wi = ordered.findIndex(s => s.id === 'wastage_' + g); ordered.splice(wi >= 0 ? wi : ordered.length, 0, ...pr.map(s => ({ ...s, printing: true }))); }
    }
    const weightEss = g === 'corrugated' && get(S.draft, 'method') === 'weight';
    if (QUOTE_ESSENTIALS && ess[g]?.length) ordered.unshift({ id: 'ess-' + g, ess: true, view, tab: g, title: 'Essentials', fields: ess[g],
      intro: weightEss ? 'Priced by box weight: the board and corrugation rates here are not used. Printing and finishing rates still apply.'
        : 'The rates that move your price most. The sections below hold the rest.' });
    // the basis (by material or by box weight) comes before the rates it decides, Essentials included
    const pi = ordered.findIndex(s => s.id === 'price');
    if (pi > 0) ordered.unshift(ordered.splice(pi, 1)[0]);
    if (view === 'quote' && TREE_LIVE.includes(g) && S.cat.quote_tree) ordered = treeSecsFor(g);      // 13 Dec: Corrugated and the band come from the tree
    lists[g] = [];
    // 15 Dec (R5): a card that lands on a tab where another card already holds its place (carton_line on a rigid-only factory's Rigid tab)
    // is folded into that card: one "Sheets and settings", the same fields
    const folded = ordered.filter(s => s.merge_into && s.merge_into[g] && s.tab !== g);
    if (folded.length) ordered = ordered.filter(s => !folded.includes(s));
    for (const sec of ordered) {
      let body = secBody(sec);
      if (!body) continue;
      let { paths, vals } = sec.tree ? treePaths(sec) : finePaths(sec, sec.ess ? new Set() : S.essSkip);
      for (const m of folded.filter(x => x.merge_into[g] === sec.id)) {
        const mb = secBody(m);
        if (mb) mb.unshift(el('div', { class: 'mergehead wide', role: 'heading', 'aria-level': '3' }, g === 'corrugated' ? 'Offset press' : 'Press and sheets'));     // 17 Dec: the folded rows get a title
        if (mb) { body = [...body, ...mb]; const mp = finePaths(m, S.essSkip); paths = [...paths, ...mp.paths]; vals = [...vals, ...mp.vals]; }
      }
      const st = { id: sec.id, sec, group: g, title: sec.id === 'carton_line' && !quoteTabs().includes('carton') ? 'Press and sheets' : sec.title, ess: !!sec.ess, printing: !!sec.printing, body, paths, vals,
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
  if (!n) return R.view === 'factory' ? 'Looks right, next: Quotation →' : 'Looks right, ready to publish';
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
const ownerStep = (R, match) => { const all = [...R.byId.values()]; return all.find(s => !s.ess && s.group === S.tab && match(s)) || all.find(s => !s.ess && match(s)) || all.find(match); };   // T2: a rate belongs to its own section, not to Essentials
function jumpToPath(p, flash) {
  if (!flash && S.steps?.mon.some(m => m.f[0] === p)) { openMonthly(); render(); return; }
  const st = S.steps && ownerStep(S.steps, s => s.paths.includes(p));
  if (flash) S.flashPath = p;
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
  const st = ownerStep(R, s => s.paths.some(x => hit(x, p)));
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
  'operations.die_cut.per_1000': v => `die-cut ${rs(v)}/1,000`, 'finishing.gloss_lam_per_m2': v => `gloss ${rs(v)}/m²`,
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
  if (sec.tree && !['board', 'wastage_all', 'corr_finish'].includes(sec.id)) return treeSummary(st);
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
      const out = [];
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
    case 'corr_finish': {
      const fin = [['finishing.gloss_lam_per_m2', 'Gloss'], ['finishing.matte_lam_per_m2', 'matte'], ['finishing.varnish_per_m2', 'varnish'],
        ['finishing.spot_uv_per_m2', 'spot UV']].filter(([p]) => has(p)).map(([p, n]) => `${n} ${rs(get(d, p))}`);
      return fin.length ? `${fin.join(' · ')} /m²` : genericSummary(st);
    }
    case 'rigid_board': return has('rigid.greyboard') ? ESS_SHORT['rigid.greyboard'](get(d, 'rigid.greyboard')) || genericSummary(st) : genericSummary(st);
    case 'rigid_wrap': return has('rigid.wraps') ? ESS_SHORT['rigid.wraps'](get(d, 'rigid.wraps')) || genericSummary(st) : genericSummary(st);
    case 'wastage_all': return get(d, 'materials.wastage.mode') === 'stage' ? 'A % for each stage' : get(d, 'materials.wastage.mode') === 'cost' ? `${num(get(d, 'materials.wastage.cost_pct'))}% of the box cost`
      : get(d, 'materials.wastage.mode') === 'flat' ? `${num(get(d, 'materials.wastage_pct'))}% on every job`
      : `Set-up sheets per job + ${num(wastageVal('run_pct', 'plain'))}% plain running`;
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
  const f = flow();
  let ts = f.changed[st.id] || 0;
  if (st.paths.includes('materials.rates_updated') || st.paths.includes('materials.paper_bf')) {
    const r = Date.parse(get(S.draft, 'materials.rates_updated') || '');
    if (r > ts) ts = r;
  }
  return ts ? `changed ${fmtDate(ts)}` : '';
}

// ---------------------------------------------------------------- one step (the brand's folded-step look)
function stepCard(R, st, state, n) {
  const f = flow(), err = errIn(st.paths), typ = typicalOf(st);
  const sum = state === 'open' ? null : state === 'locked' ? el('span', { class: 'sts' }, 'Pick what you make first')
    : el('span', { class: 'sts' }, secSummary(st));
  const meta = state === 'next' ? el('span', { class: 'stnext' }, 'Next')
    : state === 'done' && R.ret ? (changedOf(st) ? el('span', { class: 'stdate' }, changedOf(st)) : null) : null;
  const head = el('button', { type: 'button', class: 'sthead', id: 'hb-' + st.id, 'aria-expanded': String(state === 'open'),
    'aria-controls': 'sb-' + st.id, disabled: state === 'locked', onclick: () => toggleStep(st.id, head) },
  el('span', { class: 'stn' + (!err && (state === 'done' || (state === 'open' && (R.ret || f.done[st.id]))) ? ' ok' : ''), 'aria-hidden': 'true' },
    err ? '!' : state === 'done' || (state === 'open' && (R.ret || f.done[st.id])) ? '✓' : String(n)),
  el('span', { class: 'stt' }, st.title),
  TABBED(st.group) || st.group === 'common' ? el('span', { class: 'scopetag ' + st.group }, SCOPE_TAG[st.group]) : null,
  sum, meta, el('i', { class: 'dot', title: 'Unpublished changes here', 'aria-label': 'Unpublished' }),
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
  const showFoot = (!everPublished() && typicalOf(st).n > 0) || need().length > 0;       // V4: a published factory has no walk-through footer
  const body = el('div', { class: 'stbody', id: 'sb-' + st.id }, ...st.body, showFoot ? el('div', { class: 'stfoot' }, nudge, btn) : null);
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
  el('i', { class: 'dot', 'aria-label': 'Unpublished' }), el('span', { class: 'chev', 'aria-hidden': 'true' }));
  return el('div', { class: 'moregroup' + (open ? ' open' : '') + (steps.some(s => pathsDirty(s.paths)) ? ' dirty' : '')
    + (steps.some(s => errIn(s.paths)) ? ' err' : ''), id: 'more-' + g }, btn, open ? el('div', { class: 'morebody' }, nodes) : null);
}

// ---------------------------------------------------------------- "On this page" (desktop) and "Jump to" (phone)
function stepNav(R) {
  const f = flow(), openId = f.cur[R.view];
  const groups = R.groups.filter(g => g === 'top' || g === 'common' || g === S.tab).filter(g => R.lists[g].length);
  const mark = st => (errIn(st.paths) ? '!' : st.id === openId && inView(st) ? '●' : R.ret || f.done[st.id] ? '✓' : '');
  const cls = st => 'snl' + (st.id === openId ? ' on' : '') + (errIn(st.paths) ? ' err' : '') + (pathsDirty(st.paths) ? ' dirty' : '');
  const item = (label, m, c, fn) => el('li', {}, el('button', { type: 'button', class: c, onclick: fn },
    el('span', { class: 'snm', 'aria-hidden': 'true' }, m), el('span', { class: 'snt' }, label), el('i', { class: 'dot', 'aria-hidden': 'true' })));
  const gname = g => GROUP_TITLE[g] || TAB_LABEL[g];
  const nav = el('nav', { class: 'stepnav', 'aria-label': 'On this page' }, el('div', { class: 'snh' }, 'On this page'),
    groups.map(g => {
      const main = R.lists[g].filter(s => !s.more), more = R.lists[g].filter(s => s.more);
      return el('div', { class: 'sng ' + (g === 'top' ? 'fac' : g) }, el('div', { class: 'sngl' }, gname(g)), el('ol', {},
        main.map(st => item(st.title, mark(st), cls(st), () => jumpTo(st.id))),
        more.length ? item(`More rates (${more.length})`, more.some(s => errIn(s.paths)) ? '!' : more.some(s => s.id === openId) ? '●' : '▸',
          'snl' + (more.some(s => pathsDirty(s.paths)) ? ' dirty' : '') + (more.some(s => errIn(s.paths)) ? ' err' : ''), () => {
            f.more[`${R.view}:${g}`] = true; saveFlow(); S.scrollTo = 'more-' + g; render();
          }) : null));
    }));
  const pre = st => { const m = mark(st); return (m ? m + ' ' : '') + st.title + (pathsDirty(st.paths) ? ' •' : ''); };
  const select = el('label', { class: 'jumpsel' }, el('span', { class: 'muted small' }, 'Jump to'),
    el('select', { onchange: e => { const v = e.target.value; e.target.value = ''; if (v) jumpTo(v); } },
      el('option', { value: '' }, 'Choose a section'),
      groups.map(g => el('optgroup', { label: gname(g) }, R.lists[g].map(st => el('option', { value: st.id }, (st.more ? 'More · ' : '') + pre(st)))))));
  return [nav, select];
}

// ---------------------------------------------------------------- returning factory: what needs attention
function attention(R) {
  const items = [];
  const seen = new Set();
  for (const p of S.errPaths) {
    const st = ownerStep(R, s => s.paths.some(x => hit(x, p)));
    const key = st ? st.id : p;
    if (seen.has(key)) continue;
    seen.add(key);
    const n = S.errPaths.filter(b => st ? st.paths.some(x => hit(x, b)) : b === p).length;
    items.push([`${st ? st.title : p}: ${n} to fix`, () => (st ? jumpTo(st.id) : (S.focusErr = true, render())), 'err']);
  }
  for (const [, l] of missing()) items.push([`${l} is empty`, () => (R.view === 'factory' ? jumpTo('profile') : go('factory', 'profile')), 'need']);
  if (R.view === 'quote') {
    for (const g of R.groups) {
      const st = R.byId.get('ess-' + g);
      if (st && typicalOf(st).all) items.push([`${SCOPE_TAG[g]} essentials still Typical`, () => jumpTo(st.id), 'typ']);
    }
    if (monthlyOn() && pathsDirty(monthlyPaths())) items.push(['Monthly prices unpublished', () => { openMonthly(); render(); }, 'dirty']);
  }
  for (const g of R.groups) for (const st of R.lists[g]) {
    if (!st.ess && pathsDirty(st.paths)) items.push([`${TABBED(g) ? TAB_LABEL[g] + ' · ' : ''}${st.title} unpublished`, () => jumpTo(st.id), 'dirty']);
  }
  if (!items.length) return el('p', { class: 'attn ok' }, `Everything is set. Last published ${fmtDate(S.server.updated) || 'earlier'}.`);
  const shownItems = items.slice(0, 4);
  return el('p', { class: 'attn' }, el('b', {}, `What needs attention (${items.length}): `),
    shownItems.map(([t, fn, k], i) => [i ? ' · ' : '', el('button', { type: 'button', class: 'linkish attnitem ' + k, onclick: fn }, t)]),
    items.length > 4 ? ` · +${items.length - 4} more` : '', ' ›');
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
// the Monthly prices view: a top-level view beside Quotation, so the monthly variables sit apart from the box-type tabs
function monthlyView() {
  const R = S.steps = buildSteps('quote');
  const wrap = el('div', { class: 'monthlyview' });
  const last = fmtDate(get(S.draft, 'materials.rates_updated')) || fmtDate(flow().changed.monthly);
  wrap.append(...[el('div', { class: 'vhead' }, el('h1', {}, 'Monthly prices'), last ? el('span', { class: 'tag' }, `Last changed ${last}`) : null),
    monthlyCard(R) || el('p', { class: 'muted' }, 'No monthly prices for this factory yet.'),
    savebar('monthly')].filter(Boolean));
  return wrap;
}
// the mill prices (each under its box type's scope), and what they do to the quotes
function monthlyCard(R) {
  if (!R.mon.length) return null;
  const paths = R.mon.map(m => m.f[0]);
  const card = el('section', { class: 'mupd open' + (pathsDirty(paths) ? ' dirty' : '') + (errIn(paths) ? ' err' : ''),
    id: 'mupd', 'aria-label': 'Monthly prices' });
  card.append(...R.groups.map(g => {
      const list = R.mon.filter(m => m.home === g);
      return list.length ? el('div', { class: 'mgroup' }, el('span', { class: 'scopetag ' + g }, SCOPE_TAG[g]),
        rowsGrid(list.map(m => { tiersOff = true; try { return fieldInput(...m.f); } finally { tiersOff = false; } }))) : null;
    }).filter(Boolean),
    el('div', { class: 'effect' }, el('h3', {}, 'Effect on your quotes'), el('div', { id: 'meffect' }, el('span', { class: 'muted small' }, 'Working out…'))));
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
      el('span', { class: 'ev num' }, el('b', {}, b == null ? 'can\'t make' : inr(b, 2))),
      el('span', { class: 'ed' + (d > 0.05 ? ' up' : d < -0.05 ? ' down' : '') }, deltaText(d)));
  }));
}
const monthlyEffectSoon = debounce(monthlyEffect);
// the monthly card and its publish row: the Monthly view has no savebar, so updateSavebar hands them over here
function refreshMonthly() {
  const R = S.steps, m = $('mupd');
  if (!R || !m) return;
  m.classList.toggle('dirty', pathsDirty(R.mon.map(x => x.f[0])));
}

// what the bar says: the answers still needed (a factory that has not published), a fix to make, else how many cells are edited
const LEAF_SKIP = new Set(['materials.rates_updated']);        // dated by the page itself when a mill price changes
function editedCount() {
  let n = 0;
  const walk = (a, b, path) => {
    if (LEAF_SKIP.has(path)) return;
    if (a && b && typeof a === 'object' && typeof b === 'object' && !Array.isArray(a) && !Array.isArray(b)) {
      for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) walk(a[k], b[k], path ? `${path}.${k}` : k);
    } else if (!same(a, b)) n++;
  };
  walk(S.draft, S.server?.data, '');
  return n;
}
function savebarState() {
  if (!everPublished()) return null;
  const c = editedCount();
  return c ? `${c} cell${c === 1 ? '' : 's'} edited` : isDirty() ? '1 cell edited' : 'Published';
}
function stateNodes() {
  const n = S.errPaths.length;
  if (n) return [`${n} field${n === 1 ? ' needs' : 's need'} a fix · `,
    el('button', { type: 'button', class: 'linkish', onclick: () => { S.focusErr = true; render(); } }, 'Go to first →')];
  if (!everPublished()) {
    const here = needIn(viewPart()).length, all = S.onb?.needed?.length || 0;      // 17 Dec (user): this page's own count; the other page's is named
    const next = el('button', { type: 'button', class: 'linkish', onclick: goNextNeeded }, 'Next needed');
    if (here) return [el('b', { class: 'needcount' }, `${here} needed`), ' · ', next];
    if (all) return ['Done here · ', el('b', { class: 'needcount' }, `${all} needed on ${viewPart() === 'factory' ? 'Quotation' : 'Factory & capability'}`), ' · ', next];
    return S.onb ? ['Every needed answer is in'] : [];
  }
  return [savebarState()];
}
// 17 Dec (FACTORY_SCREEN_MATRIX F11): Factory & capability and Quotation publish separately; Monthly prices is part of Quotation
const viewPart = () => (S.view === 'factory' ? 'factory' : 'quote');
const partName = part => (part === 'factory' ? 'factory' : 'prices');
const partsPublished = () => S.server?.published_parts || {};
const partDirty = part => !!(S.draft && S.server && dirtyViews()[part]);
const needIn = part => (S.onb?.needed || []).filter(n => (n.view || 'quote') === part);    // 17 Dec (user): each page counts its own answers
const factoryFirst = () => viewPart() === 'quote' && !everPublished() && !partsPublished().factory;      // prices need Factory published once
// "Publish" says what it will do: the number of cells that change
function publishNodes() {
  const part = viewPart(), c = partDirty(part) ? Math.max(1, otherPageEdits(S.draft, S.server.data, part).length) : 0;      // this page's own edits
  return [c ? `Publish ${partName(part)} (${c} change${c === 1 ? '' : 's'})` : `Publish ${partName(part)}`];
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
  const pb = bar.querySelector('[data-publish]');
  pb.disabled = !!partsPublished()[viewPart()] && !partDirty(viewPart());       // a page never published can always publish
  if (everPublished()) pb.replaceChildren(...publishNodes());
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
  if (R.ret) document.querySelector('.attn')?.replaceWith(attention(R));
  const [nav, sel] = stepNav(R);
  document.querySelector('.stepnav')?.replaceWith(nav);
  document.querySelector('.jumpsel')?.replaceWith(sel);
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
      title: errT(t) ? 'A field in this tab needs a fix' : dirtyIn(t) ? 'Unpublished changes in this tab' : null,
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
function alsoCard(tab) {
  const d = S.draft, ops = d.operations || {}, cap = d.capability || {};
  const g = p => get(d, p) ?? get(S.cat.rate_card_defaults, p);
  const r = (v, dp = 0) => inr(Number(v), dp);
  const rows = [];
  // rigid: the wrap prints on your offset press (Mono carton tab, or this tab when you make no mono cartons)
  for (const [k, name] of [['die_cut', 'Die-cutting'], ['rotary_die', 'Rotary die'], ['digital_cut', 'Digital cutting']]) {
    if (!ops[k]?.offered) continue;
    const kg = g(`operations.${k}.basis`) === 'kg';
    rows.push([name, `${r(g(`operations.${k}.setup`))} set-up · ` + (kg ? `${r(g(`operations.${k}.per_kg`), 2)}/kg`
      : k === 'digital_cut' ? `${r(g(`operations.${k}.per_sheet`), 2)}/sheet` : `${r(g(`operations.${k}.per_1000`))}/1,000 sheets`), 'cutting']);
  }
  const fin = [['gloss_lam', 'Gloss lam', 'finishing.gloss_lam_per_m2', '/m²'], ['matte_lam', 'Matte lam', 'finishing.matte_lam_per_m2', '/m²'],
    ['varnish', 'Varnish', 'finishing.varnish_per_m2', '/m²']].filter(([k]) => (cap.finishes || []).includes(k))
    .map(([, n, p, u]) => `${n} ${r(g(p), 2)}${u}`)
    .concat((cap.extras || []).includes('spot_uv') ? [`Spot UV ${r(g('finishing.spot_uv_per_m2'), 2)}/m²`] : [],
      (cap.extras || []).includes('foil') ? [`Foil ${r(g('finishing.foil_per_1000'))}/1,000`] : []);
  if (fin.length) rows.push(['Finishing', fin.join(' · '), 'corr_finish']);
  if (g('materials.wastage.mode') === 'stage') rows.push(['Wastage', 'A % for each stage', 'wastage_all']);
  else if (g('materials.wastage.mode') === 'cost') rows.push(['Wastage', `${num(g('materials.wastage.cost_pct'))}% of the box cost`, 'wastage_all']);
  else if (g('materials.wastage.mode') === 'flat') rows.push(['Wastage', `${num(g('materials.wastage_pct'))}% on every job`, 'wastage_all']);
  else {
    const pr = tab === 'carton' || tab === 'rigid' ? 'offset' : (cap.print_methods || []).includes('flexo') ? 'flexo' : 'plain';
    rows.push(['Wastage', pr === 'plain' ? `Plain run ${num(wastageVal('run_pct', 'plain'))}%`
      : `${pr === 'offset' ? 'Offset' : 'Flexo'} ${num(wastageVal('setup_sheets', `${pr}_per_colour`))} sheets/colour + ${num(wastageVal('run_pct', pr))}% run`, 'wastage']);
  }
  const own = k => (tab === 'carton' || tab === 'rigid') && g(`${tab}.${k}`) != null ? g(`${tab}.${k}`) : null;     // 15 Dec (8.4): the tab's own, else shared
  const f = Number(g(`calibration.by_type.${tab}`) ?? g('calibration.factor') ?? 1);
  rows.push(['Margin', `${num(own('margin_pct') ?? g('commercial.margin_pct'))}%${f !== 1 ? ` · calibration ×${f}` : ''}`, 'commercial']);
  rows.push(['Minimum job', r(own('min_job_value') ?? g('making.min_job_value')), 'commercial']);
  if (Number(g('making.packing_per_box'))) rows.push(['Packing', `${r(g('making.packing_per_box'), 2)}/box`, 'commercial']);
  const oc = (d.other_charges || []).filter(c => c && c.name);
  if (oc.length) rows.push(['Other charges', oc.map(c => c.name).join(', '), 'other']);
  // the jump goes to the step that holds the rate (Essentials when it moved there)
  const target = sec => (sec === 'cutting' || sec === 'commercial') && S.steps?.byId.get('ess-common') ? 'ess-common' : sec;
  const open = sec => (sec.startsWith('@') ? jumpToPath(sec.slice(1)) : jumpTo(target(sec)));
  return el('aside', { class: 'alsocard', 'aria-label': `Also in your ${TAB_LABEL[tab].toLowerCase()} price` },
    el('div', { class: 'alsohead' }, el('b', {}, `Also in your ${TAB_LABEL[tab].toLowerCase()} price`),
      el('button', { type: 'button', class: 'linkish small', onclick: () => jumpTo('common') }, 'Edit below ↓')),
    el('button', { type: 'button', class: 'alsoline', onclick: () => jumpTo('common') },
      el('b', {}, `Also in your ${TAB_LABEL[tab].toLowerCase()} price:`), ` ${rows.length} shared rates ↓`),
    el('dl', {}, rows.map(([k, v, sec]) => [el('dt', {}, el('button', { type: 'button', class: 'linkish', onclick: () => open(sec) }, k)),
      el('dd', {}, v)])));
}

function savebar(view) {
  return el('div', { class: 'savebar sticky' + (view === 'monthly' ? ' monthly' : ''), 'data-rate': '1', id: 'savebar' },
    QUOTE_LIVE ? el('button', { type: 'button', class: 'pricebar', id: 'pricebar', 'aria-label': 'Live sample quote',
      onclick: () => document.getElementById('live')?.scrollIntoView({ block: 'start', behavior: 'smooth' }) }, 'Live sample…') : null,
    el('span', { class: 'state' + (isDirty() ? ' dirty' : '') + (S.errPaths.length ? ' err' : '') }, stateNodes()),
    el('button', { type: 'button', class: 'btn ghost sm' + (isDirty() ? '' : ' hidden'), 'data-discard': '1', onclick: discard,
      'aria-label': 'Discard changes', title: 'Discard changes' },
      el('span', { class: 'dicon', 'aria-hidden': 'true' }, '↺'), el('span', { class: 'dtext' }, 'Reset')),
    el('button', { type: 'button', class: 'btn line', 'data-savedraft': '1', onclick: saveDraftServer, title: 'Keep what you typed on Snaplogo, without publishing. Open this link later to carry on.' }, 'Save draft'),
    el('button', { type: 'button', class: 'btn', 'data-publish': '1', disabled: !!partsPublished()[viewPart()] && !partDirty(viewPart()), onclick: publish },
      ...(everPublished() ? publishNodes() : [`Publish ${partName(viewPart())}`])));
}
// 17 Dec (F1): Save draft: what's typed, kept on Snaplogo without publishing, so this link opens where it stopped on any device
async function saveDraftServer() {
  try {
    await req('POST', `/api/makers/${S.id}/draft`, { data: S.draft });
    store(draftKey(), { data: S.draft, saved_at: Date.now() });
    toast('Draft saved. Open this link any time to carry on from here. Brands see nothing until you publish.');
  } catch (e) { toast(e.message || 'Could not save the draft'); }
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

function madeLine() {
  const types = madeTypes().filter(t => TAB_LABEL[t]).map(t => TAB_LABEL[t] + (t === 'carton' && backings().length
    ? ` (${backings().map(b => (b === 'card' ? 'card' : 'on flute')).join(', ')})` : ''));
  return el('p', { class: 'madeline' }, el('span', { class: 'muted' }, 'You make '), el('b', {}, types.join(' · ') || 'nothing yet'), ' · ',
    el('button', { type: 'button', class: 'linkish', onclick: () => go('factory', 'make') }, 'Change'));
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
    const firstPrint = main.findIndex(([s]) => s.printing);
    return [main.map(([, n], i) => [i === firstPrint ? el('h3', { class: 'tabsub' }, 'Printing')
      : i === firstMoved && !main[i][0].printing ? el('h3', { class: 'tabsub' }, g === 'rigid' ? 'Offset printing for the wrap' : 'Flute board for litho-lam') : null, n]),
      moreGroup(R, g, more.map(([s]) => s), more.map(([, n]) => n))];
  };
  const sheet = view === 'quote' || view === 'factory';       // T3/T5: these tabs show each fact once, so no list of their own sections, status strips or intro lines
  const [nav, jump] = sheet ? [null, null] : stepNav(R);
  const wrap = el('div');
  wrap.append(...[el('div', { class: 'vhead' }, el('h1', {}, title),
    sheet ? null : view === 'quote' ? el('span', { class: 'badge warn' }, 'Update when mill rates change') : null),
  sheet ? null : el('p', { class: 'lead' }, lead)].filter(Boolean));       // (append(null) would print "null")
  if (!sheet) { if (R.ret) wrap.append(attention(R)); else wrap.append(onbBar()); }
  const left = el('div', { class: 'secs' });
  if (jump) left.append(jump);
  if (view === 'factory') {
    const make = secBody(secById('make'));
    left.append(el('section', { class: 'band fac', 'aria-labelledby': 'bh-top' },
      el('div', { class: 'bandhead' }, el('h2', { id: 'bh-top' }, 'Your factory')),
      groupNodes('top'),
      make ? el('section', { class: 'makestrip', id: 'sec-make', 'aria-labelledby': 'h-make' },
        el('h3', { id: 'h-make' }, 'What you make'), ...make) : null));
  }
  const panel = el('div', { class: `tabpanel ${tab || ''}`, id: 'tabpanel', role: 'tabpanel', 'aria-labelledby': tab ? 'tab-' + tab : null },
    tab && !sheet ? el('p', { class: 'muted small tabintro' }, TAB_INTRO[view][tab]) : null,
    // 20 Dec (QUOTE_GAPS C2): most carton makers quote one ₹ a carton; a check against two of their prices, at the top of Mono carton
    view === 'quote' && tab === 'carton' ? el('div', { class: 'livecheck-card' }, el('span', { class: 'small' }, 'You quote one price a carton? '),
      el('button', { type: 'button', class: 'btn line sm', onclick: () => { checkPrices('carton'); } }, 'Check two of your prices against ours →')) : null,
    tab ? groupNodes(tab) : null,
    tab && !(R.lists[tab] || []).filter(x => !x.more).slice(-1).some(x => !isClosed(x.id)) ? handoff(R, tab) : null);
  left.append(el('section', { class: `band type ${tab || ''}`, 'aria-labelledby': 'bh-type' },
    el('div', { class: 'bandhead' }, el('h2', { id: 'bh-type' }, 'By box type'),
      view === 'quote' ? madeLine() : sheet ? null : el('p', { class: 'muted small' }, 'Asked for each box type you make. Switch type with the tabs.')),
    tabBar(tabs), tabs.length ? panel : null));
  const common = el('section', { class: 'band common' + (dirtyIn('common', view) ? ' dirty' : ''), id: 'sec-common', 'aria-labelledby': 'bh-common' },
    el('div', { class: 'bandhead' }, el('h2', { id: 'bh-common' }, 'For every box type',
      el('i', { class: 'dot', title: 'Unpublished changes here', 'aria-hidden': 'true' })),
    sheet ? null : el('p', { class: 'muted small' }, COMMON_INTRO[view])),
    groupNodes('common'));
  // while a shared rate has focus, the live quote shows one sample per type
  common.addEventListener('focusin', () => { if (!S.commonFocus) { S.commonFocus = true; livePreview(); } });
  common.addEventListener('focusout', () => setTimeout(() => {
    if (S.commonFocus && !common.contains(document.activeElement)) { S.commonFocus = false; livePreview(); }
  }, 0));
  left.append(common, savebar(view));
  let live = S.liveNode;
  if (QUOTE_LIVE && (!live || live.dataset.v !== view + S.id)) live = el('aside', { class: 'live panel-card', id: 'live', 'data-v': view + S.id });
  S.liveNode = QUOTE_LIVE ? live : null;
  wrap.append(el('div', { class: 'rc' + (QUOTE_LIVE ? '' : ' nolive') }, left, QUOTE_LIVE ? el('div', { class: 'rcside' }, ...[nav, live].filter(Boolean)) : null));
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
  refreshCurves();                                  // the price curves in each tab follow the same draft rates
  const host = $('live');
  if (!host) return;
  monthlyEffect();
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
      el('div', { class: 'muted small' }, 'At 1,000 boxes, using your unpublished rates.'));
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
    el('div', { class: 'big' }, 'Updates as you type, using your unpublished rates.'),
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
      el('div', { class: 'muted small' }, `One-time: ${q.selected.one_time.map(o => `${o.label} ${inr(o.inr, 0)}`).join(' · ') || 'none'}`),
      q.review.length ? el('div', { class: 'flags' }, q.review.map(c => el('div', { class: 'flag' }, c))) : null,
      el('details', { style: { marginTop: '10px' } }, el('summary', { class: 'small' }, 'Breakdown at 1,000'), quoteBreakdown(q.selected))];
      S.sampleKg = Number(q.selected.weight_kg_box) || null; refreshSlabKg();     // the corrugation slabs show ≈ kg of board for this sample
      const at = q.breaks.find(b => b.qty === 1000) || q.breaks[0];
      // unpublished rates: the change against what brands are quoted today ("₹12.31 a box +2.9%")
      const was = isDirty() ? await pricePublished(sample, at.qty) : null;
      const d = was ? pct(was, at.per_box) : null;
      const moved = d != null && Math.abs(d) >= 0.05;
      if (moved) body.splice(1, 0, el('div', { class: 'muted small pubdelta' }, `At ${num(at.qty)}: published ${inr(was, 2)} → now ${inr(at.per_box, 2)} (${deltaText(d)})`));
      if (bar) bar.replaceChildren(el('span', {}, sample.label), ' ', el('b', {}, inr(at.per_box, 2)), ' a box',
        moved ? el('span', { class: 'bdelta' + (d > 0 ? ' up' : ' down') }, deltaText(d)) : el('span', { class: 'bat' }, ` at ${num(at.qty)} ▲`));
    }
  } catch (e) {
    body = [el('div', { class: 'error-box' }, e.message)];
  }
  if (S.commonFocus && quoteTabs().length > 1) return;     // focus moved to a shared rate meanwhile
  host.replaceChildren(...head, ...body.filter(Boolean),
    // V4: moved here from the Price by quantity step. 20 Dec (QUOTE_GAPS C2): most carton makers quote one ₹ a carton, so on Mono carton the
    // check is a button that opens Quote a job with "Compare with your quote" already open
    tab === 'carton'
      ? el('div', { class: 'livecheck-card' }, el('span', { class: 'small' }, 'You quote one price a carton? '),
          el('button', { type: 'button', class: 'btn line sm', onclick: () => { checkPrices(tab); } }, 'Check two of your prices against ours →'))
      : el('button', { type: 'button', class: 'linkish small livecheck', onclick: () => { checkPrices(tab); } }, 'Check against two of your prices →'));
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
        el('div', { class: 'm' }, `${num(q.qty)} boxes · inside ${dims(f.inner_dims?.value)} · ${f.print_method?.text || ''}` +
          `${f.city?.value ? ' · ' + f.city.value : ''} · ${ago(q.created)}`),
        (q.review || []).length ? el('div', { class: 'm', style: { color: 'var(--ask)' } }, '⚠ ' + q.review.join(' · ')) : null),
      el('div', { class: 'p' }, el('b', {}, inr(q.per_box, 2)), el('div', { class: 'm' }, 'per box'), statusPill(q.status)));
  })));
  return wrap;
}

function reviewView() {
  const q = S.inbox.find(x => x.id === S.open);
  if (!q) { S.open = null; return inboxView(); }
  const b = q.brief || {}, f = b.fields || {}, eff = b.effective || {};
  const wrap = el('div');
  wrap.append(el('button', { type: 'button', class: 'btn ghost sm', onclick: () => { S.open = null; render(); } }, '← All requests'),
    el('h1', { style: { marginTop: '8px' } }, `${f.product_name?.text || f.category?.text || 'Box'} · ${num(q.qty)} boxes`),
    el('p', { class: 'lead' }, `Request ${q.brief_id} · received ${ago(q.created)}`, ' ', statusPill(q.status)));

  // left: spec card + visuals + routing
  const card = f.material?.value === 'carton' && f.backing?.value !== 'flute';     // a mono carton on card: no ply or flute
  const rows = ['style', 'inner_dims', 'product_dims', 'items_per_box', 'weight_band', 'material', 'backing', 'carton_board', 'carton_gsm', 'ply', 'flute',
    'strength', 'board_colour', 'print_method', 'print_colours', 'print_sides', 'finish', 'insert', 'quantity', 'quantity_breaks', 'city', 'pincode',
    'needed_in_days', 'outer_shipper', 'artwork', 'sample', 'notes']
    .filter(k => f[k] && !(card && ['ply', 'flute', 'strength', 'board_colour'].includes(k))).map(k => [el('dt', {}, S.cat.fields[k]), el('dd', {}, f[k].text, f[k].source === 'suggested'
      ? el('span', { class: 'badge suggested', style: { marginLeft: '6px' } }, 'suggested') : null)]);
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
    const viewer = createBoxViewer(v3);
    viewer.set({ style: eff.style, dims: b.geometry?.outer_mm || [300, 200, 100], logo: b.assets?.logo,
      colour: b.box_colour || (eff.board_colour === 'white' ? 'white' : 'kraft'), look: eff.print_look });
    renderDieline(vd, b.geometry);
  }, 0);

  // right: editable draft + actions
  let edits = { lines: null, one: null };
  const editable = TODO.includes(q.status);
  const lead = el('input', { type: 'number', value: q.lead_days, min: 1, 'aria-label': 'Lead time in days', style: { maxWidth: '90px' } });
  const note = el('textarea', { rows: 2, placeholder: 'Note to the brand (optional), e.g. "Board upgraded to 5-ply for this size"' });
  const reason = el('select', {}, ['Quantity too small', 'No capacity right now', 'Cannot make this spec', 'Price would be too high', 'Other']
    .map(r => el('option', {}, r)));
  const doAct = async (action) => {
    const body = { action, note: note.value.trim() || undefined };
    if (action === 'adjust') Object.assign(body, { lines: edits.lines, one_time: edits.one, lead_days: Number(lead.value) });
    if (action === 'decline') body.reason = reason.value;
    try { await api.quoteAction(q.id, body); toast(action === 'decline' ? 'Declined' : 'Sent to the brand'); }
    catch (e) { toast(e.message); if (e.status === 409) { S.open = null; await refreshInbox(false); render(); } return; }
    S.open = null; await refreshInbox(false); render();
  };
  const changed = () => {
    const orig = q.lines.map(l => l.per_box).join() + q.one_time.map(o => o.inr).join() + q.lead_days;
    const now = (edits.lines ? q.lines.map(l => edits.lines[l.key]).join() : q.lines.map(l => l.per_box).join()) +
      (edits.one ? q.one_time.map(o => edits.one[o.key]).join() : q.one_time.map(o => o.inr).join()) + lead.value;
    return orig !== now;
  };
  let pb = q.per_box;
  const sendBtn = el('button', { type: 'button', class: 'btn lg', onclick: () => doAct(changed() ? 'adjust' : 'approve') });
  const label = () => { sendBtn.textContent = changed() ? `Send adjusted price ${inr(pb, 2)}` : `Approve and send ${inr(pb, 2)}`; };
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
// "Compare with your quote" sits under the price: "This quote only" (adjust_pct, outputs only, never rates) or
// "Apply as calibration" (this box type's calibration.by_type factor, with a confirm; 15 Dec, PANEL_MATRIX 8.4). The form is kept per
// factory in this browser; the lead text and photos stay in memory only.
const TEST_SIZE = { corrugated: [250, 180, 80, 1000], carton: [60, 60, 150, 2000], rigid: [200, 150, 60, 500] };
const MAGNET_BOXES = new Set(['R-BOOK', 'R-FOLD', 'R-DOOR']);      // rigid boxes with a hinged flap or doors for magnets
const closureFits = design => c => !['magnet', 'magnet_ribbon'].includes(c) || MAGNET_BOXES.has(design);      // 22 Dec (A3c): the engine fits a magnet pair or the pair with ribbon only in a hinged flap (RIGID_FLAP)
const TEST_FIRST = { corrugated: ['0427', '0201'], carton: ['TUCK', '0427'], rigid: ['R-LID', 'R-BOOK'] };
const TEST_STYLES = { corrugated: ['mailer', 'rsc', 'tuck_end', 'crash_lock', 'hsc', 'fol', 'telescope', 'tray', 'sleeve'],
  carton: ['tuck_end', 'crash_lock', 'sleeve', 'tray', 'mailer', 'telescope'] };
const testKey = () => `snaplogo.maker.test.${S.id}`;
const saveTests = () => store(testKey(), S.tests);
// 15 Dec (PANEL_MATRIX 8.4, O3): calibration is a factor per box type; a type without its own uses the one saved for the whole factory
const testFactor = () => { const f = Number(get(S.draft, `calibration.by_type.${S.testType}`) ?? get(S.draft, 'calibration.factor') ?? 1); return Number.isFinite(f) && f > 0 ? f : 1; };
const gapPct = (a, b) => (a - b) / b * 100;
const signed = (x, d = 1) => `${x >= 0 ? '+' : '−'}${Math.abs(x).toFixed(d)}%`;
const MM_IN = 25.4;
// UNITS_MATRIX D4: the working stays in mm (its sums must add up); a size result gets inches in brackets: "309 mm (12.17 in)"
function withInches(t) {
  const m = String(t ?? '').match(/^([\d.,]+(?: × [\d.,]+)*) mm(.*)$/);
  if (!m) return t;
  const ins = m[1].split(' × ').map(x => { const n = Number(x.replace(/,/g, '')) / MM_IN; return +n.toFixed(n < 0.1 ? 3 : 2); });      // 22 Dec (No. 30): a board thickness (0.4 mm = 0.016 in) needs a third decimal
  return `${m[1]} mm (${ins.join(' × ')} in)${m[2]}`;
}
// UNITS_MATRIX: the size as the factory typed it, while it still matches the mm in the form (any other change drops it)
function testTyped(t) {
  const ty = t && t.typed;
  if (!ty || !['in', 'mm'].includes(ty.unit) || (ty.values || []).length !== 3) return null;
  const k = ty.unit === 'in' ? MM_IN : 1;
  return ['l', 'w', 'h'].every((x, i) => t[x] !== '' && t[x] != null && Math.abs(Number(ty.values[i]) * k - Number(t[x])) < 1e-3)
    ? { values: ty.values.map(Number), unit: ty.unit } : null;
}

// the job on screen beyond the form: the lead, its read (amber keys, Undo), the per-quote adjustment, outputs
const Q = { lead: '', photos: [], amber: new Set(), undo: null, read: null, busy: false, api: null, adjust: 0, applied: null, rec: null, lang: 'en-IN',
  text: '', seq: 0, cmpOpen: false, jobs: undefined, from: null, prefilled: {} };
function resetQuote(keepPrefill = true) {
  try { Q.rec?.stop(); } catch { /* not listening */ }
  Object.assign(Q, { lead: '', photos: [], amber: new Set(), undo: null, read: null, busy: false, adjust: 0, applied: null, text: '', cmpOpen: false, from: null,
    jobId: null, jobName: '', jobPhone: '', rec: null });
  if (!keepPrefill) Q.prefilled = {};
}

async function loadTestOpts() {
  const sig = JSON.stringify([S.id, S.draft.capability, S.draft.carton?.boards, S.draft.materials?.grades, S.draft.rigid?.greyboard, S.draft.rigid?.wraps, S.draft.rigid?.kappa, S.draft.rigid?.inside]);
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
  for (const k of ['pincode', 'city', 'needed_in_days', 'sample', 'artwork', 'foil_sq_in']) t[k] ??= '';
  t.yours ||= {}; t.oneYours ||= {}; t.extras ||= []; t.features ||= []; t.unit = t.unit === 'mm' ? 'mm' : 'in';     // UNITS_MATRIX D3: inches by default
  if (type === 'carton') t.backing = keep(t.backing, to.backings, to.backings[0] || 'card');      // 16 Dec (B6): never a hidden "on flute"
  const ds = testDesigns(type, t), codes = ds.map(d => d.code);
  if (codes.length) t.design = keep(t.design, codes, TEST_FIRST[type].find(c => codes.includes(c)) || codes[0]);
  else { t.design = null; t.style = keep(t.style, TEST_STYLES[type] || ['telescope']); }
  const base = t.design ? ds.find(d => d.code === t.design).base : t.style;
  if (type === 'rigid') {
    t.greyboard_mm = to.greyboards.includes(Number(t.greyboard_mm)) ? Number(t.greyboard_mm) : greyDefault(to.greyboards, [t.l, t.w, t.h]);
    t.wrap = keep(t.wrap, to.wraps, to.wraps.includes('art') ? 'art' : to.wraps[0]);
    const clos = to.closures.filter(closureFits(t.design));
    t.closure = keep(t.closure, clos, keep({ 'R-BOOK': 'magnet', 'R-FOLD': 'magnet', 'R-DOOR': 'magnet', 'R-DRAW': 'ribbon' }[t.design] || 'none', clos, 'none'));
    t.insert = keep(t.insert, to.inserts, 'none');
    t.board_kind = keep(t.board_kind, to.board_kinds || ['greyboard'], 'greyboard');
    if (!Number.isInteger(t.board_grade) || !boardGrades(to, t).some(b => b.i === t.board_grade)) delete t.board_grade;      // RIGID_BOARDS_MATRIX R5: only a grade of this kind and thickness
    t.inside_wrap = keep(t.inside_wrap, to.insides || ['none'], 'none');
    t.prints = to.prints;
  } else {
    const b = to.boards[base] || Object.values(to.boards)[0] || { plies: [3], flutes: { 3: ['E'] }, grades: ['standard'], colours: ['kraft'] };
    const plies = type === 'carton' ? [3] : (b.plies.length ? b.plies : [3]);
    t.ply = Number(keep(t.ply, plies, plies[0]));
    const fl = b.flutes[t.ply] || b.flutes[String(t.ply)] || [];
    t.flute = keep(t.flute, fl, fl[0] || null);
    t.strength = keep(t.strength, [...to.grades.map(g => g.key), ...(S.testOpts.job_grade ? [S.testOpts.job_grade] : [])], 'standard');   // 16 Dec: + a custom grade
    if (t.strength === S.testOpts.job_grade) t.custom_grade = jobGradeFill(t, to);
    t.board_colour = keep(t.board_colour, to.colours, 'kraft');
    t.kraft_shade = keep(t.kraft_shade, to.shades || ['natural'], 'natural');   // corrugated only; natural = BF price
    if (type === 'corrugated') {
      t.inside_colour = to.white_inside && t.inside_colour === 'white' ? 'white' : 'brown';
      t.outside_face = keep(t.outside_face, to.outside_faces || ['kraft'], 'kraft');          // 14 Dec: the paper on each face
      t.inside_face = keep(t.inside_face, to.inside_faces || ['kraft'], 'kraft');
      syncFaces(t);
    }
    t.insert = keep(t.insert, to.inserts, 'none');
    if (type === 'carton') {
      const cbs = to.carton_boards;
      t.carton_board = keep(t.carton_board, cbs.map(c => c.key), cbs[0]?.key);
      const gs = cbs.find(c => c.key === t.carton_board)?.gsm || [];
      t.carton_gsm = Number(keep(t.carton_gsm, gs, gs.includes(300) ? 300 : gs[0]));
      t.prints = to.prints_by_backing[t.backing] || ['offset'];
    } else t.prints = to.prints;
    t._flutes = fl; t._plies = plies;
  }
  const noColour = o.max_colours === 0 && t.prints.includes('none');      // S11: "Colours at most 0" opens on No print
  t.print_method = keep(t.print_method, t.prints, noColour ? 'none' : t.prints.find(p => p !== 'none') || 'none');
  const posN = v => (typeof v === 'number' && v > 0) ? v : null;      // 22 Dec (No. 20): colours at most for this box type and print method, as the Factory page sets them
  const typeCol = posN(Number(get(S.draft, type === 'carton' ? 'carton.max_colours' : type === 'rigid' ? 'rigid.max_colours' : 'capability.max_colours'))) ?? o.max_colours;
  const methCol = posN(Number(get(S.draft, `capability.max_colours_by_method.${type}.${t.print_method}`))) ?? typeCol;
  t._maxCol = t.print_method === 'digital' ? 4 : Math.max(1, Math.min(9, methCol || 4));
  if (t.print_method === 'none') t.print_colours = 0;
  else t.print_colours = Math.min(t._maxCol, Math.max(1, Number(t.print_colours) || (type === 'corrugated' ? 1 : 4)));
  t.finish = keep(t.finish, o.finishes, 'none');
  t.extras = t.extras.filter(x => o.extras.includes(x));
  t.pantone = !!t.pantone;
  return t;
}

function parseBreaks(text, q) {
  const v = String(text || '').split(/[^\d]+/).map(Number).filter(n => n >= 10 && n <= 1e6);
  return v.length ? [...new Set([q, ...v])].sort((a, b) => a - b).slice(0, 5) : null;
}

// which of the order-level extras apply to this job: Pantone needs flexo or offset ink; foil area needs foil on a rigid or card carton
function orderCan(t) {
  const type = S.testType;
  return { pantone: t.print_method === 'flexo' || t.print_method === 'offset',
    foil: (t.extras || []).includes('foil') && (type === 'rigid' || (type === 'carton' && t.backing === 'card')) };
}

// the brief sent to the server: every field a brand brief carries for this box type
function testFields() {
  const type = S.testType, t = S.tests[type];
  const f = { material: type, inner_dims: [t.l, t.w, t.h].map(Number), quantity: Number(t.quantity), design_status: 'new',
    print_method: t.print_method, print_colours: t.print_method === 'none' ? 0 : t.print_colours,
    print_sides: t.print_sides, coverage: t.coverage, finish: t.finish, extras: t.extras };
  if (t.design) f.design = t.design; else f.style = t.style;
  const ty = testTyped(t);
  if (ty) f.inner_dims_typed = ty;                 // UNITS_MATRIX: the size as typed; the server converts it once, exactly
  if (orderCan(t).pantone && t.pantone) f.pantone = true;
  if (t.pincode) f.pincode = String(t.pincode); else if (t.city) f.city = String(t.city);
  if (t.needed_in_days !== '' && t.needed_in_days != null && Number(t.needed_in_days) >= 0) f.needed_in_days = Number(t.needed_in_days);
  if (t.sample) f.sample = t.sample;
  if (t.artwork) f.artwork = t.artwork;
  if (orderCan(t).foil && Number(t.foil_sq_in) > 0) f.foil_sq_in = Number(t.foil_sq_in);
  const br = parseBreaks(t.breaks, f.quantity);
  if (br) f.quantity_breaks = br;
  if (t.sheet_override) f.sheet_override = t.sheet_override;      // the sheet and ups set for this quote (P3; UPS_EDIT_MATRIX: every box type)
  if (typeof t.die_inr === 'number') f.die_inr = t.die_inr;           // 17 Dec (QUOTE_JOB_CHARGES J3 / J4): this job's die and insert
  if (typeof t.plates_inr === 'number') f.plates_inr = t.plates_inr;   // 17 Dec: plates too
  if (typeof t.insert_per_box === 'number' && t.insert && t.insert !== 'none') f.insert_per_box = t.insert_per_box;
  if (typeof t.packing_per_box === 'number') f.packing_per_box = t.packing_per_box;      // 19 Dec (PACKING_PER_JOB P1 / P2): this job's packing
  if (typeof t.shipper_inr === 'number' && t.per_shipper >= 1) f.shipper = { inr: t.shipper_inr, per: Math.round(t.per_shipper) };
  if (t.leftover_charged === false && type !== 'rigid') f.leftover_charged = false;      // 16 Dec: the leftover sheet not charged, this quote
  if (type === 'rigid') {
    Object.assign(f, { greyboard_mm: t.greyboard_mm, wrap: t.wrap, closure: t.closure, insert: t.insert });
    const wg = ((S.testOpts || {}).rigid?.wrap_gsms || {})[t.wrap];              // 17 Dec (RIGID_WRAPS W4 / M1)
    if (wg && wg.includes(Number(t.wrap_gsm))) f.wrap_gsm = Number(t.wrap_gsm);
    if (t.closure === 'magnet' && Number(t.magnet_pairs) >= 1 && Number(t.magnet_pairs) <= 6) f.magnet_pairs = Math.round(Number(t.magnet_pairs));
    if (MAGNET_BOXES.has(t.design) && t.cover_overhang && Object.keys(t.cover_overhang).length) f.cover_overhang = { ...t.cover_overhang };      // O2: this job only
    if (t.board_kind && t.board_kind !== 'greyboard') f.board_kind = t.board_kind;
    if (Number.isInteger(t.board_grade)) f.board_grade = t.board_grade;
    if (t.inside_wrap && t.inside_wrap !== 'none') f.inside_wrap = t.inside_wrap;
    return f;
  }
  Object.assign(f, { insert: t.insert, items_per_box: Number(t.items_per_box) || 1, features: t.features });
  if (type === 'carton') f.backing = t.backing;
  if (type === 'carton') Object.assign(f, { carton_board: t.carton_board, carton_gsm: t.carton_gsm });      // 16 Dec (M3): on flute too
  if (type === 'carton' && t.backing === 'card') return f;              // a card carton has no flute board; on flute goes on to its ply, flute and grade
  Object.assign(f, { ply: t.ply, strength: t.strength });
  if (t.strength === S.testOpts.job_grade && t.custom_grade) f.custom_grade = JSON.parse(JSON.stringify(t.custom_grade));   // CUSTOM_GRADE_MATRIX Q2
  if (t.flute) f.flute = t.flute;
  if (type === 'corrugated') f.board_colour = t.board_colour;
  if (type === 'corrugated' && t.inside_colour === 'white') f.inside_colour = 'white';
  if (type === 'corrugated' && t.outside_face) { f.outside_face = t.outside_face; f.inside_face = t.inside_face; }
  for (const [k, face] of [['top_liner', t.outside_face], ['inner_liner', t.inside_face]]) {      // 17 Dec (TOP_PAPERS G7)
    const v = t[k];
    if (type === 'corrugated' && v && v.face === face && (typeof v.gsm === 'number' || typeof v.bf === 'number'))
      f[k] = Object.fromEntries(['gsm', 'bf'].filter(x => typeof v[x] === 'number').map(x => [x, v[x]]));
  }
  if (type === 'corrugated' && t.board_colour !== 'white' && t.kraft_shade && t.kraft_shade !== 'natural') f.kraft_shade = t.kraft_shade;
  return f;
}
const sizeOk = t => [t.l, t.w, t.h].every(v => Number(v) > 0) && Number(t.quantity) >= 10;

// ---- fields (a lead read or a saved job) into the form. Returns the form keys it set (the amber ones) and notes.
// Keys follow POST …/test (BUILD.md contract); inner_dims → size, quantity_breaks → breaks, material → type.
const FORM_KEYS = ['design', 'style', 'quantity', 'ply', 'flute', 'strength', 'board_colour', 'kraft_shade', 'outside_face', 'inside_face', 'print_method', 'print_colours', 'print_sides',
  'coverage', 'finish', 'extras', 'insert', 'items_per_box', 'features', 'design_status', 'backing', 'carton_board', 'carton_gsm',
  'greyboard_mm', 'board_grade', 'wrap', 'wrap_gsm', 'magnet_pairs', 'closure', 'pantone', 'foil_sq_in', 'inside_colour', 'board_kind', 'inside_wrap', 'pincode', 'city', 'needed_in_days', 'sample', 'artwork'];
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
    [t.l, t.w, t.h] = f.inner_dims.map(Number);                          // UNITS_MATRIX U2: exact
    if (f.dims_unit === 'in' || f.units === 'in') t.unit = 'in';
    const ty = f.inner_dims_typed;
    if (ty && (ty.unit === 'in' || ty.unit === 'mm') && (ty.values || []).length === 3) { t.typed = { values: ty.values.map(Number), unit: ty.unit }; t.unit = ty.unit; }
    else t.typed = null;
    set.add('size');
  }
  for (const k of FORM_KEYS) if (f[k] != null && f[k] !== '') { want[k] = f[k]; t[k] = Array.isArray(f[k]) ? f[k].slice() : f[k]; }
  if (f.custom_grade && typeof f.custom_grade === 'object') t.custom_grade = JSON.parse(JSON.stringify(f.custom_grade));      // Q11: a saved job's custom grade
  if (f.leftover_charged === false) t.leftover_charged = false; else delete t.leftover_charged;        // a saved job's leftover tick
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
    else notes.push(`Lead says ${String(k).replace(/_/g, ' ')} ${Array.isArray(v) ? v.join(', ') : v}; you don't offer that, so it is ${Array.isArray(got) ? got.join(', ') || 'none' : got ?? 'none'}.`);
  }
  if (set.has('pincode') || set.has('city')) set.add('deliver');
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
// 21 Dec (critic R3-M2): a "check your prices" button names the box type; the first visit's last-job prefill must not swap it
function checkPrices(type, open = true) { S.testType = type; S.testAsk = type; if (open) Q.cmpOpen = true; go('test'); }
async function prefillFromJobs() {
  const ask = S.testAsk; S.testAsk = null;
  if (Q.prefilled[S.id]) return false;
  Q.prefilled[S.id] = true;
  if (Object.keys(S.tests || {}).length) return false;
  try {
    const r = await req('GET', `/api/makers/${S.id}/jobs`);
    const j = (r?.jobs || [])[0];
    if (!j) return false;
    const full = j.form ? j : await req('GET', `/api/makers/${S.id}/jobs/${j.id}`);
    if (!full?.form) return false;
    if (ask && (full.form.material || full.form.type) && (full.form.material || full.form.type) !== ask) return false;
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
    Q.jobId = full.id || null; Q.jobName = full.name || ''; Q.jobPhone = full.customer_phone || '';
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
  const sig = JSON.stringify([S.id, S.draft.capability, S.draft.carton?.boards, S.draft.materials?.grades, S.draft.rigid?.greyboard, S.draft.rigid?.wraps, S.draft.rigid?.kappa, S.draft.rigid?.inside]);
  if (sig !== S.testOptsSig) { S.testOpts = null; return testView(); }
  if (!S.testOpts.types.length) return wrap.append(el('div', { class: 'panel-card empty' }, 'Tick the box types you make under Factory & capability first.')), wrap;
  const t = testState();
  head.append(el('div', { class: 'qjtools' }, jobsMenu(), el('button', { type: 'button', class: 'btn line sm', onclick: newJob }, '+ New')));
  const f = testFactor();
  wrap.append(...[
    f !== 1 ? el('div', { class: 'tcalband' }, el('span', {}, el('b', {}, `Calibration ×${f.toFixed(3)} is on. `),
      `All your prices are ${f > 1 ? 'up' : 'down'} ${Math.abs((f - 1) * 100).toFixed(1)}%.`),
      el('button', { type: 'button', class: 'btn line sm', onclick: () => resetFactor() }, 'Reset to ×1')) : null,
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
  const ta = el('textarea', { rows: 3, class: 'qjta', placeholder: 'Paste the lead\'s message, or add a photo', 'aria-label': 'Lead message',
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
  const vfile = el('input', { type: 'file', accept: 'video/*,.mp4,.mov,.m4v,.webm,.3gp', hidden: true,
    onchange: async e => {
      const fl = e.target.files[0];
      e.target.value = '';
      if (!fl || Q.photos.length >= 3) return;
      toast('Reading your video…');
      try { Q.photos.push(await readVideo(fl, 1280)); } catch (err) { toast(err.message); }
      redrawLead();
    } });
  const thumbs = Q.photos.length ? el('div', { class: 'qjthumbs' }, Q.photos.map((p, i) => el('div', { class: 'qjthumb' + (p.video ? ' vid' : '') },
    el('img', { src: p.data_url, alt: `${p.video ? 'Video' : 'Photo'} ${i + 1}` }),
    el('button', { type: 'button', 'aria-label': `Remove photo ${i + 1}`, onclick: () => { Q.photos.splice(i, 1); redrawLead(); } }, '×')))) : null;
  const photoBtn = el('button', { type: 'button', class: 'btn line sm qjphoto', disabled: Q.photos.length >= 3, onclick: () => file.click(),
    title: 'A photo gives style and print, not size.' }, '📷 Photo', Q.photos.length ? ` ${Q.photos.length}/3` : '');
  const videoBtn = el('button', { type: 'button', class: 'btn line sm qjphoto', disabled: Q.photos.length >= 3, onclick: () => vfile.click(),
    title: 'Four frames are read here; the video is not uploaded.' }, '▶ Video');
  const speakBtns = SPEECH ? [el('button', { type: 'button', class: 'btn line sm qjspeak' + (Q.rec ? ' on' : ''), 'aria-pressed': Q.rec ? 'true' : 'false', onclick: toggleSpeak },
    Q.rec ? '■ Stop' : '🎤 Speak'),
  el('button', { type: 'button', class: 'linkish small qjlang', disabled: !!Q.rec, 'aria-label': 'Speech language', onclick: () => { Q.lang = Q.lang === 'hi-IN' ? 'en-IN' : 'hi-IN'; redrawLead(); } },
    Q.lang === 'hi-IN' ? 'हि' : 'EN')] : [];
  const readBtn = el('button', { type: 'button', class: 'btn sm', disabled: Q.busy, onclick: () => readLead(false) }, Q.busy ? 'Reading…' : 'Read lead');
  return el('div', { class: 'panel-card qjlead', id: 'qjlead' },
    el('div', { class: 'lrow' }, el('label', {}, 'Paste lead'), infoBtn('test.lead', 'Paste lead')),
    ta, thumbs,
    el('div', { class: 'qjleadbar' }, photoBtn, infoBtn('test.photo', 'Photo'), file, videoBtn, infoBtn('test.video', 'Video'), vfile,
      ...speakBtns, SPEECH ? infoBtn('test.speak', 'Speak') : null,
      Q.photos.length ? el('span', { class: 'muted small qjhint' }, 'A photo or video gives style and print, not size.') : null,
      el('span', { class: 'grow' }), readBtn),
    leadStatus());
}
const SPEECH = typeof window !== 'undefined' ? (window.SpeechRecognition || window.webkitSpeechRecognition) : null;   // hidden where the browser can't listen
function toggleSpeak() {
  if (Q.rec) { try { Q.rec.stop(); } catch { /* already stopped */ } return; }
  const r = new SPEECH();
  r.lang = Q.lang || 'en-IN'; r.continuous = true; r.interimResults = false;
  r.onresult = e => {
    for (let i = e.resultIndex; i < e.results.length; i++) {
      if (e.results[i].isFinal) Q.lead = ((Q.lead ? Q.lead.trimEnd() + ' ' : '') + e.results[i][0].transcript.trim()).slice(0, 2000);
    }
    redrawLead();
  };
  r.onerror = e => { if (e.error === 'not-allowed' || e.error === 'service-not-allowed') toast('Allow the microphone to speak'); else if (e.error !== 'no-speech' && e.error !== 'aborted') toast("Couldn't hear that. Try again"); };
  r.onend = () => { if (Q.rec === r) Q.rec = null; redrawLead(); };
  Q.rec = r;
  try { r.start(); } catch { Q.rec = null; }
  redrawLead();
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
      el('span', {}, n ? `Read ${n} field${n > 1 ? 's' : ''}. Check the amber ones.` : 'Nothing in the lead matched the form.',
        Q.amber.has('breaks') && S.tests[S.testType]?.breaks ? ` Also asked: ${S.tests[S.testType].breaks} pcs.` : ''),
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
  if (!text && !Q.photos.length) { toast('Paste the lead or add a photo or video'); return; }
  Q.busy = true; redrawLead();
  let r;
  try {
    r = await req('POST', `/api/makers/${S.id}/leads/read`, { text: text.slice(0, 2000), images: Q.photos.map(p => ({ data_url: p.data_url, ...(p.video ? { video: true } : {}) })), ai: !!ai });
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
  const { set, notes } = applyFields(flds);
  if (!ai) Q.amber = new Set();
  set.forEach(k => Q.amber.add(k));
  Q.read = { ...r, aiDone: !!ai || Q.read?.aiDone, notesAll: [...(r.notes || []), ...notes] };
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

// 16 Dec (CUSTOM_GRADE_MATRIX): a board grade typed for this job. Rows by ply (G3), started from the grade picked before (Q3),
// GSM and BF in Quotation's ranges (Q4); paper types stay with Outside/Inside paper (G4). Never saved to Quotation unless asked (Q12).
function jobGradeFill(t, to, from) {
  const rows = S.testOpts.job_rows[String(t.ply)] || S.testOpts.job_rows['3'];
  const cg = t.custom_grade && typeof t.custom_grade === 'object' ? t.custom_grade : {};
  const src = from || cg.from || 'standard';
  const g = to.grades.find(x => x.key === src) || to.grades.find(x => x.key === 'standard') || to.grades[0] || {};
  const base = (g.values || {})[String(t.ply)] || (g.values || {})['3'] || {};
  const out = { from: g.key || 'standard' };
  for (const [k] of rows) out[k] = Array.isArray(cg[k]) && !from ? cg[k].slice() : (base[k] || [null, null]).slice();
  return out;
}
const jobRowOk = v => { const [g0, g1] = S.testOpts.gsm_range, [b0, b1] = S.testOpts.bf_range;
  return Array.isArray(v) && Number(v[0]) >= g0 && Number(v[0]) <= g1 && Number(v[1]) >= b0 && Number(v[1]) <= b1; };
function jobGradeOk(t) {
  if (t.strength !== S.testOpts.job_grade) return true;
  const rows = S.testOpts.job_rows[String(t.ply)] || [];
  return rows.every(([k]) => jobRowOk((t.custom_grade || {})[k]));
}
// 20 Dec: a wall named as it is made, by the ply: 7-ply "BC" is B + C + C (triple wall), 9-ply "BC" is BCBC
function wallLabel(ply, x) {
  const n = Number(ply), name = n === 7 && x.length === 2 ? x + x[1] : n === 9 && x.length === 2 ? x + x : x;
  return n >= 9 ? `${name} (four walls)` : n === 7 ? `${name} (triple wall)` : n === 5 ? `${name} (double wall)` : `${name}-flute`;
}
function gradeSel(t, to) {
  const JG = S.testOpts.job_grade;
  const seen = new Set();                        // 20 Dec (audit): a level with the same board as the one before is not listed again (kept if picked)
  const LV = { standard: 'Standard', medium: 'Medium', heavy: 'Heavy-duty', extra_heavy: 'Extra heavy-duty' };   // 20 Dec (critic S7): the level's name first
  // the duplicate check reads the board (BS and papers), never the level name in front of it (critic round 2)
  const board = g => (g.by_ply || {})[String(t.ply)] || g.label;
  const opts = [...to.grades.filter(g => { const l = board(g), dup = seen.has(l) && String(t.strength) !== String(g.key); seen.add(l); return !dup; })
    .map(g => [g.key, (LV[g.key] ? `${LV[g.key]} · ` : '') + board(g)]), ...(JG ? [[JG, 'Custom for this job']] : [])];   // 20 Dec: the ply picked
  return el('select', { 'aria-label': 'Board strength', onchange: e => {
    const prev = t.strength; t.strength = e.target.value;
    if (t.strength === JG) t.custom_grade = jobGradeFill(t, to, prev !== JG ? prev : null);
    changed('strength', true); } },
  opts.map(([v, l]) => el('option', { value: v, selected: String(t.strength) === String(v) }, l)));
}
function jobGradeRows(t, to, flute) {
  const rows = (S.testOpts.job_rows[String(t.ply)] || []).filter(([k]) => !flute || k === 'medium' || k === 'inner');    // Q8: on flute, the sheet is the carton board
  const cg = t.custom_grade || (t.custom_grade = jobGradeFill(t, to));
  const cell = (k, i, label) => el('input', { type: 'number', inputmode: 'decimal', step: 'any', value: (cg[k] || [])[i] ?? '', 'aria-label': `${label}, ${i ? 'BF' : 'GSM'}`,
    oninput: e => { cg[k] = cg[k] || [null, null]; cg[k][i] = e.target.value === '' ? null : Number(e.target.value);
      e.target.closest('.jgrow').classList.toggle('amber', !jobRowOk(cg[k])); changed('strength'); } });
  return el('div', { class: 'field jgrade' },
    el('div', { class: 'jgrows', role: 'table', 'aria-label': 'Custom grade, layer by layer' },
      el('div', { class: 'jgrow head', role: 'row' }, el('span', {}, 'Layer'), el('span', {}, 'GSM'), el('span', {}, 'BF')),
      rows.map(([k, label]) => el('div', { class: 'jgrow' + (jobRowOk(cg[k]) ? '' : ' amber'), role: 'row' }, el('span', {}, label), cell(k, 0, label), cell(k, 1, label)))),
    el('p', { class: 'muted small' }, `GSM ${S.testOpts.gsm_range.join('–')}, BF ${S.testOpts.bf_range.join('–')}. Paper type: Outside and Inside paper. For this job only.`));
}

// RIGID_BOARDS_MATRIX R5: the stocked boards of the form's kind and thickness, the default first
function boardGrades(to, t) {
  const kind = t.board_kind || 'greyboard', mm = Number(t.greyboard_mm);
  return (to.boards || []).filter(b => (b.kind || 'greyboard') === kind && Number(b.mm) === mm).sort((a, b) => (b.default ? 1 : 0) - (a.default ? 1 : 0));
}
function testForm(t) {
  const type = S.testType, o = S.testOpts, to = o[type], card = type === 'carton' && t.backing === 'card';
  const E = S.cat.enums, C = S.cat.choices || {};
  const sel = (k, opts, { num: numeric, bool, redraw, aria } = {}) => el('select', { 'aria-label': aria,
    onchange: e => { t[k] = bool ? e.target.value === '1' : numeric ? Number(e.target.value) : e.target.value; if (k === 'outside_face' || k === 'inside_face') syncFaces(t); changed(k, redraw); } },
  (Array.isArray(opts) ? opts : Object.entries(opts)).map(([v, l]) => el('option', { value: v, selected: bool ? (t[k] ? '1' : '0') === String(v) : String(t[k]) === String(v) }, l)));
  const inp = (k, attrs = {}) => el('input', { type: 'number', inputmode: 'numeric', value: t[k], ...attrs,
    oninput: e => { t[k] = e.target.value === '' ? '' : Number(e.target.value); changed(k); } });
  const tag = k => (Q.amber.has(k) ? el('span', { class: 'qjtag' }, 'from lead') : null);
  const fld = (text, info, input, k) => el('div', { class: 'field' + (k && Q.amber.has(k) ? ' amber' : ''), 'data-k': k || null },
    el('div', { class: 'lrow' }, el('label', {}, text), infoBtn(info, text), tag(k)), input);
  const labels = (keys, dict) => keys.map(k => [k, dict?.[k] || String(k).replace(/_/g, ' ')]);
  // 17 Dec (TOP_PAPERS G7): this job's top / inner liner when the paper picked isn't the grade's own: the grade's cell (or our pick from
  // stock) in grey; a value typed here prices this job only, the grade isn't changed
  // 17 Dec (JOB_LINER L3 / L4): this job's top and inner liner, independent of the grade: the paper picked, its GSM and BF (duplex has none).
  // Grey = the grade's own liner (kraft) or our pick from stock; a value typed here prices this job only, the grade and brand prices don't change
  const jobLiner = side => {
    const face = (side === 'o' ? t.outside_face : t.inside_face) || 'kraft';
    if (side === 'i' && face === 'kraft' && !(o.corrugated?.inside_faces || []).some(f => f !== 'kraft')) return null;      // L4: no other inside paper offered
    // the strength's real papers from the server's options (a custom grade: the job's own rows, else the strength it started from)
    const cgv = t.strength === S.testOpts.job_grade ? (t.custom_grade || {}) : null;
    const sv = ((o.corrugated?.grades || []).find(x => x.key === (cgv ? cgv.from : t.strength)) || {}).values || {};
    const gv = cgv && cgv.top ? cgv : (sv[String(t.ply)] || sv['3'] || {});
    const g = { top_gsm: (gv.top || [])[0], top_bf: (gv.top || [])[1], inner_gsm: (gv.inner || [])[0], inner_bf: (gv.inner || [])[1] };
    const k = side === 'o' ? 'top_liner' : 'inner_liner', cur = t[k] && t[k].face === face ? t[k] : {}, pick = linerPick(g, side, face);
    const box = kk => el('input', { type: 'number', step: 'any', min: kk === 'gsm' ? 60 : 10, max: kk === 'gsm' ? 500 : 45, value: cur[kk] ?? '', placeholder: pick[kk] ?? '',
      'aria-label': `${side === 'o' ? 'Top' : 'Inner'} liner for this job, ${kk.toUpperCase()}`,
      oninput: e => { const v = e.target.value === '' ? null : Number(e.target.value); const n = { ...(t[k] && t[k].face === face ? t[k] : {}), face }; if (v == null) delete n[kk]; else n[kk] = v; t[k] = n;
        reset.hidden = !(typeof n.gsm === 'number' || typeof n.bf === 'number'); changed(k); } });
    const reset = el('button', { type: 'button', class: 'linkish small', hidden: !(typeof cur.gsm === 'number' || typeof cur.bf === 'number'),
      onclick: () => { delete t[k]; changed(k, true); } }, "Back to the grade's");
    return fld(`${side === 'o' ? 'Top' : 'Inner'} liner, ${faceName(face).toLowerCase()}`, `test.${k}`,
      el('div', { class: 'qjliner' }, box('gsm'), el('em', {}, 'GSM'), face.startsWith('duplex') ? null : [box('bf'), el('em', {}, 'BF')], reset), k);
  };
  const chips = (k, list, dict) => el('div', { class: 'chips' }, list.map(x => el('button', { type: 'button', class: 'chip' + (t[k].includes(x) ? ' on' : ''),
    'aria-pressed': t[k].includes(x) ? 'true' : 'false',
    onclick: e => { t[k] = t[k].includes(x) ? t[k].filter(y => y !== x) : [...t[k], x]; e.currentTarget.classList.toggle('on'); e.currentTarget.setAttribute('aria-pressed', String(t[k].includes(x))); changed(k, x === 'foil'); } }, dict?.[x] || x)));
  const tabs = o.types;
  const typeSeg = el('div', { class: 'qtabrow' + (Q.amber.has('type') ? ' amber' : ''), 'data-k': 'type' }, el('div', { class: 'seg qtabs', role: 'group', 'aria-label': 'Box type' },
    tabs.map(x => el('button', { type: 'button', class: x === type ? 'on' : '', 'aria-pressed': x === type ? 'true' : 'false',
      onclick: () => { if (x !== type) { S.testType = x; Q.amber.delete('type'); Q.adjust = 0; S.testResult = null; saveTests(); render(); } } }, TAB_LABEL[x]))),
  tabs.length === 1 ? el('button', { type: 'button', class: 'linkish small addtype', onclick: () => go('factory', 'make') }, '+ Add a box type') : null);

  // box: design (grouped by family) or, before any designs are ticked, a bare style
  const ds = testDesigns(type, t);
  const fams = [...new Set(ds.map(d => d.family))];
  const designSel = el('select', { 'aria-label': 'Design', onchange: e => { t.design = e.target.value; delete t.closure; delete t.magnet_pairs; changed('design', true); } },      // 17 Dec (AUDIT_FIX_MATRIX_1 C2): the new design's closure
    fams.map(fm => el('optgroup', { label: (S.cat.families || []).find(x => x.key === fm)?.label || fm }, ds.filter(d => d.family === fm).map(d =>
      el('option', { value: d.code, selected: d.code === t.design }, /^\d/.test(d.code) ? `${d.code} · ${d.name}` : d.name)))));
  const inch = t.unit === 'in';
  // UNITS_MATRIX: exactly as typed in this unit (U3); else inches to 2 decimals, mm to 0.1 (U4). The mm kept are exact (U2)
  const idx = { l: 0, w: 1, h: 2 };
  const typedOk = () => !!testTyped(t) && t.typed.unit === t.unit;
  const show = (v, k) => (v === '' || v == null ? '' : typedOk() ? t.typed.values[idx[k]] : inch ? +(Number(v) / MM_IN).toFixed(2) : +Number(v).toFixed(1));
  const dimIn = (k, name) => el('input', { type: 'number', inputmode: 'decimal', step: 'any', value: show(t[k], k), 'aria-label': `${name}, ${inch ? 'inches' : 'mm'}`,
    oninput: e => { const v = e.target.value;
      const vals = ['l', 'w', 'h'].map(x => (x === k ? v : String(show(t[x], x))));
      t[k] = v === '' ? '' : Number(v) * (inch ? MM_IN : 1);             // exact: never rounded before it is priced
      t.typed = { values: vals.map(Number), unit: t.unit };
      const note = e.target.closest('[data-k="size"]')?.querySelector('.qjmm');          // the mm line follows the typing
      if (note) note.textContent = `${[t.l, t.w, t.h].map(x => +(Number(x) || 0).toFixed(1)).join(' × ')} mm`;
      changed('size'); } });
  const unitSeg = el('div', { class: 'seg qjunit', role: 'group', 'aria-label': 'Size unit' }, ['mm', 'in'].map(u => el('button', { type: 'button',
    class: t.unit === u ? 'on' : '', 'aria-pressed': t.unit === u ? 'true' : 'false', onclick: () => { if (t.unit !== u) { t.unit = u; changed(null, true); } } }, u)));
  const boxGroup = [
    type === 'carton' && to.backings.length ? fld('Made as', 'capability.carton_backings', sel('backing', labels(to.backings, { card: 'Card only', flute: 'On flute' }), { redraw: true }), 'backing') : null,
    ds.length ? fld('Design', 'test.design', designSel, 'design')
      : el('div', {}, fld('Box style', 'test.style', sel('style', labels(TEST_STYLES[type] || ['telescope'], E.style), { redraw: true }), 'style'),
        el('p', { class: 'muted small' }, 'No designs ticked yet. ', el('button', { type: 'button', class: 'linkish small', onclick: () => go('designs') }, 'Tick your designs'))),
    el('div', { class: 'field' + (Q.amber.has('size') ? ' amber' : ''), 'data-k': 'size' },
      el('div', { class: 'lrow' }, el('label', {}, 'Inside size'), infoBtn('test.inner_dims', 'Inside size'), tag('size'),
        el('span', { class: 'grow' }), unitSeg, infoBtn('test.unit', 'Size unit')),
      el('div', { class: 'row3' }, dimIn('l', 'Length'), dimIn('w', 'Width'), dimIn('h', 'Height')),
      inch ? el('div', { class: 'muted small qjmm' }, `${[t.l, t.w, t.h].map(v => +(Number(v) || 0).toFixed(1)).join(' × ')} mm`) : null),
  ];
  let boardGroup;
  if (type === 'rigid') {
    const clos = to.closures.filter(closureFits(t.design));
    const grades = boardGrades(to, t);
    if (!grades.some(b => b.i === t.board_grade)) delete t.board_grade;
    boardGroup = [
      el('div', { class: 'row2' }, fld('Greyboard', 'test.greyboard_mm', sel('greyboard_mm', to.greyboards.map(g => [g, mmIn(g)]), { num: true }), 'greyboard_mm'),
        fld('Wrap paper', 'test.wrap', sel('wrap', labels(to.wraps, E.wrap), { redraw: true }), 'wrap')),
      (to.wrap_gsms || {})[t.wrap] || (t.closure === 'magnet' && (to.magnet_pairs || {})[t.design]) ? el('div', { class: 'row2' },      // 17 Dec (RIGID_WRAPS W4 / M1)
        (to.wrap_gsms || {})[t.wrap] ? fld('Wrap GSM', 'test.wrap_gsm', sel('wrap_gsm', to.wrap_gsms[t.wrap].map(g => [g, `${g} GSM`]), { num: true }), 'wrap_gsm') : null,
        t.closure === 'magnet' && (to.magnet_pairs || {})[t.design] ? fld('Magnet pairs', 'test.magnet_pairs', inp('magnet_pairs', { min: 1, max: 6, placeholder: String(to.magnet_pairs[t.design]) }), 'magnet_pairs') : null) : null,
      grades.length > 1 ? el('div', { class: 'row2' }, fld('Board grade', 'test.board_grade', el('select', { 'aria-label': 'Board grade',
        onchange: e => { t.board_grade = Number(e.target.value); changed('board_grade'); } },
      grades.map(b => el('option', { value: b.i, selected: (Number.isInteger(t.board_grade) ? t.board_grade : grades[0].i) === b.i },
        `${Number(b.gsm).toLocaleString('en-IN')} GSM · ₹${num(b.per_kg)}/kg${b.name ? ' · ' + b.name : ''}${b.default ? ' (default)' : ''}`))), 'board_grade')) : null,
      MAGNET_BOXES.has(t.design) ? fld('Cover overhang and hinge play, this job', 'rigid.cover_overhang_len_mm', el('div', { class: 'qjliner' },      // 17 Dec (RIGID_WRAPS O2)
        ...[['len', 'length (each end)', 'rigid.cover_overhang_len_mm'], ['dep', 'depth (front)', 'rigid.cover_overhang_dep_mm'], ['hinge', 'hinge play', 'rigid.hinge_play_mm']].flatMap(([k, lab, p]) => [
          el('input', { type: 'number', step: 'any', min: 0, max: k === 'hinge' ? 5 : 15, value: (t.cover_overhang || {})[k] ?? '', placeholder: String(get(S.draft, p) ?? (k === 'hinge' ? 1 : 3)), 'aria-label': `Cover overhang, ${lab}, mm, this job`,
            oninput: e => { const n = { ...(t.cover_overhang || {}) }; const v = e.target.value === '' ? null : Number(e.target.value); if (v == null) delete n[k]; else n[k] = v; t.cover_overhang = n; changed('cover_overhang'); } }),
          el('em', {}, k === 'len' ? 'mm length' : k === 'dep' ? 'mm depth' : 'mm hinge play')])), 'cover_overhang') : null,
      el('div', { class: 'row2' }, fld('Closure', 'test.closure', sel('closure', labels(clos, E.closure), { redraw: true }), 'closure'),      // 17 Dec: Magnet pairs shows on Magnet
        fld('Insert', 'test.insert', sel('insert', labels(to.inserts, E.insert)), 'insert')),
      to.board_kinds.length > 1 || to.insides.length > 1 ? el('div', { class: 'row2' },
        to.board_kinds.length > 1 ? fld('Board', 'test.board_kind', sel('board_kind', labels(to.board_kinds, E.board_kind)), 'board_kind') : null,
        to.insides.length > 1 ? fld('Inside', 'test.inside_wrap', sel('inside_wrap', labels(to.insides, E.inside_wrap)), 'inside_wrap') : null) : null,
    ];
  } else if (card) {
    const cb = to.carton_boards.find(c => c.key === t.carton_board);
    boardGroup = [el('div', { class: 'row2' },
      fld('Carton board', 'carton.boards.*.per_kg', sel('carton_board', to.carton_boards.map(c => [c.key, c.label]), { redraw: true }), 'carton_board'),
      fld('GSM', 'carton.boards.*.gsm', sel('carton_gsm', (cb?.gsm || []).map(g => [g, `${g} GSM`]), { num: true }), 'carton_gsm'))];
  } else if (type === 'carton' && !to.backings.length) {           // 16 Dec (LITHOLAM_OFF_MATRIX B6): neither Card nor On flute ticked
    boardGroup = [el('p', { class: 'muted small' }, 'Tick Card or On flute under Factory → Mono carton to quote mono cartons.')];
  } else {
    boardGroup = [
      el('div', { class: 'row2' },
        type === 'corrugated' ? fld('Ply', 'test.ply', sel('ply', t._plies.map(p => [p, `${p}-ply`]), { num: true, redraw: true }), 'ply') : null,
        fld('Flute', 'test.flute', t._flutes.length ? sel('flute', t._flutes.map(x => [x, wallLabel(t.ply, x)]))
          : el('div', { class: 'muted small' }, 'None ticked for this ply'), 'flute')),
      fld('Board strength', 'test.strength', gradeSel(t, to), 'strength'),
      t.strength === S.testOpts.job_grade ? jobGradeRows(t, to, type === 'carton') : null,
      type === 'corrugated' && (to.outside_faces || []).length > 1 ? fld('Outside paper', 'test.outside_face', sel('outside_face', (to.outside_faces || []).map(k => [k, (C.outside_faces || {})[k] || k]), { redraw: true }), 'outside_face') : null,
      type === 'corrugated' && (to.inside_faces || []).length > 1 ? fld('Inside paper', 'test.inside_face', sel('inside_face', (to.inside_faces || []).map(k => [k, (C.inside_faces || {})[k] || k]), { redraw: true }), 'inside_face') : null,
      type === 'corrugated' ? jobLiner('o') : null, type === 'corrugated' ? jobLiner('i') : null,
    ];
    if (type === 'carton' && t.backing === 'flute') {             // 16 Dec (M3): on flute, the printed sheet is the brief's carton board and GSM
      const cb = to.carton_boards.find(c => c.key === t.carton_board);
      boardGroup.unshift(el('div', { class: 'row2' },
        fld('Printed sheet: board', 'carton.boards.*.per_kg', sel('carton_board', to.carton_boards.map(c => [c.key, c.label]), { redraw: true }), 'carton_board'),
        fld('GSM', 'carton.boards.*.gsm', sel('carton_gsm', (cb?.gsm || []).map(g => [g, `${g} GSM`]), { num: true }), 'carton_gsm')));
    }
  }
  const pr = t.print_method !== 'none', can = orderCan(t);
  const LAM = ['matte_lam', 'gloss_lam', 'soft_touch', 'thermal', 'pet_lam'].filter(x => o.finishes.includes(x)),
    COAT = ['varnish', 'uv_varnish', 'uv_matte', 'drip_off', 'food_grade'].filter(x => o.finishes.includes(x));
  const finishSel = (list, name, info) => el('select', { 'aria-label': name, onchange: e => {      // one finish a box: one choice clears the other
    const v = e.target.value;
    if (v !== 'none') t.finish = v; else if (list.includes(t.finish)) t.finish = 'none';
    changed('finish', true); } },
  ['none', ...list].map(v => el('option', { value: v, selected: (list.includes(t.finish) ? t.finish : 'none') === v }, v === 'none' ? 'None' : E.finish[v])));
  const printGroup = [
    fld('Printing', 'test.print_method', printSeg(t, type, changed), 'print_method'),
    el('div', { class: 'row2' },
      pr ? fld('Colours', 'test.print_colours', sel('print_colours', Array.from({ length: t._maxCol }, (_, i) => [i + 1, i + 1 === 4 ? '4 (CMYK)' : String(i + 1)]), { num: true }), 'print_colours') : null,
      pr && can.pantone ? fld('Exact brand colour', 'test.pantone', sel('pantone', [[0, 'No'], [1, 'Yes (Pantone)']], { bool: true }), 'pantone') : null),
    LAM.length || COAT.length ? el('div', { class: 'row2' },
      LAM.length ? fld('Lamination', 'test.finish', finishSel(LAM, 'Lamination'), 'finish') : null,
      COAT.length ? fld('Coating', 'test.coating', finishSel(COAT, 'Coating'), 'finish') : null) : null,
  ];
  const orderGroup = [
    el('div', { class: 'row2' }, fld('Quantity', 'test.quantity', inp('quantity', { min: 10, 'aria-label': 'Quantity' }), 'quantity'),
      fld('Also price at', 'test.quantity_breaks', el('input', { type: 'text', inputmode: 'numeric', value: t.breaks, placeholder: 'e.g. 2000, 5000',
        'aria-label': 'Also price at these quantities', oninput: e => { t.breaks = e.target.value; changed('breaks'); } }), 'breaks')),
  ];
  const quoteTextGroup = [       // P6: words in the quote text only, never priced
    el('div', { class: 'row2' },
      fld('Deliver to', 'test.deliver', el('input', { type: 'text', value: t.pincode || t.city || '', placeholder: 'Pincode or city', 'aria-label': 'Deliver to, pincode or city',
        oninput: e => {
          const v = e.target.value.trim();
          if (/^\d{6}$/.test(v)) { t.pincode = v; t.city = ''; } else if (/^\d+$/.test(v)) { t.pincode = ''; t.city = ''; } else { t.pincode = ''; t.city = v; }
          changed('deliver'); } }), 'deliver'),
      fld('Needed in (days)', 'test.needed_in_days', inp('needed_in_days', { min: 0, max: 365, 'aria-label': 'Needed in days' }), 'needed_in_days')),
    el('div', { class: 'row2' },
      fld('Sample', 'test.sample', sel('sample', [['', '—'], ...Object.entries(E.sample)]), 'sample'),
      fld('Artwork', 'test.artwork', sel('artwork', [['', '—'], ...Object.entries(E.artwork)]), 'artwork')),
  ];
  const moreKeys = ['coverage', 'print_sides', 'extras', 'foil_sq_in', 'insert', 'items_per_box', 'features'];
  const more = [
    pr ? el('div', { class: 'row2' }, t.print_method === 'flexo' ? fld('Print coverage', 'test.coverage', sel('coverage', labels(['logo', 'partial', 'full'], E.coverage)), 'coverage') : null,      // it sizes the flexo plates only
      fld('Print sides', 'test.print_sides', sel('print_sides', labels(['outside', 'both'], E.print_sides)), 'print_sides')) : null,
    o.extras.length ? fld('Extras', 'test.extras', chips('extras', o.extras, C.extras), 'extras') : null,
    can.foil ? fld('Foil area (sq in)', 'test.foil_sq_in', inp('foil_sq_in', { min: 0.5, max: 200, step: 'any', inputmode: 'decimal', placeholder: 'e.g. 3', 'aria-label': 'Foil area in square inches' }), 'foil_sq_in') : null,
    type === 'rigid' ? null : el('div', { class: 'row2' }, fld('Insert', 'test.insert', sel('insert', labels(to.inserts, E.insert), { redraw: true }), 'insert'),
      t.insert && t.insert !== 'none' ? fld('Items per box', 'test.items_per_box', inp('items_per_box', { min: 1, max: 48 }), 'items_per_box') : null),       // it only sizes the partitions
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
    grp('Print and finish', printGroup),
    grp('Order', orderGroup),
    el('details', { class: 'tgrp qjmore', open: (t.pincode || t.city || t.needed_in_days || t.sample || t.artwork) ? true : null },
      el('summary', { class: 'tgh' }, 'For the quote text: delivery, timing, sample, artwork'), ...quoteTextGroup.filter(Boolean)),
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
function fill3d() {
  const host = $('qj3d');
  if (!host) return;
  const t = S.tests[S.testType];
  if (!t || ![t.l, t.w, t.h].every(v => Number(v) > 0)) { viewer3d = null; host.replaceChildren(ph('3D appears when the size is in')); return; }
  const q = S.testResult, outer = q?.can_make && q.geometry?.outer_mm ? q.geometry.outer_mm : [t.l, t.w, t.h].map(Number);
  const d = t.design ? designByCode(t.design) : null;
  const colour = S.testType === 'corrugated' && t.board_colour !== 'white' ? (SHADE_TINT[t.kraft_shade] || 'kraft') : 'white';
  const key = JSON.stringify([d?.code || t.style, colour]);
  try {
    if (d?.art_recipe) {
      if (viewer3d?.key === key && viewer3d.host === host && host.isConnected) viewer3d.v.set(null, outer, { inner: [t.l, t.w, t.h].map(Number) });
      else { host.replaceChildren(); viewer3d = { key, host, v: boxArtViewer(host, d.art_recipe, outer, { colour, inner: [t.l, t.w, t.h].map(Number), yaw: -0.62, pitch: 0.42 }) }; }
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

const priceSoon = debounce(() => runTest(), 350);
async function runTest() {
  const t = S.tests[S.testType];
  if (!t || S.view !== 'test') return;
  if (!sizeOk(t)) { S.testResult = null; fillResult(); return; }
  if (!jobGradeOk(t)) return;                     // Q4: a custom grade row out of range: the quote waits (the row is amber)
  const seq = ++Q.seq;
  saveTests();
  let r;
  try { r = await req('POST', `/api/makers/${S.id}/test`, { data: S.draft, fields: testFields(), methods: t.prints }); }
  catch (e) {
    if (seq !== Q.seq) return;
    const p = $('qjprice'); if (p) { p.classList.remove('qjstale'); p.replaceChildren(el('div', { class: 'panel-card' }, el('div', { class: 'qjk' }, 'Price'), el('div', { class: 'flag no' }, e.message))); }
    return;
  }
  if (seq !== Q.seq) return;
  S.testResult = r;
  fillResult();
}

const adj = x => Math.round(Number(x) * (1 + (Q.adjust || 0) / 100) * 100) / 100;
function fillResult() {
  const q = S.testResult;
  fillMethods(q);
  ['qjdl', 'qjprice', 'qjsplit', 'qjtext'].forEach(id => $(id)?.classList.remove('qjstale'));
  if (!q) {
    $('qjdl')?.replaceChildren(ph('Dieline appears when the box and board are in'));
    $('qjprice')?.replaceChildren(el('div', { class: 'panel-card' }, el('div', { class: 'qjk' }, 'Price'), ph('Price appears when the size and quantity are in')));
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
      el('div', { class: 'flags' }, q.cannot.map(c => el('div', { class: 'flag no' }, c))),
      S.tests[S.testType]?.sheet_override ? el('button', { type: 'button', class: 'btn line sm', onclick: () => {      // 16 Dec: their own layout was refused: one tap back to ours
        delete S.tests[S.testType].sheet_override; saveTests(); priceSoon(); } }, 'Use our layout') : null));
    $('qjsplit')?.replaceChildren(); $('qjtext')?.replaceChildren(); $('qjmore')?.replaceChildren();
    fillBar();
    return;
  }
  fill3d();
  fillDieline(q);
  $('qjprice')?.replaceChildren(priceCard(q));
  $('qjsplit')?.replaceChildren(splitCard(q));
  $('qjmore')?.replaceChildren(buildDetails(q));
  fillText(q);
  fillBar();
}

function fillDieline(q) {
  const host = $('qjdl');
  if (!host) return;
  const rigid = q.spec.route === 'rigid';
  const vd = el('div', { class: 'dl' }), sheet = el('div', { class: 'qjsheet' });
  host.replaceChildren(vd, rigid ? rigidParts(q.geometry?.rigid, 'wrap') : sheet);
  try { renderDieline(vd, q.geometry); } catch { vd.replaceChildren(ph('No dieline for this box')); }
  if (!rigid) try { renderSheet(sheet, q.layout, q.geometry.blank_mm); } catch { sheet.remove(); }
  if (q.layout && !rigid && q.layout.sheet_mm) host.append(sheetControl(q));          // UPS_EDIT_MATRIX U5: corrugated, card and on-flute cartons
  if (rigid && q.selected?.calc?.parts) host.append(rigidLayoutControl(q));
}
// UPS_EDIT_MATRIX (16 Dec): the sheet and ups for this quote. Ours, prefilled (E1); the factory sets across × along (blank turned or not)
// and, if it likes, its own sheet (U1). What it sets prices this quote only and is marked "yours" (E2); a layout that doesn't fit
// still prices, amber, and says by how much (E3). (i) shows how ours was chosen, from the quote's own working (U3).
const lenIn = (mm, unit) => (unit === 'in' ? +(mm / MM_IN).toFixed(2) : +Number(mm).toFixed(1));
const lenMm = (v, unit) => Number(v) * (unit === 'in' ? MM_IN : 1);            // exact (UNITS_MATRIX U2)
function oursWhy(q) {                    // U3: the quote's own sheet sums and the ups it tried
  const sec = (q.debug || []).find(x => x.title === '2 · Sheet and ups');
  const rows = (sec?.rows || []).filter(r => Array.isArray(r) && (q.spec?.route === 'rigid' || /^(Ups|Sheet width|Sheet length|Ups tried)/.test(r[0])));
  // 17 Dec (user): why we recommend these ups, in plain words: each layout that fits with its order total, ours the cheapest
  const tried = rows.find(r => /^Ups tried/.test(r[0]));
  const u = (S.tests[S.testType] || {}).unit === 'mm' ? 'mm' : 'in';      // UNITS_MATRIX: sizes in the page's unit
  const inUnit = t => (u === 'mm' ? t : t.replace(/([\d.]+) × ([\d.]+) mm/g, (_, a, b) => `${lenIn(Number(a), 'in')} × ${lenIn(Number(b), 'in')} in`));
  const opts = tried ? String(tried[1]).split(' · ') : [];
  return el('div', { class: 'qjwhy small', hidden: true },
    el('b', {}, 'Why these ups'),
    opts.length ? el('ul', { class: 'qjwhylist' }, opts.map(o => el('li', { class: /^yours/.test(o) ? 'mine' : o.startsWith(String(tried[2]).split(' (')[0]) ? 'pick' : null },
      inUnit(o.replace(/^yours: /, 'Yours: ')) + (/^yours/.test(o) ? '' : o.startsWith(String(tried[2]).split(' (')[0]) ? '  ← our pick' : '')))) : null,
    el('div', { class: 'muted' }, opts.length > 1 || (opts.length && !/^only/.test(opts[0]))
      ? 'Order total = boxes + die and plates, at this quantity. We pick the cheapest layout that fits your sheet and press; more ups can need a bigger sheet or a dearer die.'
      : 'We pick the layout that uses the least board a box among those that fit your sheet and press.'),
    rows.filter(r => !/^Ups tried/.test(r[0])).map(r => el('div', { class: 'muted' }, el('b', {}, r[0]), ` ${r[1]} = ${r[2]}`)),
    el('div', { class: 'muted' }, 'Change it below if you cut it differently.'));
}
function layoutForm({ lay, ov, unit, sheetToo = true, onSet, onClear }) {
  const num_ = (v, label, min = 1) => el('input', { type: 'number', min, step: 1, inputmode: 'numeric', value: v, 'aria-label': label });
  const c = num_(ov?.cols ?? lay.cols, 'Blanks across'), r = num_(ov?.rows ?? lay.rows, 'Blanks along');
  const turn = el('input', { type: 'checkbox', checked: !!(ov ? ov.rotated : lay.rotated), 'aria-label': 'Blank turned' });
  const typed = ov ? ov.sheet_mm : lay.standard_sheet_in ? lay.sheet_mm : null;      // E1: ours on a sheet you buy keeps that sheet
  const sw = el('input', { type: 'number', min: 1, step: 'any', value: typed ? lenIn(typed[0], unit) : '', placeholder: lenIn(lay.sheet_mm[0], unit), 'aria-label': `Sheet width, ${unit}` });
  const sl = el('input', { type: 'number', min: 1, step: 'any', value: typed ? lenIn(typed[1], unit) : '', placeholder: lenIn(lay.sheet_mm[1], unit), 'aria-label': `Sheet length, ${unit}` });
  const go = () => {
    const cols = Math.round(Number(c.value)), rows = Math.round(Number(r.value));
    if (!(cols >= 1 && rows >= 1 && cols * rows <= 96)) { toast('Across and along: whole numbers, up to 96 blanks'); return; }
    const o = { cols, rows, rotated: turn.checked };
    if (sheetToo && sw.value !== '' && sl.value !== '') o.sheet_mm = [lenMm(sw.value, unit), lenMm(sl.value, unit)];
    onSet(o);
  };
  return el('div', { class: 'qjsheetform' }, c, el('span', {}, 'across ×'), r, el('span', {}, 'along'),
    el('label', { class: 'qjturn small' }, turn, ' blank turned'),
    sheetToo ? el('span', { class: 'qjsheetsz' }, el('span', { class: 'muted small' }, 'on'), sw, el('span', {}, '×'), sl, el('span', {}, unit),
      el('span', { class: 'muted small' }, '(blank: worked out)')) : null,
    el('button', { type: 'button', class: 'btn sm', onclick: go }, 'Use this'),
    ov ? el('button', { type: 'button', class: 'btn line sm', onclick: onClear }, 'Use ours') : null);
}
function fitNote(lay, unit) {            // E3 / U4
  if (!lay?.own_ups || lay.fits !== false) return null;
  const [nw, nl] = lay.need_mm, [w, l] = lay.typed_sheet_mm || lay.sheet_mm, [sw_, sl_] = lay.short_mm;
  const f = v => `${lenIn(v, unit)} ${unit}`;
  return el('p', { class: 'warnline small' }, `${lay.cols} × ${lay.rows} needs ${f(nw)} × ${f(nl)}; your sheet is ${f(w)} × ${f(l)}: `
    + [sw_ > 0.5 ? `${f(sw_)} short on the width` : null, sl_ > 0.5 ? `${f(sl_)} short on the length` : null].filter(Boolean).join(', ')
    + `. Priced on the sheet the blanks need (${f(lay.sheet_mm[0])} × ${f(lay.sheet_mm[1])}), flagged to check.`);
}
function sheetControl(q) {
  const t = S.tests[S.testType], lay = q.layout, unit = t.unit === 'mm' ? 'mm' : 'in';
  const so = t.sheet_override;            // an older quote's typed sheet + total ups reads as its layout, so "Use ours" is there too
  const ov = so ? (so.cols ? so : { cols: lay.cols ?? lay.ups, rows: lay.rows ?? 1, rotated: !!lay.rotated, sheet_mm: lay.sheet_mm }) : null;
  const box = el('div', { class: 'qjsheetedit' });
  const why = oursWhy(q);
  const info = el('button', { type: 'button', class: 'info-btn', 'aria-label': 'How we chose this layout', onclick: () => { why.hidden = !why.hidden; } }, 'i');
  const sz = `${lenIn(lay.sheet_mm[0], unit)} × ${lenIn(lay.sheet_mm[1], unit)} ${unit}`;
  const words = `${lay.cols ?? lay.ups} × ${lay.rows ?? 1} = ${lay.ups} up on ${sz}${lay.rotated ? ' (blank turned)' : ''}${lay.utilisation != null ? ` · ${Math.round(lay.utilisation * 100)}% used` : ''} `
    + (lay.override ? '(yours, for this quote) ' : '(our layout) ');
  const set = o => { t.sheet_override = o; saveTests(); priceSoon(); };
  const clear = () => { delete t.sheet_override; saveTests(); priceSoon(); };
  const kids = (...k) => k.filter(Boolean);               // (replaceChildren would print a null)
  const line = () => box.replaceChildren(...kids(el('div', {}, el('span', { class: 'muted small' }, words), info,
    el('button', { type: 'button', class: 'linkish small', onclick: show }, 'Change')), why, fitNote(lay, unit)));
  const show = () => { why.hidden = false; box.replaceChildren(...kids(el('div', {}, el('span', { class: 'muted small' }, words), info), why,
    layoutForm({ lay, ov, unit, onSet: set, onClear: clear }), fitNote(lay, unit),
    ov ? null : el('button', { type: 'button', class: 'linkish small', onclick: line }, 'Cancel'))); };
  line();
  // 16 Dec (user): charge the leftover of the sheet (the rest of a bought sheet, a reel's strip, a machine's minimum) or only what the blanks need
  const leftover = el('label', { class: 'qjleft small' }, el('input', { type: 'checkbox', checked: t.leftover_charged !== false, 'aria-label': 'Charge the leftover sheet',
    onchange: e => { if (e.target.checked) delete t.leftover_charged; else t.leftover_charged = false; saveTests(); priceSoon(); } }),
    ' Charge the leftover sheet', el('span', { class: 'muted' }, ' (untick: the board is priced only on what the blanks need)'));
  return el('div', {}, box, leftover);
}
// U5: a rigid box, each part's board and wrap layout (board on the greyboard sheet, wrap on the press sheet)
function rigidLayoutControl(q) {
  const t = S.tests.rigid, unit = t.unit === 'mm' ? 'mm' : 'in';
  const parts = q.selected?.calc?.parts || [];
  const mine = (t.sheet_override && t.sheet_override.parts) || {};
  const box = el('div', { class: 'qjsheetedit' });
  const why = oursWhy(q);
  const info = el('button', { type: 'button', class: 'info-btn', 'aria-label': 'How we chose these layouts', onclick: () => { why.hidden = !why.hidden; } }, 'i');
  const put = (name, kind, o) => {
    const p_ = JSON.parse(JSON.stringify(mine));
    p_[name] = { ...(p_[name] || {}) };
    if (o) p_[name][kind] = o; else delete p_[name][kind];
    if (!Object.keys(p_[name]).length) delete p_[name];
    if (Object.keys(p_).length) t.sheet_override = { parts: p_ }; else delete t.sheet_override;
    saveTests(); priceSoon();
  };
  const rows = parts.flatMap(p => ['board', 'wrap'].filter(k => p[k]).map(k => {
    const lay = p[k], ov = (mine[p.name] || {})[k] || null;
    const words = `${p.name}, ${k === 'board' ? 'board' : 'wrap'}: ${lay.cols} × ${lay.rows} = ${lay.ups} up on ${lenIn(lay.sheet_mm[0], unit)} × ${lenIn(lay.sheet_mm[1], unit)} ${unit} ${ov ? '(yours)' : ''}`;
    const row = el('div', { class: 'qjpartlay' });
    const line = () => row.replaceChildren(...[el('span', { class: 'muted small' }, words), ' ', el('button', { type: 'button', class: 'linkish small', onclick: show }, 'Change'),
      lay.fits === false ? el('span', { class: 'warnline small' }, ` doesn't fit: ${lay.short_mm.map(v => lenIn(v, unit)).join(' × ')} ${unit} short`) : null].filter(Boolean));
    const show = () => row.replaceChildren(...[el('span', { class: 'muted small' }, words), layoutForm({ lay, ov, unit, onSet: o => put(p.name, k, o), onClear: () => put(p.name, k, null) }),
      ov ? null : el('button', { type: 'button', class: 'linkish small', onclick: line }, 'Cancel')].filter(Boolean));
    line();
    return row;
  }));
  box.append(el('div', {}, el('b', { class: 'small' }, 'Sheets and ups'), info), why, ...rows);
  return box;
}

// ---- price: per box (with this quote's adjustment), order, one-time, breaks; then Compare with your quote
// 17 Dec (FACTORY_SCREEN_MATRIX N2): what this price rests on that the factory hasn't said, each with a link to fill it in
function goToPath(p) {
  const sec = S.cat.rate_sections.find(sc => secPaths(sc).some(x => hit(x, p)));
  S.flashPath = p;
  if (sec) go(sec.view, sec.id); else jumpToPath(p, true);
}
function factoryAssumed(list) {
  if (!Array.isArray(list) || !list.length) return null;
  return el('div', { class: 'tassumed small qjassumed' },
    el('div', { class: 'lrow' }, el('b', {}, "Assumed for this quote (your factory hasn't said):"),
      el('button', { type: 'button', class: 'linkish small', onclick: () => goToPath(list[0].path) }, 'Fill these in ›')),
    el('ul', {}, list.map(a => el('li', {}, el('button', { type: 'button', class: 'linkish small', title: 'Fill it in', onclick: () => goToPath(a.path) }, a.label), `: ${a.value}`))),
    el('div', { class: 'muted' }, 'The price may change once these are your own.'));
}
// 17 Dec (QUOTE_JOB_CHARGES J2-J5): the box price by quantity, the insert a box and each one-time charge apart; die and insert editable
const insOf = b => (b.lines || []).find(l => l.key === 'insert')?.per_box ?? 0;
function jobChargeInput(key, engine, unit, aria) {
  const t = S.tests[S.testType];
  return el('input', { type: 'number', step: 'any', min: 0, class: 'qjcharge', value: t[key] ?? '', placeholder: engine != null ? String(engine) : '', 'aria-label': aria,
    title: 'This job only. Blank: your rates', onchange: e => { const v = e.target.value === '' ? null : Number(e.target.value); if (v == null || !(v >= 0)) delete t[key]; else t[key] = v; saveTests(); priceSoon(); } });
}
// 19 Dec (PACKING_PER_JOB P1 / P2): this job's packing, a cost before margin like Quotation's; grey = the factory's at this quantity
function packingRow(sel) {
  const t = S.tests[S.testType], fac = sel.calc?.packing_factory;
  if (fac == null) return null;                     // 20 Dec (audit): priced by weight: packing is inside that price, nothing to change here
  return el('div', { class: 'small qjins qjpack' }, 'Packing (your cost) ₹ ',
    jobChargeInput('packing_per_box', fac, '₹ a box', 'Packing, rupees a box, this job'), ' a box + shipper ₹ ',
    jobChargeInput('shipper_inr', null, '₹', 'Shipper carton, rupees each, this job'), ' each, ',
    jobChargeInput('per_shipper', null, 'boxes', 'Boxes a shipper, this job'), ' boxes a shipper',
    typeof t.shipper_inr === 'number' && !(t.per_shipper >= 1) ? el('span', { class: 'muted' }, ' · type both to add a shipper') : null);
}
function priceCard(q) {
  const sel = q.selected, T = q.test || {}, terms = q.terms;
  const spread = sel.one_time.length && sel.one_time.every(o => o.included);
  const pb = adj(sel.per_box);
  const hasIns = (q.spec?.insert || 'none') !== 'none', ins = hasIns ? insOf(sel) : 0, boxPb = pb - ins;
  const order = pb * sel.qty;
  const otLines = spread ? [] : sel.one_time.filter(o => (o.inr > 0 || o.key === 'die') && !o.reused);   // P1: one line per one-time item (the die always: it can be typed)
  const oneT = otLines.reduce((t, o) => t + o.inr, 0), before = order + oneT;
  const otName = o => (o.key === 'die' ? 'Die' : o.key === 'plates' ? 'Plates' : o.key === 'insert_die' ? 'Insert die' : o.label);
  const assumed = (T.assumed || []).length ? el('div', { class: 'tassumed small' }, el('b', {}, 'We assumed: '),
    T.assumed.map((a, i) => el('span', { title: a.why }, `${i ? ' · ' : ''}${a.label.toLowerCase()} ${a.value}`))) : null;
  return el('div', { class: 'panel-card tprice qjpricecard' },
    el('div', { class: 'qjk' }, 'Price'),
    el('div', { class: 'tp-top' },
      el('div', {}, el('div', { class: 'tp-big num' }, inr(boxPb, 2), el('small', {}, hasIns ? ' a box, without the insert' : ' a box')),
        hasIns ? el('div', { class: 'small qjins' }, '+ Insert ', jobChargeInput('insert_per_box', sel.insert_engine, '₹ a box', 'Insert, rupees a box, this job'), ' a box',
          sel.insert_engine === 0 && !sel.insert_job ? el('span', { class: 'muted' }, ' · not priced by you: type it for this job') : null) : null,
        packingRow(sel),
        el('div', { class: 'muted small' }, `${num(sel.qty)} boxes · ${terms.lead_days} working days`),
        T.holds_kg != null ? el('div', { class: 'muted small qjholds' }, `Board holds up to ${T.holds_kg >= 3 ? Math.round(T.holds_kg) : T.holds_kg} kg`) : null,   // Q10
        Q.adjust ? el('div', { class: 'small qjadjnote' }, `This quote ${signed(Q.adjust)} · rates give ${inr(sel.per_box, 2)}`) : null),
      el('dl', { class: 'tp-sum' },
        el('dt', {}, 'Boxes'), el('dd', { class: 'num' }, inr(boxPb * sel.qty, 0)),
        ...(hasIns ? [el('dt', {}, 'Inserts'), el('dd', { class: 'num' }, inr(ins * sel.qty, 0))] : []),
        ...(spread ? [el('dt', { class: 'muted small' }, 'Die and plates included in the box price (your setting)'), el('dd', {})]
          : otLines.flatMap(o => [el('dt', {}, otName(o)), el('dd', { class: 'num' }, o.key === 'die'
            ? el('span', { class: 'qjdie' }, '₹ ', jobChargeInput('die_inr', o.engine_inr, '₹', 'Die, rupees, this job'))
            : o.key === 'plates' ? el('span', { class: 'qjdie' }, '₹ ', jobChargeInput('plates_inr', o.engine_inr, '₹', 'Plates, rupees, this job'))
            : inr(o.inr, 0))])),
        el('dt', {}, `Before GST (${terms.gst_pct}%)`), el('dd', { class: 'num' }, el('b', {}, inr(before, 0))))),
    q.breaks?.length > 1 ? el('table', { class: 'tbreaks' },
      el('thead', {}, el('tr', {}, el('th', {}, 'Quantity'), el('th', {}, hasIns ? 'Box' : 'Per box'), hasIns ? el('th', {}, 'Insert') : null)),      // 17 Dec (user): no Boxes / Order with one-time columns
      el('tbody', {}, q.breaks.map(b => { const bi = hasIns ? insOf(b) : 0; return el('tr', { class: b.qty === sel.qty ? 'sel' : '' }, el('td', {}, num(b.qty)),
        el('td', { class: 'num' }, inr(adj(b.per_box) - bi, 2)), hasIns ? el('td', { class: 'num' }, inr(bi, 2)) : null); }))) : null,
    q.below_min_job ? el('div', { class: 'flag' }, `Order value ${inr(q.below_min_job.value, 0)} is below your minimum job value ${inr(q.below_min_job.min, 0)}. Not added to the price.`) : null,
    q.one_layout && q.breaks?.length > 1 ? el('p', { class: 'muted small' }, `Every quantity on one sheet layout (${q.one_layout.cols * q.one_layout.rows} up), so one die and one set of plates.`) : null,
    T.factor && T.factor !== 1 ? el('p', { class: 'small tp-cal' }, `Includes calibration ×${T.factor.toFixed(3)} (without: ${inr(T.uncalibrated_per_box, 2)}).`) : null,
    assumed,
    factoryAssumed(T.factory_assumed),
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
    el('b', {}, el('span', { class: 'qjstar' }), (lab[m] || m).split(',')[0]),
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
const printLabels = (type, backing) => ({ ...S.cat.enums.print_method, ...(type === 'rigid' || (type === 'carton' && backing === 'card') ? { offset: 'Offset' } : {}),
  ...(type === 'corrugated' ? { offset: 'Offset on board' } : {}) });       // 13 Dec: no litho-lam; offset prints straight onto the board

function briefLine(q) {
  const s = q.spec || {}, E = S.cat.enums, d = (S.cat.designs || []).find(x => x.code === s.design);
  const box = d ? (/^\d/.test(d.code) ? `${d.code} ${d.name}` : d.name) : E.style[s.style] || s.style;
  const board = s.route === 'rigid' ? `${s.greyboard_mm} mm greyboard, ${E.wrap[s.wrap] || s.wrap}`
    : s.route === 'card' ? `${E.carton_board[s.carton_board] || s.carton_board} ${s.carton_gsm} GSM`
      : s.route === 'litholam' ? `${E.carton_board[s.carton_board] || s.carton_board} ${s.carton_gsm} GSM on ${s.flute}-flute`
      : q.board?.label || `${s.ply}-ply ${s.flute}`;
  const print = s.print_method === 'none' ? 'no print' : `${printLabels(s.route === 'rigid' ? 'rigid' : s.material, s.backing)[s.print_method] || s.print_method}, ${s.print_colours} colour${s.print_colours > 1 ? 's' : ''}`;
  const extra = [s.finish && s.finish !== 'none' ? E.finish[s.finish] : null, ...(s.extras || []).map(x => S.cat.choices?.extras?.[x] || x),
    s.closure && s.closure !== 'none' ? E.closure[s.closure] : null, s.insert && s.insert !== 'none' ? E.insert[s.insert] : null].filter(Boolean);
  return `${box}, ${s.inner_dims.map(Math.round).join('×')} mm inner, ${board}, ${print}${extra.length ? ', ' + extra.join(', ') : ''}`;
}

// "Compare with your quote": your price → gap → This quote only | Apply as calibration; line by line folded inside
function compareBox(q) {
  const t = S.tests[S.testType], sel = q.selected, f = testFactor(), types = S.testOpts.types;
  const gap = el('span', { class: 'tgap' });
  const onlyBtn = el('button', { type: 'button', class: 'btn sm', onclick: () => thisQuoteOnly(q) }, 'This quote only');
  const calBtn = el('button', { type: 'button', class: 'btn line sm', onclick: () => applyCalibration(q) }, 'Apply as calibration');
  const paint = () => {
    const v = Number(t.actual), ok = v > 0;
    onlyBtn.disabled = !ok; calBtn.disabled = !ok;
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
  if (Q.applied) status.push(el('div', { class: 'tapplied small' }, el('b', {}, `Calibration ×${Q.applied.factor.toFixed(3)} applied. `), 'Publish to use it on brand quotes. ',
    el('button', { type: 'button', class: 'linkish small', onclick: () => { const p = Q.applied.prev; Q.applied = null; setFactor(p, null); } }, `Undo (back to ×${Q.applied.prev.toFixed(3)})`)));
  const lines = el('details', { class: 'qjlines' }, el('summary', {}, 'Line by line'));
  lines.addEventListener('toggle', () => { if (lines.open && lines.children.length === 1) lines.append(compareCard(q, t)); });
  const d = el('details', { class: 'qjcmp', open: Q.cmpOpen || null },
    el('summary', {}, 'Compare with your quote'),
    el('div', { class: 'qjcmpbody' },
      el('div', { class: 'qjyours' }, el('div', { class: 'lrow' }, el('label', {}, 'Your price a box'), infoBtn('test.actual', 'Your price')), yours, gap),
      el('div', { class: 'qjacts' },
        el('span', { class: 'qjact' }, onlyBtn, infoBtn('test.adjust_pct', 'This quote only')),
        el('span', { class: 'qjact' }, calBtn, infoBtn('calibration.factor', 'Apply as calibration'))),
      el('p', { class: 'muted small' }, `"This quote only" changes this quote's price. "Apply as calibration" calibrates ${TAB_LABEL[S.testType].toLowerCase()} prices only.`),
      twoPointBlock(),
      ...status,
      f !== 1 ? el('div', { class: 'muted small' }, `Calibration now ×${f.toFixed(3)}. `, el('button', { type: 'button', class: 'linkish small', onclick: () => resetFactor() }, 'Reset to ×1')) : null,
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

async function applyCalibration(q) {
  const t = S.tests[S.testType], a = Number(t.actual);
  if (!(a > 0)) return;
  if (!window.confirm(`This changes the ${TAB_LABEL[S.testType].toLowerCase()} prices brands see from you. Apply?`)) return;
  try {
    const r = await req('POST', `/api/makers/${S.id}/calibrate`, { fields: testFields(), actual_per_box: a, data: S.draft });
    if (!r.ok) { toast((r.cannot || []).join(', ') || 'Cannot calibrate this box'); return; }
    Q.adjust = 0;
    Q.applied = { prev: testFactor(), factor: r.factor };
    setFactor(r.factor, r);
  } catch (e) { toast(e.message); }
}

function setFactor(f, r) {
  setp(S.draft, `calibration.by_type.${S.testType}`, f);           // 8.4 (O3): this box type only
  if (r) {
    const s = S.testResult?.spec || {}, d = (S.cat.designs || []).find(x => x.code === s.design);
    const refs = (get(S.draft, 'calibration.references') || []).slice(-9);
    refs.push({ note: `${d ? d.name : s.style}, ${(s.inner_dims || []).map(Math.round).join(' × ')} mm, ${num(r.qty)} boxes`,
      actual_per_box: r.actual_per_box, model_per_box: r.model_per_box, factor: f, at: Math.round(Date.now() / 1000) });
    setp(S.draft, 'calibration.references', refs);
  }
  saveDraft();
  toast(r ? `Calibration ×${f.toFixed(3)} saved. Publish to use it.` : `Calibration back to ×${f.toFixed(3)}.`);
  Q.cmpOpen = true;
  S.testResult = null;
  render();
}
function resetFactor() { Q.applied = null; setFactor(1, null); }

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
  conversion: 'conv', wastage: 'waste', corrugation: 'conv', sheet_pasting: 'conv', pasting: 'conv', cutting: 'conv', joining: 'conv', packing: 'conv', features: 'conv', insert: 'conv',
  print: 'print', finishing: 'finish', hand_work: 'hand', closures: 'hand', other: 'other', margin: 'margin', min_job: 'min_job', tooling: 'tooling' };
const GROUP_LABEL = { board: { corrugated: 'Paper and board', carton: 'Board', rigid: 'Greyboard and wrap paper' }, conv: 'Conversion',
  print: 'Print', finish: 'Finish', hand: 'Hand work and fittings', other: 'Other charges', waste: 'Wastage' };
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

const SPLIT_TONE = { waste: '#C9A227', board: '#B98550', conv: '#5B6478', print: '#2D4F7C', finish: '#7A5BA8', hand: '#3E8A6E', other: '#A9AFBC', margin: '#17794F', min_job: '#8F5B00', tooling: '#A8432B' };
function splitCard(q) {
  const groups = splitGroups(q.selected.cost_split, S.testType).filter(g => g.per_box > 0);
  const tot = groups.reduce((a, g) => a + g.per_box, 0) || 1;
  return el('div', { class: 'panel-card qjsplitcard' },
    el('div', { class: 'qjk' }, 'Cost split', el('span', { class: 'muted' }, ` · a box at ${num(q.selected.qty)}`)),
    el('div', { class: 'qjbarviz', role: 'img', 'aria-label': groups.map(g => `${g.label} ${Math.round(g.per_box / tot * 100)}%`).join(', ') },
      groups.map(g => el('span', { style: { width: `${g.per_box / tot * 100}%`, background: SPLIT_TONE[g.key] || '#A9AFBC' } }))),
    el('div', { class: 'qjlegend' }, groups.map(g => el('div', { class: 'qjlrow' },
      el('i', { style: { background: SPLIT_TONE[g.key] || '#A9AFBC' } }), el('span', {}, g.label),
      el('span', { class: 'num' }, inr(g.per_box, 2)), el('span', { class: 'muted num' }, `${Math.round(g.per_box / tot * 100)}%`)))));
}

// ---- quote text (POST …/quote-text from agent J; a local draft until it answers) and outputs
function localQuoteText(q) {
  const sel = q.selected, terms = q.terms, name = get(S.draft, 'profile.name') || 'Quote';
  const spread = sel.one_time.length && sel.one_time.every(o => o.included);
  const breaks = (q.breaks?.length ? q.breaks : [sel]).map(b => `${num(b.qty)} pcs: ${inr(adj(b.per_box), 2)}/box`).join(' · ');
  const tool = spread || !sel.one_time.length ? '' : `${sel.one_time.map(o => o.label.split(',')[0]).join(' + ')} ${inr(sel.one_time_total, 0)} one-time · `;
  const f = testFields(), where = f.pincode || f.city;
  const asks = [f.needed_in_days > 0 ? `Needed in ${f.needed_in_days} days` : '', f.sample && f.sample !== 'none' ? `${f.sample} sample requested` : ''].filter(Boolean).join(' · ');
  return `*${name}* quote · ${briefLine(q)}\n${breaks}\n${tool}${asks ? asks + '\n' : ''}GST ${terms.gst_pct}% extra · ${terms.freight != null ? `freight to ${where || 'you'} ${inr(terms.freight, 0)} extra` : 'ex-works'} · ${terms.lead_days} working days · valid ${terms.validity_days} days`;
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
  // the text the sticky Copy uses: the server's (J's quote-text), else the local draft
  req('POST', `/api/makers/${S.id}/quote-text`, { form, result: q, adjust_pct: Q.adjust || 0 })
    .then(r => { if (seq === Q.seq && r?.text) { Q.text = r.text; if (pre?.isConnected) pre.textContent = r.text; } }).catch(() => {});
  let pre = null;
  if (m) {
    try {
      m.renderOutputs(outs, jobsCtx(), { form, result: q, adjustPct: Q.adjust || 0, leadText: Q.lead || '', jobId: Q.jobId, name: Q.jobName, phone: Q.jobPhone,
        onField: v => { if ('name' in v) Q.jobName = v.name; if ('phone' in v) Q.jobPhone = v.phone; },
        onSaved: job => { Q.jobId = job.id; Q.jobName = job.name; Q.jobPhone = job.customer_phone || Q.jobPhone; } });
      return;
    } catch { /* fall through to the basic buttons */ }
  }
  pre = el('pre', { class: 'qjquote' }, Q.text);
  outs.before(pre);
  outs.replaceChildren(
    el('button', { type: 'button', class: 'btn sm', onclick: copyQuote }, 'Copy for WhatsApp'),
    el('button', { type: 'button', class: 'btn line sm', disabled: true, title: 'Coming soon' }, 'PDF / Share'),
    el('button', { type: 'button', class: 'btn line sm', disabled: true, title: 'Coming soon' }, 'Save'));
}
async function copyQuote() {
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
    if (Array.isArray(q.debug) && q.debug.length) {   // 13 Dec: the working as equations (pricing.debug_trace), label = expression = result
      const by = q.debug_by_qty || {}, qtys = Object.keys(by).map(Number).sort((a, b) => a - b);
      const work = el('div', {});
      const draw = n => {                              // one quantity's working; the toggles pick which
        const secs = (by[String(n)] || q.debug);
        const varsOf = x => el('div', { class: 'eqsec' }, el('h3', { class: 'section-h' }, x.title),     // 13 Dec: symbol, meaning, value, where it comes from
          el('table', { class: 'eqvars' }, el('colgroup', {}, ['v1', 'v2', 'v3', 'v4'].map(c => el('col', { class: c }))), el('thead', {}, el('tr', {}, ['Variable', 'Meaning', 'Value', 'Source'].map(h => el('th', {}, h)))),
            el('tbody', {}, x.vars.map(r => el('tr', { class: /^Your input/.test(r[3]) ? 'vown' : '' },
              el('td', { class: 'vsym' }, r[0]), el('td', {}, r[1]), el('td', { class: 'vval' }, r[2]), el('td', { class: 'vsrc' }, r[3]))))));
        work.replaceChildren(...secs.map(x => x.vars ? varsOf(x) : el('div', { class: 'eqsec' }, el('h3', { class: 'section-h' }, x.title),
          el('table', { class: 'eqtab' }, el('tbody', {}, (x.rows || []).map(r => Array.isArray(r)
            ? el('tr', {}, el('th', {}, r[0]), el('td', { class: 'eqx' }, ...(r[1] ? String(r[1]).split(' · ').map((x, i) => el('div', {}, (i ? '' : '= ') + x)) : [''])),     // 16 Dec: one sum a line
                el('td', { class: 'eqr' }, `= ${x.title === '1 · Box size' ? withInches(r[2]) : r[2]}`))
            : el('tr', {}, el('td', { colspan: 3 }, r))))))));
        tg.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(Number(b.dataset.q) === n)));
      };
      const tg = el('div', { class: 'eqqty', role: 'group', 'aria-label': 'Quantity' },
        qtys.map(n => el('button', { type: 'button', 'data-q': n, onclick: () => draw(n) }, `${num(n)} boxes`)));
      body.append(el('p', { class: 'muted small' }, `Priced as: ${briefLine(q)}.`), qtys.length > 1 ? tg : null, work);
      draw(q.selected.qty);
      return;
    }
    body.append(...[el('p', { class: 'muted small' }, `Priced as: ${briefLine(q)}.`),
      rigid ? null : el('div', {}, dielineStats(q.geometry, q.layout)),
      el('h3', { class: 'section-h' }, 'Production routing'), routingTable(q.routing),
      el('ul', { class: 'explain' }, q.explain.map(x => el('li', {}, x)))].filter(Boolean));
  });
  return box;
}

init();

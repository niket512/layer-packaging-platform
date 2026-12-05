// Factory workspace: Factory & capability (slow-changing) and Quotation (fast-changing rates), both autosaved
// in this browser and published to Snaplogo; box designs and dies the factory holds; test and calibrate;
// the quote-request inbox and review.
import '../shared/admin.js';               // admin key on every API call (ADMIN_KEY)
import { api } from '../shared/api.js';
import { el, inr, num, dims, store, debounce, ago } from '../shared/util.js';
import { createBoxViewer } from '../shared/box3d.js';
import { renderDieline, dielineStats, renderSheet } from '../shared/dieline.js';
import { quoteBreakdown, statusPill, routingTable } from '../shared/quote-view.js';
import { drawBox } from '../shared/boxart.js';

const S = { cat: null, makers: [], id: null, server: null, draft: null, view: 'inbox', inbox: [], jump: null,
  filter: 'todo', open: null, sample: 'litho_mailer', test: null, testResult: null, edits: null,
  makerApi: null, serverDesigns: null };     // makerApi: true once the designs / files / dies endpoints answer, false on 404
const VIEWS = ['factory', 'quote', 'test', 'designs', 'inbox'];
const OLD_STEPS = ['profile', 'capability', 'board', 'operations', 'making', 'finishing', 'commercial'];   // #view=ratecard&step=N
const $ = id => document.getElementById(id);
const clone = o => JSON.parse(JSON.stringify(o ?? null));
const get = (o, p) => p.split('.').reduce((a, k) => (a == null ? a : a[k]), o);
const setp = (o, p, v) => { const ks = p.split('.'); const last = ks.pop(); ks.reduce((a, k) => (a[k] ??= {}), o)[last] = v; };
const draftKey = () => `snaplogo.maker.draft.${S.id}`;
const FIXED_GRADES = ['standard', 'medium', 'heavy', 'extra_heavy'];
const WASTE_DEFAULT = {
  setup_sheets: { slot_crease: 10, die_cut: 25, rotary_die: 60, digital_cut: 3, flexo_per_colour: 20, offset_per_colour: 60, digital: 5, lamination: 15 },
  run_pct: { plain: 2.0, flexo: 3.0, offset: 4.0, digital: 1.5, die_cut: 1.0, complex_die: 1.5 },
};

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

// ---------------------------------------------------------------- boot
async function init() {
  try {
    [S.cat, S.makers] = await Promise.all([api.catalog(), api.makers()]);
  } catch {
    $('view').append(el('div', { class: 'error-box' }, 'Cannot reach the Quote Studio server. Start it with python3 backend/server.py.'));
    return;
  }
  const cur = store('snaplogo.maker.current');
  S.view = store('snaplogo.maker.view') || 'inbox';
  if (S.view === 'ratecard') S.view = 'factory';
  if (!VIEWS.includes(S.view)) S.view = 'inbox';
  const hash = readHash();
  await loadMaker(hash.get('maker') || (S.makers.some(m => m.id === cur) ? cur : S.makers[0]?.id));
  if (hash.get('q')) { S.view = 'inbox'; S.open = hash.get('q'); render(); }
  window.addEventListener('hashchange', async () => {           // a deep link opened while the page is up
    const h = readHash();
    if (h.get('maker') && h.get('maker') !== S.id) await loadMaker(h.get('maker'));
    if (h.get('q')) { S.view = 'inbox'; S.open = h.get('q'); }
    render();
  });
  document.querySelectorAll('.side button').forEach(b => b.addEventListener('click', () => go(b.dataset.view)));
  $('makerSel').addEventListener('change', e => loadMaker(e.target.value));
  $('newMaker').addEventListener('click', newMaker);
  setInterval(() => { if (!document.hidden && S.view === 'inbox' && !S.open) refreshInbox(); }, 10000);
}

// deep links: #view=factory|quote|designs|test|inbox, &sec=<section id or family>, #q=QUOTE_ID, &maker=ID;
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
  return hash;
}

function go(view, jump) {
  S.view = view; S.open = null; S.jump = jump || null;
  store('snaplogo.maker.view', view === 'designs' ? 'factory' : view);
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
  syncServerOwned();
  S.open = null; S.testResult = null;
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
  toast('Factory created. Fill in your factory and rates, then publish.');
}

function isDirty() { return JSON.stringify(S.draft) !== JSON.stringify(S.server.data); }

// Which view has unpublished changes: Factory & capability owns profile, capability and which operations
// are switched on; Quotation owns everything else.
function viewParts(d) {
  d = clone(d) || {};
  const fac = { profile: d.profile, capability: d.capability,
    ops: Object.fromEntries(Object.entries(d.operations || {}).map(([k, o]) => [k, !!o?.offered])) };
  delete d.profile; delete d.capability; delete d.dies;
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
    S.server = await api.makerSave(S.id, S.draft);
    S.draft = clone(S.server.data);
    syncServerOwned();
    store(draftKey(), null);
    S.makers = await api.makers();
    toast('Published. New quotes use these rates.');
  } catch (e) { toast(e.message); }
  renderHeader(); render();
}

function discard() {
  if (!confirm('Discard the changes saved in this browser and go back to what you last published?')) return;
  store(draftKey(), null);
  S.draft = clone(S.server.data);
  syncServerOwned();
  renderHeader(); render();
}

function renderHeader() {
  $('makerSel').replaceChildren(...S.makers.map(m => el('option', { value: m.id, selected: m.id === S.id }, `${m.name}${m.city ? ' · ' + m.city : ''}`)));
  const dv = S.draft && S.server ? dirtyViews() : {};
  $('draftFactory').textContent = dv.factory ? 'Unpublished' : '';
  $('draftQuote').textContent = dv.quote ? 'Unpublished' : '';
  const todo = S.inbox.filter(q => q.status === 'estimate' || q.status === 'needs_review').length;
  $('inboxCount').textContent = todo || '';
  $('inboxCount').className = 'badge' + (todo ? ' hot' : '');
  const side = S.view === 'designs' ? 'factory' : S.view;
  const nav = document.querySelector('.side');
  document.querySelectorAll('.side button').forEach(b => {
    b.classList.toggle('on', b.dataset.view === side);
    if (b.dataset.view === side) {
      b.setAttribute('aria-current', 'page');
      if (nav.scrollWidth > nav.clientWidth + 4) nav.scrollLeft = Math.max(0, b.offsetLeft - 8);   // phone: the row scrolls sideways
    } else b.removeAttribute('aria-current');
  });
}

function render() {
  renderHeader();
  const v = $('view');
  const y = window.scrollY, same = v.dataset.view === S.view;
  v.replaceChildren();
  v.dataset.view = S.view;
  if (S.view === 'factory' || S.view === 'quote') v.append(rateView(S.view));
  else if (S.view === 'designs') v.append(designsView());
  else if (S.view === 'test') v.append(testView());
  else v.append(S.open ? reviewView() : inboxView());
  if (S.jump) {
    const target = document.getElementById('sec-' + S.jump) || document.getElementById('fam-' + S.jump);
    S.jump = null;
    if (target) requestAnimationFrame(() => target.scrollIntoView({ block: 'start' }));
  } else if (same) window.scrollTo(0, y);
}

// ---------------------------------------------------------------- rate card fields
// A field shows only when its condition holds: "path=value", "path~value" (list contains), "path";
// "a|b" = either; "a&b|c" = a and (b or c).
function shown(when) {
  if (!when) return true;
  return when.split('&').every(group => group.split('|').some(c => {
    if (c.includes('~')) { const [p, v] = c.split('~'); return (get(S.draft, p) || []).map(String).includes(v); }
    if (c.includes('=')) { const [p, v] = c.split('='); return String(get(S.draft, p)) === v; }
    return !!get(S.draft, c);
  }));
}

const SELECTS = ['method', 'tooling', 'board_source', 'board_unit'];
const numOrNull = v => (v === '' ? null : Number(v));

function fieldInput(path, label, unit, help) {
  const val = get(S.draft, path);
  // choices that can show or hide other fields re-draw the form; typed numbers don't (keeps focus)
  const change = (v, redraw) => { setp(S.draft, path, v); saveDraft(); livePreview(); if (redraw) render(); };
  let input;
  if (unit.startsWith('multi:')) {
    const choices = S.cat.choices[unit.slice(6)];
    const cur = new Set((val || []).map(String));
    input = el('div', { class: 'chips', role: 'group', 'aria-label': label }, Object.entries(choices).map(([k, t]) => el('button', {
      type: 'button', class: 'chip' + (cur.has(k) ? ' on' : ''), 'aria-pressed': cur.has(k) ? 'true' : 'false',
      onclick: () => {
        cur.has(k) ? cur.delete(k) : cur.add(k);
        change(Object.keys(choices).filter(x => cur.has(x)).map(x => unit === 'multi:ply' ? Number(x) : x), true);
      },
    }, t)));
  } else if (unit === 'bool') {
    input = el('label', { class: 'toggle' }, el('input', { type: 'checkbox', checked: !!val, onchange: e => change(e.target.checked, true) }), 'Yes');
  } else if (unit === 'mm×mm') {
    const a = el('input', { type: 'number', value: val?.[0] ?? '', 'aria-label': label + ' width' });
    const b = el('input', { type: 'number', value: val?.[1] ?? '', 'aria-label': label + ' length' });
    const ch = () => change([Number(a.value), Number(b.value)]);
    a.oninput = b.oninput = ch;
    input = el('div', { class: 'pair' }, a, el('span', { class: 'muted' }, '×'), b);
  } else if (SELECTS.includes(unit)) {
    input = el('select', { onchange: e => change(e.target.value, true) },
      Object.entries(S.cat.choices[unit]).map(([k, t]) => el('option', { value: k, selected: val === k }, t)));
  } else if (unit === 'colours') {
    input = el('select', { onchange: e => change(Number(e.target.value)) },
      [0, 1, 2, 3, 4, 5, 6].map(n => el('option', { value: n, selected: val === n }, n)));
  } else if (unit === 'table:paper_bf') {
    input = el('div', { class: 'bfgrid' }, Object.keys(val || {}).sort((x, y) => x - y).map(bf => el('label', { class: 'bfcell' },
      el('span', {}, `${bf} BF`),
      el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', value: val[bf], 'aria-label': `${bf} BF kraft, rupees per kg`,
        oninput: e => { setp(S.draft, `${path}.${bf}`, numOrNull(e.target.value)); saveDraft(); livePreview(); } }),
      el('em', {}, '₹/kg')))));
  } else if (unit === 'table:grades') {
    input = gradesEditor(path);
  } else if (unit === 'date') {
    input = el('input', { type: 'date', value: val || '', oninput: e => change(e.target.value) });
  } else if (unit === '' || typeof val === 'string' && isNaN(Number(val))) {
    input = el('input', { type: 'text', value: val ?? '', oninput: e => change(e.target.value) });
  } else {
    input = el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', value: val ?? '',
      oninput: e => change(numOrNull(e.target.value)) }), el('em', {}, unit));
  }
  const wide = unit.startsWith('multi:') || unit.startsWith('table:');
  return el('div', { class: 'field' + (wide ? ' wide' : '') }, el('label', {}, label), input, help ? el('div', { class: 'help' }, help) : null);
}

// ---------------------------------------------------------------- board grades (any number; the first four keep their names)
const GRADE_LAYERS = [['top', 'Top liner', 'liner'], ['medium', 'Flute', null], ['inner', 'Inner liner', 'liner']];

function gradesEditor(path) {
  const grades = get(S.draft, path) || {};
  const keys = [...FIXED_GRADES.filter(k => grades[k]), ...Object.keys(grades).filter(k => !FIXED_GRADES.includes(k))];
  const val = (g, layer, legacy, what) => g[`${layer}_${what}`] ?? (legacy ? g[`${legacy}_${what}`] : null) ?? '';
  const edit = (key, prop, v) => {
    const g = get(S.draft, `${path}.${key}`) || {};
    for (const [layer, , legacy] of GRADE_LAYERS) for (const what of ['gsm', 'bf'])    // old cards: liner = top and inner
      if (legacy && g[`${layer}_${what}`] == null && g[`${legacy}_${what}`] != null) g[`${layer}_${what}`] = g[`${legacy}_${what}`];
    g[prop] = v;
    setp(S.draft, `${path}.${key}`, g);
    saveDraft(); livePreview();
  };
  const addGrade = () => {
    let n = 1;
    while (grades[`custom_${n}`]) n++;
    const base = grades.standard || {};
    const g = { top_paper: base.top_paper || 'kraft' };
    for (const [layer, , legacy] of GRADE_LAYERS) for (const what of ['gsm', 'bf']) g[`${layer}_${what}`] = Number(val(base, layer, legacy, what)) || null;
    setp(S.draft, `${path}.custom_${n}`, g);
    saveDraft(); livePreview(); render();
  };
  const remove = key => {
    const g = get(S.draft, path);
    delete g[key];
    saveDraft(); livePreview(); render();
  };
  // a grade is known by its papers, not a name: "150/120/150 GSM · BF 18"
  const gradeTitle = g => {
    const v = (layer, legacy, what) => val(g, layer, legacy, what);
    const gsm = GRADE_LAYERS.map(([l, , lg]) => v(l, lg, 'gsm') || '–').join('/');
    const bfs = GRADE_LAYERS.map(([l, , lg]) => v(l, lg, 'bf') || '–');
    return `${gsm} GSM · BF ${new Set(bfs).size === 1 ? bfs[0] : bfs.join('/')}`;
  };
  const rows = keys.map(key => {
    const g = grades[key] || {};
    const fixed = FIXED_GRADES.includes(key);
    const name = el('b', { class: 'gname' }, gradeTitle(g));
    const paper = el('select', { 'aria-label': 'Top paper', onchange: e => edit(key, 'top_paper', e.target.value) },
      Object.entries(S.cat.choices.top_paper).map(([k, t]) => el('option', { value: k, selected: (g.top_paper || 'kraft') === k }, t)));
    const offered = el('label', { class: 'toggle small goffered', title: 'Untick to hide this grade from brands' },
      el('input', { type: 'checkbox', checked: g.offered !== false, onchange: e => { edit(key, 'offered', e.target.checked); e.target.closest('.grade').classList.toggle('off', !e.target.checked); } }),
      'Offered');
    const layers = GRADE_LAYERS.map(([layer, title, legacy]) => el('div', { class: 'glayer' },
      el('span', { class: 'gl' }, title, el('span', { class: 'glu' }, ' GSM · BF')),
      ['gsm', 'bf'].map(what => el('input', { type: 'number', step: 'any', min: what === 'gsm' ? 60 : 10, max: what === 'gsm' ? 500 : 45,
        value: val(g, layer, legacy, what), placeholder: what === 'gsm' ? 'GSM 60–500' : 'BF 10–45',
        'aria-label': `${title} ${what.toUpperCase()}`, oninput: e => {
          edit(key, `${layer}_${what}`, numOrNull(e.target.value));
          e.target.closest('.grade').querySelector('.gname').textContent = gradeTitle(get(S.draft, `${path}.${key}`) || {});
        } }))));
    return el('div', { class: 'grade' + (g.offered === false ? ' off' : '') },
      el('div', { class: 'ghead' }, name, offered,
        el('label', { class: 'gpaper' }, el('span', { class: 'muted small' }, 'Top paper'), paper),
        fixed ? el('span', { class: 'gfixed muted small', title: 'One of your four base grades, light to heavy; we suggest from these by product weight. Change the papers freely.' }, 'Base grade')
          : el('button', { type: 'button', class: 'btn ghost sm', 'aria-label': `Remove grade ${gradeTitle(g)}`, onclick: () => remove(key) }, 'Remove')),
      el('div', { class: 'glayers' }, layers));
  });
  return el('div', { class: 'grades' }, rows,
    el('button', { type: 'button', class: 'btn line sm', onclick: addGrade }, '+ Add a grade'));
}

// ---------------------------------------------------------------- operations
const opName = k => (S.cat.operations.find(o => o.key === k) || {}).label || k;

function opsToggles() {
  const ops = S.draft.operations || {};
  return el('div', { class: 'ops optoggles wide' }, S.cat.operations.map(o => {
    const on = !!ops[o.key]?.offered;
    return el('label', { class: 'opcard optoggle' + (on ? ' on' : '') },
      el('input', { type: 'checkbox', checked: on, 'aria-label': `We do ${o.label}`,
        onchange: e => { setp(S.draft, `operations.${o.key}.offered`, e.target.checked); saveDraft(); livePreview(); render(); } }),
      el('span', {}, el('b', {}, o.label), el('span', { class: 'muted small' }, ' ', o.what, ' Used for: ', o.used_for, '.')));
  }));
}

function opsRates() {
  // every operation is listed: the ones you run with their rates, the rest as one line with a switch
  const ops = S.draft.operations || {};
  const toggle = (o, v) => { setp(S.draft, `operations.${o.key}.offered`, v); saveDraft(); livePreview(); render(); };
  const on = S.cat.operations.filter(o => ops[o.key]?.offered), off = S.cat.operations.filter(o => !ops[o.key]?.offered);
  return el('div', { class: 'ops wide' }, on.map(o => el('div', { class: 'opcard on' },
    el('div', { class: 'ophead' }, el('b', {}, o.label),
      o.placeholder ? el('span', { class: 'badge warn', title: 'No public Indian rate was found. The default is our estimate.' }, 'Estimate, please confirm') : null,
      el('label', { class: 'toggle small opswitch', title: 'Untick if you stop running this' },
        el('input', { type: 'checkbox', checked: true, onchange: e => toggle(o, e.target.checked) }), 'I run this')),
    el('div', { class: 'formgrid' }, o.fields.map(([k, lab, unit]) => fieldInput(`operations.${o.key}.${k}`, lab, unit, ''))))),
  off.length ? el('div', { class: 'opsoff' }, el('div', { class: 'muted small' }, `Not run at your factory (${off.length}). Switch one on to give its rate:`),
    off.map(o => el('label', { class: 'opoff' },
      el('input', { type: 'checkbox', checked: false, onchange: e => toggle(o, e.target.checked) }),
      el('b', {}, o.label), el('span', { class: 'muted small' }, ' · ', o.fields.map(f => f[1].toLowerCase()).join(', '))))) : null,
  el('div', { class: 'muted small' }, 'Switch operations on or off in ',
    el('button', { type: 'button', class: 'linkish', onclick: () => go('factory', 'ops') }, 'Factory & capability'), '.'));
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
  const flat = get(S.draft, 'materials.wastage.mode') === 'flat';     // old cards keep one flat %
  const setMode = m => { setp(S.draft, 'materials.wastage.mode', m); saveDraft(); livePreview(); render(); };
  const seg = el('div', { class: 'seg', role: 'group', 'aria-label': 'How wastage is worked out' },
    el('button', { type: 'button', class: flat ? 'on' : '', 'aria-pressed': flat ? 'true' : 'false', onclick: () => setMode('flat') }, 'Simple %'),
    el('button', { type: 'button', class: flat ? '' : 'on', 'aria-pressed': flat ? 'false' : 'true', onclick: () => setMode('dynamic') }, 'Per job (recommended)'));
  if (flat) {
    return el('div', { class: 'wide wastage' }, seg,
      el('p', { class: 'wnote', style: { marginTop: '10px' } }, 'One percentage added to every job, whatever the box. Per job is fairer: short runs carry their set-up sheets, long runs don\'t pay for them.'),
      el('div', { class: 'formgrid' }, fieldInput('materials.wastage_pct', 'Wastage', '%', 'Sheets lost in set-up and trimming')));
  }
  const ex = el('div', { class: 'wexample', 'aria-live': 'polite' }, wastageExample());
  const cell = (group, [k, label, when], unit) => shown(when) ? el('div', { class: 'field' }, el('label', {}, label),
    el('div', { class: 'unit' }, el('input', { type: 'number', step: 'any', min: 0, value: wastageVal(group, k), 'aria-label': `${label}, ${unit}`,
      oninput: e => {
        setp(S.draft, `materials.wastage.${group}.${k}`, numOrNull(e.target.value));
        setp(S.draft, 'materials.wastage.mode', 'dynamic');
        saveDraft(); livePreview(); ex.textContent = wastageExample();
      } }),
    el('em', {}, unit))) : null;
  return el('div', { class: 'wide wastage' }, seg,
    el('p', { class: 'wnote', style: { marginTop: '10px' } }, 'Applied per box route: each quote adds the set-up sheets of every step that box goes through, plus the running loss for its print method and die.'),
    ex,
    el('h3', { class: 'subh' }, 'Set-up sheets, per operation'),
    el('div', { class: 'formgrid three' }, S.cat.wastage.setup_sheets.map(f => cell('setup_sheets', f, 'sheets'))),
    el('h3', { class: 'subh' }, 'Running wastage, by process'),
    el('div', { class: 'formgrid three' }, S.cat.wastage.run_pct.map(f => cell('run_pct', f, '%'))));
}

// ---------------------------------------------------------------- designs
const famLabel = k => (S.cat.families.find(f => f.key === k) || {}).label || k;
const codeLabel = c => (/^\d/.test(c) ? `FEFCO ${c}` : c);
const designByCode = c => S.cat.designs.find(d => d.code === String(c));

// Can this factory make the design with the operations switched on in the draft? The server's answer
// (GET /api/makers/<id>/designs) is used while the draft's operations match what is published.
function canMake(d) {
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

const designsChosen = () => Array.isArray(S.draft.capability?.designs);
function selectedDesigns() {
  const c = S.draft.capability || {};
  if (Array.isArray(c.designs)) return new Set(c.designs.map(String));
  const styles = new Set(c.styles || []);            // not chosen yet: what the box styles and operations allow
  return new Set(S.cat.designs.filter(d => styles.has(d.base) && canMake(d).ok).map(d => d.code));
}

// Saves the list, and keeps the older "box styles" in step: a design prices on its base style.
function setDesigns(set) {
  setp(S.draft, 'capability.designs', S.cat.designs.filter(d => set.has(d.code)).map(d => d.code));
  const bases = new Set(S.cat.designs.filter(d => set.has(d.code)).map(d => d.base));
  if (bases.size) setp(S.draft, 'capability.styles', Object.keys(S.cat.enums.style).filter(k => bases.has(k)));
  saveDraft(); livePreview();
}

function familiesWithDesigns() {
  return S.cat.families.map(f => ({ ...f, designs: S.cat.designs.filter(d => d.family === f.key) })).filter(f => f.designs.length);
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

function designsBlock() {
  const sel = selectedDesigns();
  const fams = familiesWithDesigns();
  const blocked = S.cat.designs.filter(d => sel.has(d.code) && !canMake(d).ok);
  return el('div', { class: 'wide designs-block' },
    designsChosen() ? null : el('div', { class: 'readiness' }, `Not chosen yet. Until you do, we assume the ${sel.size} designs that match the box styles you set up earlier.`),
    el('div', { class: 'famgrid' }, fams.map(f => {
      const n = f.designs.filter(d => sel.has(d.code)).length;
      const hero = designByCode(f.hero) || f.designs[0];
      return el('button', { type: 'button', class: 'famcard' + (n ? ' on' : ''), onclick: () => go('designs', f.key),
        'aria-label': `${f.label}: ${n} of ${f.designs.length} designs selected. Choose designs` },
        boxArt(hero), el('b', {}, f.label), el('span', { class: 'cnt' }, `${n} of ${f.designs.length} selected`));
    })),
    blocked.length ? el('div', { class: 'flags' }, el('div', { class: 'flag' },
      `${blocked.length} selected design${blocked.length > 1 ? 's need' : ' needs'} an operation you haven't switched on: `,
      blocked.slice(0, 4).map(d => d.name).join(', '), blocked.length > 4 ? '…' : '')) : null,
    el('div', { class: 'brow' },
      el('button', { type: 'button', class: 'btn', onclick: () => go('designs') }, 'Choose designs'),
      S.makerApi === false ? null : el('span', { class: 'muted small or' }, 'or'),
      uploadControl()),
    uploadedFiles());
}

function designsView() {
  const fams = familiesWithDesigns();
  let sel = selectedDesigns();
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
    setDesigns(sel);
    refresh();
  };
  const pub = el('button', { type: 'button', class: 'btn', onclick: publish }, 'Publish to Snaplogo');
  const wrap = el('div', { class: 'dview' },
    el('button', { type: 'button', class: 'btn ghost sm', onclick: () => go('factory', 'designs') }, '← Factory & capability'),
    el('h1', { style: { marginTop: '8px' } }, 'Box designs you make'),
    el('p', { class: 'lead' }, 'Tick every design you make. Brands only see the designs you tick. Rather not go through them? Upload a PDF of your boxes and Snaplogo maps them for you within a day.'),
    designsChosen() ? null : el('div', { class: 'readiness', style: { marginBottom: '12px' } },
      'Preselected from the box styles you set up earlier. Change anything to save your own list.'),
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
        can.ok ? null : el('span', { class: 'need' }, can.why, '. ',
          el('button', { type: 'button', class: 'linkish', onclick: e => { e.preventDefault(); go('factory', 'ops'); } }, 'Operations you run')));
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
    el('button', { type: 'button', class: 'btn line', onclick: () => go('factory', 'designs') }, 'Done'), pub));
  refresh();
  return wrap;
}

// ---------------------------------------------------------------- dies the factory holds
const FLUTES = () => [...(S.draft.capability?.flutes || ['E', 'B', 'C']), 'BC', 'EB'];

function diesBlock() {
  const dies = S.draft.dies || [];
  const list = dies.length ? el('div', { class: 'dies' },
    el('div', { class: 'die head', 'aria-hidden': 'true' }, ['Design', 'Inside L × W × H', 'Flute', 'Ups', 'Client', 'Note', ''].map(t => el('span', {}, t))),
    dies.map(d => {
      const ds = designByCode(d.design);
      return el('div', { class: 'die' },
        el('span', { class: 'dname' }, el('b', {}, ds ? ds.name : d.design), el('span', { class: 'muted small' }, ' ', codeLabel(d.design || ''), ' · ', d.id)),
        el('span', { 'data-l': 'Inside' }, dims(d.inner_mm)),
        el('span', { 'data-l': 'Flute' }, d.flute || '–', d.kind === 'rotary' ? ' · rotary' : ''),
        el('span', { 'data-l': 'Ups' }, d.ups || '–'),
        el('span', { 'data-l': 'Client' }, d.client || '–'),
        d.note || d.file_url ? el('span', { 'data-l': 'Note' }, d.note || '', d.file_url ? el('a', { href: d.file_url, target: '_blank', rel: 'noopener', class: 'small' }, ' Dieline PDF') : null) : el('span'),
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
    S.makerApi === false ? el('p', { class: 'muted small' }, 'Adding dies is not open yet.') : dieForm());
}

function dieForm() {
  const fams = familiesWithDesigns();
  const design = el('select', { 'aria-label': 'Design' }, fams.map(f => el('optgroup', { label: f.label },
    f.designs.map(d => el('option', { value: d.code }, `${d.name} · ${codeLabel(d.code)}`)))));
  const sel = selectedDesigns();
  const first = S.cat.designs.find(d => sel.has(d.code));
  if (first) design.value = first.code;
  const n = ph => el('input', { type: 'number', min: 1, placeholder: ph, 'aria-label': `Inside ${ph}, mm` });
  const L = n('L'), W = n('W'), Hh = n('H');
  const flute = el('select', { 'aria-label': 'Flute' }, el('option', { value: '' }, '–'), FLUTES().map(f => el('option', { value: f }, f)));
  const ups = el('input', { type: 'number', min: 1, max: 48, value: 1, 'aria-label': 'Ups on the die' });
  const kind = el('select', { 'aria-label': 'Die type' }, el('option', { value: 'flat' }, 'Flat die'),
    el('option', { value: 'rotary', selected: !S.draft.operations?.die_cut?.offered && S.draft.operations?.rotary_die?.offered }, 'Rotary die'));
  const client = el('input', { type: 'text', placeholder: 'Optional', 'aria-label': 'Client' });
  const note = el('input', { type: 'text', placeholder: 'Optional', 'aria-label': 'Note' });
  const file = el('input', { type: 'file', accept: 'application/pdf,image/png,image/jpeg', 'aria-label': 'Dieline PDF (optional)' });
  const add = async () => {
    const inner = [L, W, Hh].map(i => Number(i.value));
    if (!inner.every(x => x > 0)) { toast('Enter the inside size L × W × H in mm'); return; }
    const body = { design: design.value, inner_mm: inner, flute: flute.value || undefined, ups: Number(ups.value) || 1, kind: kind.value,
      client: client.value.trim() || undefined, note: note.value.trim() || undefined };
    try {
      if (file.files[0]) body.file = await readFile(file.files[0]);
      applyMaker(await req('POST', `/api/makers/${S.id}/dies`, body));
      toast('Die saved. Matching quotes skip the die charge.');
      render();
    } catch (e) { toast(e.status === 404 ? 'Adding dies is not open yet.' : e.message); }
  };
  return el('details', { class: 'dieform', open: !(S.draft.dies || []).length },
    el('summary', {}, '+ Add a die'),
    el('div', { class: 'formgrid', style: { marginTop: '10px' } },
      el('div', { class: 'field wide' }, el('label', {}, 'Design'), design),
      el('div', { class: 'field' }, el('label', {}, 'Inside size, mm (L × W × H)'), el('div', { class: 'row3' }, L, W, Hh)),
      el('div', { class: 'field' }, el('label', {}, 'Flute and ups'), el('div', { class: 'row2' }, flute, ups)),
      el('div', { class: 'field' }, el('label', {}, 'Die type'), kind),
      el('div', { class: 'field' }, el('label', {}, 'Client'), client),
      el('div', { class: 'field' }, el('label', {}, 'Note'), note),
      el('div', { class: 'field wide' }, el('label', {}, 'Dieline PDF (optional)'), file)),
    el('button', { type: 'button', class: 'btn', style: { marginTop: '12px' }, onclick: add }, 'Save die'));
}

// ---------------------------------------------------------------- the two rate views
const VIEW_TEXT = {
  factory: ['Factory & capability', 'What you make, for whom, and how. Set it once; change it when you add a machine, a design or a die.'],
  quote: ['Quotation', 'Your rates. Update them when mill rates change: every new quote uses what you last published.'],
};

function sectionCard(sec) {
  const body = el('div', { class: 'formgrid' }, sec.fields.filter(f => shown(f[4])).map(f => fieldInput(...f)));
  if (sec.ops === 'toggle') body.append(opsToggles());
  if (sec.ops === 'rates') body.append(opsRates());
  if (sec.special === 'designs') body.append(designsBlock());
  if (sec.special === 'dies') body.append(diesBlock());
  if (sec.special === 'wastage') body.append(wastageBlock());
  if (!body.childElementCount) return null;          // nothing applies to this factory (e.g. no finishes offered)
  return el('section', { class: 'panel-card sec', id: 'sec-' + sec.id, 'aria-labelledby': 'h-' + sec.id },
    el('h2', { id: 'h-' + sec.id }, sec.title),
    sec.intro ? el('p', { class: 'muted small intro' }, sec.intro) : null, body);
}

function savebarState() {
  return isDirty() ? 'Saved in this browser. Not published yet: live quotes still use your last published rates.'
    : 'Published. Matches what Snaplogo uses for your quotes.';
}
function updateSavebar() {
  const bar = document.querySelector('.savebar[data-rate]');
  if (!bar) return;
  const st = bar.querySelector('.state');
  st.textContent = savebarState();
  st.classList.toggle('dirty', isDirty());
  bar.querySelector('[data-discard]').classList.toggle('hidden', !isDirty());
  bar.querySelector('[data-publish]').disabled = !isDirty();
}

function rateView(view) {
  const secs = S.cat.rate_sections.filter(s => (s.view || 'quote') === view);
  const [title, lead] = VIEW_TEXT[view];
  const wrap = el('div');
  wrap.append(el('div', { class: 'vhead' }, el('h1', {}, title),
    view === 'quote' ? el('span', { class: 'badge warn' }, 'Update when mill rates change') : null),
  el('p', { class: 'lead' }, lead));
  const left = el('div', { class: 'secs' },
    el('nav', { class: 'chips jump', 'aria-label': 'Jump to' }, secs.map(s => el('button', { type: 'button', class: 'chip',
      onclick: () => document.getElementById('sec-' + s.id)?.scrollIntoView({ block: 'start', behavior: 'smooth' }) }, s.title))),
    secs.map(sectionCard),
    el('div', { class: 'savebar sticky', 'data-rate': '1' },
      el('span', { class: 'state' + (isDirty() ? ' dirty' : '') }, savebarState()),
      el('button', { type: 'button', class: 'btn ghost sm' + (isDirty() ? '' : ' hidden'), 'data-discard': '1', onclick: discard }, 'Discard changes'),
      el('button', { type: 'button', class: 'btn line', onclick: () => go(view === 'factory' ? 'quote' : 'factory') },
        view === 'factory' ? 'Quotation →' : '← Factory & capability'),
      el('button', { type: 'button', class: 'btn', 'data-publish': '1', disabled: !isDirty(), onclick: publish }, 'Publish to Snaplogo')));
  const live = el('aside', { class: 'live panel-card', id: 'live' });
  wrap.append(el('div', { class: 'rc' }, left, live));
  setTimeout(livePreview, 0);
  return wrap;
}

const livePreview = debounce(async () => {
  const host = $('live');
  if (!host) return;
  const sample = S.cat.samples.find(s => s.id === S.sample);
  const head = [el('h3', {}, 'Live sample quote'), el('div', { class: 'big' }, 'Updates as you type, using your unpublished rates.'),
    el('div', { class: 'chips' }, S.cat.samples.map(s => el('button', { type: 'button', class: 'chip' + (s.id === S.sample ? ' on' : ''),
      onclick: () => { S.sample = s.id; livePreview(); } }, s.label))),
    el('div', { class: 'muted small' }, sample.detail)];
  let body;
  try {
    const q = await api.price({ rate_card: S.draft, spec: sample.spec, breaks: [500, 1000, 2000, 5000] });
    if (!q.can_make) {
      body = [el('div', { class: 'flags' }, q.cannot.map(c => el('div', { class: 'flag no' }, c))),
        el('p', { class: 'muted small' }, 'You can\'t make this sample with your current capabilities, so such briefs won\'t reach you.')];
    } else {
      body = [el('table', { class: 'mini' }, q.breaks.map(b => el('tr', {}, el('td', {}, `${num(b.qty)} boxes`),
        el('td', { class: 'num' }, inr(b.per_box, 2) + ' a box')))),
      el('div', { class: 'muted small' }, `One-time: ${q.selected.one_time.map(o => `${o.label} ${inr(o.inr, 0)}`).join(' · ') || 'none'}`),
      q.review.length ? el('div', { class: 'flags' }, q.review.map(c => el('div', { class: 'flag' }, c))) : null,
      el('details', { style: { marginTop: '10px' } }, el('summary', { class: 'small' }, 'Breakdown at 1,000'), quoteBreakdown(q.selected))];
    }
  } catch (e) {
    body = [el('div', { class: 'error-box' }, e.message)];
  }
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
    return el('button', { type: 'button', class: 'qitem', onclick: () => { S.open = q.id; S.edits = null; render(); } },
      el('div', {}, el('div', { class: 't' }, title),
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
  const rows = ['style', 'inner_dims', 'product_dims', 'items_per_box', 'ply', 'flute', 'board_colour', 'print_method', 'print_colours',
    'print_sides', 'finish', 'insert', 'quantity', 'quantity_breaks', 'city', 'pincode', 'needed_in_days', 'artwork', 'sample', 'notes']
    .filter(k => f[k]).map(k => [el('dt', {}, S.cat.fields[k]), el('dd', {}, f[k].text, f[k].source === 'suggested'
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
    el('h2', { style: { fontSize: '17px', marginBottom: '4px' } }, editable ? 'Draft quote from your rate card' : 'Quote sent'),
    (q.review || []).length ? el('div', { class: 'flags' }, q.review.map(r => el('div', { class: 'flag' }, r))) : null,
    breakdown,
    editable ? el('div', { class: 'actions' },
      el('div', { class: 'field' }, el('label', {}, 'Lead time (working days)'), lead),
      el('div', { class: 'field' }, el('label', {}, 'Note to the brand'), note),
      sendBtn,
      el('details', {}, el('summary', { class: 'small' }, 'Decline this request'),
        el('div', { class: 'row', style: { marginTop: '8px' } }, reason, el('button', { type: 'button', class: 'btn danger', onclick: () => doAct('decline') }, 'Decline'))))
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

// ---------------------------------------------------------------- test and calibrate
function testView() {
  const t = S.test ||= { style: 'mailer', l: 250, w: 180, h: 80, quantity: 1000, ply: 3, flute: '', print_method: 'flexo', print_colours: 1,
    finish: 'none', insert: 'none', items_per_box: 1, spot_uv: false, actual: '', strength: 'standard',
    design_status: 'new', features: [] };
  const sel = (k, opts, numeric) => el('select', { onchange: e => { t[k] = numeric ? Number(e.target.value) : e.target.value; } },
    Object.entries(opts).map(([v, l]) => el('option', { value: v, selected: String(t[k]) === v }, l)));
  const inp = (k, attrs = {}) => el('input', { type: 'number', value: t[k], ...attrs, oninput: e => { t[k] = Number(e.target.value); } });
  const form = el('div', { class: 'panel-card testform' },
    el('div', { class: 'field' }, el('label', {}, 'Box style'), sel('style', S.cat.enums.style)),
    el('div', { class: 'field' }, el('label', {}, 'Inside size, mm (L × W × H)'), el('div', { class: 'row3' }, inp('l'), inp('w'), inp('h'))),
    el('div', { class: 'field' }, el('label', {}, 'Quantity'), inp('quantity')),
    el('div', { class: 'row3' },
      el('div', { class: 'field' }, el('label', {}, 'Ply'), sel('ply', { 3: '3-ply', 5: '5-ply', 7: '7-ply', 9: '9-ply' }, true)),
      el('div', { class: 'field' }, el('label', {}, 'Flute'), sel('flute', { '': 'Auto', E: 'E', B: 'B', C: 'C', BC: 'BC', EB: 'EB' })),
      el('div', { class: 'field' }, el('label', {}, 'Items'), inp('items_per_box'))),
    el('div', { class: 'row3' },
      el('div', { class: 'field' }, el('label', {}, 'Print'), sel('print_method', S.cat.enums.print_method)),
      el('div', { class: 'field' }, el('label', {}, 'Colours'), sel('print_colours', { 0: '0', 1: '1', 2: '2', 3: '3', 4: '4' }, true)),
      el('div', { class: 'field' }, el('label', {}, 'Finish'), sel('finish', S.cat.enums.finish))),
    el('div', { class: 'row3' },
      el('div', { class: 'field' }, el('label', {}, 'Insert'), sel('insert', S.cat.enums.insert)),
      el('div', { class: 'field' }, el('label', {}, 'Board grade'), sel('strength', S.cat.enums.strength)),
      el('div', { class: 'field' }, el('label', {}, 'Design'), sel('design_status', S.cat.enums.design_status))),
    el('div', { class: 'field' }, el('label', {}, 'Cut into the box'), el('div', { class: 'chips' },
      Object.entries(S.cat.features).map(([k, lab]) => el('button', { type: 'button', class: 'chip' + (t.features.includes(k) ? ' on' : ''),
        onclick: e => { t.features = t.features.includes(k) ? t.features.filter(x => x !== k) : [...t.features, k]; e.currentTarget.classList.toggle('on'); } }, lab)))),
    el('button', { type: 'button', class: 'btn', onclick: runTest }, 'Price this box with my rates'));
  const res = el('div', { id: 'testres' }, S.testResult ? testResult() : el('div', { class: 'panel-card empty' },
    'Enter a box you have quoted before and price it with your rate card. Then compare with what you actually charged to calibrate.'));
  return el('div', {}, el('h1', {}, 'Test and calibrate'),
    el('p', { class: 'lead' }, 'Price any box with your current rates (unpublished changes included), see the dieline, sheet and machine steps, and line the model up with a real quote you sent.'),
    el('div', { class: 'testgrid' }, form, res));
}

function testSpec() {
  const t = S.test;
  return { style: t.style, inner_dims: [t.l, t.w, t.h], quantity: t.quantity, ply: t.ply, flute: t.flute || null,
    print_method: t.print_method, print_colours: t.print_method === 'none' ? 0 : t.print_colours, finish: t.finish,
    insert: t.insert, items_per_box: t.items_per_box, strength: t.strength, design_status: t.design_status,
    features: t.features };
}

async function runTest() {
  try { S.testResult = await api.price({ rate_card: S.draft, spec: testSpec() }); }
  catch (e) { toast(e.message); return; }
  $('testres').replaceChildren(testResult());
}

function testResult() {
  const q = S.testResult;
  const host = el('div', { class: 'panel-card' });
  if (!q.can_make) {
    host.append(el('h2', { style: { fontSize: '17px' } }, 'You can\'t make this box with your current capabilities'),
      el('div', { class: 'flags' }, q.cannot.map(c => el('div', { class: 'flag no' }, c))));
    return host;
  }
  const v3 = el('div'), vd = el('div', { class: 'dl' }), sheet = el('div');
  setTimeout(() => {
    createBoxViewer(v3).set({ style: q.spec.style, dims: q.geometry.outer_mm, colour: q.spec.board_colour === 'white' ? 'white' : 'kraft',
      look: q.spec.print_method === 'none' ? 'none' : 'logo' });
    renderDieline(vd, q.geometry);
    renderSheet(sheet, q.layout, q.geometry.blank_mm);
  }, 0);
  const actual = el('input', { type: 'number', step: 'any', placeholder: 'e.g. 21.50', value: S.test.actual || '', 'aria-label': 'Your price per box' });
  const out = el('div', { class: 'small', style: { marginTop: '8px' } });
  const compare = async () => {
    const a = Number(actual.value);
    if (!(a > 0)) { toast('Enter your price per box'); return; }
    S.test.actual = a;
    try {
      const r = await api.calibrate(S.id, { spec: testSpec(), actual_per_box: a, data: S.draft });
      if (!r.ok) { out.textContent = r.cannot.join(', '); return; }
      const pct = (r.factor - 1) * 100;
      out.replaceChildren(el('div', {}, `Model (before calibration) ${inr(r.model_per_box, 2)} · yours ${inr(a, 2)} · `,
        el('b', {}, `${pct >= 0 ? '+' : ''}${pct.toFixed(1)}%`)),
      r.note ? el('div', { class: 'flag' }, r.note) : null,
      el('div', { class: 'muted' }, Math.abs(pct) < 5 ? 'Within 5%. Your rate card already matches how you price.'
        : 'Check the rates first (paper, lamination, set-up). If they are right, apply a calibration factor.'),
      el('button', { type: 'button', class: 'btn sm', style: { marginTop: '8px' }, onclick: () => {
        setp(S.draft, 'calibration.factor', r.factor); saveDraft(); toast(`Calibration ×${r.factor} saved in this browser. Publish to use it.`);
      } }, `Apply ×${r.factor} to my rate card`));
    } catch (e) { toast(e.message); }
  };
  host.append(
    el('div', { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: '10px', flexWrap: 'wrap' } },
      el('h2', { style: { fontSize: '20px' } }, `${inr(q.selected.per_box, 2)} a box at ${num(q.selected.qty)}`),
      el('span', { class: 'muted small' }, `+ ${inr(q.selected.one_time_total, 0)} one-time · ${q.terms.lead_days} days`)),
    q.review.length ? el('div', { class: 'flags' }, q.review.map(r => el('div', { class: 'flag' }, r))) : null,
    el('div', { class: 'result-viz', style: { marginTop: '12px' } }, v3, vd),
    el('div', { style: { marginTop: '10px' } }, dielineStats(q.geometry, q.layout)),
    el('h3', { class: 'section-h' }, 'Sheet layout'), sheet,
    el('h3', { class: 'section-h' }, 'Price'), quoteBreakdown({ ...q.selected, breaks: q.breaks, terms: q.terms, lead_days: q.terms.lead_days }),
    el('h3', { class: 'section-h' }, 'Production routing'), routingTable(q.routing),
    el('ul', { class: 'explain' }, q.explain.map(x => el('li', {}, x))),
    el('div', { class: 'calib' }, el('b', {}, 'Calibrate against a real quote'),
      el('div', { class: 'muted small' }, 'What did you charge for exactly this box and quantity, per box, without die and plates?'),
      el('div', { class: 'r' }, el('div', { class: 'unit' }, actual, el('em', {}, '₹/box')),
        el('button', { type: 'button', class: 'btn line sm', onclick: compare }, 'Compare')), out));
  return host;
}

init();

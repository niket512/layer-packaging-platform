/* The project page (/project/): pick the packaging kind, the inputs for it come from the AI (/api/project/fields),
   fill them in and save the project on this device. Saved projects are listed in the box finder's menu. */
const KINDS = [['boxes', 'Boxes'], ['pouches', 'Pouches'], ['jars', 'Jars'], ['labels', 'Labels'], ['bottles', 'Bottles'], ['other', 'Other']];
const UNITS = { in: 25.4, cm: 10, mm: 1 };
const PRINT_OLD = { none: 'No print', logo: 'Logo', full: 'Full colour' };            // projects saved before the AI inputs
// the same questions the server falls back to when AI is off (backend/project_fields.py DEFAULT)
const DEFAULT = [
  { key: 'item', label: 'What goes in it', type: 'text', hint: 'e.g. food, cosmetics, gifts' },
  { key: 'size', label: 'Size', type: 'dimensions' },
  { key: 'qty', label: 'How many', type: 'number' },
  { key: 'material', label: 'Material', type: 'text', hint: 'e.g. paper, glass, plastic' },
  { key: 'print', label: 'Print', type: 'choice', options: ['No print', 'Logo', 'Full colour'] },
  { key: 'finish', label: 'Finish', type: 'text', hint: 'optional' },
  { key: 'note', label: 'Anything else', type: 'text' },
];
const STORE = 'suppliers.projects', RECENT = 5;
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function read() {
  try { return JSON.parse(localStorage.getItem(STORE)) || []; } catch { return []; }
}
function write(list) {
  try { localStorage.setItem(STORE, JSON.stringify(list)); } catch { /* storage blocked: the project stays on this page */ }
}

/* a project in the shape this page saves: { id, kind, other, fields, values, title, at }.
   values[key] is text, a choice, or for a dimensions question { dims: [l, w, h], unit } */
function fromSaved(p) {
  if (p.fields) return { ...p, values: { ...p.values } };
  const v = {                                                              // saved before the AI inputs: the old form's answers
    item: p.item || '', qty: p.qty || '', material: p.material || '', finish: p.finish || '', note: p.note || '',
    print: PRINT_OLD[p.print] || '', size: { dims: p.size || ['', '', ''], unit: p.unit || 'in' },
  };
  return { ...p, fields: DEFAULT, values: v };
}
const blank = () => ({ id: null, kind: null, other: '', fields: [], values: {} });

let projects = read();
let proj = blank();
let reqId = 0;

const kindName = p => p.kind === 'other' ? (p.other || '').trim() : (KINDS.find(([k]) => k === p.kind)?.[1] || '');
function titleOf(p) {
  const first = p.fields.find(f => f.type === 'text' && String(p.values[f.key] || '').trim());
  const item = first ? String(p.values[first.key]).trim() : '';
  const qty = p.fields.find(f => f.type === 'number' && +p.values[f.key] > 0);
  return [kindName(p), item, qty ? `${(+p.values[qty.key]).toLocaleString('en-IN')} pcs` : ''].filter(Boolean).join(' · ') || 'Project';
}
const ready = () => !!proj.kind && (proj.kind !== 'other' || !!proj.other.trim()) && proj.fields.length > 0;

function renderKinds() {
  $('kinds').innerHTML = KINDS.map(([k, label]) => `<button type="button" class="pj-chip" aria-pressed="${proj.kind === k}" data-kind="${k}">${esc(label)}</button>`).join('');
  $('otherWrap').hidden = proj.kind !== 'other';
}
function fieldHtml(f) {
  const v = proj.values[f.key];
  const head = `<span class="pj-label">${esc(f.label)}</span>${f.hint ? `<small class="pj-hint">${esc(f.hint)}</small>` : ''}`;
  let body;
  if (f.type === 'choice') {
    body = `<div class="pj-chips">${(f.options || []).map(o => `<button type="button" class="pj-chip" aria-pressed="${v === o}" data-choice="${esc(f.key)}" data-v="${esc(o)}">${esc(o)}</button>`).join('')}</div>`;
  } else if (f.type === 'dimensions') {
    const dims = v?.dims || ['', '', ''], unit = v?.unit || 'in';
    body = `<div class="pj-dims">${['Length', 'Width', 'Height'].map((n, i) => `<input type="number" inputmode="decimal" min="0" step="any" placeholder="${n}" aria-label="${n}" data-dim="${esc(f.key)}" data-i="${i}" value="${esc(dims[i])}">`).join('')}</div>
      <div class="pj-chips">${Object.keys(UNITS).map(u => `<button type="button" class="pj-chip" aria-pressed="${unit === u}" data-unit="${esc(f.key)}" data-v="${u}">${u}</button>`).join('')}</div>`;
  } else if (f.type === 'number') {
    body = `<input type="number" inputmode="numeric" min="0" step="any" data-val="${esc(f.key)}" value="${esc(v ?? '')}">`;
  } else {
    body = `<input type="text" maxlength="160" data-val="${esc(f.key)}" value="${esc(v ?? '')}">`;
  }
  return `<div class="pj-field">${head}${body}</div>`;
}
function renderFields(message) {
  if (message) { $('fields').innerHTML = `<p class="pj-note">${esc(message)}</p>`; return; }
  $('fields').innerHTML = proj.fields.map(fieldHtml).join('');
}
function updateSave() {
  const ok = ready();
  $('save').disabled = !ok;
  $('save').textContent = proj.id ? 'Save changes' : 'Add project';
  $('pjTitle').textContent = proj.id ? titleOf(proj) : 'New project';
  $('hint').textContent = ok ? '' : !proj.kind ? 'Choose a packaging type first.'
    : proj.kind === 'other' && !proj.other.trim() ? 'Name the packaging to see its questions.' : '';
}

async function loadFields() {
  if (!proj.kind || (proj.kind === 'other' && !proj.other.trim())) {
    proj.fields = [];
    renderFields(proj.kind === 'other' ? 'Name the packaging above to see its questions.' : 'Choose a packaging type to see its questions.');
    updateSave();
    return;
  }
  const mine = ++reqId;
  renderFields('Setting up the questions for this packaging…');
  let fields = DEFAULT;
  try {
    const r = await fetch('/api/project/fields', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ kind: proj.kind, other: proj.other }) });
    const d = await r.json();
    if (r.ok && Array.isArray(d.fields) && d.fields.length) fields = d.fields;
  } catch { /* offline or the server is busy: the standard questions */ }
  if (mine !== reqId) return;                                             // a newer choice has been made since
  proj.fields = fields;
  renderFields();
  updateSave();
}

function setDim(key, i, value) {
  const cur = proj.values[key] || { dims: ['', '', ''], unit: 'in' };
  const dims = [...cur.dims]; dims[i] = value;
  proj.values[key] = { dims, unit: cur.unit };
}

$('kinds').addEventListener('click', e => {
  const b = e.target.closest('[data-kind]'); if (!b) return;
  proj.kind = b.dataset.kind;
  renderKinds();
  loadFields();
});
$('other').addEventListener('change', () => { proj.other = $('other').value; loadFields(); });
$('other').addEventListener('input', () => { proj.other = $('other').value; updateSave(); });
$('fields').addEventListener('click', e => {
  const c = e.target.closest('[data-choice]'), u = e.target.closest('[data-unit]');
  if (c) { proj.values[c.dataset.choice] = c.dataset.v; renderFields(); }
  else if (u) { const cur = proj.values[u.dataset.unit] || { dims: ['', '', ''] }; proj.values[u.dataset.unit] = { dims: cur.dims, unit: u.dataset.v }; renderFields(); }
  else return;
  updateSave();
});
$('fields').addEventListener('input', e => {
  const t = e.target;
  if (t.dataset.dim !== undefined) setDim(t.dataset.dim, +t.dataset.i, t.value);
  else if (t.dataset.val !== undefined) proj.values[t.dataset.val] = t.value;
  else return;
  updateSave();
});
$('save').addEventListener('click', () => {
  if (!ready()) return;
  const isNew = !proj.id;
  const rec = { id: proj.id || String(Date.now()), kind: proj.kind, other: proj.other.trim(), fields: proj.fields,
    values: proj.values, at: Date.now() };
  rec.title = titleOf(rec);
  projects = [rec, ...projects.filter(p => p.id !== rec.id)].slice(0, RECENT);
  write(projects);
  proj = fromSaved(rec);
  history.replaceState(null, '', `/project/?id=${rec.id}`);
  updateSave();
  $('hint').textContent = isNew ? 'Project added. It is listed under Projects in the box finder menu.' : 'Project saved.';
});

const id = new URLSearchParams(location.search).get('id');
const found = id && projects.find(p => p.id === id);
if (found) proj = fromSaved(found);
renderKinds();
if (proj.kind) renderFields(); else renderFields('Choose a packaging type to see its questions.');
if (proj.kind === 'other') $('other').value = proj.other;
updateSave();

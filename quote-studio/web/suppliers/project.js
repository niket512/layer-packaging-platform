/* The project page (/project/): pick the packaging, answer its questions (the AI writes them, /api/project/fields),
   add any files, and save the project on this device. Saved projects can be sent from a maker's WhatsApp sheet. */
import { getFiles, setFiles, fitProblem, MAX_FILES } from './project-files.js';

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

/* a project in the shape this page saves: { id, kind, other, fields, values, title, files, at }.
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
let files = [], pending = [];                        // the open project's files; pending before it is first saved
const current = () => (proj.id ? files : pending);
let saved = false;                                   // the open project is saved and has no changes since

const kindName = p => p.kind === 'other' ? (p.other || '').trim() : (KINDS.find(([k]) => k === p.kind)?.[1] || '');
function titleOf(p) {
  const first = p.fields.find(f => f.type === 'text' && String(p.values[f.key] || '').trim())
    || p.fields.find(f => f.type === 'choice' && p.values[f.key]);                 // no words typed: the first option picked
  const item = first ? String(p.values[first.key]).trim() : '';
  const qty = p.fields.find(f => f.type === 'number' && +p.values[f.key] > 0);
  return [kindName(p), item, qty ? `${(+p.values[qty.key]).toLocaleString('en-IN')} pcs` : ''].filter(Boolean).join(' · ') || 'Project';
}
const ready = () => !!proj.kind && (proj.kind !== 'other' || !!proj.other.trim()) && proj.fields.length > 0;
/* a question counts as answered when it has something in it */
const answered = f => {
  const v = proj.values[f.key];
  if (f.type === 'dimensions') return !!v?.dims?.some(x => String(x).trim() !== '');
  if (f.type === 'number') return +v > 0;
  return String(v ?? '').trim() !== '';
};

function renderKinds() {
  $('kinds').innerHTML = KINDS.map(([k, label]) => `<button type="button" aria-pressed="${proj.kind === k}" data-kind="${k}">${esc(label)}</button>`).join('');
  $('otherWrap').hidden = proj.kind !== 'other';
}
function fieldHtml(f, i) {
  const v = proj.values[f.key];
  const head = `<span class="pj-label">${esc(f.label)}</span>${f.hint ? `<small class="pj-hint">${esc(f.hint)}</small>` : ''}`;
  let body;
  if (f.type === 'choice') {
    body = `<div class="seg">${(f.options || []).map(o => `<button type="button" aria-pressed="${v === o}" data-choice="${esc(f.key)}" data-v="${esc(o)}">${esc(o)}</button>`).join('')}</div>`;
  } else if (f.type === 'dimensions') {
    const dims = v?.dims || ['', '', ''], unit = v?.unit || 'in';
    body = `<div class="pj-dims">${['Length', 'Width', 'Height'].map((n, k) => `<input type="number" inputmode="decimal" min="0" step="any" placeholder="${n}" aria-label="${n}" data-dim="${esc(f.key)}" data-i="${k}" value="${esc(dims[k])}">`).join('')}</div>
      <div class="seg">${Object.keys(UNITS).map(u => `<button type="button" aria-pressed="${unit === u}" data-unit="${esc(f.key)}" data-v="${u}">${u}</button>`).join('')}</div>`;
  } else if (f.type === 'number') {
    body = `<input type="number" inputmode="numeric" min="0" step="any" data-val="${esc(f.key)}" value="${esc(v ?? '')}">`;
  } else {
    body = `<input type="text" maxlength="160" data-val="${esc(f.key)}" value="${esc(v ?? '')}">`;
  }
  return `<div class="pj-field" style="--i:${i}">${head}${body}</div>`;
}
function renderFields(message) {
  if (message) { $('fields').innerHTML = `<p class="pj-note">${esc(message)}</p>`; return; }
  $('fields').innerHTML = proj.fields.map(fieldHtml).join('');
}
const size = n => n > 1e6 ? `${(n / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1e3))} KB`;
const extOf = f => (f.name.split('.').pop() || 'FILE').slice(0, 4).toUpperCase();
function renderFiles(error = '') {
  const list = current();
  $('fileList').innerHTML = list.map((f, i) => `<li>${f.type.startsWith('image/')
    ? `<img class="thumb" alt="" src="${URL.createObjectURL(f)}">` : `<span class="ext">${esc(extOf(f))}</span>`}<span class="meta"><span class="nm">${esc(f.name)}</span><span class="kb">${size(f.size)}</span></span><button type="button" data-rm="${i}" aria-label="Remove ${esc(f.name)}">×</button></li>`).join('');
  const hint = $('fileHint');
  hint.textContent = error || `Up to ${MAX_FILES} files, 18 MB each. They go with the project to the maker.`;
  hint.className = error ? 'pj-error' : '';
}
async function persistFiles() {
  if (proj.id) await setFiles(proj.id, files).catch(() => {});
  changed();
}
async function addFiles(add) {
  if (!add.length) return;
  const problem = fitProblem(current(), add);
  if (problem) { renderFiles(problem); return; }
  if (proj.id) { files = [...files, ...add]; await persistFiles(); } else pending = [...pending, ...add];
  renderFiles();
  updateSave();
}
$('files').addEventListener('change', async () => {
  const add = [...$('files').files];
  $('files').value = '';
  await addFiles(add);
});
const drop = $('drop');
['dragenter', 'dragover'].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.add('drag'); }));
['dragleave', 'drop'].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.remove('drag'); }));
drop.addEventListener('drop', e => addFiles([...(e.dataTransfer?.files || [])]));
$('fileList').addEventListener('click', async e => {
  const b = e.target.closest('[data-rm]'); if (!b) return;
  const i = +b.dataset.rm;
  if (proj.id) { files = files.filter((_, k) => k !== i); await persistFiles(); } else pending = pending.filter((_, k) => k !== i);
  renderFiles();
  updateSave();
});

/* the status line and the one action; once saved, the bar offers where to go next */
function updateSave() {
  const ok = ready();
  const total = proj.fields.length, done = proj.fields.filter(answered).length, n = current().length;
  $('pjTitle').textContent = proj.id ? titleOf(proj) : 'New project';
  const status = !proj.kind ? 'Choose a packaging to start.'
    : proj.kind === 'other' && !proj.other.trim() ? 'Name the packaging to see its questions.'
    : `<b>${done} of ${total}</b> answered${n ? ` · ${n} file${n === 1 ? '' : 's'}` : ''}`;
  $('status').innerHTML = saved ? 'Saved on this device. It is in the menu under Projects.' : status;
  $('save').hidden = saved;
  $('save').disabled = !ok;
  $('save').textContent = proj.id ? 'Save changes' : 'Save project';
  $('done').hidden = !saved;
}
function changed() { saved = false; updateSave(); }

async function loadFields() {
  if (!proj.kind || (proj.kind === 'other' && !proj.other.trim())) {
    proj.fields = [];
    renderFields(proj.kind === 'other' ? 'Name the packaging above to see its questions.' : 'Choose a packaging type to see its questions.');
    changed();
    return;
  }
  const mine = ++reqId;
  const name = proj.kind === 'other' ? proj.other.trim() : (KINDS.find(([k]) => k === proj.kind) || [, 'this packaging'])[1].toLowerCase();
  $('fields').innerHTML = `<p class="pj-note">Writing the questions for ${esc(name)}…</p><div class="pj-skel" aria-hidden="true"><i></i><i></i><i></i></div>`;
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
  changed();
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
$('other').addEventListener('input', () => { proj.other = $('other').value; changed(); });
$('fields').addEventListener('click', e => {
  const c = e.target.closest('[data-choice]'), u = e.target.closest('[data-unit]');
  if (c) { proj.values[c.dataset.choice] = c.dataset.v; renderFields(); }
  else if (u) { const cur = proj.values[u.dataset.unit] || { dims: ['', '', ''] }; proj.values[u.dataset.unit] = { dims: cur.dims, unit: u.dataset.v }; renderFields(); }
  else return;
  changed();
});
$('fields').addEventListener('input', e => {
  const t = e.target;
  if (t.dataset.dim !== undefined) setDim(t.dataset.dim, +t.dataset.i, t.value);
  else if (t.dataset.val !== undefined) proj.values[t.dataset.val] = t.value;
  else return;
  changed();
});
$('save').addEventListener('click', async () => {
  if (!ready()) return;
  const isNew = !proj.id;
  const rec = { id: proj.id || String(Date.now()), kind: proj.kind, other: proj.other.trim(), fields: proj.fields,
    values: proj.values, at: Date.now() };
  if (isNew) { files = pending; pending = []; await setFiles(rec.id, files).catch(() => {}); }
  rec.files = files.length;
  rec.title = titleOf(rec);
  projects = [rec, ...projects.filter(p => p.id !== rec.id)].slice(0, RECENT);
  write(projects);
  proj = fromSaved(rec);
  history.replaceState(null, '', `/project/?id=${rec.id}`);
  saved = true;
  updateSave();
});

const id = new URLSearchParams(location.search).get('id');
const found = id && projects.find(p => p.id === id);
if (found) proj = fromSaved(found);
renderKinds();
if (proj.kind) renderFields(); else renderFields('Choose a packaging type to see its questions.');
if (proj.kind === 'other') $('other').value = proj.other;
if (proj.id) files = await getFiles(proj.id);
saved = !!proj.id;
renderFiles();
updateSave();

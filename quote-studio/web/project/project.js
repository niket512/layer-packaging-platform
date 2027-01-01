/* The project page (/project/): pick the packaging, answer its questions (the AI writes them, /api/project/fields),
   add any files, and save the project on this device. Saved projects can be sent from a maker's WhatsApp sheet. */
import { getFiles, setFiles, fitProblem, MAX_FILES } from './project-files.js';
import { DEFAULT, esc, answered, fieldHtml, fieldsFor, formTypes, isRequired, requiredDone } from './fields.js';
import { categories } from '/shared/categories.js';

let KINDS = [];                                                                       // the categories, from categories.json
const PRINT_OLD = { none: 'No print', logo: 'Logo', full: 'Full colour' };            // projects saved before the AI inputs
const STORE = 'suppliers.projects', RECENT = 5;
const $ = id => document.getElementById(id);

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
const blank = () => ({ id: null, kind: null, type: null, other: '', fields: [], values: {} });
let TYPES = {};                                      // each kind's types: { boxes: [{key, label}, ...] }
const typeName = p => (TYPES[p.kind] || []).find(t => t.key === p.type)?.label || '';

let projects = read();
let proj = blank();
let reqId = 0;
let files = [], pending = [];                        // the open project's files; pending before it is first saved
const current = () => (proj.id ? files : pending);
let saved = false;                                   // the open project is saved and has no changes since

const kindName = p => p.kind === 'other' ? (p.other || '').trim() : (KINDS.find(([k]) => k === p.kind)?.[1] || '');
const needsType = p => !!(TYPES[p.kind] || []).length;
function titleOf(p) {
  const first = p.fields.find(f => f.type === 'text' && String(p.values[f.key] || '').trim())
    || p.fields.find(f => f.type === 'choice' && p.values[f.key]);                 // no words typed: the first option picked
  const item = first ? String(p.values[first.key]).trim() : '';
  const qty = p.fields.find(f => f.type === 'number' && +p.values[f.key] > 0);
  return [kindName(p), typeName(p), item, qty ? `${(+p.values[qty.key]).toLocaleString('en-IN')} pcs` : ''].filter(Boolean).join(' · ') || 'Project';
}
const ready = () => !!proj.kind && (proj.kind !== 'other' || !!proj.other.trim()) && (!needsType(proj) || !!proj.type) && proj.fields.length > 0 && requiredDone(proj.fields, proj.values);
function renderKinds() {
  $('kinds').innerHTML = KINDS.map(([k, label]) => `<button type="button" aria-pressed="${proj.kind === k}" data-kind="${k}">${esc(label)}</button>`).join('');
  $('otherWrap').hidden = proj.kind !== 'other';
  renderTypes();
}
/* a kind with types (boxes) shows its types under the packaging: tap one, then its questions appear */
function renderTypes() {
  const list = TYPES[proj.kind] || [];
  $('types').hidden = !list.length;
  $('types').innerHTML = list.map(t => `<button type="button" aria-pressed="${proj.type === t.key}" data-ptype="${esc(t.key)}">${esc(t.label)}</button>`).join('');
}
function renderFields(message, fresh = false) {
  if (message) { $('fields').innerHTML = `<p class="pj-note">${esc(message)}</p>`; return; }
  $('fields').innerHTML = proj.fields.map((f, i) => fieldHtml(f, proj.values, i, fresh)).join('');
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
  const req = proj.fields.filter(isRequired), reqDone = req.filter(f => answered(f, proj.values[f.key])).length, n = current().length;
  $('pjTitle').textContent = proj.id ? titleOf(proj) : 'New project';
  const status = !proj.kind ? 'Choose a packaging to start.'
    : proj.kind === 'other' && !proj.other.trim() ? 'Name the packaging to see its questions.'
    : `<b>${reqDone} of ${req.length}</b> required answered${n ? ` · ${n} file${n === 1 ? '' : 's'}` : ''}`;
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
  if (needsType(proj) && !proj.type) {
    proj.fields = [];
    renderFields('Choose a type above to see its questions.');
    changed();
    return;
  }
  const mine = ++reqId;
  const name = proj.kind === 'other' ? proj.other.trim() : (KINDS.find(([k]) => k === proj.kind) || [, 'this packaging'])[1].toLowerCase();
  $('fields').innerHTML = `<p class="pj-note">Writing the questions for ${esc(name)}…</p><div class="pj-skel" aria-hidden="true"><i></i><i></i><i></i></div>`;
  const fields = await fieldsFor(proj.kind, proj.type);
  if (mine !== reqId) return;                                             // a newer choice has been made since
  proj.fields = fields;
  renderFields(undefined, true);
  changed();
}

function setDim(key, i, value) {
  const cur = proj.values[key] || { dims: ['', '', ''], unit: 'in' };
  const dims = [...cur.dims]; dims[i] = value;
  proj.values[key] = { dims, unit: cur.unit };
}

$('kinds').addEventListener('click', e => {
  const b = e.target.closest('[data-kind]'); if (!b) return;
  if (proj.kind !== b.dataset.kind) proj.type = null;
  proj.kind = b.dataset.kind;
  renderKinds();
  loadFields();
});
$('types').addEventListener('click', e => {
  const t = e.target.closest('[data-ptype]'); if (!t) return;
  proj.type = t.dataset.ptype;
  renderTypes();
  loadFields();
});
$('other').addEventListener('change', () => { proj.other = $('other').value; loadFields(); });
$('other').addEventListener('input', () => { proj.other = $('other').value; changed(); });
$('fields').addEventListener('click', e => {
  const c = e.target.closest('[data-choice]'), u = e.target.closest('[data-unit]'), m = e.target.closest('[data-multi]');
  if (c) { proj.values[c.dataset.choice] = c.dataset.v; renderFields(); }
  else if (m) { const cur = Array.isArray(proj.values[m.dataset.multi]) ? proj.values[m.dataset.multi] : []; const v = m.dataset.v; proj.values[m.dataset.multi] = cur.includes(v) ? cur.filter(x => x !== v) : [...cur, v]; renderFields(); }
  else if (u) { const cur = proj.values[u.dataset.unit] || { dims: ['', '', ''] }; proj.values[u.dataset.unit] = { dims: cur.dims, unit: u.dataset.v }; renderFields(); }
  else return;
  changed();
});
$('fields').addEventListener('change', e => {
  const t = e.target;
  if (t.tagName === 'SELECT' && t.dataset.val !== undefined) { proj.values[t.dataset.val] = t.value; changed(); }
});
$('fields').addEventListener('input', e => {
  const t = e.target;
  if (t.dataset.dim !== undefined) setDim(t.dataset.dim, +t.dataset.i, t.value);
  else if (t.dataset.else !== undefined) { const s = t.value.trim(); proj.values[t.dataset.else] = s ? `Something else: ${s}` : 'Something else'; }
  else if (t.dataset.val !== undefined) proj.values[t.dataset.val] = t.value;
  else return;
  changed();
});
$('save').addEventListener('click', async () => {
  if (!ready()) return;
  const isNew = !proj.id;
  const rec = { id: proj.id || String(Date.now()), kind: proj.kind, type: proj.type || null, other: proj.other.trim(), fields: proj.fields,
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

KINDS = (await categories()).map(c => [c.key, c.label]);
TYPES = await formTypes();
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

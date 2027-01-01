/* The questions a packaging project asks: the same questions on the project page and in the WhatsApp sheet.
   Each kind's questions are preloaded from project-questions.json; the standard six are the fallback. */
export const DEFAULT = [
  { key: 'item', label: 'What goes in it', type: 'text', hint: 'e.g. food, cosmetics, gifts' },
  { key: 'qty', label: 'How many', type: 'number', unit: 'pieces' },
  { key: 'size', label: 'Size', type: 'dimensions' },
  { key: 'material', label: 'Material', type: 'text', hint: 'e.g. paper, glass, plastic' },
  { key: 'print', label: 'Print', type: 'choice', options: ['No print', 'Logo', 'Full colour'] },
  { key: 'finish', label: 'Finish', type: 'text' },
];
/* the only two questions a project must answer, for every packaging kind; the rest are optional */
const CHIPS_MAX = 7;                                        // up to this many options show as chips; longer lists as a dropdown
export const isRequired = f => f.key === 'item' || f.key === 'qty';
export const requiredDone = (fields, values) => fields.filter(isRequired).every(f => answered(f, values[f.key]));
const UNITS = { in: 25.4, cm: 10, mm: 1 };
export const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/* whether a question has an answer in it */
export function answered(f, v) {
  if (Array.isArray(v)) return v.length > 0;
  if (f.type === 'dimensions') return !!v?.dims?.some(x => String(x).trim() !== '');
  if (f.type === 'number') return +v > 0;
  return String(v ?? '').trim() !== '';
}
/* an answer as the words a maker reads: "12 × 9 × 4 in", "Foil", "500" */
export function valueText(f, v) {
  if (f.type === 'dimensions') return v?.dims?.some(Boolean) ? `${v.dims.filter(Boolean).join(' × ')} ${v.unit}` : '';
  if (Array.isArray(v)) return v.filter(Boolean).join(', ');
  return String(v ?? '').trim();
}
/* "Something else" is an answer in the maker's own words: it is stored as "Something else: <what>" */
export const ELSE = 'Something else';
const isElse = v => typeof v === 'string' && v.startsWith(ELSE);
const elseText = v => v.slice(ELSE.length).replace(/^:\s*/, '');
/* one question with its answer; `fresh` eases it in (only when the questions are new) */
export function fieldHtml(f, values, i = 0, fresh = false) {
  const v = values[f.key];
  const head = `<span class="pj-label">${esc(f.label)}${isRequired(f) ? ' <abbr class="pj-req" title="Required">*</abbr>' : ' <small class="pj-opt">optional</small>'}</span>${f.hint ? `<small class="pj-hint">${esc(f.hint)}</small>` : ''}`;
  let body;
  const chips = f.type === 'choice' || (f.type === 'select' && (f.options || []).length <= CHIPS_MAX);   // a short closed list shows as tap-able chips
  const own = isElse(v) ? `<input type="text" maxlength="120" data-else="${esc(f.key)}" placeholder="Tell us in your own words" aria-label="${esc(f.label)}: something else, in your words" value="${esc(elseText(v))}">` : '';
  if (f.type === 'multi') {
    const picked = Array.isArray(v) ? v : [];
    body = `<div class="seg">${(f.options || []).map(o => `<button type="button" aria-pressed="${picked.includes(o)}" data-multi="${esc(f.key)}" data-v="${esc(o)}">${esc(o)}</button>`).join('')}</div>`;
  } else if (chips) {
    body = `<div class="seg">${(f.options || []).map(o => `<button type="button" aria-pressed="${o === ELSE ? isElse(v) : v === o}" data-choice="${esc(f.key)}" data-v="${esc(o)}">${esc(o)}</button>`).join('')}</div>${own}`;
  } else if (f.type === 'dimensions') {
    const dims = v?.dims || ['', '', ''], unit = v?.unit || 'in';
    body = `<div class="pj-dimhead"><span class="pj-dimnote">Measured in</span><div class="seg">${Object.keys(UNITS).map(u => `<button type="button" aria-pressed="${unit === u}" data-unit="${esc(f.key)}" data-v="${u}">${u}</button>`).join('')}</div></div>
      <div class="pj-dims">${['Length', 'Width', 'Height'].map((n, k) => `<input type="number" inputmode="decimal" min="0" step="any" placeholder="${n}" aria-label="${n}" data-dim="${esc(f.key)}" data-i="${k}" value="${esc(dims[k])}">`).join('')}</div>`;
  } else if (f.type === 'select') {
    body = `<select data-val="${esc(f.key)}" aria-label="${esc(f.label)}"><option value="">Choose…</option>${(f.options || []).map(o => `<option value="${esc(o)}"${(o === ELSE ? isElse(v) : v === o) ? ' selected' : ''}>${esc(o)}</option>`).join('')}</select>${own}`;
  } else if (f.type === 'number') {
    const input = `<input type="number" inputmode="numeric" min="0" step="any" data-val="${esc(f.key)}" value="${esc(v ?? '')}">`;
    body = f.unit ? `<div class="pj-suffixed">${input}<span>${esc(f.unit)}</span></div>` : input;
  } else {
    body = `<input type="text" maxlength="160" data-val="${esc(f.key)}" value="${esc(v ?? '')}">`;
  }
  return `<div class="pj-field${fresh ? ' in' : ''}" style="--i:${i}">${head}${body}</div>`;
}
/* the questions for each packaging kind, preloaded once from project-questions.json: no AI call, the same each time */
let preloaded = null;
export const questionsReady = () => preloaded ??= fetch('/shared/project-questions.json').then(r => r.json()).catch(() => ({}));
questionsReady();                                          // start loading as soon as the page does
/* the box types (and any other types) of each kind, in order: [{key, label}] */
export const typesOfKind = async kind => ((await questionsReady()).types || {})[kind] || [];
/* the questions for a packaging kind: what goes in it (a list for the kind), how many, then that kind's own, or the
   chosen type's own for a kind with types (none until a type is chosen); the standard set when the kind has none */
export async function fieldsFor(kind, type) {
  const all = await questionsReady(), q = all.questions || {}, tq = all.type_questions || {}, types = all.types || {};
  const lists = all.items || {}, labels = all.item_labels || {};
  const item = { key: 'item', label: labels[kind] || 'What goes in it', type: 'select', options: lists[kind] || lists.other || [] };
  if (types[kind]?.length) return type ? [item, DEFAULT[1], ...(tq[kind]?.[type] || [])].slice(0, 7) : [];
  const own = q[kind] || q.other;
  return own ? [item, DEFAULT[1], ...own].slice(0, 7) : DEFAULT;
}
/* every kind's types, loaded once: { boxes: [{key, label}, ...] } */
export const formTypes = () => questionsReady().then(a => a.types || {});

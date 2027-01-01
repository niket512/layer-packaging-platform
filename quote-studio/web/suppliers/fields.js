/* The questions a packaging project asks: the same questions on the project page and in the WhatsApp sheet.
   Each kind's questions are preloaded from project-questions.json; the standard six are the fallback. */
export const DEFAULT = [
  { key: 'item', label: 'What goes in it', type: 'text', hint: 'e.g. food, cosmetics, gifts' },
  { key: 'qty', label: 'How many', type: 'number' },
  { key: 'size', label: 'Size', type: 'dimensions' },
  { key: 'material', label: 'Material', type: 'text', hint: 'e.g. paper, glass, plastic' },
  { key: 'print', label: 'Print', type: 'choice', options: ['No print', 'Logo', 'Full colour'] },
  { key: 'finish', label: 'Finish', type: 'text' },
];
/* the only two questions a project must answer, for every packaging kind; the rest are optional */
export const isRequired = f => f.key === 'item' || f.key === 'qty';
export const requiredDone = (fields, values) => fields.filter(isRequired).every(f => answered(f, values[f.key]));
const UNITS = { in: 25.4, cm: 10, mm: 1 };
export const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/* whether a question has an answer in it */
export function answered(f, v) {
  if (f.type === 'dimensions') return !!v?.dims?.some(x => String(x).trim() !== '');
  if (f.type === 'number') return +v > 0;
  return String(v ?? '').trim() !== '';
}
/* an answer as the words a maker reads: "12 × 9 × 4 in", "Foil", "500" */
export function valueText(f, v) {
  if (f.type === 'dimensions') return v?.dims?.some(Boolean) ? `${v.dims.filter(Boolean).join(' × ')} ${v.unit}` : '';
  return String(v ?? '').trim();
}
/* one question with its answer; `fresh` eases it in (only when the questions are new) */
export function fieldHtml(f, values, i = 0, fresh = false) {
  const v = values[f.key];
  const head = `<span class="pj-label">${esc(f.label)}${isRequired(f) ? ' <abbr class="pj-req" title="Required">*</abbr>' : ' <small class="pj-opt">optional</small>'}</span>${f.hint ? `<small class="pj-hint">${esc(f.hint)}</small>` : ''}`;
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
  return `<div class="pj-field${fresh ? ' in' : ''}" style="--i:${i}">${head}${body}</div>`;
}
/* the questions for each packaging kind, preloaded once from project-questions.json: no AI call, the same each time */
let preloaded = null;
export const questionsReady = () => preloaded ??= fetch('/shared/project-questions.json').then(r => r.json()).then(d => d.questions || {}).catch(() => ({}));
questionsReady();                                          // start loading as soon as the page does
const REQUIRED = DEFAULT.slice(0, 2);                       // what goes in it, and how many: asked for every kind
/* the questions for a packaging kind: the two required, then that kind's own; the standard six when it has none */
export async function fieldsFor(kind) {
  const all = await questionsReady();
  const own = all[kind] || all.other;
  return own ? [...REQUIRED, ...own].slice(0, 7) : DEFAULT;
}

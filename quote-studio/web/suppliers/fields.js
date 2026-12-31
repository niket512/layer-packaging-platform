/* The questions a packaging project asks: the same questions on the project page and in the WhatsApp sheet.
   The AI writes them per packaging (/api/project/fields); the standard six are used when it is off. */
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
  const head = `<span class="pj-label">${esc(f.label)}${isRequired(f) ? '' : ' <small class="pj-opt">optional</small>'}</span>${f.hint ? `<small class="pj-hint">${esc(f.hint)}</small>` : ''}`;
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
/* the questions for a packaging kind; the standard six when the AI is off or does not answer */
export async function fieldsFor(kind, other = '') {
  try {
    const r = await fetch('/api/project/fields', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ kind, other }) });
    const d = await r.json();
    if (r.ok && Array.isArray(d.fields) && d.fields.length) return d.fields;
  } catch { /* offline or busy: the standard questions */ }
  return DEFAULT;
}

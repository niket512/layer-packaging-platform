// L3 · Material and size: one compact card (size, packed weight, ply, strength/GSM, board colour, flute).
// Plain chips, no drawings. The recommended option in each row carries "★ Recommended · <reason>" (2-3 words,
// backend/reasons.py); every other option shows what it adds to the all-in price per box (GET /api/briefs/<id>/board).
const WEIGHTS = [['lt0.5', 'Under 500 g'], ['0.5-2', '500 g – 2 kg'], ['2-7', '2 – 7 kg'], ['7-15', '7 – 15 kg'], ['gt15', 'Over 15 kg']];
const UNIT = { cm: 10, mm: 1, in: 25.4 };
let unit = 'cm', mode = null;

export async function renderBoard(host, ctx) {
  const { el, inr } = ctx;
  const b = ctx.brief, eff = b.effective, f = b.fields;
  host.replaceChildren(el('div', { class: 'bcard loading' }, el('div', { class: 'muted' }, 'Loading…')));
  let d;
  try { d = await ctx.api(`/api/briefs/${b.id}/board`); } catch (e) { host.replaceChildren(el('div', { class: 'error-box' }, e.message)); return; }
  if (ctx.brief.id !== b.id) return;

  const own = k => f[k] && !['suggested', 'preset'].includes(f[k].source);
  const delta = x => x == null ? null : Math.abs(x) < 0.005 ? null : el('span', { class: 'dl' }, `${x > 0 ? '+' : '−'}${inr(Math.abs(x), 2)}`);
  // one option chip: label, small detail, price difference (not on the current one), the tag when recommended
  const chip = (o, set, label) => {
    const n = el('button', { type: 'button', class: 'bopt' + (o.current ? ' on' : '') + (o.recommended ? ' isrec' : ''), 'aria-pressed': !!o.current,
      onclick: () => { if (!o.current || !own(Object.keys(set)[0])) ctx.set(set, label); } },
      el('span', { class: 'bo-h' }, el('b', {}, o.label), o.recommended ? ctx.recTag(o.reason) : null),
      o.desc ? el('span', { class: 'desc' }, o.desc) : null,
      o.current ? null : delta(o.delta));
    n.addEventListener('mouseenter', () => ctx.preview(set));
    n.addEventListener('focus', () => ctx.preview(set));
    n.addEventListener('mouseleave', () => ctx.endPreview());
    n.addEventListener('blur', () => ctx.endPreview());
    return n;
  };
  const row = (n, title, ...kids) => el('div', { class: 'bsec' },
    el('div', { class: 'bt' }, el('span', { class: 'num' }, n), title),
    el('div', { class: 'bopts' }, ...kids));

  // 1 · size
  const dimsNow = eff.product_dims || eff.inner_dims;
  mode = mode || (eff.product_dims ? 'product_dims' : 'inner_dims');
  const sizeAssumed = !own('inner_dims') && !own('product_dims');
  const ins = ['Length', 'Width', 'Height'].map((l, i) => el('input', { type: 'number', min: 0.1, step: 'any', placeholder: l, 'aria-label': `${l} in ${unit}`,
    value: dimsNow ? +(dimsNow[i] / UNIT[unit]).toFixed(unit === 'mm' ? 0 : 1) : '' }));
  // saved as soon as all three are filled and changed (on leaving a field or Enter), and again on moving to the next step
  const saveSize = async (quiet) => {
    const v = ins.map(i => Number(i.value) * UNIT[unit]);
    if (v.some(x => !(x > 0))) { if (!quiet) ctx.toast('Enter length, width and height'); return; }
    const mm = v.map(x => Math.round(x * 10) / 10);
    const cur = ctx.brief.effective[mode] || [];
    if (own(mode) && mm.every((x, i) => Math.abs(x - (cur[i] || 0)) < 0.05)) return;     // nothing new to save
    if (!own(mode) && dimsNow && mm.every((x, i) => Math.abs(x - dimsNow[i]) < 0.05) && quiet === 'leave') return;
    await ctx.set({ [mode]: mm }, 'Size');
  };
  ins.forEach(i => {
    i.addEventListener('change', () => saveSize(true));
    i.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); saveSize(); } });
  });
  ctx.onLeave?.(() => saveSize('leave'));
  const seg = (opts, cur, pick) => el('div', { class: 'seg sm' }, opts.map(([v, t]) => el('button', { type: 'button', class: v === cur ? 'on' : '', onclick: () => pick(v) }, t)));
  // worked out from the product: our pick, with its reason ("+20 mm a side"); a family's typical size: "Typical"
  const fromProduct = f.inner_dims?.source === 'suggested' && eff.product_dims;
  const sizeTag = fromProduct ? ctx.recTag(f.inner_dims.reason) : sizeAssumed ? el('span', { class: 'assumed' }, 'Typical') : null;
  const size = el('div', { class: 'bsec' },
    el('div', { class: 'bt' }, el('span', { class: 'num' }, '1'), 'Size', sizeTag,
      el('span', { class: 'grow' }),
      seg([['product_dims', 'Product size'], ['inner_dims', 'Box inside']], mode, v => { mode = v; renderBoard(host, ctx); }),
      seg([['cm', 'cm'], ['mm', 'mm'], ['in', 'in']], unit, v => { unit = v; renderBoard(host, ctx); })),
    el('div', { class: 'dims' }, ins, el('span', { class: 'muted small' }, unit)),
    sizeAssumed ? el('div', { class: 'why plain' }, el('b', { class: 'nudge' }, 'Enter yours for an exact price')) : null,
    (() => {                           // say straight away when the size won't go through this factory's machines
      const e = ctx.brief.estimate || {};
      const big = e.ready && !e.can_make && (e.reasons || []).some(r => /larger than/i.test(r));
      return big ? el('div', { class: 'why warn' }, `Too big for ${ctx.brief.maker?.name || 'the factory'}'s machines. Try smaller.`) : null;
    })());

  // 2 · how many (the chips the earlier essentials card had); any number in the box
  const qnow = eff.quantity, qOwn = own('quantity');
  const qIn = el('input', { type: 'number', min: 10, step: 1, placeholder: 'Other', class: 'qother', 'aria-label': 'Number of boxes',
    value: qnow && ![250, 500, 1000, 2000, 5000].includes(qnow) ? qnow : '' });
  const saveQ = () => { const v = Math.round(Number(qIn.value)); if (v >= 10) ctx.set({ quantity: v }, `${v} boxes`); };
  qIn.addEventListener('change', saveQ);
  qIn.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); saveQ(); } });
  const qty = el('div', { class: 'bsec', 'data-key': 'quantity' },
    el('div', { class: 'bt' }, el('span', { class: 'num' }, '2'), 'How many boxes', !qOwn ? el('span', { class: 'assumed' }, 'Typical') : null),
    el('div', { class: 'bopts' }, [250, 500, 1000, 2000, 5000].map(v => el('button', { type: 'button',
      class: 'chip' + (qnow === v ? ' on' : '') + (qnow === v && !qOwn ? ' dash' : ''), onclick: () => ctx.set({ quantity: v }, `${v} boxes`) },
      v.toLocaleString('en-IN'))), qIn),
    d.moq ? el('div', { class: 'why plain' }, `Min ${Number(d.moq).toLocaleString('en-IN')} boxes; fewer on request.`) : null);

  // 3 · packed weight (sharpens the board pick): asked here only while it is unset (L2 asks it too)
  const wnow = eff.weight_band;
  const weight = wnow ? null : row('3', 'Packed weight', WEIGHTS.map(([v, t]) => el('button', { type: 'button',
    class: 'chip', onclick: () => ctx.set({ weight_band: v }, t) }, t)));

  // 3 · material (ply), 4 · strength / GSM, 5 · colour
  const ft = d.finetune || {};
  const ply = ft.plies?.length ? row('4', 'Material', ft.plies.map(o => chip(o, o.set || { ply: o.value }, o.label))) : null;
  const grade = ft.grades?.length ? row('5', 'Strength', ft.grades.map(o => chip(o, o.set || { strength: o.value }, o.label))) : null;
  const colour = d.colour?.length ? row('6', 'Board colour', d.colour.map(o => chip(o, { board_colour: o.value }, o.label))) : null;
  const more = ft.flutes?.length > 1 ? el('details', { class: 'bmore' }, el('summary', {}, 'Flute (thickness)'),
    el('div', { class: 'bopts' }, ft.flutes.map(o => chip(o, o.set || { flute: o.value }, `${o.label}-flute`)))) : null;

  size.dataset.key = 'size'; if (weight) weight.dataset.key = 'weight_band';     // where the page marks a change
  if (ply) ply.dataset.key = 'ply'; if (grade) grade.dataset.key = 'strength';
  if (colour) colour.dataset.key = 'board_colour'; if (more) more.dataset.key = 'flute';
  const prod = !!ctx.brief.usecase;               // the product path asks size, quantity and weight under "Your box"
  const card = el('div', { class: 'bcard' },
    ...(prod ? [] : [size, qty, weight]), ply, grade, colour, more,
    d.notes?.length ? el('div', { class: 'bfoot muted small' }, d.notes.join(' · ')) : null);
  host.replaceChildren(card);
  if (ctx.focus) {
    const g = card.querySelector(`[data-key="${ctx.focus}"]`);
    if (g) g.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }
}

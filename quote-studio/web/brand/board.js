import { unitPref, setUnitPref } from '../shared/util.js';
// L3 · Material and size: one compact card (size, packed weight, ply, strength/GSM, board colour, flute; on a rigid
// box: board thickness, wrap, closure and insert instead of the corrugated rows).
// Plain chips, no drawings. The recommended option in each row carries "★ Recommended · <reason>" (2-3 words,
// backend/reasons.py); every other option shows what it adds to the all-in price per box (GET /api/briefs/<id>/board).
// 2–7 kg split at 5 kg (12 Dec 2026); a saved '2-7' still shows its label
const WEIGHTS = [['lt0.5', 'Under 500 g'], ['0.5-2', '500 g – 2 kg'], ['2-5', '2 – 5 kg'], ['5-7', '5 – 7 kg'], ['7-15', '7 – 15 kg'], ['gt15', 'Over 15 kg']];
const WEIGHT_LABEL = Object.fromEntries([...WEIGHTS, ['2-7', '2 – 7 kg']]);
const UNIT = { cm: 10, mm: 1, in: 25.4 };
const phone = () => matchMedia('(max-width: 767px)').matches;
const hovers = () => matchMedia('(hover: hover) and (pointer: fine)').matches;
// a phone chip shows "5-ply · 150/120/…"; the whole layup is in the chip's title and on Review (Spec as text)
const short = t => (phone() ? String(t).replace(/(\d+\/\d+)(\/\d+){2,}(\s*GSM)?/, '$1/…') : t);
let unit = null, mode = null;
// rows the brand opened with Change ('<brief>:weight|board|rows|colour'), and a weight tapped but not saved yet: the
// board is re-picked from it at once (12 Dec 2026: no wait), the save confirms it
const opened = new Set();
let pending = null;
const isOpen = (b, k) => opened.has(`${b.id}:${k}`);
// the board's pick rule, the same as the server's (backend/level_board.py board_view): the cheapest board that holds
// the top of the weight band (x 1.25 courier), stacks as needed and is 5-ply over 7 kg; fragile: the cheapest of those
// on a B flute
const DESIGN_KG = { 'lt0.5': 0.5, '0.5-2': 2, '2-5': 5, '5-7': 7, '2-7': 7, '7-15': 15, gt15: 20 };
const BAND_TOP = { 'lt0.5': '500 g', '0.5-2': '2 kg', '2-5': '5 kg', '5-7': '7 kg', '2-7': '7 kg', '7-15': '15 kg', gt15: 'over 15 kg' };
export function pickBoard(ladder, { band, courier, need, fragile }) {
  const kg = DESIGN_KG[band] || 1, want = kg * (courier ? 1.25 : 1), minPly = kg > 7 ? 5 : 3;
  const ok = (ladder || []).filter(c => c.metrics.holds_kg >= want - 0.05 && c.metrics.stacks >= need && c.ply >= minPly);
  const soft = fragile ? ok.filter(c => c.flute.includes('B')) : [];
  const pool = soft.length ? soft : ok;
  return pool.length ? pool.reduce((a, c) => (c.price < a.price ? c : a)) : (ladder || []).at(-1) || null;
}
const MIN_MM = 5, MIN_BOX_MM = 20, MAX_MM = 1500;     // what the brief accepts (backend spec.clean): a box 2 cm a side at least

export async function renderBoard(host, ctx) {
  unit = unit || unitPref();
  const { el, inr } = ctx;
  const b = ctx.brief, f = b.fields;
  if (pending && (pending.id !== b.id || b.effective.weight_band === pending.band)) pending = null;   // the save is in
  const eff = pending ? { ...b.effective, weight_band: pending.band } : b.effective;
  // no wait (founder, 12 Dec 2026): the step's data is fetched ahead (on Look) and comes back with each save, so the card
  // draws at once; "Loading…" shows only when it is not here yet
  const ready = ctx.boardNow?.();
  if (!ready) host.replaceChildren(el('div', { class: 'bcard loading' }, el('div', { class: 'muted' }, 'Loading…')));
  let d;
  try { d = ready || await (ctx.board ? ctx.board() : ctx.api(`/api/briefs/${b.id}/board`)); } catch (e) { host.replaceChildren(el('div', { class: 'error-box' }, e.message)); return; }
  d = JSON.parse(JSON.stringify(d));               // the cached copy stays as the server sent it
  if (ctx.brief.id !== b.id) return;
  // only the brand's own picks show selected (or a choice with one option); our guess carries "★ Recommended", and
  // Continue waits until each choice shown here is picked
  const M = (list, key, label) => {
    const l = ctx.mine ? ctx.mine(list, key) : list;
    if (label) ctx.need?.('L3', key, label, l);
    return l;
  };
  ctx.resetNeed?.('L3');
  // Material and strength as one strong pick (founder, 12 Dec 2026): "★ 3-ply · 150/120/150 GSM / Holds up to 5 kg ·
  // lowest cost  [Change]". Continue takes it as it is; Change opens the two rows (no wait: the options are here).
  const own0 = k => f[k] && !['suggested', 'preset'].includes(f[k].source);
  // the one board the server recommends from what the brand gave (weight, size, fragile, courier, stacking): its
  // card on the ladder, so ply, flute and strength always match (12 Dec 2026: ply and grade were picked apart)
  const rb = d.recommend || {};
  const recCard = pending && !b.usecase
    ? pickBoard(d.ladder, { band: pending.band, courier: eff.usage === 'courier', need: d.stack_need, fragile: d.fragile })
    : (d.ladder || []).find(c => c.ply === rb.ply && c.flute === rb.flute && c.strength === rb.strength);
  const rowsOpen = isOpen(b, 'rows') || ['ply', 'strength', 'flute'].includes(ctx.focus);
  const pickLine = !!recCard && !rowsOpen && !['ply', 'strength', 'flute'].some(own0);
  const recSet = recCard ? { ply: recCard.ply, flute: recCard.flute, strength: recCard.strength } : null;
  if (pickLine) M([{ value: 'board', set: recSet, current: false }], 'ply', 'Material & strength');
  if (d.finetune) d.finetune = { ...d.finetune, plies: pickLine ? d.finetune.plies : M(d.finetune.plies, 'ply', 'Material (ply)'),
    grades: pickLine ? d.finetune.grades : M(d.finetune.grades, 'strength', 'Strength'),
    flutes: pickLine ? d.finetune.flutes : M(d.finetune.flutes, 'flute', d.finetune.flutes?.length > 1 ? 'Flute' : null) };
  const showColour = d.colour?.length && !['card', 'litholam'].includes(ctx.brief.made_of?.route);
  const recColour = (d.colour || []).find(o => o.recommended) || (d.colour || [])[0];
  const colourLine = showColour && !isOpen(b, 'colour') && ctx.focus !== 'board_colour';
  // board colour as one line too: Continue takes our pick (kraft) with no extra tap (12 Dec 2026 review)
  if (showColour) d.colour = colourLine && !own0('board_colour')
    ? (M([{ ...recColour, current: false, set: { board_colour: recColour.value } }], 'board_colour', 'Board colour'), d.colour)
    : M(d.colour, 'board_colour', 'Board colour');
  if (d.made_of) {
    const mo0 = d.made_of;
    d.made_of = { ...mo0, options: mo0.single ? mo0.options : M(mo0.options, 'material', 'Made of'),
      backing: !mo0.single && mo0.backing?.length > 1 ? M(mo0.backing, 'backing', 'Backing') : mo0.backing,
      carton: mo0.carton ? { ...mo0.carton, boards: M(mo0.carton.boards, 'carton_board', 'Board'), gsm: M(mo0.carton.gsm, 'carton_gsm', 'Thickness') } : mo0.carton };
  }
  if (d.rigid?.rows) d.rigid = { ...d.rigid, rows: d.rigid.rows.map(r => (r.fixed && r.options.length === 1 ? r
    : { ...r, options: M(r.options, r.key, r.label) })) };

  const own = k => f[k] && !['suggested', 'preset'].includes(f[k].source);
  const delta = x => x == null ? null : Math.abs(x) < 0.005 ? null : el('span', { class: 'dl' }, `${x > 0 ? '+' : '−'}${inr(Math.abs(x), 2)}`);
  // one option chip: label, small detail, price difference (not on the current one), the tag when recommended
  const chip = (o, set, label) => {
    const n = el('button', { type: 'button', class: 'bopt' + (o.current ? ' on' : '') + (o.recommended ? ' isrec' : ''), 'aria-pressed': !!o.current,
      onclick: () => { if (!o.current || !own(Object.keys(set)[0])) ctx.set(set, label); } },
      el('span', { class: 'bo-h' }, el('b', { title: o.label }, wrapSlash(el, short(o.label))), o.recommended ? ctx.recTag(o.reason) : null),
      o.desc ? el('span', { class: 'desc' }, o.desc) : null,
      o.current ? null : delta(o.delta));
    if (hovers()) {                                // no previews on touch: a tap fires these and leaks into the price
      n.addEventListener('mouseenter', () => ctx.preview(set));
      n.addEventListener('focus', () => ctx.preview(set));
      n.addEventListener('mouseleave', () => ctx.endPreview());
      n.addEventListener('blur', () => ctx.endPreview());
    }
    return n;
  };
  const row = (n, title, ...kids) => el('div', { class: 'bsec' },
    el('div', { class: 'bt' }, el('span', { class: 'num' }, n), title),
    el('div', { class: 'bopts' }, ...kids));

  // 1 · size
  mode = mode || (eff.product_dims ? 'product_dims' : 'inner_dims');
  const dimsNow = eff[mode] || null;               // the fields show the size of the kind picked (QA 8)
  // we never suggest a size (founder, Dec): until the brand gives theirs the boxes stay empty
  const sizeAssumed = !own('inner_dims') && !own('product_dims');
  const shown = sizeAssumed || !own(mode) ? null : dimsNow;
  // never round a size away: 100.5 mm stays 100.5 (QA 8: a switch and back saved 101 and moved the price)
  const show = mm => String(+(mm / UNIT[unit]).toFixed(unit === 'mm' ? 1 : unit === 'cm' ? 2 : 3));
  const ins = ['Length', 'Width', 'Height'].map((l, i) => el('input', { type: 'number', min: 0.1, step: 'any', inputmode: 'decimal', placeholder: l, 'aria-label': `${l} in ${unit}`,
    value: shown ? show(shown[i]) : '' }));
  const first = ins.map(i => i.value);             // what we showed: saved again only when the brand changed it
  // saved as soon as all three are filled and changed (on leaving a field or Enter), and again on moving to the next step
  // a value the factory can't take says so under the fields and goes back to the last good size (QA fix 9)
  const sizeMsg = el('div', { class: 'why warn', role: 'alert', hidden: true });
  const fmt = mm => `${+(mm / UNIT[unit]).toFixed(unit === 'mm' ? 0 : 1)} ${unit}`;
  const badSize = msg => {
    sizeMsg.textContent = msg; sizeMsg.hidden = false;
    ins.forEach((i, k) => { i.value = shown ? show(shown[k]) : ''; });
  };
  const saveSize = async (quiet) => {
    const v = ins.map(i => Number(i.value) * UNIT[unit]);
    if (ins.some(i => i.value === '') && quiet === true) return;      // still typing the other sides
    if (ins.every(i => i.value === '') && quiet === 'leave') return;  // left without a size: nothing to save
    if (v.some(x => !(x > 0))) { badSize('Enter length, width and height above zero'); return; }
    if (v.some(x => x > MAX_MM)) { badSize(`Max ${fmt(MAX_MM)} a side`); return; }
    if (ins.every((i, k) => i.value === first[k])) return;           // untouched: nothing to save (never a rounded copy)
    const lo = mode === 'inner_dims' ? MIN_BOX_MM : MIN_MM;
    if (v.some(x => x < lo)) { badSize(`Min ${fmt(lo)} a side`); return; }
    sizeMsg.hidden = true;
    const mm = v.map(x => Math.round(x * 100) / 100);
    const cur = ctx.brief.effective[mode] || [];
    if (own(mode) && mm.every((x, i) => Math.abs(x - (cur[i] || 0)) < 0.05)) return;     // nothing new to save
    if (!own(mode) && dimsNow && mm.every((x, i) => Math.abs(x - dimsNow[i]) < 0.05) && quiet === 'leave') return;
    try { await ctx.set({ [mode]: mm }, 'Size'); } catch (e) { badSize(e.message); }
  };
  ins.forEach(i => {
    i.addEventListener('change', () => saveSize(true));
    i.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); saveSize(); } });
  });
  ctx.onLeave?.(() => saveSize('leave'));
  // Continue waits for the brand's own size (typed here, or given in their words); saved on the way out
  ctx.need?.('L3', 'size', 'Your size', () => !sizeAssumed || ins.every(i => Number(i.value) > 0));
  const seg = (opts, cur, pick) => el('div', { class: 'seg sm' }, opts.map(([v, t]) => el('button', { type: 'button', class: v === cur ? 'on' : '', onclick: () => pick(v) }, t)));
  // worked out from the product: our pick, with its reason ("+20 mm a side"); a family's typical size: "Typical"
  const fromProduct = f.inner_dims?.source === 'suggested' && eff.product_dims;
  const sizeTag = fromProduct ? ctx.recTag(f.inner_dims.reason) : null;
  const size = el('div', { class: 'bsec' },
    el('div', { class: 'bt' }, el('span', { class: 'num' }, '1'), 'Size', sizeTag,
      el('span', { class: 'grow' }),
      seg([['product_dims', 'Product size'], ['inner_dims', 'Box inside']], mode, v => { mode = v; renderBoard(host, ctx); }),
      seg([['in', 'in'], ['cm', 'cm'], ['mm', 'mm']], unit, v => { unit = v; setUnitPref(v); renderBoard(host, ctx); })),
    el('div', { class: 'dims', 'data-key': 'size' }, ins, el('span', { class: 'muted small' }, unit)), sizeMsg,
    // the line stays once the size is saved (QA 9 Dec, phone): it used to vanish on save, the chips below jumped up a
    // line and the brand's next tap (the weight) landed on nothing
    el('div', { class: 'why plain' }, sizeAssumed ? el('b', { class: 'nudge' }, 'Enter your size for an exact price')
      : el('span', { class: 'muted' }, '✓ Priced for your size')),
    (() => {                           // say straight away when the size won't go through this factory's machines
      const e = ctx.brief.estimate || {};
      const big = e.ready && !e.can_make && (e.reasons || []).some(r => /larger than/i.test(r));
      return big ? el('div', { class: 'why warn' }, `Too big for ${ctx.brief.maker?.name || 'the factory'}'s machines. Try smaller.`) : null;
    })());

  // quantity is chosen on Review now (founder, 6 Dec): no "How many boxes" row here

  // 3 · packed weight (sharpens the board pick): one line once given, with Change (12 Dec 2026: it used to vanish, so
  // the input the board rests on couldn't be seen); a tap re-picks the board at once, then saves
  const wnow = eff.weight_band;
  const pickWeight = (v, t) => {
    opened.delete(`${b.id}:weight`);
    if (v === b.effective.weight_band) { renderBoard(host, ctx); return; }
    pending = { id: b.id, band: v };
    renderBoard(host, ctx);
    ctx.set({ weight_band: v }, t).catch(() => { pending = null; renderBoard(host, ctx); });
  };
  const oneLine = (n, title, value, key, extra) => el('div', { class: 'bsec one' + (extra ? ' ' + extra : ''), 'data-key': key },
    el('div', { class: 'bt' }, el('span', { class: 'num' }, n), title, value,
      el('button', { type: 'button', class: 'linkbtn bchange', 'aria-label': `Change ${title.toLowerCase()}`,
        onclick: () => { opened.add(`${b.id}:${key === 'weight_band' ? 'weight' : key === 'board_colour' ? 'colour' : 'board'}`); renderBoard(host, ctx); } }, 'Change')));
  const weight = wnow && !isOpen(b, 'weight')
    ? oneLine('3', 'Packed weight', el('b', { class: 'oneval' }, WEIGHT_LABEL[wnow] || wnow), 'weight_band')
    : row('3', 'Packed weight', WEIGHTS.map(([v, t]) => el('button', { type: 'button',
      class: 'chip' + (v === wnow ? ' on' : ''), 'aria-pressed': v === wnow, onclick: () => pickWeight(v, t) }, t)));

  // 3 · material (ply), 4 · strength / GSM, 5 · colour
  const ft = d.finetune || {}, ft0 = ft;
  const ply = ft.plies?.length ? row('4', 'Material', ft.plies.map(o => chip(o, o.set || { ply: o.value }, o.label))) : null;
  const grade = ft.grades?.length ? row('5', 'Strength', ft.grades.map(o => chip(o, o.set || { strength: o.value }, o.label))) : null;
  // Board (12 Dec 2026 review): one line, our board in plain words, why from what the brand gave above
  //   "Board ★ Everyday 3-ply, B-flute  Change" / "Rated 4 kg · yours up to 500 g, courier · cushions glass"
  // Change: three ready boards (cheaper, ours, stronger) with what each costs and why; "Pick ply and paper" opens rows
  const kgDown = n => `${n >= 10 ? Math.floor(n) : Math.floor(n * 2) / 2} kg`;
  const boardName = c => `${c.label.replace(/\+$/, '')} ${c.ply}-ply` + ((ft0.flutes || []).length > 1 || c.ply > 3 ? `, ${c.flute}-flute` : '');
  const glass = c => d.fragile && c.flute.includes('B');
  const yours = wnow ? `yours up to ${BAND_TOP[wnow] || WEIGHT_LABEL[wnow]}` + (eff.usage === 'courier' ? ', courier' : '') : null;
  let pick = null;
  if (pickLine && !isOpen(b, 'board')) {
    const why = [`Rated ${kgDown(recCard.metrics.holds_kg)}`, yours || 'picked for about 1 kg · set weight above',
      glass(recCard) ? 'cushions glass' : null, d.stack_need > 3 ? `stacks ${d.stack_need} high` : null].filter(Boolean).join(' · ');
    pick = oneLine('4', 'Board', el('b', { class: 'oneval', title: recCard.grade || '' }, el('span', { class: 'star', 'aria-hidden': 'true' }, '★ '), boardName(recCard)), 'ply', 'bpick');
    pick.append(el('span', { class: 'bp-why', role: 'status', 'aria-live': 'polite' }, why[0].toUpperCase() + why.slice(1)));
  } else if (pickLine) {
    const byPrice = [...(d.ladder || [])].sort((x, y) => x.price - y.price);
    const i = byPrice.indexOf(recCard);
    const want = (DESIGN_KG[wnow] || 1) * (eff.usage === 'courier' ? 1.25 : 1);
    const three = [byPrice[i - 1], recCard, byPrice[i + 1]].filter(Boolean);
    const say = c => c === recCard ? `Rated ${kgDown(c.metrics.holds_kg)}` + (glass(c) ? ' · cushions glass' : '')
      : c.price < recCard.price ? (c.metrics.holds_kg < want - 0.05 ? `Rated ${kgDown(c.metrics.holds_kg)}, below your ${BAND_TOP[wnow] || '1 kg'}`
        : d.fragile && !c.flute.includes('B') ? 'Thin flute, no cushion for glass'
          : c.ply < (DESIGN_KG[wnow] > 7 ? 5 : 3) ? '3-ply, too light over 7 kg' : `Rated ${kgDown(c.metrics.holds_kg)} · less margin`)
        : `Rated ${kgDown(c.metrics.holds_kg)} · more than you need`;
    const opt = c => el('button', { type: 'button', class: 'bopt3' + (c === recCard ? ' ours' : '') + (c.price < recCard.price && c !== recCard ? ' less' : ''),
      onclick: () => { opened.delete(`${b.id}:board`); ctx.set({ ply: c.ply, flute: c.flute, strength: c.strength }, boardName(c)); } },
      el('b', {}, c === recCard ? '★ ' : '', boardName(c)),
      el('span', { class: 'p' }, c === recCard ? 'Ours' : `${c.price > recCard.price ? '+' : '−'}${inr(Math.abs(c.price - recCard.price), 2)}`),
      el('span', { class: 'd' }, say(c)));
    pick = el('div', { class: 'bsec bpick3', 'data-key': 'ply' },
      el('div', { class: 'bt' }, el('span', { class: 'num' }, '4'), 'Board'),
      el('div', { class: 'b3' }, ...three.map(opt)),
      el('div', { class: 'b3foot muted small' }, recCard.grade ? `Paper ${String(recCard.grade).replace(/^\d-ply · /, '')}` : null,
        el('button', { type: 'button', class: 'linkbtn bchange', onclick: () => { opened.add(`${b.id}:rows`); renderBoard(host, ctx); } }, 'Pick ply and paper')));
  }
  // no board colour under a mono carton face (QA fix 8): the carton board or the printed top sheet is the face
  const curColour = (d.colour || []).find(o => o.current) || null;
  const colour = !showColour ? null : colourLine
    ? oneLine('6', 'Board colour', el('b', { class: 'oneval' }, curColour ? '' : el('span', { class: 'star', 'aria-hidden': 'true' }, '★ '), (curColour || recColour).label), 'board_colour')
    : row('6', 'Board colour', d.colour.map(o => chip(o, { board_colour: o.value }, o.label)));
  // flute: a row like the others, open (8 Dec: was folded behind a "Flute (thickness)" click)
  const more = ft.flutes?.length > 1 ? row('7', 'Flute (thickness)', ft.flutes.map(o => chip(o, o.set || { flute: o.value }, `${o.label}-flute`))) : null;

  size.dataset.key = 'size'; if (weight) weight.dataset.key = 'weight_band';     // where the page marks a change
  if (ply) ply.dataset.key = 'ply'; if (grade) grade.dataset.key = 'strength';
  if (colour) colour.dataset.key = 'board_colour'; if (more) more.dataset.key = 'flute';
  // Made of (first row): Corrugated / Mono carton / Rigid (soon); a mono carton adds Backing (Card only / On flute),
  // and card adds Board and Thickness. One line when this factory makes only one for this design.
  const mo = d.made_of || {};
  const soonChip = o => el('button', { type: 'button', class: 'bopt soon', 'aria-disabled': 'true',
    onclick: () => ctx.toast(o.line || 'Coming soon') }, el('span', { class: 'bo-h' }, el('b', {}, o.label)),
    el('span', { class: 'desc' }, 'Soon'));
  const madeOf = mo.single ? el('div', { class: 'bsec one' }, el('div', { class: 'bt' }, el('span', { class: 'num' }, '1'), 'Made of',
      el('b', { class: 'oneval' }, mo.single + (mo.backing_single ? ` · ${mo.backing_single}` : ''))))
    : mo.options?.length ? row('1', 'Made of', mo.options.map(o => o.soon ? soonChip(o)
      : chip(o.twin_name ? { ...o, desc: `As ${o.twin_name.replace(/^Rigid /, '').replace(/ box$/, '')}` } : o, o.set, o.label))) : null;
  // rigid box (RIGID_SPEC §4): Board thickness · Wrap · Closure (the book box's magnet is fixed) · Insert, each priced
  const rg = d.rigid?.rows || [];
  const rigidRows = rg.map(r => {
    const one = r.fixed && r.options.length === 1;
    const n = one ? el('div', { class: 'bsec one' }, el('div', { class: 'bt' }, el('span', { class: 'num' }, '1'), r.label,
        el('b', { class: 'oneval' }, r.options[0].label + (r.options[0].desc ? ` · ${r.options[0].desc.toLowerCase()}` : ''))))
      : row('1', r.label, r.options.map(o => chip(o, o.set, `${o.label} ${r.label.toLowerCase()}`)));
    n.dataset.key = r.key;
    return n;
  });
  const backing = !mo.single && mo.backing?.length > 1 ? row('1', 'Backing', mo.backing.map(o => chip(o, o.set, o.label)))
    : (mo.single || !mo.backing_single ? null : el('div', { class: 'bsec one' }, el('div', { class: 'bt' }, el('span', { class: 'num' }, '1'),
      'Backing', el('b', { class: 'oneval' }, mo.backing_single))));
  const cb = mo.carton;
  const cboard = cb?.boards?.length ? row('1', 'Board', cb.boards.map(o => chip(o, o.set, o.label))) : null;
  const cgsm = cb?.gsm?.length ? row('1', 'Thickness', cb.gsm.map(o => chip(o, o.set, o.label))) : null;
  const note = mo.note ? el('div', { class: 'why warn' }, mo.note) : null;
  if (madeOf) madeOf.dataset.key = 'material'; if (backing) backing.dataset.key = 'backing';
  if (cboard) cboard.dataset.key = 'carton_board'; if (cgsm) cgsm.dataset.key = 'carton_gsm';
  const prod = !!ctx.brief.usecase;               // the product path asks size and weight under "Your box"
  // phone (FIXES C14), 12 Dec 2026: every row is one line until opened, so nothing folds under a "More options" any more
  const main = pick ? [pick] : [ply, grade, more].filter(Boolean);
  const card = el('div', { class: 'bcard' },
    madeOf, backing, note, ...rigidRows, ...(prod ? [] : [size, weight]), cboard, cgsm, ...main, colour,
    d.notes?.length ? el('div', { class: 'bfoot muted small' }, d.notes.join(' · ')) : null);
  let n = 0;                                      // rows numbered in the order they show
  card.querySelectorAll(':scope > .bsec > .bt > .num, :scope > .bfold > .bsec > .bt > .num').forEach(x => { x.textContent = String(++n); });
  host.replaceChildren(card);
  if (ctx.focus) {
    const g = card.querySelector(`[data-key="${ctx.focus}"]`);
    if (g) g.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }
}

// a long layup ("5-ply · 150/120/120/120/150 GSM") may break after each slash on a phone
function wrapSlash(el, text) {
  return String(text).split('/').flatMap((p, i) => i ? ['/', el('wbr'), p] : [p]);
}

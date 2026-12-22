import { unitPref, setUnitPref, typedFor, mmIn } from '../shared/util.js';
// UNITS_MATRIX U5: a thickness the server gives in mm ("1.5 mm · thin") reads "1.5 mm (0.06 in) · thin" (shown here; never converted on the server)
const withIn = t => String(t).replace(/^(\d+(?:\.\d+)?) mm\b/, (_, n) => mmIn(Number(n)));
// L3 · Material and size: one compact card (size, packed weight, ply, strength/GSM, board colour, flute; on a rigid
// box: board thickness, wrap, closure and insert instead of the corrugated rows).
// Plain chips, no drawings. The recommended option in each row carries "★ Recommended · <reason>" (2-3 words,
// backend/reasons.py); every other option shows what it adds to the all-in price per box (GET /api/briefs/<id>/board).
const WEIGHTS = [['lt0.5', 'Under 500 g'], ['0.5-2', '500 g – 2 kg'], ['2-7', '2 – 7 kg'], ['7-15', '7 – 15 kg'], ['gt15', 'Over 15 kg']];
const UNIT = { cm: 10, mm: 1, in: 25.4 };
const phone = () => matchMedia('(max-width: 767px)').matches;
const hovers = () => matchMedia('(hover: hover) and (pointer: fine)').matches;
// a phone chip shows "5-ply · 150/120/…"; the whole layup is in the chip's title and on Review (Spec as text)
const short = t => (phone() ? String(t).replace(/(\d+\/\d+)(\/\d+){2,}(\s*GSM)?/, '$1/…') : t);
let unit = null, mode = null, foldOpen = false;
const MIN_MM = 5, MIN_BOX_MM = 20, MAX_MM = 1500;     // what the brief accepts (backend spec.clean): a box 2 cm a side at least

export async function renderBoard(host, ctx) {
  unit = unit || unitPref();
  const { el, inr } = ctx;
  const b = ctx.brief, eff = b.effective, f = b.fields;
  host.replaceChildren(el('div', { class: 'bcard loading' }, el('div', { class: 'muted' }, 'Loading…')));
  let d;
  try { d = await ctx.api(`/api/briefs/${b.id}/board`); } catch (e) { host.replaceChildren(el('div', { class: 'error-box' }, e.message)); return; }
  if (ctx.brief.id !== b.id) return;
  // only the brand's own picks show selected (or a choice with one option); our guess carries "★ Recommended", and
  // Continue waits until each choice shown here is picked
  const M = (list, key, label) => {
    const l = ctx.mine ? ctx.mine(list, key) : list;
    if (label) ctx.need?.('L3', key, label, l);
    return l;
  };
  ctx.resetNeed?.('L3');
  if (d.finetune) d.finetune = { ...d.finetune, plies: M(d.finetune.plies, 'ply', 'Material (ply)'), grades: M(d.finetune.grades, 'strength', 'Strength'),
    flutes: M(d.finetune.flutes, 'flute', d.finetune.flutes?.length > 1 ? 'Flute' : null) };
  if (d.colour && !['card', 'litholam'].includes(ctx.brief.made_of?.route)) d.colour = M(d.colour, 'board_colour', 'Board colour');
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
      o.desc ? el('span', { class: 'desc' }, withIn(o.desc)) : null,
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
  // UNITS_MATRIX U3: exactly as typed when it was typed in this unit
  const typedNow = shown ? typedFor(shown, unit, ctx.brief.typed) : null;
  const show = (mm, i) => (typedNow ? String(typedNow.values[i]) : String(+(mm / UNIT[unit]).toFixed(unit === 'mm' ? 1 : unit === 'cm' ? 2 : 3)));
  const ins = ['Length', 'Width', 'Height'].map((l, i) => el('input', { type: 'number', min: 0.1, step: 'any', inputmode: 'decimal', placeholder: l, 'aria-label': `${l} in ${unit}`,
    value: shown ? show(shown[i], i) : '' }));
  const first = ins.map(i => i.value);             // what we showed: saved again only when the brand changed it
  // saved as soon as all three are filled and changed (on leaving a field or Enter), and again on moving to the next step
  // a value the factory can't take says so under the fields and goes back to the last good size (QA fix 9)
  const sizeMsg = el('div', { class: 'why warn', role: 'alert', hidden: true });
  const fmt = mm => `${+(mm / UNIT[unit]).toFixed(unit === 'mm' ? 0 : 1)} ${unit}`;
  const badSize = msg => {
    sizeMsg.textContent = msg; sizeMsg.hidden = false;
    ins.forEach((i, k) => { i.value = shown ? show(shown[k], k) : ''; });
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
    const mm = v;                                    // U2: exact (the server converts the typed numbers once, below)
    const cur = ctx.brief.effective[mode] || [];
    if (own(mode) && mm.every((x, i) => Math.abs(x - (cur[i] || 0)) < 0.05)) return;     // nothing new to save
    if (!own(mode) && dimsNow && mm.every((x, i) => Math.abs(x - dimsNow[i]) < 0.05) && quiet === 'leave') return;
    try { await ctx.set({ [mode]: { l: Number(ins[0].value), w: Number(ins[1].value), h: Number(ins[2].value), unit } }, 'Size'); } catch (e) { badSize(e.message); }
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
      return big ? el('div', { class: 'why warn' }, (ctx.market ? 'Too big for the manufacturers on Snaplogo. Try smaller.' : `Too big for ${ctx.brief.maker?.name || 'the factory'}'s machines. Try smaller.`)) : null;
    })());

  // quantity is chosen on Review now (founder, 6 Dec): no "How many boxes" row here

  // 3 · packed weight (sharpens the board pick): asked here only while it is unset (L2 asks it too)
  const wnow = eff.weight_band;
  const weight = wnow ? null : row('3', 'Packed weight', WEIGHTS.map(([v, t]) => el('button', { type: 'button',
    class: 'chip', onclick: () => ctx.set({ weight_band: v }, t) }, t)));

  // 3 · material (ply), 4 · strength / GSM, 5 · colour
  const ft = d.finetune || {};
  const ply = ft.plies?.length ? row('4', 'Material', ft.plies.map(o => chip(o, o.set || { ply: o.value }, o.label))) : null;
  // custom strength by BS number (B6): applied through the same ctx.set the chips use, strength = "bs_12" / "bs_12_5"
  const cbs = d.custom_bs;
  const grade = ft.grades?.length ? row('5', 'Strength', ft.grades.map(o => chip(o, o.set || { strength: o.value }, o.label))) : null;
  if (grade && d.flute_note) grade.append(el('div', { class: 'why plain' }, el('span', { class: 'muted' }, d.flute_note)));   // 20 Dec (user): the 180 GSM flute cap
  if (grade && cbs) {
    const inp = el('input', { type: 'number', class: 'qother', min: cbs.min, max: cbs.max, step: cbs.step || 0.5, inputmode: 'decimal',
      placeholder: 'BS', 'aria-label': 'Custom burst strength (kg/cm²)', value: cbs.value == null ? '' : String(cbs.value) });
    const apply = () => {
      if (inp.value.trim() === '') return;
      const raw = Number(inp.value);
      if (!Number.isFinite(raw)) return;
      // 20 Dec (critic M1): steps of 0.5 between min and max, as the server takes them (12.3 -> 12.5); a change is said, never silent
      const v = Math.min(cbs.max, Math.max(cbs.min, Math.round(raw * 2) / 2)); inp.value = String(v);
      if (v !== raw) ctx.toast?.(`Burst strength goes from ${cbs.min} to ${cbs.max} kg/cm² in steps of 0.5, so we used ${v}.`);
      const [w, t] = String(v).split('.');
      const cur = (ft.grades || []).find(o => o.current)?.set || {};        // 20 Dec (audit): the ply and flute too, as the strength chips set them
      ctx.set({ ...cur, strength: `bs_${w}${t ? `_${t}` : ''}` }, `Custom BS ${v}`);
    };
    inp.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); apply(); } });
    grade.append(el('div', { class: 'bopts bscustom' }, el('span', { class: 'muted small' }, 'Custom BS'), inp, el('span', { class: 'muted small' }, 'kg/cm²'),
        el('button', { type: 'button', class: 'chip', onclick: apply }, 'Apply')),
      el('div', { class: 'why plain' }, el('span', { class: 'muted' }, (ctx.market ? "We build the lightest board from the manufacturers' papers that reaches this burst strength." : "We build the lightest board from this factory's papers that reaches this burst strength. If none does, you get its strongest, with its real BS on the card."))));
  }
  // no board colour under a mono carton face (QA fix 8): the carton board or the printed top sheet is the face
  const colour = d.colour?.length && !['card', 'litholam'].includes(ctx.brief.made_of?.route) ? row('6', 'Board colour', d.colour.map(o => chip(o, o.set || { board_colour: o.value }, o.label))) : null;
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
  // phone (FIXES C14): one decision a row stays open (made of, size, weight); the board rows our pick already
  // answers (material, strength, colour, flute) fold under "More options", so "Looks right" stays one tap
  const secondary = [ply, grade, colour, more].filter(Boolean);
  let fold = null;
  if (phone() && secondary.length) {
    const cur = list => (list || []).find(o => o.current)?.label;
    const sum = [cur(ft.plies), cur(ft.grades), cur(d.colour), ft.flutes?.length > 1 && cur(ft.flutes) ? `${cur(ft.flutes)}-flute` : null].filter(Boolean).map(t => short(t)).join(' · ');
    const inFold = ['ply', 'strength', 'board_colour', 'flute'].includes(ctx.focus);
    fold = el('details', { class: 'bfold', 'data-key': 'more_options', open: foldOpen || inFold ? true : null,
      ontoggle: e => { foldOpen = e.currentTarget.open; } },
      el('summary', {}, el('span', { class: 'bf-t' }, 'More options'), sum ? el('span', { class: 'bf-s' }, sum) : null), ...secondary);
  }
  const card = el('div', { class: 'bcard' },
    madeOf, backing, note, ...rigidRows, ...(prod ? [] : [size, weight]), cboard, cgsm, ...(fold ? [fold] : secondary),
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

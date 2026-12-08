// "Your box": the product path (decided after a research + debate round). A brand that only knows what it ships
// answers 1-3 tap questions about the product ("{Noun} size", "Each box holds", "Packed weight" where contents
// vary; quantity is chosen on Review); we compute the box and show up to 3 boxes this factory makes, priced. A second debate
// set the facts line: "Box inside 19×19×12.5 cm ✎ · Packed 1.7 kg ✎ · Fragile ✎ · Courier bills ~2 kg", each
// tappable, so a brand that knows its box types it; the brand's own numbers are never overwritten.
// Backend: GET/POST/DELETE /api/briefs/<id>/product (backend/level_product.py, data in backend/usecases.json).
import { drawBox } from '../shared/boxart.js';
import { askedRecord } from './ask.js';

const CAMERA = '<svg viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h3l1.6-2.2h6.8L17 8h3v11H4z"/><circle cx="12" cy="13.2" r="3.4"/><path d="M19 3v4M17 5h4"/></svg>';

export async function renderProduct(host, ctx) {
  const { el, inr, api } = ctx;
  const id = ctx.brief.id;
  let v;
  try { v = await api(`/api/briefs/${id}/product`); } catch (e) { host.append(el('div', { class: 'error-box' }, e.message)); return; }

  // why: a change made from somewhere else than its own row (the trim chip resizes the box) is marked on the row
  // it changed, with this reason (QA B7)
  const post = async (body, why) => {
    try {
      const r = await api(`/api/briefs/${id}/product`, { method: 'POST', body });
      if (why && ctx.refresh) { await ctx.refresh(r.brief, why); document.dispatchEvent(new CustomEvent('snaplogo:set', { detail: {} })); }
      else (ctx.setBrief || ctx.refresh)(r.brief);
    } catch (e) { ctx.toast(e.message); }
  };
  // typical: true -> "Typical" (our guess about the product or order), PHOTO -> "From your photo" (read from the
  // brand's photo), or a string shown in its place ("≈ 430 g")
  const PHOTO = 'From your photo';
  // design review: "Typical" has one look — a dashed outline on the assumed choice and one small tag beside the
  // row's label, never inside the chip ("≈ 45 g" and "From your photo" stay: they are data, not a guess)
  // founder (Dec): no default picks unless we are sure, so our typical guess is not shown selected
  const chip = (label, on0, typical, onclick) => { const on = on0 && typical !== true; return el('button', { type: 'button', class: 'chip' + (on ? ' on' : ''), 'aria-pressed': on ? 'true' : 'false', 'data-typical': typical === true ? '1' : null, onclick },
    label, typical && typical !== true ? el('em', { class: 'typ' + (typical === PHOTO ? ' photo' : ' sum') }, typical) : null); };
  const row = (label, key, kids, tag) => {
    const typ = tag ?? null;
    return el('div', { class: 'prow', 'data-key': key }, el('span', { class: 'plabel' }, label, typ ? ' ' : null, typ), el('div', { class: 'popts' }, ...kids));
  };

  const rows = [];
  if (v.close?.length > 1) {                       // two products read alike: the brand says which
    rows.push(row('Closest to', 'usecase', v.close.map(c => chip(c.label, c.id === v.id, false, () => c.id !== v.id && post({ usecase: c.id }))) ));
  }
  const cm = mm => +(mm / 25.4).toFixed(1);      // shown in inches (founder, Dec: inch by default)
  const dimsForm = (start, label, onSave) => {     // three inch boxes, prefilled: the brand's own size
    const ins = (start || []).map((x, i) => el('input', { type: 'number', min: 1, step: 0.25, inputmode: 'decimal', value: cm(x),
      'aria-label': ['Length', 'Width', 'Height'][i] + ' in inches', class: 'pnum' }));
    const save = () => {
      const mm = ins.map(i => Math.round(parseFloat(i.value) * 25.4));
      if (mm.some(x => !(x >= 10 && x <= 2000))) { ctx.toast('Enter length, width and height in inches'); return; }
      onSave(mm);
    };
    ins.forEach(i => i.addEventListener('keydown', e => { if (e.key === 'Enter') save(); }));
    return el('span', { class: 'pform' }, el('span', { class: 'muted' }, label), ins[0], '×', ins[1], '×', ins[2], ' in ',
      el('button', { type: 'button', class: 'chip on', onclick: save }, 'Save'));
  };
  for (const q of v.questions) {
    if (q.kind === 'dims') {                      // the box's inside size: prefilled, saved as soon as it changes
      const ins = q.value.map((x, i) => el('input', { type: 'number', min: 1, step: 0.25, inputmode: 'decimal', value: q.own ? cm(x) : '',
        placeholder: q.own ? null : ['Length', 'Width', 'Height'][i], 'aria-label': ['Length', 'Width', 'Height'][i] + ' in inches', class: 'pnum' }));
      const save = () => {
        const mm = ins.map(i => Math.round(parseFloat(i.value) * 25.4));
        if (mm.some(x => !(x >= 10 && x <= 2000))) return;
        if (q.own && mm.every((x, i) => Math.abs(x - q.value[i]) < 1)) return;
        post({ answers: { box_inner: mm } });
      };
      ins.forEach(i => { i.addEventListener('change', save); i.addEventListener('keydown', e => { if (e.key === 'Enter') i.blur(); }); });
      // not theirs yet: say which size the price is for (it was a price with empty boxes, QA 9 Dec); one tap keeps it
      const priced = !q.own && q.value?.length === 3 ? el('span', { class: 'phint' },
        `Priced for ${q.value.map(cm).join(' × ')} in${q.reason ? `, ${q.reason}` : ''}${v.photo?.size ? ' (from your photo)' : ''}. Type yours if you know it.`,
        el('button', { type: 'button', class: 'linkbtn', onclick: () => post({ answers: { box_inner: q.value } }) }, 'Use this size')) : null;
      rows.push(row(q.label, 'size', [el('span', { class: 'pform' }, ins[0], '×', ins[1], '×', ins[2], ' in'),
        q.own ? el('button', { type: 'button', class: 'linkbtn', onclick: () => post({ answers: { box_inner: null } }) }, 'Clear') : null, priced]));   // brands know their box size: ask it first
      continue;
    }
    const clear = q.key === 'variant' || q.key === 'count' ? { box_inner: null, my_dims: null } : q.key === 'weight' ? { packed_g: null } : {};
    const kids = q.options.map(o => {
      const typ = q.photo && o.id === q.value ? PHOTO                  // the size printed in their photo
        : o.id === q.typical && (q.key === 'weight' && q.typical_text ? q.typical_text : true);   // weight: the sum
      const c = chip(o.label, o.id === q.value, typ, () => o.id !== q.value && post({ answers: { ...clear, [q.key]: q.key === 'count' ? +o.id : o.id } }));
      if (o.sub) c.append(el('small', { class: 'psub' }, o.sub));
      return c;
    });
    if (q.key === 'variant' && v.generic) {        // a product we don't list: their own size for one item
      const mine = q.value === 'my';
      const slot = el('span', {});
      const my = chip(mine && v.my_dims ? `My size ${v.my_dims.map(cm).join('×')} in` : 'My size', mine, mine && q.photo ? PHOTO : false,
        () => slot.replaceChildren(dimsForm(v.my_dims || [160, 80, 40], 'One item:', mm => post({ answers: { my_dims: mm, box_inner: null } }))));
      kids.push(my, slot);
    }
    rows.push(row(q.label, { count: 'items_per_box', weight: 'weight_band' }[q.key] || 'product_dims', kids));
  }
  // quantity is chosen on Review now (founder, 6 Dec): no "Boxes to order" row here

  // the facts we worked out, each one tappable: the brand who knows its box types it here
  const f = v.facts || {};
  const factsLine = el('div', { class: 'pfacts', 'data-key': 'size' });
  const kg = g => `${+(g / 1000).toFixed(g < 1000 ? 2 : 1)} kg`;
  const fact = (text, own, onclick, title) => el('button', { type: 'button', class: 'pfact' + (own ? ' own' : ''), onclick, title },
    text, el('span', { class: 'pen', 'aria-hidden': 'true' }, '✎'));
  // courier slab (packed weight or volume weight on the real outside, rounded up) and a trim chip when it drops a slab
  const drawFacts = () => factsLine.replaceChildren(...[
    f.courier?.kg ? ctx.courierLine(f.courier, f.inner, false, mm => post({ answers: { box_inner: mm } }, 'trimmed for the courier')) : null].filter(Boolean));
  if (f.inner) drawFacts();

  const picked = ctx.brief.usecase?.picked;
  const sent = askedRecord();                      // the photo they sent for this box: shown in its card, not asked for again
  const sentPic = sent?.brief === id ? sent.imgs?.[0] : null;
  const isOn = c => c.current && (picked || c.photo || v.cards.length === 1);     // our recommended box is not picked
  ctx.resetNeed?.('P');
  ctx.need?.('P', 'design', 'A box', v.cards.map(c => ({ value: c.code, set: { design: c.code }, current: isOn(c) })));
  const cards = v.cards.map((c, i) => el('button', { type: 'button', class: 'dcard pcard' + (isOn(c) ? ' on' : ''),
    'aria-label': `Choose ${c.name}, ${inr(c.price, 2)} a box`, onclick: () => !isOn(c) && post({ design: c.code }),
    onmouseenter: ctx.canHover?.() ? () => { try { ctx.preview({ design: c.code }); } catch { /* preview is optional */ } } : null,
    onmouseleave: ctx.canHover?.() ? () => { try { ctx.endPreview(); } catch { /* */ } } : null },
    el('div', { class: 'art' }, drawBox(c.art, (v.facts?.inner) || c.art_dims, { title: c.name })),
    isOn(c) && picked ? el('em', { class: 'tag' }, 'Your pick')
      : c.style && !c.current ? el('em', { class: 'tag photo' }, 'Like your photo') : null,   // their photo's box, not our pick
    el('b', {}, c.name),
    c.current && !picked ? ctx.recTag(c.photo ? 'like your photo' : null) : null,   // else the why line below is the reason
    el('span', { class: 'why' }, c.why),
    el('span', { class: 'pprice' }, el('b', {}, inr(c.price, 2)), ' a box')));


  host.append(...[
    el('div', { class: 'lhead' }, el('h2', {}, `Your box for ${v.label.charAt(0).toLowerCase() + v.label.slice(1)}`,
      v.photo?.product ? el('em', { class: 'typ photo' }, PHOTO) : null),             // the product came from their photo
      v.summary ? el('p', { class: 'psum' }, v.summary) : null,          // the whole recommendation in one line
      v.estimated ? el('p', { class: 'muted' }, el('em', { class: 'typ' }, 'Estimated'), ' change to yours') : null),
    el('div', { class: 'pcard-q' }, ...rows),
    cards.length ? el('div', { class: 'dgrid pgrid', 'data-key': 'design' }, ...cards,
      el('button', { type: 'button', class: 'dcard pcard pupload' + (sentPic ? ' has' : ''), onclick: () => ctx.pickPhoto?.(),
        'aria-label': sentPic ? 'Send another photo' : 'Upload a photo of your product or a box you like' },
        sentPic ? el('img', { class: 'pupimg', src: sentPic, alt: 'Your photo' }) : el('span', { class: 'pupicon', html: CAMERA }),
        el('b', {}, 'Your photo'), el('span', { class: 'why' }, sentPic ? 'Send another photo' : 'Product or a box you like')))
      : el('div', { class: 'empty' }, `${ctx.brief.maker?.name || 'This factory'} can't make this. Pick a box type instead.`),
    factsLine].filter(Boolean));
}

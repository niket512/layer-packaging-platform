// Itemised quote: per-box lines, one-time tooling, price breaks, terms. Read-only or editable (factory review).
import { el, inr, num } from './util.js';

export const STATUS = {
  instant: ['Instant, from their rate card', 'wait'],
  estimate: ['Estimate, awaiting the factory', 'wait'],
  needs_review: ['With the factory for review', 'wait'],
  confirmed: ['Confirmed by the factory', 'ok'],
  adjusted: ['Confirmed, price adjusted', 'ok'],
  declined: ['Declined', 'no'],
  superseded: ['Replaced by a newer brief', 'no'],
};

export function statusPill(s) {
  const [t, k] = STATUS[s] || [s, 'wait'];
  return el('span', { class: `pill ${k}` }, t);
}

/** q: {qty, lines, one_time, per_box, one_time_total, landed_per_box, breaks, terms, lead_days}
 *  opts.editable → inputs; opts.onChange(lines{key:val}, oneTime{key:val})
 *  opts.allIn → the brand's view: one-time costs spread into the box line, never named (founder, 7 Dec) */
export function quoteBreakdown(q, opts = {}) {
  if (opts.allIn) return allInBreakdown(q);
  const lines = q.lines.map(l => ({ ...l }));
  const one = q.one_time.map(o => ({ ...o }));
  const wrap = el('div', { class: 'qb' });
  const totalEl = el('b', { class: 'num' });
  const landedEl = el('span', { class: 'muted num' });
  const otEl = el('b', { class: 'num' });

  function recompute() {
    const pb = lines.reduce((a, l) => a + Number(l.per_box || 0), 0);
    const ot = one.filter(o => !o.included).reduce((a, o) => a + Number(o.inr || 0), 0);
    totalEl.textContent = inr(pb, 2);
    otEl.textContent = inr(ot, 0);
    landedEl.textContent = `${inr(pb + ot / q.qty, 2)} a box with tooling · ${inr(pb * q.qty, 0)} before die & plates`;
    opts.onChange && opts.onChange(Object.fromEntries(lines.map(l => [l.key, Number(l.per_box)])),
      Object.fromEntries(one.map(o => [o.key, Number(o.inr)])), pb, ot);
  }

  const cell = (obj, key, step) => opts.editable
    ? el('input', { type: 'number', step, min: 0, value: obj[key], class: 'num', 'aria-label': obj.label,
      oninput: e => { obj[key] = e.target.value; recompute(); } })
    : el('span', { class: 'num' }, key === 'inr' ? inr(obj[key], 0) : inr(obj[key], 2));

  wrap.append(el('table', { class: 'lines' },
    el('caption', {}, `Per box at ${num(q.qty)} boxes`),
    el('tbody', {}, lines.map(l => el('tr', {}, el('td', {}, l.label), el('td', {}, cell(l, 'per_box', 0.05))))),
    el('tfoot', {}, el('tr', {}, el('td', {}, 'Price per box'), el('td', {}, totalEl)))));
  if (one.length) {
    wrap.append(el('table', { class: 'lines' },
      el('caption', {}, 'One-time (die, plates, blocks)'),
      el('tbody', {}, one.map(o => el('tr', {}, el('td', {}, o.label + (o.included ? ' (in box price)' : '')),
        el('td', {}, o.included ? el('span', { class: 'muted' }, 'included') : cell(o, 'inr', 50))))),
      el('tfoot', {}, el('tr', {}, el('td', {}, 'One-time total'), el('td', {}, otEl)))));
  }
  wrap.append(el('p', { class: 'landed' }, landedEl));
  if (q.breaks && q.breaks.length > 1 && !opts.editable) {
    wrap.append(el('table', { class: 'breaks' },
      el('thead', {}, el('tr', {}, el('th', {}, 'Quantity'), el('th', {}, 'Per box'), el('th', {}, 'With tooling'))),
      el('tbody', {}, q.breaks.map(b => el('tr', { class: b.qty === q.qty ? 'sel' : '' },
        el('td', {}, num(b.qty)), el('td', { class: 'num' }, inr(b.per_box, 2)),
        el('td', { class: 'num' }, inr(b.per_box + b.one_time_total / b.qty, 2)))))));
  }
  if (q.terms) {
    const t = q.terms;
    wrap.append(el('dl', { class: 'terms' },
      el('dt', {}, 'Lead time'), el('dd', {}, `${q.lead_days ?? t.lead_days} working days from artwork approval`),
      el('dt', {}, 'GST'), el('dd', {}, `${t.gst_pct}% extra`),
      el('dt', {}, 'Freight'), el('dd', {}, t.freight != null ? `${inr(t.freight, 0)} (${t.freight_basis})` : t.freight_basis),
      el('dt', {}, 'Payment'), el('dd', {}, t.payment),
      el('dt', {}, 'Valid for'), el('dd', {}, `${t.validity_days} days`)));
  }
  recompute();
  return wrap;
}

function allInBreakdown(q) {
  // 16 Dec (BRAND_MATRIX E4): each one-time item on its own line (its full amount once, and its share a box), never folded into the box line
  const ots = (q.one_time || []).filter(o => !o.included && Number(o.inr || 0) > 0);
  const lines = [...(q.lines || []).map(l => ({ label: l.label, per_box: Number(l.per_box || 0) })),
    ...(q.qty ? ots.map(o => ({ label: `${o.label} · ${inr(Number(o.inr), 0)} once`, per_box: Number(o.inr) / q.qty, once: true })) : [])];
  const total = Math.round(lines.reduce((a, l) => a + l.per_box, 0) * 100) / 100;
  const wrap = el('div', { class: 'qb' });
  wrap.append(el('table', { class: 'lines' },
    el('caption', {}, `Per box at ${num(q.qty)} boxes`),
    el('tbody', {}, lines.map(l => el('tr', { class: l.once ? 'once' : '' }, el('td', {}, l.label), el('td', {}, el('span', { class: 'num' }, inr(l.per_box, 2)))))),
    el('tfoot', {}, el('tr', {}, el('td', {}, 'Price per box, all-in'), el('td', {}, el('b', { class: 'num' }, inr(total, 2)))))));
  wrap.append(el('p', { class: 'landed' }, el('span', { class: 'muted num' }, `${inr(total * q.qty, 0)} for ${num(q.qty)} boxes, all-in`)));
  if (q.breaks && q.breaks.length > 1) {
    wrap.append(el('table', { class: 'breaks' },
      el('thead', {}, el('tr', {}, el('th', {}, 'Quantity'), el('th', {}, 'Per box, all-in'))),
      el('tbody', {}, q.breaks.map(b => el('tr', { class: b.qty === q.qty ? 'sel' : '' },
        el('td', {}, num(b.qty)), el('td', { class: 'num' }, inr(b.per_box + b.one_time_total / b.qty, 2)))))));
  }
  if (q.terms) {
    const t = q.terms;
    wrap.append(el('dl', { class: 'terms' },
      el('dt', {}, 'Lead time'), el('dd', {}, `${q.lead_days ?? t.lead_days} working days from artwork approval`),
      el('dt', {}, 'GST'), el('dd', {}, `${t.gst_pct}% extra`),
      el('dt', {}, 'Freight'), el('dd', {}, t.freight != null ? `${inr(t.freight, 0)} (${t.freight_basis})` : t.freight_basis),
      el('dt', {}, 'Payment'), el('dd', {}, t.payment),
      el('dt', {}, 'Valid for'), el('dd', {}, `${t.validity_days} days`)));
  }
  return wrap;
}

export function routingTable(routing) {
  return el('table', { class: 'routing' },
    el('thead', {}, el('tr', {}, ['Operation', 'Units', 'Set-up', 'Run', 'Hours'].map(h => el('th', {}, h)))),
    el('tbody', {}, routing.map(r => el('tr', {},
      el('td', {}, r.op, r.note ? el('span', { class: 'muted' }, ' · ' + r.note) : null),
      el('td', { class: 'num' }, num(r.units)), el('td', { class: 'num' }, inr(r.setup_inr, 0)),
      el('td', { class: 'num' }, inr(r.run_inr, 0)), el('td', { class: 'num' }, r.hours)))));
}

// L4 "Look & order" and the Review step of the visual brand flow.
// Every option shows its all-in price change from the factory's own rate card (GET /api/briefs/<id>/look);
// what the factory can't make is not shown. Hover previews (ctx.preview), click saves (ctx.set).
import { createBoxViewer, PRINT_DEFAULT } from '../shared/box3d.js';
import { drawBox } from '../shared/boxart.js';
import { quoteBreakdown, statusPill } from '../shared/quote-view.js';
import { describeTile } from './ask.js';
import { track, tellParent } from './track.js';

const TINT = { kraft: '#C9A06C', white: '#F2F0EA' };
const safe = fn => { try { return fn(); } catch { return null; } };

// ---------------------------------------------------------------- small helpers

function deltaTag(ctx, o, { included = 'Included' } = {}) {
  const { el } = ctx;
  if (o.price == null) return el('span', { class: 'lk-d muted' }, '–');
  if (o.current && !o.on) return el('span', { class: 'lk-d cur' }, included);
  const d = o.delta;
  if (d == null) return el('span', { class: 'lk-d' }, ctx.inr(o.price, 2));
  if (Math.abs(d) < 0.005) return o.on ? el('span', { class: 'lk-d zero' }, 'On') : null;
  if (o.on) return el('span', { class: 'lk-d on' }, `${ctx.inr(d, 2)} a box`);
  return el('span', { class: 'lk-d ' + (d > 0 ? 'up' : 'down') }, `${d > 0 ? '+' : '−'}${ctx.inr(Math.abs(d), 2)}`);
}

function bindOption(ctx, node, o, label) {
  node.addEventListener('mouseenter', () => !o.current && safe(() => ctx.preview(o.set)));
  node.addEventListener('focus', () => !o.current && safe(() => ctx.preview(o.set)));
  node.addEventListener('mouseleave', () => safe(() => ctx.endPreview()));
  node.addEventListener('blur', () => safe(() => ctx.endPreview()));
  node.addEventListener('click', () => {
    if (o.current && !('on' in o)) return;
    safe(() => ctx.endPreview());
    node.classList.add('saving');
    ctx.set(o.set, `${label}: ${o.label}${o.on ? ' off' : ''}`);
  });
  return node;
}

function boardHex(look, brief) {
  const eff = brief.effective || {};
  if (look === 'full') return brief.box_colour?.startsWith?.('#') ? brief.box_colour : (brief.brand_colour || PRINT_DEFAULT);
  if (brief.box_colour && TINT[brief.box_colour]) return TINT[brief.box_colour];
  return TINT[eff.board_colour] || TINT.kraft;
}

// The uploaded logo in one ink (the brand colour), as one-colour flexo would print it
const tintCache = new Map();
export function tintLogo(url, hex) {
  const key = url + '|' + hex;
  if (tintCache.has(key)) return tintCache.get(key);
  const p = new Promise(resolve => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      try {
        const k = Math.min(1, 320 / Math.max(img.width, img.height));
        const c = document.createElement('canvas');
        c.width = Math.max(1, Math.round(img.width * k)); c.height = Math.max(1, Math.round(img.height * k));
        const g = c.getContext('2d');
        g.drawImage(img, 0, 0, c.width, c.height);
        const d = g.getImageData(0, 0, c.width, c.height), px = d.data;
        const m = /^#?([0-9a-f]{6})$/i.exec(hex || '') || [0, '172036'];
        const n = parseInt(m[1], 16), R = n >> 16 & 255, G = n >> 8 & 255, B = n & 255;
        for (let i = 0; i < px.length; i += 4) {
          const lum = (0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2]) / 255;
          const a = px[i + 3] / 255 * Math.min(1, Math.max(0, (1 - lum) * 1.35));
          px[i] = R; px[i + 1] = G; px[i + 2] = B; px[i + 3] = Math.round(a * 255);
        }
        g.putImageData(d, 0, 0);
        resolve(c.toDataURL('image/png'));
      } catch { resolve(url); }
    };
    img.onerror = () => resolve(url);
    img.src = url;
  });
  tintCache.set(key, p);
  return p;
}

function inkFor(brief) {
  const hex = brief.brand_colour;
  if (!hex) return '#172036';
  const n = parseInt(hex.slice(1), 16), l = (0.299 * (n >> 16 & 255) + 0.587 * (n >> 8 & 255) + 0.114 * (n & 255)) / 255;
  return l > 0.82 ? '#172036' : hex;          // a near-white brand colour would vanish on kraft
}

function section(ctx, key, title, sub, ...kids) {
  const { el } = ctx;
  return el('section', { class: 'lk-group', 'data-key': key },
    el('header', { class: 'lk-gh' }, el('h3', {}, title), sub ? el('span', { class: 'lk-sub' }, sub) : null), ...kids);
}

// ---------------------------------------------------------------- print look tiles (box3d of the brand's own box)

function lookTile(ctx, o, data, logoTinted) {
  const { el } = ctx;
  const b = ctx.brief, eff = b.effective || {}, g = b.geometry;
  const holder = el('div', { class: 'lk-3d' });
  const tile = el('button', { type: 'button', class: 'lk-tile lk-look' + (o.current ? ' on' : '') + (o.unavailable ? ' lk-na' : ''),
    'aria-pressed': o.current ? 'true' : 'false', 'aria-disabled': o.unavailable ? 'true' : null },
    holder, el('span', { class: 'lk-tl' }, el('b', {}, o.label.replace('Logo or text, 1–2 colours', 'Logo, 1–2 colours').replace('Full-colour design', 'Full colour')),
      o.recommended ? ctx.recTag(o.reason) : null, o.hint ? el('small', {}, o.hint) : null), o.unavailable ? el('span', { class: 'lk-natag' }, 'Not at this size') : deltaTag(ctx, o));
  if (o.unavailable) {                 // the factory prints this, but not this box: visible, explained, not clickable
    const d0 = ctx.design;
    if (d0 && g) holder.append(drawBox({ ...d0.art_recipe, closed: true }, g.outer_mm, { colour: boardHex('full', b), logoText: 'YOUR LOGO', sw: 0.6 }));
    tile.addEventListener('click', () => ctx.toast(o.hint || 'Not available for this box'));
    return tile;
  }
  const d = ctx.design;
  if (d && g) {                       // the brand's own design, closed, so the print shows on its lid
    const logo = o.value === 'logo' ? logoTinted : o.value === 'full' ? data.logo : null;
    const colour = o.value === 'full' ? boardHex('full', b) : (eff.board_colour === 'white' ? 'white' : 'kraft');
    holder.append(drawBox({ ...d.art_recipe, closed: true }, g.outer_mm, { colour, logo: logo || null,
      finish: o.value === 'none' ? 'none' : (eff.finish || 'none'),
      logoText: o.value !== 'none' && !logo ? 'YOUR LOGO' : null, sw: 0.6, title: o.label }));
    return bindOption(ctx, tile, o, 'Print look');
  }
  requestAnimationFrame(() => {
    const v = createBoxViewer(holder, { interactive: false, autoRotate: false });
    const logo = o.value === 'logo' ? logoTinted : o.value === 'full' ? data.logo : null;
    v.set({ style: eff.style || data.style || 'mailer', dims: g ? g.outer_mm : [300, 220, 90], colour: boardHex(o.value, b),
      logo: logo || null, look: o.value, finish: o.value === 'none' ? 'none' : (eff.finish || 'none'), features: eff.features || [] });
    v.view(-0.62, 0.5);
  });
  return bindOption(ctx, tile, o, 'Print look');
}

// ---------------------------------------------------------------- print sides (open-box icons)

// the brand's own design, open, inside tinted when printed inside (falls back to the generic icon)
function sideArt(ctx, both, outHex, inkHex) {
  const d = ctx.design, g = ctx.brief.geometry;
  if (!d || !g) return sidesIcon(ctx, both, outHex, inkHex);
  const eff = ctx.brief.effective || {};
  const colour = eff.print_look === 'full' ? outHex : (eff.board_colour === 'white' ? 'white' : 'kraft');
  return ctx.el('div', { class: 'lk-3d' }, drawBox({ ...d.art_recipe, closed: false }, g.outer_mm,
    { colour, inside: both ? inkHex : null, sw: 0.6, title: both ? 'Printed outside and inside' : 'Printed outside' }));
}

function sidesIcon(ctx, both, outHex, inkHex) {
  const { svg } = ctx;
  const inner = both ? inkHex : '#B08454';
  return svg('svg', { viewBox: '0 0 120 84', class: 'lk-sideicon', 'aria-hidden': 'true' },
    // back inner walls
    svg('polygon', { points: '22,34 60,18 98,34 60,50', fill: both ? inner : '#9C7445', opacity: both ? 0.85 : 1 }),
    svg('polygon', { points: '22,34 60,50 60,58 22,42', fill: inner, opacity: both ? 0.65 : 0.9 }),
    svg('polygon', { points: '98,34 60,50 60,58 98,42', fill: inner, opacity: both ? 0.5 : 0.8 }),
    // outer front faces
    svg('polygon', { points: '22,40 60,56 60,80 22,64', fill: outHex }),
    svg('polygon', { points: '98,40 60,56 60,80 98,64', fill: outHex, style: 'filter:brightness(.86)' }),
    // open flaps
    svg('polygon', { points: '22,34 60,18 52,8 14,24', fill: outHex, style: 'filter:brightness(1.08)' }),
    svg('polygon', { points: '98,34 60,18 68,8 106,24', fill: both ? inner : outHex, style: both ? '' : 'filter:brightness(.95)' }),
    svg('polyline', { points: '22,40 60,56 98,40', fill: 'none', stroke: 'rgba(23,32,54,.25)', 'stroke-width': 1 }),
    svg('line', { x1: 60, y1: 56, x2: 60, y2: 80, stroke: 'rgba(23,32,54,.2)', 'stroke-width': 1 }),
    svg('rect', { x: 32, y: 60, width: 14, height: 5, rx: 1, fill: inkHex, transform: 'skewY(22.8) translate(0,-14)', opacity: 0.9 }));
}

// ---------------------------------------------------------------- inserts (top-down)

function insertIcon(ctx, kind, n) {
  const { svg } = ctx;
  const W = 120, H = 80, kids = [svg('rect', { x: 6, y: 6, width: W - 12, height: H - 12, rx: 5, fill: '#E9D3B3', stroke: '#B98550', 'stroke-width': 2 })];
  const count = Math.max(2, Math.min(12, n || 4));
  const cols = count <= 3 ? count : Math.ceil(Math.sqrt(count * 1.5)), rows = Math.ceil(count / cols);
  const cw = (W - 12) / cols, ch = (H - 12) / rows;
  if (kind === 'none') {
    kids.push(svg('rect', { x: 34, y: 22, width: 30, height: 36, rx: 4, fill: '#FFFFFF', stroke: '#A9AFBC', 'stroke-width': 1.5, transform: 'rotate(-12 49 40)' }));
    kids.push(svg('rect', { x: 64, y: 28, width: 26, height: 30, rx: 4, fill: '#FFFFFF', stroke: '#A9AFBC', 'stroke-width': 1.5, transform: 'rotate(9 77 43)' }));
  } else if (kind === 'partition') {
    for (let c = 1; c < cols; c++) kids.push(svg('line', { x1: 6 + c * cw, y1: 6, x2: 6 + c * cw, y2: H - 6, stroke: '#8A5D30', 'stroke-width': 2.4 }));
    for (let r = 1; r < rows; r++) kids.push(svg('line', { x1: 6, y1: 6 + r * ch, x2: W - 6, y2: 6 + r * ch, stroke: '#8A5D30', 'stroke-width': 2.4 }));
  } else {
    kids.push(svg('rect', { x: 10, y: 10, width: W - 20, height: H - 20, rx: 3, fill: '#F3E8DA' }));
    for (let i = 0; i < count; i++) {
      const c = i % cols, r = Math.floor(i / cols);
      kids.push(svg('ellipse', { cx: 6 + cw * (c + 0.5), cy: 6 + ch * (r + 0.5), rx: Math.min(cw, ch) * 0.32, ry: Math.min(cw, ch) * 0.32,
        fill: '#C9A06C', stroke: '#8A5D30', 'stroke-width': 1.4 }));
    }
  }
  return svg('svg', { viewBox: `0 0 ${W} ${H}`, class: 'lk-insicon', 'aria-hidden': 'true' }, ...kids);
}

// ---------------------------------------------------------------- quantity: snapping slider + price curve

function fmtQty(q) { return q >= 1000 ? (q % 1000 ? (q / 1000).toFixed(1) : q / 1000) + 'k' : String(q); }

function quantityBlock(ctx, q) {
  const { el, svg } = ctx;
  const curve = q.curve || [];
  if (!curve.length) return el('p', { class: 'muted small' }, 'Add a size to see the price at each quantity.');
  let idx = Math.max(0, curve.findIndex(c => c.qty === q.current));
  const narrow = matchMedia('(max-width: 600px)').matches;       // a smaller canvas keeps the labels readable on phones
  const W = narrow ? 360 : 600, H = narrow ? 170 : 190, pl = narrow ? 40 : 46, pr = 14, pt = 18, pb = 30;
  const xs = curve.map(c => Math.log(c.qty)), ys = curve.map(c => Math.log(c.landed_per_box));
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const X = v => pl + (W - pl - pr) * (x1 === x0 ? 0.5 : (Math.log(v) - x0) / (x1 - x0));
  const Y = v => pt + (H - pt - pb) * (y1 === y0 ? 0.5 : 1 - (Math.log(v) - y0) / (y1 - y0));
  const pts = curve.map(c => [X(c.qty), Y(c.landed_per_box)]);
  const line = 'M' + pts.map(p => p.map(n => n.toFixed(1)).join(',')).join(' L');
  const area = line + ` L${pts[pts.length - 1][0].toFixed(1)},${H - pb} L${pts[0][0].toFixed(1)},${H - pb} Z`;
  const kids = [svg('defs', {}, svg('linearGradient', { id: 'lkArea', x1: 0, y1: 0, x2: 0, y2: 1 },
    svg('stop', { offset: '0%', 'stop-color': '#B98550', 'stop-opacity': 0.28 }), svg('stop', { offset: '100%', 'stop-color': '#B98550', 'stop-opacity': 0.02 })),
    svg('pattern', { id: 'lkHatch', width: 6, height: 6, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)' },
      svg('line', { x1: 0, y1: 0, x2: 0, y2: 6, stroke: '#A8432B', 'stroke-width': 1.2, 'stroke-opacity': 0.22 })))];
  // y grid: three price lines
  const prices = [curve[curve.length - 1].landed_per_box, Math.exp((y0 + y1) / 2), curve[0].landed_per_box];
  for (const p of prices) {
    kids.push(svg('line', { x1: pl, y1: Y(p), x2: W - pr, y2: Y(p), class: 'lk-grid' }));
    kids.push(svg('text', { x: pl - 6, y: Y(p) + 4, class: 'lk-ylab', 'text-anchor': 'end' }, ctx.inr(p, p < 100 ? 0 : 0)));
  }
  if (q.moq && q.moq > curve[0].qty) {
    const mx = X(q.moq);
    kids.push(svg('rect', { x: pl, y: pt - 6, width: Math.max(0, mx - pl), height: H - pb - pt + 6, fill: 'url(#lkHatch)' }));
    kids.push(svg('line', { x1: mx, y1: pt - 8, x2: mx, y2: H - pb, class: 'lk-moq' }));
    kids.push(svg('text', { x: mx + 6, y: pt + 2, class: 'lk-moqlab' }, `Min order ${q.moq.toLocaleString('en-IN')}`));
    if (mx - pl > 70) kids.push(svg('text', { x: pl + 6, y: H - pb - 8, class: 'lk-revlab' }, 'they review it'));
  }
  kids.push(svg('path', { d: area, fill: 'url(#lkArea)' }), svg('path', { d: line, class: 'lk-line' }));
  const dots = pts.map((p, i) => svg('circle', { cx: p[0], cy: p[1], r: 3.2, class: 'lk-dot' + (curve[i].below_moq ? ' below' : '') }));
  kids.push(...dots);
  const step = curve.length > (narrow ? 4 : 6) ? 2 : 1;
  curve.forEach((c, i) => {
    if (i % step && i !== curve.length - 1 && c.qty !== q.moq) return;
    kids.push(svg('text', { x: X(c.qty), y: H - 10, class: 'lk-xlab', 'text-anchor': 'middle' }, fmtQty(c.qty)));
  });
  const guide = svg('line', { class: 'lk-guide', y1: pt - 4, y2: H - pb });
  const cur = svg('circle', { r: 6.5, class: 'lk-cur' });
  const curLab = svg('text', { class: 'lk-curlab', 'text-anchor': 'middle' });
  kids.push(guide, cur, curLab);
  const chart = svg('svg', { viewBox: `0 0 ${W} ${H}`, class: 'lk-chart', role: 'img', 'aria-label': 'Price per box at each quantity' }, ...kids);

  const range = el('input', { type: 'range', min: 0, max: curve.length - 1, step: 1, value: idx, class: 'lk-range', 'aria-label': 'Quantity' });
  const bubble = el('div', { class: 'lk-bubble' });
  const sOrder = el('b', { class: 'num' }), sOne = el('b', { class: 'num' }), sDays = el('b', { class: 'num' }), sNote = el('div', { class: 'lk-qnote' });
  const exact = el('input', { type: 'number', min: q.min || 10, max: q.max || 1000000, step: 50, value: q.current, class: 'lk-exact', 'aria-label': 'Exact quantity', inputmode: 'numeric' });
  let timer = 0;

  function paint() {
    const c = curve[idx];
    const [px, py] = pts[idx];
    guide.setAttribute('x1', px); guide.setAttribute('x2', px);
    cur.setAttribute('cx', px); cur.setAttribute('cy', py);
    curLab.setAttribute('x', Math.min(W - pr - 30, Math.max(pl + 30, px))); curLab.setAttribute('y', Math.max(12, py - 12));
    curLab.textContent = ctx.inr(c.landed_per_box, 2);
    dots.forEach((d, i) => d.classList.toggle('sel', i === idx));
    const pct = curve.length > 1 ? idx / (curve.length - 1) : 0.5;
    bubble.style.left = `calc(${pct * 100}% + ${(0.5 - pct) * 22}px)`;
    bubble.replaceChildren(el('b', {}, c.qty.toLocaleString('en-IN')), ' boxes');
    sOrder.textContent = ctx.inr(c.landed_per_box * c.qty, 0);
    sOne.textContent = ctx.inr(c.one_time_total, 0);
    sDays.textContent = `${c.days} days`;
    exact.value = c.qty;
    const now = curve.find(x => x.qty === q.current);
    sNote.replaceChildren();
    if (c.below_moq) sNote.append(el('span', { class: 'warn' }, `Below ${q.factory}'s minimum of ${q.moq.toLocaleString('en-IN')}: they review it.`));
    else if (now && c.qty !== now.qty) {
      const d = c.landed_per_box - now.landed_per_box;
      sNote.append(el('span', { class: d < 0 ? 'down' : 'up' }, `${d < 0 ? '' : '+'}${ctx.inr(d, 2)} a box vs ${now.qty.toLocaleString('en-IN')}`));
    }
  }
  range.addEventListener('input', () => {
    idx = +range.value; paint();
    clearTimeout(timer);
    timer = setTimeout(() => safe(() => ctx.preview({ quantity: curve[idx].qty })), 160);
  });
  range.addEventListener('change', () => {
    clearTimeout(timer);
    if (curve[idx].qty !== q.current) ctx.set({ quantity: curve[idx].qty }, `Quantity: ${curve[idx].qty.toLocaleString('en-IN')}`);
    else safe(() => ctx.endPreview());
  });
  const commitExact = () => {
    const n = Math.round(+exact.value);
    if (!n || n === q.current) return;
    if (n < (q.min || 10) || n > (q.max || 1e6)) { ctx.toast(`Enter a quantity between ${q.min || 10} and ${(q.max || 1e6).toLocaleString('en-IN')}`); return; }
    ctx.set({ quantity: n }, `Quantity: ${n.toLocaleString('en-IN')}`);
  };
  exact.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); commitExact(); } });
  exact.addEventListener('change', commitExact);
  // tap a point on the curve to jump there
  chart.addEventListener('click', e => {
    const r = chart.getBoundingClientRect(), x = (e.clientX - r.left) / r.width * W;
    let best = 0;
    pts.forEach((p, i) => { if (Math.abs(p[0] - x) < Math.abs(pts[best][0] - x)) best = i; });
    range.value = best; range.dispatchEvent(new Event('input')); range.dispatchEvent(new Event('change'));
  });
  paint();
  return el('div', { class: 'lk-qty' },
    el('div', { class: 'lk-chartwrap' }, chart),
    el('div', { class: 'lk-rangewrap' }, bubble, range,
      el('div', { class: 'lk-ticks' }, curve.map(c => el('span', {}, fmtQty(c.qty))))),
    el('div', { class: 'lk-stats' },
      el('div', {}, el('span', {}, 'Order, all-in'), sOrder),
      el('div', {}, el('span', {}, 'One-time die & plates'), sOne),
      el('div', {}, el('span', {}, 'Ready in about'), sDays)),
    sNote,
    el('label', { class: 'lk-exactrow' }, el('span', {}, 'Exact number'), exact, el('span', { class: 'muted small' }, 'boxes')));
}

// ---------------------------------------------------------------- L4

export function renderLook(host, ctx) {
  const { el } = ctx;
  const id = ctx.brief && ctx.brief.id;
  host.classList.add('lk');
  host.replaceChildren(el('div', { class: 'lk-skel' }, el('i'), el('i'), el('i')));
  if (!id) return;
  return ctx.api(`/api/briefs/${id}/look`).then(async data => {
    const b = ctx.brief;
    const logoTinted = data.logo ? await tintLogo(data.logo, inkFor(b)) : null;
    const root = el('div', { class: 'lk-root' });
    const by = Object.fromEntries(data.groups.map(g => [g.key, g]));

    const pl = by.print_look;
    if (pl) {
      root.append(section(ctx, 'print_look', 'Print look', null,
        el('div', { class: 'lk-row lk-row3' }, pl.options.map(o => lookTile(ctx, o, data, logoTinted))),
        pl.note ? el('p', { class: 'muted small lk-note' }, pl.note) : null,
        by.print_colours ? el('div', { class: 'lk-inline' }, el('span', { class: 'lk-inlab' }, 'Colours'),
          el('div', { class: 'seg lk-seg' }, by.print_colours.options.map(o => bindOption(ctx,
            el('button', { type: 'button', class: o.current ? 'on' : '' }, o.label, ' ', deltaTag(ctx, o, { included: '' })), o, 'Colours')))) : null));
    }
    if (by.print_sides) {
      const outHex = boardHex(data.look, b), ink = data.look === 'full' ? (b.brand_colour || PRINT_DEFAULT) : inkFor(b);
      root.append(section(ctx, 'print_sides', 'Print sides', null,
        el('div', { class: 'lk-row lk-row2' }, by.print_sides.options.map(o => bindOption(ctx,
          el('button', { type: 'button', class: 'lk-tile lk-side' + (o.current ? ' on' : '') },
            sideArt(ctx, o.value === 'both', outHex, ink), el('span', { class: 'lk-tl' }, el('b', {}, o.label), o.hint ? el('small', {}, o.hint) : null), deltaTag(ctx, o, { included: '' })), o, 'Print sides')))));
    }
    if (by.finish) {
      const base = boardHex(data.look, b);
      root.append(section(ctx, 'finish', 'Finish', null,
        el('div', { class: 'lk-row lk-swrow' }, by.finish.options.map(o => bindOption(ctx,
          el('button', { type: 'button', class: 'lk-sw' + (o.current ? ' on' : '') },
            el('span', { class: `lk-swatch fin-${o.swatch}`, style: { '--sw': base } },
              data.logo && data.look !== 'none' ? el('img', { src: data.look === 'logo' ? logoTinted : data.logo, alt: '' }) : el('i')),
            el('b', {}, o.label.replace(' lamination', '')), el('small', {}, o.hint || ''), deltaTag(ctx, o, { included: '' })), o, 'Finish')))));
    }
    host.replaceChildren(root);
    if (ctx.focus) {
      const g = root.querySelector(`[data-key="${ctx.focus}"]`);
      if (g) { g.scrollIntoView({ block: 'center', behavior: 'smooth' }); g.classList.add('lk-pulse'); setTimeout(() => g.classList.remove('lk-pulse'), 1800); }
    }
    return data;
  }).catch(err => {
    host.replaceChildren(el('div', { class: 'error-box' }, err.message));
  });
}

// ---------------------------------------------------------------- Review
// Decided after a research + debate round (2026-12-05): three lines, BOX / BOARD / LOOK & ORDER, the values flowing
// with joining words (backend/level_look.py `lines`, `phrase`); every value is a button to the step that changes it;
// our picks carry "★ <reason>", our guesses "typical". No price card: the left column ends with one totals line,
// one GST / freight / Breakdown line and one Send. The sidebar keeps only the price; on a phone the sticky bar
// becomes "₹x a box [Send →]" (ctx.sendReady).

const OPT_WORD = { artwork: 'artwork', sample: 'sample', needed_in_days: 'date', pincode: 'pincode' };
const lower1 = t => (t ? t.charAt(0).toLowerCase() + t.slice(1) : t);
let optOpen = false, bdOpen = false;            // stay open across the re-render after a change
// the Send form: typed values survive re-renders (memory only: the phone is never stored in the browser)
const draft = { name: '', phone: '' };
let contactEdit = false, contactShownFor = null;
const PHONE_DIGITS = s => String(s || '').replace(/[\s()+.-]/g, '');
// the server's rule (backend/server.py clean_contact): a 10-digit Indian mobile, with or without +91 or 0
export const phoneOk = s => /^(?:91|0)?[6-9]\d{9}$/.test(PHONE_DIGITS(s));

export function renderReview(host, ctx) {
  const { el } = ctx;
  const id = ctx.brief && ctx.brief.id;
  host.classList.add('rv');
  host.replaceChildren(el('div', { class: 'lk-skel' }, el('i'), el('i'), el('i')));
  if (!id) return;
  return ctx.api(`/api/briefs/${id}/review`).then(data => {
    const name = data.maker?.name || 'the factory';
    const root = el('div', { class: 'rv-root' });
    const sep = () => el('span', { class: 'rv-sep', 'aria-hidden': 'true' }, '·');
    const tagOf = r => r.tag === 'typical' ? el('span', { class: 'rv-typ' }, 'typical')
      : r.tag === 'photo' ? el('span', { class: 'rv-typ photo' }, 'from your photo')
        : r.tag ? el('span', { class: 'rv-rec' }, '★' + (r.reason ? ' ' + lower1(r.reason) : '')) : null;
    const keep = t => t.replace(/ × /g, '\u00a0×\u00a0').replace(/(\d) (cm|mm|ml|g|kg)\b/g, '$1\u00a0$2');   // "11.5 × 11.5 × 12.5 cm" never splits
    // a span with role=button (not <button>) so a long value can wrap like text: on a phone each wrapped line is a 40 px tap box
    const valBtn = (text, tag, label, onclick, key) => el('span', { role: 'button', tabindex: 0, class: 'rv-val' + (text.length <= 12 ? ' nw' : ''), 'data-key': key, 'aria-label': label, onclick,
      onkeydown: e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onclick(); } } },
      el('span', { class: 'rv-t' }, keep(text)), tag ? ['\u00a0', tag] : null, el('span', { class: 'rv-go', 'aria-hidden': 'true' }, '\u00a0›'));   // the tag and › never start a line
    // the "·" trails each item (CSS); the space between items is where a phone line breaks
    const join = nodes => nodes.flatMap((n, i) => [i ? ' ' : null, el('span', { class: 'rv-item' }, n)]).filter(Boolean);

    // optional details: one link opening the grid; a value once set joins the LOOK & ORDER line
    const opt = data.optional || [];
    const grid = el('div', { class: 'rv-optgrid', hidden: !optOpen });
    for (const o of opt) {
      let ctl;
      if (o.options) {
        ctl = el('select', { onchange: e => e.target.value && ctx.set({ [o.key]: e.target.value }, o.label) },
          el('option', { value: '' }, 'Not decided'), o.options.map(x => el('option', { value: x.value, selected: x.value === o.value }, x.label)));
      } else {
        ctl = el('input', { type: o.key === 'pincode' ? 'text' : 'number', inputmode: 'numeric', value: o.value ?? '',
          placeholder: o.key === 'pincode' ? '560001' : 'days', maxlength: o.key === 'pincode' ? 6 : null,
          onchange: e => e.target.value && ctx.set({ [o.key]: o.key === 'pincode' ? e.target.value : +e.target.value }, o.label) });
      }
      grid.append(el('div', { class: 'field', 'data-key': o.key }, el('label', {}, o.label), ctl));
    }
    const unset = opt.filter(o => !o.phrase).map(o => OPT_WORD[o.key] || o.label.toLowerCase());
    const optLink = unset.length ? el('button', { type: 'button', class: 'rv-link rv-optlink', 'aria-expanded': String(optOpen) },
      '+ ' + unset[0].charAt(0).toUpperCase() + unset[0].slice(1) + (unset.length > 1 ? ', ' + unset.slice(1).join(', ') : '')) : null;
    const openOpt = (key, toggle) => {
      optOpen = toggle ? !optOpen : true;
      grid.hidden = !optOpen;
      optLink?.setAttribute('aria-expanded', String(optOpen));
      if (optOpen) {
        grid.scrollIntoView({ block: 'nearest' });
        grid.querySelector(`[data-key="${key || opt.find(o => !o.phrase)?.key}"] select, [data-key="${key || opt.find(o => !o.phrase)?.key}"] input`)?.focus({ preventScroll: true });
      }
    };
    optLink?.addEventListener('click', () => openOpt(null, true));

    for (const ln of data.lines || []) {
      const vals = ln.rows.map(r => valBtn(r.phrase || r.text, tagOf(r), `Change ${r.label.toLowerCase()}: ${r.text}`,
        () => ctx.go(r.level, r.focus, { from: 'review' }), r.key));
      if (ln.key === 'look') {
        for (const o of opt.filter(x => x.phrase)) vals.push(valBtn(o.phrase, null, `Change ${o.label.toLowerCase()}: ${o.text}`, () => openOpt(o.key), o.key));
      }
      root.append(el('div', { class: 'rv-line', 'data-line': ln.key },
        el('span', { class: 'rv-lab' }, ln.label), el('div', { class: 'rv-vals' }, join(vals))));
    }

    // unmet asks: one line
    const notes = (data.unmet || []).map(u => (u.verbatim && u.verbatim.length < 90 ? `“${u.verbatim}”` : u.text));
    if (notes.length) {
      root.append(el('p', { class: 'rv-notes' }, el('b', {}, `${notes.length} note${notes.length > 1 ? 's' : ''} for the factory: `),
        notes.join(' · '), el('span', { class: 'muted' }, ' · may change the price')));
    }

    // totals, GST / freight / Breakdown, Send
    const e = data.estimate || {};
    const qd = (e.quotes || [])[0];
    const foot = el('div', { class: 'rv-foot' });
    const bd = qd ? el('div', { class: 'rv-bd', hidden: !bdOpen }, quoteBreakdown(qd)) : null;
    const bdBtn = qd ? el('button', { type: 'button', class: 'rv-link', 'aria-expanded': String(bdOpen) }, 'Breakdown ›') : null;
    const openBd = toggle => {
      if (!bd) return;
      bdOpen = toggle ? !bdOpen : true;
      bd.hidden = !bdOpen; bdBtn.setAttribute('aria-expanded', String(bdOpen));
      if (bdOpen) track('view', { breakdown_open: true });
      if (bdOpen) bd.scrollIntoView({ block: 'nearest', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    };
    bdBtn?.addEventListener('click', () => openBd(true));
    if (!e.ready) {
      foot.append(el('p', { class: 'rv-totals' }, 'Still needed: ', el('b', {}, (e.missing || data.missing || []).join(', '))));
    } else if (!e.can_make) {
      foot.append(el('p', { class: 'rv-totals' }, `${name} can’t make this exact box: `, (e.reasons || []).join(', ').toLowerCase()));
    } else {
      foot.append(el('p', { class: 'rv-totals' }, el('b', { class: 'num' }, `${ctx.inr(e.landed_min, 2)} a box`), sep(),
        el('span', { class: 'num' }, `${ctx.inr(e.landed_min * e.qty, 0)} total`), sep(),
        el('span', { class: 'num' }, `${ctx.inr(e.one_time_min, 0)} die & plates`), sep(),
        el('span', { class: 'num' }, `${e.lead_min} days`)));
    }
    foot.append(el('div', { class: 'rv-meta' },
      e.ready && e.can_make ? el('span', {}, 'GST 5% extra', sep(), 'freight by pincode', bdBtn ? [sep(), bdBtn] : null) : null, optLink));
    if (bd) foot.append(bd);
    foot.append(grid);

    const sent = (data.quotes || []).filter(x => x.status !== 'superseded');
    const status = el('div', { class: 'rv-status' });
    const drawStatus = quotes => {
      status.replaceChildren();
      for (const x of quotes) {
        status.append(el('div', { class: 'rv-q' }, statusPill(x.status),
          el('span', {}, `${ctx.inr(x.landed_per_box, 2)} a box at ${x.qty.toLocaleString('en-IN')}`),
          x.note ? el('span', { class: 'muted small' }, `Note: ${x.note}`) : null));
      }
    };
    drawStatus(sent);
    const canSend = e.ready && e.can_make;
    const already = sent.length && !data.changed_since_submit;
    const btn = el('button', { type: 'button', class: 'btn lg rv-send', disabled: !canSend || already ? true : null }, already ? `Sent to ${name}` : sent.length ? `Send the update to ${name} →` : `Send to ${name} →`);

    // name and phone: asked on the first Send; later sends reuse them ("Sending as … · Change")
    const saved = data.contact || null;
    const errName = el('p', { class: 'rv-err', id: 'rv-err-name', role: 'alert' });
    const errPhone = el('p', { class: 'rv-err', id: 'rv-err-phone', role: 'alert' });
    const nameIn = el('input', { type: 'text', id: 'rv-name', name: 'name', autocomplete: 'name', maxlength: 80, value: draft.name,
      placeholder: 'Your name', 'aria-describedby': 'rv-err-name', oninput: ev => { draft.name = ev.target.value; errName.textContent = ''; nameIn.removeAttribute('aria-invalid'); } });
    const phoneIn = el('input', { type: 'tel', id: 'rv-phone', name: 'phone', autocomplete: 'tel-national', inputmode: 'tel', maxlength: 20,
      value: draft.phone, placeholder: '98765 43210', 'aria-describedby': 'rv-err-phone',
      oninput: ev => { draft.phone = ev.target.value; errPhone.textContent = ''; phoneIn.removeAttribute('aria-invalid'); } });
    const form = el('div', { class: 'rv-contact', 'data-key': 'contact' },
      el('div', { class: 'rv-cfields' },
        el('div', { class: 'field' }, el('label', { for: 'rv-name' }, 'Your name'), nameIn, errName),
        el('div', { class: 'field' }, el('label', { for: 'rv-phone' }, 'Mobile'), el('div', { class: 'rv-tel' }, el('span', { 'aria-hidden': 'true' }, '+91'), phoneIn), errPhone)),
      el('p', { class: 'muted small rv-notice' }, `${name} uses these only to confirm your quote. Not shared with anyone else.`));
    const asked = () => !saved || contactEdit;
    const savedLine = saved ? el('p', { class: 'rv-as small' }, `Sending as ${saved.name} · mobile ending ${saved.phone_end} `,
      el('button', { type: 'button', class: 'rv-link', onclick: () => { contactEdit = true; draw(); nameIn.focus(); } }, 'Change')) : null;
    const contactBox = el('div', { class: 'rv-cbox' });
    const draw = () => {
      contactBox.replaceChildren(...(asked() ? [form] : [savedLine]));
      if (asked() && contactShownFor !== id) { contactShownFor = id; track('contact_shown', { had_contact: !!saved }); }
    };
    if (canSend && !already) draw();
    const bad = (input, err, msg) => { err.textContent = msg; input.setAttribute('aria-invalid', 'true');
      form.scrollIntoView({ block: 'nearest' }); input.focus({ preventScroll: true }); };
    const check = () => {
      if (!asked()) return true;
      if (!draft.name.trim()) { bad(nameIn, errName, 'Add your name so the factory knows who to call'); return 'name'; }
      if (!phoneOk(draft.phone)) { bad(phoneIn, errPhone, 'Enter a 10-digit mobile number'); return 'phone'; }
      return true;
    };
    // the phone's sticky bar sends with this same button (one Send, one code path)
    const share = () => ctx.sendReady?.({ disabled: btn.disabled, sent: btn.textContent.startsWith('Sent'), busy: btn.textContent === 'Sending…',
      update: !!sent.length && !already, send: () => btn.click(), breakdown: () => openBd(false) });
    btn.addEventListener('click', async () => {
      if (btn.disabled) return;
      const ok = check();
      track('send_click', { asked_contact: asked(), update: !!sent.length, ...(ok === true ? {} : { blocked: ok }) });
      if (ok !== true) return;
      const label = btn.textContent;
      btn.disabled = true; btn.textContent = 'Sending…'; share();
      try {
        const body = asked() ? { contact: { name: draft.name.trim(), phone: PHONE_DIGITS(draft.phone) } } : {};
        const nb = await ctx.api(`/api/briefs/${id}/submit`, { method: 'POST', body });
        drawStatus((nb.quotes || []).filter(x => x.status !== 'superseded'));
        btn.textContent = `Sent to ${name}`; share();
        draft.phone = ''; contactEdit = false;
        tellParent('quote_sent');                   // the snaplogo.in page may count it as a conversion; nothing personal
        ctx.toast(`Sent. ${name} confirms the price.`);
        if (typeof ctx.refresh === 'function') ctx.refresh(nb, undefined, 'send');
      } catch (err) {
        btn.disabled = false; btn.textContent = label; share();
        const field = err.data?.field || (err.data?.missing?.includes?.('contact') ? 'name' : null);
        if (field === 'phone') bad(phoneIn, errPhone, err.message);
        else if (field === 'name') { if (!asked()) { contactEdit = true; draw(); } bad(nameIn, errName, err.message); }
        else ctx.toast(err.message);
      }
    });
    foot.append(contactBox, btn, status);
    root.append(foot);
    host.replaceChildren(root);
    share();
    data.hint = data.recommended ? '★ Recommended · tap any value to change' : 'Tap any value to change';
    return data;
  }).catch(err => host.replaceChildren(el('div', { class: 'error-box' }, err.message)));
}

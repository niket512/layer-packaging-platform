// L4 "Look & order" and the Review step of the visual brand flow.
// Every option shows its all-in price change from the factory's own rate card (GET /api/briefs/<id>/look);
// what the factory can't make is not shown. Hover previews (ctx.preview), click saves (ctx.set).
import { createBoxViewer, PRINT_DEFAULT } from '../shared/box3d.js';
import { drawBox, boxArtViewer } from '../shared/boxart.js';
import { renderDieline, rigidParts } from '../shared/dieline.js';
import { quoteBreakdown, statusPill } from '../shared/quote-view.js';
import { canHover, WA_SVG, sizeText } from '../shared/util.js';
import { track, tellParent } from './track.js';
import { renderTop } from './top5.js';   // 22 Dec: market

const TINT = { kraft: '#C9A06C', golden: '#DDBB78', black: '#2B2B2B', coloured: '#A8433A', white: '#F2F0EA' };   // 20 Dec (K1)
const safe = fn => { try { return fn(); } catch { return null; } };

// ---------------------------------------------------------------- small helpers

function deltaTag(ctx, o, { included = 'Included' } = {}) {
  const { el } = ctx;
  if (o.price == null) return el('span', { class: 'lk-d muted' }, '–');
  if (o.current && !o.on) return el('span', { class: 'lk-d cur' }, included);
  const d = o.delta;
  if (d == null) return el('span', { class: 'lk-d' }, (ctx.market ? 'from ' : '') + ctx.inr(o.price, 2));   // 22 Dec: market: the lowest across manufacturers
  if (Math.abs(d) < 0.005) return o.on ? el('span', { class: 'lk-d zero' }, 'On') : null;
  if (o.on) return el('span', { class: 'lk-d on' }, `${ctx.inr(d, 2)} a box`);
  return el('span', { class: 'lk-d ' + (d > 0 ? 'up' : 'down') }, `${d > 0 ? '+' : '−'}${ctx.inr(Math.abs(d), 2)}`);
}

function bindOption(ctx, node, o, label) {
  if (canHover()) {                                // a phone fires these on a tap: previews only where a mouse hovers
    node.addEventListener('mouseenter', () => !o.current && safe(() => ctx.preview(o.set)));
    node.addEventListener('focus', () => !o.current && safe(() => ctx.preview(o.set)));
    node.addEventListener('mouseleave', () => safe(() => ctx.endPreview()));
    node.addEventListener('blur', () => safe(() => ctx.endPreview()));
  }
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
  const mo = brief.made_of;                         // a card carton shows its board face (duplex, FBB: white)
  if (mo?.route === 'card') return mo.carton_board === 'kraft' ? TINT.kraft : (TINT.white || TINT.kraft);
  if (mo?.route === 'litholam') return TINT.white || TINT.kraft;   // the printed white top sheet
  if (eff.board_colour !== 'white' && TINT[eff.kraft_shade] && eff.kraft_shade !== 'natural') return TINT[eff.kraft_shade];   // golden, black or coloured kraft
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

const RIGID_WRAP = { kraft: 'kraft', texture: '#3B4250', velvet: '#5A2232' };   // a rigid box's wrap (brand.js boxColour)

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
    const mo = ctx.brief?.made_of;                   // the board face, as the hero draws it (brand.js boxColour)
    const colour = o.value === 'full' ? boardHex('full', b) : mo?.route === 'card' ? (({ kraft: 'kraft', gd2: 'duplex' })[mo.carton_board] || 'card')
      : mo?.route === 'rigid' ? (RIGID_WRAP[mo.wrap] || 'white')
        : mo?.route === 'litholam' || eff.board_colour === 'white' ? 'white' : 'kraft';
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
  const mo = ctx.brief?.made_of;
  const colour = eff.print_look === 'full' ? outHex : (mo?.route === 'card' ? (mo.carton_board === 'kraft' ? 'kraft' : 'white')
    : mo?.route === 'rigid' ? (RIGID_WRAP[mo.wrap] || 'white') : eff.board_colour === 'white' ? 'white' : 'kraft');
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
  const sOrder = el('b', { class: 'num' }), sDays = el('b', { class: 'num' }), sNote = el('div', { class: 'lk-qnote' });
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
    sDays.textContent = `${c.days} days`;
    exact.value = c.qty;
    const now = curve.find(x => x.qty === q.current);
    sNote.replaceChildren();
    if (c.below_moq && !ctx.market) sNote.append(el('span', { class: 'warn' }, belowMoqNote(q.factory, q.moq)));
    else if (now && c.qty !== now.qty) {
      const d = c.landed_per_box - now.landed_per_box;
      sNote.append(el('span', { class: d < 0 ? 'down' : 'up' }, `${d < 0 ? '' : '+'}${ctx.inr(d, 2)} a box vs ${now.qty.toLocaleString('en-IN')}`));
    }
  }
  range.addEventListener('input', () => {
    idx = +range.value; paint();
    clearTimeout(timer);
    if (canHover()) timer = setTimeout(() => safe(() => ctx.preview({ quantity: curve[idx].qty })), 160);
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
    // only the brand's own picks show selected (or a choice with one option); our guess carries "★ Recommended"
    const ASK = { print_look: 'Print look', print_colours: 'Colours', print_method: 'Print with', print_sides: 'Print sides', finish: 'Finish' };
    ctx.resetNeed?.('L4');
    const groups = data.groups.map(g => (ASK[g.key] && ctx.mine ? { ...g, options: ctx.mine(g.options, g.key) } : g));
    groups.forEach(g => { if (ASK[g.key]) ctx.need?.('L4', g.key, ASK[g.key], g.options); });
    const by = Object.fromEntries(groups.map(g => [g.key, g]));

    const pl = by.print_look;
    if (pl) {
      root.append(section(ctx, 'print_look', 'Print look', null,
        el('div', { class: 'lk-row lk-row3' }, pl.options.map(o => lookTile(ctx, o, data, logoTinted))),
        pl.note ? el('p', { class: 'muted small lk-note' }, pl.note) : null,
        // "Print with": the methods that suit this box and look at this factory, each with a 2-3 word reason and
        // its ₹ difference; ★ is our pick. One method only: a plain line, not a row (FLOW_V2)
        by.print_method?.control === 'text' ? el('div', { class: 'lk-inline lk-pmeth', 'data-key': 'print_method' }, el('span', { class: 'lk-inlab' }, 'Print with'),
          el('span', { class: 'muted small' }, by.print_method.text)) :
        by.print_method ? el('div', { class: 'lk-inline lk-pmeth', 'data-key': 'print_method' }, el('span', { class: 'lk-inlab' }, 'Print with'),
          el('div', { class: 'seg lk-seg' }, by.print_method.options.map(o => bindOption(ctx,
            el('button', { type: 'button', class: o.current ? 'on' : '', title: o.note || null }, el('b', {}, o.recommended ? '★ ' : '', o.label),
              o.hint ? el('small', {}, ' · ', o.hint) : null, ' ', deltaTag(ctx, o, { included: '' })), o, 'Printing')))) : null,
        // exact brand colour (Pantone): one more ink on flexo / offset; digital matches closely
        by.pantone ? el('div', { class: 'lk-inline lk-pmeth' }, el('span', { class: 'lk-inlab' }, 'Brand colour'),
          el('div', { class: 'lk-row lk-chips' }, by.pantone.options.map(o => bindOption(ctx,
            el('button', { type: 'button', class: 'lk-chip' + (o.on ? ' on' : ''), 'aria-pressed': o.on ? 'true' : 'false' },
              el('b', {}, o.label), o.hint ? el('small', {}, ' · ', o.hint) : null, ' ', deltaTag(ctx, o, { included: '' })), o, 'Brand colour')))) : null));
    }
    // logo colours: its own row under the look, as clear as the other choices (founder, 7 Dec: it was hidden above the tiles)
    if (by.print_colours) {
      root.append(section(ctx, 'print_colours', 'Logo colours', null,
        el('div', { class: 'lk-row lk-chips' }, by.print_colours.options.map(o => bindOption(ctx,
          el('button', { type: 'button', class: 'lk-chip' + (o.current ? ' on' : ''), 'aria-pressed': String(!!o.current) },
            el('span', { class: 'lk-tick' }), el('b', {}, o.label), deltaTag(ctx, o, { included: '' })), o, 'Colours')))));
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
    if (by.lam_sides) {                               // 20 Dec (QUOTE_GAPS C1): a laminated mono carton, outside or both sides
      root.append(section(ctx, 'lam_sides', 'Lamination sides', null,
        el('div', { class: 'lk-row' }, by.lam_sides.options.map(o => bindOption(ctx,
          el('button', { type: 'button', class: 'lk-chip' + (o.current ? ' on' : ''), 'aria-pressed': String(!!o.current) },
            el('span', { class: 'lk-tick' }), el('b', {}, o.label), deltaTag(ctx, o, { included: '' })), o, 'Lamination sides')))));
    }
    if (by.extras) {           // special touches the factory ticks (foil, emboss, raised UV ...): chips with a reason
      root.append(section(ctx, 'extras', 'Special touches', null,
        el('div', { class: 'lk-row lk-chips' }, by.extras.options.map(o => bindOption(ctx,
          el('button', { type: 'button', class: 'lk-chip' + (o.on ? ' on' : ''), 'aria-pressed': String(!!o.on) },
            el('span', { class: 'lk-tick' }), el('b', {}, o.label), o.hint ? el('small', {}, o.hint) : null, deltaTag(ctx, o, { included: '' })), o, 'Special touches')))));
    }
    host.replaceChildren(root);
    // the selected print look in a sideways scroll row (phone): bring it into view, not a 30 px sliver
    requestAnimationFrame(() => {
      const row = root.querySelector('.lk-row3'), on = row?.querySelector('.lk-tile.on');
      if (row && on && row.scrollWidth > row.clientWidth + 2) {
        const r = on.getBoundingClientRect(), rr = row.getBoundingClientRect();
        if (r.left < rr.left || r.right > rr.right) row.scrollLeft += r.left - rr.left - 16;
      }
    });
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
// SPEC 4 (founder, 6 Dec 2026), top to bottom: the box pictures (3D and dieline, side by side on a wide column, stacked
// on a phone) with the design name and the inside size; the price with the note for the brand (always "<factory>
// confirms the price in 6 hrs", plus the shipper, rigid, late-date or sample line when it applies); the quantity chips
// (SPEC 3: none recommended; "From ₹x" and no Send until the brand picks one); a two-column table of the details that
// matter, each value opening its step with "Back to review"; one small line of GST, terms and freight
// with Breakdown ›. A visually hidden list says every choice in words for screen readers.

const lower1 = t => (t ? t.charAt(0).toLowerCase() + t.slice(1) : t);
const fmtN = n => Number(n).toLocaleString('en-IN');
// The one "below the minimum" note, on the quantity picker and on Review (FLOW_V2 change 3)
const belowMoqNote = (factory, moq) => `Below ${factory}’s minimum of ${fmtN(moq)}: they review it.`;
let bdOpen = false, otherOpen = false, leadOpen = false, pinOpen = false;   // stay open across the re-render after a change
// the layout differs by width (desktop leaves the 3D to the right pane): crossing the phone breakpoint draws it again
let mqHost = null, mqCtx = null, mqBound = false;
function watchWidth(host, ctx) {
  mqHost = host; mqCtx = ctx;
  if (mqBound) return;
  mqBound = true;
  matchMedia('(max-width: 767px)').addEventListener('change', () => {
    if (mqHost?.isConnected && mqCtx?.level === 'review') renderReview(mqHost, mqCtx);
  });
}
// a quantity typed and then Send tapped (phone bar or page): the quantity is saved first, then this Send runs once the
// page has the new price (founder, Dec 9: the WhatsApp button never goes away while a quantity is typed)
let sendAfterQty = 0;                              // when it was asked (ms); stale after 8 s
const PHONE_DIGITS = s => String(s || '').replace(/[\s()+.-]/g, '');
// the server's rule (backend/server.py clean_contact): a 10-digit Indian mobile, with or without +91 or 0
// Send opens WhatsApp to the factory (server: brief.maker.whatsapp, submit's whatsapp.url). The window opens on the
// tap itself (a window opened after the reply is blocked, mostly on phones) and goes to WhatsApp once the quote is in.
function waOpen() {
  try { const w = window.open('', '_blank'); if (w) w.opener = null; return w; } catch { return null; }
}
function waGo(w, wa) {
  if (!wa?.url) { try { w?.close(); } catch { /* gone */ } return; }
  if (w && !w.closed) w.location.href = wa.url;
  else window.open(wa.url, '_blank', 'noopener');
  track('whatsapp_open', { to: 'factory' });
}
export const phoneOk = s => /^(?:91|0)?[6-9]\d{9}$/.test(PHONE_DIGITS(s));

// 22 Dec (live check 13 / 22): the price lines of a quantity that is picked, built in one place so the redraw and the
// instant patch (syncReviewQty) say the same. The total is the server's e.order_min: the rounded price a box × quantity
// (22 Dec, user), as WhatsApp says it.
function boxesTotal(ctx, e) {
  const shq = (e.quotes || [])[0]?.shipper;
  const total = ctx.orderTotal ? ctx.orderTotal(e) : Math.round(e.landed_min * e.qty);
  return { total, shq, boxes: total - (shq?.total || 0) };
}
function perBoxText(ctx, e) {      // two decimals, as the price bar; the total is this × quantity (No. 13)
  return ctx.inr(e.landed_min, 2);
}
function pickedPrice(ctx, e, name) {
  const { el } = ctx, { total, shq } = boxesTotal(ctx, e);
  return [el('p', { class: 'rv-big' }, el('b', { class: 'num' }, perBoxText(ctx, e)), el('span', {}, ' a box'),
    shq ? el('span', { class: 'rv-shq num' }, ` + shipper ${ctx.inr(shq.per_box, 2)}`) : null),
  el('p', { class: 'rv-total' }, el('b', { class: 'num' }, ctx.inr(total, 0)), ` for ${fmtN(e.qty)} boxes, all-in`),
  // 20 Dec (audit): an order under the factory's smallest job is said, not hidden (the factory will re-price it)
  ...(e.below_min_job ? [el('p', { class: 'muted small rv-minjob' }, `${name}'s smallest job is ${ctx.inr(e.below_min_job.min, 0)}. Order more, or they'll quote the difference.`)] : [])];
}
// 22 Dec (live check 22): a pick redraws the whole step from a fresh /review, so for that moment Review still showed the
// quantity before ("₹19.77 for 500" beside a price bar saying 1,000). The brand page calls this the moment the pick is
// saved: the price lines and the chips follow the brief's own estimate at once; the redraw then replaces them.
export function syncReviewQty(root, ctx) {
  const e = ctx.brief?.estimate;
  if (!root || !e?.ready || !e.can_make || !e.qty) return;
  const price = root.querySelector('.rv-price'), note = price?.querySelector('.rv-note');
  if (!price || !note) return;
  if (ctx.market) { /* 22 Dec: market has no single price here; the list redraws */ }
  else price.querySelectorAll('.rv-big, .rv-total, .rv-minjob').forEach(n => n.remove());
  if (!ctx.market) note.before(...pickedPrice(ctx, e, ctx.brief.maker?.name || 'the factory'));
  root.querySelectorAll('.rv-qc').forEach(c => {
    const on = Number(c.querySelector('b')?.textContent.replace(/,/g, '')) === +e.qty;
    c.classList.toggle('on', on); c.setAttribute('aria-pressed', String(on));
  });
}

export function renderReview(host, ctx) {
  const { el } = ctx;
  const id = ctx.brief && ctx.brief.id;
  host.classList.add('rv');
  host.replaceChildren(el('div', { class: 'lk-skel' }, el('i'), el('i'), el('i')));
  if (!id) return;
  watchWidth(host, ctx);
  return ctx.api(`/api/briefs/${id}/review`).then(async data => {
    const MK = !!ctx.market;                         // 22 Dec: marketplace mode, no single factory
    const name = MK ? 'manufacturers' : data.maker?.name || 'the factory';
    const who = MK ? 'manufacturers' : ctx.shortName ? ctx.shortName() : name;
    const root = el('div', { class: 'rv-root rv2' });
    const sep = () => el('span', { class: 'rv-sep', 'aria-hidden': 'true' }, '·');
    const keep = t => String(t).replace(/ × /g, ' × ').replace(/(\d) (cm|mm|in|ml|g|kg)\b/g, '$1 $2');   // "11.5 × 11.5 × 12.5 cm" never splits
    const goRow = r => () => ctx.go(r.level, r.focus, { from: 'review' });
    const rows = (data.lines || []).flatMap(ln => ln.rows);
    // 22 Dec (live check 21): a size reads in the unit the brand sizes in (typed mm stays mm), as Look and the pictures do;
    // the server's row text uses the unit saved on the brief, which a unit picked on the page never reaches
    for (const r of rows) if (['inner_dims', 'product_dims'].includes(r.key) && Array.isArray(r.value) && r.value.length === 3) r.text = sizeText(r.value);
    // 22 Dec (live check A5): "Gloss lamination, both sides" where Look offers the sides (a laminated mono carton); the
    // choice is read from Look's own groups, so it is named only for a job that has it
    const finRow = rows.find(r => r.key === 'finish');
    if (finRow && ctx.brief?.made_of?.route === 'card' && ['gloss_lam', 'matte_lam', 'soft_touch', 'thermal', 'pet_lam'].includes(finRow.value)) {
      const lg = await ctx.api(`/api/briefs/${id}/look`).then(d => (d.groups || []).find(g => g.key === 'lam_sides'), () => null);
      const cur = lg?.options?.find(o => o.current)?.label;
      if (cur) finRow.text = `${finRow.text}, ${cur.toLowerCase()}`;
    }
    const row = (...keys) => keys.map(k => rows.find(r => r.key === k)).find(Boolean) || null;
    const e = data.estimate || {};
    const qd = (e.quotes || [])[0];
    const t = qd?.terms || {};
    const ok = !!(e.ready && e.can_make);
    const Q = data.quantity || { chips: [] };
    const picked = !!Q.picked;
    // before a pick, one headline price for Review, the right pane and the phone bar alike: the cheapest chip
    // (the 5,000 step in practice), always named with its quantity (QA 9 Dec: Review said ₹15.09, the pane ₹16.40 at 1,000)
    const head = (Q.chips || []).reduce((a, c) => (!a || c.landed_per_box < a.landed_per_box
      || (c.landed_per_box === a.landed_per_box && c.qty > a.qty) ? c : a), null);
    const headTxt = head ? ` a box at ${fmtN(head.qty)}` : ' a box';
    const need = Number(data.needed_in_days) || 0;
    const late = ok && need > 0 && e.lead_min > need;

    // ---- 1. the pictures: on a phone the 3D and the dieline stacked; on desktop the right pane already shows the 3D
    // (its tabs stay on Review), so the page shows the dieline beside the name, price and note
    const phone = !!ctx.isPhone?.();
    const art = ctx.artFor ? ctx.artFor() : null;
    const rg = ctx.brief.geometry?.rigid || null;
    const guessSize = ctx.brief.geometry?.inner_mm || ctx.brief.effective?.inner_dims || null;   // the size we priced, when it isn't theirs
    const rDesign = row('design', 'style', 'family'), rSize = row('inner_dims');
    const rPrint = row('print_look'), rFinish = row('finish'), rFeat = row('features'), rSides = row('print_sides'), rExtras = row('extras');
    const boardRows = ['material', 'carton_board', 'ply', 'strength', 'board_colour'].map(k => row(k)).filter(Boolean);
    const boardText = rg || data.board_text ? (data.board_text || boardRows.map(r => r.text).join(' · '))
      : boardRows.map((r, i) => (i && ['strength', 'board_colour'].includes(r.key) ? r.phrase : r.text)).join(' · ');
    const printText = rPrint ? [rPrint.text, rSides?.value === 'both' ? 'inside too' : null, rExtras?.text].filter(Boolean).join(' · ') : null;
    const sentence = [rDesign?.text || art?.name, art?.inner && rSize?.tag !== 'typical' ? `${sizeText(art.inner).replace(/ × /g, ' by ')} inside` : null,
      boardText, printText, rFinish && rFinish.value !== 'none' ? rFinish.text : null].filter(Boolean).join(', ');
    const hero = el('div', { class: 'rv-hero', role: 'img', 'aria-label': sentence || 'Your box' });
    const zoom = el('button', { type: 'button', class: 'rv-zoom', 'aria-label': 'Turn the box in 3D', onclick: () => ctx.openSheet?.('preview') },
      el('span', { 'aria-hidden': 'true' }, '⤢'));
    // tapping the drawing opens it full screen (pinch-zoom on a phone; on desktop the right pane shows its Dieline tab)
    const openDl = () => ctx.openSheet?.('dieline', phone);
    const dlHost = ctx.brief.geometry ? el('div', { class: 'rv-dl2', role: 'button', tabindex: 0, 'aria-label': 'Open the dieline full screen', onclick: openDl,
      onkeydown: ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); openDl(); } } }) : null;
    const sum = el('div', { class: 'rv-sum' });
    root.append(el('div', { class: 'rv-top' + (phone ? '' : ' rv-desk') + (dlHost ? '' : ' rv-nodl') },
      el('div', { class: 'rv-pics' }, phone || !dlHost ? el('div', { class: 'rv-pic rv-pic3d' }, hero, zoom) : null,
        dlHost ? el('div', { class: 'rv-pic rv-picdl', role: phone ? null : 'img', 'aria-label': phone ? null : sentence || 'Your box' }, dlHost) : null), sum));
    // the box type and design name (edit: Box type & design) and the size caption (edit: Material & size)
    const outside = rg && art?.outer && art.inner ? el('span', { class: 'rv-out' }, keep(sizeText(art.outer)), ' outside') : null;
    sum.append(el('div', { class: 'rv-name' },
      rDesign ? el('button', { type: 'button', class: 'rv-namebtn', onclick: goRow(rDesign), 'aria-label': `Change the box: ${rDesign.text}` },
        el('b', {}, rDesign.text), el('span', { class: 'rv-pen', 'aria-hidden': 'true' }, '✎')) : null,
      // our size, not theirs: say which size the price is for (QA 9 Dec: "Add your size" beside a firm price)
      art && (rSize?.tag === 'typical' || !art.inner) ? el('button', { type: 'button', class: 'rv-cap2 rv-addsize', onclick: rSize ? goRow(rSize) : null },
        el('b', {}, '+ Add your size'), guessSize ? el('span', { class: 'muted' }, ` · priced for ${sizeText(guessSize)}`) : null)
      : art ? el('button', { type: 'button', class: 'rv-cap2', onclick: rSize ? goRow(rSize) : null, 'aria-label': `Change size: ${sizeText(art.inner)} inside` },
        el('b', { class: 'num' }, keep(sizeText(art.inner))), ' inside') : null,
      outside));
    let tries = 0;
    const draw = () => {                              // once the pictures are on the page and have their size (12 px labels)
      const probe = hero.isConnected ? hero : dlHost;
      if (!probe?.isConnected || !probe.clientWidth) { if (++tries < 300) requestAnimationFrame(draw); return; }
      try {
        if (!hero.isConnected) { /* desktop: the pane draws the 3D */ }
        else if (art?.art) boxArtViewer(hero, art.art, art.outer, { ...art.opts, inner: art.inner, yaw: -0.62, pitch: 0.42 });
        else if (art) createBoxViewer(hero, { labels: true, toScale: false, autoRotate: false }).set(art.box3d);
      } catch { /* the picture is a bonus; the text below carries everything */ }
      try {
        if (dlHost) {
          const sized = ctx.sizeSure ? ctx.sizeSure() : true;
          renderDieline(dlHost, ctx.brief.geometry, { brand: true, title: rg ? 'Wrap · printed paper' : null, sizes: sized });
          const pl = sized && rg && rigidParts(rg, 'wrap');
          if (pl) dlHost.append(pl);
        }
      } catch { /* */ }
    };
    requestAnimationFrame(draw);

    // ---- 2. the price and the note for the brand
    const shq = qd?.shipper;
    const total = ok ? (ctx.orderTotal ? ctx.orderTotal(e) : Math.round(e.landed_min * e.qty)) : null;
    const price = el('div', { class: 'rv-price' });
    if (MK) { /* 22 Dec: the manufacturers' own prices are the list at the foot */ }
    else if (!e.ready) price.append(el('p', { class: 'rv-big rv-need' }, 'Still needed: ', el('b', {}, (e.missing || data.missing || []).join(', '))));
    else if (!e.can_make) price.append(el('p', { class: 'rv-big rv-need' }, `${name} can’t make this exact box: `, (e.reasons || []).join(', ').toLowerCase()));
    else if (picked) {
      price.append(...pickedPrice(ctx, e, name));
    } else {
      const from = head ? head.landed_per_box : (Q.from ?? e.landed_min);
      price.append(el('p', { class: 'rv-big' }, el('span', { class: 'rv-from' }, 'From '), el('b', { class: 'num' }, ctx.inr(from, 2)), el('span', {}, headTxt)));
    }
    const note = el('div', { class: 'rv-note' });
    if (!MK) note.append(el('p', { class: 'rv-nl rv-nconf' }, `${who} confirms the price in 6 hrs`));
    const sh = data.shipper;                          // mono carton by courier (FIXES B12), or a rigid box shipped assembled
    let shipSel = null, shipOn = null;
    if (sh && ok) {
      if (!sh.options?.length) note.append(el('p', { class: 'rv-nl' }, sh.note));
      else {
        shipOn = sh.options.find(o => o.n === sh.n);
        const first = sh.options[0];
        if (shipOn) {
          shipSel = el('select', { 'aria-label': 'Cartons in each shipper', onchange: ev => ctx.set({ outer_shipper: +ev.target.value }, 'Outer shipper') },
            sh.options.map(o => el('option', { value: o.n, selected: o.n === shipOn.n }, `${o.n} carton${o.n > 1 ? 's' : ''} each`)));
          note.append(el('p', { class: 'rv-nl rv-ship on' }, el('span', {}, '✓ Outer shipper, '), shipSel, sep(),
            el('b', { class: 'num' }, `${ctx.inr(shipOn.per_box, 2)} a carton`),
            el('button', { type: 'button', class: 'rv-link', onclick: () => ctx.set({ outer_shipper: 0 }, 'No shipper') }, 'Remove')));
        } else {
          note.append(el('p', { class: 'rv-nl rv-ship' }, el('span', {}, 'Courier needs an outer box'), sep(),
            el('button', { type: 'button', class: 'rv-link rv-shipadd', onclick: () => ctx.set({ outer_shipper: first.n }, 'Outer shipper') },
              `+ Add shipper ${ctx.inr(first.per_box, 2)} a carton`)));
        }
      }
    }
    if (late) note.append(el('p', { class: 'rv-nl rv-late' }, `Ready in about ${e.lead_min} days: after your ${need}-day date`));
    const smp = ok && !MK ? t.sample : null;
    const smpText = smp ? `${smp.inr ? ctx.inr(smp.inr, 0) + (smp.unit === 'set' ? ' a set' : '') : 'Free'}${smp.days != null ? ` · ${smp.days} days` : ''}` : '';
    if (smp) note.append(el('p', { class: 'rv-nl' }, `Sample available · ${smpText}`));
    if (!MK || note.childElementCount) price.append(note);   // market: no empty strip when there is no shipper or late line
    sum.append(price);

    // ---- 3. quantity: chips at or above the factory's minimum, each with its all-in price a box; none picked for the brand
    let typedQty = null, commitTyped = () => false, onTyped = () => {};
    const pick = n => {
      if (picked && n === Q.current) return;
      ctx.set({ quantity: n }, `Quantity: ${fmtN(n)}`);
    };
    if (ok && Q.chips?.length) {
      const otherIn = el('input', { type: 'number', min: Q.min || 10, max: Q.max || 1000000, step: 50, inputmode: 'numeric', class: 'rv-otherin',
        placeholder: 'Type quantity, e.g. 1500', 'aria-label': 'Number of boxes', value: Q.custom ? Q.custom.qty : '' });
      const otherRow = el('div', { class: 'rv-other' }, otherIn);          // a plain box (founder, Dec): no label, no range
      let done = false;
      const inRange = n => n >= (Q.min || 10) && n <= (Q.max || 1e6);
      const commit = () => {
        const n = Math.round(+otherIn.value);
        if (!n || done) return false;
        if (!inRange(n)) { ctx.toast(`Enter a quantity between ${Q.min || 10} and ${fmtN(Q.max || 1e6)}`); return false; }
        done = true;
        pick(n);
        return true;
      };
      commitTyped = commit;
      // while typing: a quantity in range makes Send live at once (no "Pick a quantity" until the box loses focus)
      otherIn.addEventListener('input', () => {
        const n = Math.round(+otherIn.value);
        typedQty = n && inRange(n) ? n : null;
        onTyped();
      });
      otherIn.addEventListener('keydown', ev => { if (ev.key === 'Enter') { ev.preventDefault(); commit(); } });
      otherIn.addEventListener('blur', commit);
      const chip = c => el('button', { type: 'button', class: 'rv-qc' + (c.on ? ' on' : ''), 'aria-pressed': String(!!c.on), onclick: () => pick(c.qty),
        'aria-label': `${fmtN(c.qty)} boxes, ${ctx.inr(c.landed_per_box, 2)} a box` },
        el('b', { class: 'num' }, fmtN(c.qty)), el('span', { class: 'num' }, ctx.inr(c.landed_per_box, 2)));
      const cu = Q.custom;
      const below = cu?.below_moq && !MK ? el('p', { class: 'rv-qwarn' }, belowMoqNote(who, Q.moq)) : null;
      root.append(el('section', { class: 'rv-qty', 'aria-label': 'Quantity' },
        el('div', { class: 'rv-qh' }, el('h3', {}, 'Quantity'), el('span', {}, MK ? 'from, a box' : 'a box'),
          Q.moq && !MK ? el('span', { class: 'rv-qmin' }, `${who}’s minimum ${fmtN(Q.moq)}`) : null),
        el('div', { class: 'rv-qchips', role: 'group', 'aria-label': 'Quantity' }, Q.chips.map(chip)), otherRow, below));
    }

    // ---- 4. the details that matter: label | value, each value opening its step ("Back to review" returns here)
    const tbl = el('dl', { class: 'rv-tbl' });
    const tr = (label, value, onclick, extra, after) => tbl.append(el('div', { class: 'rv-tr' }, el('dt', {}, label),
      el('dd', {}, el('button', { type: 'button', class: 'rv-tv', onclick, 'aria-label': `Change ${label.toLowerCase()}: ${value}` },
        el('span', { class: 'rv-t' }, keep(value)), extra || null, el('span', { class: 'rv-pen', 'aria-hidden': 'true' }, '✎')), after || null)));
    if (rDesign) tr('Box', rDesign.text, goRow(rDesign));
    if (rSize) tr('Inside size', rSize.tag === 'typical' ? (guessSize ? `${sizeText(guessSize)} (priced for a typical size: add yours)` : 'Add your size') : rSize.text, goRow(rSize));
    if (boardText) tr(rg ? 'Board / wrap' : 'Board / material', boardText, goRow(boardRows[0] || row('greyboard_mm', 'wrap') || { level: 'L3', focus: null }));
    if (printText) tr('Print', printText, goRow(rPrint));
    if (rFinish) tr('Finish', rFinish.text, goRow(rFinish));
    if (rFeat && rFeat.value?.length) tr('Extras', rFeat.text, goRow(rFeat));
    if (ok) {                                         // lead time: "Need it by" sits here (the late warning reads in the note)
      const needIn = el('input', { type: 'number', min: 1, max: 365, inputmode: 'numeric', class: 'rv-needin', value: need || '', placeholder: 'days',
        'aria-label': 'Needed in how many days' });
      const commitNeed = () => { const n = Math.round(+needIn.value); if (n && n !== need) { leadOpen = false; ctx.set({ needed_in_days: n }, 'Needed in'); } };
      needIn.addEventListener('keydown', ev => { if (ev.key === 'Enter') { ev.preventDefault(); commitNeed(); } });
      needIn.addEventListener('change', commitNeed);
      const needRow = el('label', { class: 'rv-inl', hidden: !leadOpen }, el('span', {}, 'Need them in'), needIn, el('span', {}, 'days'));
      tr('Lead time', MK ? `from ${Math.ceil(e.lead_min)} days` : `${e.lead_min} days`, () => { leadOpen = !leadOpen; needRow.hidden = !leadOpen; if (leadOpen) needIn.focus(); },
        late ? el('span', { class: 'rv-latetag' }, 'after your date') : need ? el('span', { class: 'rv-typ' }, `you need ${need} days`) : null, needRow);
    }
    if (shipOn) tr('Shipper', `${shipOn.n} carton${shipOn.n > 1 ? 's' : ''} each · ${ctx.inr(shipOn.per_box, 2)} a carton`, () => shipSel?.focus());
    if (tbl.childElementCount) root.append(tbl);

    // ---- 5. one small line: GST, terms, freight, Breakdown › (never die & plates: founder, 7 Dec)
    if (ok && MK) {                                   // 22 Dec: market: only the delivery pincode; terms are on each card
      const pin = data.pincode;
      const pinIn = el('input', { type: 'text', inputmode: 'numeric', maxlength: 6, class: 'rv-pinin', value: pin || '', placeholder: '560001', 'aria-label': 'Delivery pincode' });
      const commitPin = () => { const v = pinIn.value.trim(); if (/^\d{6}$/.test(v) && v !== pin) { pinOpen = false; ctx.set({ pincode: v }, 'Deliver to'); } };
      pinIn.addEventListener('keydown', ev => { if (ev.key === 'Enter') { ev.preventDefault(); commitPin(); } });
      pinIn.addEventListener('change', commitPin);
      const pinRow = el('label', { class: 'rv-inl', hidden: !pinOpen }, el('span', {}, 'Deliver to pincode'), pinIn);
      root.append(el('p', { class: 'rv-meta2' }, el('button', { type: 'button', class: 'rv-link', onclick: () => { pinOpen = !pinOpen; pinRow.hidden = !pinOpen; if (pinOpen) pinIn.focus(); } },
        pin ? `Delivering to ${pin} ✎` : 'Add your delivery pincode ›')), pinRow);
    } else if (ok) {
      const gst = t.gst_pct ?? e.gst_pct;
      const freight = t.freight != null ? t.freight : null;
      const pin = data.pincode;
      const adv = /(\d+)\s*%\s*advance/i.exec(t.payment || '');
      const pinIn = el('input', { type: 'text', inputmode: 'numeric', maxlength: 6, class: 'rv-pinin', value: pin || '', placeholder: '560001', 'aria-label': 'Delivery pincode' });
      const commitPin = () => { const v = pinIn.value.trim(); if (/^\d{6}$/.test(v) && v !== pin) { pinOpen = false; ctx.set({ pincode: v }, 'Deliver to'); } };
      pinIn.addEventListener('keydown', ev => { if (ev.key === 'Enter') { ev.preventDefault(); commitPin(); } });
      pinIn.addEventListener('change', commitPin);
      const pinRow = el('label', { class: 'rv-inl', hidden: !pinOpen }, el('span', {}, 'Deliver to pincode'), pinIn);
      const pinBtn = txt => el('button', { type: 'button', class: 'rv-link', onclick: () => { pinOpen = !pinOpen; pinRow.hidden = !pinOpen; if (pinOpen) pinIn.focus(); } }, txt);
      const bd = qd ? el('div', { class: 'rv-bd', hidden: !bdOpen }, quoteBreakdown(qd, { allIn: true }),
        el('p', { class: 'muted small' }, freight != null ? `Freight to ${pin}: ${ctx.inr(freight, 0)}, an estimate the factory confirms at dispatch.`
          : data.freight_offered ? 'Add your pincode for a freight estimate.' : 'Freight at actuals, confirmed by the factory at dispatch.')) : null;
      const bdBtn = qd ? el('button', { type: 'button', class: 'rv-link', 'aria-expanded': String(bdOpen) }, 'Breakdown ›') : null;
      const openBd = toggle => {
        if (!bd) return;
        bdOpen = toggle ? !bdOpen : true;
        bd.hidden = !bdOpen; bdBtn.setAttribute('aria-expanded', String(bdOpen));
        if (bdOpen) track('view', { breakdown_open: true });
        if (bdOpen) bd.scrollIntoView({ block: 'nearest', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
      };
      bdBtn?.addEventListener('click', () => openBd(true));
      root._openBd = openBd;
      const bits = [gst == null ? 'GST extra' : gst ? `+GST ${gst}%` : 'No GST', 'all-in',
        adv ? `${adv[1]}% advance` : null, t.validity_days ? `valid ${t.validity_days} days` : null].filter(Boolean)
        .map(x => el('span', { class: 'num' }, x));
      bits.push(freight != null ? pinBtn(`freight to ${pin} ${ctx.inr(freight, 0)} est.`) : data.freight_offered ? pinBtn('freight by pincode ›') : el('span', {}, 'freight at actuals'));
      if (bdBtn) bits.push(bdBtn);
      root.append(el('p', { class: 'rv-meta2' }, bits.flatMap((x, i) => (i ? [sep(), x] : [x]))), pinRow);
      if (bd) root.append(bd);
    }

    // unmet asks: one line for the factory
    const notes = (data.unmet || []).map(u => (u.verbatim && u.verbatim.length < 90 ? `“${u.verbatim}”` : u.text));
    if (notes.length) {
      root.append(el('p', { class: 'rv-notes' }, el('b', {}, `${notes.length} note${notes.length > 1 ? 's' : ''} for the ${MK ? 'manufacturers' : 'factory'}: `),
        notes.join(' · '), el('span', { class: 'muted' }, ' · may change the price')));
    }

    // every choice in words, for screen readers (the pictures and the table above say it visually)
    root.append(el('div', { class: 'rv-sr' }, el('h3', {}, 'Your box, in words'),
      el('ul', {}, rows.map(r => el('li', {}, `${r.label}: ${['suggested', 'preset'].includes(r.source)        // our guess is not the brand's
        ? ({ inner_dims: 'not given yet', product_dims: 'not given yet', quantity: 'not picked yet' })[r.key] || `${r.text} (★ Recommended)` : r.text}`)),
        ok && !MK ? el('li', {}, picked ? `Price: ${perBoxText(ctx, e)} a box, ${ctx.inr(total, 0)} for ${fmtN(e.qty)} boxes, all-in`
          : `Price: from ${ctx.inr(head ? head.landed_per_box : (Q.from ?? e.landed_min), 2)}${headTxt}; pick a quantity`) : null)));

    // 22 Dec: market: the ranked manufacturers replace the single price and Send; the rest of Review stays
    if (MK) {
      root.append(renderTop(ctx, { id, typed: () => !!typedQty, commitTyped: () => commitTyped() }));
      host.replaceChildren(root);
      data.hint = 'Tap any value to change';
      return data;
    }

    // ---- Send: one button that names the factory (on a phone the sticky bar presses this same button)
    const live = (data.quotes || []).filter(x => x.status !== 'superseded');
    const sent = live.filter(x => !x.sample_request), sampled = live.find(x => x.sample_request);
    const status = el('div', { class: 'rv-status' });
    const drawStatus = quotes => {
      status.replaceChildren();
      for (const x of quotes) {
        status.append(el('div', { class: 'rv-q' }, statusPill(x.status),
          el('span', {}, x.sample_request ? `Sample request · ${x.sample_request.inr ? ctx.inr(x.sample_request.inr, 0) : 'free'}`
            : `${ctx.inr(x.landed_per_box, 2)} a box at ${x.qty.toLocaleString('en-IN')}`),
          x.note ? el('span', { class: 'muted small' }, `Note: ${x.note}`) : null));
      }
    };
    drawStatus(live);
    let already = sent.length && !data.changed_since_submit;
    let waUrl = data.whatsapp?.url || null;           // once sent, the same button opens the factory's WhatsApp again
    const needQty0 = ok && !picked && !already;         // no quantity is assumed for the brand: Send waits for a pick
    let needQty = needQty0, canSend = ok && !needQty;
    // a Send that opens WhatsApp says so and carries its mark: "WhatsApp Kaveri Litho Cartons →" (founder, 7 Dec)
    const wa = !!data.maker?.whatsapp;
    const label = () => already ? (wa && waUrl ? `WhatsApp ${who} →` : `Sent to ${who}`) : needQty ? 'Pick a quantity'
      : sent.length ? (wa ? `WhatsApp the update to ${who} →` : `Send the update to ${who} →`) : (wa ? `WhatsApp ${who} →` : `Send to ${who} →`);
    const face = () => { const t = label(); return wa && (!already || waUrl) && !needQty ? [el('span', { class: 'wa-i', html: WA_SVG }), t] : [t]; };
    const btn = el('button', { type: 'button', class: 'btn lg rv-send', disabled: already ? (waUrl ? null : true) : !canSend ? true : null }, face());
    btn.addEventListener('pointerdown', ev => { if (typedQty) ev.preventDefault(); });   // keep the typed box focused: its blur re-renders under the tap
    const toQty = () => {
      const q = root.querySelector('.rv-qty');
      if (!q) return;
      q.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
      q.classList.remove('rv-pulse'); void q.offsetWidth; q.classList.add('rv-pulse');
    };

    // no number asked on Review (founder, 12 Dec 2026): Send opens WhatsApp, so the factory has the brand's number
    // from the message itself. Before, an optional number box sat above Send.
    const contactBox = el('div', { class: 'rv-cbox' });
    const check = () => true;
    const asked = () => false;
    const contactBody = () => ({});
    const contactError = err => ctx.toast(err.message);
    // the phone's sticky bar sends with this same button (one Send, one code path)
    const share = () => ctx.sendReady?.({ disabled: btn.disabled, sent: !!already, waAgain: !!(already && waUrl), busy: btn.textContent === 'Sending…',
      update: !!sent.length && !already, send: () => btn.click(), breakdown: () => root._openBd?.(false),
      needQty, typed: !!(needQty0 && typedQty), toQty, from: head ? head.landed_per_box : (Q.from ?? null),
      // before a pick, the bar shows one real price with its quantity (founder, Dec 9): the same headline as the page
      // and the right pane (the 5,000 step in practice)
      dflt: ok && !picked && head ? { qty: head.qty, per_box: head.landed_per_box } : null });
    onTyped = () => {                                  // a typed quantity in range: Send is live, labelled as it will be
      needQty = needQty0 && !typedQty; canSend = ok && !needQty;
      btn.disabled = already ? (waUrl ? null : true) : !canSend ? true : null;
      btn.replaceChildren(...face()); share();
    };
    btn.addEventListener('click', async () => {
      if (btn.disabled) return;
      if (needQty0 && typedQty) {                     // save the typed quantity first; this Send runs on the new page
        sendAfterQty = Date.now();
        if (!commitTyped()) sendAfterQty = 0;
        return;
      }
      if (already) {                                  // sent: open the factory's WhatsApp with the details again
        if (waUrl) { window.open(waUrl, '_blank', 'noopener'); track('whatsapp_open', { to: 'factory', again: true }); }
        return;
      }
      const ok = check();
      track('send_click', { asked_contact: asked(), update: !!sent.length, ...(ok === true ? {} : { blocked: ok }) });
      if (ok !== true) return;
      btn.disabled = true; btn.textContent = 'Sending…'; share();
      const waWin = data.maker?.whatsapp ? waOpen() : null;
      try {
        const body = contactBody();
        const nb = await ctx.api(`/api/briefs/${id}/submit`, { method: 'POST', body });
        waGo(waWin, nb.whatsapp);
        drawStatus((nb.quotes || []).filter(x => x.status !== 'superseded'));      // the order's quotes and an open sample request
        already = true; waUrl = nb.whatsapp?.url || null;
        btn.disabled = !waUrl; btn.replaceChildren(...face()); share();
        tellParent('quote_sent');                   // the snaplogo.in page may count it as a conversion; nothing personal
        ctx.toast(nb.whatsapp && !nb.whatsapp.direct ? `Sent. In WhatsApp, pick ${who}'s chat to send the details.`
          : `Sent. ${who} confirms the price in 6 hrs.`);
        if (typeof ctx.refresh === 'function') ctx.refresh(nb, undefined, 'send');
      } catch (err) {
        try { waWin?.close(); } catch { /* gone */ }
        btn.disabled = false; btn.replaceChildren(...face()); share();
        contactError(err);
      }
    });
    // the Send asked for with a typed quantity: once this page has that quantity, it goes
    if (sendAfterQty && Date.now() - sendAfterQty > 8000) sendAfterQty = 0;
    if (sendAfterQty && canSend && !already) { sendAfterQty = 0; setTimeout(() => btn.click(), 0); }
    // "Get a sample first" (FIXES B11): only when the factory prices samples; the same submit, flagged as a sample
    const smpBtn = smp ? el('button', { type: 'button', class: 'btn line lg rv-sample', disabled: sampled ? true : null },
      sampled ? 'Sample requested ✓' : 'Get a sample first', el('small', {}, smpText)) : null;
    smpBtn?.addEventListener('click', async () => {
      if (smpBtn.disabled) return;
      const ok = check();
      track('send_click', { asked_contact: asked(), sample: true, ...(ok === true ? {} : { blocked: ok }) });
      if (ok !== true) return;
      smpBtn.disabled = true;
      const waWin = data.maker?.whatsapp ? waOpen() : null;
      try {
        const body = { sample: true, ...contactBody() };
        const nb = await ctx.api(`/api/briefs/${id}/submit`, { method: 'POST', body });
        waGo(waWin, nb.whatsapp);
        smpBtn.firstChild.textContent = 'Sample requested ✓';
        tellParent('quote_sent');
        ctx.toast(`Sample request sent. ${who} replies in 6 hrs.`);
        if (typeof ctx.refresh === 'function') ctx.refresh(nb, undefined, 'send');
      } catch (err) { try { waWin?.close(); } catch { /* gone */ } smpBtn.disabled = false; contactError(err); }
    });
    root.append(el('div', { class: 'rv-sendbox' }, contactBox, el('div', { class: 'rv-sendrow' }, btn, smpBtn), status));
    host.replaceChildren(root);
    share();
    data.hint = 'Tap any value to change';
    return data;
  }).catch(err => host.replaceChildren(el('div', { class: 'error-box' }, err.message)));
}

// Draws the backend's dieline geometry: cut lines solid, crease lines dashed, panel labels, overall size.
import { svg, el, num, lenNum, lenUnit } from './util.js';

export function renderDieline(host, geo, opts = {}) {
  if (opts.brand) return renderBrandDieline(host, geo, opts);
  host.replaceChildren();
  if (!geo) {
    host.append(el('div', { class: 'empty' }, 'The dieline appears once the box style and size are set.'));
    return;
  }
  const [w, h] = geo.blank_mm;
  const pad = Math.max(w, h) * 0.07;
  const s = svg('svg', { class: 'dieline', viewBox: `${-pad * 1.6} ${-pad * 1.6} ${w + pad * 2.6} ${h + pad * 2.6}`,
    role: 'img', 'aria-label': `Dieline, blank ${Math.round(w)} by ${Math.round(h)} mm` });
  const fs = Math.max(w, h) * 0.022;
  for (const p of geo.panels) {
    const [x, y, pw, ph, label] = p;
    s.append(svg('rect', { x, y, width: pw, height: ph, class: 'panel' }));
    const f = Math.min(fs, Math.min(pw, ph) * 0.28);
    if (f > fs * 0.35) s.append(svg('text', { x: x + pw / 2, y: y + ph / 2 + f * 0.35, 'font-size': f, class: 'plabel', 'text-anchor': 'middle' }, label));
  }
  for (const [x1, y1, x2, y2, k] of geo.segments) {
    s.append(svg('line', { x1, y1, x2, y2, class: k, 'vector-effect': 'non-scaling-stroke' }));
  }
  // overall dimensions
  const dy = -pad * 0.8, dx = -pad * 0.8;
  s.append(svg('line', { x1: 0, y1: dy, x2: w, y2: dy, class: 'dim', 'vector-effect': 'non-scaling-stroke' }));
  s.append(svg('text', { x: w / 2, y: dy - fs * 0.5, 'font-size': fs, class: 'dimtext', 'text-anchor': 'middle' }, `${lenNum(w)} ${lenUnit()}`));
  s.append(svg('line', { x1: dx, y1: 0, x2: dx, y2: h, class: 'dim', 'vector-effect': 'non-scaling-stroke' }));
  s.append(svg('text', { x: dx - fs * 0.5, y: h / 2, 'font-size': fs, class: 'dimtext', 'text-anchor': 'middle',
    transform: `rotate(-90 ${dx - fs * 0.5} ${h / 2})` }, `${lenNum(h)} ${lenUnit()}`));
  host.append(s);
}

export function dielineStats(geo, layout) {
  if (!geo) return el('div');
  const rp = geo.rigid?.parts?.filter(p => p.wrap_mm);
  const rows = [
    ...(rp?.length ? rp.map(p => [`${p.name} wrap`, `${p.wrap_mm.map(Math.round).join(' × ')} mm`])
      : [['Blank', `${Math.round(geo.blank_mm[0])} × ${Math.round(geo.blank_mm[1])} mm`]]),
    ['Outside size', geo.outer_mm.map(Math.round).join(' × ') + ' mm'],
    ['Cut rule', `${geo.cut_m} m`],
    ['Crease rule', `${geo.crease_m} m`],
    ...(geo.perf_m ? [['Perforation rule', `${geo.perf_m} m`]] : []),
    ...(geo.cutouts ? [['Cut-outs', `${geo.cutouts} a box`]] : []),
    ['Factory joints', geo.lock_bottom ? 'Side seam + lock bottom' : geo.joints ? `${geo.joints} glued, stitched or taped` : 'None'],
    ['Board in the box', `${geo.net_m2} m²`],
  ];
  const onSheet = l => `${l.ups} up on ${Math.round(l.sheet_mm[0])} × ${Math.round(l.sheet_mm[1])} mm`;
  if (layout?.parts?.length) {          // rigid: each part has its own board and wrap sheets (QA factory 5: one line mixed them)
    for (const p of layout.parts) {
      const nm = p.count > 1 ? `${p.name} ×${p.count}` : p.name;
      if (p.board) rows.push([`${nm} board`, onSheet(p.board)]);
      if (p.wrap) rows.push([`${nm} wrap`, onSheet(p.wrap)]);
    }
  } else if (layout) rows.push(['Sheet', onSheet(layout) + (layout.standard_sheet_in ? ` (${layout.standard_sheet_in.join(' × ')} in)` : '')]);
  return el('dl', { class: 'stats' }, rows.map(([k, v]) => [el('dt', {}, k), el('dd', {}, v)]));
}

export function renderSheet(host, layout, blank) {
  host.replaceChildren();
  if (!layout) return;
  const [sw, sh] = layout.sheet_mm;
  const s = svg('svg', { class: 'sheet', viewBox: `-10 -10 ${sw + 20} ${sh + 20}`, role: 'img', 'aria-label': `${layout.ups} up on the sheet` });
  s.append(svg('rect', { x: 0, y: 0, width: sw, height: sh, class: 'sheetbg' }));
  let [bw, bh] = blank;
  if (layout.rotated) [bw, bh] = [bh, bw];
  const trim = 8, gap = 6;
  for (let c = 0; c < layout.cols; c++) for (let r = 0; r < layout.rows; r++) {
    s.append(svg('rect', { x: trim + c * (bw + gap), y: trim + r * (bh + gap), width: bw, height: bh, class: 'up' }));
  }
  host.append(s, el('div', { class: 'cap' }, `${layout.ups} up · ${Math.round(layout.utilisation * 100)}% of the sheet used · ${num(layout.m2_per_box)} m² a box`));
}

// The brand's dieline (research/mobile DECISION): fits the width, one size in cm ("Flat 47.1 × 64.2 cm"), panel and
// size text at least 12 px on screen (a panel label that won't fit is dropped), legend inline. opts.zoom adds pinch
// and double-tap zoom (2.5×); touch-action is none only while zoomed in.
// sizes: false while the size is our guess (the brand hasn't given one): the shape only, no measurements (founder, 7 Dec)
export function renderBrandDieline(host, geo, { zoom = false, title = null, sizes = true } = {}) {
  host.replaceChildren();
  if (!geo) {
    host.append(el('div', { class: 'empty' }, 'The dieline appears once the box style and size are set.'));
    return null;
  }
  const [w, h] = geo.blank_mm;
  const inch = lenNum;                                       // inches for the brand (founder, Dec); mm in the factory
  const flat = title || (sizes ? `Flat ${inch(w)} × ${inch(h)} ${lenUnit()}` : 'Add your size to see the measurements');      // title: a rigid tab names its sheet; the sizes go under
  const wrap = el('div', { class: 'bdl' });
  const s = svg('svg', { class: 'dieline', role: 'img', 'aria-label': `Dieline, ${flat.toLowerCase()}`, preserveAspectRatio: 'xMidYMid meet' });
  wrap.append(s);
  host.append(el('div', { class: 'bdl-head' }, el('b', {}, flat),
    el('span', { class: 'bdl-leg' }, el('i', { class: 'cut' }), 'Cut', el('i', { class: 'crease' }), 'Fold')), wrap,
  ...(zoom ? [el('div', { class: 'bdl-hint muted small' }, 'Pinch or double-tap to zoom')] : []));
  let view = null;
  const paint = () => {
    const pxW = wrap.clientWidth || host.clientWidth || 320, pxH = wrap.clientHeight || pxW;
    // two passes: the dimension band's width depends on the scale, the scale on the band
    let u = Math.max(w / pxW, h / pxH) * 1.25, pad, band, vw, vh;
    for (let i = 0; i < 2; i++) {
      pad = Math.max(w, h) * 0.03; band = 46 * u;
      vw = w + 2 * pad + band; vh = h + 2 * pad + band;
      u = Math.max(vw / pxW, vh / pxH);                        // mm per screen px at zoom 1
    }
    const fs = 12 * u, sfs = 11 * u;
    const x0 = -pad - band, y0 = -pad - band;
    s.setAttribute('viewBox', `${x0} ${y0} ${vw} ${vh}`);
    view = [x0, y0, vw, vh];
    s.replaceChildren();
    for (const [x, y, pw, ph, label] of geo.panels) {
      s.append(svg('rect', { x, y, width: pw, height: ph, class: 'panel' }));
      const tw = String(label).length * 6.9 * u;
      // inline size: the brand page's .plabel (product rows) must not restyle a panel label
      if (label && tw + 6 * u < pw && fs * 1.4 < ph) {
        const size = `${inch(pw)} × ${inch(ph)}`, two = sizes && fs * 3 < ph && size.length * 6.2 * u + 6 * u < pw;
        s.append(svg('text', { x: x + pw / 2, y: y + ph / 2 + fs * (two ? -0.2 : 0.35), style: `font-size:${fs}px`, class: 'dlabel', 'text-anchor': 'middle' }, label));
        if (two) s.append(svg('text', { x: x + pw / 2, y: y + ph / 2 + fs * 1.15, style: `font-size:${sfs}px`, class: 'dlsize', 'text-anchor': 'middle' }, size));
      }
    }
    for (const [x1, y1, x2, y2, k] of geo.segments) s.append(svg('line', { x1, y1, x2, y2, class: k, 'vector-effect': 'non-scaling-stroke' }));
    // the major parts' sizes: a chain of dimensions along the top (panel widths) and the left (panel heights),
    // and the overall flat size outside it; a part too narrow for its number is merged into the next
    const edges = (a, b) => {
      const xs = [...new Set(geo.panels.flatMap(p => [Math.round(p[a]), Math.round(p[a] + p[b])]))].sort((m, n) => m - n);
      const out = [xs[0]];
      for (const x of xs.slice(1)) if (x - out[out.length - 1] >= 3) out.push(x);
      return out;
    };
    const chain = (xs, along) => {
      const off = -pad - 8 * u, outer = -pad - 30 * u;   // the parts' chain, then the overall size outside it
      const DIM = { class: 'dim', 'vector-effect': 'non-scaling-stroke' };
      const at = (pos, extra) => Object.assign({}, pos, extra);
      const line = (a, b, o) => s.append(svg('line', at(along ? { x1: a, y1: o, x2: b, y2: o } : { x1: o, y1: a, x2: o, y2: b }, DIM)));
      const tick = (a, o) => s.append(svg('line', at(along ? { x1: a, y1: o - 3 * u, x2: a, y2: o + 3 * u } : { x1: o - 3 * u, y1: a, x2: o + 3 * u, y2: a }, DIM)));
      const txt = (a, o, t, size) => s.append(svg('text', at(along ? { x: a, y: o - 4 * u } : { x: o - 4 * u, y: a, transform: `rotate(-90 ${o - 4 * u} ${a})` },
        { style: `font-size:${size}px`, class: 'dimtext', 'text-anchor': 'middle' }), t));
      let last = xs[0];
      tick(last, off);
      for (const x of xs.slice(1)) {
        const t = inch(x - last);
        if ((x - last) < (t.length * 6.2 + 8) * u && x !== xs[xs.length - 1]) continue;   // no room: carries on to the next edge
        line(last, x, off); tick(x, off); txt((last + x) / 2, off, t, sfs);
        last = x;
      }
      const end = along ? w : h;
      line(0, end, outer); tick(0, outer); tick(end, outer); txt(end / 2, outer, `${inch(end)} ${lenUnit()}`, fs);
    };
    if (sizes && geo.panels?.length) { chain(edges(0, 2), true); chain(edges(1, 3), false); }
  };
  paint();
  if (typeof ResizeObserver === 'function') {
    let lw = 0;
    new ResizeObserver(() => { const k = wrap.clientWidth * 10000 + wrap.clientHeight; if (wrap.clientWidth && k !== lw) { lw = k; paint(); } }).observe(wrap);
  }
  if (zoom) zoomable(wrap, s, () => view);
  return s;
}

// A rigid box (geometry.rigid, dielines/rigid.py) under its Board | Wrap drawing: each piece's flat size in inches for the
// tab shown, then one line of what goes into a box ("Base 1 piece · Cover 3 pieces · wrap 2 sheets + liner · 1 magnet pair").
const RIGID_ROLE = { base: 'Base', lid: 'Lid', cover: 'Cover', tray: 'Drawer', sleeve: 'Sleeve', collar: 'Neck' };
export function rigidParts(rg, tab = 'wrap') {
  const parts = rg?.parts || [];
  if (!parts.length) return null;
  const inch = lenNum;                              // the drawing's unit, as above (QA 17: the sizes read in cm)
  const size = (name, wh, n) => el('span', { class: 'bdl-pc' }, el('b', {}, name), ` ${inch(wh[0])} × ${inch(wh[1])} ${lenUnit()}${n > 1 ? ` ×${n}` : ''}`);
  const sizes = tab === 'board'
    ? parts.filter(p => p.board_pieces && p.board_mm).map(p => size(p.name, p.board_mm, p.count || 1))
    : parts.flatMap(p => [p.wrap_mm ? size(p.kind === 'cover_wrap' ? 'Cover' : p.name, p.wrap_mm, p.count || 1) : null,
      p.liner_mm ? size('Liner', p.liner_mm, p.count || 1) : null]).filter(Boolean);
  const n = new Map();
  for (const p of parts) if (p.board_pieces) { const k = RIGID_ROLE[p.role] || p.name; n.set(k, (n.get(k) || 0) + p.board_pieces * (p.count || 1)); }
  const count = key => parts.reduce((a, p) => a + (p[key] ? p.count || 1 : 0), 0);
  const pl = (k, w) => `${k} ${w}${k === 1 ? '' : 's'}`;
  const wraps = count('wrap_mm'), liners = count('liner_mm'), t = rg.totals || {};
  const line = [...[...n].map(([k, v]) => `${k} ${pl(v, 'piece')}`),
    wraps ? `wrap ${pl(wraps, 'sheet')}${liners ? ` + ${liners > 1 ? liners + ' liners' : 'liner'}` : ''}` : null,
    t.magnet_pairs ? pl(t.magnet_pairs, 'magnet pair') : null,
    t.ribbon_mm ? `ribbon ${inch(t.ribbon_mm)} ${lenUnit()}` : null].filter(Boolean).join(' · ');
  return el('div', { class: 'bdl-parts small' }, el('div', { class: 'bdl-sizes' }, sizes), el('div', { class: 'muted' }, line));
}

// Pinch / double-tap / wheel zoom on an svg by moving its viewBox (stays crisp). Single-finger pan while zoomed.
function zoomable(wrap, s, base) {
  let k = 1, cx = 0.5, cy = 0.5, lastTap = 0;
  const pts = new Map();
  let pinch = null, pan = null;
  const apply = () => {
    const [x, y, vw, vh] = base();
    const zw = vw / k, zh = vh / k;
    cx = Math.min(1 - 0.5 / k, Math.max(0.5 / k, cx)); cy = Math.min(1 - 0.5 / k, Math.max(0.5 / k, cy));
    s.setAttribute('viewBox', `${x + vw * cx - zw / 2} ${y + vh * cy - zh / 2} ${zw} ${zh}`);
    wrap.style.touchAction = k > 1.01 ? 'none' : 'pan-y';
    wrap.classList.toggle('zoomed', k > 1.01);
  };
  const at = e => { const r = wrap.getBoundingClientRect(); return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]; };
  const zoomTo = (nk, fx, fy) => {                             // keep the point under the finger still
    const ox = cx + (fx - 0.5) / k, oy = cy + (fy - 0.5) / k;
    k = Math.max(1, Math.min(5, nk));
    cx = ox - (fx - 0.5) / k; cy = oy - (fy - 0.5) / k;
    apply();
  };
  wrap.style.touchAction = 'pan-y';
  wrap.addEventListener('pointerdown', e => {
    pts.set(e.pointerId, [e.clientX, e.clientY]);
    wrap.setPointerCapture?.(e.pointerId);
    if (pts.size === 2) {
      const [a, b] = [...pts.values()];
      pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]), k };
      pan = null;
    } else if (k > 1.01) pan = { x: e.clientX, y: e.clientY, cx, cy };
  });
  wrap.addEventListener('pointermove', e => {
    if (!pts.has(e.pointerId)) return;
    pts.set(e.pointerId, [e.clientX, e.clientY]);
    if (pinch && pts.size === 2) {
      const [a, b] = [...pts.values()];
      const r = wrap.getBoundingClientRect();
      zoomTo(pinch.k * Math.hypot(a[0] - b[0], a[1] - b[1]) / (pinch.d || 1), ((a[0] + b[0]) / 2 - r.left) / r.width, ((a[1] + b[1]) / 2 - r.top) / r.height);
    } else if (pan) {
      const r = wrap.getBoundingClientRect();
      cx = pan.cx - (e.clientX - pan.x) / r.width / k; cy = pan.cy - (e.clientY - pan.y) / r.height / k;
      apply();
    }
  });
  const up = e => {
    pts.delete(e.pointerId);
    if (pts.size < 2) pinch = null;
    if (!pts.size) pan = null;
    if (e.type === 'pointerup' && pts.size === 0) {
      const now = Date.now();
      if (now - lastTap < 320) { const [fx, fy] = at(e); zoomTo(k > 1.01 ? 1 : 2.5, fx, fy); lastTap = 0; } else lastTap = now;
    }
  };
  wrap.addEventListener('pointerup', up);
  wrap.addEventListener('pointercancel', up);
  wrap.addEventListener('wheel', e => {             // a trackpad pinch arrives as ctrl + wheel
    if (!e.ctrlKey) return;
    e.preventDefault(); const [fx, fy] = at(e); zoomTo(k * (e.deltaY < 0 ? 1.15 : 1 / 1.15), fx, fy);
  }, { passive: false });
}

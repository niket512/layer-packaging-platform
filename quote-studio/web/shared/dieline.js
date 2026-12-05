// Draws the backend's dieline geometry: cut lines solid, crease lines dashed, panel labels, overall size.
import { svg, el, num } from './util.js';

export function renderDieline(host, geo) {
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
  s.append(svg('text', { x: w / 2, y: dy - fs * 0.5, 'font-size': fs, class: 'dimtext', 'text-anchor': 'middle' }, `${Math.round(w)} mm`));
  s.append(svg('line', { x1: dx, y1: 0, x2: dx, y2: h, class: 'dim', 'vector-effect': 'non-scaling-stroke' }));
  s.append(svg('text', { x: dx - fs * 0.5, y: h / 2, 'font-size': fs, class: 'dimtext', 'text-anchor': 'middle',
    transform: `rotate(-90 ${dx - fs * 0.5} ${h / 2})` }, `${Math.round(h)} mm`));
  host.append(s);
}

export function dielineStats(geo, layout) {
  if (!geo) return el('div');
  const rows = [
    ['Blank', `${Math.round(geo.blank_mm[0])} × ${Math.round(geo.blank_mm[1])} mm`],
    ['Outside size', geo.outer_mm.map(Math.round).join(' × ') + ' mm'],
    ['Cut rule', `${geo.cut_m} m`],
    ['Crease rule', `${geo.crease_m} m`],
    ...(geo.perf_m ? [['Perforation rule', `${geo.perf_m} m`]] : []),
    ...(geo.cutouts ? [['Cut-outs', `${geo.cutouts} a box`]] : []),
    ['Factory joints', geo.lock_bottom ? 'Side seam + lock bottom' : geo.joints ? `${geo.joints} glued, stitched or taped` : 'None'],
    ['Board in the box', `${geo.net_m2} m²`],
  ];
  if (layout) rows.push(['Sheet', `${layout.ups} up on ${Math.round(layout.sheet_mm[0])} × ${Math.round(layout.sheet_mm[1])} mm` +
    (layout.standard_sheet_in ? ` (${layout.standard_sheet_in.join(' × ')} in)` : '')]);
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

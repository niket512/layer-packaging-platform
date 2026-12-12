// Dependency-free 3D box viewer in SVG: orthographic projection, drag to rotate, shading,
// style details (tape, lid edge, tuck line) and a logo mapped onto the lid with an affine transform.
import { svg, lenNum, lenUnit } from './util.js';

const TINT = { kraft: '#C9A06C', golden: '#DDBB78', white: '#F2F0EA', duplex: '#F2F0EA', card: '#F2F0EA' };
const OPEN_TOP = new Set(['hsc', 'tray']);
const WINDOW_FACE = { mailer: 'top', telescope: 'top', tray: 'front' };

function hexToRgb(h) {
  const m = /^#?([0-9a-f]{6})$/i.exec(h || '');
  if (!m) return [201, 160, 108];
  const n = parseInt(m[1], 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
const shade = (rgb, k) => `rgb(${rgb.map(c => Math.max(0, Math.min(255, Math.round(c * k)))).join(',')})`;

const PRINT_DEFAULT = '#2D4F7C';
// Board edge (optional state: caliper mm, flute): wave pitch in mm and how double walls split
const FLUTE_PITCH = { F: 2.4, E: 3.2, B: 6.5, C: 7.9, A: 8.7 };
const FLUTE_CAL = { F: 1.0, E: 1.5, B: 3.0, C: 4.0, A: 4.8 };           // stands in for a full-colour design until the brand picks a colour
const REF_MM = 200;                          // boxes smaller than this draw smaller, so size changes are visible

export function createBoxViewer(host, { interactive = true, autoRotate = true, labels = false, toScale = false } = {}) {
  const root = svg('svg', { class: 'box3d', viewBox: '-1 -1 2 2', role: 'img', 'aria-label': 'Box preview' });
  host.append(root);
  let st = { style: 'mailer', dims: [300, 220, 90], colour: 'kraft', logo: null, look: 'none', finish: 'none', ghost: false };
  const fid = 'soft' + Math.random().toString(36).slice(2, 8);
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const touch = matchMedia('(pointer: coarse)').matches;     // phones: no auto-spin (battery, and it fights the thumb)
  let yaw = -0.62, pitch = 0.52, spinning = autoRotate && !touch && !reduced, raf = 0, last = 0;
  // rendered width, cached (a layout read per frame was the cost on low-end Android); the loop pauses while hidden
  let pxW = 0, visible = true;
  const ro = typeof ResizeObserver === 'function' ? new ResizeObserver(() => { const w = root.getBoundingClientRect().width; if (w && Math.abs(w - pxW) > 0.5) { pxW = w; draw(); } }) : null;
  ro?.observe(root);
  const io = typeof IntersectionObserver === 'function' ? new IntersectionObserver(([e]) => {
    visible = e.isIntersecting;
    if (visible && spinning && !raf) { last = 0; raf = requestAnimationFrame(tick); }
  }) : null;
  io?.observe(root);

  function rot([x, y, z]) {
    const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
    const x1 = x * cy + z * sy, z1 = -x * sy + z * cy;
    return [x1, y * cp - z1 * sp, y * sp + z1 * cp];
  }
  const P = p => { const r = rot(p); return [r[0], -r[1], r[2]]; };

  function draw() {
    const [L, W, H] = st.dims;
    const cy = H / 2;
    const V = (x, y, z) => [x, y - cy, z];
    const hl = L / 2, hw = W / 2;
    const faces = {
      top: { pts: [V(-hl, H, -hw), V(hl, H, -hw), V(hl, H, hw), V(-hl, H, hw)], n: [0, 1, 0], u: L, v: W },
      bottom: { pts: [V(-hl, 0, hw), V(hl, 0, hw), V(hl, 0, -hw), V(-hl, 0, -hw)], n: [0, -1, 0], u: L, v: W },
      front: { pts: [V(-hl, H, hw), V(hl, H, hw), V(hl, 0, hw), V(-hl, 0, hw)], n: [0, 0, 1], u: L, v: H },
      back: { pts: [V(hl, H, -hw), V(-hl, H, -hw), V(-hl, 0, -hw), V(hl, 0, -hw)], n: [0, 0, -1], u: L, v: H },
      right: { pts: [V(hl, H, hw), V(hl, H, -hw), V(hl, 0, -hw), V(hl, 0, hw)], n: [1, 0, 0], u: W, v: H },
      left: { pts: [V(-hl, H, -hw), V(-hl, H, hw), V(-hl, 0, hw), V(-hl, 0, -hw)], n: [-1, 0, 0], u: W, v: H },
    };
    const fit = 0.5 * Math.hypot(L, W, H) * 1.12;
    const r = toScale ? Math.max(fit * (labels ? 1.18 : 1), REF_MM) : fit;
    root.setAttribute('viewBox', `${-r} ${-r} ${2 * r} ${2 * r}`);
    root.replaceChildren();

    const base = st.colour && st.colour.startsWith('#') ? hexToRgb(st.colour) : hexToRgb(TINT[st.colour] || TINT.kraft);
    const gloss = !st.ghost && ['gloss_lam', 'uv', 'spot_uv', 'varnish'].includes(st.finish);
    const gid = fid + 'g';
    if (gloss) root.append(svg('defs', {}, svg('linearGradient', { id: gid, x1: 0, y1: 0, x2: 1, y2: 1 },
      svg('stop', { offset: '0%', 'stop-color': '#fff', 'stop-opacity': 0 }), svg('stop', { offset: '45%', 'stop-color': '#fff', 'stop-opacity': 0.28 }),
      svg('stop', { offset: '60%', 'stop-color': '#fff', 'stop-opacity': 0 }))));
    const edge = shade(base, 0.55);
    const board = st.caliper > 0;                     // opt-in: board edge band and kraft inside faces
    const kraftIn = hexToRgb(TINT.kraft);
    const px = (pxW || root.getBoundingClientRect().width || 400) / (2 * r);     // screen px per mm
    const light = [-0.35, 0.78, 0.52];
    const ln = Math.hypot(...light);

    // soft floor shadow: an ellipse under the box's footprint
    const foot = faces.bottom.pts.map(P);
    const fx = foot.reduce((t, p) => t + p[0], 0) / 4, fy = Math.max(...foot.map(p => p[1]));
    const fw = (Math.max(...foot.map(p => p[0])) - Math.min(...foot.map(p => p[0]))) * 0.62;
    root.append(svg('defs', {}, svg('radialGradient', { id: fid }, svg('stop', { offset: '0%', 'stop-color': '#141828', 'stop-opacity': 0.22 }),
      svg('stop', { offset: '100%', 'stop-color': '#141828', 'stop-opacity': 0 }))));
    root.append(svg('ellipse', { cx: fx, cy: fy - fw * 0.06, rx: fw, ry: fw * 0.2, fill: `url(#${fid})` }));

    const vis = [];
    for (const [name, f] of Object.entries(faces)) {
      const n = rot(f.n);
      if (n[2] <= 1e-3) continue;
      const pts = f.pts.map(P);
      const depth = pts.reduce((a, p) => a + p[2], 0) / 4;
      const lit = 0.8 + 0.26 * Math.max(0, (n[0] * light[0] + n[1] * light[1] + n[2] * light[2]) / ln);
      vis.push({ name, f, pts, depth, lit });
    }
    vis.sort((a, b) => a.depth - b.depth);
    for (const v of vis) {
      const g = svg('g', {});
      const inside = (v.name === 'top' && OPEN_TOP.has(st.style)) ||
        ((v.name === 'left' || v.name === 'right') && st.style === 'sleeve');
      g.append(svg('polygon', { points: v.pts.map(p => `${p[0]},${p[1]}`).join(' '),
        fill: inside && board ? shade(kraftIn, 0.66) : shade(base, inside ? 0.42 : v.lit),
        stroke: edge, 'stroke-width': 1.2, 'vector-effect': 'non-scaling-stroke', 'stroke-linejoin': 'round' }));
      const [a, b, , d] = v.pts;
      const m = `matrix(${(b[0] - a[0]) / v.f.u} ${(b[1] - a[1]) / v.f.u} ${(d[0] - a[0]) / v.f.v} ${(d[1] - a[1]) / v.f.v} ${a[0]} ${a[1]})`;
      const local = svg('g', { transform: m });
      details(local, v.name, v.f.u, v.f.v, base, v.lit);
      if (board && !st.ghost) edgeBand(local, v.name, v.f.u, v.f.v, inside, px);
      g.append(local);
      if (gloss && !inside) g.append(svg('polygon', { points: v.pts.map(p => `${p[0]},${p[1]}`).join(' '), fill: `url(#${gid})` }));
      root.append(g);
    }
    if (labels && !st.ghost && !st.hideLabels) dimLabels(V, L, W, H, hl, hw, px);   // hideLabels: the size is our guess
  }

  // Sizes on three edges, placed on the edges nearest the viewer so they never sit behind the box. Labels are a
  // fixed 12 px on screen (never scaled with the box); a label is dropped when its edge is shorter than the label.
  function dimLabels(V, L, W, H, hl, hw, px) {
    const c = [V(-hl, 0, -hw), V(hl, 0, -hw), V(hl, 0, hw), V(-hl, 0, hw)];
    const top = c.map(([x, , z]) => V(x, H, z));
    const p = c.map(P), pt = top.map(P);
    const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
    const centre = P(V(0, H / 2, 0));
    const lowest = pairs => pairs.sort((a, b) => (mid(p[b[0]], p[b[1]])[1]) - (mid(p[a[0]], p[a[1]])[1]))[0];
    const lE = lowest([[0, 1], [3, 2]]), wE = lowest([[1, 2], [0, 3]]);
    const hi = [0, 1, 2, 3].sort((a, b) => p[a][0] - p[b][0])[0];          // left silhouette edge
    const fs = 12 / px, cm = mm => `${lenNum(mm)} ${lenUnit()}`;   // inches for brands (founder, Dec); the factory's own unit
    const put = (a, b, text) => {
      if (Math.hypot(b[0] - a[0], b[1] - a[1]) * px < text.length * 7 + 8) return;    // too short for its label
      const m = mid(a, b), dx = m[0] - centre[0], dy = m[1] - centre[1], d = Math.hypot(dx, dy) || 1;
      const off = fs * 1.3;
      root.append(svg('line', { x1: a[0] + dx / d * off * 0.45, y1: a[1] + dy / d * off * 0.45, x2: b[0] + dx / d * off * 0.45,
        y2: b[1] + dy / d * off * 0.45, class: 'dimline', 'vector-effect': 'non-scaling-stroke' }));
      root.append(svg('text', { x: m[0] + dx / d * off, y: m[1] + dy / d * off + fs * 0.35, 'font-size': fs, 'text-anchor': 'middle',
        class: 'dimlabel' }, text));
    };
    const [lL, lW, lH] = st.labelDims || [L, W, H];          // label the inside size the brand thinks in
    put(p[lE[0]], p[lE[1]], cm(lL));
    put(p[wE[0]], p[wE[1]], cm(lW));
    put(p[hi], pt[hi], cm(lH));
  }

  // Cut board edges seen on open edges: a band `caliper` mm thick (at least 2 px) with the flute's wave.
  function edgeBand(g, face, u, v, inside, px) {
    const t = Math.max(st.caliper, 2 / px);
    const k = hexToRgb(TINT.kraft);
    const fill = shade(k, 1.08), wave = shade(k, 0.62), liner = shade(k, 0.8);
    const flutes = String(st.flute || '').split('').filter(f => FLUTE_PITCH[f]);
    const waves = (x0, y0, w, h) => {                 // one wave per single wall, stacked; skipped when too small
      if (h * px < 4 || !flutes.length) return;
      const tot = flutes.reduce((a, f) => a + FLUTE_CAL[f], 0);
      let y = y0;
      for (const f of flutes) {
        const seg = h * FLUTE_CAL[f] / tot, p = FLUTE_PITCH[f], a = seg * 0.36, mid = y + seg / 2;
        let d = `M ${x0} ${mid} q ${p / 4} ${-a * 2} ${p / 2} 0`;
        for (let x = x0 + p / 2; x < x0 + w - p / 2; x += p / 2) d += ` t ${p / 2} 0`;
        g.append(svg('path', { d, fill: 'none', stroke: wave, 'stroke-width': Math.max(0.6, Math.min(1.2, seg * px * 0.18)),
          'vector-effect': 'non-scaling-stroke' }));
        y += seg;
      }
    };
    const band = (x, y, w, h) => {
      g.append(svg('rect', { x, y, width: w, height: h, fill, stroke: liner, 'stroke-width': 0.8, 'vector-effect': 'non-scaling-stroke' }));
      waves(x, y, w, h);
    };
    const rim = (w, h) => {                            // open face: a ring of board around the opening
      g.append(svg('path', { d: `M0 0H${w}V${h}H0Z M${t} ${t}V${h - t}H${w - t}V${t}Z`, fill, 'fill-rule': 'evenodd',
        stroke: liner, 'stroke-width': 0.8, 'vector-effect': 'non-scaling-stroke' }));
    };
    if (inside) { rim(u, v); return; }
    if (st.style === 'mailer' && face === 'front') band(0, 0, u, t);
    else if (st.style === 'telescope' && face !== 'top' && face !== 'bottom') {
      const lid = Math.max(30, Math.min(st.dims[2] * 0.4, 80));
      band(0, lid - t, u, t);
    } else if (OPEN_TOP.has(st.style) && face !== 'top' && face !== 'bottom') band(0, 0, u, t);
  }

  function details(g, face, u, v, base, lit) {
    const line = (x1, y1, x2, y2, c = shade(base, lit * 0.6), w = 1.2) => g.append(svg('line',
      { x1, y1, x2, y2, stroke: c, 'stroke-width': w, 'vector-effect': 'non-scaling-stroke' }));
    const tape = 'rgba(234,222,196,.85)';
    if (st.style === 'rsc' || st.style === 'fol') {
      if (face === 'top') {
        line(0, v / 2, u, v / 2);
        g.append(svg('rect', { x: 0, y: v / 2 - Math.min(24, v * 0.12), width: u, height: Math.min(48, v * 0.24), fill: tape }));
      }
      if (face === 'right' || face === 'left') {
        const tw = Math.min(48, u * 0.24);
        g.append(svg('rect', { x: u / 2 - tw / 2, y: 0, width: tw, height: Math.min(70, v * 0.45), fill: tape }));
      }
    } else if (st.style === 'mailer') {
      if (face === 'front') {
        line(0, 3, u, 3);
        g.append(svg('path', { d: `M ${u / 2 - 16} 3 A 16 12 0 0 0 ${u / 2 + 16} 3`, fill: shade(base, lit * 0.8),
          stroke: shade(base, lit * 0.6), 'stroke-width': 1, 'vector-effect': 'non-scaling-stroke' }));
      }
      if (face === 'right' || face === 'left') line(0, 3, u, 3);
    } else if (st.style === 'tuck_end' || st.style === 'crash_lock') {
      if (face === 'top') line(0, v - 4, u, v - 4);
      if (face === 'front') {                    // the tuck lid's edge and its thumb notch (NEO M1: the tuck must read)
        line(0, 2, u, 2);
        const r = Math.min(u * 0.13, v * 0.12, 10);
        g.append(svg('path', { d: `M ${u / 2 - r} 0 A ${r} ${r} 0 0 0 ${u / 2 + r} 0 Z`, fill: shade(base, lit * 0.45),
          stroke: shade(base, lit * 0.6), 'stroke-width': 1, 'vector-effect': 'non-scaling-stroke' }));
      }
    } else if (st.style === 'telescope') {
      const lid = Math.max(30, Math.min(st.dims[2] * 0.4, 80));
      if (face !== 'top' && face !== 'bottom') line(0, lid, u, lid, shade(base, lit * 0.5), 1.4);
    } else if (st.style === 'hsc' && face === 'top') {
      line(0, 0, u, 0);
    }
    const feats = new Set(st.features || []);
    const side = face === 'left' || face === 'right';
    if (!st.ghost && feats.has('window') && face === (WINDOW_FACE[st.style] || 'front') &&
        !(face === 'top' && OPEN_TOP.has(st.style))) {
      g.append(svg('rect', { x: u * 0.25, y: v * 0.3, width: u * 0.5, height: v * 0.4, rx: 2, fill: '#BFE3F2', 'fill-opacity': 0.55,
        stroke: shade(base, lit * 0.5), 'stroke-width': 1, 'vector-effect': 'non-scaling-stroke' }));
    }
    if (!st.ghost && feats.has('handle_holes') && side && u > 110 && v > 70) {
      const w = Math.min(90, u * 0.5), h = 28, cy = Math.min(45, v * 0.25);
      g.append(svg('rect', { x: u / 2 - w / 2, y: cy - h / 2, width: w, height: h, rx: h / 2, fill: shade(base, 0.3) }));
    }
    if (!st.ghost && feats.has('vents') && side) {
      [0.3, 0.7].forEach(fx => g.append(svg('circle', { cx: u * fx, cy: v * 0.5, r: 8, fill: shade(base, 0.3) })));
    }
    if (!st.ghost && feats.has('tear_strip') && face !== 'top' && face !== 'bottom' && v > 60) {
      [22, 30].forEach(y => g.append(svg('line', { x1: 0, y1: y, x2: u, y2: y, stroke: shade(base, lit * 0.45), 'stroke-width': 1,
        'stroke-dasharray': '4 3', 'vector-effect': 'non-scaling-stroke' })));
    }
    if (face === 'top' && !st.ghost && !OPEN_TOP.has(st.style)) {
      const box = { x: u * 0.18, y: v * 0.18, w: u * 0.64, h: v * 0.64 };
      if (st.logo) {
        g.append(svg('image', { href: st.logo, x: box.x, y: box.y, width: box.w, height: box.h,
          preserveAspectRatio: 'xMidYMid meet' }));
      } else if (st.look && st.look !== 'none') {
        const full = st.look === 'full';
        const fs = Math.min(u, v) * (full ? 0.11 : 0.13);
        g.append(svg('text', { x: u / 2, y: v / 2 + fs * 0.35, 'text-anchor': 'middle', 'font-size': fs,
          'font-weight': 700, fill: full ? '#fff' : shade(base, lit * 0.45), opacity: full ? 0.9 : 0.55, 'font-family': 'inherit' },
          full ? 'YOUR DESIGN' : 'YOUR LOGO'));
      }
    }
    if (st.look === 'full' && !st.ghost && face !== 'top' && face !== 'bottom') {      // printed all over: a band and a mark
      g.append(svg('rect', { x: 0, y: v * 0.68, width: u, height: v * 0.14, fill: '#fff', 'fill-opacity': 0.22 }));
      if (u > 60 && v > 40) g.append(svg('circle', { cx: u / 2, cy: v * 0.38, r: Math.min(u, v) * 0.12, fill: '#fff', 'fill-opacity': 0.3 }));
    } else if (st.look === 'logo' && !st.ghost && face === 'front' && v > 50 && u > 80) {   // small logo on the front
      const fs = Math.min(u, v) * 0.1;
      if (st.logo) g.append(svg('image', { href: st.logo, x: u * 0.35, y: v * 0.35, width: u * 0.3, height: v * 0.3, preserveAspectRatio: 'xMidYMid meet', opacity: 0.85 }));
      else g.append(svg('text', { x: u / 2, y: v / 2 + fs * 0.35, 'text-anchor': 'middle', 'font-size': fs, 'font-weight': 700,
        fill: shade(base, lit * 0.45), opacity: 0.45, 'font-family': 'inherit' }, 'LOGO'));
    }
  }

  function tick(t) {
    raf = 0;
    if (!root.isConnected && last) { io?.disconnect(); ro?.disconnect(); return; }   // viewer left the page
    if (!spinning || reduced || !visible) return;              // stopped: the observer restarts it when shown
    raf = requestAnimationFrame(tick);
    const dt = last ? Math.min(50, t - last) : 16; last = t;
    yaw += dt * 0.00035;
    draw();
  }

  if (interactive) {
    // pan-y: a vertical swipe scrolls the page, a sideways drag turns the box; pitch follows a mouse only
    let drag = null, queued = 0;
    root.style.touchAction = 'pan-y';
    const redraw = () => { if (!queued) queued = requestAnimationFrame(() => { queued = 0; draw(); }); };   // one draw per frame
    root.addEventListener('pointerdown', e => { drag = { x: e.clientX, y: e.clientY, mouse: e.pointerType === 'mouse' }; spinning = false; root.setPointerCapture(e.pointerId); });
    root.addEventListener('pointermove', e => {
      if (!drag) return;
      yaw += (e.clientX - drag.x) * 0.012;
      if (drag.mouse) pitch = Math.max(-0.15, Math.min(1.35, pitch + (e.clientY - drag.y) * 0.01));
      drag.x = e.clientX; drag.y = e.clientY;
      redraw();
    });
    const end = () => { drag = null; };
    root.addEventListener('pointerup', end);
    root.addEventListener('pointercancel', end);
  }
  if (spinning) raf = requestAnimationFrame(tick);
  draw();

  return {
    set(next) { st = { ...st, ...next }; draw(); },
    view(y, p) { yaw = y; pitch = p; spinning = false; draw(); },
    spin(on) { spinning = on && !reduced; if (spinning && !raf) raf = requestAnimationFrame(tick); },
    destroy() { cancelAnimationFrame(raf); io?.disconnect(); ro?.disconnect(); root.remove(); },
  };
}

// Static thumbnail for option cards
export { PRINT_DEFAULT };

export function boxIcon(style, colour = 'kraft') {
  const host = document.createElement('div');
  host.className = 'box-icon';
  const v = createBoxViewer(host, { interactive: false, autoRotate: false });
  const dims = { mailer: [300, 220, 80], rsc: [300, 220, 200], tuck_end: [160, 90, 230], crash_lock: [170, 100, 220],
    hsc: [300, 220, 180], fol: [300, 220, 200], telescope: [280, 220, 140], tray: [300, 220, 70],
    sleeve: [260, 180, 70] }[style] || [300, 220, 90];
  v.set({ style, dims, colour, ghost: true });
  return host;
}

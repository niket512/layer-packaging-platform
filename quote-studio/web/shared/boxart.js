// Our own box illustrations (no FEFCO artwork): every design is built from hinged panels in 3D
// (walls, flaps, lids, tucks), projected orthographically and drawn painter's-style as SVG.
// One recipe per construction family, with parameters, so ~80 catalogue designs share ~12 recipes.
import { svg } from './util.js';

// ------------------------------------------------------------------ vector maths
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const lerp = (a, b, t) => add(a, mul(sub(b, a), t));
const D2R = Math.PI / 180;
const UP = [0, 1, 0];

// A panel: base edge a→b, forward direction f (unit), outside normal n (unit), length len.
// shape: polygon in local (u along a→b 0..1, v along f 0..1); default rectangle.
function P(a, b, f, n, len, opts = {}) {
  return { a, b, f, n, len, shape: opts.shape || [[0, 0], [1, 0], [1, 1], [0, 1]], kind: opts.kind || 'board',
           decals: opts.decals || [], tone: opts.tone || null, face: opts.face || null };
}
const at = (p, u, v) => add(add(p.a, mul(sub(p.b, p.a), u)), mul(p.f, v * p.len));
// child panel hinged on the far edge (v = 1) of p, folded by ang degrees towards p's inside (−n).
// u0/u1 trim the hinge along the edge (0..1); ang 0 = straight on, 90 = folded square inwards.
function child(p, len, ang, opts = {}) {
  const r = ang * D2R, c = Math.cos(r), s = Math.sin(r);
  const f = add(mul(p.f, c), mul(p.n, -s));
  const n = add(mul(p.n, c), mul(p.f, s));
  const u0 = opts.u0 ?? 0, u1 = opts.u1 ?? 1;
  return P(at(p, u0, 1), at(p, u1, 1), f, n, len, opts);
}
// child panel hinged on a side edge (u = 0 or 1) of p — dust flaps, lid side walls
function side(p, which, len, ang, opts = {}) {
  // edge runs along f; new forward points away from the panel along ±(b−a)
  const e = sub(p.b, p.a), el = Math.hypot(...e), out = mul(e, (which === 'right' ? 1 : -1) / el);
  const r = ang * D2R, c = Math.cos(r), s = Math.sin(r);
  const f = add(mul(out, c), mul(p.n, -s));
  const n = add(mul(p.n, c), mul(out, s));
  const v0 = opts.v0 ?? 0, v1 = opts.v1 ?? 1;
  const A = which === 'right' ? at(p, 1, v1) : at(p, 0, v0), B = which === 'right' ? at(p, 1, v0) : at(p, 0, v1);
  return P(A, B, f, n, len, opts);
}

// ------------------------------------------------------------------ primitives
// open-top body: bottom + four walls; returns walls by name. Origin x∈[0,L], z∈[0,W], y∈[0,H].
function body(L, W, H, o = [0, 0, 0], opts = {}) {
  const c = (x, y, z) => add(o, [x, y, z]);
  const walls = {
    front: P(c(0, 0, W), c(L, 0, W), UP, [0, 0, 1], H, { decals: opts.frontDecals, face: 'front' }),
    back: P(c(L, 0, 0), c(0, 0, 0), UP, [0, 0, -1], H),
    right: P(c(L, 0, W), c(L, 0, 0), UP, [1, 0, 0], H, { decals: opts.sideDecals }),
    left: P(c(0, 0, 0), c(0, 0, W), UP, [-1, 0, 0], H, { decals: opts.sideDecals }),
  };
  if (opts.frontH) walls.front = P(c(0, 0, W), c(L, 0, W), UP, [0, 0, 1], opts.frontH, { shape: opts.frontShape });
  const bottom = P(c(0, 0, 0), c(L, 0, 0), [0, 0, 1], [0, -1, 0], W);
  return { walls, bottom, list: [bottom, ...Object.values(walls)] };
}
const shut = (L, W, H, o, decals) => {           // closed box: body + flat top
  const b = body(L, W, H, o);
  const top = P(add(o, [0, H, W]), add(o, [L, H, W]), [0, 0, -1], UP, W, { decals, face: 'top' });
  return [...b.list, top];
};
const stadium = (cu, cv, w, h) => {               // handle hole outline in uv
  const pts = [], r = h / 2;
  for (let i = 0; i <= 8; i++) { const t = -Math.PI / 2 + Math.PI * i / 8; pts.push([cu + w / 2 - r + Math.cos(t) * r * 0.5, cv + Math.sin(t) * r]); }
  for (let i = 0; i <= 8; i++) { const t = Math.PI / 2 + Math.PI * i / 8; pts.push([cu - w / 2 + r + Math.cos(t) * r * 0.5, cv + Math.sin(t) * r]); }
  return pts;
};
const HOLE = (cu = 0.5, cv = 0.75) => ({ type: 'hole', pts: stadium(cu, cv, 0.34, 0.12) });
const WIN = (u0, v0, u1, v1) => ({ type: 'window', pts: [[u0, v0], [u1, v0], [u1, v1], [u0, v1]] });
const LINE = (u0, v0, u1, v1, dash) => ({ type: 'line', pts: [[u0, v0], [u1, v1]], dash });
const TAPE = { type: 'tape', pts: [[0, 0.44], [1, 0.44], [1, 0.56], [0, 0.56]] };
const taper = (k = 0.18) => [[0, 0], [1, 0], [1 - k, 1], [k, 1]];          // dust flap / flap with chamfered corners
const roundTuck = [[0, 0], [1, 0], [1, 0.55], [0.9, 0.9], [0.7, 1], [0.3, 1], [0.1, 0.9], [0, 0.55]];

// ------------------------------------------------------------------ recipes
// each returns a list of panels for normalised dims (L, W, H) and parameters p
export const RECIPES = {
  // regular slotted family: flaps 'half' (RSC), 'full' (FOL), 'none' (HSC), 'overlap', 'centre' (0204 ends meet), 'lock'
  slotted(L, W, H, p) {
    const b = body(L, W, H, [0, 0, 0], { sideDecals: p.handle ? [HOLE()] : [] });
    const out = [...b.list];
    const mode = p.flaps || 'half';
    if (p.closed) {
      const top = P([0, H, W], [L, H, W], [0, 0, -1], UP, W, { face: 'top', decals: mode === 'none' ? [] : [mode === 'full' ? LINE(0.5, 0.06, 0.5, 0.94) : TAPE] });
      if (mode === 'full') top.decals.push(LINE(0, 0.06, 1, 0.06), LINE(0, 0.94, 1, 0.94));
      return mode === 'none' ? out : [...out, top];
    }
    if (mode === 'none') return out;
    const lw = mode === 'full' ? W * 0.98 : mode === 'overlap' ? W * 0.62 : W / 2;
    const ew = mode === 'centre' ? L / 2 : Math.min(W / 2, L / 2);
    const lo = p.flapAngle ?? -28;
    out.push(child(b.walls.front, lw, lo), child(b.walls.back, lw, lo + 6));
    out.push(child(b.walls.left, ew, lo - 10, { shape: taper(0.06) }), child(b.walls.right, ew, lo - 4, { shape: taper(0.06) }));
    return out;
  },
  // die-cut mailer with lid hinged on the back: tuck front (0427), 'lock' tabs, 'plain' lid; ears = dust flaps
  mailer(L, W, H, p) {
    const b = body(L, W, H, [0, 0, 0], { frontDecals: p.frontLock ? [LINE(0.3, 0.92, 0.42, 0.92), LINE(0.58, 0.92, 0.7, 0.92)] : [] });
    const out = [...b.list];
    if (p.ears !== false && !p.closed) {          // inner dust flaps folded up at the ends
      out.push(child(b.walls.left, W * 0.42, 10, { shape: taper(0.25), u0: 0.08, u1: 0.92 }));
      out.push(child(b.walls.right, W * 0.42, 14, { shape: taper(0.25), u0: 0.08, u1: 0.92 }));
    }
    const open = p.closed ? 90 : (p.lidAngle ?? -22);
    const lid = child(b.walls.back, W, open, { face: 'top', decals: p.window ? [WIN(0.3, 0.3, 0.7, 0.7)] : [] });
    out.push(lid);
    if (p.lid !== 'plain' && !p.closed) {
      const tuck = child(lid, H * (p.tuckDepth || 0.9), p.closed ? 90 : 70, { shape: p.lid === 'lock' ? taper(0.1) : roundTuck, u0: 0.02, u1: 0.98 });
      out.push(tuck);
      if (p.lidEars !== false && !p.closed) {
        out.push(side(lid, 'left', H * 0.8, 80, { shape: taper(0.3), v0: 0.08, v1: 0.92 }));
        out.push(side(lid, 'right', H * 0.8, 80, { shape: taper(0.3), v0: 0.08, v1: 0.92 }));
      }
    }
    return out;
  },
  // straight / reverse tuck carton, or crash-lock bottom; tall by default
  carton(L, W, H, p) {
    const b = body(L, W, H, [0, 0, 0], { frontDecals: p.window ? [WIN(0.22, 0.3, 0.78, 0.72)] : [] });
    const out = [b.walls.front, b.walls.back, b.walls.left, b.walls.right];
    const bot = P([0, 0, 0], [L, 0, 0], [0, 0, 1], [0, -1, 0], W, { decals: p.bottom === 'crash' ? [LINE(0, 0, 1, 1), LINE(1, 0, 0, 1)] : [] });
    out.push(bot);
    const lid = child(b.walls.back, W, p.closed ? 90 : -20, { face: 'top' });
    out.push(lid);
    if (!p.closed) {
      out.push(child(lid, Math.min(W * 0.5, H * 0.3), 60, { shape: roundTuck, u0: 0.03, u1: 0.97 }));
      out.push(child(b.walls.left, W * 0.55, -10, { shape: taper(0.35) }));
      out.push(child(b.walls.right, W * 0.55, 0, { shape: taper(0.35) }));
    }
    if (p.hanger) {
      const tab = child(b.walls.back, H * 0.35, 0, { shape: [[0.2, 0], [0.8, 0], [0.8, 0.7], [0.65, 1], [0.35, 1], [0.2, 0.7]],
                                                    decals: [{ type: 'hole', pts: stadium(0.5, 0.55, 0.3, 0.2) }] });
      if (p.closed) out.push(tab);
    }
    return out;
  },
  // lid and base: full or partial depth lid lifted off; 'hinged' keeps lid attached at the back
  telescope(L, W, H, p) {
    const out = [];
    const t = 0.04 * Math.max(L, W);
    const base = body(L, W, H, [0, 0, 0], { sideDecals: p.handle ? [HOLE(0.5, 0.6)] : [] });
    out.push(...base.list);
    const lh = H * (p.lidDepth || 0.35);
    const lift = p.closed ? H + t * 0.3 : H + Math.max(lh * 1.6, H * 0.55);
    const lo = [-t / 2, lift - lh, -t / 2];
    const lid = body(L + t, W + t, lh, lo);
    // lid is an upside-down tray: walls + top
    const top = P(add(lo, [0, lh, W + t]), add(lo, [L + t, lh, W + t]), [0, 0, -1], UP, W + t, { face: 'top', decals: p.window ? [WIN(0.25, 0.25, 0.75, 0.75)] : [] });
    out.push(...Object.values(lid.walls), top);
    return out;
  },
  // low tray, optional cut-down front (display), corner style, handles on ends
  tray(L, W, H, p) {
    const fh = p.display ? H * 0.45 : null;
    const b = body(L, W, H, [0, 0, 0], { frontH: fh, sideDecals: p.handle ? [HOLE(0.5, 0.6)] : [],
      frontShape: p.display ? [[0, 0], [1, 0], [1, 1], [0, 1]] : undefined });
    const out = [...b.list];
    if (p.display) {                               // sloped side walls down to the front lip
      out.splice(out.indexOf(b.walls.left), 1, P([0, 0, 0], [0, 0, W], UP, [-1, 0, 0], H, { shape: [[0, 0], [1, 0], [1, 0.45], [0.55, 1], [0, 1]] }));
      out.splice(out.indexOf(b.walls.right), 1, P([L, 0, W], [L, 0, 0], UP, [1, 0, 0], H, { shape: [[0, 0], [1, 0], [1, 1], [0.45, 1], [0, 0.45]] }));
    }
    if (p.lid) out.push(child(b.walls.back, W, p.closed ? 90 : -15, { face: 'top' }));
    if (p.rim) for (const w of [b.walls.front, b.walls.back]) out.push(child(w, Math.min(W, L) * 0.12, 90));
    return out;
  },
  // sleeve (tube) with optional drawer tray slid half out
  sleeve(L, W, H, p) {
    const out = [];
    const c = (x, y, z) => [x, y, z];
    out.push(P(c(0, 0, W), c(L, 0, W), UP, [0, 0, 1], H, { decals: p.window ? [WIN(0.25, 0.25, 0.75, 0.75)] : [] }));
    out.push(P(c(L, 0, 0), c(0, 0, 0), UP, [0, 0, -1], H));
    out.push(P(c(0, H, W), c(L, H, W), [0, 0, -1], UP, W, { face: 'top' }));
    out.push(P(c(0, 0, 0), c(L, 0, 0), [0, 0, 1], [0, -1, 0], W));
    if (p.drawer) {
      const d = 0.06 * Math.min(W, H), ox = L * 0.55;
      const tr = body(L - d, W - d, H - d, [ox, d / 2, d / 2], { sideDecals: [] });
      out.push(...tr.list);
      if (p.pull) out.push(P([ox + L - d, d / 2 + (H - d) * 0.35, d / 2 + (W - d) * 0.3], [ox + L - d, d / 2 + (H - d) * 0.35, d / 2 + (W - d) * 0.7], [1, 0, 0], [0, 1, 0], L * 0.08, { kind: 'ribbon' }));
    }
    return out;
  },
  // wrap-around / folder: book-style, one piece wraps the product (open showing the flap)
  folder(L, W, H, p) {
    const base = P([0, 0, 0], [L, 0, 0], [0, 0, 1], [0, -1, 0], W);
    const back = P([L, 0, 0], [0, 0, 0], UP, [0, 0, -1], H);
    const out = [base, back];
    const f = P([0, 0, W], [L, 0, W], UP, [0, 0, 1], H * (p.lowFront ? 0.4 : 1));
    out.push(f);
    out.push(P([0, 0, 0], [0, 0, W], UP, [-1, 0, 0], H * 0.6, { shape: taper(0.2) }));
    out.push(P([L, 0, W], [L, 0, 0], UP, [1, 0, 0], H * 0.6, { shape: taper(0.2) }));
    const lid = child(back, W, p.closed ? 90 : -35, { face: 'top' });
    out.push(lid, child(lid, H, p.closed ? 90 : 40));
    return out;
  },
  // bliss / boxes with separate end panels (FEFCO 06xx): body wrap plus glued-in ends
  bliss(L, W, H, p) {
    const b = body(L, W, H);
    const out = [...b.list];
    for (const w of [b.walls.left, b.walls.right]) w.tone = 'end';
    out.push(child(b.walls.front, W / 2, -25), child(b.walls.back, W / 2, -20));
    return out;
  },
  // e-commerce envelope/book wrap — flat product
  wrap(L, W, H, p) {
    const out = shut(L, W, H, [0, 0, 0], [{ type: 'tape', pts: [[0.47, 0], [0.53, 0], [0.53, 1], [0.47, 1]] }]);
    out[2].decals = [LINE(0.5, 0, 0.5, 1, true)];
    if (p.tear) out[1].decals = [{ type: 'tape', pts: [[0, 0.6], [1, 0.6], [1, 0.68], [0, 0.68]] }];
    return out;
  },
  // closed shipper with a dashed tear strip and auto-bottom hint (e-commerce returnable)
  shipper(L, W, H, p) {
    const out = shut(L, W, H, [0, 0, 0], p.tape === false ? [] : [TAPE]);
    out[1].decals = p.tear ? [{ type: 'tape', pts: [[0, 0.7], [1, 0.7], [1, 0.76], [0, 0.76]] }] : [];
    if (p.handle) out[3].decals = [HOLE()];
    return out;
  },
  // inner fitments: partition grid, pad, die-cut holder
  // many-sided box (octagon 0476, hexagon 0730): walls around a regular polygon that fits L × W, flat sides
  // front and back; lid hinged on the back wall, open or shut
  prism(L, W, H, p) {
    const n = Math.max(5, p.sides || 8), cx = L / 2, cz = W / 2;
    const th0 = Math.PI / 2 + Math.PI / n;                         // a flat side faces the front
    const vs = Array.from({ length: n }, (_, k) => { const t = th0 - 2 * Math.PI * k / n; return [cx + cx * Math.cos(t), cz + cz * Math.sin(t)]; });
    const walls = vs.map((v, k) => {
      const w = vs[(k + 1) % n], ex = w[0] - v[0], ez = w[1] - v[1], el = Math.hypot(ex, ez);
      return P([v[0], 0, v[1]], [w[0], 0, w[1]], UP, [-ez / el, 0, ex / el], H, { face: k === 0 ? 'front' : null });
    });
    const poly = (z0, flip) => vs.map(([x, z]) => [x / L, flip ? (W - z) / W : z / W]);
    const out = [P([0, 0, 0], [L, 0, 0], [0, 0, 1], [0, -1, 0], W, { shape: poly(0, false) }), ...walls];
    if (p.closed) return [...out, P([0, H, W], [L, H, W], [0, 0, -1], UP, W, { shape: poly(0, true), face: 'top' })];
    // open: the lid swings up on the back wall's top edge
    const bi = walls.reduce((best, wl, k) => (wl.n[2] < walls[best].n[2] ? k : best), 0), back = walls[bi];
    const a = back.a, b = back.b, span = b[0] - a[0];
    const shape = vs.map(([x, z]) => [(x - a[0]) / span, (z - a[2]) / W]);
    out.push(child(back, W, p.lidAngle ?? -22, { shape, face: 'top' }));
    return out;
  },
  insert(L, W, H, p) {
    const out = [];
    const kind = p.kind || 'partition';
    if (kind === 'pad') {
      out.push(P([0, H * 0.06, W], [L, H * 0.06, W], [0, 0, -1], UP, W, { decals: (p.holes || []).map(([u, v]) => ({ type: 'hole', pts: circle(u, v, 0.09) })) }));
      out.push(P([0, 0, W], [L, 0, W], UP, [0, 0, 1], H * 0.06), P([L, 0, W], [L, 0, 0], UP, [1, 0, 0], H * 0.06));
      return out;
    }
    if (kind === 'holder') {
      const b = body(L, W, H * 0.5);
      const top = P([0, H * 0.5, W], [L, H * 0.5, W], [0, 0, -1], UP, W, { decals: [[0.3, 0.5], [0.7, 0.5]].map(([u, v]) => ({ type: 'hole', pts: circle(u, v, 0.14) })) });
      return [...b.list, top];
    }
    const [nx, nz] = p.cells || [3, 2];
    for (let i = 0; i <= nx; i++) out.push(P([L * i / nx, 0, W], [L * i / nx, 0, 0], UP, [1, 0, 0], H, { shape: i % nx === 0 ? undefined : undefined }));
    for (let j = 0; j <= nz; j++) out.push(P([0, 0, W * j / nz], [L, 0, W * j / nz], UP, [0, 0, 1], H));
    return out;
  },
};
const circle = (cu, cv, r) => Array.from({ length: 14 }, (_, i) => [cu + Math.cos(i / 14 * 2 * Math.PI) * r * 0.75, cv + Math.sin(i / 14 * 2 * Math.PI) * r]);

// ------------------------------------------------------------------ renderer
const COL = {
  kraft: { out: [233, 211, 178], in: [214, 178, 128], end: [222, 195, 155] },
  white: { out: [250, 248, 243], in: [224, 196, 152], end: [240, 236, 228] },
};
const rgb = (c, k = 1) => `rgb(${c.map(x => Math.max(0, Math.min(255, Math.round(x * k)))).join(',')})`;

// Draw a recipe into a new <svg>. art = {r: recipe, ...params}; dims = [L, W, H] in any unit.
const hexRgb = h => { const n = parseInt(h.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
function palette(colour) {
  if (typeof colour === 'string' && /^#[0-9a-f]{6}$/i.test(colour)) {        // printed full colour: brand colour outside, kraft inside
    const c = hexRgb(colour);
    return { out: c, in: COL.kraft.in, end: c.map(x => x * 0.92) };
  }
  return COL[colour] || COL.kraft;
}

// opts: yaw, pitch, colour ('kraft' | 'white' | '#hex'), stroke, sw (stroke weight; thicker for heavier board),
// logo (image url drawn on the top face when it is closed and level), title
export function drawBox(art, dims = [3, 2, 1.2], { yaw = -0.62, pitch = 0.5, colour = 'kraft', stroke = '#172036', sw = 1.1, title, logo = null, logoText = null, inside = null, finish = 'none' } = {}) {
  const [L0, W0, H0] = dims, m = Math.max(L0, W0, H0);
  const L = L0 / m * 10, W = W0 / m * 10, H = H0 / m * 10;
  const recipe = RECIPES[art?.r] || RECIPES.slotted;
  const panels = recipe(L, W, H, art || {});
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
  const ctr = [L / 2, H / 2, W / 2];
  const view = p => {                              // rotate about the centre; returns [x, y, depth]
    const q = sub(p, ctr);
    const x1 = q[0] * cy + q[2] * sy, z1 = -q[0] * sy + q[2] * cy;
    return [x1, -(q[1] * cp - z1 * sp), q[1] * sp + z1 * cp];
  };
  const camDir = (() => { const v = [0, 0, 1]; // camera looks along −depth; world vector to camera:
    return [sy * cp + 0, sp, cy * cp]; })();
  const toCam = n => {                              // rotate normal into view space and read its depth component
    const x1 = n[0] * cy + n[2] * sy, z1 = -n[0] * sy + n[2] * cy;
    return n[1] * sp + z1 * cp;
  };
  const pal = { ...palette(colour) };
  if (inside && /^#[0-9a-f]{6}$/i.test(inside)) pal.in = hexRgb(inside);      // printed inside
  const light = [-0.4, 0.8, 0.45];
  const items = panels.map(p => {
    const pts3 = p.shape.map(([u, v]) => at(p, u, v));
    const pv = pts3.map(view);
    const depth = pv.reduce((s, q) => s + q[2], 0) / pv.length;
    const facing = toCam(p.n);
    const outside = facing > 0;
    const base = p.kind === 'ribbon' ? [176, 52, 52] : p.tone === 'end' ? pal.end : outside ? pal.out : pal.in;
    const nn = outside ? p.n : mul(p.n, -1);
    const matte = finish === 'matte_lam' || finish === 'soft_touch';
    const lit = matte && outside ? 0.9 + 0.1 * Math.max(-0.4, dot(nn, light)) : 0.84 + 0.2 * Math.max(-0.4, dot(nn, light));
    return { p, pv, depth, outside, fill: rgb(base, lit) };
  }).sort((a, b) => a.depth - b.depth);

  let minx = Infinity, miny = Infinity, maxx = -Infinity, maxy = -Infinity;
  for (const it of items) for (const q of it.pv) { minx = Math.min(minx, q[0]); maxx = Math.max(maxx, q[0]); miny = Math.min(miny, q[1]); maxy = Math.max(maxy, q[1]); }
  const pad = 0.6, w = maxx - minx + 2 * pad, h = maxy - miny + 2 * pad;
  const root = svg('svg', { viewBox: `${(minx - pad).toFixed(2)} ${(miny - pad).toFixed(2)} ${w.toFixed(2)} ${h.toFixed(2)}`,
    class: 'boxart', role: 'img', 'aria-label': title || 'Box illustration' });
  if (title) root.append(svg('title', {}, title));
  // finish: gloss lamination = strong diagonal sheen, varnish = light sheen, matte = flatter light (above)
  const sheen = { gloss_lam: 0.5, varnish: 0.24, uv: 0.4 }[finish] || 0;
  const gid = 'sh' + Math.random().toString(36).slice(2, 8);
  if (sheen) root.append(svg('defs', {}, svg('linearGradient', { id: gid, gradientUnits: 'userSpaceOnUse',
      x1: minx, y1: miny, x2: maxx, y2: maxy },
    svg('stop', { offset: '0%', 'stop-color': '#fff', 'stop-opacity': 0 }),
    svg('stop', { offset: '38%', 'stop-color': '#fff', 'stop-opacity': 0 }),
    svg('stop', { offset: '50%', 'stop-color': '#fff', 'stop-opacity': sheen }),
    svg('stop', { offset: '62%', 'stop-color': '#fff', 'stop-opacity': 0 }),
    svg('stop', { offset: '100%', 'stop-color': '#fff', 'stop-opacity': sheen * 0.3 }))));
  const S = sw * Math.max(w, h) / 120;               // stroke scales with the drawing
  const pathOf = pts => 'M' + pts.map(q => `${q[0].toFixed(2)} ${q[1].toFixed(2)}`).join('L') + 'Z';
  // the logo goes on a closed, level lid; with the box open, on the front wall so the print still shows
  const lidItem = items.find(it => it.p.face === 'top' && it.outside && Math.abs(it.p.n[1]) > 0.98);
  const logoItem = (logo || logoText) ? (lidItem || items.find(it => it.p.face === 'front' && it.outside)) : null;
  for (const it of items) {
    root.append(svg('path', { d: pathOf(it.pv), fill: it.fill, stroke, 'stroke-width': S, 'stroke-linejoin': 'round' }));
    if (!it.outside) continue;
    if (sheen && it.p.kind === 'board') root.append(svg('path', { d: pathOf(it.pv), fill: `url(#${gid})`, stroke: 'none', 'pointer-events': 'none' }));
    for (const d of it.p.decals || []) {
      const pts = d.pts.map(([u, v]) => view(at(it.p, u, v)));
      if (d.type === 'hole') root.append(svg('path', { d: pathOf(pts), fill: rgb(pal.in, 0.55), stroke, 'stroke-width': S * 0.8 }));
      else if (d.type === 'window') root.append(svg('path', { d: pathOf(pts), fill: 'rgba(190,220,235,.75)', stroke, 'stroke-width': S * 0.8 }));
      else if (d.type === 'tape') root.append(svg('path', { d: pathOf(pts), fill: 'rgba(160,120,70,.35)', stroke: 'none' }));
      else if (d.type === 'line') root.append(svg('path', { d: `M${pts[0][0]} ${pts[0][1]}L${pts[1][0]} ${pts[1][1]}`, stroke, 'stroke-width': S * 0.7, 'stroke-dasharray': d.dash ? `${S * 3} ${S * 2}` : null, fill: 'none' }));
    }
    if (it === logoItem) {
      const pts3 = it.p.shape.map(([u, v]) => at(it.p, u, v));
      const xs = pts3.map(q => q[0]), ys = pts3.map(q => q[1]), zs = pts3.map(q => q[2]);
      const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
      let o, ex, ey;
      if (it === lidItem) {
        const y = ys[0], cz = (Math.min(...zs) + Math.max(...zs)) / 2;
        const h = 0.27 * Math.min(Math.max(...xs) - Math.min(...xs), Math.max(...zs) - Math.min(...zs));
        o = view([cx - h, y, cz - h]); ex = view([cx + h, y, cz - h]); ey = view([cx - h, y, cz + h]);
      } else {                                      // front wall: upright logo
        const z = zs[0] + 0.01, cyy = (Math.min(...ys) + Math.max(...ys)) / 2;
        const h = 0.36 * Math.min(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys));
        o = view([cx - h, cyy + h, z]); ex = view([cx + h, cyy + h, z]); ey = view([cx - h, cyy - h, z]);
      }
      const tf = `matrix(${ex[0] - o[0]} ${ex[1] - o[1]} ${ey[0] - o[0]} ${ey[1] - o[1]} ${o[0]} ${o[1]})`;
      if (logo) root.append(svg('image', { href: logo, x: 0, y: 0, width: 1, height: 1, preserveAspectRatio: 'xMidYMid meet', transform: tf }));
      else root.append(svg('text', { x: 0.5, y: 0.56, 'text-anchor': 'middle', 'font-size': 0.2, 'font-weight': 700, 'letter-spacing': 0.02,
        fill: (pal.out[0] * 0.3 + pal.out[1] * 0.59 + pal.out[2] * 0.11) < 120 ? 'rgba(255,255,255,.75)' : 'rgba(23,32,54,.35)', 'font-family': 'Bricolage Grotesque, system-ui, sans-serif', transform: tf }, logoText));
    }
  }
  return root;
}

// Interactive version for the detail view: drag to turn, optional open/closed toggle handled by caller.
export function boxArtViewer(host, art, dims, opts = {}) {
  let yaw = opts.yaw ?? -0.62, pitch = opts.pitch ?? 0.5, cur = { art, dims };
  const draw = () => { host.replaceChildren(drawBox(cur.art, cur.dims, { ...opts, yaw, pitch })); };
  let drag = null;
  host.addEventListener('pointerdown', e => { drag = [e.clientX, e.clientY, yaw, pitch]; host.setPointerCapture?.(e.pointerId); });
  host.addEventListener('pointermove', e => {
    if (!drag) return;
    yaw = drag[2] + (e.clientX - drag[0]) * 0.01;
    pitch = Math.max(-0.2, Math.min(1.3, drag[3] + (e.clientY - drag[1]) * 0.01));
    draw();
  });
  host.addEventListener('pointerup', () => { drag = null; });
  host.style.touchAction = 'none';
  draw();
  return { set(a, d, o) { cur = { art: a ?? cur.art, dims: d ?? cur.dims }; if (o) Object.assign(opts, o); draw(); } };
}

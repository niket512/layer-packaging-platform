// Our own box illustrations (no FEFCO artwork): every design is built from hinged panels in 3D
// (walls, flaps, lids, tucks), projected orthographically and drawn painter's-style as SVG.
// One recipe per construction family, with parameters, so ~80 catalogue designs share ~12 recipes.
import { svg, lenNum, lenUnit } from './util.js';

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
  if (opts.frontH) walls.front = P(c(0, 0, W), c(L, 0, W), UP, [0, 0, 1], opts.frontH, { shape: opts.frontShape, decals: opts.frontDecals });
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
const notch = (cu, cv, ru, rv) => {               // half disc cut down from an edge (thumb notch) in uv
  const pts = [];
  for (let i = 0; i <= 10; i++) { const t = Math.PI * i / 10; pts.push([cu + Math.cos(t) * ru, cv - Math.sin(t) * rv]); }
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
    const crash = p.bottom === 'crash';                                   // 0711: the V of the pre-glued lock bottom shows on the front
    const b = body(L, W, H, [0, 0, 0], { sideDecals: p.handle ? [HOLE()] : [], frontDecals: crash ? [LINE(0, 0, 0.5, 0.2), LINE(1, 0, 0.5, 0.2)] : [] });
    const out = [...b.list];
    if (crash && !p.closed) out.push(child(b.bottom, W * 0.5, -62, { shape: [[0, 0], [1, 0], [0.82, 1], [0.18, 1]], u0: 0.02, u1: 0.98 }));
    if (p.tuck) {                                                          // 0212 lid + tuck on top; 0210 the same at the bottom too
      const lid = child(b.walls.back, W, p.closed ? 90 : -25, { face: 'top' });
      out.push(lid);
      if (!p.closed) {
        out.push(child(lid, Math.min(W * 0.4, H * 0.3), 70, { shape: roundTuck, u0: 0.03, u1: 0.97 }));
        out.push(child(b.walls.left, W * 0.45, -20, { shape: taper(0.3) }), child(b.walls.right, W * 0.45, -10, { shape: taper(0.3) }));
      }
      if (p.tuck === 'both') out.push(child(b.bottom, W * 0.5, -62, { shape: roundTuck, u0: 0.03, u1: 0.97 }));
      return out;
    }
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
    const b = body(L, W, H, [0, 0, 0], { frontDecals: [...(p.frontLock ? [LINE(0.3, 0.92, 0.42, 0.92), LINE(0.58, 0.92, 0.7, 0.92)] : []),
      ...(p.seam ? [LINE(0, 0.55, 1, 0.55)] : []),                       // 0427.1: where the separate lid piece meets the base piece
      ...(p.gusset ? [LINE(0, 0, 0.1, 1), LINE(1, 0, 0.9, 1)] : [])] });   // 0747: the glued corner gussets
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
    if (p.pillow) return pillow(L, W, H);
    const front = [...(p.window ? [WIN(0.22, 0.3, 0.78, 0.72)] : []),        // tear-open front (multipack): a dashed U
      ...(p.tear ? [LINE(0.25, 1, 0.25, 0.55, true), LINE(0.25, 0.55, 0.75, 0.55, true), LINE(0.75, 0.55, 0.75, 1, true)] : []),
      // closed tuck top: the thumb notch on the front edge shows where the tuck flap goes in (NEO M1)
      ...(p.closed && !p.seal && !p.hanger && !p.carry ? [{ type: 'hole', pts: notch(0.5, 1, 0.13, 0.13 * L / H) }] : []),
      ...(p.bottom === 'crash' ? [LINE(0, 0, 0.5, 0.15), LINE(1, 0, 0.5, 0.15)] : [])];   // the V of the pre-glued lock bottom
    const b = body(L, W, H, [0, 0, 0], { frontDecals: front, sideDecals: p.seam ? [LINE(0.14, 0, 0.14, 1)] : [] });   // seam: the glued side flap
    const out = [b.walls.front, b.walls.back, b.walls.left, b.walls.right];
    const bot = P([0, 0, 0], [L, 0, 0], [0, 0, 1], [0, -1, 0], W, { decals: p.bottom === 'crash' ? [LINE(0, 0, 1, 1), LINE(1, 0, 0, 1)] : [] });
    out.push(bot);
    if (p.bottom === 'crash' && !p.closed) out.push(child(bot, W * 0.5, -62, { shape: [[0, 0], [1, 0], [0.82, 1], [0.18, 1]], u0: 0.02, u1: 0.98 }));
    if (p.bottom === 'snap' && !p.closed) {         // snap-lock bottom (0215): its interlocking flaps shown folded out below
      out.push(child(bot, W * 0.62, -62, { shape: [[0, 0], [1, 0], [0.82, 0.7], [0.58, 1], [0.18, 1], [0.18, 0.55]], u0: 0.02, u1: 0.98 }));
    }
    // open: the lid half-raised so its tuck flap (rounded, about 0.4 W deep) hangs in view (NEO M1: no tuck showed)
    const lid = child(b.walls.back, W, p.closed ? 90 : 35, { face: 'top', decals: p.seal ? [LINE(0.04, 0.55, 0.96, 0.55)] : [] });
    out.push(lid);
    if (!p.closed) {
      out.push(child(lid, Math.min(W * 0.4, H * 0.3), 80, { shape: roundTuck, u0: 0.03, u1: 0.97 }));
      out.push(child(b.walls.left, W * 0.55, -10, { shape: taper(0.35) }));
      out.push(child(b.walls.right, W * 0.55, 0, { shape: taper(0.35) }));
    }
    // hang-tab header and carry handle stand just inside the top edge, facing front, so the slot / hand hole shows
    if (p.hanger && p.closed) {                    // a full-width header panel with a small euro hang slot
      out.push(P([L * 0.04, H, W * 0.12], [L * 0.96, H, W * 0.12], UP, [0, 0, 1], H * 0.22,
        { decals: [{ type: 'hole', pts: stadium(0.5, 0.62, 0.2, 0.14) }] }));
    }
    if (p.carry && p.closed) {                     // a carry handle: a narrower panel with a big hand hole ('tall' stands higher)
      const tall = p.carry === 'tall', m = tall ? 0.3 : 0.2;
      out.push(P([L * m, H, W / 2], [L * (1 - m), H, W / 2], UP, [0, 0, 1], H * (tall ? 0.5 : 0.3),
        { shape: [[0, 0], [1, 0], [1, 0.8], [0.88, 1], [0.12, 1], [0, 0.8]], decals: [{ type: 'hole', pts: stadium(0.5, 0.5, 0.5, 0.3) }] }));
    }
    return out;
  },
  // lid and base: full or partial depth lid lifted off; 'hinged' keeps lid attached at the back
  telescope(L, W, H, p) {
    const out = [];
    const t = 0.04 * Math.max(L, W);
    if (p.tubes) {                                  // 0320: two open-ended slotted tubes, the upper one inverted and sliding over the lower
      const lh = H * 0.7, lo = [-t / 2, 0, -t / 2];
      out.push(...Object.values(body(L, W, H).walls));
      const lift = p.closed ? H + lh * 0.4 : H + Math.max(lh * 1.6, H * 0.55);
      const up = body(L + t, W + t, lh, [-t / 2, lift - lh, -t / 2]);
      out.push(...Object.values(up.walls));
      if (p.closed) out.push(P([-t / 2, lift, W + t / 2], [L + t / 2, lift, W + t / 2], [0, 0, -1], UP, W + t, { face: 'top' }));
      else out.push(child(up.walls.front, (W + t) / 2, -28), child(up.walls.back, (W + t) / 2, -22));
      return out;
    }
    // lock corners (0307): the die-cut corner tabs; double wall (0330): the folded-in rim line
    const marks = [...(p.lockCorner ? [LINE(0, 0.5, 0.07, 0.92), LINE(1, 0.5, 0.93, 0.92)] : []), ...(p.doubleWall ? [LINE(0, 0.86, 1, 0.86)] : [])];
    const base = body(L, W, H, [0, 0, 0], { sideDecals: p.handle ? [HOLE(0.5, 0.6)] : [], frontDecals: marks });
    out.push(...base.list);
    const lh = H * (p.lidDepth || 0.35);
    const lift = p.closed ? H + t * 0.3 : H + Math.max(lh * 1.6, H * 0.55);
    const lo = [-t / 2, lift - lh, -t / 2];
    const lid = body(L + t, W + t, lh, lo, { frontDecals: marks });
    // lid is an upside-down tray: walls + top
    const top = P(add(lo, [0, lh, W + t]), add(lo, [L + t, lh, W + t]), [0, 0, -1], UP, W + t, { face: 'top', decals: p.window ? [WIN(0.25, 0.25, 0.75, 0.75)] : [] });
    out.push(...Object.values(lid.walls), top);
    return out;
  },
  // low tray, optional cut-down front (display), corner style, handles on ends
  tray(L, W, H, p) {
    const fh = p.display ? H * 0.45 : null;
    const frontDecals = [...(p.gusset ? [LINE(0, 0, 0.09, 1), LINE(1, 0, 0.91, 1)] : []), ...(p.tear ? [LINE(0, 0.62, 1, 0.62, true)] : [])];
    const b = body(L, W, H, [0, 0, 0], { frontH: fh, frontDecals, sideDecals: [...(p.handle ? [HOLE(0.5, 0.6)] : []), ...(p.tear && !p.display ? [LINE(0, 0.62, 1, 0.62, true)] : [])],
      frontShape: p.display ? [[0, 0], [1, 0], [1, 1], [0, 1]] : undefined });
    const out = [...b.list];
    if (p.display) {                               // sloped side walls down to the front lip
      out.splice(out.indexOf(b.walls.left), 1, P([0, 0, 0], [0, 0, W], UP, [-1, 0, 0], H, { shape: [[0, 0], [1, 0], [1, 0.45], [0.55, 1], [0, 1]] }));
      out.splice(out.indexOf(b.walls.right), 1, P([L, 0, W], [L, 0, 0], UP, [1, 0, 0], H, { shape: [[0, 0], [1, 0], [1, 1], [0.45, 1], [0, 0.45]] }));
    }
    if (p.lid) out.push(child(b.walls.back, W, p.closed ? 90 : -15, { face: 'top' }));
    if (p.rim) for (const w of p.rim === 'all' ? [b.walls.front, b.walls.back, b.walls.left, b.walls.right] : [b.walls.front, b.walls.back]) out.push(child(w, Math.min(W, L) * 0.12, 90));
    if (p.flaps) for (const w of [b.walls.left, b.walls.right]) out.push(child(w, W * 0.28, 75, { shape: taper(0.12) }));   // 0912: end flaps folded in
    if (p.lip) out.push(child(b.walls.front, H * 0.14, 90));                                                            // 0802: rolled front lip
    if (p.header) {                                // a header board rising from the back wall (square, round-topped or with wings)
      const hh = H * (p.header === 'round' ? 1 : 0.9);
      const shape = p.header === 'wings' ? [[0, 0], [1, 0], [1, 0.5], [0.85, 1], [0.15, 1], [0, 0.5]]
        : p.header === 'round' ? [[0, 0], [1, 0], [1, 0.65], [0.9, 0.88], [0.7, 1], [0.3, 1], [0.1, 0.88], [0, 0.65]] : undefined;
      out.push(child(b.walls.back, hh, 0, { shape }));
      if (p.easel) out.push(P([L * 0.38, H + hh * 0.55, 0], [L * 0.62, H + hh * 0.55, 0], [0, -0.6, -0.8], [0, 0.8, -0.6], H * 1.6));   // the easel leg
    }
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
    if (p.crash) out[1].decals.push(LINE(0, 0, 0.5, 0.2), LINE(1, 0, 0.5, 0.2));                 // the pre-glued lock bottom
    if (p.strip) out[5].decals = [{ type: 'tape', pts: [[0, 0.04], [1, 0.04], [1, 0.14], [0, 0.14]] }];   // the self-seal adhesive strip
    if (p.scoop) out[1].shape = [[0, 0], [1, 0], [1, 0.62], [0.85, 0.5], [0.65, 0.4], [0.5, 0.38], [0.35, 0.4], [0.15, 0.5], [0, 0.62]];   // the dispenser's scooped front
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
    if (kind === 'riser') {                       // 0955: splayed walls, a plain top, no holes
      const h = H * 0.5, d = 0.12 * Math.min(L, W), len = Math.hypot(h, d);
      const sl = (a, b, f, n, wd) => P(a, b, f, n, len, { shape: [[0, 0], [1, 0], [1 - d / wd, 1], [d / wd, 1]] });
      return [P([0, 0, 0], [L, 0, 0], [0, 0, 1], [0, -1, 0], W),
        sl([0, 0, W], [L, 0, W], [0, h / len, -d / len], [0, d / len, h / len], L),
        sl([L, 0, 0], [0, 0, 0], [0, h / len, d / len], [0, d / len, -h / len], L),
        sl([L, 0, W], [L, 0, 0], [-d / len, h / len, 0], [h / len, d / len, 0], W),
        sl([0, 0, 0], [0, 0, W], [d / len, h / len, 0], [-h / len, d / len, 0], W),
        P([d, h, W - d], [L - d, h, W - d], [0, 0, -1], UP, W - 2 * d, { face: 'top' })];
    }
    if (kind === 'cushion') {                     // 0942: a platform held up by a triangular tube at each end
      const h = H * 0.5, e = L * 0.16, out = [P([0, h, W], [L, h, W], [0, 0, -1], UP, W, { face: 'top' })];
      out.push(P([0, 0, W], [e, 0, W], UP, [0, 0, 1], h, { shape: [[0, 0], [1, 0], [0.5, 1]] }));
      out.push(P([L - e, 0, W], [L, 0, W], UP, [0, 0, 1], h, { shape: [[0, 0], [1, 0], [0.5, 1]] }));
      out.push(P([0, 0, W], [0, 0, 0], UP, [-1, 0, 0], h, { shape: [[0, 0], [1, 0], [1, 0.6], [0.5, 1]] }));
      out.push(P([L, 0, 0], [L, 0, W], UP, [1, 0, 0], h, { shape: [[0, 0], [1, 0], [1, 0.6], [0.5, 1]] }));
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
    if (p.handle) out.push(P([L * 0.2, H, W / 2], [L * 0.8, H, W / 2], UP, [0, 0, 1], H * 0.4,         // 0717: the centre carry panel
      { shape: [[0.1, 0], [0.9, 0], [0.9, 0.7], [0.75, 1], [0.25, 1], [0.1, 0.7]], decals: [HOLE(0.5, 0.55)] }));
    return out;
  },
  // floor display stand (0830): open front, side walls sloping down to the front, shelves between them
  stand(L, W, H, p) {
    const n = p.shelves || 3, out = [P([0, 0, 0], [L, 0, 0], [0, 0, 1], [0, -1, 0], W), P([L, 0, 0], [0, 0, 0], UP, [0, 0, -1], H)];
    out.push(P([0, 0, 0], [0, 0, W], UP, [-1, 0, 0], H, { shape: [[0, 0], [1, 0], [1, 0.3], [0, 1]] }));
    out.push(P([L, 0, W], [L, 0, 0], UP, [1, 0, 0], H, { shape: [[0, 0], [1, 0], [1, 1], [0, 0.3]] }));
    for (let i = 1; i <= n; i++) {
      const y = H * i / (n + 1) * 0.85;
      out.push(P([0, y, W], [L, y, W], [0, 0, -1], UP, W), P([0, y, W], [L, y, W], UP, [0, 0, 1], H * 0.04));
    }
    return out;
  },
  // rigid set-up boxes (greyboard, paper-wrapped): thick square walls (a rim on each top edge, inner faces set in
  // by the board), the wrap's turn-in band inside. kind 'lid' (partial lid) | 'lidf' (full lid) | 'neck'
  // (shoulder-neck, neck band showing) | 'book' (hinged cover, magnet) | 'drawer' (tray in a sleeve); closed.
  rigid(L, W, H, p) { return rigidBox(L, W, H, p); },
};

// ------------------------------------------------------------------ rigid boxes
// Board thickness is drawn exaggerated (2 mm would be a hairline) so the walls read as thick and square.
// A panel takes the inside colour when its normal faces away from the camera; inner faces below keep the wall's
// outward normal for that reason (and the neck's outer faces are turned inward so the neck reads as a band).
const rigidT = (L, W, H) => Math.max(0.16, 0.026 * Math.max(L, W, H));
const WALLS4 = ['front', 'back', 'right', 'left'];
function rigidRims(l, w, h, o, t, { down = false, skip = [] } = {}) {      // board edge on each wall's top
  const c = (x, y, z) => add(o, [x, y, z]), n = down ? [0, -1, 0] : UP;
  const r = { front: P(c(0, h, w), c(l, h, w), [0, 0, -1], n, t), back: P(c(l, h, 0), c(0, h, 0), [0, 0, 1], n, t),
              right: P(c(l, h, w), c(l, h, 0), [-1, 0, 0], n, t), left: P(c(0, h, 0), c(0, h, w), [1, 0, 0], n, t) };
  return WALLS4.filter(k => !skip.includes(k)).map(k => r[k]);
}
function rigidInside(l, w, h, o, t, band, skip = []) {                     // inner wall faces + turn-in band
  const c = (x, y, z) => add(o, [x, y, z]), out = [];
  const walls = { front: [c(t, 0, w - t), c(l - t, 0, w - t), [0, 0, 1]], back: [c(l - t, 0, t), c(t, 0, t), [0, 0, -1]],
                  right: [c(l - t, 0, w - t), c(l - t, 0, t), [1, 0, 0]], left: [c(t, 0, t), c(t, 0, w - t), [-1, 0, 0]] };
  for (const k of WALLS4) {
    if (skip.includes(k)) continue;
    const [a, b, n] = walls[k];
    out.push(P(a, b, UP, n, h));
    if (band > 0) {
      const e = add(mul(n, -0.01), [0, h - band, 0]);                         // a hair inside so it sorts in front
      out.push(P(add(a, e), add(b, e), UP, mul(n, -1), band));
    }
  }
  return out;
}
const rigidShell = (l, w, h, o, t, band = Math.min(0.24 * h, 1.1), deco = {}) =>
  [...body(l, w, h, o, deco).list, ...rigidInside(l, w, h, o, t, band), ...rigidRims(l, w, h, o, t)];
function rigidLid(l, w, lh, lo, decals = []) {                             // upside-down shell: walls + top
  const b = body(l, w, lh, lo);
  return [...Object.values(b.walls), P(add(lo, [0, lh, w]), add(lo, [l, lh, w]), [0, 0, -1], UP, w, { face: 'top', decals })];
}
function rigidBox(L, W, H, p) {
  const kind = p.kind || 'lid', t = rigidT(L, W, H), out = [];
  if (kind === 'book' || kind === 'fold') {
    // back board under the tray, spine up the back, front board hinged on the spine top (opens like a book)
    const ov = Math.max(0.12, 0.5 * t), Ht = H - 2 * t;
    out.push(...shut(L, W - t, t, [0, 0, t]));                               // back board
    out.push(...shut(L, t, H, [0, 0, 0]));                                    // spine
    const tray = [L - 2 * ov, W - t - ov, Ht, [ov, t, t]];
    const crease = kind === 'fold' ? { frontDecals: [LINE(0, 0.5, 1, 0.5, true)], sideDecals: [LINE(0, 0.5, 1, 0.5, true)] } : {};   // R-FOLD: the walls fold flat
    out.push(...(p.closed ? body(...tray, crease).list : rigidShell(...tray, t, undefined, crease)));     // shut: the tray's inside is hidden
    const spine = P([L, 0, 0], [0, 0, 0], UP, [0, 0, -1], H);
    const lid = child(spine, W, p.closed ? 90 : (p.lidAngle ?? -24), { face: 'top' });
    const off = mul(lid.n, -t), inner = { ...lid, a: add(lid.a, off), b: add(lid.b, off), face: null };
    out.push(inner, lid, child(lid, t, 90), side(lid, 'left', t, 90), side(lid, 'right', t, 90));
    if (!p.closed && p.magnet !== false) {                                    // magnet under the liner, near the free edge
      const e = mul(lid.n, -t - 0.02), disc = circle(0.5, 0.9, 0.045);
      out.push({ ...lid, a: add(lid.a, e), b: add(lid.b, e), n: mul(lid.n, -1), shape: disc, face: null,
                 decals: [{ type: 'hole', pts: disc }] });
    }
    return out;
  }
  if (kind === 'hinge') {
    // R-HINGE: a rigid base and a full-depth lid joined at the back, the lid swung up and back on its hinge
    out.push(...(p.closed ? body(L, W, H).list : rigidShell(L, W, H, [0, 0, 0], t)));
    const bk = P([L, 0, 0], [0, 0, 0], UP, [0, 0, -1], H);
    const lid = child(bk, W, p.closed ? 90 : (p.lidAngle ?? -24), { face: 'top' });
    const lh = H * 0.9;
    out.push(lid, child(lid, lh, 90), side(lid, 'left', lh, 90), side(lid, 'right', lh, 90));
    return out;
  }
  if (kind === 'door') {
    // R-DOOR: a rigid tray in a cover whose front is two doors that open from the centre, a magnet near each meeting edge
    out.push(...rigidShell(L, W, H, [0, 0, 0], t));
    const open = p.closed ? 0 : 72 * D2R, c = Math.cos(open), s = Math.sin(open), d = circle(0.5, 0.88, 0.05);
    const mag = { type: 'hole', pts: d };
    out.push(P([0, 0, W], [0, H, W], [c, 0, s], [-s, 0, c], L / 2, { decals: [mag] }),
             P([L, 0, W], [L, H, W], [-c, 0, s], [s, 0, c], L / 2, { decals: [mag] }));
    return out;
  }
  if (kind === 'drawer') {
    // sleeve open at the +x end (board edges show as a frame), drawer tray slid out with a ribbon pull
    out.push(P([0, 0, 0], [L, 0, 0], [0, 0, 1], [0, -1, 0], W), P([L, 0, 0], [0, 0, 0], UP, [0, 0, -1], H));
    out.push(P([L - t, t, t], [0, t, t], UP, [0, 0, -1], H - 2 * t), P([0, t, t], [L - t, t, t], [0, 0, 1], [0, -1, 0], W - 2 * t));
    out.push(P([0, 0, W], [L, 0, W], UP, [0, 0, 1], H), P([0, H, W], [L, H, W], [0, 0, -1], UP, W, { face: 'top' }));
    out.push(P([L, H - t, W], [L, H - t, 0], UP, [1, 0, 0], t), P([L, 0, W], [L, 0, 0], UP, [1, 0, 0], t),
             P([L, 0, 0], [L, H, 0], [0, 0, 1], [1, 0, 0], t), P([L, 0, W], [L, H, W], [0, 0, -1], [1, 0, 0], t));
    const dw = W - 2 * t, dh = H - 2 * t, e = p.closed ? 0 : L * 0.42, o = [L, t, t];
    const pull = x => P([x, t + dh * 0.45, t + dw * 0.32], [x, t + dh * 0.45, t + dw * 0.68], [1, 0, 0], [0, 1, 0], L * 0.07, { kind: 'ribbon' });
    if (!e) return [...out, P([L, t, W - t], [L, t, t], UP, [1, 0, 0], dh), ...(p.pull === false ? [] : [pull(L)])];
    const b = body(e, dw, dh, o);                                             // only the part outside the sleeve
    out.push(b.bottom, b.walls.front, b.walls.back, b.walls.right,
             ...rigidInside(e + t, dw, dh, add(o, [-t, 0, 0]), t, Math.min(0.24 * dh, 1.1), ['left']),
             ...rigidRims(e, dw, dh, o, t, { skip: ['left'] }));
    if (p.pull !== false) out.push(pull(L + e));
    return out;
  }
  if (kind === 'neck') {
    // base, a neck collar set in by the board and standing proud, lid down to just above the base
    const lh = H * 0.3, band = H * 0.07, hb = H - lh - band, nh = H - t - hb, g = 0.15 * t;
    out.push(...body(L, W, hb).list, ...rigidRims(L, W, hb, [0, 0, 0], t));
    const l = L - 2 * t, w = W - 2 * t, c = (x, z) => [x, hb, z];
    out.push(P(c(t, W - t), c(L - t, W - t), UP, [0, 0, -1], nh), P(c(L - t, t), c(t, t), UP, [0, 0, 1], nh),
             P(c(L - t, W - t), c(L - t, t), UP, [-1, 0, 0], nh), P(c(t, t), c(t, W - t), UP, [1, 0, 0], nh));
    if (!p.closed) out.push(...rigidInside(l, w, nh, [t, hb, t], t, 0), ...rigidRims(l, w, nh, [t, hb, t], t, { down: true }));
    const y = p.closed ? H - lh : H + Math.max(0.4 * H, 1.2);
    out.push(...rigidLid(L + 2 * g, W + 2 * g, lh, [-g, y, -g]));
    return out;
  }
  // lid & base: partial lid, or a full lid as deep as the base
  const full = kind === 'lidf' || kind === 'lid_full', g = 1.15 * t;      // designs.json names it lid_full
  if (!p.closed) out.push(...rigidShell(L, W, H, [0, 0, 0], t));
  else if (!full) out.push(...body(L, W, H).list);                           // shut: inside hidden; a full lid hides it all
  const lh = full ? H + (p.closed ? t : 0) : H * (p.lidDepth || 0.32);
  const y = p.closed ? (full ? 0 : H + t - lh) : H + Math.max(0.45 * H, 1.2);
  out.push(...rigidLid(L + 2 * g, W + 2 * g, lh, [-g, y, -g], p.window ? [WIN(0.25, 0.25, 0.75, 0.75)] : []));
  return out;
}
// pillow box lying flat: two curved faces meeting at the long edges, pinched ends (x = L, depth z = H, bulge y = W)
function pillow(L, W, H) {
  const t = W, d = H, n = 6, out = [P([0, 0, 0], [L, 0, 0], [0, 0, 1], [0, -1, 0], d)];
  const pt = k => { const a = Math.PI * k / n; return [d / 2 + (d / 2) * Math.cos(a), t * Math.sin(a)]; };   // [z, y]
  const inset = k => 0.08 * (1 - Math.sin(Math.PI * k / n));          // the curved scores pinch the ends
  for (let k = 0; k < n; k++) {                    // the curved top from the front edge over to the back edge
    const [z0, y0] = pt(k), [z1, y1] = pt(k + 1), len = Math.hypot(z1 - z0, y1 - y0);
    const f = [0, (y1 - y0) / len, (z1 - z0) / len], nrm = [0, -(z1 - z0) / len, (y1 - y0) / len];
    const i0 = inset(k), i1 = inset(k + 1);
    out.push(P([0, y0, z0], [L, y0, z0], f, nrm[1] < 0 ? [0, -nrm[1], -nrm[2]] : nrm, len,
      { shape: [[i0, 0], [1 - i0, 0], [1 - i1, 1], [i1, 1]], face: k === n / 2 - 1 ? 'top' : null }));
  }
  const lens = Array.from({ length: n + 1 }, (_, k) => { const [z, y] = pt(k); return [z / d, y / t]; });
  out.splice(1, 0, P([0, 0, 0], [0, 0, d], UP, [-1, 0, 0], t, { shape: lens.map(([u, v]) => [1 - u, v]), tone: 'end' }),
    P([L, 0, d], [L, 0, 0], UP, [1, 0, 0], t, { shape: lens, tone: 'end' }));
  return out;
}
const circle = (cu, cv, r) => Array.from({ length: 14 }, (_, i) => [cu + Math.cos(i / 14 * 2 * Math.PI) * r * 0.75, cv + Math.sin(i / 14 * 2 * Math.PI) * r]);

// ------------------------------------------------------------------ renderer
const COL = {
  kraft: { out: [233, 211, 178], in: [214, 178, 128], end: [222, 195, 155] },
  golden: { out: [240, 222, 172], in: [226, 198, 134], end: [234, 212, 160] },     // golden-yellow kraft: lighter, yellower
  white: { out: [250, 248, 243], in: [224, 196, 152], end: [240, 236, 228] },
  duplex: { out: [250, 248, 243], in: [196, 196, 190], end: [228, 227, 222] },     // mono carton, grey-back duplex
  card: { out: [250, 248, 243], in: [238, 236, 230], end: [236, 234, 228] },       // mono carton, white both sides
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
// annot (optional): { inner: [L, W, H] mm, box: [widthPx, heightPx] } draws dimension lines in inches on the three nearest
// edges of the box's bounding block, labels a fixed 12 px on screen; a label is dropped when its edge is too short.
export function drawBox(art, dims = [3, 2, 1.2], { yaw = -0.62, pitch = 0.5, colour = 'kraft', stroke = '#172036', sw = 1.1, title, logo = null, logoText = null, inside = null, finish = 'none', annot = null } = {}) {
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
  const dimMarks = annot && annot.inner && annot.box?.[0] > 0 ? dimensionMarks(art, L, W, H, view, ctr, annot, [minx, miny, maxx, maxy]) : null;
  if (dimMarks) [minx, miny, maxx, maxy] = dimMarks.bbox;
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
  if (dimMarks) root.append(...dimMarks.nodes(svg));
  return root;
}

// Dimension lines on the bounding block (non-cuboid designs take their bounding box). Two passes: the label size in
// drawing units depends on the final viewBox, which grows to hold the labels.
function dimensionMarks(art, L, W, H, view, ctr, annot, bbox0) {
  const pillow = art?.r === 'carton' && art?.pillow;            // a pillow lies flat: x = L, y = W (bulge), z = H
  const [eX, eY, eZ] = pillow ? [L, W, H] : [L, H, W];
  const [iL, iW, iH] = annot.inner;
  const [tX, tY, tZ] = (pillow ? [iL, iW, iH] : [iL, iH, iW]).map(mm => `${lenNum(mm)} ${lenUnit()}`);   // inches for brands (founder, Dec); the factory's own unit
  const c = (x, y, z) => view([x, y, z]);
  const mean = (a, b) => (a[1] + b[1]) / 2;
  const lowest = (p, q) => (mean(...p) >= mean(...q) ? p : q);
  const xE = lowest([c(0, 0, 0), c(eX, 0, 0)], [c(0, 0, eZ), c(eX, 0, eZ)]);
  const zE = lowest([c(0, 0, 0), c(0, 0, eZ)], [c(eX, 0, 0), c(eX, 0, eZ)]);
  const corners = [[0, 0], [eX, 0], [0, eZ], [eX, eZ]].map(([x, z]) => [x, z, c(x, 0, z)]);
  const left = corners.sort((a, b) => a[2][0] - b[2][0])[0];
  const yE = [left[2], c(left[0], eY, left[1])];
  const cen = view(ctr);
  const [bw, bh] = annot.box;
  let box = bbox0, out = null;
  for (let pass = 0; pass < 2; pass++) {
    const vw = box[2] - box[0] + 1.2, vh = box[3] - box[1] + 1.2;
    const u = Math.max(vw / bw, vh / (bh || bw));               // drawing units per screen px (preserveAspectRatio meet)
    const fs = 12 * u, marks = [];
    let [x0, y0, x1, y1] = bbox0;
    for (const [[a, b], text] of [[xE, tX], [zE, tZ], [yE, tY]]) {
      const len = Math.hypot(b[0] - a[0], b[1] - a[1]) / u, tw = text.length * 6.9;
      if (len < tw + 8) continue;                                 // too short for its label: the caption carries it
      const m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
      let dx = m[0] - cen[0], dy = m[1] - cen[1];
      const d = Math.hypot(dx, dy) || 1; dx /= d; dy /= d;
      const off = 9 * u, ext = Math.abs(dx) * tw / 2 * u + Math.abs(dy) * 7 * u;
      const la = [a[0] + dx * off, a[1] + dy * off], lb = [b[0] + dx * off, b[1] + dy * off];
      const tp = [m[0] + dx * (off + 5 * u + ext), m[1] + dy * (off + 5 * u + ext)];
      marks.push({ la, lb, tp, text, fs, u });
      x0 = Math.min(x0, la[0], lb[0], tp[0] - tw / 2 * u); x1 = Math.max(x1, la[0], lb[0], tp[0] + tw / 2 * u);
      y0 = Math.min(y0, la[1], lb[1], tp[1] - 8 * u); y1 = Math.max(y1, la[1], lb[1], tp[1] + 8 * u);
    }
    box = [x0, y0, x1, y1];
    out = marks;
  }
  return {
    bbox: box,
    nodes: svg => out.flatMap(({ la, lb, tp, text, fs, u }) => {
      const tick = (p, q) => { const vx = q[0] - p[0], vy = q[1] - p[1], n = Math.hypot(vx, vy) || 1, k = 4 * u;
        return svg('path', { d: `M${p[0] - vy / n * k} ${p[1] + vx / n * k}L${p[0] + vy / n * k} ${p[1] - vx / n * k}`, class: 'dimline' }); };
      return [svg('line', { x1: la[0], y1: la[1], x2: lb[0], y2: lb[1], class: 'dimline' }), tick(la, lb), tick(lb, la),
        svg('text', { x: tp[0], y: tp[1] + fs * 0.36, 'font-size': fs, 'text-anchor': 'middle', class: 'dimlabel', 'stroke-width': 3.5 * u }, text)];
    }),
  };
}

// Interactive version for the detail view: drag to turn, optional open/closed toggle handled by caller.
// pan-y: a vertical swipe scrolls the page; a sideways drag turns the box; pitch follows a mouse only. One redraw per
// frame while dragging. opts.inner (mm) adds dimension lines (redrawn at the host's size).
export function boxArtViewer(host, art, dims, opts = {}) {
  let yaw = opts.yaw ?? -0.62, pitch = opts.pitch ?? 0.5, cur = { art, dims }, queued = 0;
  const draw = () => {
    let annot = null;
    if (opts.inner && host.clientWidth) {           // the content box: labels are 12 px at the size the svg really gets
      const cs = getComputedStyle(host);
      const w = host.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
      const h = host.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
      annot = { inner: opts.inner, box: [w, h] };
    }
    host.replaceChildren(drawBox(cur.art, cur.dims, { ...opts, yaw, pitch, annot }));
  };
  const redraw = () => { if (!queued) queued = requestAnimationFrame(() => { queued = 0; draw(); }); };
  let drag = null;
  host.addEventListener('pointerdown', e => { drag = [e.clientX, e.clientY, yaw, pitch, e.pointerType === 'mouse']; host.setPointerCapture?.(e.pointerId); });
  host.addEventListener('pointermove', e => {
    if (!drag) return;
    yaw = drag[2] + (e.clientX - drag[0]) * 0.01;
    if (drag[4]) pitch = Math.max(-0.2, Math.min(1.3, drag[3] + (e.clientY - drag[1]) * 0.01));
    redraw();
  });
  const end = () => { drag = null; };
  host.addEventListener('pointerup', end);
  host.addEventListener('pointercancel', end);
  host.style.touchAction = 'pan-y';
  if (opts.inner && typeof ResizeObserver === 'function') {
    let lw = 0;
    new ResizeObserver(() => { const w = host.clientWidth; if (w && Math.abs(w - lw) > 1) { lw = w; redraw(); } }).observe(host);
  }
  draw();
  return { set(a, d, o) { cur = { art: a ?? cur.art, dims: d ?? cur.dims }; if (o) Object.assign(opts, o); draw(); } };
}

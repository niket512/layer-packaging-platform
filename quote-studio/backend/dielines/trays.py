"""Trays and displays: FEFCO 0422, 0430, 0448, 0485, 0718, 0802, 0808, 0818, 0825, 0826, 0830, 0874.

Conventions (all mm, x right, y down). Trays: the base L x W sits in the middle, the long walls (Side, L x H)
above and below it, the short walls (End, W x H) left and right. A rolled double wall is the outer wall, a
2t double-crease band, and an inner panel that folds down inside; its lock tabs go through slots in the base.
Corner flaps fold round the corner and are trapped inside the next double wall.

Displays follow FEFCO's own lettering: H is the tallest part (back wall or header) and v the low front / tray
wall, about a third to a half of H. form="v:60" sets v. Floor stand 0830: form="shelves:4" sets the shelves.
"""
import copy
import math

from dieline import Geometry, register

GAP = 20.0          # between pieces


# ---------------------------------------------------------------- helpers

def _put(g, part, mx=None, my=None, dx=0.0, dy=0.0):
    """Copy part into g, mirrored about x=mx and/or y=my if given, then shifted."""
    def tx(x):
        return (2 * mx - x if mx is not None else x) + dx

    def ty(y):
        return (2 * my - y if my is not None else y) + dy
    for x1, y1, x2, y2, k in part.segs:
        g.line(tx(x1), ty(y1), tx(x2), ty(y2), k)
    for x, y, w, h, lab in part.panels:
        g.panels.append([min(tx(x), tx(x + w)), min(ty(y), ty(y + h)), w, h, lab])
    g.area_mm2 += part.area_mm2
    g.cutouts += part.cutouts
    g.slots += part.slots


def _shape(g, pts, kinds, label=None):
    """Closed outline pts with edge kinds (None = drawn elsewhere); its area counts once."""
    g.poly(list(pts) + [pts[0]], kinds)
    if label:
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        g.panels.append([min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys), label])


def _gapped(g, p, q, gaps, kind):
    """Line p→q leaving out the stretches in gaps (distances from p)."""
    n = math.hypot(q[0] - p[0], q[1] - p[1])
    if n <= 0:
        return
    ux, uy = (q[0] - p[0]) / n, (q[1] - p[1]) / n
    cur = 0.0
    for a, b in sorted(gaps):
        a, b = max(0.0, a), min(n, b)
        if a > cur:
            g.line(p[0] + ux * cur, p[1] + uy * cur, p[0] + ux * a, p[1] + uy * a, kind)
        cur = max(cur, b)
    if cur < n:
        g.line(p[0] + ux * cur, p[1] + uy * cur, q[0], q[1], kind)


def _tabbed(p, q, tabs, depth, out):
    """Points along edge p→q (p and q included) with lock tabs standing out by depth on side out=(nx, ny).
    tabs are (s0, s1) distances from p."""
    n = math.hypot(q[0] - p[0], q[1] - p[1])
    ux, uy = (q[0] - p[0]) / n, (q[1] - p[1]) / n
    nx, ny = out

    def P(s, d=0.0):
        return (p[0] + ux * s + nx * d, p[1] + uy * s + ny * d)
    pts = [p]
    for s0, s1 in sorted(tabs):
        c = min(depth, (s1 - s0) / 4)
        pts += [P(s0), P(s0 + c, depth), P(s1 - c, depth), P(s1)]
    pts.append(q)
    return pts


def _spans(length, n, frac, cap):
    """n lock tabs spread along length: (s0, s1) from the start, each frac of the length (at most cap)."""
    lt = max(4.0, min(frac * length, cap, length / n - 6))
    out = []
    for i in range(n):
        c = (0.5 + ((i + 0.5) / n - 0.5) * 0.85) * length
        out.append((c - lt / 2, c + lt / 2))
    return out


def _arc(cx, cy, r, a0, a1, n=5):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def _reflect(p, a, b):
    """p mirrored across the line through a and b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n2 = dx * dx + dy * dy
    k = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n2
    fx, fy = a[0] + k * dx, a[1] + k * dy
    return (2 * fx - p[0], 2 * fy - p[1])


def _clip(pts, a, b, c):
    """Polygon pts cut back to the half-plane a*x + b*y <= c (a die-maker trims a corner that would foul)."""
    out = []
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        fp, fq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if fp <= 0:
            out.append(p)
        if (fp < 0 < fq) or (fq < 0 < fp):
            k = fp / (fp - fq)
            out.append((p[0] + k * (q[0] - p[0]), p[1] + k * (q[1] - p[1])))
    return out


def _inner_shape(g, pts, m1, m2, label):
    """Inner panel outline: edges lying on the band line m1-m2 are drawn by the band, the rest are cut."""
    dx, dy = m2[0] - m1[0], m2[1] - m1[1]
    n = math.hypot(dx, dy)

    def on(p):
        return abs((p[0] - m1[0]) * dy - (p[1] - m1[1]) * dx) / n < 0.05
    kinds = [None if on(p) and on(pts[(i + 1) % len(pts)]) else "cut" for i, p in enumerate(pts)]
    _shape(g, pts, kinds, label)


def _lip(H, t, ratio, form, lo=15.0):
    """Low wall v of a display: form 'v:NN' or ratio x H, kept within 15–150 mm and never above H."""
    if isinstance(form, str) and form.lower().startswith("v:"):
        try:
            return max(5.0, min(float(form.split(":", 1)[1]), H))
        except ValueError:
            pass
    return min(H, max(lo, min(ratio * H, 150.0)))


def _slot(g, x, y, w, h):
    g.hole([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])


def _sw(t):
    return 2 * t + 1                     # lock-tab slot width


def _rolled(g, x_out, y0, y1, Hi, t, tabs, td, label, side=-1):
    """Rolled double wall along a vertical outer edge x_out (from y0 to y1): the 2t band with chamfered
    ends, then the inner panel (Hi wide, inset t) with lock tabs on its free edge. side=-1 rolls to the left."""
    gap = 2 * t
    xb = x_out + side * gap
    _shape(g, [(x_out, y0), (xb, y0 + t), (xb, y1 - t), (x_out, y1)], ["cut", "crease", "cut", "crease"])
    xf = xb + side * Hi
    edge = _tabbed((xf, y0 + t), (xf, y1 - t), [(a - t, b - t) for a, b in tabs], td, (side, 0))
    pts = [(xb, y0 + t)] + edge + [(xb, y1 - t)]
    _shape(g, pts, ["cut"] * (len(pts) - 1) + [None], label)


def _rolled_h(g, y_out, x0, x1, Hi, t, tabs, td, label, side=-1):
    """Same as _rolled for a horizontal outer edge y_out (from x0 to x1); side=-1 rolls upwards."""
    gap = 2 * t
    yb = y_out + side * gap
    _shape(g, [(x0, y_out), (x0 + t, yb), (x1 - t, yb), (x1, y_out)], ["cut", "crease", "cut", "crease"])
    yf = yb + side * Hi
    edge = _tabbed((x0 + t, yf), (x1 - t, yf), [(a - t, b - t) for a, b in tabs], td, (0, side))
    pts = [(x0 + t, yb)] + edge + [(x1 - t, yb)]
    _shape(g, pts, ["cut"] * (len(pts) - 1) + [None], label)


def _slots_v(g, x, tabs, sw, crease_from, crease_to):
    """Base crease along x (from y crease_from to crease_to) with lock-tab slots cut just inside it.
    sw>0 puts the slots to the right of the crease, sw<0 to the left."""
    _gapped(g, (x, crease_from), (x, crease_to), [(a - 0.5 - crease_from, b + 0.5 - crease_from) for a, b in tabs],
            "crease")
    for a, b in tabs:
        _slot(g, min(x, x + sw), a - 0.5, abs(sw), b - a + 1)


def _slots_h(g, y, tabs, sw, crease_from, crease_to):
    _gapped(g, (crease_from, y), (crease_to, y), [(a - 0.5 - crease_from, b + 0.5 - crease_from) for a, b in tabs],
            "crease")
    for a, b in tabs:
        _slot(g, a - 0.5, min(y, y + sw), b - a + 1, abs(sw))


def _tray_features(g, window="Side", handles="Side", vents="Side"):
    g.feature_panels = {"window": [window], "handle_holes": [handles], "vents": [vents]}


# ---------------------------------------------------------------- 0422 locking tray

@register("0422", "tray")
def d0422(L, W, H, t, form=None):
    """Long walls single with wide corner flaps; end walls rolled double over the flaps, two lock tabs each
    into slots in the base."""
    g = Geometry("tray")
    BL, BW = L + 4 * t, W + 2 * t                 # end walls are three layers (wall, flap, inner panel)
    Hs = Hw = H + t
    Hi, td, sw = H, t + 1, _sw(t)
    cf = max(10.0, BW / 2 - t - 1)                # corner flaps from both long walls meet mid end wall
    r = 2 * t + 3                                 # relief so the flap clears the roll
    tabs = [(t + a, t + b) for a, b in _spans(BW - 2 * t, 2, 0.2, 80)]

    g.rect(0, 0, BL, BW, "Base", top="crease", bottom="crease")
    g.rect(0, -Hs, BL, Hs, "Side", top="cut")
    g.rect(0, BW, BL, Hs, "Side", bottom="cut")

    flap = Geometry("tray")
    if cf > Hw + 1:
        _shape(flap, [(0, 0), (0, -Hs), (-cf, -Hs), (-cf, -r), (-Hw, -r / 2), (-Hw, 0)],
               ["crease", "cut", "cut", "cut", "cut", "cut"], "Corner flap")
    else:
        _shape(flap, [(0, 0), (0, -Hs), (-cf, -Hs), (-cf, 0)], ["crease", "cut", "cut", "cut"], "Corner flap")
        flap.line(-Hw, 0, -cf, 0, "cut")
    left = Geometry("tray")
    _put(left, flap)
    _put(left, flap, my=BW / 2)
    left.rect(-Hw, 0, Hw, BW, "End")
    _rolled(left, -Hw, 0, BW, Hi, t, tabs, td, "Inner end")
    _slots_v(left, 0, tabs, sw, 0, BW)
    _put(g, left)
    _put(g, left, mx=BL / 2)

    g.joints = 0
    _tray_features(g)
    g.notes.append("End walls roll over the corner flaps and lock into the base: no glue")
    return g, [L, W, H], [round(BL + 2 * t, 1), round(BW + 2 * t, 1), round(H + t, 1)], t


# ---------------------------------------------------------------- 0430 double-wall tray

def _rim(H, t):
    """Depth v of a rolled-over rim strip (FEFCO 0430): about half the wall, at least 15 mm."""
    return max(5.0, min(H - t, max(15.0, 0.5 * H)))


@register("0430", "tray")
def d0430(L, W, H, t, form=None):
    """All four walls rolled double with a rim strip v deep; corner flaps on the end walls are trapped under
    the long walls' rim."""
    g = Geometry("tray")
    BL, BW = L + 2 * t, W + 4 * t
    Hs = Hw = H + t
    gap = 2 * t
    v = _rim(H, t)
    cfh = min(Hs, BL / 2 - 2)

    g.rect(0, 0, BL, BW, "Base", top="crease", right="crease", bottom="crease", left="crease")
    top = Geometry("tray")                                       # long wall with its rim strip
    top.rect(0, -Hs, BL, Hs, "Side", left="cut", right="cut")
    _shape(top, [(0, -Hs), (BL, -Hs), (BL - t, -Hs - gap), (t, -Hs - gap)], ["crease", "cut", "crease", "cut"])
    top.rect(t, -Hs - gap - v, BL - 2 * t, v, "Inner side", top="cut", right="cut", left="cut")
    _put(g, top)
    _put(g, top, my=BW / 2)

    left = Geometry("tray")
    left.rect(-Hw, 0, Hw, BW, "End")
    _shape(left, [(-Hw, 0), (-Hw - gap, t), (-Hw - gap, BW - t), (-Hw, BW)], ["cut", "crease", "cut", "crease"])
    left.rect(-Hw - gap - v, t, v, BW - 2 * t, "Inner end", top="cut", bottom="cut", left="cut")
    corner = Geometry("tray")
    _shape(corner, [(-Hw, 0), (-Hw, -cfh), (0, -cfh), (0, 0)], ["cut", "cut", None, "crease"], "Corner flap")
    _put(left, corner)
    _put(left, corner, my=BW / 2)
    _put(g, left)
    _put(g, left, mx=BL / 2)

    g.joints = 0
    _tray_features(g)
    g.notes.append(f"All four walls rolled double; rim strip {v:.0f} mm deep")
    return g, [L, W, H], [round(BL + 2 * t, 1), round(BW + 2 * t, 1), round(H + t, 1)], t


# ---------------------------------------------------------------- 0448 folded-corner tray

@register("0448", "tray")
def d0448(L, W, H, t, form=None):
    """Plain rectangle: corner squares on the end walls, slotted from the long walls, each with a diagonal
    crease so it folds into a gusset that lies flat against the long wall."""
    g = Geometry("tray")
    BL, BW = L + 2 * t, W + 2 * t
    Hs = Hw = H + t
    s = max(3.0, 2 * t)                            # slot straddling the corner crease

    g.rect(0, 0, BL, BW, "Base")
    g.line(0, BW, 0, 0, "crease"); g.line(BL, 0, BL, BW, "crease")
    for y0, sgn in ((0, -1), (BW, 1)):
        g.rect(s / 2, min(y0, y0 + sgn * Hs), BL - s, Hs, "Side", top="cut" if sgn < 0 else None,
               bottom="cut" if sgn > 0 else None, left="cut", right="cut")
        g.line(s / 2, y0, BL - s / 2, y0, "crease")
    corner = Geometry("tray")                       # top-left corner square, on the end wall
    _shape(corner, [(-s / 2, 0), (-Hw, 0), (-Hw, -Hs), (-s / 2, -Hs)], ["crease", "cut", "cut", "cut"], "Gusset")
    corner.line(-s / 2, 0, s / 2, 0, "cut")         # slot bottom
    corner.line(-s / 2, 0, -Hw, -Hs, "crease")      # diagonal fold
    left = Geometry("tray")
    _put(left, corner)
    _put(left, corner, my=BW / 2)
    left.rect(-Hw, 0, Hw, BW, "End", left="cut")
    _put(g, left)
    _put(g, left, mx=BL / 2)

    g.joints = 0
    _tray_features(g)
    g.notes.append("Corner gussets are folded flat against the long walls and glued or stapled when the tray "
                   "is erected (tray former / packer), not at the box factory")
    return g, [L, W, H], [round(BL + 2 * t, 1), round(BW + 2 * t, 1), round(H + t, 1)], t


# ---------------------------------------------------------------- 0718 glued-corner tray

@register("0718", "tray")
def d0718(L, W, H, t, form=None):
    """Ready-glued tray: long walls rolled double; corner flaps on the long walls are glued to the end walls
    at the factory, and diagonal creases in the end walls let the tray fold flat."""
    g = Geometry("tray")
    BL, BW = L + 2 * t, W + 4 * t
    Hs = Hw = H + t
    gap, Hi = 2 * t, max(5.0, H - t)
    s = max(3.0, 2 * t)
    top_y = -Hs - gap - Hi

    g.rect(0, 0, BL, BW, "Base", top="crease", bottom="crease")
    top = Geometry("tray")
    top.rect(0, -Hs, BL, Hs, "Side")
    top.line(s / 2, -Hs, BL - s / 2, -Hs, "crease")
    top.rect(s / 2, -Hs - gap, BL - s, gap, None, bottom=None, top="crease")
    top.rect(s / 2, top_y, BL - s, Hi, "Inner side", top="cut")
    corner = Geometry("tray")                       # glue flap at the top-left corner, on the long wall
    _shape(corner, [(0, -s / 2), (0, -Hs), (-s / 2, -Hs), (-s / 2, top_y), (-Hw, top_y), (-Hw, -s / 2)],
           ["crease", "cut", "cut", "cut", "cut", "cut"], "Glue flap")
    corner.line(0, -s / 2, 0, 0, "cut")
    corner.line(0, -Hs, s / 2, -Hs, "cut")
    corner.line(s / 2, -Hs, s / 2, top_y, "cut")
    corner.line(-Hw, -Hs, -s / 2, -Hs, "crease")
    corner.line(-Hw, -Hs - gap, -s / 2, -Hs - gap, "crease")
    _put(top, corner)
    _put(top, corner, mx=BL / 2)
    _put(g, top)
    _put(g, top, my=BW / 2)

    left = Geometry("tray")
    left.rect(-Hw, s / 2, Hw, BW - s, "End", top="cut", left="cut", bottom="cut")
    left.line(0, s / 2, 0, BW - s / 2, "crease")
    left.line(0, 0, 0, s / 2, "cut"); left.line(0, BW - s / 2, 0, BW, "cut")
    dd = min(Hw, (BW - s) / 2 - 1)                  # diagonal fold-flat creases
    left.line(0, s / 2, -Hw * dd / Hw, s / 2 + dd, "crease")
    left.line(0, BW - s / 2, -Hw * dd / Hw, BW - s / 2 - dd, "crease")
    _put(g, left)
    _put(g, left, mx=BL / 2)

    g.joints = 4
    _tray_features(g)
    g.notes.append("Four corner flaps glued to the end walls at the factory; ships flat, pops open ready to fill")
    return g, [L, W, H], [round(BL + 2 * t, 1), round(BW + 2 * t, 1), round(H + t, 1)], t


# ---------------------------------------------------------------- 0802 counter display tray

@register("0802", "tray")
def d0802(L, W, H, t, form=None):
    """Tall back (H) and low front (v), both rolled double and locked into the base; end walls slope from H to
    v; corner flaps on the end walls are trapped inside the back and front rolls."""
    g = Geometry("tray")
    v = _lip(H, t, 0.45, form)
    BL, BW = L + 2 * t, W + 4 * t
    Hb, Hf = H + t, v + t
    td, sw = t + 1, _sw(t)
    n = 3 if BL >= 200 else 2
    tabs = [(t + a, t + b) for a, b in _spans(BL - 2 * t, n, 0.14, 70)]

    g.rect(0, 0, BL, BW, "Base")
    _slots_h(g, 0, tabs, sw, 0, BL)
    _slots_h(g, BW, tabs, -sw, 0, BL)
    g.rect(0, -Hb, BL, Hb, "Back")
    _rolled_h(g, -Hb, 0, BL, H, t, tabs, td, "Inner back", side=-1)
    g.rect(0, BW, BL, Hf, "Front lip")
    _rolled_h(g, BW + Hf, 0, BL, v, t, tabs, td, "Inner front", side=1)

    left = Geometry("tray")
    _shape(left, [(0, 0), (-Hb, 0), (-Hf, BW), (0, BW)], [None, "cut", None, "crease"])
    left.panels.append([-Hb, 0, Hb, BW, "End"])
    db = min(Hb, BL / 2 - 2)
    _shape(left, [(0, 0), (-Hb, 0), (-Hb, -db), (0, -db)], ["crease", "cut", "cut", "cut"], "Corner flap")
    if db < Hb:
        left.line(0, -Hb, 0, -db, "cut")
    df = min(1.5 * Hf, BL / 2 - 2)
    if df > Hf + 1:
        _shape(left, [(0, BW), (-Hf, BW), (-Hf, BW + df), (-(t + 1), BW + df), (-(t + 1), BW + Hf), (0, BW + Hf)],
               ["crease", "cut", "cut", "cut", "cut", "cut"], "Corner flap")
    else:
        _shape(left, [(0, BW), (-Hf, BW), (-Hf, BW + df), (0, BW + df)], ["crease", "cut", "cut", "cut"],
               "Corner flap")
        if df < Hf:
            left.line(0, BW + df, 0, BW + Hf, "cut")
    _put(g, left)
    _put(g, left, mx=BL / 2)

    g.joints = 0
    _tray_features(g, window="Back", handles="Back", vents="Back")
    g.notes.append(f"Back {H:.0f} mm, front lip {v:.0f} mm; back and front roll over and lock into the base")
    return g, [L, W, H], [round(BL + 2 * t, 1), round(BW + 2 * t, 1), round(H + t, 1)], t


# ---------------------------------------------------------------- 0808 header display tray

@register("0808", "tray")
def d0808(L, W, H, t, form=None):
    """Low tray (walls v) whose back is a tall header (H). End walls and front rolled double and locked into
    the base; the header's side wings fold forward and tuck into the end-wall rolls."""
    g = Geometry("tray")
    v = _lip(H, t, 0.35, form)
    BL, BW = L + 4 * t, W + 2 * t
    Hh, Hv = H + t, v + t
    td, sw, gap = t + 1, _sw(t), 2 * t
    n = 3 if BL >= 200 else 2
    ftabs = [(t + a, t + b) for a, b in _spans(BL - 2 * t, n, 0.14, 70)]

    g.rect(0, 0, BL, BW, "Base")
    g.rect(0, -Hh, BL, Hh, "Header", top="cut", bottom="crease")
    _slots_h(g, BW, ftabs, -sw, 0, BL)
    g.rect(0, BW, BL, Hv, "Front wall")
    _rolled_h(g, BW + Hv, 0, BL, v, t, ftabs, td, "Inner front", side=1)

    s = 0.15 * Hv                                   # wing foot slope
    tb = 0.55 * Hv                                  # wing tab, tucks into the end-wall roll
    tl = max(8.0, min(0.9 * Hv, 0.45 * Hh, 0.4 * BW))
    wt = 0.45 * Hv
    c = min(10.0, wt / 2)
    yp = max(s + 3, min(tl, BW - t - 20))           # the inner end panel starts here, leaving the pocket
    left = Geometry("tray")
    wing = [(0, 0), (-Hv, s), (-Hv - tb, s), (-Hv - tb, s - tl), (-0.9 * Hv, s - tl - 0.08 * Hv),
            (-wt, -Hh + c), (-wt + c, -Hh), (0, -Hh)]
    _shape(left, wing, ["cut"] * 7 + ["crease"], "Header wing")
    _shape(left, [(0, 0), (-Hv, s), (-Hv, BW), (0, BW)], [None] * 4)
    left.panels.append([-Hv, 0, Hv, BW, "End wall"])
    left.line(-Hv, s, -Hv, yp, "cut")
    ilen = BW - t - (yp + t)
    etab = [(yp + t + ilen / 2 - min(0.35 * ilen, 70) / 2, yp + t + ilen / 2 + min(0.35 * ilen, 70) / 2)]
    _rolled(left, -Hv, yp, BW, v, t, [(a - yp, b - yp) for a, b in etab], td, "Inner end")
    _slots_v(left, 0, etab, sw, 0, BW)
    cf = min(Hv, BW / 2 - 2)
    _shape(left, [(0, BW), (-cf, BW), (-cf, BW + Hv), (0, BW + Hv)], ["cut", "cut", "cut", "crease"], "Corner flap")
    if cf < Hv:
        left.line(-Hv, BW, -cf, BW, "cut")
    _put(g, left)
    _put(g, left, mx=BL / 2)

    g.joints = 0
    _tray_features(g, window="Header", handles="Header", vents="Header")
    g.notes.append(f"Header {H:.0f} mm above the base; tray walls {v:.0f} mm")
    return g, [L, W, H], [round(BL + 2 * t, 1), round(BW + 2 * t, 1), round(H + t, 1)], t


# ---------------------------------------------------------------- 0826 counter easel display

@register("0826", "tray")
def d0826(L, W, H, t, form=None):
    """Small tray (front v) in front of a tall round-topped header (H). The side walls hinge off the rolled
    front, run back past the header as easel legs and slot into it."""
    g = Geometry("tray")
    v = _lip(H, t, 0.35, form)
    BL, Wb = L + 2 * t, W + 2 * t
    Hh, Hf, gap = H + t, v + t, 2 * t
    sw = _sw(t)
    e = max(sw + 8, 0.12 * BL)                      # header overhangs the tray each side
    rr = min(0.12 * (BL + 2 * e), 40.0, Hh / 3)
    yF = Wb + v + gap                               # outer front (with the legs) starts here
    rise = 0.27 * v                                 # side wall rim rises towards the header
    ds = Wb + max(0.33 * Hh, sw + 0.2 * Hf + 20)    # leg length behind the front
    slope = min(0.17, 0.6 * (Hf + rise) / ds)
    sd = 0.3 * (Hf + rise)                          # leg slit, meets the header slit
    side_h = Hf + rise - slope * Wb
    sl = max(10.0, min(side_h - sd, Hh - rr - 10))

    hdr = [(0, 0), (0, -sl), (-sw, -sl), (-sw, 0), (-e, 0)] + _arc(-e + rr, -Hh + rr, rr, 180, 270) + \
        _arc(BL + e - rr, -Hh + rr, rr, 270, 360) + [(BL + e, 0), (BL + sw, 0), (BL + sw, -sl), (BL, -sl), (BL, 0)]
    g.poly(hdr + [hdr[0]], ["cut"] * (len(hdr) - 1) + ["crease"])
    g.panels.append([-e, -Hh, BL + 2 * e, Hh, "Header"])
    g.rect(0, 0, BL, Wb, "Base", left="cut", right="cut", bottom="crease")
    g.rect(0, Wb, BL, v, "Inner front", left="cut", right="cut", bottom="crease")
    g.rect(0, Wb + v, BL, gap, None, bottom="crease")
    g.rect(0, yF, BL, Hf, "Front wall", bottom="cut")

    left = Geometry("tray")
    leg = [(0, yF), (0, yF + Hf), (-ds, yF + Hf - slope * ds), (-ds + 0.2 * Hf, yF - rise), (-(Wb + sw), yF - rise),
           (-(Wb + sw), yF - rise + sd), (-Wb, yF - rise + sd), (-Wb, yF - rise)]
    _shape(left, leg, ["crease"] + ["cut"] * 6 + ["crease"], "Side wall")
    _shape(left, [(0, yF), (-Wb, yF - rise), (-Wb, yF - rise - gap), (0, yF - gap)], [None, "cut", "crease", None])
    dr = min(0.5 * v, Wb * 0.9 / 0.85)
    _shape(left, [(0, yF - gap), (-0.04 * Wb, yF - gap - dr), (-(Wb - 0.85 * dr), yF - rise - gap - 0.9 * dr),
                  (-Wb, yF - rise - gap)], ["cut", "cut", "cut", None], "Inner side")
    _put(g, left)
    _put(g, left, mx=BL / 2)

    g.joints = 0
    g.feature_panels = {"window": ["Header"], "handle_holes": ["Header"], "vents": ["Header"]}
    g.notes.append(f"Header {H:.0f} mm; tray front {v:.0f} mm; side walls run on behind the header as easel "
                   f"legs and slot into it")
    return g, [L, W, H], [round(BL + 2 * e, 1), round(ds + 2 * t, 1), round(H + t, 1)], t


# ---------------------------------------------------------------- 0874 shelf tray

@register("0874", "tray")
def d0874(L, W, H, t, form=None):
    """Open-backed shelf tray: end walls slope from H at the back to v at the front, rolled double and locked
    into the base; low front rolled over into an inner floor; tabs at the back of the base and floor."""
    g = Geometry("tray")
    v = _lip(H, t, 0.6, form)
    BL, BW = L + 4 * t, W + 2 * t
    Hb, Hf, gap = H + t, v + t, 2 * t
    td, sw = t + 1, _sw(t)
    bt, bd = 0.4 * BL, max(8.0, min(0.15 * BW, 40.0))     # back tab
    btab = [((BL - bt) / 2, (BL + bt) / 2)]

    edge = _tabbed((0, 0), (BL, 0), btab, bd, (0, -1))
    _shape(g, edge + [(BL, BW), (0, BW)], ["cut"] * (len(edge) - 1) + [None, "crease", None], "Base")
    g.panels[-1] = [0, 0, BL, BW, "Base"]
    g.rect(0, BW, BL, Hf, "Front lip")
    _shape(g, [(0, BW + Hf), (BL, BW + Hf), (BL - t, BW + Hf + gap), (t, BW + Hf + gap)],
           ["crease", "cut", "crease", "cut"])
    yi = BW + Hf + gap
    g.rect(t, yi, BL - 2 * t, v, "Inner front", left="cut", right="cut", bottom="crease")
    yfl = yi + v
    fl_len = BW - t
    fedge = _tabbed((BL - t, yfl + fl_len), (t, yfl + fl_len), [(a - t, b - t) for a, b in btab], bd, (0, 1))
    _shape(g, [(t, yfl), (BL - t, yfl)] + fedge, [None, "cut"] + ["cut"] * (len(fedge) - 1) + ["cut"],
           "Inner floor")
    g.panels[-1] = [t, yfl, BL - 2 * t, fl_len, "Inner floor"]

    left = Geometry("tray")
    D, C = (-Hb, 0.0), (-Hf, BW)
    hook = [(0.25 * Hb, 0.65 * Hb)]                          # corner hook on the back edge
    back = _tabbed((0, 0), D, hook, min(bd, 0.6 * Hb), (0, -1))
    _shape(left, [(0, BW)] + back + [C], [None] + ["cut"] * (len(back) - 1) + ["crease", None])
    left.panels.append([-Hb, 0, Hb, BW, "End"])
    ln = math.hypot(C[0] - D[0], C[1] - D[1])
    nx, ny = -BW / ln, (Hb - Hf) / ln                         # outward normal of the sloped crease
    D2, C2 = (D[0] + gap * nx, D[1] + gap * ny), (C[0] + gap * nx, C[1] + gap * ny)
    _shape(left, [D, C, C2, D2], [None, "cut", "crease", "cut"])
    M1, M2 = (D[0] + t * nx, D[1] + t * ny), (C[0] + t * nx, C[1] + t * ny)

    def on_slope(y):
        return (D[0] + (C[0] - D[0]) * y / BW, y)
    tabs = [(t + a, t + b) for a, b in _spans(BW - 2 * t, 2, 0.2, 80)]
    far = _tabbed((-t, BW - t), (-t, t), [(BW - t - b, BW - t - a) for a, b in tabs], td, (1, 0))
    inner = [on_slope(t), on_slope(BW - t)] + far
    inner = _clip([_reflect(p, M1, M2) for p in inner], 0, 1, BW - 0.5)
    _inner_shape(left, inner, C2, D2, "Inner end")
    _slots_v(left, 0, tabs, sw, 0, BW)
    df = min(1.3 * Hf, BL / 2 - 2)
    if df > Hf + 1:
        _shape(left, [(0, BW), (-Hf, BW), (-Hf, BW + df), (-(t + 2), BW + df), (-(t + 2), BW + Hf), (0, BW + Hf)],
               ["crease", "cut", "cut", "cut", "cut", "cut"], "Corner flap")
    else:
        _shape(left, [(0, BW), (-Hf, BW), (-Hf, BW + df), (0, BW + df)], ["crease", "cut", "cut", "cut"],
               "Corner flap")
        if df < Hf:
            left.line(0, BW + df, 0, BW + Hf, "cut")
    _put(g, left)
    _put(g, left, mx=BL / 2)

    g.joints = 0
    _tray_features(g, window="End", handles="Front lip", vents="Base")
    g.feature_panels["window"] = []
    g.notes.append(f"Open back; end walls {H:.0f} mm at the back sloping to a {v:.0f} mm front lip")
    return g, [L, W, H], [round(BL + 2 * t, 1), round(BW + 2 * t, 1), round(H + t, 1)], t


# ---------------------------------------------------------------- 0485 shipper-to-display

@register("0485", "rsc")
def d0485(L, W, H, t, form=None):
    """Ships closed as a box H high; opens into a counter tray with a low front (v) and sloping double end walls.
    Laid out as FEFCO: front, base, back, lid (folds in half), lid front flap, left to right; base W across,
    L down. The lid's side flaps hang off perforations and are torn away to open."""
    g = Geometry("rsc")
    v = _lip(H, t, 0.45, form)
    BWd, BLn = W + 2 * t, L + 4 * t
    Hb, Hf, gap = H + t, v + t, 2 * t
    td, sw = t + 1, _sw(t)
    LW = BWd + t                                   # lid spans the top
    xl = BWd + Hb
    ftabs = [(t + a, t + b) for a, b in _spans(BLn - 2 * t, 3, 0.14, 70)]

    g.rect(0, 0, BWd, BLn, "Base")
    _slots_v(g, 0, ftabs, sw, 0, BLn)
    _slots_v(g, BWd, ftabs, -sw, 0, BLn)
    g.rect(-Hf, 0, Hf, BLn, "Front lip")
    _rolled(g, -Hf, 0, BLn, v, t, ftabs, td, "Inner front", side=-1)
    g.rect(BWd, 0, Hb, BLn, "Back")
    g.rect(xl, 0, LW, BLn, "Lid", left="crease", right="crease")
    g.line(xl + LW / 2, 0, xl + LW / 2, BLn, "crease")
    g.rect(xl + LW, 0, Hb, BLn, "Lid flap", right="cut")

    end = Geometry("rsc")                           # everything above the base row; mirrored below
    A, B, C, D = (0.0, 0.0), (BWd, 0.0), (BWd, -Hb), (0.0, -Hf)
    _shape(end, [A, B, C, D], [None, None, "crease", None])
    end.panels.append([0, -Hb, BWd, Hb, "End"])
    ln = math.hypot(C[0] - D[0], C[1] - D[1])
    nx, ny = -(Hb - Hf) / ln, -BWd / ln
    D2, C2 = (D[0] + gap * nx, D[1] + gap * ny), (C[0] + gap * nx, C[1] + gap * ny)
    _shape(end, [D, C, C2, D2], [None, "cut", "crease", "cut"])
    M1, M2 = (D[0] + t * nx, D[1] + t * ny), (C[0] + t * nx, C[1] + t * ny)

    def on_slope(x):
        return (x, D[1] + (C[1] - D[1]) * x / BWd)
    etabs = [(t + a, t + b) for a, b in _spans(BWd - 2 * t, 2, 0.2, 80)]
    far = _tabbed((BWd - t, -t), (t, -t), [(BWd - t - b, BWd - t - a) for a, b in etabs], td, (0, 1))
    inner = [_reflect(p, M1, M2) for p in [on_slope(t), on_slope(BWd - t)] + far]
    inner = _clip(_clip(inner, 0, 1, -Hf - 0.5), 1, 0, BWd - 0.5)
    _inner_shape(end, inner, C2, D2, "Inner end")
    _slots_h(end, 0, etabs, sw, 0, BWd)
    df = max(10.0, min(2 * Hf, BLn / 2 - 2))        # front corner flap, behind the front roll
    _shape(end, [(0, 0), (0, -Hf), (-df, -Hf), (-df, 0)], ["crease", "cut", "cut", "cut"], "Corner flap")
    dw = 0.5 * BWd                                  # back corner wing, inside the end-wall roll
    tp = min(0.6 * Hb, (Hb - Hf) * dw / BWd + gap)
    _shape(end, [(BWd, 0), (xl, 0), (xl - tp, -dw), (BWd, -dw)], ["crease", "cut", "cut", "cut"], "Back flap")
    if Hb > dw:
        end.line(BWd, -dw, BWd, -Hb, "cut")
    dd = Hb - t                                     # lid side flaps, on perforations
    tpd = min(0.35 * dd, LW / 2 - 5)
    _shape(end, [(xl, 0), (xl + LW, 0), (xl + LW - tpd, -dd), (xl + tpd, -dd)], ["perf", "cut", "cut", "cut"],
           "Dust flap")
    end.line(xl + LW, 0, xl + LW + Hb, 0, "cut")
    _put(g, end)
    _put(g, end, my=BLn / 2)

    g.joints = 0
    g.feature_panels = {"window": ["Lid"], "handle_holes": ["Back"], "vents": ["Back"], "tear_strip": ["Back"]}
    g.notes.append(f"Ships closed {H:.0f} mm high; tear the lid's side flaps off along the perforations and "
                   f"stand the lid up as a header; front lip {v:.0f} mm")
    return g, [L, W, H], [round(BLn + 2 * t, 1), round(BWd + 2 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- 0818 display box with fold-in top

@register("0818", "rsc")
def d0818(L, W, H, t, form=None):
    """Glued four-panel body; at the top a band v and top flaps that fold in with corner lock tabs into slits;
    four 45-degree tapered bottom flaps that close the bottom edge to edge."""
    g = Geometry("rsc")
    PL, PW, BH = L + t, W + t, H + 2 * t
    gl = 35.0
    s = max(6.0, 2 * t + 2)
    v = max(15.0, min(0.2 * PW, 60.0))
    ft = max(20.0, min(0.32 * PW, PW / 2))
    fb = PW / 2
    xs = [gl, gl + PL, gl + PL + PW, gl + 2 * PL + PW, gl + 2 * PL + 2 * PW]
    yb, y0 = ft, ft + v                              # band top, body top
    y1 = y0 + BH
    names = ("Side", "End", "Side", "End")

    g.poly([(gl, y0), (0, y0 + 10), (0, y1 - 10), (gl, y1)], ["cut", "cut", "cut"])
    g.line(gl, y0, gl, y1, "crease")
    g.line(xs[-1], y0, xs[-1], y1, "cut")
    lg = min(6.0, v / 3)
    for i in range(4):
        a, b = xs[i], xs[i + 1]
        pw = b - a
        li = s / 2 if i > 0 else 0
        ri = s / 2 if i < 3 else 0
        g.rect(a, y0, pw, BH, names[i])
        if i < 3:
            g.line(b, y0, b, y1, "crease")
            g.line(b - s / 2, y0, b + s / 2, y0, "cut")       # slot bottom
        g.line(a + li, y0, b - ri, y0, "crease")
        g.line(a + li, 0, a + li, y0, "cut"); g.line(b - ri, 0, b - ri, y0, "cut")
        g.line(a + li, 0, b - ri, 0, "cut")
        g.area_mm2 += (pw - li - ri) * (ft + v)
        g.panels.append([a + li, yb, pw - li - ri, v, "Top band"])
        g.panels.append([a + li, 0, pw - li - ri, ft, "Top flap"])
        if i in (0, 2):                                         # slits for the end flaps' lock tabs
            gaps = []
            for c in (0.25, 0.75):
                x1, x2 = a + c * pw - 0.08 * pw, a + c * pw + 0.08 * pw
                g.poly([(x1, yb), (x1, yb - lg), (x2, yb - lg), (x2, yb)], ["cut", "cut", "cut"], area=False)
                gaps.append((x1 - a - li, x2 - a - li))
            _gapped(g, (a + li, yb), (b - ri, yb), gaps, "crease")
            cw = min(0.1 * pw, 25.0)                            # hinged corner lock tabs
            for xe, sg in ((a + li, 1), (b - ri, -1)):
                g.line(xe, 0.35 * ft, xe + sg * cw, 0.35 * ft, "crease")
                g.line(xe + sg * cw, 0, xe + sg * cw, 0.35 * ft, "cut")
        else:
            g.line(a + li, yb, b - ri, yb, "crease")
            for xe, sg in ((a + li + 0.1 * pw + 3, 1), (b - ri - 0.1 * pw - 3, -1)):
                g.poly([(xe, yb), (xe, yb - 2 * lg), (xe + sg * 0.08 * pw, yb - 2 * lg)], ["cut", "cut"], area=False)
        tp = min(fb, pw / 2)                                     # bottom flap, 45-degree tapers
        g.line(a, y1, b, y1, "crease")
        pts = [(a, y1), (a + tp, y1 + fb), (b - tp, y1 + fb), (b, y1)]
        g.poly(pts, ["cut", "cut" if b - tp > a + tp else None, "cut"], area=False)
        g.area_mm2 += (pw + max(0.0, pw - 2 * tp)) / 2 * fb
        g.panels.append([a, y1, pw, fb, "Bottom flap"])

    g.joints = 1
    g.feature_panels = {"window": ["Side"], "handle_holes": ["End"], "vents": ["End"], "tear_strip": ["Side", "End"]}
    g.notes.append(f"Top band {v:.0f} mm with fold-in top flaps {ft:.0f} mm locked by corner tabs; tapered "
                   f"bottom flaps close edge to edge (tape)")
    return g, [L, W, H], [round(L + 2 * t, 1), round(W + 2 * t, 1), round(H + 2 * t + v, 1)], t


# ---------------------------------------------------------------- 0825 dispenser box

@register("0825", "rsc")
def d0825(L, W, H, t, form=None):
    """Glued four-panel body (L, W, L, W wide, H high). One end half closed by a flap off the first L panel; the
    other half opens as a scoop hinged on the W panel, with curved side wings and a thumb notch. The far end
    closes with a tab-in-recess lock."""
    g = Geometry("rsc")
    PL, PW, BH = L + t, W + t, H + 2 * t
    gl = 35.0
    xs = [gl, gl + PL, gl + PL + PW, gl + 2 * PL + PW, gl + 2 * PL + 2 * PW]
    ww = 0.5 * PL                                    # dispensing opening = scoop depth = wing width
    f1 = PL - ww
    y0 = PW                                          # top of the body (scoop end)
    y1 = y0 + BH
    names = ("Side", "End", "Side", "End")

    g.poly([(gl, y0), (0, y0 + 10), (0, y1 - 10), (gl, y1)], ["cut", "cut", "cut"])
    g.line(gl, y0, gl, y1, "crease")
    g.line(xs[-1], y0, xs[-1], y1, "cut")
    for i in range(4):
        a, b = xs[i], xs[i + 1]
        g.rect(a, y0, b - a, BH, names[i])
        if i < 3:
            g.line(b, y0, b, y1, "crease")
        g.line(a, y1, b, y1, "crease")

    a0, b0, a1, b1, a2, b2, a3, b3 = xs[0], xs[1], xs[1], xs[2], xs[2], xs[3], xs[3], xs[4]
    # scoop end
    g.rect(a0, y0 - PW, f1, PW, "End flap", top="cut", left="cut", bottom="crease")
    sd = ww
    rn = min(0.15 * PW, 25.0, sd / 3)
    cx = (a1 + b1) / 2
    r = min(0.85 * ww, sd - 2)                       # curved shoulders of the scoop's side wings
    h1 = sd - r
    scoop = [(a1 - ww, y0), (a1 - ww, y0 - h1), (a1 - r, y0 - h1 + 0.05 * sd)]
    scoop += _arc(a1, y0 - sd + r, r, 180, 270, 6)
    scoop += _arc(cx, y0 - sd, rn, 180, 0, 6)       # thumb notch
    scoop += _arc(b1, y0 - sd + r, r, 270, 360, 6)
    scoop += [(b1 + r, y0 - h1 + 0.05 * sd), (b1 + ww, y0 - h1), (b1 + ww, y0)]
    g.poly(scoop + [scoop[0]], ["cut"] * (len(scoop) - 1) + [None])
    g.line(a0 + f1, y0 - PW, a0 + f1, y0 - h1, "cut")             # end flap edge above the wing
    g.line(a1 - ww, y0, a1, y0, "cut"); g.line(b1, y0, b1 + ww, y0, "cut")
    g.line(a1, y0, b1, y0, "crease")
    g.line(a1, y0, a1, y0 - sd, "crease"); g.line(b1, y0, b1, y0 - sd, "crease")
    g.panels.append([a1, y0 - sd, PW, sd, "Scoop"])
    dfl = 0.25 * PW
    tp = min(dfl, (PL - ww) / 2)
    _shape(g, [(b2 - (PL - ww), y0), (b2 - (PL - ww), y0 - dfl), (b2 - tp, y0 - dfl), (b2, y0)],
           [None, "cut", "cut", None], "Dust flap")
    if dfl > h1:
        g.line(b2 - (PL - ww), y0 - h1, b2 - (PL - ww), y0 - dfl, "cut")
    g.line(b2 - (PL - ww), y0, b2, y0, "crease")
    tp4 = min(dfl, PW / 3)
    _shape(g, [(a3, y0), (a3 + tp4, y0 - dfl), (b3 - tp4, y0 - dfl), (b3, y0)], ["cut", "cut", "cut", None],
           "Dust flap")
    g.line(a3, y0, b3, y0, "crease")
    # lock end: tab on the first L flap into a recess on the second
    db = 0.75 * PW
    tdp = 0.32 * db
    tw = 0.5 * PL
    ci = (PL - tw) / 2
    _shape(g, [(a0, y1), (a0 + ci, y1 + db - tdp), (a0 + ci, y1 + db), (b0 - ci, y1 + db), (b0 - ci, y1 + db - tdp),
               (b0, y1)], ["cut"] * 5 + [None], "Lock flap")
    c2 = (a2 + b2) / 2
    _shape(g, [(a2, y1), (a2, y1 + db), (c2 - tw / 2 - 1, y1 + db), (c2 - tw / 2 - 1, y1 + db - tdp),
               (c2 + tw / 2 + 1, y1 + db - tdp), (c2 + tw / 2 + 1, y1 + db), (b2, y1 + db), (b2, y1)],
           ["cut"] * 7 + [None], "Lock flap")
    dd = 0.48 * PW
    st = 0.23 * dd
    _shape(g, [(a1, y1), (a1, y1 + dd), (a1 + 0.48 * PW, y1 + dd), (a1 + 0.48 * PW, y1 + dd - st), (b1, y1)],
           ["cut"] * 4 + [None], "Dust flap")
    _shape(g, [(a3, y1), (b3 - 0.48 * PW, y1 + dd - st), (b3 - 0.48 * PW, y1 + dd), (b3, y1 + dd), (b3, y1)],
           ["cut"] * 4 + [None], "Dust flap")

    g.joints = 1
    g.feature_panels = {"window": ["Side"], "handle_holes": ["Side"], "vents": ["End"], "tear_strip": ["End"]}
    g.notes.append(f"Dispensing end: half closed by a flap, half opens as a scoop {sd:.0f} mm deep; "
                   f"stands on its W x H face with L upright (FEFCO lettering)")
    return g, [L, W, H], [round(L + 2 * t, 1), round(W + 2 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- 0830 floor display stand

def _shelves(form):
    if isinstance(form, str) and form.lower().startswith("shelves:"):
        try:
            return max(1, min(8, int(form.split(":", 1)[1])))
        except ValueError:
            pass
    return 3


@register("0830", "rsc")
def d0830(L, W, H, t, form=None):
    """Body: inner strip, side, back, side, inner strip (H high); the sides are rolled double, the strips lock
    into slots in the back and carry push-in shelf supports. Each shelf is a separate piece: doubled top, side
    tabs and a back lip."""
    n = _shelves(form)
    g = Geometry("rsc")
    PW, PL, Ws = W + t, L + 4 * t, W
    gap, td, sw = 2 * t, t + 1, _sw(t)
    X = [0.0]
    for w in (Ws, gap, PW, PL, PW, gap, Ws):
        X.append(X[-1] + w)
    xb = X[3]                                        # back panel from xb to xb + PL
    lt = max(2.0, min(40.0, 0.05 * H))
    ltabs = [(max(2.0, c * H - lt / 2), max(2.0, c * H - lt / 2) + lt) for c in (0.055, 0.325, 0.625, 0.925)]
    pitch = H / (n + 1)
    lb = min(max(10.0, min(0.25 * W, 25.0)), 0.3 * pitch)    # shelf back lip
    th = min(max(12.0, min(0.2 * W, 30.0)), 0.3 * pitch)     # shelf support tab height
    levels = [H - k * H / (n + 1) - th for k in range(1, n + 1)]

    left = _tabbed((0, H), (0, 0), [(H - b, H - a) for a, b in ltabs], td, (-1, 0))
    right = _tabbed((X[-1], 0), (X[-1], H), ltabs, td, (1, 0))
    outline = left[:-1] + [(0, 0), (X[-1], 0)] + right[1:] + [(0, H)]
    g.poly(outline + [outline[0]], ["cut"] * len(outline))
    labels = ["Inner side", None, "End", "Back", "End", None, "Inner side"]
    for i, lab in enumerate(labels):
        if lab:
            g.panels.append([X[i], 0, X[i + 1] - X[i], H, lab])
    for i in (1, 2, 5, 6):
        g.line(X[i], 0, X[i], H, "crease")
    _slots_v(g, X[3], ltabs, sw, 0, H)
    _slots_v(g, X[4], ltabs, -sw, 0, H)
    for y in levels:
        for xa in (X[0], X[6]):                      # push-in shelf supports on the strips
            x1, x2 = xa + 0.19 * Ws, xa + 0.81 * Ws
            g.line(x1, y, x2, y, "crease")
            g.poly([(x1, y), (x1, y + th), (x2, y + th), (x2, y)], ["cut", "cut", "cut"], area=False)
        x1, x2 = xb + 0.24 * PL, xb + 0.76 * PL      # back slit for the shelf lip
        g.poly([(x1, y + th + lb), (x1, y + th), (x2, y + th), (x2, y + th + lb)], ["cut", "cut", "cut"], area=False)

    Ls, Wsh = L - 2, W - t
    st = max(15.0, min(0.25 * W, 40.0))
    ins = 0.19 * Wsh
    sh = Geometry("rsc")
    sh.rect(0, 0, Ls, Wsh, "Shelf", top="cut", left="cut", right="cut", bottom="crease")
    sh.rect(0, Wsh, Ls, gap, None, left="cut", right="cut", bottom="crease")
    yu = Wsh + gap
    sh.rect(0, yu, Ls, Wsh, "Shelf under", bottom="crease")
    for xe, sg in ((0, -1), (Ls, 1)):
        sh.line(xe, yu, xe, yu + ins, "cut"); sh.line(xe, yu + Wsh - ins, xe, yu + Wsh, "cut")
        c = min(8.0, st / 2)
        _shape(sh, [(xe, yu + ins), (xe + sg * (st - c), yu + ins), (xe + sg * st, yu + ins + c),
                    (xe + sg * st, yu + Wsh - ins - c), (xe + sg * (st - c), yu + Wsh - ins), (xe, yu + Wsh - ins)],
               ["cut"] * 5 + ["crease"], "Shelf tab")
    c = min(8.0, lb / 2)
    _shape(sh, [(0, yu + Wsh), (Ls, yu + Wsh), (Ls, yu + Wsh + lb - c), (Ls - c, yu + Wsh + lb),
                (c, yu + Wsh + lb), (0, yu + Wsh + lb - c)], [None] + ["cut"] * 5, "Shelf lip")
    sh_h = yu + Wsh + lb
    x0 = X[-1] + td + GAP + st
    stack_vertical = n * (sh_h + GAP) - GAP <= max(H, sh_h)
    for k in range(n):
        if stack_vertical:
            _put(g, sh, dx=x0, dy=k * (sh_h + GAP))
        else:
            _put(g, sh, dx=x0 + k * (Ls + 2 * st + GAP), dy=0)

    g.pieces = 1 + n
    g.joints = 0
    g.feature_panels = {"window": ["Back"], "handle_holes": ["End"], "vents": ["End"], "tear_strip": ["Back"]}
    g.notes.append(f"{n} shelves, each a separate piece; sides rolled double and locked into the back; no glue")
    return g, [L, W, H], [round(PL + 2 * t, 1), round(PW + 2 * t, 1), round(H, 1)], t

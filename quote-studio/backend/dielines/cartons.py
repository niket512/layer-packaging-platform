"""Product cartons drawn exactly (FEFCO 02xx / 04xx / 07xx / 08xx constructions, drawings ours).

TUCK reverse tuck end, 0215 snap-bottom tuck box, 0240 hang-tab box, 0443 upright hinged-lid box,
0713 crash-lock tuck box, 0717 bottle carrier, 0730 hexagon box, 0886 auto-bottom e-commerce box.

Conventions follow dieline._tuck: panels are inside + t (L + t, W + t, H + t), the glue flap is on the left,
x to the right, y down. Body panels are `Back` / `Front` (L × H) and `End` (W × H). For the four-panel cartons
the glue flap is on the Back panel, which also carries the hinged lid (as FEFCO draws it), so the lid tucks
into the Front.
"""
import math

from dieline import Geometry, register, _outer, carton_glue_flap


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _gl(t):
    """Glue flap width: 15 mm on carton board, 26-32 mm on corrugated."""
    return carton_glue_flap() if t <= 0.6 else min(35.0, 25.0 + t)


def _arc(cx, cy, r, a0, a1, n=4):
    """Points on a circle (y down) from angle a0 to a1 (degrees, 0 = +x, 90 = +y)."""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def _circle(cx, cy, r, n=20):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def _body(g, L, W, H, t, yt, names=("Back", "End", "Front", "End")):
    """Glue flap + four panels (L, W, L, W) from y = yt. Returns the panel edges xs and the body bottom yb."""
    PL, PW, BH = L + t, W + t, H + t
    gl = _gl(t)
    xs = [gl, gl + PL, gl + PL + PW, gl + 2 * PL + PW, gl + 2 * PL + 2 * PW]
    yb = yt + BH
    tp = min(8.0, 0.2 * BH)
    g.poly([(gl, yt), (0, yt + tp), (0, yb - tp), (gl, yb)], ["cut"] * 3)
    g.line(gl, yt, gl, yb, "crease")
    g.panels.append([0, yt, gl, BH, "Glue flap"])
    for i, name in enumerate(names):
        a, b = xs[i], xs[i + 1]
        g.rect(a, yt, b - a, BH, name)
        if i < 3:
            g.line(b, yt, b, yb, "crease")
    g.line(xs[-1], yt, xs[-1], yb, "cut")
    return xs, yb


def _plain(g, a, b, edge):
    g.line(a, edge, b, edge, "cut")


def _tuck_lid(g, a, b, edge, sgn, depth, T, rounded=True):
    """Hinged lid (depth deep) with a tuck flap T deep, slit locks at the tuck crease ends."""
    def Y(d):
        return edge + sgn * d
    s = 2.0
    g.line(a, edge, b, edge, "crease")
    g.line(a, edge, a, Y(depth), "cut")
    g.line(b, edge, b, Y(depth), "cut")
    g.line(a, Y(depth), a + s, Y(depth), "cut")
    g.line(b - s, Y(depth), b, Y(depth), "cut")
    g.line(a + s, Y(depth), b - s, Y(depth), "crease")
    g.area_mm2 += (b - a) * depth
    g.panels.append([a, min(edge, Y(depth)), b - a, depth, "Lid"])
    c = min(0.65 * T, 0.2 * (b - a))
    if rounded:                                                  # corrugated: rounded tuck corners
        if sgn < 0:
            pts = ([(a + s, Y(depth))] + _arc(a + s + c, Y(depth + T) + c, c, 180, 270) +
                   _arc(b - s - c, Y(depth + T) + c, c, 270, 360) + [(b - s, Y(depth))])
        else:
            pts = ([(a + s, Y(depth))] + _arc(a + s + c, Y(depth + T) - c, c, 180, 90) +
                   _arc(b - s - c, Y(depth + T) - c, c, 90, 0) + [(b - s, Y(depth))])
    else:                                                        # carton board: tapered tuck shoulders
        pts = [(a + s, Y(depth)), (a + s + c, Y(depth + T)), (b - s - c, Y(depth + T)), (b - s, Y(depth))]
    g.poly(pts, ["cut"] * (len(pts) - 1))
    g.panels.append([a, min(Y(depth), Y(depth + T)), b - a, T, "Tuck"])


def _dust(g, a, b, edge, sgn, D, taper_a=0.0, taper_b=0.0, label="Dust flap"):
    """Dust flap D deep, 1 mm clear of the neighbouring panels; tapers on the a / b side at the free edge."""
    def Y(d):
        return edge + sgn * d
    g.line(a, edge, a + 1, edge, "cut")
    g.line(b - 1, edge, b, edge, "cut")
    g.line(a + 1, edge, b - 1, edge, "crease")
    pts = [(a + 1, edge), (a + 1 + taper_a, Y(D)), (b - 1 - taper_b, Y(D)), (b - 1, edge)]
    g.poly(pts, ["cut"] * 3)
    g.panels.append([a, min(edge, Y(D)), b - a, D, label])


def _carton_dust(g, a, b, edge, sgn, D):
    """Folding-carton dust flap: shoulder taper on the lid side, short taper on the hinge side."""
    def Y(d):
        return edge + sgn * d
    w = b - a
    g.line(a, edge, a + 1, edge, "cut")
    g.line(b - 1, edge, b, edge, "cut")
    g.line(a + 1, edge, b - 1, edge, "crease")
    pts = [(a + 1, edge), (a + 3, Y(D)), (b - min(0.3 * w, 0.6 * D), Y(D)), (b - 1, Y(0.3 * D)), (b - 1, edge)]
    g.poly(pts, ["cut"] * 4)
    g.panels.append([a, min(edge, Y(D)), w, D, "Dust flap"])


# ---------------------------------------------------------------- bottoms

def _snap_bottom(g, xs, yb, PW):
    """1-2-3 snap-lock bottom (FEFCO 0215 / 0240): notched Back flap, hooked End flaps, Front flap with a tab."""
    nd = _clamp(0.14 * PW, 6.0, 30.0)                            # notch / tab depth
    Db = 0.5 * PW + nd                                           # flaps overlap past the centre
    PL = xs[1] - xs[0]
    nw = 0.42 * PL                                               # notch in the Back flap
    tw = max(10.0, nw - 6.0)                                     # Front tab, clear of the notch
    a, b = xs[0], xs[1]
    c = (a + b) / 2
    g.poly([(a, yb), (a, yb + Db), (c - nw / 2, yb + Db), (c - nw / 2, yb + Db - nd), (c + nw / 2, yb + Db - nd),
            (c + nw / 2, yb + Db), (b, yb + Db), (b, yb)], ["cut"] * 7)
    g.panels.append([a, yb, b - a, Db, "Lock flap"])
    a, b = xs[1], xs[2]
    g.poly([(a, yb), (a + PW / 2, yb + Db - 1.5 * nd), (a + PW / 2, yb + Db), (b, yb + Db), (b, yb)], ["cut"] * 4)
    g.panels.append([a, yb, b - a, Db, "Lock flap"])
    a, b = xs[2], xs[3]
    c = (a + b) / 2
    g.poly([(a, yb), (c - tw / 2, yb + Db - nd), (c - tw / 2, yb + Db), (c + tw / 2, yb + Db),
            (c + tw / 2, yb + Db - nd), (b, yb)], ["cut"] * 5)
    g.panels.append([a, yb, b - a, Db, "Lock flap"])
    a, b = xs[3], xs[4]
    g.poly([(a, yb), (a, yb + Db), (a + PW / 2, yb + Db), (a + PW / 2, yb + Db - 1.5 * nd), (b, yb)], ["cut"] * 4)
    g.panels.append([a, yb, b - a, Db, "Lock flap"])
    for i in range(4):
        g.line(xs[i], yb, xs[i + 1], yb, "crease")
    return Db


def _crash_bottom(g, xs, yb, PW, t, side_panels=(0, 2), end_panels=(1, 3)):
    """Crash-lock (auto) bottom as FEFCO 0713: L flaps with a lock step at W/2 and a 45° glue crease,
    pre-glued at the factory to the tapered W flaps."""
    h = PW / 2
    ex = _clamp(0.14 * PW, 8.0, 30.0)
    D = h + ex
    n = 2.0 + t                                                  # relief notch at the glue corner
    for i in side_panels:
        a, b = xs[i], xs[i + 1]
        tp = 0.05 * PW
        pts = [(a, yb), (a + tp, yb + D), (b - 0.85 * PW, yb + D), (b - 0.67 * PW, yb + D - 0.8 * ex),
               (b - 0.67 * PW, yb + h), (b - h, yb + h), (b - h + ex, yb + D), (b - 1, yb + D),
               (b - 1, yb + 2 * n), (b - n, yb + n), (b, yb)]
        g.poly(pts, ["cut"] * (len(pts) - 1))
        g.line(b - n - 1, yb + n + 1, b - h + 0.05 * PW, yb + h - 0.05 * PW, "crease")     # glue fold
        g.line(a, yb, b, yb, "crease")
        g.panels.append([a, yb, b - a, D, "Lock flap"])
    for i in end_panels:
        a, b = xs[i], xs[i + 1]
        g.poly([(a, yb), (a + 0.05 * PW, yb + h), (b - h, yb + h), (b, yb)], ["cut"] * 3)
        g.line(a, yb, b, yb, "crease")
        g.panels.append([a, yb, b - a, h, "Lock flap"])
    return D


# ---------------------------------------------------------------- TUCK (reverse tuck end)

@register("TUCK", "tuck_end")
def d_tuck(L, W, H, t, form=None):
    """Reverse tuck end: lid hinged on the Back at the top, on the Front at the bottom; dust flaps on the ends."""
    g = Geometry("tuck_end")
    PL, PW, BH = L + t, W + t, H + t
    corr = t > 0.6
    T = min(_clamp(0.3 * PW, 12.0, 25.0) + t, 0.6 * BH)          # tuck goes into the Front / Back panel
    D = min(0.6 * PW, 0.45 * PL)
    yt = PW + T
    xs, yb = _body(g, L, W, H, t, yt, ("Front", "End", "Back", "End"))
    _tuck_lid(g, xs[2], xs[3], yt, -1, PW, T, rounded=corr)
    for i in (1, 3):
        _carton_dust(g, xs[i], xs[i + 1], yt, -1, D)
    _plain(g, xs[0], xs[1], yt)
    _tuck_lid(g, xs[0], xs[1], yb, 1, PW, T, rounded=corr)
    for i in (1, 3):
        _carton_dust(g, xs[i], xs[i + 1], yb, 1, D)
    _plain(g, xs[2], xs[3], yb)
    g.joints = 1
    g.feature_panels = {"window": ["Front"], "handle_holes": ["End"], "vents": ["End"]}
    if T < _clamp(0.3 * PW, 12.0, 25.0) + t:
        g.notes.append("Tuck depth limited by the panel height")
    return g, [L, W, H], _outer(L, W, H, t), t


# ---------------------------------------------------------------- 0215 snap-bottom tuck box

@register("0215", "tuck_end")
def d0215(L, W, H, t, form=None):
    g = Geometry("tuck_end")
    PL, PW, BH = L + t, W + t, H + t
    T = min(_clamp(0.15 * PW, 12.0, 30.0) + t, 0.6 * BH)
    D = min(0.36 * PW, 0.45 * PL)
    yt = PW + T
    xs, yb = _body(g, L, W, H, t, yt)
    _tuck_lid(g, xs[0], xs[1], yt, -1, PW, T, rounded=t > 0.6)
    _dust(g, xs[1], xs[2], yt, -1, D)
    _dust(g, xs[3], xs[4], yt, -1, D)
    _plain(g, xs[2], xs[3], yt)
    _snap_bottom(g, xs, yb, PW)
    g.joints = 1
    g.feature_panels = {"window": ["Front"], "handle_holes": ["End"], "vents": ["End"]}
    return g, [L, W, H], _outer(L, W, H, t), t


# ---------------------------------------------------------------- 0240 hang-tab box

def _euro_slot(cx, cy, hw=15.0, hs=3.0, r=5.0):
    """Euro hang slot: a horizontal slot 2·hw × 2·hs with a round centre hole of radius r."""
    phi = math.degrees(math.asin(hs / r))
    pts = [(cx - hw, cy), (cx - hw + hs, cy - hs)]
    pts += [(cx + r * math.cos(math.radians(a)), cy - r * math.sin(math.radians(a)))
            for a in [180 - phi - (180 - 2 * phi) * k / 6 for k in range(7)]]
    pts += [(cx + hw - hs, cy - hs), (cx + hw, cy), (cx + hw - hs, cy + hs)]
    pts += [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
            for a in [phi + (180 - 2 * phi) * k / 6 for k in range(7)]]
    pts += [(cx - hw + hs, cy + hs)]
    return pts


@register("0240", "tuck_end")
def d0240(L, W, H, t, form=None):
    """Snap-bottom tuck box whose Back panel runs up into a double-layer header with a euro hang slot."""
    g = Geometry("tuck_end")
    PL, PW, BH = L + t, W + t, H + t
    T = min(_clamp(0.15 * PW, 12.0, 30.0) + t, 0.6 * BH)
    D = min(0.55 * PW, 0.45 * PL)
    V = _clamp(0.45 * PL, 35.0, 60.0)                            # header above the box top
    Vf = V                                                       # fold-back layer
    yt = max(PW + T, V + Vf)
    xs, yb = _body(g, L, W, H, t, yt)
    a, b = xs[0], xs[1]
    g.line(a, yt, a, yt - V - Vf, "cut")
    g.line(b, yt, b, yt - V - Vf, "cut")
    g.line(a, yt - V - Vf, b, yt - V - Vf, "cut")
    g.line(a, yt - V, b, yt - V, "crease")
    g.area_mm2 += (b - a) * (V + Vf)
    g.panels.append([a, yt - V, b - a, V, "Header"])
    g.panels.append([a, yt - V - Vf, b - a, Vf, "Header fold"])
    hw = min(15.0, 0.3 * (b - a))
    for cy in (yt - V / 2, yt - V - Vf / 2):                     # slot through both layers, mirrored on the fold
        g.hole(_euro_slot((a + b) / 2, cy, hw=hw, hs=min(3.0, 0.2 * hw), r=min(5.0, 0.33 * hw)))
    _dust(g, xs[1], xs[2], yt, -1, D, taper_a=0.12 * PW)         # tapers clear of the header
    _dust(g, xs[3], xs[4], yt, -1, D, taper_b=0.12 * PW)
    _tuck_lid(g, xs[2], xs[3], yt, -1, PW, T, rounded=t > 0.6)
    _snap_bottom(g, xs, yb, PW)
    g.joints = 1
    g.feature_panels = {"window": ["Front"], "handle_holes": ["End"], "vents": ["End"]}
    g.notes.append(f"Hang header {V:.0f} mm, double layer, euro slot")
    return g, [L, W, H], _outer(L, W, H, t), t


# ---------------------------------------------------------------- 0443 upright hinged-lid box

@register("0443", "tuck_end")
def d0443(L, W, H, t, form=None):
    """One-piece folder, no glue seam: Front | Base | Back | Lid + tuck side by side, L running down the blank.
    The Back's end flaps (with dust wings) and the Front's end flaps make double-wall ends."""
    g = Geometry("tuck_end")
    FH, BW, BB, LW = H + t, W + t, H + t, W + 2 * t               # column widths: front, base, back, lid
    BL = L + 2 * t                                               # panel length (down the blank)
    T = min(_clamp(0.3 * W, 15.0, 30.0) + t, 0.6 * FH)           # tuck goes inside the Front
    Ef, Eb = W, W + t                                            # end flap depths: front (inner), back (outer)
    gap = t + 1.0                                                # slot between the wings and the base / lid
    x0, x1, x2, x3, x4 = 0.0, FH, FH + BW, FH + BW + BB, FH + BW + BB + LW
    E = max(Ef, Eb)
    yt, yb = E, E + BL
    g.rect(x0, yt, FH, BL, "Front", left="cut")
    g.rect(x1, yt, BW, BL, "Base")
    g.rect(x2, yt, BB, BL, "Back")
    g.rect(x3, yt, LW, BL, "Lid")
    for x in (x1, x2, x3):
        g.line(x, yt, x, yb, "crease")
    tw = min(0.2 * BL, 0.65 * T)
    pts = ([(x4, yt)] + _arc(x4 + T - tw, yt + tw, tw, 270, 360) + _arc(x4 + T - tw, yb - tw, tw, 0, 90) + [(x4, yb)])
    g.poly(pts, ["cut"] * (len(pts) - 1))
    g.line(x4, yt, x4, yb, "crease")
    g.panels.append([x4, yt, T, BL, "Tuck"])
    taper = min(0.35 * LW, 0.3 * Eb)
    for top in (True, False):
        s = -1 if top else 1
        edge = yt if top else yb

        def Y(d):
            return edge + s * d
        # Front end flap (inner layer), clear of the base wing by a slot
        g.line(x0, edge, x1 - gap, edge, "crease")
        g.line(x1 - gap, edge, x1, edge, "cut")
        g.poly([(x0, edge), (x0, Y(Ef)), (x1 - gap, Y(Ef)), (x1 - gap, edge)], ["cut"] * 3)
        g.panels.append([x0, min(edge, Y(Ef)), FH - gap, Ef, "Inner end"])
        # Back end flap (outer end wall) with a wing each side
        g.line(x2, edge, x3, edge, "crease")
        for x in (x2, x3):                                       # wing hinges; the slot ends are cut
            g.line(x, edge, x, Y(gap), "cut")
            g.line(x, Y(gap), x, Y(Eb), "crease")
        g.line(x2, Y(Eb), x3, Y(Eb), "cut")
        g.area_mm2 += BB * Eb
        g.panels.append([x2, min(edge, Y(Eb)), BB, Eb, "End"])
        g.poly([(x2, Y(gap)), (x1, Y(gap)), (x1, Y(Eb)), (x2, Y(Eb))], ["cut"] * 3)          # base-side wing
        g.line(x1, edge, x2, edge, "cut")
        g.line(x1, edge, x1, Y(gap), "cut")
        g.panels.append([x1, min(Y(gap), Y(Eb)), BW, Eb - gap, "Dust flap"])
        g.poly([(x3, Y(gap)), (x4, Y(gap)), (x4, Y(Eb - taper)), (x3 + taper, Y(Eb)), (x3, Y(Eb))], ["cut"] * 4)
        g.line(x3, edge, x4, edge, "cut")
        g.line(x4, edge, x4, Y(gap), "cut")
        g.panels.append([x3, min(Y(gap), Y(Eb)), LW, Eb - gap, "Dust flap"])
    g.joints = 0
    g.feature_panels = {"window": ["Front"], "handle_holes": ["End"], "vents": ["End"]}
    g.notes.append("No glue seam: the ends lock by folding (double-wall ends)")
    return g, [L, W, H], [round(L + 4 * t, 1), round(W + 2 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- 0713 crash-lock tuck box

@register("0713", "crash_lock")
def d0713(L, W, H, t, form=None):
    """Tuck lid hinged on the Back, dust flaps on the ends, ready-glued crash-lock bottom."""
    g = Geometry("crash_lock")
    PL, PW, BH = L + t, W + t, H + t
    T = min(_clamp(0.15 * PW, 12.0, 30.0) + t, 0.6 * BH)
    D = min(0.5 * PW, 0.45 * PL)
    yt = PW + T
    xs, yb = _body(g, L, W, H, t, yt)
    _tuck_lid(g, xs[0], xs[1], yt, -1, PW, T, rounded=t > 0.6)
    _dust(g, xs[1], xs[2], yt, -1, D)
    _dust(g, xs[3], xs[4], yt, -1, D)
    _plain(g, xs[2], xs[3], yt)
    _crash_bottom(g, xs, yb, PW, t)
    g.joints, g.lock_bottom = 1, True
    g.feature_panels = {"window": ["Front"], "handle_holes": ["End"], "vents": ["End"]}
    return g, [L, W, H], _outer(L, W, H, t), t


# ---------------------------------------------------------------- 0717 bottle carrier

def _hand_hole(g, x0, y0, w, h, cushion):
    """Rounded hand hole; with a cushion flap hinged on its top edge (the flap stays, the rest is stripped)."""
    r = min(4.0, h / 3)
    if cushion:
        fd, i = 0.34 * h, min(4.0, w / 8)
        pts = ([(x0 + i, y0)] + _arc(x0 + r, y0 + r, r, 270, 180, 2) + _arc(x0 + r, y0 + h - r, r, 180, 90, 2) +
               _arc(x0 + w - r, y0 + h - r, r, 90, 0, 2) + _arc(x0 + w - r, y0 + r, r, 0, -90, 2) +
               [(x0 + w - i, y0), (x0 + w - 2 * i, y0 + fd), (x0 + 2 * i, y0 + fd)])
        g.hole(pts)
        g.line(x0 + i, y0, x0 + w - i, y0, "crease")
    else:
        g.hole(_arc(x0 + r, y0 + r, r, 180, 270, 2) + _arc(x0 + w - r, y0 + r, r, 270, 360, 2) +
               _arc(x0 + w - r, y0 + h - r, r, 0, 90, 2) + _arc(x0 + r, y0 + h - r, r, 90, 180, 2))


@register("0717", "crash_lock")
def d0717(L, W, H, t, form=None):
    """Basket carrier (FEFCO 0717): crash-lock bottom, gabled end walls, three sloping partitions folded out of
    each side wall, two handle panels and a centre handle wall hinged in the middle of the last end wall.
    FEFCO proportions are L = 1.5 W, giving 3 × 2 square cells."""
    g = Geometry("crash_lock")
    PL, PW, BH = L + t, W + t, H + t
    h = PW / 2                                                   # half end wall = partition depth
    sp = PL / 3                                                  # partition pitch along the side
    dd = BH / 2                                                  # partition drop
    gb = BH / 4                                                  # gable shoulder below the peak
    Hh = _clamp(0.75 * BH, 70.0, 130.0)                          # handle above the box
    gx = max(4.0, 0.07 * PW)
    yt = Hh
    yb = yt + BH
    s1 = h + gx
    e1, s2 = s1 + PL, s1 + PL + PW
    e2 = s2 + PL
    X = e2 + PW
    xc = e2 + h                                                  # centre wall hinge
    body = [(s1 - h - gx, yb), (s1 - h - gx, yt + 0.6 * gx), (s1 - h, yt),
            (s1 - h, yt - Hh), (s1 - h + PL, yt - Hh), (s1 - h + PL, yt), (e1, yt + gb), (e1 + h, yt),
            (s2 - h, yt - Hh), (s2 - h + PL, yt - Hh), (s2 - h + PL, yt), (e2, yt + gb), (xc, yt),
            (xc, yt - Hh), (xc + PL, yt - Hh), (xc + PL, yt + BH / 2), (X, yt + BH / 2), (X, yb)]
    g.poly(body, ["cut"] * (len(body) - 1))
    g.line(s1 - h - gx, yb, s1, yb, "cut")
    g.line(xc, yt + BH / 2, X, yt + BH / 2, "cut")               # centre wall free of the end wall below it
    g.line(xc, yt, xc, yt + BH / 2, "crease")
    for x, y0 in ((s1, yt), (e1, yt + gb), (s2, yt), (e2, yt + gb)):
        g.line(x, y0, x, yb, "crease")
    for s in (s1, s2):
        for k in range(3):                                       # sloping partitions: diagonal cuts, hinge creases
            g.line(s - h + k * sp, yt, s + (k + 1) * sp, yt + dd, "cut")
        for k in (1, 2):
            g.line(s + k * sp, yt, s + k * sp, yt + dd, "crease")
    g.panels += [[s1 - h - gx, yt, h + gx, BH, "Glue flap"], [s1, yt, PL, BH, "Side"], [e1, yt, PW, BH, "End"],
                 [s2, yt, PL, BH, "Side"], [e2, yt, PW, BH, "End"]]
    hw = min(max(0.5 * PL, 80.0), PL - 40.0, 100.0)
    hh = min(30.0, 0.42 * Hh)
    hy = yt - Hh + max(0.29 * Hh, (0.6 * Hh - hh) / 2)
    yc = yt - 0.4 * Hh                                           # handle fold
    sq = _clamp(0.11 * Hh, 6.0, 12.0)
    for x0, cushion, label in ((s1 - h, True, "Handle"), (s2 - h, True, "Handle"), (xc, False, "Centre handle")):
        cx = x0 + PL / 2
        _hand_hole(g, cx - hw / 2, hy, hw, hh, cushion)
        segs = [(x0, cx - hw / 2), (cx + hw / 2, x0 + PL)] if hy < yc < hy + hh else [(x0, x0 + PL)]
        if not cushion:                                          # lock squares either side of the hole
            for qx in (x0 + 4, x0 + PL - 4 - sq):
                g.hole([(qx, yc - sq / 2), (qx + sq, yc - sq / 2), (qx + sq, yc + sq / 2), (qx, yc + sq / 2)])
            segs = [(x0, x0 + 4), (x0 + 4 + sq, cx - hw / 2), (cx + hw / 2, x0 + PL - 4 - sq), (x0 + PL - 4, x0 + PL)]
        for u, v in segs:
            g.line(u, yc, v, yc, "crease")
        g.panels.append([x0, yt - Hh, PL, Hh, label])
    g.panels.append([xc, yt, PL, BH / 2, "Centre wall"])
    _crash_bottom(g, [s1, e1, s2, e2, X], yb, PW, t)
    g.joints, g.lock_bottom = 1, True
    g.feature_panels = {"window": ["-"], "handle_holes": ["-"], "vents": ["End"], "tear_strip": ["-"]}
    g.notes.append(f"Cells {sp:.0f} × {h:.0f} mm (3 × 2); handle {Hh:.0f} mm above the box, hand hole {hw:.0f} mm")
    if abs(PL - 1.5 * PW) > 0.15 * PL:
        g.notes.append("Partitions are drawn for L = 1.5 W; at this size the cells are not square")
    return g, [L, W, H], [round(L + 2 * t, 1), round(W + 2 * t, 1), round(H + Hh + t, 1)], t


# ---------------------------------------------------------------- 0730 hexagon box

def _hex(x3, edge, a, Lh, Wh, sgn):
    """Hexagon hinged on the flat edge (x3, edge)-(x3 + a, edge), across corners Lh, across flats Wh."""
    k = (Lh - a) / 2
    return [(x3, edge), (x3 + a, edge), (x3 + a + k, edge + sgn * Wh / 2), (x3 + a, edge + sgn * Wh),
            (x3, edge + sgn * Wh), (x3 - k, edge + sgn * Wh / 2)]


def _edge_tuck(g, p, q, T, centre):
    """Tuck flap on the hexagon edge p-q, folding away from `centre`."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    ln = math.hypot(dx, dy)
    ux, uy = dx / ln, dy / ln
    nx, ny = -uy, ux
    mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    if (mx + nx - centre[0]) ** 2 + (my + ny - centre[1]) ** 2 < (mx - centre[0]) ** 2 + (my - centre[1]) ** 2:
        nx, ny = -nx, -ny
    c = min(0.8 * T, 0.25 * ln)
    pts = [p, (p[0] + ux * c + nx * T, p[1] + uy * c + ny * T), (q[0] - ux * c + nx * T, q[1] - uy * c + ny * T), q]
    g.poly(pts, ["cut"] * 3)
    g.line(p[0], p[1], q[0], q[1], "crease")


@register("0730", "crash_lock")
def d0730(L, W, H, t, form=None):
    """Hexagonal carton: six walls, hexagon lid with two tucks and three dust flaps, hexagon base with two
    ready-glued lock flaps. The hexagon is across corners L and across flats W (regular when W = 0.87 L)."""
    g = Geometry("crash_lock")
    Lh, Wh, BH = L + t, W + t, H + t
    a = Lh / 2                                                   # the two flat walls
    k = (Lh - a) / 2
    c = math.hypot(k, Wh / 2)                                    # the four slanted walls
    slope = k / (Wh / 2)                                         # x run per unit depth of a slanted hex edge
    gl = _gl(t)
    widths = [c, c, a, c, c, a]
    xs = [gl]
    for w in widths:
        xs.append(xs[-1] + w)
    T = _clamp(0.15 * c, 8.0, 20.0) + t
    yt = Wh + T + 2
    yb = yt + BH
    tp = min(8.0, 0.2 * BH)
    g.poly([(gl, yt), (0, yt + tp), (0, yb - tp), (gl, yb)], ["cut"] * 3)
    g.line(gl, yt, gl, yb, "crease")
    g.panels.append([0, yt, gl, BH, "Glue flap"])
    for i in range(6):
        g.rect(xs[i], yt, widths[i], BH, "Wall")
        g.line(xs[i + 1], yt, xs[i + 1], yb, "crease" if i < 5 else "cut")
    x3 = xs[2]
    # lid: hexagon on wall 3, tucks on the two far slanted edges
    lid = _hex(x3, yt, a, Lh, Wh, -1)
    g.poly(lid + [lid[0]], [None, "cut", None, "cut", None, "cut"])
    g.line(x3, yt, x3 + a, yt, "crease")
    cen = (x3 + a / 2, yt - Wh / 2)
    _edge_tuck(g, lid[2], lid[3], T, cen)
    _edge_tuck(g, lid[4], lid[5], T, cen)
    g.panels.append([x3 - k, yt - Wh, Lh, Wh, "Lid"])
    # dust flaps on walls 2, 4, 6; walls 1 and 5 plain
    df = min(0.43 * c, 0.45 * c / max(slope, 1e-6))
    _plain(g, xs[0], xs[1], yt)
    _plain(g, xs[4], xs[5], yt)
    for i, o in ((1, 1), (3, -1)):                               # wall 2: lid edge on its right; wall 4: on its left
        a_, b_ = xs[i], xs[i + 1]
        if o > 0:
            pts = [(a_ + 1, yt), (a_ + 1, yt - df), (b_ - 1.5 - df * slope, yt - df), (b_ - 1.5, yt)]
            g.line(a_, yt, a_ + 1, yt, "cut")
            g.line(b_ - 1.5, yt, b_, yt, "cut")
        else:
            pts = [(a_ + 1.5, yt), (a_ + 1.5 + df * slope, yt - df), (b_ - 1, yt - df), (b_ - 1, yt)]
            g.line(a_, yt, a_ + 1.5, yt, "cut")
            g.line(b_ - 1, yt, b_, yt, "cut")
        g.poly(pts, ["cut"] * 3)
        g.line(pts[0][0], yt, pts[-1][0], yt, "crease")
        g.panels.append([a_, yt - df, b_ - a_, df, "Dust flap"])
    _dust(g, xs[5], xs[6], yt, -1, df)
    # base: hexagon on wall 3, lock flaps on walls 1 and 5 reaching under walls 2 and 4, small flaps on 2 and 4
    base = _hex(x3, yb, a, Lh, Wh, 1)
    g.poly(base + [base[0]], [None, "cut", "cut", "cut", "cut", "cut"])
    g.line(x3, yb, x3 + a, yb, "crease")
    g.panels.append([x3 - k, yb, Lh, Wh, "Base"])
    ds, dl = 0.4 * c, 0.67 * c
    e1 = max(0.05 * c, 2.5)
    for _ in range(20):                                          # keep the small flap clear of the base hexagon
        if c - 1.5 - ds * slope - (e1 + 0.2 * c) >= 0.15 * c:
            break
        ds *= 0.85
    for _ in range(20):                                          # and the lock flap clear of it too
        y2 = min(dl - 0.2 * c, ds + 0.25 * c)
        if (e1 - 1.5 + 0.2 * c * y2 / ds + 3 <= c - y2 * slope and 0.15 * c + 3 <= c - dl * slope) or dl < 0.35 * c:
            break
        dl *= 0.9
    for lock, small, o in ((0, 1, 1), (4, 3, -1)):
        piv = xs[lock + 1] if o > 0 else xs[lock]                # the edge shared with the small-flap wall
        far = xs[lock] if o > 0 else xs[lock + 1]

        def P(dx, dy):
            return (piv + o * dx, yb + dy)
        y2 = min(dl - 0.2 * c, ds + 0.25 * c)
        run = 0.2 * c * y2 / ds
        lock_pts = [(far, yb), (far + o * 0.19 * c, yb + 0.33 * c), (far + o * 0.19 * c, yb + dl),
                    P(0.15 * c, dl), P(e1 - 1.5 + run, y2), P(e1 - 1.5, 0)]
        g.poly(lock_pts, ["cut"] * 5)
        g.line(far, yb, piv, yb, "crease")
        g.line(*P(-0.01 * c, 0.07 * c), *P(-0.32 * c, 0.6 * c), "crease")       # glue fold
        g.panels.append([min(far, piv + o * 0.3 * c), yb, abs(piv - far) + 0.3 * c, dl, "Lock flap"])
        sa, sb = (xs[small], xs[small + 1])
        if o > 0:                                                # wall 2: base hexagon on its right
            sm = [(sa + e1, yb), (sa + e1 + 0.2 * c, yb + ds), (sb - 1.5 - ds * slope, yb + ds), (sb - 1.5, yb)]
        else:                                                    # wall 4: base hexagon on its left
            sm = [(sa + 1.5, yb), (sa + 1.5 + ds * slope, yb + ds), (sb - e1 - 0.2 * c, yb + ds), (sb - e1, yb)]
        g.poly(sm, ["cut"] * 3)
        g.line(sm[0][0], yb, sm[-1][0], yb, "crease")
        g.panels.append([sa, yb, sb - sa, ds, "Lock flap"])
        g.line(piv, yb, P(e1, 0)[0], yb, "cut")
        g.line(sm[-1][0] if o > 0 else sm[0][0], yb, x3 if o > 0 else x3 + a, yb, "cut")
    _plain(g, xs[5], xs[6], yb)
    g.joints, g.lock_bottom = 1, True
    g.feature_panels = {"window": ["Wall"], "handle_holes": ["-"], "vents": ["Wall"]}
    g.notes.append(f"Hexagon walls {a:.0f} mm (×2) and {c:.0f} mm (×4)")
    return g, [L, W, H], _outer(L, W, H, t), t


# ---------------------------------------------------------------- 0886 auto-bottom e-commerce box

@register("0886", "crash_lock")
def d0886(L, W, H, t, form=None):
    """Crash-lock e-commerce box: lid with a self-adhesive seal flap and tear zip, inner flap and dust flaps
    under it; the long bottom flap's tab locks into a slot at the Back's bottom crease."""
    g = Geometry("crash_lock")
    PL, PW, BH = L + t, W + t, H + t
    S = max(10.0, min(_clamp(0.3 * PW, 40.0, 60.0), BH - 5))                # seal flap, folds down over the Front
    D = min(0.66 * PW, 0.45 * PL)
    yt = PW + S
    xs, yb = _body(g, L, W, H, t, yt)
    a, b = xs[0], xs[1]
    g.line(a, yt, b, yt, "crease")
    g.line(a, yt, a, yt - PW, "cut")
    g.line(b, yt, b, yt - PW, "cut")
    g.line(a, yt - PW, b, yt - PW, "crease")
    g.area_mm2 += PL * PW
    g.panels.append([a, yt - PW, PL, PW, "Lid"])
    r = min(4.0, 0.2 * S)
    pts = ([(a, yt - PW)] + _arc(a + r, yt - PW - S + r, r, 180, 270, 2) +
           _arc(b - r, yt - PW - S + r, r, 270, 360, 2) + [(b, yt - PW)])
    g.poly(pts, ["cut"] * (len(pts) - 1))
    zy = yt - PW - 0.5 * S
    g.line(a, zy - 2, b, zy - 2, "perf")                          # tear zip between the two adhesive strips
    g.line(a, zy + 2, b, zy + 2, "perf")
    g.panels.append([a, yt - PW - S, PL, S, "Seal flap"])
    _dust(g, xs[1], xs[2], yt, -1, D)
    _dust(g, xs[3], xs[4], yt, -1, D)
    _dust(g, xs[2], xs[3], yt, -1, PW - t - 1, label="Inner flap")
    # bottom: Back flap W/2, End flaps with 45° glue folds, Front flap the full base depth with a locking tab
    h = PW / 2
    a, b = xs[0], xs[1]
    g.poly([(a, yb), (a + 0.044 * PW, yb + h), (b - 0.044 * PW, yb + h), (b, yb)], ["cut"] * 3)
    g.line(b - 0.015 * PW, yb + 0.056 * PW, b - 0.117 * PW, yb + 0.46 * PW, "crease")
    g.panels.append([a, yb, PL, h, "Lock flap"])
    tw, td = _clamp(0.19 * PW, 15.0, 40.0), max(3.0, t + 2)
    c = (a + b) / 2
    sh = 2 * t + 2                                               # tab slot across the Back's bottom crease
    g.hole([(c - tw / 2 - 1, yb - sh / 2), (c + tw / 2 + 1, yb - sh / 2), (c + tw / 2 + 1, yb + sh / 2),
            (c - tw / 2 - 1, yb + sh / 2)], slot=True)
    g.line(a, yb, c - tw / 2 - 1, yb, "crease")
    g.line(c + tw / 2 + 1, yb, b, yb, "crease")
    for i in (1, 3):
        a, b = xs[i], xs[i + 1]
        u = PW
        g.poly([(a, yb), (a + 0.047 * u, yb + 0.047 * u), (a + 0.015 * u, yb + 0.08 * u), (a + 0.015 * u, yb + 0.58 * u),
                (a + 0.417 * u, yb + 0.58 * u), (a + 0.5 * u, yb + 0.5 * u), (b - 0.2 * u, yb + 0.5 * u), (b, yb)],
               ["cut"] * 7)
        g.line(a + 0.076 * u, yb + 0.076 * u, a + 0.46 * u, yb + 0.46 * u, "crease")
        g.line(a, yb, b, yb, "crease")
        g.panels.append([a, yb, b - a, 0.58 * u, "Lock flap"])
    a, b = xs[2], xs[3]
    c = (a + b) / 2
    g.poly([(a, yb), (a + 0.088 * PW, yb + PW), (c - tw / 2, yb + PW), (c - tw / 2, yb + PW + td),
            (c + tw / 2, yb + PW + td), (c + tw / 2, yb + PW), (b - 0.088 * PW, yb + PW), (b, yb)], ["cut"] * 7)
    g.line(b - 0.015 * PW, yb + 0.056 * PW, b - 0.255 * PW, yb + 0.95 * PW, "crease")
    g.line(a, yb, b, yb, "crease")
    g.panels.append([a, yb, PL, PW + td, "Lock flap"])
    g.joints, g.lock_bottom = 1, True
    g.feature_panels = {"window": ["Lid"], "handle_holes": ["End"], "vents": ["End"], "tear_strip": ["Seal flap"]}
    g.notes.append("Seal flap carries two self-adhesive strips (first close and return) either side of the tear zip")
    return g, [L, W, H], _outer(L, W, H, t), t

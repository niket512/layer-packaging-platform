"""Slotted cartons drawn exactly (FEFCO 02xx and the slotted-type 04xx, 06xx, 07xx, 08xx designs).

Conventions follow dieline._slotted: panels are inside size + t, the body is H + 2t between the flap creases
(H + t with one open end), slots are 2t + 2 wide, the glue flap is 35 mm and tapered. Each body edge is closed
panel by panel: a flap function draws its outline and crease and the rest of the edge is cut, so slots and open
edges come out right whatever mix of flaps a design has.
"""
import math

from dieline import Geometry, _outer, _stadium, fol, glue_flap, register, rsc

GL = 35.0                       # glue flap width (mm)
GAP = 20.0                      # gap between pieces of a multi-piece design
BUILTIN = "Built-in"            # feature_panels target that matches no panel: the design has the feature drawn in


def _slot(t):
    return max(6.0, 2 * t + 2)


# ---------------------------------------------------------------- helpers

def _body(g, widths, names, BH, glue="left", gl=None, y0=0.0):
    """Panels side by side with creases between them and a glue flap on one end (or none). Returns the panel x's.
    Top and bottom edges are left to _edge(). gl: glue flap width (default: the factory's, else GL = 35 mm)."""
    gl = glue_flap() if gl is None else gl
    if gl <= 0:                                     # the factory joins edge to edge: no flap
        glue = "none"
    x0 = gl if glue == "left" else 0.0
    xs = [x0]
    for w in widths:
        xs.append(xs[-1] + w)
    y1 = y0 + BH
    for i, name in enumerate(names):
        g.rect(xs[i], y0, xs[i + 1] - xs[i], BH, name)
        if i < len(names) - 1:
            g.line(xs[i + 1], y0, xs[i + 1], y1, "crease")
    tp = min(10.0, BH * 0.2)
    if glue == "left":
        g.poly([(x0, y0), (0, y0 + tp), (0, y1 - tp), (x0, y1)], ["cut"] * 3)
        g.line(x0, y0, x0, y1, "crease")
        g.line(xs[-1], y0, xs[-1], y1, "cut")
    elif glue == "right":
        X = xs[-1]
        g.poly([(X, y0), (X + gl, y0 + tp), (X + gl, y1 - tp), (X, y1)], ["cut"] * 3)
        g.line(X, y0, X, y1, "crease")
        g.line(x0, y0, x0, y1, "cut")
    else:
        g.line(x0, y0, x0, y1, "cut")
        g.line(xs[-1], y0, xs[-1], y1, "cut")
    return xs


def _edge(g, xs, y, sgn, flaps, s):
    """Close one body edge. flaps[i] is fn(g, a, b, li, ri, y, sgn) -> (x0, x1) crease span drawn, or None for a
    plain cut edge. li/ri are the half-slot insets. Whatever the flaps leave uncovered on the edge is cut."""
    n = len(xs) - 1
    spans = []
    for i in range(n):
        f = flaps[i]
        if f:
            li = s / 2 if i > 0 else 0.0
            ri = s / 2 if i < n - 1 else 0.0
            spans.append(f(g, xs[i], xs[i + 1], li, ri, y, sgn))
    x = xs[0]
    for c0, c1 in sorted(spans):
        if c0 > x + 1e-6:
            g.line(x, y, c0, y, "cut")
        x = max(x, c1)
    if xs[-1] > x + 1e-6:
        g.line(x, y, xs[-1], y, "cut")


def _flap(g, y, sgn, pts, kinds=None, label=None, crease=True):
    """A flap outline from pts [(x, d)] (d = distance out from the edge), first and last point on the edge.
    Draws the outline (cut unless kinds says otherwise), the hinge crease, counts its area once."""
    P = [(x, y + sgn * d) for x, d in pts]
    g.poly(P, kinds or ["cut"] * (len(P) - 1))
    if crease:
        g.line(P[-1][0], y, P[0][0], y, "crease")
    x0, x1 = min(P[0][0], P[-1][0]), max(P[0][0], P[-1][0])
    if label:
        dmax = max(d for _, d in pts)
        g.panels.append([x0, y if sgn > 0 else y - dmax, x1 - x0, dmax, label])
    return x0, x1


def _hline(g, x0, x1, y, sgn, d, kind="crease"):
    g.line(x0, y + sgn * d, x1, y + sgn * d, kind)


def _label(g, x0, x1, y, sgn, d0, d1, label):
    ya, yb = y + sgn * d0, y + sgn * d1
    g.panels.append([min(x0, x1), min(ya, yb), abs(x1 - x0), abs(yb - ya), label])


def _arc(cx, cd, r, a0, a1, n=4):
    """Points on an arc in (x, d) space, angles in degrees, d pointing away from the body."""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             cd + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def _rounded_end(x0, x1, d_base, d_top, r):
    """Outline from (x0, d_base) up to a rounded-corner end at d_top and back down to (x1, d_base)."""
    r = max(0.0, min(r, (x1 - x0) / 2, d_top - d_base))
    if r < 1:
        return [(x0, d_base), (x0, d_top), (x1, d_top), (x1, d_base)]
    return ([(x0, d_base)] + _arc(x0 + r, d_top - r, r, 180, 90) + _arc(x1 - r, d_top - r, r, 90, 0)
            + [(x1, d_base)])


def _hole_rect(g, x0, y0, x1, y1):
    g.hole([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


# ---------------------------------------------------------------- flap shapes (fn(g, a, b, li, ri, y, sgn))

def rect_flap(D, label=None):
    def f(g, a, b, li, ri, y, sgn):
        return _flap(g, y, sgn, [(a + li, 0), (a + li, D), (b - ri, D), (b - ri, 0)], label=label)
    return f


def tuck_lid(D, T, r, lid="Lid"):
    """Hinged lid D deep with a tuck strip T deep (rounded corners) that tucks inside the front wall."""
    def f(g, a, b, li, ri, y, sgn):
        A, B = a + li, b - ri
        pts = [(A, 0)] + _rounded_end(A, B, D, D + T, r) + [(B, 0)]
        span = _flap(g, y, sgn, pts)
        _hline(g, A, B, y, sgn, D)
        _label(g, A, B, y, sgn, 0, D, lid)
        _label(g, A, B, y, sgn, D, D + T, "Tuck")
        return span
    return f


def snap_notch(D):
    """1-2-3 bottom, flap 1: full-depth flap with a notch in the middle that takes the tab of flap 3."""
    def f(g, a, b, li, ri, y, sgn):
        A, B = a + li, b - ri
        p = B - A
        wn, n = 0.38 * p, 0.22 * D
        m = (A + B) / 2
        return _flap(g, y, sgn, [(A, 0), (A, D), (m - wn / 2, D), (m - wn / 2, D - n), (m + wn / 2, D - n),
                                  (m + wn / 2, D), (B, D), (B, 0)], label="Lock flap")
    return f


def snap_diag(D, side):
    """1-2-3 bottom, end flaps: a 45-degree cut on the side next to the notched flap."""
    def f(g, a, b, li, ri, y, sgn):
        A, B = a + li, b - ri
        k = 0.5 * (B - A)
        dd = min(0.64 * D, k)
        if side == "left":
            pts = [(A, 0), (A + k, dd), (A + k, D), (B, D), (B, 0)]
        else:
            pts = [(A, 0), (A, D), (B - k, D), (B - k, dd), (B, 0)]
        return _flap(g, y, sgn, pts, label="Lock flap")
    return f


def snap_tab(D):
    """1-2-3 bottom, flap 3: tapered both sides to a centre tab that locks into the notch."""
    def f(g, a, b, li, ri, y, sgn):
        A, B = a + li, b - ri
        p = B - A
        k = 0.33 * p
        dd = min(0.64 * D, k)
        return _flap(g, y, sgn, [(A, 0), (A + k, dd), (A + k, D), (B - k, D), (B - k, dd), (B, 0)],
                     label="Lock flap")
    return f


def crash_long(D):
    """Crash-lock bottom, long-wall flap: notched edge and a 45-degree glue fold from the corner; the triangle
    beyond the fold is pre-glued to the next end flap."""
    def f(g, a, b, li, ri, y, sgn):
        A, B = a + li, b - ri
        n = 0.2 * D
        xr = B - (D - n)                                    # notch top right = foot of the 45-degree fold
        wt, wl, wr = 0.28 * D, 0.29 * D, 0.21 * D
        room = xr - (A + 6)
        if wt + wl > room:
            k = max(0.0, room) / (wt + wl)
            wt, wl = wt * k, wl * k
        tp = min(5.0, 0.1 * D)
        span = _flap(g, y, sgn, [(A, 0), (A + tp, D), (xr - wt - wl, D), (xr - wt, D - n), (xr, D - n),
                                  (xr + wr, D), (B, D), (B, 0)], label="Lock flap")
        g.line(B, y, xr, y + sgn * (D - n), "crease")
        return span
    return f


def crash_end(D):
    """Crash-lock bottom, end-wall flap: square on the hinge side, 45-degree cut towards the next panel."""
    def f(g, a, b, li, ri, y, sgn):
        A, B = a + li, b - ri
        Dw = min(D, B - A - 8)
        tp = min(4.0, 0.1 * Dw)
        return _flap(g, y, sgn, [(A, 0), (A + tp, Dw), (B - Dw, Dw), (B, 0)], label="Lock flap")
    return f


def _rsc_flaps(W, t, n=4):
    f = (W + 2 * t) / 2
    return [rect_flap(f)] * n


def _finish(g, joints=None, lock_bottom=None, notes=(), pieces=1, feature_panels=None):
    if joints is not None:
        g.joints = joints
    if lock_bottom is not None:
        g.lock_bottom = lock_bottom
    g.pieces = pieces
    if feature_panels:
        g.feature_panels = feature_panels
    g.notes.extend(notes)
    return g


def _lwlw(L, W, t):
    return [L + t, W + t, L + t, W + t], ["Side", "End", "Side", "End"]


# ---------------------------------------------------------------- 0200 / 0201 / 0202 / 0203

@register("0200", "hsc")
def d0200(L, W, H, t, form=None):
    """Open-top slotted carton: bottom flaps only (½W). Corrected from dieline.hsc: the open top has one fold,
    so the body is H + t, not H + 2t."""
    g = Geometry("hsc")
    s = _slot(t)
    widths, names = _lwlw(L, W, t)
    BH = H + t
    xs = _body(g, widths, names, BH)
    _edge(g, xs, 0, -1, [None] * 4, s)
    _edge(g, xs, BH, 1, _rsc_flaps(W, t), s)
    return _finish(g, joints=1), [L, W, H], [round(L + 2 * t, 1), round(W + 2 * t, 1), round(H + t, 1)], t


@register("0201", "rsc")
def d0201(L, W, H, t, form=None):
    """Regular slotted carton: the base generator matches FEFCO 0201 (four ½W flaps each end, glue flap)."""
    g, inner, outer, t = rsc(L, W, H, t)
    return _finish(g, joints=1), inner, outer, t


@register("0202", "rsc")
def d0202(L, W, H, t, form=None):
    """Overlap slotted carton: all flaps ½(W + o), so the outer flaps overlap by o."""
    g = Geometry("rsc")
    s = _slot(t)
    o = round(min(max(20.0, 0.15 * W), 60.0, W / 2), 1)
    f = (W + 2 * t + o) / 2
    widths, names = _lwlw(L, W, t)
    BH = H + 2 * t
    xs = _body(g, widths, names, BH)
    _edge(g, xs, 0, -1, [rect_flap(f)] * 4, s)
    _edge(g, xs, BH, 1, [rect_flap(f)] * 4, s)
    return (_finish(g, joints=1, notes=[f"Outer flaps overlap by {o:.0f} mm"]), [L, W, H], _outer(L, W, H, t), t)


@register("0203", "fol")
def d0203(L, W, H, t, form=None):
    """Full-overlap slotted carton: the base generator matches FEFCO 0203 (all flaps W deep)."""
    g, inner, outer, t = fol(L, W, H, t)
    return _finish(g, joints=1), inner, outer, t


# ---------------------------------------------------------------- 0210 / 0212: hinged tuck lid

def _tuck_parts(L, W, H, t):
    D = W + 2 * t                                           # lid spans the top
    T = min(max(15.0, 0.2 * W), 40.0, max(10.0, 0.8 * H))   # tuck strip into the front wall
    Dd = min(0.62 * (W + t), 0.48 * L)                      # dust flaps under the lid
    return D, T, Dd


@register("0210", "rsc")
def d0210(L, W, H, t, form=None):
    """Hinged tuck lid on the back wall at both ends, dust flaps on the end walls, the front wall plain."""
    g = Geometry("rsc")
    s = _slot(t)
    D, T, Dd = _tuck_parts(L, W, H, t)
    widths, names = _lwlw(L, W, t)
    names = ["Back", "End", "Front", "End"]
    BH = H + 2 * t
    xs = _body(g, widths, names, BH)
    _edge(g, xs, 0, -1, [tuck_lid(D, T, min(10.0, T / 2)), rect_flap(Dd, "Dust flap"), None,
                         rect_flap(Dd, "Dust flap")], s)
    _edge(g, xs, BH, 1, [tuck_lid(D, T, min(10.0, T / 2), lid="Bottom"), rect_flap(Dd, "Dust flap"), None,
                         rect_flap(Dd, "Dust flap")], s)
    notes = [f"Tuck strip {T:.0f} mm, both ends"]
    if T < 0.2 * W:
        notes.append("Tuck depth limited by the panel")
    return _finish(g, joints=1, notes=notes), [L, W, H], _outer(L, W, H, t), t


@register("0212", "rsc")
def d0212(L, W, H, t, form=None):
    """Hinged tuck lid on top with dust flaps; ½W slotted flaps underneath."""
    g = Geometry("rsc")
    s = _slot(t)
    D, T, Dd = _tuck_parts(L, W, H, t)
    widths, _ = _lwlw(L, W, t)
    names = ["Back", "End", "Front", "End"]
    BH = H + 2 * t
    xs = _body(g, widths, names, BH)
    _edge(g, xs, 0, -1, [tuck_lid(D, T, min(10.0, T / 2)), rect_flap(Dd, "Dust flap"), None,
                         rect_flap(Dd, "Dust flap")], s)
    _edge(g, xs, BH, 1, _rsc_flaps(W, t), s)
    notes = [f"Tuck strip {T:.0f} mm"]
    if T < 0.2 * W:
        notes.append("Tuck depth limited by the panel")
    return _finish(g, joints=1, notes=notes), [L, W, H], _outer(L, W, H, t), t


# ---------------------------------------------------------------- 0216 / 0217 / 0222: 1-2-3 snap-lock bottom

def _snap_depth(W, t):
    return 0.65 * (W + t)


@register("0216", "rsc")
def d0216(L, W, H, t, form=None):
    """½W slotted flaps on top; 1-2-3 snap-lock bottom (notched flap, two 45-degree end flaps, tab flap)."""
    g = Geometry("rsc")
    s = _slot(t)
    D = _snap_depth(W, t)
    widths, names = _lwlw(L, W, t)
    BH = H + 2 * t
    xs = _body(g, widths, names, BH)
    _edge(g, xs, 0, -1, _rsc_flaps(W, t), s)
    _edge(g, xs, BH, 1, [snap_notch(D), snap_diag(D, "left"), snap_tab(D), snap_diag(D, "right")], s)
    return (_finish(g, joints=1, notes=["1-2-3 snap-lock bottom: folds in without tape or glue"]),
            [L, W, H], _outer(L, W, H, t), t)


def _handle_h(W):
    return min(max(40.0, 0.4 * W), 70.0)


def _hand_hole(g, cx, cy, p, hh):
    w, h = min(90.0, 0.55 * p), min(28.0, 0.5 * hh)
    if w < 2 * h:
        w = 2 * h
    g.hole(_stadium(cx, cy, w, h))


@register("0217", "rsc")
def d0217(L, W, H, t, form=None):
    """Gable carry box: the long walls rise through a ½W slope panel to a handle panel with a hand hole and corner
    notches; the end walls carry slotted gable flaps; 1-2-3 snap-lock bottom."""
    g = Geometry("rsc")
    s = _slot(t)
    f = (W + t) / 2
    hh = _handle_h(W)
    D = _snap_depth(W, t)
    sw = max(3.0, t + 1)
    widths, names = _lwlw(L, W, t)
    BH = H + 2 * t

    def handle(g, a, b, li, ri, y, sgn):
        A, B = a + li, b - ri
        v = min(12.0, 0.2 * hh, 0.1 * (B - A))
        top = f + hh
        span = _flap(g, y, sgn, [(A, 0), (A, top), (A + v, top - v), (A + 2 * v, top), (B - 2 * v, top),
                                  (B - v, top - v), (B, top), (B, 0)])
        _hline(g, A, B, y, sgn, f)
        _label(g, A, B, y, sgn, 0, f, "Top flap")
        _label(g, A, B, y, sgn, f, top, "Handle")
        _hand_hole(g, (A + B) / 2, y + sgn * (f + hh / 2), B - A, hh)
        return span

    def gable(g, a, b, li, ri, y, sgn):
        A, B = a + li, b - ri
        m = (A + B) / 2
        ap = min(f, (B - A) / 2)
        span = _flap(g, y, sgn, [(A, 0), (m - 3, ap - 3), (m + 3, ap - 3), (B, 0)], label="Gable flap")
        y0, y1 = y + sgn * 1, y + sgn * 0.75 * ap
        _hole_rect(g, m - sw / 2, min(y0, y1), m + sw / 2, max(y0, y1))
        return span

    xs = _body(g, widths, names, BH)
    _edge(g, xs, 0, -1, [handle, gable, handle, gable], s)
    _edge(g, xs, BH, 1, [snap_notch(D), snap_diag(D, "left"), snap_tab(D), snap_diag(D, "right")], s)
    fp = {"handle_holes": [BUILTIN]}
    return (_finish(g, joints=1, feature_panels=fp,
                    notes=[f"Handle panel {hh:.0f} mm with hand holes (part of the design)",
                           "1-2-3 snap-lock bottom"]),
            [L, W, H], [round(L + 2 * t, 1), round(W + 2 * t, 1), round(H + 2 * t + hh, 1)], t)


@register("0222", "rsc")
def d0222(L, W, H, t, form=None):
    """Tall carry box: the long walls carry a slit ½W top flap and a chamfered handle panel with a hand hole; the
    end walls carry tall slit flaps with a lip; 1-2-3 snap-lock bottom. Glue flap on the end wall."""
    g = Geometry("rsc")
    s = _slot(t)
    f = (W + t) / 2
    hh = _handle_h(W)
    lip = min(12.0, 0.25 * hh)
    D = _snap_depth(W, t)
    sw = max(3.0, t + 1)
    widths = [W + t, L + t, W + t, L + t]
    names = ["End", "Side", "End", "Side"]
    BH = H + 2 * t

    def slit(g, m, y, sgn, d1):
        y0, y1 = y, y + sgn * d1
        _hole_rect(g, m - sw / 2, min(y0, y1), m + sw / 2, max(y0, y1))

    def end_flap(g, a, b, li, ri, y, sgn):
        A, B = a + li, b - ri
        m = (A + B) / 2
        P = [(x, y + sgn * d) for x, d in [(A, 0)] + _rounded_end(A, B, f + hh, f + hh + lip, 4) + [(B, 0)]]
        g.poly(P, ["cut"] * (len(P) - 1))
        for x0, x1 in ((A, m - sw / 2), (m + sw / 2, B)):
            g.line(x0, y, x1, y, "crease")
        for x0, x1 in ((A, m - sw / 2), (m + sw / 2, B)):
            g.line(x0, y + sgn * (f + hh), x1, y + sgn * (f + hh), "crease")
        slit(g, m, y, sgn, f + hh)
        _label(g, A, B, y, sgn, 0, f + hh, "End flap")
        return A, B

    def handle(g, a, b, li, ri, y, sgn):
        A, B = a + li, b - ri
        m = (A + B) / 2
        cx = min(0.6 * hh, 0.2 * (B - A))
        P = [(x, y + sgn * d) for x, d in [(A, 0), (A, f), (A + cx, f + hh), (B - cx, f + hh), (B, f), (B, 0)]]
        g.poly(P, ["cut"] * 5)
        for x0, x1 in ((A, m - sw / 2), (m + sw / 2, B)):
            g.line(x0, y, x1, y, "crease")
            g.line(x0, y + sgn * f, x1, y + sgn * f, "crease")
        slit(g, m, y, sgn, f)
        _label(g, A, B, y, sgn, 0, f, "Top flap")
        _label(g, A, B, y, sgn, f, f + hh, "Handle")
        _hand_hole(g, m, y + sgn * (f + hh / 2), B - A - 2 * cx, hh)
        return A, B

    xs = _body(g, widths, names, BH)
    _edge(g, xs, 0, -1, [end_flap, handle, end_flap, handle], s)
    _edge(g, xs, BH, 1, [snap_diag(D, "right"), snap_notch(D), snap_diag(D, "left"), snap_tab(D)], s)
    fp = {"handle_holes": [BUILTIN]}
    return (_finish(g, joints=1, feature_panels=fp,
                    notes=[f"Handle panel {hh:.0f} mm with hand holes (part of the design)",
                           "1-2-3 snap-lock bottom"]),
            [L, W, H], [round(L + 2 * t, 1), round(W + 2 * t, 1), round(H + 2 * t + hh, 1)], t)


# ---------------------------------------------------------------- 0409: slotted hinged-lid box

@register("0409", "rsc")
def d0409(L, W, H, t, form=None):
    """One slotted blank run sideways: front | base | back | lid | lid front, each L long, with H-deep flaps at
    both ends (the base flaps are the end walls). No glue joint."""
    g = Geometry("rsc")
    s = _slot(t)
    cols = [(H + t, "Front", "Inner end"), (W + 2 * t, "Base", "End"), (H + t, "Back", "Inner end"),
            (W + 3 * t, "Lid", "Lid end"), (H, "Lid front", "Lid corner")]
    BL = L + 2 * t
    xs = [0.0]
    for w, _, _ in cols:
        xs.append(xs[-1] + w)
    for i, (w, name, _) in enumerate(cols):
        lid = i >= 3
        y0, y1 = (-t, BL + t) if lid else (0.0, BL)
        g.rect(xs[i], y0, w, y1 - y0, name)
        if i < len(cols) - 1:
            g.line(xs[i + 1], max(0.0, y0), xs[i + 1], min(BL, y1), "crease")
    g.line(xs[0], 0, xs[0], BL, "cut")
    g.line(xs[-1], -t, xs[-1], BL + t, "cut")
    n = len(cols)
    edges = [((-t, BL + t) if i >= 3 else (0.0, BL)) for i in range(n)]
    for i, (w, _, flap) in enumerate(cols):
        li = s / 2 if i > 0 else 0.0
        ri = s / 2 if i < n - 1 else 0.0
        A, B = xs[i] + li, xs[i + 1] - ri
        Df = H if i >= 3 else H + t
        for y, sgn in ((edges[i][0], -1), (edges[i][1], 1)):
            _flap(g, y, sgn, [(A, 0), (A, Df), (B, Df), (B, 0)], label=flap)
    for j in range(1, n):                                   # slot bottoms, with the step where the lid starts
        for k in (0, 1):
            yl, yr = edges[j - 1][k], edges[j][k]
            g.line(xs[j] - s / 2, yl, xs[j], yl, "cut")
            g.line(xs[j], yl, xs[j], yr, "cut")
            g.line(xs[j], yr, xs[j] + s / 2, yr, "cut")
    return (_finish(g, joints=0, notes=["Folded and locked by the packer: no factory joint"],
                    feature_panels={"window": ["Lid"], "handle_holes": ["End"]}),
            [L, W, H], [round(L + 4 * t, 1), round(W + 3 * t, 1), round(H + 2 * t, 1)], t)


# ---------------------------------------------------------------- 0610: bliss box (wrap + two end panels)

@register("0610", "rsc")
def d0610(L, W, H, t, form=None):
    """Body wrap (lip | front | base | back | lid, all L long) and two end panels with glue flaps on four sides,
    glued inside the wrap. Three pieces."""
    v = min(max(15.0, 0.15 * W), 30.0, 0.3 * H)
    body = Geometry("rsc")
    cols = [(v, "Lip"), (H + t, "Front"), (W + t, "Base"), (H + t, "Back"), (W + 2 * t, "Lid")]
    BL = L + 2 * t
    x = 0.0
    for i, (w, name) in enumerate(cols):
        body.rect(x, 0, w, BL, name, top="cut", bottom="cut", left="cut" if i == 0 else None,
                  right="crease" if i < len(cols) - 1 else "cut")
        x += w
    g = body
    _, _, bx, _ = body.bounds()
    for k in range(2):
        e = Geometry("rsc")
        e.rect(v, v, W, H, "End", top="crease", right="crease", bottom="crease", left="crease")
        e.rect(v, 0, W, v, "Glue flap", top="cut", left="cut", right="cut")
        e.rect(v, v + H, W, v, "Glue flap", bottom="cut", left="cut", right="cut")
        e.rect(0, v, v, H, "Glue flap", left="cut", top="cut", bottom="cut")
        e.rect(v + W, v, v, H, "Glue flap", right="cut", top="cut", bottom="cut")
        g.merge(e, bx + GAP + k * (W + 2 * v + GAP), 0)
    return (_finish(g, joints=2, pieces=3, feature_panels={"handle_holes": ["End"], "window": ["Front"]},
                    notes=["Three pieces: body wrap and two end panels glued in with their flaps",
                           f"Front lip and end-panel glue flaps {v:.0f} mm"]),
            [L, W, H], [round(L + 2 * t, 1), round(W + 2 * t, 1), round(H + 2 * t, 1)], t)


# ---------------------------------------------------------------- 0621: long box, two identical pieces

@register("0621", "rsc")
def d0621(L, W, H, t, form=None):
    """Each piece: glue flap | end | post strip v | end | side. The two end panels stand v apart (a hollow end
    post) and their ½v flaps close the gap; the post strip and the side carry ½W flaps. Two identical pieces."""
    s = _slot(t)
    v = min(max(20.0, 0.35 * W), 60.0)
    f = (W + 2 * t) / 2
    BH = H + 2 * t
    g = None
    for k in range(2):
        p = Geometry("rsc")
        xs = _body(p, [W + t, v, W + t, L + t], ["End", "Post", "End", "Side"], BH)
        fl = [rect_flap(v / 2, "End flap"), rect_flap(f, "Post flap"), rect_flap(v / 2, "End flap"), rect_flap(f)]
        _edge(p, xs, 0, -1, fl, s)
        _edge(p, xs, BH, 1, fl, s)
        if g is None:
            g = p
            _, _, gx, _ = g.bounds()
        else:
            g.merge(p, gx + GAP, 0)
    return (_finish(g, joints=2, pieces=2,
                    notes=["Two identical pieces, each glued on its own glue flap; joined by tape or stitching",
                           f"Hollow end posts {v:.0f} mm"]),
            [L, W, H], _outer(L, W, H, t), t)


# ---------------------------------------------------------------- 0711 / 0715: crash-lock bottom, RSC top

@register("0711", "crash_lock")
def d0711(L, W, H, t, form=None):
    """½W slotted flaps on top; pre-glued crash-lock bottom (long-wall flaps with notch and 45-degree glue fold,
    end-wall flaps with a 45-degree cut)."""
    g = Geometry("crash_lock")
    s = _slot(t)
    D, Dw = 0.63 * W + t, 0.5 * W
    widths, names = _lwlw(L, W, t)
    BH = H + 2 * t
    xs = _body(g, widths, names, BH)
    _edge(g, xs, 0, -1, _rsc_flaps(W, t), s)
    _edge(g, xs, BH, 1, [crash_long(D), crash_end(Dw), crash_long(D), crash_end(Dw)], s)
    return (_finish(g, joints=1, lock_bottom=True, notes=["Crash-lock bottom pre-glued at the factory"]),
            [L, W, H], _outer(L, W, H, t), t)


@register("0715", "crash_lock")
def d0715(L, W, H, t, form=None):
    """Crash-lock bottle shipper with built-in dividers: each bottom flap carries a divider panel that stands up
    as the box opens. The long-wall flaps (W/2 deep) give the centre divider; the end-wall flaps (L/3 deep) give
    the two cross dividers, slotted to interlock: 3 x 2 cells. ½W slotted flaps on top."""
    g = Geometry("crash_lock")
    s = _slot(t)
    d = (W + t) / 2                                         # long divider on the centre line
    dW = (L + t) / 3                                        # cross dividers at a third of the length
    Hd = H - t
    sw = max(3.0, t + 1)
    widths, names = _lwlw(L, W, t)
    BH = H + 2 * t
    steep = []

    def long_flap(g, a, b, li, ri, y, sgn):
        A, B = a + li, b - ri
        p = B - A
        kL = max(5.0, min(d, 0.85 * p - d))
        if kL < d - 0.5:
            steep.append(1)
        xl, xc = A + kL, B - d
        gs = min(0.2 * W, 40.0, 0.8 * d)
        sl = min(8.0, 0.1 * Hd, 0.5 * (xc - xl))
        Y = lambda dd: y + sgn * dd                          # noqa: E731
        g.poly([(A, Y(0)), (xl, Y(d)), (B, Y(d)), (B, Y(0))], ["cut", None, "cut"])
        g.line(B, Y(0), A, Y(0), "crease")
        g.line(xl, Y(d), xc, Y(d), "crease")                 # divider hinge
        g.line(xc, Y(d), B, Y(d), "cut")
        g.line(B, Y(0), xc, Y(d), "crease")                  # 45-degree glue fold
        g.panels.append([A, min(Y(0), Y(d)), p, d, "Lock flap"])
        # divider: narrow neck at the hinge, widening towards the end wall for the bottle shoulders
        xb = A + 2
        xm = xl - 0.35 * (xl - xb)
        d0 = d
        pts = [(xl, d0), (xl, d0 + 0.15 * Hd), (xm, d0 + 0.15 * Hd), (xb, d0 + 0.32 * Hd), (xb, d0 + 0.68 * Hd),
               (xm, d0 + 0.85 * Hd), (xl, d0 + 0.85 * Hd), (xl, d0 + 0.93 * Hd),
               (xl + 0.2 * (xc - xl), d0 + Hd), (xc, d0 + Hd), (xc + gs, d0 + 0.93 * Hd), (xc + gs, d0)]
        g.poly([(x, Y(dd)) for x, dd in pts], ["cut"] * (len(pts) - 1))
        g.line(xc, Y(d0 + sl), xc, Y(d0 + Hd), "crease")     # glue strip fold
        g.line(xc - sl, Y(d0), xc - sl, Y(d0 + sl), "cut")   # relief slit
        g.line(xc - sl, Y(d0 + sl), xc, Y(d0 + sl), "cut")
        g.panels.append([xb, min(Y(d0), Y(d0 + Hd)), xc + gs - xb, Hd, "Divider"])
        return A, B

    def end_flap(g, a, b, li, ri, y, sgn):
        A, B = a + li, b - ri
        tau = min(0.07 * (B - A), 15.0)
        Y = lambda dd: y + sgn * dd                          # noqa: E731
        g.poly([(A, Y(0)), (A + tau, Y(dW)), (B - tau, Y(dW)), (B, Y(0))], ["cut", None, "cut"])
        g.line(B, Y(0), A, Y(0), "crease")
        g.line(A + tau, Y(dW), B - tau, Y(dW), "crease")
        g.panels.append([A, min(Y(0), Y(dW)), B - A, dW, "Lock flap"])
        g.rect(A + tau, min(Y(dW), Y(dW + Hd)), B - A - 2 * tau, Hd, "Divider",
               left="cut", right="cut", **({"bottom": "cut"} if sgn > 0 else {"top": "cut"}))
        m = (A + B) / 2
        y0, y1 = Y(dW + 0.15 * Hd), Y(dW + 0.85 * Hd)
        _hole_rect(g, m - sw / 2, min(y0, y1), m + sw / 2, max(y0, y1))
        return A, B

    xs = _body(g, widths, names, BH)
    _edge(g, xs, 0, -1, _rsc_flaps(W, t), s)
    _edge(g, xs, BH, 1, [long_flap, end_flap, long_flap, end_flap], s)
    notes = ["Crash-lock bottom with built-in dividers, pre-glued at the factory: 3 x 2 cells "
             f"(centre divider, cross dividers {dW:.0f} mm from each end)"]
    if form and str(form).startswith("cells:") and str(form)[6:] not in ("3x2", "2x3"):
        notes.append("This design's built-in dividers always make 3 x 2 cells")
    if steep:
        notes.append("Bottom flap side cut steepened to fit a squarish footprint; best at L about 1.5 x W")
    return (_finish(g, joints=1, lock_bottom=True, notes=notes), [L, W, H], _outer(L, W, H, t), t)


# ---------------------------------------------------------------- 0887: self-seal shipper with tear strip

@register("0887", "rsc")
def d0887(L, W, H, t, form=None):
    """Full lid on one long wall with a self-adhesive seal strip, a zip tear strip and a second adhesive strip for
    return; full bottom flap with an adhesive strip; dust flaps; glue flap on the far end wall."""
    g = Geometry("rsc")
    s = _slot(t)
    D = W + 2 * t
    s1 = min(max(20.0, 0.16 * W), 35.0)
    zt = 8.0
    Dd = 0.74 * (W + t)
    widths, names = _lwlw(L, W, t)
    names = ["Front", "End", "Back", "End"]
    BH = H + 2 * t
    r = min(8.0, s1 / 2)

    def lid(g, a, b, li, ri, y, sgn):
        A, B = a + li, b - ri
        top = D + 2 * s1 + zt
        span = _flap(g, y, sgn, [(A, 0)] + _rounded_end(A, B, D, top, r) + [(B, 0)])
        _hline(g, A, B, y, sgn, D)
        _hline(g, A, B, y, sgn, D + s1, "perf")              # zip tear strip
        _hline(g, A, B, y, sgn, D + s1 + zt, "perf")
        _label(g, A, B, y, sgn, 0, D, "Lid")
        _label(g, A, B, y, sgn, D, D + s1, "Seal strip")
        _label(g, A, B, y, sgn, D + s1, D + s1 + zt, "Tear strip")
        _label(g, A, B, y, sgn, D + s1 + zt, top, "Return strip")
        return span

    def bottom(g, a, b, li, ri, y, sgn):
        A, B = a + li, b - ri
        span = _flap(g, y, sgn, [(A, 0)] + _rounded_end(A, B, D, D + s1, r) + [(B, 0)])
        _hline(g, A, B, y, sgn, D)
        _label(g, A, B, y, sgn, 0, D, "Bottom")
        _label(g, A, B, y, sgn, D, D + s1, "Seal strip")
        return span

    xs = _body(g, widths, names, BH, glue="right")
    _edge(g, xs, 0, -1, [lid, rect_flap(Dd, "Dust flap"), rect_flap(Dd, "Dust flap"), rect_flap(Dd, "Dust flap")], s)
    _edge(g, xs, BH, 1, [bottom, rect_flap(Dd, "Dust flap"), rect_flap(D, "Bottom flap"),
                         rect_flap(Dd, "Dust flap")], s)
    tape_m = 3 * (L + t - 2 * r) / 1000
    return (_finish(g, joints=1, feature_panels={"tear_strip": ["Tear strip"]},
                    notes=[f"Self-adhesive strips: 2 on the lid, 1 on the bottom flap ({tape_m:.2f} m a box)",
                           "Zip tear strip built in across the lid"]),
            [L, W, H], _outer(L, W, H, t), t)

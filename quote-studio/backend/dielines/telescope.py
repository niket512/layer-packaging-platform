"""Lid-and-base (telescope) boxes and sleeves: FEFCO 0300, 0306, 0307, 0310, 0312, 0320, 0330, 0503, 0509.

Lid-and-base designs are two pieces (three for 0310), laid side by side with a 20 mm gap. A lid's inside clears
the base's outside: lid inside = base inside + 2t (base walls) + 2 mm clearance, more over double walls.
form="trays" (printed offset gift box) means the trays are die-cut: the corner-flap designs keep their
construction and are marked as die-cut trays; 0320's slotted halves become two corner-flap trays.
"""
import copy
import math

import dieline
from dieline import Geometry, _slotted, register

GAP = 20.0          # between pieces
CLEAR = 2.0         # lid over base clearance (mm)


# ---------------------------------------------------------------- helpers

def _join(a, b, vertical=False):
    """A copy of piece a with piece b laid beside it (right of it, or below it), 20 mm apart."""
    g = copy.deepcopy(a)
    ax, ay, ax2, ay2 = g.bounds()
    bx, by, _, _ = b.bounds()
    if vertical:
        g.merge(b, ax - bx, ay2 + GAP - by)
    else:
        g.merge(b, ax2 + GAP - bx, ay - by)
    g.cutouts += b.cutouts
    g.slots += b.slots
    g.notes += [n for n in b.notes if n not in g.notes]
    return g


def _pieces(*parts):
    """Lay the pieces out side by side, in whichever arrangement (a row, a column, or one piece above the
    others) gives the most compact blank, so it still fits a sheet."""
    def size(g):
        x, y, x2, y2 = g.bounds()
        return (max(x2 - x, y2 - y), (x2 - x) * (y2 - y))
    if len(parts) == 1:
        return parts[0]
    opts = []
    for v in (False, True):
        acc = parts[0]
        for p in parts[1:]:
            acc = _join(acc, p, v)
        opts.append(acc)
        if len(parts) == 3:
            opts.append(_join(parts[0], _join(parts[1], parts[2], not v), v))
    return min(opts, key=size)


def _shallow(H):
    """Depth of a shallow slip-on lid or cap: about 30% of the height, 25–70 mm, never deeper than the box."""
    return min(H, max(25.0, min(0.3 * H, 70.0)))


def _slot(t):
    return max(3.0, t + 1.0)


def _corner(g, cx, cy, ox, oy, swap, A, Dr, recv_len, t, kind, notes):
    """One tray corner. Canonical frame (a, b): the flap hangs off its own wall's short edge (b = 0, a in
    [0, A], A = own wall height); the receiving wall it folds onto lies at a < 0, b in [0, Dr] (Dr = that
    wall's full height); recv_len = the receiving wall's length (the flap may cover at most half of it).
    kind: "plain" corner flap (glued / stitched), "lock" hooked ear through a slit (FEFCO 0307), None."""
    def P(a, b):
        u, v = (b, a) if swap else (a, b)
        return (cx + ox * u, cy + oy * v)

    g.line(*P(0, 0), *P(0, Dr), "cut")                           # receiving wall's short edge
    if kind is None:
        g.line(*P(0, 0), *P(A, 0), "cut")
        return
    room = 0.5 * recv_len - 3
    if kind == "plain":
        s = _slot(t)
        f = max(5.0, min(Dr, room))
        if f < min(Dr, A) - 0.5:
            notes.add("Corner flaps shortened to half the wall they fold onto")
        c = min(5.0, f / 3, (A - s) / 3)
        g.line(*P(0, 0), *P(s, 0), "cut")                        # slot bottom
        g.line(*P(s, 0), *P(A, 0), "crease")                     # flap hinge
        pts = [P(s, 0), P(s, f), P(A - c, f), P(A, f - c), P(A, 0)]
        g.poly(pts, ["cut"] * 4)
        return
    # hooked lock ear (FEFCO 0307): ear folds inside the receiving wall, its hook head pushes out through a slit
    kb = max(0.1, min(1.0, room / A))                            # squeeze the ear along a short wall
    if kb < 1:
        notes.add("Lock ears shortened along the short walls")
    cb, ra, rb = 0.48 * A * kb, 0.29 * A, 0.29 * A * kb
    ca = 0.57 * A
    pts = [P(0, 0), P(0.28 * A, 0.27 * A * kb), P(0.28 * A, cb)]
    for k in range(1, 9):                                        # round head, 180° → 20°
        th = math.radians(180 - 160 * k / 8)
        pts.append(P(ca + ra * math.cos(th), cb + rb * math.sin(th)))
    pts += [P(0.62 * A, cb), P(A, cb), P(A, 0)]
    g.poly(pts, ["cut"] * (len(pts) - 1))
    g.line(*P(0, 0), *P(A, 0), "crease")                         # ear hinge
    D = Dr                                                       # slit in the receiving wall
    g.poly([P(-0.26 * A * kb, 0.31 * D), P(-0.54 * A * kb, 0.67 * D), P(-1.0 * A * kb, 0.67 * D)],
           ["cut", "cut"], area=False)


def _tray(BL, BW, Ds, De, t, flaps="end", corner="plain", names=("Base", "Side", "End"), double=None, Di=None,
          slots_in_floor=True):
    """A tray from one blank: floor BL × BW (crease to crease), side walls (long edges) Ds high, end walls De
    high, and a corner flap / lock ear at each corner hanging off the end walls (flaps="end") or the side walls
    ("side"). double="side"/"end": those walls roll over (two creases 2t apart) into an inner wall Di high whose
    lock tabs push into slots on the floor crease (FEFCO 0330)."""
    g = Geometry("telescope")
    notes = set()
    floor, side, end = names
    Di = Di if Di is not None else Ds - t
    x0, y0 = 0.0, 0.0

    def mapper(which):
        if which == "top":
            return (lambda p, q: (x0 + p, y0 - q)), BL
        if which == "bottom":
            return (lambda p, q: (x0 + p, y0 + BW + q)), BL
        if which == "left":
            return (lambda p, q: (x0 - q, y0 + p)), BW
        return (lambda p, q: (x0 + BL + q, y0 + p)), BW

    def total(which):
        is_side = which in ("top", "bottom")
        D = Ds if is_side else De
        dbl = double == ("side" if is_side else "end")
        return D + (2 * t + Di if dbl else 0.0), D, dbl

    for which in ("top", "bottom", "left", "right"):
        M, n = mapper(which)
        tot, D, dbl = total(which)
        label = side if which in ("top", "bottom") else end
        # floor crease, interrupted by the lock-tab slots of a double wall
        tabs = []
        if dbl:
            k = 2 if n < 200 else 3
            tw = min(30.0, 0.15 * n)
            tabs = [(n * (i + 1) / (k + 1) - tw / 2, n * (i + 1) / (k + 1) + tw / 2) for i in range(k)]
        p = 0.0
        for a, b in tabs if slots_in_floor else []:
            g.line(*M(p, 0), *M(a - 1, 0), "crease")
            g.hole([M(a - 1, -t), M(b + 1, -t), M(b + 1, t), M(a - 1, t)], slot=True)
            p = b + 1
        g.line(*M(p, 0), *M(n, 0), "crease")
        # outer wall
        xa, ya = M(0, 0)
        xb, yb = M(n, D)
        g.panels.append([min(xa, xb), min(ya, yb), abs(xb - xa), abs(yb - ya), label])
        g.area_mm2 += n * D
        if not dbl:
            g.line(*M(0, D), *M(n, D), "cut")
            continue
        g.line(*M(0, D), *M(n, D), "crease")
        g.line(*M(0, D + 2 * t), *M(n, D + 2 * t), "crease")
        g.area_mm2 += n * 2 * t
        q1 = D + 2 * t
        xa, ya = M(0, q1)
        xb, yb = M(n, q1 + Di)
        g.panels.append([min(xa, xb), min(ya, yb), abs(xb - xa), abs(yb - ya), "Inner " + label.lower()])
        g.area_mm2 += n * Di
        td = max(5.0, 2 * t)
        edge, p = [M(0, tot)], 0.0
        for a, b in tabs:
            edge += [M(a, tot), M(a + 1, tot + td), M(b - 1, tot + td), M(b, tot)]
            g.area_mm2 += (b - a - 1) * td
        edge.append(M(n, tot))
        g.poly(edge, ["cut"] * (len(edge) - 1), area=False)

    g.panels.append([x0, y0, BL, BW, floor])
    g.area_mm2 += BL * BW

    for cx, cy, ox, oy in ((x0, y0, -1, -1), (x0 + BL, y0, 1, -1), (x0, y0 + BW, -1, 1), (x0 + BL, y0 + BW, 1, 1)):
        if flaps == "end":                                       # flap hangs off the end wall, folds onto the side
            A, Dr, rl = De, total("top")[0], BL
            swap = False
        else:
            A, Dr, rl = Ds, total("left")[0], BW
            swap = True
        if double and corner == "plain":
            A = A - t                                            # flap tucks between outer and inner wall
        _corner(g, cx, cy, ox, oy, swap, A, Dr, rl, t, corner if flaps else None, notes)
        if double and corner == "plain":                         # rest of the own wall's short edge
            if swap:
                g.line(cx, cy + oy * A, cx, cy + oy * (A + t), "cut")
            else:
                g.line(cx + ox * A, cy, cx + ox * (A + t), cy, "cut")
    g.notes += sorted(notes)
    return g


def _two_trays(base_in, lid_in, base_depth, lid_depth, t, base_flaps, lid_flaps, corner="plain",
               lid_names=("Lid", "Lid side", "Lid end")):
    (L, W), (Lo, Wo) = base_in, lid_in
    base = _tray(L + t, W + t, base_depth + t, base_depth + t, t, base_flaps, corner)
    lid = _tray(Lo + t, Wo + t, lid_depth + t, lid_depth + t, t, lid_flaps, corner, names=lid_names)
    return _pieces(base, lid)


def _finish(g, *, joints, pieces, form=None, window=None, handles=None, vents=None, notes=()):
    g.joints, g.pieces, g.lock_bottom = joints, pieces, False
    g.form = "trays" if form == "trays" else None
    fp = {}
    if window:
        fp["window"] = window
    if handles:
        fp["handle_holes"] = handles
    if vents:
        fp["vents"] = vents
    g.feature_panels = fp
    g.notes += [n for n in notes if n not in g.notes]
    return g


GLUED_CORNERS = "Corner flaps glued or stitched as each tray is erected (4 corners, one joint per tray)"


def _lid_note(depth, H):
    return (f"Full-depth lid ({depth:.0f} mm) covers the base" if depth >= H
            else f"Lid depth {depth:.0f} mm")


def _outer_over_lid(Lo, Wo, H, t):
    return [round(Lo + 2 * t, 1), round(Wo + 2 * t, 1), round(H + 2 * t, 1)]


# ---------------------------------------------------------------- 0300: two corner-flap trays, full-depth lid

@register("0300", "telescope")
def d0300(L, W, H, t, form=None):
    """Base tray and lid tray of (near) full depth, corner flaps on the end walls of both (FEFCO 0300)."""
    Lo, Wo = L + 2 * t + CLEAR, W + 2 * t + CLEAR
    lid_d = H + t                                                # covers the base's full outer height
    g = _two_trays((L, W), (Lo, Wo), H, lid_d, t, "end", "end")
    _finish(g, joints=2, pieces=2, form=form, window=["Lid"], handles=["End", "Lid end"], vents=["End", "Lid end"],
            notes=[GLUED_CORNERS, _lid_note(lid_d, H)] + (["Printed form: die-cut trays"] if form == "trays" else []))
    return g, [L, W, H], _outer_over_lid(Lo, Wo, H, t), t


# ---------------------------------------------------------------- 0306: deep base, shallow lid (shoe box)

@register("0306", "telescope")
def d0306(L, W, H, t, form=None):
    """Deep base tray (flaps on its end walls) with a shallow slip-on lid (flaps on its side walls), FEFCO 0306."""
    Lo, Wo = L + 2 * t + CLEAR, W + 2 * t + CLEAR
    v = _shallow(H)
    g = _two_trays((L, W), (Lo, Wo), H, v, t, "end", "side")
    _finish(g, joints=2, pieces=2, form=form, window=["Lid"], handles=["End"], vents=["End"],
            notes=[GLUED_CORNERS, _lid_note(v, H)] + (["Printed form: die-cut trays"] if form == "trays" else []))
    return g, [L, W, H], _outer_over_lid(Lo, Wo, H, t), t


# ---------------------------------------------------------------- 0307: lock-corner trays, no glue

@register("0307", "telescope")
def d0307(L, W, H, t, form=None):
    """Base and full-depth lid, each die-cut with hooked lock ears at the corners that hook through slits in the
    neighbouring wall: base ears on the end walls, lid ears on the side walls. No glue (FEFCO 0307)."""
    Lo, Wo = L + 2 * t + CLEAR, W + 2 * t + CLEAR
    lid_d = H + t
    g = _two_trays((L, W), (Lo, Wo), H, lid_d, t, "end", "side", corner="lock")
    _finish(g, joints=0, pieces=2, form=form, window=["Lid"], handles=["End", "Lid end"], vents=["End", "Lid end"],
            notes=["Lock corners: ears hook through slits, no glue or stitching", _lid_note(lid_d, H)])
    return g, [L, W, H], _outer_over_lid(Lo, Wo, H, t), t


# ---------------------------------------------------------------- 0310: tube with two caps

def _tube(L, W, Ht, t, names=("Side", "End", "Side", "End")):
    """Four-panel band L, W, L, W (Ht high) with a tapered glue flap, open both ends."""
    g = Geometry("telescope")
    PL, PW = L + t, W + t
    gl = 35.0
    xs = [gl, gl + PL, gl + PL + PW, gl + 2 * PL + PW, gl + 2 * PL + 2 * PW]
    tp = min(10.0, Ht / 4)
    g.poly([(gl, 0), (0, tp), (0, Ht - tp), (gl, Ht)], ["cut", "cut", "cut"])
    g.line(gl, 0, gl, Ht, "crease")
    for i in range(4):
        g.rect(xs[i], 0, xs[i + 1] - xs[i], Ht, names[i], top="cut", bottom="cut")
        if i < 3:
            g.line(xs[i + 1], 0, xs[i + 1], Ht, "crease")
    g.line(xs[-1], 0, xs[-1], Ht, "cut")
    return g


@register("0310", "telescope")
def d0310(L, W, H, t, form=None):
    """Glued four-panel tube H high, closed by an identical shallow cap at each end (FEFCO 0310): 3 pieces."""
    tube = _tube(L, W, H, t)
    Lo, Wo = L + 2 * t + CLEAR, W + 2 * t + CLEAR
    v = _shallow(H)
    cap1 = _tray(Lo + t, Wo + t, v + t, v + t, t, "end", names=("Base", "Cap side", "Cap end"))
    cap2 = _tray(Lo + t, Wo + t, v + t, v + t, t, "end", names=("Lid", "Lid side", "Lid end"))
    g = _pieces(tube, cap1, cap2)
    _finish(g, joints=3, pieces=3, form=form, window=["Side"], handles=["End"], vents=["End"],
            notes=["Tube side seam glued; " + GLUED_CORNERS.lower(), f"Caps {v:.0f} mm deep"]
            + (["Printed form: die-cut caps"] if form == "trays" else []))
    return g, [L, W, H], [round(Lo + 2 * t, 1), round(Wo + 2 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- 0312: slotted body with bottom flaps + cap lid

@register("0312", "telescope")
def d0312(L, W, H, t, form=None):
    """Open-top slotted body (glue flap, bottom flaps meeting in the middle) with a shallow cap lid whose corner
    flaps hang off its side walls (FEFCO 0312)."""
    body = _slotted("telescope", L, W, H, t, 0, (W + 2 * t) / 2)
    Lo, Wo = L + 2 * t + CLEAR, W + 2 * t + CLEAR
    v = _shallow(H)
    lid = _tray(Lo + t, Wo + t, v + t, v + t, t, "side", names=("Lid", "Lid side", "Lid end"))
    g = _pieces(body, lid)
    _finish(g, joints=2, pieces=2, form=form, window=["Lid"], handles=["End"], vents=["End"],
            notes=["Body side seam glued; lid corner flaps glued or stitched", f"Cap lid {v:.0f} mm deep",
                   "Bottom flaps taped by the packer"]
            + (["Printed form: die-cut lid, body die-cut on the same die"] if form == "trays" else []))
    return g, [L, W, H], [round(Lo + 2 * t, 1), round(Wo + 2 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- 0320: two slotted halves (audit of `telescope`)

@register("0320", "telescope")
def d0320(L, W, H, t, form=None):
    """Two open-ended slotted halves of the same depth H: the base with bottom flaps, the lid (sized over the
    base) with top flaps; the lid slides down over the base (FEFCO 0320). The base generator drew a shallow lid.
    form="trays" (printed gift box): two die-cut corner-flap trays with a shallower lid, as before."""
    Lo, Wo = L + 2 * t + CLEAR, W + 2 * t + CLEAR
    if form == "trays":
        lid_d = min(H, max(30.0, min(0.4 * H, 80.0)))
        g = _two_trays((L, W), (Lo, Wo), H, lid_d, t, "end", "end")
        _finish(g, joints=2, pieces=2, form=form, window=["Lid"], handles=["End"], vents=["End", "Lid end"],
                notes=["Printed form: two die-cut trays", GLUED_CORNERS, _lid_note(lid_d, H)])
        return g, [L, W, H], _outer_over_lid(Lo, Wo, H, t), t
    base = _slotted("telescope", L, W, H, t, 0, (W + 2 * t) / 2)
    lid = _slotted("telescope", Lo, Wo, H, t, (Wo + 2 * t) / 2, 0,
                   names=("Lid side", "Lid end", "Lid side", "Lid end"))
    g = _pieces(base, lid)
    _finish(g, joints=2, pieces=2, window=["Lid side"], handles=["End", "Lid end"], vents=["End", "Lid end"],
            notes=["Each half has a glued side seam; flaps taped by the packer",
                   "Lid half as deep as the base: the height telescopes to the contents"])
    return g, [L, W, H], [round(Lo + 2 * t, 1), round(Wo + 2 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- 0330: double-wall trays with lock tabs

@register("0330", "telescope")
def d0330(L, W, H, t, form=None):
    """Base whose side walls roll over into inner walls locked by tabs into floor slots, corner flaps from the end
    walls trapped between them; lid the other way round (double end walls, flaps from the side walls). Full-depth
    lid. No glue (FEFCO 0330)."""
    D = H + t
    base = _tray(L + t, W + 3 * t, D, D, t, "end", double="side", Di=H)
    Lo, Wo = L + 2 * t + CLEAR, W + 4 * t + CLEAR                # over the base's double side walls
    Dl = D + t
    lid = _tray(Lo + 3 * t, Wo + t, Dl, Dl, t, "side", double="end", Di=Dl - t,
                names=("Lid top", "Lid side", "Lid end"))
    g = _pieces(base, lid)
    _finish(g, joints=0, pieces=2, form=form, window=["Lid top"], handles=["End", "Lid end"],
            vents=["End", "Lid end"],
            notes=["Double walls locked by tabs into floor slots, no glue", "Full-depth lid",
                   "Lid top is larger than the base by the double walls"])
    return g, [L, W, H], [round(Lo + 4 * t, 1), round(Wo + 2 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- sleeves

def _band(PA, PB, length, t, names):
    """Four panels PA, PB, PA, PB wide, `length` long, glue flap on the left, open at both ends."""
    g = Geometry("sleeve")
    gl = dieline.carton_glue_flap() if t <= 0.6 else 20.0 + t
    xs = [gl, gl + PA, gl + PA + PB, gl + 2 * PA + PB, gl + 2 * PA + 2 * PB]
    tp = min(8.0, length / 4)
    g.poly([(gl, 0), (0, tp), (0, length - tp), (gl, length)], ["cut", "cut", "cut"])
    g.line(gl, 0, gl, length, "crease")
    for i in range(4):
        g.rect(xs[i], 0, xs[i + 1] - xs[i], length, names[i], top="cut", bottom="cut")
        if i < 3:
            g.line(xs[i + 1], 0, xs[i + 1], length, "crease")
    g.line(xs[-1], 0, xs[-1], length, "cut")
    return g


@register("0503", "sleeve")
def d0503(L, W, H, t, form=None):
    """Sleeve wrapped round the W × H section, L long, open at both W × H ends (FEFCO 0503). L, W, H are the
    sleeve's inside: the outside of the box it slides over."""
    g = _band(W + t, H + t, L, t, ("Top", "Side", "Base", "Side"))
    _finish(g, joints=1, pieces=1, window=["Top"], vents=["Side"],
            notes=["Side seam glued", "Sleeve inside = outside of the box it slides over"])
    g.feature_panels["tear_strip"] = ["Top"]
    return g, [L, W, H], [round(L, 1), round(W + 2 * t, 1), round(H + 2 * t, 1)], t


@register("0509", "sleeve")
def d0509(L, W, H, t, form=None):
    """Drawer box (FEFCO 0509): an 0503 sleeve and an inner piece wrapped the other way, ½L top, end, base, end,
    ½L top, W wide (FEFCO 0907 style); its end walls close the sleeve's open ends. 2 pieces."""
    PL, PH = L + t, H + t
    half = PL / 2 - 1                                            # the two top halves meet with a 2 mm gap
    inner = Geometry("sleeve")
    xs = [0, half, half + PH, half + PH + PL, half + 2 * PH + PL, 2 * half + 2 * PH + PL]
    names = ["Inner top", "End", "Base", "End", "Inner top"]
    for i, n in enumerate(names):
        inner.rect(xs[i], 0, xs[i + 1] - xs[i], W, n, top="cut", bottom="cut")
        if 0 < i:
            inner.line(xs[i], 0, xs[i], W, "crease")
    inner.line(xs[0], 0, xs[0], W, "cut")
    inner.line(xs[-1], 0, xs[-1], W, "cut")
    Ws, Hs, Ls = W + CLEAR, H + 2 * t + CLEAR, L + 2 * t         # sleeve clears the inner piece
    sl = _band(Ws + t, Hs + t, Ls, t, ("Top", "Side", "Base", "Side"))
    g = _pieces(sl, inner)
    g.style = "sleeve"
    _finish(g, joints=1, pieces=2, window=["Top"], vents=["Side"],
            notes=["Sleeve side seam glued; inner piece folds up without glue",
                   "Inner piece: base, two end walls and a top in two halves (FEFCO 0509 / 0907)"])
    return g, [L, W, H], [round(Ls, 1), round(Ws + 2 * t, 1), round(Hs + 2 * t, 1)], t

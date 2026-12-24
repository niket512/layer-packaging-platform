"""Rigid (set-up) boxes: greyboard pieces wrapped in printed paper. Phase 1 is geometry only.

Spec: research/material-layer/RIGID_SPEC.md §1. Not wired into pricing, designs.json or the brief yet, and
deliberately NOT registered with dieline.register (DESIGN_GENERATORS is the corrugated / carton catalogue).

Entry point:
    rigid_geometry("R-LID", [200, 150, 75], greyboard_mm=2.0, turn_in_mm=15) -> dict
        parts     one row per physical piece: board cut size (guillotine blank), wrap blank, liner, counts, areas
        fittings  magnets / ribbons and where they go
        totals    greyboard m² and kg, wrap m², liner m², wrapped pieces (hand-work count)
        dielines  {"board": geo, "wrap": geo}: the same dict shape dieline.generate() returns (segments, panels,
                  blank_mm, rule lengths …), so web/shared/dieline.js draws them as is
    DESIGNS       code -> label for the five phase 2a designs + R-FOLD (collapsible, 12 Dec 2026)

Construction (all sizes in mm; t = greyboard thickness, T = turn-in, c = lid clearance each side):
- Shell (open tray, one V-grooved board): inside l × w, depth d. Board is drawn on its outer face:
  floor (l+2t) × (w+2t), walls d+t high, so the board blank is (l+2t+2(d+t)) × (w+2t+2(d+t)) with the four
  corner squares notched out. Wrap blank = board blank + 2T each way (T is measured from the outer top edge:
  it covers the board edge and turns down inside). The wrap's long walls carry a corner tab (default 10 mm) that
  wraps round onto the short wall; turn-ins are mitred at 45°.
- Lid inside = base outside + 2c. Partial lid depth = max(20, 0.3 × H) (never deeper than the base);
  a full lid is as deep as the base is tall (H + t).
- R-BOOK: a base shell glued into a cover of three boards (back, spine, front), hinge gaps 2t+1, boards
  overhanging the tray 3 mm on the free sides; one outer wrap with 45° corner cuts, a liner inset 3 mm, one
  magnet pair (lid board over the front wall / inside the front wall) or a ribbon tie. The spine spans back
  board + tray + front board: tray outer height (H + t) + 2t = H + 3t (the spec's "H + 2t" with H = tray height).
- R-DRAW: a tray shell plus a 4-panel sleeve (one V-grooved strip, butt joint) wrapped as one blank that turns
  into both open ends, with V notches at the folds. Sleeve inside = tray outside + 2c across and in height.
- R-NECK: a neck collar (4-wall V-grooved strip, no floor) glued inside the base, standing proud of it; the lid
  slides over the neck and stops 8 mm short of the base, so an 8 mm band of neck shows when closed. L×W×H is
  the inside of the neck (the product space): base inside = collar outside, lid inside = collar outside + 2c.
- R-HINGE (hinged-lid; 13 Dec 2026): the full-depth lid and base of R-LIDF, joined at the back by a paper hinge strip.
- R-DOOR (double door; 13 Dec 2026): the book box with its front board split into two door boards that open from the centre,
  one magnet pair on each door.
- R-FOLD (collapsible, flat-pack magnetic; NEO R3): the book box's cover and closure, but the base is five separate
  boards (floor + four walls) hinged by the wrap, so the box ships flat and is opened up by the customer. Two magnet
  pairs: the front flap (as R-BOOK) and one holding the walls up. No corner stays (the walls fold, not taped).
Wrap and board thicknesses on top of each other (~0.3 mm a layer) are not added to clearances.
"""
import math

from dieline import Geometry, _len

DESIGNS = {
    "R-LID": "Rigid lid & base (partial lid)",
    "R-LIDF": "Rigid lid & base (full lid)",
    "R-BOOK": "Rigid magnetic book box",
    "R-DRAW": "Rigid drawer box",
    "R-NECK": "Rigid shoulder-neck box",
    "R-FOLD": "Rigid collapsible magnetic box",
    "R-HINGE": "Rigid hinged-lid box",
    "R-DOOR": "Rigid double-door box",
}

FLAP_DESIGNS = ("R-BOOK", "R-FOLD", "R-DOOR")     # a hinged cover flap (two doors on R-DOOR): magnet or ribbon tie closure
HINGE_STRIP = 30.0          # R-HINGE: the paper strip glued across the back of base and lid, mm deep
BOARD_MM = (0.5, 6.0)       # board thickness range (RIGID_BOARDS_MATRIX R3, 16 Dec: any thickness the factory stocks; was 1.5–3)
TURN_IN = 15.0
TURN_IN_MM = (5.0, 40.0)
LID_CLEAR = 1.0
CORNER_TAB = 10.0           # wrap tab that turns round a shell's vertical corner
PARTIAL_LID_MIN = 20.0      # partial lid depth = max(20, 0.3 H)
PARTIAL_LID_SHARE = 0.3
NECK_SHOW = 8.0             # neck band left showing between lid and base when closed
NECK_GLUE = 10.0            # neck wrap carried below the base's top edge (hidden)
MIN_BASE_DEPTH = 15.0       # shoulder-neck: the base must keep at least this inside depth
COVER_OVERHANG = 3.0        # book cover boards past the tray on the three free sides
HINGE_EXTRA = 1.0           # book hinge gap = 2t + 1
LINER_INSET = 3.0
SLEEVE_OVERLAP = 15.0       # glue overlap of a sleeve / collar wrap
MAGNET_DIA = 12.0
DOOR_MEET = 1.0             # R-DOOR: the gap where the two doors meet (17 Dec, AUDIT_FIX R11)
RIBBON_TIE = 250.0          # each of the two ribbon ties
RIBBON_PULL = 80.0          # drawer pull loop
DENSITY = 625.0             # kg/m³: greyboard gsm ≈ 625 × mm (950 @1.5, 1250 @2, 1550 @2.5, 1850 @3)
WRAP_BANDS = (0.06, 0.15)   # wrap blank m²: below → "s", below → "m", else "l" (rate card hand.wrap_per_shell)
GAP = 20.0                  # between pieces on the drawn sheet
DIM_MM = {"L": (20.0, 1000.0), "W": (20.0, 1000.0), "H": (10.0, 600.0)}


def designs():
    return dict(DESIGNS)


# ---------------------------------------------------------------- validation

def _num(v, name):
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number, got {v!r}") from None
    if not math.isfinite(f):
        raise ValueError(f"{name} must be finite")
    return f


K_DEFAULTS = {"lid_min": PARTIAL_LID_MIN, "lid_share": PARTIAL_LID_SHARE, "liner_inset": LINER_INSET, "neck_show": NECK_SHOW,
              "neck_glue": NECK_GLUE, "hinge_strip": HINGE_STRIP, "ribbon_tie": RIBBON_TIE, "ribbon_pull": RIBBON_PULL}
K_RANGE = {"lid_min": (5, 200), "lid_share": (0.05, 1.0), "liner_inset": (0, 20), "neck_show": (0, 40), "neck_glue": (0, 40),
           "hinge_strip": (10, 100), "ribbon_tie": (50, 1000), "ribbon_pull": (20, 400)}


def _k(k):
    """17 Dec (RIGID_SIX_MATRIX): the construction values a design uses: the factory's own where given (each checked), else today's."""
    out = dict(K_DEFAULTS)
    for key, v in (k or {}).items():
        if key in K_RANGE and v is not None:
            v = _num(v, key)
            lo, hi = K_RANGE[key]
            if not lo <= v <= hi:
                raise ValueError(f"{key} {v:g} is outside {lo:g}–{hi:g}")
            out[key] = v
    return out


def _sleeve_ov(v):
    """17 Dec (RIGID_WRAPS C2): the factory's sleeve / collar glue overlap, 0-40 mm."""
    v = _num(v, "sleeve_overlap_mm")
    if not 0 <= v <= 40:
        raise ValueError(f"sleeve overlap {v:g} mm is outside 0–40 mm")
    return v


def _check_inputs(design, inner_mm, t, T, c, tab):
    if design not in DESIGNS:
        raise ValueError(f"unknown rigid design {design!r}; one of {', '.join(DESIGNS)}")
    if not isinstance(inner_mm, (list, tuple)) or len(inner_mm) != 3:
        raise ValueError("inner_mm must be [L, W, H] in mm")
    L, W, H = (_num(v, n) for v, n in zip(inner_mm, "LWH"))
    if W > L:                                    # L is the longer footprint side, as in dieline.generate
        L, W = W, L
    for v, n in ((L, "L"), (W, "W"), (H, "H")):
        lo, hi = DIM_MM[n]
        if not lo <= v <= hi:
            raise ValueError(f"{n} = {v:g} mm is outside {lo:g}–{hi:g} mm for a rigid box")
    t = _num(t, "greyboard_mm")
    if not BOARD_MM[0] <= t <= BOARD_MM[1]:
        raise ValueError(f"greyboard {t:g} mm is outside {BOARD_MM[0]}–{BOARD_MM[1]} mm")
    T = _num(T, "turn_in_mm")
    if not TURN_IN_MM[0] <= T <= TURN_IN_MM[1]:
        raise ValueError(f"turn-in {T:g} mm is outside {TURN_IN_MM[0]:g}–{TURN_IN_MM[1]:g} mm")
    c = _num(c, "lid_clear_mm")
    if not 0 <= c <= 5:
        raise ValueError(f"lid clearance {c:g} mm is outside 0–5 mm")
    tab = _num(tab, "corner_tab_mm")
    if not 0 <= tab <= 30:
        raise ValueError(f"corner tab {tab:g} mm is outside 0–30 mm")
    return L, W, H, t, T, c, tab


# ---------------------------------------------------------------- drawing helpers

def _rect_outline(g, x, y, w, h, kind="cut", area=True):
    g.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)], [kind] * 4, area=area)


def _band(m2):
    return "s" if m2 < WRAP_BANDS[0] else "m" if m2 < WRAP_BANDS[1] else "l"


def _r(v, n=1):
    return round(v, n)


def _g(v):
    """A size as the working writes it (16 Dec, PRICE_WORKING_MATRIX W7): 1 decimal at most, no trailing zero."""
    return f"{round(v, 1):g}"


def _shell(name, role, l_in, w_in, d_in, t, T, tab, count=1, inside_how=None):
    """An open tray shell (base, lid, drawer tray). Returns (part, board Geometry, wrap Geometry).
    inside_how: how its inside was worked out, when it isn't the brief (a lid, a neck base); written into part["how"]."""
    l, w, h = l_in + 2 * t, w_in + 2 * t, d_in + t           # outer face: floor and wall height
    if T > h:
        raise ValueError(f"turn-in {T:g} mm is deeper than the {name.lower()}'s {h:g} mm wall")
    if 2 * T >= min(l, w):
        raise ValueError(f"turn-in {T:g} mm is too wide for the {name.lower()} ({l:g} × {w:g} mm)")
    a = min(tab, h)

    # board: one V-grooved blank, corners notched
    b = Geometry("rigid")
    bw, bh = l + 2 * h, w + 2 * h
    pts = [(h, 0), (h + l, 0), (h + l, h), (bw, h), (bw, h + w), (h + l, h + w), (h + l, bh), (h, bh),
           (h, h + w), (0, h + w), (0, h), (h, h), (h, 0)]
    b.poly(pts, ["cut"] * 12)
    for x1, y1, x2, y2 in ((h, h, h + l, h), (h, h + w, h + l, h + w), (h, h, h, h + w), (h + l, h, h + l, h + w)):
        b.line(x1, y1, x2, y2, "crease")                      # V-grooves
    b.panels += [[_r(h), _r(h), _r(l), _r(w), name],
                 [_r(h), 0, _r(l), _r(h), "Wall"], [_r(h), _r(h + w), _r(l), _r(h), "Wall"],
                 [0, _r(h), _r(h), _r(w), "Wall"], [_r(h + l), _r(h), _r(h), _r(w), "Wall"]]

    # wrap: floor, walls with corner tabs on the long walls, mitred turn-ins
    g = Geometry("rigid")
    x0 = y0 = h + T
    pts = [(x0 - h - T, y0 + T), (x0 - h, y0), (x0 - a, y0), (x0 - a, y0 - h), (x0, y0 - h),
           (x0 + T, y0 - h - T), (x0 + l - T, y0 - h - T), (x0 + l, y0 - h), (x0 + l + a, y0 - h),
           (x0 + l + a, y0), (x0 + l + h, y0), (x0 + l + h + T, y0 + T), (x0 + l + h + T, y0 + w - T),
           (x0 + l + h, y0 + w), (x0 + l + a, y0 + w), (x0 + l + a, y0 + w + h), (x0 + l, y0 + w + h),
           (x0 + l - T, y0 + w + h + T), (x0 + T, y0 + w + h + T), (x0, y0 + w + h), (x0 - a, y0 + w + h),
           (x0 - a, y0 + w), (x0 - h, y0 + w), (x0 - h - T, y0 + w - T), (x0 - h - T, y0 + T)]
    pts = _dedupe(pts)
    g.poly(pts, ["cut"] * (len(pts) - 1))
    for x1, y1, x2, y2 in ((x0, y0, x0 + l, y0), (x0, y0 + w, x0 + l, y0 + w),          # floor edges
                           (x0, y0, x0, y0 + w), (x0 + l, y0, x0 + l, y0 + w),
                           (x0, y0 - h, x0 + l, y0 - h), (x0, y0 + w + h, x0 + l, y0 + w + h),  # turn-in folds
                           (x0 - h, y0, x0 - h, y0 + w), (x0 + l + h, y0, x0 + l + h, y0 + w),
                           (x0, y0 - h, x0, y0), (x0 + l, y0 - h, x0 + l, y0),                # corner tab folds
                           (x0, y0 + w, x0, y0 + w + h), (x0 + l, y0 + w, x0 + l, y0 + w + h)):
        g.line(x1, y1, x2, y2, "crease")
    g.panels += [[_r(x0), _r(y0), _r(l), _r(w), f"{name} · outside"],
                 [_r(x0), _r(y0 - h), _r(l), _r(h), "Side"], [_r(x0), _r(y0 + w), _r(l), _r(h), "Side"],
                 [_r(x0 - h), _r(y0), _r(h), _r(w), "End"], [_r(x0 + l), _r(y0), _r(h), _r(w), "End"],
                 [_r(x0 + T), _r(y0 - h - T), _r(l - 2 * T), _r(T), "Turn-in"],
                 [_r(x0 + T), _r(y0 + w + h), _r(l - 2 * T), _r(T), "Turn-in"]]
    wbw, wbh = bw + 2 * T, bh + 2 * T
    part = {
        "name": name, "role": role, "kind": "shell", "count": count, "wrapped": True,
        "inside_mm": [_r(l_in), _r(w_in), _r(d_in)], "outside_mm": [_r(l), _r(w), _r(h)],
        "board_mm": [_r(bw), _r(bh)], "board_pieces": 1, "board_net_m2": round(b.area_mm2 / 1e6, 5),
        "wrap_mm": [_r(wbw), _r(wbh)], "wrap_net_m2": round(g.area_mm2 / 1e6, 5),
        "wrap_band": _band(wbw * wbh / 1e6), "liner_mm": None, "corner_tab_mm": _r(a),
        "grooves": 4, "groove_mm": _r(max(l, w)),          # 15 Dec (rigid cutting): the floor's four V-grooves, the longest
        # 16 Dec (PRICE_WORKING_MATRIX W7): each size with the rule that made it, for "How this price is built"
        "how": ([[f"{name} inside", inside_how, f"{_g(l_in)} × {_g(w_in)} × {_g(d_in)} mm"]] if inside_how else []) + [
            [f"{name} outside", f"length {_g(l_in)} + 2 × {_g(t)} board = {_g(l)} · width {_g(w_in)} + 2 × {_g(t)} = {_g(w)}"
                                f" · height {_g(d_in)} + {_g(t)} floor board = {_g(h)}", f"{_g(l)} × {_g(w)} × {_g(h)} mm"],
            [f"{name} board", f"length {_g(l)} + 2 × {_g(h)} walls = {_g(bw)} · width {_g(w)} + 2 × {_g(h)} walls = {_g(bh)}"
                              " · one V-grooved piece, corners notched", f"{_g(bw)} × {_g(bh)} mm"],
            [f"{name} wrap blank", f"length: board {_g(bw)} + 2 × {_g(T)} turn-in = {_g(wbw)} · width: board {_g(bh)} + 2 × {_g(T)} = {_g(wbh)}",
             f"{_g(wbw)} × {_g(wbh)} mm"]],
    }
    return part, b, g


def _dedupe(pts):
    out = [pts[0]]
    for p in pts[1:]:
        if abs(p[0] - out[-1][0]) > 1e-6 or abs(p[1] - out[-1][1]) > 1e-6:
            out.append(p)
    return out


def _strip(name, role, panels, height, labels, t, wrap_h, turn_in, overlap, notch_top, notch_bottom,
           wrap_offset=0.0, count=1, extra=None):
    """A V-grooved strip of board panels (sleeve or collar, butt joint) and its wrap band.
    wrap_h: wrap height across the strip; the board sits wrap_offset from the wrap's top edge.
    turn_in: depth of the notched turn-in zone at the top / bottom of the wrap. V notches sit at each fold."""
    total = sum(panels)
    b = Geometry("rigid")
    _rect_outline(b, 0, 0, total, height)
    x = 0.0
    for i, p in enumerate(panels):
        b.panels.append([_r(x), 0, _r(p), _r(height), labels[i]])
        x += p
        if i < len(panels) - 1:
            b.line(x, 0, x, height, "crease")

    g = Geometry("rigid")
    ww = total + overlap
    folds = []
    x = 0.0
    for p in panels:
        x += p
        folds.append(x)
    nw = max(2 * t + 2, 4.0) / 2                  # half-width of a V notch at the edge
    top = [(0, 0)]
    if notch_top:
        for f in folds:
            top += [(f - nw, 0), (f, turn_in), (f + nw, 0)]
    top.append((ww, 0))
    bot = [(ww, wrap_h)]
    if notch_bottom:
        for f in reversed(folds):
            bot += [(f + nw, wrap_h), (f, wrap_h - turn_in), (f - nw, wrap_h)]
    bot.append((0, wrap_h))
    pts = _dedupe([p for p in top if p[0] <= ww + 1e-6] + [p for p in bot if p[0] <= ww + 1e-6] + [(0, 0)])
    g.poly(pts, ["cut"] * (len(pts) - 1))
    for f in folds:
        if f < ww - 1e-6:
            y1 = turn_in if notch_top else 0
            y2 = wrap_h - turn_in if notch_bottom else wrap_h
            g.line(f, y1, f, y2, "crease")
    if notch_top:
        g.line(0, turn_in, ww, turn_in, "crease")
    if notch_bottom:
        g.line(0, wrap_h - turn_in, ww, wrap_h - turn_in, "crease")
    x = 0.0
    for i, p in enumerate(panels):
        g.panels.append([_r(x), _r(wrap_offset), _r(p), _r(min(height, wrap_h - wrap_offset)), labels[i]])
        x += p
    g.panels.append([_r(total), 0, _r(overlap), _r(wrap_h), "Glue"])
    part = {
        "name": name, "role": role, "kind": "strip", "count": count, "wrapped": True,
        "board_mm": [_r(total), _r(height)], "board_pieces": 1, "board_net_m2": round(b.area_mm2 / 1e6, 5),
        "wrap_mm": [_r(ww), _r(wrap_h)], "wrap_net_m2": round(g.area_mm2 / 1e6, 5),
        "wrap_band": _band(ww * wrap_h / 1e6), "liner_mm": None,
        "grooves": len(panels) - 1, "groove_mm": _r(height),     # 15 Dec (rigid cutting): one V-groove a fold (butt joint)
    }
    part.update(extra or {})
    return part, b, g


def _board(name, role, w, h, count=1, extra=None):
    b = Geometry("rigid")
    _rect_outline(b, 0, 0, w, h)
    b.panels.append([0, 0, _r(w), _r(h), name])
    part = {"name": name, "role": role, "kind": "board", "count": count, "wrapped": False,
            "board_mm": [_r(w), _r(h)], "board_pieces": 1, "board_net_m2": round(w * h / 1e6, 5),
            "wrap_mm": None, "wrap_net_m2": 0.0, "wrap_band": None, "liner_mm": None}
    part.update(extra or {})
    return part, b


def _circle(g, cx, cy, r, n=16):
    g.hole([(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)])


# ---------------------------------------------------------------- sheet drawing

def _bounds0(g):
    """Shift a piece so its bounds start at (0, 0)."""
    x, y, _, _ = g.bounds()
    if abs(x) > 1e-9 or abs(y) > 1e-9:
        moved = Geometry(g.style)
        moved.merge(g, -x, -y)
        moved.cutouts = g.cutouts
        moved.slots = g.slots
        return moved
    return g


def _layout(pieces):
    """Lay pieces out on one drawing, GAP apart: rows of a width limit chosen from a few candidates, keeping
    the drawing as square as possible."""
    pieces = [_bounds0(p) for p in pieces]
    sizes = [(p.bounds()[2], p.bounds()[3]) for p in pieces]
    total_w = sum(w for w, _ in sizes) + GAP * (len(sizes) - 1)
    widest = max(w for w, _ in sizes)
    best = None
    for k in range(1, len(pieces) + 1):
        limit = max(widest, total_w / k)
        pos, x, y, row_h, maxw = [], 0.0, 0.0, 0.0, 0.0
        for w, h in sizes:
            if x > 0 and x + w > limit + 1e-6:
                x, y, row_h = 0.0, y + row_h + GAP, 0.0
            pos.append((x, y))
            maxw = max(maxw, x + w)
            x += w + GAP
            row_h = max(row_h, h)
        H = y + row_h
        key = (max(maxw, H), maxw * H)
        if best is None or key < best[0]:
            best = (key, pos)
    out = Geometry("rigid")
    for p, (dx, dy) in zip(pieces, best[1]):
        out.merge(p, dx, dy)
        out.cutouts += p.cutouts
        out.slots += p.slots
    out.pieces = len(pieces)
    return out


def _finish(g, design, inner, outer, t, notes):
    """The dieline.Geometry.finish() dict shape (style 'rigid'), so web/shared/dieline.js draws it unchanged."""
    minx, miny, maxx, maxy = g.bounds()
    segs = [[_r(s[0] - minx), _r(s[1] - miny), _r(s[2] - minx), _r(s[3] - miny), s[4]] for s in g.segs]
    panels = [[_r(p[0] - minx), _r(p[1] - miny), p[2], p[3], p[4]] for p in g.panels]
    w, h = maxx - minx, maxy - miny
    length = {k: sum(_len(s) for s in segs if s[4] == k) for k in ("cut", "crease", "perf")}
    return {
        "style": "rigid", "style_label": DESIGNS[design], "inner_mm": inner, "outer_mm": outer, "caliper_mm": t,
        "blank_mm": [_r(w), _r(h)], "blank_m2": round(w * h / 1e6, 4), "net_m2": round(g.area_mm2 / 1e6, 4),
        "cut_m": round(length["cut"] / 1000, 2), "crease_m": round(length["crease"] / 1000, 2),
        "perf_m": round(length["perf"] / 1000, 2), "rule_m": round(sum(length.values()) / 1000, 2),
        "cutouts": g.cutouts, "slots": g.slots, "window_m2": 0.0, "joints": 0, "form": "rigid", "lock_bottom": False,
        "design": design, "exact": True, "pieces": g.pieces, "notes": list(notes), "segments": segs,
        "panels": panels,
    }


# ---------------------------------------------------------------- designs
# each returns (parts, board pieces, wrap pieces, fittings, outer_mm, notes)

def _lid_base(L, W, H, t, T, c, tab, full, k=None):
    K = _k(k)                                                   # 17 Dec (RIGID_SIX): the factory's own construction values
    base, bb, bw = _shell("Base", "base", L, W, H, t, T, tab)
    lid_l, lid_w = L + 2 * t + 2 * c, W + 2 * t + 2 * c
    depth = H + t if full else min(H + t, max(K['lid_min'], K['lid_share'] * H))
    dh = (f"full lid: base height {_g(H)} + {_g(t)} floor = {_g(depth)}" if full else
          f"max({_g(K['lid_min'])}, {K['lid_share']:g} × {_g(H)} = {_g(K['lid_share'] * H)}) = {_g(max(K['lid_min'], K['lid_share'] * H))}"
          + (f", no deeper than the base {_g(H + t)}" if depth < max(K['lid_min'], K['lid_share'] * H) else ""))
    lid, lb, lw = _shell("Lid", "lid", lid_l, lid_w, depth, t, T, tab,
                         inside_how=f"length: base outside {_g(L + 2 * t)} + 2 × {_g(c)} clearance = {_g(lid_l)} · width {_g(W + 2 * t)} + 2 × {_g(c)} = {_g(lid_w)}"
                                    f" · depth: {dh}")
    outer = [_r(lid_l + 2 * t), _r(lid_w + 2 * t), _r(H + 2 * t)]
    notes = ["Full-depth lid: covers the base to the table" if full else f"Lid {depth:g} mm deep"]
    return [base, lid], [bb, lb], [bw, lw], [], outer, notes


def _book(L, W, H, t, T, c, tab, closure, doors=False, ovl=COVER_OVERHANG, ovd=COVER_OVERHANG, hp=HINGE_EXTRA, k=None):
    K = _k(k)                                                   # 17 Dec (RIGID_SIX): the factory's own construction values
    tray, tb, tw = _shell("Base", "base", L, W, H, t, T, tab)
    Lt, Wt, Ht = L + 2 * t, W + 2 * t, H + t
    ov, g = ovd, 2 * t + hp                            # 17 Dec (RIGID_WRAPS O1): the factory's overhangs, length and depth
    Lb, Wb, S = Lt + 2 * ovl, Wt + ovd, Ht + 2 * t              # board length (along the hinge), depth, spine
    bhow = lambda n: [[f"{n} board", f"depth: tray outside {_g(Wt)} + {_g(ovd)} overhang = {_g(Wb)} · length: tray outside {_g(Lt)} + 2 × {_g(ovl)} overhang = {_g(Lb)}",
                       f"{_g(Wb)} × {_g(Lb)} mm"]]                                                   # noqa: E731
    back, bk = _board("Cover back", "cover", Wb, Lb, extra={"how": bhow("Cover back")})
    spine, sp = _board("Cover spine", "cover", S, Lb, extra={"how": [["Cover spine board", f"width: tray height {_g(Ht)} + 2 × {_g(t)} board = {_g(S)} · length {_g(Lb)} (as the cover)",
                                                                       f"{_g(S)} × {_g(Lb)} mm"]]})
    dl = (Lb - g) / 2                                           # R-DOOR: each door board's length along the hinge
    front, fr = _board("Cover door", "cover", Wb, dl, count=2, extra={"how": [["Cover door board", f"depth {_g(Wb)} (as the back) · length: ({_g(Lb)} − {_g(g)} gap) ÷ 2 = {_g(dl)}",
                                                                               f"{_g(Wb)} × {_g(dl)} mm"]]}) if doors \
        else _board("Cover front", "cover", Wb, Lb, extra={"how": bhow("Cover front")})
    # the cover laid open, inside up: front | gap | spine | gap | back (x across the hinges, y along them)
    fittings = []
    if closure == "magnet":
        # lid magnet just inboard of the tray's front wall (its edge 1 mm past the wall's inside face), centred
        my = Wt - t - MAGNET_DIA / 2 - 1                        # from the hinge edge
        _circle(fr, Wb - my, dl - 15 if doors else Lb / 2, MAGNET_DIA / 2)     # doors: near the meeting edge
        fittings.append({"type": "magnet_pair", "pairs": 1, "dia_mm": MAGNET_DIA, "at": [
            {"part": "Cover front", "x_mm": _r(Lb / 2), "y_mm": _r(my),
             "where": "recessed in the board (cut-out drawn), under the liner; x along the hinge, y from the hinge"},
            {"part": "Base", "x_mm": _r(Lt / 2), "y_mm": _r(Ht - T / 2),
             "where": "inside face of the front wall, behind the turn-in; y up from the bottom"}]})
    elif closure == "ribbon":
        fittings.append({"type": "ribbon_tie", "count": 2, "length_mm": K["ribbon_tie"], "total_mm": 2 * K["ribbon_tie"],
                         "at": [{"part": "Cover front", "x_mm": _r(Lb / 2), "y_mm": _r(Wb - 25),
                                 "where": "glued 25 mm under the liner at the free edge, centred"},
                                {"part": "Base", "x_mm": _r(Lt / 2), "y_mm": _r(Ht - T / 2),
                                 "where": "front wall, centred, under the turn-in"}]})
    # cover boards on one drawing in their wrap positions
    cover_b = Geometry("rigid")
    xs = [0, Wb + g, Wb + g + S + g]
    for piece, x in zip((fr, sp, bk), xs):
        cover_b.merge(piece, x, 0)
        cover_b.cutouts += piece.cutouts
        cover_b.slots += piece.slots
    if doors:                                                   # the second door board, level with the first
        cover_b.merge(fr, 0, dl + g)
        cover_b.cutouts += fr.cutouts
        cover_b.slots += fr.slots
    span = 2 * Wb + S + 2 * g
    # cover wrap: one sheet, turn-in T all round, 45° corner cuts leaving 1.5 t past the board corner
    cw = Geometry("rigid")
    WW, WH = span + 2 * T, Lb + 2 * T
    k = max(0.0, 2 * T - 1.5 * t * math.sqrt(2))                # corner triangle legs
    k = min(k, T + min(Wb, Lb) / 4)
    pts = [(k, 0), (WW - k, 0), (WW, k), (WW, WH - k), (WW - k, WH), (k, WH), (0, WH - k), (0, k), (k, 0)]
    cw.poly(_dedupe(pts), ["cut"] * (len(_dedupe(pts)) - 1))
    for x in (T, T + Wb, T + Wb + g, T + Wb + g + S, T + Wb + 2 * g + S, T + span):
        cw.line(x, T, x, T + Lb, "crease")
    cw.line(T, T, T + span, T, "crease")
    cw.line(T, T + Lb, T + span, T + Lb, "crease")
    for x, w, lab in ((T, Wb, "Front (lid)"), (T + Wb + g, S, "Spine"), (T + Wb + 2 * g + S, Wb, "Back")):
        cw.panels.append([_r(x), _r(T), _r(w), _r(Lb), lab])
    liner_w, liner_h = span - 2 * K["liner_inset"], Lb - 2 * K["liner_inset"]
    ln = Geometry("rigid")
    _rect_outline(ln, 0, 0, liner_w, liner_h)
    ln.panels.append([0, 0, _r(liner_w), _r(liner_h), "Liner"])
    wrap = {"name": "Cover wrap", "role": "cover", "kind": "cover_wrap", "count": 1, "wrapped": True,
            "board_mm": None, "board_pieces": 0, "board_net_m2": 0.0,
            "wrap_mm": [_r(WW), _r(WH)], "wrap_net_m2": round(cw.area_mm2 / 1e6, 5), "wrap_band": _band(WW * WH / 1e6),
            "liner_mm": [_r(liner_w), _r(liner_h)], "hinge_gap_mm": _r(g), "spine_mm": _r(S),
            "overhang_mm": ov, "overhang_len_mm": ovl, "corner_cut_mm": _r(k),
            "how": [["Hinge gap", f"2 × {_g(t)} board + {_g(hp)} play", f"{_g(g)} mm"],
                    ["Cover wrap blank", f"cover laid open: front {_g(Wb)} + gap {_g(g)} + spine {_g(S)} + gap {_g(g)} + back {_g(Wb)} = {_g(span)}"
                                         f" · width {_g(span)} + 2 × {_g(T)} turn-in = {_g(WW)}"
                                         f" · length {_g(Lb)} + 2 × {_g(T)} = {_g(WH)}", f"{_g(WW)} × {_g(WH)} mm"],
                    ["Cover liner", f"{_g(span)} − 2 × {_g(K['liner_inset'])} inset = {_g(liner_w)} · {_g(Lb)} − 2 × {_g(K['liner_inset'])} = {_g(liner_h)}",
                     f"{_g(liner_w)} × {_g(liner_h)} mm"]]}
    outer = [_r(Lb), _r(Wb + t), _r(S)]                         # depth adds the spine board behind the back
    notes = [f"Hinge gaps {g:g} mm; spine {S:g} mm; cover overhangs the tray {ovl:g} mm at each end, {ovd:g} mm at the front"]
    return ([tray, back, spine, front, wrap], [tb, cover_b], [tw, cw, ln], fittings, outer, notes)


def _fold(L, W, H, t, T, c, tab, closure, ovl=COVER_OVERHANG, ovd=COVER_OVERHANG, hp=HINGE_EXTRA, k=None):
    """R-FOLD: the book box with a folding base (floor + 4 wall boards, wrap hinges) and a second magnet pair."""
    K = _k(k)                                                   # 17 Dec (RIGID_SIX): the factory's own construction values
    parts, boards, wraps, fittings, outer, notes = _book(L, W, H, t, T, c, tab, closure, ovl=ovl, ovd=ovd, hp=hp, k=k)
    base = parts[0]
    # 17 Dec (AUDIT_FIX R12): five boards hinged by the wrap, cut as five (floor + two long + two short walls), no V-grooves.
    # The folding base keeps the one wrap and its net board area (inside lining); the boards are their own parts.
    bl, bwid, bh = base["outside_mm"]
    base.update(name="Folding base", kind="fold_base", board_mm=None, board_pieces=0, grooves=0)
    base["how"] = [[r_[0].replace("Base", "Folding base"), r_[1].replace(" · one V-grooved piece, corners notched", " · floor and four wall boards, hinged by the wrap"), r_[2]]
                   for r_ in base.get("how") or [] if not r_[0].endswith("board")]
    fl, flb = _board("Folding base floor", "base", bl, bwid, extra={"board_net_m2": 0.0, "kind": "fold_board"})
    wl, wlb = _board("Folding base wall, long", "base", bl, bh, count=2, extra={"board_net_m2": 0.0, "kind": "fold_board"})
    ws_, wsb = _board("Folding base wall, short", "base", bwid, bh, count=2, extra={"board_net_m2": 0.0, "kind": "fold_board"})
    fl["how"] = [["Folding base floor board", f"the base outside: length {_g(bl)} · width {_g(bwid)}", f"{_g(bl)} × {_g(bwid)} mm"]]
    wl["how"] = [["Folding base long wall boards (2)", f"length {_g(bl)} (as the floor) · height: base outside {_g(bh)}", f"{_g(bl)} × {_g(bh)} mm"]]
    ws_["how"] = [["Folding base short wall boards (2)", f"width {_g(bwid)} (as the floor) · height {_g(bh)}", f"{_g(bwid)} × {_g(bh)} mm"]]
    parts[1:1] = [fl, wl, ws_]
    boards = [flb, wlb, wlb, wsb, wsb] + boards[1:]
    if closure == "magnet":
        f = fittings[0]
        f["pairs"] = 2
        f["at"].append({"part": "Folding base", "x_mm": base["outside_mm"][0] / 2, "y_mm": base["outside_mm"][2] - T / 2,
                        "where": "front wall and cover flap: a second pair holds the walls up when opened"})
    notes = notes + ["Collapsible: the base is a floor and four wall boards hinged by the wrap; ships flat"]
    return parts, boards, wraps, fittings, outer, notes


def _hinge(L, W, H, t, T, c, tab, k=None):
    """R-HINGE: the full-depth lid and base, joined at the back by a paper strip glued across both."""
    K = _k(k)                                                   # 17 Dec (RIGID_SIX): the factory's own construction values
    parts, boards, wraps, fittings, outer, notes = _lid_base(L, W, H, t, T, c, tab, True, k=k)
    sw = L + 2 * t
    # 17 Dec (AUDIT_FIX R9): the strip is plain paper cut by hand, priced like the cover liner (₹/m²): never printed,
    # laminated or die-cut, so it is not on the wrap drawing (the die) and carries no wrap size
    parts.append({"name": "Hinge strip", "role": "hinge", "kind": "hinge", "count": 1, "wrapped": False,
                  "board_mm": None, "board_pieces": 0, "board_net_m2": 0.0, "wrap_mm": None,
                  "wrap_net_m2": 0.0, "wrap_band": None, "liner_mm": [_r(sw), _r(K["hinge_strip"])], "plain_paper": True,
                  "how": [["Hinge strip (plain paper, cut by hand)", f"base outside length {_g(L)} + 2 × {_g(t)} = {_g(sw)} · {_g(K['hinge_strip'])} mm deep", f"{_g(sw)} × {_g(K['hinge_strip'])} mm"]]})
    return parts, boards, wraps, fittings, outer, notes + [f"Lid hinged at the back by a {K['hinge_strip']:g} mm plain paper strip"]


def _door(L, W, H, t, T, c, tab, closure, ovl=COVER_OVERHANG, ovd=COVER_OVERHANG, hp=HINGE_EXTRA, k=None):
    """R-DOOR: two doors that meet in the middle of the top. 17 Dec (AUDIT_FIX R11): each door hinges on its own spine at
    opposite ends of the tray. Laid open, inside up: door | gap | spine | gap | back | gap | spine | gap | door
    (x across the hinges, y along them). The hinges run along the tray's width; the length overhang (each end along a hinge)
    applies; the depth overhang does not (no free front edge: the doors meet edge to edge, 1 mm apart)."""
    K = _k(k)
    tray, tb, tw = _shell("Base", "base", L, W, H, t, T, tab)
    Lt, Wt, Ht = L + 2 * t, W + 2 * t, H + t
    g = 2 * t + hp
    Lb, S = Wt + 2 * ovl, Ht + 2 * t                            # board length along the hinge; spine width
    Bk = Lt                                                     # the back: as wide as the tray, end to end
    dw = (Lt - DOOR_MEET) / 2                                   # each door: half the top, less half the meeting gap
    back, bk = _board("Cover back", "cover", Bk, Lb, extra={"how": [["Cover back board",
        f"across: tray outside length {_g(Lt)} · along the hinges: tray outside width {_g(Wt)} + 2 × {_g(ovl)} overhang = {_g(Lb)}", f"{_g(Bk)} × {_g(Lb)} mm"]]})
    spine, sp = _board("Cover spine", "cover", S, Lb, count=2, extra={"how": [["Cover spine board (one each end)",
        f"width: tray height {_g(Ht)} + 2 × {_g(t)} board = {_g(S)} · length {_g(Lb)} (as the back)", f"{_g(S)} × {_g(Lb)} mm"]]})
    door, dr = _board("Cover door", "cover", dw, Lb, count=2, extra={"how": [["Cover door board",
        f"across: (tray outside length {_g(Lt)} − {_g(DOOR_MEET)} meeting gap) ÷ 2 = {_g(dw)} · length {_g(Lb)} (as the back)", f"{_g(dw)} × {_g(Lb)} mm"]]})
    fittings = []
    if closure == "magnet":                                     # one pair at each door's meeting edge, centred along it
        _circle(dr, dw - 1 - MAGNET_DIA / 2, Lb / 2, MAGNET_DIA / 2)
        fittings.append({"type": "magnet_pair", "pairs": 2, "dia_mm": MAGNET_DIA, "at": [
            {"part": "Cover door", "x_mm": _r(dw - 1 - MAGNET_DIA / 2), "y_mm": _r(Lb / 2),
             "where": "recessed in each door board at its meeting edge, centred, under the liner (cut-out drawn); x from the hinge"},
            {"part": "Base", "x_mm": _r(Lt / 2), "y_mm": _r(Wt / 2),
             "where": "the matching magnet of each pair: in the other door, so the doors pull shut on each other"}]})
    elif closure == "ribbon":
        fittings.append({"type": "ribbon_tie", "count": 2, "length_mm": K["ribbon_tie"], "total_mm": 2 * K["ribbon_tie"],
                         "at": [{"part": "Cover door", "x_mm": _r(dw - 25), "y_mm": _r(Lb / 2),
                                 "where": "one on each door, glued 25 mm under the liner at the meeting edge, centred; tied across"}]})
    widths = [dw, S, Bk, S, dw]
    cover_b, x = Geometry("rigid"), 0.0
    for piece, w in zip((dr, sp, bk, sp, dr), widths):
        cover_b.merge(piece, x, 0)
        cover_b.cutouts += piece.cutouts
        cover_b.slots += piece.slots
        x += w + g
    span = sum(widths) + 4 * g
    cw = Geometry("rigid")
    WW, WH = span + 2 * T, Lb + 2 * T
    kc = max(0.0, 2 * T - 1.5 * t * math.sqrt(2))
    kc = min(kc, T + min(dw, Lb) / 4)
    pts = _dedupe([(kc, 0), (WW - kc, 0), (WW, kc), (WW, WH - kc), (WW - kc, WH), (kc, WH), (0, WH - kc), (0, kc), (kc, 0)])
    cw.poly(pts, ["cut"] * (len(pts) - 1))
    x = T
    cw.line(x, T, x, T + Lb, "crease")
    for i, (w, lab) in enumerate(zip(widths, ("Door", "Spine", "Back", "Spine", "Door"))):
        cw.panels.append([_r(x), _r(T), _r(w), _r(Lb), lab])
        x += w
        cw.line(x, T, x, T + Lb, "crease")
        if i < 4:
            x += g
            cw.line(x, T, x, T + Lb, "crease")
    cw.line(T, T, T + span, T, "crease")
    cw.line(T, T + Lb, T + span, T + Lb, "crease")
    liner_w, liner_h = span - 2 * K["liner_inset"], Lb - 2 * K["liner_inset"]
    ln = Geometry("rigid")
    _rect_outline(ln, 0, 0, liner_w, liner_h)
    ln.panels.append([0, 0, _r(liner_w), _r(liner_h), "Liner"])
    wrap = {"name": "Cover wrap", "role": "cover", "kind": "cover_wrap", "count": 1, "wrapped": True,
            "board_mm": None, "board_pieces": 0, "board_net_m2": 0.0,
            "wrap_mm": [_r(WW), _r(WH)], "wrap_net_m2": round(cw.area_mm2 / 1e6, 5), "wrap_band": _band(WW * WH / 1e6),
            "liner_mm": [_r(liner_w), _r(liner_h)], "hinge_gap_mm": _r(g), "spine_mm": _r(S),
            "overhang_mm": 0.0, "overhang_len_mm": ovl, "corner_cut_mm": _r(kc),
            "how": [["Hinge gap", f"2 × {_g(t)} board + {_g(hp)} play", f"{_g(g)} mm"],
                    ["Cover wrap blank", f"cover laid open: door {_g(dw)} + gap {_g(g)} + spine {_g(S)} + gap {_g(g)} + back {_g(Bk)} + gap {_g(g)} + spine {_g(S)}"
                                         f" + gap {_g(g)} + door {_g(dw)} = {_g(span)} · width {_g(span)} + 2 × {_g(T)} turn-in = {_g(WW)}"
                                         f" · length {_g(Lb)} + 2 × {_g(T)} = {_g(WH)}", f"{_g(WW)} × {_g(WH)} mm"],
                    ["Cover liner", f"{_g(span)} − 2 × {_g(K['liner_inset'])} inset = {_g(liner_w)} · {_g(Lb)} − 2 × {_g(K['liner_inset'])} = {_g(liner_h)}",
                     f"{_g(liner_w)} × {_g(liner_h)} mm"]]}
    o = sorted([Lt + 2 * t, Lb], reverse=True)                  # a spine board at each end
    outer = [_r(o[0]), _r(o[1]), _r(S)]
    notes = [f"Double door: two doors hinged at opposite ends, meeting in the middle ({DOOR_MEET:g} mm apart); hinge gaps {g:g} mm;"
             f" spines {S:g} mm; cover overhangs the tray {ovl:g} mm at each end along the hinges"]
    return [tray, back, spine, door, wrap], [tb, cover_b], [tw, cw, ln], fittings, outer, notes


def _drawer(L, W, H, t, T, c, tab, pull, ov=SLEEVE_OVERLAP, k=None):
    K = _k(k)                                                   # 17 Dec (RIGID_SIX): the factory's own construction values
    tray, tb, tw = _shell("Drawer", "tray", L, W, H, t, T, tab)
    Lt, Wt, Ht = L + 2 * t, W + 2 * t, H + t
    ws, hs = Wt + 2 * c, Ht + 2 * c                             # sleeve inside
    wo, ho = ws + 2 * t, hs + 2 * t                             # sleeve outside (V-groove on the outer face)
    if 2 * T >= min(wo, ho):
        raise ValueError(f"turn-in {T:g} mm is too wide for the sleeve ({wo:g} × {ho:g} mm)")
    sleeve, sb, sw = _strip("Sleeve", "sleeve", [wo, ho, wo, ho], Lt, ["Top", "Side", "Bottom", "Side"], t,
                            wrap_h=Lt + 2 * T, turn_in=T, overlap=ov, notch_top=True,
                            notch_bottom=True, wrap_offset=T,
                            extra={"inside_mm": [_r(Lt), _r(ws), _r(hs)], "outside_mm": [_r(Lt), _r(wo), _r(ho)],
                                   "how": [["Sleeve inside", f"width: drawer outside {_g(Wt)} + 2 × {_g(c)} clearance = {_g(ws)} · height {_g(Ht)} + 2 × {_g(c)} = {_g(hs)}"
                                                             f" · length = drawer length {_g(Lt)}", f"{_g(Lt)} × {_g(ws)} × {_g(hs)} mm"],
                                           ["Sleeve outside", f"length {_g(Lt)} (open both ends) · width {_g(ws)} + 2 × {_g(t)} board = {_g(wo)} · height {_g(hs)} + 2 × {_g(t)} = {_g(ho)}",
                                            f"{_g(Lt)} × {_g(wo)} × {_g(ho)} mm"],
                                           ["Sleeve board", f"4 panels {_g(wo)} + {_g(ho)} + {_g(wo)} + {_g(ho)} = {_g(2 * (wo + ho))} (one V-grooved strip) × length {_g(Lt)}",
                                            f"{_g(2 * (wo + ho))} × {_g(Lt)} mm"],
                                           ["Sleeve wrap blank", f"{_g(2 * (wo + ho))} + {_g(ov)} overlap = {_g(2 * (wo + ho) + ov)}"
                                                                 f" · {_g(Lt)} + 2 × {_g(T)} turn-in = {_g(Lt + 2 * T)}",
                                            f"{_g(2 * (wo + ho) + ov)} × {_g(Lt + 2 * T)} mm"]]})
    fittings = []
    if pull == "ribbon":
        fittings.append({"type": "ribbon_pull", "count": 1, "length_mm": K["ribbon_pull"], "total_mm": K["ribbon_pull"],
                         "at": [{"part": "Drawer", "x_mm": _r(Wt / 2), "y_mm": _r(Ht / 2),
                                 "where": "front wall, centred: loop out through a slit, ends glued inside"}]})
    outer = [_r(Lt), _r(wo), _r(ho)]
    notes = [f"Sleeve inside {ws:g} × {hs:g} mm (drawer + {c:g} mm each side)"]
    return [tray, sleeve], [tb, sb], [tw, sw], fittings, outer, notes


def _neck(L, W, H, t, T, c, tab, ov=SLEEVE_OVERLAP, k=None):
    K = _k(k)                                                   # 17 Dec (RIGID_SIX): the factory's own construction values
    depth = max(K['lid_min'], K['lid_share'] * H)
    base_in = H - depth - K["neck_show"]                            # base inside depth (collar stands on its floor)
    if base_in < MIN_BASE_DEPTH:
        raise ValueError(f"H = {H:g} mm is too shallow for a shoulder-neck box "
                         f"(needs at least {depth + K["neck_show"] + MIN_BASE_DEPTH:g} mm)")
    co_l, co_w = L + 2 * t, W + 2 * t                          # collar outside
    proud = depth + K["neck_show"]                                  # collar above the base's top edge
    collar, cb, cw = _strip("Neck", "collar", [co_l, co_w, co_l, co_w], H, ["Neck", "Neck", "Neck", "Neck"], t,
                            wrap_h=proud + K["neck_glue"] + T, turn_in=T, overlap=ov, notch_top=True,
                            notch_bottom=False, wrap_offset=T,
                            extra={"inside_mm": [_r(L), _r(W), _r(H)], "outside_mm": [_r(co_l), _r(co_w), _r(H)],
                                   "proud_mm": _r(proud), "show_mm": K["neck_show"],
                                   "how": [["Neck outside", f"{_g(L)} + 2 × {_g(t)} board = {_g(co_l)} · {_g(W)} + 2 × {_g(t)} = {_g(co_w)} · height {_g(H)} (your inside height)",
                                            f"{_g(co_l)} × {_g(co_w)} × {_g(H)} mm"],
                                           ["Neck board", f"4 panels {_g(co_l)} + {_g(co_w)} + {_g(co_l)} + {_g(co_w)} = {_g(2 * (co_l + co_w))} (one V-grooved strip) × height {_g(H)}",
                                            f"{_g(2 * (co_l + co_w))} × {_g(H)} mm"],
                                           ["Neck wrap blank", f"{_g(2 * (co_l + co_w))} + {_g(ov)} overlap = {_g(2 * (co_l + co_w) + ov)}"
                                                               f" · stands proud: {_g(depth)} lid + {_g(K['neck_show'])} band = {_g(proud)}"
                                                               f" · height {_g(proud)} + {_g(K['neck_glue'])} glued below + {_g(T)} turn-in = {_g(proud + K["neck_glue"] + T)}",
                                            f"{_g(2 * (co_l + co_w) + ov)} × {_g(proud + K["neck_glue"] + T)} mm"]]})
    base, bb, bw = _shell("Base", "base", co_l, co_w, base_in, t, T, tab,
                          inside_how=f"length and width = neck outside {_g(co_l)} × {_g(co_w)} · depth: {_g(H)} − {_g(depth)} lid − {_g(K['neck_show'])} band = {_g(base_in)}")
    lid, lb, lw = _shell("Lid", "lid", co_l + 2 * c, co_w + 2 * c, depth, t, T, tab,
                         inside_how=f"neck outside {_g(co_l)} + 2 × {_g(c)} clearance = {_g(co_l + 2 * c)} · {_g(co_w)} + 2 × {_g(c)} = {_g(co_w + 2 * c)}"
                                    f" · depth max({_g(K['lid_min'])}, {K['lid_share']:g} × {_g(H)}) = {_g(depth)}")
    outer = [_r(co_l + 2 * c + 2 * t), _r(co_w + 2 * c + 2 * t), _r(H + 2 * t)]
    notes = [f"Neck stands {proud:g} mm proud of the base; {K['neck_show']:g} mm band shows when closed",
             f"Lid {depth:g} mm deep, base {base_in:g} mm inside"]
    return [base, collar, lid], [bb, cb, lb], [bw, cw, lw], [], outer, notes


# ---------------------------------------------------------------- entry point

def rigid_geometry(design, inner_mm, greyboard_mm=2.0, turn_in_mm=TURN_IN, lid_clear_mm=LID_CLEAR,
                   corner_tab_mm=CORNER_TAB, board_gsm=None, density_kg_m3=DENSITY, wrap_gsm=None,
                   closure=None, pull="ribbon", sleeve_overlap_mm=SLEEVE_OVERLAP, cover_overhang_mm=None, hinge_play_mm=HINGE_EXTRA, construction=None):
    """Parts, fittings, totals and drawn dielines for a rigid box.

    design: one of DESIGNS. inner_mm: inside [L, W, H] (L and W are swapped so L is the longer side).
    greyboard_mm 1.5–3; turn_in_mm 5–40 (from the outer top edge); lid_clear_mm 0–5 each side.
    board_gsm: greyboard gsm (the rate card has one per thickness); None = density_kg_m3 × thickness.
    wrap_gsm: optional, adds wrap kg. closure (R-BOOK, R-FOLD): "magnet" (default) | "ribbon" | "none".
    pull (R-DRAW): "ribbon" (default) | "none". Raises ValueError on bad input."""
    L, W, H, t, T, c, tab = _check_inputs(design, inner_mm, greyboard_mm, turn_in_mm, lid_clear_mm, corner_tab_mm)
    ovl_, ovd_ = (cover_overhang_mm or (COVER_OVERHANG, COVER_OVERHANG))       # 17 Dec (RIGID_WRAPS O1): length (each end), depth (front)
    for v_ in (ovl_, ovd_):
        if not 0 <= _num(v_, "cover_overhang_mm") <= 15:
            raise ValueError(f"cover overhang {v_:g} mm is outside 0–15 mm")
    ovl_, ovd_ = float(ovl_), float(ovd_)
    hp_ = _num(hinge_play_mm, "hinge_play_mm")                     # 17 Dec (RIGID_WRAPS H1)
    if not 0 <= hp_ <= 5:
        raise ValueError(f"hinge play {hp_:g} mm is outside 0–5 mm")
    if design in FLAP_DESIGNS:
        closure = closure or "magnet"
        if closure not in ("magnet", "ribbon", "none"):
            raise ValueError(f"closure must be magnet, ribbon or none, got {closure!r}")
    elif closure not in (None, "none"):
        raise ValueError(f"{design} takes no closure (only R-BOOK, R-FOLD and R-DOOR do)")
    if design == "R-DRAW" and pull not in ("ribbon", "none", None):
        raise ValueError(f"pull must be ribbon or none, got {pull!r}")

    if design in ("R-LID", "R-LIDF"):
        parts, boards, wraps, fittings, outer, notes = _lid_base(L, W, H, t, T, c, tab, design == "R-LIDF", k=construction)
    elif design == "R-BOOK":
        parts, boards, wraps, fittings, outer, notes = _book(L, W, H, t, T, c, tab, closure, ovl=ovl_, ovd=ovd_, hp=hp_, k=construction)
    elif design == "R-FOLD":
        parts, boards, wraps, fittings, outer, notes = _fold(L, W, H, t, T, c, tab, closure, ovl=ovl_, ovd=ovd_, hp=hp_, k=construction)
    elif design == "R-HINGE":
        parts, boards, wraps, fittings, outer, notes = _hinge(L, W, H, t, T, c, tab, k=construction)
    elif design == "R-DOOR":
        parts, boards, wraps, fittings, outer, notes = _door(L, W, H, t, T, c, tab, closure, ovl=ovl_, ovd=ovd_, hp=hp_, k=construction)
    elif design == "R-DRAW":
        parts, boards, wraps, fittings, outer, notes = _drawer(L, W, H, t, T, c, tab, pull or "none", _sleeve_ov(sleeve_overlap_mm), k=construction)
    else:
        parts, boards, wraps, fittings, outer, notes = _neck(L, W, H, t, T, c, tab, _sleeve_ov(sleeve_overlap_mm), k=construction)

    gsm = float(board_gsm) if board_gsm is not None else round(float(density_kg_m3) * t, 1)   # kg/m³ × mm = g/m²
    if gsm <= 0:
        raise ValueError("board_gsm / density must be positive")
    for p in parts:
        p["board_m2"] = round(p["board_mm"][0] * p["board_mm"][1] / 1e6, 5) if p["board_mm"] else 0.0
        p["wrap_m2"] = round(p["wrap_mm"][0] * p["wrap_mm"][1] / 1e6, 5) if p["wrap_mm"] else 0.0
        p["liner_m2"] = round(p["liner_mm"][0] * p["liner_mm"][1] / 1e6, 5) if p["liner_mm"] else 0.0
    n = lambda key: sum(p[key] * p["count"] for p in parts)                       # noqa: E731
    board_m2, board_net = n("board_m2"), n("board_net_m2")
    wrap_m2, wrap_net, liner_m2 = n("wrap_m2"), n("wrap_net_m2"), n("liner_m2")
    totals = {
        "greyboard_mm": t, "board_gsm": gsm,
        "greyboard_m2": round(board_m2, 4),             # guillotine blanks (what comes off the sheet per box)
        "greyboard_net_m2": round(board_net, 4),        # after corner notches / magnet holes
        "greyboard_kg": round(board_m2 * gsm / 1000, 4),
        "greyboard_net_kg": round(board_net * gsm / 1000, 4),
        "board_pieces": sum(p["board_pieces"] * p["count"] for p in parts),
        "wrap_m2": round(wrap_m2, 4), "wrap_net_m2": round(wrap_net, 4), "liner_m2": round(liner_m2, 4),
        "wrapped_pieces": sum(p["count"] for p in parts if p["wrapped"]),
        "magnet_pairs": sum(f.get("pairs", 0) for f in fittings),
        "ribbon_mm": sum(f.get("total_mm", 0) for f in fittings if f["type"].startswith("ribbon")),
    }
    if wrap_gsm:
        totals["wrap_kg"] = round((wrap_m2 + liner_m2) * float(wrap_gsm) / 1000, 4)
    inner = [_r(L), _r(W), _r(H)]
    notes = notes + ["Rigid: greyboard guillotine-cut, V-grooved, hand-wrapped"]
    return {
        "design": design, "label": DESIGNS[design], "inner_mm": inner, "outer_mm": outer,
        "greyboard_mm": t, "turn_in_mm": T, "lid_clear_mm": c,
        "parts": parts, "fittings": fittings, "totals": totals,
        "dielines": {"board": _finish(_layout(boards), design, inner, outer, t, notes),
                     "wrap": _finish(_layout(wraps), design, inner, outer, t, notes)},
        "notes": notes,
    }

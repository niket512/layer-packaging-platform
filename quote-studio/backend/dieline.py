"""Dieline engine: draws each box style as cut, crease and perforation lines from the inside size.

All units are mm. Coordinates: x to the right, y down, origin at the blank's top-left.
generate() returns the blank size, rule lengths by kind, the net board area, and what the
cutting and joining operations need: cut-outs to strip, glue joints, lock bottoms, window film.
Sheet layout (ups) is worked out separately.
"""
import contextvars
import math

# Factory settings for one generate() call (set by generate, read by the generators): blank allowance and
# glue flap. A ContextVar keeps concurrent requests on the threaded server apart.
_OPTS = contextvars.ContextVar("dieline_opts", default={})
GLUE_FLAP_MM = 35.0         # default glue flap width; a rate card can override it (geometry.glue_flap_mm)


def glue_flap():
    """Glue flap width for the box being drawn: the factory's setting, else 35 mm."""
    v = _OPTS.get().get("glue_flap")
    return GLUE_FLAP_MM if v is None else float(v)


def carton_glue_flap(default=15.0):
    """Glue flap on carton board (t <= 0.6 mm): the factory's carton setting, else 15 mm."""
    v = _OPTS.get().get("carton_glue_flap")
    return default if v is None else float(v)


def allow_per_side(t, axis=None):
    """What each panel (and each flap edge) adds to the inside size on a slotted box. Today's rule is the board
    thickness t, so the blank grows by 4t both ways; a factory's blank allowance (mm) replaces 4t when set.
    axis "len" (along the blank: 2L + 2W) or "deckle" (across it: W + H) reads that direction's allowance (C10),
    falling back to the one value for both."""
    o = _OPTS.get()
    a = o.get("allowance_" + axis) if axis else None
    if a is None:
        a = o.get("allowance")
    return t if a is None else float(a) / 4

# Board caliper by flute (mm). "none" is a single board (duplex/carton).
CALIPER = {"E": 1.5, "B": 3.0, "C": 4.0, "A": 4.8, "F": 1.0, "BC": 7.0, "EB": 4.5, "BE": 4.5, "AC": 8.5, "BB": 6.0, "CC": 8.0, "EE": 3.0,
           "AB": 7.5, "ABC": 12.0, "BBC": 10.0, "none": 0.5,
           "G": 0.6, "AA": 9.5, "AAA": 14.5, "ABA": 12.5, "ACA": 13.5, "BBB": 9.0, "BCB": 10.0, "CCC": 12.0}

STYLES = {
    "rsc": "Shipping box (RSC, FEFCO 0201)",
    "hsc": "Open-top box (HSC, FEFCO 0200)",
    "fol": "Full-overlap box (FOL, FEFCO 0203)",
    "telescope": "Lid-and-base box (telescope, FEFCO 0320)",
    "mailer": "Mailer box (roll-end tuck front, FEFCO 0427)",
    "tray": "Tray (die-cut, FEFCO 0422 type)",
    "tuck_end": "Product box (reverse tuck end)",
    "crash_lock": "Product box (crash-lock bottom)",
    "sleeve": "Sleeve (open both ends)",
}

FEATURES = {"window": "Window", "handle_holes": "Handle holes", "tear_strip": "Tear-open strip",
            "vents": "Air vents"}

# How each style is made: pieces, factory glue/stitch/tape joints, lock bottom
MAKE = {
    "rsc": {"joints": 1}, "hsc": {"joints": 1}, "fol": {"joints": 1}, "telescope": {"joints": 2},
    "mailer": {"joints": 0}, "tray": {"joints": 0}, "tuck_end": {"joints": 1},
    "crash_lock": {"joints": 1, "lock_bottom": True}, "sleeve": {"joints": 1},
}


class Geometry:
    def __init__(self, style):
        self.style = style
        self.segs = []      # [x1, y1, x2, y2, kind]  kind: cut | crease | perf
        self.panels = []    # [x, y, w, h, label]
        self.area_mm2 = 0.0
        self.cutouts = 0
        self.slots = 0          # 24 Dec (user): tab-lock slots, cut and cleared by the die itself (no stripping tick, no stripping charge)
        self.window_m2 = 0.0
        self.notes = []
        self.form = None
        self.joints = None
        self.lock_bottom = None     # set by a design generator; None = take it from MAKE[style]
        self.design = None          # catalogue code drawn exactly by a design generator
        self.pieces = 1
        self.feature_panels = {}    # {"window": [labels], "handle_holes": [...], "vents": [...], "tear_strip": [...]}

    def line(self, x1, y1, x2, y2, kind="cut"):
        if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
            return
        self.segs.append([round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1), kind])

    def poly(self, pts, kinds, area=True):
        """Polyline pts[i]→pts[i+1] with kinds[i] (cut, crease, perf or None to skip).
        With area=True the closed polygon's area counts towards the net board area."""
        for i, k in enumerate(kinds):
            if k:
                (x1, y1), (x2, y2) = pts[i], pts[i + 1]
                self.line(x1, y1, x2, y2, k)
        if area:
            closed = list(pts) + ([pts[0]] if pts[0] != pts[-1] else [])
            self.area_mm2 += abs(_shoelace(closed))

    def rect(self, x, y, w, h, label=None, top=None, right=None, bottom=None, left=None):
        pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
        self.poly(pts, [top, right, bottom, left])
        if label:
            self.panels.append([round(x, 1), round(y, 1), round(w, 1), round(h, 1), label])

    def hole(self, pts, slot=False):
        """A cut-out (closed outline cut through, waste stripped out). slot=True: a tab-lock slot, a thin sliver the die clears
        as it cuts (24 Dec, user: a mailer's lock slots never ask for the "strip cut-outs" tick)."""
        closed = list(pts) + [pts[0]]
        self.poly(closed, ["cut"] * (len(closed) - 1), area=False)
        self.area_mm2 -= abs(_shoelace(closed))
        if slot:
            self.slots += 1
        else:
            self.cutouts += 1

    def merge(self, other, dx=0.0, dy=0.0):
        for s in other.segs:
            self.segs.append([s[0] + dx, s[1] + dy, s[2] + dx, s[3] + dy, s[4]])
        for p in other.panels:
            self.panels.append([p[0] + dx, p[1] + dy, p[2], p[3], p[4]])
        self.area_mm2 += other.area_mm2

    def bounds(self):
        xs = [v for s in self.segs for v in (s[0], s[2])]
        ys = [v for s in self.segs for v in (s[1], s[3])]
        return min(xs), min(ys), max(xs), max(ys)

    def finish(self, inner, outer, caliper):
        minx, miny, maxx, maxy = self.bounds()
        for s in self.segs:
            s[0], s[1], s[2], s[3] = (round(v, 1) for v in (s[0] - minx, s[1] - miny, s[2] - minx, s[3] - miny))
        for p in self.panels:
            p[0] = round(p[0] - minx, 1); p[1] = round(p[1] - miny, 1)
        w, h = maxx - minx, maxy - miny
        length = {k: sum(_len(s) for s in self.segs if s[4] == k) for k in ("cut", "crease", "perf")}
        mk = MAKE[self.style]
        return {
            "style": self.style,
            "style_label": STYLES[self.style],
            "inner_mm": inner,
            "outer_mm": outer,
            "caliper_mm": caliper,
            "blank_mm": [round(w, 1), round(h, 1)],
            "blank_m2": round(w * h / 1e6, 4),
            "net_m2": round(self.area_mm2 / 1e6, 4),
            "cut_m": round(length["cut"] / 1000, 2),
            "crease_m": round(length["crease"] / 1000, 2),
            "perf_m": round(length["perf"] / 1000, 2),
            "rule_m": round(sum(length.values()) / 1000, 2),
            "cutouts": self.cutouts,
            "slots": self.slots,
            "window_m2": round(self.window_m2, 4),
            "joints": mk["joints"] if self.joints is None else self.joints,
            "form": self.form,
            "lock_bottom": bool(mk.get("lock_bottom")) if self.lock_bottom is None else bool(self.lock_bottom),
            "design": self.design,
            "exact": bool(self.design),
            "pieces": self.pieces,
            "notes": self.notes,
            "segments": self.segs,
            "panels": self.panels,
        }


def _len(s):
    return math.hypot(s[2] - s[0], s[3] - s[1])


def _shoelace(pts):
    return sum(pts[i][0] * pts[i + 1][1] - pts[i + 1][0] * pts[i][1] for i in range(len(pts) - 1)) / 2


def _outer(L, W, H, t):
    return [round(L + 2 * t, 1), round(W + 2 * t, 1), round(H + 2 * t, 1)]


# ---------------------------------------------------------------- slotted family (FEFCO 02xx)

def _slotted(style, L, W, H, t, top_flap, bottom_flap, names=("Side", "End", "Side", "End"), panels=None):
    """Four panels and a glue flap, with flaps of the given heights top and bottom (0 = none). panels: the panel
    widths to draw instead, as fractions of the box (C12 pieces): ("L", "W") or ("L",) or ("W",)."""
    g = Geometry(style)
    ta, td = allow_per_side(t, "len"), allow_per_side(t, "deckle")     # t by default: panels L + t, body H + 2t
    PL, PW, BH = L + ta, W + ta, H + 2 * td
    gl = glue_flap()
    s = max(6.0, 2 * t + 2)                 # slot width
    if panels:
        xs = [gl]
        for k in panels:
            xs.append(xs[-1] + (PL if k == "L" else PW))
    else:
        xs = [gl, gl + PL, gl + PL + PW, gl + 2 * PL + PW, gl + 2 * PL + 2 * PW]
    n = len(xs) - 1
    X = xs[-1]
    y0, y1 = top_flap, top_flap + BH        # body top and bottom
    Y = y1 + bottom_flap

    if gl > 0:
        tp = 10.0
        g.poly([(gl, y0), (0, y0 + tp), (0, y1 - tp), (gl, y1)], ["cut", "cut", "cut"])
        g.line(gl, y0, gl, y1, "crease")
    else:                                   # no glue flap (taped or stitched edge to edge)
        g.line(0, y0, 0, y1, "cut")
    for i in range(n):
        a, b = xs[i], xs[i + 1]
        li = s / 2 if i > 0 else 0
        ri = s / 2 if i < n - 1 else 0
        g.rect(a, y0, b - a, BH, names[i])
        for top, f in ((True, top_flap), (False, bottom_flap)):
            edge = y0 if top else y1
            if f <= 0:                                          # open end: plain cut edge
                g.line(a, edge, b, edge, "cut")
                continue
            ya = 0 if top else Y
            g.line(a + li, ya, b - ri, ya, "cut")
            g.line(a + li, edge, b - ri, edge, "crease")
            g.line(a + li, ya, a + li, edge, "cut")
            g.line(b - ri, ya, b - ri, edge, "cut")
            g.area_mm2 += (b - a - li - ri) * f
            if i < n - 1:
                g.line(b - s / 2, edge, b + s / 2, edge, "cut")   # slot bottom
        if i < n - 1:
            g.line(b, y0, b, y1, "crease")
    g.line(X, y0, X, y1, "cut")
    return g


def rsc(L, W, H, t):
    f = (W + 2 * allow_per_side(t, "deckle")) / 2                                        # flaps meet in the middle
    return _slotted("rsc", L, W, H, t, f, f), [L, W, H], _outer(L, W, H, t), t


def hsc(L, W, H, t):
    f = (W + 2 * allow_per_side(t, "deckle")) / 2
    return _slotted("hsc", L, W, H, t, 0, f), [L, W, H], _outer(L, W, H, t), t


def fol(L, W, H, t):
    f = W + allow_per_side(t, "deckle")                         # outer flaps cover the full width
    return _slotted("fol", L, W, H, t, f, f), [L, W, H], _outer(L, W, H, t), t


def telescope(L, W, H, t):
    """Two open trays: the base, and a shallower lid that slides over it (FEFCO 0320)."""
    ta = allow_per_side(t, "deckle")
    base = _slotted("telescope", L, W, H, t, 0, (W + 2 * ta) / 2)
    lid_h = max(30.0, min(0.4 * H, 80.0))
    Lo, Wo = L + 2 * t + 2, W + 2 * t + 2                        # lid fits over the base
    lid = _slotted("telescope", Lo, Wo, lid_h, t, (Wo + 2 * ta) / 2, 0,
                   names=("Lid side", "Lid end", "Lid side", "Lid end"))
    _, _, _, by = base.bounds()
    base.merge(lid, 0, by + 20)                                  # lid blank laid out below the base
    return base, [L, W, H], [round(Lo + 2 * t, 1), round(Wo + 2 * t, 1), round(H + 2 * t, 1)], t


SPLIT_STYLES = ("rsc", "hsc", "fol")      # C12: slotted boxes that can be made in 2 or 4 pieces


def split_pieces(style, inner_mm, caliper, n, allowance=None, glue_flap=None, allowance_len=None,
                 allowance_deckle=None):
    """C12: a slotted box too long for the sheet, made in n pieces joined by the factory: 2 pieces of L + W, or 4
    single panels, each with its own glue flap. Returns (pieces, drawing): each piece as generate() returns a blank
    (the largest first), and all the pieces drawn one under the other for the dieline."""
    L, W, H = (float(v) for v in inner_mm)
    if W > L:
        L, W = W, L
    t = float(caliper)
    token = _OPTS.set({"allowance": allowance, "glue_flap": glue_flap, "allowance_len": allowance_len,
                       "allowance_deckle": allowance_deckle})
    try:
        td = allow_per_side(t, "deckle")
        f = {"rsc": ((W + 2 * td) / 2,) * 2, "hsc": (0, (W + 2 * td) / 2),
             "fol": ((W + td),) * 2}[style]
        kinds = [("L", "W")] * 2 if n == 2 else [("L",), ("W",), ("L",), ("W",)]
        names = {"L": "Side", "W": "End"}
        out = []
        for k in kinds:
            g = _slotted(style, L, W, H, t, f[0], f[1], names=tuple(names[x] for x in k), panels=k)
            out.append(g)
        drawing = Geometry(style)
        y = 0.0
        for g in out:
            drawing.merge(g, 0, y)
            y = drawing.bounds()[3] + 20
        outer = _outer(L, W, H, t)
        pieces = [g.finish([L, W, H], outer, t) for g in out]
        draw = drawing.finish([L, W, H], outer, t)
        return pieces, draw
    finally:
        _OPTS.reset(token)


def telescope_trays(L, W, H, t):
    """Printed gift-box form: a die-cut base tray and a slightly larger lid tray, printed as two pieces."""
    base = tray(L, W, H, t)[0]
    lid_h = max(30.0, min(0.4 * H, 80.0))
    Lo, Wo = L + 2 * t + 2, W + 2 * t + 2
    lid = tray(Lo, Wo, lid_h, t)[0]
    lid.panels = [[*p[:4], "Lid " + p[4].lower()] for p in lid.panels]
    _, _, _, by = base.bounds()
    base.merge(lid, 0, by + 20)
    base.style, base.form, base.joints = "telescope", "trays", 0
    return base, [L, W, H], [round(Lo + 2 * t, 1), round(Wo + 2 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- Mailer (FEFCO 0427)

def mailer(L, W, H, t):
    g = Geometry("mailer")
    BL, BW = L + 2 * t, W + 2 * t                 # base
    Hs, Hi = H + t, H - t                         # side wall outer, inner (roll-over)
    Hb = Hf = H + t                               # back and front walls
    LID = BW + t
    T = max(15.0, min(0.7 * H, 0.35 * BW))        # tuck flap depth
    tab = 10.0                                    # locking tabs on the inner side walls
    S = Hs + Hi                                   # side area width
    x0, x1 = S + tab, S + tab + BL                # centre column
    yT, yL, yB, yS, yF = 0.0, T, T + LID, T + LID + Hb, T + LID + Hb + BW
    yEnd = yF + Hf
    d = max(10.0, Hi - 2)                         # lid dust flap width
    e = min(0.45 * BW, S)                         # ear width (front and back walls)

    g.poly([(x0 + 3, yL), (x0 + 12, yT), (x1 - 12, yT), (x1 - 3, yL)], ["cut", "cut", "cut"])
    g.line(x0 + 3, yL, x1 - 3, yL, "crease")
    g.line(x0, yL, x0 + 3, yL, "cut"); g.line(x1 - 3, yL, x1, yL, "cut")
    g.panels.append([x0, yT, BL, T, "Tuck"])
    g.rect(x0, yL, BL, LID, "Lid")
    g.rect(x0, yB, BL, Hb, "Back", top="crease")
    g.rect(x0, yS, BL, BW, "Base", top="crease", bottom="crease")
    g.rect(x0, yF, BL, Hf, "Front", bottom="cut")

    for side in (-1, 1):
        cx = x0 if side < 0 else x1
        o = -1 if side < 0 else 1

        def X(dx):
            return cx + o * dx
        tp = min(0.6 * d, 0.45 * LID)            # taper, kept inside the lid on tall boxes
        g.poly([(X(0), yL), (X(d), yL + tp), (X(d), yB), (X(0), yB)], ["cut", "cut", "cut"])
        g.line(X(0), yL, X(0), yB, "crease")
        g.poly([(X(0), yB), (X(e), yB + 8), (X(e), yS)], ["cut", "cut"], area=False)
        g.line(X(0), yB, X(0), yS, "crease")
        g.area_mm2 += e * (Hb - 4)
        g.line(X(0), yS, X(0), yF, "crease")
        g.line(X(Hs), yS, X(Hs), yF, "crease")
        g.line(X(Hs + 2 * t), yS, X(Hs + 2 * t), yF, "crease")
        g.line(X(0), yS, X(S), yS, "cut")
        g.line(X(0), yF, X(S), yF, "cut")
        q1, q2 = yS + BW * 0.25, yS + BW * 0.75
        g.poly([(X(S), yS), (X(S), q1 - 15), (X(S + tab), q1 - 12), (X(S + tab), q1 + 12),
                (X(S), q1 + 15), (X(S), q2 - 15), (X(S + tab), q2 - 12), (X(S + tab), q2 + 12),
                (X(S), q2 + 15), (X(S), yF)], ["cut"] * 9, area=False)
        g.area_mm2 += S * BW + 2 * tab * 24
        g.panels.append([min(X(0), X(Hs)), yS, Hs, BW, "Side"])
        g.poly([(X(e), yF), (X(e), yEnd - 8), (X(0), yEnd)], ["cut", "cut"], area=False)
        g.line(X(0), yF, X(0), yEnd, "crease")
        g.area_mm2 += e * (Hf - 4)
    outer = [round(L + 4 * t, 1), round(W + 2 * t, 1), round(H + 2 * t, 1)]
    return g, [L, W, H], outer, t


# ---------------------------------------------------------------- Tray (die-cut, no glue)

def tray(L, W, H, t):
    g = Geometry("tray")
    BL, BW, Hw = L + 2 * t, W + 2 * t, H + t
    x0, y0 = Hw, Hw
    g.rect(x0, y0, BL, BW, "Base", top="crease", right="crease", bottom="crease", left="crease")
    g.rect(x0, 0, BL, Hw, "Side wall", top="cut")
    g.rect(x0, y0 + BW, BL, Hw, "Side wall", bottom="cut")
    g.rect(0, y0, Hw, BW, "End wall", left="cut")
    g.rect(x0 + BL, y0, Hw, BW, "End wall", right="cut")
    ear = Hw - 4                                                 # corner ears fold inside the end walls
    for cx, cy, ox, oy in ((x0, 0, -1, 0), (x0 + BL, 0, 1, 0), (x0, y0 + BW, -1, 1), (x0 + BL, y0 + BW, 1, 1)):
        yt = cy if oy == 0 else cy
        g.line(cx, yt, cx, yt + Hw, "crease")
        g.poly([(cx, yt + 2), (cx + ox * ear, yt + 6), (cx + ox * ear, yt + Hw - 2), (cx, yt + Hw - 2)],
               ["cut", "cut", "cut"])
    return g, [L, W, H], _outer(L, W, H, t), t


# ---------------------------------------------------------------- Tuck-end family

def _tuck(style, L, W, H, t, bottom):
    g = Geometry(style)
    PL, PW, BH = L + t, W + t, H + t
    gl = carton_glue_flap() if t <= 0.6 else 20.0 + t
    T = 15.0 + 2 * t
    Dh = min(PW * 0.7, PL * 0.6)
    xs = [gl, gl + PL, gl + PL + PW, gl + 2 * PL + PW, gl + 2 * PL + 2 * PW]
    X = xs[-1]
    yt = PW + T
    yb = yt + BH

    g.poly([(gl, yt), (0, yt + 8), (0, yb - 8), (gl, yb)], ["cut", "cut", "cut"])
    g.line(gl, yt, gl, yb, "crease")
    for i, name in enumerate(["Front", "Side", "Back", "Side"]):
        a, b = xs[i], xs[i + 1]
        g.rect(a, yt, b - a, BH, name)
        if i < 3:
            g.line(b, yt, b, yb, "crease")
    g.line(X, yt, X, yb, "cut")

    def closure(lid_panel, dust_panels, plain_panel, top):
        sgn = -1 if top else 1
        edge = yt if top else yb

        def Y_(dy):
            return edge + sgn * dy
        a, b = xs[lid_panel], xs[lid_panel + 1]
        g.line(a, edge, b, edge, "crease")
        g.line(a + 2, Y_(PW), b - 2, Y_(PW), "crease")
        g.line(a, edge, a, Y_(PW), "cut"); g.line(b, edge, b, Y_(PW), "cut")
        g.line(a, Y_(PW), a + 2, Y_(PW), "cut"); g.line(b - 2, Y_(PW), b, Y_(PW), "cut")
        g.poly([(a + 2, Y_(PW)), (a + 8, Y_(PW + T)), (b - 8, Y_(PW + T)), (b - 2, Y_(PW))], ["cut", "cut", "cut"])
        g.area_mm2 += (b - a) * PW
        g.panels.append([a, min(edge, Y_(PW)), b - a, PW, "Lid"])
        for p in dust_panels:
            a, b = xs[p], xs[p + 1]
            g.poly([(a + 1, edge), (a + 3, Y_(Dh)), (b - 10, Y_(Dh)), (b - 1, Y_(Dh * 0.3)), (b - 1, edge)],
                   ["cut", "cut", "cut", "cut"])
            g.line(a + 1, edge, b - 1, edge, "crease")
            g.line(a, edge, a + 1, edge, "cut"); g.line(b - 1, edge, b, edge, "cut")
        a, b = xs[plain_panel], xs[plain_panel + 1]
        g.line(a, edge, b, edge, "cut")

    closure(2, [1, 3], 0, top=True)
    if bottom == "tuck":
        closure(0, [1, 3], 2, top=False)
    else:                                       # crash-lock: four bottom flaps, glued at the factory
        for i in range(4):
            a, b = xs[i], xs[i + 1]
            pw = b - a
            hf = PW * (0.75 if i in (0, 2) else 0.55)
            g.line(a, yb, b, yb, "crease")
            g.poly([(a, yb), (a, yb + hf), (b - min(hf, pw) * 0.5, yb + hf), (b, yb + hf * 0.4), (b, yb)],
                   ["cut", "cut", "cut", "cut"])
            g.line(a, yb, a + min(hf, pw * 0.5), yb + min(hf, pw * 0.5), "crease")   # glue-flap fold
            g.panels.append([a, yb, pw, hf, "Lock flap"])
    outer = _outer(L, W, H, t)
    return g, [L, W, H], outer, t


def tuck_end(L, W, H, t):
    return _tuck("tuck_end", L, W, H, t, "tuck")


def crash_lock(L, W, H, t):
    return _tuck("crash_lock", L, W, H, t, "crash")


def sleeve(L, W, H, t):
    g = Geometry("sleeve")
    PL, PW, BH = L + t, W + t, H
    gl = carton_glue_flap() if t <= 0.6 else 20.0 + t
    xs = [gl, gl + PL, gl + PL + PW, gl + 2 * PL + PW, gl + 2 * PL + 2 * PW]
    g.poly([(gl, 0), (0, 8), (0, BH - 8), (gl, BH)], ["cut", "cut", "cut"])
    g.line(gl, 0, gl, BH, "crease")
    for i, name in enumerate(["Front", "Side", "Back", "Side"]):
        a, b = xs[i], xs[i + 1]
        g.rect(a, 0, b - a, BH, name, top="cut", bottom="cut")
        if i < 3:
            g.line(b, 0, b, BH, "crease")
    g.line(xs[-1], 0, xs[-1], BH, "cut")
    return g, [L, W, H], [round(L + 2 * t, 1), round(W + 2 * t, 1), round(H, 1)], t


GENERATORS = {"rsc": rsc, "hsc": hsc, "fol": fol, "telescope": telescope, "mailer": mailer, "tray": tray,
              "tuck_end": tuck_end, "crash_lock": crash_lock, "sleeve": sleeve}


# ---------------------------------------------------------------- features (cut-outs, perforation)

WINDOW_ON = {"mailer": ["Lid"], "tuck_end": ["Front"], "crash_lock": ["Front"], "sleeve": ["Front"],
             "tray": ["Side wall"], "telescope": ["Lid side"]}
HANDLES_ON = {"mailer": ["Side"], "tray": ["End wall"], "tuck_end": ["Side"], "crash_lock": ["Side"]}
BODY = {"Side", "End", "Front", "Back"}


def _panels(g, labels):
    return [p for p in g.panels if p[4] in labels]


def _stadium(cx, cy, w, h, n=6):
    r = h / 2
    pts = []
    for k in range(n + 1):                                       # right end
        a = -math.pi / 2 + math.pi * k / n
        pts.append((cx + w / 2 - r + r * math.cos(a), cy + r * math.sin(a)))
    for k in range(n + 1):                                       # left end
        a = math.pi / 2 + math.pi * k / n
        pts.append((cx - w / 2 + r + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def add_features(g, features):
    style = g.style
    fp = g.feature_panels or {}
    for f in features or []:
        if f == "window":
            targets = _panels(g, fp.get("window") or WINDOW_ON.get(style, ["Side"]))[:1]
            for x, y, w, h, _ in targets:
                ww, wh = w * 0.5, h * 0.4
                if ww < 30 or wh < 30:
                    g.notes.append("Window left out: the panel is too small")
                    continue
                x1, y1 = x + (w - ww) / 2, y + (h - wh) / 2
                g.hole([(x1, y1), (x1 + ww, y1), (x1 + ww, y1 + wh), (x1, y1 + wh)])
                g.window_m2 += (ww + 20) * (wh + 20) / 1e6           # film overlaps 10 mm each side
            if not targets:
                g.notes.append("Window left out: no panel for it on this style")
        elif f == "handle_holes":
            targets = _panels(g, fp.get("handle_holes") or HANDLES_ON.get(style, ["End", "Lid end"]))[:2]
            for x, y, w, h, _ in targets:
                if w < 110 or h < 70:
                    g.notes.append("Handle hole left out: the panel is under 110 × 70 mm")
                    continue
                g.hole(_stadium(x + w / 2, y + min(45, h * 0.25), 90, 28))
        elif f == "vents":
            targets = _panels(g, fp.get("vents") or {"End", "Side wall", "End wall", "Lid end", "Side"})[:2]
            for x, y, w, h, _ in targets:
                for fx in (0.3, 0.7):
                    cx, cy, r = x + w * fx, y + h * 0.5, 8
                    g.hole([(cx + r * math.cos(2 * math.pi * k / 10), cy + r * math.sin(2 * math.pi * k / 10))
                            for k in range(10)])
        elif f == "tear_strip":
            targets = (_panels(g, fp["tear_strip"]) if fp.get("tear_strip") else
                       [p for p in g.panels if p[4] in BODY] if style != "mailer" else _panels(g, ["Front"]))
            for x, y, w, h, _ in targets:
                for dy in (22, 30):
                    if h > 60:
                        g.line(x, y + dy, x + w, y + dy, "perf")
            if not targets:
                g.notes.append("Tear strip left out: no body panel on this style")


# Catalogue designs drawn exactly (FEFCO codes): code -> fn(L, W, H, t, form=None) -> (g, inner, outer, t).
# Filled by the modules in backend/dielines/ at import. A design without one falls back to its base style.
DESIGN_GENERATORS = {}


def register(code, base):
    """Decorator for a design generator fn(L, W, H, t, form=None) -> (g, inner, outer, t).
    `base` is the catalogue base style: it sets g.style (default joints, feature panels)."""
    def wrap(fn):
        def run(L, W, H, t, form=None):
            g, inner, outer, t2 = fn(L, W, H, t, form=form)
            g.style, g.design = base, code
            return g, inner, outer, t2
        run.__name__, run.base = fn.__name__, base
        DESIGN_GENERATORS[code] = run
        return fn
    return wrap


def generate(style, inner_mm, flute="E", caliper=None, features=(), form=None, design=None,
             allowance=None, glue_flap=None, carton_glue_flap=None, allowance_len=None, allowance_deckle=None):
    """allowance: mm added to both blank dimensions of a slotted box (None: 4 × board thickness, as drawn);
    allowance_len / allowance_deckle: the same for one direction only (C10: the factory's by-ply table);
    glue_flap: glue flap width in mm (None: 35). Other styles keep their drawn allowances.
    carton_glue_flap: glue flap on carton board (None: 15 mm)."""
    token = _OPTS.set({"allowance": allowance, "glue_flap": glue_flap, "carton_glue_flap": carton_glue_flap,
                       "allowance_len": allowance_len, "allowance_deckle": allowance_deckle})
    try:
        return _generate(style, inner_mm, flute, caliper, features, form, design)
    finally:
        _OPTS.reset(token)


def _generate(style, inner_mm, flute, caliper, features, form, design):
    if style not in GENERATORS:
        raise ValueError(f"unknown box style {style!r}")
    L, W, H = (float(v) for v in inner_mm)
    if min(L, W, H) <= 0:
        raise ValueError("dimensions must be positive")
    if W > L:                                    # keep L as the longer footprint side
        L, W = W, L
    t = caliper if caliper is not None else CALIPER.get(flute or "none", 1.5)
    if design in DESIGN_GENERATORS:
        g, inner, outer, t = DESIGN_GENERATORS[design](L, W, H, t, form=form)
    else:
        gen = telescope_trays if (style == "telescope" and form == "trays") else GENERATORS[style]
        g, inner, outer, t = gen(L, W, H, t)
    add_features(g, features)
    return g.finish(inner, outer, t)


# ---------------------------------------------------------------- Sheet layout

def layouts(blank_w, blank_h, max_w, max_h, min_w=0, min_h=0, gap=6.0, trim=8.0, gripper=0.0, max_ups=24, end_trim=None, rotations=(False, True)):
    """Candidate sheet layouts within a max sheet, both orientations: for each number of ups, the one
    using the least sheet. The sheet is cut to the layout but is at least the minimum size. `trim` is taken off each side of the
    width; `end_trim` (default: the same) off each end of the length, with the gripper added once to the length."""
    best = {}
    et = trim if end_trim is None else end_trim
    for bw, bh, rotated in ((blank_w, blank_h, False), (blank_h, blank_w, True)):
        if rotated not in rotations:                  # 22 Dec (AUDIT_MATHS D1): a slotted corrugated box lays one way only (flutes up the box)
            continue
        nx = int((max_w - 2 * trim + gap) // (bw + gap))
        ny = int((max_h - 2 * et - gripper + gap) // (bh + gap))
        for cx in range(1, max(0, nx) + 1):
            for cy in range(1, max(0, ny) + 1):
                ups = cx * cy
                if ups > max_ups:
                    continue
                sw = max(cx * bw + (cx - 1) * gap + 2 * trim, min_w)
                sh = max(cy * bh + (cy - 1) * gap + 2 * et + gripper, min_h)
                cand = {"ups": ups, "cols": cx, "rows": cy, "rotated": rotated,
                        "sheet_mm": [round(sw, 1), round(sh, 1)], "sheet_m2": round(sw * sh / 1e6, 4),
                        "m2_per_box": round(sw * sh / ups / 1e6, 5),
                        "utilisation": round(ups * blank_w * blank_h / (sw * sh), 3)}
                if ups not in best or cand["m2_per_box"] < best[ups]["m2_per_box"]:
                    best[ups] = cand
    return list(best.values())


def best_layout(blank_w, blank_h, max_w, max_h, min_w=0, min_h=0, gap=6.0, trim=8.0, gripper=0.0):
    """The layout using the least sheet per box, or None if one blank does not fit."""
    opts = layouts(blank_w, blank_h, max_w, max_h, min_w, min_h, gap, trim, gripper)
    return min(opts, key=lambda l: (round(l["m2_per_box"] * 100, 1), -l["ups"])) if opts else None


# ---------------------------------------------------------------- design generators (backend/dielines/*.py)

def _load_designs():
    import importlib
    import pkgutil
    try:
        import dielines
    except ImportError:
        return
    for m in pkgutil.iter_modules(dielines.__path__):
        importlib.import_module(f"dielines.{m.name}")


_load_designs()

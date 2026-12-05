"""Interior fitments drawn exactly (FEFCO 09xx constructions, drawings ours).

L × W × H is the inside of the box the fitment goes into; every fitment is sized to drop into it with a small
clearance (cl = max(2 mm, t)). Labels are free (no canonical box panels): Pad, Tray base, Long strip, Platform...

0901 layer pad, 0912 inner tray, 0930 cross divider, 0933 partition grid (form "cells:CxR"), 0942 end cushion,
0952 bridge holder, 0954 platform holder, 0955 riser.
"""
import math
import re

from dieline import Geometry, register

NO_FEATURES = {"window": ["-"], "handle_holes": ["-"], "vents": ["-"], "tear_strip": ["-"]}


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _cl(t):
    return max(2.0, t)


def _start(style):
    g = Geometry(style)
    g.joints = 0
    g.feature_panels = dict(NO_FEATURES)
    return g


def _cells(form):
    """'cells:3x2' → (3, 2): columns along L, rows along W. None when not given or malformed."""
    m = re.match(r"\s*cells\s*:\s*(\d+)\s*[x×*]\s*(\d+)\s*$", str(form or ""), re.I)
    if not m:
        return None
    c, r = int(m.group(1)), int(m.group(2))
    return (c, r) if c >= 1 and r >= 1 and c * r >= 2 else None


def _circle(cx, cy, r, n=24):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def _holes(g, x0, y0, w, h, form):
    """A grid of round holes in a platform w × h. form 'cells:CxR' sets the grid; else it follows the size."""
    cr = _cells(form)
    if cr:
        C, R = min(cr[0], max(1, int(w // 25))), min(cr[1], max(1, int(h // 25)))
    else:
        pitch = _clamp(min(w, h) / 2, 40.0, 100.0)
        C, R = max(1, round(w / pitch)), max(1, round(h / pitch))
    d = min(0.55 * min(w / C, h / R), 80.0)
    for i in range(C):
        for j in range(R):
            g.hole(_circle(x0 + (i + 0.5) * w / C, y0 + (j + 0.5) * h / R, d / 2))
    g.notes.append(f"{C * R} hole{'s' if C * R > 1 else ''} of {d:.0f} mm ({C} × {R})")
    return C, R, d


# ---------------------------------------------------------------- 0901 layer pad

@register("0901", "tray")
def d0901(L, W, H, t, form=None):
    g = _start("tray")
    cl = _cl(t)
    Lp, Wp = L - cl, W - cl
    g.rect(0, 0, Lp, Wp, "Pad", top="cut", right="cut", bottom="cut", left="cut")
    g.notes.append(f"Pad {Lp:.0f} × {Wp:.0f} mm, cut {cl:.0f} mm under the box inside")
    return g, [L, W, H], [round(Lp, 1), round(Wp, 1), round(t, 1)], t


# ---------------------------------------------------------------- 0912 inner tray

@register("0912", "tray")
def d0912(L, W, H, t, form=None):
    """Glueless tray: base, four walls, H × H corner flaps on the long walls that wrap inside the end walls."""
    g = _start("tray")
    cl = _cl(t)
    Lt, Wt = L - cl, W - cl                                      # tray outside drops into the box
    BL, BW = Lt - 2 * t, Wt - 2 * t
    Ht = min(H, max(25.0, 0.4 * H))
    s = t + 1.0                                                  # slit between corner flap and end wall
    x0, y0 = Ht, Ht
    g.rect(x0, y0, BL, BW, "Tray base")
    g.line(x0, y0, x0 + BL, y0, "crease")
    g.line(x0, y0 + BW, x0 + BL, y0 + BW, "crease")
    for x in (x0, x0 + BL):
        g.line(x, y0 + s / 2, x, y0 + BW - s / 2, "crease")
        g.line(x, y0 - s / 2, x, y0 + s / 2, "cut")              # slit ends
        g.line(x, y0 + BW - s / 2, x, y0 + BW + s / 2, "cut")
    g.rect(x0, 0, BL, Ht, "Tray side", top="cut")
    g.rect(x0, y0 + BW, BL, Ht, "Tray side", bottom="cut")
    g.rect(0, y0 + s / 2, Ht, BW - s, "Tray end", top="cut", left="cut", bottom="cut")
    g.rect(x0 + BL, y0 + s / 2, Ht, BW - s, "Tray end", top="cut", right="cut", bottom="cut")
    for cx, side in ((0, "l"), (x0 + BL, "r")):
        for cy in (0, y0 + BW + s / 2):
            g.rect(cx, cy, Ht, Ht - s / 2, "Corner flap", top="cut", bottom="cut",
                   left="cut" if side == "l" else "crease", right="crease" if side == "l" else "cut")
    g.notes.append(f"Tray {Lt:.0f} × {Wt:.0f} × {Ht:.0f} mm, no glue")
    return g, [L, W, H], [round(Lt, 1), round(Wt, 1), round(Ht, 1)], t


# ---------------------------------------------------------------- 0930 / 0933 slotted partitions

def _strip(g, x, y, length, height, slots, sw, from_top, label):
    """A partition strip with slots (half the height deep) at the given positions along it."""
    sd = height / 2 + 1.0
    if from_top:
        pts = [(x, y)]
        for p in sorted(slots):
            pts += [(x + p - sw / 2, y), (x + p - sw / 2, y + sd), (x + p + sw / 2, y + sd), (x + p + sw / 2, y)]
        pts += [(x + length, y), (x + length, y + height), (x, y + height), (x, y)]
    else:
        pts = [(x, y), (x + length, y), (x + length, y + height)]
        for p in sorted(slots, reverse=True):
            yb = y + height
            pts += [(x + p + sw / 2, yb), (x + p + sw / 2, yb - sd), (x + p - sw / 2, yb - sd), (x + p - sw / 2, yb)]
        pts += [(x, y + height), (x, y)]
    g.poly(pts, ["cut"] * (len(pts) - 1))
    g.panels.append([x, y, length, height, label])


def _partition(L, W, H, t, C, R):
    """C × R cells: R - 1 long strips (L) with C - 1 slots from the top, C - 1 short strips (W) with R - 1
    slots from the bottom. Pieces laid out in two columns with 20 mm gaps."""
    g = _start("sleeve")
    cl = _cl(t)
    ls, ws, hs = L - cl, W - cl, H - cl
    sw = max(2.0, t + 1.5)                                       # slot width: board plus clearance
    nl, nw = R - 1, C - 1
    for k in range(nl):
        _strip(g, 0, k * (hs + 20), ls, hs, [i * ls / C for i in range(1, C)], sw, True, "Long strip")
    xw = ls + 20 if nl else 0
    for k in range(nw):
        _strip(g, xw, k * (hs + 20), ws, hs, [j * ws / R for j in range(1, R)], sw, False, "Short strip")
    g.pieces = nl + nw
    g.form = f"cells:{C}x{R}"
    g.notes.append(f"{C} × {R} = {C * R} cells of about {ls / C:.0f} × {ws / R:.0f} mm: {nl} long strip"
                   f"{'s' if nl != 1 else ''} ({ls:.0f} × {hs:.0f}), {nw} short strip{'s' if nw != 1 else ''} "
                   f"({ws:.0f} × {hs:.0f}), slots {sw:.1f} mm wide")
    return g, [L, W, H], [round(ls, 1), round(ws, 1), round(hs, 1)], t


@register("0930", "sleeve")
def d0930(L, W, H, t, form=None):
    """Cross divider: one long and one short strip slotted half-depth, four cells."""
    return _partition(L, W, H, t, 2, 2)


def default_cells(L, W):
    """About a dozen roughly square cells, none under 25 mm."""
    p = _clamp(math.sqrt(L * W / 12), 50.0, 110.0)
    C = int(_clamp(round(L / p), 2, max(2, L // 25)))
    R = int(_clamp(round(W / p), 2, max(2, W // 25)))
    return C, R


@register("0933", "sleeve")
def d0933(L, W, H, t, form=None):
    cr = _cells(form)
    if cr:
        C = int(_clamp(cr[0], 1, max(1, (L - _cl(t)) // 20)))
        R = int(_clamp(cr[1], 1, max(1, (W - _cl(t)) // 20)))
        if C * R < 2:
            C, R = default_cells(L, W)
    else:
        C, R = default_cells(L, W)
    return _partition(L, W, H, t, C, R)


# ---------------------------------------------------------------- 0942 end cushion

@register("0942", "tray")
def d0942(L, W, H, t, form=None):
    """One creased sheet: a platform between two square tubes, each closed by a diagonal brace panel."""
    g = _start("tray")
    cl = _cl(t)
    Lc, Wc = L - cl, W - cl
    ht = round(min(_clamp(0.25 * H, 20.0, 60.0), Wc / 4), 1)     # tube size = platform height
    Wp = Wc - 2 * ht
    d = round(ht * math.sqrt(2), 1)                              # 0.1 mm steps keep the blank exact
    widths = [d, ht, ht, ht, ht, Wp, ht, ht, ht, ht, d]
    names = ["Brace", "Tube wall", "Tube wall", "Tube wall", "Tube wall", "Platform",
             "Tube wall", "Tube wall", "Tube wall", "Tube wall", "Brace"]
    x = 0.0
    for i, (w, n) in enumerate(zip(widths, names)):
        g.rect(x, 0, w, Lc, n, top="cut", bottom="cut", left="cut" if i == 0 else None,
               right="cut" if i == len(widths) - 1 else "crease")
        x += w
    g.joints = 2                                                 # each tube taped or stitched shut
    g.notes.append(f"Platform {Wp:.0f} mm wide on two {ht:.0f} mm tubes, {Lc:.0f} mm long; tubes taped or stitched")
    return g, [L, W, H], [round(Lc, 1), round(Wc, 1), round(ht, 1)], t


# ---------------------------------------------------------------- 0952 bridge holder

@register("0952", "tray")
def d0952(L, W, H, t, form=None):
    """Platform with holes and a leg folded down at each end (bridge), sitting at the box top."""
    g = _start("tray")
    cl = _cl(t)
    Hl = max(10.0, H - t)
    Lp, Wp = L - 2 * t - cl, W - cl
    X = 2 * Hl + Lp
    r = min(6.0, Wp / 6)
    pts = [(r, 0), (X - r, 0), (X, r), (X, Wp - r), (X - r, Wp), (r, Wp), (0, Wp - r), (0, r), (r, 0)]
    g.poly(pts, ["cut"] * 8)
    g.line(Hl, 0, Hl, Wp, "crease")
    g.line(Hl + Lp, 0, Hl + Lp, Wp, "crease")
    g.panels += [[0, 0, Hl, Wp, "Leg"], [Hl, 0, Lp, Wp, "Platform"], [Hl + Lp, 0, Hl, Wp, "Leg"]]
    _holes(g, Hl, 0, Lp, Wp, form)
    return g, [L, W, H], [round(Lp + 2 * t, 1), round(Wp, 1), round(Hl + t, 1)], t


# ---------------------------------------------------------------- 0954 platform holder

@register("0954", "tray")
def d0954(L, W, H, t, form=None):
    """Platform with holes: short skirts on the two long sides and one end (corner flaps on the end skirt),
    a full-height leg at the other end with its own side flaps."""
    g = _start("tray")
    cl = _cl(t)
    Hl = max(10.0, H - t)
    v = min(_clamp(0.2 * H, 15.0, 40.0), Hl)
    Lp, Wp = L - 2 * t - cl, W - 2 * t - cl
    i = 1.0
    x1, x2 = v, v + Lp                                           # platform x
    y1, y2 = v, v + Wp                                           # platform y
    Y = 2 * v + Wp
    g.rect(x1, y1, Lp, Wp, "Platform")
    g.line(x1, y1, x1, y2, "crease")
    g.line(x2, y1, x2, y2, "crease")
    for edge, far in ((y1, 0.0), (y2, Y)):                       # long-side skirts
        s = -1 if far < edge else 1
        g.poly([(x1 + i, edge), (x1 + i, far), (x2 - i, far), (x2 - i, edge)], ["cut"] * 3)
        g.line(x1 + i, edge, x2 - i, edge, "crease")
        g.line(x1, edge, x1 + i, edge, "cut")
        g.line(x2 - i, edge, x2, edge, "cut")
        g.line(x1 + 0.2 * v, edge + s * 0.2 * v, x1 + 0.9 * v, edge + s * 0.9 * v, "crease")
        g.line(x2 - 0.2 * v, edge + s * 0.2 * v, x2 - 0.9 * v, edge + s * 0.9 * v, "crease")
        g.panels.append([x1 + i, min(edge, far), Lp - 2 * i, v, "Skirt"])
    g.poly([(x1, y1), (0.9 * v, 0), (0, 0), (0, Y), (0.9 * v, Y), (x1, y2)], ["cut"] * 5)    # end skirt
    for y in (y1, y2):
        g.line(0, y, x1, y, "crease")
    g.panels.append([0, y1, v, Wp, "Skirt"])
    g.poly([(x2, y1), (x2 + 0.1 * v, 0), (x2 + Hl, 0), (x2 + Hl, Y), (x2 + 0.1 * v, Y), (x2, y2)], ["cut"] * 5)
    for y in (y1, y2):
        g.line(x2, y, x2 + Hl, y, "crease")
    g.panels.append([x2, y1, Hl, Wp, "Leg"])
    _holes(g, x1, y1, Lp, Wp, form)
    g.notes.append(f"Skirts {v:.0f} mm, leg {Hl:.0f} mm")
    return g, [L, W, H], [round(Lp + 2 * t, 1), round(Wp + 2 * t, 1), round(Hl + t, 1)], t


# ---------------------------------------------------------------- 0955 riser

@register("0955", "tray")
def d0955(L, W, H, t, form=None):
    """Inverted tray: platform with four splayed walls folding down, no corner flaps, no holes."""
    g = _start("tray")
    cl = _cl(t)
    Hr = max(10.0, min(_clamp(0.35 * H, 15.0, 80.0), H - 10))
    Lp, Wp = L - 2 * t - cl, W - 2 * t - cl
    tp = 0.18 * Hr
    x0, y0 = Hr, Hr
    pts = [(x0, y0), (x0 + tp, 0), (x0 + Lp - tp, 0), (x0 + Lp, y0), (x0 + Lp + Hr, y0 + tp),
           (x0 + Lp + Hr, y0 + Wp - tp), (x0 + Lp, y0 + Wp), (x0 + Lp - tp, y0 + Wp + Hr), (x0 + tp, y0 + Wp + Hr),
           (x0, y0 + Wp), (0, y0 + Wp - tp), (0, y0 + tp), (x0, y0)]
    g.poly(pts, ["cut"] * 12)
    g.rect(x0, y0, Lp, Wp, "Platform", top="crease", right="crease", bottom="crease", left="crease")
    g.area_mm2 -= Lp * Wp                                        # outline already counts the platform
    g.panels += [[x0, 0, Lp, Hr, "Riser wall"], [x0, y0 + Wp, Lp, Hr, "Riser wall"],
                 [0, y0, Hr, Wp, "Riser wall"], [x0 + Lp, y0, Hr, Wp, "Riser wall"]]
    g.notes.append(f"Lifts the product {Hr:.0f} mm")
    return g, [L, W, H], [round(Lp + 2 * t, 1), round(Wp + 2 * t, 1), round(Hr + t, 1)], t

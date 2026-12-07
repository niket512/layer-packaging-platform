"""Mono-carton-only designs drawn exactly (drawings ours): PILLOW pillow box, WINDOW window carton, SEAL seal-end
carton, CAKE cake box, MITHAI mithai box, MULTI multipack carton.

They are made on carton board only (designs.json `materials: {"card": {}}`), but each generator is drawn in the
thickness t it is given, like every other dieline. Conventions follow cartons.py: panels are inside + t, glue flap
on the left, x to the right, y down.
"""
import dieline
from dieline import Geometry, register, _outer
from dielines.cartons import _body, _carton_dust, _clamp, _plain, _tuck_lid, d_tuck


def _bulge(a, b, edge, sgn, depth, n=12):
    """Points of a parabola from (a, edge) to (b, edge) bulging `depth` away from the body (sgn -1 up, +1 down)."""
    pts = []
    for k in range(n + 1):
        u = k / n
        x = a + (b - a) * u
        pts.append((x, edge + sgn * depth * (1 - (2 * u - 1) ** 2)))
    return pts


# ---------------------------------------------------------------- PILLOW (pillow box)

@register("PILLOW", "sleeve")
def d_pillow(L, W, H, t, form=None):
    """Two faces (L long, H high) joined by a glue flap; curved ends fold in along curved scores. W is the bulge."""
    g = Geometry("sleeve")
    PL, PH = L + t, H + t
    gl = _clamp(0.12 * PH, 12.0, 20.0) if t <= 0.6 else 20.0 + t
    D = max(12.0, 0.9 * W + t)                     # end flap depth: the curve that closes the end
    xs = [gl, gl + PH, gl + 2 * PH]
    y0, y1 = D, D + PL
    g.poly([(gl, y0), (0, y0 + 6), (0, y1 - 6), (gl, y1)], ["cut"] * 3)
    g.line(gl, y0, gl, y1, "crease")
    g.panels.append([0, y0, gl, PL, "Glue flap"])
    for i, name in enumerate(("Front", "Back")):
        a, b = xs[i], xs[i + 1]
        g.rect(a, y0, b - a, PL, name)
        if i == 0:
            g.line(b, y0, b, y1, "crease")
        for edge, sgn in ((y0, -1), (y1, 1)):
            outer = _bulge(a, b, edge, sgn, D)
            g.poly(outer, ["cut"] * (len(outer) - 1), area=False)
            score = _bulge(a, b, edge, sgn, 0.35 * D)
            g.poly(score, ["crease"] * (len(score) - 1), area=False)
            g.area_mm2 += 2 / 3 * (b - a) * D
            g.panels.append([a, min(edge, edge + sgn * D), b - a, D, "Dust flap"])
    g.line(xs[-1], y0, xs[-1], y1, "cut")
    g.joints = 1
    g.feature_panels = {"window": ["Front"], "handle_holes": [], "vents": [], "tear_strip": ["Front"]}
    return g, [L, W, H], [round(L + 2 * t, 1), round(W + 2 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- WINDOW (tuck-end carton with a front window)

@register("WINDOW", "tuck_end")
def d_window(L, W, H, t, form=None):
    g, inner, outer, t = d_tuck(L, W, H, t)
    g.feature_panels = {"window": ["Front"], "handle_holes": ["End"], "vents": ["End"]}
    dieline.add_features(g, ["window"])
    g.feature_panels["window"] = ["Back"]          # a second window asked for goes on the back
    return g, inner, outer, t


# ---------------------------------------------------------------- SEAL (seal end, glued both ends)

@register("SEAL", "tuck_end")
def d_seal(L, W, H, t, form=None):
    """Four panels and a glue flap; each end closes with two full-width major flaps (on Back and Front, glued over
    each other) and two minor flaps (on the Ends) that meet in the middle."""
    g = Geometry("tuck_end")
    PW = W + t
    major, minor = 0.9 * PW, 0.48 * PW
    xs, yb = _body(g, L, W, H, t, major, ("Back", "End", "Front", "End"))
    yt = major
    for edge, sgn in ((yt, -1), (yb, 1)):
        for i in range(4):
            a, b = xs[i], xs[i + 1]
            dep = major if i in (0, 2) else minor
            g.line(a, edge, a + 1, edge, "cut")
            g.line(b - 1, edge, b, edge, "cut")
            g.line(a + 1, edge, b - 1, edge, "crease")
            tp = min(3.0, 0.1 * (b - a))
            g.poly([(a + 1, edge), (a + 1 + tp, edge + sgn * dep), (b - 1 - tp, edge + sgn * dep), (b - 1, edge)],
                   ["cut"] * 3)
            g.panels.append([a, min(edge, edge + sgn * dep), b - a, dep, "Dust flap" if i % 2 else "Seal flap"])
    g.joints = 1
    g.feature_panels = {"window": ["Front"], "handle_holes": ["End"], "vents": ["End"]}
    return g, [L, W, H], _outer(L, W, H, t), t


# ---------------------------------------------------------------- CAKE (lock-corner tray, hinged lid, window)

@register("CAKE", "mailer")
def d_cake(L, W, H, t, form=None):
    """Base with front, back and end walls; corner ears on the front and back walls lock inside the end walls.
    The lid hinges off the back wall, tucks into the front and has a window."""
    g = Geometry("mailer")
    BL, BW, Hw = L + 2 * t, W + 2 * t, H + t
    T = _clamp(0.3 * Hw, 12.0, 30.0) + t
    ear = 0.85 * Hw
    x0, x1 = Hw + 2, Hw + 2 + BL
    yT, yL, yB, yS, yF = 0.0, T, T + BW + t, T + BW + t + Hw, T + BW + t + Hw + BW
    yEnd = yF + Hw
    g.poly([(x0 + 3, yL), (x0 + 3 + 0.5 * T, yT), (x1 - 3 - 0.5 * T, yT), (x1 - 3, yL)], ["cut"] * 3)
    g.line(x0 + 3, yL, x1 - 3, yL, "crease")
    g.line(x0, yL, x0 + 3, yL, "cut"); g.line(x1 - 3, yL, x1, yL, "cut")
    g.area_mm2 += (BL - 6) * T * 0.8
    g.panels.append([x0, yT, BL, T, "Tuck"])
    g.rect(x0, yL, BL, BW + t, "Lid")
    g.rect(x0, yB, BL, Hw, "Back", top="crease")
    g.rect(x0, yS, BL, BW, "Base", top="crease", bottom="crease")
    g.rect(x0, yF, BL, Hw, "Front", bottom="cut")
    for side in (-1, 1):
        cx = x0 if side < 0 else x1

        def X(dx):
            return cx + side * dx
        d = max(8.0, 0.7 * Hw)                    # lid side flaps
        g.poly([(X(0), yL + 2), (X(d), yL + 6), (X(d), yB - 2), (X(0), yB)], ["cut"] * 3)
        g.line(X(0), yL + 2, X(0), yB, "crease")
        g.panels.append([min(X(0), X(d)), yL, d, BW + t, "Dust flap"])
        g.rect(min(X(0), X(Hw)), yS, Hw, BW, "End", left="cut" if side < 0 else "crease",
               right="crease" if side < 0 else "cut", top="cut", bottom="cut")
        for y0_, y1_ in ((yB, yS), (yF, yEnd)):     # corner ears off the back and front walls
            g.poly([(X(0), y0_ + 1), (X(ear), y0_ + 4), (X(ear), y1_ - 4), (X(0), y1_ - 1)], ["cut"] * 3)
            g.line(X(0), y0_ + 1, X(0), y1_ - 1, "crease")
            g.panels.append([min(X(0), X(ear)), y0_, ear, y1_ - y0_, "Glue flap"])
    lid = [p for p in g.panels if p[4] == "Lid"][0]
    x, y, w, h = lid[:4]
    ww, wh = 0.55 * w, 0.5 * h
    if ww >= 30 and wh >= 30:
        x1_, y1_ = x + (w - ww) / 2, y + (h - wh) / 2
        g.hole([(x1_, y1_), (x1_ + ww, y1_), (x1_ + ww, y1_ + wh), (x1_, y1_ + wh)])
        g.window_m2 += (ww + 20) * (wh + 20) / 1e6
    else:
        g.notes.append("Window left out: the lid is too small")
    g.joints = 0
    g.feature_panels = {"window": ["Base"], "handle_holes": ["End"], "vents": ["End"], "tear_strip": ["Front"]}
    return g, [L, W, H], [round(BL + 2 * t, 1), round(BW + 2 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- MITHAI (two shallow trays, full-depth lid)

@register("MITHAI", "mailer")
def d_mithai(L, W, H, t, form=None):
    base = dieline.tray(L, W, H, t)[0]
    Lo, Wo = L + 2 * t + 2, W + 2 * t + 2
    lid = dieline.tray(Lo, Wo, H, t)[0]
    lid.panels = [[*p[:4], "Lid " + p[4].lower()] for p in lid.panels]
    _, _, _, by = base.bounds()
    base.merge(lid, 0, by + 20)
    base.joints, base.pieces = 0, 2
    base.feature_panels = {"window": ["Lid base"], "handle_holes": [], "vents": ["Side wall"]}
    return base, [L, W, H], [round(Lo + 2 * t, 1), round(Wo + 2 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- MULTI (straight tuck, tear-open front)

@register("MULTI", "tuck_end")
def d_multi(L, W, H, t, form=None):
    """Straight tuck end: both lids hinge off the Back; the Front has a perforated tear-open window for dispensing."""
    g = Geometry("tuck_end")
    PL, PW, BH = L + t, W + t, H + t
    corr = t > 0.6
    T = min(_clamp(0.3 * PW, 12.0, 25.0) + t, 0.6 * BH)
    D = min(0.6 * PW, 0.45 * PL)
    yt = PW + T
    xs, yb = _body(g, L, W, H, t, yt, ("Front", "End", "Back", "End"))
    for edge, sgn in ((yt, -1), (yb, 1)):
        _tuck_lid(g, xs[2], xs[3], edge, sgn, PW, T, rounded=corr)
        for i in (1, 3):
            _carton_dust(g, xs[i], xs[i + 1], edge, sgn, D)
        _plain(g, xs[0], xs[1], edge)
    a, b = xs[0], xs[1]                            # tear-open front: a U of perforation from the top edge
    m = 0.2 * (b - a)
    depth = 0.45 * BH
    if b - a - 2 * m >= 20 and depth >= 20:
        g.line(a + m, yt, a + m, yt + depth, "perf")
        g.line(a + m, yt + depth, b - m, yt + depth, "perf")
        g.line(b - m, yt + depth, b - m, yt, "perf")
    g.joints = 1
    g.feature_panels = {"window": ["Back"], "handle_holes": ["End"], "vents": ["End"], "tear_strip": ["End"]}
    return g, [L, W, H], _outer(L, W, H, t), t

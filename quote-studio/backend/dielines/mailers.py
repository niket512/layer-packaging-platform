"""Die-cut mailers and folders drawn exactly (FEFCO 0401 0404 0418 0421 0426 0427 0427.1 0429 0462 0471 0476,
0747, 0885) and the crash-lock hinged-lid box 0720. Drawings are ours; construction follows the FEFCO code.

Layout (as dieline.mailer): x runs along L, y down the blank: tuck, lid, back wall, base, front wall, with the end
walls (W x H) left and right of the base. Allowances: base L + 2t by W + 2t, walls H + t, rolled walls H + t
outside / H - t inside with a 2t double crease, lock tabs t + 1 deep into slots t + 1 deep cut on the fold.
Shared edges between neighbouring parts are drawn once; small reliefs (2 mm) keep flaps from sharing a knife.
"""
import math

import dieline
from dieline import Geometry, _shoelace, register

GAP = 20.0                       # gap between the pieces of a multi-piece design
S2 = math.sqrt(2.0)
FEAT = {"window": ["Lid"], "tear_strip": ["Front"], "handle_holes": ["End"], "vents": ["End"]}


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _split(a, b, gaps):
    """Interval a..b minus the gap intervals (sorted, inside a..b)."""
    out, cur = [], a
    for g0, g1 in sorted(gaps):
        if g0 > cur:
            out.append((cur, g0))
        cur = max(cur, g1)
    if cur < b:
        out.append((cur, b))
    return out


def _rounded(pts, r, at=None, n=5):
    """Round the inner vertices of an open polyline (all, or those in `at`) with radius r."""
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        rr = r if (at is None or i in at) else 0.0
        (ax, ay), (px, py), (cx, cy) = pts[i - 1], pts[i], pts[i + 1]
        la, lc = math.hypot(ax - px, ay - py), math.hypot(cx - px, cy - py)
        rr = min(rr, 0.5 * la, 0.5 * lc)
        if rr < 0.5:
            out.append(pts[i])
            continue
        p1 = (px + (ax - px) * rr / la, py + (ay - py) * rr / la)
        p2 = (px + (cx - px) * rr / lc, py + (cy - py) * rr / lc)
        for k in range(n + 1):
            s = k / n
            out.append(((1 - s) ** 2 * p1[0] + 2 * (1 - s) * s * px + s * s * p2[0],
                        (1 - s) ** 2 * p1[1] + 2 * (1 - s) * s * py + s * s * p2[1]))
    out.append(pts[-1])
    return out


def _flap(g, pts, r=0.0, at=None, kind="cut"):
    """A flap's free outline, from one end of its attach edge round to the other (cut). The attach edge (the
    closing side pts[-1] -> pts[0]) is drawn by the caller; the closed area counts once."""
    p = _rounded(pts, r, at)
    g.poly(p, [kind] * (len(p) - 1), area=True)


def _hole_rect(g, xa, ya, xb, yb):
    xa, xb = sorted((xa, xb))
    ya, yb = sorted((ya, yb))
    g.hole([(xa, ya), (xb, ya), (xb, yb), (xa, yb)], slot=True)      # every hole on a mailer is a tab-lock slot


def _sides(x0, x1):
    """(edge x, outward sign, X(d) = edge + sign * d) for the left and right ends."""
    return [(cx, o, (lambda d, cx=cx, o=o: cx + o * d)) for cx, o in ((x0, -1), (x1, 1))]


def _tabs(n, length):
    return [length * f for f in ((0.5,) if n == 1 else (0.25, 0.75) if n == 2 else (0.2, 0.5, 0.8))]


def _new(style="mailer"):
    g = Geometry(style)
    g.joints = 0
    g.feature_panels = {k: list(v) for k, v in FEAT.items()}
    return g


# ---------------------------------------------------------------- shared parts

def _double_ends(g, x0, x1, yS, yF, H, t):
    """Rolled double end walls on both ends of the base: outer wall H + t, 2t double crease, inner wall H - t inset
    t at each side with lock tabs on its edge, locking into slots cut in the base on the end crease.
    The end walls' top and bottom edges on yS / yF are left to the caller (shared with the ears). Returns E1, the
    width of outer wall + double crease."""
    BW = yF - yS
    Ho, Hi = H + t, max(5.0, H - t)
    E1, E2 = Ho + 2 * t, Ho + 2 * t + Hi
    tl = _clamp(0.2 * BW, 10.0, 40.0)
    tb = sd = t + 1
    cs = [yS + c for c in _tabs(2 if BW >= 4 * tl + 10 else 1, BW)]
    for cx, o, X in _sides(x0, x1):
        for c in cs:
            _hole_rect(g, X(0), c - tl / 2 - 1, X(-sd), c + tl / 2 + 1)
        for a, b in _split(yS, yF, [(c - tl / 2 - 1, c + tl / 2 + 1) for c in cs]):
            g.line(X(0), a, X(0), b, "crease")
        g.line(X(Ho), yS, X(Ho), yF, "crease")
        g.line(X(E1), yS + t, X(E1), yF - t, "crease")
        pts = [(X(E1), yS), (X(E1), yS + t), (X(E2), yS + t)]
        for c in cs:
            pts += [(X(E2), c - tl / 2), (X(E2 + tb), c - tl / 2 + 1), (X(E2 + tb), c + tl / 2 - 1), (X(E2), c + tl / 2)]
        pts += [(X(E2), yF - t), (X(E1), yF - t), (X(E1), yF)]
        g.poly(pts, ["cut"] * (len(pts) - 1), area=False)
        g.area_mm2 += E1 * BW + Hi * (BW - 2 * t) + len(cs) * (tl - 1) * tb
        g.panels.append([min(X(0), X(Ho)), yS, Ho, BW, "End"])
        g.panels.append([min(X(E1), X(E2)), yS + t, Hi, BW - 2 * t, "Inner end"])
    return E1


def _ear(g, X, y_base, y_free, e, n):
    """Corner ear on a wall end: crease along X(0) from the base side y_base to the wall's free edge y_free, a
    notch n at its tip on the base side. Its base-side edge (on y_base) is drawn by the caller."""
    s = 1 if y_free > y_base else -1
    pts = [(X(e - n), y_base), (X(e), y_base + s * n), (X(e), y_free), (X(0), y_free)]
    g.poly(pts, ["cut"] * 3, area=False)
    g.area_mm2 += abs(_shoelace([(X(0), y_base)] + pts + [(X(0), y_base)]))
    g.line(X(0), y_base, X(0), y_free, "crease")
    g.panels.append([min(X(0), X(e)), min(y_base, y_free), e, abs(y_free - y_base), "Ear"])


def _dust_flaps(g, xl, xr, yL, yB, d):
    """Tapered, round-cornered dust flaps on both lid ends (crease along the lid end)."""
    LID = yB - yL
    tp = min(0.2 * d + 3, 0.25 * LID)
    for cx, o, X in _sides(xl, xr):
        g.line(X(0), yL, X(0), yB, "crease")
        _flap(g, [(X(0), yB), (X(d), yB - tp), (X(d), yL + tp), (X(0), yL)], min(0.3 * d, 15.0), at={1, 2})
        g.panels.append([min(X(0), X(d)), yL, d, LID, "Dust flap"])


def _tuck(g, xl, xr, yL, kind, T, te=0.0, rr=None):
    """Tuck on the lid front edge yL (crease xl..xr). kind: plain | ears (rounded ears beyond the lid ends that
    fold into the end walls)."""
    g.line(xl, yL, xr, yL, "crease")
    if kind == "ears" and te > 3:
        r = rr if rr is not None else 0.9 * min(te, T)
        _flap(g, [(xl, yL), (xl - te, yL), (xl - te, yL - T), (xr + te, yL - T), (xr + te, yL), (xr, yL)], r, at={2, 3})
        g.line(xl, yL, xl, yL - T, "crease")
        g.line(xr, yL, xr, yL - T, "crease")
    else:
        r = rr if rr is not None else 0.3 * T
        _flap(g, [(xl, yL), (xl, yL - T), (xr, yL - T), (xr, yL)], r, at={1, 2})
    g.panels.append([xl, yL - T, xr - xl, T, "Tuck"])


def _lip_lid(g, xl, xr, yB, LID, v, d, t, ntabs=3, hinge=None):
    """Lid with a rolled front lip: lid, lip v (2t double crease), inner lip folding back inside the lip with lock
    tabs into slots on the lid/lip crease, and side flaps with a rounded hinge corner that run on past the lip.
    Hinge crease xl..xr on yB. Returns the top y."""
    yL = yB - LID
    LL = xr - xl
    g.rect(xl, yL, LL, LID, "Lid")
    ha, hb = hinge or (xl, xr)
    g.line(ha, yB, hb, yB, "crease")
    tl = _clamp(0.12 * LL, 10.0, 35.0)
    tb = sd = t + 1
    cs = [xl + c for c in _tabs(ntabs if LL > 4 * tl else 1, LL)]
    for c in cs:
        _hole_rect(g, c - tl / 2 - 1, yL, c + tl / 2 + 1, yL + sd)
    for a, b in _split(xl, xr, [(c - tl / 2 - 1, c + tl / 2 + 1) for c in cs]):
        g.line(a, yL, b, yL, "crease")
    yV = yL - v
    yD = yV - 2 * t
    vi = max(5.0, v - 2 * t)
    yI = yD - vi
    g.rect(xl, yV, LL, v, "Lid lip", left="cut", right="cut", top="crease")
    g.rect(xl, yD, LL, 2 * t, None, left="cut", right="cut")
    g.line(xl + t, yD, xr - t, yD, "crease")
    g.line(xl, yD, xl + t, yD, "cut")
    g.line(xr - t, yD, xr, yD, "cut")
    pts = [(xl + t, yD), (xl + t, yI + 2), (xl + t + 2, yI)]
    for c in cs:
        pts += [(c - tl / 2, yI), (c - tl / 2 + 1, yI - tb), (c + tl / 2 - 1, yI - tb), (c + tl / 2, yI)]
    pts += [(xr - t - 2, yI), (xr - t, yI + 2), (xr - t, yD)]
    _flap(g, pts)
    g.panels.append([xl + t, yI, LL - 2 * t, vi, "Inner lip"])
    gap = 2.0
    for cx, o, X in _sides(xl, xr):
        g.line(X(0), yL, X(0), yB - gap, "crease")
        g.line(X(0), yB - gap, X(0), yB, "cut")
        g.line(X(0), yL, X(d), yL, "crease")
        _flap(g, [(X(0), yB - gap), (X(d), yB - gap), (X(d), yI), (X(0.2 * d), yI), (X(min(2.0, 0.05 * d)), yV),
                  (X(0), yV)], min(0.85 * d, 0.9 * (LID - gap)), at={1})
        g.panels.append([min(X(0), X(d)), yL, d, LID - gap, "Dust flap"])
    return yI - tb


# ---------------------------------------------------------------- the 0427 family (roll-end tuck-front mailers)

def _roll_end(L, W, H, t, *, lid="dust", tuck="ears", lid_piece=False):
    """Base with rolled double end walls (lock tabs into base slots), front and back walls with corner ears that
    tuck between the end-wall layers, and a lid hinged on the back wall. lid: dust | none | lip.
    tuck: ears | plain | short | seal | lip. lid_piece: the lid (with its own back panel) is a second blank."""
    g = _new()
    BL, BW = L + 2 * t, W + 2 * t
    Hb = Hf = H + t
    x0, x1, yS, yF = 0.0, BL, 0.0, BW
    yB, yEnd = -Hb, BW + Hf
    e = 0.46 * BW                                     # ears from front and back meet inside the end wall
    n = min(2 * t + 3, e / 3)
    g.rect(x0, yS, BL, BW, "Base", top="crease", bottom="crease")
    E1 = _double_ends(g, x0, x1, yS, yF, H, t)
    reach = max(E1, e - n)
    for cx, o, X in _sides(x0, x1):
        g.line(X(0), yS, X(reach), yS, "cut")
        g.line(X(0), yF, X(reach), yF, "cut")
        _ear(g, X, yF, yEnd, e, n)
        _ear(g, X, yS, yB, e, n)
    g.rect(x0, yF, BL, Hf, "Front", bottom="cut")
    g.rect(x0, yB, BL, Hb, "Back")
    d = max(10.0, H - 2 * t)                           # lid dust flaps fit inside the inner end walls
    if lid_piece:                                      # 0427.1: separate lid blank with its own back panel
        g.line(x0, yB, x1, yB, "cut")
        lp = _new()
        LID = BW + 2 * t
        lp.rect(x0, 0, BL, Hb, "Lid back", bottom="cut")
        e2 = min(0.25 * BW, H)
        n2 = min(2 * t + 3, e2 / 3)
        for cx, o, X in _sides(x0, x1):
            lp.line(X(0), Hb, X(e2 - n2), Hb, "cut")
            _ear(lp, X, Hb, 0.0, e2, n2)
        _lid_part(lp, x0 + t, x1 - t, 0.0, LID, H, t, d, lid, tuck)
        lp.line(x0, 0, x0 + t, 0, "cut")
        lp.line(x1 - t, 0, x1, 0, "cut")
        gx0, _, gx1, _ = g.bounds()
        lx0, ly0, _, _ = lp.bounds()
        g.merge(lp, gx1 + GAP - lx0, 0)
        g.pieces = 2
        g.notes.append("Two blanks: the lid piece's back panel sits against the base's back wall")
    else:
        li = 0.0 if tuck == "lip" else t              # lid a touch shorter: its dust flaps go inside the end walls
        if li:
            g.line(x0, yB, x0 + li, yB, "cut")
            g.line(x1 - li, yB, x1, yB, "cut")
        LID = BW + t
        _lid_part(g, x0 + li, x1 - li, yB, LID, H, t, d, lid, tuck)
    return g


def _lid_part(g, xl, xr, yB, LID, H, t, d, lid, tuck):
    yL = yB - LID
    if tuck == "lip":
        _lip_lid(g, xl, xr, yB, LID, H + t, max(10.0, H - 2 * t), t)
        return
    g.rect(xl, yL, xr - xl, LID, "Lid", bottom="crease")
    if lid == "dust":
        _dust_flaps(g, xl, xr, yL, yB, d)
    else:
        g.line(xl, yL, xl, yB, "cut")
        g.line(xr, yL, xr, yB, "cut")
    Tmax = max(12.0, H - t)                            # the tuck goes down inside the front wall
    T = _clamp(min(H - t, max(25.0, 0.6 * LID)), 12.0, Tmax)
    if T < H - t:
        g.notes.append("Tuck depth limited by the lid depth")
    if tuck == "ears":
        _tuck(g, xl, xr, yL, "ears", T, 0.85 * min(T, d) if lid == "dust" else 0.75 * T)
    elif tuck == "plain":
        _tuck(g, xl, xr, yL, "plain", T)
    elif tuck == "short":
        _tuck(g, xl, xr, yL, "plain", _clamp(0.45 * H, 12.0, min(40.0, Tmax)), rr=None)
    elif tuck == "seal":                               # 0885: self-seal flap split by a tear-strip zip
        F = min(_clamp(0.9 * H, 20.0, 80.0), max(15.0, H))
        g.line(xl, yL, xr, yL, "crease")
        _flap(g, [(xl, yL), (xl, yL - F), (xr, yL - F), (xr, yL)], 4.0, at={1, 2})
        for dy in (-3.0, 3.0):
            g.line(xl, yL - F / 2 + dy, xr, yL - F / 2 + dy, "perf")
        g.panels.append([xl, yL - F, xr - xl, F, "Seal flap"])
        g.notes.append("Seal flap: two adhesive strips applied at the factory (seal, then reseal after the "
                       "tear strip is pulled)")


@register("0427", "mailer")
def d0427(L, W, H, t, form=None):
    """Roll-end tuck-front mailer: double end walls with lock tabs, ears on front and back walls, dust flaps on
    the lid, tuck with rounded ears."""
    g = _roll_end(L, W, H, t, lid="dust", tuck="ears")
    return g, [L, W, H], [round(L + 4 * t, 1), round(W + 2 * t, 1), round(H + 2 * t, 1)], t


@register("0427.1", "mailer")
def d0427_1(L, W, H, t, form=None):
    """0427 in two blanks: base tray (both walls with ears) and a lid piece with its own back panel."""
    g = _roll_end(L, W, H, t, lid="dust", tuck="ears", lid_piece=True)
    return g, [L, W, H], [round(L + 4 * t, 1), round(W + 3 * t, 1), round(H + 2 * t, 1)], t


@register("0429", "mailer")
def d0429(L, W, H, t, form=None):
    """0427 body; dust flaps on the lid, plain round-cornered tuck (no tuck ears)."""
    g = _roll_end(L, W, H, t, lid="dust", tuck="plain")
    return g, [L, W, H], [round(L + 4 * t, 1), round(W + 2 * t, 1), round(H + 2 * t, 1)], t


@register("0421", "mailer")
def d0421(L, W, H, t, form=None):
    """0427 body with a plain lid: no dust flaps, short tuck."""
    g = _roll_end(L, W, H, t, lid="none", tuck="short")
    return g, [L, W, H], [round(L + 4 * t, 1), round(W + 2 * t, 1), round(H + 2 * t, 1)], t


@register("0885", "mailer")
def d0885(L, W, H, t, form=None):
    """0427 body, lid with dust flaps and a peel-and-seal front flap with a tear-strip zip."""
    g = _roll_end(L, W, H, t, lid="dust", tuck="seal")
    return g, [L, W, H], [round(L + 4 * t, 1), round(W + 3 * t, 1), round(H + 2 * t, 1)], t


@register("0418", "mailer")
def d0418(L, W, H, t, form=None):
    """0427 body; lid with a rolled front lip locked by tabs, side flaps with rounded hinge corners."""
    g = _roll_end(L, W, H, t, tuck="lip")
    return g, [L, W, H], [round(L + 4 * t, 1), round(W + 4 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- 0426 double-front mailer

@register("0426", "mailer")
def d0426(L, W, H, t, form=None):
    """Front wall rolled double with lock tabs into the base; single end walls whose corner ears go inside the
    front roll and against the back wall; lid with large dust flaps and a plain tuck."""
    g = _new()
    BL, BW = L + 2 * t, W + 2 * t
    He = Hb = Hf = H + t
    Hif = max(5.0, H - t)
    x0, x1, yS, yF = 0.0, BL, 0.0, BW
    yB = -Hb
    y2 = yF + Hf + 2 * t                               # inner front starts
    yI = y2 + Hif
    tl = _clamp(0.12 * BL, 10.0, 35.0)
    tb = sd = t + 1
    cs = [x0 + c for c in _tabs(3 if BL > 4 * tl else 1, BL)]
    g.rect(x0, yS, BL, BW, "Base", top="crease")
    for c in cs:
        _hole_rect(g, c - tl / 2 - 1, yF, c + tl / 2 + 1, yF - sd)
    for a, b in _split(x0, x1, [(c - tl / 2 - 1, c + tl / 2 + 1) for c in cs]):
        g.line(a, yF, b, yF, "crease")
    g.rect(x0, yF, BL, Hf, "Front", left="cut", right="cut", bottom="crease")
    g.rect(x0, yF + Hf, BL, 2 * t, None, left="cut", right="cut")
    g.line(x0 + t, y2, x1 - t, y2, "crease")
    g.line(x0, y2, x0 + t, y2, "cut")
    g.line(x1 - t, y2, x1, y2, "cut")
    pts = [(x0 + t, y2), (x0 + t, yI)]
    for c in cs:
        pts += [(c - tl / 2, yI), (c - tl / 2 + 1, yI + tb), (c + tl / 2 - 1, yI + tb), (c + tl / 2, yI)]
    pts += [(x1 - t, yI), (x1 - t, y2)]
    _flap(g, pts)
    g.panels.append([x0 + t, y2, BL - 2 * t, Hif, "Inner front"])
    ef = min(1.5 * H, 0.45 * BL, Hf + 2 * t + Hif)     # end-wall ears: front ones go inside the front roll
    eb = min(Hb - 2, 0.45 * BL)
    n = min(2 * t + 3, He / 3)
    for cx, o, X in _sides(x0, x1):
        g.line(X(0), yS, X(0), yF, "crease")
        g.rect(min(X(0), X(He)), yS, He, BW, "End")
        g.line(X(He), yS, X(He), yF, "cut")
        for y0, s, ln in ((yF, 1, ef), (yS, -1, eb)):
            g.line(X(0), y0, X(2), y0, "cut")
            g.line(X(2), y0, X(He), y0, "crease")
            _flap(g, [(X(2), y0), (X(2), y0 + s * ln), (X(He - n), y0 + s * ln), (X(He), y0 + s * (ln - n)),
                      (X(He), y0)])
            g.panels.append([min(X(2), X(He)), min(y0, y0 + s * ln), He - 2, ln, "Ear"])
    g.rect(x0, yB, BL, Hb, "Back", left="cut", right="cut")
    LID = BW + 2 * t
    yL = yB - LID
    g.line(x0, yB, x0 + t, yB, "cut")
    g.line(x1 - t, yB, x1, yB, "cut")
    _lid_part(g, x0 + t, x1 - t, yB, LID, H, t, max(10.0, H - t), "dust", "plain")
    return g, [L, W, H], [round(L + 2 * t, 1), round(W + 3 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- 0471 cube mailer

@register("0471", "mailer")
def d0471(L, W, H, t, form=None):
    """End walls hinged on the back wall's ends, rolled double with a lock tab into a slot in a base flap; front
    wall with full-width ears; plain lid with a tuck carrying large rounded ears."""
    g = _new()
    BL, BW = L + 2 * t, W + 2 * t
    Hb = Hf = H + t
    Hi = max(5.0, H - t)
    x0, x1, yS, yF = 0.0, BL, 0.0, BW
    yB, yEnd = -Hb, BW + Hf
    LID = BW + t
    yL = yB - LID
    tl = _clamp(0.25 * BW, 10.0, 40.0)
    tb = sd = t + 1
    Hfl = max(10.0, min(H - t, BW - 4, 0.45 * BL))    # base flap lies on the base inside
    e = BW - 2 * t                                     # front ears line the end walls
    yI = yB - 2 * t - Hi                               # inner end free edge
    g.rect(x0, yS, BL, BW, "Base", top="crease", left="cut", right="cut")
    g.rect(x0 + t, yF, BL - 2 * t, Hf, "Front", top="crease", bottom="cut")
    g.line(x0, yF, x0 + t, yF, "cut")
    g.line(x1 - t, yF, x1, yF, "cut")
    g.rect(x0, yB, BL, Hb, "Back", top="crease")
    for cx, o, X in _sides(x0, x1):
        Xf = (lambda dd, X=X: X(dd - t))               # front ears hinge t inside the base end
        g.line(Xf(0), yF + 2, Xf(0), yEnd, "crease")
        g.line(Xf(0), yF, Xf(0), yF + 2, "cut")
        _flap(g, [(Xf(0), yF + 2), (Xf(e), yF + 2), (Xf(e), yEnd), (Xf(0), yEnd)])
        g.panels.append([min(Xf(0), Xf(e)), yF + 2, e, Hf - 2, "Ear"])
        # end wall on the back wall's end
        g.line(X(0), yB, X(0), yS, "crease")
        g.rect(min(X(0), X(BW)), yB, BW, Hb, "End")
        g.line(X(BW), yB, X(BW), yS, "cut")
        # base flap below the end wall, slot on its fold
        c = BW / 2
        _hole_rect(g, X(c - tl / 2 - 1), yS, X(c + tl / 2 + 1), yS + sd)
        for a, b in _split(0, BW, [(c - tl / 2 - 1, c + tl / 2 + 1)]):
            g.line(X(a), yS, X(b), yS, "crease")
        g.poly([(X(BW), yS), (X(BW), yS + Hfl - 3), (X(BW - 3), yS + Hfl), (X(0), yS + Hfl)], ["cut"] * 3,
               area=False)
        g.area_mm2 += BW * Hfl
        g.panels.append([min(X(0), X(BW)), yS, BW, Hfl, "Base flap"])
        # inner end rolled over the top edge, inset 2 mm from the lid side, tab at its centre
        g.line(X(0), yB, X(2), yB, "cut")
        g.line(X(2), yB, X(BW), yB, "crease")
        g.line(X(2), yB - 2 * t, X(BW - t), yB - 2 * t, "crease")
        pts = [(X(2), yB), (X(2), yI), (X(c - tl / 2), yI), (X(c - tl / 2 + 1), yI - tb), (X(c + tl / 2 - 1), yI - tb),
               (X(c + tl / 2), yI), (X(BW - t), yI), (X(BW - t), yB - 2 * t), (X(BW), yB - 2 * t), (X(BW), yB)]
        _flap(g, pts)
        g.panels.append([min(X(2), X(BW - t)), yI, BW - t - 2, Hi, "Inner end"])
    g.rect(x0, yL, BL, LID, "Lid", left="cut", right="cut")
    T = _clamp(min(H - t, max(25.0, 0.9 * LID)), 12.0, max(12.0, H - t))
    te = 0.75 * T
    if yI - tb < yL:                                   # inner end reaches the tuck row: no room for tuck ears
        te = 0.0
        g.notes.append("Tuck ears left out: the end walls are taller than the lid is deep")
    _tuck(g, x0, x1, yL, "ears" if te else "plain", T, te, rr=0.95 * min(te, T) if te else None)
    return g, [L, W, H], [round(L + 6 * t, 1), round(W + 2 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- 0747 pre-glued tray with hinged lid

@register("0747", "mailer")
def d0747(L, W, H, t, form=None):
    """Single walls; front corners: flaps on the end walls glued to the front wall; back corners: ears on the back
    wall glued to the end walls; diagonal creases let the glued tray fold flat. Rim strip on the end walls, plain
    lid with a short tuck."""
    g = _new()
    BL, BW = L + 2 * t, W + 2 * t
    He = Hb = Hf = H + t
    R = _clamp(0.35 * H, 8.0, 30.0)                    # rim strip folded in on the end walls
    x0, x1, yS, yF = 0.0, BL, 0.0, BW
    yB, yEnd = -Hb, BW + Hf
    gp = 2.0
    g.rect(x0, yS, BL, BW, "Base", top="crease", bottom="crease")
    g.rect(x0, yF, BL, Hf, "Front", left="cut", right="cut", bottom="cut")
    g.rect(x0, yB, BL, Hb, "Back")
    dg = min(Hf, 0.45 * BL)
    for cx, o, X in _sides(x0, x1):
        g.line(X(0), yS, X(0), yF, "crease")
        g.rect(min(X(0), X(He)), yS, He, BW, "End")
        g.line(X(He), yS, X(He), yF, "crease")
        tp = min(0.8 * R, 10.0)
        g.poly([(X(He), yS), (X(He + R), yS), (X(He + R), yF - tp), (X(He), yF)], ["cut"] * 3, area=True)
        g.panels.append([min(X(He), X(He + R)), yS, R, BW, "Rim"])
        # front glue flap on the end wall's front edge
        g.line(X(0), yF, X(gp), yF, "cut")
        g.line(X(gp), yF, X(He), yF, "crease")
        Hg = min(He, 0.45 * BL)
        _flap(g, [(X(gp), yF), (X(gp), yF + Hg - 3), (X(gp + 3), yF + Hg), (X(He), yF + Hg), (X(He), yF)])
        g.panels.append([min(X(gp), X(He)), yF, He - gp, Hg, "Glue flap"])
        # back ear on the back wall, glued to the end wall
        g.line(X(0), yB + gp, X(0), yS - gp, "crease")
        g.line(X(0), yB, X(0), yB + gp, "cut")
        g.line(X(0), yS - gp, X(0), yS, "cut")
        g.line(X(0), yS, X(He), yS, "cut")
        eb = He + R
        _flap(g, [(X(0), yB + gp), (X(eb), yB + gp), (X(eb), yS - gp), (X(0), yS - gp)])
        g.panels.append([min(X(0), X(eb)), yB + gp, eb, Hb - 2 * gp, "Glue flap"])
        # fold-flat diagonals: front wall from the base front corner, end wall from the base back corner
        g.line(X(0), yF, X(-dg), yF + dg, "crease")
        k = He + R if He + R <= BW - tp else min(He, BW)   # ends on the rim edge, else on the end-wall crease
        g.line(X(0), yS, X(k), yS + k, "crease")
    LID = BW + t
    yL = yB - LID
    g.rect(x0, yL, BL, LID, "Lid", left="cut", right="cut", bottom="crease")
    _tuck(g, x0, x1, yL, "plain", _clamp(0.3 * H, 12.0, 30.0), rr=4.0)
    g.joints = 4
    g.notes.append("Ready-glued: the four corner flaps are glued at the factory; the tray folds flat")
    return g, [L, W, H], [round(L + 2 * t, 1), round(W + 2 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- chamfered-corner trays (0462 pizza, 0476 octagon)

def _corner_wall(g, A, B, n_out, Hc, t):
    """Double corner wall on the 45-degree chamfer A->B: outer layer Hc, 2t double crease, inner layer inset t with a
    lock tab into a slot cut on the chamfer crease."""
    w = math.hypot(B[0] - A[0], B[1] - A[1])
    ux, uy = (B[0] - A[0]) / w, (B[1] - A[1]) / w
    nx, ny = n_out

    def P(u, v):
        return (A[0] + ux * u + nx * v, A[1] + uy * u + ny * v)
    Hi = max(5.0, Hc - 2 * t)
    tb = sd = t + 1
    tl = min(0.4 * w, 30.0)
    c = w / 2
    lock = w - 2 * t >= tl + 6 and tl >= 6
    if lock:
        g.line(*P(0, 0), *P(c - tl / 2 - 1, 0), "crease")
        g.line(*P(c + tl / 2 + 1, 0), *P(w, 0), "crease")
        g.hole([P(c - tl / 2 - 1, 0), P(c + tl / 2 + 1, 0), P(c + tl / 2 + 1, -sd), P(c - tl / 2 - 1, -sd)], slot=True)
    else:
        g.line(*P(0, 0), *P(w, 0), "crease")
    v2 = Hc + 2 * t
    v3 = v2 + Hi
    g.line(*P(0, Hc), *P(w, Hc), "crease")
    g.line(*P(t, v2), *P(w - t, v2), "crease")
    pts = [P(0, 0), P(0, v2), P(t, v2), P(t, v3)]
    if lock:
        pts += [P(c - tl / 2, v3), P(c - tl / 2 + 1, v3 + tb), P(c + tl / 2 - 1, v3 + tb), P(c + tl / 2, v3)]
    pts += [P(w - t, v3), P(w - t, v2), P(w, v2), P(w, 0)]
    g.poly(pts, ["cut"] * (len(pts) - 1), area=True)


def _corner_flap(g, B, dc, df, Hw, gap=2.0, kf=0.8):
    """Flap on a wall end next to a 45-degree corner wall: crease along the wall end (from base point B in direction
    dc, length Hw), cut free edge going df, inner edge parallel to the corner wall's side, `gap` clear of it."""
    def P(a, b):
        return (B[0] + dc[0] * a + df[0] * b, B[1] + dc[1] * a + df[1] * b)
    g0 = gap * S2
    k = min(kf * Hw, Hw - g0)
    g.line(*P(0, 0), *P(g0, 0), "cut")
    g.line(*P(g0, 0), *P(Hw, 0), "crease")
    if k < 3:
        return
    _flap(g, [P(Hw, 0), P(Hw, k), P(k + g0, k), P(g0, 0)])


def _chamfered_base(g, x0, x1, yS, yF, c_front, c_back):
    """Base outline with chamfered corners (0 = square). Draws nothing; returns the corner points."""
    pts = [(x0 + c_back, yS), (x1 - c_back, yS), (x1, yS + c_back), (x1, yF - c_front), (x1 - c_front, yF),
           (x0 + c_front, yF), (x0, yF - c_front), (x0, yS + c_back)]
    g.area_mm2 += abs(_shoelace(pts + [pts[0]]))
    g.panels.append([x0, yS, x1 - x0, yF - yS, "Base"])
    return pts


@register("0462", "mailer")
def d0462(L, W, H, t, form=None):
    """Pizza box: base with chamfered front corners carrying rolled double corner walls (tab-locked), single front
    and end walls; back corners square with end-wall ears on the back wall. Lid hinged on the back wall with its
    own front and end walls and chamfered, tab-locked front corners."""
    g = _new()
    BL, BW = L + 2 * t, W + 2 * t
    Hw = H + t
    c = max(8.0, min(1.5 * H, 0.25 * BW, 0.25 * BL))
    x0, x1, yS, yF = 0.0, BL, 0.0, BW
    yB = -Hw
    _chamfered_base(g, x0, x1, yS, yF, c, 0.0)
    g.line(x0, yS, x1, yS, "crease")
    # front wall and its corner flaps
    g.rect(x0 + c, yF, BL - 2 * c, Hw, "Front wall", top="crease", bottom="cut")
    _corner_flap(g, (x0 + c, yF), (0, 1), (-1, 0), Hw)
    _corner_flap(g, (x1 - c, yF), (0, 1), (1, 0), Hw)
    _corner_wall(g, (x0, yF - c), (x0 + c, yF), (-1 / S2, 1 / S2), Hw, t)
    _corner_wall(g, (x1 - c, yF), (x1, yF - c), (1 / S2, 1 / S2), Hw, t)
    eb = min(Hw - 2, 0.4 * BL)
    for cx, o, X in _sides(x0, x1):
        g.rect(min(X(0), X(Hw)), yS, Hw, BW - c, "End wall", left="cut" if o < 0 else None,
               right="cut" if o > 0 else None)
        g.line(X(0), yS, X(0), yF - c, "crease")
        _corner_flap(g, (X(0), yF - c), (o, 0), (0, 1), Hw)
        g.line(X(0), yS, X(2), yS, "cut")
        g.line(X(2), yS, X(Hw), yS, "crease")
        _flap(g, [(X(2), yS), (X(2), yS - eb), (X(Hw - 3), yS - eb), (X(Hw), yS - eb + 3), (X(Hw), yS)])
        g.panels.append([min(X(2), X(Hw)), yS - eb, Hw - 2, eb, "Ear"])
    g.rect(x0, yB, BL, Hw, "Back", left="cut", right="cut")
    # lid
    Hl = H
    xl, xr = x0 - t, x1 + t
    LIDW = BW + t
    yL = yB - LIDW
    cl = c
    lid = [(xl, yB), (xr, yB), (xr, yL + cl), (xr - cl, yL), (xl + cl, yL), (xl, yL + cl)]
    g.area_mm2 += abs(_shoelace(lid + [lid[0]]))
    g.panels.append([xl, yL, xr - xl, LIDW, "Lid"])
    g.line(x0, yB, x1, yB, "crease")
    g.line(xl, yB, x0, yB, "cut")
    g.line(x1, yB, xr, yB, "cut")
    g.rect(xl + cl, yL - Hl, xr - xl - 2 * cl, Hl, "Lid front", bottom="crease", top="cut")
    _corner_flap(g, (xl + cl, yL), (0, -1), (-1, 0), Hl)
    _corner_flap(g, (xr - cl, yL), (0, -1), (1, 0), Hl)
    _corner_wall(g, (xl + cl, yL), (xl, yL + cl), (-1 / S2, -1 / S2), Hl, t)
    _corner_wall(g, (xr, yL + cl), (xr - cl, yL), (1 / S2, -1 / S2), Hl, t)
    tp = min(0.7 * Hl, 0.5 * (LIDW - cl))
    for cx, o, X in _sides(xl, xr):
        g.line(X(0), yL + cl, X(0), yB, "crease")
        _corner_flap(g, (X(0), yL + cl), (o, 0), (0, -1), Hl)
        g.poly([(X(0), yB), (X(Hl), yB - tp), (X(Hl), yL + cl), (X(0), yL + cl)], ["cut", "cut", None], area=True)
        g.panels.append([min(X(0), X(Hl)), yL + cl, Hl, LIDW - cl, "Lid end"])
    g.feature_panels.update(tear_strip=["Front wall"], handle_holes=["End wall"], vents=["End wall"])
    g.notes.append("Chamfered corners: corner walls rolled double and locked with a tab")
    return g, [L, W, H], [round(L + 4 * t, 1), round(W + 3 * t, 1), round(H + 2 * t, 1)], t


@register("0476", "mailer")
def d0476(L, W, H, t, form=None):
    """Octagonal box: octagon base with four axial walls (ears behind the corner walls) and four rolled double
    corner walls locked by tabs; octagon lid hinged on the back wall with a front tuck and two end tucks."""
    g = _new()
    BL, BW = L + 2 * t, W + 2 * t
    Hw = H + t
    c = min(BL, BW) / (2 + S2)                         # regular octagon on a square footprint
    x0, x1, yS, yF = 0.0, BL, 0.0, BW
    yB = -Hw
    _chamfered_base(g, x0, x1, yS, yF, c, c)
    # front and back walls with ears
    g.rect(x0 + c, yF, BL - 2 * c, Hw, "Front wall", top="crease", bottom="cut")
    g.rect(x0 + c, yB, BL - 2 * c, Hw, "Back wall", bottom="crease", top="crease")
    for y0, s in ((yF, 1), (yS, -1)):
        _corner_flap(g, (x0 + c, y0), (0, s), (-1, 0), Hw, kf=0.75)
        _corner_flap(g, (x1 - c, y0), (0, s), (1, 0), Hw, kf=0.75)
    for cx, o, X in _sides(x0, x1):
        g.rect(min(X(0), X(Hw)), yS + c, Hw, BW - 2 * c, "End wall", left="cut" if o < 0 else "crease",
               right="cut" if o > 0 else "crease")
        _corner_flap(g, (X(0), yF - c), (o, 0), (0, 1), Hw, kf=0.75)
        _corner_flap(g, (X(0), yS + c), (o, 0), (0, -1), Hw, kf=0.75)
    _corner_wall(g, (x0, yF - c), (x0 + c, yF), (-1 / S2, 1 / S2), Hw, t)
    _corner_wall(g, (x1 - c, yF), (x1, yF - c), (1 / S2, 1 / S2), Hw, t)
    _corner_wall(g, (x0 + c, yS), (x0, yS + c), (-1 / S2, -1 / S2), Hw, t)
    _corner_wall(g, (x1, yS + c), (x1 - c, yS), (1 / S2, -1 / S2), Hw, t)
    # octagon lid on the back wall
    LW = BW + t
    yL = yB - LW
    lid = [(x0 + c, yB), (x1 - c, yB), (x1, yB - c), (x1, yL + c), (x1 - c, yL), (x0 + c, yL), (x0, yL + c),
           (x0, yB - c)]
    g.area_mm2 += abs(_shoelace(lid + [lid[0]]))
    g.panels.append([x0, yL, BL, LW, "Lid"])
    for i in (1, 3, 5, 7):                              # the four diagonal lid edges are plain cuts
        g.line(*lid[i], *lid[(i + 1) % 8], "cut")
    T = max(10.0, H - t)
    Tf, Te = min(T, max(15.0, BL - 2 * c)), min(T, max(15.0, LW - 2 * c))   # a tuck no deeper than its edge
    if min(Tf, Te) < T:
        g.notes.append("Lid tuck depth limited by the octagon side")
    g.line(x0 + c, yL, x1 - c, yL, "crease")
    tp = 0.15 * Tf
    _flap(g, [(x0 + c, yL), (x0 + c + tp, yL - Tf), (x1 - c - tp, yL - Tf), (x1 - c, yL)], 0.3 * Tf, at={1, 2})
    g.panels.append([x0 + c, yL - Tf, BL - 2 * c, Tf, "Tuck"])
    tp = 0.15 * Te
    for cx, o, X in _sides(x0, x1):
        g.line(X(0), yB - c, X(0), yL + c, "crease")
        _flap(g, [(X(0), yB - c), (X(Te), yB - c - tp), (X(Te), yL + c + tp), (X(0), yL + c)], 0.3 * Te, at={1, 2})
        g.panels.append([min(X(0), X(Te)), yL + c, Te, LW - 2 * c, "Lid flap"])
    g.feature_panels.update(tear_strip=["Front wall"], handle_holes=["End wall"], vents=["End wall"])
    g.notes.append("Corner walls rolled double and locked with a tab")
    return g, [L, W, H], [round(L + 2 * t, 1), round(W + 2 * t, 1), round(H + 2 * t, 1)], t


# ---------------------------------------------------------------- folders and wraps

@register("0401", "mailer")
def d0401(L, W, H, t, form=None):
    """Cross-shaped folder: end walls on the short sides with a return flap, back and front walls each carrying a
    half-width lid flap that meet over the top."""
    g = _new()
    BL, BW = L + 2 * t, W + 2 * t
    Hw = H + t
    rf = _clamp(0.6 * H, 8.0, 0.45 * BL)
    fl = (BW + t) / 2
    x0, x1, yS, yF = 0.0, BL, 0.0, BW
    g.rect(x0, yS, BL, BW, "Base", top="crease", bottom="crease", left="crease", right="crease")
    for cx, o, X in _sides(x0, x1):
        g.rect(min(X(0), X(Hw)), yS, Hw, BW, "End", top="cut", bottom="cut")
        g.line(X(Hw), yS, X(Hw), yF, "crease")
        g.rect(min(X(Hw), X(Hw + rf)), yS, rf, BW, "End flap", top="cut", bottom="cut",
               left="cut" if o < 0 else None, right="cut" if o > 0 else None)
    g.rect(x0, yS - Hw, BL, Hw, "Back", left="cut", right="cut", top="crease")
    g.rect(x0, yS - Hw - fl, BL, fl, "Lid flap", left="cut", right="cut", top="cut")
    g.rect(x0, yF, BL, Hw, "Front", left="cut", right="cut", bottom="crease")
    g.rect(x0, yF + Hw, BL, fl, "Lid flap", left="cut", right="cut", bottom="cut")
    g.feature_panels.update(window=["Lid flap"])
    return g, [L, W, H], [round(L + 2 * t, 1), round(W + 2 * t, 1), round(H + 3 * t, 1)], t


@register("0404", "mailer")
def d0404(L, W, H, t, form=None):
    """Two crossed wraps: an inner strip W wide wrapping over the L ends (half-length flaps meet on top) and an
    outer strip L wide wrapping across W (half-width flaps). Creases set by the product thickness."""
    def strip(widths, names, height):
        s = _new()
        xs = [0.0]
        for w in widths:
            xs.append(xs[-1] + w)
        for i, name in enumerate(names):
            s.rect(xs[i], 0, widths[i], height, name, top="cut", bottom="cut",
                   left="cut" if i == 0 else None, right="cut" if i == len(names) - 1 else "crease")
        return s
    g = strip([L / 2, H + t, L + t, H + t, L / 2], ["Lid flap", "End", "Base", "End", "Lid flap"], W)
    Wo, Ho, Lo = W + 2 * t, H + 3 * t, L + 2 * t + 2
    outer = strip([Wo / 2 + t, Ho, Wo, Ho, Wo / 2 + t], ["Lid flap", "Side", "Bottom", "Side", "Lid flap"], Lo)
    _, _, gx1, _ = g.bounds()
    g.merge(outer, gx1 + GAP, 0)
    g.pieces = 2
    g.feature_panels.update(window=["Lid flap"], tear_strip=["Side"], handle_holes=["End"], vents=["End"])
    g.notes.append("Two strips crossed at right angles; creases set to the product thickness, taped shut at packing")
    return g, [L, W, H], [round(Lo, 1), round(Wo + 2 * t, 1), round(H + 4 * t, 1)], t


# ---------------------------------------------------------------- 0720 crash-lock base, hinged lid

def _crash_bottom(g, xs, yb, PL, PW, t):
    """Crash-lock bottom (FEFCO 0713 type) under a Front, End, Back, End tube: half-depth front and end flaps, a
    full-depth back flap with a lock tab into a slot on the front's bottom crease; diagonal glue folds."""
    d = 0.5 * PW
    a, b = xs[0], xs[1]                                # front
    tw = min(0.15 * PL, 30.0)
    cxm = (a + b) / 2
    sd = t + 1
    _hole_rect(g, cxm - tw / 2 - 1, yb - sd, cxm + tw / 2 + 1, yb)
    for u, v in _split(a, b, [(cxm - tw / 2 - 1, cxm + tw / 2 + 1)]):
        g.line(u, yb, v, yb, "crease")
    _flap(g, [(a, yb), (a + 0.08 * d, yb + d), (b - 0.1 * d, yb + d), (b, yb)])
    g.line(b, yb, b - 0.26 * d, yb + d, "crease")
    g.panels.append([a, yb, b - a, d, "Lock flap"])
    for i in (1, 3):                                   # ends
        a, b = xs[i], xs[i + 1]
        g.line(a, yb, b, yb, "crease")
        _flap(g, [(a, yb), (a + 2, yb + 1.17 * d), (a + 0.8 * d, yb + 1.17 * d), (a + d, yb + d),
                  (b - 0.38 * d, yb + d), (b, yb)])
        g.line(a, yb, a + d, yb + d, "crease")
        g.panels.append([a, yb, b - a, d, "Lock flap"])
    a, b = xs[2], xs[3]                                # back: full depth, lock tab
    d2 = PW - t
    m = (a + b) / 2
    g.line(a, yb, b, yb, "crease")
    _flap(g, [(a, yb), (a + 0.08 * d2, yb + d2), (m - tw / 2, yb + d2), (m - tw / 2 + 1, yb + d2 + t + 1.5),
              (m + tw / 2 - 1, yb + d2 + t + 1.5), (m + tw / 2, yb + d2), (b - 0.08 * d2, yb + d2), (b, yb)])
    g.line(b, yb, b - 0.27 * d2, yb + d2, "crease")
    g.panels.append([a, yb, b - a, d2, "Lock flap"])


@register("0720", "crash_lock")
def d0720(L, W, H, t, form=None):
    """Glued tube (Front, End, Back, End) on a crash-lock bottom; front and end walls rolled double at the top;
    lid hinged on the back with dust flaps and a rolled front lip locked by tabs."""
    g = _new("crash_lock")
    PL, PW, BH = L + t, W + t, H + t
    gl = dieline.carton_glue_flap() if t <= 0.6 else 20.0 + t
    xs = [gl, gl + PL, gl + PL + PW, gl + 2 * PL + PW, gl + 2 * PL + 2 * PW]
    yt, yb = 0.0, BH
    g.poly([(gl, yt), (0, yt + 8), (0, yb - 8), (gl, yb)], ["cut"] * 3)
    g.line(gl, yt, gl, yb, "crease")
    g.panels.append([0, yt, gl, BH, "Glue flap"])
    for i, name in enumerate(["Front", "End", "Back", "End"]):
        g.rect(xs[i], yt, xs[i + 1] - xs[i], BH, name)
        if i < 3:
            g.line(xs[i + 1], yt, xs[i + 1], yb, "crease")
    g.line(xs[4], yt, xs[4], yb, "cut")
    _crash_bottom(g, xs, yb, PL, PW, t)
    # lid on the back panel
    xl, xr = xs[2] - t, xs[3] + t
    LID = PW + 2 * t                                   # reaches over the double front
    v = min(_clamp(0.5 * H, 15.0, 60.0), H)
    d = min(_clamp(0.5 * H, 15.0, 60.0), 0.5 * PW - 8 - t)
    _lip_lid(g, xl, xr, yt, LID, v, d, t, hinge=(xs[2], xs[3]))
    g.line(xl, yt, xs[2], yt, "cut")
    g.line(xs[3], yt, xr, yt, "cut")
    # rolled inner walls on the front and the ends
    Hi = max(5.0, H - t)
    tw = min(0.15 * PL, 30.0)

    def inner(a, b, label, recess=False):
        y2 = yt - 2 * t
        g.line(a, yt, b, yt, "crease")
        g.rect(a, y2, b - a, 2 * t, None, left="cut", right="cut")
        g.line(a + t, y2, b - t, y2, "crease")
        g.line(a, y2, a + t, y2, "cut")
        g.line(b - t, y2, b, y2, "cut")
        yI = y2 - Hi
        pts = [(a + t, y2), (a + t, yI)]
        if recess:                                     # clearance for the bottom's lock tab
            m = (a + b) / 2
            pts += [(m - tw / 2 - 1, yI), (m - tw / 2 - 1, yI + t + 1), (m + tw / 2 + 1, yI + t + 1),
                    (m + tw / 2 + 1, yI)]
        pts += [(b - t, yI), (b - t, y2)]
        _flap(g, pts)
        g.panels.append([a + t, yI, b - a - 2 * t, Hi, label])

    a, b = xs[0], xs[1]
    inner(a + 4, b - 4, "Inner front", recess=True)
    g.line(a, yt, a + 4, yt, "cut")
    g.line(b - 4, yt, b, yt, "cut")
    for a, b in ((xs[1] + 4, xl - d - 3), (xr + d + 3, xs[4] - 4)):
        inner(a, b, "Inner end")
    g.line(xs[1], yt, xs[1] + 4, yt, "cut")
    g.line(xl - d - 3, yt, xl, yt, "cut")
    g.line(xr, yt, xr + d + 3, yt, "cut")
    g.line(xs[4] - 4, yt, xs[4], yt, "cut")
    g.joints = 1
    g.lock_bottom = True
    return g, [L, W, H], [round(L + 2 * t, 1), round(W + 4 * t, 1), round(H + 2 * t, 1)], t

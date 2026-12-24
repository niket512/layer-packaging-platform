"""L4 "Look & order" and the Review step of the visual brand flow.

GET /api/briefs/<id>/look    print look, colours, sides, finish, special touches, cut-outs, insert and quantity,
                             each option priced all-in per box by the factory in scope (trial quotes); options the
                             factory can't make are left out (listed in not_offered for the ask guardrails)
GET /api/briefs/<id>/review  every choice grouped Design / Size / Board / Look & order, with where it came from
                             (yours, assumed, from your words), the level to change it at, unmet asks and the price

Loaded by server.py (ROUTES); never imports server. Every price comes from pricing.quote.
"""
import copy
import json
import math
import re

import reasons

LOOK_METHODS = {"logo": ["flexo", "digital", "offset", "screen"], "full": ["offset", "digital"]}
# Special touches (finishing techniques): shown only when the factory ticks them, each with a 2-3 word reason
EXTRA_LABEL = {"spot_uv": "Spot UV", "foil": "Hot foil", "cold_foil": "Cold foil", "emboss": "Emboss",
               "deboss": "Deboss", "metallic_ink": "Metallic ink", "metallic_paper": "Metallic paper",
               "raised_uv": "Raised UV", "textured": "Textured effect"}
EXTRA_HINT = {"spot_uv": "Glossy highlight", "foil": "Shiny metal accent", "cold_foil": "Fine metallic detail",
              "emboss": "Raised to touch", "deboss": "Pressed-in logo", "metallic_ink": "Soft metal sheen",
              "metallic_paper": "All-over shine", "raised_uv": "Glossy raised feel", "textured": "Tactile surface"}
# "Printing" (research/print-methods): the methods that suit the route and look, where the factory runs 2+ of them
METHOD_LABEL = {"flexo": "Flexo", "digital": "Digital", "offset": "Offset", "screen": "Screen"}
METHOD_HINT = {"flexo": "Cheapest for logos", "digital": "Best under 500", "offset": "Sharp full colour",
               "screen": "Bold single colour"}
ROUTE_METHODS = {("corrugated", "logo"): ["flexo", "digital", "screen"], ("corrugated", "full"): ["offset", "digital"],
                 ("litholam", "logo"): ["offset"], ("litholam", "full"): ["offset"],
                 ("card", "logo"): ["offset", "digital"], ("card", "full"): ["offset", "digital"],
                 ("rigid", "logo"): ["offset", "digital", "screen"], ("rigid", "full"): ["offset", "digital", "screen"]}
LOOK_SUITS = {"logo": {"flexo", "digital", "screen", "offset"}, "full": {"offset", "digital"}}   # a tapped method kept
LOOK_HINT = {"none": "", "logo": "", "full": ""}   # the price under each tile says it (founder, Dec 9: no extra text)
FINISH_SWATCH = {"none": "none", "matte_lam": "matte", "gloss_lam": "gloss", "varnish": "varnish",
                 "soft_touch": "soft"}
FINISH_HINT = {"none": "", "matte_lam": "Soft, no glare", "gloss_lam": "Shiny, colours pop",
               "varnish": "Light sheen, low cost", "soft_touch": "Velvety feel"}
FEATURE_HINT = {"window": "See the product inside", "handle_holes": "Carry it by hand",
                "tear_strip": "Opens without a knife", "vents": "Air flow for fresh goods"}
INSERT_HINT = {"none": "Product sits loose", "partition": "A grid keeps items apart", "divider": "One wall splits the box in two",
               "insert": "A cut-out holds each item", "diecut_tray": "A tray with shaped pockets",
               "paperboard": "Thin card holder, neat finish", "foam": "Cushions fragile items; factory confirms price",
               "epe": "Soft white foam; factory confirms price", "eva": "Dense premium foam; factory confirms price",
               "pulp": "Eco moulded fibre; factory confirms price", "honeycomb": "Paper honeycomb pad; factory confirms price"}
ALIASES = {
    "print_look:none": ["plain", "no print", "unprinted", "blank", "no logo"],
    "print_look:logo": ["logo", "one colour", "1 colour", "two colour", "brand name", "stamp", "flexo"],
    "print_look:full": ["full colour", "cmyk", "photo", "all over print", "full print", "artwork", "offset"],
    "print_sides:outside": ["outside only"],
    "print_sides:both": ["inside print", "print inside", "both sides", "inside and outside", "inner print"],
    "finish:matte_lam": ["matte", "matt", "matte lamination", "non shiny"],
    "finish:gloss_lam": ["gloss", "glossy", "shiny", "gloss lamination"],
    "finish:varnish": ["varnish", "aqueous", "coating", "sheen"],
    "finish:soft_touch": ["soft touch", "velvet", "suede"],
    "finish:none": ["no finish", "no lamination"],
    "extras:spot_uv": ["spot uv", "raised uv", "uv spot"],
    "extras:foil": ["foil", "gold foil", "silver foil", "hot foil", "foiling", "metallic"],
    "extras:cold_foil": ["cold foil"], "extras:emboss": ["emboss", "embossed", "embossing"],
    "extras:deboss": ["deboss", "debossed", "debossing"], "extras:metallic_ink": ["metallic ink"],
    "extras:metallic_paper": ["metallic paper", "metallic board"], "extras:raised_uv": ["raised uv", "3d uv"],
    "extras:textured": ["textured", "texture", "tactile"],
    "features:window": ["window", "see through", "clear window", "film window", "transparent"],
    "features:handle_holes": ["handle", "handles", "hand hole", "carry handle"],
    "features:tear_strip": ["tear strip", "zipper", "easy open", "tear open", "pull tab"],
    "features:vents": ["vents", "air holes", "ventilation", "breathing holes"],
    "insert:none": ["no insert"],
    "insert:partition": ["partition", "dividers", "divider", "separator", "compartments", "grid"],
    "insert:insert": ["insert", "cavity", "holder", "die cut insert", "cut out insert"],
    "insert:divider": ["single divider", "one divider", "split in two"],
    "insert:diecut_tray": ["die cut tray", "inner tray", "pocket tray"],
    "insert:paperboard": ["paperboard", "card insert", "duplex insert"],
    "insert:foam": ["foam"], "insert:epe": ["epe"], "insert:eva": ["eva"],
    "insert:pulp": ["moulded pulp", "molded pulp", "pulp", "egg tray"], "insert:honeycomb": ["honeycomb"],
}


# ---------------------------------------------------------------- pricing helpers

def _copy(b):
    return json.loads(json.dumps(b))


class Pricer:
    """Trial prices against the one factory in scope, with its rate card loaded once."""

    def __init__(self, b, H):
        self.H, self.b = H, b
        self.market = H.market.is_market(b)
        if self.market:                     # 22 Dec (market): options from the published factories' union, prices the lowest among them
            self.row, self.raw = None, None
            self.meta = {"id": None, "name": "manufacturers on Snaplogo"}
            self.rc = H.market.union_card(H.db)
            self.cap = self.rc["capability"]
            self.eff, self.sug = H.spec.effective(b)
            self.base = self.price_eff(self.eff)
            return
        row = H.db.maker_get(b.get("maker_id") or "") if b.get("maker_id") else None
        if not row:
            raise H.ApiError(400, "Pick a factory first")
        self.row, self.raw = row, row["data"]
        self.meta = H.maker_meta(row)
        self.rc = H.pricing.full_rate_card(row["data"])
        self.cap = self.rc["capability"]
        self.eff, self.sug = H.spec.effective(b)
        self.base = self.price_eff(self.eff)

    def price_eff(self, eff):
        if self.H.spec.missing_for_quote(eff):
            return None
        if self.market:
            return self.H.cheapest(eff, None)
        sp = self.H.spec.pricing_spec(eff)
        try:
            qd = self.H.pricing.quote(sp, self.raw, self.meta, breaks=[sp["quantity"]])
        except Exception:
            return None
        return qd["selected"]["landed_per_box"] if qd["can_make"] else None

    def trial(self, updates):
        """(price, effective) with these changes applied to a copy of the brief; price None = can't make."""
        b2 = _copy(self.b)
        try:
            self.H.apply_set(b2, updates)
        except self.H.ApiError:
            return None, None
        eff, _ = self.H.spec.effective(b2)
        return self.price_eff(eff), eff

    def cannot(self, updates):
        """Why the factory can't make the brief with these changes (the engine's own reasons)."""
        b2 = _copy(self.b)
        try:
            self.H.apply_set(b2, updates)
        except self.H.ApiError as e:
            return [e.msg]
        eff, _ = self.H.spec.effective(b2)
        if self.H.spec.missing_for_quote(eff):
            return []
        if self.market:                     # none of them can: the reasons of the one closest to making it
            if self.price_eff(eff) is not None:
                return []
            best = None
            for r in self.H.market.published(self.H.db):
                try:
                    qd = self.H.pricing.quote(self.H.spec.pricing_spec(eff), r["data"], None, breaks=[eff.get("quantity") or 1000])
                except Exception:
                    continue
                if best is None or len(qd.get("cannot") or []) < len(best):
                    best = qd.get("cannot") or []
            return best or []
        try:
            qd = self.H.pricing.quote(self.H.spec.pricing_spec(eff), self.raw, self.meta, breaks=[eff.get("quantity") or 1000])
        except Exception as e:
            return [str(e)]
        return qd.get("cannot") or []

    def fit_report(self, updates):
        """For a box too big for the sheet: its unfolded size, the sheet, and the largest inside size that fits."""
        H = self.H
        b2 = _copy(self.b)
        try:
            H.apply_set(b2, updates)
        except H.ApiError:
            return None
        eff, _ = H.spec.effective(b2)
        try:
            s = H.pricing.norm_spec(H.spec.pricing_spec(eff))
        except Exception:
            return None

        def geo_at(k):
            s2 = dict(s, inner_dims=[x * k for x in s["inner_dims"]])
            g = H.dieline.generate(s2["style"], s2["inner_dims"], s2["flute"],
                                   H.pricing.ply_caliper(s2["ply"]), s2["features"], s2["form"])
            return s2, H.pricing.apply_design(g, s2)

        s1, g1 = geo_at(1.0)
        if H.pricing.layout_options(s1, self.rc, g1):
            return None
        lo, hi = 0.05, 1.0                                   # largest scale of the brand's proportions that fits
        if not H.pricing.layout_options(*geo_at(lo)[:1], self.rc, geo_at(lo)[1]):
            return {"blank": g1["blank_mm"], "fit": None, "method": s["print_method"]}
        for _ in range(18):
            mid = (lo + hi) / 2
            s2, g2 = geo_at(mid)
            if H.pricing.layout_options(s2, self.rc, g2):
                lo = mid
            else:
                hi = mid
        return {"blank": g1["blank_mm"], "fit": [round(x * lo / 10) for x in s["inner_dims"]], "method": s["print_method"]}

    def delta(self, p):
        return round(p - self.base, 2) if p is not None and self.base is not None else None


def _opt(P, field, value, label, price, current, hint=None, sets=None, **extra):
    o = {"id": f"{field}:{value}", "value": value, "label": label, "price": price,
         "delta": 0.0 if current else P.delta(price), "current": current, "hint": hint,
         "set": sets if sets is not None else {field: value}, "aliases": ALIASES.get(f"{field}:{value}", [])}
    o.update(extra)
    return o


def _look_option(P, look):
    """A print look, priced with the print method this factory would use for it (or None if it can't print it)."""
    if look == "none":
        p, eff = (P.base, P.eff) if (P.eff.get("print_look") == "none") else P.trial({"print_look": "none"})
        return p, eff, {"print_look": "none"}
    if P.eff.get("print_look") == look and P.base is not None:
        return P.base, P.eff, {"print_look": look}
    p, eff = P.trial({"print_look": look})
    if p is not None:
        return p, eff, {"print_look": look}
    pms = P.H.pricing.print_methods_for(P.rc, _route_of(P, P.eff))     # 16 Dec (BRAND_MATRIX D3): this box type's presses
    for m in LOOK_METHODS[look]:                      # the suggested route isn't offered: try the ones it is
        if m in pms and (not eff or eff.get("print_method") != m):
            sets = {"print_look": look, "print_method": m}
            p2, eff2 = P.trial(sets)
            if p2 is not None:
                return p2, eff2, sets
    return None, eff, {"print_look": look}


def _route_of(P, eff):
    """The engine route this brief prices on: corrugated, litholam, card or rigid (litho-lam only when the brand
    picked mono carton on flute; offset on plain corrugated is offered as "Litho-lam")."""
    try:
        r = P.H.pricing.norm_spec(P.H.spec.pricing_spec(eff), P.rc)["route"] if eff.get("style") else "corrugated"
    except Exception:
        r = "corrugated"
    if r == "litholam" and eff.get("material") != "carton":
        r = "corrugated"
    return r


def print_methods_group(b, H, P, look):
    """The Printing row: options (label, 2-3 word reason, ₹/box vs the current one), ★ = spec.suggest's method.
    None when the look is plain; a text line ("control": "text") when only one method suits."""
    if look not in ("logo", "full"):
        return None
    eff, cap = P.eff, P.cap
    route = _route_of(P, eff)
    cur = eff.get("print_method")
    v = {k: x for k, x in H.spec.values(b).items() if k not in ("print_method", "print_colours", "coverage")}
    d = H.designs.get(v.get("design"))
    if d:
        v["style"], v["family"] = d["base"], d["family"]
    star = (H.spec.suggest(v, b.get("maker_prints_by_type") or b.get("maker_prints"), b.get("maker_routes"), b.get("maker_flutes"),
                           scope=b.get("maker_rc") or b.get("maker_id")).get("print_method") or (cur,))[0]      # 24 Dec: the same price-aware pick
    opts = []
    pms = H.pricing.print_methods_for(P.rc, route)     # 16 Dec (BRAND_MATRIX D3): this box type's presses only
    for m in ROUTE_METHODS.get((route, look), []):
        if m not in pms:
            continue
        p = P.base if m == cur else P.trial({"print_method": m})[0]
        if p is None:
            continue
        label = METHOD_LABEL[m]                     # 16 Dec (BRAND_MATRIX D4): offset on corrugated prints on the board itself
        hint = "No plate cost" if m == "digital" and route == "rigid" else METHOD_HINT[m]
        o = _opt(P, "print_method", m, label, p, m == cur, hint)
        if m == star:
            o.update(recommended=True, reason=hint)
        opts.append(o)
    if not opts:
        return None
    if len(opts) == 1:
        return {"key": "print_method", "label": "Printing", "control": "text", "options": opts,
                "text": f"{opts[0]['label']} · {opts[0]['hint'].lower()}"}
    return {"key": "print_method", "label": "Printing", "control": "segment", "options": opts}


def _feature_order(eff):
    usage = eff.get("usage") or "courier"
    heavy = (eff.get("weight_band") or "") in ("2-7", "7-15", "gt15")
    order = ["window", "tear_strip", "handle_holes", "vents"]
    if usage == "courier":
        order = ["tear_strip", "window", "handle_holes", "vents"]
    if heavy:
        order.remove("handle_holes")
        order.insert(0, "handle_holes")
    return order


def look_groups(b, H, P=None):
    """The L4 groups for this brief and factory: (groups, not_offered, pricer)."""
    P = P or Pricer(b, H)
    spec, eff, cap = H.spec, P.eff, P.cap
    name = P.meta["name"]
    groups, not_offered = [], []
    rt_ = _route_of(P, eff)                              # 16 Dec (BRAND_MATRIX D1-D3): this box type's own lists
    pms_, fins_, exts_ = H.pricing.print_methods_for(P.rc, rt_), H.pricing.finishes_for(P.rc, rt_), H.pricing.extras_for(P.rc, rt_)
    pantone_ok = H.pricing.pantone_for_method(P.rc, rt_, eff.get("print_method")) is not False      # 17 Dec (F3): per print method
    look = eff.get("print_look") or "none"

    # print look
    opts = []
    note = None
    for v in ("none", "logo", "full"):
        p, e2, sets = _look_option(P, v)
        if v == "full" and p is not None and (e2 or {}).get("print_method") not in LOOK_METHODS["full"]:
            p = None                                  # 20 Dec (audit): full colour only on a full-colour press (offset, digital), never flexo
        if p is None and v == "none":                 # every factory makes a plain box: not priced yet is not "not made"
            opts.append(_opt(P, "print_look", v, spec.ENUMS["print_look"][v], None, v == look, LOOK_HINT[v] or None, sets))
            continue
        if p is None:
            has_press = v != "none" and any(m in pms_ for m in LOOK_METHODS[v])
            if has_press:                       # the factory prints this, just not this box: say why and keep it visible
                why = " ".join(P.cannot({"print_look": v}))
                if "larger than" in why.lower():
                    fr = P.fit_report({"print_look": v}) or {}
                    offset = fr.get("method") == "offset"
                    mx = cap.get("press_max_mm") if offset else cap.get("max_sheet_mm")
                    bl, label = fr.get("blank"), {"logo": "Logo print", "full": "Full colour"}[v]
                    reason = f"Too big for their {'press' if offset else 'sheet'}."   # what to do, not the arithmetic
                    if fr.get("fit"):
                        reason += f" Fits up to {' × '.join(f'{round(x / 2.54, 1):g}' for x in fr['fit'])} in inside."
                else:
                    reason = why or f"{name} can't print this box this way"
                opts.append(_opt(P, "print_look", v, spec.ENUMS["print_look"][v], None, False, reason, sets,
                                 unavailable=True))
                not_offered.append({"id": f"print_look:{v}", "label": spec.ENUMS["print_look"][v], "why": reason,
                                    "aliases": ALIASES.get(f"print_look:{v}", [])})
                continue
            if v == "full":
                note = f"Up to {cap.get('max_colours') or 1} colours here; no full colour."
            not_offered.append({"id": f"print_look:{v}", "label": spec.ENUMS["print_look"][v],
                                "why": f"{name} doesn't print this", "aliases": ALIASES.get(f"print_look:{v}", [])})
            continue
        o = _opt(P, "print_look", v, spec.ENUMS["print_look"][v], p, v == look, LOOK_HINT[v] or None, sets,
                 method=(e2 or {}).get("print_method"))
        if v == look and ((b.get("fields") or {}).get("print_look") or {}).get("source") in ("suggested", "preset"):
            o["recommended"] = True                   # our pick: the tile says why (T8)
            o["reason"] = reasons.look_reason(eff, v, relaxed=bool((b.get("usecase") or {}).get("print_note")))
        opts.append(o)
    if opts:
        groups.append({"key": "print_look", "label": "Print look", "control": "tiles", "options": opts, "note": note})

    # colours (logo, flexo)
    if look == "logo" and eff.get("print_method") == "flexo":
        mx = min(2, int(cap.get("max_colours") or 1))
        cur = int(eff.get("print_colours") or 1)
        opts = []
        for n in range(1, mx + 1):
            p = P.base if n == cur else P.trial({"print_colours": n})[0]
            if p is not None:
                opts.append(_opt(P, "print_colours", n, f"{n} colour{'s' if n > 1 else ''}", p, n == cur))
        if len(opts) > 1:
            groups.append({"key": "print_colours", "label": "Colours", "control": "segment", "options": opts})

    # printing: every method that suits this route and look and the factory runs, priced, ★ from spec.suggest
    pm_group = print_methods_group(b, H, P, look)
    if pm_group:
        groups.append(pm_group)
    # exact brand colour (Pantone): one more ink on flexo or offset; digital gets close, not exact
    if look != "none" and eff.get("print_method") in ("flexo", "offset", "digital") and (pantone_ok or eff.get("pantone")):      # D2: only where this box type offers Pantone
        on = bool(eff.get("pantone"))
        p = P.base if on else P.trial({"pantone": True})[0]
        p_off = P.base if not on else P.trial({"pantone": False})[0]
        if p is not None and p_off is not None:
            dig = eff.get("print_method") == "digital"
            o = _opt(P, "pantone", "on", "Exact brand colour", p if not on else p_off, on,
                     "Close match, not exact" if dig else "One more ink", {"pantone": not on}, on=on)
            o["delta"] = P.delta(p) if not on else (round(P.base - p_off, 2) if P.base is not None else None)
            groups.append({"key": "pantone", "label": "Brand colour", "control": "chips", "options": [o]})

    if look != "none" and rt_ != "rigid":            # 20 Dec (audit): a rigid wrap is printed outside only (inside is the lining)
        # sides
        cur = eff.get("print_sides") or "outside"
        opts = []
        for v in ("outside", "both"):
            p = P.base if v == cur else P.trial({"print_sides": v})[0]
            if p is not None:
                opts.append(_opt(P, "print_sides", v, spec.ENUMS["print_sides"][v], p, v == cur,
                                 None))
        if len(opts) > 1:
            groups.append({"key": "print_sides", "label": "Print sides", "control": "sides", "options": opts})

        # finish: only what the factory lists
        cur = eff.get("finish") or "none"
        opts = []
        for v, lab in spec.ENUMS["finish"].items():
            if v != "none" and v not in fins_:
                not_offered.append({"id": f"finish:{v}", "label": lab, "why": f"{name} doesn't offer this finish",
                                    "aliases": ALIASES.get(f"finish:{v}", [])})
                continue
            p = P.base if v == cur else P.trial({"finish": v})[0]
            if p is None:
                continue
            opts.append(_opt(P, "finish", v, lab, p, v == cur, FINISH_HINT.get(v) or None, swatch=FINISH_SWATCH.get(v, v)))
        if len(opts) > 1:
            groups.append({"key": "finish", "label": "Finish", "control": "swatches", "options": opts})
        # 20 Dec (QUOTE_GAPS C1): a laminated mono carton can be laminated on both sides (the sheet runs twice)
        if rt_ == "card" and cur in H.pricing.LAMINATIONS:
            ls_cur = eff.get("lam_sides") or "outside"
            lopts = []
            for v in ("outside", "both"):
                p = P.base if v == ls_cur else P.trial({"lam_sides": v})[0]
                if p is not None:
                    lopts.append(_opt(P, "lam_sides", v, spec.ENUMS["lam_sides"][v], p, v == ls_cur, None))
            if len(lopts) > 1:
                groups.append({"key": "lam_sides", "label": "Lamination sides", "control": "sides", "options": lopts})

    # special touches: only those the factory lists; it confirms the price. A plain box has none, except a rigid
    # box's foil, emboss, deboss and texture, which work on a plain wrap (spec.PLAIN_EXTRAS)
    plain_ok = look == "none" and spec.is_rigid(eff)
    if look != "none" or plain_ok:
        cur = list(eff.get("extras") or [])
        opts = []
        for v, lab in EXTRA_LABEL.items():
            if plain_ok and v not in spec.PLAIN_EXTRAS:
                continue
            if v not in (exts_ or []):
                not_offered.append({"id": f"extras:{v}", "label": lab, "why": f"{name} doesn't offer {lab.lower()}",
                                    "aliases": ALIASES.get(f"extras:{v}", [])})
                continue
            on = v in cur
            nxt = [x for x in cur if x != v] if on else cur + [v]
            p = P.trial({"extras": nxt})[0]
            if p is None:
                continue
            o = _opt(P, "extras", v, lab, p, on, EXTRA_HINT[v], {"extras": nxt}, on=on, review=True)
            o["delta"] = P.delta(p) if not on else round(P.base - p, 2) if P.base is not None else None
            opts.append(o)
        if opts:
            groups.append({"key": "extras", "label": "Special touches", "control": "chips", "options": opts})

    # cut-outs
    cur = list(eff.get("features") or [])
    base_notes = set((H.geometry(eff) or {}).get("notes") or [])
    opts = []
    for v in _feature_order(eff):
        lab = spec.FEATURES[v]
        on = v in cur
        nxt = [x for x in cur if x != v] if on else cur + [v]
        p, e2 = P.trial({"features": nxt})
        why = f"{name} can't cut this on this box" if p is None else None
        if p is not None and not on:                  # the dieline leaves it out (panel too small, no panel)
            left = [n for n in ((H.geometry(e2) or {}).get("notes") or []) if "left out" in n and n not in base_notes]
            if left:
                why = left[0].split(":", 1)[-1].strip().capitalize()
        if why:
            not_offered.append({"id": f"features:{v}", "label": lab, "why": why,
                                "aliases": ALIASES.get(f"features:{v}", [])})
            continue
        o = _opt(P, "features", v, lab, p, on, FEATURE_HINT[v], {"features": nxt}, on=on)
        o["delta"] = P.delta(p) if not on else (round(P.base - p, 2) if P.base is not None else None)
        opts.append(o)
    if opts:
        groups.append({"key": "features", "label": "Extras", "control": "chips", "options": opts})

    # inserts: removed from the brand flows (2026-12-05); a brand can still note one for the factory on Review
    if False:
        cur = eff.get("insert") or "none"
        opts = []
        n = int(eff.get("items_per_box") or 1)
        for v, lab in spec.ENUMS["insert"].items():
            p = P.base if v == cur else P.trial({"insert": v})[0]
            if p is None:
                continue
            hint = INSERT_HINT.get(v, "")
            if v == "partition" and n > 1:
                hint = f"Dividers for your {n} items"
            opts.append(_opt(P, "insert", v, lab, p, v == cur, hint, items=n))
        if len(opts) > 1:
            groups.append({"key": "insert", "label": "Insert", "control": "inserts", "options": opts})
    return groups, not_offered, P


def _as_row(P, r):
    """22 Dec (market): a copy of the market pricer standing for one published factory."""
    Q = copy.copy(P)
    Q.market, Q.row, Q.raw, Q.meta = False, r, r["data"], P.H.maker_meta(r)
    Q.rc = P.H.market.full_card(r)
    Q.cap = Q.rc["capability"]
    return Q


def _merge_min(outs, key, list_key):
    """At each quantity, the lowest all-in price among the factories (their minimums: the lowest)."""
    best = {}
    for o in outs:
        for c in o.get(list_key) or []:
            if c["qty"] not in best or c[key] < best[c["qty"]][key]:
                best[c["qty"]] = c
    return [best[q] for q in sorted(best)]


def quantity_block(P):
    """Price per box at each slider step, from ONE pricing.quote call with breaks."""
    if getattr(P, "market", False):
        outs = [quantity_block(_as_row(P, r)) for r in P.H.market.published(P.H.db)]
        outs = [o for o in outs if o.get("curve")] or outs[:1]
        if not outs:
            return {"steps": [], "curve": [], "moq": None, "current": int(P.eff.get("quantity") or 1000), "min": 10, "max": 1_000_000, "factory": None}
        out = dict(outs[0], factory=None, moq=min((o["moq"] for o in outs if o.get("moq")), default=None))
        out["curve"] = _merge_min(outs, "landed_per_box", "curve")
        out["steps"] = [c["qty"] for c in out["curve"]] or out["steps"]
        return out
    H, eff, cap = P.H, P.eff, P.cap
    moq = int(cap.get("min_qty") or 0)
    cur = int(eff.get("quantity") or 1000)
    half = max(10, int(round(moq / 2 / 50.0) * 50)) if moq >= 40 else max(10, moq // 2)
    steps = {1000, 2000, 3000, 5000, 10000, 20000, cur}
    if moq:
        steps |= {moq, half}
    lo = half if moq else 100
    steps = sorted(s for s in steps if s >= min(lo, cur))
    out = {"steps": steps, "curve": [], "moq": moq or None, "current": cur, "min": 10, "max": 1_000_000,
           "factory": P.meta["name"]}
    if H.spec.missing_for_quote(eff):
        return out
    sp = H.spec.pricing_spec(eff)
    sp.pop("quantity_breaks", None)
    try:
        qd = H.pricing.quote(sp, P.raw, P.meta, breaks=steps)
    except Exception:
        return out
    if not qd["can_make"]:
        return out
    sel, terms = qd["selected"], qd["terms"]
    extra = lambda br: max(0, math.ceil(br.get("machine_hours", 0) / 16) - 3)
    base_days = terms["lead_days"] - extra(sel)
    for br in qd["breaks"]:
        out["curve"].append({"qty": br["qty"], "per_box": br["per_box"], "landed_per_box": br["landed_per_box"],
                             "one_time_total": br["one_time_total"], "order_value": br["order_value"],
                             "days": base_days + extra(br), "below_moq": bool(moq and br["qty"] < moq)})
    out["steps"] = [c["qty"] for c in out["curve"]]
    return out


# Review's quantity chips (SPEC 3, 6 Dec 2026): fixed steps at or above the factory's minimum, none recommended
QTY_CHIPS = (250, 500, 1000, 2000, 5000)


def quantity_picked(b):
    """The brand chose a quantity (a chip, a typed number or the chat); a preset or suggested one is only a basis."""
    q = (b.get("fields") or {}).get("quantity") or {}
    return bool(q) and q.get("source") not in ("preset", "suggested")


def route_moq(P, route):
    """The minimum order the engine holds this route to (it sends smaller orders for review)."""
    rc, cap = P.rc, P.cap
    if route == "rigid":
        return int(((rc.get("rigid") or {}) if isinstance(rc.get("rigid"), dict) else {}).get("min_qty") or 0)
    moq = int(cap.get("min_qty") or 0)
    if route == "card":
        moq = max(moq, int(((rc.get("carton") or {}) if isinstance(rc.get("carton"), dict) else {}).get("min_qty") or 0))
    return moq


def quantity_chips(P, route=None):
    if getattr(P, "market", False):                    # 22 Dec (market): each chip at the lowest price among the factories
        outs = [quantity_chips(_as_row(P, r), route) for r in P.H.market.published(P.H.db)]
        made = [o for o in outs if o.get("chips")]
        if not made:
            return outs[0] if outs else None
        out = dict(made[0], moq=min((o["moq"] for o in made if o.get("moq")), default=None))
        out["chips"] = _merge_min(made, "landed_per_box", "chips")
        cus = [o["custom"] for o in made if o.get("custom")]
        out["custom"] = min(cus, key=lambda c: c["landed_per_box"]) if cus else None
        out["from"] = min(c["landed_per_box"] for c in out["chips"]) if out["chips"] else None
        return out
    return _quantity_chips(P, route)


def _quantity_chips(P, route=None):
    """Review's chips: 250 · 500 · 1,000 · 2,000 · 5,000 at or above the minimum (the minimum itself leads when it
    is not one of them), plus the brand's own number; each priced all-in per box from ONE pricing.quote call."""
    H, eff = P.H, P.eff
    moq = route_moq(P, route)
    picked = quantity_picked(P.b)
    cur = int(eff.get("quantity") or 1000)
    steps = [q for q in QTY_CHIPS if q >= moq]
    if moq > QTY_CHIPS[0] and moq not in QTY_CHIPS:
        steps = [moq] + steps
    custom = cur if picked and cur not in steps else None
    out = {"chips": [], "picked": picked, "current": cur if picked else None, "basis": cur, "custom": None,
           "moq": moq or None, "min": 10, "max": 1_000_000, "from": None}
    if H.spec.missing_for_quote(eff):
        return out
    sp = H.spec.pricing_spec(eff)
    sp.pop("quantity_breaks", None)
    try:
        qd = H.pricing.quote(sp, P.raw, P.meta, breaks=sorted(set(steps + ([custom] if custom else []))))
    except Exception:
        return out
    if not qd["can_make"]:
        return out
    by = {br["qty"]: br for br in qd["breaks"]}
    row = lambda q: {"qty": q, "landed_per_box": by[q]["landed_per_box"], "per_box": by[q]["per_box"],
                     "one_time_total": by[q]["one_time_total"], "order_value": by[q]["order_value"],
                     "total": round(by[q]["landed_per_box"] * q), "below_moq": bool(moq and q < moq),   # 22 Dec (user): the rounded price a box × quantity
                     "on": picked and q == cur}
    out["chips"] = [row(q) for q in steps if q in by]
    if custom and custom in by:
        out["custom"] = row(custom)
    if out["chips"]:
        out["from"] = min(c["landed_per_box"] for c in out["chips"])
    return out


def h_look(m, _body, H):
    row = H.get_brief(m[0])
    b = row["data"]
    groups, not_offered, P = look_groups(b, H)
    eff = P.eff
    q = quantity_block(P)
    return {"brief_id": row["id"], "maker": {"id": P.meta["id"], "name": P.meta["name"]},
            "base": P.base, "qty": eff.get("quantity"), "look": eff.get("print_look") or "none",
            "logo": (b.get("assets") or {}).get("logo"), "brand_colour": b.get("brand_colour"),
            "board_colour": eff.get("board_colour") or "kraft", "style": eff.get("style"),
            "groups": reasons.fill(groups, eff), "quantity": q, "not_offered": not_offered}


# ---------------------------------------------------------------- review

REVIEW = [
    ("Design", [("family", "L1", "Box family"), ("design", "L2", "Design"), ("style", "L2", "Box style"),
                ("usage", "L2", "Use")]),
    ("Size", [("inner_dims", "L3", "Inside size"), ("product_dims", "L3", "Product size"),
              ("items_per_box", "L2", "Items per box"), ("weight_band", "L2", "Packed weight")]),
    ("Board", [("material", "L3", "Made of"), ("carton_board", "L3", "Carton board"), ("ply", "L3", "Board"),
               ("strength", "L3", "Strength"),
               ("board_colour", "L3", "Board colour"), ("kraft_shade", "L3", "Kraft shade"),
               ("greyboard_mm", "L3", "Board thickness"), ("wrap", "L3", "Wrap"), ("closure", "L3", "Closure"),
               ("insert", "L3", "Insert")]),
    ("Look & order", [("print_look", "L4", "Print"), ("pantone", "L4", "Brand colour"),
                      ("print_sides", "L4", "Print sides"), ("finish", "L4", "Finish"),
                      ("extras", "L4", "Special touches"), ("features", "L4", "Extras"),
                      ("quantity", "review", "Quantity"), ("design_status", "L4", "New or reorder")]),
]
OPTIONAL = [("artwork", "Artwork"), ("sample", "Sample"), ("needed_in_days", "Needed in"), ("pincode", "Deliver to")]
SOURCE = {"user": "user", "chat": "chat", "rules": "chat", "image": "chat", "preset": "preset"}


def _cm(d, unit=None):
    import spec as _spec
    return _spec.size_text(d, unit)


def _row_text(H, k, v, eff):
    if k == "material":                               # one Made-of value: "Mono carton" / "Mono carton on flute"
        return "Mono carton on flute" if v == "carton" and eff.get("backing") == "flute" else H.spec.describe(k, v)
    if k == "carton_board":                           # "300 GSM grey-back duplex"
        return f"{eff.get('carton_gsm') or ''} GSM {_lower1(H.spec.describe(k, v))}".strip()
    if k in ("inner_dims", "product_dims"):
        return _cm(v, eff.get("size_unit"))
    if k == "ply":                                    # one Board row: "3-ply E"
        return f"{v}-ply {eff.get('flute') or ''}".strip()
    if k == "print_look":                             # one Print row: "Logo, 1 colour" / "Full colour" / "No print"
        if v == "logo":
            n = int(eff.get("print_colours") or 1)
            return f"Logo, {n} colour{'s' if n > 1 else ''}"
        return {"full": "Full colour", "none": "No print"}.get(v, H.spec.describe(k, v))
    if k == "design":
        return re.sub(r"\s*\(FEFCO[^)]*\)", "", H.spec.describe(k, v))
    if k == "flute":
        return f"{v}-flute"
    if k == "quantity":
        return f"{v:,} boxes"
    if k == "print_colours":
        return H.spec.describe(k, v)
    return H.spec.describe(k, v)


# Review as three lines (decided after a research + debate round, 2026-12-05): BOX (design + size), BOARD,
# LOOK & ORDER; the values flow with joining words and short prefixes so each reads on its own.
LINES = [("box", "Box", ("Design", "Size")), ("board", "Board", ("Board",)), ("look", "Look & order", ("Look & order",))]
USE_PHRASE = {"courier": "sent by courier", "gift": "as a gift", "retail": "for the shelf", "bulk": "bulk shipping"}
COLOUR_PHRASE = {"kraft": "brown kraft", "white": "white top"}
PROD_KEYS = {"design": "design", "family": "design", "style": "design", "inner_dims": "size", "product_dims": "product_dims",
             "items_per_box": "items_per_box", "product_name": None, "usage": None,
             "weight_band": "weight_band"}
BOX_WHERE = {"family": ("L2", "family"), "design": ("L2", "design"), "style": ("L2", "design"), "usage": ("L2", "usage"),
             "product_name": ("L2", None), "items_per_box": ("L2", None), "weight_band": ("L3", "weight_band"),
             "inner_dims": ("L3", "size"), "product_dims": ("L3", "size"), "quantity": ("review", "quantity"),
             "ply": ("L3", "ply"), "strength": ("L3", "strength"), "board_colour": ("L3", "board_colour"),
             "kraft_shade": ("L3", "board_colour"),
             "material": ("L3", "material"), "backing": ("L3", "backing"), "carton_board": ("L3", "carton_board"),
             "carton_gsm": ("L3", "carton_gsm"), "greyboard_mm": ("L3", "greyboard_mm"), "wrap": ("L3", "wrap"),
             "closure": ("L3", "closure"), "insert": ("L3", "insert")}
RIGID_KEYS = ("greyboard_mm", "wrap", "closure", "insert")
RIGID_COURIER = "Ships assembled, in an outer carton by courier"


def where(k, product):
    """(level, focus) a Review value jumps to: the step that shows its control on this path."""
    if product and k in PROD_KEYS:
        return "P", PROD_KEYS[k]
    return BOX_WHERE.get(k, ("L4", k))


def _lower1(t):
    return t[:1].lower() + t[1:] if t else t


def phrase(k, v, text):
    """The value as it reads inside its line: '11.5 × 11.5 × 12.5 cm inside', 'printed outside', 'no finish'."""
    if k == "inner_dims":
        return f"{text} inside"
    if k == "product_dims":
        return f"product {text}"
    if k == "items_per_box":
        return f"{v} per box"
    if k == "weight_band":
        return f"{_lower1(text)} packed"
    if k == "usage":
        return USE_PHRASE.get(v, _lower1(text))
    if k == "product_name":
        return f"for {_lower1(text)}"
    if k == "strength":
        return text if "GSM" in text else f"{_lower1(text)} grade"
    if k == "board_colour":
        return COLOUR_PHRASE.get(v, _lower1(text))
    if k == "kraft_shade":
        return f"{_lower1(text)} kraft"
    if k == "pantone":
        return "exact brand colour"
    if k == "print_sides":
        return "printed outside" if v == "outside" else "printed outside and inside"
    if k == "finish":
        return _lower1(text)
    if k == "features":
        return "no cut-outs" if not v else _lower1(text)
    if k == "design_status":
        return _lower1(text)
    return text


BOX_ORDER = ["family", "style", "design", "product_name", "items_per_box", "usage", "inner_dims", "product_dims", "weight_band"]
OPT_PHRASE = {"needed_in_days": "needed in {}", "pincode": "deliver to {}"}


def h_review(m, _body, H):
    row = H.get_brief(m[0])
    b = row["data"]
    spec = H.spec
    eff, _ = spec.effective(b)
    f = b.get("fields") or {}
    uc = b.get("usecase")
    look = eff.get("print_look") or "none"
    hide = set()
    if eff.get("design"):
        hide |= {"style", "family"}                   # the design names the box
    if not (f.get("product_dims")):
        hide |= {"product_dims", "items_per_box"}
    if look != "logo":
        hide.add("print_colours")
    if look == "none":
        hide |= {"print_sides", "finish", "extras"}
    if not eff.get("extras"):
        hide.add("extras")
    if not eff.get("pantone") or (eff.get("print_look") or "none") == "none":
        hide.add("pantone")
    try:
        rc = H.rate_card(b) if b.get("maker_id") or H.market.is_market(b) else None
    except Exception:
        rc = None
    finishes = [x for x in (((rc or {}).get("capability") or {}).get("finishes") or []) if x != "none"]
    if (eff.get("finish") or "none") == "none" and not (look != "none" and finishes):
        hide.add("finish")                            # "no finish" shows only where the factory offers one
    if eff.get("design_status") == "new" and (f.get("design_status") or {}).get("source") != "user":
        hide.add("design_status")                     # always "new" on a first brief
    try:                                              # made of: the route the engine prices (derived when unset)
        ns = H.pricing.norm_spec(spec.pricing_spec(eff), rc) if eff.get("style") else {}
    except Exception:
        ns = {}
    route = ns.get("route")
    if route:
        eff = {**eff, **{k: ns.get(k) for k in ("material", "backing", "carton_board", "carton_gsm") if ns.get(k)}}
    rparts = {}
    if route == "rigid":                              # BOARD: Rigid · 2 mm greyboard · printed art wrap, matte lam · magnet
        eff = {**eff, **{k: ns.get(k) for k in RIGID_KEYS + ("design",)}}
        rparts = spec.rigid_parts(ns)
        hide |= {"ply", "strength", "board_colour", "carton_board", "finish"}   # the finish reads in the wrap
        hide |= {k for k in RIGID_KEYS if not rparts.get(k)}
    else:
        hide |= set(RIGID_KEYS) - {"insert"}
        hide.add("insert")                            # (inserts are not offered in the folded brand flows)
    if route == "card":
        hide |= {"ply", "strength", "board_colour"}
    elif route != "rigid":
        hide.add("carton_board")
    if route in (None, "corrugated") and not f.get("material"):
        hide.add("material")
    if ns.get("kraft_shade"):                         # a stocked shade other than natural reads "golden kraft"
        hide.add("board_colour")
    else:
        hide.add("kraft_shade")
    product = bool(uc and uc.get("id"))
    pname = (f.get("product_name") or {}).get("value")
    cards, assumed = [], 0
    for title, keys in REVIEW:
        rows = []
        if title == "Design" and pname:               # what the box is packed for (the brand's own words)
            lvl, fo = where("product_name", product)
            src = SOURCE.get((f.get("product_name") or {}).get("source"), "suggested")
            rows.append({"key": "product_name", "label": "Product", "value": pname, "text": str(pname),
                         "phrase": phrase("product_name", pname, str(pname)), "source": src, "tag": None,
                         "reason": None, "level": lvl, "focus": fo})
        for k, lvl, label in keys:
            v = eff.get(k)
            if k == "finish" and k not in hide and not v:
                v = "none"
            if k in hide or v is None or v == "":
                continue
            src_raw = (f.get(k) or {}).get("source")
            if k in ("style", "family") and eff.get("design") and (f.get("design") or {}).get("source"):
                src_raw = f["design"]["source"]
            if k == "material" and route == "rigid" and not src_raw:     # a rigid box picked: Rigid is theirs too
                src_raw = (f.get("design") or {}).get("source")
            src = SOURCE.get(src_raw, "suggested")
            if k == "ply":                            # Board = ply + flute: the brand's only if it set both
                both = all((f.get(x) or {}).get("source") in reasons.OWN for x in ("ply", "flute"))
                src = "user" if both else ("suggested" if src in ("user", "chat") else src)
            if src in ("suggested", "preset"):
                assumed += 1
            text = rparts[k] if k in rparts and rparts[k] else _row_text(H, k, v, eff)
            if k == "strength" and H.rate_card(b):          # grades are named by their papers
                # the whole layup at the brief's ply; the Board row before it already says "5-ply BC"
                text = H.pricing.grade_label(H.rate_card(b), v, eff.get("ply") or 3).split(" · ", 1)[-1] \
                    if (eff.get("ply") or 3) > 3 else H.pricing.grade_label(H.rate_card(b), v)
            if k == "features" and not v:
                text = "None"
            tag = reason = None
            if src in ("suggested", "preset"):        # one tag per row we filled in; the brand's own rows have none
                if k == "quantity":                   # the chips on Review carry it; no quantity is recommended
                    tag = None
                elif k == "inner_dims":
                    tag = "typical"
                elif k == "ply":
                    tag, reason = "rec", reasons.board_reason(eff, f) or reasons.ply_reason(eff)
                else:
                    tag = reasons.field_tag(k, eff, f, uc) or "rec"
                    reason = reasons.field_reason(k, v, eff, f, uc)
            lvl, fo = where(k, product)
            rows.append({"key": k, "label": label, "value": v, "text": text, "phrase": phrase(k, v, text),
                         "source": src, "tag": tag, "reason": reason, "level": lvl, "focus": fo})
        if title == "Design" and len(rows) > 1 and rows[0]["key"] == "product_name":
            rows.insert(0, rows.pop(1))               # the box name leads its line
        if rows:
            cards.append({"title": title, "level": rows[0]["level"], "rows": rows})
    optional = []
    for k, label in OPTIONAL:
        v = (f.get(k) or {}).get("value")
        o = {"key": k, "label": label, "value": v, "text": spec.describe(k, v) if v is not None else None}
        if v not in (None, ""):
            o["phrase"] = OPT_PHRASE[k].format(o["text"]) if k in OPT_PHRASE else _lower1(o["text"])
        if k in spec.ENUMS:
            o["options"] = [{"value": a, "label": t} for a, t in spec.ENUMS[k].items()]
        optional.append(o)
    by_title = {c["title"]: c for c in cards}
    lines = [{"key": key, "label": label, "rows": [r for t in titles for r in (by_title.get(t) or {}).get("rows", [])]}
             for key, label, titles in LINES]
    lines = [ln for ln in lines if ln["rows"]]
    for ln in lines:                                  # BOX reads: name · for <product>, n per box · use · size · weight
        if ln["key"] == "box":
            rows = sorted(ln["rows"], key=lambda r: BOX_ORDER.index(r["key"]) if r["key"] in BOX_ORDER else len(BOX_ORDER))
            pn = next((r for r in rows if r["key"] == "product_name"), None)
            ip = next((r for r in rows if r["key"] == "items_per_box"), None)
            if pn and ip:                             # one value: "for candles in glass jars, 200 ml, 1 per box"
                rows[rows.index(pn)] = {**ip, "phrase": f"{pn['phrase']}, {ip['phrase']}",
                                        "text": f"{pn['text']}, {ip['text']} per box"}
                rows.remove(ip)
            ln["rows"] = rows
    est = H.estimate(eff, b.get("maker_id"))
    view = H.brief_view(row, with_messages=False)
    maker = view.get("maker") or {}
    unmet, by_text = [], {}
    for u in b.get("unmet") or []:                      # one line per thing the brand said
        if u.get("undone"):
            continue
        key = (u.get("verbatim") or u["text"]).strip().lower()
        if key not in by_text:
            by_text[key] = {**u, "tags": []}
            unmet.append(by_text[key])
        if u["tag"] not in by_text[key]["tags"]:
            by_text[key]["tags"].append(u["tag"])
    mrow = H.db.maker_get(b["maker_id"]) if b.get("maker_id") else None
    shipper = H.shipper_offer(eff, mrow) if mrow and est.get("can_make") else None
    if route == "rigid" and eff.get("usage") in (None, "courier"):   # rigid ships assembled (RIGID_SPEC §4)
        shipper = {"note": RIGID_COURIER, "options": [], "n": 0}
    qty = None
    if b.get("maker_id") or H.market.is_market(b):
        try:
            qty = quantity_chips(Pricer(b, H), route)
        except Exception:
            qty = None
    return {"brief_id": row["id"], "maker": maker, "cards": cards, "lines": lines, "assumed": assumed, "quantity": qty,
            "market": {"makers": H.market.makers_count(H.db)} if H.market.is_market(b) else None,
            "pincode": (f.get("pincode") or {}).get("value"), "freight_offered": bool(est.get("freight_offered")),
            "shipper": shipper, "needed_in_days": eff.get("needed_in_days"),
            "board_text": spec.rigid_text(ns) if route == "rigid" else None,
            "recommended": any(r["tag"] == "rec" for c in cards for r in c["rows"]), "optional": optional,
            "unmet": unmet, "estimate": est, "missing": spec.missing_for_quote(eff),
            "submitted": bool(b.get("submitted")), "changed_since_submit": view.get("changed_since_submit"),
            "quotes": view.get("quotes") or [], "status": row["status"], "contact": contact_view(H.db, row["id"]),
            "whatsapp": H.whatsapp_for(row["id"]) if b.get("submitted") and b.get("maker_id") else None}


def contact_view(db, brief_id):
    """The latest name and phone given on Send for this brief, the phone masked to its last 4 digits (brief links
    are bearer links, so the full number never goes back to the browser). None before the first Send."""
    try:
        cs = db.contacts_for_brief(brief_id)
    except Exception:
        return None
    if not cs:
        return None
    c = cs[-1]
    return {"name": c["name"], "phone_end": str(c["phone"] or "")[-4:]}


ROUTES = [
    ("GET", r"/api/briefs/([\w-]+)/look", h_look),
    ("GET", r"/api/briefs/([\w-]+)/review", h_review),
]

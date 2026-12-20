"""L3 Board step: strength cards (ply + flute + grade bundles), board colour and fine-tune chips,
each priced by a trial on the factory in scope, with indicative strength meters.

Only boards this factory makes are offered (a trial price of None hides the option). Meter numbers are
indicative (pricing.board_metrics); the factory confirms. Never imports server.py; uses the H namespace.
"""
import re
import copy

import reasons
import usecases

ROUTES = []

GRADE_LABEL = {"standard": "Standard", "medium": "Medium", "heavy": "Heavy-duty", "extra_heavy": "Extra heavy-duty"}
COLOUR_LABEL = {"kraft": "Kraft", "white": "White-top"}
COLOUR_DESC = {"kraft": "Natural brown", "white": "Brighter print"}
SHADE_LABEL = {"natural": "Kraft · natural brown", "golden": "Kraft · golden", "black": "Kraft · black", "coloured": "Kraft · coloured"}   # 20 Dec (K1)    # kraft split by shade, when stocked
SHADE_DESC = {"natural": "Darker brown", "golden": "Lighter, yellower", "black": "Black outside", "coloured": "Red, blue or another colour: say which"}
PRINT_TEXT = {"crisp": "Crisp print", "good": "Good for logos", "bold": "Bold logos only"}
FALLBACK_QTY = 1000
WALL = {3: "Single wall", 5: "Double wall", 7: "Triple wall", 9: "Quad wall"}
FLUTE_LABEL = {"F": "F", "E": "E", "B": "B", "C": "C", "A": "A", "EB": "EB", "BC": "BC"}
FLUTE_HINT = {"F": "thinnest, smoothest print", "E": "thin, prints crisp", "B": "all-rounder, good for logos",
              "C": "thicker, more cushioning", "A": "thickest, most cushioning", "EB": "smooth outside, strong double wall",
              "BC": "strongest, thickest double wall"}


def _route(method, rx):
    def deco(fn):
        ROUTES.append((method, rx, fn))
        return fn
    return deco


def _base(b, H):
    """The brief to price trials on: the shell guarantees a design and size, but fill the gaps so a price shows."""
    b0, notes = copy.deepcopy(b), []
    eff, _ = H.spec.effective(b0)
    fill = {}
    if not eff.get("inner_dims"):
        fam = H.designs.FAMILIES.get(eff.get("family") or "") or {}
        fill["inner_dims"] = fam.get("dims") or H.pricing.SPEC_DEFAULTS["inner_dims"]
    if not eff.get("quantity"):
        fill["quantity"] = FALLBACK_QTY
    if not eff.get("print_look") and not eff.get("print_method"):
        fill["print_look"] = "none"
    if not eff.get("style"):
        fill["style"] = "mailer"
    if fill:
        H.spec.set_fields(b0, fill, "suggested")
    return b0, notes


def _price(b0, H, updates):
    """All-in ₹/box of b0 with these field changes, from the factory in scope; None if it can't make it."""
    b2 = copy.deepcopy(b0)
    try:
        H.apply_set(b2, updates)
    except H.ApiError:
        return None
    eff, _ = H.spec.effective(b2)
    return H.cheapest(eff, b0.get("maker_id"))


def _recommended(b0, H):
    """What the rules would pick for ply, flute and strength if the brand had set none of them. On the product
    path that is the product's own board (usecases.board), the same one "Your box" set."""
    uc = b0.get("usecase") or {}
    e = usecases.get(uc.get("id"))
    if e:
        eff, _ = H.spec.effective(b0)
        kg = usecases.total_weight_g(e, uc.get("answers")) / 1000
        ply, flute, strength = usecases.board(e, eff.get("design"), kg, eff.get("fragility") or e["fragility"])
        return {"ply": ply, "flute": flute, "strength": strength}, {}
    v = H.spec.values(b0)
    d = H.designs.get(v.get("design"))
    if d:
        v["style"], v["family"] = d["base"], d["family"]
    for k in ("ply", "flute", "strength"):
        v.pop(k, None)
    sug = H.spec.suggest(v)
    return {k: sug[k][0] for k in ("ply", "flute", "strength") if k in sug}, {k: sug[k][1] for k in sug}


def _board(H, rc, eff, ply, flute, strength, colour):
    s = H.pricing.norm_spec({**H.spec.pricing_spec(eff), "ply": ply, "flute": flute, "strength": strength,
                             "board_colour": colour})
    board = H.pricing.board_build(s, rc)
    geo = H.dieline.generate(s["style"], s["inner_dims"], s["flute"],
                             H.pricing.ply_caliper(s["ply"]), s["features"], s["form"])
    geo = H.pricing.apply_design(geo, s)
    return s, board, geo


CARTON_DESC = {"gd2": "Grey inside, budget", "wb": "White inside", "fbb": "Bright white, premium",
               "sbs": "Smoothest, finest print", "kraft": "Natural brown",
               "art": "Coated, glossy print"}
BACKING_DESC = {"card": "Thin printed card", "flute": "Card on E-flute"}
MATERIAL_DESC = {"corrugated": "Fluted board", "carton": "Printed card box", "rigid": "Hard gift box"}


def made_of(b0, H, rc, eff, base):
    """The "Made of" row (Corrugated / Mono carton / Rigid soon), the mono carton's Backing row (Card only / On
    flute) and, for card, its Board and Thickness rows. Each option priced on this factory; the recommended one
    from rules (spec.suggest over the factory's routes), never the AI."""
    P, spec = H.pricing, H.spec
    cur = P.norm_spec(spec.pricing_spec(eff), rc)
    d = H.designs.get(eff.get("design"))
    d_alt = d                                     # a rigid design is offered as Corrugated / Mono carton via its twin
    if d and H.designs.rigid_only(d):
        swaps = [H.material_swap(d["code"], m, rc) for m in ("corrugated", "carton")]
        d_alt = H.designs.get(next((c for c in swaps if c), None))
    allowed = H.designs.materials_of(d_alt) if d_alt else ([] if d else list(H.designs.DEFAULT_MATERIALS))
    routes = [r for r in P.routes_offered(rc) if r in allowed]
    fams = [m for m in ("corrugated", "carton") if any(P.MATERIAL_OF[r][0] == m for r in routes)]
    v = {k: x for k, x in spec.values(b0).items() if k not in ("material", "backing")}
    if d:
        v["style"], v["family"] = d["base"], d["family"]
    sug = spec.suggest(v, b0.get("maker_prints_by_type") or b0.get("maker_prints"), P.routes_offered(rc))
    rec_mat = (sug.get("material") or (None,))[0] or ("carton" if cur["route"] == "litholam" and not
                                                       (b0.get("fields") or {}).get("material") else None)
    if rec_mat is None:
        rec_mat = "carton" if (sug.get("print_method") or (None,))[0] == "offset" and "carton" in fams else "corrugated"
    own = lambda k: ((b0.get("fields") or {}).get(k) or {}).get("source") in ("user", "chat", "rules", "image", "photo")
    prices = {}
    opts = []
    for m in fams:
        p = base if m == cur["material"] else _price(b0, H, {"material": m})
        prices[m] = p
        if p is None:
            continue
        o = {"value": m, "label": P.MATERIAL_LABEL[m], "desc": MATERIAL_DESC[m], "price": p, "set": {"material": m},
             "current": m == cur["material"], "delta": round(p - base, 2) if base is not None else None,
             "recommended": m == rec_mat}
        if o["recommended"]:
            o["reason"] = reasons.material_reason({**eff, "material": m, "backing": None if m != cur["material"]
                                                     else cur.get("backing")}, m)
        opts.append(o)
    if "rigid" in P.routes_offered(rc):            # a real option where rigid is made (RIGID_SPEC §4)
        is_rigid = cur["route"] == "rigid"
        p = base if is_rigid else (_price(b0, H, {"material": "rigid"})
                                   if not d or H.material_swap(d["code"], "rigid", rc) else None)
        if p is not None:
            twin = None if is_rigid or not d else H.designs.get(H.material_swap(d["code"], "rigid", rc))
            opts.append({"value": "rigid", "label": P.MATERIAL_LABEL["rigid"], "desc": MATERIAL_DESC["rigid"],
                         "price": p, "set": {"material": "rigid"}, "current": is_rigid,
                         "delta": round(p - base, 2) if base is not None else None, "recommended": False,
                         "twin": twin["code"] if twin else None, "twin_name": twin["name"] if twin else None})
            if is_rigid:                           # the brand's pick (or a rigid box): never our recommendation
                for o in opts:
                    o["recommended"] = False
                    o.pop("reason", None)
    # 16 Dec (BRAND_MATRIX A1): only the box types this factory makes; no "Rigid · Soon"
    real = [o for o in opts if not o.get("soon")]
    out = {"options": opts, "single": real[0]["label"] if len(real) == 1 else None, "current": cur["material"]}
    if cur["material"] == "carton":
        bks = [bk for bk, r in (("card", "card"), ("flute", "litholam")) if r in routes]
        vb = {k: x for k, x in spec.values(b0).items() if k != "backing"}
        if d:
            vb["style"], vb["family"] = d["base"], d["family"]
        rec_bk = (spec.suggest({**vb, "material": "carton"}, b0.get("maker_prints_by_type") or b0.get("maker_prints"), P.routes_offered(rc))
                  .get("backing") or (cur.get("backing"),))[0]
        bo = []
        for bk in bks:
            p = base if bk == cur.get("backing") else _price(b0, H, {"material": "carton", "backing": bk})
            if p is None:
                continue
            o = {"value": bk, "label": "Card only" if bk == "card" else "On flute", "desc": BACKING_DESC[bk],
                 "price": p, "set": {"material": "carton", "backing": bk}, "current": bk == cur.get("backing"),
                 "delta": round(p - base, 2) if base is not None else None, "recommended": bk == rec_bk}
            if o["recommended"]:
                o["reason"] = reasons.backing_reason(eff, bk)
            bo.append(o)
        out["backing"] = bo
        out["backing_single"] = bo[0]["label"] if len(bo) == 1 else None
    if cur["route"] in ("card", "litholam"):          # 16 Dec (M3): an on-flute carton's printed sheet is a carton board too
        boards = P.carton_boards(rc)
        default_board = boards[0] if boards else None
        bopts = []
        for k in boards:
            p = base if k == cur["carton_board"] else _price(b0, H, {"carton_board": k})
            if p is None:
                continue
            # 20 Dec (PINS_AND_PAPERS C1): the board's trade code (GD2, GT, GC1 / GC2, GZ) stays on the factory side
            o = {"value": k, "label": re.sub(r" \((GD2|GT|GC1 / GC2|GZ)\)$", "", rc["carton"]["boards"][k].get("label") or k), "desc": CARTON_DESC.get(k, ""),
                 "price": p, "set": {"carton_board": k}, "current": k == cur["carton_board"],
                 "delta": round(p - base, 2) if base is not None else None,
                 "recommended": k == default_board and not own("carton_board")}
            if o["recommended"]:
                o["reason"] = reasons.carton_board_reason(k)
            bopts.append(o)
        gsms = sorted(rc["carton"]["boards"][cur["carton_board"]].get("gsm") or [])
        rec_g = P.carton_gsm_default(gsms, cur["inner_dims"])
        gopts = []
        for g in gsms:
            p = base if g == cur["carton_gsm"] else _price(b0, H, {"carton_gsm": g})
            if p is None:
                continue
            cal = P.carton_caliper({**cur, "carton_gsm": g}, rc)
            o = {"value": g, "label": f"{g} GSM", "desc": f"{cal:g} mm", "price": p, "set": {"carton_gsm": g},
                 "current": g == cur["carton_gsm"], "delta": round(p - base, 2) if base is not None else None,
                 "recommended": g == rec_g and not own("carton_gsm")}
            if o["recommended"]:
                o["reason"] = reasons.carton_gsm_reason(eff, g)
            gopts.append(o)
        out["carton"] = {"boards": bopts, "gsm": gopts, "board": cur["carton_board"], "gsm_now": cur["carton_gsm"],
                         "caliper_mm": P.carton_caliper(cur, rc)}
        if eff.get("usage") == "courier" and cur["route"] == "card":
            out["note"] = "Needs an outer shipper by courier"
    return out, cur


RIGID_ROW = {"board_kind": "Board", "greyboard_mm": "Board thickness", "wrap": "Wrap", "inside_wrap": "Inside",
             "closure": "Closure", "insert": "Insert"}
WRAP_CHIP = {"art": ("Printed", "Art paper, full colour"), "kraft": ("Kraft", "Natural brown paper"),
             "texture": ("Textured", "Linen feel, takes foil"), "velvet": ("Velvet", "Soft-touch fabric"),
             "speciality": ("Coloured paper", "Rich unprinted colour, takes foil"),
             "leather": ("Leather-feel", "Faux leather or cloth, takes foil")}
BOARD_CHIP = {"greyboard": ("Standard", "Greyboard"), "kappa": ("Premium", "Kappa board, flatter and stiffer")}
INSIDE_CHIP = {"none": ("Plain", "Board edge turned in"), "paper": ("Lined", "Paper lining inside"),
               "gold": ("Gold", "Gold paper inside")}
CLOSURE_CHIP = {"none": ("None", "Lid lifts off"), "magnet": ("Magnet", "Hidden magnets in the flap"),
                "ribbon": ("Ribbon", "Ribbon pull or tie"), "handles": ("Rope handles", "A pair of rope handles")}
INSERT_CHIP = {"none": ("None", "Empty box"), "eva": ("EVA", "Cut-out foam, snug fit"), "foam": ("Foam", "Soft cushion"),
               "paperboard": ("Paperboard", "Card holder, keeps items apart"), "satin": ("Satin", "Satin lining"), "velvet": ("Velvet", "Velvet lining")}


DEFAULT_OF = {"board_kind": "greyboard", "inside_wrap": "none"}     # left off a normalised spec when default


def rigid_rows(b0, H, rc, eff, cur, base, offered):
    """The rigid board rows on Board (step 3): thickness, wrap, closure (valid for this design) and insert, each
    option priced by a trial on this factory's rigid route, the rules' pick tagged ★ Recommended with a 2-3 word
    reason (reasons.rigid_picks). Options the factory can't make here (price None) are left out."""
    f = b0.get("fields") or {}
    own = lambda k: (f.get(k) or {}).get("source") in reasons.OWN        # noqa: E731
    picks = reasons.rigid_picks({**eff, "design": cur.get("design"), "inner_dims": cur.get("inner_dims")}, f, offered)
    design = cur.get("design")
    flap = design in H.pricing.RIGID_FLAP          # the book and collapsible boxes: the magnet is fixed
    values = {"greyboard_mm": offered["greyboard"], "wrap": offered["wraps"],
              "closure": ([c for c in offered["closures"] if c in ("magnet", "magnet_ribbon")] if flap and "magnet" in
                          offered["closures"] else [c for c in offered["closures"] if c not in ("magnet", "magnet_ribbon")]),
              "insert": offered["inserts"]}
    rows = []
    for k, vals in values.items():
        opts = []
        for v in vals:
            now = cur.get(k) == v or (k == "greyboard_mm" and float(cur.get(k) or 0) == float(v)) \
                or (k in DEFAULT_OF and not cur.get(k) and v == DEFAULT_OF[k])
            p = base if now else _price(b0, H, {k: v})
            if p is None:
                continue
            if k == "greyboard_mm":
                lab, desc = f"{float(v):g} mm", {1.5: "Light, small boxes", 2.0: "Standard", 2.5: "Stiffer",
                                                 3.0: "Heavy, large boxes"}.get(float(v), "")
            else:
                lab, desc = {"wrap": WRAP_CHIP, "closure": CLOSURE_CHIP, "insert": INSERT_CHIP, "board_kind": BOARD_CHIP,
                             "inside_wrap": INSIDE_CHIP}[k].get(v, (v, ""))
            pv, why = picks.get(k, (None, None))
            rec = pv is not None and (float(v) == float(pv) if k == "greyboard_mm" else v == pv)
            o = {"value": v, "label": lab, "desc": desc, "price": p, "set": {k: v}, "current": now,
                 "delta": round(p - base, 2) if base is not None else None, "recommended": rec}
            if rec and why and not own(k):
                o["reason"] = why
            opts.append(o)
        if opts:                                   # the book box's magnet is fixed: one chip, shown as a fact
            rows.append({"key": k, "label": RIGID_ROW[k], "options": opts, "fixed": len(opts) == 1})
    # 17 Dec (RIGID_WRAPS W5, M1): the wrap's GSM when it's kept in more than one; magnet pairs on a magnet box
    gs = H.pricing.wrap_gsms(rc, cur.get("wrap") or "art")
    extra = []
    if len(gs) > 1:
        extra.append(("wrap_gsm", "Wrap GSM", gs, cur.get("wrap_gsm") or gs[0], lambda v: (f"{v:g} GSM", "Lightest" if v == gs[0] else "")))
    mp = H.pricing.magnet_designs([design]).get(design) if (cur.get("closure") in ("magnet", "magnet_ribbon")) else None
    if mp:
        extra.append(("magnet_pairs", "Magnet pairs", list(range(1, 7)), cur.get("magnet_pairs") or mp,
                      lambda v, mp=mp: (f"{v} pair{'s' if v > 1 else ''}", "Standard" if v == mp else "")))
    for k, label, vals, now_v, labf in extra:
        opts = []
        for v in vals:
            now = v == now_v
            p = base if now else _price(b0, H, {k: v})
            if p is None:
                continue
            lab, desc = labf(v)
            opts.append({"value": v, "label": lab, "desc": desc, "price": p, "set": {k: v}, "current": now,
                         "delta": round(p - base, 2) if base is not None else None, "recommended": False})
        if len(opts) > 1:                          # next to the row it belongs to
            after = {"wrap_gsm": "wrap", "magnet_pairs": "closure"}[k]
            at = next((i + 1 for i, r in enumerate(rows) if r["key"] == after), len(rows))
            rows.insert(at, {"key": k, "label": label, "options": opts, "fixed": False})
    return rows, {k: v[0] for k, v in picks.items()}


def board_view(b, H):
    rc = H.rate_card(b)
    if rc is None:
        raise H.ApiError(400, "Pick a factory first: the board options come from its rate card")
    P = H.pricing
    b0, notes = _base(b, H)
    eff, _ = H.spec.effective(b0)
    style = eff.get("style") or "mailer"
    kg_set = H.spec.weight_kg(eff.get("weight_band"))
    kg = kg_set or 1.0
    need = P.STACK_NEED.get(eff.get("stacking") or "none", 3)
    # the load the board must hold, from what the brand told us (founder, 7 Dec: picks follow their details):
    # fragile items and courier handling get a margin over the bare weight
    margin = 1.5 if eff.get("fragility") == "high" else 1.25 if eff.get("usage") == "courier" else 1.0
    want_kg = kg * margin
    colour = eff.get("board_colour") or "kraft"
    cur_s = P.norm_spec(H.spec.pricing_spec(eff))
    cur = (cur_s["ply"], cur_s["flute"], cur_s["strength"])
    base = H.cheapest(eff, b.get("maker_id"))
    opts = P.board_options(rc, style)
    mo, mcur = made_of(b0, H, rc, eff, base)
    litholam = mcur["route"] == "litholam"         # 16 Dec (L1): the route, never the print method (corrugated offset prints on the board)
    if mcur["route"] == "rigid":                  # rigid: board, wrap, closure and insert rows; no corrugated cards
        cur_r = {k: mcur.get(k) for k in ("greyboard_mm", "wrap", "closure", "insert", "board_kind", "inside_wrap", "wrap_gsm", "magnet_pairs")}
        offered = {"greyboard": [float(k) for k in P.greyboards_offered(rc)], "wraps": P.wraps_offered(rc),
                   "closures": ["none"] + P.rigid_closures(rc), "inserts": ["none"] + P.rigid_inserts(rc),
                   "kappa": P.kappa_offered(rc), "inside": P.rigid_inside_offered(rc)}
        rows, rec = rigid_rows(b0, H, rc, eff, mcur, base, offered)
        return {"made_of": mo, "ladder": [], "colour": [], "finetune": {"plies": [], "flutes": [], "grades": []},
                "board": {"material": "rigid", **cur_r}, "current": {"material": "rigid", **cur_r},
                "rigid": {**offered, "rows": rows, "design": mcur.get("design"), "twin_of": mcur.get("twin_of"),
                          "text": H.spec.rigid_text(mcur)},
                "recommend": rec, "product_kg": kg, "product_kg_set": bool(kg_set), "stack_need": need, "price": base,
                "litholam": False, "notes": notes, "moq": (rc.get("rigid") or {}).get("min_qty") or 0}
    if mcur["route"] == "card":                   # a card carton: no corrugated cards (ply, strength, colour, flute)
        return {"made_of": mo, "ladder": [], "colour": [], "finetune": {"plies": [], "flutes": [], "grades": []},
                "board": {"material": "carton", "carton_board": mcur["carton_board"], "carton_gsm": mcur["carton_gsm"]},
                "recommend": {}, "product_kg": kg, "product_kg_set": bool(kg_set), "stack_need": need, "price": base,
                "current": {"material": "carton", "backing": "card", "carton_board": mcur["carton_board"],
                            "carton_gsm": mcur["carton_gsm"]},
                "litholam": False, "notes": notes, "moq": max((rc.get("capability") or {}).get("min_qty") or 0,
                                                              (rc.get("carton") or {}).get("min_qty") or 0)}

    def card(rid, label, ply, flute, strength, price):
        s, board, geo = _board(H, rc, eff, ply, flute, strength, colour)
        m = P.board_metrics(board, geo, kg)
        return {"id": rid, "label": label, "ply": ply, "flute": flute, "strength": strength,
                "grade": P.grade_label(rc, strength, ply), "price": price,
                "delta": round(price - base, 2) if price is not None and base is not None else None,
                "recommended": False, "current": (ply, flute, strength) == cur,
                "layers": P.board_layers(board), "caliper_mm": m["caliper_mm"],
                "outer_mm": geo["outer_mm"], "weight_g": round(geo["net_m2"] * board["kg_m2"] * 1000),
                "metrics": {"holds_kg": m["holds_kg"], "stacks": m["stacks"], "burst": m["burst"], "ect": m["ect"],
                            "bct_kg": m["bct_kg"], "print": "crisp" if litholam else m["print"],
                            "print_text": "Always crisp (printed top sheet)" if litholam else
                            PRINT_TEXT[m["print"]] + (", brighter colours" if m["brighter"] else "")}}

    ladder = []
    for r in P.board_ladder(rc, style):
        key = (r["ply"], r["flute"], r["strength"])
        price = base if key == cur else _price(b0, H, {"ply": r["ply"], "flute": r["flute"], "strength": r["strength"]})
        if price is not None:
            ladder.append(card(r["id"], r["label"], *key, price))
    if base is not None and not any(c["current"] for c in ladder):       # the current board always has a card
        extra = card("current", "", *cur, base)
        ladder.append(extra)
        ladder.sort(key=lambda c: (c["metrics"]["holds_kg"], c["metrics"]["stacks"], c["price"]))
        i = ladder.index(extra)                  # named after the card below it: "Strong+" sits between Strong and Heavy
        extra["label"] = ladder[i - 1]["label"] + "+" if i else "Lighter"
    user_board = any((b.get("fields") or {}).get(k, {}).get("source") == "user" for k in ("ply", "flute", "strength"))

    # recommendation: the rules' pick; if not a card, the nearest card; if it fails its meters, move up
    rec_vals, _why = _recommended(b0, H)
    rec = None
    if ladder:
        target = (rec_vals.get("ply"), rec_vals.get("flute"), rec_vals.get("strength"))
        rec = next((c for c in ladder if (c["ply"], c["flute"], c["strength"]) == target), None)
        if rec is None:
            _, tb, tg = _board(H, rc, eff, target[0] or 3, target[1] or "B", target[2] or "standard", colour)
            want = P.board_metrics(tb, tg, kg)["holds_kg"]
            ups = [c for c in ladder if c["metrics"]["holds_kg"] >= want - 0.05]
            rec = min(ups, key=lambda c: c["price"]) if ups else ladder[-1]
        i = ladder.index(rec)
        while i < len(ladder) - 1 and (ladder[i]["metrics"]["holds_kg"] < want_kg or ladder[i]["metrics"]["stacks"] < need):
            i += 1
        rec = ladder[i]
        rec["recommended"] = True
    # colour: hidden under a printed top sheet, and only colours the factory offers
    # a factory that stocks a kraft shade besides natural gets one kraft chip per shade ("Kraft · golden" +₹x)
    colours = []
    shades = P.kraft_shades(rc)
    shade = eff.get("kraft_shade") if eff.get("kraft_shade") in shades else "natural"
    if not litholam:
        for val in opts["colours"]:
            for sh in (shades if val == "kraft" and len(shades) > 1 else [None]):
                now = val == colour and (sh is None or colour != "kraft" or sh == shade)
                upd = {"board_colour": val, **({"kraft_shade": sh} if sh else {})}
                p = base if now else _price(b0, H, upd)
                if p is not None:
                    colours.append({"value": val, "label": SHADE_LABEL[sh] if sh else COLOUR_LABEL[val], "price": p,
                                    "current": now, "delta": round(p - base, 2) if base is not None else None,
                                    **({"shade": sh, "set": upd} if sh else {})})

    # fine-tune: each chip priced; plies with their nearest flute, flutes at this ply, grades at this board
    def chip(updates, value, label, extra=None):
        key = (updates.get("ply", cur[0]), updates.get("flute", cur[1]), updates.get("strength", cur[2]))
        p = base if key == cur else _price(b0, H, updates)
        if p is None:
            return None
        return {"value": value, "label": label, "set": updates, "price": p, "current": key == cur,
                "delta": round(p - base, 2) if base is not None else None, **(extra or {})}

    def info(ply, flute, strength):
        _, board, geo = _board(H, rc, eff, ply, flute, strength, colour)
        m = P.board_metrics(board, geo, kg)
        return {"layers": P.board_layers(board), "caliper_mm": m["caliper_mm"], "holds_kg": m["holds_kg"],
                "stacks": m["stacks"], "outer_mm": geo["outer_mm"]}

    plies = []
    for p in opts["plies"]:
        f = P.nearest_flute(cur[1], opts["flutes"][p])
        plies.append(chip({"ply": p, "flute": f, "strength": cur[2]}, p, f"{p}-ply",
                          {"wall": WALL[p], "flute": f, **info(p, f, cur[2])}))
    def wall_chip(f):                                # 20 Dec: 7-ply "BC" is B + C + C: named as a triple wall, never "double wall"
        w = P.wall_name(cur[0], f)
        if w == f:
            return FLUTE_LABEL.get(f, f"{f} flute"), FLUTE_HINT.get(f, "")
        return w, WALL.get(int(cur[0]), "")             # the page adds "-flute": "BCC-flute", hint "Triple wall"
    flutes = [chip({"ply": cur[0], "flute": f, "strength": cur[2]}, f, wall_chip(f)[0],
                   {"caliper_mm": P.board_caliper(cur[0], f), "hint": wall_chip(f)[1]})
              for f in opts["flutes"].get(cur[0], [])]
    no_bf = lambda t: re.sub(r", [\d./]+ BF$", "", t)      # 19 Dec: the BFs show once, on the line under the name   # noqa: E731
    grades = [chip({"ply": cur[0], "flute": cur[1], "strength": g}, g, no_bf(P.grade_label(rc, g, cur[0])),
                   {**info(cur[0], cur[1], g), "gsm_text": P.grade_text(P.grade_of(rc, g), cur[0])})
              for g in opts["grades"]]
    # 20 Dec (audit, BOARD_FROM_STOCK decision 2): a level whose board is the same as the level below is not offered again
    # (thin stock); the current one always stays so a saved brief shows what it prices on
    seen, kept = set(), []
    for g_, c_ in zip(opts["grades"], grades):
        gp_ = P.grade_at(P.grade_of(rc, g_), cur[0])
        lay = (tuple(P.grade_layup(gp_, cur[0])), tuple(P.grade_layup(gp_, cur[0], "bf")))      # every layer, flute paper included
        if c_ and lay in seen and g_ != cur[2]:
            continue
        seen.add(lay)
        kept.append(c_)
    grades = kept
    same = None                                       # 20 Dec (critic S1): a custom BS building a level's board is that level, picked
    if P.bs_of_key(cur[2]) is not None:
        gp_c = P.grade_at(P.grade_of(rc, cur[2]), cur[0])
        lay_c = (tuple(P.grade_layup(gp_c, cur[0])), tuple(P.grade_layup(gp_c, cur[0], "bf")))
        for c_ in grades:
            gp_l = P.grade_at(P.grade_of(rc, c_["value"]), cur[0]) if c_ else None
            if gp_l and (tuple(P.grade_layup(gp_l, cur[0])), tuple(P.grade_layup(gp_l, cur[0], "bf"))) == lay_c:
                same = c_
                break
        if same:
            same.update(current=True, custom_same=True)
    if P.bs_of_key(cur[2]) is not None and cur[2] not in opts["grades"] and not same:      # 19 Dec (BOARD_FROM_STOCK B6): the brand's custom BS, as the current chip
        grades.append(chip({"ply": cur[0], "flute": cur[1], "strength": cur[2]}, cur[2], "Custom · " + no_bf(P.grade_label(rc, cur[2], cur[0])),
                           {**info(cur[0], cur[1], cur[2]), "gsm_text": P.grade_text(P.grade_of(rc, cur[2]), cur[0]), "custom": True}))
    finetune = {"plies": [x for x in plies if x], "flutes": [x for x in flutes if x], "grades": [x for x in grades if x]}
    custom_bs = {"value": P.bs_of_key(cur[2]), "min": 3, "max": 40, "step": 0.5,      # B6: the brand types a BS; the page sets
                 "key": "bs_<whole>[_<tenth>]"}                                       # strength "bs_12" (12) or "bs_12_5" (12.5)

    # the recommended chip in each row carries a 2-3 word reason (backend/reasons.py, T4-T7)
    rc_board = rec or (ladder[0] if ladder else None)
    fields = b.get("fields") or {}
    own = lambda k: (fields.get(k) or {}).get("source") in reasons.OWN + (reasons.PHOTO,)   # noqa: E731

    def lightest_safe(chips):
        """The cheapest chip that holds the load and the stack; else the strongest there is."""
        ok = [o for o in chips if o.get("holds_kg", 0) >= want_kg - 0.05 and o.get("stacks", 0) >= need]
        if ok:
            return min(ok, key=lambda o: (o["price"], o.get("holds_kg", 0)))
        return max(chips, key=lambda o: (o.get("holds_kg", 0), o.get("stacks", 0))) if chips else None

    # ply: our board pick, unless the brand chose the strength: then the lightest ply that is safe at that strength
    rec_ply = rc_board["ply"] if rc_board else None
    if own("strength") and not own("ply") and finetune["plies"]:
        rec_ply = (lightest_safe(finetune["plies"]) or {}).get("value", rec_ply)
    # strength: the grades row is shown at the current ply, so the pick is the lightest safe grade AT that ply (a brand
    # who chose 3-ply for 12 kg sees the grade that carries it, not our 5-ply board's grade)
    rec_grade = (lightest_safe(finetune["grades"]) or {}).get("value") if finetune["grades"] else None
    if rec_grade is None and rc_board:
        rec_grade = rc_board["strength"]
    # flute: our board's flute at our ply; at a ply the brand chose, the rules' flute for that ply
    have = [o["value"] for o in finetune["flutes"]]
    rec_flute = rc_board["flute"] if rc_board and rc_board["ply"] == cur[0] else None
    if rec_flute not in have and have:
        v = H.spec.values(b0)
        v.update(ply=cur[0])
        v.pop("flute", None)
        v.pop("strength", None)
        sf = (H.spec.suggest(v).get("flute") or (None,))[0]
        rec_flute = sf if sf in have else (have[-1] if eff.get("fragility") == "high" else have[0])
    rec_colour = (H.spec.suggest({k: v for k, v in H.spec.values(b0).items() if k != "board_colour"}).get("board_colour")
                  or ("kraft", ""))
    look = eff.get("print_look") or ("full" if eff.get("print_method") in ("offset", "digital") else
                                     "logo" if eff.get("print_method") == "flexo" else "none")
    if colours:
        # white-top only for a full-colour print the brand chose; a print we only guessed doesn't decide the board
        if look == "full" and (own("print_look") or own("print_method")):
            rec_colour = ("white", "")
        elif rec_colour[0] == "white":
            rec_colour = ("kraft", "")
    rsn = {**eff, "print_look": look}
    if rc_board:
        rsn.update(ply=rc_board["ply"], flute=rc_board["flute"], strength=rc_board["strength"])
    for o in finetune["plies"]:
        o["recommended"] = o["value"] == rec_ply
        o["desc"] = f"Up to {_round_kg(o['holds_kg']):g} kg"
        if o["recommended"]:
            o["reason"] = reasons.ply_reason(rsn, o["value"])
    for o in finetune["grades"]:
        o["recommended"] = o["value"] == rec_grade
        gd = P.grade_of(rc, o["value"])
        hk = o.get("holds_kg")
        o["desc"] = ((f"Printed sheet {mcur['carton_gsm']:g} GSM · " if litholam and mcur.get('carton_gsm') else "")
                     + P.grade_bf(gd, cur[0]) + (f" · up to {_round_kg(hk):g} kg" if hk else ""))
        if o["recommended"]:
            o["reason"] = reasons.strength_reason(rsn, o["value"])
    for o in finetune["flutes"]:
        o["recommended"] = o["value"] == rec_flute
        o["desc"] = f"{o['caliper_mm']:g} mm · {o['hint']}"
        if o["recommended"]:
            o["reason"] = reasons.flute_reason(rsn, o["value"], cur[0], eff.get("inner_dims"))
    by_colour = {o["value"]: o.get("delta") or 0 for o in colours if o.get("shade") in (None, "natural")}
    for o in colours:
        o["recommended"] = o["value"] == rec_colour[0] and o.get("shade") in (None, "natural")
        o["desc"] = SHADE_DESC[o["shade"]] if o.get("shade") else COLOUR_DESC[o["value"]]
        if o["recommended"]:
            o["reason"] = reasons.colour_reason(rsn, o["value"],
                                                kraft_cheaper=by_colour.get("kraft", 0) <= by_colour.get("white", 0))

    if not ladder:
        notes.append("This factory can't make a board for this box at the current size")
    sel = info(*cur)
    return {"made_of": mo, "ladder": ladder, "colour": colours, "board": {**sel, "ply": cur[0], "flute": cur[1], "strength": cur[2],
                                                           "wall": WALL.get(cur[0]), "grade": P.grade_label(rc, cur[2], cur[0]),
                                                           "gsm_text": _gsm_text(sel["layers"], cur[0])},
            "finetune": finetune, "custom_bs": custom_bs,
            # 20 Dec (user): a board built from stock with its flute paper at the 180 GSM cap says so on the brand side
            "flute_note": (lambda g_: f"Price is based on a {P.FLUTE_MAX_GSM} GSM flute paper."
                           if g_ and g_.get("from_stock") and P.grade_at(g_, cur[0]).get("medium_gsm") == P.FLUTE_MAX_GSM else None)(P.grade_of(rc, cur[2])),
            "recommend": {**({"ply": rc_board["ply"], "flute": rc_board["flute"],
                                                    "strength": rc_board["strength"]} if rc_board else {}),
                                                 "board_colour": rec_colour[0]},
            "product_kg": kg, "product_kg_set": bool(kg_set),
            "stack_need": need, "price": base, "current": {"ply": cur[0], "flute": cur[1], "strength": cur[2],
                                                          "board_colour": colour,
                                                          **({"kraft_shade": shade} if len(shades) > 1 else {})},
            "litholam": litholam, "notes": notes,
            "moq": (rc.get("capability") or {}).get("min_qty")}


def _round_kg(k):
    return int(round(k)) if k >= 3 else round(k, 1)


def _gsm_text(layers, ply=3):
    """'Liners 150 GSM · flute 120 GSM · BF 18', or 'Top 200 GSM · inner 150 GSM · ...' when the top liner differs.
    5-ply and up: the whole layup, '5-ply · 150/120/120/120/150 GSM · BF 22/18' (a printed top sheet first)."""
    if int(ply or 3) > 3:
        paper = [l for l in layers]
        bfs = list(dict.fromkeys(l["bf"] for l in paper if l["colour"] != "printed"))
        return (f"{int(ply)}-ply · " + "/".join(f"{l['gsm']:g}" for l in paper) + " GSM"
                + (" (printed top)" if paper and paper[0]["colour"] == "printed" else "")
                + " · BF " + "/".join(f"{x:g}" for x in bfs))
    liners = [l for l in layers if l["role"] == "liner" and l["colour"] != "printed"]
    meds = [l for l in layers if l["role"] == "medium"]
    top = next((l for l in layers if l["colour"] == "printed"), None)
    parts = []
    if top:
        parts.append(f"printed top {top['gsm']:g} GSM")
    if liners and len({l["gsm"] for l in liners}) > 1:
        parts.append(f"top {liners[0]['gsm']:g} GSM · inner {liners[-1]['gsm']:g} GSM")
    elif liners:
        parts.append(("Liners" if len(liners) > 1 else "Liner") + f" {liners[0]['gsm']:g} GSM")
    if meds:
        parts.append(("flutes" if len(meds) > 1 else "flute") + f" {meds[0]['gsm']:g} GSM")
    bfs = sorted({l["bf"] for l in liners + meds}, reverse=True)
    parts.append("BF " + "/".join(f"{x:g}" for x in bfs))
    out = " · ".join(parts)
    return out[0].upper() + out[1:]


@_route("GET", r"/api/briefs/([\w-]+)/board")
def h_board(m, _body, H):
    b = H.get_brief(m[0])["data"]
    return reasons.fill(board_view(b, H), H.spec.effective(b)[0])     # every recommended chip says why

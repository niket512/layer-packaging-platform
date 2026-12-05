"""L3 Board step: strength cards (ply + flute + grade bundles), board colour and fine-tune chips,
each priced by a trial on the factory in scope, with indicative strength meters.

Only boards this factory makes are offered (a trial price of None hides the option). Meter numbers are
indicative (pricing.board_metrics); the factory confirms. Never imports server.py; uses the H namespace.
"""
import copy

import reasons
import usecases

ROUTES = []

GRADE_LABEL = {"standard": "Standard", "medium": "Medium", "heavy": "Heavy-duty", "extra_heavy": "Extra heavy-duty"}
COLOUR_LABEL = {"kraft": "Kraft", "white": "White-top"}
COLOUR_DESC = {"kraft": "Natural brown", "white": "Brighter print"}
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
    colour = eff.get("board_colour") or "kraft"
    litholam = eff.get("print_method") == "offset"
    cur_s = P.norm_spec(H.spec.pricing_spec(eff))
    cur = (cur_s["ply"], cur_s["flute"], cur_s["strength"])
    base = H.cheapest(eff, b.get("maker_id"))
    opts = P.board_options(rc, style)

    def card(rid, label, ply, flute, strength, price):
        s, board, geo = _board(H, rc, eff, ply, flute, strength, colour)
        m = P.board_metrics(board, geo, kg)
        return {"id": rid, "label": label, "ply": ply, "flute": flute, "strength": strength,
                "grade": P.grade_label(rc, strength), "price": price,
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
        while i < len(ladder) - 1 and (ladder[i]["metrics"]["holds_kg"] < kg or ladder[i]["metrics"]["stacks"] < need):
            i += 1
        rec = ladder[i]
        rec["recommended"] = True
    # colour: hidden under a printed top sheet, and only colours the factory offers
    colours = []
    if not litholam:
        for val in opts["colours"]:
            p = base if val == colour else _price(b0, H, {"board_colour": val})
            if p is not None:
                colours.append({"value": val, "label": COLOUR_LABEL[val], "price": p, "current": val == colour,
                                "delta": round(p - base, 2) if base is not None else None})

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
    flutes = [chip({"ply": cur[0], "flute": f, "strength": cur[2]}, f, FLUTE_LABEL.get(f, f"{f} flute"),
                   {"caliper_mm": P.board_caliper(cur[0], f), "hint": FLUTE_HINT.get(f, "")})
              for f in opts["flutes"].get(cur[0], [])]
    grades = [chip({"ply": cur[0], "flute": cur[1], "strength": g}, g, P.grade_label(rc, g),
                   {**info(cur[0], cur[1], g), "gsm_text": P.grade_text(P.grade_of(rc, g))})
              for g in opts["grades"]]
    finetune = {"plies": [x for x in plies if x], "flutes": [x for x in flutes if x], "grades": [x for x in grades if x]}

    # the recommended chip in each row carries a 2-3 word reason (backend/reasons.py, T4-T7)
    rc_board = rec or (ladder[0] if ladder else None)
    rec_colour = (H.spec.suggest({k: v for k, v in H.spec.values(b0).items() if k != "board_colour"}).get("board_colour")
                  or ("kraft", ""))
    look = eff.get("print_look") or ("full" if eff.get("print_method") in ("offset", "digital") else
                                     "logo" if eff.get("print_method") == "flexo" else "none")
    if colours:
        if look == "full":
            rec_colour = ("white", "")
        elif rec_colour[0] == "white":
            rec_colour = ("kraft", "")
    rsn = {**eff, "print_look": look}
    if rc_board:
        rsn.update(ply=rc_board["ply"], flute=rc_board["flute"], strength=rc_board["strength"])
    for o in finetune["plies"]:
        o["recommended"] = bool(rc_board) and o["value"] == rc_board["ply"]
        o["desc"] = f"Up to {_round_kg(o['holds_kg']):g} kg"
        if o["recommended"]:
            o["reason"] = reasons.ply_reason(rsn, o["value"])
    for o in finetune["grades"]:
        o["recommended"] = bool(rc_board) and o["value"] == rc_board["strength"]
        gd = P.grade_of(rc, o["value"])
        hk = o.get("holds_kg")
        o["desc"] = ((f"Printed top {rc['materials'].get('top_sheet_gsm', 280):g} GSM · " if litholam else "")
                     + P.grade_bf(gd) + (f" · up to {_round_kg(hk):g} kg" if hk else ""))
        if o["recommended"]:
            o["reason"] = reasons.strength_reason(rsn, o["value"])
    for o in finetune["flutes"]:
        o["recommended"] = bool(rc_board) and o["value"] == rc_board["flute"] and rc_board["ply"] == cur[0]
        o["desc"] = f"{o['caliper_mm']:g} mm · {o['hint']}"
        if o["recommended"]:
            o["reason"] = reasons.flute_reason(rsn, o["value"], cur[0], eff.get("inner_dims"))
    by_colour = {o["value"]: o.get("delta") or 0 for o in colours}
    for o in colours:
        o["recommended"] = o["value"] == rec_colour[0]
        o["desc"] = COLOUR_DESC[o["value"]]
        if o["recommended"]:
            o["reason"] = reasons.colour_reason(rsn, o["value"],
                                                kraft_cheaper=by_colour.get("kraft", 0) <= by_colour.get("white", 0))

    if not kg_set:
        notes.append("Set packed weight for a sharper pick")
    if not ladder:
        notes.append("This factory can't make a board for this box at the current size")
    sel = info(*cur)
    return {"ladder": ladder, "colour": colours, "board": {**sel, "ply": cur[0], "flute": cur[1], "strength": cur[2],
                                                           "wall": WALL.get(cur[0]), "grade": P.grade_label(rc, cur[2]),
                                                           "gsm_text": _gsm_text(sel["layers"])},
            "finetune": finetune, "recommend": {**({"ply": rc_board["ply"], "flute": rc_board["flute"],
                                                    "strength": rc_board["strength"]} if rc_board else {}),
                                                 "board_colour": rec_colour[0]},
            "product_kg": kg, "product_kg_set": bool(kg_set),
            "stack_need": need, "price": base, "current": {"ply": cur[0], "flute": cur[1], "strength": cur[2],
                                                          "board_colour": colour},
            "litholam": litholam, "notes": notes,
            "moq": (rc.get("capability") or {}).get("min_qty")}


def _round_kg(k):
    return int(round(k)) if k >= 3 else round(k, 1)


def _gsm_text(layers):
    """'Liners 150 GSM · flute 120 GSM · BF 18', or 'Top 200 GSM · inner 150 GSM · ...' when the top liner differs."""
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
    return board_view(H.get_brief(m[0])["data"], H)

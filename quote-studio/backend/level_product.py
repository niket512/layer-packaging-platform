"""The product path ("Your box"): a brand that only knows what it ships answers 1-3 tap questions about the
product (usecases.json); we compute the box size, board and the boxes this factory makes for it, priced.

Decided after a research + debate round: strict switch (a product we know, no box type named); questions are
open tap rows with the typical answer preselected and tagged; up to 3 boxes, the first preselected; size, ply
and GSM computed and shown as one read-only line ("Fits 2 × 200 ml jars · inside 17×9×10 cm · 3-ply E").
Never imports server.py; uses the H namespace.
"""
import copy
import re

import reasons
import usecases

ROUTES = []
MATCH_AT = 2.0          # usecases.find score that counts as "we know this product"
GENERIC = re.compile(r"\b(gift(s|ing|ed)?|premium|luxury|custom|branded)\b", re.I)
MARGIN = 1.6            # the best match must beat the next one by this factor, else we ask "Which is closest?"
# what the product answers decide (the brand's own information, computed from its answers)
PRODUCT_KEYS = ("category", "product_name", "shape", "fragility", "usage", "weight_band", "product_dims",
                "inner_dims", "items_per_box")
# which of the brand's answers make a product field its own (source chat); the entry's defaults are our guess
# (source preset, tagged Typical)
ANSWER_FIELDS = {"product_dims": ("variant", "my_dims"), "items_per_box": ("count",), "weight_band": ("weight", "packed_g"),
                 "fragility": ("fragility",), "inner_dims": ("box_inner",)}
# what we recommend for that product (shown as Recommended; a brand's own choice is never overwritten)
BOX_KEYS = ("design", "family", "ply", "flute", "strength", "print_look", "quantity", "features")


def _route(method, rx):
    def deco(fn):
        ROUTES.append((method, rx, fn))
        return fn
    return deco


def strong(text, e):
    """A whole alias of two or more words, or the label, is in the text: a match we trust without the AI."""
    t = f" {usecases._norm(text)} "
    return any(len(p.split()) >= 2 and f" {p} " in t for p in (usecases._norm(x) for x in e["aliases"] + [e["label"]]))


def match(text):
    """(entry, alternatives) when the text is about a product we know; (None, close) when unsure; (None, [])."""
    hits = usecases.find(text or "", limit=4)
    core = GENERIC.sub(" ", text or "")
    if core != (text or "") and hits:               # "wax melts for gifting": the product words, not "gift", decide
        own = usecases.find(core, limit=3)
        if own and own[0][0]["id"] != hits[0][0]["id"]:
            return None, [own[0][0]] + [e for e, x in hits[:1] if x >= MATCH_AT]
    if not hits or hits[0][1] < MATCH_AT:
        return None, []
    top, s = hits[0]
    close = [e for e, x in hits[1:3] if x >= MATCH_AT and x * MARGIN > s]
    return (top, []) if not close else (None, [top] + close)


def answers_from_text(e, text):
    """'4 candles in 200 ml jars' -> {variant: '200ml', count: 4}: answers the brand already gave in its words."""
    t = re.sub(r"\s+", "", (text or "").lower())
    out = {}
    for q in e.get("questions", []):
        if q["key"] == "count":
            continue
        for o in q["options"]:
            if isinstance(o, dict) and re.sub(r"\s+", "", o["label"].lower()) in t:
                out[q["key"]] = o["id"]
    low = (text or "").lower()
    m = re.search(r"(?:pack|box|set) of\s*(\d{1,2})\b", low)
    n = int(m.group(1)) if m else None
    if n is None and re.search(r"\b(per|in (a|one|each)|to a) box\b", low):    # "4 candles in 200 ml jars per box"
        m = re.search(r"\b(\d{1,2})\b(?!\s*(ml|l|g|kg|cm|mm|oz|%))", low)
        n = int(m.group(1)) if m else None
    if n and any(q["key"] == "count" for q in e.get("questions", [])):
        out["count"] = n
    return out


GENERIC_ID = "other_product"
SIZE_IDS = ("phone", "book", "shoebox", "large")


def clean_name(text):
    """'Box for incense stick' -> 'Incense stick': the product, without the box words."""
    t = re.sub(r"\s+", " ", (text or "").strip(" .,!?"))
    t = re.sub(r"^(i|we)\s+(sell|ship|pack|make)\s+", "", t, flags=re.I)
    t = re.sub(r"^(a |an |the |some )?(custom |printed )?(box(es)?|carton(s)?|packaging|pack(ing)?|mailer(s)?)\s+(for|of)\s+((my|our)\s+)?", "", t, flags=re.I)
    t = re.sub(r"^(for|of)\s+(my|our)?\s*", "", t, flags=re.I)
    t = re.sub(r"\b\d[\d,]*\s*(k\b)?\s*(boxes|box|pcs|pieces|units)\b", "", t, flags=re.I).strip(" ,.-")
    return (t[:1].upper() + t[1:60]) if t else ""


def nearest_by_ai(text, H):
    """A product we don't list. The AI names the closest listed product if one is really close; otherwise how big
    one item is (a size bucket), whether it is fragile, and a short product name. It never prices.
    Returns (entry or None, info) or (None, None) when there is no key or it fails."""
    if not H.llm.available():
        return None, None
    labels = {e["id"]: e["label"] for e in usecases.load() if not e.get("generic")}
    try:
        out = H.llm.chat_json([
            {"role": "system", "content": "A D2C brand tells us what it ships; we make the corrugated box for it. "
             "Any physical item counts as a product (spare parts, plates, diyas, tools...). is_product is false ONLY "
             "when the text is not about an item at all (e.g. 'make it 5 ply', 'cheaper', 'add my logo'). "
             "Reply ONLY JSON: "
             '{"is_product": true|false, "id": "<id of a listed product with nearly the same size, weight and '
             'fragility, else null; do not stretch>", "name": "<their item in 1-4 words, their words, e.g. Ceramic '
             'dinner plates>", "size": "phone|book|shoebox|large", "fragile": true|false, '
             '"dims_cm": [L, W, H of ONE item as usually sold, in cm], "weight_g": <one item in grams>}. '
             "size is how big ONE item is: phone = fits in a hand, up to about 16 cm (a diya, a jar, soap, a phone); "
             "book = flat-ish up to about 28 cm (a book, a dinner plate, a tablet); shoebox = up to about 35 cm and "
             "bulky (shoes, a kettle, a drone); large = bigger. "
             "List: " + "; ".join(f"{k}={v}" for k, v in labels.items())},
            {"role": "user", "content": text[:300]}], max_tokens=90, timeout=15)
    except Exception:
        return None, None
    if isinstance(out, tuple):                      # llm.chat_json returns (json, model)
        out = out[0]
    if not isinstance(out, dict) or out.get("is_product") is False:
        return None, None
    nm = str(out.get("name") or "").strip()[:60]
    info = {"name": nm[:1].upper() + nm[1:], "size": out.get("size") if out.get("size") in SIZE_IDS else None,
            "fragile": bool(out.get("fragile"))}
    try:
        d = [float(x) * 10 for x in out.get("dims_cm") or []][:3]
        if len(d) == 3 and all(10 <= x <= 2000 for x in d):
            info["dims_mm"] = sorted(d[:2], reverse=True) + [d[2]]
        w = float(out.get("weight_g") or 0)
        if 1 <= w <= 60000:
            info["weight_g"] = w
    except (TypeError, ValueError):
        pass
    uid = out.get("id")
    near = {e["id"] for e, _x in usecases.find(text, limit=8)}   # the AI may not stretch: the brand's words must touch it
    return (usecases.get(uid) if uid in labels and uid in near else None), info


def _allowed(b, H):
    import ask                                     # the factory's makeable designs (one place decides it)
    ok, _ = ask._makeable_designs(b, H)
    return [d["code"] for d in ok]


def _price(b, H, sets):
    b2 = copy.deepcopy(b)
    try:
        H.apply_set(b2, sets, "preset")
    except H.ApiError:
        return None, None
    eff, _ = H.spec.effective(b2)
    return H.cheapest(eff, b.get("maker_id")), eff


def _pinned_rigid(f):
    """The brand asked for a rigid box (a tap, its words or its photo): the product's boxes are rigid ones."""
    m = f.get("material") or {}
    return m.get("value") == "rigid" and m.get("source") in ("user", "chat", "photo")


def _rigid_codes(e, allowed, H):
    """Rigid boxes this factory makes for this product, best first: the rigid twins of the product's own boxes, then
    the rest (lid and base first). Empty where the factory doesn't make rigid boxes."""
    rigid = [c for c in allowed if H.designs.rigid_only(H.designs.get(c) or {})]
    twins = [H.designs.rigid_twin(d["code"]) for d in e.get("designs") or []]
    return list(dict.fromkeys([c for c in twins if c in rigid] + rigid))


RELAX = ({}, {"print_look": "logo"}, {"print_look": "logo", "insert": "none"}, {"print_look": "none", "insert": "none"})


def _makeable(b, H, sets):
    """(price, the relaxation used): the box as recommended, else with a simpler print / no insert if this
    factory can't make it that way (its sheet or capability), else (None, None)."""
    f = b.get("fields") or {}
    for r in RELAX:
        r = {k: v for k, v in r.items() if not _own(f, k)}
        price, _ = _price(b, H, {**sets, **r})
        if price is not None:
            return price, r
    return None, None


def _own(f, k):
    return (f.get(k) or {}).get("source") == "user"


def _mine(f, k):
    """Set by the brand: a tap (user) or its words in the chat ("5 ply", "standard shipping box"). Our product
    picks never overwrite these, and the cards are priced with them (QA B3)."""
    return (f.get(k) or {}).get("source") in ("user", "chat")


def _photo(f, k):
    """Set from the brand's photo (vision.py): above our presets, below the brand's own words and taps."""
    return (f.get(k) or {}).get("source") == "photo"


def _brand_keys(e, own):
    """The product fields the brand's own answers decided (the rest are the entry's defaults)."""
    own = set(own or ())
    out = {"product_name"}                           # what the brand typed
    out |= {k for k, keys in ANSWER_FIELDS.items() if own & set(keys)}
    if own & {q["key"] for q in e.get("questions", []) if q["key"] not in ("variant", "count")}:
        out.add("usage")
    return out


def apply(b, H, uid, answers=None, design=None, close=None, estimated=None, name=None, overrides=None, own=None,
          photo=None, photo_product=None, photo_design=None, photo_style=None):
    """Set the product path on the brief: the answers' fields (theirs, source chat), the product facts we
    assumed (preset, Typical) and our box picks (preset, Recommended). `own`: the answer keys the brand gave.
    From a photo (vision.py): `photo` the answer keys read from it, `photo_product` the product itself came from the
    photo, `photo_design` the box pinned to look like the photo; all stored as source "photo" (None keeps them).
    `photo_style`: the photo's box when it is one we wouldn't pick for this product (an inspiration or competitor
    photo): not pinned, shown as an extra card first, "Like your photo" (None keeps it, "" clears it)."""
    e = usecases.get(uid)
    if not e:
        raise H.ApiError(404, "Unknown product")
    if overrides:
        answers = {**(answers or {}), **overrides}
    a = usecases.resolve(e, answers)
    allowed = _allowed(b, H)
    old = b.get("usecase") or {}
    if own is None:
        own = old.get("own") if old.get("id") == e["id"] else []
    own = sorted(set(own or ()))
    same = old.get("id") == e["id"]
    if photo is None:
        photo = old.get("photo") if same else []
    photo = sorted(set(photo or ()) - set(own))      # a tap or a typed answer makes it theirs
    if photo_product is None:
        photo_product = bool(old.get("photo_product")) if same else False
    f0 = b.get("fields") or {}
    new_photo = bool(photo_design)                  # this call carries a box read from a photo just now
    if photo_design is None:
        photo_design = old.get("photo_design") if same else None
        if not photo_design and _photo(f0, "design"):   # a box photo came first, then what goes in it
            photo_design = f0["design"]["value"]
        cur_d = f0.get("design") or {}
        if photo_design and _mine(f0, "design") and cur_d.get("value") != photo_design:
            photo_design = None                     # the brand chose another box since the photo
    if photo_design not in allowed or (design and design != photo_design):
        photo_design = None                         # a card tap replaces the photo's box
    if photo_style is None:
        photo_style = old.get("photo_style") if same else None
    if photo_style not in allowed or photo_style == photo_design:
        photo_style = None
    if design and design in allowed:
        allowed_for = [design]
    elif old.get("picked") and old.get("id") == e["id"] and old.get("design") in allowed:
        allowed_for = [old["design"]]               # the brand chose this box: answers change its size, not the box
    elif photo_design:
        allowed_for = [photo_design]                # like their photo
    else:
        allowed_for = allowed
    card = [c for c in allowed_for if "card" in H.designs.materials_of(H.designs.get(c))]
    pinned_card = all(((f0.get(k) or {}).get("value"), (f0.get(k) or {}).get("source")) in ((v, "user"), (v, "chat"))
                      for k, v in (("material", "carton"), ("backing", "card")))
    if pinned_card and card:                        # "mono carton for my soap": a box made in card
        allowed_for = card
    rigid = _rigid_codes(e, allowed, H) if _pinned_rigid(f0) else []
    if rigid and not design and not photo_design and not (old.get("picked") and old.get("design") in rigid):
        allowed_for = rigid                         # "rigid box for my jewellery": the product's rigid boxes
    fx = usecases.fields(e, a, allowed=allowed_for)
    if rigid and allowed_for[0] in rigid and fx.get("design") not in rigid:
        fx["design"], fx["family"] = allowed_for[0], "rigid"
    if photo_design and not design and fx.get("design") != photo_design:   # not one of the product's listed boxes
        d = H.designs.get(photo_design)
        fx["design"], fx["family"] = photo_design, d["family"]
        fx["ply"], fx["flute"], fx["strength"] = usecases.board(e, photo_design, usecases.total_weight_g(e, a) / 1000,
                                                                fx.get("fragility"))
    if "design" not in fx:                          # none of the listed designs here: the best fitting one we make
        fx.update(_fallback(b, H, e, fx, allowed_for if pinned_card and card else allowed))
    f = b.setdefault("fields", {})
    old_name = old.get("name") if old.get("id") == e["id"] else None
    name = name or old_name
    if name:
        fx["product_name"] = name
    prod = {k: fx[k] for k in PRODUCT_KEYS if k in fx}
    box = {k: fx[k] for k in BOX_KEYS if k in fx and not _mine(f, k) and not (_photo(f, k) and k != "design")}
    if design:
        box["design"], box["family"] = design, H.designs.get(design)["family"]
    if _own(f, "inner_dims"):
        prod.pop("inner_dims", None)
    theirs = _brand_keys(e, own)
    seen = (_brand_keys(e, photo) - {"product_name"}) - theirs
    if photo_product:                               # the photo, not their words, said what the product is
        theirs = theirs - {"product_name"}
        seen |= {"product_name", "category"}
    H.spec.set_fields(b, {k: v for k, v in prod.items() if k in theirs}, "chat")
    H.spec.set_fields(b, {k: v for k, v in prod.items() if k in seen}, "photo")
    H.spec.set_fields(b, {k: v for k, v in prod.items() if k not in theirs and k not in seen}, "preset")
    box["insert"] = "none"                          # inserts are not offered in the brand flows
    # the photo's box is pinned like a typed box name (QA B2): also over a design the brand confirmed before the photo
    pin = photo_design if photo_design and not design and (new_photo or box.get("design") == photo_design) else None
    if pin:
        box.pop("design", None)
        box.pop("family", None)
    H.apply_set(b, box, "preset")
    if pin:
        import vision
        vision.mark(b, H, {"design": pin})
    price, relax = _makeable(b, H, {})
    if price is None and not design:                # none of its boxes work here: the best fitting box we make
        for d in sorted((H.designs.get(c) for c in allowed), key=lambda d: -H.designs.fit(
                d, fx["usage"], e["shape"], fx["weight_band"], fx["inner_dims"])[0])[:6]:
            price, relax = _makeable(b, H, {"design": d["code"], "family": d["family"]})
            if price is not None:
                relax = {**relax, "design": d["code"], "family": d["family"]}
                fx["design"] = d["code"]
                break
    if relax:
        H.apply_set(b, relax, "preset")
    note = None
    if relax and relax.get("print_look") and fx.get("print_look") == "full":
        maker = b.get("maker_name") or "This factory"
        note = ("Logo print: full colour doesn't fit this size at " + maker) if relax["print_look"] == "logo" \
            else ("No print: " + maker + " can't print this size")
    b["usecase"] = {"id": e["id"], "answers": a, "design": design or fx.get("design"),
                    "picked": bool(design) or bool(old.get("picked") and old.get("id") == e["id"] and not new_photo),
                    "close": close if close is not None else (old.get("close") if old.get("id") == e["id"] else []),
                    "estimated": estimated if estimated is not None else bool(old.get("estimated") and old.get("id") == e["id"]),
                    "name": name, "print_note": note, "own": own, "photo": photo,
                    "photo_product": photo_product, "photo_design": photo_design, "photo_style": photo_style}
    return b


def _fallback(b, H, e, fx, allowed):
    ranked = sorted((H.designs.get(c) for c in allowed), key=lambda d: -H.designs.fit(
        d, fx["usage"], e["shape"], fx["weight_band"], fx["inner_dims"])[0])
    if not ranked:
        return {}
    d = ranked[0]
    return {"design": d["code"], "family": d["family"]}


def _items(e, a, name=None):
    """'2 × 200 ml jars' / '1 × S to M shirt': the variant label plus the noun from its question."""
    v, n = usecases.variant(e, a), usecases.count(e, a)
    if e.get("generic") and name:
        return f"{n} × {name.lower()} ({v['label'].lower()})"
    q = next((q for q in e.get("questions", []) if q["key"] == "variant"), {})
    noun = re.sub(r"\b(size|type|kind|weight|capacity|which)\b", "", (q.get("label") or "").lower()).strip()
    unit_only = re.fullmatch(r"[\d.,\s-]+\s*(ml|l|g|kg|cm|mm|oz|inch|in)?", v["label"].lower())
    noun = noun if noun and len(noun.split()) == 1 and unit_only else ""
    if noun and n > 1 and not noun.endswith("s"):
        noun += "es" if noun.endswith(("x", "sh", "ch")) else "s"
    return f"{n} × {v['label']}" + (f" {noun}" if noun else "")


def view(b, H):
    """The 'Your box' card: questions with answers, up to 3 boxes priced, the read-only fits line."""
    uc = b.get("usecase") or {}
    e = usecases.get(uc.get("id"))
    if not e:
        raise H.ApiError(404, "No product path on this brief")
    a = usecases.resolve(e, uc.get("answers"))
    allowed = _allowed(b, H)
    eff, _ = H.spec.effective(b)
    cur = eff.get("design")
    codes = [d["code"] for d in e["designs"] if d["code"] in allowed]
    if _pinned_rigid(b.get("fields") or {}) and _rigid_codes(e, allowed, H):
        codes = _rigid_codes(e, allowed, H)         # a rigid box asked for: the rigid boxes for this product
    if cur:                                          # the selected box is the first card (QA B11)
        codes = [cur] + [c for c in codes if c != cur]
    codes = codes[:3]
    style = uc.get("photo_style")
    if style and style in allowed and style not in codes:  # the photo's box, not one we'd pick: an extra card, first
        codes = [style] + codes
    cards = []
    for c in codes:
        d = H.designs.get(c)
        if not d:
            continue
        fx = usecases.fields(e, a, allowed=[c])
        if c == cur:                                 # the selected card: the brief as it is, the bar's price (QA B3)
            sets = {}
        else:                                        # another box: its board, unless the brand set the board
            sets = {"design": c, "family": d["family"],
                    **{k: fx[k] for k in ("ply", "flute", "strength") if k in fx and not _mine(b.get("fields") or {}, k)}}
        price, _r = _makeable(b, H, sets)
        if price is None:
            continue
        cards.append({"code": c, "name": d["name"], "why": usecases.why(e, c) or d.get("summary", ""),
                      "price": round(price, 2), "art": d.get("art_recipe") or {"r": "slotted"},
                      "art_dims": d.get("art_dims"), "current": c == cur, "photo": c == uc.get("photo_design"),
                      "style": c == style})
    qs = []
    ph = set(uc.get("photo") or [])                  # answers read from the brand's photo: "From your photo"
    for q in e.get("questions", []):
        if q.get("ask") is False or q["key"] in ("count", "variant"):
            continue      # brands know their box size: we ask it directly (Box size), not the pack or product size
        if q["key"] == "count":
            ns = [int(o) for o in q["options"]]
            if a["count"] not in ns:
                ns = sorted(ns + [a["count"]])
            opts = [{"id": str(x), "label": usecases.count_label(e, x)} for x in ns]
        else:
            opts = []
            for o in q["options"]:
                d = o.get("product_dims_mm") if isinstance(o, dict) else None
                opts.append({"id": str(o["id"]), "label": o["label"],
                             "sub": "×".join(f"{x / 10:g}" for x in d) + " cm" if d and e.get("generic") else None})
        qs.append({"key": q["key"], "label": q["label"], "options": opts, "typical": str(q["default"]),
                   "value": "my" if q["key"] == "variant" and a.get("my_dims") else str(a[q["key"]]),
                   "photo": q["key"] in ph or (q["key"] == "variant" and "my_dims" in ph)})
    # what prices the box, asked of every product: its inside size and the weight of one packed box
    est = {k: v for k, v in a.items() if k not in ("box_inner", "weight", "packed_g")}
    qs.append({"key": "box_inner", "label": "Box size (inside)", "kind": "dims",
               "value": [round(x) for x in (eff.get("inner_dims") or usecases.inner_dims(e, a))],
               "typical": [round(x) for x in usecases.inner_dims(e, est)],
               "own": bool(a.get("box_inner")) or _mine(b.get("fields") or {}, "inner_dims"),   # typed in the chat too
               "reason": None if a.get("box_inner") else reasons.size_reason(eff, uc)})     # T10: "fits 1 jar"
    typ = usecases.band_of(usecases.total_weight_g(e, est))
    qs.append({"key": "weight", "label": "Packed weight", "typical": typ,
               "typical_text": reasons.kg_text(usecases.total_weight_g(e, est)),
               "value": a.get("weight") or usecases.band_of(usecases.total_weight_g(e, a)),
               "options": [{"id": k, "label": lab} for k, lab, _g in usecases.WEIGHT_BANDS]})
    inner = eff.get("inner_dims") or usecases.inner_dims(e, a)
    g = usecases.total_weight_g(e, a)
    # courier slab on the real outside (inside + 2 × board thickness) and the product + box weight, rounded up
    courier = H.pricing.courier_for({**H.spec.pricing_spec(eff), "inner_dims": inner}, H.rate_card(b), g,
                                    usecases.fit_dims(e, a)) or {"kg": 0.5, "trim": None}
    facts = {"inner": [round(x) for x in inner], "packed_g": round(g), "fragile": (eff.get("fragility") or e["fragility"]) == "high",
             "courier_kg": courier["kg"], "courier": courier,
             "own": {"box": bool(a.get("box_inner")), "weight": bool(a.get("packed_g") or a.get("weight")),
                     "fragile": bool(a.get("fragility"))},
             "print_note": uc.get("print_note")}
    v, n = usecases.variant(e, a), usecases.count(e, a)
    close = [{"id": x["id"], "label": x["label"]} for x in (usecases.get(i) for i in uc.get("close") or []) if x]
    summ = reasons.summary(eff, (H.designs.get(cur) or {}).get("name") or "", relaxed=bool(uc.get("print_note")),
                           fields=b.get("fields"))
    started = bool(uc.get("photo_product") or (uc.get("photo_design") and uc.get("photo_design") == cur))
    if started and summ:                             # a photo started it: "From your photo: cube mailer, ..."
        summ = "From your photo: " + summ[:1].lower() + summ[1:]
    return {"id": e["id"], "label": uc.get("name") or e["label"], "questions": qs, "cards": cards, "close": close,
            "estimated": bool(uc.get("estimated")), "facts": facts, "generic": bool(e.get("generic")),
            "my_dims": a.get("my_dims"),
            "summary": summ,
            "photo": {"product": bool(uc.get("photo_product")), "count": "count" in ph,
                      "size": bool(ph & {"variant", "my_dims", "box_inner"}), "design": uc.get("photo_design"),
                      "style": uc.get("photo_style")},
            "packed_for": f"{uc.get('name') or e['label']}: {_items(e, a, uc.get('name'))} per box",
            "quantity": {"value": eff.get("quantity"), "typical": e.get("quantity"),
                         "own": _own(b.get("fields") or {}, "quantity")}}


@_route("GET", r"/api/briefs/([\w-]+)/product")
def h_product(m, _body, H):
    b = H.get_brief(m[0])["data"]
    return reasons.fill(view(b, H), H.spec.effective(b)[0])


@_route("POST", r"/api/briefs/([\w-]+)/product")
def h_product_set(m, body, H):
    """{usecase?, answers?, design?}: start the product path or change an answer / the box."""
    row = H.get_brief(m[0])
    b = row["data"]
    for k_, field in (("box_inner", "inner_dims"), ("my_dims", "my_dims")):      # UNITS_MATRIX: a size as typed, converted here once, exactly
        t_ = (body.get("answers") or {}).get(k_)
        if isinstance(t_, dict) and t_.get("unit") in H.spec.UNIT_MM and len(t_.get("values") or []) == 3:
            try:
                nums = [float(x) for x in t_["values"]]
            except (TypeError, ValueError):
                raise H.ApiError(400, "Enter length, width and height")
            body["answers"][k_] = H.spec.to_mm(nums, t_["unit"])
            if field == "inner_dims":                     # the box is laid out longest side first: the typed numbers too
                nums = sorted(nums[:2], reverse=True) + [nums[2]]
            H.spec.keep_typed(b, field, nums, t_["unit"])
    uid = body.get("usecase") or (b.get("usecase") or {}).get("id")
    answers = {**((b.get("usecase") or {}).get("answers") or {}), **(body.get("answers") or {})} \
        if body.get("usecase") in (None, (b.get("usecase") or {}).get("id")) else (body.get("answers") or {})
    design = body.get("design") if isinstance(body.get("design"), str) else None
    if design and not H.designs.get(design):
        raise H.ApiError(400, "Unknown design")
    switch = body.get("usecase") and body.get("usecase") != (b.get("usecase") or {}).get("id")
    close = None
    if switch and body.get("usecase") in ((b.get("usecase") or {}).get("close") or []):
        close = b["usecase"]["close"]
    own = set(((b.get("usecase") or {}).get("own") or []) if not switch else [])
    for k, v in (body.get("answers") or {}).items():   # a tap is the brand's own answer; null puts ours back
        (own.discard if v is None else own.add)(k)
    apply(b, H, uid, answers if (body.get("answers") or body.get("usecase")) else None, design,
          close=close, estimated=False if switch else None, own=own)
    H.db.brief_put(row["id"], b)
    return {"product": view(b, H), "brief": H.brief_view(H.db.brief_get(row["id"]), with_messages=False)}


@_route("DELETE", r"/api/briefs/([\w-]+)/product")
def h_product_leave(m, _body, H):
    """'Pick a box type instead': back to the box-type path; the product answers stay on the brief."""
    row = H.get_brief(m[0])
    b = row["data"]
    b.pop("usecase", None)
    H.db.brief_put(row["id"], b)
    return {"brief": H.brief_view(H.db.brief_get(row["id"]), with_messages=False)}

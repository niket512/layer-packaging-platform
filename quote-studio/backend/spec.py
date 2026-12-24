"""The brief: fields a brand fills through chat, suggestions for the rest, question order and options.

Inference rules follow knowledge/brand-brief.md Part 3 (plain answers → technical fields).
"""
import math
import re
import time

import designs
import pricing

# ---------------------------------------------------------------- vocabulary

ENUMS = {
    "category": {"skincare": "Skincare and beauty", "food": "Food and drink", "candles": "Candles and home",
                 "apparel": "Apparel", "electronics": "Electronics", "jewellery": "Jewellery and accessories",
                 "books": "Books and stationery", "other": "Something else"},
    "usage": {"courier": "Courier to customers", "retail": "Retail shelf", "gift": "Gifting",
              "bulk": "Bulk / warehouse"},
    "weight_band": {"lt0.5": "Under 500 g", "0.5-2": "500 g to 2 kg", "2-7": "2 to 7 kg",
                    "7-15": "7 to 15 kg", "gt15": "Over 15 kg"},
    "fragility": {"low": "Not fragile", "medium": "Somewhat fragile", "high": "Very fragile (glass, ceramic)"},
    "style": {"mailer": "Mailer box", "rsc": "Shipping box (RSC)", "tuck_end": "Product box (tuck end)",
              "crash_lock": "Product box (crash-lock bottom)", "hsc": "Open-top box (HSC)",
              "fol": "Full-overlap box (FOL)", "telescope": "Lid-and-base box", "tray": "Tray",
              "sleeve": "Sleeve"},
    "strength": {"standard": "Standard", "medium": "Medium", "heavy": "Heavy-duty", "extra_heavy": "Extra heavy-duty"},
    "stacking": {"none": "Not stacked", "light": "2–3 high", "medium": "4–6 high", "heavy": "7 or more high"},
    "design_status": {"new": "New design", "repeat": "Reorder, same design", "modified": "Reorder with changes"},
    "order_frequency": {"one_time": "One-time", "monthly": "Monthly", "quarterly": "Quarterly"},
    "ply": {3: "3-ply", 5: "5-ply", 7: "7-ply", 9: "9-ply"},
    "flute": {"E": "E-flute (thin, smooth print)", "B": "B-flute", "C": "C-flute", "A": "A-flute",
              "F": "F-flute", "G": "G-flute (micro)", "AA": "AA double wall", "BC": "BC double wall", "EB": "EB double wall",
              "BE": "BE double wall", "AC": "AC double wall", "AB": "AB double wall", "BB": "BB double wall",
              "CC": "CC double wall", "EE": "EE double wall", "ABC": "ABC triple wall", "BBC": "BBC triple wall",
              "AAA": "AAA triple wall", "ABA": "ABA triple wall", "ACA": "ACA triple wall", "BBB": "BBB triple wall", "BCB": "BCB triple wall", "CCC": "CCC triple wall"},
    "board_colour": {"kraft": "Brown kraft", "white": "White"},
    "kraft_shade": {"natural": "Natural brown", "golden": "Golden", "black": "Black", "coloured": "Coloured"},   # 20 Dec (K1)   # kraft board only; missing = natural
    "print_look": {"none": "No print", "logo": "Logo or text, 1–2 colours", "full": "Full-colour design"},
    "print_method": {"none": "No print", "flexo": "Flexo", "offset": "Offset",
                     "digital": "Digital", "screen": "Screen print"},
    "print_sides": {"outside": "Outside", "both": "Outside and inside"},
    "lam_sides": {"outside": "Outside", "both": "Both sides"},        # 20 Dec (QUOTE_GAPS C1): mono carton lamination
    "coverage": {"logo": "Logo only", "partial": "Part of the surface", "full": "Full surface"},
    "finish": {"none": "No finish", "matte_lam": "Matte lamination", "gloss_lam": "Gloss lamination",
               "varnish": "Varnish",
               # Q6 (13 Dec): more films and coatings. A factory lists them and prices them; the brand's chat keeps its four chips
               "soft_touch": "Soft-touch lamination", "thermal": "Thermal lamination", "uv_varnish": "UV varnish",
               "drip_off": "Drip-off UV", "food_grade": "Food-grade coating", "uv_matte": "UV matte coating",
               "pet_lam": "PET lamination"},
    "insert": {"none": "Nothing", "partition": "Partition grid", "divider": "Single divider", "insert": "Die-cut holder",
               "diecut_tray": "Die-cut tray", "paperboard": "Paperboard insert", "foam": "Foam insert", "epe": "EPE foam",
               "eva": "EVA foam", "pulp": "Moulded pulp", "honeycomb": "Honeycomb pad",
               "satin": "Satin lining", "velvet": "Velvet lining"},       # satin, velvet: rigid boxes only (dropped on other routes)
    "artwork": {"none": "Need design help", "logo": "Logo only", "draft": "Draft design", "print_ready": "Print-ready file"},
    "sample": {"none": "No sample", "plain": "Plain sample", "printed": "Printed sample"},
    "material": {"corrugated": "Corrugated", "carton": "Mono carton", "rigid": "Rigid"},
    "wrap": {"art": "Printed art paper", "kraft": "Kraft paper", "texture": "Textured paper", "velvet": "Velvet",
             "speciality": "Coloured speciality paper", "leather": "Faux leather or cloth"},
    "closure": {"none": "No closure", "magnet": "Magnet", "ribbon": "Ribbon", "handles": "Rope handles", "magnet_ribbon": "Magnet + ribbon"},
    "board_kind": {"greyboard": "Greyboard", "kappa": "Kappa board"},                 # rigid board (12 Dec)
    "inside_wrap": {"none": "Plain inside", "paper": "Lined inside", "gold": "Gold inside"},   # rigid lining
    "backing": {"card": "Card only", "flute": "On flute"},
    "carton_board": {"gd2": "Grey-back duplex", "wb": "White-back duplex", "fbb": "FBB", "sbs": "SBS",
                     "kraft": "Kraft board", "art": "Art card"},
    "shape": dict(designs.SHAPES),
    "family": {**{k: f["label"] for k, f in designs.FAMILIES.items()}, designs.RIGID_UMBRELLA: "Rigid box"},
}

FIELDS = {
    "product_name": "Product", "category": "Category", "items_per_box": "Items per box",
    "product_dims": "Product size", "weight_band": "Packed weight", "fragility": "Fragility", "usage": "Use",
    "family": "Box family", "design": "Design", "shape": "Product shape",
    "style": "Box style", "inner_dims": "Inside size", "material": "Made of", "backing": "Backing",
    "carton_board": "Carton board", "carton_gsm": "Board thickness", "ply": "Board", "flute": "Flute",
    "greyboard_mm": "Greyboard", "wrap": "Wrap paper", "closure": "Closure",       # rigid boxes
    "board_kind": "Board", "inside_wrap": "Inside", "wrap_gsm": "Wrap GSM", "magnet_pairs": "Magnet pairs",
    "board_colour": "Board colour", "kraft_shade": "Kraft shade", "print_look": "Look", "print_method": "Print method",
    "print_colours": "Colours", "pantone": "Exact brand colour", "print_sides": "Print sides", "lam_sides": "Lamination sides", "coverage": "Print coverage",
    "finish": "Finish", "extras": "Extras", "features": "Cut-outs and openings", "insert": "Insert",
    "strength": "Board strength", "stacking": "Stacking", "design_status": "Design", "order_frequency": "Reorders",
    "quantity": "Quantity",
    "quantity_breaks": "Price breaks", "city": "City", "pincode": "Pincode", "needed_in_days": "Needed in",
    "sample": "Sample", "artwork": "Artwork", "notes": "Notes",
    "foil_sq_in": "Foil area", "inside_colour": "Inside colour",     # Quote a job only (the brand chat never asks)
    "outer_shipper": "Outer shipper",     # mono cartons by courier: cartons per corrugated outer box (0 = none)
}

FEATURES = {"window": "Window", "handle_holes": "Handle holes", "tear_strip": "Tear-open strip",
            "vents": "Air vents"}

CITIES = {"bangalore": "Bengaluru", "bengaluru": "Bengaluru", "mumbai": "Mumbai", "bombay": "Mumbai",
          "pune": "Pune", "delhi": "Delhi", "new delhi": "Delhi", "noida": "Noida", "gurgaon": "Gurugram",
          "gurugram": "Gurugram", "hyderabad": "Hyderabad", "chennai": "Chennai", "kolkata": "Kolkata",
          "ahmedabad": "Ahmedabad", "jaipur": "Jaipur", "surat": "Surat", "kochi": "Kochi", "mysore": "Mysuru",
          "mysuru": "Mysuru", "coimbatore": "Coimbatore", "indore": "Indore", "lucknow": "Lucknow",
          "chandigarh": "Chandigarh", "thane": "Thane", "navi mumbai": "Navi Mumbai"}

SHIPPER_N = (1, 2, 4, 6)                               # cartons per outer shipper the brand can pick
CLEARANCE = {"low": 5, "medium": 12, "high": 20}      # mm of space per side around the product (box sizing, not cushioning)

CAT_DEFAULTS = {
    "skincare": {"usage": "courier", "weight_band": "lt0.5", "fragility": "medium"},
    "food": {"usage": "courier", "weight_band": "0.5-2", "fragility": "medium"},
    "candles": {"usage": "courier", "weight_band": "0.5-2", "fragility": "high"},
    "apparel": {"usage": "courier", "weight_band": "lt0.5", "fragility": "low"},
    "electronics": {"usage": "courier", "weight_band": "0.5-2", "fragility": "medium"},
    "jewellery": {"usage": "courier", "weight_band": "lt0.5", "fragility": "low"},
    "books": {"usage": "courier", "weight_band": "0.5-2", "fragility": "low"},
}

# Starting points: one tap fills what is packed, how it ships and a typical size; every value shows as an assumption
PRESETS = {
    "skincare_glass": {"label": "Skincare in glass", "hint": "Serums, creams, oils · courier mailer",
                       "fields": {"category": "skincare", "product_name": "Skincare in a glass jar or bottle",
                                  "product_dims": [60, 60, 100], "fragility": "high", "usage": "courier",
                                  "weight_band": "lt0.5", "style": "mailer", "print_look": "logo", "quantity": 1000}},
    "apparel": {"label": "Clothing", "hint": "Folded tees, shirts · flat mailer",
                "fields": {"category": "apparel", "product_name": "Folded clothing", "product_dims": [300, 230, 30],
                           "fragility": "low", "usage": "courier", "weight_band": "lt0.5", "style": "mailer",
                           "print_look": "logo", "quantity": 1000}},
    "food": {"label": "Food jars and pouches", "hint": "Pickles, honey, snacks · courier mailer",
             "fields": {"category": "food", "product_name": "Food jar or pouch", "product_dims": [80, 80, 110],
                        "fragility": "medium", "usage": "courier", "weight_band": "0.5-2", "style": "mailer",
                        "print_look": "logo", "quantity": 1000}},
    "candles": {"label": "Candles and home", "hint": "Glass candle jars · gift mailer",
                "fields": {"category": "candles", "product_name": "Candle in a glass jar", "product_dims": [80, 80, 90],
                           "fragility": "high", "usage": "gift", "weight_band": "0.5-2", "style": "mailer",
                           "print_look": "full", "quantity": 500}},
    "gift_set": {"label": "Premium gift set", "hint": "Hampers, kits · lid-and-base box",
                 "fields": {"category": "other", "product_name": "Gift set", "inner_dims": [250, 180, 80],
                            "fragility": "medium", "usage": "gift", "weight_band": "0.5-2", "style": "telescope",
                            "print_look": "full", "quantity": 500}},
    "retail": {"label": "Retail shelf box", "hint": "One product, printed · tuck-end box",
               "fields": {"category": "skincare", "product_name": "Retail product", "product_dims": [50, 40, 120],
                          "fragility": "low", "usage": "retail", "weight_band": "lt0.5", "style": "tuck_end",
                          "print_look": "full", "quantity": 2000}},
    "electronics": {"label": "Electronics and accessories", "hint": "Earbuds, chargers · courier mailer",
                    "fields": {"category": "electronics", "product_name": "Electronics accessory",
                               "product_dims": [150, 100, 50], "fragility": "medium", "usage": "courier",
                               "weight_band": "lt0.5", "style": "mailer", "print_look": "logo", "quantity": 1000}},
    "bulk": {"label": "Shipping carton, bulk", "hint": "Warehouse, distributors · 5-ply carton",
             "fields": {"category": "other", "product_name": "Bulk goods", "inner_dims": [400, 300, 250],
                        "fragility": "low", "usage": "bulk", "weight_band": "7-15", "stacking": "medium",
                        "style": "rsc", "print_look": "none", "quantity": 500}},
}

# Product size shortcuts by category for the size card (product size in mm, items per box)
SIZE_PRESETS = {
    "skincare": [("30 ml dropper bottle", [35, 35, 100]), ("50 g cream jar", [55, 55, 45]),
                 ("100 ml jar", [60, 60, 60]), ("200 ml bottle", [52, 52, 150]), ("Cream tube", [140, 35, 25])],
    "food": [("250 g pouch", [160, 110, 40]), ("300 g glass jar", [75, 75, 100]), ("Tea tin", [80, 80, 110])],
    "candles": [("200 g candle jar", [75, 75, 85]), ("Reed diffuser", [55, 55, 120])],
    "apparel": [("Folded T-shirt", [300, 230, 30]), ("Folded kurta or shirt", [330, 250, 45])],
    "electronics": [("Earbuds in retail pack", [110, 90, 40]), ("Charger and cable", [150, 90, 35])],
    "jewellery": [("Jewellery pouch", [100, 80, 30])],
    "books": [("A5 book", [210, 148, 25]), ("Notebook", [250, 180, 15])],
}


# ---------------------------------------------------------------- validation

def strength_name(v):
    """19 Dec (BOARD_FROM_STOCK B6): "medium", or "BS 12" for a brand's custom strength."""
    b = pricing.bs_of_key(v)
    if b is not None:
        return f"BS {b:g}"
    return ENUMS["strength"].get(v or "standard", str(v).replace("_", " ")).lower()


def clean(key, v):
    """Validate one field value. Returns the cleaned value or raises ValueError."""
    if v is None or v == "":
        return None
    if key in ("product_dims", "inner_dims"):
        if isinstance(v, dict):
            v = [v.get("l"), v.get("w"), v.get("h")]
        v = [float(x) for x in v][:3]
        lo = MIN_BOX_MM if key == "inner_dims" else 5     # no factory makes a box under 2 cm a side (QA 7)
        if len(v) != 3 or min(v) < lo or max(v) > 1500:
            raise ValueError("size out of range" if len(v) != 3 or max(v) > 1500 else
                             f"A box needs at least {lo // 10} cm ({lo} mm) a side")
        return [round(x, 6) for x in v]          # UNITS_MATRIX U2: never rounded before pricing (1e-6 mm: float noise only)
    if key == "design":
        d = designs.get(v)
        if not d:
            raise ValueError("design")
        return d["code"]
    if key in ("ply",):
        v = int(v)
        if v not in ENUMS["ply"]:
            raise ValueError("ply")
        return v
    if key == "strength":                   # the four named grades, or a factory's own grade key
        v = str(v).strip().lower()
        if v not in ENUMS["strength"] and not pricing.GRADE_KEY.fullmatch(v):
            raise ValueError("strength")
        if v.startswith("bs_") and pricing.bs_of_key(v) is None:      # 20 Dec (audit): a custom BS 3-40 in steps of 0.5 (bs_61, bs_0 refused)
            raise ValueError("strength")
        return v
    if key == "flute":
        v = str(v).upper()
        if v not in ENUMS["flute"]:
            raise ValueError("flute")
        return v
    if key in ENUMS:
        v = str(v)
        if v not in ENUMS[key]:
            raise ValueError(key)
        return v
    if key in ("quantity",):
        v = int(float(v))
        if not 10 <= v <= 1_000_000:
            raise ValueError("quantity")
        return v
    if key == "items_per_box":
        v = int(float(v))
        if not 1 <= v <= 48:
            raise ValueError("items")
        return v
    if key == "print_colours":
        v = int(float(v))
        if not 0 <= v <= 9:
            raise ValueError("colours")
        return v
    if key == "carton_gsm":
        v = int(float(v))
        if not pricing.CARTON_GSM_RANGE[0] <= v <= pricing.CARTON_GSM_RANGE[1]:
            raise ValueError("gsm")
        return v
    if key == "greyboard_mm":                       # rigid board thickness, to 0.1 mm (RIGID_BOARDS_MATRIX R3; was half millimetres)
        v = round(float(v), 1)
        if not pricing.rigid_geo.BOARD_MM[0] <= v <= pricing.rigid_geo.BOARD_MM[1]:
            raise ValueError("greyboard")
        return v
    if key == "needed_in_days":
        v = int(float(v))
        if not 0 <= v <= 365:
            raise ValueError("days")
        return v
    if key == "outer_shipper":
        v = int(float(v))
        if v not in SHIPPER_N and v != 0:
            raise ValueError("shipper")
        return v
    if key == "quantity_breaks":
        v = sorted({int(float(x)) for x in v if 10 <= int(float(x)) <= 1_000_000})
        return v[:5] or None
    if key == "extras":
        v = [x for x in v if x in pricing.EXTRAS]
        return v
    if key == "features":
        v = [x for x in (v if isinstance(v, list) else [v]) if x in FEATURES]
        return list(dict.fromkeys(v))
    if key == "pincode":
        v = re.sub(r"\D", "", str(v))
        if not re.fullmatch(r"[1-9]\d{5}", v):
            raise ValueError("pincode")
        return v
    if key == "wrap_gsm":                           # 17 Dec (RIGID_WRAPS W4): the wrap paper's GSM (a stocked one; the engine checks)
        v = int(round(float(v)))
        if not 40 <= v <= 600:
            raise ValueError("wrap_gsm")
        return v
    if key == "magnet_pairs":                       # M1: magnet pairs a box, 1-6
        v = int(round(float(v)))
        if not 1 <= v <= 6:
            raise ValueError("magnet_pairs")
        return v
    if key == "foil_sq_in":                         # foil area a box, sq in (rigid and mono carton; Quote a job)
        v = round(float(v), 1)
        if not 0.5 <= v <= 200:
            raise ValueError("foil")
        return v
    if key == "inside_colour":                      # corrugated liner inside: brown (default) or white
        v = str(v).strip().lower()
        if v not in ("brown", "white"):
            raise ValueError("inside_colour")
        return v
    if key == "pantone":                            # exact brand colour (one more ink on flexo / offset)
        if isinstance(v, str):
            v = v.strip().lower() in ("1", "true", "yes", "on")
        return bool(v)
    if key in ("product_name", "city", "notes"):
        return str(v).strip()[:120]
    raise ValueError(f"unknown field {key}")


KEEP_IF_USER_SET = {"category", "usage", "fragility"}     # incidental words in chat must not overwrite these


def set_fields(brief, updates, source):
    """Apply validated updates; returns the list of keys that changed."""
    changed = []
    f = brief.setdefault("fields", {})
    for k, v in (updates or {}).items():
        if k not in FIELDS:
            continue
        if source == "rules" and k in KEEP_IF_USER_SET and f.get(k, {}).get("source") not in (None, "suggested", "preset"):
            continue
        try:
            v = clean(k, v)
        except (ValueError, TypeError):
            continue
        if v is None:
            continue
        old = f.get(k, {})
        upgrade = source == "user" and old.get("source") in ("preset", "suggested", None)   # confirmed, same value
        if old.get("value") != v or upgrade:
            f[k] = {"value": v, "source": source, "at": int(time.time())}
            changed.append(k)
        if k in SIZE_KEYS:
            t_ = ((updates or {}).get("_typed") or {}).get(k)          # a size read from text: how it was typed
            if t_:
                keep_typed(brief, k, t_["values"], t_["unit"])
            drop_stale_typed(brief, k)
    return changed


def values(brief):
    return {k: d["value"] for k, d in (brief.get("fields") or {}).items()}


# ---------------------------------------------------------------- suggestions

def weight_kg(band):
    return {"lt0.5": 0.4, "0.5-2": 1.5, "2-7": 5, "7-15": 12, "gt15": 20}.get(band)


def suggest(v, prints=None, routes=None, flutes=None, scope=None):
    """Values (with reasons) for fields the brand has not set. prints / routes: what the factory in scope runs. scope (a factory
    id or a rate card): the print route is the cheapest of the ones that suit the look (24 Dec, user), not a fixed order."""
    s = {}

    def put(k, val, why):
        if v.get(k) is None:
            s[k] = (val, why)

    cat = v.get("category")                   # what is packed sets typical use, weight and fragility
    for k, val in CAT_DEFAULTS.get(cat, {}).items():
        put(k, val, f"typical for {ENUMS['category'][cat].lower()}")
    v = {**v, **{k: x[0] for k, x in s.items()}}

    eff = dict(v)
    usage, band = v.get("usage"), v.get("weight_band")
    kg = weight_kg(band) or 1
    # size: product + clearance, several items side by side
    if v.get("product_dims") and not v.get("inner_dims"):
        L, W, H = sorted(v["product_dims"][:2], reverse=True) + [v["product_dims"][2]]
        n = v.get("items_per_box") or 1
        cols = math.ceil(math.sqrt(n)) if n > 3 else n
        rows = math.ceil(n / cols)
        c = CLEARANCE[v.get("fragility") or "medium"]
        dims = [round(L * cols + 2 * c), round(W * rows + 2 * c), round(H + 1.5 * c)]
        put("inner_dims", dims, f"your product plus about {c} mm of space a side")
    eff.update({k: x[0] for k, x in s.items()})
    # style
    if usage == "retail" and kg > 0.5:
        put("style", "crash_lock", "a crash-lock bottom holds a heavier product on a retail shelf")
    elif usage == "retail":
        put("style", "tuck_end", "a printed product box suits a retail shelf")
    elif usage == "bulk" or kg > 7:
        put("style", "rsc", "a shipping box is strongest and cheapest for heavier or bulk loads")
    elif usage in ("courier", "gift"):
        put("style", "mailer", "a mailer ships without tape and opens like a gift")
    eff.update({k: x[0] for k, x in s.items()})
    # board: ply and strength grade from weight and stacking
    stack = v.get("stacking") or "none"
    if kg > 15 or stack == "heavy" and kg > 7:
        put("ply", 7, "over 15 kg, or heavy loads stacked high, needs 7-ply")
    elif kg > 7 or stack in ("medium", "heavy") or (v.get("fragility") == "high" and usage == "bulk"):
        put("ply", 5, "heavier or stacked loads need 5-ply")
    else:
        put("ply", 3, "3-ply is enough for courier loads up to about 7 kg")
    # the grade steps up within the ply's own range only (the ply already carries the weight): cautious, the
    # factory confirms; the cheapest board that passes a strength check waits for one ECT test per grade
    ply_now = s["ply"][0] if "ply" in s else (v.get("ply") or 3)
    if ply_now <= 3:
        score = (kg > 2) + (stack == "heavy")
    elif ply_now == 5:
        score = (kg > 15) + (stack == "heavy")
    else:
        score = (kg > 25) + (stack == "heavy")
    grade = ["standard", "medium", "heavy", "extra_heavy"][min(score, 3)]
    put("strength", grade, {"standard": "the lightest board is enough for this weight",
                            "medium": "a step up in paper for the weight", "heavy": "heavier papers for the weight and stacking",
                            "extra_heavy": "the heaviest papers, for heavy stacked loads"}[grade])
    put("design_status", "new", "a box made for the first time")
    eff.update({k: x[0] for k, x in s.items()})
    if eff.get("style"):
        inner = eff.get("inner_dims") or [0]
        # 20 Dec (phone bug): the default is a flute the factory in scope makes at this ply (its nearest), never one it can't run
        made = (flutes or {}).get(str(eff.get("ply") or 3)) or []
        fit = lambda f: pricing.nearest_flute(f, made) if made and f not in made else f      # noqa: E731
        if eff.get("fragility") == "high" and (eff.get("ply") or 3) == 3 and max(inner) <= 400:
            put("flute", fit("B"), "B-flute cushions glass and ceramics")   # same as the product path's boards
        else:
            put("flute", fit(pricing.default_flute(eff["style"], inner, eff.get("ply") or 3)),
                "E-flute prints well on mailers; B or C for larger boxes")
    # made of: rules over the factory's routes, never the AI (only with a factory in scope)
    if routes is not None:
        d = designs.get(eff.get("design"))
        allowed = designs.materials_of(d) if d else list(designs.DEFAULT_MATERIALS)
        avail = [r for r in allowed if r in routes]
        retail_light = usage == "retail" and band in (None, "lt0.5")
        if v.get("material") is None:
            if avail == ["card"]:
                put("material", "carton", "this design is made as a mono carton")
            elif "card" in avail and retail_light:
                put("material", "carton", "a light product on a shelf: a printed card carton is cheapest")
        mat = v.get("material") or (s.get("material") or (None,))[0]
        if mat == "carton" and v.get("backing") is None:
            opts = [b for b, r in (("card", "card"), ("flute", "litholam")) if r in avail]
            if opts:                                   # 16 Dec (B2): card where offered; how it ships doesn't change a mono carton
                pick = "card" if "card" in opts else opts[0]
                put("backing", pick, "card only is the lightest and cheapest" if pick == "card" else "made on flute at this factory")
    eff.update({k: x[0] for k, x in s.items()})
    mat_now = eff.get("material")
    if isinstance(prints, dict):                    # 16 Dec (BRAND_MATRIX D3): this box type's own presses, never another type's
        prints = prints.get("rigid" if is_rigid(eff) else "carton" if mat_now == "carton" else "corrugated") or []
    # look → print route
    look, q = v.get("print_look"), v.get("quantity") or 1000
    rank = (lambda have: PRINT_RANK(scope, dict(eff), have, look)) if PRINT_RANK and scope is not None and look in ("logo", "full") else None

    def pick(order):                            # (route, why it if it was picked on price over the usual order)
        first, m = _pick_print(order, prints), _pick_print(order, prints, rank)
        return m, (None if m == first else f"{ENUMS['print_method'].get(m, m)} is the lowest price for this box here")
    handled = look in ("logo", "full") and (mat_now == "carton" or v.get("material") == "corrugated")
    if look in ("logo", "full") and mat_now == "carton":            # a mono carton prints offset (or digital)
        m, cheap = pick(["offset", "digital"] if q >= 500 or look == "logo" else ["digital", "offset"])
        put("print_method", m, cheap or ("a mono carton is printed offset" if m == "offset" else "printed digitally"))
        put("print_colours", 4 if look == "full" else 1, "full colour (CMYK)" if look == "full" else "one-colour logo")
        put("coverage", "full" if look == "full" else "logo", "full surface" if look == "full" else "logo only")
    elif look in ("logo", "full") and v.get("material") == "corrugated":   # plain board: no litho-lam
        m, cheap = pick(["flexo", "digital", "screen"] if look == "logo" else ["digital", "flexo"])
        put("print_method", m, cheap or "printed on the board")
        put("print_colours", 1 if look == "logo" else 4, "one-colour logo" if look == "logo" else "full colour")
        put("coverage", "logo" if look == "logo" else "full", "logo only" if look == "logo" else "full surface")
    if handled:
        pass
    elif look == "none":
        put("print_method", "none", "no print")
    elif look == "logo":
        m, cheap = pick(["flexo", "digital", "offset", "screen"])
        put("print_method", m, cheap or {"flexo": "flexo is the low-cost route for a logo in 1–2 colours",
                                         "digital": "printed digitally: this factory has no flexo",
                                         "offset": "printed offset: this factory has no flexo",
                                         "screen": "screen printed: this factory has no flexo"}[m])
        put("print_colours", 1, "one-colour logo")
        put("coverage", "logo", "logo only")
    elif look == "full":
        m, cheap = pick(["offset", "digital", "flexo"] if q >= 500 else ["digital", "offset", "flexo"])
        if cheap:
            put("print_method", m, cheap)
        elif m == "offset":
            put("print_method", "offset", "full colour at 500+ boxes is printed offset"
                if q >= 500 else "printed offset: this factory has no digital press")
        elif m == "digital":
            put("print_method", "digital", "digital print is cheapest for full colour under 500 boxes"
                if q < 500 else "printed digitally: this factory has no offset press")
        else:
            put("print_method", "flexo", "printed flexo: this factory has no offset or digital press")
        put("print_colours", 4, "full colour (CMYK)")
        put("coverage", "full", "full surface")
    eff.update({k: x[0] for k, x in s.items()})
    put("board_colour", "white" if look == "full" else "kraft",
        "white board for full colour" if look == "full" else "natural brown kraft")
    put("print_sides", "outside", "outside print")
    put("finish", "none", "no finish")
    # inserts are an add-on, never assumed: only 20-38% of factories make them, so assuming one shrinks the quote pool
    n = v.get("items_per_box") or 1
    put("insert", "none", "add a partition if items must not touch (fewer factories make them)"
        if v.get("fragility") == "high" and n > 1 else "no insert")
    if v.get("quantity"):
        put("quantity_breaks", pricing.default_breaks(v["quantity"]), "three price breaks")
    return s


PRINT_RANK = None      # 24 Dec (user): set by the server: (scope, eff, methods, look) -> the methods cheapest first, or None


def _pick_print(order, prints, rank=None):
    """The print route for this look: of the routes in order that the factory in scope runs (all, if no factory), the cheapest
    for this box (rank: the server prices each, 24 Dec), else the first in order."""
    if prints:
        have = [m for m in order if m in prints]
        if len(have) > 1 and rank:
            try:
                ranked = rank(have)
            except Exception:                   # a box that can't be priced yet keeps the order
                ranked = None
            if ranked:
                return ranked[0]
        if have:
            return have[0]
    return order[0]


PLAIN_EXTRAS = ("foil", "emboss", "deboss", "textured")   # on a plain rigid wrap: no ink needed


MIN_BOX_MM = 20


def is_rigid(eff):
    """A rigid box: chosen as the material, or a design only made rigid (R-*)."""
    return eff.get("material") == "rigid" or bool(designs.rigid_only(designs.get(eff.get("design")) or {}))


def effective(brief):
    v = values(brief)
    d = designs.get(v.get("design"))
    if d:                                   # a chosen design decides the style and the family
        v["style"], v["family"] = d["base"], d["family"]
    sug = suggest(v, brief.get("maker_prints_by_type") or brief.get("maker_prints"), brief.get("maker_routes"), brief.get("maker_flutes"),
                  scope=brief.get("maker_rc") or brief.get("maker_id"))
    eff = dict(v)
    eff.update({k: x[0] for k, x in sug.items()})
    if brief.get("size_unit"):
        eff["size_unit"] = brief["size_unit"]   # display only: never priced (pricing_spec lists its keys)
    if eff.get("print_look") == "none":     # a plain box carries no print extras, whatever an older choice left
        eff["print_sides"], eff["finish"] = "outside", "none"
        eff["extras"] = [x for x in eff.get("extras") or [] if is_rigid(eff) and x in PLAIN_EXTRAS]
        eff.pop("print_colours", None)
        eff.pop("coverage", None)
    return eff, sug


def pricing_spec(eff):
    keys = ["design", "style", "inner_dims", "quantity", "quantity_breaks", "material", "backing", "carton_board",
            "carton_gsm", "greyboard_mm", "wrap", "closure", "board_kind", "inside_wrap", "ply", "flute", "board_colour", "kraft_shade", "strength",
            "print_method", "print_colours", "pantone", "print_sides", "lam_sides", "coverage", "finish", "extras", "features", "insert",
            "items_per_box", "design_status", "pincode", "city", "foil_sq_in", "inside_colour", "wrap_gsm", "magnet_pairs"]
    return {k: eff.get(k) for k in keys if eff.get(k) is not None}


def missing_for_quote(eff):
    need = []
    if not eff.get("style"):
        need.append("box style")
    if not eff.get("inner_dims"):
        need.append("size")
    if not eff.get("quantity"):
        need.append("quantity")
    if not eff.get("print_look") and not eff.get("print_method"):
        need.append("look")
    return need


# ---------------------------------------------------------------- questions

def _done(slot, v, brief):
    skipped = brief.get("skipped") or []
    if slot in skipped:
        return True
    look = v.get("print_look") or ("none" if v.get("print_method") == "none" else
                                   "full" if v.get("print_method") in ("offset", "digital") else
                                   "logo" if v.get("print_method") == "flexo" else None)
    return {
        "product": bool(v.get("product_name") or v.get("category")),
        "usage": bool(v.get("usage")),
        "size": bool(v.get("product_dims") or v.get("inner_dims")),
        "weight": bool(v.get("weight_band")),
        "stacking": bool(v.get("stacking")) or not (v.get("usage") == "bulk" or
                                                  v.get("weight_band") in ("2-7", "7-15", "gt15")),
        "repeat": bool(v.get("design_status")),
        "features": v.get("features") is not None,
        "style": bool(v.get("style")),
        "quantity": bool(v.get("quantity")),
        "look": bool(look),
        "finish": bool(v.get("finish")) or look == "none",
        "insert": bool(v.get("insert")) or not (v.get("fragility") == "high" or (v.get("items_per_box") or 1) > 1),
        "delivery": bool(v.get("city") or v.get("pincode")),
        "timeline": v.get("needed_in_days") is not None,
        "artwork": bool(v.get("artwork")) or look == "none" or bool((brief.get("assets") or {}).get("logo")),
    }.get(slot, False)


BRAND_CHAT_FINISHES = ("none", "matte_lam", "gloss_lam", "varnish")      # what the chat offers; a factory's own extra finishes show in the Look step
ORDER = ["product", "usage", "size", "weight", "stacking", "style", "quantity", "repeat", "look", "finish",
         "insert", "features", "delivery", "timeline", "artwork"]


def _old_next_slot(brief):
    v = values(brief)
    for slot in ORDER:
        if not _done(slot, v, brief):
            return slot
    return "review"


def _field_question(slot, brief):
    eff, sug = effective(brief)
    v = values(brief)
    if slot == "product":
        return "What are you packing? Tell me the product, or attach a photo and I'll take it from there."
    if slot == "usage":
        return "How will these boxes be used?"
    if slot == "size":
        return ("What's the size of the product, with any wrapping? Length × width × height is fine, "
                "and I'll add the right padding. If you already know the box's inside size, choose \"Box inside size\".")
    if slot == "weight":
        return "Roughly how heavy is one packed box?"
    if slot == "style":
        rec = sug.get("style")
        if rec:
            return (f"I'd go with a **{ENUMS['style'][rec[0]].lower()}**: {rec[1]}. Shall we use that, "
                    "or would you like another style?")
        return "Which box style do you have in mind?"
    if slot == "quantity":
        return "How many boxes for the first order? I'll also price two larger quantities so you can compare."
    if slot == "look":
        return "How should the box look on the outside?"
    if slot == "finish":
        return "Any finish over the print? Lamination protects the print and gives a matte or glossy feel."
    if slot == "insert":
        n = v.get("items_per_box") or 1
        return (f"{n} items in one box" if n > 1 else "It's fragile") + \
            ", so something inside to hold it still may help. Want a partition or an insert?"
    if slot == "stacking":
        return "Will the boxes be stacked in storage or transit? It decides how strong the board must be."
    if slot == "repeat":
        return "Is this a new design, or a reorder of a box a factory already makes for you?"
    if slot == "features":
        return ("Anything cut into the box? A window shows the product, handle holes help with heavy boxes, "
                "a tear strip makes opening easy, vents let produce breathe.")
    if slot == "delivery":
        return "Where should the boxes be delivered? A city or 6-digit pincode lets factories add freight."
    if slot == "timeline":
        return "When do you need the boxes in hand?"
    if slot == "artwork":
        return "Do you have artwork ready? Attach your logo and I'll put it on the 3D preview."
    return ("That's everything factories need. Check the spec on the right and tap **Get quotes**. "
            "Each factory's rate card gives an instant price, and the factory confirms it.")


def _field_options(slot, brief):
    eff, sug = effective(brief)

    def chips(enum, rec=None, kind="chips", hints=None, only=None):
        return {"slot": slot, "kind": kind, "items": [
            {"label": lab, "value": key, "recommended": key == rec, "hint": (hints or {}).get(key)}
            for key, lab in ENUMS[enum].items() if only is None or key in only]}

    if slot == "product":
        o = chips("category")
        o["text_hint"] = "e.g. 2 glass jars of face cream"
        o["upload"] = True
        return o
    if slot == "usage":
        return chips("usage", kind="cards", hints={"courier": "Shipped to the buyer by courier",
                                                   "retail": "Sits on a shop shelf", "gift": "Gifts and hampers",
                                                   "bulk": "Master cartons, warehouse, distributors"})
    if slot == "size":
        return {"slot": slot, "kind": "dims", "modes": [{"value": "product", "label": "Product size"},
                                                        {"value": "inside", "label": "Box inside size"}],
                "unit": "cm", "allow_skip": False}
    if slot == "weight":
        return chips("weight_band")
    if slot == "style":
        rec = sug.get("style", (eff.get("style"),))[0]
        return chips("style", rec=rec, kind="cards", hints={
            "mailer": "Self-locking lid, no tape, great unboxing", "rsc": "Standard taped carton, lowest cost",
            "tuck_end": "Printed retail box, tuck flaps top and bottom",
            "crash_lock": "Bottom locks itself; holds heavier products", "hsc": "Open top, for trays and display",
            "fol": "Flaps overlap fully; extra strong top and bottom", "telescope": "Separate lid over a base; premium feel",
            "tray": "Shallow open tray, no glue", "sleeve": "Tube that slides over a tray or product"})
    if slot == "quantity":
        return {"slot": slot, "kind": "number", "items": [{"label": f"{q:,}", "value": q} for q in
                                                          (100, 250, 500, 1000, 2000, 5000)],
                "placeholder": "Other quantity"}
    if slot == "look":
        return chips("print_look", kind="cards", hints={"none": "Plain kraft or white, lowest cost",
                                                        "logo": "Flexo print, low cost",
                                                        "full": "Photos, solid colours: offset or digital"})
    if slot == "finish":
        return chips("finish", only=BRAND_CHAT_FINISHES)
    if slot == "insert":
        return chips("insert", rec=sug.get("insert", (None,))[0], only=[k for k in ENUMS["insert"] if k != "velvet"])
    if slot == "stacking":
        return chips("stacking")
    if slot == "repeat":
        return chips("design_status")
    if slot == "features":
        return {"slot": slot, "kind": "chips", "items": [{"label": "Nothing cut in", "value": "none"}] +
                [{"label": lab, "value": k} for k, lab in FEATURES.items()]}
    if slot == "delivery":
        return {"slot": slot, "kind": "text", "placeholder": "City or 6-digit pincode",
                "items": [{"label": c, "value": c} for c in ("Bengaluru", "Mumbai", "Delhi", "Pune", "Hyderabad", "Chennai")]}
    if slot == "timeline":
        return {"slot": slot, "kind": "chips", "items": [{"label": "Within 10 days", "value": 10},
                                                         {"label": "Within 15 days", "value": 15},
                                                         {"label": "Within 30 days", "value": 30},
                                                         {"label": "Flexible", "value": 0}]}
    if slot == "artwork":
        return {"slot": slot, "kind": "chips", "upload": True, "items": [
            {"label": "Attach my logo", "value": "__upload__"},
            {"label": "Print-ready file later", "value": "print_ready"},
            {"label": "Draft design", "value": "draft"}, {"label": "Need design help", "value": "none"}]}
    return {"slot": "review", "kind": "chips", "items": [{"label": "Get quotes", "value": "__submit__", "recommended": True},
                                                         {"label": "Change something", "value": "__edit__"}]}


def _field_apply(brief, slot, value):
    """A chip or form answer → field updates. Returns changed keys."""
    if value == "__skip__":
        brief.setdefault("skipped", []).append(slot)
        return []
    up = {}
    if slot == "product":
        up["category"] = value
    elif slot == "usage":
        up["usage"] = value
    elif slot == "size":
        unit = (value or {}).get("unit", "cm")
        nums = [value[x] for x in ("l", "w", "h")]
        key = "inner_dims" if value.get("mode") == "inside" else "product_dims"
        up[key] = to_mm(nums, unit)
        keep_typed(brief, key, nums, unit)
    elif slot == "weight":
        up["weight_band"] = value
    elif slot == "style":
        up["style"] = value
    elif slot == "quantity":
        up["quantity"] = value
    elif slot == "look":
        up["print_look"] = value
    elif slot == "finish":
        up["finish"] = value
    elif slot == "insert":
        up["insert"] = value
    elif slot == "stacking":
        up["stacking"] = value
    elif slot == "repeat":
        up["design_status"] = value
    elif slot == "features":
        cur = values(brief).get("features") or []
        up["features"] = [] if value == "none" else cur + [value]
    elif slot == "delivery":
        up.update(parse_text(str(value), "delivery"))
        if not up:
            up["city"] = str(value)
    elif slot == "timeline":
        up["needed_in_days"] = value
    elif slot == "artwork":
        up["artwork"] = value
    return set_fields(brief, up, "user")


# ---------------------------------------------------------------- short flow: start → essentials → price

USER_SOURCES = {"user", "chat", "rules", "image"}
KNOWN_SOURCES = USER_SOURCES | {"preset"}
# How well each style serves each purpose (0 = wrong box for it). Used to adapt presets and rank recommendations.
STYLE_FIT = {
    "courier": {"mailer": 3, "rsc": 3, "fol": 2, "crash_lock": 2, "tuck_end": 1, "telescope": 1, "hsc": 0, "tray": 0, "sleeve": 0},
    "retail": {"tuck_end": 3, "crash_lock": 3, "sleeve": 2, "mailer": 2, "telescope": 2, "tray": 1, "rsc": 0, "hsc": 1, "fol": 0},
    "gift": {"telescope": 3, "mailer": 3, "sleeve": 2, "tuck_end": 2, "tray": 2, "crash_lock": 1, "rsc": 0, "hsc": 0, "fol": 0},
    "bulk": {"rsc": 3, "fol": 3, "hsc": 2, "telescope": 1, "tray": 1, "mailer": 1, "tuck_end": 0, "crash_lock": 0, "sleeve": 0},
}
USE_SHORT = {"courier": "courier", "retail": "shelf", "gift": "gifting", "bulk": "bulk"}
PURPOSE_WHY = {
    "courier": "survives courier handling", "retail": "stands well on a shelf",
    "gift": "opens like a gift", "bulk": "stacks and ships in bulk"}


def why_not(reasons):
    """Rate-card reasons in plain words: 'doesn't make the lid-and-base box and doesn't print full colour'."""
    out = []
    for r in reasons or []:
        m = re.match(r"Does not make this style \((.+)\)", r)
        if m:
            out.append(f"doesn't make the {m.group(1)}")
            continue
        m = re.match(r"Does not make (\d)-ply board", r)
        if m:
            out.append(f"doesn't make {m.group(1)}-ply board")
            continue
        m = re.match(r"No (\w+)-flute", r)
        if m:
            out.append(f"doesn't run {m.group(1)}-flute board")
            continue
        out.append({"No offset / litho-lam printing": "doesn't print full colour (offset)",
                    "No flexo printing": "doesn't do flexo (logo) printing", "No digital printing": "doesn't print digitally",
                    "Box is larger than the biggest sheet": "can't fit a box this big on its machines",
                    "Does not strip cut-outs (windows, handles, vents)": "doesn't cut windows, handles or vents",
                    "No window patching": "doesn't fit window film"}.get(r, r[0].lower() + r[1:]))
    return " and ".join(out) or "can't make this exact box"


def best_style(usage, allowed, current=None):
    """The style that best serves the purpose among the ones a factory makes."""
    fit = STYLE_FIT.get(usage or "courier", STYLE_FIT["courier"])
    ranked = sorted(allowed, key=lambda st: (-fit.get(st, 0), st != current))
    return ranked[0] if ranked else current
STYLE_HINTS = {
    "mailer": "Self-locking lid, no tape, great unboxing", "rsc": "Standard taped carton, lowest cost",
    "tuck_end": "Printed retail box, tuck flaps top and bottom", "crash_lock": "Bottom locks itself; holds heavier products",
    "hsc": "Open top, for trays and display", "fol": "Flaps overlap fully; extra strong top and bottom",
    "telescope": "Separate lid over a base; premium feel", "tray": "Shallow open tray, no glue",
    "sleeve": "Tube that slides over a tray or product"}
CHANGEABLE = {"style": "Box style", "inner_dims": "Size", "quantity": "Quantity", "print_look": "Look",
              "finish": "Finish", "strength": "Board", "insert": "Insert", "features": "Cut-outs",
              "design_status": "New or reorder", "weight_band": "Weight"}


def _src(brief, k):
    return ((brief.get("fields") or {}).get(k) or {}).get("source")


def started(brief):
    v = values(brief)
    return bool(brief.get("preset") or v.get("style") or v.get("category") or v.get("product_name")
                or v.get("product_dims") or v.get("inner_dims"))


def need_weight(brief):
    eff, _ = effective(brief)
    return not eff.get("weight_band")


def essentials_pending(brief):
    if brief.get("essentials_done"):
        return False
    given = lambda *ks: any(_src(brief, k) in USER_SOURCES for k in ks)
    return not (given("product_dims", "inner_dims") and given("quantity") and given("print_look", "print_method"))


def style_not_made(brief):
    """The name of the box the brand asked for when the factory in scope doesn't make it, else None."""
    st, allowed = values(brief).get("style"), brief.get("maker_styles")
    if st and allowed and st not in allowed and _src(brief, "style") in USER_SOURCES:
        return ENUMS["style"][st].lower()
    return None


def style_mismatch(brief):
    """The brand picked a box type that poorly suits the purpose it gave (and hasn't chosen to keep it)."""
    v = values(brief)
    if brief.get("style_kept") or _src(brief, "style") not in USER_SOURCES or _src(brief, "usage") not in USER_SOURCES:
        return False
    return STYLE_FIT.get(v.get("usage"), {}).get(v.get("style"), 3) <= 1


# Typical box for each purpose: prices recommendations before the brand has given a size
TYPICAL = {"courier": {"inner_dims": [250, 200, 80], "quantity": 1000, "print_look": "logo"},
           "gift": {"inner_dims": [250, 180, 80], "quantity": 500, "print_look": "full"},
           "retail": {"inner_dims": [60, 50, 130], "quantity": 2000, "print_look": "full"},
           "bulk": {"inner_dims": [400, 300, 250], "quantity": 500, "print_look": "none"}}


def next_slot(brief, fit=None):
    """fit(brief) -> True when the factory in scope can make the box (None: no factory in scope)."""
    if brief.get("unit_check"):
        return "unit"
    if brief.get("change_field"):
        return "choose"
    if brief.get("submitted") and not brief.get("after_done"):
        return "after"
    by_purpose = brief.get("pick_by_purpose") and not values(brief).get("style")
    if not started(brief) and not by_purpose:
        return "start"
    if by_purpose:                         # "Don't see your box?": purpose first, then the boxes this factory makes
        return "recommend" if _src(brief, "usage") in KNOWN_SOURCES else "purpose"
    gone = style_not_made(brief)
    if fit and gone:                       # the brand asked for a box this factory doesn't make: ask why first
        brief["fit_why"] = [f"Does not make this style ({gone})"]
        return "recommend" if _src(brief, "usage") in KNOWN_SOURCES else "purpose"
    if essentials_pending(brief):
        return "essentials"
    if fit and not fit(brief):
        return "recommend" if _src(brief, "usage") in KNOWN_SOURCES else "purpose"
    if fit and style_mismatch(brief):
        return "recommend"
    return "quote"


UNIT_MM = {"in": 25.4, "cm": 10, "mm": 1}       # exact: 1 inch is 25.4 mm by definition
SIZE_KEYS = ("inner_dims", "product_dims")


def to_mm(nums, unit):
    """UNITS_MATRIX U2: a size typed in any unit, in mm, exactly (never rounded before it is priced)."""
    return [round(float(x) * UNIT_MM.get(unit, 10), 6) for x in nums]


def keep_typed(brief, key, nums, unit):
    """U3: remember how a size was typed, so it is shown back exactly as typed ("12.25 × 10 × 6 in")."""
    if unit in UNIT_MM and nums and len(nums) == 3:
        brief.setdefault("typed", {})[key] = {"values": [float(x) for x in nums], "unit": unit}


def typed_matches(t, dims):
    return bool(t) and dims is not None and len(dims) == 3 and all(abs(a - b) < 1e-4 for a, b in zip(to_mm(t["values"], t["unit"]), dims))


def drop_stale_typed(brief, key):
    """A size changed any other way (a suggestion, a courier trim, mm typed) no longer has the typed numbers."""
    t = (brief.get("typed") or {}).get(key)
    v = ((brief.get("fields") or {}).get(key) or {}).get("value")
    if t and not typed_matches(t, v):
        brief["typed"].pop(key, None)


def _num_text(x, dp):
    return f"{round(x, dp):.{dp}f}".rstrip("0").rstrip(".") if dp else f"{round(x):d}"


def size_text(dims, unit=None, typed=None):
    """A size in the brand's own unit (the one they typed: QA 20), inches by default (founder, Dec). U3/U4: exactly as typed
    when the numbers were typed in that unit; else inches to 2 decimals, cm to 1, mm to 0.1, trailing zeros dropped."""
    u = unit if unit in UNIT_MM else "in"
    for t_ in ([typed] if typed and "values" in typed else list((typed or {}).values())):     # one typed size, or a brief's
        if t_ and t_.get("unit") == u and typed_matches(t_, dims):
            return " × ".join(_num_text(x, 3) for x in t_["values"]) + f" {u}"
    dp = {"in": 2, "cm": 1, "mm": 1}[u]
    return " × ".join(_num_text(d / UNIT_MM[u], dp) for d in dims) + f" {u}"


def brand_describe(key, value, brief=None):
    """20 Dec (audit): a value as a brand reads it: sizes in the unit they typed (inches by default), a design by its name
    (no FEFCO code); everything else as describe()."""
    b = brief or {}
    if key in ("product_dims", "inner_dims") and isinstance(value, (list, tuple)) and len(value) == 3:
        return size_text(value, b.get("size_unit"), b.get("typed"))
    if key == "design":
        d = designs.get(value)
        return d["name"] if d else str(value)
    return describe(key, value)


def unit_in(text):
    """The unit a size was typed in: "20 x 15 x 10 cm" -> cm; Hindi सेमी / मिमी / इंच too. None if no size unit."""
    t = (text or "").lower()
    if re.search(r"\d\s*(cm|cms|centimet|सेमी|से\.?\s?मी)", t):
        return "cm"
    if re.search(r"\d\s*(mm|millimet|मिमी|मि\.?\s?मी)", t):
        return "mm"
    if re.search(r"\d\s*(in\b|inch|\"|इंच)", t):
        return "in"
    return None


def _cm(dims, unit=None):
    return size_text(dims, unit)


def assumptions(brief):
    """The choices that shape the price, each marked as the brand's or as our assumption."""
    eff, sug = effective(brief)
    f = brief.get("fields") or {}
    out = []

    def add(key, text, why=None):
        src = (f.get(key) or {}).get("source", "suggested")
        out.append({"key": key, "label": CHANGEABLE.get(key, key), "text": text,
                    "assumed": src not in USER_SOURCES, "why": why or (sug.get(key) or (None, None))[1]})
    if eff.get("style"):
        add("style", ENUMS["style"][eff["style"]])
    if eff.get("inner_dims"):
        if eff.get("product_dims") and _src(brief, "inner_dims") not in USER_SOURCES:
            c = CLEARANCE[eff.get("fragility") or "medium"]
            add("inner_dims", f"inside {_cm(eff['inner_dims'], eff.get('size_unit'))}",
                f"product {_cm(eff['product_dims'], eff.get('size_unit'))} × {eff.get('items_per_box') or 1}, plus {c} mm space a side")
            out[-1]["assumed"] = _src(brief, "product_dims") not in USER_SOURCES
        else:
            add("inner_dims", f"inside {_cm(eff['inner_dims'], eff.get('size_unit'))}")
    if eff.get("quantity"):
        add("quantity", f"{eff['quantity']:,} boxes")
    if eff.get("print_look"):
        add("print_look", ENUMS["print_look"][eff["print_look"]])
    if eff.get("ply"):
        add("strength", f"{eff['ply']}-ply, {strength_name(eff.get('strength'))} board",
            sug.get("strength", (None, None))[1] or sug.get("ply", (None, None))[1])
    add("finish", ENUMS["finish"][eff.get("finish") or "none"])
    add("insert", ENUMS["insert"][eff.get("insert") or "none"])
    add("features", describe("features", eff.get("features") or []))
    add("design_status", ENUMS["design_status"][eff.get("design_status") or "new"])
    return out


def assumption_line(brief):
    return "; ".join(a["text"] for a in assumptions(brief) if a["assumed"]
                     and a["key"] not in ("insert", "features", "design_status", "finish"))


def start_ack(brief):
    p = PRESETS.get(brief.get("preset"))
    if p and brief.get("maker_styles") and p["fields"].get("style") not in brief["maker_styles"]:
        orig = ENUMS["style"].get(p["fields"].get("style"), "")
        return (f"Starting from **{p['label'].lower()}**. {brief.get('maker_name', 'This factory')} doesn't make a "
                f"{orig.lower()}, so I picked their closest box. I've assumed: {assumption_line(brief)}. "
                "Change anything in the card below or on the right.")
    if p:
        return (f"Starting from **{p['label'].lower()}**. I've assumed: {assumption_line(brief)}. "
                "Change anything in the card below or on the right.")
    v = values(brief)
    if v.get("style"):
        return f"A **{ENUMS['style'][v['style']].split(' (')[0].lower()}**."
    return ""


def question(slot, brief):
    if slot == "start":
        maker = brief.get("maker_name")
        return ((f"Pick a box {maker} makes" if maker else "Pick a box type") +
                ", or start from what you're packing if you're not sure which box. You can also just type it, e.g. "
                "*\"2 glass jars of face cream, 1000 boxes, logo print\"*.")
    if slot == "essentials":                   # name only what is still missing (founder, 8 Dec: it re-asked the size)
        words = {"size": "the size", "quantity": "how many", "look": "how the box should look"}
        need = [words[k] for k in missing_for_quote(effective(brief)[0]) if k in words] or list(words.values())
        n = {1: "One more thing", 2: "Two quick things", 3: "Three quick things"}[len(need)]
        return f"{n} and your price appears: " + (need[0] if len(need) == 1 else ", ".join(need[:-1]) + ", and " + need[-1]) + "."
    if slot == "unit":
        n = brief["unit_check"]["nums"]
        return f"Is {' × '.join(f'{x:g}' for x in n)} in centimetres, inches or millimetres?"
    if slot == "choose":
        k = brief["change_field"]
        return {"inner_dims": "What's the box's inside size?", "quantity": "How many boxes?",
                "features": "Anything cut into the box? Tap to add."}.get(k, f"Choose the {CHANGEABLE.get(k, k).lower()}:")
    if slot in ("purpose", "recommend"):
        maker = brief.get("maker_name") or "This factory"
        why = why_not(brief.get("fit_why"))
        if slot == "purpose" and not brief.get("fit_why") and brief.get("pick_by_purpose"):
            return f"What is the box mainly for? I'll show the boxes {maker} makes that suit it."
        if slot == "purpose":
            return (f"{maker} {why}. What is the box mainly for? "
                    "I'll suggest the boxes they can make that suit it.")
        use = values(brief).get("usage") or "courier"
        eff, _ = effective(brief)
        typ = ""
        if missing_for_quote(eff):
            t = TYPICAL.get(use, TYPICAL["courier"])
            typ = (f" Prices are for a typical {_cm(eff.get('inner_dims') or t['inner_dims'])} box, "
                   f"{eff.get('quantity') or t['quantity']:,} of them; your size and quantity come next.")
        if style_mismatch(brief):
            st = values(brief)["style"]
            return (f"A {ENUMS['style'][st].split(' (')[0].lower()} isn't the best fit for {ENUMS['usage'][use].lower()}. "
                    f"For a box that {PURPOSE_WHY.get(use, 'does the job')}, {maker} can make these. "
                    "Or keep your choice. Hover over one to see it in 3D.")
        lead = f"{maker} {why}. For a box that" if brief.get("fit_why") else "For a box that"
        return (f"{lead} {PURPOSE_WHY.get(use, 'does the job')}, here is what {maker if not brief.get('fit_why') else 'they'} "
                f"make{'s' if not brief.get('fit_why') else ''} for you, priced from their rate card."
                f"{typ} Hover over one to see it in 3D, or tap to use it.")
    if slot == "after" and brief.get("after_asked"):
        return "Anything else for the factories?"
    if slot == "after":
        return ("Sent. While factories confirm, a few optional details help them: when you need the boxes, "
                "your logo for the preview, and whether you'd like a sample first.")
    line = assumption_line(brief)
    return ((f"Here's your instant price from {brief['maker_name']}." if brief.get("maker_name") else
             "Here are instant quotes from every factory that can make it.") +
            (f" I assumed {line[0].lower() + line[1:]}." if line else "") +
            " Change anything and the quotes update as you go.")


def options(slot, brief):
    eff, sug = effective(brief)
    if slot == "start":
        return {"slot": "start", "kind": "start",
                "presets": [{"value": k, "label": p["label"], "hint": p["hint"]} for k, p in PRESETS.items()],
                "styles": [{"value": k, "label": lab, "hint": STYLE_HINTS.get(k),
                            "best_for": [USE_SHORT[u] for u, fit in STYLE_FIT.items() if fit.get(k, 0) >= 3]}
                           for k, lab in ENUMS["style"].items()],
                "upload": True}
    if slot == "essentials":
        mode = "inside" if (eff.get("inner_dims") and not eff.get("product_dims")) or \
                           (_src(brief, "style") == "user" and not eff.get("category")) else "product"
        dims = eff.get("product_dims") if mode == "product" else eff.get("inner_dims")
        return {"slot": "essentials", "kind": "essentials",
                "size": {"mode": mode, "unit": "cm", "value": [round(d / 10, 1) for d in dims] if dims else None,
                         "assumed": not any(_src(brief, k) in USER_SOURCES for k in ("product_dims", "inner_dims")),
                         "presets": [{"label": lab, "value": [d / 10 for d in dm]}
                                     for lab, dm in SIZE_PRESETS.get(eff.get("category"), [])],
                         "items": eff.get("items_per_box") or 1},
                "quantity": {"value": eff.get("quantity") or 1000, "items": [250, 500, 1000, 2000, 5000]},
                "look": {"value": eff.get("print_look") or "logo",
                         "items": [{"value": k, "label": lab, "hint": {"none": "Plain kraft or white",
                                                                       "logo": "Flexo, low cost",
                                                                       "full": "Photos and solid colours"}[k]}
                                   for k, lab in ENUMS["print_look"].items()]},
                "purpose": {"value": None, "items": [{"value": k, "label": lab} for k, lab in ENUMS["usage"].items()]}
                if _src(brief, "style") in USER_SOURCES and _src(brief, "usage") not in KNOWN_SOURCES else None,
                "weight": {"value": eff.get("weight_band"), "items": [{"value": k, "label": lab}
                                                                       for k, lab in ENUMS["weight_band"].items()]}
                if need_weight(brief) else None}
    if slot == "unit":
        return {"slot": "unit", "kind": "chips", "items": [{"label": "Centimetres", "value": "cm"},
                                                           {"label": "Inches", "value": "in"},
                                                           {"label": "Millimetres", "value": "mm"}]}
    if slot == "choose":
        k = brief["change_field"]
        if k == "inner_dims":
            d = eff.get("inner_dims")
            return {"slot": "choose", "kind": "dims", "modes": [{"value": "inside", "label": "Box inside size"},
                                                                {"value": "product", "label": "Product size"}],
                    "unit": "cm", "value": [round(x / 10, 1) for x in d] if d else None}
        if k == "quantity":
            return {"slot": "choose", "kind": "number", "items": [{"label": f"{q:,}", "value": q}
                                                                  for q in (250, 500, 1000, 2000, 5000)],
                    "placeholder": "Other quantity"}
        if k == "features":
            cur = eff.get("features") or []
            return {"slot": "choose", "kind": "chips", "items": [{"label": "Nothing cut in", "value": "none"}] +
                    [{"label": lab + (" ✓" if f_ in cur else ""), "value": f_} for f_, lab in FEATURES.items()]}
        enum = {"strength": "strength", "design_status": "design_status", "weight_band": "weight_band"}.get(k, k)
        hints = {"style": STYLE_HINTS,
                 "insert": {"partition": "Fewer factories make these (about 2 in 5)",
                            "insert": "Fewer factories make these (about 1 in 5)"},
                 "design_status": {"repeat": "Same box as before", "modified": "A small change to a box made before"}}
        o = {"slot": "choose", "kind": "cards" if k == "style" else "chips",
             "items": [{"value": key, "label": lab, "hint": hints.get(k, {}).get(key), "recommended": key == eff.get(k)}
                       for key, lab in ENUMS[enum].items()]}
        return o
    if slot == "purpose":
        return {"slot": "purpose", "kind": "chips", "items": [{"label": lab, "value": k} for k, lab in ENUMS["usage"].items()],
                "placeholder": "Or describe it, e.g. Diwali hampers for corporate clients"}
    if slot == "recommend":
        return {"slot": "recommend", "kind": "recommend", "items": []}            # the server fills these from the rate card
    if slot == "after":
        v = values(brief)
        items = []
        if v.get("needed_in_days") is None:
            items += [{"label": "Need in 10 days", "value": "days:10"}, {"label": "15 days", "value": "days:15"},
                      {"label": "30 days", "value": "days:30"}, {"label": "Flexible", "value": "days:0"}]
        if not v.get("sample"):
            items.append({"label": "I'd like a printed sample", "value": "sample:printed"})
        if not (brief.get("assets") or {}).get("logo"):
            items.append({"label": "Attach my logo", "value": "__upload__"})
        return {"slot": "after", "kind": "chips", "upload": True,
                "items": items + [{"label": "That's all", "value": "done"}]}
    if brief.get("submitted"):
        actions = [{"label": "View quotes", "value": "__quotes__", "primary": True},
                   {"label": "Send the updated brief", "value": "__submit__"}]
    else:
        actions = [{"label": "Get quotes from factories", "value": "__submit__", "primary": True}]
    if (eff.get("design_status") or "new") == "new":
        actions.append({"label": "It's a reorder", "value": "set:design_status=repeat"})
    if eff.get("print_look") == "full" and _src(brief, "finish") not in USER_SOURCES:
        actions += [{"label": "Add matte lamination", "value": "set:finish=matte_lam"},
                    {"label": "Add gloss lamination", "value": "set:finish=gloss_lam"}]
    return {"slot": "quote", "kind": "assumptions", "items": [{**a, "value": "change:" + a["key"]} for a in assumptions(brief)],
            "actions": actions}


def apply_action(brief, slot, value):
    """A tap or form answer → field updates. Returns changed keys."""
    if isinstance(value, str) and value.startswith("set:"):
        slot, value = "set", value[4:]
    elif isinstance(value, str) and value.startswith("change:"):
        slot, value = "change", value[7:]
    if slot == "start":
        value = str(value)
        if value.startswith("preset:") and value[7:] in PRESETS:
            brief["preset"] = value[7:]
            fields = dict(PRESETS[value[7:]]["fields"])
            allowed = brief.get("maker_styles")
            if allowed and fields.get("style") not in allowed:          # use the factory's best box for this purpose
                fields["style"] = best_style(fields.get("usage"), allowed, fields.get("style"))
            return set_fields(brief, fields, "preset")
        if value.startswith("style:"):
            return set_fields(brief, {"style": value[6:]}, "user")
        if value == "purpose":
            brief["pick_by_purpose"] = True
            brief.pop("fit_why", None)
        return []
    if slot == "essentials":
        v = value or {}
        up = {}
        size = v.get("size") or {}
        if all(size.get(x) for x in ("l", "w", "h")):
            nums = [size[x] for x in ("l", "w", "h")]
            dims = to_mm(nums, size.get("unit", "cm"))
            keep_typed(brief, "inner_dims" if size.get("mode") == "inside" else "product_dims", nums, size.get("unit", "cm"))
            if size.get("mode") == "inside":
                up["inner_dims"] = dims
                (brief.get("fields") or {}).pop("product_dims", None)
            else:
                up["product_dims"] = dims
                (brief.get("fields") or {}).pop("inner_dims", None)
        for src_k, dst in (("items", "items_per_box"), ("quantity", "quantity"), ("look", "print_look"),
                           ("weight", "weight_band"), ("purpose", "usage")):
            if v.get(src_k) not in (None, ""):
                up[dst] = v[src_k]
        brief["essentials_done"] = True
        return set_fields(brief, up, "user")
    if slot == "unit":
        uc = brief.pop("unit_check", None)
        if not uc:
            return []
        keep_typed(brief, uc["field"], uc["nums"], value if value in UNIT_MM else "cm")
        return set_fields(brief, {uc["field"]: to_mm(uc["nums"], value if value in UNIT_MM else "cm")}, "user")
    if slot == "change":
        if value in CHANGEABLE:
            brief["change_field"] = value
        return []
    if slot == "choose":
        k = brief.get("change_field")
        if not k:
            return []
        if k == "features":
            if value == "none":
                brief.pop("change_field", None)
                return set_fields(brief, {"features": []}, "user")
            cur = list(values(brief).get("features") or [])
            cur = [x for x in cur if x != value] if value in cur else cur + [value]
            brief.pop("change_field", None)
            return set_fields(brief, {"features": cur}, "user")
        brief.pop("change_field", None)
        if k == "style":
            brief["style_kept"] = True
        if k == "inner_dims" and isinstance(value, dict):
            nums = [value[x] for x in ("l", "w", "h")]
            dims = to_mm(nums, value.get("unit", "cm"))
            key = "product_dims" if value.get("mode") == "product" else "inner_dims"
            keep_typed(brief, key, nums, value.get("unit", "cm"))
            (brief.get("fields") or {}).pop("inner_dims" if key == "product_dims" else "product_dims", None)
            return set_fields(brief, {key: dims}, "user")
        return set_fields(brief, {k: value}, "user")
    if slot == "set" and isinstance(value, str) and "=" in value:
        k, v = value.split("=", 1)
        return set_fields(brief, {k: v}, "user")
    if slot == "purpose":
        return set_fields(brief, {"usage": value}, "user")
    if slot == "recommend" and isinstance(value, dict):
        brief["style_kept"] = True
        f = brief.setdefault("fields", {})
        if "print_look" in value:
            for k in ("print_method", "print_colours"):
                if (f.get(k) or {}).get("source") not in USER_SOURCES - {"rules"}:
                    f.pop(k, None)
        return set_fields(brief, value, "user")
    if slot == "after":
        brief["after_asked"] = True
        if value == "done":
            brief["after_done"] = True
            return []
        if str(value).startswith("days:"):
            return set_fields(brief, {"needed_in_days": int(value[5:])}, "user")
        if str(value).startswith("sample:"):
            return set_fields(brief, {"sample": value[7:]}, "user")
        return []
    if value == "__skip__":
        brief.setdefault("skipped", []).append(slot)
        return []
    return _field_apply(brief, slot, value)


# ---------------------------------------------------------------- free-text parser

WORDNUM = {"one": 1, "a": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "eight": 8, "ten": 10, "twelve": 12}

CATEGORY_WORDS = [
    ("candles", r"\bcandles?\b|\bdiffusers?\b|\bincense\b|\bhome decor"),
    ("food", r"\bfood|\bsnacks?\b|\btea\b|\bcoffee\b|\bpickles?\b|\bsweets?\b|\bmithai\b|\bdry ?fruits?\b|"
             r"\bchocolates?\b|\bhoney\b|\bspices?\b|\bmasala\b|\bcookies?\b|\bgranola\b"),
    ("apparel", r"\bapparel\b|\bclothe?s?\b|\bclothing\b|\bt-?shirts?\b|\btees?\b|\bkurtas?\b|\bsarees?\b|"
                r"\bgarments?\b|\bshirts?\b|\bhoodies?\b|\bdress(es)?\b|\bsocks\b|\binnerwear\b"),
    ("electronics", r"\bphones?\b|\bgadgets?\b|\belectronics?\b|\bchargers?\b|\bearbuds?\b|\bcables?\b|"
                    r"\bheadphones?\b|\bspeakers?\b|\bwatch(es)?\b"),
    ("jewellery", r"\bjewell?e?ry\b|\bjewel|\brings?\b|\bnecklaces?\b|\bearrings?\b|\bbracelets?\b|\baccessories\b"),
    ("books", r"\bbooks?\b|\bstationery\b|\bnotebooks?\b|\bdiar(y|ies)\b|\bplanners?\b"),
    ("skincare", r"\bskin|\bcreams?\b|\bserums?\b|\blotions?\b|\bcosmetics?\b|\bbeauty\b|\bface\b|\bmoistur|"
                 r"\bperfumes?\b|\bshampoos?\b|\bsoaps?\b|\blip|\boils?\b"),
]


OUTSIDE_WALL_MM = 1.5        # the default board's wall (E-flute) when a chat gives an outside size before any board is chosen


def parse_text(text, pending=None):
    """Rules-only extraction of brief fields from free text."""
    t = " " + (text or "").lower().replace("×", "x").replace("”", '"').replace("″", '"') + " "
    up = {}
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:x|\*|by)\s*(\d+(?:\.\d+)?)\s*(?:x|\*|by)\s*(\d+(?:\.\d+)?)\s*(mm|cm|inches|inch|in\b|\")?", t)
    if m:
        nums = [float(m.group(i)) for i in (1, 2, 3)]
        unit = m.group(4)
        target = ("inner_dims" if re.search(r"outer|outside|external|\bod\b|inner|inside|internal|\bid\b|box size|box is|box of", t)
                  else "product_dims")
        if not unit and max(nums) <= 30:                      # 15 x 10 x 5: cm or inches? ask, don't guess
            up["_dims_nounit"] = {"nums": nums, "field": target}
            t = t.replace(m.group(0), " ")
            m = None
        elif not unit:
            unit = "cm" if max(nums) <= 100 else "mm"
    if m:
        u = "in" if unit.startswith("in") or unit == '"' else "cm" if unit == "cm" else "mm"
        dims = to_mm(nums, u)                                 # U2: exact
        if re.search(r"outer|outside|external|\bod\b", t):
            up["inner_dims"] = [round(x - 2 * OUTSIDE_WALL_MM, 6) for x in dims]     # an outside size: less two walls of the default board
        elif re.search(r"inner|inside|internal|\bid\b|box size|box is|box of", t) or pending == "size_inside":
            up["inner_dims"] = dims
            up["_typed"] = {"inner_dims": {"values": nums, "unit": u}}
        else:
            up["product_dims"] = dims
            up["_typed"] = {"product_dims": {"values": nums, "unit": u}}
        t = t.replace(m.group(0), " ")
    pin = re.search(r"\b([1-9]\d{5})\b", t)
    if pin and (pending == "delivery" or re.search(r"pin|deliver|ship to|address", t)
                or not re.search(r"\b" + pin.group(1) + r"\s*(boxes|box|pcs|pieces|units|nos)", t)):
        up["pincode"] = pin.group(1)
        t = t.replace(pin.group(1), " ")
    q = re.search(r"(\d[\d,]*(?:\.\d+)?)\s*(k|lakh|l\b)?\s*(?:custom\s+|printed\s+|plain\s+|mailer\s+|shipping\s+)?"
                  r"(boxes|box|pcs|pieces|units|nos|qty|cartons|mailers)\b", t)
    if not q:
        q = re.search(r"(?:qty|quantity|order of|need)\s*(?:of\s*)?(\d[\d,]*)\s*(k)?", t)
    if not q:                                          # "about 2000 of them", "for 500"
        q = re.search(r"(?:about|around|approx\.?|roughly|~|for)\s*(\d[\d,]*)(?![\d,.])\s*(k\b)?"
                      r"(?!\s*(?:mm|cm|in\b|inch|g\b|gm|kg|ml|days?|weeks?|months?|ply|colou?rs?|%|x\b))", t)
    if q:
        n = float(q.group(1).replace(",", ""))
        mult = (q.group(2) or "").strip()
        n *= 1000 if mult == "k" else 100000 if mult in ("lakh", "l") else 1
        if 10 <= n <= 1_000_000:
            up["quantity"] = int(n)
    elif pending in ("quantity", "essentials"):
        bare = re.fullmatch(r"\s*(\d[\d,]*)\s*(k)?\s*", t)
        if bare:
            up["quantity"] = int(float(bare.group(1).replace(",", "")) * (1000 if bare.group(2) else 1))
    br = re.search(r"(\d{3,6})\s*/\s*(\d{3,6})(?:\s*/\s*(\d{3,6}))?", t)
    if br:
        up["quantity_breaks"] = [int(x) for x in br.groups() if x]
        up.setdefault("quantity", int(br.group(1)))
    # style
    if re.search(r"crash[- ]?lock|auto[- ]?bottom|lock[- ]?bottom|snap[- ]?lock bottom", t):
        up["style"] = "crash_lock"
    elif re.search(r"telescop|lid and base|lid-and-base|top and bottom box|two[- ]piece", t):
        up["style"] = "telescope"
    elif re.search(r"hsc|half[- ]slotted|open[- ]top", t):
        up["style"] = "hsc"
    elif re.search(r"fol|full[- ]overlap", t):
        up["style"] = "fol"
    elif re.search(r"tray", t):
        up["style"] = "tray"
    elif re.search(r"sleeve", t):
        up["style"] = "sleeve"
    elif re.search(r"mailer|self[- ]?lock|tuck[- ]?front|subscription box|e-?commerce box", t):
        up["style"] = "mailer"
    elif re.search(r"\brsc\b|shipping box|shipper|carton box|corrugated box|master carton|slotted", t):
        up["style"] = "rsc"
    elif re.search(r"tuck[- ]?(end|box)|product box|retail box|mono ?carton|folding carton", t):
        up["style"] = "tuck_end"
    # use
    if re.search(r"warehouse|bulk|distributor|export|master carton", t):
        up["usage"] = "bulk"
    elif re.search(r"gift|hamper|festive|diwali|corporate", t):
        up["usage"] = "gift"
    elif re.search(r"\bretail|\bshelf|\bshelves|\bin[- ]store\b|\bshop display", t):
        up["usage"] = "retail"
    elif re.search(r"courier|ship|e-?commerce|d2c|online|deliver to customers|amazon|flipkart|shopify", t):
        up["usage"] = "courier"
    for cat, rx in CATEGORY_WORDS:
        if re.search(rx, t):
            up["category"] = cat
            break
    it = re.search(r"\b(\d+|one|two|three|four|five|six|eight|ten|twelve)\s+(?:x\s*)?(?:\d+\s*(?:ml|g|gm)\s+)?"
                   r"(?:glass\s+|small\s+|large\s+)?(jars?|bottles?|candles?|tubes?|pouches?|tins?|shirts?|tees?|"
                   r"items?|products?|pieces? per box|units? per box|soaps?)\b", t)
    per = re.search(r"\b(\d+|one|two|three|four|five|six|eight|ten|twelve)\s*(?:per|in a|in each|in one|/)\s*box", t)
    m_items = per or it
    if m_items:
        n = WORDNUM.get(m_items.group(1)) or int(m_items.group(1))
        if 1 <= n <= 48:
            up["items_per_box"] = n
    if re.search(r"glass|ceramic|fragile|breakable|delicate", t):
        up["fragility"] = "high"
    elif re.search(r"not fragile|sturdy|unbreakable", t):
        up["fragility"] = "low"
    w = re.search(r"(\d+(?:\.\d+)?)\s*(kg|kgs|kilo|g|gm|gms|grams)\b", t)
    if w:
        kg = float(w.group(1)) / (1 if w.group(2).startswith("k") else 1000)
        if re.search(r"(under|below|less than|upto|up to|within|<)\s*" + re.escape(w.group(0)), t):
            kg -= 0.001                                   # "under 500 g" belongs below the 500 g line
        up["weight_band"] = "lt0.5" if kg < 0.5 else "0.5-2" if kg <= 2 else "2-7" if kg <= 7 else "7-15" if kg <= 15 else "gt15"
    # look
    if re.search(r"no print|plain|unprinted|without print|blank box", t):
        up["print_look"] = "none"
    elif re.search(r"full[- ]?colou?r|cmyk|photo|multi[- ]?colou?r|4[- ]?colou?r|four colou?r|vibrant", t):
        up["print_look"] = "full"
    elif re.search(r"logo (print|only|in \w+ colou?r)|print(ed)? (our |my |the )?logo|1[- ]?colou?r|one colou?r|"
                   r"2[- ]?colou?r|two colou?r|single colou?r|brand name", t):
        up["print_look"] = "logo"
        c = re.search(r"(1|2|one|two|single)[- ]?colou?r", t)
        if c:
            up["print_colours"] = 2 if c.group(1) in ("2", "two") else 1
    if re.search(r"inside print|print(ed)? inside|both sides|inside and outside", t):
        up["print_sides"] = "both"
    if re.search(r"\bmatt?e?\b|matte", t):
        up["finish"] = "matte_lam"
    elif re.search(r"gloss|glossy|shiny", t):
        up["finish"] = "gloss_lam"
    elif re.search(r"varnish", t):
        up["finish"] = "varnish"
    elif re.search(r"no finish|no lamination|without lamination", t):
        up["finish"] = "none"
    extras = [x for x, rx in (("spot_uv", r"spot ?uv"), ("foil", r"(?<!cold )\bfoil"), ("cold_foil", r"cold foil"),
                              ("emboss", r"\bemboss"), ("deboss", r"\bdeboss"), ("raised_uv", r"raised uv"),
                              ("metallic_ink", r"metallic ink"), ("metallic_paper", r"metallic (paper|board)"),
                              ("textured", r"textur")) if re.search(rx, t)]
    if extras:
        up["extras"] = extras
    # what the box is made of, said in words (8 Dec: "rigid box", "mono carton" were not read)
    if re.search(r"\brigid\b|set[- ]?up box|hard ?board box|grey ?board", t):
        up["material"] = "rigid"
    elif re.search(r"mono ?cartons?|folding cartons?|duplex (box|board|carton)|\bfbb\b|\bsbs\b|art ?card|ivory board|"
                   r"paper ?board box|card ?board carton", t):
        up["material"] = "carton"
    elif re.search(r"\bcorrugated\b", t):
        up["material"] = "corrugated"
    for rx, k in ((r"\bfbb\b|ivory board", "fbb"), (r"art ?card|\bc[12]s\b", "art"), (r"\bsbs\b", "sbs"),
                  (r"white[- ]?back", "wb"), (r"gr[ae]y[- ]?back", "gd2"), (r"kraft (board|card)", "kraft")):
        if re.search(rx, t):
            up["carton_board"] = k
            break
    pm = re.search(r"\b(offset|litho|flexo|digital(?:ly)? print|screen[- ]?print)", t)
    if pm:
        w = pm.group(1)
        up["print_method"] = "offset" if w in ("offset", "litho") else "flexo" if w == "flexo" else \
            "screen" if w.startswith("screen") else "digital"
    p = re.search(r"\b([3579])\s*-?\s*ply", t)
    if p:
        up["ply"] = int(p.group(1))
    f = re.search(r"\b(bc|e|b|c)\s*-?\s*flute", t)
    if f:
        up["flute"] = f.group(1).upper()
    if re.search(r"white (box|board|colou?r)|white kraft|white top", t):
        up["board_colour"] = "white"
    elif re.search(r"kraft|brown", t):
        up["board_colour"] = "kraft"
    if re.search(r"partition|divider|separator", t):
        up["insert"] = "partition"
    elif re.search(r"\binsert\b|cavity|holder", t):
        up["insert"] = "insert"
    feats = [k for k, rx in (("window", r"\bwindow"), ("handle_holes", r"\bhandles?\b|hand[- ]?holes?"),
                             ("tear_strip", r"tear[- ]?(strip|open|tape)|zipper|easy[- ]open"),
                             ("vents", r"\bvents?\b|ventilat|air holes?")) if re.search(rx, t)]
    if feats:
        up["features"] = feats
    elif re.search(r"no (window|cut[- ]?outs?|holes)", t):
        up["features"] = []
    if re.search(r"stack(ed)? (7|8|9|10|seven|eight|ten)|stack(ed)? high|pallet", t):
        up["stacking"] = "heavy"
    elif re.search(r"stack(ed)? (4|5|6|four|five|six)", t):
        up["stacking"] = "medium"
    elif re.search(r"stack(ed)? (2|3|two|three)", t):
        up["stacking"] = "light"
    elif re.search(r"not stacked|no stacking", t):
        up["stacking"] = "none"
    if re.search(r"heavy[- ]duty|extra strong", t):
        up["strength"] = "heavy"
    if re.search(r"reorder|re-order|repeat order|same (box|design) as (before|last)", t):
        up["design_status"] = "repeat"
    elif re.search(r"new design|first order|first time", t):
        up["design_status"] = "new"
    if re.search(r"every month|monthly", t):
        up["order_frequency"] = "monthly"
    elif re.search(r"quarterly|every (3|three) months", t):
        up["order_frequency"] = "quarterly"
    for k, city in CITIES.items():
        if re.search(r"\b" + k + r"\b", t):
            up["city"] = city
            break
    d = re.search(r"(?:in|within|by)\s+(\d+)\s*(day|days|week|weeks)", t)
    if d:
        up["needed_in_days"] = int(d.group(1)) * (7 if d.group(2).startswith("week") else 1)
    elif re.search(r"urgent|asap|immediately", t):
        up["needed_in_days"] = 7
    elif re.search(r"no rush|flexible|whenever", t):
        up["needed_in_days"] = 0
    elif re.search(r"next month|in a month", t):
        up["needed_in_days"] = 30
    if re.search(r"printed sample", t):
        up["sample"] = "printed"
    elif re.search(r"\bsample", t):
        up["sample"] = "plain"
    if pending == "product" and "category" not in up and not up:
        name = (text or "").strip()
        if 2 <= len(name) <= 80:
            up["product_name"] = name
    elif pending == "product" and len((text or "").strip()) <= 80 and "product_dims" not in up:
        up.setdefault("product_name", (text or "").strip())
    if pending == "delivery" and "city" not in up and "pincode" not in up and 2 <= len((text or "").strip()) <= 40:
        up["city"] = (text or "").strip().title()
    return up


RIGID_FINISH_SHORT = {"matte_lam": "matte lam", "gloss_lam": "gloss lam", "varnish": "varnish"}
RIGID_INSERT_SHORT = {"eva": "EVA insert", "foam": "foam insert", "paperboard": "paperboard insert",
                      "satin": "satin lining", "velvet": "velvet lining"}
RIGID_CLOSURE_SHORT = {"magnet": "magnet", "ribbon": "ribbon pull", "handles": "rope handles", "magnet_ribbon": "magnet and ribbon pull"}


def rigid_parts(ns):
    """The rigid box's board in short phrases from a normalised spec: greyboard, wrap (+ its finish), closure, insert."""
    printed = (ns.get("print_method") or "none") != "none"
    w = ns.get("wrap") or "art"
    wrap = {"art": "printed art wrap" if printed else "art paper wrap", "kraft": "kraft wrap",
            "texture": "textured wrap", "velvet": "velvet wrap", "speciality": "coloured paper wrap",
            "leather": "faux leather wrap"}.get(w, f"{w} wrap")
    fin = RIGID_FINISH_SHORT.get(ns.get("finish") or "none")
    if fin and w in ("art", "kraft"):
        wrap += f", {fin}"
    if ns.get("wrap_gsm"):                                     # 17 Dec (RIGID_WRAPS W5)
        wrap += f", {ns['wrap_gsm']:g} GSM"
    if ns.get("inside_wrap") in ("paper", "gold"):
        wrap += ", gold inside" if ns["inside_wrap"] == "gold" else ", lined inside"
    board = "kappa board" if ns.get("board_kind") == "kappa" else "greyboard"
    return {"greyboard_mm": f"{float(ns.get('greyboard_mm') or 2):g} mm {board}", "wrap": wrap,
            "closure": (f"{ns['magnet_pairs']} magnet pairs" if ns.get("closure") in ("magnet", "magnet_ribbon") and (ns.get("magnet_pairs") or 1) > 1 else RIGID_CLOSURE_SHORT.get(ns.get("closure"))),      # M3
            "insert": RIGID_INSERT_SHORT.get(ns.get("insert"))}


def rigid_text(ns):
    """'Rigid · 2 mm greyboard · printed art wrap, matte lam · magnet' (RIGID_SPEC §4 Review line)."""
    p = rigid_parts(ns)
    return " · ".join(["Rigid"] + [p[k] for k in ("greyboard_mm", "wrap", "closure", "insert") if p[k]])


def describe(key, value):
    if value is None:
        return "—"
    if key == "pantone":
        return "Exact brand colour" if value else "Close brand colour"
    if key == "greyboard_mm":
        return f"{float(value):g} mm greyboard"
    if key == "strength":                          # 20 Dec (audit): "Medium", or "BS 12" for a brand's custom strength
        n = strength_name(value)
        return n[:1].upper() + n[1:]
    if key in ("product_dims", "inner_dims"):
        return " × ".join(f"{x:g}" for x in value) + " mm"
    if key == "design":
        d = designs.get(value)
        return f"{d['name']} (FEFCO {d['code']})" if d and d["code"][0].isdigit() else (d["name"] if d else str(value))
    if key in ENUMS and value in ENUMS[key]:
        return ENUMS[key][value]
    if key == "quantity":
        return f"{value:,}"
    if key == "carton_gsm":
        return f"{value} GSM"
    if key == "quantity_breaks":
        return " / ".join(f"{x:,}" for x in value)
    if key == "needed_in_days":
        return "Flexible" if value == 0 else f"{value} days"
    if key == "outer_shipper":
        return "None" if not value else f"{value} carton{'s' if value > 1 else ''} a shipper"
    if key == "extras":
        return ", ".join(pricing.extra_name(x) for x in value) or "None"
    if key == "features":
        return ", ".join(FEATURES.get(x, x) for x in value) or "Nothing cut in"
    if key == "print_colours":
        return "Full colour (CMYK)" if value == 4 else f"{value} colour{'s' if value != 1 else ''}"
    return str(value)

"""Why we recommend a value, in at most 3 words: the one source for every screen (step tags, Review pills,
Spec rows, the product-path summary and the sidebar's "Our picks" line). Pure rules over the brief's values;
imports spec, designs and usecases, never server.

Grammar (copy review, 2026-12-05):
- two tag forms only: "★ Recommended · <reason>" for our picks, "Typical" for our guess about the brand's
  product or order;
- what was read from the brand's photo (vision.py, source "photo") is tagged "From your photo"; a box look taken
  from a photo is our pick with the reason "like your photo";
- a reason is at most 3 words and 22 characters (a number with its unit is one word); one that would break
  either limit is dropped for the plain fallback below, never cut short;
- a reason never repeats the option's own text: facts stay in the option, the reason says why;
- a reason is objective (founder, Dec 9): what it is rated for, what it is made of, what it costs relative to the
  others ("for 2–7 kg", "unbleached board", "lowest cost"), never a feeling ("ships safe", "premium feel");
- no reason for a value the brand set; every value we recommend has one (fallback: cost, or what it is for).
"""
import math
import re

import designs
import pricing
import spec
import usecases

MAX_WORDS, MAX_CHARS = 3, 22

BAND_SHORT = {"lt0.5": "under 500 g", "0.5-2": "500 g–2 kg", "2-7": "2–7 kg", "7-15": "7–15 kg",
              "gt15": "over 15 kg"}
USE_FOR = {"courier": "for courier", "gift": "for gifting", "retail": "for the shelf", "bulk": "for bulk"}
CAT_SHORT = {"skincare": "skincare", "food": "food", "candles": "candles", "apparel": "clothing",
             "electronics": "gadgets", "jewellery": "jewellery", "books": "books"}
SHAPE_FOR = {"flat": "for flat items", "cube": "for boxy items", "tall": "for tall bottles",
             "round": "for round jars", "set": "for sets"}
OWN = ("user", "chat", "rules", "image")
PHOTO = "photo"                       # set from the brand's photo (vision.py): ours, but read from what they showed
PHOTO_LOOK = {"design", "family", "style", "print_look", "finish", "board_colour"}
SUGGESTED = ("suggested", "preset")
# values whose reason would only restate the value: a bare tag
TAUTOLOGY = {"print_method", "print_colours", "coverage", "print_sides", "finish", "insert", "quantity_breaks",
             "design_status", "family", "style", "stacking", "features", "extras"}
# our guess about the brand's product or order: tagged "Typical", not "Recommended"
TYPICAL_KEYS = {"usage", "shape", "weight_band", "fragility", "product_dims", "items_per_box", "quantity",
                "category", "product_name"}
FILTER_KEYS = ("usage", "shape", "weight_band", "fragility")
_NUM_UNIT = re.compile(r"[+]?\d[\d.,]*\s*(?:g|kg|mm|cm|ml)?(?:\s*[–-]\s*\d[\d.,]*\s*(?:g|kg|mm|cm|ml))?(?![\w])")


def words(text):
    """Word count with a number and its unit (or a band like '500 g–2 kg') counted as one word."""
    return len(_NUM_UNIT.sub("N", text or "").split())


def fit(text):
    """The reason if it keeps to 3 words and 22 characters, else None (the bare tag shows)."""
    if not text:
        return None
    return text if words(text) <= MAX_WORDS and len(text) <= MAX_CHARS else None


def _source(fields, k):
    return ((fields or {}).get(k) or {}).get("source")


def product_short(eff):
    """'candles': the product name if it is at most 2 words and 18 characters, else the category's short name."""
    name = str(eff.get("product_name") or "").strip()
    if name and len(name.split()) <= 2 and len(name) <= 18:
        return name.lower()
    return CAT_SHORT.get(eff.get("category") or "")


def fragile_word(eff):
    name = str(eff.get("product_name") or "").lower()
    if re.search(r"glass|jar|bottle", name):
        return "glass"
    if re.search(r"ceramic|mug|plate|potter", name):
        return "ceramic"
    return "fragile items"


def _stack_high(eff):
    st = eff.get("stacking") or "none"
    return f"stacks {pricing.STACK_NEED.get(st, 3)} high" if st in ("medium", "heavy") else None


def _litholam(eff):
    """16 Dec (L1): a mono carton on flute; offset on a corrugated box prints on the board itself."""
    return eff.get("material") == "carton" and eff.get("backing") == "flute"


def _band(eff):
    return BAND_SHORT.get(eff.get("weight_band") or "")


# ---------------------------------------------------------------- templates

def typical_for(eff):
    """T1: 'typical for candles' (the L2 filter values we filled in from the product)."""
    for short in (product_short(eff), CAT_SHORT.get(eff.get("category") or "")):
        r = fit(f"typical for {short}") if short else None
        if r:
            return r
    return None


def size_reason(eff, usecase=None):
    """T3 (box path, size worked out from the product) / T10 (product path): the size we worked out."""
    if usecase and usecase.get("id"):
        e = usecases.get(usecase["id"])
        if e:
            n = usecases.count(e, usecase.get("answers"))
            lab = usecases.count_label(e, n)
            return fit("fits " + ("1 item" if lab == "Just one" else lab[:1].lower() + lab[1:]))
    if eff.get("product_dims"):
        return fit(f"+{spec.CLEARANCE[eff.get('fragility') or 'medium']} mm a side")
    return None


def ply_reason(eff, ply=None):
    """T4."""
    ply = ply or eff.get("ply") or 3
    s = _stack_high(eff)
    if s:
        return fit(s)
    if ply >= 5 and eff.get("fragility") == "high" and eff.get("usage") == "bulk":
        return fit("for stacked glass")
    if _band(eff):
        return fit(f"for {_band(eff)}")
    # no weight given: the option already says "Up to N kg", so the reason is the cost / capacity order
    return fit("lowest-cost ply" if ply <= 3 else "holds more weight" if ply == 5 else "holds the most")


def strength_reason(eff, grade=None):
    """T5."""
    grade = grade or eff.get("strength") or "standard"
    if grade == "standard":
        return fit(f"rated for {_band(eff)}") or fit(f"for {_band(eff)}") if _band(eff) else fit("lightest grade")
    if (eff.get("stacking") or "none") == "heavy":
        return fit("for stacking")
    if eff.get("fragility") == "high":
        return fit(f"for {fragile_word(eff)}")
    if eff.get("usage") == "courier" and not _band(eff):
        return fit("for courier handling")
    if _band(eff):
        return fit(f"for {_band(eff)}")
    return None


def colour_reason(eff, colour=None, kraft_cheaper=True):
    """T6. Hidden under a printed top sheet (litho-lam), so no reason there."""
    colour = colour or eff.get("board_colour") or "kraft"
    look = eff.get("print_look") or "none"
    if _litholam(eff):
        return None
    if colour == "white" and look == "full":
        return fit("for full colour")
    if colour == "kraft" and look == "logo":
        return fit("lowest cost" if kraft_cheaper else "unbleached board")
    if colour == "kraft" and look == "none":
        return fit("for a plain box")
    return None


def flute_reason(eff, flute=None, ply=None, inner=None):
    """T7: only inputs the flute's own text ('thin, prints crisp', 'more cushioning') doesn't carry."""
    flute = flute or eff.get("flute")
    ply = ply or eff.get("ply") or 3
    inner = inner or eff.get("inner_dims") or []
    if ply >= 5 or not flute:
        return None
    if eff.get("fragility") == "high" and flute in ("B", "C", "A"):
        return fit(f"for {fragile_word(eff)}")
    if inner and max(inner) > 400 and flute in ("B", "C"):
        return fit("for a big box")
    if _litholam(eff) and flute in ("E", "F"):
        return fit("laminates flat")
    return None


def look_reason(eff, look=None, relaxed=False):
    """T8: the print look (L4 tile, Review 'Print' row, summary)."""
    look = look or eff.get("print_look") or "none"
    usage = eff.get("usage")
    if look == "none":
        return fit("for warehouse" if usage == "bulk" else "lowest cost")
    if look == "logo":
        return fit("fits this size" if relaxed else "lowest-cost print")
    if look == "full":
        return fit({"gift": "for gifting", "retail": "for the shelf", "courier": "for unboxing"}.get(usage))
    return None


def board_reason(eff, fields=None):
    """T9: the board as one choice (Review 'Board' row, summary). None when the brand set the board."""
    if any(_source(fields, k) in OWN for k in ("ply", "flute", "strength")):
        return None
    s = _stack_high(eff)
    if s:
        return fit(s)
    if eff.get("fragility") == "high" and eff.get("flute") in ("B", "C", "A"):
        return fit(f"for {fragile_word(eff)}")
    if _band(eff):
        return fit(f"for {_band(eff)}")
    return None


def material_reason(eff, material=None, cheapest=False):
    """Why this family (Made of): mono carton for a light shelf product, corrugated to ship."""
    m = material or eff.get("material")
    if m == "carton":
        if eff.get("backing") == "flute" or (eff.get("print_method") == "offset" and eff.get("backing") != "card"
                                            and eff.get("usage") in ("courier", "gift")):
            return fit("full colour, ships")
        if cheapest:
            return fit("cheapest here")
        return fit("for the shelf") if eff.get("usage") == "retail" else fit("thin printed card")
    if m == "corrugated":
        if eff.get("usage") in ("courier", "bulk", "gift"):
            return fit(USE_FOR[eff["usage"]])
        return fit(f"for {_band(eff)}") if _band(eff) else fit("fluted, for shipping") if not eff.get("usage") else fit("stiffer than card")
    return None


def backing_reason(eff, backing=None):
    """Card only or on flute."""
    b = backing or eff.get("backing")
    if b == "flute":
        return fit(USE_FOR.get(eff.get("usage")) or "for shipping")
    if b == "card":
        return fit("for the shelf") if eff.get("usage") == "retail" else fit("lowest cost")
    return None


CARTON_BOARD_REASON = {"gd2": "grey back, cheapest", "wb": "white inside", "fbb": "white both sides",
                       "sbs": "solid bleached board", "kraft": "unbleached board",
                       "art": "coated, glossy"}


def carton_board_reason(key):
    return fit(CARTON_BOARD_REASON.get(key))


def carton_gsm_reason(eff, gsm=None):
    return fit("fits this size")


# rigid boxes (RIGID_SPEC §4): board by size, wrap by look, closure by design, insert by what is packed
RIGID_KEYS = ("greyboard_mm", "wrap", "closure", "insert")
RIGID_INSERT_FOR = {"jewellery", "electronics"}


def rigid_picks(eff, fields=None, offered=None):
    """{key: (value, reason)} for a rigid box: what the rules pick for board, wrap, closure and insert, snapped to what
    the factory offers (offered: {greyboard: [mm], wraps, closures, inserts}). Never the AI; the brand's own values
    keep no reason (the pick is still marked)."""
    offered = offered or {}
    out = {}
    gbs = [float(x) for x in offered.get("greyboard") or []]
    gb = pricing.rigid_greyboard_default([f"{x:.1f}" for x in gbs], eff.get("inner_dims"))
    out["greyboard_mm"] = (gb, "for small boxes" if gb <= 1.5 else "for this size" if gb <= 2 else "for large boxes")
    wraps = offered.get("wraps") or list(pricing.WRAP_LABEL)
    look = eff.get("print_look") or ("full" if eff.get("print_method") in ("offset", "digital") else
                                     "logo" if eff.get("print_method") == "flexo" else "none")
    eco = _source(fields, "board_colour") in OWN and eff.get("board_colour") == "kraft"
    foil = bool(set(eff.get("extras") or []) & {"foil", "cold_foil"})
    if eco and "kraft" in wraps:
        w = ("kraft", "unbleached paper")
    elif look == "none" and foil and "texture" in wraps:
        w = ("texture", "takes foil well")
    else:
        w = ("art", "prints full colour" if look == "full" else "prints your logo" if look == "logo" else "smooth coated paper")
    if w[0] not in wraps and wraps:
        w = (wraps[0], None)
    out["wrap"] = w
    cl = pricing.rigid_closure_default(eff.get("design"))
    closures = offered.get("closures") or list(pricing.RIGID_CLOSURES)
    out["closure"] = (cl if cl in closures else "none",
                      {"magnet": "holds the flap", "ribbon": "pulls the drawer"}.get(cl, "lid lifts off"))
    ins = offered.get("inserts") or ["none", *pricing.RIGID_INSERTS]
    n = eff.get("items_per_box") or 1
    if (eff.get("category") in RIGID_INSERT_FOR or eff.get("fragility") == "high") and "eva" in ins:
        out["insert"] = ("eva", "holds it still")
    elif n > 1 and "paperboard" in ins:
        out["insert"] = ("paperboard", "keeps items apart")
    else:
        out["insert"] = ("none", None)
    return {k: (v, fit(r) if r else None) for k, (v, r) in out.items()}


def design_reason(d, eff, cheapest=False):
    """T2: why the top-ranked design is our pick, from the brand's own inputs first."""
    if not d:
        return None
    if cheapest:
        return fit("best fit, cheapest")
    shape, usage = eff.get("shape"), eff.get("usage")
    if shape and (d.get("shape") or {}).get(shape) == 3:
        return fit(SHAPE_FOR.get(shape))
    if usage and (d.get("use") or {}).get(usage) == 3:
        return fit(USE_FOR.get(usage))
    kg = designs.WEIGHT_KG.get(eff.get("weight_band") or "")
    lo, hi = d.get("weight_kg") or [0, 50]
    if kg is not None and lo <= kg <= hi:
        return fit(f"for {_band(eff)}")
    if product_short(eff):
        r = fit(f"for {product_short(eff)}")
        if r:
            return r
    if d.get("d2c") == 3:
        return fit("for D2C orders")
    return None


# every "★ Recommended" carries a reason (founder, Dec 9): when the rules above have nothing to add, a plain fact
# about the pick: what it costs against the others, or what it is built to do. Never a feeling.
FALLBACK = {
    "flute": {"E": "lightest flute", "B": "more crush strength", "C": "most cushioning", "F": "thinnest wall", "A": "most cushioning",
              "BC": "double wall", "EB": "double wall", "BE": "double wall"},
    "finish": {"matte_lam": "resists scuffs", "gloss_lam": "brightest colours", "varnish": "light protection"},
    "print_colours": {"4": "for full colour", "cmyk": "for full colour"},
    "print_method": {"flexo": "cheapest for logos", "offset": "for full colour", "digital": "for short runs",
                     "screen": "for small runs"},
    "material": {"rigid": "rigid board walls", "corrugated": "fluted, for shipping", "carton": "thin printed card"},
    "board_colour": {"white": "clean white base", "kraft": "unbleached board"},
    "insert": {"eva": "holds it still", "paperboard": "keeps items apart"},
    "stacking": {"medium": "for stacked cartons", "heavy": "for stacked cartons"},
}
CHEAPEST_VALUES = {"print_sides": {"outside"}, "finish": {"none"}, "print_look": {"none"}, "print_method": {"none"},
                   "insert": {"none"}, "coverage": {"logo", "partial", "none"}, "print_colours": {"1", "0"},
                   "features": {"[]"}, "extras": {"[]"}, "stacking": {"none"}}


def fallback(k, value, eff=None, cheapest=False):
    """A factual reason for a pick the rules gave none: 'lowest cost' when it is the cheapest choice, else what the
    value is for; 'closest match' (the top-ranked fit) as the last word."""
    eff = eff or {}
    v = json_key(value)
    if cheapest or v in CHEAPEST_VALUES.get(k, ()):
        return "lowest cost"
    r = fit((FALLBACK.get(k) or {}).get(v))
    if r:
        return r
    if k == "ply":
        return ply_reason(eff, value)
    if k in ("design", "family", "style"):
        return fit(USE_FOR.get(eff.get("usage") or "")) or "closest match"
    if k == "print_look" and value == "full":
        return "prints every colour"
    return "closest match"


def json_key(value):
    if isinstance(value, (list, tuple)):
        return "[]" if not value else ",".join(map(str, value))
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def field_reason(k, value, eff, fields=None, usecase=None):
    """The reason shown next to a value we filled in (step tag, Review pill, Spec row). A value tagged
    '★ Recommended' always gets one (fallback); a brand's own value, 'Typical' and 'From your photo' get none."""
    r = _field_reason(k, value, eff, fields, usecase)
    if r or field_tag(k, {**(eff or {}), k: value}, fields, usecase) != "rec":
        return r
    if k == "inner_dims":
        return None                                  # a size we worked out says how (size_reason), else it is Typical
    return fallback(k, value, {**(eff or {}), k: value})


def _field_reason(k, value, eff, fields=None, usecase=None):
    eff = {**(eff or {}), k: value}
    if _source(fields, k) == PHOTO and k in PHOTO_LOOK:
        return fit("like your photo")
    if _source(fields, k) in OWN:
        return None
    if k in RIGID_KEYS and eff.get("material") == "rigid":
        v, r = rigid_picks(eff, fields)[k]
        return r if v == value else None
    if k in TAUTOLOGY:
        return None
    if k in FILTER_KEYS:
        return typical_for(eff)
    if k == "inner_dims":
        return size_reason(eff, usecase) if size_tag(eff, fields, usecase) == "rec" else None
    if k == "design":
        if usecase and usecase.get("id"):           # the product path's card line is the reason
            e = usecases.get(usecase["id"])
            return fit(usecases.why(e, value)) if e else None
        return design_reason(designs.get(value), eff)
    if k == "ply":
        return ply_reason(eff, value)
    if k == "strength":
        return strength_reason(eff, value)
    if k == "board_colour":
        return colour_reason(eff, value)
    if k == "flute":
        return flute_reason(eff, value)
    if k == "print_look":
        return look_reason(eff, value, relaxed=bool((usecase or {}).get("print_note")))
    if k == "material":
        return material_reason(eff, value)
    if k == "backing":
        return backing_reason(eff, value)
    if k == "carton_board":
        return carton_board_reason(value)
    if k == "carton_gsm":
        return carton_gsm_reason(eff, value)
    return None


def size_tag(eff, fields=None, usecase=None):
    """'rec' when we worked the inside size out from the product, 'typical' for a typical size."""
    if usecase and usecase.get("id"):
        return "rec"
    if _source(fields, "inner_dims") == "suggested" and eff.get("product_dims"):
        return "rec"
    return "typical"


def field_tag(k, eff, fields=None, usecase=None):
    """'rec' (★ Recommended) | 'typical' (Typical) | 'photo' (From your photo) | None (the brand's own value)."""
    if _source(fields, k) in OWN:
        return None
    if _source(fields, k) == PHOTO and k in TYPICAL_KEYS:
        return "photo"                              # "From your photo"
    if k == "inner_dims":
        return size_tag(eff, fields, usecase)
    return "typical" if k in TYPICAL_KEYS else "rec"


# ---------------------------------------------------------------- product-path summary, sidebar picks

LOOK_WORDS = {"none": "no print", "full": "full colour"}


def summary(eff, card_name, relaxed=False, fields=None):
    """S: 'Cube mailer, 3-ply for glass, full colour for gifting.' (at most 20 words; the look reason goes
    first, then the board reason; the relaxed clause is never dropped)."""
    box = re.sub(r"\s*\(FEFCO[^)]*\)", "", card_name or "").strip()
    box = box[:1].upper() + box[1:] if box else "Your box"
    look = eff.get("print_look") or "none"
    if relaxed and look in ("logo", "none"):
        look_txt, look_r = ("logo print (full colour won't fit)" if look == "logo"
                            else "no print (won't fit at this size)"), None
    else:
        look_txt = LOOK_WORDS.get(look) or f"{int(eff.get('print_colours') or 1)}-colour logo"
        look_r = look_reason(eff, look)
    board_r = board_reason(eff, fields)
    ply = f"{eff.get('ply') or 3}-ply"
    if eff.get("material") == "carton":             # made of: "mono carton" / "mono carton on flute" leads the board
        ply = "mono carton" + (" on flute" if eff.get("backing") == "flute" else "")
        board_r = None if eff.get("backing") == "flute" else board_r
    if eff.get("material") == "rigid" or designs.rigid_only(designs.get(eff.get("design")) or {}):
        gb = eff.get("greyboard_mm") or pricing.rigid_greyboard_default([], eff.get("inner_dims"))
        ply, board_r = f"{float(gb):g} mm greyboard", None   # a rigid box: no ply (RIGID_SPEC §4)

    def build(br, lr):
        parts = [box, ply + (f" {br}" if br else "")]
        lk = look_txt + ((" " if lr.startswith("for") else ", ") + lr if lr else "")
        return ", ".join(parts + [lk]) + "."

    for br, lr in ((board_r, look_r), (board_r, None), (None, None)):
        s = build(br, lr)
        if len(s.split()) <= 20:
            return s
    return s


def pick_text(part, eff, fields=None):
    """The 'Our picks' line items: what the price still rests on."""
    if part == "design":
        d = designs.get(eff.get("design"))
        return re.sub(r"\s*\(FEFCO[^)]*\)", "", d["name"]).lower() if d else None
    if part == "size":
        own = _source(fields, "product_dims") in OWN
        if _source(fields, "product_dims") == PHOTO and eff.get("product_dims"):
            return "size from photo"                 # printed on the product in their photo
        return "your size + room" if own and eff.get("product_dims") else "typical size"
    if part == "print":
        return {"none": "no print", "logo": "logo print", "full": "full colour"}.get(eff.get("print_look") or "none")
    if part == "board":
        if eff.get("route") == "card":            # made_of text "Mono carton · 300 GSM grey-back duplex" -> its board
            t = str(eff.get("text") or "")
            return t.split(" · ", 1)[1] if " · " in t else f"{eff.get('carton_gsm') or ''} GSM card".strip()
        if eff.get("route") == "rigid":           # never a ply: "2 mm greyboard"
            return f"{float(eff.get('greyboard_mm') or 2):g} mm greyboard"
        return f"{eff.get('ply') or 3}-ply {eff.get('flute') or ''}".strip()
    return None


def picks(swings, eff, fields=None, usecase=None, limit=3):
    """[{part, text, go}] for the parts still recommended, largest price swing first; never quantity."""
    prod = bool(usecase and usecase.get("id"))
    go = {"design": ["P", "design"] if prod else ["L2", None], "size": ["P", "size"] if prod else ["L3", "size"],
          "print": ["L4", "look"], "board": ["P", "board"] if prod else ["L3", "ply"]}
    out = []
    for part, _x in sorted(((p, x) for p, x in (swings or {}).items() if p != "quantity"),
                           key=lambda t: -t[1]):
        t = pick_text(part, eff, fields)
        if t:
            out.append({"part": part, "text": t, "go": go.get(part)})
        if len(out) >= limit:
            break
    return out


def kg_text(g):
    """'≈ 430 g' / '≈ 1.7 kg'."""
    return f"≈ {round(g):g} g" if g < 1000 else f"≈ {math.floor(g / 100 + 0.5) / 10:g} kg"


LIST_KEY = {"plies": "ply", "flutes": "flute", "grades": "strength", "colours": "board_colour", "fits": "design",
            "ladder": "ply"}


def fill(tree, eff=None):
    """Give every recommended option in a step's payload a reason (the rules' own, else fallback): the one pass each
    step handler ends with, so no '★ Recommended' ever shows bare. The key comes from the option's own 'set'
    ({k: v}) or the list it sits in; 'cheapest' from its siblings' prices."""
    eff = eff or {}

    def opt_key(o, list_name):
        st = o.get("set")
        if isinstance(st, dict) and len(st) == 1:
            return next(iter(st))
        return LIST_KEY.get(list_name) or ("design" if "code" in o else None)

    def walk(x, list_name=None, sibs=None):
        if isinstance(x, dict):
            if x.get("recommended") is True and not x.get("reason") and ("value" in x or "code" in x):
                k = opt_key(x, list_name)
                prices = [s.get("price") for s in (sibs or []) if isinstance(s, dict) and isinstance(s.get("price"), (int, float))]
                cheapest = (len(prices) > 1 and isinstance(x.get("price"), (int, float))
                            and x["price"] <= min(prices) + 0.005)
                if k:
                    x["reason"] = fallback(k, x.get("value", x.get("code")), eff, cheapest=cheapest)
            for k2, v in x.items():
                walk(v, k2, None)
        elif isinstance(x, list):
            for v in x:
                walk(v, list_name, x)
        return tree
    return walk(tree)

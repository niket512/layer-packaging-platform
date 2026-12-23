"""Common D2C products (usecases.json) for the product-first funnel: what the brand ships → a box, no dimensions typed.

Each entry asks 1–3 tap questions (variant size, how many in one box, sometimes who opens it). The answers give the
product size and packed weight; from those this module works out the box's inside size, the weight band, the board
and the best-fitting design, as the spec fields the app sets on the brief. Pure data and arithmetic: no AI, no prices.
"""
import json
import math
import re
from pathlib import Path

import designs
import pricing
import spec

HERE = Path(__file__).parent
_CACHE = {}

STOP = set("""i im i'm we we're our my us you your a an the of for in on with and or to at by from into is are am be
sell selling sold seller make making made ship shipping send sending deliver online brand business store shop
pack packing packed packaging package box boxe boxes need needs want looking custom some about per item items
product products piece pieces pcs unit units kind type our new like this that these those it its""".split())
STOP.discard("shipping")                     # "shipping box" is an alias worth matching


# ---------------------------------------------------------------- data

def load():
    """The entries, in file order (read once)."""
    if "entries" not in _CACHE:
        data = json.loads((HERE / "usecases.json").read_text())
        _CACHE["entries"] = data["usecases"]
        _CACHE["by_id"] = {e["id"]: e for e in _CACHE["entries"]}
        _CACHE.pop("index", None)
    return _CACHE["entries"]


def get(uid):
    load()
    return _CACHE["by_id"].get(uid)


def question(entry, key):
    return next((q for q in entry.get("questions", []) if q["key"] == key), None)


def _opt_id(o):
    return o["id"] if isinstance(o, dict) else o


def defaults(entry):
    """{question key: default answer} for every question of the entry."""
    return {q["key"]: q["default"] for q in entry.get("questions", [])}


OWN_KEYS = ("my_dims", "my_item_g", "box_inner", "packed_g", "fragility", "weight")
WEIGHT_BANDS = [("lt0.5", "Under 500 g", 300), ("0.5-2", "500 g – 2 kg", 1200), ("2-7", "2–7 kg", 4500),
                ("7-15", "7–15 kg", 11000), ("gt15", "Over 15 kg", 20000)]   # the spec's weight bands


def _dims(v):
    try:
        d = [float(x) for x in v][:3]
    except (TypeError, ValueError):
        return None
    return d if len(d) == 3 and all(10 <= x <= 2000 for x in d) else None


def resolve(entry, answers=None):
    """Answers with defaults filled in and unknown values replaced by the default. Count may be any 1–48.
    The brand's own numbers pass through: my_dims (one item, mm), my_item_g, box_inner (mm), packed_g,
    fragility, weight (a packed-weight band id)."""
    out = defaults(entry)
    a = answers or {}
    if _dims(a.get("my_dims")):
        out["my_dims"] = _dims(a["my_dims"])
    if _dims(a.get("box_inner")):
        out["box_inner"] = _dims(a["box_inner"])
    for k in ("my_item_g", "packed_g"):
        try:
            g = float(a.get(k))
            if 1 <= g <= 60000:
                out[k] = g
        except (TypeError, ValueError):
            pass
    if a.get("fragility") in ("low", "medium", "high"):
        out["fragility"] = a["fragility"]
    if a.get("weight") in [b[0] for b in WEIGHT_BANDS]:
        out["weight"] = a["weight"]
    for k, v in a.items():
        if k in OWN_KEYS:
            continue
        q = question(entry, k)
        if not q or v is None:
            continue
        if k == "count":
            try:
                n = int(float(v))
            except (TypeError, ValueError):
                continue
            if 1 <= n <= 48:
                out[k] = n
        elif str(v) in {str(_opt_id(o)) for o in q["options"]}:
            out[k] = str(v)
    return out


def variant(entry, answers=None):
    """The chosen variant option (size and weight)."""
    a = resolve(entry, answers)
    q = question(entry, "variant")
    o = next(o for o in q["options"] if o["id"] == a["variant"])
    if a.get("my_dims"):                            # the brand's own size for one item
        o = {**o, "id": "my", "label": "My size", "product_dims_mm": a["my_dims"],
             "weight_g": a.get("my_item_g") or o["weight_g"]}
    elif a.get("my_item_g"):
        o = {**o, "weight_g": a["my_item_g"]}
    return o


def count(entry, answers=None):
    return int(resolve(entry, answers).get("count") or 1)


def layout(entry, n):
    """[across L, across W, layers] for n items: the entry's own layout, else a near-square grid on one layer."""
    lay = (entry.get("layouts") or {}).get(str(n))
    if lay:
        return list(lay)
    cols = math.ceil(math.sqrt(n)) if n > 3 else n
    return [cols, math.ceil(n / cols), 1]


# ---------------------------------------------------------------- sizes and weight

def inner_dims(entry, answers=None):
    """Box inside size in mm [L, W, H]: the items laid out as the layout says, plus clearance on every side.
    The brand's own box size (box_inner) wins."""
    a = resolve(entry, answers)
    if a.get("box_inner"):
        d = a["box_inner"]
        return sorted(d[:2], reverse=True) + [d[2]]      # UNITS_MATRIX U2: the brand's own size, exactly (was whole mm)
    L, W, H = variant(entry, answers)["product_dims_mm"]
    if entry.get("shape") == "tall" and max(L, W) > H:     # bottles, tubes, incense packs stand upright
        L, W, H = sorted((L, W, H))[1], sorted((L, W, H))[0], max(L, W, H)
    cols, rows, layers = layout(entry, count(entry, answers))
    c = entry.get("gap_mm") or spec.CLEARANCE[entry.get("clearance") or "medium"]
    dims = [L * cols + 2 * c, W * rows + 2 * c, H * layers + 2 * c]
    return [round(x) for x in sorted(dims[:2], reverse=True)] + [round(dims[2])]


def fit_dims(entry, answers=None):
    """The smallest inside that still clears the items: as inner_dims, with half the clearance on every side.
    A courier trim hint never goes below it."""
    a = {k: v for k, v in resolve(entry, answers).items() if k != "box_inner"}
    c = entry.get("gap_mm") or spec.CLEARANCE[entry.get("clearance") or "medium"]
    return [x - c for x in inner_dims(entry, a)]


def total_weight_g(entry, answers=None):
    """Packed product weight in the box (the items, not the box). The brand's own number, or its band, wins."""
    a = resolve(entry, answers)
    if a.get("packed_g"):
        return a["packed_g"]
    if a.get("weight"):
        return next(g for k, _l, g in WEIGHT_BANDS if k == a["weight"])
    return variant(entry, answers)["weight_g"] * count(entry, answers)


def band_of(g):
    """The packed-weight band id for grams (Under 2 kg / 2–7 / 7–15 / Heavier)."""
    kg = g / 1000
    return "lt0.5" if kg < 0.5 else "0.5-2" if kg < 2 else "2-7" if kg < 7 else "7-15" if kg < 15 else "gt15"


def count_label(entry, n):
    """'1 jar' / 'Set of 4': how many go in one box, in the brand's words."""
    noun = entry.get("noun")
    if int(n) == 1:
        return f"1 {noun}" if noun else "Just one"
    return f"Set of {n}"


def weight_band(kg):
    return "lt0.5" if kg < 0.5 else "0.5-2" if kg < 2 else "2-7" if kg < 7 else "7-15" if kg < 15 else "gt15"


# ---------------------------------------------------------------- choosing the box

def pick_design(entry, usage, band, inner, allowed=None):
    """The entry's first listed design (best first) that fits the weight and size; `allowed` limits it to a
    factory's codes. Falls back to the best-scoring listed design, then None."""
    codes = [d["code"] for d in entry["designs"] if allowed is None or d["code"] in allowed]
    if not codes:
        return None
    scored = []
    for c in codes:
        score, why = designs.fit(designs.get(c), usage, entry["shape"], band, inner)
        if why is None:
            return c
        scored.append((score, c))
    return max(scored)[1]


def board(entry, design_code, kg, fragility):
    """(ply, flute, strength) from the entry's board, stepped up for heavy or fragile loads, kept to the boards
    that suit the design's kind of box (pricing.DESIGN_BOARD)."""
    ply, flute = entry["ply"], entry["flute"]
    d = designs.get(design_code)
    kind = pricing.BOARD_KIND.get(d["base"], "shipping") if d else "shipping"
    ok = [x for x in pricing.DESIGN_BOARD.get(kind, []) if x[1] not in pricing.SAME_FLUTE]   # mixed pairs first

    def best(p):
        pairs = [x for x in ok if x[0] == p]
        if not pairs:
            return None
        if kind in ("shipping", "lidbase") and (p, "BC") in pairs:
            return (p, "BC")
        return pairs[0]

    if kg > 15 and ply < 7 and best(7):
        ply, flute = best(7)
    elif (kg > 7 or (fragility == "high" and kg >= 2)) and ply < 5 and best(5):
        ply, flute = best(5)
    if ok and (ply, flute) not in ok:                 # e.g. 5-ply asked of a product carton: nearest board it takes
        ply, flute = best(ply) or ok[-1]
    grades = ["standard", "medium", "heavy", "extra_heavy"]
    by_weight = grades[(kg > 2) if ply <= 3 else (kg > 15) if ply == 5 else (kg > 25)]   # within the ply's range
    strength = max(entry.get("strength") or "standard", by_weight, key=grades.index)
    return ply, flute, strength


def fields(entry, answers=None, allowed=None):
    """The spec fields the app sets for this product and these answers (names as in spec.FIELDS).
    `allowed`: design codes the factory in scope makes (None: any)."""
    a = resolve(entry, answers)
    v = variant(entry, a)
    n = count(entry, a)
    sets = {}
    for q in entry.get("questions", []):
        if q["key"] in ("variant", "count"):
            continue
        o = next((o for o in q["options"] if isinstance(o, dict) and o["id"] == a[q["key"]]), None)
        sets.update((o or {}).get("sets") or {})
    usage = sets.get("usage", entry["usage"])
    kg = total_weight_g(entry, a) / 1000
    band = weight_band(kg)
    inner = inner_dims(entry, a)
    code = pick_design(entry, usage, band, inner, allowed)
    frag = a.get("fragility") or entry["fragility"]
    ply, flute, strength = board(entry, code, kg, frag)
    out = {"category": entry["category"], "product_name": f"{entry['label']}, {v['label']}",
           "shape": entry["shape"], "fragility": frag, "usage": usage, "weight_band": band,
           "product_dims": list(v["product_dims_mm"]), "inner_dims": inner, "items_per_box": n,
           "insert": entry.get("insert") or "none", "print_look": entry["print_look"],
           "quantity": entry["quantity"], "ply": ply, "flute": flute, "strength": strength}
    if entry.get("features"):
        out["features"] = list(entry["features"])
    if code:
        out["design"] = code
        out["family"] = designs.get(code)["family"]
    out.update({k: x for k, x in sets.items() if k != "usage"})
    return out


def why(entry, code):
    """The brand-facing reason for a listed design ('Opens like a gift')."""
    return next((d["why"] for d in entry["designs"] if d["code"] == code), None)


# ---------------------------------------------------------------- matching free text

def _stem(w):
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and re.search(r"(x|ch|sh)es$", w):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss") and not w[-2].isdigit():
        return w[:-1]
    return w


def _norm(t):
    t = (t or "").lower().replace("&", " and ").replace("'", "")
    t = re.sub(r"(?<=[a-z])-(?=[a-z])", "", t)           # t-shirt → tshirt, roll-on → rollon
    return " ".join(_stem(w) for w in re.sub(r"[^a-z0-9]+", " ", t).split())


def _tokens(norm_text):
    return {w for w in norm_text.split() if w not in STOP and not w.isdigit() and len(w) > 1}


def _index():
    if "index" not in _CACHE:
        rows = []
        df = {}
        for e in load():
            if e.get("generic"):                    # "Your product": only for things we don't list, never matched
                continue
            phrases = {_norm(x) for x in e["aliases"] + [e["label"]]}
            toks = set().union(*(_tokens(p) for p in phrases))
            rows.append((e, phrases, toks))
            for t in toks:
                df[t] = df.get(t, 0) + 1
        _CACHE["index"] = (rows, df)
    return _CACHE["index"]


def find(text, limit=5):
    """Entries the text is about, best first: [(entry, score)]. Score = rarer shared words count more, plus a
    bonus for a whole alias in the text (more for an exact match)."""
    t = _norm(text)
    if not t:
        return []
    said = _tokens(t)
    rows, df = _index()
    out = []
    padded = f" {t} "
    for e, phrases, toks in rows:
        score = sum(1 / math.sqrt(df[w]) for w in said & toks)
        bonus = 0.0
        for p in phrases:
            if p and f" {p} " in padded:
                bonus = max(bonus, 1.5 + 0.5 * len(p.split()) + (2 if p == t else 0))
        if score + bonus > 0:
            out.append((e, round(score + bonus, 3)))
    out.sort(key=lambda x: -x[1])
    return out[:limit]

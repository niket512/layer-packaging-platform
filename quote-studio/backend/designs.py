"""Box families (L1) and catalogue designs (L2), from the FEFCO code (codes cited, drawings our own).

Pure data plus ranking helpers; no pricing import, so pricing.py can read it.
Each design prices on one of the nine dieline generators (its `base`), scaled by its area and rule factors,
until a dedicated generator exists. `art` is the recipe for web/shared/boxart.js.
"""
import json
from pathlib import Path

HERE = Path(__file__).parent

# L1: the overarching families, in display order
FAMILIES = {
    "mailer": {"label": "Mailer box", "for": "D2C orders that open like a gift", "hero": "0427",
               "art": {"r": "mailer"}, "dims": [300, 220, 90]},
    "product": {"label": "Product carton", "for": "One product, shelf or mailer", "hero": "TUCK",
                "art": {"r": "carton"}, "dims": [70, 60, 160]},
    "shipping": {"label": "Shipping carton", "for": "Courier outers, bulk and warehouse", "hero": "0201",
                 "art": {"r": "slotted"}, "dims": [400, 300, 300]},
    "lidbase": {"label": "Lid and base box", "for": "Gift sets, hampers and kits", "hero": "0320",
                "art": {"r": "telescope"}, "dims": [300, 220, 100]},
    "sleeve": {"label": "Sleeve and drawer", "for": "Slide-out reveal", "hero": "0509",
               "art": {"r": "sleeve", "drawer": True, "pull": True}, "dims": [250, 160, 70]},
    "tray": {"label": "Tray and display", "for": "For counters and shelves", "hero": "0802",
             "art": {"r": "tray", "display": True}, "dims": [300, 200, 110]},
    # rigid (set-up) boxes: greyboard wrapped in paper; shown only at a factory that makes rigid (its designs are
    # materials {"rigid": ...} only, so no other route can price them)
    # The styles rigid makers quote in (NEO R3, 12 Dec 2026): one family each, so the factory tab and the brand's box
    # type show them apart. "rigid" stays a valid umbrella on a brief ("a rigid box", no style yet): RIGID_FAMILIES.
    "rigid_lid": {"label": "Rigid lid and base", "for": "Short lid or full-depth lid; classic gift box", "hero": "R-LID",
                  "art": {"r": "rigid", "kind": "lid", "lidDepth": 0.3}, "dims": [200, 150, 75]},
    "rigid_book": {"label": "Rigid magnetic box", "for": "Book-style flap with hidden magnets", "hero": "R-BOOK",
                   "art": {"r": "rigid", "kind": "book"}, "dims": [200, 150, 75]},
    "rigid_drawer": {"label": "Rigid drawer box", "for": "Tray slides out of a sleeve", "hero": "R-DRAW",
                     "art": {"r": "rigid", "kind": "drawer", "pull": True}, "dims": [200, 150, 60]},
    "rigid_neck": {"label": "Rigid shoulder-neck box", "for": "Lid sits on a raised neck; perfume, luxury", "hero": "R-NECK",
                   "art": {"r": "rigid", "kind": "neck"}, "dims": [120, 120, 160]},
    "rigid_fold": {"label": "Rigid collapsible box", "for": "Magnetic box that ships flat", "hero": "R-FOLD",
                   "art": {"r": "rigid", "kind": "book"}, "dims": [250, 200, 80]},
    "rigid_hinge": {"label": "Rigid hinged-lid box", "for": "Lid fixed at the back; jewellery, watches, sweets", "hero": "R-HINGE",
                    "art": {"r": "rigid", "kind": "hinge"}, "dims": [200, 150, 60]},
    "rigid_door": {"label": "Rigid double-door box", "for": "Two doors open from the centre; festive and launch boxes", "hero": "R-DOOR",
                   "art": {"r": "rigid", "kind": "door"}, "dims": [250, 200, 80]},
}
RIGID_FAMILIES = ("rigid_lid", "rigid_book", "rigid_drawer", "rigid_neck", "rigid_fold", "rigid_hinge", "rigid_door")
RIGID_UMBRELLA = "rigid"          # a brief's family before a rigid style is picked ("a rigid box"); not a FAMILIES key

# the code each generator draws exactly (other codes are priced from it, adjusted)
BASE_CODE = {"rsc": "0201", "hsc": "0200", "fol": "0203", "telescope": "0320", "mailer": "0427",
             "tuck_end": "TUCK", "crash_lock": "0713", "sleeve": "0503"}

USES = ("courier", "retail", "gift", "bulk")
SHAPES = {"flat": "Flat", "cube": "Boxy", "tall": "Tall bottle", "round": "Round jar", "set": "A set of items"}

DESIGNS = {}


def _load():
    p = HERE / "designs.json"
    if not p.exists():
        return
    for d in json.loads(p.read_text())["designs"]:
        DESIGNS[d["code"]] = d


_load()


def get(code):
    return DESIGNS.get(str(code)) if code else None


DEFAULT_MATERIALS = ("corrugated", "litholam")

# The designs most factories make, per box type (materials key). The factory tab ranks them first. First cut
# (12 Dec): the corrugated shipping cartons, the three most-asked mono cartons, the two rigid boxes most often briefed.
# Confirm with the founder before relying on the order.
COMMON_BY_MATERIAL = {"corrugated": ["0201", "0711"], "carton": ["TUCK", "0215", "0713", "SEAL"], "rigid": ["R-LID", "R-BOOK", "R-DRAW"]}

# Mono carton families (NEO M2, M10, M13; MONO_BUILD.md): how Indian carton makers sell, by closure and form. Used only
# where a box is a mono carton (the factory tab's carton list, the brand's Design step with Mono carton chosen); each
# design keeps its own `family` everywhere else (corrugated, chat, pricing), so nothing else moves.
# Keys carry a "c_" prefix so they never clash with FAMILIES (sleeve, tray). A design's `carton_family` (designs.json)
# places it; `carton_hidden` keeps it off the mono lists (still priced for saved briefs): the window carton (a feature
# now), the drawer box (on card it is duplex pasted to duplex: a rigid or on-flute box, not a plain mono carton) and the
# corrugated-only designs (0443, 0485, 0818, 0825, 0830: a tuck lid on flute, shelf-ready boxes, a dispenser, a floor stand).
CARTON_FAMILIES = {
    "c_tuck": {"label": "Tuck end", "for": "Straight or reverse tuck, both ends", "hero": "TUCK"},
    "c_lock": {"label": "Lock bottom", "for": "Snap / 1-2-3 bottom, tuck top", "hero": "0215"},
    "c_crash": {"label": "Crash-lock (auto bottom)", "for": "Pre-glued bottom pops open in one move", "hero": "0713"},
    "c_seal": {"label": "Seal end", "for": "Glued shut both ends, tamper-evident", "hero": "SEAL"},
    "c_sleeve": {"label": "Sleeve", "for": "Open band over a box or tray", "hero": "0503"},
    "c_pillow": {"label": "Pillow box", "for": "Curved ends, one glued seam", "hero": "PILLOW"},
    "c_gable": {"label": "Gable / handle carton", "for": "Carry handle on top", "hero": "0217"},
    "c_hanger": {"label": "Hanger / header tab", "for": "Peg hook for store racks", "hero": "0240"},
    "c_traylid": {"label": "Hinged-lid tray", "for": "One-piece box with a hinged lid", "hero": "CAKE"},
    "c_lidbase": {"label": "Lid and base (two-piece)", "for": "Separate lid over a shallow base", "hero": "MITHAI"},
    "c_opentray": {"label": "Open tray", "for": "Lidless board trays", "hero": "0422"},
    "c_display": {"label": "Counter display (POS)", "for": "Counter and shelf display trays", "hero": "0802"},
    "c_shape": {"label": "Speciality shape", "for": "Hexagon and other shaped cartons", "hero": "0730"},
}


def carton_family(d):
    """The mono carton family of a design (CARTON_FAMILIES key), or None (hidden on mono, or none set)."""
    if not d or d.get("carton_hidden"):
        return None
    k = d.get("carton_family")
    return k if k in CARTON_FAMILIES else None


def in_carton_family(key):
    return [d for d in DESIGNS.values() if carton_family(d) == key]


def materials_of(d):
    """Routes a design can be made on (corrugated, litholam = mono carton on flute, card = mono carton, rigid), from its
    `materials` map (per-route dieline settings; rigid: {"assembly": factor}). A design without one is corrugated and litho-lam, as before."""
    m = (d or {}).get("materials")
    return list(m) if isinstance(m, dict) and m else list(DEFAULT_MATERIALS)


def carton_only(d):
    return materials_of(d) == ["card"]


def rigid_only(d):
    """A rigid design (R-LID, R-BOOK ...): made only on the rigid route."""
    return materials_of(d) == ["rigid"]


def rigid_twin(code):
    """The rigid design a folded design becomes when the brand picks Rigid (designs.json `rigid_twin`), or None."""
    d = get(code)
    return d.get("rigid_twin") if d and get(d.get("rigid_twin")) else None


def typical_dims(code):
    """A typical inside size for a design: its own proportions at the family's usual volume (mm, rounded to 5)."""
    d = get(code)
    if not d:
        return None
    base = (FAMILIES.get(d["family"]) or {}).get("dims") or [250, 180, 80]
    r = d.get("art_dims") or base
    k = (base[0] * base[1] * base[2] / (r[0] * r[1] * r[2])) ** (1 / 3)
    return [max(20, round(x * k / 5) * 5) for x in r]


def in_family(fam):
    """Designs of a family; the rigid umbrella ("rigid") is every rigid family's designs."""
    if fam == RIGID_UMBRELLA:
        return [d for d in DESIGNS.values() if d["family"] in RIGID_FAMILIES]
    return [d for d in DESIGNS.values() if d["family"] == fam]


def is_family(fam):
    """A family a brief can carry: a FAMILIES key or the rigid umbrella."""
    return fam in FAMILIES or fam == RIGID_UMBRELLA


def family_holds(fam, d):
    """Whether design d belongs to family fam (the rigid umbrella holds every rigid design)."""
    return bool(d) and (d["family"] == fam or fam == RIGID_UMBRELLA and d["family"] in RIGID_FAMILIES)


def lookup(text):
    """A code or a common name typed by the brand ('0427', 'rsc', 'pizza box') → design code, or None."""
    t = str(text or "").strip().lower().replace("fefco", "").strip()
    if t.upper() in DESIGNS:
        return t.upper()
    if t in DESIGNS:
        return t
    for k, code in ALIASES.items():
        if k in t:
            return code
    return None


ALIASES = {"rsc": "0201", "regular slotted": "0201", "universal box": "0201", "hsc": "0200", "open top": "0200",
           "fol": "0203", "full overlap": "0203", "full flap": "0203", "e-commerce mailer": "0427", "mailer": "0427",
           "pizza": "0462", "cake box": "0462", "tuck end": "TUCK", "tuck-end": "TUCK", "crash lock": "0713",
           "auto bottom": "0713", "auto-bottom": "0713", "shoe box": "0306", "top bottom": "0300", "top-bottom": "0300",
           "lid and base": "0300", "telescope": "0320", "sleeve": "0503", "drawer": "0509", "partition": "0933",
           "display": "0802", "shelf ready": "0818", "shelf-ready": "0818", "peel and seal": "0885", "tray": "0422"}


# ---------------------------------------------------------------- ranking (L2)

def size_class(inner_mm):
    if not inner_mm:
        return None
    m = max(inner_mm)
    return "s" if m <= 200 else "m" if m <= 400 else "l"


WEIGHT_KG = {"lt0.5": 0.4, "0.5-2": 1.5, "2-7": 5, "7-15": 12, "gt15": 20}


def fit(d, usage=None, shape=None, weight_band=None, inner_mm=None):
    """Fit score 0–100 and the reason a design is less suited (None when it fits)."""
    U = d["use"].get(usage, 2) if usage else 2
    Sh = d["shape"].get(shape, 2) if shape else 2
    kg = WEIGHT_KG.get(weight_band)
    lo, hi = d.get("weight_kg") or [0, 50]
    if kg is None:
        Wt = 2
    elif lo <= kg <= hi:
        Wt = 3
    elif kg < lo:
        Wt = 2
    elif kg <= hi * 1.5:
        Wt = 1
    else:
        Wt = 0
    sc = size_class(inner_mm)
    order = ["s", "m", "l"]
    if not sc:
        Z = 2
    elif sc in d.get("size", order):
        Z = 3
    elif any(abs(order.index(sc) - order.index(x)) == 1 for x in d.get("size", order)):
        Z = 1
    else:
        Z = 0
    score = round((4 * U + 3 * Sh + 2 * Wt + 2 * Z + d.get("d2c", 2)) / 36 * 100)
    why = None
    if usage and U == 0:
        why = f"Not made for {USE_LABEL[usage]}"
    elif kg is not None and Wt == 0:
        why = f"Built for up to {hi:g} kg"
    elif sc and Z == 0:
        why = {"s": "Made for bigger boxes", "m": "Made for small or large boxes", "l": "Made for smaller boxes"}[sc]
    return score, why


USE_LABEL = {"courier": "courier", "retail": "the shelf", "gift": "gifting", "bulk": "bulk shipping"}


def good_for(d):
    """'Courier, gifting · bottles, jars · up to 2 kg' from the record."""
    uses = [USE_LABEL[u] for u in USES if d["use"].get(u, 0) >= 2]
    shapes = [SHAPES[s].lower() for s in SHAPES if d["shape"].get(s, 0) >= 2]
    hi = (d.get("weight_kg") or [0, 0])[1]
    parts = [", ".join(uses).capitalize() if uses else None, ", ".join(shapes) if shapes else None,
             f"up to {hi:g} kg" if hi else None]
    return " · ".join(p for p in parts if p)

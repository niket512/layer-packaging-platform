"""Heuristic quotation model: a factory's rate card + a box spec → an itemised quote.

The steps follow the founders' flowchart: product → box dimensions → dieline/blank → sheet area;
protection → board construction (grade, BF and GSM per layer) → corrugation or bought sheets;
appearance → printing; surface finish; cutting and joining operations; inserts → production routing
(material, machine time, tooling) → production economics (quantity, repeat orders) → delivered price
(freight, GST) → final quotation.

Rates are the factory's own costs. Margin and the calibration factor turn them into a price.
The model never needs the factory's machines: it needs the cost of each operation the factory
offers, and it picks the cheapest way the factory can make the box at the ordered quantity.
All money is ₹, before GST unless a field says otherwise.
"""
import copy
import math
import re

import designs
import dieline

INCH = 39.37        # inches per metre

# ---------------------------------------------------------------- rate card

DEFAULT_RATE_CARD = {
    "profile": {"name": "", "city": "", "area": "", "pincode": "", "contact": "", "phone": "", "years": "", "gst": ""},
    "capability": {
        "styles": ["rsc", "hsc", "mailer", "tuck_end"],
        "plies": [3, 5],
        "flutes": ["E", "B", "C"],
        "print_methods": ["none", "flexo"],
        "max_colours": 2,
        "finishes": ["none"],
        "extras": [],
        "inserts": True,
        "board_colours": ["kraft", "white"],  # board colours offered (white = white-top liner)
        "max_sheet_mm": [2000, 1400],     # largest corrugated sheet
        "press_max_mm": [1016, 711],      # offset press, 28 x 40 in
        "press_min_mm": [381, 508],       # 15 x 20 in
        "min_qty": 500,
        "monthly_capacity": 100000,
        "uses": ["courier", "retail", "gift", "bulk"],            # brand use cases served (spec usage keys)
        "categories": ["skincare", "food", "candles", "apparel", "electronics", "jewellery", "books",
                       "industrial", "pharma", "other"],
        "designs": None,                  # catalogue codes made; None = derived from styles + operations (old cards)
        "design_files": [],               # the factory's own design PDFs / images: {name, url, at, status}
    },
    "board_source": "reels",              # reels (makes its own board) | sheets (buys board) | both
    "method": "material",                 # material | weight
    "selling_rate_per_kg": 70,            # weight method only: ₹/kg of finished box
    "materials": {
        "paper_bf": {"16": 36, "18": 38, "20": 41, "22": 44, "25": 48},   # kraft ₹/kg by BF, delivered to the factory (its own input)
        "white_top_per_kg": 52,
        "grades": {                       # board grades: GSM and BF of each layer; any number, keys [a-z0-9_]+
            "standard": {"label": "Standard", "top_gsm": 150, "top_bf": 18, "medium_gsm": 120, "medium_bf": 18,
                         "inner_gsm": 150, "inner_bf": 18, "top_paper": "kraft"},
            "medium": {"label": "Medium", "top_gsm": 180, "top_bf": 20, "medium_gsm": 140, "medium_bf": 18,
                       "inner_gsm": 180, "inner_bf": 20, "top_paper": "kraft"},
            "heavy": {"label": "Heavy-duty", "top_gsm": 200, "top_bf": 22, "medium_gsm": 150, "medium_bf": 20,
                      "inner_gsm": 200, "inner_bf": 22, "top_paper": "kraft"},
            "extra_heavy": {"label": "Extra heavy-duty", "top_gsm": 250, "top_bf": 25, "medium_gsm": 180,
                            "medium_bf": 22, "inner_gsm": 250, "inner_bf": 25, "top_paper": "kraft"},
        },
        "takeup": {"E": 1.25, "B": 1.35, "C": 1.45, "A": 1.5, "F": 1.2},   # flute physics: kept as constants
        "trim_pct": 3,                    # corrugator reel and side trim on board made from reels
        "rates_updated": "",              # date the paper prices were set (YYYY-MM-DD); flagged after 30 days
        "starch_gsm": 8,                  # per glue line
        "top_sheet_gsm": 280,             # printed duplex/art top sheet for litho-lam
        "top_sheet_per_kg": 46,
        "wastage_pct": 5,                 # old cards: one flat %, used when wastage.mode is "flat"
        "wastage": {                      # set-up sheets per operation in the route + running % (new cards)
            "setup_sheets": {"slot_crease": 10, "die_cut": 15, "rotary_die": 60, "digital_cut": 3,     # fitted to the
                             "flexo_per_colour": 20, "offset_per_colour": 15, "digital": 5, "lamination": 10},  # real quote
            "run_pct": {"plain": 2.0, "flexo": 3.0, "offset": 2.0, "digital": 1.5, "die_cut": 1.0,
                        "complex_die": 1.5},
        },
    },
    "board_rates": {                      # bought corrugated sheets, standard grade, before inward freight
        "unit": "m2",                     # m2 | sqft | kg
        "ply_3": 22, "ply_5": 34, "ply_7": 46, "ply_9": 58,
        "inward_freight_pct": 3,
        "white_top_pct": 8,               # extra for white-top sheets over kraft
    },
    "making": {
        "corrugation_per_kg": 9,          # converting paper reels into board, ₹ per kg
        "pasting_per_m2": 7,              # litho-lam: printed sheet onto single-face flute
        "packing_per_box": 0.15,
        "min_job_value": 3000,            # smallest job worth running, ₹
    },
    "operations": {                       # cutting and joining: offered or not, and the factory's rates
        "slot_crease": {"offered": True, "setup": 400, "per_1000": 450},
        "die_cut": {"offered": True, "die_base": 1200, "cut_per_inch": 15, "crease_per_inch": 15,
                    "perf_per_inch": 25, "setup": 800, "per_1000": 600},
        "rotary_die": {"offered": False, "die_base": 8000, "rule_per_inch": 120, "setup": 1500, "per_1000": 250},
        "digital_cut": {"offered": False, "setup": 300, "per_sheet": 30},
        "strip": {"offered": True, "per_1000": 150},          # per cut-out, per 1,000 boxes
        "side_glue": {"offered": True, "per_box": 0.40},
        "stitch": {"offered": False, "per_box": 0.60},
        "tape_joint": {"offered": False, "per_box": 0.50},
        "lock_bottom": {"offered": False, "per_box": 1.00},
        "window_patch": {"offered": False, "per_box": 1.20, "film_per_m2": 15},
        "hand_assembly": {"offered": True, "per_box": 0.60},
    },
    "printing": {
        "flexo_plate_per_cm2": 1.5,
        "flexo_makeready": 500,           # per colour
        "flexo_per_1000": 250,            # per colour per 1,000 sheets
        "offset_plate": 800,              # per colour
        "offset_makeready": 450,          # per colour
        "offset_per_1000": 300,           # per colour per 1,000 sheets
        "digital_per_m2": 55,
        "digital_setup": 1200,
    },
    "finishing": {
        "gloss_lam_per_m2": 9,
        "matte_lam_per_m2": 11,
        "varnish_per_m2": 4,
        "spot_uv_block": 2500,
        "spot_uv_per_m2": 30,
        "foil_block": 2500,
        "foil_per_1000": 1500,
    },
    "commercial": {
        "margin_pct": 15,
        "gst_pct": 5,                     # HSN 4819, since 22 Sep 2025
        "tooling": "separate",            # separate | spread
        "repeat_discount_pct": 0,         # off the box price on reorders of an existing design
        "payment": "50% advance, balance before dispatch",
        "validity_days": 15,
        "lead": {"plain": 7, "printed": 12, "new_die": 3},
        "review_rules": {"below_moq": True, "extras": True, "insert": False, "repeat": True},
        "auto_approve": False,
    },
    "calibration": {"factor": 1.0, "references": []},
    "dies": [],                           # dies the factory holds: {id, design, inner_mm, flute, ups, kind, client, ...}
}

# Which operations can cut each style, and which joint it needs (any one option will do)
SLOTTED = {"rsc", "hsc", "fol", "telescope"}
CUT_ROUTES = {st: (["slot_crease"] if st in SLOTTED else []) + ["die_cut", "rotary_die", "digital_cut"]
              for st in dieline.STYLES}
JOINTS = {st: (["side_glue", "stitch", "tape_joint"] if st in SLOTTED else
               ["lock_bottom"] if st == "crash_lock" else
               ["side_glue"] if st in ("tuck_end", "sleeve") else [])
          for st in dieline.STYLES}
JOINT_OPS = {"none": [], "glue": ["side_glue"], "tape_or_stitch": ["side_glue", "stitch", "tape_joint"],
             "lock_bottom": ["lock_bottom"]}


def joint_ops_for(s):
    """Joint operations that can close this box: the design's own joint, else the base style's."""
    d = designs.get(s.get("design"))
    return JOINT_OPS.get(d.get("joint"), JOINTS[s["style"]]) if d else JOINTS[s["style"]]


def apply_design(geo, s):
    """Scale the base dieline to the design: board area by its area factor, rule by its rule factor."""
    d = designs.get(s.get("design"))
    if not d:
        return geo
    if geo.get("exact"):                          # drawn by its own generator: the dieline is the truth
        geo = dict(geo)
        geo["design_label"] = f"{d['name']} (FEFCO {d['code']})" if d["code"][0].isdigit() else d["name"]
        return geo
    af, rf = float(d["adj"].get("area", 1) or 1), float(d["adj"].get("rule", 1) or 1)
    k = math.sqrt(af)
    geo = dict(geo)
    geo["blank_mm"] = [round(geo["blank_mm"][0] * k, 1), round(geo["blank_mm"][1] * k, 1)]
    geo["blank_m2"] = round(geo["blank_m2"] * af, 4)
    geo["net_m2"] = round(geo["net_m2"] * af, 4)
    for key in ("cut_m", "crease_m", "perf_m", "rule_m"):
        geo[key] = round(geo[key] * rf, 2)
    j = d.get("joint")
    if j == "none":
        geo["joints"] = 0
    elif j in ("glue", "tape_or_stitch"):
        geo["joints"] = max(1, geo["joints"]) if d.get("pieces", 1) == 1 else max(geo["joints"], d["pieces"])
    elif j == "lock_bottom":
        geo["joints"], geo["lock_bottom"] = max(1, geo["joints"]), True
    geo["design"] = d["code"]
    geo["design_label"] = f"{d['name']} (FEFCO {d['code']})"
    if d["code"] != designs.BASE_CODE.get(d["base"]):
        geo["notes"] = list(geo.get("notes") or []) + [
            f"{d['name']} (FEFCO {d['code']}): priced from the {dieline.STYLES[d['base']].split(' (')[0].lower()} "
            f"dieline, adjusted; confirm the die"]
    return geo


ROUTE_LABEL = {"slot_crease": "slotter (no die)", "die_cut": "flat die", "rotary_die": "rotary die",
               "digital_cut": "digital cutting (no die)"}
OP_LABEL = {"slot_crease": "Slotting", "die_cut": "Die-cutting", "rotary_die": "Rotary die-cutting",
            "digital_cut": "Digital cutting", "strip": "Stripping cut-outs", "side_glue": "Side-seam gluing",
            "stitch": "Stitching", "tape_joint": "Taped joint", "lock_bottom": "Lock-bottom gluing",
            "window_patch": "Window patching", "hand_assembly": "Hand assembly"}

# indicative machine speeds (sheets or boxes per hour) and set-up hours, for routing and lead time
SPEED = {
    "corrugator": (1500, 0.5), "flexo": (2500, 0.5), "offset": (3500, 0.4), "digital": (250, 0.3),
    "litholam": (1200, 0.5), "laminate": (1500, 0.5), "varnish": (2000, 0.3), "spot_uv": (1200, 0.5),
    "foil": (1000, 0.7), "diecut": (1000, 1.0), "rotary": (5000, 1.5), "plotter": (60, 0.2),
    "slotter": (2500, 0.5), "glue": (5000, 0.5), "stitch": (600, 0.2), "tape": (400, 0.1),
    "lockbottom": (4000, 1.0), "window": (3000, 0.7), "strip": (1500, 0.2), "partition": (800, 0.3),
}

COVERAGE = {"logo": 0.15, "partial": 0.45, "full": 0.95}

# insert kinds: board strips (slotted together), die-cut board, and materials a box plant usually buys in
INSERT_STRIPS = {"partition", "divider"}
INSERT_DIECUT = {"insert", "diecut_tray", "paperboard"}
INSERT_CODE = {"partition": "0933", "insert": "0952", "diecut_tray": "0912", "paperboard": "0954"}   # drawn exactly
INSERT_BOUGHT = {"foam": "Foam", "epe": "EPE foam", "eva": "EVA foam", "pulp": "Moulded pulp", "honeycomb": "Honeycomb"}


def deep_merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if v is None:                       # a cleared form field keeps the default
            continue
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def validate_rate_card(rc):
    """Every number in the defaults must still be a non-negative number. Returns a list of problems."""
    full, bad = full_rate_card(rc), []

    def walk(d, f, path):
        for k, v in d.items():
            p = f"{path}.{k}" if path else k
            if isinstance(v, dict):
                walk(v, f.get(k) if isinstance(f.get(k), dict) else {}, p)
            elif isinstance(v, (int, float)) and not isinstance(v, bool):
                x = f.get(k)
                if isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0:
                    bad.append(p)
    walk(DEFAULT_RATE_CARD, full, "")
    for key, g in full["materials"]["grades"].items():          # every grade, the factory's own ones too
        p = f"materials.grades.{key}"
        if not GRADE_KEY.fullmatch(str(key)) or not isinstance(g, dict):
            bad.append(p)
            continue
        for f in GRADE_LAYERS:
            x, (lo, hi) = g.get(f), (GSM_RANGE if f.endswith("gsm") else BF_RANGE)
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not lo <= x <= hi:
                bad.append(f"{p}.{f}")
    return bad


def full_rate_card(rc):
    """Defaults + the factory's card. Cards saved before operations and paper grades existed are
    converted from their old fields, so nothing published earlier changes its prices."""
    rc = rc or {}
    full = deep_merge(DEFAULT_RATE_CARD, rc)
    old_mk, old_mat = rc.get("making") or {}, rc.get("materials") or {}
    if "operations" not in rc:
        styles = (rc.get("capability") or {}).get("styles") or full["capability"]["styles"]
        ops = full["operations"]
        per_inch = round(old_mk["die_per_m"] / INCH, 2) if "die_per_m" in old_mk else ops["die_cut"]["cut_per_inch"]
        ops["slot_crease"].update(offered=bool(SLOTTED & set(styles)),
                                  setup=old_mk.get("slotter_setup", ops["slot_crease"]["setup"]),
                                  per_1000=old_mk.get("slotter_per_1000", ops["slot_crease"]["per_1000"]))
        ops["die_cut"].update(offered=any(s not in SLOTTED for s in styles),
                              die_base=old_mk.get("die_base", ops["die_cut"]["die_base"]),
                              cut_per_inch=per_inch, crease_per_inch=per_inch,
                              setup=old_mk.get("diecut_makeready", ops["die_cut"]["setup"]),
                              per_1000=old_mk.get("diecut_per_1000", ops["die_cut"]["per_1000"]))
        ops["side_glue"].update(offered=any(JOINTS[s] and "side_glue" in JOINTS[s] for s in styles if s in JOINTS),
                                per_box=old_mk.get("glue_per_box", ops["side_glue"]["per_box"]))
    if "paper_bf" not in old_mat and "kraft_per_kg" in old_mat:
        k = old_mat["kraft_per_kg"]
        num = isinstance(k, (int, float)) and not isinstance(k, bool)
        full["materials"]["paper_bf"] = {b: (k + d if num else k)            # non-numbers left for validation
                                         for b, d in (("16", -2), ("18", 0), ("20", 3), ("22", 6), ("25", 10))}
    if not isinstance(old_mat.get("wastage"), dict):     # saved before set-up sheets existed: keep the flat %
        full["materials"]["wastage"]["mode"] = "flat"
    raw_grades = old_mat.get("grades") if isinstance(old_mat.get("grades"), dict) else {}
    defaults = DEFAULT_RATE_CARD["materials"]["grades"]
    grades = {k: norm_grade(raw_grades.get(k), v) for k, v in defaults.items()}
    for k, v in raw_grades.items():
        if k not in defaults and isinstance(v, dict):
            grades[k] = norm_grade(v, {**grades["standard"], "label": str(k).replace("_", " ").capitalize()})
    if "grades" not in old_mat and ("liner_gsm" in old_mat or "medium_gsm" in old_mat):
        lg = old_mat.get("liner_gsm", 150)
        grades["standard"].update(top_gsm=lg, inner_gsm=lg, medium_gsm=old_mat.get("medium_gsm", 120))
    full["materials"]["grades"] = grades
    return full


GRADE_LAYERS = ("top_gsm", "top_bf", "medium_gsm", "medium_bf", "inner_gsm", "inner_bf")
TOP_PAPERS = {"kraft": "Kraft", "white_top": "White-top kraft", "duplex": "Duplex"}
GRADE_KEY = re.compile(r"[a-z0-9_]{1,40}")
GSM_RANGE, BF_RANGE = (60, 500), (10, 45)


def norm_grade(raw, base):
    """One board grade in the per-layer form. Old cards' liner_gsm / liner_bf mean both the top and the
    inner liner (so their prices do not move); top_/inner_ keys win when both are present."""
    g = dict(base)
    raw = raw if isinstance(raw, dict) else {}
    for k in ("liner_gsm", "liner_bf"):
        if raw.get(k) is not None:
            g["top_" + k[6:]] = g["inner_" + k[6:]] = raw[k]
    for k, v in raw.items():
        if v is not None and k not in ("liner_gsm", "liner_bf"):
            g[k] = v
    g.pop("liner_gsm", None)
    g.pop("liner_bf", None)
    if g.get("top_paper") not in TOP_PAPERS:
        g["top_paper"] = "kraft"
    return g


def grade_of(rc, key):
    """The grade a spec asks for, or the factory's standard grade."""
    gr = rc["materials"]["grades"]
    g = gr.get(key)
    return g if isinstance(g, dict) and g.get("offered", True) is not False else gr["standard"]


def grades_offered(rc):
    """Grade keys this factory offers brands, in its own order (the four named grades first)."""
    return [k for k, g in rc["materials"]["grades"].items()
            if isinstance(g, dict) and (k == "standard" or g.get("offered", True) is not False)]


def grade_label(rc, key):
    """A grade is named by its papers: '150/120/150 GSM' (with the top paper when it isn't kraft)."""
    g = rc["materials"]["grades"].get(key)
    if not isinstance(g, dict) or g.get("top_gsm") is None:
        return key.replace("_", " ").capitalize()
    paper = "" if g.get("top_paper", "kraft") == "kraft" else TOP_PAPERS.get(g["top_paper"], g["top_paper"]) + " top "
    return f"{paper}{g['top_gsm']:g}/{g['medium_gsm']:g}/{g['inner_gsm']:g} GSM"


def grade_bf(g):
    return (f"BF {g['top_bf']:g}/{g['medium_bf']:g}/{g['inner_bf']:g}" if len({g['top_bf'], g['medium_bf'], g['inner_bf']}) > 1
            else f"BF {g['top_bf']:g}")


def grade_text(g):
    """'150/120/150 GSM · BF 22/18/18', or with a white top: 'White-top 150 / 120 / 150 GSM ...'."""
    gs = f"{g['top_gsm']:g}/{g['medium_gsm']:g}/{g['inner_gsm']:g} GSM"
    bf = f"BF {g['top_bf']:g}/{g['medium_bf']:g}/{g['inner_bf']:g}" if len({g['top_bf'], g['medium_bf'], g['inner_bf']}) > 1 \
        else f"BF {g['top_bf']:g}"
    paper = "" if g.get("top_paper", "kraft") == "kraft" else TOP_PAPERS[g["top_paper"]] + " top · "
    return paper + gs + " · " + bf


def styles_ready(rc):
    """Styles this factory both chooses to make and has the operations for."""
    rc = full_rate_card(rc) if "operations" not in rc else rc
    ops = rc["operations"]
    out = []
    for st in rc["capability"]["styles"]:
        if st not in CUT_ROUTES:
            continue
        cut = any(ops[r]["offered"] for r in CUT_ROUTES[st])
        joint = not JOINTS[st] or any(ops[j]["offered"] for j in JOINTS[st])
        if cut and joint:
            out.append(st)
    return out


# ---------------------------------------------------------------- spec

SPEC_DEFAULTS = {
    "style": "mailer", "inner_dims": [250, 180, 80], "quantity": 1000, "quantity_breaks": None,
    "ply": 3, "flute": None, "board_colour": "kraft", "strength": "standard", "print_method": "none",
    "print_colours": 0, "print_sides": "outside", "coverage": "logo", "finish": "none", "extras": [],
    "features": [], "insert": "none", "items_per_box": 1, "design_status": "new", "pincode": "", "city": "",
}
FLUTES_FOR_PLY = {3: ("E", "B", "C", "A", "F"), 5: ("BC", "EB", "BE", "AC"), 7: ("BC",), 9: ("BC",)}
PLIES = (3, 5, 7, 9)
CALIPER_7PLY = 10.0
CALIPER_9PLY = 14.0


def ply_caliper(ply):
    """Board thickness to hand the dieline for triple and quad wall (None: the flute decides)."""
    return {7: CALIPER_7PLY, 9: CALIPER_9PLY}.get(int(ply or 3))


def norm_spec(spec, rc=None):
    """Fill and tidy a spec. With the factory's rate card, a board grade it doesn't offer becomes standard."""
    s = dict(SPEC_DEFAULTS)
    s.update({k: v for k, v in (spec or {}).items() if v is not None})
    d = designs.get(s.get("design"))
    if d:                                         # a catalogue design prices on its base generator
        s["style"] = d["base"]
    else:
        s.pop("design", None)
    s["ply"] = int(s["ply"]) if int(s["ply"]) in PLIES else 3
    if s.get("flute") not in FLUTES_FOR_PLY[s["ply"]]:      # e.g. BC on 3-ply is not a real board
        s["flute"] = default_flute(s["style"], s["inner_dims"], s["ply"])
    if s["print_method"] == "none":
        s["print_colours"] = 0
    elif not s.get("print_colours"):
        s["print_colours"] = 4 if s["print_method"] in ("offset", "digital") else 1
    s["print_colours"] = int(s["print_colours"])
    s["quantity"] = max(1, int(s["quantity"]))
    s["extras"] = list(s.get("extras") or [])
    s["features"] = [f for f in (s.get("features") or []) if f in dieline.FEATURES]
    if rc is not None:
        if s["strength"] not in grades_offered(rc):
            s["strength"] = "standard"
    elif not GRADE_KEY.fullmatch(str(s["strength"])):
        s["strength"] = "standard"
    if s["style"] not in dieline.STYLES:
        raise ValueError(f"unknown box style {s['style']!r}")
    # printed lid-and-base boxes are two die-cut trays; plain/flexo ones are slotted (FEFCO 0320)
    s["form"] = "trays" if s["style"] == "telescope" and s.get("print_method") in ("offset", "digital") else None
    return s


def default_flute(style, dims, ply):
    if ply in (5, 7, 9):
        return "BC"
    big = max(dims or [0]) > 400
    if style in ("mailer", "tuck_end", "crash_lock", "tray", "sleeve"):
        return "B" if big else "E"
    return "C" if big else "B"


def default_breaks(q):
    out = []
    for m in (1, 2, 5):
        v = int(q * m)
        v = int(round(v, -2)) if v >= 1000 and m > 1 else v
        if v not in out:
            out.append(v)
    return out


# ---------------------------------------------------------------- board

def _bf_rate(paper_bf, bf):
    """₹/kg for a BF grade: exact if listed, else the nearest listed grade at or above it."""
    rates = {int(k): v for k, v in paper_bf.items()}
    if bf in rates:
        return rates[bf]
    higher = [k for k in rates if k >= bf]
    return rates[min(higher)] if higher else rates[max(rates)]


def _flutes(ply, flute):
    if ply == 7:
        return ["B", "C", "C"] if flute == "BC" else [flute] * 3
    if ply == 9:
        return ["B", "C", "B", "C"] if flute == "BC" else [flute] * 4
    if len(flute) == 2:                                          # double wall, e.g. BC, EB
        return list(flute)
    return [flute] * ((ply - 1) // 2)


STARCH_PER_KG = 30          # ₹/kg of corrugating starch (a constant, named so the equation shows it)


def board_build(s, rc):
    """Layers of the board with GSM and BF per layer, kg/m² and ₹/m² (material only, from paper reels).
    The grade gives the top liner, the flutes and the inner liner; middle liners (5, 7, 9-ply) take the inner spec."""
    m = rc["materials"]
    grade = grade_of(rc, s["strength"])
    ply, flute = s["ply"], s["flute"]
    litholam = s["print_method"] == "offset"
    flutes = _flutes(ply, flute)
    paper = grade.get("top_paper", "kraft")
    medium_rate = _bf_rate(m["paper_bf"], grade["medium_bf"])
    layers = []
    n_liners = (ply + 1) // 2
    for i in range(n_liners):
        side = "top" if i == 0 else "inner"
        gsm, bf = grade[side + "_gsm"], grade[side + "_bf"]
        if i == 0 and litholam:
            layers.append({"role": "Printed top sheet", "gsm": m["top_sheet_gsm"], "per_kg": m["top_sheet_per_kg"],
                           "corrugated": False})
        elif i == 0 and paper == "duplex":
            layers.append({"role": "Duplex top liner", "gsm": gsm, "bf": bf, "per_kg": m["top_sheet_per_kg"],
                           "corrugated": True, "paper": "duplex"})
        elif i == 0 and (s["board_colour"] == "white" or paper == "white_top"):
            layers.append({"role": "White-top liner", "gsm": gsm, "bf": bf, "per_kg": m["white_top_per_kg"],
                           "corrugated": True, "paper": "white_top"})
        else:
            layers.append({"role": f"Kraft liner {bf} BF", "gsm": gsm, "bf": bf,
                           "per_kg": _bf_rate(m["paper_bf"], bf), "corrugated": True})
        if i < len(flutes):
            f = flutes[i]
            tk = m["takeup"].get(f, 1.3)
            layers.append({"role": f"{f}-flute medium {grade['medium_bf']} BF",
                           "gsm": round(grade["medium_gsm"] * tk, 1), "flat_gsm": grade["medium_gsm"],
                           "bf": grade["medium_bf"], "per_kg": medium_rate, "corrugated": True, "takeup": tk})
    glue_lines = 2 * len(flutes) - (1 if litholam else 0)
    layers.append({"role": "Starch", "gsm": m["starch_gsm"] * glue_lines, "per_kg": STARCH_PER_KG, "corrugated": True})
    gsm = sum(l["gsm"] for l in layers)
    corr_gsm = sum(l["gsm"] for l in layers if l["corrugated"])
    std = grade_of(rc, "standard")
    std_gsm = (std["top_gsm"] + (n_liners - 1) * std["inner_gsm"]
               + sum(std["medium_gsm"] * m["takeup"].get(f, 1.3) for f in flutes))
    paper_gsm = sum(l["gsm"] for l in layers if l["role"] != "Starch" and l["corrugated"])
    key = s["strength"] if s["strength"] in rc["materials"]["grades"] else "standard"
    name = key.replace("_", " ") if key in DEFAULT_RATE_CARD["materials"]["grades"] else grade_label(rc, key)
    return {"ply": ply, "flute": flute, "strength": key, "grade_label": grade_label(rc, key),
            "top_paper": paper, "layers": layers, "gsm": round(gsm, 1),
            "kg_m2": round(gsm / 1000, 4), "corr_kg_m2": round(corr_gsm / 1000, 4),
            "inr_m2": round(sum(l["gsm"] / 1000 * l["per_kg"] for l in layers), 3),
            "corr_inr_m2": round(sum(l["gsm"] / 1000 * l["per_kg"] for l in layers if l["corrugated"]), 3),
            "grade_factor": round(paper_gsm / std_gsm, 3) if std_gsm else 1.0,
            "label": f"{ply}-ply {flute}-flute, {name} grade, " +
                     "/".join(f"{l.get('flat_gsm', l['gsm']):g}" for l in layers if l['role'] != 'Starch') + " GSM"}


def sheet_board_rate(s, rc, board):
    """₹/m² of bought corrugated board (standard grade scaled to the chosen grade) incl. inward freight."""
    br = rc["board_rates"]
    rate = br.get(f"ply_{s['ply']}", br["ply_3"])
    unit = br.get("unit", "m2")
    if unit == "sqft":
        rate = rate * 10.764
    elif unit == "kg":
        rate = rate * board["corr_kg_m2"]
    if unit != "kg":
        base = board_build({**s, "strength": "standard", "print_method": "none", "board_colour": "kraft"}, rc)
        rate = rate * (board["corr_inr_m2"] / base["corr_inr_m2"] if base.get("corr_inr_m2") else board["grade_factor"])
    white = s.get("board_colour") == "white" or board.get("top_paper") in ("white_top", "duplex")
    if white and s.get("print_method") != "offset":                                 # litho-lam covers the board
        rate = rate * (1 + br.get("white_top_pct", 0) / 100)
    return rate * (1 + br.get("inward_freight_pct", 0) / 100)


def board_sources(rc):
    src = rc.get("board_source", "reels")
    return ["reels", "sheets"] if src == "both" else [src if src in ("reels", "sheets") else "reels"]


# ---------------------------------------------------------------- board strength (L3: indicative meters, ladders)

# Which boards make sense for each kind of box: (ply, flute) pairs, thinnest first
BOARD_KIND = {"mailer": "mailer", "tuck_end": "product", "crash_lock": "product", "sleeve": "product",
              "tray": "tray", "telescope": "lidbase", "rsc": "shipping", "hsc": "shipping", "fol": "shipping"}
DESIGN_BOARD = {
    "mailer": [(3, "F"), (3, "E"), (3, "B"), (5, "EB")],
    "product": [(3, "F"), (3, "E"), (3, "B")],
    "tray": [(3, "E"), (3, "B"), (3, "C"), (5, "EB"), (5, "BC")],
    "lidbase": [(3, "E"), (3, "B"), (3, "C"), (5, "EB"), (5, "BC")],
    "shipping": [(3, "E"), (3, "B"), (3, "C"), (3, "A"), (5, "EB"), (5, "BC"), (7, "BC"), (9, "BC")],
}
SHEET_FLUTES = {3: ("E", "B", "C"), 5: ("BC",), 7: ("BC",), 9: ("BC",)}      # what corrugated-sheet suppliers stock
# ladder rungs: (id, label, ply, flute, strength)
LADDER_LIGHT = [("light", "Light", 3, "E", "standard"), ("everyday", "Everyday", 3, "B", "standard"),
                ("sturdy", "Sturdy", 3, "B", "medium"), ("strong", "Strong", 5, "EB", "medium")]
LADDER_HEAVY = [("light", "Light", 3, "B", "standard"), ("everyday", "Everyday", 3, "C", "medium"),
                ("strong", "Strong", 5, "BC", "medium"), ("heavy", "Heavy", 5, "BC", "heavy"),
                ("extra", "Extra heavy", 7, "BC", "extra_heavy"), ("quad", "Quad wall", 9, "BC", "extra_heavy")]
LADDERS = {"mailer": LADDER_LIGHT, "product": LADDER_LIGHT, "tray": LADDER_LIGHT,
           "lidbase": LADDER_HEAVY, "shipping": LADDER_HEAVY}
FLUTE_PITCH = {"F": 2.4, "E": 3.2, "B": 6.5, "C": 7.9, "A": 8.7}          # mm, crest to crest
PRINT_ON = {"F": "crisp", "E": "crisp", "B": "good", "C": "bold", "A": "bold"}
STACK_NEED = {"none": 3, "light": 3, "medium": 6, "heavy": 8}               # courier handling ≈ 3 high
# trade rule: burst strength (kg/cm²) → safe load inside a box (kg)
BURST_TO_KG = [(4, 2), (6, 4), (8.8, 9), (10.5, 16), (12.3, 23), (14.1, 29), (19.3, 43), (24.6, 54)]


def board_caliper(ply, flute):
    return ply_caliper(ply) or dieline.CALIPER.get(flute, 3.0)


def _interp(pts, x):
    if x <= pts[0][0]:
        return pts[0][1] * x / pts[0][0] if pts[0][0] else 0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    (x0, y0), (x1, y1) = pts[-2], pts[-1]
    return y1 + (y1 - y0) / (x1 - x0) * (x - x1)


def board_layers(board, colour="kraft"):
    """Paper layers top (outside) to bottom, for drawing: role liner|medium, flat GSM, BF, colour, flute."""
    paper = [l for l in board["layers"] if l["role"] != "Starch"]
    kraft_bf = next((l["bf"] for l in paper if "bf" in l and "takeup" not in l), 18)
    flutes = _flutes(board["ply"], board["flute"])
    out, fi = [], 0
    for i, l in enumerate(paper):
        if "takeup" in l:
            out.append({"role": "medium", "gsm": l["flat_gsm"], "bf": l["bf"], "colour": "kraft",
                        "flute": flutes[fi] if fi < len(flutes) else flutes[-1], "takeup": l["takeup"]})
            fi += 1
        else:
            top = l["role"] == "Printed top sheet"
            white = l.get("paper") in ("white_top", "duplex") or l["role"].startswith("White")
            out.append({"role": "liner", "gsm": l["gsm"], "bf": l.get("bf", 14 if top else kraft_bf),
                        "colour": "printed" if top else "white" if white else "kraft",
                        **({"paper": l["paper"]} if l.get("paper") else {})})
    return out


def board_metrics(board, geo, kg):
    """Indicative strength of a board for one box (labelled 'the factory confirms'). Pure.
    board: board_build() output; geo: needs outer_mm (and caliper_mm); kg: packed product weight.
    SCT ≈ GSM × BF / 1000 per layer (medium × take-up); ECT = 0.7 ΣSCT; BCT by McKee;
    burst by the trade rule; safe load inside from burst; stacks from BCT with a safety factor of 5."""
    layers = board_layers(board)
    sct = sum(l["gsm"] * l["bf"] / 1000 * (l.get("takeup", 1) if l["role"] == "medium" else 1) for l in layers)
    ect = 0.7 * sct                                                          # kN/m
    cal = geo.get("caliper_mm") or board_caliper(board["ply"], board["flute"])
    L, W = (geo.get("outer_mm") or [300, 200, 100])[:2]
    perim = 2 * (L + W) / 1000
    bct = 5.87 * ect * 1000 * math.sqrt(cal / 1000 * perim) / 9.81          # kg
    burst = sum(l["gsm"] * l["bf"] / 1000 * (1 if l["role"] == "liner" else 0.5) for l in layers)
    holds = max(0.0, _interp(BURST_TO_KG, burst))
    box_kg = (geo.get("net_m2") or 0) * board.get("kg_m2", 0)
    packed = max(0.05, (kg or 0) + box_kg)
    stacks = 1 + int((bct / 5) // packed)
    top = layers[0]
    outer = _flutes(board["ply"], board["flute"])[0]
    pr = "crisp" if top["colour"] == "printed" else PRINT_ON.get(outer, "good")
    return {"ect": round(ect, 2), "bct_kg": round(bct), "burst": round(burst, 1), "holds_kg": round(holds, 1),
            "stacks": stacks, "packed_kg": round(packed, 2), "caliper_mm": cal, "print": pr,
            "brighter": top["colour"] == "white"}


def board_flutes(rc, style, ply):
    """Flutes this factory can give this kind of box at this ply (hide what it can't make)."""
    kind = BOARD_KIND.get(style, "shipping")
    allowed = [f for p, f in DESIGN_BOARD[kind] if p == ply]
    if ply not in rc["capability"]["plies"]:
        return []
    if "reels" in board_sources(rc):
        runs = set(rc["capability"]["flutes"])
        return [f for f in allowed if all(x in runs for x in _flutes(ply, f))]
    return [f for f in allowed if f in SHEET_FLUTES.get(ply, ())]


def board_options(rc, style):
    """Plies, flutes per ply and grades this factory offers for this kind of box."""
    rc = full_rate_card(rc) if "operations" not in rc else rc
    plies = [p for p in PLIES if board_flutes(rc, style, p)]
    grades = grades_offered(rc)
    colours = [c for c in rc["capability"].get("board_colours") or ["kraft", "white"] if c in ("kraft", "white")]
    return {"plies": plies, "flutes": {p: board_flutes(rc, style, p) for p in plies}, "grades": grades,
            "colours": colours or ["kraft"]}


def nearest_flute(flute, choices):
    if not choices:
        return None
    if flute in choices:
        return flute
    c = dieline.CALIPER.get(flute, 3.0)
    return min(choices, key=lambda f: (abs(dieline.CALIPER.get(f, 3.0) - c), dieline.CALIPER.get(f, 3.0)))


def board_ladder(rc, style):
    """The strength cards for this kind of box, with flutes swapped for ones the factory runs and
    rungs it can't make dropped. Returns [{id, label, ply, flute, strength}]."""
    opts = board_options(rc, style)
    out, seen = [], set()
    for rid, label, ply, flute, strength in LADDERS[BOARD_KIND.get(style, "shipping")]:
        f = nearest_flute(flute, opts["flutes"].get(ply) or [])
        if not f or strength not in opts["grades"] or (ply, f, strength) in seen:
            continue
        seen.add((ply, f, strength))
        out.append({"id": rid, "label": label, "ply": ply, "flute": f, "strength": strength})
    return out



# ---------------------------------------------------------------- designs, uses and dies the factory holds

USES = ("courier", "retail", "gift", "bulk")
CATEGORIES = ("skincare", "food", "candles", "apparel", "electronics", "jewellery", "books", "industrial",
              "pharma", "other")
DIE_ROUTE = {"flat": "die_cut", "rotary": "rotary_die"}
DIE_TOL_MM, DIE_CALIPER_TOL_MM = 3, 1.0


def maker_uses(rc):
    """{'uses': [...], 'categories': [...]} this factory serves, known keys only, in a stable order."""
    cap = (rc or {}).get("capability") or {}
    uses = cap.get("uses") if isinstance(cap.get("uses"), list) else list(USES)
    cats = cap.get("categories") if isinstance(cap.get("categories"), list) else list(CATEGORIES)
    return {"uses": [u for u in USES if u in uses], "categories": [c for c in CATEGORIES if c in cats]}


def design_needs(rc, d):
    """Can this factory's operations make a catalogue design? (ok, why). Ignores which styles it ticked."""
    ops = rc["operations"]
    st = d["base"]
    routes = [r for r in CUT_ROUTES.get(st, []) if ops[r]["offered"]]
    if d.get("cut") == "die":
        routes = [r for r in routes if r != "slot_crease"]
    if not routes:
        return False, "Needs die-cutting" if d.get("cut") == "die" or st not in SLOTTED else "Needs a slotter or die"
    jo = JOINT_OPS.get(d.get("joint"), JOINTS.get(st, []))
    if jo and not any(ops[j]["offered"] for j in jo):
        return False, {"lock_bottom": "Needs lock-bottom gluing"}.get(d.get("joint"), "Needs side-seam gluing" if
                                                                     jo == ["side_glue"] else "Needs gluing, stitching or taping")
    return True, None


def maker_designs(rc):
    """Catalogue codes the factory makes: its own list, or (old cards) every design its styles and operations allow."""
    rc = full_rate_card(rc)
    own = rc["capability"].get("designs")
    if isinstance(own, list):
        return [c for c in own if designs.get(c)]
    ready = set(styles_ready(rc))
    return [c for c, d in designs.DESIGNS.items() if d["base"] in ready and design_needs(rc, d)[0]]


def match_die(s, rc, route):
    """A die the factory already holds that cuts this box on this route: same design, inside size within
    ±3 mm per side (length and width sorted), same flute or a board within 1 mm of its caliper."""
    code = s.get("design") or designs.BASE_CODE.get(s["style"])
    want = sorted(float(x) for x in s["inner_dims"][:2]) + [float(s["inner_dims"][2])]
    cal = board_caliper(s["ply"], s["flute"])
    for die in rc.get("dies") or []:
        if not isinstance(die, dict) or str(die.get("design")) != str(code):
            continue
        if DIE_ROUTE.get(die.get("kind") or "flat", "die_cut") != route:
            continue
        try:
            dims = [float(x) for x in die["inner_mm"]][:3]
            have = sorted(dims[:2]) + [dims[2]]
        except (KeyError, TypeError, ValueError, IndexError):
            continue
        if any(abs(a - b) > DIE_TOL_MM for a, b in zip(have, want)):
            continue
        fl = die.get("flute")
        if fl and fl != s["flute"] and abs(dieline.CALIPER.get(fl, 3.0) - cal) > DIE_CALIPER_TOL_MM:
            continue
        return die
    return None


# ---------------------------------------------------------------- feasibility

def check(s, rc, geo):
    cap, ops = rc["capability"], rc["operations"]
    cannot, review = [], []
    name = dieline.STYLES[s["style"]].split(" (")[0].lower()
    d = designs.get(s.get("design"))
    if d:
        name = f"{d['name'].lower()}, FEFCO {d['code']}"
    if s["style"] not in cap["styles"]:
        cannot.append(f"Does not make this style ({name})")
    routes = cut_routes(s, rc, geo)
    if s["style"] in cap["styles"] and not routes:
        cannot.append("No cutting operation for this box" +
                      (" (cut-outs or perforation need a die or digital cutting)" if geo["cutouts"] or geo["perf_m"] else ""))
    if joint_ops_for(s) and not any(ops[j]["offered"] for j in joint_ops_for(s)):
        cannot.append({"crash_lock": "No lock-bottom gluing", "tuck_end": "No side-seam gluing",
                       "sleeve": "No side-seam gluing"}.get(s["style"], "No gluing, stitching or taping of box joints"))
    if s["ply"] not in cap["plies"]:
        cannot.append(f"Does not make {s['ply']}-ply board")
    if "reels" in board_sources(rc):
        for f in _flutes(s["ply"], s["flute"]):
            if f not in cap["flutes"]:
                cannot.append(f"No {f}-flute")
                break
    pm = s["print_method"]
    if pm != "none" and pm not in cap["print_methods"]:
        cannot.append({"flexo": "No flexo printing", "offset": "No offset / litho-lam printing",
                       "digital": "No digital printing"}[pm])
    if pm == "flexo" and s["print_colours"] > cap["max_colours"]:
        cannot.append(f"Prints up to {cap['max_colours']} colours")
    if geo["cutouts"] and not ops["strip"]["offered"]:
        cannot.append("Does not strip cut-outs (windows, handles, vents)")
    if geo["window_m2"] and not ops["window_patch"]["offered"]:
        cannot.append("No window patching")
    if s["finish"] != "none" and s["finish"] not in cap["finishes"]:
        review.append(f"{s['finish'].replace('_', ' ').replace('lam', 'lamination')} not in your finishes")
    allowed = cap.get("designs")
    if isinstance(allowed, list) and d and d["code"] not in allowed:
        cannot.append(f"Does not make this design ({name})")
    rules = rc["commercial"]["review_rules"]
    if s["quantity"] < cap["min_qty"] and rules.get("below_moq", True):
        review.append(f"Below your MOQ of {cap['min_qty']:,}")
    for x in s["extras"]:
        if x not in cap["extras"] or rules.get("extras", True):
            review.append(f"{x.replace('_', ' ').title()} requested")
    if s["insert"] in INSERT_BOUGHT:
        review.append(f"{INSERT_BOUGHT[s['insert']]} insert: priced as a board insert until the factory confirms")
    elif s["insert"] != "none" and (not cap["inserts"] or rules.get("insert")):
        review.append("Insert requested")
    if s["design_status"] in ("repeat", "modified") and rules.get("repeat", True):
        review.append("Reorder: confirm you hold the die and plates" if s["design_status"] == "repeat"
                      else "Modified design: check whether the existing die can be reused")
    for n in geo.get("notes") or []:
        review.append(n)
    return cannot, review


def cut_routes(s, rc, geo):
    ops = rc["operations"]
    routes = [r for r in CUT_ROUTES[s["style"]] if ops[r]["offered"]]
    d = designs.get(s.get("design"))
    if d and d.get("cut") == "die":                                     # die-cut design: no slotter
        routes = [r for r in routes if r != "slot_crease"]
    if geo["cutouts"] or geo["perf_m"] or geo.get("form") == "trays":   # a slotter can't cut holes, perforate or trays
        routes = [r for r in routes if r != "slot_crease"]
    return routes


# ---------------------------------------------------------------- layout

def layout_options(s, rc, geo, route=None):
    """Every sensible way to lay the blank out on a sheet this factory can run."""
    cap = rc["capability"]
    bw, bh = geo["blank_mm"]
    if s["print_method"] == "offset":                       # litho-lam: printed top sheet on the press
        std = cap.get("press_sheets_in") or []
        out = []
        for w_in, h_in in std:                              # the factory buys standard sheet sizes
            w, h = w_in * 25.4, h_in * 25.4
            if any(a > b + 1 for a, b in zip(sorted((w, h)), sorted(cap["press_max_mm"]))):
                continue
            for lay in dieline.layouts(bw, bh, w, h, w, h, gap=6, trim=8, gripper=10):
                lay["standard_sheet_in"] = [w_in, h_in]
                out.append(lay)
        if out:
            return out
        return dieline.layouts(bw, bh, *cap["press_max_mm"], *cap["press_min_mm"], gap=6, trim=8, gripper=10)
    return dieline.layouts(bw, bh, *cap["max_sheet_mm"], gap=4, trim=10)


def choose_plan(s, rc, geo, board, q=None):
    """Cheapest (cutting route, board source, sheet layout) at quantity q (default: the ordered one), tooling
    included. Returns the best plan and the best price for each cutting route, for the explanation."""
    q, best, per_route = q or s["quantity"], None, {}
    for route in cut_routes(s, rc, geo):
        for src in board_sources(rc):
            for lay in layout_options(s, rc, geo):
                landed = _at_quantity(q, s, rc, geo, lay, board, route, src)["landed_per_box"]
                key = (landed, -lay["ups"])
                if best is None or key < best[0]:
                    best = (key, route, src, lay)
                if route not in per_route or landed < per_route[route]:
                    per_route[route] = landed
    return best, per_route


# ---------------------------------------------------------------- zone

PIN_STATES = [(11, 11, "DL"), (12, 13, "HR"), (14, 16, "PB"), (17, 17, "HP"), (18, 19, "JK"), (20, 28, "UP"),
              (30, 34, "RJ"), (36, 39, "GJ"), (40, 44, "MH"), (45, 48, "MP"), (49, 49, "CG"), (50, 50, "TS"),
              (51, 53, "AP"), (56, 59, "KA"), (60, 64, "TN"), (67, 69, "KL"), (70, 74, "WB"), (75, 77, "OD"),
              (78, 78, "AS"), (79, 79, "NE"), (80, 85, "BR")]


def pin_state(pin):
    """Postal circle from the first two digits (Karnataka is 56–59, so a two-digit match is not enough)."""
    try:
        d = int(str(pin)[:2])
    except ValueError:
        return None
    return next((st for lo, hi, st in PIN_STATES if lo <= d <= hi), None)


def freight_zone(maker_pin, maker_city, pin, city):
    mp, p = str(maker_pin or ""), str(pin or "")
    if len(mp) == 6 and len(p) == 6:
        if mp[:3] == p[:3]:
            return "local"
        if pin_state(mp) and pin_state(mp) == pin_state(p):
            return "state"
        return "national"
    alias = {"bangalore": "bengaluru", "bombay": "mumbai", "gurgaon": "gurugram", "mysore": "mysuru",
             "calcutta": "kolkata", "madras": "chennai", "new delhi": "delhi"}
    norm = lambda c: alias.get(c.strip().lower(), c.strip().lower())
    if city and maker_city and norm(city) == norm(maker_city):
        return "local"
    return "national" if (pin or city) else None


# ---------------------------------------------------------------- main

FREIGHT_BASIS = "Ex-works. Freight at actuals, confirmed at dispatch"


def quote(spec, rate_card, maker=None, breaks=None):
    """Price a spec with a rate card. Returns the itemised quote (dict)."""
    rc = full_rate_card(rate_card)
    s = norm_spec(spec, rc)
    geo = dieline.generate(s["style"], s["inner_dims"], s["flute"], ply_caliper(s["ply"]),
                           s["features"], s["form"], design=s.get("design"))
    geo = apply_design(geo, s)
    board = board_build(s, rc)
    cannot, review = check(s, rc, geo)
    out = {
        "maker": maker or {"name": rc["profile"].get("name") or "Your factory", "city": rc["profile"].get("city")},
        "spec": s, "geometry": geo, "board": board, "layout": None,
        "can_make": not cannot, "cannot": cannot, "review": review,
        "status_hint": "cannot" if cannot else ("needs_review" if review else "auto"),
    }
    if cannot:
        return out
    plan, per_route = choose_plan(s, rc, geo, board)
    if plan is None:
        out.update(can_make=False, cannot=["Box is larger than the biggest sheet"], status_hint="cannot")
        return out
    _, route, src, layout = plan
    out.update(layout=layout, route=route, board_source=src,
               route_options=[{"route": r, "label": ROUTE_LABEL[r], "landed_per_box": round(v, 2)}
                              for r, v in sorted(per_route.items(), key=lambda x: x[1])])

    q_main = s["quantity"]
    br = breaks or s.get("quantity_breaks") or default_breaks(q_main)
    br = sorted(set([q_main] + [int(b) for b in br if b]))
    def at_break(q):                                   # every break re-plans: more boxes can justify more ups
        if q == q_main:
            return _at_quantity(q, s, rc, geo, layout, board, route, src)
        p_, _r = choose_plan(s, rc, geo, board, q)
        _k, r_, src_, lay_ = p_
        return {**_at_quantity(q, s, rc, geo, lay_, board, r_, src_), "plan": {"route": r_, "ups": lay_["ups"], "board_source": src_}}
    out["breaks"] = [at_break(q) for q in br]
    out["selected"] = next(b for b in out["breaks"] if b["qty"] == q_main)
    out["routing"] = out["selected"]["routing"]
    sel = out["selected"]
    reuse = sel.get("die_reuse")
    if reuse:
        out["die_reuse"] = reuse
        out["notes"] = [f"Uses your existing die {reuse['id']}"]
    new_die = route in ("die_cut", "rotary_die") and s["design_status"] != "repeat" and not reuse
    lead = rc["commercial"]["lead"]["printed" if s["print_method"] != "none" else "plain"]
    prod_days = math.ceil(sum(r["hours"] for r in sel["routing"]) / 16)       # two shifts
    lead_days = lead + (rc["commercial"]["lead"]["new_die"] if new_die else 0) + max(0, prod_days - 3)
    zone = freight_zone(rc["profile"].get("pincode"), rc["profile"].get("city"), s.get("pincode"), s.get("city"))
    gst = rc["commercial"]["gst_pct"]
    order = sel["order_value"] + sel["one_time_total"]                     # ex-works: freight at actuals
    out["terms"] = {
        "gst_pct": gst, "validity_days": rc["commercial"]["validity_days"],
        "payment": rc["commercial"]["payment"], "lead_days": lead_days,
        "freight_zone": zone, "freight": None,
        "freight_basis": FREIGHT_BASIS,
        "tooling": rc["commercial"]["tooling"],
        "total_before_gst": round(order), "gst": round(order * gst / 100), "total_with_gst": round(order * (1 + gst / 100)),
    }
    out["explain"] = _explain(s, geo, layout, board, sel, rc, route, src, out["route_options"])
    out["rates_age_days"] = rates_age(rc)
    if out["rates_age_days"] is not None and out["rates_age_days"] > 30:
        out["explain"].append(f"Paper prices were set {out['rates_age_days']} days ago: the factory should refresh them.")
    return out


def rates_age(rc):
    """Days since the factory last set its paper prices; None when it never dated them."""
    import datetime
    d = (rc.get("materials") or {}).get("rates_updated") or ""
    try:
        return (datetime.date.today() - datetime.date.fromisoformat(str(d)[:10])).days
    except ValueError:
        return None


COMPLEX_RULE_M2 = 26       # metres of rule per m² of blank above which a die counts as complex
WASTE_LABEL = {"slot_crease": "slotter", "die_cut": "flat die", "rotary_die": "rotary die",
               "digital_cut": "digital cutting", "flexo": "flexo", "offset": "offset", "digital": "digital print",
               "lamination": "lamination"}


def complex_die(geo):
    """Cut-outs, perforation or dense rule (many small panels and locks) make a die complex."""
    dens = geo["rule_m"] / geo["blank_m2"] if geo.get("blank_m2") else 0
    return bool(geo.get("cutouts") or geo.get("perf_m") or dens > COMPLEX_RULE_M2)


def wastage_plan(s, rc, geo, route):
    """Sheets lost to wastage: set-up sheets for each operation in the route (cutting, printing by colour,
    lamination) plus a running % by print method and die complexity. Old cards use their single flat %."""
    m = rc["materials"]
    w = m.get("wastage") or {}
    if w.get("mode") == "flat":
        pct = m["wastage_pct"]
        return {"mode": "flat", "setup_sheets": 0, "parts": [], "run_pct": pct, "text": f"Wastage: {pct:g}%",
                "detail": ""}
    ss, rp = w.get("setup_sheets") or {}, w.get("run_pct") or {}
    pm, cols = s["print_method"], s["print_colours"]
    sides = 2 if s["print_sides"] == "both" and pm != "none" else 1
    parts = [{"key": route, "sheets": ss.get(route, 0)}]
    if pm in ("flexo", "offset"):
        parts.append({"key": pm, "sheets": ss.get(pm + "_per_colour", 0) * cols * sides, "colours": cols * sides})
    elif pm == "digital":
        parts.append({"key": "digital", "sheets": ss.get("digital", 0)})
    if s["finish"] in ("gloss_lam", "matte_lam"):
        parts.append({"key": "lamination", "sheets": ss.get("lamination", 0)})
    parts = [p for p in parts if p["sheets"]]
    run = rp.get(pm if pm != "none" else "plain", 0)
    die = None
    if route in ("die_cut", "rotary_die"):
        die = "complex_die" if complex_die(geo) else "die_cut"
        run += rp.get(die, 0)
    setup = int(round(sum(p["sheets"] for p in parts)))
    detail = ", ".join(f"{WASTE_LABEL.get(p['key'], p['key'])} "
                       + (f"{p['colours']} × {p['sheets'] / p['colours']:g}" if p.get("colours", 1) > 1 else f"{p['sheets']:g}")
                       for p in parts)
    if die:
        detail += ("; " if detail else "") + ("complex die" if die == "complex_die" else "simple die") + " running"
    return {"mode": "dynamic", "setup_sheets": setup, "parts": parts, "run_pct": round(run, 2), "die": die,
            "text": f"Wastage: {setup} set-up sheets + {round(run, 2):g}% running", "detail": detail}


def _at_quantity(q, s, rc, geo, layout, board, route, src):
    m, mk, pr, fn, cm, ops = (rc["materials"], rc["making"], rc["printing"], rc["finishing"], rc["commercial"],
                              rc["operations"])
    ups, sheet_m2 = layout["ups"], layout["sheet_m2"]
    wp = wastage_plan(s, rc, geo, route)
    waste = wp["run_pct"] / 100
    sheets = math.ceil(q / ups * (1 + waste)) + wp["setup_sheets"]
    ws = {p_["key"]: p_["sheets"] for p_ in wp["parts"]}
    area = sheets * sheet_m2
    pm, cols = s["print_method"], s["print_colours"]
    sides = 2 if s["print_sides"] == "both" and pm != "none" else 1
    repeat = s["design_status"] == "repeat"
    by_weight = rc["method"] == "weight"
    routing, one_time = [], []
    box, printing, finish, feats, insert = 0.0, 0.0, 0.0, 0.0, 0.0

    def op(name, machine, units, setup, run, note="", waste_key=None):
        speed, setup_h = SPEED[machine]
        r = {"op": name, "machine": machine, "units": units, "setup_inr": round(setup),
             "run_inr": round(run), "hours": round(setup_h + units / speed, 2), "note": note}
        if ws.get(waste_key):
            r["setup_sheets"] = ws[waste_key]
            r["note"] = (note + " · " if note else "") + f"{ws[waste_key]} set-up sheets"
        routing.append(r)

    held = match_die(s, rc, route) if route in ("die_cut", "rotary_die") else None
    if held and held.get("ups") and int(held["ups"]) != ups:          # the die is laid out for another sheet
        held = None

    def tool(key, label, inr, existing=None):
        if existing:
            one_time.append({"key": key, "label": f"{label} (existing die {existing['id']}, not charged)", "inr": 0,
                             "reused": True, "existing": True, "die_id": existing["id"]})
            return
        one_time.append({"key": key, "label": label + (" (existing, not charged)" if repeat else ""),
                         "inr": 0 if repeat else round(inr), "reused": repeat})

    # board: made from paper reels, or bought as sheets
    if by_weight:                     # selling ₹/kg of the finished box covers board, making and margin
        box += q * geo["net_m2"] * board["kg_m2"] * rc["selling_rate_per_kg"] / (1 + cm["margin_pct"] / 100)
        op("Board", "corrugator", sheets, 0, 0, "priced by weight")
    elif src == "sheets":
        material = area * sheet_board_rate(s, rc, board)
        if pm == "offset":                                       # printed top sheet on bought board
            material += area * m["top_sheet_gsm"] / 1000 * m["top_sheet_per_kg"]
        box += material
        op("Buy corrugated sheets", "corrugator", sheets, 0, material, board["label"])
    else:
        trim = 1 + m.get("trim_pct", 0) / 100
        material = area * board["inr_m2"] * trim
        corr = area * board["corr_kg_m2"] * mk["corrugation_per_kg"] * trim
        box += material + corr
        op("Corrugate board", "corrugator", sheets, 0, corr, board["label"])
    if pm == "offset":
        box += area * mk["pasting_per_m2"]

    # printing
    if pm == "flexo":
        print_area_cm2 = geo["net_m2"] * 1e4 * COVERAGE.get(s["coverage"], 0.3) * ups
        mr = cols * sides * pr["flexo_makeready"]
        run = sheets * cols * sides * pr["flexo_per_1000"] / 1000
        printing += mr + run
        tool("plates", f"Flexo plates, {cols} colour{'s' if cols > 1 else ''}" + (" × 2 sides" if sides == 2 else ""),
             cols * sides * print_area_cm2 * pr["flexo_plate_per_cm2"])
        op("Flexo print", "flexo", sheets * sides, mr, run, f"{cols} colour", "flexo")
    elif pm == "offset":
        mr = cols * sides * pr["offset_makeready"]
        run = sheets * cols * sides * pr["offset_per_1000"] / 1000
        printing += mr + run
        tool("plates", f"Offset plates, {cols} colour{'s' if cols > 1 else ''}" + (" × 2 sides" if sides == 2 else ""),
             cols * sides * pr["offset_plate"])
        op("Offset print top sheet", "offset", sheets * sides, mr, run, f"{cols} colour", "offset")
        op("Litho-laminate to flute", "litholam", sheets, 0, area * mk["pasting_per_m2"])
    elif pm == "digital":
        run = area * pr["digital_per_m2"] * sides
        printing += pr["digital_setup"] + run
        op("Digital print", "digital", sheets * sides, pr["digital_setup"], run, "no plates", "digital")

    # surface finish
    f = s["finish"]
    if f in ("gloss_lam", "matte_lam"):
        lam = area * fn[f + "_per_m2"]
        finish += lam
        op(("Gloss" if f == "gloss_lam" else "Matte") + " lamination", "laminate", sheets, 0, lam, "", "lamination")
    elif f == "varnish":
        v = area * fn["varnish_per_m2"]
        finish += v
        op("Varnish", "varnish", sheets, 0, v)
    if "spot_uv" in s["extras"]:
        uv = area * 0.3 * fn["spot_uv_per_m2"]
        finish += uv
        tool("spot_uv_block", "Spot UV screen", fn["spot_uv_block"])
        op("Spot UV", "spot_uv", sheets, 0, uv)
    if "foil" in s["extras"]:
        fo = sheets * ups * fn["foil_per_1000"] / 1000
        finish += fo
        tool("foil_block", "Foil block", fn["foil_block"])
        op("Foil stamping", "foil", sheets, 0, fo)

    # cutting: the chosen route
    rule_in = {k: geo[k + "_m"] * INCH for k in ("cut", "crease", "perf")}
    o = ops[route]
    if route == "slot_crease":
        run = o["setup"] + sheets * o["per_1000"] / 1000
        op("Slot and crease", "slotter", sheets, o["setup"], run - o["setup"], "", route)
    elif route == "die_cut":
        die = o["die_base"] + ups * (rule_in["cut"] * o["cut_per_inch"] + rule_in["crease"] * o["crease_per_inch"]
                                     + rule_in["perf"] * o["perf_per_inch"])
        tool("die", f"Cutting die, {sum(rule_in.values()) * ups:,.0f} in of rule", die, held)
        run = o["setup"] + sheets * o["per_1000"] / 1000
        op("Die-cut and crease", "diecut", sheets, o["setup"], run - o["setup"], f"{ups} up", route)
    elif route == "rotary_die":
        die = o["die_base"] + ups * sum(rule_in.values()) * o["rule_per_inch"]
        tool("die", f"Rotary die, {sum(rule_in.values()) * ups:,.0f} in of rule", die, held)
        run = o["setup"] + sheets * o["per_1000"] / 1000
        op("Rotary die-cut", "rotary", sheets, o["setup"], run - o["setup"], f"{ups} up", route)
    else:                                                        # digital cutting table, no die
        run = o["setup"] + sheets * o["per_sheet"]
        op("Digital cutting", "plotter", sheets, o["setup"], run - o["setup"], "no die", route)
    if not by_weight:
        box += run

    # joints
    joint_ops = [j for j in joint_ops_for(s) if ops[j]["offered"]]
    if joint_ops:
        j = min(joint_ops, key=lambda k: ops[k]["per_box"])
        jc = q * ops[j]["per_box"] * (1 if j == "lock_bottom" else geo["joints"])
        if not by_weight:
            box += jc
        op(OP_LABEL[j], {"side_glue": "glue", "stitch": "stitch", "tape_joint": "tape", "lock_bottom": "lockbottom"}[j],
           q, 0, jc)
    if not by_weight:
        box += q * mk["packing_per_box"]

    # cut-outs and windows
    if geo["cutouts"]:
        st = q * geo["cutouts"] * ops["strip"]["per_1000"] / 1000
        feats += st
        op("Strip cut-outs", "strip", sheets, 0, st, f"{geo['cutouts']} a box")
    if geo["window_m2"]:
        w = q * (ops["window_patch"]["per_box"] + geo["window_m2"] * ops["window_patch"]["film_per_m2"])
        feats += w
        op("Window patching", "window", q, 0, w)

    # inserts
    if s["insert"] != "none":
        L, W, H = sorted(s["inner_dims"][:2], reverse=True) + [s["inner_dims"][2]]
        n = max(1, int(s.get("items_per_box") or 1))
        kind = s["insert"]
        ig = None
        code = INSERT_CODE.get(kind)
        if code in dieline.DESIGN_GENERATORS:          # the insert's own dieline, sized to the box inside
            cols_ = max(2, math.ceil(math.sqrt(n))); rows_ = max(1, math.ceil(n / cols_))
            form = f"cells:{cols_}x{rows_}" if kind in ("partition", "insert") and n > 1 else None
            try:
                ig = dieline.generate(designs.get(code)["base"], s["inner_dims"], s["flute"], ply_caliper(s["ply"]),
                                      (), form, design=code)
            except Exception:
                ig = None
        if ig:
            strip_m2 = ig["net_m2"]
        elif kind == "partition":
            cols_ = math.ceil(math.sqrt(n)); rows_ = math.ceil(n / cols_)
            strip_m2 = ((cols_ - 1) * W * H + (rows_ - 1) * L * H) / 1e6 or (L * H / 1e6)
        elif kind == "divider":
            strip_m2 = W * H / 1e6
        elif kind == "diecut_tray":
            strip_m2 = (L + 2 * H) * (W + 2 * H) * 0.5 / 1e6
        else:                                                   # die-cut holder / paperboard; bought-in kinds priced alike
            strip_m2 = L * W * 1.6 / 1e6
        if src == "sheets":
            ins_m2 = sheet_board_rate({**s, "print_method": "none"}, rc, board)
        else:
            ins_m2 = (board["corr_inr_m2"] + board["corr_kg_m2"] * mk["corrugation_per_kg"]) * (1 + m.get("trim_pct", 0) / 100)
        ins = q * strip_m2 * (1 + waste) * ins_m2 + q * ops["hand_assembly"]["per_box"]
        insert += ins
        if kind in INSERT_DIECUT:
            if ig:                                       # priced like any die: base + inches of each rule
                dc = ops["die_cut"]
                rin = {k: ig[k + "_m"] * INCH for k in ("cut", "crease", "perf")}
                tool("insert_die", f"Insert die, {sum(rin.values()):,.0f} in of rule",
                     dc["die_base"] + rin["cut"] * dc["cut_per_inch"] + rin["crease"] * dc["crease_per_inch"]
                     + rin["perf"] * dc["perf_per_inch"])
            else:
                tool("insert_die", "Insert die", ops["die_cut"]["die_base"] * 1.5)
        op("Make " + ("partitions" if kind in INSERT_STRIPS else "inserts"), "partition", q, 0, ins)

    # economics
    margin = 1 + cm["margin_pct"] / 100
    calib = float(rc["calibration"].get("factor") or 1.0)
    disc = 1 - (cm.get("repeat_discount_pct", 0) / 100 if s["design_status"] == "repeat" else 0)
    k = margin * calib * disc
    lines = [
        {"key": "box", "label": "Box (board, cutting, joining)", "per_box": box * k / q},
        {"key": "printing", "label": "Printing", "per_box": printing * k / q},
        {"key": "finish", "label": "Lamination and finish", "per_box": finish * k / q},
        {"key": "features", "label": "Cut-outs and window", "per_box": feats * k / q},
        {"key": "insert", "label": "Insert", "per_box": insert * k / q},
    ]
    lines = [l for l in lines if l["per_box"] > 0.0005]
    per_box = sum(l["per_box"] for l in lines)
    min_job = mk.get("min_job_value") or 0
    if per_box * q < min_job:
        top = (min_job - per_box * q) / q
        lines.append({"key": "min_job", "label": "Minimum job top-up", "per_box": top})
        per_box += top
    one_time_total = sum(o_["inr"] for o_ in one_time)
    if cm["tooling"] == "spread" and one_time_total:
        lines.append({"key": "tooling", "label": "Tooling spread over the order", "per_box": one_time_total / q})
        one_time_total = 0
        for o_ in one_time:
            o_["included"] = True
    for l in lines:
        l["per_box"] = round(l["per_box"], 2)
    per_box = round(sum(l["per_box"] for l in lines), 2)
    weight_box = geo["net_m2"] * board["kg_m2"]
    if routing:
        routing[0]["note"] = (routing[0]["note"] + " · " if routing[0]["note"] else "") + wp["text"]
    return {
        "qty": q, "sheets": sheets, "lines": lines, "per_box": per_box,
        "order_value": round(per_box * q), "one_time": one_time, "one_time_total": round(one_time_total),
        "landed_per_box": round(per_box + one_time_total / q, 2),
        "weight_kg_box": round(weight_box, 3), "weight_kg_total": round(weight_box * q, 1),
        "routing": routing, "machine_hours": round(sum(r["hours"] for r in routing), 1),
        "wastage": {**wp, "net_sheets": math.ceil(q / ups)},
        "die_reuse": {"id": held["id"], "design": held.get("design"), "ups": held.get("ups")} if held else None,
    }


def _explain(s, geo, layout, board, sel, rc, route, src, route_options):
    L, W, H = geo["inner_mm"]
    others = [f"{r['label']} ₹{r['landed_per_box']:.2f}" for r in route_options if r["route"] != route]
    out = [
        f"Inside {L:.0f} × {W:.0f} × {H:.0f} mm → outside {geo['outer_mm'][0]:.0f} × {geo['outer_mm'][1]:.0f} × {geo['outer_mm'][2]:.0f} mm "
        f"({geo['caliper_mm']} mm board).",
        f"Dieline: blank {geo['blank_mm'][0]:.0f} × {geo['blank_mm'][1]:.0f} mm; rule {geo['cut_m']} m cut, {geo['crease_m']} m crease"
        + (f", {geo['perf_m']} m perforation" if geo["perf_m"] else "")
        + (f"; {geo['cutouts']} cut-out{'s' if geo['cutouts'] > 1 else ''}" if geo["cutouts"] else "") + ".",
        f"Sheet: {layout['ups']} up on {layout['sheet_mm'][0]:.0f} × {layout['sheet_mm'][1]:.0f} mm "
        f"({layout['m2_per_box']:.3f} m² a box, {layout['utilisation'] * 100:.0f}% used).",
        f"Board: {board['label']}, {board['kg_m2'] * 1000:.0f} g/m², about {sel['weight_kg_box'] * 1000:.0f} g a box; "
        + ("bought as corrugated sheets." if src == "sheets" else "made from paper reels."),
        f"Cutting: {ROUTE_LABEL[route]}, the cheapest this factory offers at {s['quantity']:,} boxes"
        + (f" (landed per box: {'; '.join(others)})." if others else "."),
        f"{sel['sheets']:,} sheets for {sel['qty']:,} boxes. {sel['wastage']['text']}"
        + (f" ({sel['wastage']['detail']})" if sel["wastage"].get("detail") else "")
        + f"; about {sel['machine_hours']} machine hours.",
        f"Margin {rc['commercial']['margin_pct']}%"
        + (f", calibration × {rc['calibration']['factor']:.2f}" if abs(float(rc['calibration'].get('factor') or 1) - 1) > 0.005 else "")
        + "; tooling " + ("on its own lines." if rc["commercial"]["tooling"] == "separate" else "spread into the box price."),
    ]
    if sel.get("die_reuse"):
        out.append(f"Uses your existing die {sel['die_reuse']['id']}: no die charge and no die-making days.")
    out.append("Prices are ex-works; freight at actuals, confirmed at dispatch.")
    if s["design_status"] == "repeat":
        out.append("Reorder of an existing design: die and plates are not charged again"
                   + (f"; {rc['commercial']['repeat_discount_pct']}% repeat discount." if rc['commercial'].get('repeat_discount_pct') else "."))
    return out


def calibrate(spec, rate_card, actual_per_box, qty=None):
    """Factor that makes the model's per-box price (tooling excluded) match a real quote.
    Only the lines the factor scales are used; the minimum-job top-up and spread tooling are not scaled."""
    rc = full_rate_card(rate_card)
    rc["calibration"]["factor"] = 1.0
    sp = dict(spec)
    if qty:
        sp["quantity"] = qty
    q = quote(sp, rc, breaks=[sp.get("quantity") or 1000])
    if not q["can_make"]:
        return {"ok": False, "cannot": q["cannot"]}
    sel = q["selected"]
    model = sel["per_box"]
    fixed = sum(l["per_box"] for l in sel["lines"] if l["key"] in ("min_job", "tooling"))
    scaled = model - fixed
    note = None
    if any(l["key"] == "min_job" for l in sel["lines"]):
        note = "Your minimum job value sets the price at this quantity, so calibration has little effect. Test a larger order."
    factor = round(max(0.2, (actual_per_box - fixed) / scaled), 3) if scaled > 0 else 1.0
    return {"ok": True, "model_per_box": model, "actual_per_box": actual_per_box, "factor": factor, "note": note}

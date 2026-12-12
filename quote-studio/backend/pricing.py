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
from dielines import rigid as rigid_geo

INCH = 39.37        # inches per metre

# ---------------------------------------------------------------- rate card

DEFAULT_RATE_CARD = {
    "profile": {"name": "", "city": "", "area": "", "pincode": "", "contact": "", "phone": "", "years": "", "gst": ""},
    "capability": {
        "styles": ["rsc", "hsc", "mailer", "tuck_end"],
        "plies": [3, 5],
        "flutes": ["E", "B", "C"],
        "flute_combos": None,             # wall construction: explicit flute combinations ticked (E, BC, ABC ...);
                                          # None = derived from plies + flutes by the old rule (old cards, same set)
        "print_methods": ["none", "flexo"],
        "max_colours": 2,
        "finishes": ["none"],
        "extras": [],
        "inserts": True,
        "board_colours": ["kraft", "white"],  # board colours offered (white = white-top liner)
        "max_sheet_mm": [2000, 1400],     # largest corrugated sheet
        "press_max_mm": [1016, 711],      # offset press, 28 x 40 in
        "press_min_mm": [508, 381],       # 20 x 15 in: width x length, as the max sheet (the gripper edge runs along the width)
        "min_qty": 500,
        "monthly_capacity": 100000,
        "uses": ["courier", "retail", "gift", "bulk"],            # brand use cases served (spec usage keys)
        "categories": ["skincare", "food", "candles", "apparel", "electronics", "jewellery", "books",
                       "industrial", "pharma", "other"],
        "materials": None,                # what it makes: corrugated | carton (mono carton) | rigid (soon); None = derived
                                          # (old cards): corrugated, plus carton (on flute) when it prints offset
        "carton_backings": None,          # mono carton made as: card (duplex/FBB, the carton line) and/or flute
                                          # (litho-lam: offset sheet pasted onto E/F flute); None = derived
        "designs": None,                  # catalogue codes made; None = derived from styles + operations (old cards)
        "designs_by_material": None,      # {corrugated: [...], carton: [...]}: codes ticked per box type; None = from
                                          # designs (old cards: that list split by what each design can be made in)
        "design_files": [],               # the factory's own design PDFs / images: {name, url, at, status}
        "rigid": {                        # rigid (set-up) boxes: read only when materials has "rigid" (RIGID_SPEC §2)
            "designs": None,              # rigid designs made (R-LID, R-LIDF, R-BOOK, R-DRAW, R-NECK); None = all of them
            "greyboard": ["1.5", "2.0", "2.5"],      # greyboard thicknesses stocked (mm, keys of rigid.greyboard)
            "wraps": ["art", "kraft", "texture"],    # wrap papers offered (keys of rigid.wraps)
            "closures": ["magnet", "ribbon"],        # closures fitted
            "inserts": ["eva", "foam", "paperboard", "satin"],   # inserts made for rigid boxes
            "make": "hand",               # hand | machine | both (both: the cheaper at each quantity)
        },
    },
    "board_source": "reels",              # reels (makes its own board) | sheets (buys board) | both
    "method": "material",                 # material | weight
    "selling_rate_per_kg": 70,            # weight method only: ₹/kg of finished box
    "materials": {
        "paper_bf": {"16": 36, "18": 38, "20": 41, "22": 44, "25": 48},   # kraft ₹/kg by BF, delivered to the factory (its own input)
        "paper_gsm_extra": {"lt120": 0, "lt140": 0},   # extra ₹/kg on light kraft: below 120 GSM, 120–139 GSM (flute: flat GSM)
        "white_top_per_kg": 52,
        "grades": {                       # board grades: GSM and BF of each layer; any number, keys [a-z0-9_]+
                                          # optional middle_gsm/_bf (5, 7, 9-ply; missing = the inner liner) and
                                          # middle2_gsm/_bf (7, 9-ply; missing = middle); see grade_layers()
            "standard": {"label": "Standard", "top_gsm": 150, "top_bf": 18, "medium_gsm": 120, "medium_bf": 18,
                         "inner_gsm": 150, "inner_bf": 18, "top_paper": "kraft"},
            "medium": {"label": "Medium", "top_gsm": 180, "top_bf": 20, "medium_gsm": 140, "medium_bf": 18,
                       "inner_gsm": 180, "inner_bf": 20, "top_paper": "kraft"},
            "heavy": {"label": "Heavy-duty", "top_gsm": 200, "top_bf": 22, "medium_gsm": 150, "medium_bf": 20,
                      "inner_gsm": 200, "inner_bf": 22, "top_paper": "kraft"},
            "extra_heavy": {"label": "Extra heavy-duty", "top_gsm": 250, "top_bf": 25, "medium_gsm": 180,
                            "medium_bf": 22, "inner_gsm": 250, "inner_bf": 25, "top_paper": "kraft"},
        },
        "takeup": {"E": 1.25, "B": 1.35, "C": 1.45, "A": 1.5, "F": 1.2},   # paper used per m² of flute, by flute
        "trim_pct": 3,                    # corrugator reel and side trim on board made from reels
        "startup_m": 0,                   # corrugator start-up, metres of board per order (reels, per-job wastage only)
        "starch_gsm": 8,                  # per glue line
        "starch_per_kg": 30,              # ₹/kg of corrugating starch
        "top_sheet_gsm": 280,             # printed duplex/art top sheet for litho-lam
        "top_sheet_per_kg": 46,
        "wastage_pct": 5,                 # old cards: one flat %, used when wastage.mode is "flat"
        "print_wastage_pct": None,        # running % on print and finishing runs; None = same sheets as the board
        "finish_wastage_pct": None,       # running % on finishing runs (lamination, varnish, UV, foil...); None = the print sheets
        "lamination_wastage_pct": None,   # running % on lamination runs; None = the finishing sheets
        "papers_stocked": None,           # GSMs kept per paper: {kraft: {bf: [gsm]}, white_top: [gsm], duplex: [gsm]};
                                          # None = derived from the grades (a warning only, never a price)
        "wastage": {                      # set-up sheets per operation in the route + running % (new cards)
            "setup_sheets": {"slot_crease": 10, "die_cut": 15, "rotary_die": 60, "digital_cut": 3,     # fitted to the
                             "flexo_per_colour": 20, "offset_per_colour": 15, "digital": 5, "lamination": 10,  # real quote
                             "screen_per_colour": 15},
            "run_pct": {"plain": 2.0, "flexo": 3.0, "offset": 2.0, "digital": 1.5, "die_cut": 1.0,
                        "complex_die": 1.5, "screen": 3.0},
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
        # cutting run: per 1,000 sheets (digital: per sheet) or per kg of board, the factory's choice ("basis":
        # "sheets" | "kg"); None = a card saved before the choice: both rates are added, as they always were
        "slot_crease": {"offered": True, "setup": 400, "per_1000": 450, "per_kg": 0, "basis": None},
        "die_cut": {"offered": True, "die_base": 1200, "cut_per_inch": 15, "crease_per_inch": 15,
                    "perf_per_inch": 25, "setup": 800, "per_1000": 600, "per_kg": 0, "basis": None},
        "rotary_die": {"offered": False, "die_base": 8000, "rule_per_inch": 120, "setup": 1500, "per_1000": 250,
                       "per_kg": 0, "basis": None},
        "digital_cut": {"offered": False, "setup": 300, "per_sheet": 30, "per_kg": 0, "basis": None},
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
        "offset_plate_unit": "plate",     # plate (₹ a plate) | m2 (₹ per m² of press sheet, a plate a colour)
        "offset_makeready": 450,          # per colour
        "offset_per_1000": 300,           # per colour per 1,000 sheets
        "digital_per_m2": 55,
        "digital_setup": 1200,
        "screen_setup": 600,              # screen printing: set-up per colour (screen and ink)
        "screen_per_1000": 400,           # per 1,000 impressions (sheets through the screen) per colour
    },
    "finishing": {
        "lam_unit": "sqin",               # lamination rates: sqin (₹ per sq inch of sheet) | m2 (₹ per m²; cards saved before)
        "gloss_lam_per_m2": 0.006,        # the rate in lam_unit (the key keeps its old name so saved cards load)
        "matte_lam_per_m2": 0.007,
        "varnish_per_m2": 4,
        "spot_uv_block": 2500,
        "spot_uv_per_m2": 30,
        "foil_block": 2500,               # hot foil (extras key "foil")
        "foil_per_1000": 1500,
        # finishing techniques (TAB3 item 4): a one-time block or set-up, and a run per 1,000 boxes; used only when a
        # brief asks for the extra, so a card that offers none prices as before
        "cold_foil_block": 2000, "cold_foil_per_1000": 1200,
        "emboss_block": 2000, "emboss_per_1000": 800,
        "deboss_block": 2000, "deboss_per_1000": 800,
        "metallic_ink_setup": 1500, "metallic_ink_per_1000": 600,
        "metallic_paper_premium": 30, "metallic_paper_unit": "m2",     # extra over plain top paper: ₹ per m² or kg
        "raised_uv_block": 3500, "raised_uv_per_1000": 1800,
        "textured_block": 3000, "textured_per_1000": 1000,
    },
    "commercial": {
        "margin_pct": 15,
        "margin_by_qty": [],              # optional MOQ-wise margin: [{min_qty, margin_pct}]; empty = margin_pct
        "gst_pct": 5,                     # HSN 4819, since 22 Sep 2025
        "tooling": "separate",            # separate | spread
        "tooling_spread": "order",        # spread over: order (the ordered quantity) | boxes (a fixed number)
        "tooling_spread_boxes": 1000,     # the fixed number of boxes, when tooling_spread is "boxes"
        "tooling_margin": False,          # add margin to spread tooling
        "repeat_discount_pct": 0,         # off the box price on reorders of an existing design
        "payment": "50% advance, balance before dispatch",
        "validity_days": 15,
        "lead": {"plain": 7, "printed": 12, "new_die": 3},
        # outward freight to the brand, by pincode zone (freight_zone): ₹ per kg of boxes or per box; a blank zone
        # = ex-works, freight at actuals (the brand sees no freight line)
        "freight": {"unit": "kg", "local": None, "state": None, "national": None},
        # samples before the order: ₹ per box or per set and working days; blank price = samples not offered
        "sample_inr": None, "sample_unit": "box", "sample_days": None,
        "review_rules": {"below_moq": True, "extras": True, "insert": False, "repeat": True},
        "auto_approve": False,
    },
    "geometry": {                         # how the blank and the sheet are sized (mm)
        "blank_allowance_mm": None,       # added to both blank dimensions of slotted boxes; None = 4 × board thickness
        "glue_flap_mm": 35,
        "sheet_trim_mm": 10,              # corrugated sheet: trim on every edge
        "sheet_gap_mm": 4,                # corrugated sheet: gap between blanks
        "press_trim_mm": 8,               # litho-lam top sheet on the press
        "press_gap_mm": 6,
        "press_gripper_mm": 10,
        "caliper_mm": {"E": 1.5, "B": 3.0, "C": 4.0, "A": 4.8, "F": 1.0,     # board thickness: sets the outside
                       "BC": 7.0, "EB": 4.5, "BE": 4.5, "AC": 8.5,          # size (and the allowance when it is
                       "BB": 6.0, "CC": 8.0, "EE": 3.0,                       # (same-flute double wall)
                       "AB": 7.5, "ABC": 12.0, "BBC": 10.0,                   # (wall construction ticks)
                       "ply_7": 10.0, "ply_9": 14.0},                        # left blank)
    },
    "other_charges": [],                  # [{name, basis: box|sheet|kg|m2|job, inr}]: misc costs, margin applies
    "carton": {                           # mono cartons (folding carton): used only when capability.materials has carton
        "boards": {                       # board grades: GSM made, ₹/kg delivered, thickness (mm per 100 GSM), offered
            "gd2": {"label": "Grey-back duplex", "gsm": [250, 300, 350, 400], "per_kg": 40,
                    "caliper_per_100gsm": 0.143, "offered": True},
            "wb": {"label": "White-back duplex", "gsm": [300, 350], "per_kg": 48, "caliper_per_100gsm": 0.14,
                   "offered": True},
            "fbb": {"label": "FBB", "gsm": [250, 300, 350], "per_kg": 80, "caliper_per_100gsm": 0.155,
                    "offered": True},
            "sbs": {"label": "SBS", "gsm": [300, 350], "per_kg": 82, "caliper_per_100gsm": 0.125, "offered": False},
            "kraft": {"label": "Kraft board", "gsm": [250, 300, 350], "per_kg": 55, "caliper_per_100gsm": 0.135,
                      "offered": False},
            "art": {"label": "Art card (C1S/C2S)", "gsm": [210, 250, 300, 350], "per_kg": 85, "caliper_per_100gsm": 0.1,
                    "offered": False},       # coated both sides or one: thinner for its GSM than FBB
        },
        "glue_flap_mm": 15,               # carton glue flap (corrugated keeps geometry.glue_flap_mm)
        "folder_gluer": {"setup": 800, "per_1000": 250, "lock_per_1000": 150},   # straight-line; crash-lock extra
        "hand_glue_per_box": None,        # hand gluing the side seam, ₹ a box; None = not offered (cheaper one is used)
        "die": {"base": None, "rule_per_inch": None},   # carton die (flat): None = the die-cutting rates in operations
        "min_qty": 1000,                  # carton MOQ: smaller orders come for review
    },
    "rigid": {                            # rigid (set-up) boxes: used only when capability.materials has rigid. Rates to
                                          # verify (RIGID_SPEC §2): greyboard ₹41–45/kg, art paper ₹85–120/kg, ~₹700/day
        "greyboard": {                    # by thickness (mm): GSM and ₹/kg delivered; board pieces are priced by weight
            "1.5": {"gsm": 950, "per_kg": 44}, "2.0": {"gsm": 1250, "per_kg": 42},
            "2.5": {"gsm": 1550, "per_kg": 42}, "3.0": {"gsm": 1850, "per_kg": 42},
        },
        "board_sheet_mm": [1016, 762],    # greyboard sheet bought (40 × 30 in); pieces are guillotine-cut from it
        "board_waste_pct": 8,             # board lost beyond the sheet fit
        "wraps": {                        # wrap papers: ₹ per kg (needs GSM) or per m², before printing
            "art": {"gsm": 128, "unit": "kg", "rate": 95},
            "kraft": {"gsm": 120, "unit": "kg", "rate": 70},
            "texture": {"gsm": 120, "unit": "m2", "rate": 70},
            "velvet": {"gsm": 200, "unit": "m2", "rate": 180},
        },
        "wrap_waste_pct": 5,              # running % on wrap sheets (print, lamination, die-cutting)
        "turn_in_mm": 15,                 # wrap folded over the top edge into the box
        "lid_clear_mm": 1.0,              # gap each side between the base and the lid (or sleeve)
        "hand": {
            "wrap_per_shell": {"s": 3, "m": 5, "l": 8},   # gluing and wrapping one piece, by wrap size: s < 0.06 m²,
                                                          # m < 0.15 m², l larger (rigid.WRAP_BANDS)
            "corner_stay_per_shell": 0.4,                 # taping a shell's four corners
            "board_cut_setup": 300,                       # guillotine set-up per job
            "board_cut_per_piece": 0.25,                  # per board piece cut
            "assembly_per_box": 1.5,                      # fitting parts together, × the design's assembly factor
        },
        "machine": {"setup": 4000, "per_shell": 1.2},     # automatic line (capability.rigid.make machine | both)
        "extras": {"magnet_pair": 6, "ribbon": 5, "liner_per_m2": 20},   # magnet pair and ribbon: material + fixing
        "inserts": {"eva_per_m2": 800, "foam_per_m2": 600, "satin_per_box": 8},   # EVA / foam per m² of floor
        "min_qty": 200,                   # rigid MOQ: smaller orders come for review
        "lead_days": 15,                  # working days from artwork approval (+ new-die days)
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
               "digital_cut": "digital cutting (no die)", "rigid_hand": "hand-made", "rigid_machine": "machine line"}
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
    "sheeter": (6000, 0.2), "folder_gluer": (8000, 0.7), "hand_glue": (600, 0.1),
    "screen": (600, 0.5), "emboss": (1200, 0.7), "metallic_ink": (3000, 0.4),
    # rigid: board pieces through the guillotine, shells wrapped by a hand team (~10 people at 20-30 an hour) or an
    # automatic line (~2,100 boxes an hour), parts fitted by hand. Lead time only, never price.
    "guillotine": (3000, 0.3), "rigid_hand": (250, 0.2), "rigid_machine": (2100, 1.5), "fitting": (400, 0.1),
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
    bad = [p for p in bad if not p.startswith("materials.paper_bf.")]      # the factory's own list of BFs, below
    pbf = full["materials"].get("paper_bf")
    if not isinstance(pbf, dict) or not pbf:
        bad.append("materials.paper_bf")
    else:
        for b, x in pbf.items():
            if not (str(b).isdigit() and BF_RANGE[0] <= int(b) <= BF_RANGE[1]) or not _isnum(x) or x < 0:
                bad.append(f"materials.paper_bf.{b}")
    raw_bf = (rc or {}).get("materials", {}).get("paper_bf") if isinstance((rc or {}).get("materials"), dict) else None
    if isinstance(raw_bf, dict):                       # a BF added in the form but left without a price
        bad += [f"materials.paper_bf.{b}" for b, x in raw_bf.items()
                if x is None and b not in DEFAULT_RATE_CARD["materials"]["paper_bf"]]
    cdie = (full.get("carton") or {}).get("die")
    cdie = cdie if isinstance(cdie, dict) else {}
    for p, x in (("geometry.blank_allowance_mm", full["geometry"].get("blank_allowance_mm")),
                 ("materials.print_wastage_pct", full["materials"].get("print_wastage_pct")),
                 ("materials.finish_wastage_pct", full["materials"].get("finish_wastage_pct")),
                 ("materials.lamination_wastage_pct", full["materials"].get("lamination_wastage_pct")),
                 ("carton.hand_glue_per_box", (full.get("carton") or {}).get("hand_glue_per_box")),
                 ("carton.die.base", cdie.get("base")), ("carton.die.rule_per_inch", cdie.get("rule_per_inch"))):
        if x is not None and (isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0):  # blank = default
            bad.append(p)
    for key in CUT_BASIS_OPS:                                   # cutting run basis: a choice, or None (both, legacy)
        if (full["operations"].get(key) or {}).get("basis") not in (None,) + CUT_BASIS:
            bad.append(f"operations.{key}.basis")
    for key in ("max_sheet_mm", "press_max_mm", "press_min_mm"):  # width × length: two sizes above zero
        v = full["capability"].get(key)
        if not isinstance(v, list) or len(v) != 2 or any(isinstance(x, bool) or not isinstance(x, (int, float))
                                                         or x <= 0 for x in v):
            bad.append(f"capability.{key}")
    fr = full["commercial"].get("freight")
    if not isinstance(fr, dict) or fr.get("unit") not in FREIGHT_UNITS:
        bad.append("commercial.freight.unit")
    for z in FREIGHT_ZONES:
        x = fr.get(z) if isinstance(fr, dict) else None
        if x is not None and (isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0):
            bad.append(f"commercial.freight.{z}")
    cm_ = full["commercial"]
    for p_ in ("sample_inr", "sample_days"):                  # blank = samples not offered
        x = cm_.get(p_)
        if x is not None and (isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0):
            bad.append(f"commercial.{p_}")
    if cm_.get("sample_unit") not in SAMPLE_UNITS:
        bad.append("commercial.sample_unit")
    if full["printing"].get("offset_plate_unit") not in PLATE_UNITS:
        bad.append("printing.offset_plate_unit")
    if full["finishing"].get("lam_unit") not in LAM_UNITS:
        bad.append("finishing.lam_unit")
    if full["finishing"].get("metallic_paper_unit") not in METALLIC_UNITS:
        bad.append("finishing.metallic_paper_unit")
    slabs = full["commercial"].get("margin_by_qty")
    if slabs is not None and not isinstance(slabs, list):
        bad.append("commercial.margin_by_qty")
    for i, sl in enumerate(slabs if isinstance(slabs, list) else []):
        q_, m_ = (sl.get("min_qty"), sl.get("margin_pct")) if isinstance(sl, dict) else (None, None)
        if not _isnum(q_) or q_ < 1 or not _isnum(m_) or m_ < 0:
            bad.append(f"commercial.margin_by_qty.{i}")
    combos = full["capability"].get("flute_combos")
    if combos is not None:
        if not isinstance(combos, list) or any(c not in COMBO_SPEC for c in combos):
            bad.append("capability.flute_combos")
        elif not combos and any(r in routes_offered(full) for r in ("corrugated", "litholam")):
            bad.append("capability.flute_combos")                   # flute board needs at least one construction
    ps = full["materials"].get("papers_stocked")
    if ps is not None and not _papers_ok(ps):
        bad.append("materials.papers_stocked")
    cm = full["commercial"]
    if cm.get("tooling_spread") not in ("order", "boxes"):
        bad.append("commercial.tooling_spread")
    elif cm["tooling_spread"] == "boxes" and not (cm.get("tooling_spread_boxes") or 0) >= 1:
        bad.append("commercial.tooling_spread_boxes")
    oc = full.get("other_charges")
    if not isinstance(oc, list):
        bad.append("other_charges")
    else:
        for i, c in enumerate(oc):
            x = c.get("inr") if isinstance(c, dict) else None
            if not isinstance(c, dict) or c.get("basis") not in OTHER_BASIS \
                    or isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0:
                bad.append(f"other_charges.{i}")
    mats = full["capability"].get("materials")
    if mats is not None and (not isinstance(mats, list) or any(m not in MATERIALS for m in mats)
                             or not any(m in mats for m in ("corrugated", "carton"))):   # at least one box type
        bad.append("capability.materials")                    # (rigid alone isn't enough: outers, samples, shippers)
    bad += _rigid_problems(full)
    dbm = full["capability"].get("designs_by_material")
    if dbm is not None and (not isinstance(dbm, dict) or any(k not in MATERIALS or not isinstance(v, list)
                                                             for k, v in dbm.items())):
        bad.append("capability.designs_by_material")
    bks = full["capability"].get("carton_backings")
    if bks is not None and (not isinstance(bks, list) or any(m not in BACKINGS for m in bks)
                            or (isinstance(mats, list) and "carton" in mats and not bks)):   # cartons need a way
        bad.append("capability.carton_backings")
    boards = (full.get("carton") or {}).get("boards")
    for key, bd in (boards.items() if isinstance(boards, dict) else []):
        g = bd.get("gsm") if isinstance(bd, dict) else None
        if not isinstance(g, list) or not g or any(isinstance(x, bool) or not isinstance(x, (int, float))
                                                   or not CARTON_GSM_RANGE[0] <= x <= CARTON_GSM_RANGE[1] for x in g):
            bad.append(f"carton.boards.{key}.gsm")
        gp = bd.get("gsm_prices") if isinstance(bd, dict) else None
        if gp is not None and (not isinstance(gp, dict) or any(not str(k).isdigit() or not (v is None or _isnum(v) and v >= 0)
                                                               for k, v in gp.items())):
            bad.append(f"carton.boards.{key}.gsm_prices")
    for key, g in full["materials"]["grades"].items():          # every grade, the factory's own ones too
        p = f"materials.grades.{key}"
        if not GRADE_KEY.fullmatch(str(key)) or not isinstance(g, dict):
            bad.append(p)
            continue
        for f in GRADE_LAYERS + GRADE_MIDDLE:
            x, (lo, hi) = g.get(f), (GSM_RANGE if f.endswith("gsm") else BF_RANGE)
            if f in GRADE_MIDDLE and x is None:                 # optional: missing = the inner (or middle) liner
                continue
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not lo <= x <= hi:
                bad.append(f"{p}.{f}")
        p5 = g.get("ply5")
        if p5 is not None and not isinstance(p5, dict):
            bad.append(f"{p}.ply5")
        for f, x in (p5.items() if isinstance(p5, dict) else []):    # 5-ply's own papers: optional, each blank = 3-ply's
            lo, hi = GSM_RANGE if f.endswith("gsm") else BF_RANGE
            if f not in GRADE_LAYERS + GRADE_MIDDLE + GRADE_FLUTE2:
                bad.append(f"{p}.ply5.{f}")
            elif x is not None and (isinstance(x, bool) or not isinstance(x, (int, float)) or not lo <= x <= hi):
                bad.append(f"{p}.ply5.{f}")
    return bad


def _rigid_problems(full):
    """Rigid fields beyond "every default number stays a non-negative number": thickness keys, sheet size, wrap units,
    capability lists. Checked on every card (the defaults pass), so a bad saved value is caught before it prices."""
    bad = []
    r = full.get("rigid")
    if not isinstance(r, dict):
        return ["rigid"]
    gb = r.get("greyboard")
    if not isinstance(gb, dict) or not gb:
        bad.append("rigid.greyboard")
    else:
        for k, v in gb.items():
            key = _gb_key(k)
            if key is None or not rigid_geo.BOARD_MM[0] <= float(key) <= rigid_geo.BOARD_MM[1] or not isinstance(v, dict) \
                    or not (_isnum(v.get("gsm")) and v["gsm"] > 0) or not (_isnum(v.get("per_kg")) and v["per_kg"] >= 0):
                bad.append(f"rigid.greyboard.{k}")
    sh = r.get("board_sheet_mm")
    if not isinstance(sh, list) or len(sh) != 2 or any(not _isnum(x) or x <= 0 for x in sh):
        bad.append("rigid.board_sheet_mm")
    wr = r.get("wraps")
    if not isinstance(wr, dict):
        bad.append("rigid.wraps")
    else:
        for k, v in wr.items():
            if k not in WRAP_LABEL or not isinstance(v, dict) or v.get("unit") not in WRAP_UNITS \
                    or not (_isnum(v.get("rate")) and v["rate"] >= 0) \
                    or v.get("unit") == "kg" and not (_isnum(v.get("gsm")) and v["gsm"] > 0):
                bad.append(f"rigid.wraps.{k}")
    t_ = r.get("turn_in_mm")
    if _isnum(t_) and not rigid_geo.TURN_IN_MM[0] <= t_ <= rigid_geo.TURN_IN_MM[1]:
        bad.append("rigid.turn_in_mm")
    c_ = r.get("lid_clear_mm")
    if _isnum(c_) and c_ > 5:
        bad.append("rigid.lid_clear_mm")
    cap = (full.get("capability") or {}).get("rigid")
    if not isinstance(cap, dict):
        return bad + ["capability.rigid"]
    for key, ok in (("greyboard", lambda x: _gb_key(x) is not None and rigid_geo.BOARD_MM[0] <= float(_gb_key(x)) <= rigid_geo.BOARD_MM[1]),
                    ("wraps", lambda x: x in WRAP_LABEL), ("closures", lambda x: x in RIGID_CLOSURES[1:]),
                    ("inserts", lambda x: x in RIGID_INSERTS)):
        v = cap.get(key)
        if not isinstance(v, list) or any(not ok(x) for x in v):
            bad.append(f"capability.rigid.{key}")
    if cap.get("make") not in RIGID_MAKE:
        bad.append("capability.rigid.make")
    by = (full.get("capability") or {}).get("designs_by_material")
    if isinstance(by, dict) and isinstance(by.get("rigid"), list) and any(c not in RIGID_DESIGNS for c in by["rigid"]):
        bad.append("capability.designs_by_material.rigid")
    return bad


def full_rate_card(rc):
    """Defaults + the factory's card. Cards saved before operations and paper grades existed are
    converted from their old fields, so nothing published earlier changes its prices."""
    rc = rc or {}
    full = deep_merge(DEFAULT_RATE_CARD, rc)
    old_fn = rc.get("finishing") or {}
    if "lam_unit" not in old_fn and ("gloss_lam_per_m2" in old_fn or "matte_lam_per_m2" in old_fn):
        full["finishing"]["lam_unit"] = "m2"         # saved before lamination was priced per sq inch: rates are per m²
        for k_, v_ in LAM_M2_DEFAULTS.items():       # a rate the card left out: the per-m² default it had then
            if k_ not in old_fn:
                full["finishing"][k_] = v_
    old_mk, old_mat = rc.get("making") or {}, rc.get("materials") or {}
    if isinstance(old_mat.get("paper_bf"), dict) and old_mat["paper_bf"]:      # the factory's own BFs: added or removed
        dflt = DEFAULT_RATE_CARD["materials"]["paper_bf"]
        full["materials"]["paper_bf"] = {b: (dflt[b] if x is None and b in dflt else x)   # a cleared default keeps it
                                         for b, x in old_mat["paper_bf"].items() if x is not None or b in dflt}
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
    cap = full["capability"]                         # what it makes, written out (old cards: derived, same routes)
    if not isinstance(cap.get("materials"), list):
        cap["materials"] = materials_offered({"capability": {**cap, "materials": None}})
    if not isinstance(cap.get("carton_backings"), list):
        cap["carton_backings"] = _backings({**cap, "carton_backings": None})
    if not isinstance(cap.get("designs_by_material"), dict) and isinstance(cap.get("designs"), list):
        cap["designs_by_material"] = split_designs(cap["designs"])     # old cards: same designs, per box type
    return full


DESIGN_MATERIAL_ROUTES = {"corrugated": ("corrugated",), "carton": ("card", "litholam")}


def design_material(route):
    """The box type a route belongs to: corrugated, rigid, or carton (card and litho-lam, a mono carton on flute)."""
    route = route or "corrugated"
    return route if route in ("corrugated", "rigid") else "carton"


def split_designs(codes):
    """A single design list split by box type: each code under every type it can be made in (designs.json
    `materials`), so the designs offered on each route are the ones offered before."""
    out = {}
    for mat, routes in DESIGN_MATERIAL_ROUTES.items():
        out[mat] = [c for c in codes if designs.get(c) and any(r in designs.materials_of(designs.get(c)) for r in routes)]
    return out


OTHER_BASIS = {"box": "per box", "sheet": "per sheet", "kg": "per kg of board", "m2": "per m² of sheet", "job": "per job",
               "pct": "% of cost"}     # pct: a % of the job's cost before margin (TAB3 item 9, misc extra)
LAM_UNITS = {"sqin": "₹ per sq inch of sheet", "m2": "₹ per m² of sheet"}
SQIN_PER_M2 = 1e6 / 645.16
LAM_M2_DEFAULTS = {"gloss_lam_per_m2": 9, "matte_lam_per_m2": 11}   # the per-m² defaults before sq inch
METALLIC_UNITS = {"m2": "₹ per m² of sheet", "kg": "₹ per kg of top paper"}


def _isnum(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _papers_ok(ps):
    """papers_stocked: {kraft: {bf: [gsm]}, white_top: [gsm], duplex: [gsm]}, GSMs in the grade range."""
    if not isinstance(ps, dict) or any(k not in ("kraft", "white_top", "duplex", "prices") for k in ps):
        return False
    pr = ps.get("prices", {})
    rate_ok = lambda d: isinstance(d, dict) and all(str(k).isdigit() and (v is None or _isnum(v) and v >= 0)
                                                     for k, v in d.items())
    if not isinstance(pr, dict) or any(k not in ("kraft", "white_top", "duplex") for k in pr):
        return False
    if not isinstance(pr.get("kraft", {}), dict) or not all(str(b).isdigit() and rate_ok(v) for b, v in pr.get("kraft", {}).items()):
        return False
    if not all(rate_ok(pr.get(k, {})) for k in ("white_top", "duplex")):
        return False
    gsm_ok = lambda lst: isinstance(lst, list) and all(_isnum(x) and GSM_RANGE[0] <= x <= GSM_RANGE[1] for x in lst)
    kr = ps.get("kraft", {})
    if not isinstance(kr, dict) or any(not str(b).isdigit() or not gsm_ok(v) for b, v in kr.items()):
        return False
    return all(gsm_ok(ps.get(k, [])) for k in ("white_top", "duplex"))
GRADE_LAYERS = ("top_gsm", "top_bf", "medium_gsm", "medium_bf", "inner_gsm", "inner_bf")
GRADE_MIDDLE = ("middle_gsm", "middle_bf", "middle2_gsm", "middle2_bf")     # optional, 5/7/9-ply middle liners
GRADE_FLUTE2 = ("medium2_gsm", "medium2_bf")     # optional, 5-ply and up (in ply5): the 2nd and later flutes' paper
PLATE_UNITS = {"plate": "Per plate", "m2": "Per m² of sheet"}
CUT_BASIS_OPS = ("slot_crease", "die_cut", "rotary_die", "digital_cut")
CUT_BASIS = ("sheets", "kg")                      # the cutting run: per 1,000 sheets (digital: per sheet) or per kg
FREIGHT_UNITS = {"kg": "₹ per kg", "box": "₹ per box"}
FREIGHT_ZONES = ("local", "state", "national")
FREIGHT_ZONE_LABEL = {"local": "local", "state": "in state", "national": "out of state"}
SAMPLE_UNITS = {"box": "per box", "set": "per set"}
COURIER = {"divisor": 5000, "slab_g": 500}       # platform setting, not a factory field: L×W×H cm ÷ divisor; 0.5 kg slabs
TOP_PAPERS = {"kraft": "Kraft", "white_top": "White-top kraft", "duplex": "Duplex"}
GRADE_KEY = re.compile(r"[a-z0-9_]{1,40}")
GSM_RANGE, BF_RANGE = (60, 500), (10, 45)
CARTON_GSM_RANGE = (150, 600)

# ---------------------------------------------------------------- materials (what the box is made of)

MATERIALS = ("corrugated", "carton", "rigid")       # the three families brands and factories name
MATERIAL_LABEL = {"corrugated": "Corrugated", "carton": "Mono carton", "rigid": "Rigid"}
BACKINGS = ("card", "flute")                      # a mono carton as card only, or on flute (litho-lam)
BACKING_LABEL = {"card": "Card only", "flute": "On flute"}
# the engine's routes: corrugated (plain, flexo or digital), litho-lam (offset sheet on flute), carton (card only)
ROUTES = ("corrugated", "litholam", "card", "rigid")
ROUTE_OF = {("corrugated", None): "corrugated", ("carton", "flute"): "litholam", ("carton", "card"): "card",
            ("rigid", None): "rigid"}
MATERIAL_OF = {"corrugated": ("corrugated", None), "litholam": ("carton", "flute"), "card": ("carton", "card"),
               "rigid": ("rigid", None)}
ROUTE_LABEL_BRAND = {"corrugated": "Corrugated", "litholam": "Mono carton on flute", "card": "Mono carton",
                     "rigid": "Rigid"}


def materials_offered(rc):
    """Families this factory makes, in a stable order. Old cards (no capability.materials): corrugated, plus mono
    carton (on flute, litho-lam) when it prints offset, so nothing they quoted before changes."""
    cap = (rc or {}).get("capability") or {}
    m = cap.get("materials")
    if isinstance(m, list):
        return [x for x in MATERIALS if x in m]
    return ["corrugated"] + (["carton"] if "offset" in (cap.get("print_methods") or []) else [])


def backings_offered(rc):
    """How this factory makes mono cartons: card (its carton line) and/or flute (litho-lam). Old cards: flute when
    it prints offset."""
    cap = (rc or {}).get("capability") or {}
    if "carton" not in materials_offered(rc):
        return []
    return _backings(cap)


def _backings(cap):
    b = cap.get("carton_backings")
    if isinstance(b, list):
        return [x for x in BACKINGS if x in b]
    return ["flute"] if "offset" in (cap.get("print_methods") or []) else ["card"]


def routes_offered(rc):
    """Engine routes this factory runs: corrugated, litholam, card, rigid."""
    out = ["corrugated"] if "corrugated" in materials_offered(rc) else []
    bk = backings_offered(rc)
    return out + (["litholam"] if "flute" in bk else []) + (["card"] if "card" in bk else []) \
        + (["rigid"] if "rigid" in materials_offered(rc) else [])


def _card(s):
    return s.get("route") == "card"


def carton_boards(rc):
    """Carton board keys this factory offers, in its own order."""
    bd = ((rc or {}).get("carton") or {}).get("boards") or {}
    return [k for k, v in bd.items() if isinstance(v, dict) and v.get("offered", True) is not False and v.get("gsm")]


def carton_gsm_default(gsms, dims):
    """The GSM we pick for a carton: 300 for small cartons (longest side up to 150 mm), 350 up to 300 mm, else 400;
    the nearest one the board is made in."""
    m = max(dims or [0])
    want = 300 if m <= 150 else 350 if m <= 300 else 400
    return min(gsms, key=lambda g: (abs(g - want), -g)) if gsms else want


def carton_caliper(s, rc):
    """Carton board thickness (mm) from its GSM and the board's mm per 100 GSM."""
    bd = ((rc or DEFAULT_RATE_CARD).get("carton") or DEFAULT_RATE_CARD["carton"]).get("boards") or {}
    b = bd.get(s.get("carton_board")) or DEFAULT_RATE_CARD["carton"]["boards"].get(s.get("carton_board")) \
        or DEFAULT_RATE_CARD["carton"]["boards"]["gd2"]
    k = b.get("caliper_per_100gsm")
    k = k if isinstance(k, (int, float)) and not isinstance(k, bool) and k > 0 else 0.143
    return round(float(s.get("carton_gsm") or 350) * k / 100, 2)


def design_materials(s):
    """Routes a spec's design can be made on: the design's own list; a bare style: corrugated and litho-lam
    (plus card for the folding-carton styles)."""
    d = designs.get(s.get("design"))
    if d:
        return designs.materials_of(d)
    return ["corrugated", "litholam"] + (["card"] if s.get("style") in CARTON_STYLES else [])


CARTON_STYLES = {"tuck_end", "crash_lock", "sleeve", "tray", "mailer", "telescope"}


def norm_grade(raw, base):
    """One board grade in the per-layer form. Old cards' liner_gsm / liner_bf mean both the top and the
    inner liner (so their prices do not move); top_/inner_ keys win when both are present."""
    g = {k: v for k, v in base.items() if k not in GRADE_MIDDLE and k != "ply5"}   # never another grade's middle / 5-ply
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


def grade_at(g, ply=3):
    """A grade's papers at this ply. 5-ply and up may have their own papers (`ply5`: any of the layer fields; a
    blank one is the 3-ply paper), so a factory can run a lighter flute or liner on 5-ply. Cards without `ply5`
    price as before. Applying it twice changes nothing."""
    p5 = g.get("ply5") if isinstance(g, dict) else None
    if "ply5" not in (g or {}):
        return g
    out = {k: v for k, v in g.items() if k != "ply5"}
    if int(ply or 3) >= 5 and isinstance(p5, dict):
        out.update({k: v for k, v in p5.items() if v is not None and k in GRADE_LAYERS + GRADE_MIDDLE + GRADE_FLUTE2})
    return out


def flute_paper(g, i):
    """(gsm, bf) of the paper in a board's i-th flute (0 = the outer flute): the 2nd and later flutes may run their
    own paper (medium2_, 5-ply and up), else every flute runs the flute paper."""
    if i and g.get("medium2_gsm") is not None:
        return g["medium2_gsm"], g.get("medium2_bf") if g.get("medium2_bf") is not None else g["medium_bf"]
    if i and g.get("medium2_bf") is not None:
        return g["medium_gsm"], g["medium2_bf"]
    return g["medium_gsm"], g["medium_bf"]


def grade_layers(g, ply=3):
    """The flat liners of a grade at this ply, top to inner, as (gsm, bf). The one place the fallback lives:
    3-ply top + inner; 5-ply adds the middle liner (missing: the inner liner, so old cards price as before);
    7-ply adds the 2nd middle liner (missing: the middle liner); 9-ply uses the 2nd middle liner twice."""
    ply = int(ply or 3)
    g = grade_at(g, ply)
    top, inner = (g["top_gsm"], g["top_bf"]), (g["inner_gsm"], g["inner_bf"])
    pick = lambda k, d: g.get(k) if g.get(k) is not None else d
    mid = (pick("middle_gsm", inner[0]), pick("middle_bf", inner[1]))
    mid2 = (pick("middle2_gsm", mid[0]), pick("middle2_bf", mid[1]))
    middles = {1: [], 2: [mid], 3: [mid, mid2]}.get((ply - 1) // 2, [mid] + [mid2] * ((ply - 1) // 2 - 2))
    return [top] + middles + [inner]


def grade_layup(g, ply=3, what="gsm"):
    """GSM (or BF) of every paper, outside to inside: liners and the flute paper between them."""
    i = 0 if what == "gsm" else 1
    g = grade_at(g, ply)
    out = []
    for n, l in enumerate(grade_layers(g, ply)):
        if n:
            out.append(flute_paper(g, n - 1)[i])
        out.append(l[i])
    return out


def grade_label(rc, key, ply=3):
    """A grade is named by its papers: '150/120/150 GSM' (with the top paper when it isn't kraft); at 5, 7 and
    9-ply the whole layup with the ply: '5-ply · 150/120/120/120/150 GSM'."""
    g = rc["materials"]["grades"].get(key)
    if not isinstance(g, dict) or g.get("top_gsm") is None:
        return key.replace("_", " ").capitalize()
    g = grade_at(g, ply)
    paper = "" if g.get("top_paper", "kraft") == "kraft" else TOP_PAPERS.get(g["top_paper"], g["top_paper"]) + " top "
    if int(ply or 3) > 3:
        return f"{int(ply)}-ply · {paper}" + "/".join(f"{x:g}" for x in grade_layup(g, ply)) + " GSM"
    return f"{paper}{g['top_gsm']:g}/{g['medium_gsm']:g}/{g['inner_gsm']:g} GSM"


def grade_bf(g, ply=3):
    g = grade_at(g, ply)
    if int(ply or 3) > 3:
        bfs = list(dict.fromkeys(grade_layup(g, ply, "bf")))
        return "BF " + "/".join(f"{x:g}" for x in bfs)
    return (f"BF {g['top_bf']:g}/{g['medium_bf']:g}/{g['inner_bf']:g}" if len({g['top_bf'], g['medium_bf'], g['inner_bf']}) > 1
            else f"BF {g['top_bf']:g}")


def grade_text(g, ply=3):
    """'150/120/150 GSM · BF 22/18/18', or with a white top: 'White-top 150 / 120 / 150 GSM ...'; at 5-ply and up
    the whole layup: '150/120/120/120/150 GSM · BF 22/18'."""
    g = grade_at(g, ply)
    if int(ply or 3) > 3:
        gs = "/".join(f"{x:g}" for x in grade_layup(g, ply)) + " GSM"
        bf = grade_bf(g, ply)
    else:
        gs = f"{g['top_gsm']:g}/{g['medium_gsm']:g}/{g['inner_gsm']:g} GSM"
        bf = f"BF {g['top_bf']:g}/{g['medium_bf']:g}/{g['inner_bf']:g}" if len({g['top_bf'], g['medium_bf'], g['inner_bf']}) > 1 \
            else f"BF {g['top_bf']:g}"
    paper = "" if g.get("top_paper", "kraft") == "kraft" else TOP_PAPERS[g["top_paper"]] + " top · "
    return paper + gs + " · " + bf


# ---------------------------------------------------------------- papers stocked (TAB3 item 1): a warning, never a price

def _grade_papers(g, plies, white):
    """(paper, bf, gsm, layer) of every flat paper a grade uses at the plies made: the top liner as its top paper
    (white-top too when the factory offers white board), the flute paper and the liners as kraft by BF."""
    out = []
    top = g.get("top_paper", "kraft")
    ply = max([p for p in plies if p in PLIES] or [3])
    made3 = 3 in plies or ply < 5                      # a 5-ply-only factory: its 5-ply papers are its only ones
    runs = ([(3, "")] if made3 else []) + ([(ply, " (5-ply)" if made3 else "")] if ply >= 5 and (not made3 or isinstance(g.get("ply5"), dict)) else [])
    for at, tag in runs:
        h = grade_at(g, at)
        rows = [("duplex" if top == "duplex" else "white_top" if top == "white_top" else "kraft", h["top_bf"], h["top_gsm"], "Top liner")]
        if white and top == "kraft":
            rows.append(("white_top", h["top_bf"], h["top_gsm"], "Top liner (white board)"))
        rows += [("kraft", h["medium_bf"], h["medium_gsm"], "Flute paper"), ("kraft", h["inner_bf"], h["inner_gsm"], "Inner liner")]
        have = {r[:3] for r in out}
        out += [(pp, bf, gsm, layer + tag) for pp, bf, gsm, layer in rows if (pp, bf, gsm) not in have]
    names = ["Middle liner", "2nd middle liner"]
    for i, (gsm, bf) in enumerate(grade_layers(g, ply)[1:-1][:2]):
        out.append(("kraft", bf, gsm, names[i]))
    if ply >= 5:
        gsm, bf = flute_paper(grade_at(g, ply), 1)
        if ("kraft", bf, gsm) not in {r[:3] for r in out}:
            out.append(("kraft", bf, gsm, "2nd flute paper"))
    return out


def derived_papers(rc):
    """An old card's paper stock: the GSMs its grades use, per paper (kraft by BF, white-top, duplex)."""
    rc = full_rate_card(rc)
    plies = rc["capability"].get("plies") or [3]
    white = "white" in (rc["capability"].get("board_colours") or [])
    out = {"kraft": {}, "white_top": [], "duplex": []}
    for g in rc["materials"]["grades"].values():
        if not isinstance(g, dict) or g.get("top_gsm") is None:
            continue
        try:
            for paper, bf, gsm, _l in _grade_papers(g, plies, white):
                if paper == "kraft":
                    out["kraft"].setdefault(str(int(bf)), set()).add(gsm)
                else:
                    out[paper] = sorted(set(out[paper]) | {gsm})
        except (KeyError, TypeError, ValueError):
            continue
    out["kraft"] = {b: sorted(v) for b, v in sorted(out["kraft"].items(), key=lambda x: int(x[0]))}
    return out


def stock_warnings(rc):
    """Grade layers whose paper the factory doesn't list as stocked: [{grade, layer, paper, bf, gsm, text}].
    A warning only: the grade still prices."""
    rc = full_rate_card(rc)
    ps = rc["materials"].get("papers_stocked")
    if not isinstance(ps, dict):
        return []
    plies = rc["capability"].get("plies") or [3]
    white = "white" in (rc["capability"].get("board_colours") or [])
    out = []
    for key, g in rc["materials"]["grades"].items():
        if not isinstance(g, dict) or g.get("offered", True) is False or g.get("top_gsm") is None:
            continue
        try:
            papers = _grade_papers(g, plies, white)
        except (KeyError, TypeError, ValueError):
            continue
        for paper, bf, gsm, layer in papers:
            have = (ps.get("kraft") or {}).get(str(int(bf)), []) if paper == "kraft" else ps.get(paper) or []
            if gsm not in have:
                what = f"{gsm:g} GSM {bf:g} BF kraft" if paper == "kraft" else f"{gsm:g} GSM {TOP_PAPERS[paper].lower()}"
                out.append({"grade": key, "layer": layer, "paper": paper, "bf": bf, "gsm": gsm,
                            "text": f"{grade_label(rc, key, 3 if 3 in plies else max(plies))}: {layer.lower()} {what} isn't in your stocked papers"})
    return out


def design_ops(d):
    """Operations a catalogue design implies (TAB3 item 5, the Quotation's visibility rule): how it is cut and how
    it is joined. The engine still prices from operations.*.offered; this only decides which rates are asked."""
    if designs.materials_of(d) == ["rigid"]:      # rigid boxes: greyboard and wraps, priced in the Rigid tab
        return []
    st = d["base"]
    die = d.get("cut") == "die" or st not in SLOTTED
    out = set()
    if st in SLOTTED and d.get("cut") != "die":
        out.add("slot_crease")
    if die:
        out |= {"die_cut", "rotary_die", "digital_cut", "strip"}
    out |= set(JOINT_OPS.get(d.get("joint"), JOINTS.get(st, [])))
    if "window" in (d.get("features") or []) or "window" in str(d.get("name", "")).lower():
        out.add("window_patch")
    return sorted(out)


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
    "material": None, "backing": None, "carton_board": None, "carton_gsm": None,
    "greyboard_mm": None, "wrap": None, "closure": None,        # rigid only (dropped on other routes)
}
RIGID_KEYS = ("greyboard_mm", "wrap", "closure")
FLUTES_FOR_PLY = {3: ("E", "B", "C", "A", "F"), 5: ("BC", "EB", "BE", "AC", "BB", "CC", "EE", "AB"),
                  7: ("BC", "BB", "CC", "ABC", "BBC"), 9: ("BC",)}
SAME_FLUTE = {"BB", "CC", "EE"}          # single-flute double wall: offered only when no mixed pair can be made
PLIES = (3, 5, 7, 9)
CALIPER_7PLY = 10.0
CALIPER_9PLY = 14.0


def ply_caliper(ply):
    """Board thickness to hand the dieline for triple and quad wall (None: the flute decides)."""
    return {7: CALIPER_7PLY, 9: CALIPER_9PLY}.get(int(ply or 3))


def _geo(rc, key):
    """A geometry setting from the factory's card; a missing or blank one is the default."""
    v = ((rc or {}).get("geometry") or {}).get(key)
    return DEFAULT_RATE_CARD["geometry"][key] if v is None else v


def caliper_for(rc, ply, flute):
    """Board thickness (mm) from the factory's caliper table: by ply for 7 and 9-ply, else by flute."""
    tab = {**DEFAULT_RATE_CARD["geometry"]["caliper_mm"], **(((rc or {}).get("geometry") or {}).get("caliper_mm") or {})}
    key = f"ply_{int(ply or 3)}" if int(ply or 3) in (7, 9) else flute
    if int(ply or 3) == 7 and flute and len(flute) == 3 and flute in tab:   # a named triple wall: its own thickness
        key = flute
    v = tab.get(key)
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else dieline.CALIPER.get(flute, 3.0)


def geometry_for(s, rc):
    """The box's dieline with this factory's board thickness, blank allowance and glue flap."""
    if s.get("route") == "rigid":                 # greyboard pieces and wraps (dielines/rigid.py), drawn as the wrap
        return rigid_dieline(s, rc)
    if _card(s):                                  # thin board: its GSM sets the thickness, the carton glue flap
        cb = ((rc or {}).get("carton") or {})
        gf = cb.get("glue_flap_mm")
        geo = dieline.generate(s["style"], s["inner_dims"], "none", carton_caliper(s, rc), s["features"], s["form"],
                               design=s.get("design"),
                               carton_glue_flap=gf if isinstance(gf, (int, float)) and not isinstance(gf, bool) else None)
        return apply_design(geo, s)
    geo = dieline.generate(s["style"], s["inner_dims"], s["flute"], caliper_for(rc, s["ply"], s["flute"]),
                           s["features"], s["form"], design=s.get("design"),
                           allowance=((rc or {}).get("geometry") or {}).get("blank_allowance_mm"),
                           glue_flap=_geo(rc, "glue_flap_mm"))
    return apply_design(geo, s)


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
    _norm_material(s, rc)
    if s["route"] == "rigid":
        s["form"] = None
        return s
    for k in RIGID_KEYS:                          # rigid-only fields: a corrugated or carton spec is as before
        s.pop(k, None)
    if s["insert"] == "satin":                    # a satin lining is a rigid-box insert
        s["insert"] = "none"
    # printed lid-and-base boxes are two die-cut trays; plain/flexo ones are slotted (FEFCO 0320); cartons are trays
    s["form"] = "trays" if s["style"] == "telescope" and (s.get("print_method") in ("offset", "digital")
                                                          or _card(s)) else None
    return s


def _norm_material(s, rc):
    """material: corrugated | carton (mono carton), and for a carton its backing: card | flute. They pick the route:
    corrugated, litholam (carton on flute: an offset sheet pasted onto E/F flute) or card (the carton line).
    Missing means today's behaviour: offset print is litho-lam, else corrugated; a carton-only design is card.
    On corrugated board offset and litho-lam are the same thing, so each sets the other. Card is printed offset
    (or digitally), never flexo."""
    mat, bk = s.get("material"), s.get("backing")
    allowed = design_materials(s)
    if mat == "rigid" and "rigid" not in allowed:          # a rigid ask on a folded design: its rigid twin
        twin = designs.get((designs.get(s.get("design")) or {}).get("rigid_twin"))
        if twin:
            s.update(twin_of=s["design"], design=twin["code"], style=twin["base"])
            allowed = design_materials(s)
    if allowed == ["rigid"] or mat == "rigid" and "rigid" in allowed:    # a rigid design is always rigid
        _norm_rigid(s, rc)
        return
    mat = mat if mat in ("corrugated", "carton") else None
    bk = bk if bk in BACKINGS else None
    if mat is None:
        if allowed == ["card"]:
            mat, bk = "carton", "card"
        elif s["print_method"] == "offset":
            mat, bk = "carton", "flute"
        else:
            mat = "corrugated"
    if mat == "carton" and bk is None:
        offered = routes_offered(rc if rc is not None else DEFAULT_RATE_CARD)
        bk = "card" if "card" in allowed and ("card" in offered or not ("litholam" in offered and "litholam" in allowed)) \
            else "flute"
    if mat == "carton" and bk == "card" and "card" not in allowed and "litholam" in allowed:
        bk = "flute"
    if mat == "corrugated" and s["print_method"] == "offset":
        mat, bk = "carton", "flute"
    if mat == "corrugated":
        bk = None
    route = ROUTE_OF[(mat, bk)]
    if route == "litholam" and s["print_method"] != "offset":
        s["print_method"] = "offset"
        s["print_colours"] = s.get("print_colours") or 4
    s.update(material=mat, backing=bk, route=route)
    if route != "card":
        s.pop("carton_board", None)
        s.pop("carton_gsm", None)
        return
    if s["print_method"] == "flexo":                       # carton print is offset; colours carry over
        s["print_method"] = "offset"
    s["flute"] = "none"
    boards = carton_boards(rc if rc is not None else DEFAULT_RATE_CARD)
    allb = (rc if rc is not None else DEFAULT_RATE_CARD).get("carton", {}).get("boards") or {}
    if s.get("carton_board") not in boards:
        s["carton_board"] = boards[0] if boards else (s.get("carton_board") if s.get("carton_board") in allb else "gd2")
    gsms = sorted(x for x in ((allb.get(s["carton_board"]) or {}).get("gsm") or [300, 350])
                  if isinstance(x, (int, float)) and not isinstance(x, bool))
    try:
        g = int(float(s.get("carton_gsm")))
    except (TypeError, ValueError):
        g = None
    s["carton_gsm"] = g if g in gsms else carton_gsm_default(gsms, s["inner_dims"]) if g is None else \
        min(gsms, key=lambda x: (abs(x - g), -x))


def default_flute(style, dims, ply):
    big = max(dims or [0]) > 400
    if ply in (5, 7, 9):
        # a 5-ply mailer or carton on EB folds and prints cleanly; BC (thicker) is for shipping cartons (12 Dec 2026)
        return "EB" if ply == 5 and not big and style in ("mailer", "tuck_end", "crash_lock", "tray", "sleeve") else "BC"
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
    if len(flute) == 3 and ply == 7:                             # triple wall named in full: ABC, BBC
        return list(flute)
    one = flute[0] if len(flute) == 2 and flute[0] == flute[1] else flute     # BB, CC, EE: the same flute twice
    if ply == 7:
        return ["B", "C", "C"] if flute == "BC" else [one] * 3
    if ply == 9:
        return ["B", "C", "B", "C"] if flute == "BC" else [one] * 4
    if len(flute) == 2:                                          # double wall, e.g. BC, EB
        return list(flute)
    return [flute] * ((ply - 1) // 2)


STARCH_PER_KG = 30          # default ₹/kg of corrugating starch (materials.starch_per_kg)


def _num(x):
    """A rate cell as a number: blank, text or a bool is 0."""
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else 0.0


def carton_board(s, rc):
    """One sheet of carton board (duplex, FBB, SBS or kraft board): kg/m² from its GSM, ₹/m² from the factory's ₹/kg."""
    bd = (rc.get("carton") or {}).get("boards") or {}
    key = s.get("carton_board") or "gd2"
    b = bd.get(key) or DEFAULT_RATE_CARD["carton"]["boards"].get(key) or DEFAULT_RATE_CARD["carton"]["boards"]["gd2"]
    gsm = float(s.get("carton_gsm") or 350)
    per_kg = b.get("per_kg") if isinstance(b.get("per_kg"), (int, float)) else 0
    own = (b.get("gsm_prices") or {}).get(f"{gsm:g}") if isinstance(b.get("gsm_prices"), dict) else None
    if _isnum(own):                                   # this GSM's own ₹/kg (a chip price), else the board's
        per_kg = own
    label = b.get("label") or key
    return {"material": "carton", "route": "card", "ply": s.get("ply", 3), "flute": "none", "strength": s.get("strength", "standard"),
            "carton_board": key, "carton_gsm": gsm, "board_label": label,
            "grade_label": f"{gsm:g} GSM {label}", "top_paper": "carton",
            "layers": [{"role": f"{label} {gsm:g} GSM", "gsm": gsm, "per_kg": per_kg, "corrugated": False}],
            "gsm": gsm, "kg_m2": round(gsm / 1000, 4), "corr_kg_m2": 0.0, "inr_m2": round(gsm / 1000 * per_kg, 3),
            "corr_inr_m2": 0.0, "grade_factor": 1.0, "caliper_mm": carton_caliper(s, rc),
            "label": f"{label} board, {gsm:g} GSM"}


def paper_price_of(m):
    """own(paper, bf, gsm, fallback): a stocked paper's own ₹/kg (materials.papers_stocked.prices) when the factory
    set one for that GSM, else the fallback (kraft: the BF price plus the light-paper band). Blank = fallback."""
    pr = (m.get("papers_stocked") or {}).get("prices") if isinstance(m.get("papers_stocked"), dict) else None

    def own(paper, bf, gsm, fallback):
        if not isinstance(pr, dict):
            return fallback
        try:
            tab = (pr.get("kraft") or {}).get(str(int(bf))) if paper == "kraft" else pr.get(paper)
            v = (tab or {}).get(f"{float(gsm):g}")
        except (TypeError, ValueError, AttributeError):
            return fallback
        return v if _isnum(v) else fallback
    return own


def board_build(s, rc):
    """Layers of the board with GSM and BF per layer, kg/m² and ₹/m² (material only, from paper reels).
    The grade gives the liners (grade_layers: top, middle liners on 5, 7 and 9-ply, inner) and the flute paper."""
    if s.get("route") == "rigid":
        return rigid_board(s, rc)
    if _card(s):
        return carton_board(s, rc)
    m = rc["materials"]
    ply, flute = s["ply"], s["flute"]
    grade = grade_at(grade_of(rc, s["strength"]), ply)
    litholam = s["print_method"] == "offset"
    flutes = _flutes(ply, flute)
    paper = grade.get("top_paper", "kraft")
    flute_rate = {}
    extra = m.get("paper_gsm_extra") or {}
    light = lambda g_: _num(extra.get("lt120")) if g_ < 120 else _num(extra.get("lt140")) if g_ < 140 else 0
    own = paper_price_of(m)                                  # a stocked paper's own ₹/kg replaces base + band
    for i_ in range(len(flutes)):                            # the flute paper is priced on its flat GSM
        fg, fb = flute_paper(grade, i_)
        flute_rate[i_] = own("kraft", fb, fg, _bf_rate(m["paper_bf"], fb) + light(fg))
    layers = []
    liners = grade_layers(grade, ply)
    n_liners = len(liners)
    for i, (gsm, bf) in enumerate(liners):
        if i == 0 and litholam:
            layers.append({"role": "Printed top sheet", "gsm": m["top_sheet_gsm"], "per_kg": m["top_sheet_per_kg"],
                           "corrugated": False})
        elif i == 0 and paper == "duplex":
            layers.append({"role": "Duplex top liner", "gsm": gsm, "bf": bf, "per_kg": own("duplex", bf, gsm, m["top_sheet_per_kg"]),
                           "corrugated": True, "paper": "duplex"})
        elif i == 0 and (s["board_colour"] == "white" or paper == "white_top"):
            layers.append({"role": "White-top liner", "gsm": gsm, "bf": bf, "per_kg": own("white_top", bf, gsm, m["white_top_per_kg"]),
                           "corrugated": True, "paper": "white_top"})
        else:
            layers.append({"role": f"Kraft liner {bf} BF", "gsm": gsm, "bf": bf,
                           "per_kg": own("kraft", bf, gsm, _bf_rate(m["paper_bf"], bf) + light(gsm)), "corrugated": True})
        if i < len(flutes):
            f = flutes[i]
            tk = m["takeup"].get(f, 1.3)
            fg, fb = flute_paper(grade, i)
            layers.append({"role": f"{f}-flute medium {fb} BF",
                           "gsm": round(fg * tk, 1), "flat_gsm": fg,
                           "bf": fb, "per_kg": flute_rate[i], "corrugated": True, "takeup": tk})
    glue_lines = 2 * len(flutes) - (1 if litholam else 0)
    layers.append({"role": "Starch", "gsm": m["starch_gsm"] * glue_lines, "per_kg": m.get("starch_per_kg", STARCH_PER_KG),
                   "corrugated": True})
    gsm = sum(l["gsm"] for l in layers)
    corr_gsm = sum(l["gsm"] for l in layers if l["corrugated"])
    std = grade_at(grade_of(rc, "standard"), ply)
    std_gsm = (sum(x[0] for x in grade_layers(std, ply))
               + sum(flute_paper(std, i_)[0] * m["takeup"].get(f, 1.3) for i_, f in enumerate(flutes)))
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
# Same-flute double wall (EE, BB, CC) is listed too; board_flutes() offers it only when no mixed pair can be made.
DESIGN_BOARD = {
    "mailer": [(3, "F"), (3, "E"), (3, "B"), (5, "EB"), (5, "EE")],
    "product": [(3, "F"), (3, "E"), (3, "B")],
    "tray": [(3, "E"), (3, "B"), (3, "C"), (5, "EB"), (5, "BC"), (5, "EE"), (5, "BB")],
    "lidbase": [(3, "E"), (3, "B"), (3, "C"), (5, "EB"), (5, "BC"), (5, "EE"), (5, "BB")],
    "shipping": [(3, "E"), (3, "B"), (3, "C"), (3, "A"), (5, "EB"), (5, "BC"), (5, "BB"), (5, "CC"), (7, "BC"),
                 (7, "BB"), (7, "CC"), (9, "BC")],
}
# Offered only with explicit wall-construction ticks (old cards never offered them, so their offered set holds)
DESIGN_BOARD_TICKED = {"lidbase": [(5, "AB")], "shipping": [(5, "AB"), (7, "ABC"), (7, "BBC")]}
SHEET_FLUTES = {3: ("E", "B", "C"), 5: ("BC",), 7: ("BC",), 9: ("BC",)}      # what corrugated-sheet suppliers stock


# ---------------------------------------------------------------- wall construction (TAB3 item 2)
# A combination is named by its flutes outside to inside: "E" (single wall), "BC" (double), "ABC" (triple). Plies follow:
# 1 flute = 3-ply, 2 = 5-ply, 3 = 7-ply (4 = the old 9-ply BC). Old 7-ply codes keep their spec flute ("BC" = B, C, C).
def combo_key(ply, flute):
    return "".join(_flutes(int(ply or 3), flute))


COMBO_SPEC = {combo_key(p, f): (p, f) for p in (3, 5, 7, 9) for f in FLUTES_FOR_PLY[p]}
# the ticks the form offers (TAB3 spec); the rest (EE, CC, BCC, BBB, CCC, BCBC) show only when a card holds them
COMBO_TICKS = {"single": ["A", "B", "C", "E", "F"], "double": ["BC", "EB", "AC", "AB", "BE", "BB"],
               "triple": ["ABC", "BBC"]}
COMBO_ORDER = [c for g in COMBO_TICKS.values() for c in g] + [c for c in COMBO_SPEC if not any(c in g for g in COMBO_TICKS.values())]
FLUTE_LETTERS = ("E", "B", "C", "A", "F")


def flute_combos(rc):
    """The combinations a factory ticked, in a stable order, or None (an old card: derived on the old rule)."""
    v = ((rc or {}).get("capability") or {}).get("flute_combos")
    return [c for c in COMBO_ORDER if c in v] if isinstance(v, list) else None


def derived_combos(rc):
    """Old cards as ticks: every combination the old rule offers some kind of box (plies + flutes run, same-flute
    double wall only where no mixed pair can be made, sheet buyers' stock), so the offered set is the same."""
    rc = full_rate_card(rc)
    rc = {**rc, "capability": {**rc["capability"], "flute_combos": None}}
    out = []
    for ply in PLIES:
        for f in FLUTES_FOR_PLY[ply]:
            if any(f in _board_flutes_old(rc, k, ply) for k in DESIGN_BOARD):
                out.append(combo_key(ply, f))
    return [c for c in COMBO_ORDER if c in out]


def card_for_form(rc):
    """The full card the workspace edits: an old card's wall construction written out as ticks (same offered set),
    and its paper stock derived from the grades."""
    full = full_rate_card(rc)
    if flute_combos(full) is None:
        full["capability"]["flute_combos"] = derived_combos(full)
    if full["materials"].get("papers_stocked") is None:
        full["materials"]["papers_stocked"] = derived_papers(full)
    return full
# ladder rungs: (id, label, ply, flute, strength)
# 12 Dec 2026: + a heavy-duty 3-ply and a standard 5-ply, so a 5-7 kg courier mailer gets the cheapest board that
# holds it (3-ply 200/150/200 holds ~15 kg) instead of jumping to 5-ply medium
LADDER_LIGHT = [("light", "Light", 3, "E", "standard"), ("everyday", "Everyday", 3, "B", "standard"),
                ("sturdy", "Sturdy", 3, "B", "medium"), ("heavy3", "Heavy", 3, "B", "heavy"),
                ("strong5", "Strong", 5, "EB", "standard"), ("strong", "Strong+", 5, "EB", "medium")]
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


def board_caliper(ply, flute, rc=None):
    return caliper_for(rc, ply, flute) if rc else ply_caliper(ply) or dieline.CALIPER.get(flute, 3.0)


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


CHECK_BOX_MM = [300, 200, 200]                   # the grade check's reference box: a 300 × 200 × 200 mm carton
CHECK_FLUTE = {3: "B", 5: "BC", 7: "BC", 9: "BC"}


def grade_check(rc):
    """Each grade at each ply the factory makes, as the grade table shows it beside the row: board GSM, kg/m²,
    ₹/m² of paper, burst (kg/cm², trade rule), what a box of it holds inside, and its stacking strength for a
    300 × 200 × 200 mm box. `order` lists named grades weaker than the one before them (Standard should be the
    weakest, then Medium, Heavy-duty, Extra heavy-duty), per ply. A grade that can't be built is left out."""
    rc = full_rate_card(rc)
    plies = sorted({int(p) for p in rc["capability"].get("plies") or [3] if int(p) in PLIES}) or [3]
    out, order = {}, {}
    for key, g in rc["materials"]["grades"].items():
        if not isinstance(g, dict):
            continue
        for ply in plies:
            spec = {"route": "corrugated", "strength": key, "ply": ply, "flute": CHECK_FLUTE.get(ply, "B"),
                    "print_method": "none", "board_colour": "kraft"}
            try:
                b = board_build(spec, {**rc, "materials": {**rc["materials"], "grades": {**rc["materials"]["grades"],
                                                                                    key: {**g, "offered": True}}}})
                mt = board_metrics(b, {"outer_mm": CHECK_BOX_MM}, 0)
            except (KeyError, TypeError, ValueError, ZeroDivisionError):
                continue
            out.setdefault(key, {})[str(ply)] = {
                "gsm": round(b["gsm"]), "kg_m2": b["kg_m2"], "inr_m2": round(b["inr_m2"], 2), "burst": mt["burst"],
                "holds_kg": mt["holds_kg"], "bct_kg": mt["bct_kg"], "layup": "/".join(f"{x:g}" for x in grade_layup(g, ply))}
    named = [k for k in ("standard", "medium", "heavy", "extra_heavy") if k in out]
    for ply in plies:
        p, prev = str(ply), None
        for k in named:
            r = out[k].get(p)
            if r is None:
                continue
            if prev and r["burst"] < out[prev][p]["burst"]:
                order.setdefault(p, []).append({"grade": k, "weaker_than": prev})
            prev = k
    return {"grades": out, "order": order, "box_mm": CHECK_BOX_MM, "plies": plies}


PRINT_SAY = {"flexo": "flexo", "offset": "offset (full colour, litho-laminated)", "digital": "digitally",
             "screen": "screen print"}
MADE_SAY = {"corrugated": "corrugated boxes", "carton": "mono cartons", "rigid": "rigid boxes"}


def _say_and(xs):
    xs = [str(x) for x in xs]
    return " and ".join(xs) if len(xs) < 3 else ", ".join(xs[:-1]) + " and " + xs[-1]


def flutes_made(rc, ply):
    """Every flute (or wall) this factory can make at a ply, as check() decides: the ticked wall constructions;
    else flutes it runs on reels (each layer ticked) or buys as sheets."""
    combos = flute_combos(rc)
    every = sorted({f for kind in DESIGN_BOARD.values() for p, f in kind if p == ply} |
                   {f for kind in DESIGN_BOARD_TICKED.values() for p, f in kind if p == ply}, key=lambda f: (len(f), f))
    if combos is not None:
        return [f for f in every if combo_key(ply, f) in combos]
    out = []
    if "reels" in board_sources(rc):
        out += [f for f in every if all(x in rc["capability"]["flutes"] for x in _flutes(ply, f))]
    if "sheets" in board_sources(rc):
        out += [f for f in SHEET_FLUTES.get(ply, ()) if f not in out]
    return out if ply in rc["capability"]["plies"] else []


def not_made(rc, field, value, eff):
    """What a factory doesn't make, in plain words after its name, with what it does make (founder, 8 Dec: "say
    plainly that this manufacturer does not make it"): "doesn't make 9-ply board. They make 3-ply and 5-ply".
    From the factory's own ticks only; None when it makes it. eff: the brief's effective spec (route, style, ply)."""
    rc = full_rate_card(rc) if "operations" not in rc else rc
    cap = rc["capability"]
    mats = materials_offered(rc)
    route = eff.get("material") or "corrugated"
    if field == "material" and value in MADE_SAY and value not in mats:
        return f"doesn't make {MADE_SAY[value]}. They make {_say_and(MADE_SAY[m] for m in mats)}"
    if field == "ply" and route == "corrugated" and value and int(value) not in cap["plies"]:
        return f"doesn't make {int(value)}-ply board. They make {_say_and(f'{p}-ply' for p in cap['plies'])}"
    if field == "flute" and route == "corrugated" and value:
        ply = int(eff.get("ply") or (5 if len(value) == 2 else 3))
        ok = flutes_made(rc, ply)                    # the engine's rule (check()), not "usual for this box"
        if value not in ok:
            return (f"doesn't make {value}-flute board. At {ply}-ply they make " + _say_and(f"{f}-flute" for f in ok)
                    if ok else f"doesn't make {ply}-ply board")
    if field == "print_method" and value not in (None, "none") and value not in cap["print_methods"]:
        others = [PRINT_SAY[p] for p in cap["print_methods"] if p in PRINT_SAY]
        return f"doesn't print {PRINT_SAY.get(value, value)}. " + (f"They print {_say_and(others)}" if others
                                                                    else "They make plain boxes only")
    if field == "print_colours" and value and eff.get("print_method") in ("flexo", "screen", "offset") \
            and int(value) > (cap.get("max_colours") or 0) > 0:
        return f"prints up to {cap['max_colours']} colours"
    if field == "finish" and value not in (None, "none") and value not in cap["finishes"]:
        names = {"matte_lam": "matte lamination", "gloss_lam": "gloss lamination", "varnish": "varnish"}
        have = [names[f] for f in cap["finishes"] if f in names]
        return f"doesn't do {names.get(value, value)}" + (f". They do {_say_and(have)}" if have else "")
    if field == "extras":
        miss = [x for x in (value or []) if x not in (cap.get("extras") or [])]
        if miss:
            low = lambda n: n if n[:2].isupper() else n[0].lower() + n[1:]          # "hot foil", "spot UV"
            return f"doesn't do {_say_and(low(extra_name(x)) for x in miss)}"
    if field == "carton_board" and value and "carton" in mats and value not in carton_boards(rc):
        bd = rc["carton"]["boards"]
        lab = (bd.get(value) or {}).get("label") or value
        return f"doesn't stock {lab}. Their boards: {_say_and(bd[k].get('label', k) for k in carton_boards(rc))}"
    if field == "style" and route != "rigid" and value and value not in cap["styles"]:
        return f"doesn't make the {dieline.STYLES.get(value, value).split(' (')[0].lower()}"
    if field == "features":
        ops = rc["operations"]
        if any(f in (value or []) for f in ("window", "handle_holes", "vents")) and not ops["strip"]["offered"]:
            return "doesn't cut windows, handles or vents"
        if "window" in (value or []) and not ops["window_patch"]["offered"]:
            return "cuts windows but doesn't fit window film"
    return None


def board_flutes(rc, style, ply):
    """Flutes this factory can give this kind of box at this ply (hide what it can't make). With wall construction
    ticked (capability.flute_combos) exactly the ticked combinations; else the old rule from plies + flutes."""
    kind = BOARD_KIND.get(style, "shipping")
    combos = flute_combos(rc)
    if combos is not None:
        return [f for p, f in DESIGN_BOARD[kind] + DESIGN_BOARD_TICKED.get(kind, [])
                if p == ply and combo_key(p, f) in combos]
    return _board_flutes_old(rc, kind, ply)


def _board_flutes_old(rc, kind, ply):
    allowed = [f for p, f in DESIGN_BOARD[kind] if p == ply]
    if ply not in rc["capability"]["plies"]:
        return []
    if "reels" in board_sources(rc):
        runs = set(rc["capability"]["flutes"])
        out = [f for f in allowed if all(x in runs for x in _flutes(ply, f))]
        mixed = [f for f in out if f not in SAME_FLUTE]
        return mixed if mixed else out          # same flute twice only when it can't make a mixed pair (BC, EB)
    return [f for f in allowed if f in SHEET_FLUTES.get(ply, ())]


def board_options(rc, style):
    """Plies, flutes per ply and grades this factory offers for this kind of box."""
    rc = full_rate_card(rc) if "operations" not in rc else rc
    plies = [p for p in PLIES if board_flutes(rc, style, p)]
    grades = grades_offered(rc)
    colours = [c for c in rc["capability"].get("board_colours") or ["kraft", "white"] if c in ("kraft", "white")]
    return {"plies": plies, "flutes": {p: board_flutes(rc, style, p) for p in plies}, "grades": grades,
            "colours": colours or ["kraft"]}


def factory_flutes(rc, style):
    """Every flute the factory runs, per ply, for its own Quote a job: the ones usual for this kind of box first, then
    the rest it ticked (a C-flute mailer is unusual, but the factory can still quote one). {ply: [flute, ...]}"""
    rc = full_rate_card(rc) if "operations" not in rc else rc
    usual = {p: board_flutes(rc, style, p) for p in PLIES}
    combos = flute_combos(rc)
    out = {}
    for p in PLIES:
        if combos is not None:
            more = [COMBO_SPEC[c][1] for c in combos if c in COMBO_SPEC and COMBO_SPEC[c][0] == p]
        else:
            more = _board_flutes_old(rc, "shipping", p)
        fl = list(dict.fromkeys(usual[p] + [f for f in more if f in FLUTES_FOR_PLY.get(p, ())]))
        if fl:
            out[p] = fl
    return out


EXTRA_NAMES = {"spot_uv": "Spot UV", "raised_uv": "Raised UV", "foil": "Hot foil", "cold_foil": "Cold foil",
               "emboss": "Emboss", "deboss": "Deboss", "metallic_ink": "Metallic ink", "metallic_paper": "Metallic paper",
               "textured": "Textured effects"}


def extra_name(x):
    return EXTRA_NAMES.get(x) or str(x).replace("_", " ").capitalize()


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
    return _folded_designs(rc) + rigid_designs(rc)


def _folded_designs(rc):
    """Corrugated and mono carton codes made (rigid ones come from rigid_designs)."""
    by = rc["capability"].get("designs_by_material")
    folded = lambda c: designs.get(c) and designs.materials_of(designs.get(c)) != ["rigid"]   # noqa: E731
    if isinstance(by, dict) and any(isinstance(v, list) for k, v in by.items() if k != "rigid"):   # each type's ticks
        seen = list(dict.fromkeys(c for k, v in by.items() if k != "rigid" and isinstance(v, list) for c in v))
        return [c for c in seen if folded(c)]
    own = rc["capability"].get("designs")
    if isinstance(own, list):
        return [c for c in own if folded(c)]
    ready = set(styles_ready(rc))
    return [c for c, d in designs.DESIGNS.items() if folded(c) and d["base"] in ready and design_needs(rc, d)[0]]


def match_die(s, rc, route):
    """A die the factory already holds that cuts this box on this route: same design, inside size within
    ±3 mm per side (length and width sorted), same flute or a board within 1 mm of its caliper."""
    code = s.get("design") or designs.BASE_CODE.get(s["style"])
    want = sorted(float(x) for x in s["inner_dims"][:2]) + [float(s["inner_dims"][2])]
    cal = board_caliper(s["ply"], s["flute"], rc)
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
    route = s.get("route") or "corrugated"
    carton = route == "card"
    if route not in routes_offered(rc):
        if route == "card":
            cannot.append("Does not make mono cartons")
        elif route == "corrugated":
            cannot.append("Does not make corrugated boxes")
        elif "offset" in cap["print_methods"]:     # no offset at all is named by the print check below
            cannot.append("Does not laminate onto flute")
    if route not in design_materials(s):
        cannot.append(f"Not made as {ROUTE_LABEL_BRAND[route].lower()}" + (f" ({name})" if d else ""))
    if carton and not carton_boards(rc):
        cannot.append("No carton board offered")
    if s["style"] not in cap["styles"]:
        cannot.append(f"Does not make this style ({name})")
    routes = cut_routes(s, rc, geo)
    if s["style"] in cap["styles"] and not routes:
        cannot.append("No cutting operation for this box" +
                      (" (cut-outs or perforation need a die or digital cutting)" if geo["cutouts"] or geo["perf_m"] else ""))
    if joint_ops_for(s) and not carton and not any(ops[j]["offered"] for j in joint_ops_for(s)):
        cannot.append({"crash_lock": "No lock-bottom gluing", "tuck_end": "No side-seam gluing",
                       "sleeve": "No side-seam gluing"}.get(s["style"], "No gluing, stitching or taping of box joints"))
    combos = flute_combos(rc)
    if not carton and s["ply"] not in cap["plies"]:   # plies and flutes: the form writes them out from the ticks
        cannot.append(f"Does not make {s['ply']}-ply board")
    if not carton and "reels" in board_sources(rc):
        for f in _flutes(s["ply"], s["flute"]):
            if f not in cap["flutes"]:
                cannot.append(f"No {f}-flute")
                break
    if not carton and combos is None and "reels" not in board_sources(rc) and s["ply"] in cap["plies"] \
            and s["flute"] not in SHEET_FLUTES.get(s["ply"], ()):         # bought sheets: only the flutes sold as sheets
        cannot.append(f"No {s['flute']}-flute")
    if not carton and combos is not None and not cannot and combo_key(s["ply"], s["flute"]) not in combos:
        cannot.append(f"Does not make {combo_key(s['ply'], s['flute'])} board")    # wall construction: only the ticks
    pm = s["print_method"]
    if pm != "none" and pm not in cap["print_methods"]:
        cannot.append({"flexo": "No flexo printing", "offset": "No offset / litho-lam printing",
                       "digital": "No digital printing", "screen": "No screen printing"}[pm])
    if (pm in ("flexo", "screen") or pm == "offset" and pm in cap["print_methods"]) and s["print_colours"] > cap["max_colours"]:
        cannot.append(f"Prints up to {cap['max_colours']} colours")
    if geo["cutouts"] and not ops["strip"]["offered"]:
        cannot.append("Does not strip cut-outs (windows, handles, vents)")
    if geo["window_m2"] and not ops["window_patch"]["offered"]:
        cannot.append("No window patching")
    if s["finish"] != "none" and s["finish"] not in cap["finishes"]:
        review.append(f"{s['finish'].replace('_', ' ').replace('lam', 'lamination')} not in your finishes")
    allowed = cap.get("designs")
    by = cap.get("designs_by_material")
    mat_list = by.get(design_material(route)) if isinstance(by, dict) else None
    if isinstance(mat_list, list):                   # ticked per box type: only where it is ticked
        if d and d["code"] not in mat_list:
            ticked = isinstance(allowed, list) and d["code"] in allowed or any(
                isinstance(v, list) and d["code"] in v for v in by.values())
            cannot.append(f"Does not make this design as {MATERIAL_LABEL[design_material(route)].lower()} ({name})"
                          if ticked else f"Does not make this design ({name})")
    elif isinstance(allowed, list) and d and d["code"] not in allowed:
        cannot.append(f"Does not make this design ({name})")
    rules = rc["commercial"]["review_rules"]
    if s["quantity"] < cap["min_qty"] and rules.get("below_moq", True):
        review.append(f"Below your MOQ of {cap['min_qty']:,}")
    cmoq = (rc.get("carton") or {}).get("min_qty") or 0
    if carton and s["quantity"] < cmoq and s["quantity"] >= cap["min_qty"] and rules.get("below_moq", True):
        review.append(f"Below your carton MOQ of {cmoq:,}")
    for x in s["extras"]:
        if x not in cap["extras"] or rules.get("extras", True):
            review.append(f"{extra_name(x)} requested")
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
    if geo["cutouts"] or geo["perf_m"] or geo.get("form") == "trays" or _card(s):
        # a slotter can't cut holes, perforate, trays or carton board
        routes = [r for r in routes if r != "slot_crease"]
    return routes


# ---------------------------------------------------------------- layout

def layout_options(s, rc, geo, route=None):
    """Every sensible way to lay the blank out on a sheet this factory can run."""
    cap = rc["capability"]
    bw, bh = geo["blank_mm"]
    if s["print_method"] == "offset" or _card(s):   # litho-lam top sheet, or carton board, on the press
        press = {"gap": _geo(rc, "press_gap_mm"), "trim": _geo(rc, "press_trim_mm"), "gripper": _geo(rc, "press_gripper_mm")}
        std = cap.get("press_sheets_in") or []
        out = []
        for w_in, h_in in std:                              # the factory buys standard sheet sizes
            w, h = w_in * 25.4, h_in * 25.4
            if any(a > b + 1 for a, b in zip(sorted((w, h)), sorted(cap["press_max_mm"]))):
                continue
            for lay in dieline.layouts(bw, bh, w, h, w, h, **press):
                lay["standard_sheet_in"] = [w_in, h_in]
                out.append(lay)
        if out:
            return out
        return dieline.layouts(bw, bh, *cap["press_max_mm"], *cap["press_min_mm"], **press)
    return dieline.layouts(bw, bh, *cap["max_sheet_mm"], gap=_geo(rc, "sheet_gap_mm"), trim=_geo(rc, "sheet_trim_mm"))


def choose_plan(s, rc, geo, board, q=None):
    """Cheapest (cutting route, board source, sheet layout) at quantity q (default: the ordered one), tooling
    included. Returns the best plan and the best price for each cutting route, for the explanation."""
    q, best, per_route = q or s["quantity"], None, {}
    for route in cut_routes(s, rc, geo):
        lays = layout_options(s, rc, geo)
        held = match_die(s, rc, route) if route in ("die_cut", "rotary_die") else None
        if held and held.get("ups"):                  # a die the factory holds: lay the sheet out at its ups, so the
            fit = [l for l in lays if l["ups"] == int(held["ups"])]   # die is reused, not charged again (FIXES 3)
            lays = fit or lays                        # (more ups than the sheet takes: a new die after all)
        for src in (["carton"] if _card(s) else board_sources(rc)):
            for lay in lays:
                landed = _at_quantity(q, s, rc, geo, lay, board, route, src)["rank_per_box"]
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


FREIGHT_BASIS = "Ex-works. Freight at actuals, confirmed at dispatch"


FREIGHT_ON = False          # the factory workspace no longer asks for freight rates; saved ones are kept, not priced
REPEAT_DISCOUNT_ON = False  # nor for a reorder discount; a saved one is kept, not applied


def freight_for(rc, zone, sel):
    """Outward freight to the brand from the factory's zone rate (₹ per kg of boxes, or per box), or None when the
    zone is unknown (no pincode) or the factory left that zone blank (ex-works, freight at actuals)."""
    if not FREIGHT_ON:                                 # off (7 Dec 2026): every quote is ex-works, freight at actuals
        return None
    fr = (rc.get("commercial") or {}).get("freight")
    if not zone or not isinstance(fr, dict) or "mode" in fr:     # "mode": an early shape that was never priced
        return None
    rate = fr.get(zone)
    if rate is None or isinstance(rate, bool) or not isinstance(rate, (int, float)) or rate < 0:
        return None
    unit = fr.get("unit") if fr.get("unit") in FREIGHT_UNITS else "kg"
    amt = rate * (sel["weight_kg_total"] if unit == "kg" else sel["qty"])
    per = "kg" if unit == "kg" else "box"
    return {"inr": round(amt), "rate": rate, "unit": unit, "zone": zone,
            "basis": f"Freight {FREIGHT_ZONE_LABEL[zone]}: ₹{rate:g} per {per}, an estimate confirmed at dispatch"}


def sample_terms(rc):
    """Samples before the order: {inr, unit, days}, or None when the factory left the price blank (not offered).
    A typed 0 is a free sample."""
    cm = rc.get("commercial") or {}
    inr = cm.get("sample_inr")
    if inr is None or isinstance(inr, bool) or not isinstance(inr, (int, float)) or inr < 0:
        return None
    days = cm.get("sample_days")
    days = days if isinstance(days, (int, float)) and not isinstance(days, bool) and days >= 0 else None
    return {"inr": inr, "unit": cm.get("sample_unit") if cm.get("sample_unit") in SAMPLE_UNITS else "box", "days": days}


# ---------------------------------------------------------------- rigid (set-up) boxes (RIGID_SPEC §2–3)
# Greyboard pieces (guillotine-cut, priced by weight) wrapped in paper printed on the factory's offset press, wrapped
# and assembled by hand or on a machine line. Geometry: dielines/rigid.py. Rates: rate card "rigid"; capability:
# capability.rigid (thicknesses, wraps, closures, inserts, hand/machine) and capability.designs_by_material.rigid.

RIGID_DESIGNS = tuple(rigid_geo.DESIGNS)
WRAP_LABEL = {"art": "printed art paper", "kraft": "kraft paper", "texture": "textured paper", "velvet": "velvet"}
WRAP_PRINTABLE = {"art", "kraft"}                 # textured paper and velvet take foil (or emboss), not print
WRAP_UNITS = {"kg": "₹ per kg", "m2": "₹ per m²"}
RIGID_CLOSURES = ("none", "magnet", "ribbon")
RIGID_INSERTS = ("eva", "foam", "paperboard", "satin")
RIGID_MAKE = ("hand", "machine", "both")
RIGID_INSERT_OF = {"partition": "paperboard", "divider": "paperboard", "insert": "paperboard",   # brief inserts on a
                   "diecut_tray": "paperboard", "epe": "foam", "pulp": "foam", "honeycomb": "foam"}  # rigid box
RIGID_EXTRAS_OK_PLAIN = {"foil", "cold_foil", "emboss", "deboss"}     # what an unprintable wrap still takes
RIGID_BOARD_GAP_MM, RIGID_BOARD_TRIM_MM = 3, 5    # guillotine: kerf between pieces, trim on each sheet edge
RIGID_INSERT_BOARD = "1.5"                       # paperboard inserts are cut from 1.5 mm greyboard
RIGID_HOLDER_AREA = 1.6                          # paperboard holder ≈ 1.6 × floor area of board (as INSERT holder)
RIGID_SPLIT = ("greyboard", "wrap_paper", "hand_work", "closures")


def _gb_key(x):
    try:
        return f"{float(x):.1f}"
    except (TypeError, ValueError):
        return None


def _rigid_rc(rc):
    r = (rc or {}).get("rigid")
    return r if isinstance(r, dict) else DEFAULT_RATE_CARD["rigid"]


def _rigid_cap(rc):
    c = ((rc or {}).get("capability") or {}).get("rigid")
    return c if isinstance(c, dict) else DEFAULT_RATE_CARD["capability"]["rigid"]


def greyboards_offered(rc):
    """Greyboard thicknesses this factory stocks (keys like "2.0"), thinnest first: ticked in capability.rigid.greyboard
    and priced in rigid.greyboard."""
    rates = _rigid_rc(rc).get("greyboard") or {}
    have = {_gb_key(k): v for k, v in rates.items() if isinstance(v, dict) and _isnum(v.get("gsm")) and v["gsm"] > 0}
    want = [_gb_key(x) for x in (_rigid_cap(rc).get("greyboard") or [])]
    return sorted({k for k in want if k in have}, key=float)


def greyboard_rate(rc, key):
    rates = _rigid_rc(rc).get("greyboard") or {}
    for k, v in rates.items():
        if _gb_key(k) == key and isinstance(v, dict):
            return v
    return DEFAULT_RATE_CARD["rigid"]["greyboard"].get(key) or DEFAULT_RATE_CARD["rigid"]["greyboard"]["2.0"]


def wraps_offered(rc):
    rates = _rigid_rc(rc).get("wraps") or {}
    return [w for w in (_rigid_cap(rc).get("wraps") or []) if isinstance(rates.get(w), dict)]


def rigid_closures(rc):
    return [c for c in (_rigid_cap(rc).get("closures") or []) if c in RIGID_CLOSURES]


def rigid_inserts(rc):
    return [c for c in (_rigid_cap(rc).get("inserts") or []) if c in RIGID_INSERTS]


def rigid_make(rc):
    m = _rigid_cap(rc).get("make")
    return m if m in RIGID_MAKE else "hand"


def rigid_designs(rc):
    """Rigid designs this factory makes: capability.designs_by_material.rigid, or (missing) every rigid design. Empty
    when it doesn't make rigid boxes."""
    if "rigid" not in materials_offered(rc):
        return []
    by = ((rc or {}).get("capability") or {}).get("designs_by_material")
    own = by.get("rigid") if isinstance(by, dict) else None
    allc = [c for c, d in designs.DESIGNS.items() if designs.materials_of(d) == ["rigid"]]
    return [c for c in own if c in allc] if isinstance(own, list) else allc


def rigid_greyboard_default(offered, dims):
    """Board by the longest side: up to 150 mm 1.5, up to 300 mm 2, up to 450 mm 2.5, else 3 (RIGID_SPEC §4); the
    nearest thickness the factory stocks (the thicker on a tie)."""
    m = max(dims or [0])
    want = 1.5 if m <= 150 else 2.0 if m <= 300 else 2.5 if m <= 450 else 3.0
    if not offered:
        return want
    return float(min(offered, key=lambda k: (abs(float(k) - want), -float(k))))


def rigid_closure_default(design):
    return {"R-BOOK": "magnet", "R-DRAW": "ribbon"}.get(design, "none")


def _norm_rigid(s, rc):
    """Rigid brief fields: greyboard_mm snapped to a thickness the factory stocks (default by size), wrap (default
    printed art), closure (default by design), insert as a rigid insert; print offset (flexo becomes offset)."""
    card = rc if rc is not None else DEFAULT_RATE_CARD
    s.update(material="rigid", backing=None, route="rigid", flute="none")
    s.pop("carton_board", None)
    s.pop("carton_gsm", None)
    if s["print_method"] == "flexo":                       # rigid wraps print offset; colours carry over
        s["print_method"] = "offset"
    offered = greyboards_offered(card)
    g = _gb_key(s.get("greyboard_mm"))
    if g is None or not rigid_geo.BOARD_MM[0] <= float(g) <= rigid_geo.BOARD_MM[1]:
        s["greyboard_mm"] = rigid_greyboard_default(offered, s["inner_dims"])
    elif offered and g not in offered:
        s["greyboard_mm"] = float(min(offered, key=lambda k: (abs(float(k) - float(g)), -float(k))))
    else:
        s["greyboard_mm"] = float(g)
    if s.get("wrap") not in WRAP_LABEL:
        w = wraps_offered(card)
        s["wrap"] = "art" if "art" in w or not w else w[0]
    if s.get("closure") not in RIGID_CLOSURES or s["closure"] == "magnet" and s.get("design") != "R-BOOK":
        s["closure"] = rigid_closure_default(s.get("design"))     # magnets sit in the book box's flap only
    s["insert"] = RIGID_INSERT_OF.get(s["insert"], s["insert"])


def rigid_geometry_for(s, rc=None):
    """dielines/rigid.py for a normalised rigid spec, with the factory's turn-in, lid clearance and board GSM."""
    r = _rigid_rc(rc)
    key = _gb_key(s.get("greyboard_mm")) or "2.0"
    gb = greyboard_rate(rc, key)
    wr = (r.get("wraps") or {}).get(s.get("wrap")) or {}
    d = s.get("design")
    closure = s.get("closure") if d == "R-BOOK" else None
    pull = "ribbon" if s.get("closure") == "ribbon" else "none"
    T = r.get("turn_in_mm") if _isnum(r.get("turn_in_mm")) else rigid_geo.TURN_IN
    c = r.get("lid_clear_mm") if _isnum(r.get("lid_clear_mm")) else rigid_geo.LID_CLEAR
    return rigid_geo.rigid_geometry(d, s["inner_dims"], float(key), turn_in_mm=T, lid_clear_mm=c,
                                    board_gsm=gb.get("gsm") if _isnum(gb.get("gsm")) and gb["gsm"] > 0 else None,
                                    wrap_gsm=wr.get("gsm") if _isnum(wr.get("gsm")) and wr["gsm"] > 0 else None,
                                    closure=closure, pull=pull)


def rigid_dieline(s, rc=None):
    """The rigid box drawn the way dieline.generate() returns a box (the wrap sheet: what the brand sees printed), with
    the board sheet, parts, fittings and totals under "rigid". geometry_for() returns this on the rigid route."""
    rg = rigid_geometry_for(s, rc)
    geo = dict(rg["dielines"]["wrap"])
    d = designs.get(s.get("design"))
    geo.update(design_label=d["name"] if d else rg["label"], inner_mm=rg["inner_mm"], outer_mm=rg["outer_mm"],
               rigid={"parts": rg["parts"], "fittings": rg["fittings"], "totals": rg["totals"],
                      "board": rg["dielines"]["board"], "greyboard_mm": rg["greyboard_mm"],
                      "turn_in_mm": rg["turn_in_mm"], "lid_clear_mm": rg["lid_clear_mm"]})
    return geo


def rigid_board(s, rc):
    """The greyboard and wrap of a rigid spec, in the shape board_build() returns (label, kg/m², ₹/m² ...)."""
    key = _gb_key(s.get("greyboard_mm")) or "2.0"
    gb = greyboard_rate(rc, key)
    gsm, per_kg = _num(gb.get("gsm")), _num(gb.get("per_kg"))
    wrap = s.get("wrap") or "art"
    wr = (_rigid_rc(rc).get("wraps") or {}).get(wrap) or {}
    return {"material": "rigid", "route": "rigid", "ply": None, "flute": "none", "strength": None,
            "greyboard_mm": float(key), "gsm": gsm, "per_kg": per_kg, "kg_m2": round(gsm / 1000, 4),
            "inr_m2": round(gsm / 1000 * per_kg, 3), "corr_kg_m2": 0.0, "corr_inr_m2": 0.0, "caliper_mm": float(key),
            "wrap": wrap, "wrap_label": WRAP_LABEL.get(wrap, wrap), "wrap_gsm": _num(wr.get("gsm")) or None,
            "layers": [{"role": f"Greyboard {float(key):g} mm", "gsm": gsm, "per_kg": per_kg, "corrugated": False}],
            "grade_label": f"{float(key):g} mm greyboard", "board_label": "Greyboard",
            "label": f"{float(key):g} mm greyboard, {WRAP_LABEL.get(wrap, wrap)} wrap"}


def check_rigid(s, rc, rg_err=None):
    """(cannot, review) for a rigid spec at this factory."""
    cap = rc["capability"]
    cannot, review = [], []
    d = designs.get(s.get("design"))
    name = d["name"].lower() if d else "rigid box"
    if "rigid" not in routes_offered(rc):
        cannot.append("Does not make rigid boxes")
    elif not d or s["design"] not in rigid_designs(rc):
        cannot.append(f"Does not make this rigid design ({name})")
    if rg_err:
        cannot.append(rg_err)
    gb = _gb_key(s["greyboard_mm"])
    if not greyboards_offered(rc):
        cannot.append("No greyboard thickness offered")
    elif gb not in greyboards_offered(rc):
        cannot.append(f"Does not stock {float(gb):g} mm greyboard")
    if s["wrap"] not in wraps_offered(rc):
        cannot.append(f"Does not wrap in {WRAP_LABEL.get(s['wrap'], s['wrap'])}")
    plain = s["wrap"] not in WRAP_PRINTABLE
    pm = s["print_method"]
    if pm != "none":
        if plain:
            cannot.append(f"{WRAP_LABEL[s['wrap']].capitalize()} isn't printed (foil or emboss instead)")
        elif pm not in cap["print_methods"]:
            cannot.append({"offset": "No offset printing", "digital": "No digital printing",
                           "screen": "No screen printing"}.get(pm, f"No {pm} printing"))
        elif pm in ("offset", "screen") and s["print_colours"] > cap["max_colours"]:
            cannot.append(f"Prints up to {cap['max_colours']} colours")
    if s["finish"] != "none":
        if plain:
            cannot.append(f"{WRAP_LABEL[s['wrap']].capitalize()} isn't laminated or varnished")
        elif s["finish"] not in cap["finishes"]:
            review.append(f"{s['finish'].replace('_', ' ').replace('lam', 'lamination')} not in your finishes")
    rules = rc["commercial"]["review_rules"]
    for x in s["extras"]:
        if plain and x not in RIGID_EXTRAS_OK_PLAIN:
            cannot.append(f"{extra_name(x)} isn't done on {WRAP_LABEL[s['wrap']]}")
        elif x not in cap["extras"] or rules.get("extras", True):
            review.append(f"{extra_name(x)} requested")
    cl = s["closure"]
    if cl in ("magnet", "ribbon") and cl not in rigid_closures(rc):
        cannot.append("Does not fit magnets" if cl == "magnet" else "Does not fit ribbons")
    ins = s["insert"]
    if ins != "none":
        if ins not in RIGID_INSERTS:
            cannot.append("Insert not made for rigid boxes")
        elif ins not in rigid_inserts(rc):
            cannot.append(f"Does not make {'EVA' if ins == 'eva' else ins} inserts for rigid boxes")
        elif rules.get("insert"):
            review.append("Insert requested")
    moq = _rigid_rc(rc).get("min_qty") or 0
    if s["quantity"] < moq and rules.get("below_moq", True):
        review.append(f"Below your rigid MOQ of {moq:,}")
    if s["design_status"] in ("repeat", "modified") and rules.get("repeat", True):
        review.append("Reorder: confirm you hold the wrap die and plates" if s["design_status"] == "repeat"
                      else "Modified design: check whether the existing wrap die can be reused")
    return cannot, review


def _rigid_layouts(s, rc, rg):
    """Board pieces on the greyboard sheet and wrap blanks on the press sheet, one layout per part (least sheet per
    piece; the sheet is cut to the layout, so offcuts go to smaller pieces). None in a slot when a piece doesn't fit."""
    r = _rigid_rc(rc)
    sw, sh = (r.get("board_sheet_mm") or DEFAULT_RATE_CARD["rigid"]["board_sheet_mm"])[:2]
    out = []
    for p in rg["parts"]:
        row = {"name": p["name"], "count": p["count"], "board": None, "wrap": None}
        if p.get("board_mm"):
            row["board"] = dieline.best_layout(p["board_mm"][0], p["board_mm"][1], sw, sh,
                                               gap=RIGID_BOARD_GAP_MM, trim=RIGID_BOARD_TRIM_MM) or False
        if p.get("wrap_mm"):
            lays = layout_options({"print_method": "offset"}, rc, {"blank_mm": p["wrap_mm"]})
            row["wrap"] = min(lays, key=lambda l: (round(l["m2_per_box"] * 100, 2), -l["ups"])) if lays else False
        out.append(row)
    return out


def _rigid_at_quantity(q, s, rc, rg, lays, make_choice=None):
    """One quantity of a rigid box: greyboard, wrap paper, print and finish, wrap die and cutting, hand work (or the
    machine line, the cheaper unless make_choice pins one), closures and inserts, then the shared economics."""
    r, m, pr, fn, ops, mk = _rigid_rc(rc), rc["materials"], rc["printing"], rc["finishing"], rc["operations"], rc["making"]
    hand_r, mach_r = r.get("hand") or {}, r.get("machine") or {}
    pm, cols = s["print_method"], s["print_colours"]
    repeat = s["design_status"] == "repeat"
    routing, one_time, cost = [], [], {}
    box, printing, finish, insert, other = 0.0, 0.0, 0.0, 0.0, 0.0
    tot = rg["totals"]

    def add(key, inr):
        cost[key] = cost.get(key, 0.0) + inr

    def op(name, machine, units, setup, run, note=""):
        speed, setup_h = SPEED[machine]
        routing.append({"op": name, "machine": machine, "units": units, "setup_inr": round(setup), "run_inr": round(run),
                        "hours": round(setup_h + units / speed, 2), "note": note})

    def tool(key, label, inr):
        one_time.append({"key": key, "label": label + (" (existing, not charged)" if repeat else ""),
                         "inr": 0 if repeat else round(inr), "reused": repeat})

    # greyboard: each part's pieces on the board sheet, by weight, + board waste
    gb = rigid_board(s, rc)
    bwaste = 1 + _num(r.get("board_waste_pct")) / 100
    board_sheets, board_m2 = 0, 0.0
    for p, lay in zip(rg["parts"], lays):
        if lay["board"]:
            n = math.ceil(q * p["count"] / lay["board"]["ups"])
            board_sheets += n
            board_m2 += n * lay["board"]["sheet_m2"]
    board_kg = board_m2 * gb["kg_m2"]
    greyboard = board_kg * gb["per_kg"] * bwaste
    box += greyboard
    add("greyboard", greyboard)
    op("Cut greyboard", "guillotine", tot["board_pieces"] * q, 0, greyboard,
       f"{gb['grade_label']}, {board_sheets:,} sheets")

    # wrap: blanks on the press sheet (every wrap of the box ganged on one print job), paper, print, finish, die
    wpct = _num(r.get("wrap_waste_pct")) / 100
    w = m.get("wastage") or {}
    ss = (w.get("setup_sheets") or {}) if w.get("mode") != "flat" else {}
    net_sheets, net_area, big = 0.0, 0.0, None
    for p, lay in zip(rg["parts"], lays):
        if lay["wrap"]:
            n = q * p["count"] / lay["wrap"]["ups"]
            net_sheets += n
            net_area += n * lay["wrap"]["sheet_m2"]
            big = lay["wrap"] if big is None or lay["wrap"]["sheet_m2"] > big["sheet_m2"] else big
    setup_sheets = 0
    if pm in ("offset", "screen"):
        setup_sheets += _num(ss.get(pm + "_per_colour")) * cols
    elif pm == "digital":
        setup_sheets += _num(ss.get("digital"))
    if s["finish"] in ("gloss_lam", "matte_lam"):
        setup_sheets += _num(ss.get("lamination"))
    setup_sheets += _num(ss.get("die_cut"))
    setup_sheets = int(round(setup_sheets))
    psheets = math.ceil(net_sheets * (1 + wpct)) + setup_sheets if big else 0
    avg_m2 = net_area / net_sheets if net_sheets else 0.0
    parea = psheets * avg_m2
    wr = (r.get("wraps") or {}).get(s["wrap"]) or {}
    rate = _num(wr.get("rate"))
    paper = parea * (_num(wr.get("gsm")) / 1000 * rate if wr.get("unit") == "kg" else rate)
    liner = q * tot["liner_m2"] * _num((r.get("extras") or {}).get("liner_per_m2"))
    box += paper + liner
    add("wrap_paper", paper + liner)
    op("Wrap paper", "sheeter", psheets, 0, paper + liner,
       f"{WRAP_LABEL.get(s['wrap'], s['wrap'])}" + (f" + liner {tot['liner_m2']:.3f} m² a box" if liner else ""))
    if pm != "none" and big:
        pj = _print_job(pm, cols, 1, psheets, parea, big["sheet_m2"], pr)
        printing += pj["setup"] + pj["run"]
        if pj["plates"] is not None:
            tool("plates", pj["plate_label"], pj["plates"])
        op(pj["label"] + " wrap", pm, psheets, pj["setup"], pj["run"], pj["note"])
    for it in _finish_jobs(s, fn, psheets, parea, q * (1 + wpct), psheets, parea):
        finish += it["run"]
        if it["setup"]:
            finish += it["setup"]
        if it["tool"]:
            tool(*it["tool"])
        op(it["label"], it["machine"], it["units"], it["setup"], it["run"])
    # wrap dies: one one-up die per wrap blank (printed sheets are guillotined into blanks, then die-cut), the drawn
    # rule shared out by wrap area, at the die-cutting rates; the run is per blank
    dc = ops["die_cut"]
    wrap_parts = [(p, lay) for p, lay in zip(rg["parts"], lays) if lay["wrap"]]
    wdl = rg["dielines"]["wrap"]
    w_tot = sum(p["wrap_m2"] * p["count"] for p, _l in wrap_parts) or 1
    die = 0.0
    for p, _lay in wrap_parts:
        share = p["wrap_m2"] * p["count"] / w_tot
        die += dc["die_base"] + share * INCH * (wdl["cut_m"] * dc["cut_per_inch"] + wdl["crease_m"] * dc["crease_per_inch"])
    if wrap_parts:
        n = len(wrap_parts)
        tool("die", f"Wrap die{'s' if n > 1 else ''}, {n} blank{'s' if n > 1 else ''}, {wdl['rule_m'] * INCH:,.0f} in of rule",
             die)
        blanks = math.ceil(q * sum(p["count"] for p, _l in wrap_parts) * (1 + wpct))
        cut = n * dc["setup"] + blanks * dc["per_1000"] / 1000
        box += cut
        add("cutting", cut)
        op("Die-cut wraps", "diecut", blanks, n * dc["setup"], cut - n * dc["setup"], "one-up")

    # hand work: wrapping and corner staying per piece (or the machine line), board cutting, assembly
    d = designs.get(s["design"]) or {}
    factor = _num(((d.get("materials") or {}).get("rigid") or {}).get("assembly"))
    wrapped = [p for p in rg["parts"] if p["wrapped"]]
    bands = hand_r.get("wrap_per_shell") or {}
    wrap_hand = q * sum(_num(bands.get(p["wrap_band"])) * p["count"] for p in wrapped)
    stay = q * _num(hand_r.get("corner_stay_per_shell")) * sum(p["count"] for p in wrapped if p["kind"] == "shell")
    hand_total = wrap_hand + stay
    mach_total = _num(mach_r.get("setup")) + q * tot["wrapped_pieces"] * _num(mach_r.get("per_shell"))
    make = rigid_make(rc)
    use = make_choice or ("machine" if make == "machine" or make == "both" and mach_total < hand_total else "hand")
    shells = q * tot["wrapped_pieces"]
    if use == "machine":
        box += mach_total
        add("hand_work", mach_total)
        op("Wrap on the machine line", "rigid_machine", shells, _num(mach_r.get("setup")),
           mach_total - _num(mach_r.get("setup")), f"{tot['wrapped_pieces']} a box")
    else:
        box += hand_total
        add("hand_work", hand_total)
        op("Wrap by hand", "rigid_hand", shells, 0, hand_total,
           f"{tot['wrapped_pieces']} a box; size " + "/".join(p["wrap_band"] for p in wrapped))
    bcut = _num(hand_r.get("board_cut_setup")) + q * tot["board_pieces"] * _num(hand_r.get("board_cut_per_piece"))
    asm = q * _num(hand_r.get("assembly_per_box")) * factor
    box += bcut + asm
    add("hand_work", bcut + asm)
    routing[0]["setup_inr"] += round(_num(hand_r.get("board_cut_setup")))
    routing[0]["run_inr"] += round(bcut - _num(hand_r.get("board_cut_setup")))      # cutting labour, beside the board
    if asm:
        op("Assemble", "fitting", q, 0, asm, f"× {factor:g}")

    # closures and inserts
    ex, ins_r = r.get("extras") or {}, r.get("inserts") or {}
    clos = 0.0
    if s["closure"] == "magnet" and tot["magnet_pairs"]:
        clos += q * tot["magnet_pairs"] * _num(ex.get("magnet_pair"))
    elif s["closure"] == "ribbon":
        clos += q * _num(ex.get("ribbon"))
    L, W = sorted(s["inner_dims"][:2], reverse=True)
    floor = L * W / 1e6
    kind = s["insert"]
    if kind == "eva":
        insert += q * floor * _num(ins_r.get("eva_per_m2"))
    elif kind == "foam":
        insert += q * floor * _num(ins_r.get("foam_per_m2"))
    elif kind == "satin":
        insert += q * _num(ins_r.get("satin_per_box"))
    elif kind == "paperboard":
        ib = greyboard_rate(rc, RIGID_INSERT_BOARD)
        insert += q * floor * RIGID_HOLDER_AREA * _num(ib.get("gsm")) / 1000 * _num(ib.get("per_kg")) * bwaste
    insert += clos
    add("closures", insert)
    if clos:
        op("Fit " + ("magnets" if s["closure"] == "magnet" else "ribbon"), "fitting", q, 0, clos)
    if kind != "none" and kind in RIGID_INSERTS:
        op("Make inserts", "fitting", q, 0, insert - clos, {"eva": "EVA", "paperboard": "1.5 mm greyboard"}.get(kind, kind))
    box += q * mk["packing_per_box"]
    add("packing", q * mk["packing_per_box"])
    if mk["packing_per_box"]:
        op("Pack", "fitting", q, 0, q * mk["packing_per_box"])
    add("print", printing)
    add("finishing", finish)

    units = {"box": q, "sheet": psheets, "kg": board_kg, "m2": parea, "job": 1,
             "pct": (box + printing + finish + insert) / 100}
    other_rows = []
    for c in rc.get("other_charges") or []:
        if not isinstance(c, dict) or c.get("basis") not in units:
            continue
        amt = float(c.get("inr") or 0) * units[c["basis"]]
        if amt:
            other += amt
            other_rows.append({"key": "other", "label": str(c.get("name") or "Other").strip()[:40] or "Other", "inr": amt})
    lines, per_box, split, one_time_total = _economics(q, s, rc, [
        ("box", "Box (greyboard, wrap, hand work)", box), ("printing", "Printing", printing),
        ("finish", "Lamination and finish", finish), ("insert", "Closures and inserts", insert),
        ("other", "Other charges", other)], cost, other_rows, [])
    tooling = sum(o_["inr"] for o_ in one_time)       # never charged (founder, 8 Dec): the factory adds its die price
    weight = tot["greyboard_net_kg"] + tot.get("wrap_kg", 0.0)
    return {
        "qty": q, "sheets": psheets, "lines": lines, "per_box": per_box, "cost_split": split,
        # Die and plates are one-time and the same at any quantity: not in the price, not on any line (founder, 8 Dec).
        # The factory types its own die price when it quotes. rank_per_box still weighs them to pick the cutting route.
        "order_value": round(per_box * q), "one_time": [], "one_time_total": 0,
        "landed_per_box": per_box, "rank_per_box": round(per_box + tooling / q, 2), "tooling_est": one_time,
        "weight_kg_box": round(weight, 3), "weight_kg_total": round(weight * q, 1),
        "routing": routing, "machine_hours": round(sum(x["hours"] for x in routing), 1),
        "wastage": {"mode": "rigid", "setup_sheets": setup_sheets, "run_pct": round(wpct * 100, 2),
                    "board_pct": _num(r.get("board_waste_pct")), "net_sheets": math.ceil(net_sheets),
                    "text": f"Wrap wastage: {setup_sheets} set-up sheets + {wpct * 100:g}% running; "
                            f"board {_num(r.get('board_waste_pct')):g}% beyond the sheet fit", "detail": ""},
        "die_reuse": None,
        "rigid": {"make": use, "hand_inr": round(hand_total), "machine_inr": round(mach_total) if make != "hand" else None,
                  "board_sheets": board_sheets, "board_kg": round(board_kg, 2), "wrap_sheets": psheets,
                  "shells": shells},
    }


def _quote_rigid(s, rc, maker, breaks):
    """quote() on the rigid route: same output shape (breaks, selected, terms, explain), no cutting-route plan."""
    rg, err = None, None
    try:
        rg = rigid_geometry_for(s, rc)
    except ValueError as e:
        err = str(e)[:1].upper() + str(e)[1:]
    cannot, review = check_rigid(s, rc, err)
    geo = rigid_dieline(s, rc) if rg else None
    board = rigid_board(s, rc)
    out = {
        "maker": maker or {"name": rc["profile"].get("name") or "Your factory", "city": rc["profile"].get("city")},
        "spec": s, "geometry": geo, "board": board, "layout": None,
        "can_make": not cannot, "cannot": cannot, "review": review,
        "status_hint": "cannot" if cannot else ("needs_review" if review else "auto"),
    }
    if cannot:
        return out
    lays = _rigid_layouts(s, rc, rg)
    if any(l["board"] is False for l in lays):
        out.update(can_make=False, cannot=["A board piece is larger than your greyboard sheet"], status_hint="cannot")
        return out
    if any(l["wrap"] is False for l in lays):
        out.update(can_make=False, cannot=["Wrap is larger than your press sheet"], status_hint="cannot")
        return out
    big = max((l["wrap"] for l in lays if l["wrap"]), key=lambda l: l["sheet_m2"])
    out["layout"] = {**big, "parts": [{"name": l["name"], "count": l["count"],
                                      "board": {k: l["board"][k] for k in ("ups", "sheet_mm", "utilisation")} if l["board"] else None,
                                      "wrap": {k: l["wrap"][k] for k in ("ups", "sheet_mm", "utilisation")} if l["wrap"] else None}
                                     for l in lays]}
    q_main = s["quantity"]
    br = breaks or s.get("quantity_breaks") or default_breaks(q_main)
    br = sorted(set([q_main] + [int(b) for b in br if b]))
    out["breaks"] = [_rigid_at_quantity(q, s, rc, rg, lays) for q in br]
    sel = out["selected"] = next(b for b in out["breaks"] if b["qty"] == q_main)
    make = rigid_make(rc)
    out["route"] = "rigid_" + sel["rigid"]["make"]
    out["board_source"] = "greyboard"
    opts = [sel] if make != "both" else [_rigid_at_quantity(q_main, s, rc, rg, lays, c) for c in ("hand", "machine")]
    out["route_options"] = sorted(({"route": "rigid_" + o["rigid"]["make"], "label": ROUTE_LABEL["rigid_" + o["rigid"]["make"]],
                                    "landed_per_box": o["landed_per_box"]} for o in opts), key=lambda x: x["landed_per_box"])
    out["routing"] = sel["routing"]
    new_die = s["design_status"] != "repeat"
    lead_days = int(_num(_rigid_rc(rc).get("lead_days"))) + (rc["commercial"]["lead"]["new_die"] if new_die else 0)
    _terms(out, s, rc, sel, lead_days)
    out["explain"] = _explain_rigid(s, rg, board, sel, rc, out["route_options"])
    if out["terms"].get("freight") is not None:
        out["explain"] = [f"{out['terms']['freight_basis']}: ₹{out['terms']['freight']:,} to this pincode."
                          if x.startswith("Prices are ex-works") else x for x in out["explain"]]
    return out


def _explain_rigid(s, rg, board, sel, rc, route_options):
    L, W, H = rg["inner_mm"]
    tot, rr = rg["totals"], sel["rigid"]
    others = [f"{o['label']} ₹{o['landed_per_box']:.2f}" for o in route_options if o["route"] != "rigid_" + rr["make"]]
    out = [
        f"Inside {L:.0f} × {W:.0f} × {H:.0f} mm → outside {rg['outer_mm'][0]:.0f} × {rg['outer_mm'][1]:.0f} × "
        f"{rg['outer_mm'][2]:.0f} mm ({rg['greyboard_mm']:g} mm greyboard).",
        f"{len(rg['parts'])} parts: " + ", ".join(f"{p['name'].lower()}" + (f" × {p['count']}" if p["count"] > 1 else "")
                                                  for p in rg["parts"])
        + f"; {tot['board_pieces']} board pieces, {tot['wrapped_pieces']} wrapped.",
        f"Greyboard: {tot['greyboard_m2']:.3f} m² a box ({tot['greyboard_kg'] * 1000:.0f} g), "
        f"{rr['board_sheets']:,} sheets for {sel['qty']:,} boxes.",
        f"Wrap: {board['wrap_label']}, {tot['wrap_m2']:.3f} m² a box, {rr['wrap_sheets']:,} press sheets. "
        + sel["wastage"]["text"] + ".",
        ("Hand-made" if rr["make"] == "hand" else "Wrapped on the machine line")
        + (f", the cheaper at {sel['qty']:,} boxes ({'; '.join(others)})." if others else "."),
        (f"Margin {margin_for(rc['commercial'], s['quantity']):g}% at {s['quantity']:,} boxes (by quantity)"
         if rc["commercial"].get("margin_by_qty") else f"Margin {rc['commercial']['margin_pct']}%") + ".",
        "Prices are ex-works; freight at actuals, confirmed at dispatch. Ships in an outer carton by courier.",
    ]
    return out

# ---------------------------------------------------------------- main


def quote(spec, rate_card, maker=None, breaks=None):
    """Price a spec with a rate card. Returns the itemised quote (dict)."""
    rc = full_rate_card(rate_card)
    s = norm_spec(spec, rc)
    if s["route"] == "rigid":                          # its own engine: greyboard pieces, wraps, hand work
        return _quote_rigid(s, rc, maker, breaks)
    geo = geometry_for(s, rc)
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
    fr = _terms(out, s, rc, sel, lead_days)
    out["explain"] = _explain(s, geo, layout, board, sel, rc, route, src, out["route_options"])
    if fr:                                             # the factory's zone rate replaces "freight at actuals"
        out["explain"] = [f"{fr['basis']}: ₹{fr['inr']:,} to this pincode." if x.startswith("Prices are ex-works")
                          else x for x in out["explain"]]
    return out


def _terms(out, s, rc, sel, lead_days):
    """out["terms"]: GST, validity, payment, lead time, freight to the brief's pincode (or ex-works), totals and the
    sample offer. Returns the freight dict (None: ex-works). Shared by every route."""
    zone = freight_zone(rc["profile"].get("pincode"), rc["profile"].get("city"), s.get("pincode"), s.get("city"))
    gst = rc["commercial"]["gst_pct"]
    fr = freight_for(rc, zone, sel)                    # None: ex-works, freight at actuals (no rate, or no pincode)
    order = sel["order_value"] + sel["one_time_total"] + (fr["inr"] if fr else 0)
    out["terms"] = {
        "gst_pct": gst, "validity_days": rc["commercial"]["validity_days"],
        "payment": rc["commercial"]["payment"], "lead_days": lead_days,
        "freight_zone": zone, "freight": fr["inr"] if fr else None,
        "freight_basis": fr["basis"] if fr else FREIGHT_BASIS,
        "tooling": rc["commercial"]["tooling"],
        "total_before_gst": round(order), "gst": round(order * gst / 100), "total_with_gst": round(order * (1 + gst / 100)),
    }
    if fr:
        out["terms"].update(freight_rate=fr["rate"], freight_unit=fr["unit"])
    smp = sample_terms(rc)
    if smp:
        out["terms"]["sample"] = smp
    return fr


def ways(spec, rate_card, k=3):
    """Ways this factory can make the box (material + backing, i.e. engine route), each priced, cheapest first:
    [{route, material, backing, label, landed_per_box, per_box}] (+ design: the rigid twin a folded design becomes on
    the rigid route). Rules and the factory's rates only."""
    rc = full_rate_card(rate_card)
    base = norm_spec(spec, rc)
    allowed = design_materials(base)
    out = []
    for route in routes_offered(rc):
        twin = route == "rigid" and route not in allowed and designs.rigid_twin(base.get("design"))
        if route not in allowed and not twin:      # rigid: a folded design is priced through its rigid twin
            continue
        mat, bk = MATERIAL_OF[route]
        sp = {**spec, "material": mat, "backing": bk}
        if route == "corrugated" and base["print_method"] == "offset":     # full colour on plain board
            prints = rc["capability"]["print_methods"]
            sp["print_method"] = "digital" if "digital" in prints else "flexo"
        q = quote(sp, rc, breaks=[base["quantity"]])
        if q["can_make"]:
            out.append({"route": route, "material": mat, "backing": bk, "label": ROUTE_LABEL_BRAND[route],
                        "landed_per_box": q["selected"]["landed_per_box"], "per_box": q["selected"]["per_box"],
                        **({"design": q["spec"]["design"]} if twin else {})})
    return sorted(out, key=lambda w: w["landed_per_box"])[:k]


COMPLEX_RULE_M2 = 26       # metres of rule per m² of blank above which a die counts as complex
WASTE_LABEL = {"slot_crease": "slotter", "die_cut": "flat die", "rotary_die": "rotary die",
               "digital_cut": "digital cutting", "flexo": "flexo", "offset": "offset", "digital": "digital print",
               "lamination": "lamination", "screen": "screen print"}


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
    if pm in ("flexo", "offset", "screen"):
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


def startup_m2(rc, layout):
    """Board (m²) the corrugator runs while it comes up to speed: metres per order × the sheet's width (its shorter
    side, a conservative web width). Per-job wastage only: a flat % already covers it."""
    m = rc["materials"]
    if (m.get("wastage") or {}).get("mode") == "flat":
        return 0.0
    metres = _num(m.get("startup_m"))
    return metres * min(layout["sheet_mm"]) / 1000 if metres > 0 else 0.0


def courier_slab(outer_mm, packed_g, inner_mm=None, fits_mm=None, max_trim_mm=10):
    """What a courier bills: the larger of the packed weight and the volume weight (L×W×H cm ÷ divisor), rounded
    UP to the next slab (0.57 kg bills 1 kg). A trim hint when a few mm off one side drops a slab and the inside
    still clears fits_mm (the product, when known). Platform settings (COURIER), never a factory field."""
    if not outer_mm or len(outer_mm) < 3:
        return None
    div, slab = COURIER["divisor"], COURIER["slab_g"] / 1000
    o = [float(x) for x in outer_mm[:3]]
    kg = max(0.0, float(packed_g or 0)) / 1000
    vol = o[0] * o[1] * o[2] / 1000 / div
    bill = lambda v: max(slab, math.ceil(round(max(kg, v) / slab, 6)) * slab)
    out = {"kg": round(bill(vol), 2), "volume_kg": round(vol, 2), "packed_kg": round(kg, 2),
           "by": "volume" if vol > kg else "weight", "divisor": div, "slab_kg": slab, "trim": None}
    target = out["kg"] - slab
    if vol > kg and target >= max(slab, kg) - 1e-9:
        best = None
        for i in range(3):                       # the side that needs the fewest mm off
            rest = vol / o[i]
            mm = math.ceil(o[i] - target / rest - 1e-9) if rest else None
            if mm is None or mm < 1 or mm > max_trim_mm:
                continue
            if inner_mm and fits_mm:                     # the trimmed inside must still clear the product
                cut = [float(x) - (mm if j == i else 0) for j, x in enumerate(inner_mm[:3])]
                if any(a < b for a, b in zip(sorted(cut), sorted(float(x) for x in fits_mm[:3]))):
                    continue
            if best is None or mm < best["mm"]:
                best = {"mm": mm, "side": ("length", "width", "height")[i], "index": i, "kg": round(target, 2)}
        out["trim"] = best
    return out


def courier_for(spec, rate_card=None, product_g=None, fits_mm=None):
    """The courier slab of a brief's box: its real outside (this factory's board thickness, or the default card's)
    and the box's own weight plus the product's when known (box path: 'bills at least')."""
    try:
        rc = full_rate_card(rate_card)
        s = norm_spec(spec, rc)
        geo = geometry_for(s, rc)
        box_g = geo["net_m2"] * board_build(s, rc)["kg_m2"] * 1000
    except Exception:
        return None
    out = courier_slab(geo["outer_mm"], box_g + float(product_g or 0), s["inner_dims"], fits_mm)
    if out:
        out.update(box_g=round(box_g), product_known=product_g is not None, outer_mm=geo["outer_mm"])
    return out


def _at_quantity(q, s, rc, geo, layout, board, route, src):
    m, mk, pr, fn, cm, ops = (rc["materials"], rc["making"], rc["printing"], rc["finishing"], rc["commercial"],
                              rc["operations"])
    ups, sheet_m2 = layout["ups"], layout["sheet_m2"]
    wp = wastage_plan(s, rc, geo, route)
    waste = wp["run_pct"] / 100
    sheets = math.ceil(q / ups * (1 + waste)) + wp["setup_sheets"]
    ws = {p_["key"]: p_["sheets"] for p_ in wp["parts"]}
    area = sheets * sheet_m2
    board_kg = area * board["kg_m2"]                  # board through the cutting machine, wastage included
    pw = m.get("print_wastage_pct")                   # print and finishing runs: their own running %, or the board's sheets
    if pw is None:
        psheets = sheets
    else:
        psheets = math.ceil(q / ups * (1 + pw / 100)) + sum(ws.get(k_, 0) for k_ in ("flexo", "offset", "digital", "lamination",
                                                                                    "screen"))
    parea = psheets * sheet_m2
    pm, cols = s["print_method"], s["print_colours"]
    sides = 2 if s["print_sides"] == "both" and pm != "none" else 1
    repeat = s["design_status"] == "repeat"
    carton = _card(s)
    by_weight = rc["method"] == "weight" and not carton
    routing, one_time = [], []
    box, printing, finish, feats, insert, other = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
    cost = {}                                         # cost split before margin: paper, corrugation, cutting, ...

    def add(key, inr):
        cost[key] = cost.get(key, 0.0) + inr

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
        held = None                                   # (choose_plan lays the sheet out at the die's ups when it can)

    def tool(key, label, inr, existing=None):
        if existing:
            one_time.append({"key": key, "label": f"{label} (existing die {existing['id']}, not charged)", "inr": 0,
                             "reused": True, "existing": True, "die_id": existing["id"]})
            return
        one_time.append({"key": key, "label": label + (" (existing, not charged)" if repeat else ""),
                         "inr": 0 if repeat else round(inr), "reused": repeat})

    # board: made from paper reels, or bought as sheets
    if carton:                        # carton board sheets, bought by the kg (wastage included)
        material = area * board["inr_m2"]
        box += material
        add("carton_board", material)
        op("Carton board sheets", "sheeter", sheets, 0, material, board["label"])
    elif by_weight:                   # selling ₹/kg of the finished box covers board, making and margin
        # the whole blank rectangle goes through the factory (trim-outs included); the box weight shown stays net
        bw_ = q * geo["blank_m2"] * board["kg_m2"] * rc["selling_rate_per_kg"] / (1 + margin_for(cm, q) / 100)
        box += bw_
        add("weight", bw_)
        op("Board", "corrugator", sheets, 0, 0, "priced by weight")
    elif src == "sheets":
        material = area * sheet_board_rate(s, rc, board)
        if pm == "offset":                                       # printed top sheet on bought board
            material += area * m["top_sheet_gsm"] / 1000 * m["top_sheet_per_kg"]
        box += material
        add("bought", material)
        op("Buy corrugated sheets", "corrugator", sheets, 0, material, board["label"])
    else:
        trim = 1 + m.get("trim_pct", 0) / 100
        startup = startup_m2(rc, layout)              # corrugator start-up board, once per order (per-job wastage)
        area_r = area + startup
        material = area_r * board["inr_m2"] * trim
        starch = area_r * sum(l_["gsm"] / 1000 * l_["per_kg"] for l_ in board["layers"] if l_["role"] == "Starch") * trim
        corr = area_r * board["corr_kg_m2"] * mk["corrugation_per_kg"] * trim
        box += material + corr
        add("paper", material - starch)
        add("starch", starch)
        add("corrugation", corr)
        op("Paper and corrugation", "corrugator", sheets, 0, material + corr, board["label"]      # every rupee shows a line
           + (f" · start-up {_num(m.get('startup_m')):g} m" if startup else ""))
    if pm == "offset" and not carton:
        box += area * mk["pasting_per_m2"]
        add("pasting", area * mk["pasting_per_m2"])

    # printing
    if pm == "flexo":
        # a slotted box is printed on the printer-slotter one blank at a time (8 Dec): the corrugator sheet is cut
        # into blanks first, so passes are blanks and the plate is one blank's; die-cut boxes print the whole sheet
        one = route == "slot_crease"
        print_area_cm2 = geo["net_m2"] * 1e4 * COVERAGE.get(s["coverage"], 0.3) * (1 if one else ups)
        fpass = psheets * ups if one else psheets
        mr = cols * sides * pr["flexo_makeready"]
        run = fpass * cols * sides * pr["flexo_per_1000"] / 1000
        printing += mr + run
        tool("plates", f"Flexo plates, {cols} colour{'s' if cols > 1 else ''}" + (" × 2 sides" if sides == 2 else ""),
             cols * sides * print_area_cm2 * pr["flexo_plate_per_cm2"])
        op("Flexo print", "flexo", fpass * sides, mr, run, f"{cols} colour", "flexo")
    elif pm in ("offset", "screen", "digital"):
        pj = _print_job(pm, cols, sides, psheets, parea, sheet_m2, pr)
        printing += pj["setup"] + pj["run"]
        if pj["plates"] is not None:
            tool("plates", pj["plate_label"], pj["plates"])
        if pm == "offset" and not carton:
            op("Offset print top sheet", "offset", psheets * sides, pj["setup"], pj["run"], pj["note"], "offset")
            op("Litho-laminate to flute", "litholam", sheets, 0, area * mk["pasting_per_m2"])
        else:
            op(pj["label"], pm, psheets * sides, pj["setup"], pj["run"], pj["note"], pm)

    # surface finish
    f = s["finish"]
    fw = m.get("finish_wastage_pct")                   # finishing: its own running %, or blank: the print sheets
    fsheets = psheets if fw is None else math.ceil(q / ups * (1 + fw / 100)) + ws.get("lamination", 0)
    farea = parea if fw is None else fsheets * sheet_m2
    lw = m.get("lamination_wastage_pct")               # lamination: its own running %, or blank: the finishing sheets
    lsheets = fsheets if lw is None else math.ceil(q / ups * (1 + lw / 100)) + ws.get("lamination", 0)
    larea = farea if lw is None else lsheets * sheet_m2
    for it in _finish_jobs(s, fn, fsheets, farea, fsheets * ups, lsheets, larea):
        finish += it["run"]
        if it["setup"]:                                # a set-up per job, not a tool kept for reorders
            finish += it["setup"]
        if it["tool"]:
            tool(*it["tool"])
        op(it["label"], it["machine"], it["units"], it["setup"], it["run"], "", it["waste_key"])
    if "metallic_paper" in s["extras"]:                # metallic top paper: a premium per m² of sheet or per kg of it
        top_kg_m2 = (board["layers"][0]["gsm"] if board.get("layers") else 0) / 1000
        mp = parea * _num(fn.get("metallic_paper_premium")) * (top_kg_m2 if fn.get("metallic_paper_unit") == "kg" else 1)
        finish += mp
        op("Metallic paper", "sheeter", psheets, 0, mp)

    # cutting: the chosen route
    rule_in = {k: geo[k + "_m"] * INCH for k in ("cut", "crease", "perf")}
    o = ops[route]
    basis = o.get("basis")                             # per sheets or per kg; None (saved before the choice) = both
    per_kg = 0 if basis == "sheets" else board_kg * (o.get("per_kg") or 0)
    cut_sheets = 0 if basis == "kg" else sheets                  # sheets the per-sheet rate charges
    if route == "slot_crease":                         # the slotter takes one box blank at a time (8 Dec: was
        blanks = sheets * ups                          # charged per corrugator sheet, 10 blanks a sheet = 1 pass)
        run = o["setup"] + (0 if basis == "kg" else blanks) * o["per_1000"] / 1000 + per_kg
        op("Slot and crease", "slotter", blanks, o["setup"], run - o["setup"], f"{ups} blanks a sheet" if ups > 1 else "", route)
    elif route == "die_cut":
        die = o["die_base"] + ups * (rule_in["cut"] * o["cut_per_inch"] + rule_in["crease"] * o["crease_per_inch"]
                                     + rule_in["perf"] * o["perf_per_inch"])
        cd = (rc.get("carton") or {}).get("die") if carton else None      # the carton line's own die rates, if set
        if isinstance(cd, dict) and (cd.get("base") is not None or cd.get("rule_per_inch") is not None):
            rule = (ups * sum(rule_in.values()) * _num(cd["rule_per_inch"]) if cd.get("rule_per_inch") is not None
                    else die - o["die_base"])
            die = (_num(cd["base"]) if cd.get("base") is not None else o["die_base"]) + rule
        tool("die", f"Cutting die, {sum(rule_in.values()) * ups:,.0f} in of rule", die, held)
        run = o["setup"] + cut_sheets * o["per_1000"] / 1000 + per_kg
        op("Die-cut and crease", "diecut", sheets, o["setup"], run - o["setup"], f"{ups} up", route)
    elif route == "rotary_die":
        die = o["die_base"] + ups * sum(rule_in.values()) * o["rule_per_inch"]
        tool("die", f"Rotary die, {sum(rule_in.values()) * ups:,.0f} in of rule", die, held)
        run = o["setup"] + cut_sheets * o["per_1000"] / 1000 + per_kg
        op("Rotary die-cut", "rotary", sheets, o["setup"], run - o["setup"], f"{ups} up", route)
    else:                                                        # digital cutting table, no die
        run = o["setup"] + cut_sheets * o["per_sheet"] + per_kg
        op("Digital cutting", "plotter", sheets, o["setup"], run - o["setup"], "no die", route)
    if not by_weight:
        box += run
        add("cutting", run)

    # joints
    joint_ops = [j for j in joint_ops_for(s) if ops[j]["offered"]]
    if carton and joint_ops_for(s):                  # the carton line's folder-gluer: set-up + run (+ crash-lock bottom)
        fg = (rc.get("carton") or {}).get("folder_gluer") or {}
        lock = "lock_bottom" in joint_ops_for(s)
        pieces = max(1, int(geo.get("pieces") or 1))
        jc = (fg.get("setup") or 0) + q * pieces * ((fg.get("per_1000") or 0) + (fg.get("lock_per_1000") or 0 if lock else 0)) / 1000
        hand = (rc.get("carton") or {}).get("hand_glue_per_box")
        hc = q * pieces * _num(hand) if hand is not None and not lock else None    # crash-lock: always the machine
        if hc is not None and hc < jc:                 # hand gluing the side seam is cheaper at this quantity
            box += hc
            add("joining", hc)
            op("Hand gluing, side seam", "hand_glue", q * pieces, 0, hc)
        else:
            box += jc
            add("joining", jc)
            op("Folder-gluer" + (", crash-lock bottom" if lock else ""), "folder_gluer", q * pieces, fg.get("setup") or 0,
               jc - (fg.get("setup") or 0))           # Run without the set-up: the two columns add up to the cost
        joint_ops = []
    elif carton:
        joint_ops = []
    if joint_ops:
        j = min(joint_ops, key=lambda k: ops[k]["per_box"])
        jc = q * ops[j]["per_box"] * (1 if j == "lock_bottom" else geo["joints"])
        if not by_weight:
            box += jc
            add("joining", jc)
        op(OP_LABEL[j], {"side_glue": "glue", "stitch": "stitch", "tape_joint": "tape", "lock_bottom": "lockbottom"}[j],
           q, 0, jc)
    if not by_weight:
        box += q * mk["packing_per_box"]
        add("packing", q * mk["packing_per_box"])
        if mk["packing_per_box"]:
            op("Pack", "fitting", q, 0, q * mk["packing_per_box"])
    add("print", printing)
    add("finishing", finish)

    # cut-outs and windows
    if geo["cutouts"]:
        st = q * geo["cutouts"] * ops["strip"]["per_1000"] / 1000
        if s.get("features"):
            feats += st
        else:                                       # the design's own die-cut waste, not a cut-out the brand asked
            box += st                               # for: part of the box, never "Cut-outs and window" (QA 12)
            add("cutting", st)                      # a cost-split key: an unknown one fell into the margin row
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
                ig = dieline.generate(designs.get(code)["base"], s["inner_dims"], s["flute"], caliper_for(rc, s["ply"], s["flute"]),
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
        if carton:
            ins_m2 = board["inr_m2"]
        elif src == "sheets":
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
    add("features", feats)
    add("insert", insert)

    # other charges: the factory's own misc lines, each per box, sheet, kg of board, m² of sheet or job
    units = {"box": q, "sheet": sheets, "kg": board_kg, "m2": area, "job": 1,
             "pct": (box + printing + finish + feats + insert) / 100}     # % of the job's cost before margin
    other_rows = []
    for c in rc.get("other_charges") or []:
        if not isinstance(c, dict) or c.get("basis") not in units:
            continue
        amt = float(c.get("inr") or 0) * units[c["basis"]]
        if amt:
            other += amt
            other_rows.append({"key": "other", "label": str(c.get("name") or "Other").strip()[:40] or "Other", "inr": amt})

    # economics
    lines, per_box, split, one_time_total = _economics(q, s, rc, [
        ("box", "Box (board, cutting, joining)", box), ("printing", "Printing", printing),
        ("finish", "Lamination and finish", finish), ("features", "Cut-outs and window", feats),
        ("insert", "Insert", insert), ("other", "Other charges", other)], cost, other_rows, [])
    tooling = sum(o_["inr"] for o_ in one_time)       # never charged (founder, 8 Dec): the factory adds its die price
    weight_box = geo["net_m2"] * board["kg_m2"]
    if routing:
        routing[0]["note"] = (routing[0]["note"] + " · " if routing[0]["note"] else "") + wp["text"]
    return {
        "qty": q, "sheets": sheets, "lines": lines, "per_box": per_box, "cost_split": split,
        **({"print_sheets": psheets} if psheets != sheets and (printing or finish) else {}),
        # Die and plates are one-time and the same at any quantity: not in the price, not on any line (founder, 8 Dec).
        # The factory types its own die price when it quotes. rank_per_box still weighs them to pick the cutting route.
        "order_value": round(per_box * q), "one_time": [], "one_time_total": 0,
        "landed_per_box": per_box, "rank_per_box": round(per_box + tooling / q, 2), "tooling_est": one_time,
        "weight_kg_box": round(weight_box, 3), "weight_kg_total": round(weight_box * q, 1),
        "routing": routing, "machine_hours": round(sum(r["hours"] for r in routing), 1),
        "wastage": {**wp, "net_sheets": math.ceil(q / ups)},
        "die_reuse": {"id": held["id"], "design": held.get("design"), "ups": held.get("ups")} if held else None,
    }


def _economics(q, s, rc, amounts, cost, other_rows, one_time):
    """Margin, calibration and repeat discount on each cost line, the minimum-job top-up and tooling (separate lines
    or spread), then the cost split. amounts: [(line key, label, ₹ before margin)]. Marks spread tooling `included`
    in one_time. Returns (lines, per_box, cost split, one-time total). Shared by every route."""
    cm, mk = rc["commercial"], rc["making"]
    margin = 1 + margin_for(cm, q) / 100
    calib = calib_factor(rc)
    disc = 1 - (cm.get("repeat_discount_pct", 0) / 100 if REPEAT_DISCOUNT_ON and s["design_status"] == "repeat" else 0)
    k = margin * calib * disc
    lines = [{"key": key, "label": label, "per_box": inr * k / q} for key, label, inr in amounts]
    lines = [l for l in lines if l["per_box"] > 0.0005]
    per_box = sum(l["per_box"] for l in lines)
    min_job = mk.get("min_job_value") or 0
    if per_box * q < min_job:
        top = (min_job - per_box * q) / q
        lines.append({"key": "min_job", "label": "Minimum job top-up", "per_box": top})
        per_box += top
    one_time_total = sum(o_["inr"] for o_ in one_time)
    if cm["tooling"] == "spread" and one_time_total:
        n_box = cm.get("tooling_spread_boxes") if cm.get("tooling_spread") == "boxes" else None
        n_box = n_box if isinstance(n_box, (int, float)) and not isinstance(n_box, bool) and n_box >= 1 else None
        tk = margin if cm.get("tooling_margin") else 1
        lines.append({"key": "tooling", "per_box": one_time_total * tk / (n_box or q),
                      "label": (f"Tooling spread over {n_box:,.0f} boxes" if n_box else "Tooling spread over the order")
                               + (", with margin" if tk != 1 else "")})
        one_time_total = 0
        for o_ in one_time:
            o_["included"] = True
    for l in lines:
        l["per_box"] = round(l["per_box"], 2)
    per_box = round(sum(l["per_box"] for l in lines), 2)
    split = cost_split(cost, other_rows, lines, q, "Margin" + (", calibration" if abs(calib - 1) > 1e-9 else "")
                       + (", less repeat discount" if disc != 1 else ""))
    return lines, per_box, split, one_time_total


SPOT_UV_SHARE = 0.3        # share of the sheet a spot UV screen covers
# finishing techniques priced per 1,000 boxes with a one-time block (kept on reorders) or a per-job set-up:
# extras key: (routing label, machine, block or set-up rate, run rate, one-time line label)
FINISH_EXTRAS = {
    "cold_foil": ("Cold foil", "foil", "cold_foil_block", "cold_foil_per_1000", "Cold foil plate"),
    "emboss": ("Embossing", "emboss", "emboss_block", "emboss_per_1000", "Emboss block"),
    "deboss": ("Debossing", "emboss", "deboss_block", "deboss_per_1000", "Deboss block"),
    "metallic_ink": ("Metallic ink", "metallic_ink", "metallic_ink_setup", "metallic_ink_per_1000", ""),
    "raised_uv": ("Raised UV", "spot_uv", "raised_uv_block", "raised_uv_per_1000", "Raised UV screen"),
    "textured": ("Textured effect", "emboss", "textured_block", "textured_per_1000", "Texture plate"),
}
EXTRAS = ("spot_uv", "foil", "cold_foil", "emboss", "deboss", "metallic_ink", "metallic_paper", "raised_uv", "textured")


def _print_job(pm, cols, sides, psheets, parea, sheet_m2, pr):
    """Offset, screen or digital print on psheets press sheets (parea m²): set-up, run and plates (offset only;
    None otherwise). Shared by every route that prints sheets (litho-lam, card, the rigid wrap). Flexo stays in
    _at_quantity: its plates are sized from the box's own print area."""
    if pm == "offset":
        per_m2 = pr.get("offset_plate_unit") == "m2"         # ₹ per m² of press sheet: a plate is the sheet's size
        return {"label": "Offset print", "setup": cols * sides * pr["offset_makeready"],
                "run": psheets * cols * sides * pr["offset_per_1000"] / 1000, "note": f"{cols} colour",
                "plates": cols * sides * pr["offset_plate"] * (sheet_m2 if per_m2 else 1),
                "plate_label": f"Offset plates, {cols} colour{'s' if cols > 1 else ''}" + (" × 2 sides" if sides == 2 else "")}
    if pm == "screen":                                 # set-up per colour (screens and ink), run per 1,000 impressions
        return {"label": "Screen print", "setup": cols * sides * _num(pr.get("screen_setup")),
                "run": psheets * cols * sides * _num(pr.get("screen_per_1000")) / 1000, "note": f"{cols} colour",
                "plates": None, "plate_label": None}
    return {"label": "Digital print", "setup": pr["digital_setup"], "run": parea * pr["digital_per_m2"] * sides,
            "note": "no plates", "plates": None, "plate_label": None}


def lam_rate_m2(fn, finish):
    """Lamination rate per m² of sheet, from the card's rate in its unit (per sq inch or per m²)."""
    r = _num(fn.get(finish + "_per_m2"))
    return r * SQIN_PER_M2 if fn.get("lam_unit", "m2") == "sqin" else r


def _finish_jobs(s, fn, psheets, parea, impressions, lsheets, larea):
    """Lamination or varnish, spot UV, foil and the finishing techniques of a spec, on psheets press sheets (parea m²);
    lamination on lsheets (larea m²); per-1,000 runs on `impressions` (boxes through the machine). Each item:
    {label, machine, units, setup (₹ per job, charged), run, tool (key, label, ₹) or None, waste_key}."""
    out, f = [], s["finish"]

    def job(label, machine, units, run, setup=0, tool=None, waste_key=None):
        out.append({"label": label, "machine": machine, "units": units, "setup": setup, "run": run, "tool": tool,
                    "waste_key": waste_key})
    if f in ("gloss_lam", "matte_lam"):
        job(("Gloss" if f == "gloss_lam" else "Matte") + " lamination", "laminate", lsheets, larea * lam_rate_m2(fn, f),
            waste_key="lamination")
    elif f == "varnish":
        job("Varnish", "varnish", psheets, parea * fn["varnish_per_m2"])
    if "spot_uv" in s["extras"]:
        job("Spot UV", "spot_uv", psheets, parea * SPOT_UV_SHARE * fn["spot_uv_per_m2"],
            tool=("spot_uv_block", "Spot UV screen", fn["spot_uv_block"]))
    if "foil" in s["extras"]:
        job("Foil stamping", "foil", psheets, impressions * fn["foil_per_1000"] / 1000,
            tool=("foil_block", "Foil block", fn["foil_block"]))
    for x, (label, machine, block_key, run_key, tool_label) in FINISH_EXTRAS.items():
        if x not in s["extras"]:
            continue
        run_ = impressions * _num(fn.get(run_key)) / 1000
        if block_key.endswith("_setup"):                # a set-up per job, not a tool kept for reorders
            job(label, machine, psheets, run_, setup=_num(fn.get(block_key)))
        else:
            job(label, machine, psheets, run_, tool=(block_key, tool_label, _num(fn.get(block_key))))
    return out

SPLIT_LABEL = {"greyboard": "Greyboard", "wrap_paper": "Wrap paper", "hand_work": "Hand work",
               "closures": "Closures and inserts", "carton_board": "Carton board", "paper": "Paper", "bought": "Board (bought sheets)", "weight": "Board, making and margin (by weight)",
               "starch": "Starch", "corrugation": "Corrugation", "pasting": "Litho-lam pasting", "cutting": "Cutting",
               "joining": "Joining", "packing": "Packing", "print": "Print", "finishing": "Finishing",
               "features": "Cut-outs and window", "insert": "Insert"}


def margin_for(cm, q):
    """The margin % at a quantity: the MOQ-wise slab with the largest minimum at or below q
    (commercial.margin_by_qty), else the single margin. No slabs = the single margin, as before."""
    best = None
    for sl in cm.get("margin_by_qty") or []:
        if isinstance(sl, dict) and _isnum(sl.get("min_qty")) and _isnum(sl.get("margin_pct")) and sl["min_qty"] <= q:
            if best is None or sl["min_qty"] >= best["min_qty"]:
                best = sl
    return best["margin_pct"] if best else cm["margin_pct"]


def cost_split(cost, other_rows, lines, q, margin_label="Margin"):
    """Per-box cost before margin (paper, corrugation, cutting, joining, packing, print, finishing and the rest),
    then margin, so a factory can line the model up with its own costing sheet. Rows sum to the price."""
    core = ("corrugation", "cutting", "joining", "packing", "print", "finishing")    # always shown, even at ₹0
    rows = [{"key": key, "label": SPLIT_LABEL[key], "per_box": round(cost.get(key, 0) / q, 2)}
            for key in SPLIT_LABEL if cost.get(key, 0) / q >= 0.005 or key in core and key in cost
            or key == "paper" and "corrugation" in cost]
    rows += [{"key": "other", "label": r["label"], "per_box": round(r["inr"] / q, 2)} for r in other_rows]
    scaled = sum(l["per_box"] for l in lines if l["key"] not in ("min_job", "tooling"))
    rows.append({"key": "margin", "label": margin_label,
                 "per_box": round(scaled - sum(r["per_box"] for r in rows), 2)})
    rows += [{"key": l["key"], "label": l["label"], "per_box": l["per_box"]} for l in lines if l["key"] in ("min_job", "tooling")]
    return rows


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
        + ("bought as corrugated sheets." if src == "sheets" else "carton board sheets." if src == "carton"
           else "made from paper reels."),
        f"Cutting: {ROUTE_LABEL[route]}, the cheapest this factory offers at {s['quantity']:,} boxes"
        + (f" (landed per box: {'; '.join(others)})." if others else "."),
        f"{sel['sheets']:,} sheets for {sel['qty']:,} boxes. {sel['wastage']['text']}"
        + (f" ({sel['wastage']['detail']})" if sel["wastage"].get("detail") else "")
        + f"; about {sel['machine_hours']} machine hours."
        + (f" Print and finishing run on {sel['print_sheets']:,} sheets ({rc['materials']['print_wastage_pct']:g}% running)."
           if sel.get("print_sheets") else ""),
        (f"Margin {margin_for(rc['commercial'], s['quantity']):g}% at {s['quantity']:,} boxes (by quantity)"
         if rc["commercial"].get("margin_by_qty") else f"Margin {rc['commercial']['margin_pct']}%")
        + (f", calibration × {calib_factor(rc):.2f}" if abs(calib_factor(rc) - 1) > 0.005 else "")
        + ".",
    ]
    if sel.get("die_reuse"):
        out.append(f"Uses your existing die {sel['die_reuse']['id']}: no die charge and no die-making days.")
    out.append("Prices are ex-works; freight at actuals, confirmed at dispatch.")
    if s["design_status"] == "repeat":
        out.append("Reorder of an existing design: die and plates are not charged again"
                   + (f"; {rc['commercial']['repeat_discount_pct']}% repeat discount." if REPEAT_DISCOUNT_ON and rc['commercial'].get('repeat_discount_pct') else "."))
    return out


CALIBRATION_ON = False   # the factory portal no longer offers calibration: a saved factor is kept but never applied


def calib_factor(rc):
    """The calibration factor prices use: 1 while calibration is off."""
    return float(rc["calibration"].get("factor") or 1.0) if CALIBRATION_ON else 1.0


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
    return {"ok": True, "model_per_box": model, "actual_per_box": actual_per_box, "factor": factor, "note": note,
            "cost_split": sel.get("cost_split")}

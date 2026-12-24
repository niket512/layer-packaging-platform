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
import json
import math
import re

import designs
import dieline
import quote_tree
from dielines import rigid as rigid_geo

MM_PER_IN = 25.4     # exact by definition. UNITS_MATRIX U1: the engine works in mm; inches only for what the trade buys or prices
INCH = 1000 / MM_PER_IN   # per inch (sheets bought "20 × 30 in", ₹/inch of die rule), never for a box size (UNITS_MATRIX F3: exact)

# ---------------------------------------------------------------- rate card

DEFAULT_RATE_CARD = {
    "qty_columns": [1, 1000, 5000, 10000],     # 13 Dec: the quantity breaks every "× Q" summary row uses (boxes)
    "profile": {"name": "", "city": "", "area": "", "pincode": "", "contact": "", "phone": "", "years": "", "gst": "",
                # information only (13 Dec, phase 5): the engine never reads these; Snaplogo uses them to match briefs
                "certifications": [],     # FSC, ISO 9001, food grade, pharma GMP, other
                "testing_lab": False,     # BS, BCT and GSM tested in-house
                "samples": []},           # plotter sample, printed sample, none
    "capability": {
        "styles": ["rsc", "hsc", "mailer", "tuck_end"],
        "plies": [3, 5],
        "flutes": ["E", "B", "C"],
        "flute_combos": None,             # wall construction: explicit flute combinations ticked (E, BC, ABC ...);
                                          # None = derived from plies + flutes by the old rule (old cards, same set)
        "print_methods": ["none", "flexo"],
        "print_methods_by_type": None,
        # 15 Dec (Factory matrix D1): what each box type finishes and fits, like printing. None = the one list (or yes/no) for every type
        "finishes_by_type": None, "extras_by_type": None, "pantone_by_type": None, "inserts_by_type": None,       # 15 Dec: the print methods each box type offers {"corrugated": [...], "carton": [...], "rigid": [...]}; None = print_methods for all
        "max_colours": 2,
        "pantone": None,                  # prints an exact brand colour (Pantone); None = not said, no review line
        "offset_on_board": False,         # 13 Dec: offset printed straight onto corrugated board (no top sheet); off = offset on corrugated is litho-lam
        "press_units": None,              # colour units on the offset press; more colours than this need a second pass
        "finishes": ["none"],
        "extras": [],
        "inserts": True,
        "board_colours": ["kraft", "white"],  # board colours offered (white = white-top liner)
        "outside_faces": None,            # 14 Dec: the papers a brief can have on the outside: kraft, golden, white_top, duplex_grey, duplex_white;
        "inside_faces": None,             # the inside: kraft, white_top, duplex_grey, duplex_white. None = worked out from the settings below (old cards)
        "white_inside": False,            # C2: offers a white inner liner ("brown outside, white inside"); the paper is
                                          # materials.inside_paper. False = brown inside only (today)
        "max_sheet_mm": [2000, 1400],     # largest corrugated sheet
        "diecut_max_mm": None,            # largest die-cut sheet if the die-cutter takes less than the corrugator; stored only
        "split_big_boxes": True,          # C12: a slotted box too long for the sheet is made in 2 (or 4) pieces
        "litholam_seam": False,           # C12: a litho-lam top sheet over the press may be 2 sheets with a seam
        "press_max_mm": [1016, 711],      # offset press, 28 x 40 in
        "press_min_mm": None,             # SHEETS_MATRIX S3 (16 Dec): blank = no smallest sheet (was a hidden 508 x 381)
        "press_sheets_mode": None,        # S6: "fixed" (the sizes bought) | "range" (any size between limits); None = fixed when sizes are saved
        "corr_sheets_mode": None,         # S6 for corrugated: None / "range" = cut to size between the corrugated sheet limits | "fixed"
        "corr_sheets_in": None,           # S6: corrugated sheet sizes bought, [[w, l] inches]
        "reel_choice": None,              # C2 (phase b): "rule" | "list" when corr_sheets_mode is "reels"
        "reel_plus_in": None, "reel_min_in": None, "reel_max_in": None,     # C2 rule: next whole inch + plus; min / max reel (blank: none)
        "reels_in": None,                 # C2 list: the reel widths stocked, [inches]
        "cutoff_min_mm": None, "cutoff_max_mm": None,                        # C3: the corrugator's shortest / longest cut-off (blank: none)
        "min_qty": 500,
        "monthly_capacity": 100000,
        "uses": ["courier", "retail", "gift", "bulk"],            # brand use cases served (spec usage keys)
        "categories": ["skincare", "food", "candles", "apparel", "electronics", "jewellery", "books",
                       "industrial", "pharma", "other"],
        "board_make": "auto",             # reels: auto (corrugator line, finished board in one pass) | single_facer
                                          # (2-ply off a single facer, liners pasted on a sheet pasting machine)
        "litholam_make": "machine",       # litho-lam pasting: machine (flute laminator) | hand; lead time only
        "materials": None,                # what it makes: corrugated | carton (mono carton) | rigid (soon); None = derived
                                          # (old cards): corrugated, plus carton (on flute) when it prints offset
        "carton_backings": None,          # mono carton made as: card (duplex/FBB, the carton line) and/or flute
                                          # (litho-lam: offset sheet pasted onto E/F flute); None = derived
        "designs": None,                  # catalogue codes made; None = derived from styles + operations (old cards)
        "designs_by_material": None,      # {corrugated: [...], carton: [...]}: codes ticked per box type; None = from
                                          # designs (old cards: that list split by what each design can be made in)
        "design_files": [],               # the factory's own design PDFs / images: {name, url, at, status}
        "rigid": {                        # rigid (set-up) boxes: read only when materials has "rigid" (RIGID_SPEC §2)
            "designs": None,              # rigid designs made (R-LID, R-LIDF, R-BOOK, R-DRAW, R-NECK, R-FOLD, R-HINGE, R-DOOR); None = all of them
            "greyboard": ["1.5", "2.0", "2.5"],      # greyboard thicknesses stocked (mm, keys of rigid.greyboard)
            "kappa": None,                           # 15 Dec (R1): kappa thicknesses stocked; None = those priced in rigid.kappa (as before)
            "linings": None,                         # 15 Dec (R2): inside linings offered, "paper" and/or "gold"; None = paper, and gold once its rate is set (as before)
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
        "kraft_shade_extra": {"golden": 0, "black": 0, "coloured": 0},   # 20 Dec (PINS_AND_PAPERS K1): black and coloured too   # extra ₹/kg over natural for a kraft shade, on the visible kraft liners
                                              # (top and inner) of a kraft board; middle liners and flute stay natural
        "kraft_shades": None,             # kraft shades stocked besides natural (always stocked); None = natural only
        "white_top_per_kg": 52,
        "white_top_by_bf": {},            # C3: white-top ₹/kg by BF ({bf: ₹}); a blank or missing row = white_top_per_kg
        "duplex_grey_by_bf": {},          # 14 Dec: grey-back duplex ₹/kg by BF ({bf: ₹}); a blank or missing row = the flat grey-back price
        "duplex_white_by_bf": {},         # the same for white-back duplex
        "duplex_grey_by_gsm": {},         # 17 Dec (TOP_PAPERS D2): grey-back duplex ₹/kg by GSM band ({lt250|250_350|gt350: ₹}); blank = the flat price
        "duplex_white_by_gsm": {},        # the same for white-back duplex
        "price_by": None,                 # 17 Dec (PRICE_BASIS S1): {white_top: one|bf, duplex_grey / duplex_white: one|gsm}; None = as before
        "duplex_grey_per_kg": None,       # 14 Dec: grey-back duplex ₹/kg; None = duplex_per_kg
        "duplex_per_kg": None,            # C3: duplex liner ₹/kg (grey back); None = top_sheet_per_kg, as before
        "duplex_back": "grey",            # C3: the duplex stocked: grey back | white back
        "duplex_white_back_per_kg": None,  # C3: white-back duplex ₹/kg; None = duplex_per_kg (then the top sheet price)
        "inside_paper": "white_top",      # C2: the white inner liner's paper when capability.white_inside: white_top | duplex
        "paper_bf_whole": None,           # C4: True = paper_bf is the factory's whole BF list (rows can be removed); None =
                                          # an old card: its rows merge over the old defaults 16/18/20/22/25, as before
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
        "takeup": {"E": 1.25, "B": 1.35, "C": 1.45, "A": 1.5, "F": 1.2, "G": 1.15},   # paper used per m² of flute, by flute
        "trim_pct": 3,                    # corrugator reel and side trim on board made from reels
        "startup_m": 0,                   # corrugator start-up, metres of board per order (reels, per-job wastage only)
        "rates_updated": "",              # date the paper prices were set (YYYY-MM-DD); flagged after 30 days
        "starch_gsm": 8,                  # per glue line
        "starch_per_kg": 30,              # ₹/kg of corrugating starch
        "top_sheet_gsm": 280,             # printed duplex/art top sheet for litho-lam
        "top_sheet_per_kg": 46,           # 16 Dec: no longer read (an on-flute carton's printed sheet is the brief's carton board)
        "wastage_pct": 5,                 # old cards: one flat %, used when wastage.mode is "flat"
        "scrap_per_kg": None,             # 15 Dec: what a scrap dealer pays for board waste, ₹/kg; None = no scrap credit
        "scrap_recovery_pct": None,       # 15 Dec: the share of the waste that is sold (a % wastage is credited only when both are set)
        "print_wastage_pct": None,        # running % on print and finishing runs; None = same sheets as the board
        "finish_wastage_pct": None,       # running % on finishing runs (lamination, varnish, UV, foil...); None = the print sheets
        "lamination_wastage_pct": None,   # running % on lamination runs; None = the finishing sheets
        "pasting_waste_pct": None,        # single facer: extra board lost to misaligned / rejected pasted sheets; None = 0
        "papers_answered": None,          # 20 Dec (user): True once the page has filled a never-ticked factory's GSMs (or it ticked any); never priced
        "papers_stocked": None,           # GSMs kept per paper: {kraft: {bf: [gsm]}, white_top: [gsm], duplex: [gsm]};
                                          # None = derived from the grades (a warning only, never a price)
        "wastage": {                      # set-up sheets per operation in the route + running % (new cards)
            "setup_sheets": {"slot_crease": 10, "die_cut": 15, "rotary_die": 60, "digital_cut": 3,     # fitted to the
                             "flexo_per_colour": 20, "offset_per_colour": 15, "digital": 5, "lamination": 10,  # real quote
                             "screen_per_colour": 15},
            "run_pct": {"plain": 2.0, "flexo": 3.0, "offset": 2.0, "digital": 1.5, "die_cut": 1.0,
                        "complex_die": 1.5, "screen": 3.0},
            "cost_pct": 5,                # 13 Dec: mode "cost": one % of the box cost, added after every cost and before margin
            "cost_base": None,            # 15 Dec: what the cost % applies to: "cost" (the whole box cost, as before) or "board" (the board only)
            "job_sheets": None,           # 15 Dec: set-up sheets spoiled once a job (press make-ready), whatever the quantity; None = 0
            "cost_by_qty": None,          # 13 Dec: the same by quantity: [{min_qty, pct}]; blank = cost_pct
            # 14 Dec: mode "stage": a % of cost for each stage the job goes through, summed; each by quantity [{min_qty, pct}]
            # (blank = the typical % here). No sheets anywhere: a factory owner doesn't count set-up sheets.
            "stage_board_pct": 3, "stage_board_by_qty": None, "stage_flexo_pct": 2, "stage_flexo_by_qty": None,
            "stage_offset_pct": 3, "stage_offset_by_qty": None, "stage_digital_pct": 1, "stage_digital_by_qty": None,
            "stage_screen_pct": 2, "stage_screen_by_qty": None, "stage_punching_pct": 3, "stage_punching_by_qty": None,
            "stage_finishing_pct": 2, "stage_finishing_by_qty": None, "stage_gluing_pct": 1, "stage_gluing_by_qty": None,
            "stage_making_pct": 0, "stage_making_by_qty": None,     # 15 Dec (R-D1): rigid's making and QC stage
        },
    },
    "board_rates": {                      # bought corrugated sheets, standard grade, before inward freight
        "unit": "m2",                     # m2 | sqft | kg
        "ply_3": 22, "ply_5": 34, "ply_7": 46, "ply_9": 58,
        "inward_freight_pct": 3,
        "white_top_pct": 8,               # extra for white-top sheets over kraft
    },
    "making": {
        "corrugation_per_kg": 9,          # old single rate, ₹ per kg: read only to seed the first row of corrugation_by_qty
        "corrugation_by_qty": [],         # the one corrugation input: [{min_qty (boxes), per_kg}], first row from 1 box
        "conversion_mode": "pieces",      # 13 Dec: "pieces" = corrugation + each machine from the dieline (as before) | "constant"
        "conversion_mailer_by_qty": None,  # 19 Dec (CONVERSION_BY_JOB C1): one-rate rows by job type, each [{min_qty, value ₹/kg}];
        "conversion_ply5_by_qty": None,    # blank = "Conversion, all in" (conversion_by_qty). Mailer = a job cut on a die
        "conversion_ply7_by_qty": None,    # 7-ply and over
        "conversion_by_qty": None,        # 13 Dec: constant mode by quantity: [{min_qty (boxes), value ₹/kg}]; blank = conversion_per_kg
        "conversion_includes_joining": True,
        "conversion_includes_packing": None,    # 15 Dec (panel matrix M-decisions): packing inside the one conversion rate (a tick on Conversion's Quick side)
        "packing": {"labour_per_box": None, "shrink_per_bundle": None, "per_bundle": None, "shipper_inr": None, "per_shipper": None},   # Packing Full    # False: joining (glue, stitch, tape, lock-bottom) is priced on its own, not inside the one rate
        "conversion_includes_cutting": True,   # False: die punching is priced on its own (the Punching summary), not inside the one rate
        "joint_per_box": None,            # 13 Dec: Joining summary, any joint: [{min_qty, value ₹/box}]; used with the Joining node on summary
        "microflute_extra_per_kg": None,  # 19 Dec (EFLUTE_EXTRA_MATRIX): ₹/kg on top of conversion (either mode) for a board with an
                                          # E, F or G flute in it; blank = none. Not on bought sheets
        "conversion_per_kg": None,        # constant mode: one conversion rate, ₹ per kg of board run (corrugation, slotting,
                                          # creasing, cutting, joining); printing, finishing, packing and tooling stay as they are
        "pasting_per_m2": 7,              # litho-lam: printed sheet onto single-face flute (₹/m², or ₹/sheet: pasting_unit)
        "litholam_per_box_by_qty": None,  # 16 Dec (LITHOLAM_OFF_MATRIX M5): Pasting onto flute, Quick: ₹ a carton [{min_qty, value}]
        "pasting_unit": "m2",             # litho-lam pasting rate per m² of board (today) | per press sheet ("sheet")
        "litholam_setup": None,           # litho-lam set-up per job (glue, rollers, first sheets); None = none
        "litholam_setup_sheets": None,    # litho-lam set-up sheets per job (wastage); None = none
        "sheet_pasting_per_m2": None,     # single facer: ₹/m² per pasted layer (3-ply 1, 5-ply 2, 7-ply 3); None = in
                                          # the corrugation ₹/kg
        "paster_sheets_hr": None,         # sheet pasting machine speed, sheets an hour per pass; lead time only
        "packing_per_box": 0.15,
        "packing_by_qty": None,           # 19 Dec (PACKING_BY_QTY): Packing Quick by quantity [{min_qty, value ₹/box}]; blank = packing_per_box
        "min_job_value": 3000,            # smallest job worth running, ₹
    },
    "operations": {                       # cutting and joining: offered or not, and the factory's rates
        # cutting run: per 1,000 sheets (digital: per sheet) or per kg of board, the factory's choice ("basis":
        # "sheets" | "kg"); None = a card saved before the choice: both rates are added, as they always were
        "slot_crease": {"offered": True, "setup": 400, "per_1000": 450, "per_kg": 0, "basis": None},
        "die_cut": {"offered": True, "die_base": 1200, "cut_per_inch": 15, "crease_per_inch": 15,
                    "perf_per_inch": 25, "setup": 800, "per_1000": 600, "per_kg": 0, "basis": None,
                    "segregation_per_1000": 0,       # 13 Dec: separating the punched boxes from the waste, ₹ per 1,000 boxes; 0 = none
                    # Punching summary (13 Dec): ₹ a sheet by quantity [{min_qty, value}] and the die, one-time (blank = inside the sheet rate)
                    "simple_per_sheet_by_qty": None, "simple_die": None, "die_flat": None},
        "rotary_die": {"offered": False, "die_base": 8000, "rule_per_inch": 120, "setup": 1500, "per_1000": 250,
                       "per_kg": 0, "basis": None},
        "digital_cut": {"offered": False, "setup": 300, "per_sheet": 30, "per_kg": 0, "basis": None},
        # the slotted line as separate machines (C8): ticked = the slotter route runs them as passes; none ticked =
        # slot_crease above is the one combined creaser-slotter pass, as before. max_sheet_mm: the machine's
        # largest sheet [width, length] (C12); None = capability.max_sheet_mm
        "cutter_creaser": {"offered": False, "setup": 200, "per_1000": 250, "per_kg": 0, "basis": None},
        "slotter": {"offered": False, "setup": 300, "per_1000": 300, "per_kg": 0, "basis": None},
        "creaser": {"offered": False, "setup": 150, "per_1000": 150, "per_kg": 0, "basis": None},
        "printer_slotter": {"offered": False, "setup": 600, "per_1000": 400, "per_kg": 0, "basis": None},
        # handle / vent holes on a slotted box: an extra punching pass with a small die (C8); off = die-cut instead
        "hole_punch": {"offered": False, "die": 1500, "setup": 300, "per_1000": 300, "per_kg": 0, "basis": None},
        "strip": {"offered": True, "per_1000": 150},          # per cut-out, per 1,000 boxes
        "side_glue": {"offered": True, "per_box": 0.40},
        # per_box: labour per joint. Wire (C7): ₹/kg per wire type (blank = not used), pin spacing along the joint
        # and grams a pin; blank wire rates = the flat per_box only, as before
        "stitch": {"offered": False, "per_box": 0.60, "unit": "joint", "pins_per_joint": None, "gi_per_kg": None, "copper_per_kg": None, "nickel_per_kg": None,
                   "pin_spacing_mm": None, "g_per_pin": None,
                   # 20 Dec (PINS_AND_PAPERS S1-S3): pins by count (₹ per 1,000) or by wire kg; brass / copper its own pin; pins a box
                   "pin_unit": None, "gi_per_1000": None, "copper_per_1000": None, "brass_per_1000": None, "nickel_per_1000": None,
                   "brass_per_kg": None, "pins_per_box": None},
        "tape_joint": {"offered": False, "per_box": 0.50},
        "lock_bottom": {"offered": False, "per_box": 1.00},
        "window_patch": {"offered": False, "per_box": 1.20, "film_per_m2": 15, "setup": None},      # setup: ₹ a job (15 Dec); None = 0
        "hand_assembly": {"offered": True, "per_box": 0.60},
    },
    "printing": {
        "flexo_plate_per_cm2": 1.5,
        "flexo_makeready": 500,           # the first colour (MAKEREADY_EXTRA_COLOUR_MATRIX X1; saved before 16 Dec: each colour)
        "flexo_makeready_extra": None,    # each extra colour; blank = the same as the first (X2)
        "flexo_per_1000": 250,            # per colour per 1,000 sheets
        "flexo_pantone_setup": None,      # extra set-up for a Pantone ink (mixing, wash-up), ₹ a job; None = priced as a normal colour
        # Printing summary (13 Dec): ₹ a sheet per colour by quantity [{min_qty, value}], and a minimum a job (plates and make-ready inside)
        "simple": {"per_sheet_by_qty": None, "min_job": None},
        "offset_plate": 800,              # per colour
        "offset_plate_unit": "plate",     # plate (₹ a plate) | m2 (₹ per m² of press sheet, a plate a colour)
        "offset_makeready": 450,          # the first colour (X1)
        "offset_makeready_extra": None,   # each extra colour; blank = the same as the first (X2)
        "offset_per_1000": 300,           # per colour per 1,000 sheets
        "board_offset_setup": None,       # offset straight on corrugated board: set-up, first colour; blank = offset_makeready
        "board_offset_setup_extra": None, # its each extra colour; blank = its first (both blank: the offset press's two)
        "board_offset_per_1000": None,    # its run per 1,000 sheets a colour; blank = the offset run (and its slabs)
        # 15 Dec (PANEL_MATRIX 8.3): "Bill at least [ ] sheets a colour" a print method; blank = off. A card's (card_) blank = the shared one
        "flexo_min_sheets": None, "board_offset_min_sheets": None, "offset_min_sheets": None, "screen_min_sheets": None, "screen_card_min_sheets": None,
        "board_offset_plate": None,       # its plate per colour; blank = offset_plate
        # 15 Dec: offset on board's own plate unit and second pass (blank = the offset press's), its heavy-coverage extra (% of the run)
        # and Corrugated's proof on a new design (any print method); blank = none
        "board_offset_plate_unit": None, "board_offset_extra_pass": None, "board_heavy_coverage_pct": None, "corr_proof_inr": None,
        "board_offset_pantone_setup": None,   # its Pantone set-up; blank = the offset press's
        # offset run by sheet slab (NEO M5): ₹ per 1,000 sheets a colour for jobs up to 1,000 sheets (billed as at
        # least 1,000), up to 3,000, and 5,000 and over; a blank slab uses offset_per_1000. None = the flat run
        "offset_quick_per_sheet": None,   # 15 Dec (mono v3): the offset Quick form on card: ₹ a sheet a colour; None = use the detail rows
        # 15 Dec (mono v5): offset Full extras on card: heavy-coverage and UV-ink surcharges (% of the run), coating on the press, a proof
        "heavy_coverage_pct": None, "uv_offset_pct": None, "inline_coat_per_1000": None, "proof_inr": None,
        "offset_min_1000": None,          # ... and whether a short run is still billed as 1,000 sheets a colour
        "offset_slabs": None,
        "pantone_setup": None,            # extra set-up for a Pantone ink on offset, ₹ a job; None = priced as a normal colour
        "offset_extra_pass": None,        # ₹ a job for each extra press pass when colours exceed press_units; None = nothing
        "digital_per_m2": 55,
        "digital_setup": 1200,
        "digital_card_per_m2": None,      # digital on card cartons and rigid wraps (toner); None = digital_per_m2
        "digital_card_setup": None,       # None = digital_setup
        "digital_white_per_m2": None,     # white ink laid under colour on brown kraft, per m²; None = nothing charged
        "digital_card_white_per_m2": None,   # 15 Dec: the same on a kraft-board carton; blank = the rate above
        "digital_card_quick_per_sheet": None,  # 15 Dec: the Digital Quick form on card: ₹ a printed sheet
        "screen_card_quick_per_sheet": None,   # 15 Dec: the Screen Quick form on card: ₹ a sheet a colour
        "screen_setup": 600,              # screen printing: set-up per colour (screen and ink)
        "screen_per_1000": 400,           # per 1,000 impressions (sheets through the screen) per colour
        "screen_card_setup": None,        # 15 Dec: screen on card cartons (and rigid wraps): its own set-up per colour; blank = the corrugated rate above
        "screen_card_per_1000": None,     # ... and run per 1,000 impressions a colour
    },
    "finishing": {
        "lam_unit": "m2",                 # lamination rates per m² of sheet (12 Dec, Kasif's form); sqin kept for cards set so
        "coat_unit": "m2",                # 15 Dec: coating rates (varnish, UV, ...) per m², per sq in or per 100 sq in of sheet; m2 = as before
        "gloss_lam_per_m2": 9,
        "matte_lam_per_m2": 11,
        "varnish_per_m2": 4,
        "spot_uv_block": 2500,
        "spot_uv_per_m2": 30,
        "spot_uv_unit": "m2",             # 19 Dec (UNITS_FIX U4): the spot UV run's unit (LAM_UNITS)
        "foil_block": 2500,               # hot foil (extras key "foil")
        # Q6: more films and coatings; blank = the factory does not offer it (not quotable)
        "soft_touch_per_m2": None, "thermal_per_m2": None, "uv_varnish_per_m2": None, "drip_off_per_m2": None,
        "food_grade_per_m2": None, "uv_matte_per_m2": None, "pet_lam_per_m2": None,     # 13 Dec: blank = not offered
        "foil_per_1000": 1500,
        "foil_per_sq_in": None,           # foil by area (R6/M7): ₹ per sq in of foil a box; blank = per impression
        "foil_block_per_sq_in": None, "foil_min_block": None,   # foil block by area, with a minimum; blank = foil_block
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
        "margin_on": "cost",              # 13 Dec: cost (margin on cost + wastage) | basic (wastage and margin both on the cost before wastage, added)
        "charges_tools": None,            # 15 Dec (Factory matrix D3): on a new design, plates and dies are charged (None/True) or not (False), every type
        "credit_days": None,              # 15 Dec: days of credit the factory gives; with interest_pct_year, interest on the material is a cost line
        "interest_pct_year": None,        # 15 Dec: the factory's cost of money, % a year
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
        "blank_allowance_by_ply": {       # C10: length (along 2L + 2W) and deckle (W + H) allowance by ply (9-ply reads
            "3": {"length": None, "deckle": None},     # 7); a blank = blank_allowance_mm above, else 4 × thickness
            "5": {"length": None, "deckle": None},
            "7": {"length": None, "deckle": None},
        },
        # 13 Dec: per-side allowance (mm a panel grows past the inside size) for the other corrugated designs, by design
        # family and ply. Each design's own rule turns it into the outside size (e.g. RSC adds 2 a side, a mailer's
        # length 4); blank = the board thickness, as before. Slotted boxes keep blank_allowance_by_ply above.
        "allowance_by_family": {f: {"3": None, "5": None, "7": None} for f in ("mailer", "tray", "tuck", "sleeve")},
        "glue_flap_mm": 35,
        "sheet_trim_mm": 10,              # corrugated sheet: trim on every edge
        "sheet_gap_mm": 4,                # corrugated sheet: gap between blanks
        "sheet_end_trim_mm": None,        # 14 Dec: trim off each end of the sheet length; None = the same as sheet_trim_mm
        "sheet_gripper_mm": 0,            # 13 Dec: the machine's gripper edge, added once to the sheet length; 0 = none
        "max_ups": 24,                    # 13 Dec: most blanks on one corrugated sheet (ups) the factory runs
        "min_sheet_mm": None,             # 13 Dec: smallest corrugated sheet its machines take [w, l]; None = no minimum
        "press_trim_mm": 8,               # litho-lam top sheet on the press
        "press_gap_mm": 6,
        "press_gripper_mm": 10,
        "caliper_mm": {"E": 1.5, "B": 3.0, "C": 4.0, "A": 4.8, "F": 1.0, "G": 0.6,     # board thickness: sets the outside
                       "BC": 7.0, "EB": 4.5, "BE": 4.5, "AC": 8.5,          # size (and the allowance when it is
                       "BB": 6.0, "CC": 8.0, "EE": 3.0,                       # (same-flute double wall)
                       "AB": 7.5, "ABC": 12.0, "BBC": 10.0,                   # (wall construction ticks)
                       "AA": 9.5, "AAA": 14.5, "ABA": 12.5, "ACA": 13.5, "BBB": 9.0, "BCB": 10.0, "CCC": 12.0,
                       "ply_7": 10.0, "ply_9": 14.0},                        # left blank)
    },
    "other_charges": [],                  # [{name, basis: box|sheet|kg|m2|job, inr}]: misc costs, margin applies
    "carton": {                           # mono cartons (folding carton): used only when capability.materials has carton
        "boards": {                       # board grades: GSM made, ₹/kg delivered, thickness (mm per 100 GSM), offered
            "gd2": {"label": "Grey-back duplex (GD2)", "gsm": [250, 300, 350, 400], "per_kg": 40,
                    "caliper_per_100gsm": 0.143, "offered": True},
            "wb": {"label": "White-back duplex (GT)", "gsm": [300, 350], "per_kg": 48, "caliper_per_100gsm": 0.14,
                   "offered": True},
            "fbb": {"label": "FBB (GC1 / GC2)", "gsm": [250, 300, 350], "per_kg": 80, "caliper_per_100gsm": 0.155,
                    "offered": True},
            "sbs": {"label": "SBS (GZ)", "gsm": [300, 350], "per_kg": 82, "caliper_per_100gsm": 0.125, "offered": False},
            "kraft": {"label": "Kraft board", "gsm": [250, 300, 350], "per_kg": 55, "caliper_per_100gsm": 0.135,
                      "offered": False},
            "art": {"label": "Art card (C1S/C2S)", "gsm": [210, 250, 300, 350], "per_kg": 85, "caliper_per_100gsm": 0.1,
                    "offered": False},       # coated both sides or one: thinner for its GSM than FBB
            # PE-coated food-grade board (NEO M11, e.g. ITC Filoserve): when food touches the board. Off by default
            "pe": {"label": "PE-coated food board", "gsm": [280, 320], "per_kg": 120, "caliper_per_100gsm": 0.15,
                   "offered": False},
        },
        "glue_flap_mm": 15,               # carton glue flap (corrugated keeps geometry.glue_flap_mm)
        "folder_gluer": {"setup": 800, "per_1000": 250, "lock_per_1000": 150,   # straight-line; crash-lock extra
                         "corner4_per_1000": None, "corner6_per_1000": None,    # 15 Dec (mono v5): 4- and 6-corner gluing extra (trays, hexagon)
                         "crash_lock": None,                                    # D4: glues crash-lock bottoms; None = yes
                         "offered": None,                                       # 15 Dec: runs a folder-gluer; None = yes. No: pasted by hand
                         "corner_gluing": None,                                 # 15 Dec: glues 4- and 6-corner cartons (trays, hexagon); None = yes
                         "min_mm": None, "max_mm": None},                       # smallest and largest carton blank [w, l]; stored only
        "hand_glue_per_box": None,        # hand gluing the side seam, ₹ a box; None = not offered (cheaper one is used)
        "glue_per_box_by_qty": None,      # 13 Dec (P5): the Gluing summary: [{min_qty, value ₹/box}]
        "die": {"base": None, "rule_per_inch": None},   # carton die (flat): None = the die-cutting rates in operations
        # T7: the carton line's own die-cutter (platen, Bobst) for card cartons and rigid wraps; each blank = the same rate
        # under operations.die_cut. A minimum is step_minimums.carton_die_cut.
        "die_cut": {"die_base": None, "cut_per_inch": None, "crease_per_inch": None, "setup": None, "per_1000": None,
                    "perf_per_inch": None, "segregation_per_1000": None,           # 15 Dec: the carton's own perforation rule and blanking
                    "simple_per_sheet_by_qty": None, "simple_die": None},         # 13 Dec (P5): the Die-cutting summary
        "strip_per_1000": None,           # 15 Dec: stripping cut-outs on cartons, ₹ per 1,000 cut-outs; blank = the shared rate
        # 15 Dec (mono v4): the carton's own finishing, effects, their minimums and packing (the same keys as finishing / step_minimums);
        # a blank key keeps the shared rate, so a card saved before prices as it did
        "finish": {},
        "minimums": {},
        "packing_per_box": None,
        "packing_by_qty": None,           # 19 Dec (PACKING_BY_QTY): the carton's own, by quantity; blank = its single rate, else the shared
        # 15 Dec (mono v5): the Full sides the model agreed. All blank = as before (saved cards don't move)
        "packing": {"labour_per_box": None, "shrink_per_bundle": None, "per_bundle": None, "shipper_inr": None, "per_shipper": None},
        "board_freight_pct": None, "sheeting_per_kg": None,     # Board Full: inward freight on board, sheeting reels into sheets
        "hang_tab_per_1000": None,        # Gluing Full: punching the hang-tab hole, ₹ per 1,000 cartons
        "max_colours": None,              # Carton line: colours on cartons, at most; blank = the press's
        "strip_offered": None,            # 15 Dec (Factory matrix): strips cut-outs on the carton line; None = the shared stripping tick
        # 15 Dec: the carton's own price for each bought insert kind (and its unit); blank = Corrugated's
        "bought_inserts": {"unit": None, "foam": None, "epe": None, "eva": None, "pulp": None, "honeycomb": None},
        "hand_paste": None,               # D4: pastes cartons by hand (the hand rate is used); None = when a hand rate is given
        "other_charges": [],              # the carton's own other charges (on top of the ones for every box type)
        "insert_fit_per_box": None,       # 15 Dec: fitting an insert (made or bought) into a carton, ₹ a carton; blank = the shared hand-assembly rate
        "window_per_box_by_qty": None,    # 15 Dec: the Window Quick form: one ₹ a carton, film and patching in it
        # 15 Dec (D2): wastage counted in sheets for cartons: make-ready sheets per colour and per process, plus a running %
        "wastage": {"mode": None, "offset_per_colour": None, "lamination": None, "die_cut": None, "gluing": None, "run_pct": None,
                    "cost_pct": None, "cost_by_qty": None, "cost_base": None, "job_sheets": None},   # 15 Dec (mono v5): the carton's own Quick %; blank = the shared one
        "min_qty": 1000,                  # carton MOQ: smaller orders come for review
        # 15 Dec (PANEL_MATRIX 8.4): "Mono carton, if different" on every overlay: margin % with ranges, minimum job value; blank = the shared one
        "margin_pct": None, "margin_by_qty": None, "min_job_value": None,
        # 15 Dec (mono v3): the carton's own sheet margins on the press sheet; blank = the geometry.press_* ones (a card saved before
        # this prices as it did). New factories are seeded 3 / 0 / 10: carton dies share cut lines, so the gap is 0.
        "layout": {"trim_mm": None, "gap_mm": None, "gripper_mm": None},
        "sheet_min_mm": None, "sheet_max_mm": None,      # S6 range: the smallest / largest carton sheet you can get (blank = no limit)
        "diecut_min_mm": None, "diecut_max_mm": None,    # M5: the die-cutter's sheet limits, for cartons not printed offset (blank = no limit)
        "glue_includes_cutting": None,    # 15 Dec: the Gluing summary also covers punching (one ₹ a carton); None = no
        "cut_methods": None,              # 15 Dec: the cutting methods the carton line runs: flat, rotary, digital. None = the operations the factory offers
        "rotary_die": {"die_base": None, "rule_per_inch": None, "setup": None, "per_1000": None},     # its own rotary-die rates; blank = the shared ones
        "digital_cut": {"setup": None, "per_sheet": None},                                             # ... and digital cutting
    },
    "rigid": {                            # rigid (set-up) boxes: used only when capability.materials has rigid. Rates to
        "finish": {}, "minimums": {}, "packing_per_box": None, "packing_by_qty": None,     # 19 Dec: packing by quantity; 15 Dec (rigid v1): its own finishing, effects, minimums and packing; blank = shared
        "packing": {"labour_per_box": None, "shrink_per_bundle": None, "per_bundle": None, "shipper_inr": None, "per_shipper": None},   # Packing Full
        "board_freight_pct": None,        # 15 Dec (panel matrix R6): inward freight on greyboard, % of its price
        "max_colours": None,              # 15 Dec (Factory matrix): colours on wraps, at most; blank = the press's
        "make_pct_by_qty": None,          # 20 Dec (QUOTE_GAPS R1): the Making Quick by order size, % of each design's rate [{min_qty, value %}]
        "make_small_x": None, "make_large_x": None,      # R2: the factory's own small / large box factors (blank = 0.85 / 1.25)
        "print_box_by_qty": None,         # R3: printing ₹ a box, Quick {"1": [slabs], "2": [...], "4": [...]} by colours; blank = In detail
        "make_per_box_by_design": None,   # 15 Dec (R-D3): the Making Quick, ₹ a box for each design made {design: ₹}, a medium box
        "wrap_gap_mm": None,              # 15 Dec (R-D6): gap between wraps on the press sheet; blank = geometry.press_gap_mm
        "print": {},                      # 15 Dec: the wrap's own printing rates, the same keys as "printing" (offset_quick_per_sheet, offset_plate, digital_card_per_m2, screen_card_setup ...); blank = the shared rate
                                          # verify (RIGID_SPEC §2): greyboard ₹41–45/kg, art paper ₹85–120/kg, ~₹700/day
        "greyboard": {                    # by thickness (mm): GSM and ₹/kg delivered; board pieces are priced by weight
            "1.5": {"gsm": 950, "per_kg": 44}, "2.0": {"gsm": 1250, "per_kg": 42},
            "2.5": {"gsm": 1550, "per_kg": 42}, "3.0": {"gsm": 1850, "per_kg": 42},
        },
        "board_sheet_mm": [1016, 762],    # greyboard sheet bought (40 × 30 in); pieces are guillotine-cut from it (S6: the first of board_sheets)
        "board_sheets": None,             # S6: greyboard sheets bought, [[w, l] mm]; None = [board_sheet_mm]
        "boards": None,                   # RIGID_BOARDS_MATRIX B1: [{kind, mm, gsm, per_kg, name, default}]; None = from greyboard / kappa (as before)
        "board_sheets_mode": None,        # S6: "fixed" (default) | "range"
        "board_range_max_mm": None,       # S6 range: the largest greyboard sheet you can get
        "board_waste_pct": 8,             # board lost beyond the sheet fit
        "kappa": {},                      # premium kappa board by thickness {mm: {gsm, per_kg}}; empty = not offered (R1)
        "wraps": {                        # wrap papers: ₹ per kg (needs GSM), per m², or per sheet (sheet_in), before
                                          # printing; hand_factor: wrapping time × (faux leather is slower); blank = 1
            "art": {"gsm": 128, "unit": "kg", "rate": 95},
            "kraft": {"gsm": 120, "unit": "kg", "rate": 70},
            "texture": {"gsm": 120, "unit": "m2", "rate": 70},
            "velvet": {"gsm": 200, "unit": "m2", "rate": 180},
            "speciality": {"gsm": 120, "unit": "sheet", "rate": 60, "sheet_in": [20, 30]},   # Sona, Cordenons ... (R2)
            "leather": {"gsm": 300, "unit": "m2", "rate": 90},                               # faux leather, linen, cloth
        },
        "margin_pct": None,               # rigid margin %; blank = the factory's margin (premium runs 20-25%, X1)
        "margin_by_qty": None,            # 15 Dec (PANEL_MATRIX 8.4, O2): its own ranges [{min_qty, margin_pct}]; blank = the one % (flat, as before)
        "min_job_value": None,            # 15 Dec (8.4): its own minimum job value; blank = making.min_job_value
        "reject_pct": None,               # boxes rejected at QC, % of the box cost; blank = 0
        "glue_per_m2": None,              # glue, ₹ per m² of paper wrapped or lined; blank = 0
        "inside": {"paper_per_m2": None, "gold_per_m2": None, "fit_per_shell": None},   # inside lining (R4): paper
                                          # (blank = the outside wrap's rate), gold paper (blank = not offered), fitting
        "wrap_waste_pct": 5,              # running % on wrap sheets (print, lamination, die-cutting)
        "make_per_box_by_qty": None,      # 13 Dec (P5): the Making summary: all-in ₹ a box [{min_qty, value}]
        "turn_in_mm": 15,                 # wrap folded over the top edge into the box
        "corner_tab_mm": None,            # 17 Dec (RIGID_WRAPS C1): wrap tab round each vertical corner of a shell; None = 10
        "sleeve_overlap_mm": None,        # C2: glue overlap of a sleeve / collar wrap; None = 15
        "cover_overhang_len_mm": None,    # O1: book / collapsible / double-door cover past the tray at each end; None = 3
        "cover_overhang_dep_mm": None,    # O1: the same at the front (depth); None = 3
        "hinge_play_mm": None,            # H1: the play over 2 × board in a cover's hinge gap; None = 1
        # 17 Dec (RIGID_SIX_MATRIX K1-K6): construction values; None = today's (dielines/rigid.py K_DEFAULTS)
        "lid_depth_min_mm": None, "lid_depth_pct": None, "liner_inset_mm": None, "neck_show_mm": None, "neck_glue_mm": None,
        "hinge_strip_mm": None, "ribbon_tie_mm": None, "ribbon_pull_mm": None,
        "lid_clear_mm": 1.0,              # gap each side between the base and the lid (or sleeve)
        "hand": {
            "wrap_per_shell": {"s": 3, "m": 5, "l": 8},   # gluing and wrapping one piece, by wrap size: s < 0.06 m²,
                                                          # m < 0.15 m², l larger (rigid.WRAP_BANDS)
            "corner_stay_per_shell": 0.4,                 # taping a shell's four corners
            "board_cut_setup": 300,                       # guillotine set-up per job
            "board_cut_per_piece": 0.25,                  # per board piece cut
            "assembly_per_box": 1.5,                      # fitting parts together, × the design's assembly factor
            "labour_day_inr": None,                       # labour-minutes option (R7.2): a karigar's day (8 h), and
            "minutes": {},                                # minutes a box by design; both set = replaces the wrapping,
        },                                                # corner and assembly rates above (board cutting stays)
        "machine": {"setup": 4000, "per_shell": 1.2,      # automatic line (capability.rigid.make machine | both)
                    "min_mm": None, "max_mm": None},      # smallest and largest box it takes [w, l]; stored only
        "extras": {"magnet_pair": 6, "ribbon": 5, "liner_per_m2": 20,    # magnet pair and ribbon: material + fixing
                   # material + fitting (R5); blank = the flat rates above. Rope handles need a rate to be quoted
                   "ribbon_per_m": None, "ribbon_fit": None, "magnet_each": None, "magnet_fit": None,
                   "rope_handle_pair": None, "handle_fit": None},
        "inserts": {"eva_per_m2": 800, "foam_per_m2": 600, "satin_per_box": 8, "velvet_per_box": None, "paperboard_make": None,   # EVA / foam per m² of floor
                    # 17 Dec (AUDIT_FIX R10): the thickness an EVA / foam rate is for (the insert is as deep as the box: priced in
                    # proportion), and satin / velvet per m² of fabric (floor + walls). Blank = the floor rate / ₹ a box, as before
                    "eva_ref_mm": None, "foam_ref_mm": None, "satin_per_m2": None, "velvet_per_m2": None},
        # T8: a printed wrap bought in. "bought" with a price per printed sheet = no offset or screen print of our own for the
        # wrap (its plates, make-ready, run and set-up sheets drop out) and the wrap paper is priced at that sheet price.
        # None or "here" = printed in-house, as before. Lamination and foil still apply.
        "wrap_printed": None, "printed_wrap_per_sheet": None,
        "min_qty": 200,                   # rigid MOQ: smaller orders come for review
        # 15 Dec (rigid cutting, FACTORY_MATRIX §9): rigid's own cutting machines and rates. cut_methods: the machines it runs of
        # "board" (board cutter / guillotine for greyboard), "vgroove", "flat" (flat die for wraps), "digital" (digital cutter),
        # "guillotine" (wraps cut square, corners notched by hand); separate from Mono carton's (user, 15 Dec).
        # None = what a saved card priced: the board cutter and the flat die.
        "cut_methods": None,
        # Rigid's own rates, separate from Mono carton's (user, 15 Dec). A card that never answered is written out with the rates its wraps
        # priced on (rigid_cut_written_out), so a saved price never moves; from the first save they are rigid's alone.
        "die_cut": {"die_base": None, "cut_per_inch": None, "crease_per_inch": None, "setup": None, "per_1000": None,
                    "max_mm": None},      # max_mm: longest wrap blank it takes
        "digital_cut": {"setup": None, "per_sheet": None, "max_mm": None},     # max_mm: longest press sheet
        "guillotine": {"setup": None, "per_cut": None, "notch_per_1000": None, "lift_sheets": 250, "max_mm": None},
        "vgroove": {"setup": None, "per_groove": None, "max_mm": None},
        "board_cutter_max_mm": None,      # longest board piece the board cutter takes; blank = no limit
        "cut_per_blank_by_qty": None,     # the Cutting Quick: ₹ a wrap blank [{min_qty, value}]; blank = the carton Quick, as before
        "cut_die": None,                  # the Cutting Quick: a wrap die, one-time ₹ each; blank = the carton Quick die
        # 15 Dec (PANEL_MATRIX 8.2): "Rigid boxes, if different" in Wastage. Quick: its own % with ranges (blank = the shared card).
        # In detail (mode "sheets"): make-ready sheets a colour, lamination and wrap die-cutting set-up sheets, a running % on wrap and board sheets
        "wastage": {"mode": None, "cost_pct": None, "cost_by_qty": None, "offset_per_colour": None, "lamination": None, "die_cut": None, "run_pct": None},
        "lead_days": 15,                  # working days from artwork approval (+ new-die days)
    },
    # T8: inserts bought in for folded boxes (foam, EPE, EVA, moulded pulp, honeycomb): each a ₹ rate, per piece or per m² of the
    # box's floor ("unit"). Blank = priced as a die-cut board insert, as before.
    "bought_inserts": {"unit": "piece", "foam": None, "epe": None, "eva": None, "pulp": None, "honeycomb": None},
    "calibration": {"factor": 1.0, "references": [], "by_type": {}},     # 15 Dec (8.4, O3): {corrugated|carton|rigid: factor}; a type without one uses "factor"
    # Q4 (13 Dec 2026): a factory's own tiers on any run rate below, and a minimum ₹ for a step. Both blank = today's maths.
    # qty_rates: {"<rate path>": [{"min_qty": 1, "rate": x}, {"min_qty": 5000, "rate": y}]}; the quantity is boxes, or the
    # sheets the machine runs where the rate is per 1,000 sheets (QTY_RATE_PATHS). step_minimums: {"<step>": ₹ a job}.
    "qty_rates": {},
    "rates_by_qty": {},                # 14 Dec: {"printing~flexo_per_1000": [{"min_qty", "value"}]}: a rate by order size in boxes
    "step_minimums": {},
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
    "litholam": (1200, 0.5), "litholam_hand": (400, 0.3), "paster": (1000, 0.3), "laminate": (1500, 0.5), "varnish": (2000, 0.3), "spot_uv": (1200, 0.5),
    "foil": (1000, 0.7), "diecut": (1000, 1.0), "rotary": (5000, 1.5), "plotter": (60, 0.2),
    "slotter": (2500, 0.5), "cutter_creaser": (3000, 0.3), "creaser": (3000, 0.3), "printer_slotter": (3000, 0.7),
    "glue": (5000, 0.5), "stitch": (600, 0.2), "tape": (400, 0.1),
    "lockbottom": (4000, 1.0), "window": (3000, 0.7), "strip": (1500, 0.2), "partition": (800, 0.3),
    "sheeter": (6000, 0.2), "folder_gluer": (8000, 0.7), "hand_glue": (600, 0.1),
    "screen": (600, 0.5), "emboss": (1200, 0.7), "metallic_ink": (3000, 0.4),
    # rigid: board pieces through the guillotine, shells wrapped by a hand team (~10 people at 20-30 an hour) or an
    # automatic line (~2,100 boxes an hour), parts fitted by hand. Lead time only, never price.
    "guillotine": (3000, 0.3), "vgroove": (2500, 0.3), "rigid_hand": (250, 0.2), "rigid_machine": (2100, 1.5), "fitting": (400, 0.1),
}

COVERAGE = {"logo": 0.15, "partial": 0.45, "full": 0.95}

# insert kinds: board strips (slotted together), die-cut board, and materials a box plant usually buys in
INSERT_STRIPS = {"partition", "divider"}
INSERT_DIECUT = {"insert", "diecut_tray", "paperboard"}
INSERT_CODE = {"partition": "0933", "insert": "0952", "diecut_tray": "0912", "paperboard": "0954"}   # drawn exactly
INSERT_UNITS = {"piece": "Per piece", "m2": "Per m² of box floor"}
INSERT_BOUGHT = {"foam": "Foam", "epe": "EPE foam", "eva": "EVA foam", "pulp": "Moulded pulp", "honeycomb": "Honeycomb"}


NEW_CARD_PAPER_BF = {"14": 34, "16": 36, "18": 38, "20": 41, "22": 44, "24": 47, "26": 50, "28": 53, "30": 56, "35": 63}   # C4: a new
# factory's BF list (no 25 BF). 20 Dec (user): 14 to 35; a BF left without a price is not used (only the priced BFs build boards)
NEW_CARD_TOP_BF = {"extra_heavy": 24}             # C4: Extra heavy-duty liners on new cards (old cards keep 25 BF)


def new_card_papers(data):
    """A new factory's paper list (C4): BFs 14 to 35 (20 Dec) saved whole, and Extra heavy-duty at 24 BF. Fields the
    factory sent win. Saved and demo cards never pass through here, so they keep 25 BF and their prices."""
    mat = data.setdefault("materials", {})
    if not isinstance(mat.get("paper_bf"), dict) or not mat["paper_bf"]:
        mat["paper_bf"] = {bf: None for bf in NEW_CARD_PAPER_BF}      # N3: the BF rows, with the prices left for the factory (a blank prices on the defaults)
    mat.setdefault("paper_bf_whole", True)
    grades = mat.setdefault("grades", {})
    for key, bf in NEW_CARD_TOP_BF.items():
        g = grades.setdefault(key, {})
        if isinstance(g, dict):
            for f in ("top_bf", "inner_bf"):
                if g.get(f) is None:
                    g[f] = bf
    return data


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
            if p == "materials.paper_bf":                # C4: the factory's own BF rows, checked below
                continue
            if isinstance(v, dict):
                walk(v, f.get(k) if isinstance(f.get(k), dict) else {}, p)
            elif isinstance(v, (int, float)) and not isinstance(v, bool):
                x = f.get(k)
                if isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0:
                    bad.append(p)
    walk(DEFAULT_RATE_CARD, full, "")
    bad = [p for p in bad if not p.startswith("materials.paper_bf.")]      # the factory's own list of BFs, below
    raw_bf = ((rc or {}).get("materials") or {}).get("paper_bf")
    # 20 Dec (user): a BF row left without a price is not used (full_rate_card keeps only the priced rows of a whole list); not a problem
    cdie = (full.get("carton") or {}).get("die")
    cdie = cdie if isinstance(cdie, dict) else {}
    for p, x in (("geometry.blank_allowance_mm", full["geometry"].get("blank_allowance_mm")),
                 ("materials.print_wastage_pct", full["materials"].get("print_wastage_pct")),
                 ("materials.finish_wastage_pct", full["materials"].get("finish_wastage_pct")),
                 ("materials.lamination_wastage_pct", full["materials"].get("lamination_wastage_pct")),
                 ("carton.hand_glue_per_box", (full.get("carton") or {}).get("hand_glue_per_box")),
                 ("carton.die.base", cdie.get("base")), ("carton.die.rule_per_inch", cdie.get("rule_per_inch")),
                 ("printing.digital_card_per_m2", full["printing"].get("digital_card_per_m2")),
                 ("printing.digital_card_setup", full["printing"].get("digital_card_setup")),
                 ("printing.digital_white_per_m2", full["printing"].get("digital_white_per_m2")),
                 ("printing.pantone_setup", full["printing"].get("pantone_setup")),
                 *[(f"finishing.{k}_per_m2", full["finishing"].get(k + "_per_m2")) for k in NEW_FINISHES],
                 ("rigid.inserts.velvet_per_box", (full.get("rigid") or {}).get("inserts", {}).get("velvet_per_box")),
                 *[(f"rigid.inserts.{k}", ((full.get("rigid") or {}).get("inserts") or {}).get(k)) for k in ("eva_ref_mm", "foam_ref_mm", "satin_per_m2", "velvet_per_m2")],
                 ("printing.flexo_pantone_setup", full["printing"].get("flexo_pantone_setup")),
                 ("printing.offset_extra_pass", full["printing"].get("offset_extra_pass")),
                 ("capability.press_units", full["capability"].get("press_units")),
                 ("making.litholam_setup", full["making"].get("litholam_setup")),
                 ("making.sheet_pasting_per_m2", full["making"].get("sheet_pasting_per_m2")),
                 ("making.paster_sheets_hr", full["making"].get("paster_sheets_hr")),
                 ("materials.pasting_waste_pct", full["materials"].get("pasting_waste_pct")),
                 ("making.litholam_setup_sheets", full["making"].get("litholam_setup_sheets"))):
        if x is not None and (isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0):  # blank = default
            bad.append(p)
    if full["capability"].get("board_make") not in BOARD_MAKE:
        bad.append("capability.board_make")
    if full["capability"].get("litholam_make") not in LITHOLAM_MAKE:
        bad.append("capability.litholam_make")
    if full["making"].get("pasting_unit") not in PASTING_UNITS:
        bad.append("making.pasting_unit")
    if _isnum(full["making"].get("paster_sheets_hr")) and full["making"]["paster_sheets_hr"] == 0:
        bad.append("making.paster_sheets_hr")                  # a speed: above zero, or blank
    for key in CUT_BASIS_OPS:                                   # cutting run basis: a choice, or None (both, legacy)
        if (full["operations"].get(key) or {}).get("basis") not in (None,) + CUT_BASIS:
            bad.append(f"operations.{key}.basis")
    for key in ("max_sheet_mm", "press_max_mm"):  # width × length: two sizes above zero
        v = full["capability"].get(key)
        if not isinstance(v, list) or len(v) != 2 or any(isinstance(x, bool) or not isinstance(x, (int, float))
                                                         or x <= 0 for x in v):
            bad.append(f"capability.{key}")
    for p, v in (("capability.diecut_max_mm", full["capability"].get("diecut_max_mm")),            # optional [w, l] sizes
                 ("capability.press_min_mm", full["capability"].get("press_min_mm")),
                 ("carton.sheet_min_mm", full["carton"].get("sheet_min_mm")), ("carton.sheet_max_mm", full["carton"].get("sheet_max_mm")),
                 ("carton.diecut_min_mm", full["carton"].get("diecut_min_mm")), ("carton.diecut_max_mm", full["carton"].get("diecut_max_mm")),
                 ("rigid.board_range_max_mm", _rigid_rc(full).get("board_range_max_mm")),
                 ("carton.folder_gluer.min_mm", full["carton"]["folder_gluer"].get("min_mm")),
                 ("carton.folder_gluer.max_mm", full["carton"]["folder_gluer"].get("max_mm")),
                 ("rigid.machine.min_mm", _rigid_rc(full)["machine"].get("min_mm")),
                 ("rigid.machine.max_mm", _rigid_rc(full)["machine"].get("max_mm"))):
        if v is not None and (not isinstance(v, list) or len(v) != 2 or any(
                isinstance(x, bool) or not isinstance(x, (int, float)) or x <= 0 for x in v)):
            bad.append(p)
    smn_, pmx_, smx_ = _pair(full["carton"].get("sheet_min_mm")), _pair(full["capability"].get("press_max_mm")), _pair(full["carton"].get("sheet_max_mm"))
    if smn_ and "carton.sheet_min_mm" not in bad and any(   # 17 Dec (AUDIT_FIX R13): a smallest sheet larger than the press or your largest
            a > b + 0.05 for lim in ((pmx_ if "rigid" in materials_offered(full) or "offset" in print_methods_for(full, "card") else None), smx_)
            if lim for a, b in zip(sorted(smn_), sorted(lim))):     # the press bounds only sheets that go on it (offset cartons, rigid wraps)
        bad.append("carton.sheet_min_mm")
    pmn_ = _pair(full["capability"].get("press_min_mm"))
    if pmn_ and pmx_ and "capability.press_min_mm" not in bad and any(a > b + 0.05 for a, b in zip(sorted(pmn_), sorted(pmx_))):
        bad.append("capability.press_min_mm")          # the press's smallest sheet bigger than its largest
    bi = full.get("bought_inserts")
    # 13 Dec: bought inserts never block a publish; a blank, cleared or unknown entry simply isn't priced (bought_insert_rate)
    if isinstance(bi, dict) and any(k in INSERT_BOUGHT and _isnum(v) and v < 0 for k, v in bi.items()):
        bad.append("bought_inserts")
    cdc = full["carton"].get("die_cut")                           # T7: the carton line's die-cutter, each rate blank or 0 and up
    if not isinstance(cdc, dict) or any(k not in ("die_base", "cut_per_inch", "crease_per_inch", "setup", "per_1000", "perf_per_inch", "segregation_per_1000", "simple_per_sheet_by_qty", "simple_die") or (
            k != "simple_per_sheet_by_qty" and v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0)) for k, v in cdc.items()):
        bad.append("carton.die_cut")
    for k, o in full["operations"].items():                       # Q3: a machine's largest sheet, stitching wire and pin numbers
        if not isinstance(o, dict):
            continue
        ms = o.get("max_sheet_mm")
        if ms is not None and (not isinstance(ms, list) or len(ms) != 2 or any(isinstance(x, bool) or not isinstance(x, (int, float)) or x <= 0 for x in ms)):
            bad.append(f"operations.{k}.max_sheet_mm")
    st_ = full["operations"].get("stitch") or {}
    if st_.get("pin_unit") is not None and st_["pin_unit"] not in PIN_UNITS:
        bad.append("operations.stitch.pin_unit")
    if st_.get("pins_per_box") is not None and not (_isnum(st_["pins_per_box"]) and 1 <= st_["pins_per_box"] <= 400):
        bad.append("operations.stitch.pins_per_box")
    for f in ("gi_per_kg", "copper_per_kg", "nickel_per_kg", "brass_per_kg", "gi_per_1000", "copper_per_1000", "brass_per_1000", "nickel_per_1000",
              "g_per_pin", "pin_spacing_mm"):
        x = st_.get(f)
        if x is not None and (isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0 or (f == "pin_spacing_mm" and x == 0)):
            bad.append(f"operations.stitch.{f}")
    rb = rc.get("rates_by_qty") if isinstance(rc, dict) else None                    # 14 Dec: any rate by order size (boxes)
    if rb is not None and not isinstance(rb, dict):
        bad.append("rates_by_qty")
    for key, rows in (rb.items() if isinstance(rb, dict) else []):
        if not isinstance(key, str) or not key.replace("~", ".").startswith(BOX_RATE_ROOTS) or not isinstance(rows, list) or not all(
                isinstance(r, dict) and _isnum(r.get("min_qty")) and r["min_qty"] >= 1 and _isnum(r.get("value")) and r["value"] >= 0 for r in rows):
            bad.append(f"rates_by_qty.{key}")
    qr = rc.get("qty_rates") if isinstance(rc, dict) else None                       # Q4: tiers on run rates
    if qr is not None and not isinstance(qr, dict):
        bad.append("qty_rates")
    for path, rows in (qr.items() if isinstance(qr, dict) else []):
        if path not in QTY_RATE_PATHS:
            bad.append(f"qty_rates.{path}")
            continue
        if rows in (None, []):
            continue
        ok = isinstance(rows, list) and all(isinstance(r_, dict) for r_ in rows)
        if ok:
            starts = [r_.get("min_qty") for r_ in rows]
            ok = (all(isinstance(x, int) and not isinstance(x, bool) and x >= 1 for x in starts)       # the page stores tiers from the second row up
                  and all(a < b for a, b in zip(starts, starts[1:]))
                  and all(_isnum(r_.get("rate")) and not isinstance(r_.get("rate"), bool) and r_["rate"] >= 0 for r_ in rows))
        if not ok:
            bad.append(f"qty_rates.{path}")
    sm = rc.get("step_minimums") if isinstance(rc, dict) else None
    if sm is not None and not isinstance(sm, dict):
        bad.append("step_minimums")
    for k, v in (sm.items() if isinstance(sm, dict) else []):
        if k not in MIN_STEPS or (v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0)):
            bad.append(f"step_minimums.{k}")
    by_ply = full["geometry"].get("blank_allowance_by_ply")          # Q2: length and deckle by ply, blank or 0 and up
    if not isinstance(by_ply, dict):
        bad.append("geometry.blank_allowance_by_ply")
    else:
        for ply, row in by_ply.items():
            for k in ("length", "deckle"):
                x = row.get(k) if isinstance(row, dict) else "x"
                if x is not None and (isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0):
                    bad.append(f"geometry.blank_allowance_by_ply.{ply}.{k}")
    pf = full["profile"]
    for key, ok in (("certifications", ("fsc", "iso9001", "food", "pharma", "other")), ("samples", ("plotter", "printed", "none"))):
        v = pf.get(key)
        if v is not None and (not isinstance(v, list) or any(x not in ok for x in v)):
            bad.append("profile." + key)
    if pf.get("testing_lab") is not None and not isinstance(pf.get("testing_lab"), bool):
        bad.append("profile.testing_lab")
    for p_, ps in (("capability.press_sheets_in", full["capability"].get("press_sheets_in")),     # sheet sizes bought: [[w, h]]
                   ("capability.corr_sheets_in", full["capability"].get("corr_sheets_in")),
                   ("rigid.board_sheets", _rigid_rc(full).get("board_sheets"))):
        if ps is not None and (not isinstance(ps, list) or any(not isinstance(x, list) or len(x) != 2 or any(
                isinstance(y, bool) or not isinstance(y, (int, float)) or y <= 0 for y in x) for x in ps)):
            bad.append(p_)
    for p_, v in (("capability.press_sheets_mode", full["capability"].get("press_sheets_mode")),
                  ("capability.corr_sheets_mode", full["capability"].get("corr_sheets_mode")),
                  ("rigid.board_sheets_mode", _rigid_rc(full).get("board_sheets_mode"))):
        if v not in (None, "fixed", "range") and not (p_ == "capability.corr_sheets_mode" and v == "reels"):
            bad.append(p_)
    if full["capability"].get("reel_choice") not in (None, "rule", "list"):
        bad.append("capability.reel_choice")
    for k_ in ("reel_plus_in", "reel_min_in", "reel_max_in", "cutoff_min_mm", "cutoff_max_mm"):
        v_ = full["capability"].get(k_)
        if v_ is not None and (isinstance(v_, bool) or not isinstance(v_, (int, float)) or v_ < 0):
            bad.append(f"capability.{k_}")
    rl = full["capability"].get("reels_in")
    if rl is not None and (not isinstance(rl, list) or any(isinstance(x, bool) or not isinstance(x, (int, float)) or x <= 0 for x in rl)):
        bad.append("capability.reels_in")
    sl = full["printing"].get("offset_slabs")                  # offset run by sheet slab (NEO M5)
    if sl is not None and (not isinstance(sl, dict) or any(k not in ("1000", "3000", "5000") or (v is not None and (
            isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0)) for k, v in sl.items())):
        bad.append("printing.offset_slabs")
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
    if full["finishing"].get("coat_unit") not in LAM_UNITS:
        bad.append("finishing.coat_unit")
    if full["finishing"].get("spot_uv_unit", "m2") not in LAM_UNITS:
        bad.append("finishing.spot_uv_unit")
    st_ = full["operations"].get("stitch") or {}
    if st_.get("unit", "joint") not in STITCH_UNITS:
        bad.append("operations.stitch.unit")
    if st_.get("pins_per_joint") is not None and not (_isnum(st_["pins_per_joint"]) and 1 <= st_["pins_per_joint"] <= 200):
        bad.append("operations.stitch.pins_per_joint")
    if full["finishing"].get("metallic_paper_unit") not in METALLIC_UNITS:
        bad.append("finishing.metallic_paper_unit")
    fxv = full["making"].get("microflute_extra_per_kg")
    if fxv is not None and (not _isnum(fxv) or fxv < 0):
        bad.append("making.microflute_extra_per_kg")
    cslabs = full["making"].get("corrugation_by_qty")
    if cslabs is not None and not isinstance(cslabs, list):
        bad.append("making.corrugation_by_qty")
    for i, sl in enumerate(cslabs if isinstance(cslabs, list) else []):
        q_, r_ = (sl.get("min_qty"), sl.get("per_kg")) if isinstance(sl, dict) else (None, None)
        if not _isnum(q_) or q_ < 1 or not _isnum(r_) or r_ < 0:
            bad.append(f"making.corrugation_by_qty.{i}")
    slabs = full["commercial"].get("margin_by_qty")
    if slabs is not None and not isinstance(slabs, list):
        bad.append("commercial.margin_by_qty")
    for i, sl in enumerate(slabs if isinstance(slabs, list) else []):
        q_, m_ = (sl.get("min_qty"), sl.get("margin_pct")) if isinstance(sl, dict) else (None, None)
        if not _isnum(q_) or q_ < 1 or not _isnum(m_) or m_ < 0:
            bad.append(f"commercial.margin_by_qty.{i}")
    # 15 Dec (mono v3): slabs by quantity on the carton summaries, and the new numbers, each blank or 0 and up
    for p_, rows_, vk in (("making.litholam_per_box_by_qty", full["making"].get("litholam_per_box_by_qty"), "value"),
                          ("making.packing_by_qty", full["making"].get("packing_by_qty"), "value"),          # 19 Dec (PACKING_BY_QTY)
                          ("making.conversion_mailer_by_qty", full["making"].get("conversion_mailer_by_qty"), "value"),     # 19 Dec (CONVERSION_BY_JOB)
                          ("making.conversion_ply5_by_qty", full["making"].get("conversion_ply5_by_qty"), "value"),
                          ("making.conversion_ply7_by_qty", full["making"].get("conversion_ply7_by_qty"), "value"),
                          ("carton.packing_by_qty", full["carton"].get("packing_by_qty"), "value"),
                          ("rigid.packing_by_qty", (full.get("rigid") or {}).get("packing_by_qty"), "value"),
                          ("carton.glue_per_box_by_qty", full["carton"].get("glue_per_box_by_qty"), "value"),
                          ("carton.die_cut.simple_per_sheet_by_qty", (full["carton"].get("die_cut") or {}).get("simple_per_sheet_by_qty"), "value")):
        if rows_ is not None and (not isinstance(rows_, list) or not all(
                isinstance(r_, dict) and _isnum(r_.get("min_qty")) and r_["min_qty"] >= 1 and _isnum(r_.get(vk)) and r_[vk] >= 0 for r_ in rows_)):
            bad.append(p_)
    for p_, x_ in (("carton.die_cut.simple_die", (full["carton"].get("die_cut") or {}).get("simple_die")),
                   ("printing.offset_quick_per_sheet", full["printing"].get("offset_quick_per_sheet")),
                   ("materials.wastage.job_sheets", full["materials"]["wastage"].get("job_sheets")),
                   ("materials.scrap_per_kg", full["materials"].get("scrap_per_kg")),
                   ("materials.scrap_recovery_pct", full["materials"].get("scrap_recovery_pct")),
                   ("commercial.credit_days", full["commercial"].get("credit_days")),
                   ("commercial.interest_pct_year", full["commercial"].get("interest_pct_year")),
                   ("operations.window_patch.setup", (full["operations"].get("window_patch") or {}).get("setup"))):
        if x_ is not None and (isinstance(x_, bool) or not isinstance(x_, (int, float)) or x_ < 0):
            bad.append(p_)
    for key_ in ("finish", "minimums"):
        blk = full["carton"].get(key_)
        if not isinstance(blk, dict) or any(v is not None and k not in ("lam_unit", "coat_unit", "metallic_paper_unit", "spot_uv_unit") and (isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0)
                                            for k, v in blk.items()):
            bad.append(f"carton.{key_}")
    cfin = full["carton"].get("finish") or {}
    for k_ in ("lam_unit", "coat_unit", "spot_uv_unit"):
        if cfin.get(k_) is not None and cfin.get(k_) not in LAM_UNITS:
            bad.append(f"carton.finish.{k_}")
    for p_, x_ in (("carton.packing_per_box", full["carton"].get("packing_per_box")), ("carton.strip_per_1000", full["carton"].get("strip_per_1000")),
                   ("carton.insert_fit_per_box", full["carton"].get("insert_fit_per_box")),
                   ("printing.digital_card_white_per_m2", full["printing"].get("digital_card_white_per_m2")),
                   ("printing.digital_card_quick_per_sheet", full["printing"].get("digital_card_quick_per_sheet")),
                   ("printing.screen_card_quick_per_sheet", full["printing"].get("screen_card_quick_per_sheet"))):
        if x_ is not None and (isinstance(x_, bool) or not isinstance(x_, (int, float)) or x_ < 0):
            bad.append(p_)
    cwst = full["carton"].get("wastage") or {}
    if cwst.get("mode") not in (None, "sheets") or cwst.get("cost_base") not in (None, "cost", "board") \
            or any(v is not None and k not in ("mode", "cost_base", "cost_by_qty") and (isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0) for k, v in cwst.items()) \
            or not _pct_ladder_ok(cwst.get("cost_by_qty")):                    # 8.4 (O2): its own ranges
        bad.append("carton.wastage")
    # 15 Dec (mono v5): the new Full-side numbers, each blank or 0 and up
    def neg_(x):
        return x is not None and (isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0)
    for root_ in ("carton", "making", "rigid"):          # Packing Full on every type
        cpk = (full.get(root_) or {}).get("packing")
        if cpk is not None and (not isinstance(cpk, dict) or any(neg_(v) for v in cpk.values())):
            bad.append(f"{root_}.packing")
    if full["making"].get("conversion_includes_packing") not in (None, True, False):
        bad.append("making.conversion_includes_packing")
    for k_ in ("lam_setup", "coat_setup"):
        if neg_(full["finishing"].get(k_)):
            bad.append(f"finishing.{k_}")
    capv = full["capability"]
    for key_ in ("finishes", "extras", "inserts"):
        byv = capv.get(key_ + "_by_type")
        if byv is not None and (not isinstance(byv, dict) or any(v is not None and not isinstance(v, list) for v in byv.values())):
            bad.append(f"capability.{key_}_by_type")
    pbv = capv.get("pantone_by_type")
    if pbv is not None and (not isinstance(pbv, dict) or any(v not in (None, True, False) for v in pbv.values())):
        bad.append("capability.pantone_by_type")
    for k_, v_ in (("carton.strip_offered", full["carton"].get("strip_offered")), ("carton.hand_paste", full["carton"].get("hand_paste")),
                   ("carton.folder_gluer.offered", (full["carton"].get("folder_gluer") or {}).get("offered")),
                   ("carton.folder_gluer.corner_gluing", (full["carton"].get("folder_gluer") or {}).get("corner_gluing")),
                   ("carton.folder_gluer.crash_lock", (full["carton"].get("folder_gluer") or {}).get("crash_lock")),
                   ("commercial.charges_tools", full["commercial"].get("charges_tools"))):
        if v_ not in (None, True, False):
            bad.append(k_)
    if neg_((full.get("rigid") or {}).get("max_colours")):
        bad.append("rigid.max_colours")
    for k_ in ("board_freight_pct", "sheeting_per_kg", "hang_tab_per_1000", "max_colours"):
        if neg_(full["carton"].get(k_)):
            bad.append(f"carton.{k_}")
    for k_ in ("corner4_per_1000", "corner6_per_1000"):
        if neg_((full["carton"].get("folder_gluer") or {}).get(k_)):
            bad.append(f"carton.folder_gluer.{k_}")
    for k_ in ("heavy_coverage_pct", "uv_offset_pct", "inline_coat_per_1000", "proof_inr", "board_offset_extra_pass", "board_heavy_coverage_pct", "corr_proof_inr", "board_offset_pantone_setup",
               "offset_makeready_extra", "flexo_makeready_extra", "board_offset_setup_extra"):
        if neg_(full["printing"].get(k_)):
            bad.append(f"printing.{k_}")
    if full["printing"].get("board_offset_plate_unit") not in (None, "plate", "m2"):
        bad.append("printing.board_offset_plate_unit")
    if ((full.get("rigid") or {}).get("print") or {}).get("offset_plate_unit") not in (None, "plate", "m2"):
        bad.append("rigid.print")
    cbi = full["carton"].get("bought_inserts")
    if cbi is not None and (not isinstance(cbi, dict) or any(neg_(v) for k, v in cbi.items() if k != "unit") or cbi.get("unit") not in (None, *INSERT_UNITS)):
        bad.append("carton.bought_inserts")
    coc = full["carton"].get("other_charges")
    if coc is not None and (not isinstance(coc, list) or any(not isinstance(c, dict) or c.get("basis") not in OTHER_BASIS or neg_(c.get("inr")) or c.get("inr") is None
                                                             for c in coc)):
        bad.append("carton.other_charges")
    wpb = full["carton"].get("window_per_box_by_qty")
    if wpb is not None and (not isinstance(wpb, list) or not all(isinstance(r_, dict) and _isnum(r_.get("min_qty")) and r_["min_qty"] >= 1 and _isnum(r_.get("value")) and r_["value"] >= 0 for r_ in wpb)):
        bad.append("carton.window_per_box_by_qty")
    cmeth = full["carton"].get("cut_methods")
    if cmeth is not None and (not isinstance(cmeth, list) or any(m not in CUT_METHOD_ROUTE for m in cmeth)):
        bad.append("carton.cut_methods")
    rr_ = full.get("rigid") if isinstance(full.get("rigid"), dict) else {}      # 15 Dec (rigid cutting)
    rcm = rr_.get("cut_methods")
    if rcm is not None and (not isinstance(rcm, list) or any(m not in RIGID_CUT_MACHINES for m in rcm)):
        bad.append("rigid.cut_methods")
    for key_ in ("die_cut", "digital_cut", "guillotine", "vgroove"):
        blk = rr_.get(key_)
        if blk is not None and (not isinstance(blk, dict) or any(v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0) for v in blk.values())):
            bad.append(f"rigid.{key_}")
    for key_ in ("board_cutter_max_mm", "cut_die"):
        v_ = rr_.get(key_)
        if v_ is not None and (isinstance(v_, bool) or not isinstance(v_, (int, float)) or v_ < 0):
            bad.append(f"rigid.{key_}")
    rwst = rr_.get("wastage")                                                   # 15 Dec (PANEL_MATRIX 8.2)
    if rwst is not None and (not isinstance(rwst, dict) or rwst.get("mode") not in (None, "sheets")
                             or any(rwst.get(k) is not None and (isinstance(rwst.get(k), bool) or not isinstance(rwst.get(k), (int, float)) or rwst[k] < 0)
                                    for k in ("cost_pct", "offset_per_colour", "lamination", "die_cut", "run_pct"))
                             or not _pct_ladder_ok(rwst.get("cost_by_qty"))):
        bad.append("rigid.wastage")
    cpb = rr_.get("cut_per_blank_by_qty")
    if cpb is not None and (not isinstance(cpb, list) or not all(isinstance(r_, dict) and _isnum(r_.get("min_qty")) and r_["min_qty"] >= 1 and _isnum(r_.get("value")) and r_["value"] >= 0 for r_ in cpb)):
        bad.append("rigid.cut_per_blank_by_qty")
    for key_ in ("rotary_die", "digital_cut"):
        blk = full["carton"].get(key_)
        if not isinstance(blk, dict) or any(v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0) for v in blk.values()):
            bad.append(f"carton.{key_}")
    rpr = (full.get("rigid") or {}).get("print")
    if not isinstance(rpr, dict) or any(v is not None and k not in ("offset_min_1000", "offset_plate_unit") and (isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0) for k, v in rpr.items()):
        bad.append("rigid.print")
    for p_, x_ in (("printing.screen_card_setup", full["printing"].get("screen_card_setup")), ("printing.screen_card_per_1000", full["printing"].get("screen_card_per_1000"))):
        if x_ is not None and (isinstance(x_, bool) or not isinstance(x_, (int, float)) or x_ < 0):
            bad.append(p_)
    if full["materials"]["wastage"].get("cost_base") not in (None, "cost", "board"):
        bad.append("materials.wastage.cost_base")
    if full["carton"].get("glue_includes_cutting") not in (None, True, False):
        bad.append("carton.glue_includes_cutting")
    combos = full["capability"].get("flute_combos")
    if combos is not None:
        if not isinstance(combos, list) or any(c not in COMBO_SPEC for c in combos):
            bad.append("capability.flute_combos")
        elif not combos and any(r in routes_offered(full) for r in ("corrugated", "litholam")):
            bad.append("capability.flute_combos")                   # flute board needs at least one construction
    ps = full["materials"].get("papers_stocked")
    if ps is not None and not _papers_ok(ps):
        bad.append("materials.papers_stocked")
    sh = full["materials"].get("kraft_shades")
    if sh is not None and (not isinstance(sh, list) or any(x not in KRAFT_SHADES for x in sh)):
        bad.append("materials.kraft_shades")
    se = full["materials"].get("kraft_shade_extra")
    if not isinstance(se, dict):
        bad.append("materials.kraft_shade_extra")
    else:
        bad += [f"materials.kraft_shade_extra.{k}" for k, v in se.items()
                if (k not in KRAFT_SHADES or k == "natural" or not (v is None or _isnum(v) and v >= 0))
                and f"materials.kraft_shade_extra.{k}" not in bad]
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
            if not isinstance(c, dict) or c.get("basis") not in OTHER_BASIS or c.get("applies") not in (None, "all", "corrugated", "carton", "rigid") \
                    or isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0:
                bad.append(f"other_charges.{i}")
    mats = full["capability"].get("materials")
    if mats is not None and (not isinstance(mats, list) or any(m not in MATERIALS for m in mats)
                             or not any(m in mats for m in ("corrugated", "carton", "rigid"))):   # at least one box type
        bad.append("capability.materials")                    # 15 Dec (R-D7): a rigid-only shop is allowed
    bad += _rigid_problems(full)
    dbm = full["capability"].get("designs_by_material")
    if dbm is not None and (not isinstance(dbm, dict) or any(k not in MATERIALS or not (v is None or isinstance(v, list))     # null = not set
                                                             for k, v in dbm.items())):
        bad.append("capability.designs_by_material")
    bks = full["capability"].get("carton_backings")
    if bks is not None and (not isinstance(bks, list) or any(m not in BACKINGS for m in bks)
                            or (isinstance(mats, list) and "carton" in mats and not bks)):   # cartons need a way
        bad.append("capability.carton_backings")
    boards = (full.get("carton") or {}).get("boards")
    for key, bd in (boards.items() if isinstance(boards, dict) else []):
        g = bd.get("gsm") if isinstance(bd, dict) else None
        unoffered = isinstance(bd, dict) and bd.get("offered") is False          # T6: a board with no GSM yet is simply not offered
        if not isinstance(g, list) or (not g and not unoffered) or any(isinstance(x, bool) or not isinstance(x, (int, float))
                                                   or not CARTON_GSM_RANGE[0] <= x <= CARTON_GSM_RANGE[1] for x in g):
            bad.append(f"carton.boards.{key}.gsm")
        gp = bd.get("gsm_prices") if isinstance(bd, dict) else None
        if gp is not None and (not isinstance(gp, dict) or any(not str(k).isdigit() or not (v is None or _isnum(v) and v >= 0)
                                                               for k, v in gp.items())):
            bad.append(f"carton.boards.{key}.gsm_prices")
        if isinstance(bd, dict) and bd.get("price_by") not in (None, "one", "gsm"):      # 17 Dec (PRICE_BASIS)
            bad.append(f"carton.boards.{key}.price_by")
    bad += _paper_problems(full)                                 # C2-C5: BF list, white-top by BF, duplex, inside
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
        for side in ("top_by_paper", "inner_by_paper"):         # 17 Dec (TOP_PAPERS G1): the liner in another paper, each cell optional
            cells = g.get(side)
            if cells is None:
                continue
            if not isinstance(cells, dict) or any(f not in LINER_FACES or not isinstance(c, dict) for f, c in cells.items()):
                bad.append(f"{p}.{side}")
                continue
            for f, c in cells.items():
                for k, (lo, hi) in (("gsm", GSM_RANGE), ("bf", BF_RANGE)):
                    x = c.get(k)
                    if x is not None and (isinstance(x, bool) or not _isnum(x) or not lo <= x <= hi or (k == "bf" and f != "white_top")):
                        bad.append(f"{p}.{side}.{f}.{k}")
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
    # 20 Dec (QUOTE_GAPS R1-R3): the Making % ladder, the size factors and printing ₹ a box
    lad_ok = lambda v, lo=0: v is None or (isinstance(v, list) and all(isinstance(x, dict) and _isnum(x.get("min_qty")) and x["min_qty"] >= 1    # noqa: E731
                                                                           and _isnum(x.get("value")) and x["value"] > lo for x in v))
    if not lad_ok(r.get("make_pct_by_qty")):
        bad.append("rigid.make_pct_by_qty")
    for k_ in ("make_small_x", "make_large_x"):
        if r.get(k_) is not None and not (_isnum(r[k_]) and 0 < r[k_] <= 5):
            bad.append(f"rigid.{k_}")
    pbx_ = r.get("print_box_by_qty")
    if pbx_ is not None and (not isinstance(pbx_, dict) or any(k_ not in ("1", "2", "4") or not lad_ok(v_, -1e-9) for k_, v_ in pbx_.items())):
        bad.append("rigid.print_box_by_qty")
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
                    or v.get("unit") == "kg" and not (_isnum(v.get("gsm")) and v["gsm"] > 0) \
                    or v.get("unit") == "sheet" and not (isinstance(v.get("sheet_in"), list) and len(v["sheet_in"]) == 2
                                                         and all(_isnum(x) and x > 0 for x in v["sheet_in"])) \
                    or v.get("hand_factor") is not None and not (_isnum(v["hand_factor"]) and 0.5 <= v["hand_factor"] <= 5):
                bad.append(f"rigid.wraps.{k}")
    bd = r.get("boards")                               # RIGID_BOARDS_MATRIX B1: each row a kind, a thickness, a GSM above 0 and a price
    if bd is not None and (not isinstance(bd, list) or any(not isinstance(x, dict) or x.get("kind", "greyboard") not in RIGID_BOARD_KINDS
            or _gb_key(x.get("mm")) is None or not rigid_geo.BOARD_MM[0] <= float(x["mm"]) <= rigid_geo.BOARD_MM[1]
            or (x.get("gsm") is not None and not (_isnum(x["gsm"]) and x["gsm"] > 0))
            or (x.get("per_kg") is not None and not (_isnum(x["per_kg"]) and x["per_kg"] >= 0)) for x in bd)):
        bad.append("rigid.boards")
    kp = r.get("kappa")
    if kp is not None and not isinstance(kp, dict):
        bad.append("rigid.kappa")
    for k, v in (kp if isinstance(kp, dict) else {}).items():
        key = _gb_key(k)
        if key is None or not rigid_geo.BOARD_MM[0] <= float(key) <= rigid_geo.BOARD_MM[1] or not isinstance(v, dict) \
                or not (_isnum(v.get("gsm")) and v["gsm"] > 0) or not (_isnum(v.get("per_kg")) and v["per_kg"] >= 0):
            bad.append(f"rigid.kappa.{k}")
    for typ_ in ("carton", "rigid"):                   # 15 Dec (8.4): each type's own margin ranges and minimum job value
        o_ = full.get(typ_) if isinstance(full.get(typ_), dict) else {}
        sl_ = o_.get("margin_by_qty")
        if sl_ is not None and (not isinstance(sl_, list) or not all(isinstance(x, dict) and _isnum(x.get("min_qty")) and x["min_qty"] >= 1
                                                                       and _isnum(x.get("margin_pct")) and 0 <= x["margin_pct"] <= 60 for x in sl_)):
            bad.append(f"{typ_}.margin_by_qty")
        for k_ in ("margin_pct", "min_job_value"):
            v_ = o_.get(k_)
            if v_ is not None and not (_isnum(v_) and v_ >= 0 and (k_ != "margin_pct" or v_ <= 60)):
                bad.append(f"{typ_}.{k_}")
    bt_ = (full.get("calibration") or {}).get("by_type")
    if bt_ is not None and (not isinstance(bt_, dict) or any(k not in ("corrugated", "carton", "rigid") or not (_isnum(v) and 0 < v <= 5) for k, v in bt_.items())):
        bad.append("calibration.by_type")
    for path in ("margin_pct", "reject_pct", "glue_per_m2"):
        v = r.get(path)
        if v is not None and not (_isnum(v) and 0 <= v <= (60 if path != "glue_per_m2" else 1000)):
            bad.append(f"rigid.{path}")
    if r.get("wrap_printed") not in (None, "here", "bought"):
        bad.append("rigid.wrap_printed")
    pw_ = r.get("printed_wrap_per_sheet")
    if pw_ is not None and not (_isnum(pw_) and 0 <= pw_ <= 10000):
        bad.append("rigid.printed_wrap_per_sheet")
    # 15 Dec (rigid v1, RE13): the new rigid numbers, each blank or 0 and up; slabs well-formed; units in their sets
    def neg(x):
        return x is not None and (isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0)
    for key_ in ("finish", "minimums"):
        blk = r.get(key_)
        if blk is not None and (not isinstance(blk, dict) or any(neg(v) for k, v in blk.items() if k not in ("lam_unit", "coat_unit", "metallic_paper_unit", "spot_uv_unit"))):
            bad.append(f"rigid.{key_}")
    for k_ in ("lam_unit", "coat_unit", "spot_uv_unit"):
        u_ = (r.get("finish") or {}).get(k_) if isinstance(r.get("finish"), dict) else None
        if u_ is not None and u_ not in LAM_UNITS:
            bad.append(f"rigid.finish.{k_}")
    for k_ in ("packing_per_box", "wrap_gap_mm", "board_freight_pct"):
        if neg(r.get(k_)):
            bad.append(f"rigid.{k_}")
    byd = r.get("make_per_box_by_design")
    if byd is not None and (not isinstance(byd, dict) or any(c not in RIGID_DESIGNS or neg(v) for c, v in byd.items())):
        bad.append("rigid.make_per_box_by_design")
    mq = r.get("make_per_box_by_qty")
    if mq is not None and (not isinstance(mq, list) or not all(isinstance(r_, dict) and _isnum(r_.get("min_qty")) and r_["min_qty"] >= 1
                                                                and _isnum(r_.get("value")) and r_["value"] >= 0 for r_ in mq)):
        bad.append("rigid.make_per_box_by_qty")
    for grp in ("inside", "extras", "inserts"):
        blk = r.get(grp)
        if not isinstance(blk, dict):
            bad.append(f"rigid.{grp}")
            continue
        bad += [f"rigid.{grp}.{k}" for k, v in blk.items() if neg(v)]
    mc = r.get("machine")
    if not isinstance(mc, dict):
        bad.append("rigid.machine")
    else:
        bad += [f"rigid.machine.{k}" for k in ("setup", "per_shell") if neg(mc.get(k))]
        for k in ("min_mm", "max_mm"):
            v = mc.get(k)
            if v is not None and not (isinstance(v, list) and len(v) == 2 and all(_isnum(x) and x > 0 for x in v)):
                bad.append(f"rigid.machine.{k}")
    w_ = (full.get("materials") or {}).get("wastage") or {}
    if neg(w_.get("stage_making_pct")):
        bad.append("materials.wastage.stage_making_pct")
    sm_ = w_.get("stage_making_by_qty")
    if sm_ is not None and (not isinstance(sm_, list) or not all(isinstance(r_, dict) and _isnum(r_.get("min_qty")) and _isnum(r_.get("pct")) and r_["pct"] >= 0 for r_ in sm_)):
        bad.append("materials.wastage.stage_making_by_qty")
    mins = (r.get("hand") or {}).get("minutes")
    if mins is not None and (not isinstance(mins, dict) or any(c not in RIGID_DESIGNS or not (_isnum(v) and 0 <= v <= 600)
                                                               for c, v in mins.items() if v is not None)):
        bad.append("rigid.hand.minutes")
    t_ = r.get("turn_in_mm")
    if _isnum(t_) and not rigid_geo.TURN_IN_MM[0] <= t_ <= rigid_geo.TURN_IN_MM[1]:
        bad.append("rigid.turn_in_mm")
    c_ = r.get("lid_clear_mm")
    if _isnum(c_) and c_ > 5:
        bad.append("rigid.lid_clear_mm")
    for rk_, kk_ in RIGID_K.items():                                         # 17 Dec (RIGID_SIX K1-K6)
        v_ = r.get(rk_)
        lo_, hi_ = rigid_geo.K_RANGE[kk_]
        if v_ is not None and (isinstance(v_, bool) or not _isnum(v_) or not lo_ <= (v_ / 100 if rk_ == "lid_depth_pct" else v_) <= hi_):
            bad.append(f"rigid.{rk_}")
    for k_, hi_ in (("corner_tab_mm", 30), ("sleeve_overlap_mm", 40), ("cover_overhang_len_mm", 15), ("cover_overhang_dep_mm", 15), ("hinge_play_mm", 5)):         # 17 Dec (RIGID_WRAPS C1 / C2 / O1)
        v_ = r.get(k_)
        if v_ is not None and (isinstance(v_, bool) or not _isnum(v_) or not 0 <= v_ <= hi_):
            bad.append(f"rigid.{k_}")
    wg_ = ((full.get("capability") or {}).get("rigid") or {}).get("wrap_gsms")      # W1: {wrap: [gsm]}
    if wg_ is not None and (not isinstance(wg_, dict) or any(k not in WRAP_LABEL or v is not None and (not isinstance(v, list) or any(not _isnum(x) or not 40 <= x <= 600 for x in v))
                                                              for k, v in wg_.items())):     # null = its one GSM
        bad.append("capability.rigid.wrap_gsms")
    for k_, w_ in ((r.get("wraps") or {}).items() if isinstance(r.get("wraps"), dict) else []):      # W2: One rate | By GSM
        if isinstance(w_, dict) and (w_.get("price_by") not in (None, "one", "gsm") or w_.get("gsm_rates") is not None and (
                not isinstance(w_["gsm_rates"], dict) or any(not str(g).isdigit() or v is not None and (isinstance(v, bool) or not _isnum(v) or v < 0) for g, v in w_["gsm_rates"].items()))):
            bad.append(f"rigid.wraps.{k_}")
    cap = (full.get("capability") or {}).get("rigid")
    if not isinstance(cap, dict):
        return bad + ["capability.rigid"]
    for key, ok in (("greyboard", lambda x: _gb_key(x) is not None and rigid_geo.BOARD_MM[0] <= float(_gb_key(x)) <= rigid_geo.BOARD_MM[1]),
                    ("wraps", lambda x: x in WRAP_LABEL), ("closures", lambda x: x in RIGID_CLOSURES[1:]),
                    ("inserts", lambda x: x in RIGID_INSERTS)):
        v = cap.get(key)
        if not isinstance(v, list) or any(not ok(x) for x in v):
            bad.append(f"capability.rigid.{key}")
    ln_ = cap.get("linings")                            # 15 Dec (R2): None (never answered) or a list of "paper" / "gold"
    if ln_ is not None and (not isinstance(ln_, list) or any(x not in ("paper", "gold") for x in ln_)):
        bad.append("capability.rigid.linings")
    kp_ = cap.get("kappa")                              # 15 Dec (R1): None (never answered) or a list of thicknesses, like greyboard
    if kp_ is not None and (not isinstance(kp_, list) or any(_gb_key(x) is None or not rigid_geo.BOARD_MM[0] <= float(_gb_key(x)) <= rigid_geo.BOARD_MM[1] for x in kp_)):
        bad.append("capability.rigid.kappa")
    if cap.get("make") not in RIGID_MAKE:
        bad.append("capability.rigid.make")
    by = (full.get("capability") or {}).get("designs_by_material")
    if isinstance(by, dict) and isinstance(by.get("rigid"), list) and any(c not in RIGID_DESIGNS for c in by["rigid"]):
        bad.append("capability.designs_by_material.rigid")
    return bad


def _paper_problems(full):
    """C2-C5 checks: the BF list (whole, 10-45 BF), white-top by BF, duplex rates and back, the white inside paper, and
    each grade's BS per ply. Blank optional rates are fine."""
    m, bad = full["materials"], []
    pb = m.get("paper_bf")
    if not isinstance(pb, dict) or not pb:
        bad.append("materials.paper_bf")
    else:
        for k, v in pb.items():
            if not str(k).isdigit() or not BF_RANGE[0] <= int(k) <= BF_RANGE[1]:
                bad.append(f"materials.paper_bf.{k}")
            elif isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
                bad.append(f"materials.paper_bf.{k}")
    if m.get("paper_bf_whole") not in (None, True, False):
        bad.append("materials.paper_bf_whole")
    wt = m.get("white_top_by_bf")
    if wt is not None and not isinstance(wt, dict):
        bad.append("materials.white_top_by_bf")
    elif isinstance(wt, dict):
        bad += [f"materials.white_top_by_bf.{k}" for k, v in wt.items()
                if not str(k).isdigit() or (v is not None and (not _isnum(v) or v < 0))]
    pb_ = m.get("price_by")                                           # 17 Dec (PRICE_BASIS S1)
    if pb_ is not None and (not isinstance(pb_, dict) or any(k not in PRICE_BY or v is not None and v not in PRICE_BY[k] for k, v in pb_.items())):     # null = as before
        bad.append("materials.price_by")
    for f in ("duplex_grey_by_gsm", "duplex_white_by_gsm"):          # 17 Dec (TOP_PAPERS D2)
        t = m.get(f)
        if t is not None and not isinstance(t, dict):
            bad.append(f"materials.{f}")
        elif isinstance(t, dict):
            bad += [f"materials.{f}.{k}" for k, v in t.items() if k not in DUPLEX_BANDS or (v is not None and (isinstance(v, bool) or not _isnum(v) or v < 0))]
    for f in ("duplex_grey_by_bf", "duplex_white_by_bf"):
        t = m.get(f)
        if t is not None and not isinstance(t, dict):
            bad.append(f"materials.{f}")
        elif isinstance(t, dict):
            bad += [f"materials.{f}.{k}" for k, v in t.items() if not str(k).isdigit() or (v is not None and (isinstance(v, bool) or not _isnum(v) or v < 0))]
    for f in ("duplex_per_kg", "duplex_white_back_per_kg", "duplex_grey_per_kg"):
        x = m.get(f)
        if x is not None and (not _isnum(x) or x < 0):
            bad.append(f"materials.{f}")
    if m.get("duplex_back") not in ("grey", "white"):
        bad.append("materials.duplex_back")
    for key_ in ("max_colours_by_method", "pantone_by_method"):          # 17 Dec (F3): {box type: {method: value}}
        v_ = ((full or {}).get("capability") or {}).get(key_)
        if v_ is None:
            continue
        ok_ = isinstance(v_, dict) and all(t in ("corrugated", "carton", "rigid") and (m is None or isinstance(m, dict) and all(
            k in PRINT_RULE_METHODS and (x is None or (isinstance(x, bool) if key_ == "pantone_by_method" else (_isnum(x) and 0 < x <= 12)))
            for k, x in m.items())) for t, m in v_.items())     # null = not set
        if not ok_:
            bad.append(f"capability.{key_}")
    for key, allowed in (("outside_faces", OUTSIDE_FACES), ("inside_faces", INSIDE_FACES)):          # 14 Dec
        v = full["capability"].get(key)
        if v is not None and (not isinstance(v, list) or any(x not in allowed for x in v)):
            bad.append(f"capability.{key}")
    for k in ("sheet_trim_mm", "sheet_end_trim_mm", "sheet_gap_mm", "sheet_gripper_mm"):          # 14 Dec: a sheet margin is 0 to 200 mm
        v = full["geometry"].get(k)
        if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 200):
            bad.append(f"geometry.{k}")
    for k in ("trim_mm", "gap_mm", "gripper_mm"):                         # 15 Dec: the carton's own press-sheet margins
        v = (full["carton"].get("layout") or {}).get(k)
        if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 200):
            bad.append(f"carton.layout.{k}")
    dg = full["materials"].get("duplex_grey_per_kg")
    if dg is not None and (isinstance(dg, bool) or not isinstance(dg, (int, float)) or dg < 0):
        bad.append("materials.duplex_grey_per_kg")
    if m.get("inside_paper") not in ("white_top", "duplex"):
        bad.append("materials.inside_paper")
    if full["capability"].get("white_inside") not in (True, False, None):
        bad.append("capability.white_inside")
    for key, g in (m.get("grades") or {}).items():
        bs = g.get("bs") if isinstance(g, dict) else None
        if bs is None:
            continue
        if not isinstance(bs, dict):
            bad.append(f"materials.grades.{key}.bs")
            continue
        bad += [f"materials.grades.{key}.bs.{k}" for k, v in bs.items()
                if str(k) not in {str(p) for p in PLIES} or (v is not None and (not _isnum(v) or not BS_RANGE[0] <= v <= BS_RANGE[1]))]
    return bad


def full_rate_card(rc):
    """Defaults + the factory's card. Cards saved before operations and paper grades existed are
    converted from their old fields, so nothing published earlier changes its prices."""
    rc = rc or {}
    full = deep_merge(DEFAULT_RATE_CARD, rc)
    cg = ((rc.get("carton") or {}).get("layout") or {}).get("gripper_mm")      # M5: a carton gripper typed before is the offset press's
    if _isnum(cg) and not _isnum((rc.get("geometry") or {}).get("press_gripper_mm")):
        full["geometry"]["press_gripper_mm"] = cg
    if isinstance((full.get("carton") or {}).get("layout"), dict):
        full["carton"]["layout"]["gripper_mm"] = None
    old_fn = rc.get("finishing") or {}
    if "lam_unit" not in old_fn and ("gloss_lam_per_m2" in old_fn or "matte_lam_per_m2" in old_fn):
        full["finishing"]["lam_unit"] = "m2"         # saved before lamination was priced per sq inch: rates are per m²
        for k_, v_ in LAM_M2_DEFAULTS.items():       # a rate the card left out: the per-m² default it had then
            if k_ not in old_fn:
                full["finishing"][k_] = v_
    coc = (rc.get("carton") or {}).get("other_charges")
    if isinstance(coc, list) and coc:                 # 15 Dec (panel matrix M4): the carton's own list joins the one list, "applies to: mono carton"
        full["other_charges"] = list(full.get("other_charges") or []) + [{**c, "applies": "carton"} for c in coc if isinstance(c, dict)]
        full["carton"]["other_charges"] = []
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
    own_bf = old_mat.get("paper_bf")                 # C4 merge trap: the factory's whole BF list replaces the defaults
    # 20 Dec (user): a BF listed without a price is not used: its stocked GSMs build nothing (a BF not listed at all still prices at the next one up)
    full["materials"]["paper_bf_unpriced"] = sorted(str(k) for k, v in own_bf.items() if v is None) \
        if old_mat.get("paper_bf_whole") is True and isinstance(own_bf, dict) else []
    if old_mat.get("paper_bf_whole") is True and isinstance(own_bf, dict):
        table = {str(k): v for k, v in own_bf.items() if v is not None}
        if table:                                    # (an empty list can't price paper: keep the defaults)
            full["materials"]["paper_bf"] = table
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
    # One corrugation input: the quantity ladder (FLOW_V2 Stage 2). A card with only the old single rate, or a ladder
    # that starts above 1 box, gets that rate as its first row from 1 box, so it prices exactly as before.
    lad = full["making"].get("corrugation_by_qty")
    if isinstance(lad, list) and not any(isinstance(sl, dict) and sl.get("min_qty") == 1 for sl in lad):
        full["making"]["corrugation_by_qty"] = [{"min_qty": 1, "per_kg": full["making"]["corrugation_per_kg"]}] + lad
    pbt = (rc.get("capability") or {}).get("print_methods_by_type")          # 15 Dec: per box type; it can only narrow print_methods (the page keeps that as the union)
    glob = [m for m in PRINT_ALL if m in (cap.get("print_methods") or [])]
    by = {k: list(glob) for k in ("corrugated", "carton", "rigid")}
    if isinstance(pbt, dict):
        for k in by:                                     # 17 Dec (AUDIT_FIX_MATRIX_1 B2, F7): a card with per-type lists: one left blank = No print
            by[k] = [m for m in glob if m in pbt[k]] if isinstance(pbt.get(k), list) else []
    for k in ("carton", "rigid"):                        # B3: a carton or rigid box is never printed flexo
        by[k] = [m for m in by[k] if m != "flexo"]
    cap["print_methods_by_type"] = {k: ["none"] + v for k, v in by.items()}
    full["modes"] = node_modes(rc, full)                 # 13 Dec: which side of each tick node prices (all "detail" for a saved card)
    if isinstance(full.get("rigid"), dict) and full["rigid"].get("cut_methods") is None:
        full["rigid"]["cut_methods"] = ["board", "flat"]      # 15 Dec (rigid cutting): never answered = what it priced
    made_ = materials_offered(full)
    if isinstance(full.get("rigid"), dict) and "rigid" in made_ and ("carton" in made_ or "corrugated" in made_):
        rigid_cut_written_out(full, rc)          # with neither, there is no rate it could have seen: its own are asked before publishing
    if cap.get("flute_combos") == []:                    # 17 Dec (FACTORY_SCREEN_MATRIX F5): walls left blank: assumed, shown in Quote a job
        cap["flute_combos"], cap["flutes"], cap["plies"] = list(ASSUMED_COMBOS), ["B", "C"], [3, 5]
    if cap.get("outside_faces") is None:                 # 14 Dec: the faces written out, worked out from the old settings (same offer)
        cap["outside_faces"] = outside_faces(full)
    if cap.get("inside_faces") is None:
        cap["inside_faces"] = inside_faces(full)
    # 19 Dec (BOARD_FROM_STOCK_MATRIX B1-B4, B9): the four strengths are ours, built from the stock (else the default papers);
    # grades a factory typed are not read. A Quote a job custom grade (JOB_GRADE) is the one kept.
    gr = {k: strength_grade(full, k, raw_grades.get(k)) for k in BS_LEVELS}
    if isinstance(grades.get(JOB_GRADE), dict):
        gr[JOB_GRADE] = grades[JOB_GRADE]
    full["materials"]["grades"] = gr
    return full


# ---------------------------------------------------------------- Quotation tree: modes and the effective card (13 Dec)
# Each tick node of the tree (quote_tree.TREE) is on its summary ("simple") or its detail. A card saved before this change has
# no `modes`: every node is "detail", which prices exactly as before. conversion, wastage and tooling mirror an existing key
# (quote_tree.MIRROR). The factory's detail values are never overwritten: the engine prices from effective_card(), a copy.

def node_modes(raw, full=None):
    """{tick node id: "simple" | "detail"} for a card."""
    full = full or deep_merge(DEFAULT_RATE_CARD, raw or {})
    saved = (raw or {}).get("modes")
    saved = saved if isinstance(saved, dict) else {}
    out = {}
    for nid in quote_tree.TICK_IDS:
        if nid in quote_tree.MIRROR:
            path, simple = quote_tree.MIRROR[nid]
            out[nid] = "simple" if _get_path(full, path) == simple else "detail"
        else:
            out[nid] = "simple" if saved.get(nid) == "simple" else "detail"
    if "rigid_cut" in out and saved.get("rigid_cut") not in ("simple", "detail"):
        # 15 Dec (rigid cutting): never answered = the side its wraps priced on: a cutting Quick (the carton's, or Corrugated's punching) if one applied
        cq = ((full.get("carton") or {}).get("die_cut") or {}).get("simple_per_sheet_by_qty")
        pq = ((full.get("operations") or {}).get("die_cut") or {}).get("simple_per_sheet_by_qty")
        out["rigid_cut"] = "simple" if (out.get("carton_die") == "simple" and cq) or (out.get("punching") == "simple" and pq) else "detail"
    if isinstance(full.get("rigid"), dict):           # rigid hand work: per piece (summary) unless a day's wage is set (labour time, detail)
        out["rigid_hand"] = "detail" if _isnum(((full["rigid"].get("hand") or {}).get("labour_day_inr"))) else "simple"
    return out


def _t_paper_extras(c):                  # kraft only: our take-up; starch is inside conversion
    m, d = c["materials"], DEFAULT_RATE_CARD["materials"]
    for k in ("paper_gsm_extra",):                        # take-up is the factory's own corrugator setting now (Factory & capability)
        if k in d:
            m[k] = copy.deepcopy(d[k])
    m["starch_gsm"] = 0


def _t_slotting(c):                      # one combined slotting-and-creasing pass
    for k in ("cutter_creaser", "slotter", "creaser", "printer_slotter"):
        if isinstance(c["operations"].get(k), dict):
            c["operations"][k]["offered"] = False


def _t_stitching(c):                     # a rate a joint; no wire by the kilo
    o = c["operations"].get("stitch")
    if isinstance(o, dict):
        for w in ("gi", "copper", "nickel"):
            o[w + "_per_kg"] = None


def _t_sheet_size(c):                    # our standard sheet settings
    g, d = c["geometry"], DEFAULT_RATE_CARD["geometry"]
    for k in ("sheet_trim_mm", "sheet_end_trim_mm", "sheet_gap_mm", "sheet_gripper_mm", "glue_flap_mm", "blank_allowance_by_ply", "allowance_by_family",
              "max_ups", "min_sheet_mm"):
        if k in d:
            g[k] = copy.deepcopy(d[k])
    c["capability"]["split_big_boxes"] = DEFAULT_RATE_CARD["capability"].get("split_big_boxes", True)


def _t_print_waste(c):
    for k in ("print_wastage_pct", "finish_wastage_pct", "lamination_wastage_pct"):
        c["materials"][k] = None


def _t_packing(c):
    c["making"]["packing_per_box"] = 0


def _t_finish_minimums(c):
    sm = c.get("step_minimums")
    if isinstance(sm, dict):
        for k in ("laminate", "varnish", "spot_uv", "foil", "emboss", "metallic_ink"):
            sm[k] = None


def _t_hot_foil(c):                      # foil by the run and the block, not by the square inch
    for k in ("foil_per_sq_in", "foil_block_per_sq_in", "foil_min_block"):
        c["finishing"][k] = None


def _t_other_charges(c):
    c["other_charges"] = []


def _t_delivery(c):                      # ex-works: freight at actuals; no priced sample
    fr = c["commercial"].get("freight")
    if isinstance(fr, dict):
        for k in ("local", "state", "national"):
            fr[k] = None
    c["commercial"]["sample_inr"] = None


def _t_packing_retired(c):               # "Packing: inside conversion" (retired): packing 0, and the tick now sits on Conversion
    c["making"]["packing_per_box"] = 0
    if c["making"].get("conversion_mode") == "constant":
        c["making"]["conversion_includes_packing"] = True


def _t_die_cost_retired(c):              # "Die cost: one price" (retired): that price is the die, with no rule rates
    dc = c["operations"].get("die_cut")
    if isinstance(dc, dict) and _isnum(dc.get("die_flat")):
        dc.update(die_base=dc["die_flat"], cut_per_inch=0, crease_per_inch=0, perf_per_inch=0)


# 15 Dec (panel matrix): ticks no longer on the page. A card saved on their simple side keeps that meaning, so its prices don't move.
RETIRED_TICKS = {"sheet_size": _t_sheet_size, "finish_minimums": _t_finish_minimums, "packing": _t_packing_retired, "die_cost": _t_die_cost_retired}

STATIC_SIMPLE = {"paper_extras": _t_paper_extras, "slotting": _t_slotting, "stitching": _t_stitching, "sheet_size": _t_sheet_size,
                 "print_waste": _t_print_waste, "packing": _t_packing, "finish_minimums": _t_finish_minimums, "hot_foil": _t_hot_foil,
                 "other_charges": _t_other_charges, "delivery": _t_delivery}


ASSUMED_COMBOS = ("B", "BC")
CORR_CUT_OPS = ("slot_crease", "cutter_creaser", "slotter", "creaser", "printer_slotter", "die_cut", "rotary_die", "digital_cut")
CORR_JOIN_OPS = ("side_glue", "stitch", "tape_joint", "lock_bottom")


def machines_assumed(full):
    """17 Dec (FACTORY_SCREEN_MATRIX F4, F8): the box types whose machines the factory left unticked, so the pricing copy assumes them:
    corrugated: cutting and joining inside the conversion rate; mono carton: a flat die; rigid: board cutter + flat die (as before)."""
    out = []
    made = materials_offered(full)
    ops = full.get("operations") or {}
    if "corrugated" in made and not any((ops.get(k) or {}).get("offered") for k in CORR_CUT_OPS + CORR_JOIN_OPS):
        out.append("corrugated")
    if "carton" in made and (full.get("carton") or {}).get("cut_methods") == []:      # never answered (None) already prices a flat die
        out.append("carton")
    if "carton" in made and "corrugated" not in made and "flute" in (_backings(full.get("capability") or {}) or []) \
            and not any((ops.get(k) or {}).get("offered") for k in CORR_CUT_OPS):      # cartons on flute: Die punching (flat die) unticked
        out.append("flute_carton")
    if "rigid" in made and (full.get("rigid") or {}).get("cut_methods") == []:        # every rigid cutter unticked: board cutter + flat die
        out.append("rigid")
    return out


def _assume_machines(full):
    """The pricing copy only: never written to the card, so the Factory page shows nothing ticked."""
    a = machines_assumed(full)
    if not a:
        return full
    full = copy.deepcopy(full)
    if "corrugated" in a:
        for k in ("slot_crease", "die_cut", "side_glue", "stitch", "tape_joint", "lock_bottom"):
            full["operations"].setdefault(k, {})["offered"] = True
        full["making"]["conversion_includes_cutting"] = full["making"]["conversion_includes_joining"] = True
    if "carton" in a:
        full.setdefault("carton", {})["cut_methods"] = ["flat"]
    if "flute_carton" in a:
        full["operations"].setdefault("die_cut", {})["offered"] = True
    if "rigid" in a:
        full["rigid"]["cut_methods"] = ["board", "flat"]
    return full


def effective_card(rate_card):
    """The card the engine prices from: full_rate_card, with every node on its summary standing in for its detail. A card
    with no node on summary comes back unchanged (today's prices). 17 Dec: machines left unticked are assumed (_assume_machines)."""
    full = _assume_machines(full_rate_card(rate_card))
    on = [k for k in STATIC_SIMPLE if full["modes"].get(k) == "simple"]
    saved = (rate_card or {}).get("modes") if isinstance((rate_card or {}).get("modes"), dict) else {}
    retired = [k for k in RETIRED_TICKS if saved.get(k) == "simple" and k not in on]
    if not on and not retired:
        return full
    full = copy.deepcopy(full)
    for k in on:
        STATIC_SIMPLE[k](full)
    for k in retired:                     # 15 Dec (panel matrix): a tick that left the page keeps what its saved side meant
        RETIRED_TICKS[k](full)
    return full


def outside_folder_gluer(geo, rc):
    """15 Dec: the carton's flat blank is outside the folder-gluer's smallest or largest blank (carton.folder_gluer.min_mm / max_mm, each
    [w, l]; either may be blank). Compared longest side to longest side, so the way the blank lies doesn't matter."""
    fg = (rc.get("carton") or {}).get("folder_gluer") or {}
    bl = sorted(geo.get("blank_mm") or [])
    for key, low in (("min_mm", True), ("max_mm", False)):
        lim = fg.get(key)
        if isinstance(lim, (list, tuple)) and len(lim) == 2 and all(_isnum(x) and x > 0 for x in lim) and len(bl) == 2:
            lim = sorted(lim)
            if any((b < l_ - 0.5) if low else (b > l_ + 0.5) for b, l_ in zip(bl, lim)):
                return True
    return False


def _with_own(rc, c, prefix):
    """15 Dec: a box type's own finishing, effects, minimums and packing (c = rc["carton"] or rc["rigid"]) laid over the shared ones, where given.
    The ticks of its own cards decide which side prices (<prefix>_foil, _finish_min, _effects_min)."""
    modes = rc.get("modes") or {}
    fin = {k: v for k, v in (c.get("finish") or {}).items() if v is not None}
    mins = {k: v for k, v in (c.get("minimums") or {}).items() if v is not None}
    foil_m = modes.get(f"{prefix}_foil")          # 15 Dec (panel matrix): Hot foil is the one row with a tick (run + block, or by area)
    if foil_m == "simple" and (_isnum(fin.get("foil_per_1000")) or c.get("finish")):
        fin.update(foil_per_sq_in=None, foil_block_per_sq_in=None)          # run and block, not by area (own or shared)
    elif foil_m == "detail":
        fin.pop("foil_per_1000", None); fin.pop("foil_block", None)
    pack, strip, fit = c.get("packing_per_box"), c.get("strip_per_1000"), c.get("insert_fit_per_box")
    pack_q = c.get("packing_by_qty") if isinstance(c.get("packing_by_qty"), list) and c.get("packing_by_qty") else None   # 19 Dec
    if not (fin or mins or _isnum(pack) or pack_q or _isnum(strip) or _isnum(fit)):
        return rc
    out = dict(rc)
    if fin:
        shared = rc["finishing"]
        merged = {**shared, **fin}
        # an own unit applies to the own rates only: a rate left blank keeps the shared one, restated in the own unit
        for unit_key, keys in (("lam_unit", LAMINATIONS), ("coat_unit", COATINGS), ("spot_uv_unit", ("spot_uv",))):
            cu, su = merged.get(unit_key, "m2"), shared.get(unit_key, "m2")
            if cu != su:
                for f_ in keys:
                    k_ = f_ + "_per_m2"
                    if k_ not in fin and _isnum(shared.get(k_)):
                        merged[k_] = _unit_to_m2(shared[k_], su) / _unit_to_m2(1, cu)
        out["finishing"] = merged
    if mins:
        out["step_minimums"] = {**(rc.get("step_minimums") or {}), **mins}
    if _isnum(pack) or pack_q:                        # 19 Dec (PACKING_BY_QTY): its own ladder or its own single rate, never the shared ladder
        out["making"] = {**rc["making"], "packing_per_box": pack if _isnum(pack) else rc["making"]["packing_per_box"], "packing_by_qty": pack_q}
    ops_ = dict(rc["operations"])
    if _isnum(strip) and isinstance(ops_.get("strip"), dict):
        ops_["strip"] = {**ops_["strip"], "per_1000": strip}
    if _isnum(fit) and isinstance(ops_.get("hand_assembly"), dict):
        ops_["hand_assembly"] = {**ops_["hand_assembly"], "per_box": fit}
    out["operations"] = ops_
    return out


def with_carton_own(rc, s, q):
    """15 Dec (mono v4): a card carton prices on its own finishing, effects, minimums, packing, stripping and fitting where given."""
    return _with_own(rc, rc.get("carton") or {}, "carton") if _card(s) else rc


def with_rigid_print(rc):
    """15 Dec: a rigid wrap's own printing rates (rigid.print, the same keys as printing) laid over the shared ones; a blank key keeps the shared
    rate, so a card without them prices as before."""
    own = {k: v for k, v in ((rc.get("rigid") or {}).get("print") or {}).items() if v is not None}
    if not own:
        return rc
    out = dict(rc)
    out["printing"] = {**rc["printing"], **own}
    if "offset_makeready" in own and "offset_makeready_extra" not in own:      # E4: its own first colour, no extra: the same as its first
        out["printing"]["offset_makeready_extra"] = None
    return out


def with_offset_quick(rc, node="carton_offset"):
    """15 Dec (mono v3): the offset Quick form (₹ a sheet a colour, a plate a colour, optionally 1,000 sheets at least) when it is the side that prices
    and the factory gave the rate; its make-ready, plate unit and minimum are detail rows and don't apply. Card cartons and rigid wraps share it.
    rc itself otherwise."""
    pr_ = rc["printing"]
    if (rc.get("modes") or {}).get(node) != "simple" or not _isnum(pr_.get("offset_quick_per_sheet")):
        return rc
    per1000 = pr_["offset_quick_per_sheet"] * 1000
    out = dict(rc)
    out["printing"] = {**pr_, "offset_per_1000": per1000, "offset_makeready": 0, "offset_plate_unit": "plate",
                       "offset_slabs": {"1000": per1000} if pr_.get("offset_min_1000") else None}
    out["step_minimums"] = {**(rc.get("step_minimums") or {}), "offset": 0}
    return out


def glue_includes_cutting(s, rc, q):
    """15 Dec (mono v3): the carton Gluing summary also covers punching (one ₹ a carton, as a manufacturer quotes it): true when the
    factory ticked it, Gluing is on its summary with a rate at this quantity, and the design has a joint to glue."""
    cr = rc.get("carton") or {}
    return bool(_card(s) and cr.get("glue_includes_cutting") is True and (rc.get("modes") or {}).get("carton_glue") == "simple"
                and _slab_value(cr.get("glue_per_box_by_qty"), q, "value", None) is not None and joint_ops_for(s))


def with_glue_includes_cutting(rc, s, q):
    """rc with every die-cutting running rate and minimum at 0, so Cutting prices only its die (a one-time tool). rc itself when the
    Gluing summary does not cover punching."""
    if not glue_includes_cutting(s, rc, q):
        return rc
    out = dict(rc)
    ops = out["operations"] = dict(rc["operations"])
    for k, zero in (("die_cut", {"setup": 0, "per_1000": 0, "per_kg": 0, "segregation_per_1000": 0}),
                    ("rotary_die", {"setup": 0, "per_1000": 0, "per_kg": 0}), ("digital_cut", {"setup": 0, "per_sheet": 0, "per_kg": 0}),
                    ("strip", {"per_1000": 0})):
        if isinstance(ops.get(k), dict):
            ops[k] = {**ops[k], **zero}
    out["step_minimums"] = {**(rc.get("step_minimums") or {}), "die_cut": 0, "rotary_die": 0, "digital_cut": 0, "carton_die_cut": 0}
    return out


def with_summary_rates(rc, q, carton=False):
    """The rates a summary row gives by quantity (boxes), read at q: punching a sheet, the die, joining a box. A blank
    row leaves the card's own rates (our typical values) in force. Returns rc itself when no such node is on summary."""
    modes = rc.get("modes") or {}
    if not any(modes.get(k) == "simple" for k in ("punching", "die_cost", "joining", "carton_die", "carton_offset", "carton_digital", "carton_screen", "carton_window")):
        return rc
    out = with_offset_quick(rc) if carton else dict(rc)
    if carton:                                        # 15 Dec (mono v4): the Digital, Screen and Window Quick forms on card
        p2 = dict(out["printing"])
        if modes.get("carton_digital") == "simple" and _isnum(p2.get("digital_card_quick_per_sheet")):
            p2.update(_digital_sheet=p2["digital_card_quick_per_sheet"], digital_card_setup=0, digital_card_white_per_m2=0, digital_white_per_m2=0)
        if modes.get("carton_screen") == "simple" and _isnum(p2.get("screen_card_quick_per_sheet")):
            p2.update(screen_card_per_1000=p2["screen_card_quick_per_sheet"] * 1000, screen_card_setup=0)
            out["step_minimums"] = {**(out.get("step_minimums") or rc.get("step_minimums") or {}), "screen_card": 0, "screen": 0}
        out["printing"] = p2
        wq = _slab_value((rc.get("carton") or {}).get("window_per_box_by_qty"), q, "value", None)
        if modes.get("carton_window") == "simple" and wq is not None and isinstance(rc["operations"].get("window_patch"), dict):
            out["operations"] = {**rc["operations"], "window_patch": {**rc["operations"]["window_patch"], "per_box": wq, "film_per_m2": 0, "setup": 0}}
    ops = out["operations"] = dict(out.get("operations") or rc["operations"])
    dc = ops.get("die_cut") or {}
    cdie = (rc.get("carton") or {}).get("die_cut") or {}
    if carton and modes.get("carton_die") == "simple" and _slab_value(cdie.get("simple_per_sheet_by_qty"), q, "value", None) is not None:
        dc = {**dc, "simple_per_sheet_by_qty": cdie["simple_per_sheet_by_qty"], "simple_die": cdie.get("simple_die")}      # the carton line's own summary
        ops["die_cut"] = dc
        out["step_minimums"] = {**(out.get("step_minimums") or rc.get("step_minimums") or {}), "die_cut": 0, "rotary_die": 0, "digital_cut": 0, "carton_die_cut": 0}
        modes = {**modes, "punching": "simple"}
    if modes.get("punching") == "simple":
        rate = _slab_value(dc.get("simple_per_sheet_by_qty"), q, "value", None)
        if rate is not None:
            ops["die_cut"] = {**dc, "die_base": _num(dc.get("simple_die")), "cut_per_inch": 0, "crease_per_inch": 0, "perf_per_inch": 0,
                              "setup": 0, "per_1000": rate * 1000, "per_kg": 0, "segregation_per_1000": 0, "basis": "sheets"}
            if isinstance(ops.get("rotary_die"), dict):
                ops["rotary_die"] = {**ops["rotary_die"], "die_base": _num(dc.get("simple_die")), "rule_per_inch": 0, "setup": 0,
                                     "per_1000": rate * 1000, "per_kg": 0}
            if isinstance(ops.get("digital_cut"), dict):
                ops["digital_cut"] = {**ops["digital_cut"], "setup": 0, "per_sheet": rate, "per_kg": 0}
            if isinstance(ops.get("strip"), dict):
                ops["strip"] = {**ops["strip"], "per_1000": 0}
    elif modes.get("die_cost") == "simple" and _isnum(dc.get("die_flat")):
        ops["die_cut"] = {**dc, "die_base": dc["die_flat"], "cut_per_inch": 0, "crease_per_inch": 0, "perf_per_inch": 0}
    if modes.get("joining") == "simple":
        v = _slab_value(rc["making"].get("joint_per_box"), q, "value", None)
        if v is not None:
            for j in ("side_glue", "stitch", "tape_joint", "lock_bottom"):
                if isinstance(ops.get(j), dict):
                    ops[j] = {**ops[j], "per_box": v}
            if isinstance(ops.get("stitch"), dict):        # 20 Dec (audit): the Quick rate is a joint, all in: no pin count, no pin price on top
                ops["stitch"] = {**ops["stitch"], "unit": "joint", **{f"{w}{suf}": None for w in STITCH_WIRES for suf in ("_per_kg", "_per_1000")}}
    return out


def _print_summary(rc, s, carton, pm, q):
    """(₹ a sheet per colour, minimum a job) from the Printing summary at q, when that node is on summary and the factory gave
    a rate; else None (the detail rates price it)."""
    if pm == "none":
        return None
    node, key = ("carton_print", "simple_card") if carton else ("printing", "simple") if s.get("route") == "corrugated" else (None, None)
    if node is None or (rc.get("modes") or {}).get(node) != "simple":
        return None
    sm = (rc.get("printing") or {}).get(key) or {}
    rate = _slab_value(sm.get("per_sheet_by_qty"), q, "value", None)
    return None if rate is None else (rate, _num(sm.get("min_job")))


DESIGN_MATERIAL_ROUTES = {"corrugated": ("corrugated",), "carton": ("card", "litholam")}


PRINT_ALL = ("flexo", "offset", "digital", "screen")


def print_methods_for(rc, route):
    """The print methods this factory offers on the box type a route belongs to (corrugated, carton, rigid)."""
    cap = rc["capability"]
    by = cap.get("print_methods_by_type")
    return (by or {}).get(design_material(route)) or cap["print_methods"]


INSERT_KINDS = ["partition", "divider", "insert", "diecut_tray", "paperboard", "foam", "epe", "eva", "pulp", "honeycomb"]   # corrugated and mono carton


def _by_type(rc, key, route):
    """15 Dec (Factory matrix D1): a capability given per box type ({corrugated, carton, rigid}); the one value for a type with none."""
    cap = rc["capability"]
    by = cap.get(key + "_by_type")
    t = design_material(route)
    return by[t] if isinstance(by, dict) and t in by and by[t] is not None else None


def finishes_for(rc, route):
    v = _by_type(rc, "finishes", route)
    return v if v is not None else rc["capability"]["finishes"]


def extras_for(rc, route):
    v = _by_type(rc, "extras", route)
    return v if v is not None else (rc["capability"].get("extras") or [])


def pantone_for(rc, route):
    v = _by_type(rc, "pantone", route)
    return v if v is not None else rc["capability"].get("pantone")


PRINT_RULE_METHODS = ("flexo", "offset", "screen")       # 17 Dec (F3): digital prints full colour, a close match: no limit, no Pantone question


def _rule_type(route):
    return "rigid" if route == "rigid" else "carton" if route in ("card", "litholam") else "corrugated"


def max_colours_for(rc, route, method, fallback):
    """17 Dec (FACTORY_SCREEN_MATRIX F3): colours at most for this print method on this box type; blank = the box type's one value (fallback)."""
    bm = rc["capability"].get("max_colours_by_method")
    v = ((bm.get(_rule_type(route)) or {}).get(method)) if isinstance(bm, dict) else None
    return v if _isnum(v) and v > 0 else fallback


def pantone_for_method(rc, route, method):
    """F3: Pantone yes / no for this print method on this box type; blank = the box type's one answer (pantone_for)."""
    pb = rc["capability"].get("pantone_by_method")
    v = ((pb.get(_rule_type(route)) or {}).get(method)) if isinstance(pb, dict) else None
    return v if isinstance(v, bool) else pantone_for(rc, route)


def inserts_for(rc, route):
    """Insert kinds this box type offers: its own list, else every kind when the one yes/no says yes."""
    v = _by_type(rc, "inserts", route)
    return v if v is not None else (list(INSERT_KINDS) if rc["capability"].get("inserts") else [])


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
LAM_UNITS = {"sqin100": "₹ per 100 sq in of sheet", "sqin": "₹ per sq inch of sheet", "m2": "₹ per m² of sheet",
             "sqft": "₹ per sq ft of sheet"}      # 19 Dec (UNITS_FIX U3): per sq ft, as job-work laminators quote      # 15 Dec: per 100 sq in, as shops quote
SQIN_PER_M2 = 1e6 / 645.16
SQFT_PER_M2 = 1e6 / 92903.04                      # 19 Dec (UNITS_FIX U3)
STITCH_UNITS = {"joint": "₹ a joint", "pin": "₹ a pin", "inch": "₹ per inch of box height"}      # 19 Dec (UNITS_FIX U1)
LAM_M2_DEFAULTS = {"gloss_lam_per_m2": 9, "matte_lam_per_m2": 11}   # the per-m² defaults before sq inch
METALLIC_UNITS = {"m2": "₹ per m² of sheet", "kg": "₹ per kg of top paper"}


def _isnum(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _papers_ok(ps):
    """papers_stocked: {kraft: {bf: [gsm]}, white_top: [gsm], duplex: [gsm]}, GSMs in the grade range."""
    if not isinstance(ps, dict) or any(k not in ("kraft", "white_top", "white_top_bf", "duplex", "duplex_grey", "duplex_white", "prices") for k in ps):
        return False
    ps = {k: ({b: g for b, g in v.items() if g is not None} if isinstance(v, dict) and k != "prices" else v)
          for k, v in ps.items() if v is not None}     # 17 Dec: a part left blank (null) is an empty part, never the wrong shape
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
    for kr in (ps.get("kraft", {}), ps.get("white_top_bf", {})):     # 17 Dec (TOP_PAPERS W1): white-top by its own BF, like kraft
        if not isinstance(kr, dict) or any(not str(b).isdigit() or not gsm_ok(v) for b, v in kr.items()):
            return False
    return all(gsm_ok(ps.get(k, [])) for k in ("white_top", "duplex", "duplex_grey", "duplex_white"))
def papers_problem(ps):
    """17 Dec: what is wrong in Papers you stock, in words (None = fine), so a refused publish says which paper and value."""
    if not isinstance(ps, dict):
        return "the list is unreadable"
    names = {"kraft": "Kraft", "white_top": "White-top", "white_top_bf": "White-top", "duplex": "Duplex", "duplex_grey": "Duplex, grey back",
             "duplex_white": "Duplex, white back"}
    lo, hi = GSM_RANGE
    for k in ps:
        if k not in names and k != "prices":
            return f"an unknown paper '{k}'"
    for k in ("kraft", "white_top_bf"):
        for b, v in (ps.get(k) or {}).items() if isinstance(ps.get(k), dict) else []:
            if not str(b).isdigit():
                return f"{names[k]} BF '{b}' is not a whole number"
            for g in v if isinstance(v, list) else ["?"]:
                if not (_isnum(g) and lo <= g <= hi):
                    return f"{names[k]} {b} BF: GSM {g} is outside {lo}–{hi}"
    for k in ("white_top", "duplex", "duplex_grey", "duplex_white"):
        for g in ps.get(k) or [] if isinstance(ps.get(k, []), list) else ["?"]:
            if not (_isnum(g) and lo <= g <= hi):
                return f"{names[k]}: GSM {g} is outside {lo}–{hi}"
    pr = ps.get("prices") or {}
    for k, d in pr.items() if isinstance(pr, dict) else []:
        rows = d.items() if k != "kraft" else [(f"{b} BF {g}", v) for b, dd in (d or {}).items() for g, v in (dd or {}).items()]
        for g, v in rows:
            if not (v is None or _isnum(v) and v >= 0):
                return f"{names.get(k, k)} GSM {g}: price '{v}' is not a number"
    return None if _papers_ok(ps) else "a value has the wrong shape"


GRADE_LAYERS = ("top_gsm", "top_bf", "medium_gsm", "medium_bf", "inner_gsm", "inner_bf")
GRADE_MIDDLE = ("middle_gsm", "middle_bf", "middle2_gsm", "middle2_bf")     # optional, 5/7/9-ply middle liners
GRADE_FLUTE2 = ("medium2_gsm", "medium2_bf")     # optional, 5-ply and up (in ply5): the 2nd and later flutes' paper
PLATE_UNITS = {"plate": "Per plate", "m2": "Per m² of sheet"}
CUT_BASIS_OPS = ("slot_crease", "die_cut", "rotary_die", "digital_cut", "cutter_creaser", "slotter", "creaser", "printer_slotter", "hole_punch")
CUT_BASIS = ("sheets", "kg")                      # the cutting run: per 1,000 sheets (digital: per sheet) or per kg
BOARD_MAKE = {"auto": "Automatic corrugator line", "single_facer": "Single facer + sheet pasting"}
LITHOLAM_MAKE = {"machine": "Flute laminator (machine)", "hand": "By hand"}
PASTING_UNITS = {"m2": "Per m² of board", "sheet": "Per press sheet"}
FREIGHT_UNITS = {"kg": "₹ per kg", "box": "₹ per box"}
FREIGHT_ZONES = ("local", "state", "national")
FREIGHT_ZONE_LABEL = {"local": "local", "state": "in state", "national": "out of state"}
SAMPLE_UNITS = {"box": "per box", "set": "per set"}
COURIER = {"divisor": 5000, "slab_g": 500}       # platform setting, not a factory field: L×W×H cm ÷ divisor; 0.5 kg slabs
TOP_PAPERS = {"kraft": "Kraft", "white_top": "White-top kraft", "duplex": "Duplex",          # "duplex" = the card's one duplex back (old cards)
              "golden": "Golden kraft", "black": "Black kraft", "coloured": "Coloured kraft", "duplex_grey": "Duplex, grey back", "duplex_white": "Duplex, white back"}   # 14 Dec: per grade
INNER_PAPERS = {"kraft": "Kraft", "white_top": "White-top kraft", "duplex_grey": "Duplex, grey back", "duplex_white": "Duplex, white back"}
GRADE_KEY = re.compile(r"[a-z0-9_]{1,40}")
GSM_RANGE, BF_RANGE = (60, 500), (10, 45)
KRAFT_SHADES = {"natural": "Natural brown", "golden": "Golden yellow", "black": "Black", "coloured": "Coloured"}   # natural = the BF price; others add an extra
SHADE_FACES = ("golden", "black", "coloured")
FLUTE_MAX_GSM = 180                                # 20 Dec (user): a board built from stock never uses a flute paper above 180 GSM      # 20 Dec (PINS_AND_PAPERS K1): kraft shades offered as an outside paper, each with its own extra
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


LITHOLAM_OFFERED = True      # 16 Dec (user): litho-lam is not offered (it left the factory tabs on 13 Dec). Its keys stay in saved cards, unread


def backings_offered(rc):
    """How this factory makes mono cartons: card (its carton line) and/or flute (litho-lam). Old cards: flute when
    it prints offset. 16 Dec: flute only while LITHOLAM_OFFERED (a saved "on flute" tick no longer makes a route)."""
    cap = (rc or {}).get("capability") or {}
    if "carton" not in materials_offered(rc):
        return []
    return [b for b in _backings(cap) if b != "flute" or LITHOLAM_OFFERED]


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
    if g.get("inner_paper") not in INNER_PAPERS:                 # 14 Dec: the paper on the inner liner of a grade
        g["inner_paper"] = "kraft"
    return g


def grade_of(rc, key):
    """The grade a spec asks for, or the factory's standard grade."""
    gr = rc["materials"]["grades"]
    g = gr.get(key)
    if g is None and bs_of_key(key) is not None:     # 19 Dec (BOARD_FROM_STOCK B6): a brand's custom BS, built from stock
        g = strength_grade(rc, key)
    return g if isinstance(g, dict) and g.get("offered", True) is not False else gr["standard"]


def grades_offered(rc):
    """Grade keys this factory offers brands, in its own order (the four named grades first)."""
    return [k for k, g in rc["materials"]["grades"].items()
            if isinstance(g, dict) and (k == "standard" or g.get("offered", True) is not False)]


def grade_at(g, ply=3):
    """A grade's papers at this ply. 5-ply and up may have their own papers (`ply5`: any of the layer fields; a
    blank one is the 3-ply paper), so a factory can run a lighter flute or liner on 5-ply. Cards without `ply5`
    price as before. Applying it twice changes nothing."""
    if not isinstance(g, dict) or not any(k in g for k in ("ply5", "ply7", "ply9")):
        return g
    out = {k: v for k, v in g.items() if k not in ("ply5", "ply7", "ply9")}
    for p_ in (5, 7, 9):                             # 19 Dec (BOARD_FROM_STOCK B3): a board built from stock has its own papers at 7 and 9-ply too
        over = g.get(f"ply{p_}")
        if int(ply or 3) >= p_ and isinstance(over, dict):
            out.update({k: v for k, v in over.items() if v is not None and k in GRADE_LAYERS + GRADE_MIDDLE + GRADE_FLUTE2})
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
    if g is None and bs_of_key(key) is not None:     # B6: a custom BS
        g = strength_grade(rc, key)
    if not isinstance(g, dict) or g.get("top_gsm") is None:
        return key.replace("_", " ").capitalize()
    g = grade_at(g, ply)
    paper = "" if g.get("top_paper", "kraft") == "kraft" else TOP_PAPERS.get(g["top_paper"], g["top_paper"]) + " top "
    if g.get("inner_paper", "kraft") != "kraft":
        paper += INNER_PAPERS.get(g["inner_paper"], g["inner_paper"]) + " inside "
    bs = grade_bs(g, ply)
    if bs is None:                                   # 19 Dec (BOARD_FROM_STOCK B6 / B7): our BS for the strength, by its papers
        bs = (g.get("bs_est") or {}).get(str(int(ply or 3))) if isinstance(g.get("bs_est"), dict) else None
    paper = (f"BS {bs:g} kg/cm² · " if bs is not None else "") + paper      # C5: named by the factory's BS when set
    bfs = ""
    if g.get("from_stock"):                          # a board built from stock mixes BFs: name them
        bfs = ", " + "/".join(f"{x:g}" for x in grade_layup(g, ply, "bf")) + " BF"
    if int(ply or 3) > 3:
        return f"{int(ply)}-ply · {paper}" + "/".join(f"{x:g}" for x in grade_layup(g, ply)) + " GSM" + bfs
    return f"{paper}{g['top_gsm']:g}/{g['medium_gsm']:g}/{g['inner_gsm']:g} GSM" + bfs


# ---------------------------------------------------------------- 16 Dec (CUSTOM_GRADE_MATRIX): a grade typed for one job

JOB_GRADE = "custom_job"                          # the key a Quote a job custom grade prices under (never saved to Quotation)
JOB_ROWS = {3: (("top", "Top liner"), ("medium", "Flute paper"), ("inner", "Inner liner")),
            5: (("top", "Top liner"), ("medium", "Flute paper"), ("middle", "Middle liner"), ("medium2", "2nd flute paper"), ("inner", "Inner liner")),
            7: (("top", "Top liner"), ("medium", "Flute paper"), ("middle", "Middle liner"), ("medium2", "2nd flute paper"),
                ("middle2", "2nd middle liner"), ("inner", "Inner liner"))}


def job_rows(ply):
    """G3: the layer rows a ply has, as (prefix, label); 9-ply runs the 7-ply rows (its extra layers repeat the 2nd middle)."""
    return JOB_ROWS[min(7, max(3, int(ply or 3) // 2 * 2 + 1))]


def grade_values(g, ply=3):
    """{prefix: [gsm, bf]} of a grade's papers at this ply, fallbacks resolved: what a custom grade starts from (Q3)."""
    g = grade_at(g, ply)
    lay = grade_layers(g, ply)
    vals = {"top": lay[0], "inner": lay[-1], "medium": flute_paper(g, 0), "medium2": flute_paper(g, 1)}
    if len(lay) > 2:
        vals["middle"] = lay[1]
    if len(lay) > 3:
        vals["middle2"] = lay[2]
    return {k: [v[0], v[1]] for k, v in vals.items() if k in dict(job_rows(ply))}


def clean_job_grade(cg, ply):
    """(grade fields, bad row labels) for a custom grade: every row of the ply, GSM and BF in Quotation's ranges (Q4)."""
    out, bad = {}, []
    rows = job_rows(ply)
    for k, label in rows:
        v = (cg or {}).get(k) if isinstance(cg, dict) else None
        try:
            gsm, bf = float(v[0]), float(v[1])
        except (TypeError, ValueError, IndexError, KeyError):
            bad.append(label)
            continue
        if not (GSM_RANGE[0] <= gsm <= GSM_RANGE[1] and BF_RANGE[0] <= bf <= BF_RANGE[1]):
            bad.append(label)
            continue
        if k.startswith("medium") and gsm > FLUTE_MAX_GSM:     # 22 Dec (user, live check No. 12): a typed flute paper is capped too
            out.setdefault("_capped", []).append(int(gsm) if gsm.is_integer() else gsm)
            gsm = float(FLUTE_MAX_GSM)
        out[f"{k}_gsm"], out[f"{k}_bf"] = int(gsm) if gsm.is_integer() else gsm, int(bf) if bf.is_integer() else bf
    return out, bad


def with_job_grade(raw, fields):
    """The factory's card for this one job: a custom grade (fields.strength == JOB_GRADE) added as one more grade, so it
    prices through exactly the path a saved grade does (G1). Its papers' types are the grade it started from (G4: the
    Outside/Inside paper choices still apply on top). The card passed in is never changed."""
    if not isinstance(fields, dict) or fields.get("strength") != JOB_GRADE:
        return raw
    ply = int(fields.get("ply") or 3)
    vals, bad = clean_job_grade(fields.get("custom_grade"), ply)
    if bad:
        return raw
    full = full_rate_card(raw)
    base = grade_of(full, (fields.get("custom_grade") or {}).get("from") or "standard")
    capped = vals.pop("_capped", None)
    g = {"label": "Custom grade" + (f" (flute paper {'/'.join(f'{x:g}' for x in capped)} GSM priced at {FLUTE_MAX_GSM} GSM, our cap)" if capped else ""),
         "offered": True, "top_paper": base.get("top_paper", "kraft"), "inner_paper": base.get("inner_paper", "kraft"), **vals}
    out = copy.deepcopy(raw)
    out.setdefault("materials", {}).setdefault("grades", {})[JOB_GRADE] = g
    return out


# ---------------------------------------------------------------- 19 Dec (BOARD_FROM_STOCK_MATRIX): strength is ours, the board is built from stock

BS_LEVELS = ("standard", "medium", "heavy", "extra_heavy")
BS_KEY = re.compile(r"bs_(\d{1,2})(?:_(\d))?")    # a brand's custom strength: "bs_12" = BS 12, "bs_12_5" = BS 12.5 (B6)
_STOCK_MEMO = {}


def bs_target(level, ply):
    """B2: a level's BS target at a ply = today's default grade's BS (our trade rule), unrounded, so the default papers
    always meet their own level (150/120/150 at 18 BF = 6.48, shown as 6.5)."""
    g = DEFAULT_RATE_CARD["materials"]["grades"][level]
    ply = int(ply or 3)
    t = (sum(gsm * bf for gsm, bf in grade_layers(g, ply)) + (ply - 1) // 2 * g["medium_gsm"] * g["medium_bf"] * 0.5) / 1000
    return t * BS_LEVEL_SCALE.get(level, 1.0)


# 20 Dec (decision 2): Standard is about BS 6.0 at 3-ply (the common 18/16 BF everyday board counts), other plies in proportion;
# the default papers (150/120/150 at 18 BF, 6.48) still meet it, so a factory with no stock prices as before
BS_LEVEL_SCALE = {"standard": 6.0 / 6.48}


def bs_of_key(key):
    m_ = BS_KEY.fullmatch(str(key or ""))
    if not m_:
        return None
    v = int(m_.group(1)) + (int(m_.group(2)) / 10 if m_.group(2) else 0)
    return v if CUSTOM_BS_RANGE[0] <= v <= CUSTOM_BS_RANGE[1] and (not m_.group(2) or m_.group(2) in ("0", "5")) else None


CUSTOM_BS_RANGE = (3, 40)                          # 20 Dec (audit): a brand's custom BS, as the page asks it (steps of 0.5); bs_61, bs_0 refused


def bs_key(v):
    v = round(float(v), 1)
    return f"bs_{int(v)}" + (f"_{int(round(v * 10)) % 10}" if v != int(v) else "")


def kraft_rate(m, bf, gsm):
    """₹/kg of one kraft paper: its own stocked price, else the BF price plus the light-paper band (board_build's rule)."""
    extra = m.get("paper_gsm_extra") or {}
    light = _num(extra.get("lt120")) if gsm < 120 else _num(extra.get("lt140")) if gsm < 140 else 0
    return paper_price_of(m)("kraft", bf, gsm, _bf_rate(m["paper_bf"], bf) + light)


def stock_kraft(rc):
    """B3 / B4: the kraft papers (gsm, bf) a board is built from: the stock, for a factory that makes its own board. [] = defaults."""
    if "reels" not in board_sources(rc):
        return []
    m_ = rc.get("materials") or {}
    kr = (m_.get("papers_stocked") or {}).get("kraft")
    unpriced = set(m_.get("paper_bf_unpriced") or [])
    out = set()
    for b, gs in (kr.items() if isinstance(kr, dict) else []):
        if str(b) in unpriced:                              # 20 Dec (user): a BF in the factory's own list but left unpriced is not used
            continue
        for g in gs if isinstance(gs, list) else []:
            try:
                if _isnum(g) and GSM_RANGE[0] <= g <= GSM_RANGE[1] and BF_RANGE[0] <= int(b) <= BF_RANGE[1]:
                    out.add((g, int(b)))
            except (TypeError, ValueError):
                pass
    return sorted(out)


def stock_build(rc, target, ply):
    """B3: the cheapest board per m² from the stocked kraft whose BS (our trade rule) meets the target, at this ply.
    Top liner, flute paper (every flute and the 5/7/9-ply middle liners: founder's rule, DECISION.md), inner liner.
    Top at least as heavy as the inner; the flute paper no heavier than either liner. Tie: lighter, then fewer papers.
    None met: the strongest (decision 2), marked short. Returns {top, medium, inner: (gsm, bf), bs, short} or None (no stock)."""
    papers = stock_kraft(rc)
    if not papers:
        return None
    m = rc["materials"]
    ply = int(ply or 3)
    nf = (ply - 1) // 2
    nmid = nf - 1                                      # middle liners between the flutes
    tk = sum(m["takeup"].get(f, 1.35) for f in ("E", "B", "C")) / 3      # ranking only: the board's own flute prices it later
    key = json.dumps([papers, m.get("paper_bf"), (m.get("papers_stocked") or {}).get("prices"), m.get("paper_gsm_extra"),
                      round(tk, 4), round(target, 2), ply], sort_keys=True, default=str)
    if key in _STOCK_MEMO:
        return _STOCK_MEMO[key]
    rate = {p: kraft_rate(m, p[1], p[0]) for p in papers}
    best, strongest = None, None
    # 20 Dec (user): the flute paper is at most 180 GSM (none stocked that light: the lightest stocked)
    flutes = [p for p in papers if p[0] <= FLUTE_MAX_GSM] or [min(papers)]
    for t in papers:
        for i in papers:
            if i[0] > t[0]:
                continue
            for f in flutes:
                if f[0] > i[0]:
                    continue
                bs = (t[0] * t[1] + i[0] * i[1] + nmid * f[0] * f[1] + nf * f[0] * f[1] * 0.5) / 1000
                cost = (t[0] * rate[t] + i[0] * rate[i] + nmid * f[0] * rate[f] + nf * f[0] * tk * rate[f]) / 1000
                wt = t[0] + i[0] + (nmid + nf) * f[0]
                rank = (round(cost, 6), wt, len({t, i, f}))
                if bs >= target - 1e-9 and (best is None or rank < best[0]):
                    best = (rank, t, f, i, bs)
                if strongest is None or (round(bs, 6), [-x for x in rank]) > (round(strongest[4], 6), [-x for x in strongest[0]]):
                    strongest = (rank, t, f, i, bs)
    pick, short = (best, False) if best else (strongest, True)
    out = {"top": pick[1], "medium": pick[2], "inner": pick[3], "bs": round(pick[4], 1), "short": short}
    if len(_STOCK_MEMO) > 4000:
        _STOCK_MEMO.clear()
    _STOCK_MEMO[key] = out
    return out


def _build_fields(b, ply):
    f = {"top_gsm": b["top"][0], "top_bf": b["top"][1], "medium_gsm": b["medium"][0], "medium_bf": b["medium"][1],
         "inner_gsm": b["inner"][0], "inner_bf": b["inner"][1]}
    if int(ply) >= 5:
        f.update(middle_gsm=b["medium"][0], middle_bf=b["medium"][1], middle2_gsm=b["medium"][0], middle2_bf=b["medium"][1])
    return f


def _fallback_grade(full, raw_g, level):
    """B4: no kraft stocked (or sheets bought): today's default papers. A new card's 5/7-ply middle liners (= the flute paper)
    and its listed BFs are kept, so an untouched card prices as before; papers a factory typed are not read (B9)."""
    base = DEFAULT_RATE_CARD["materials"]["grades"][level]
    g = {k: v for k, v in base.items()}
    pb = full["materials"].get("paper_bf") or {}
    for k in ("top_bf", "inner_bf", "medium_bf"):
        g[k] = bf_listed(pb, g[k])
    raw_g = raw_g if isinstance(raw_g, dict) else {}
    if raw_g.get("middle_gsm") is not None and raw_g.get("middle_gsm") == raw_g.get("medium_gsm", base["medium_gsm"]):
        g.update(middle_gsm=g["medium_gsm"], middle_bf=g["medium_bf"], middle2_gsm=g["medium_gsm"], middle2_bf=g["medium_bf"])
    return g


def strength_grade(full, key, raw_g=None):
    """B2 / B3 / B6: the grade a level (or a custom BS key) prices on: built from stock per ply, else the default papers.
    Carries bs_est {ply: BS} and short {ply: True} for the labels."""
    level = key if key in BS_LEVELS else None
    want = bs_of_key(key)
    if level is None and want is None:
        return None
    label = DEFAULT_RATE_CARD["materials"]["grades"][level]["label"] if level else f"Custom BS {want:g}"
    builds = {p: stock_build(full, bs_target(level, p) if level else want, p) for p in (3, 5, 7, 9)}
    if builds[3] is None:
        g = _fallback_grade(full, raw_g, level or "standard") if level else None
        short = {}
        if g is None:                                  # a custom BS with no stock: at each ply, the lightest default level that meets it
            pick = lambda p: next((lv for lv in BS_LEVELS if bs_target(lv, p) >= want - 1e-9), None)   # noqa: E731  (20 Dec, audit)
            g = _fallback_grade(full, raw_g, pick(3) or "extra_heavy")
            for p in (5, 7, 9):
                fb = grade_at(_fallback_grade(full, raw_g, pick(p) or "extra_heavy"), p)
                g[f"ply{p}"] = {k: fb.get(k) for k in GRADE_LAYERS + GRADE_MIDDLE + GRADE_FLUTE2 if fb.get(k) is not None}
            short = {str(p): True for p in (3, 5, 7, 9) if pick(p) is None}    # nothing reaches it: the strongest, said with its real BS
        g = {**g, "label": label, "offered": True}
        g["bs_est"] = {str(p): grade_bs_est(g, p) for p in (3, 5, 7, 9)}
        if short:
            g["short"] = short
        return g
    g = {"label": label, "offered": True, "top_paper": "kraft", "from_stock": True, **_build_fields(builds[3], 3)}
    for p in (5, 7, 9):
        g[f"ply{p}"] = _build_fields(builds[p], p)
    g["bs_est"] = {str(p): builds[p]["bs"] for p in builds}
    g["short"] = {str(p): True for p in builds if builds[p]["short"]}
    return g


# ---------------------------------------------------------------- C5: grades by bursting strength (BS kg/cm²)

BS_RANGE = (1, 60)                                # kg/cm², a sane band for 3 to 9-ply board
BS_WARN_OVER = 0.25                               # soft warning: stated BS more than 25% above the papers' estimate


def grade_bs_est(g, ply=3):
    """Our estimate of a grade's BS (kg/cm²) at a ply, the trade rule board_metrics uses: GSM × BF / 1000 per liner,
    the flute paper at half."""
    ply = int(ply or 3)
    g = grade_at(g, ply)                               # 20 Dec (audit): this ply's own papers (a stock build's 5/7/9-ply flute paper)
    try:
        liners = sum(gsm * bf / 1000 for gsm, bf in grade_layers(g, ply))
        flutes = (ply - 1) // 2 * g["medium_gsm"] * g["medium_bf"] / 1000 * 0.5
    except (KeyError, TypeError):
        return None
    return round(liners + flutes, 1)


def grade_bs(g, ply=3):
    """The factory's own BS for a grade at a ply (grade["bs"] = {"3": 8, "5": 14}), or None (not set: use our estimate)."""
    bs = g.get("bs") if isinstance(g, dict) else None
    v = bs.get(str(int(ply or 3))) if isinstance(bs, dict) else None
    return float(v) if _isnum(v) and v > 0 else None


def bs_warnings(rc):
    """Grades whose stated BS is more than 25% above what their papers give: [{grade, ply, bs, est, text}]. Soft."""
    rc = full_rate_card(rc)
    out = []
    for key, g in rc["materials"]["grades"].items():
        if not isinstance(g, dict) or not isinstance(g.get("bs"), dict):
            continue
        for ply in PLIES:
            bs, est = grade_bs(g, ply), grade_bs_est(g, ply)
            if bs is not None and est and bs > est * (1 + BS_WARN_OVER):
                out.append({"grade": key, "ply": ply, "bs": bs, "est": est,
                            "text": f"{g.get('label') or key} {ply}-ply: BS {bs:g} is more than 25% above what these "
                                    f"papers give (about {est:g} kg/cm²)"})
    return out


SUGGEST_GSMS = (100, 120, 140, 150, 180, 200, 230, 250, 300)   # liner GSMs tried when the factory lists no stock


def suggest_papers(rc, bs, ply=3, k=3):
    """C5: the cheapest papers from the factory's stocked BFs that reach a BS at a ply: [{top_gsm, top_bf, medium_gsm,
    medium_bf, inner_gsm, inner_bf, est, inr_m2}]. Liners alike, one flute paper; priced at the factory's BF rates."""
    rc = full_rate_card(rc)
    m = rc["materials"]
    ply = int(ply or 3)
    try:
        bfs = sorted({int(b) for b in m["paper_bf"]})
    except (TypeError, ValueError):
        return []
    ps = m.get("papers_stocked") if isinstance(m.get("papers_stocked"), dict) else None
    gsms_for = lambda b: sorted(set((ps.get("kraft") or {}).get(str(b)) or [])) if ps else list(SUGGEST_GSMS)
    n_liners, n_flutes = len(grade_layers({"top_gsm": 1, "top_bf": 1, "inner_gsm": 1, "inner_bf": 1}, ply)), (ply - 1) // 2
    tk = 1.35
    out = []
    for lb in bfs:
        for lg in gsms_for(lb) or SUGGEST_GSMS:
            for mb in bfs:
                for mg in gsms_for(mb) or SUGGEST_GSMS:
                    if mg > lg:
                        continue
                    g = {"top_gsm": lg, "top_bf": lb, "inner_gsm": lg, "inner_bf": lb, "medium_gsm": mg, "medium_bf": mb}
                    est = grade_bs_est(g, ply)
                    if est is None or est < bs:
                        continue
                    inr = (n_liners * lg * _bf_rate(m["paper_bf"], lb) + n_flutes * mg * tk * _bf_rate(m["paper_bf"], mb)) / 1000
                    out.append({**g, "est": est, "inr_m2": round(inr, 2)})
    out.sort(key=lambda x: (x["inr_m2"], x["est"]))
    seen, best = set(), []
    for x in out:
        sig = (x["top_gsm"], x["top_bf"], x["medium_gsm"], x["medium_bf"])
        if sig not in seen:
            seen.add(sig)
            best.append(x)
        if len(best) >= k:
            break
    return best


def grade_for_bs(rc, bs, ply=3):
    """C5 leads: the cheapest offered grade whose BS at this ply (the factory's, else our estimate) is at or above the
    ask; None when no grade reaches it."""
    rc = rc if "materials" in rc and "grades" in rc["materials"] and "paper_bf" in rc["materials"] else full_rate_card(rc)
    m = rc["materials"]
    best = None
    for key in grades_offered(rc):
        g = grade_at(m["grades"][key], ply)            # 20 Dec (audit): this ply's own papers
        have = grade_bs(m["grades"][key], ply)
        have = have if have is not None else grade_bs_est(g, ply)
        if have is None or have < bs:
            continue
        cost = sum(gsm * _bf_rate(m["paper_bf"], bf) for gsm, bf in grade_layers(g, ply)) \
            + (int(ply) - 1) // 2 * g["medium_gsm"] * 1.35 * _bf_rate(m["paper_bf"], g["medium_bf"])
        if best is None or cost < best[0]:
            best = (cost, key)
    return best[1] if best else None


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
    if g.get("inner_paper", "kraft") != "kraft":
        paper += INNER_PAPERS[g["inner_paper"]] + " inside · "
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
        inner = g.get("inner_paper", "kraft")
        rows = [("duplex" if top.startswith("duplex") else "white_top" if top == "white_top" else "kraft", h["top_bf"], h["top_gsm"], "Top liner")]
        if white and top == "kraft":
            rows.append(("white_top", h["top_bf"], h["top_gsm"], "Top liner (white board)"))
        rows += [("kraft", h["medium_bf"], h["medium_gsm"], "Flute paper"),
                 ("duplex" if inner.startswith("duplex") else "white_top" if inner == "white_top" else "kraft", h["inner_bf"], h["inner_gsm"], "Inner liner")]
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
            if paper == "white_top" and "white board" in layer and (ps.get("white_top") or any((ps.get("white_top_bf") or {}).values())):
                continue                                      # 20 Dec: a white board's top liner is picked from the white-top stock (liner_in): never missing
            if paper == "white_top" and white_top_bfs(rc["materials"]):       # 17 Dec (TOP_PAPERS W1): white-top by its own BF
                if g.get("top_paper") != "white_top" or "white board" in layer:
                    bf = white_top_bf_for(rc["materials"], bf)
                have = (ps.get("white_top_bf") or {}).get(str(int(bf)), [])
            else:
                have = (ps.get("kraft") or {}).get(str(int(bf)), []) if paper == "kraft" else ps.get(paper) or []
            if paper == "duplex" and not have:                # 16 Dec (DUPLEX_KINDS M1): a list for each back
                have = (ps.get("duplex_grey") or []) + (ps.get("duplex_white") or [])
            if gsm not in have:
                what = f"{gsm:g} GSM {bf:g} BF kraft" if paper == "kraft" else f"{gsm:g} GSM {bf:g} BF white-top kraft" if paper == "white_top" and white_top_bfs(rc["materials"]) else f"{gsm:g} GSM {TOP_PAPERS[paper].lower()}"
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
    rc = _assume_machines(rc)     # 17 Dec (BLOCKERS N1a): machines left unticked are assumed here as in pricing, so the design lists and the price agree
    ops = rc["operations"]
    out = []
    for st in rc["capability"]["styles"]:
        if st not in CUT_ROUTES:
            continue
        cut = any(route_offered(ops, r) for r in CUT_ROUTES[st])
        joint = not JOINTS[st] or any(ops[j]["offered"] for j in JOINTS[st])
        if cut and joint:
            out.append(st)
    return out


# ---------------------------------------------------------------- spec

SPEC_DEFAULTS = {
    "style": "mailer", "inner_dims": [250, 180, 80], "quantity": 1000, "quantity_breaks": None,
    "ply": 3, "flute": None, "board_colour": "kraft", "strength": "standard", "print_method": "none",
    "print_colours": 0, "print_sides": "outside", "lam_sides": "outside", "coverage": "logo", "finish": "none", "extras": [],
    "features": [], "insert": "none", "items_per_box": 1, "design_status": "new", "pincode": "", "city": "",
    "material": None, "backing": None, "carton_board": None, "carton_gsm": None,
    "greyboard_mm": None, "wrap": None, "closure": None,        # rigid only (dropped on other routes)
    "wrap_gsm": None, "magnet_pairs": None,                     # 17 Dec (RIGID_WRAPS W4 / M1): rigid only
}
RIGID_KEYS = ("greyboard_mm", "wrap", "closure", "board_kind", "inside_wrap", "foil_sq_in", "wrap_gsm", "magnet_pairs")   # (the last three: 12 Dec)
FLUTES_FOR_PLY = {3: ("E", "B", "C", "A", "F", "G"), 5: ("BC", "EB", "BE", "AC", "BB", "CC", "EE", "AB", "AA"),
                  7: ("BC", "BB", "CC", "ABC", "BBC", "AAA", "ABA", "ACA", "BBB", "BCB", "CCC"), 9: ("BC",)}
SAME_FLUTE = {"AA", "BB", "CC", "EE"}          # single-flute double wall: offered only when no mixed pair can be made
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


def _pair(v):
    """A [w, l] size as typed (its orientation kept), or None when blank (SHEETS_MATRIX S3: a blank limit is no limit)."""
    return list(v) if isinstance(v, (list, tuple)) and len(v) == 2 and all(_isnum(x) and x > 0 for x in v) else None


def sheets_mode(rc, kind):
    """S6: "fixed" (the sizes bought) or "range" (any size between limits) for kind carton | corrugated | greyboard."""
    cap = rc["capability"]
    if kind == "carton":
        m = cap.get("press_sheets_mode")
        return m if m in ("fixed", "range") else ("fixed" if cap.get("press_sheets_in") else "range")
    if kind == "corrugated":
        m = cap.get("corr_sheets_mode")
        if m == "reels" and (cap.get("reel_choice") != "list" or [x for x in cap.get("reels_in") or [] if _isnum(x) and x > 0]):
            return "reels"
        return "fixed" if m == "fixed" and cap.get("corr_sheets_in") else "range"
    m = _rigid_rc(rc).get("board_sheets_mode")
    return "range" if m == "range" and _pair(_rigid_rc(rc).get("board_range_max_mm")) else "fixed"


def reel_for(rc, deckle_mm):
    """SHEETS_MATRIX C2: the reel a corrugated sheet of this deckle (width across the machine) runs on, (reel mm, how), or None
    when none fits. Rule: the next whole inch + the factory's plus, inside its min and max. List: the narrowest reel stocked that fits."""
    cap = rc["capability"]
    d_in = deckle_mm / MM_PER_IN
    if cap.get("reel_choice") == "list":
        fit = sorted(x for x in cap.get("reels_in") or [] if _isnum(x) and x > 0 and x * MM_PER_IN >= deckle_mm - 0.05)
        return (fit[0] * MM_PER_IN, f"the narrowest reel you stock that fits: {fit[0]:g} in") if fit else None
    plus = _num(cap.get("reel_plus_in"))
    r_in = math.ceil(d_in - 1e-9) + plus
    if _isnum(cap.get("reel_min_in")) and r_in < cap["reel_min_in"]:
        r_in = cap["reel_min_in"]
    if _isnum(cap.get("reel_max_in")) and r_in > cap["reel_max_in"]:
        return None
    at_min = _isnum(cap.get("reel_min_in")) and r_in == cap["reel_min_in"] and math.ceil(d_in - 1e-9) + plus < cap["reel_min_in"]
    return r_in * MM_PER_IN, f"next whole inch + {plus:g} in" + (f", raised to your smallest reel {cap['reel_min_in']:g} in" if at_min else "")


def _reel_strip(lays, rc):
    """22 Dec (live check No. 7): a sheet the factory drew or typed (Quote a job sends its drawn sheet) is still cut from a reel, so it
    pays the same strip as our own layouts; one no reel fits is kept as typed, without the strip."""
    if sheets_mode(rc, "corrugated") != "reels":
        return lays
    out = []
    for lay in lays:
        r = reel_for(rc, lay["sheet_mm"][0]) if lay and lay.get("sheet_mm") else None
        out.append({**lay, "reel_mm": round(r[0], 1), "reel_how": r[1], "reel_factor": r[0] / lay["sheet_mm"][0]} if r else lay)
    return out


def _on_reels(lays, rc):
    """C2: each corrugated layout on its reel; a layout no reel fits is dropped. The board is paid at the reel's width (the strip beyond
    the sheet is material, not wastage), so reel_factor replaces the flat Corrugator trim % for this factory."""
    out = []
    for lay in lays:
        r = reel_for(rc, lay["sheet_mm"][0])
        if r:
            out.append({**lay, "reel_mm": round(r[0], 1), "reel_how": r[1], "reel_factor": r[0] / lay["sheet_mm"][0]})
    return out


def greyboard_sheets(rc):
    """S6: the greyboard sheets a rigid box's pieces are cut from, [[w, l] mm]: the sizes bought (a card saved before: its one
    board_sheet_mm), or the largest of the range."""
    r = _rigid_rc(rc)
    if sheets_mode(rc, "greyboard") == "range":
        return [list(r["board_range_max_mm"])]
    lst = [x for x in (r.get("board_sheets") or []) if _pair(x)]
    return lst or [list(r.get("board_sheet_mm") or DEFAULT_RATE_CARD["rigid"]["board_sheet_mm"])]


def offset_gripper(rc):
    """OFFSET_CORRUGATED_SHEET_MATRIX S3: the offset press's gripper edge (mm), one value for every job through the press:
    mono cartons, rigid wraps, on-flute sheets and corrugated board printed offset."""
    return _num(_geo(rc, "press_gripper_mm"))


def _press_geo(rc, key, card=False):
    """A press-sheet margin ("trim", "gap" or "gripper", in mm). A mono carton reads carton.layout.<key>_mm first; a blank one,
    and litho-lam, use geometry.press_<key>_mm."""
    if key == "gripper":
        return offset_gripper(rc)                         # S3: one gripper for the press (a saved carton one was moved onto it)
    if card:
        v = (((rc or {}).get("carton") or {}).get("layout") or {}).get(key + "_mm")
        if _isnum(v):
            return v
    return _geo(rc, f"press_{key}_mm")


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
    t = family_allowance(rc, s) or caliper_for(rc, s["ply"], s["flute"])      # 13 Dec: a family's per-side allowance, else the thickness
    geo = dieline.generate(s["style"], s["inner_dims"], s["flute"], t,
                           s["features"], s["form"], design=s.get("design"), glue_flap=_geo(rc, "glue_flap_mm"),
                           **allowance_for(rc, s["ply"]))
    return apply_design(geo, s)


FAMILY_OF_STYLE = {"mailer": "mailer", "tray": "tray", "tuck_end": "tuck", "crash_lock": "tuck", "sleeve": "sleeve"}


def family_allowance(rc, s):
    """A corrugated design's per-side allowance (mm) from the factory's design-family table, or None (the board
    thickness, as before). Slotted boxes (RSC, HSC, FOL, telescope) read blank_allowance_by_ply instead."""
    fam = FAMILY_OF_STYLE.get(s.get("style"))
    if not fam:
        return None
    row = (((rc or {}).get("geometry") or {}).get("allowance_by_family") or {}).get(fam) or {}
    v = row.get(str(min(int(s.get("ply") or 3), 7)))
    return float(v) if _isnum(v) and v > 0 else None


def offset_on_board(rc):
    """The factory prints offset straight onto corrugated board (its Offset on board rates). 16 Dec (LITHOLAM_OFF_MATRIX C1): read from
    the one control, offset ticked under Factory → Corrugated → Printing; the old "straight on board" row is never read."""
    cap = (rc or {}).get("capability") or {}
    by = cap.get("print_methods_by_type")
    return "offset" in ((by or {}).get("corrugated") or cap.get("print_methods") or [])


def allowance_for(rc, ply):
    """C10: the blank allowance for this ply, length and deckle: the factory's by-ply row (9-ply reads 7), else its
    one blank_allowance_mm for every ply (as before), else None = 4 × board thickness, as drawn."""
    g = (rc or {}).get("geometry") or {}
    one = g.get("blank_allowance_mm")
    row = (g.get("blank_allowance_by_ply") or {}).get(str(min(int(ply or 3), 7))) or {}
    ln, dk = row.get("length"), row.get("deckle")
    return {"allowance": one, "allowance_len": ln if _isnum(ln) else None, "allowance_deckle": dk if _isnum(dk) else None}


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
    if s.get("pantone") and s["print_method"] in ("flexo", "offset"):    # an exact brand colour: one more ink,
        mx = ((rc or {}).get("capability") or {}).get("max_colours") if rc is not None else None   # up to the press
        s["print_colours"] += 1 if not _isnum(mx) or s["print_colours"] < mx else 0
        s["pantone"] = True
    else:                                         # digital matches it closely at no cost; plain: nothing to match
        s.pop("pantone", None)
    s["quantity"] = max(1, int(s["quantity"]))
    s["extras"] = list(s.get("extras") or [])
    s["features"] = [f for f in (s.get("features") or []) if f in dieline.FEATURES]
    if rc is not None:
        if s["strength"] not in grades_offered(rc) and bs_of_key(s["strength"]) is None:     # B6: a custom BS stays
            s["strength"] = "standard"
        if _isnum(s.get("bs")) and s["bs"] > 0:   # C5: a lead's BS picks the cheapest grade at or above it
            s["strength"] = grade_for_bs(rc, float(s["bs"]), s["ply"]) or s["strength"]
    elif not GRADE_KEY.fullmatch(str(s["strength"])):
        s["strength"] = "standard"
    if not (_isnum(s.get("bs")) and s["bs"] > 0):
        s.pop("bs", None)
    if s["style"] not in dieline.STYLES:
        raise ValueError(f"unknown box style {s['style']!r}")
    _norm_material(s, rc)
    if s["route"] == "rigid":
        s["form"] = None
        if s.get("print_sides") == "both":        # 20 Dec (audit): a rigid wrap prints outside only; "inside too" was free and said so
            s["print_sides"] = "outside"
        return s
    for k in RIGID_KEYS:                          # rigid-only fields: a corrugated or carton spec is as before
        if k == "foil_sq_in" and s["route"] == "card" and "foil" in s["extras"] and _isnum(s.get(k)) \
                and 0 < s[k] <= 2000:             # a mono carton's foil area (NEO M7) is kept
            continue
        s.pop(k, None)
    if s.get("inside_colour") != "white" or s["route"] != "corrugated" or (rc is not None and not white_inside(rc)):
        s.pop("inside_colour", None)              # C2: white inside only on corrugated, where the factory offers it
    if s["route"] != "corrugated" or s.get("print_method") == "offset":      # 14 Dec: the outside and inside papers a brief names
        s.pop("outside_face", None); s.pop("inside_face", None)             # (litho-lam covers the outside with its own sheet)
    else:
        if s.get("outside_face") not in OUTSIDE_FACES or (rc is not None and s["outside_face"] not in outside_faces(rc)):
            s.pop("outside_face", None)
        if s.get("inside_face") not in INSIDE_FACES or (rc is not None and s["inside_face"] not in inside_faces(rc)):
            s.pop("inside_face", None)
        if s.get("outside_face"):                  # the legacy colour follows it, for the look of the box
            s["board_colour"] = "kraft" if FACE_KIND[s["outside_face"]] == "kraft" else "white"
            if s["outside_face"] not in SHADE_FACES:
                s.pop("kraft_shade", None)
    if s.get("kraft_shade") not in KRAFT_SHADES or s["kraft_shade"] == "natural" or s["route"] != "corrugated" \
            or s.get("board_colour") == "white" or (rc is not None and s["kraft_shade"] not in kraft_shades(rc)):
        s.pop("kraft_shade", None)                # a shade only on a kraft corrugated board the factory stocks it for
    if s["insert"] in ("satin", "velvet"):        # a satin or velvet lining is a rigid-box insert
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
        elif s["print_method"] == "offset" and not (offset_on_board(rc) and "corrugated" in allowed) \
                and any(r_ in allowed and r_ in routes_offered(rc if rc is not None else DEFAULT_RATE_CARD) for r_ in ("litholam", "card")):
            mat = "carton"                             # 16 Dec (L1/L2): no material named: offset is a mono carton (card, or on flute) unless printed on board
        else:
            mat = "corrugated"
    if mat == "carton" and bk is None:
        offered = routes_offered(rc if rc is not None else DEFAULT_RATE_CARD)
        bk = "card" if "card" in allowed and ("card" in offered or not ("litholam" in offered and "litholam" in allowed)) \
            else "flute"
    if mat == "carton" and bk == "card" and "card" not in allowed and "litholam" in allowed:
        bk = "flute"
    # 16 Dec (L1): a corrugated box printed offset stays corrugated (printed on the board, or refused); it never becomes litho-lam
    if mat == "corrugated":
        bk = None
    route = ROUTE_OF[(mat, bk)]
    s.update(material=mat, backing=bk, route=route)       # 16 Dec (M6): on flute, the print asked is the print priced
    if route not in ("card", "litholam"):
        s.pop("carton_board", None)
        s.pop("carton_gsm", None)
        return
    if route == "card":
        if s["print_method"] == "flexo":                   # carton print is offset; colours carry over
            s["print_method"] = "offset"
        s["flute"] = "none"
    # 16 Dec (M2/M3): a card carton's board, and an on-flute carton's printed sheet: the brief's carton board and GSM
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


def bf_listed(paper_bf, bf):
    """C4: the listed BF a BF is priced at (itself when listed, else the next one up, else the highest)."""
    try:
        rates = sorted(int(k) for k in paper_bf)
    except (TypeError, ValueError):
        return bf
    if not rates or bf in rates:
        return bf
    higher = [k for k in rates if k >= bf]
    return min(higher) if higher else max(rates)


PRICE_BY = {"white_top": ("one", "bf"), "duplex_grey": ("one", "gsm"), "duplex_white": ("one", "gsm")}      # 17 Dec (PRICE_BASIS S1)


def price_by(m, paper):
    """PRICE_BASIS S1: how a paper is priced: "one" (one rate) or "bf" / "gsm" (its table); None = a card from before (table, blank = one rate)."""
    pb = m.get("price_by") if isinstance(m.get("price_by"), dict) else {}
    v = pb.get(paper)
    return v if v in PRICE_BY.get(paper, ()) else None


def white_top_rate(m, bf):
    """C3: white-top ₹/kg at a BF: the factory's row for that BF (materials.white_top_by_bf), blank = the flat rate.
    17 Dec (PRICE_BASIS): on "one rate" the table is never read."""
    if price_by(m, "white_top") == "one":
        return m["white_top_per_kg"]
    tab = m.get("white_top_by_bf")
    try:
        v = tab.get(str(int(bf))) if isinstance(tab, dict) else None
    except (TypeError, ValueError):
        v = None
    return v if _isnum(v) else m["white_top_per_kg"]


DUPLEX_BANDS = {"lt250": "Below 250 GSM", "250_350": "250–350 GSM", "gt350": "Above 350 GSM"}     # 17 Dec (TOP_PAPERS D2)
DUPLEX_STRENGTH_BF = 12        # 17 Dec (TOP_PAPERS D4): duplex has no BF; its liner counts at this, for every factory (to confirm with a mill test certificate)


def duplex_band(gsm):
    return None if not _isnum(gsm) else "lt250" if gsm < 250 else "250_350" if gsm <= 350 else "gt350"


def white_top_bfs(m):
    """17 Dec (TOP_PAPERS W1): the BFs the factory stocks white-top in (papers_stocked.white_top_bf); [] = an old card (no own BF)."""
    ps = m.get("papers_stocked") if isinstance(m.get("papers_stocked"), dict) else {}
    wb = ps.get("white_top_bf") if isinstance(ps.get("white_top_bf"), dict) else {}
    out = []
    for b in wb:
        try:
            out.append(int(b))
        except (TypeError, ValueError):
            pass
    return sorted(out)


def white_top_bf_for(m, bf):
    """W4: a white-top layer on a kraft grade: the stocked white-top BF nearest the grade's (the higher on a tie); none stocked = the grade's."""
    bfs = white_top_bfs(m)
    if not bfs or not _isnum(bf):
        return bf
    return min(bfs, key=lambda b: (abs(b - bf), -b))


LINER_FACES = ("white_top", "duplex_grey", "duplex_white")      # 17 Dec (TOP_PAPERS G1): a grade's liner in another paper


def stock_gsm_pick(m, face, bf, gsm):
    """G3: the GSM of `face` a grade's liner runs on when the grade doesn't say: the lightest stocked at or above the grade's
    GSM, else the heaviest stocked; nothing stocked = the grade's GSM (as before). White-top reads its BF's row (Part 1, W1)."""
    ps = m.get("papers_stocked") if isinstance(m.get("papers_stocked"), dict) else {}
    if face == "white_top":
        lst = ((ps.get("white_top_bf") or {}) if isinstance(ps.get("white_top_bf"), dict) else {}).get(str(int(bf))) if _isnum(bf) else None
    else:
        lst = ps.get(face)
    lst = sorted(x for x in (lst or []) if _isnum(x))
    if not lst or not _isnum(gsm):
        return gsm
    up = [x for x in lst if x >= gsm]
    return up[0] if up else lst[-1]


def liner_in(m, grade, side, face, gsm, bf):
    """(gsm, bf) of a grade's top ('o') or inner ('i') liner run in `face`, when that isn't the grade's own paper. 17 Dec (JOB_LINER L2, L6):
    this job's own liner (Quote a job: materials.job_liners), else the stock rule, the same for every grade: the lightest stocked GSM of that
    paper at or above the grade's, white-top at the nearest stocked BF. A grade's old per-paper cells are no longer read. Duplex has no BF (D4)."""
    jl = job_liner(m, side, face)
    if face == "white_top" and not jl and isinstance(grade, dict) and grade.get("from_stock") and _isnum(gsm) and _isnum(bf):
        # 20 Dec (decision 1): a board built from stock keeps its strength: the lightest stocked white-top whose GSM x BF is at least the
        # kraft liner's (the same share of the BS); none reaches it = the stock rule below
        ps = m.get("papers_stocked") if isinstance(m.get("papers_stocked"), dict) else {}
        wb = ps.get("white_top_bf") if isinstance(ps.get("white_top_bf"), dict) else {}
        cand = []
        for b_, gs in wb.items():
            try:
                b_ = int(b_)
            except (TypeError, ValueError):
                continue
            cand += [(g_, b_) for g_ in (gs or []) if _isnum(g_) and g_ * b_ >= gsm * bf - 1e-9]
        if cand:
            return min(cand, key=lambda c: (c[0] * c[1], c[0], abs(c[1] - bf)))
    if face == "white_top":
        bf_ = jl["bf"] if _isnum(jl.get("bf")) else white_top_bf_for(m, bf)
        return (jl["gsm"] if _isnum(jl.get("gsm")) else stock_gsm_pick(m, face, bf_, gsm)), bf_
    return (jl["gsm"] if _isnum(jl.get("gsm")) else stock_gsm_pick(m, face, None, gsm)), DUPLEX_STRENGTH_BF


def job_liner(m, side, face):
    """JOB_LINER L3 / L4: the {gsm, bf} Quote a job set for this job's top ('o') or inner ('i') liner in `face` ({} = none). Golden is kraft."""
    jl = ((m or {}).get("job_liners") or {}).get(side) if isinstance((m or {}).get("job_liners"), dict) else None
    kind = lambda f: "kraft" if f in ("kraft", None) + SHADE_FACES else f      # noqa: E731
    return jl if isinstance(jl, dict) and kind(jl.get("face")) == kind(face) else {}


def with_job_overhang(raw, fields):
    """17 Dec (RIGID_WRAPS O2): Quote a job's cover overhang for this job (fields.cover_overhang: {len, dep} mm, 0-15), on a copy of the card."""
    v = fields.get("cover_overhang") if isinstance(fields, dict) else None
    if not isinstance(v, dict):
        return raw
    cell = {f"cover_overhang_{k}_mm": v[k] for k in ("len", "dep") if _isnum(v.get(k)) and 0 <= v[k] <= 15}
    if _isnum(v.get("hinge")) and 0 <= v["hinge"] <= 5:                # H2: the hinge play, this job
        cell["hinge_play_mm"] = v["hinge"]
    if not cell:
        return raw
    out = copy.deepcopy(raw)
    out.setdefault("rigid", {}).update(cell)
    return out


def with_job_liners(raw, fields):
    """JOB_LINER L3 / L4 (was G7): Quote a job's own top / inner liner for this job (fields.top_liner / inner_liner: {gsm, bf}) on the paper
    picked, kraft included, kept on a copy of the card (materials.job_liners); the grades are never changed. The card passed in is never changed."""
    if not isinstance(fields, dict):
        return raw
    jl = {}
    for key, side, face in (("top_liner", "o", fields.get("outside_face") or "kraft"), ("inner_liner", "i", fields.get("inside_face") or "kraft")):
        v = fields.get(key)
        if face in LINER_FACES + ("kraft",) + SHADE_FACES and isinstance(v, dict):
            cell = {k: v[k] for k, (lo, hi) in (("gsm", GSM_RANGE), ("bf", BF_RANGE)) if _isnum(v.get(k)) and lo <= v[k] <= hi
                    and (k == "gsm" or not face.startswith("duplex"))}
            if cell:
                jl[side] = {"face": face, **cell}
    if not jl:
        return raw
    out = copy.deepcopy(raw)
    out.setdefault("materials", {})["job_liners"] = jl
    return out


def duplex_rate(m, back=None, bf=None, gsm=None):
    """C3: duplex ₹/kg: white back (when stocked and priced) → duplex_per_kg → the top sheet price (old cards).
    back ("grey" | "white", 14 Dec): the back a brief names, priced on its own; None = the card's one back, as before.
    bf (14 Dec): the liner's BF; a price for that BF in the back's table (duplex_grey_by_bf / duplex_white_by_bf) wins, blank = the flat price."""
    white_ = (back or m.get("duplex_back")) == "white"
    one_ = price_by(m, "duplex_white" if white_ else "duplex_grey") == "one"      # 17 Dec (PRICE_BASIS): one rate: no table read
    band = None if one_ else m.get("duplex_white_by_gsm" if white_ else "duplex_grey_by_gsm")          # 17 Dec (TOP_PAPERS D2): by GSM band, never by BF
    v = band.get(duplex_band(gsm)) if isinstance(band, dict) else None
    if _isnum(v):
        return v
    tab = None if one_ else m.get("duplex_white_by_bf" if white_ else "duplex_grey_by_bf")       # D5: by-BF rows saved before 17 Dec: their average
    rows = [x for x in tab.values() if _isnum(x)] if isinstance(tab, dict) else []
    if rows:
        return round(sum(rows) / len(rows), 2)
    kind = back or ("white" if m.get("duplex_back") == "white" else "grey")       # 16 Dec (DUPLEX_KINDS_MATRIX K4): each back its own price
    flat = m.get("duplex_white_back_per_kg" if kind == "white" else "duplex_grey_per_kg")
    if _isnum(flat):
        return flat
    return m["duplex_per_kg"] if _isnum(m.get("duplex_per_kg")) else None     # an old card not yet written out (K6); never the other back's own price


OUTSIDE_FACES = {"kraft": "Brown kraft", "golden": "Golden kraft", "black": "Black kraft", "coloured": "Coloured kraft (red, blue…)",
                 "white_top": "White-top kraft", "duplex_grey": "Duplex, grey back", "duplex_white": "Duplex, white back"}   # 20 Dec (K1): black, coloured
INSIDE_FACES = {"kraft": "Brown kraft", "white_top": "White-top kraft", "duplex_grey": "Duplex, grey back", "duplex_white": "Duplex, white back"}
FACE_KIND = {"kraft": "kraft", "golden": "kraft", "black": "kraft", "coloured": "kraft", "white_top": "white_top", "duplex_grey": "duplex", "duplex_white": "duplex"}
FACE_BACK = {"duplex_grey": "grey", "duplex_white": "white"}


def grade_faces(g, m):
    """(outside, inside) face keys of a grade. An old card's top_paper "duplex" is the card's one duplex back."""
    t, i = (g or {}).get("top_paper", "kraft"), (g or {}).get("inner_paper", "kraft")
    if t == "duplex":
        t = "duplex_white" if (m or {}).get("duplex_back") == "white" else "duplex_grey"
    return (t if t in OUTSIDE_FACES else "kraft", i if i in INSIDE_FACES else "kraft")


def pick_grade(rc, strength, ply, ofc, ifc):
    """14 Dec: the grade to build from. The one asked for, unless the brief names a paper it doesn't have and the
    factory has an offered grade that does: then the closest such grade that is at least as strong (by its papers'
    total GSM). With no such grade the asked-for grade is used and the paper is swapped onto it."""
    g = grade_of(rc, strength)
    if not (ofc or ifc):
        return g
    m = rc["materials"]
    want = (ofc or grade_faces(g, m)[0], ifc or grade_faces(g, m)[1])
    if grade_faces(g, m) == want:
        return g
    weight = lambda x: sum(a for a, _ in grade_layers(x, ply))
    ok = [x for x in m["grades"].values() if isinstance(x, dict) and x.get("offered", True) is not False
          and x.get("top_gsm") is not None and grade_faces(x, m) == want and weight(x) >= weight(g)]
    return min(ok, key=weight) if ok else g


def outside_faces(rc):
    """The outside papers a factory offers: its own list (capability.outside_faces), else worked out from its old settings
    (shades, board colours, a grade on duplex) so an old card offers exactly what it did."""
    cap, m = (rc or {}).get("capability") or {}, (rc or {}).get("materials") or {}
    own = cap.get("outside_faces")
    used = {grade_faces(g, m)[0] for g in (m.get("grades") or {}).values() if isinstance(g, dict) and g.get("offered", True) is not False}
    if isinstance(own, list):                        # 14 Dec: a paper a grade uses is offered too; a stored one stays until removed
        return [f for f in OUTSIDE_FACES if f in own or f in used] or ["kraft"]
    out = ["kraft"] + [f for f in OUTSIDE_FACES if f in used and f != "kraft"]
    out += [f for f in SHADE_FACES if f in (m.get("kraft_shades") or [])]
    if "white" in (cap.get("board_colours") or []):
        out.append("white_top")
    if any((g or {}).get("top_paper") == "duplex" for g in (m.get("grades") or {}).values()):
        out.append("duplex_white" if m.get("duplex_back") == "white" else "duplex_grey")
    return [f for f in OUTSIDE_FACES if f in out]


def inside_faces(rc):
    cap, m = (rc or {}).get("capability") or {}, (rc or {}).get("materials") or {}
    own = cap.get("inside_faces")
    used = {grade_faces(g, m)[1] for g in (m.get("grades") or {}).values() if isinstance(g, dict) and g.get("offered", True) is not False}
    if isinstance(own, list):
        return [f for f in INSIDE_FACES if f in own or f in used] or ["kraft"]
    out = ["kraft"] + [f for f in INSIDE_FACES if f in used and f != "kraft"]
    if cap.get("white_inside") is True:
        out.append(m.get("inside_paper") if m.get("inside_paper") in INSIDE_PAPERS else "white_top")
        if out[-1] == "duplex":
            out[-1] = "duplex_white" if m.get("duplex_back") == "white" else "duplex_grey"
    return [f for f in INSIDE_FACES if f in out]


INSIDE_PAPERS = {"white_top": "White-top kraft", "duplex": "Duplex"}


def white_inside(rc):
    """C2: the inner liner paper a factory offers for a white inside (white_top | duplex), or None (brown only)."""
    cap, m = (rc or {}).get("capability") or {}, (rc or {}).get("materials") or {}
    if isinstance(cap.get("inside_faces"), list):                    # 14 Dec: the factory's own list of inside papers
        whites = [f for f in inside_faces(rc) if f != "kraft"]
        return ("white_top" if "white_top" in whites else "duplex") if whites else None
    if cap.get("white_inside") is not True:
        return None
    return m.get("inside_paper") if m.get("inside_paper") in INSIDE_PAPERS else "white_top"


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
    own = (b.get("gsm_prices") or {}).get(f"{gsm:g}") if isinstance(b.get("gsm_prices"), dict) and b.get("price_by") != "one" else None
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


def kraft_shades(rc):
    """Kraft shades the factory stocks: natural always, then the ones ticked (materials.kraft_shades)."""
    sh = ((rc or {}).get("materials") or {}).get("kraft_shades")
    if isinstance(((rc or {}).get("capability") or {}).get("outside_faces"), list):          # 14 Dec: golden is a face now
        sh = [f for f in SHADE_FACES if f in outside_faces(rc)]
    return ["natural"] + [x for x in KRAFT_SHADES if x != "natural" and isinstance(sh, list) and x in sh]


def shade_extra(rc, shade):
    """Extra ₹/kg over natural for a kraft shade the factory stocks; 0 for natural, blank or a shade not stocked."""
    if not shade or shade == "natural" or shade not in kraft_shades(rc):
        return 0
    return _num((((rc or {}).get("materials") or {}).get("kraft_shade_extra") or {}).get(shade))


def _paper_kind(p):
    p = str(p or "kraft")
    return "duplex" if p.startswith("duplex") else "white_top" if p == "white_top" else "kraft"


def _bs_after_swap(bs, grade, liners, flutes, layers, m):
    """17 Dec (AUDIT_FIX_MATRIX_1 C9): the factory's stated BS holds for the grade's own papers. With the top or inner liner swapped
    (another paper, GSM or BF), it is scaled by our burst estimate for the board built ÷ our estimate for the grade's own board."""
    built = [l for l in layers if l.get("corrugated") and "takeup" not in l and l["role"] != "Starch"]
    if len(built) != len(liners):
        return bs
    own_kind = {0: _paper_kind(grade.get("top_paper")), len(liners) - 1: _paper_kind(grade.get("inner_paper"))}
    own = [(g, DUPLEX_STRENGTH_BF if own_kind.get(i) == "duplex" else b) for i, (g, b) in enumerate(liners)]
    now = [(l["gsm"], l.get("bf") or 0) for l in built]
    swapped = any(_paper_kind(built[i].get("paper")) != k for i, k in own_kind.items()) or now != own
    if not swapped:
        return bs
    med = sum(flute_paper(grade, i)[0] * m["takeup"].get(f, 1.3) * flute_paper(grade, i)[1] / 1000 * 0.5 for i, f in enumerate(flutes))
    est = lambda ls: sum(g * b / 1000 for g, b in ls) + med        # noqa: E731
    return round(bs * est(now) / est(own), 1) if est(own) > 0 else bs


def board_build(s, rc):
    """Layers of the board with GSM and BF per layer, kg/m² and ₹/m² (material only, from paper reels).
    The grade gives the liners (grade_layers: top, middle liners on 5, 7 and 9-ply, inner) and the flute paper."""
    if s.get("route") == "rigid":
        return rigid_board(s, rc)
    if _card(s):
        return carton_board(s, rc)
    m = rc["materials"]
    ply, flute = s["ply"], s["flute"]
    ofc, ifc = s.get("outside_face"), s.get("inside_face")           # 14 Dec: the faces a brief names (Quote a job)
    ofc = ofc if ofc in OUTSIDE_FACES else None
    ifc = ifc if ifc in INSIDE_FACES else None
    grade = grade_at(pick_grade(rc, s["strength"], ply, ofc, ifc), ply)
    litholam = s.get("route") == "litholam"          # 16 Dec: on flute only (offset on board prints the top liner); printed or not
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
    liners = liners_own = grade_layers(grade, ply)
    n_liners = len(liners)
    if not litholam:                                         # 17 Dec (JOB_LINER L3 / L4): this job's own kraft top / inner liner (Quote a job)
        liners = list(liners)
        for i_, sd_ in ((0, "o"), (n_liners - 1, "i")):
            jl_ = job_liner(m, sd_, "kraft")
            if jl_ and (i_ or n_liners > 1):
                liners[i_] = (jl_["gsm"] if _isnum(jl_.get("gsm")) else liners[i_][0], jl_["bf"] if _isnum(jl_.get("bf")) else liners[i_][1])
    own_faces = (rc.get("capability") or {}).get("outside_faces")
    gface = paper if paper in FACE_KIND else None                    # the grade's own top paper: white-top, a duplex, golden
    top_kind = FACE_KIND[ofc] if ofc else (FACE_KIND[gface] if gface and gface != "kraft" else "duplex" if paper == "duplex"
                                           else "white_top" if (s["board_colour"] == "white" or paper == "white_top") else "kraft")
    if not ofc and top_kind == "white_top" and gface != "white_top" and isinstance(own_faces, list) and "white_top" not in own_faces and any(f.startswith("duplex") for f in own_faces):
        top_kind = "duplex"                                          # a factory that offers duplex but no white-top: white means its duplex
        ofc = next(f for f in own_faces if f.startswith("duplex"))
    obk = FACE_BACK.get(ofc) if ofc else FACE_BACK.get(gface)
    shade = (ofc if ofc in SHADE_FACES else None) if ofc else (gface if gface in SHADE_FACES else s.get("kraft_shade") if s.get("board_colour") != "white" else None)
    tint = shade_extra(rc, shade)                            # visible kraft liners only (top and inner): stacks on
                                                             # the BF price + light-paper band, or on a chip price
    if s.get("route", "corrugated") != "corrugated":
        inside, ibk = None, None
    elif ifc:
        inside = None if ifc == "kraft" else FACE_KIND[ifc]
        ibk = FACE_BACK.get(ifc)
    elif s.get("inside_colour") == "white":
        inside, ibk = white_inside(rc), None
    else:                                                    # the grade's own inner paper (kraft unless the factory set it)
        ip = grade.get("inner_paper", "kraft")
        inside = None if ip == "kraft" or ip not in INSIDE_FACES else FACE_KIND[ip]
        ibk = FACE_BACK.get(ip)
    for i, (gsm, bf) in enumerate(liners):
        if i == 0 and litholam:                       # 16 Dec (M2): the brief's carton board and GSM at the factory's carton board price
            cb_ = carton_board(s, rc)
            layers.append({"role": "Printed top sheet", "gsm": cb_["gsm"], "per_kg": cb_["layers"][0]["per_kg"], "corrugated": False,
                           "board_label": cb_["grade_label"]})
        elif i == 0 and top_kind == "duplex":
            dface = "duplex_" + (obk or ("white" if m.get("duplex_back") == "white" else "grey"))
            if gface != dface and not (paper == "duplex" and not ofc):                       # 17 Dec (G1 / G3): the grade's duplex cell, or from stock
                gsm, _b = liner_in(m, grade, "o", dface, gsm, bf)
            layers.append({"role": "Duplex top liner", "gsm": gsm, "bf": DUPLEX_STRENGTH_BF, "per_kg": own("duplex", bf, gsm, duplex_rate(m, obk, gsm=gsm)),
                           "corrugated": True, "paper": "duplex"})
        elif i == 0 and top_kind == "white_top":
            gsm, wbf = (gsm, bf) if gface == "white_top" else liner_in(m, grade, "o", "white_top", gsm, bf)      # W3 / W4, G1 / G3
            layers.append({"role": "White-top liner", "gsm": gsm, "bf": wbf, "per_kg": own("white_top", wbf, gsm, white_top_rate(m, wbf) + (light(gsm) if white_top_bfs(m) else 0)),
                           "corrugated": True, "paper": "white_top"})
        elif i == n_liners - 1 and i and inside == "duplex":           # C2: white inside, priced at that paper's rate
            dface = "duplex_" + (ibk or ("white" if m.get("duplex_back") == "white" else "grey"))
            ip_ = grade.get("inner_paper", "kraft")
            if ip_ != dface and ip_ != "duplex":
                gsm, _b = liner_in(m, grade, "i", dface, gsm, bf)
            layers.append({"role": "Duplex inner liner", "gsm": gsm, "bf": DUPLEX_STRENGTH_BF, "per_kg": own("duplex", bf, gsm, duplex_rate(m, ibk, gsm=gsm)),
                           "corrugated": True, "paper": "duplex", "inside": True})
        elif i == n_liners - 1 and i and inside == "white_top":
            gsm, wbf = (gsm, bf) if grade.get("inner_paper") == "white_top" else liner_in(m, grade, "i", "white_top", gsm, bf)
            layers.append({"role": "White-top inner liner", "gsm": gsm, "bf": wbf,
                           "per_kg": own("white_top", wbf, gsm, white_top_rate(m, wbf) + (light(gsm) if white_top_bfs(m) else 0)), "corrugated": True,
                           "paper": "white_top", "inside": True})
        else:
            per_kg = own("kraft", bf, gsm, _bf_rate(m["paper_bf"], bf) + light(gsm))
            if shade and shade != "natural" and (i == 0 or (i == n_liners - 1 and not (gface in SHADE_FACES and not ofc))):
                layers.append({"role": f"Kraft liner {bf} BF, {KRAFT_SHADES.get(shade, shade).lower()}", "gsm": gsm,
                               "bf": bf, "per_kg": per_kg + tint, "corrugated": True, "shade": shade})
            else:
                layers.append({"role": f"Kraft liner {bf} BF", "gsm": gsm, "bf": bf, "per_kg": per_kg, "corrugated": True})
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
    key = s["strength"] if s["strength"] in rc["materials"]["grades"] or bs_of_key(s["strength"]) is not None else "standard"
    if key not in rc["materials"]["grades"]:         # B6: a custom BS gets its grade for the labels below
        rc = {**rc, "materials": {**rc["materials"], "grades": {**rc["materials"]["grades"], key: grade_of(rc, key)}}}
    name = key.replace("_", " ") if key in DEFAULT_RATE_CARD["materials"]["grades"] \
        else f"custom BS {bs_of_key(key):g}" if bs_of_key(key) is not None else grade_label(rc, key)      # 20 Dec (audit): never the 3-ply label
    unlisted = sorted({l["bf"] for l in layers if "bf" in l and l.get("paper") is None
                       and bf_listed(m["paper_bf"], l["bf"]) != l["bf"]})
    extra_out = {}
    if inside:
        extra_out["inside_paper"] = inside
    if unlisted:                                             # C4: a BF the factory doesn't list
        extra_out["bf_notes"] = [f"{b:g} BF priced at your {bf_listed(m['paper_bf'], b):g} BF rate" for b in unlisted]
    for l_ in layers:                                        # 16 Dec (C4): a paper with no price of its own (duplex): refused, never a hidden one
        if l_.get("per_kg") is None:
            l_["per_kg"], l_["no_price"] = 0, True
    bs = grade_bs(grade, ply)
    if bs is not None and not litholam:                      # 17 Dec (AUDIT_FIX_MATRIX_1 C9): a liner swapped to another paper (or GSM / BF)
        bs = _bs_after_swap(bs, grade, liners_own, flutes, layers, m)
    if bs is not None:                                       # C5: the factory's own BS for this grade at this ply
        extra_out["bs"] = bs
    return {"ply": ply, "flute": flute, "strength": key, "grade_label": grade_label(rc, key, ply) if bs is not None
            else grade_label(rc, key), **extra_out,
            "top_paper": (top_kind if top_kind != "kraft" else paper) if not litholam else paper, "layers": layers, "gsm": round(gsm, 1),
            "kg_m2": round(gsm / 1000, 4), "corr_kg_m2": round(corr_gsm / 1000, 4),
            "inr_m2": round(sum(l["gsm"] / 1000 * l["per_kg"] for l in layers), 3),
            "corr_inr_m2": round(sum(l["gsm"] / 1000 * l["per_kg"] for l in layers if l["corrugated"]), 3),
            "grade_factor": round(paper_gsm / std_gsm, 3) if std_gsm else 1.0,
            "label": _board_label(ply, flute, name, layers, litholam)}


def _board_label(ply, flute, name, layers, litholam):
    """22 Dec (live check No. 18): the board as one line. A grade named by its strength ("BS 6 kg/cm² · 180/100/140 GSM") says the
    strength it was built for, then what these papers give, never the GSM twice ("…BS 6 … BS about 9.0" read as a contradiction)."""
    gsms = "/".join(f"{l.get('flat_gsm', l['gsm']):g}" for l in layers if l['role'] != 'Starch') + " GSM"
    note = _bs_note(layers, litholam)
    if str(name).startswith("BS ") and " · " in str(name):
        target = str(name).split(" · ")[0]
        return f"{ply}-ply {wall_name(ply, flute)}-flute, built for {target}, {gsms}" + note.replace(", BS about", "; these papers give about BS", 1)
    return f"{ply}-ply {wall_name(ply, flute)}-flute, {name} grade, {gsms}{note}"


def wall_name(ply, flute):
    """20 Dec: a board's flutes as they are made: 7-ply "BC" is B + C + C, so "BCC" (a double-wall name read as triple wall otherwise)."""
    try:
        fl = _flutes(int(ply), str(flute))
    except (TypeError, ValueError, KeyError):
        return flute
    return "".join(fl) if len(fl) != len(str(flute)) else flute


def _bs_note(layers, litholam=False):
    """19 Dec (BOARD_FROM_STOCK B8): the board's BS by our trade rule, said as an estimate."""
    if litholam:
        return ""
    try:
        bs = sum(l.get("flat_gsm", l["gsm"]) * l["bf"] / 1000 * (0.5 if "takeup" in l else 1)
                 for l in layers if l["role"] != "Starch" and l.get("bf") is not None)
    except (KeyError, TypeError):
        return ""
    return f", BS about {bs:.1f} kg/cm² (our estimate; the mill certificate confirms)" if bs > 0 else ""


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
        # 17 Dec (AUDIT_FIX_MATRIX_1 C1): the ratio covers the grade and the kraft shade only; the base keeps the box's own top and
        # inside papers, so a white or duplex top (or a white inside) is added once, at the factory's white-top % below
        rc_b = rc if not (rc.get("materials") or {}).get("job_liners") else \
            {**rc, "materials": {k: v for k, v in rc["materials"].items() if k != "job_liners"}}      # JOB_LINER L5: a job's own liner moves the sheet price
        base = board_build({**s, "strength": "standard", "print_method": "none", "kraft_shade": None,
                            **({"outside_face": "kraft"} if s.get("outside_face") in SHADE_FACES else {})}, rc_b)
        rate = rate * (board["corr_inr_m2"] / base["corr_inr_m2"] if base.get("corr_inr_m2") else board["grade_factor"])
    white = s.get("board_colour") == "white" or board.get("top_paper") in ("white_top", "duplex")
    if white and s.get("print_method") != "offset":                                 # litho-lam covers the board
        rate = rate * (1 + br.get("white_top_pct", 0) / 100)
    if board.get("inside_paper"):                                                   # C2: a white inner liner, once more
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
DESIGN_BOARD_TICKED = {"mailer": [(3, "G")], "product": [(3, "G")], "lidbase": [(5, "AB")],
                       "shipping": [(5, "AB"), (5, "AA"), (7, "ABC"), (7, "BBC"), (7, "AAA"), (7, "ABA"), (7, "ACA"), (7, "BBB"), (7, "BCB"), (7, "CCC")]}
SHEET_FLUTES = {3: ("E", "B", "C"), 5: ("BC",), 7: ("BC",), 9: ("BC",)}      # what corrugated-sheet suppliers stock


# ---------------------------------------------------------------- wall construction (TAB3 item 2)
# A combination is named by its flutes outside to inside: "E" (single wall), "BC" (double), "ABC" (triple). Plies follow:
# 1 flute = 3-ply, 2 = 5-ply, 3 = 7-ply (4 = the old 9-ply BC). Old 7-ply codes keep their spec flute ("BC" = B, C, C).
def combo_key(ply, flute):
    return "".join(_flutes(int(ply or 3), flute))


COMBO_SPEC = {combo_key(p, f): (p, f) for p in (3, 5, 7, 9) for f in FLUTES_FOR_PLY[p]}
# the ticks the form offers (TAB3 spec); the rest (EE, CC, BCC, BBB, CCC, BCBC) show only when a card holds them
COMBO_TICKS = {"single": ["A", "B", "C", "E", "F", "G"], "double": ["BC", "EB", "AC", "AB", "BE", "AA", "BB", "CC"],
               "triple": ["ABC", "BBC", "AAA", "ABA", "ACA", "BBB", "BCB", "CCC"]}
COMBO_ORDER = [c for g in COMBO_TICKS.values() for c in g] + [c for c in COMBO_SPEC if not any(c in g for g in COMBO_TICKS.values())]
FLUTE_LETTERS = ("E", "B", "C", "A", "F", "G")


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


def price_rows(m, paper):
    """PRICE_BASIS S3: the table rows a paper is priced by: white-top its stocked BFs (else the kraft BFs), duplex the GSM bands."""
    if paper == "white_top":
        return [str(b) for b in white_top_bfs(m)] or sorted((str(k) for k in (m.get("paper_bf") or {})), key=lambda x: int(x) if str(x).isdigit() else 0)
    return list(DUPLEX_BANDS)


def _write_price_basis(full):
    """S5: a card opens on the way it prices today: the table when any row has a price, else one rate. On the table, each blank row is
    written out with the one rate it priced at (so nothing is hidden and no price moves). Carton boards the same, by GSM."""
    m = full["materials"]
    pb = dict(m.get("price_by") or {}) if isinstance(m.get("price_by"), dict) else {}
    for paper, tab, flat in (("white_top", "white_top_by_bf", "white_top_per_kg"), ("duplex_grey", "duplex_grey_by_gsm", "duplex_grey_per_kg"),
                             ("duplex_white", "duplex_white_by_gsm", "duplex_white_back_per_kg")):
        t = dict(m.get(tab) or {}) if isinstance(m.get(tab), dict) else {}
        if pb.get(paper) not in PRICE_BY[paper]:
            old = m.get(tab.replace("_gsm", "_bf")) if paper != "white_top" and isinstance(m.get(tab.replace("_gsm", "_bf")), dict) else {}
            pb[paper] = PRICE_BY[paper][1] if any(_isnum(x) for x in t.values()) or any(_isnum(x) for x in old.values()) else "one"
        if pb[paper] != "one":
            back = None if paper == "white_top" else paper.split("_")[1]
            for r in price_rows(m, paper):
                if not _isnum(t.get(r)):
                    v = white_top_rate(m, int(r)) if paper == "white_top" else duplex_rate({**m, "price_by": {}}, back, gsm={"lt250": 200, "250_350": 300, "gt350": 400}[r])
                    if _isnum(v):
                        t[r] = v
            m[tab] = t
    m["price_by"] = pb
    for b in (full.get("carton") or {}).get("boards", {}).values():
        if not isinstance(b, dict):
            continue
        gp = dict(b.get("gsm_prices") or {}) if isinstance(b.get("gsm_prices"), dict) else {}
        if b.get("price_by") not in ("one", "gsm"):
            b["price_by"] = "gsm" if any(_isnum(x) for x in gp.values()) else "one"
        if b["price_by"] == "gsm" and _isnum(b.get("per_kg")):
            for g in (b.get("gsm") or []) if isinstance(b.get("gsm"), list) else []:
                if _isnum(g) and not _isnum(gp.get(f"{g:g}")):
                    gp[f"{g:g}"] = b["per_kg"]
            b["gsm_prices"] = gp


def card_for_form(rc):
    """The full card the workspace edits: an old card's wall construction written out as ticks (same offered set),
    and its paper stock derived from the grades. Its BF list is written out whole (same rows, same prices), so a
    BF the factory removes stays removed (C4)."""
    full = full_rate_card(rc)
    rc_cap = (rc or {}).get("capability") if isinstance((rc or {}).get("capability"), dict) else {}
    if rc_cap.get("flute_combos") == []:                    # 17 Dec (F5): blank walls stay blank on the form (priced as B / BC, listed as assumed)
        full["capability"]["flute_combos"] = []
        for k_ in ("flutes", "plies"):
            if k_ in rc_cap:
                full["capability"][k_] = copy.deepcopy(rc_cap[k_])
    if isinstance((rc or {}).get("published_parts"), dict):      # 17 Dec (F8): a factory set up with the split publish: never answered stays blank on the
        rc_rg = rc.get("rigid") if isinstance(rc.get("rigid"), dict) else {}      # form (priced as board cutter + flat die and by hand, listed as assumed).
        if isinstance(full.get("rigid"), dict) and rc_rg.get("cut_methods") is None:      # Older cards keep what they price written out (15 Dec)
            full["rigid"]["cut_methods"] = None
        rc_cr = rc_cap.get("rigid") if isinstance(rc_cap.get("rigid"), dict) else {}
        if isinstance(full["capability"].get("rigid"), dict) and rc_cr.get("make") is None:
            full["capability"]["rigid"]["make"] = None
    full["materials"]["paper_bf_whole"] = True
    if isinstance(full["operations"].get("stitch"), dict):          # 20 Dec (S1): the pin unit written out as it prices today
        full["operations"]["stitch"]["pin_unit"] = pin_unit(full["operations"]["stitch"])
    # 20 Dec (user): a BF listed without a price stays on the form (blank, "Not used until priced"); the marker is worked out, never saved
    unp_ = full["materials"].pop("paper_bf_unpriced", None) or []
    own_ = ((rc or {}).get("materials") or {}).get("paper_bf")
    if isinstance(own_, dict) and any(_isnum(v) for v in own_.values()):     # its own list priced in part (none priced: our typical list, as before)
        for k_ in unp_:
            full["materials"]["paper_bf"].setdefault(k_, None)
    _write_price_basis(full)                              # 17 Dec (PRICE_BASIS S5): the switch, as it prices today
    # SHEETS_MATRIX S6: the "Sheet sizes" choice written out as it prices today, so the page shows the right fields and a save keeps prices
    full["capability"]["press_sheets_mode"] = sheets_mode(full, "carton")
    full["capability"]["corr_sheets_mode"] = sheets_mode(full, "corrugated")
    rg_s = full.get("rigid")
    if isinstance(rg_s, dict):
        rg_s["board_sheets_mode"] = sheets_mode(full, "greyboard")
        if not rg_s.get("board_sheets") and rg_s["board_sheets_mode"] == "fixed":
            rg_s["board_sheets"] = [list(x) for x in greyboard_sheets(full)]
    if flute_combos(full) is None:
        full["capability"]["flute_combos"] = derived_combos(full)
    if isinstance(full["materials"].get("papers_stocked"), dict):          # 17 Dec: a blank (null) part reads as absent everywhere
        full["materials"]["papers_stocked"] = {k: ({b_: g for b_, g in v.items() if g is not None} if isinstance(v, dict) and k != "prices" else v)
                                               for k, v in full["materials"]["papers_stocked"].items() if v is not None}
    # 19 Dec (BOARD_FROM_STOCK B4): the stock is no longer written out from the grades; a stock the factory never gave stays
    # blank, so its boards stay on the default papers (a saved card prices the same through the form)
    m_ = full["materials"]                                  # 16 Dec (DUPLEX_KINDS_MATRIX K6): each back its own price, written out from the old one
    if _isnum(m_.get("duplex_per_kg")):
        for k_ in ("duplex_grey_per_kg", "duplex_white_back_per_kg"):
            if not _isnum(m_.get(k_)):
                m_[k_] = m_["duplex_per_kg"]
    rg_r = full.get("rigid")                               # RIGID_BOARDS_MATRIX B4: the boards written out as rows, so a save keeps every price
    if isinstance(rg_r, dict) and not isinstance(rg_r.get("boards"), list):
        rg_r["boards"] = board_rows_for_form(full)
    rg_ = (full.get("capability") or {}).get("rigid")      # 15 Dec (R1): the kappa thicknesses it prices today, written out, so a save keeps the offer
    if isinstance(rg_, dict) and rg_.get("kappa") is None:
        rg_["kappa"] = kappa_offered(full)
    if isinstance(rg_, dict) and rg_.get("linings") is None:      # 15 Dec (R2): the inside linings it prices today
        rg_["linings"] = rigid_inside_offered(full)
    cap = full["capability"]                         # 15 Dec (Factory matrix): each box type's own lists, written out from the one list
    for key, one in (("finishes", cap.get("finishes") or []), ("extras", cap.get("extras") or []), ("pantone", cap.get("pantone"))):
        by = cap.get(key + "_by_type") if isinstance(cap.get(key + "_by_type"), dict) else {}
        cap[key + "_by_type"] = {t_: (by[t_] if by.get(t_) is not None else (list(one) if isinstance(one, list) else one)) for t_ in ("corrugated", "carton", "rigid")}
    by_ins = cap.get("inserts_by_type") if isinstance(cap.get("inserts_by_type"), dict) else {}
    cap["inserts_by_type"] = {t_: (by_ins[t_] if by_ins.get(t_) is not None else (list(INSERT_KINDS) if cap.get("inserts") else [])) for t_ in ("corrugated", "carton")}
    cb_ = full["carton"]
    if cb_.get("strip_offered") is None:
        cb_["strip_offered"] = bool(full["operations"]["strip"].get("offered"))
    if cb_.get("hand_paste") is None:
        cb_["hand_paste"] = cb_.get("hand_glue_per_box") is not None
    if (cb_.get("folder_gluer") or {}).get("crash_lock") is None:
        cb_["folder_gluer"]["crash_lock"] = True
    if (cb_.get("folder_gluer") or {}).get("offered") is None:
        cb_["folder_gluer"]["offered"] = True
    if (cb_.get("folder_gluer") or {}).get("corner_gluing") is None:
        cb_["folder_gluer"]["corner_gluing"] = True
    pr_f = full["printing"]                          # 15 Dec: each type's own plate unit and second pass, written out as what it prices today
    rpf = full["rigid"].setdefault("print", {}) if isinstance(full.get("rigid"), dict) else {}
    if pr_f.get("board_offset_plate_unit") is None:
        pr_f["board_offset_plate_unit"] = pr_f.get("offset_plate_unit") or "plate"
    if rpf.get("offset_plate_unit") is None and isinstance(full.get("rigid"), dict):
        rpf["offset_plate_unit"] = pr_f.get("offset_plate_unit") or "plate"
    if pr_f.get("board_offset_extra_pass") is None and _isnum(pr_f.get("offset_extra_pass")):
        pr_f["board_offset_extra_pass"] = pr_f["offset_extra_pass"]
    if isinstance(full.get("rigid"), dict) and rpf.get("offset_extra_pass") is None and _isnum(pr_f.get("offset_extra_pass")):
        rpf["offset_extra_pass"] = pr_f["offset_extra_pass"]
    cbi_ = cb_.setdefault("bought_inserts", {})       # 15 Dec: the carton's unit for bought inserts, written out as what it prices with today
    if cbi_.get("unit") not in INSERT_UNITS:
        cbi_["unit"] = (full.get("bought_inserts") or {}).get("unit") if (full.get("bought_inserts") or {}).get("unit") in INSERT_UNITS else "piece"
    cm_ = full["commercial"]
    if cm_.get("charges_tools") is None and isinstance(cb_.get("charges_tools"), bool):      # Mono carton's earlier question, now every type
        cm_["charges_tools"] = cb_["charges_tools"]
    saved_modes = (rc or {}).get("modes") if isinstance((rc or {}).get("modes"), dict) else {}
    for k_, fn_ in RETIRED_TICKS.items():             # 15 Dec: a retired tick's saved side written out as the values it meant, so a save from
        if saved_modes.get(k_) == "simple":           # the page keeps the price (packing 0, standard sheet sizes, no finishing minimum, one die price)
            fn_(full)
            full["modes"].pop(k_, None)
    if full["carton"].get("cut_methods") is None:        # 15 Dec: a card that never answered "Cutting methods you run": the methods it prices
        full["carton"]["cut_methods"] = [m for m, r in CUT_METHOD_ROUTE.items() if route_offered(full["operations"], r)]
    return full
# ladder rungs: (id, label, ply, flute, strength)
LADDER_LIGHT = [("light", "Light", 3, "E", "standard"), ("everyday", "Everyday", 3, "B", "standard"),
                ("sturdy", "Sturdy", 3, "B", "medium"), ("strong", "Strong", 5, "EB", "medium")]
LADDER_HEAVY = [("light", "Light", 3, "B", "standard"), ("everyday", "Everyday", 3, "C", "medium"),
                ("strong", "Strong", 5, "BC", "medium"), ("heavy", "Heavy", 5, "BC", "heavy"),
                ("extra", "Extra heavy", 7, "BC", "extra_heavy"), ("quad", "Quad wall", 9, "BC", "extra_heavy")]
LADDERS = {"mailer": LADDER_LIGHT, "product": LADDER_LIGHT, "tray": LADDER_LIGHT,
           "lidbase": LADDER_HEAVY, "shipping": LADDER_HEAVY}
FLUTE_PITCH = {"G": 1.8, "F": 2.4, "E": 3.2, "B": 6.5, "C": 7.9, "A": 8.7}          # mm, crest to crest
PRINT_ON = {"G": "crisp", "F": "crisp", "E": "crisp", "B": "good", "C": "bold", "A": "bold"}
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
    if _isnum(board.get("bs")):                      # C5: the factory's stated BS for this grade and ply
        burst = board["bs"]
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
    if isinstance(rc["capability"].get("outside_faces"), list) and not any(f == "white_top" or str(f).startswith("duplex") for f in outside_faces(rc)):
        colours = [c for c in colours if c != "white"]       # 16 Dec (BRAND_MATRIX B1): white only where a white paper is offered outside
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


def flutes_by_ply(rc):
    """20 Dec (phone bug): the flutes this factory makes at each ply it makes, for a brief's default flute ({"3": ["E"], ...})."""
    return {str(p): flutes_made(rc, p) for p in (rc.get("capability") or {}).get("plies") or [] if flutes_made(rc, p)}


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
        g_ = grade_of(rc if "operations" in rc else full_rate_card(rc), strength)
        same = (ply, f, tuple(grade_layup(g_, ply)), tuple(grade_layup(g_, ply, "bf")))      # 19 Dec (BOARD_FROM_STOCK decision 2): a
        if same in seen:                                                                     # level the stock can't build stronger than the one below
            continue
        seen.update({(ply, f, strength), same})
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
    routes = [r for r in CUT_ROUTES.get(st, []) if route_offered(ops, r)]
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
    rc = _assume_machines(full_rate_card(rc))     # 17 Dec (BLOCKERS N1a): machines left unticked are assumed, as in pricing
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
    if carton and (rc.get("carton") or {}).get("cut_methods") == []:      # 15 Dec: every cutting method unticked in Factory → Carton line
        cannot.append("No cutting method for mono cartons")
    if s["style"] not in cap["styles"]:
        cannot.append(f"Does not make this style ({name})")
    routes = cut_routes(s, rc, geo)
    if s["style"] in cap["styles"] and not routes:
        cannot.append("No cutting operation for this box" +
                      (" (cut-outs or perforation need a die or digital cutting)" if geo["cutouts"] or geo.get("slots") or geo["perf_m"] else ""))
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
    mine = print_methods_for(rc, route)                  # 15 Dec: what this box type prints (a card with one list: the same on every type)
    if pm != "none" and pm not in mine:
        cannot.append({"flexo": "No flexo printing", "offset": "No offset printing",
                       "digital": "No digital printing", "screen": "No screen printing"}[pm])
    elif pm == "offset" and route == "corrugated" and not offset_on_board(rc):     # 16 Dec: no litho-lam: offset on board, or not at all
        cannot.append("No offset printing on corrugated board")
    mxc = max_colours_for(rc, route, pm, (rc.get("carton") or {}).get("max_colours") if carton and _isnum((rc.get("carton") or {}).get("max_colours")) else cap["max_colours"])
    if (pm in ("flexo", "screen") or pm == "offset" and pm in mine) and s["print_colours"] > mxc:     # 15 Dec: cartons may have their own limit
        cannot.append(f"Prints up to {mxc:g} colours")
    if _litho_inside(s) and "flexo" not in mine:
        cannot.append("Inside print on litho-lam needs flexo")       # the inside is the flute's kraft liner
    so = (rc.get("carton") or {}).get("strip_offered") if carton else None        # 15 Dec (Factory matrix): the carton line's own stripping tick
    if geo["cutouts"] and not (so if isinstance(so, bool) else ops["strip"]["offered"]):
        cannot.append("Does not strip cut-outs (windows, handles, vents)")
    fgc = (rc.get("carton") or {}).get("folder_gluer") or {}
    if carton and "lock_bottom" in joint_ops_for(s) and (fgc.get("crash_lock") is False or fgc.get("offered") is False):
        cannot.append("Does not glue crash-lock bottoms")        # D4: crash-lock needs the folder-gluer
    if carton and CARTON_CORNERS.get(s.get("design")) and (fgc.get("corner_gluing") is False or fgc.get("offered") is False):
        cannot.append(f"Does not glue {CARTON_CORNERS[s['design']]}-corner cartons")       # 15 Dec: a folder-gluer option, like crash-lock
    elif carton and joint_ops_for(s) and fgc.get("offered") is False and not ((rc.get("carton") or {}).get("hand_paste") is not False
                                                                             and _isnum((rc.get("carton") or {}).get("hand_glue_per_box"))):
        cannot.append("No folder-gluer or hand pasting for this carton")
    if geo["window_m2"] and not ops["window_patch"]["offered"]:
        cannot.append("No window patching")
    if s["finish"] != "none" and s["finish"] not in finishes_for(rc, route):
        review.append(f"{s['finish'].replace('_', ' ').replace('lam', 'lamination')} not in your finishes")
    if finish_missing_rate(s, rc):
        cannot.append(f"Does not offer {finish_missing_rate(s, rc)} (no rate given)")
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
    # one minimum per box type: a mono carton must also clear its own minimum (FLOW_V2 change 3)
    cmoq = (rc.get("carton") or {}).get("min_qty") or 0
    if s.get("pantone") and pantone_for_method(rc, route, pm) is False and rules.get("pantone", True):
        review.append("Exact brand colour requested: you don't print Pantone")
    _moq_review(review, s["quantity"], cap["min_qty"], rules)
    if carton and s["quantity"] >= cap["min_qty"]:
        _moq_review(review, s["quantity"], cmoq, rules, "carton ")
    if carton and "card" in routes_offered(rc) and joint_ops_for(s) and outside_folder_gluer(geo, rc) \
            and not ((rc.get("modes") or {}).get("carton_glue") == "simple" and (rc.get("carton") or {}).get("glue_per_box_by_qty")) \
            and ((rc.get("carton") or {}).get("hand_glue_per_box") is None or "lock_bottom" in joint_ops_for(s)):
        review.append("Blank is outside your folder-gluer sizes")
    for x in s["extras"]:
        if x not in extras_for(rc, route) or rules.get("extras", True):
            review.append(f"{extra_name(x)} requested")
    if s["insert"] in INSERT_BOUGHT and bought_insert_rate(rc, s["insert"], route) is None:
        review.append(f"{INSERT_BOUGHT[s['insert']]} insert: priced as a board insert until the factory confirms")
    elif s["insert"] != "none" and (s["insert"] not in inserts_for(rc, route) or rules.get("insert")):      # 15 Dec (D1): kinds per box type
        review.append("Insert requested")
    if s["design_status"] in ("repeat", "modified") and rules.get("repeat", True):
        review.append("Reorder: confirm you hold the die and plates" if s["design_status"] == "repeat"
                      else "Modified design: check whether the existing die can be reused")
    for n in geo.get("notes") or []:
        review.append(n)
    return cannot, review


SLOT_MACHINES = ("cutter_creaser", "slotter", "creaser", "printer_slotter")     # C8: the slotted line, machine by machine
SLOT_PASS = {"cutter_creaser": ("Cutter-creaser: trim and long creases", "cutter_creaser"),
             "slot_crease": ("Slot and crease", "slotter"), "slotter": ("Slotting", "slotter"),
             "creaser": ("Creasing", "creaser"), "printer_slotter": ("Printer-slotter", "printer_slotter")}
HOLE_FEATURES = {"handle_holes", "vents"}         # the holes a punching pass adds to a slotted box


def _on(ops, k):
    return bool((ops.get(k) or {}).get("offered"))


def route_offered(ops, r):
    """Is this cutting route open? The slotter route runs on the combined creaser-slotter (slot_crease, today's one
    step), a slotter, or a printer-slotter (C8)."""
    if r == "slot_crease":
        return _on(ops, "slot_crease") or _on(ops, "slotter") or _on(ops, "printer_slotter")
    return _on(ops, r)


def slot_lines(ops):
    """C8: the machine lines that can slot a box, each a list of passes. A combined machine is one pass; the
    cutter-creaser (when ticked) trims the sheet first. No machine ticked = [["slot_crease"]], today's one step."""
    pre = ["cutter_creaser"] if _on(ops, "cutter_creaser") else []
    out = []
    if _on(ops, "printer_slotter"):
        out.append(["printer_slotter"])
    if _on(ops, "slot_crease"):
        out.append(pre + ["slot_crease"])
    if _on(ops, "slotter"):
        out.append(pre + ["slotter"] + (["creaser"] if _on(ops, "creaser") else []))
    return out


def _pass_cost(o, sheets, board_kg):
    """A cutting pass: set-up + run per 1,000 sheets and / or per kg (basis None: both, as old cards)."""
    basis = o.get("basis")
    per_kg = 0 if basis == "sheets" else board_kg * _num(o.get("per_kg"))
    return _num(o.get("setup")), (0 if basis == "kg" else sheets) * _num(o.get("per_1000")) / 1000 + per_kg


def hole_pass(s, rc, geo):
    """C8: a slotted box whose only cut-outs are handle or vent holes can keep the slotter and take an extra
    punching pass with a small die, when the factory ticks it."""
    feats = set(s.get("features") or [])
    return bool(_on(rc["operations"], "hole_punch") and geo["cutouts"] and feats and feats <= HOLE_FEATURES
                and not geo["perf_m"] and not geo.get("window_m2") and geo.get("form") != "trays" and not _card(s))


STITCH_WIRES = {"gi": "GI pin", "copper": "Copper-coated pin", "brass": "Brass / copper pin", "nickel": "Nickel-coated rust-proof pin"}   # 20 Dec (S2)
PIN_UNITS = {"1000": "₹ per 1,000 pins", "kg": "₹ per kg of wire"}       # 20 Dec (PINS_AND_PAPERS S1)


def pin_unit(o):
    """S1: how the pins are priced: the factory's choice, else per kg when a wire ₹/kg is typed (saved cards price as before), else per 1,000."""
    o = o if isinstance(o, dict) else {}
    if o.get("pin_unit") in PIN_UNITS:
        return o["pin_unit"]
    return "kg" if any(_isnum(o.get(w + "_per_kg")) for w in STITCH_WIRES) else "1000"
PIN_SPACING_MM, PIN_G = 50, 0.34                  # C7 defaults; 20 Dec (decision 3): 0.34 g a pin, the manufacturer's sheet (was 0.25)


def stitch_pins(rc, geo):
    """C7 / UNITS_FIX U2: pins on one stitched joint: the factory's typed count, else joint height ÷ pin spacing + 1."""
    o = rc["operations"].get("stitch") or {}
    if _isnum(o.get("pins_per_joint")) and o["pins_per_joint"] >= 1:
        return int(o["pins_per_joint"])
    if _isnum(o.get("pins_per_box")) and o["pins_per_box"] >= 1:                 # S3: pins a box ÷ the box's stitched joints
        return math.ceil(o["pins_per_box"] / max(1, int(geo.get("joints") or 1)) - 1e-9)
    spacing = o.get("pin_spacing_mm") if _isnum(o.get("pin_spacing_mm")) and o["pin_spacing_mm"] > 0 else PIN_SPACING_MM
    return math.ceil(float(geo["inner_mm"][2]) / spacing - 1e-9) + 1


def stitch_labour(rc, geo):
    """UNITS_FIX U1: the stitching rate for one joint, in the factory's unit: a joint (as before), a pin (× pins), or an inch of
    box height (× the joint's height in inches)."""
    o = rc["operations"].get("stitch") or {}
    r, u = _num(o.get("per_box")), o.get("unit", "joint")
    if u == "pin":
        return r * stitch_pins(rc, geo)
    if u == "inch":
        return r * float(geo["inner_mm"][2]) / MM_PER_IN          # a rate per inch on the exact height (no size rounded)
    return r


def stitch_wire(s, rc, geo):
    """C7: wire cost of one stitched joint: pins (stitch_pins) × grams a pin × ₹/kg of wire.
    The brief's wire (stitch_wire) if the factory prices it, else its cheapest; no wire rate = ₹0 (today)."""
    o = rc["operations"].get("stitch") or {}
    unit = pin_unit(o)                                    # S1: per 1,000 pins, or per kg of wire
    suf = "_per_1000" if unit == "1000" else "_per_kg"
    rates = {w: float(o[w + suf]) for w in STITCH_WIRES if _isnum(o.get(w + suf))}
    pins = stitch_pins(rc, geo)
    if not rates:
        return {"inr": 0.0, "wire": None, "pins": pins}
    w = s.get("stitch_wire") if s.get("stitch_wire") in rates else min(rates, key=rates.get)
    if unit == "1000":
        return {"inr": pins * rates[w] / 1000, "wire": w, "pins": pins, "per_1000": rates[w]}
    g = o.get("g_per_pin") if _isnum(o.get("g_per_pin")) else PIN_G
    return {"inr": pins * g / 1000 * rates[w], "wire": w, "pins": pins, "per_kg": rates[w]}


CUT_METHOD_ROUTE = {"flat": "die_cut", "rotary": "rotary_die", "digital": "digital_cut"}


def cut_routes(s, rc, geo):
    ops = rc["operations"]
    cm = (rc.get("carton") or {}).get("cut_methods")
    if _card(s) and isinstance(cm, list):                              # 15 Dec: the carton line's own list (empty: no method, nothing cuts)
        routes = [r for r in CUT_ROUTES[s["style"]] if r in {CUT_METHOD_ROUTE.get(m) for m in cm}]
    else:
        routes = [r for r in CUT_ROUTES[s["style"]] if route_offered(ops, r)]
    d = designs.get(s.get("design"))
    if d and d.get("cut") == "die":                                     # die-cut design: no slotter
        routes = [r for r in routes if r != "slot_crease"]
    if ((geo["cutouts"] or geo.get("slots")) and not hole_pass(s, rc, geo)) or geo["perf_m"] or geo.get("form") == "trays" or _card(s):   # 24 Dec: lock slots need the die too
        # a slotter can't cut holes, perforate, trays or carton board
        routes = [r for r in routes if r != "slot_crease"]
    return routes


ROUTE_MACHINES = {"slot_crease": SLOT_MACHINES + ("slot_crease",), "die_cut": ("die_cut",),
                  "rotary_die": ("rotary_die",), "digital_cut": ("digital_cut",)}


SPLIT_DESIGNS = {None, "0201", "0200", "0203"}   # C12: plain slotted boxes only; shaped ones (handles, locks) can't split


def big_box(s, rc, geo):
    """C12, only when no sheet takes the blank: a plain slotted box too long for the sheet is made in 2 pieces, then
    4 (board, glue flaps, sheets, cutting and joints follow the pieces); a deckle too wide suggests a telescope; a
    litho-lam top sheet over the press suggests flexo, or 2 sheets with a seam when the factory ticks it.
    Returns (geometry or None, why not)."""
    cap = rc["capability"]
    if s["print_method"] == "offset" and not _card(s) and s.get("route") != "rigid":
        if cap.get("litholam_seam"):
            g = dict(geo, litho_seam=True)
            g["big_notes"] = ["Top sheet printed as 2 sheets with a seam: the box is bigger than your offset press"]
            if any(layout_options(s, rc, g, r) for r in cut_routes(s, rc, g)):
                return g, None
        if "flexo" in cap.get("print_methods", []):
            return None, "Too big for your offset press: ★ flexo print instead"
        return None, "Too big for your offset press"
    if not cap.get("split_big_boxes", True) or s["style"] not in dieline.SPLIT_STYLES or _card(s) \
            or s.get("design") not in SPLIT_DESIGNS or s.get("features") or "slot_crease" not in cut_routes(s, rc, geo):
        return None, None
    deep = False
    for n in (2, 4):
        pieces, draw = dieline.split_pieces(s["style"], s["inner_dims"], geo["caliper_mm"], n,
                                            glue_flap=_geo(rc, "glue_flap_mm"), **allowance_for(rc, s["ply"]))
        g = dict(geo)
        g.update(blank_mm=pieces[0]["blank_mm"], blank_m2=round(sum(p_["blank_m2"] for p_ in pieces), 4),
                 piece_blank_m2=pieces[0]["blank_m2"], net_m2=round(sum(p_["net_m2"] for p_ in pieces), 4),
                 joints=n * max(1, geo["joints"]), split_pieces=n, segments=draw["segments"], panels=draw["panels"],
                 drawing_mm=draw["blank_mm"], pieces_mm=[p_["blank_mm"] for p_ in pieces],
                 **{k: round(sum(p_[k] for p_ in pieces), 2) for k in ("cut_m", "crease_m", "perf_m", "rule_m")})
        g["big_notes"] = [f"Made in {n} pieces joined at the factory: the box is longer than your largest sheet"]
        g["notes"] = list(geo.get("notes") or []) + g["big_notes"]
        if layout_options(s, rc, g, "slot_crease"):
            return g, None
        mx = sorted(route_max_sheet(rc, "slot_crease"))
        deep = deep or min(pieces[0]["blank_mm"]) > mx[0] - 2 * _geo(rc, "sheet_trim_mm")
    if deep:
        return None, "Too deep for your largest sheet: make it as a lid-and-base box (telescope, FEFCO 0320)"
    return None, "Too big even in 4 pieces"


def sizing_line(s, rc, geo, layout):
    """C10/C11: board thickness, the blank allowance (yours or the default 4 × thickness) and the sheet, for the
    Quote-a-job line and the brand's outside size."""
    t = geo.get("caliper_mm")
    slotted = s["style"] in SLOTTED and not _card(s) and s.get("route") != "rigid"
    a = allowance_for(rc, s["ply"]) if slotted else {}
    ln = a.get("allowance_len") if a.get("allowance_len") is not None else a.get("allowance")
    dk = a.get("allowance_deckle") if a.get("allowance_deckle") is not None else a.get("allowance")
    default = slotted and ln is None and dk is None
    ln = round(4 * t, 1) if ln is None and slotted and t else ln
    dk = round(4 * t, 1) if dk is None and slotted and t else dk
    parts = [f"{s.get('flute') or ''} {t:g} mm".strip() if t else None]
    if slotted:
        al = f"{ln:g} mm" if ln == dk else f"{ln:g} × {dk:g} mm"
        parts.append(f"allowance {al}" + (" (default)" if default else ""))
    sh = layout["sheet_mm"] if layout else None
    if sh:
        parts.append(f"sheet {sh[0]:,.0f} × {sh[1]:,.0f} mm · {layout['sheet_m2']:.2f} m²")
    if geo.get("split_pieces"):
        parts.append(f"{geo['split_pieces']} pieces")
    o = geo.get("outer_mm") or []
    return {"caliper_mm": t, "allowance_len_mm": ln, "allowance_deckle_mm": dk, "allowance_default": default,
            "sheet_mm": sh, "sheet_m2": layout["sheet_m2"] if layout else None, "outer_mm": o,
            "pieces": geo.get("split_pieces") or 1, "text": " · ".join(p_ for p_ in parts if p_),
            "outside_text": f"Outside ≈ {o[0]:.0f} × {o[1]:.0f} × {o[2]:.0f} mm" if len(o) == 3 else ""}


def route_max_sheet(rc, route):
    """C12: the largest corrugated sheet along a route: the smallest max_sheet_mm of its ticked machines that set
    one, else the factory's capability.max_sheet_mm."""
    cap = rc["capability"]["max_sheet_mm"]
    ops = rc["operations"]
    best = None
    for k in ROUTE_MACHINES.get(route, ()):
        m = (ops.get(k) or {}).get("max_sheet_mm")
        if _on(ops, k) and isinstance(m, list) and len(m) == 2 and all(_isnum(x) and x > 0 for x in m):
            m = sorted(m)
            best = m if best is None else [min(best[0], m[0]), min(best[1], m[1])]
    if best is None:
        return cap
    c = sorted(cap)
    return [min(best[0], c[0]), min(best[1], c[1])]


# ---------------------------------------------------------------- layout

def _sized(lays, w_in, h_in, margins, src):
    for lay in lays:
        lay["standard_sheet_in"] = [w_in, h_in]
        lay["margins"] = dict(margins)
        lay["sheet_src"] = src
    return lays


def _limited(lays, margins, mn, mn_src, mx=None, mx_src=None):
    """SHEETS_MATRIX S5: each layout knows which smallest sheet (and largest) bounded it, for the working."""
    for lay in lays:
        lay["margins"] = dict(margins)
        if mn and (lay["sheet_mm"][0] <= mn[0] + 0.05 or lay["sheet_mm"][1] <= mn[1] + 0.05):
            lay["min_src"] = mn_src
        if mx:
            lay["max_mm"], lay["max_src"] = list(mx), mx_src
    return lays


def layout_options(s, rc, geo, route=None):
    """Every sensible way to lay the blank out on a sheet this factory can run. SHEETS_MATRIX (16 Dec): the sheet comes from the
    factory's own "Sheet sizes" choice (S6: fixed sizes bought, or any size between limits) and fits every machine it goes
    through (S2); a blank smallest sheet is no limit (S3); each layout names what bounded it (S5)."""
    cap = rc["capability"]
    bw, bh = geo["blank_mm"]
    mu = _geo(rc, "max_ups")
    mu = max(1, int(mu)) if _isnum(mu) else 24
    corr_m = {"gap": _geo(rc, "sheet_gap_mm"), "trim": _geo(rc, "sheet_trim_mm"), "end_trim": _geo(rc, "sheet_end_trim_mm")}
    cmn = _pair(_geo(rc, "min_sheet_mm"))
    if s["print_method"] == "offset" and not _card(s) and s.get("route") not in ("rigid", "litholam"):
        # OFFSET_CORRUGATED_SHEET_MATRIX: corrugated board printed offset: its own sheet and margins, inside the offset press, + the press gripper
        mx = sorted(route_max_sheet(rc, route) if route else cap["max_sheet_mm"])
        pmx, pmn = sorted(cap["press_max_mm"]), _pair(cap.get("press_min_mm"))
        pmn = sorted(pmn) if pmn else None
        cmn = sorted(cmn) if cmn else None
        grip = offset_gripper(rc)
        mg_ = {**corr_m, "gripper": grip, "offset_board": True}
        top = [min(mx[0], pmx[0]), min(mx[1], pmx[1])]
        if own_ups(s.get("sheet_override")):
            return [custom_layout(bw, bh, s["sheet_override"], mg_, top)]   # UPS_EDIT_MATRIX: its own layout
        if sheets_mode(rc, "corrugated") == "fixed":       # S6: the corrugated sheet sizes bought
            out = []
            for w_in, h_in in cap["corr_sheets_in"]:
                w, h = w_in * MM_PER_IN, h_in * MM_PER_IN
                if not _too_big([w, h], top):
                    out += _sized(dieline.layouts(bw, bh, w, h, w, h, gap=corr_m["gap"], trim=corr_m["trim"], gripper=grip,
                                                  end_trim=corr_m["end_trim"], max_ups=mu), w_in, h_in, mg_, "corrugated sheet you buy")
            return out
        lo = [max((cmn or [0, 0])[0], (pmn or [0, 0])[0]), max((cmn or [0, 0])[1], (pmn or [0, 0])[1])]
        lo_src = ("your offset press's smallest sheet" if pmn and (not cmn or pmn[0] > cmn[0] or pmn[1] > cmn[1])
                  else "your smallest corrugated sheet")
        def run(rot):
            lays = _limited(dieline.layouts(bw, bh, top[0], top[1], lo[0], lo[1], gap=corr_m["gap"], trim=corr_m["trim"], gripper=grip,
                                            end_trim=corr_m["end_trim"], max_ups=mu, rotations=rot), mg_, lo if any(lo) else None, lo_src)
            return _on_reels(_cut_off(lays, rc), rc) if sheets_mode(rc, "corrugated") == "reels" else lays
        return (run((True,)) if _flutes_up(s, rc) else []) or run((False, True))      # D1: flutes up the box when it fits, else as before
    if (s["print_method"] == "offset" and not geo.get("litho_seam")) or _card(s):   # carton board (any print), an on-flute sheet, or a rigid wrap
        card = _card(s) or s.get("route") == "rigid"     # 15 Dec (R-D6): a rigid wrap uses the Carton line's margins too
        ov = s.get("sheet_override")
        on_press = s["print_method"] == "offset" or s.get("route") == "rigid"
        press = {"gap": _press_geo(rc, "gap", card), "trim": _press_geo(rc, "trim", card), "gripper": _press_geo(rc, "gripper", card) if on_press else 0}
        if s.get("route") == "rigid":                     # wraps are cut one-up: their own gap (blank = the litho-lam press gap)
            wg = ((rc.get("rigid") or {}).get("wrap_gap_mm"))
            press["gap"] = wg if _isnum(wg) else _geo(rc, "press_gap_mm")
        if on_press:                                      # S2: the offset press bounds what it prints
            mmx, mmn, msrc = list(cap["press_max_mm"]), _pair(cap.get("press_min_mm")), "your offset press"
        else:                                             # M5: a carton not printed offset never goes on the press: the die-cutter bounds it
            cb_ = rc.get("carton") or {}
            mmx, mmn, msrc = _pair(cb_.get("diecut_max_mm")), _pair(cb_.get("diecut_min_mm")), "your die-cutter"
        if own_ups(ov):
            return [custom_layout(bw, bh, ov, press, mmx)]      # UPS_EDIT_MATRIX: its own layout (card, on flute, a rigid wrap)
        if card and isinstance(ov, dict) and isinstance(ov.get("sheet_mm"), (list, tuple)) and len(ov["sheet_mm"]) == 2:
            return [_override_layout(s, rc, bw, bh, ov, card=True)]        # 15 Dec: the sheet and ups typed for this carton quote
        if sheets_mode(rc, "carton") == "fixed":         # S6: the sizes bought
            out = []
            for w_in, h_in in cap.get("press_sheets_in") or []:
                w, h = w_in * MM_PER_IN, h_in * MM_PER_IN
                if mmx and any(a > b + 1 for a, b in zip(sorted((w, h)), sorted(mmx))):
                    continue
                out += _sized(dieline.layouts(bw, bh, w, h, w, h, **press), w_in, h_in, press, "sheet you buy")
            if out:
                return out
        cb_ = rc.get("carton") or {}                      # S6 range: any size between your limits, inside the machine's
        smx, smn = _pair(cb_.get("sheet_max_mm")), _pair(cb_.get("sheet_min_mm"))
        if smx or smn:                                    # the machine's limits and yours, compared small side to small side
            big = [1e5, 1e5]
            top = [min(a, b) for a, b in zip(sorted(mmx) if mmx else big, sorted(smx) if smx else big)]
            lo = [max(a, b) for a, b in zip(sorted(mmn) if mmn else [0, 0], sorted(smn) if smn else [0, 0])]
        else:                                             # the machine's own orientation, as before
            top = list(mmx) if mmx else [1e5, 1e5]
            lo = list(mmn) if mmn else [0, 0]
        lo_src = f"{msrc}'s smallest sheet" if mmn and (not smn or mmn[0] >= smn[0]) else "your smallest sheet you can get"
        # 17 Dec (AUDIT_FIX R13): a smallest sheet is never above the largest (the machine's or yours), side by side; the working
        # names the limit that bounded the largest sheet
        lo = [min(a, b) for a, b in zip(lo, top)]
        mine_top = bool(smx) and (not mmx or any(a < b - 0.05 for a, b in zip(sorted(smx), sorted(mmx))))
        top_src = "your largest sheet you can get" if mine_top else f"{msrc}'s largest sheet"
        return [{**lay, "press_min_mm": list(mmn) if mmn else None, "press_max_mm": list(mmx) if mmx else None}
                for lay in _limited(dieline.layouts(bw, bh, top[0], top[1], lo[0], lo[1], **press), press, lo if any(lo) else None, lo_src,
                                    (top if smx else mmx) if (smx or mmx) else None, top_src)]
    ov = s.get("sheet_override")
    corr_g = {**corr_m, "gripper": _num(_geo(rc, "sheet_gripper_mm"))}
    mx = route_max_sheet(rc, route) if route else cap["max_sheet_mm"]
    if own_ups(ov):                                           # UPS_EDIT_MATRIX: the factory's own layout for this quote
        return _reel_strip([custom_layout(bw, bh, ov, corr_g, mx)], rc)
    if isinstance(ov, dict) and isinstance(ov.get("sheet_mm"), (list, tuple)) and len(ov["sheet_mm"]) == 2:
        return _reel_strip([_override_layout(s, rc, bw, bh, ov)], rc)      # 13 Dec (P3): the factory typed its own sheet and ups for this quote
    if sheets_mode(rc, "corrugated") == "fixed":            # S6: the corrugated sheet sizes bought
        out = []
        for w_in, h_in in cap["corr_sheets_in"]:
            w, h = w_in * MM_PER_IN, h_in * MM_PER_IN
            if not _too_big([w, h], mx):
                out += _sized(dieline.layouts(bw, bh, w, h, w, h, gap=corr_g["gap"], trim=corr_g["trim"], gripper=corr_g["gripper"],
                                              end_trim=corr_g["end_trim"], max_ups=mu), w_in, h_in, corr_g, "corrugated sheet you buy")
        return out
    mn = cmn or (0, 0)

    def run(rot):
        lays = _limited(dieline.layouts(bw, bh, *mx, *mn, gap=corr_g["gap"], trim=corr_g["trim"], gripper=corr_g["gripper"],
                                        end_trim=corr_g["end_trim"], max_ups=mu, rotations=rot), corr_g, cmn, "your smallest corrugated sheet")
        return _on_reels(_cut_off(lays, rc), rc) if sheets_mode(rc, "corrugated") == "reels" else lays
    return (run((True,)) if _flutes_up(s, rc) else []) or run((False, True))      # D1: flutes up the box when it fits, else as before


def _flutes_up(s, rc):
    """22 Dec (AUDIT_MATHS D1, user: "fix the 7-ply flute direction first"): a slotted box is made with its flutes running up the box,
    so the blank's W+H side runs across the corrugator (the deckle, and the reel) and its length along the machine. Only where the
    factory runs its own sheets off the corrugator (reels or a size range); sheets bought in fixed sizes keep both ways."""
    return s.get("style") in SLOTTED and not _card(s) and s.get("route") not in ("rigid", "litholam") and sheets_mode(rc, "corrugated") != "fixed"


def _cut_off(lays, rc):
    """C3: the corrugator cuts the length anywhere inside its shortest and longest cut-off (blank: no limit)."""
    cap = rc["capability"]
    lo, hi = cap.get("cutoff_min_mm"), cap.get("cutoff_max_mm")
    return [l_ for l_ in lays if not (_isnum(hi) and l_["sheet_mm"][1] > hi + 0.05)] if not _isnum(lo) else \
        [l_ if l_["sheet_mm"][1] >= lo - 0.05 else {**l_, "sheet_mm": [l_["sheet_mm"][0], float(lo)], "sheet_m2": round(l_["sheet_mm"][0] * lo / 1e6, 4),
                                                     "m2_per_box": round(l_["sheet_mm"][0] * lo / 1e6 / l_["ups"], 5), "min_src": "your corrugator's shortest cut-off"}
         for l_ in lays if not (_isnum(hi) and l_["sheet_mm"][1] > hi + 0.05)]


def need_m2(layout, geo):
    """The board a layout's blanks really need (m²): blanks across and along, the gaps between, the trims and the gripper. None
    when the layout doesn't carry its margins."""
    m_ = layout.get("margins")
    if not m_ or layout.get("cols") is None or not geo.get("blank_mm"):
        return None
    bw, bh = geo["blank_mm"]
    a, b = (bh, bw) if layout.get("rotated") else (bw, bh)
    gap, trim = _num(m_.get("gap")), _num(m_.get("trim"))
    et = m_["end_trim"] if _isnum(m_.get("end_trim")) else trim
    w = layout["cols"] * a + (layout["cols"] - 1) * gap + 2 * trim
    l = layout["rows"] * b + (layout["rows"] - 1) * gap + 2 * et + _num(m_.get("gripper"))
    return round(w * l / 1e6, 4)


def own_ups(ov):
    """UPS_EDIT_MATRIX: a layout the factory set for this quote: across × along (whole numbers), optionally its own sheet."""
    return isinstance(ov, dict) and isinstance(ov.get("cols"), int) and isinstance(ov.get("rows"), int) and ov["cols"] >= 1 and ov["rows"] >= 1


def custom_layout(bw, bh, ov, margins, max_mm=None):
    """The factory's own across × along (blank turned or not) for one quote. The sheet is worked out from the blank, gaps, trims
    and gripper, or is the sheet it typed (E1, U1). A typed sheet the blanks don't fit still prices; `short_mm` says by how much
    and `fits` is False, so the quote is flagged for review (E3)."""
    gap, trim = _num(margins.get("gap")), _num(margins.get("trim"))
    et = margins["end_trim"] if _isnum(margins.get("end_trim")) else trim
    grip = _num(margins.get("gripper"))
    cols, rows, rot = ov["cols"], ov["rows"], bool(ov.get("rotated"))
    a, b = (bh, bw) if rot else (bw, bh)
    need = [cols * a + (cols - 1) * gap + 2 * trim, rows * b + (rows - 1) * gap + 2 * et + grip]
    t_ = ov.get("sheet_mm")
    typed = isinstance(t_, (list, tuple)) and len(t_) == 2 and all(_isnum(x) and x >= 50 for x in t_)
    mine = [float(t_[0]), float(t_[1])] if typed else need
    short = [max(0.0, need[0] - mine[0]), max(0.0, need[1] - mine[1])]
    # 16 Dec (user): a typed sheet smaller than its blanks need is priced on the sheet they need, never on less board than they take
    sheet = [max(mine[0], need[0]), max(mine[1], need[1])]
    n = cols * rows
    area = sheet[0] * sheet[1] / 1e6
    return {"ups": n, "cols": cols, "rows": rows, "rotated": rot, "sheet_mm": [round(sheet[0], 1), round(sheet[1], 1)],
            "sheet_m2": round(area, 4), "m2_per_box": round(area / n, 5), "utilisation": round(min(1.0, n * bw * bh / (sheet[0] * sheet[1])), 3),
            "override": True, "own_ups": True, "sheet_typed": typed, "typed_sheet_mm": [round(x, 1) for x in mine] if typed else None,
            "need_mm": [round(x, 1) for x in need],
            "short_mm": [round(x, 1) for x in short], "fits": max(short) <= 0.5,
            "margins": {"gap": gap, "trim": trim, "end_trim": et, "gripper": grip},
            # 16 Dec (user): a layout bigger than the largest sheet the machine runs (or the sheet bought) is refused, never priced
            **({"too_big": True, "max_mm": [round(x, 1) for x in max_mm]} if _too_big(sheet, max_mm) else {})}


def _too_big(sheet, max_mm):
    if not (isinstance(max_mm, (list, tuple)) and len(max_mm) == 2 and all(_isnum(x) and x > 0 for x in max_mm)):
        return False
    a, b = sorted(sheet), sorted(max_mm)
    return a[0] > b[0] + 1 or a[1] > b[1] + 1


def _override_layout(s, rc, bw, bh, ov, card=False):
    """The sheet and ups the factory typed for this quote. The price follows it whatever our dieline says; `fits` records whether our
    blank for the design really holds that many on that sheet (when it does not, the quote is flagged for review)."""
    w, l = float(ov["sheet_mm"][0]), float(ov["sheet_mm"][1])
    if card:                                                  # a mono carton: the press sheet's own margins
        fit = dieline.layouts(bw, bh, w, l, w, l, gap=_press_geo(rc, "gap", True), trim=_press_geo(rc, "trim", True),
                              gripper=_press_geo(rc, "gripper", True))
    else:
        fit = dieline.layouts(bw, bh, w, l, w, l, gap=_geo(rc, "sheet_gap_mm"), trim=_geo(rc, "sheet_trim_mm"), gripper=_num(_geo(rc, "sheet_gripper_mm")),
                              end_trim=_geo(rc, "sheet_end_trim_mm"))
    n = int(ov["ups"]) if _isnum(ov.get("ups")) and ov["ups"] >= 1 else max((x["ups"] for x in fit), default=1)
    area = w * l / 1e6
    return {"ups": n, "cols": n, "rows": 1, "rotated": False, "sheet_mm": [w, l], "sheet_m2": round(area, 4), "m2_per_box": round(area / n, 5),
            "utilisation": round(min(1.0, n * bw * bh / (w * l)), 3), "override": True, "fits": any(x["ups"] >= n for x in fit)}


def choose_plan(s, rc, geo, board, q=None, detail=None):
    """Cheapest (cutting route, board source, sheet layout) at quantity q (default: the ordered one), tooling
    included. Returns the best plan and the best price for each cutting route, for the explanation."""
    q, best, per_route = q or s["quantity"], None, {}
    for route in cut_routes(s, rc, geo):
        lays = layout_options(s, rc, geo, route)
        held = match_die(s, rc, route) if route in ("die_cut", "rotary_die") else None
        if held and held.get("ups"):                  # a die the factory holds: lay the sheet out at its ups, so the
            fit = [l for l in lays if l["ups"] == int(held["ups"])]   # die is reused, not charged again (FIXES 3)
            lays = fit or lays                        # (more ups than the sheet takes: a new die after all)
        for src in (["carton"] if _card(s) else board_sources(rc)):
            for lay in lays:
                at = _at_quantity(q, s, rc, geo, lay, board, route, src)
                landed = at["landed_per_box"]          # (price a box + one-time ÷ boxes: ranks the same as the order total)
                key = (landed, -lay["ups"])
                if best is None or key < best[0]:
                    best = (key, route, src, lay)
                if route not in per_route or landed < per_route[route]:
                    per_route[route] = landed
                    if detail is not None:             # DIE_SEPARATE_MATRIX D2: each method as price a box + one-time = order
                        detail[route] = {"per_box": at["per_box"], "qty": q, "one_time": [{"label": o.get("label"), "key": o.get("key"), "inr": o.get("inr")}
                                         for o in at.get("one_time") or [] if _num(o.get("inr")) > 0 and not o.get("reused")],
                                         "order": round(at["per_box"] * q + at.get("one_time_total", 0), 2)}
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


FREIGHT_ON = True           # zone freight rates priced (12 Dec: back, as in Kasif's version)
REPEAT_DISCOUNT_ON = True   # the reorder discount applied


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
WRAP_LABEL = {"art": "printed art paper", "kraft": "kraft paper", "texture": "textured paper", "velvet": "velvet",
              "speciality": "coloured speciality paper", "leather": "faux leather or cloth"}
WRAP_PRINTABLE = {"art", "kraft"}                 # textured paper and velvet take foil (or emboss), not print
WRAP_UNITS = {"kg": "₹ per kg", "m2": "₹ per m²", "sheet": "₹ per sheet"}
RIGID_CLOSURES = ("none", "magnet", "ribbon", "handles", "magnet_ribbon")   # 20 Dec (research): a magnet flap with a ribbon pull, both priced
MAGNET_CLOSURES = ("magnet", "magnet_ribbon")   # handles: a pair of rope handles (R5)
RIGID_FLAP = rigid_geo.FLAP_DESIGNS              # magnets sit in a hinged flap: the book box and the collapsible box
RIGID_BOARD_KINDS = ("greyboard", "kappa")       # kappa: premium, flatter, priced in rigid.kappa (R1)
RIGID_INSIDE = ("none", "paper", "gold")         # inside lining of each shell / sleeve (R4); none = turn-in only
RIGID_LINED = ("shell", "fold_base", "sleeve", "collar")      # parts that take an inside lining
RIGID_MINUTE_BAND = {"s": 0.85, "m": 1.0, "l": 1.25}          # labour minutes scale with the largest wrapped piece
RIGID_RIBBON_MM = 300                            # a ribbon on a box whose drawing has none (lid and base)
RIGID_FOIL_SQ_IN = 4                             # foil area when the brief gives none: a logo (R6)
RIGID_INSERTS = ("eva", "foam", "paperboard", "satin", "velvet")      # velvet (Q6): a lining like satin, priced per box
RIGID_MAKE = ("hand", "machine", "both")
RIGID_INSERT_OF = {"partition": "paperboard", "divider": "paperboard", "insert": "paperboard",   # brief inserts on a
                   "diecut_tray": "paperboard", "epe": "foam", "pulp": "foam", "honeycomb": "foam"}  # rigid box
RIGID_EXTRAS_OK_PLAIN = {"foil", "cold_foil", "emboss", "deboss"}     # what an unprintable wrap still takes
RIGID_BOARD_GAP_MM, RIGID_BOARD_TRIM_MM = 3, 5    # guillotine: kerf between pieces, trim on each sheet edge
RIGID_INSERT_BOARD = "1.5"                       # paperboard inserts are cut from 1.5 mm greyboard
RIGID_HOLDER_AREA = 1.6                          # paperboard holder ≈ 1.6 × floor area of board (as INSERT holder)
RIGID_SPLIT = ("greyboard", "wrap_paper", "lining", "hand_work", "closures", "glue", "rejection")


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


def rigid_boards(rc):
    """RIGID_BOARDS_MATRIX B1: every rigid board the factory stocks, [{i, kind, key, mm, gsm, per_kg, name, default}], usable rows only
    (GSM above 0, a price). A card saved before (no rows) reads its ticked and priced greyboard and kappa thicknesses, one default row
    each (B4), so it prices as before."""
    r = _rigid_rc(rc)
    rows = r.get("boards")
    out = []
    if isinstance(rows, list):
        for i, x in enumerate(rows):
            if not isinstance(x, dict) or x.get("kind", "greyboard") not in RIGID_BOARD_KINDS or _gb_key(x.get("mm")) is None:
                continue
            if not (_isnum(x.get("gsm")) and x["gsm"] > 0 and _isnum(x.get("per_kg")) and x["per_kg"] >= 0):
                continue
            out.append({"i": i, "kind": x.get("kind", "greyboard"), "key": _gb_key(x["mm"]), "mm": round(float(x["mm"]), 1),
                        "gsm": x["gsm"], "per_kg": x["per_kg"], "name": (x.get("name") or "").strip()[:40], "default": bool(x.get("default"))})
    else:
        for key in _legacy_offered(rc, "greyboard"):
            g = _legacy_rate(rc, "greyboard", key)
            out.append({"i": len(out), "kind": "greyboard", "key": key, "mm": float(key), "gsm": g["gsm"], "per_kg": g["per_kg"], "name": "", "default": True})
        for key in _legacy_offered(rc, "kappa"):
            g = _legacy_rate(rc, "kappa", key)
            out.append({"i": len(out), "kind": "kappa", "key": key, "mm": float(key), "gsm": g["gsm"], "per_kg": g["per_kg"], "name": "", "default": True})
    for kind in RIGID_BOARD_KINDS:                    # B2: one default a thickness; the first row when none is marked
        for key in {b["key"] for b in out if b["kind"] == kind}:
            same = [b for b in out if b["kind"] == kind and b["key"] == key]
            if not any(b["default"] for b in same):
                same[0]["default"] = True
            seen = False
            for b in same:
                b["default"], seen = (b["default"] and not seen), seen or b["default"]
    return out


def board_rows_for_form(rc):
    """B4: a card saved before, as the rows the page edits: each ticked greyboard thickness (priced or still blank) and each kappa
    thickness it offers, one default row each, with its GSM and ₹/kg as saved."""
    out = []
    gb_rates = _rigid_rc(rc).get("greyboard") or {}
    for t in sorted({_gb_key(x) for x in (_rigid_cap(rc).get("greyboard") or []) if _gb_key(x)}, key=float):
        v = next((v for k, v in gb_rates.items() if _gb_key(k) == t and isinstance(v, dict)), {})
        out.append({"kind": "greyboard", "mm": float(t), "gsm": v.get("gsm"), "per_kg": v.get("per_kg"), "name": "", "default": True})
    for t in _legacy_offered(rc, "kappa"):
        g = _legacy_rate(rc, "kappa", t)
        out.append({"kind": "kappa", "mm": float(t), "gsm": g["gsm"], "per_kg": g["per_kg"], "name": "", "default": True})
    return out


def _legacy_offered(rc, kind):
    if kind == "greyboard":
        rates = _rigid_rc(rc).get("greyboard") or {}
        have = {_gb_key(k) for k, v in rates.items() if isinstance(v, dict) and _isnum(v.get("gsm")) and v["gsm"] > 0}
        return sorted({_gb_key(x) for x in (_rigid_cap(rc).get("greyboard") or [])} & have, key=float)
    rates = _rigid_rc(rc).get("kappa") or {}
    priced = {_gb_key(k) for k, v in rates.items() if _gb_key(k) and isinstance(v, dict) and _isnum(v.get("gsm")) and v["gsm"] > 0}
    ticked = (((rc or {}).get("capability") or {}).get("rigid") or {}).get("kappa")
    if isinstance(ticked, list):
        priced &= {_gb_key(x) for x in ticked}
    return sorted(priced, key=float)


def _legacy_rate(rc, kind, key):
    for k, v in (_rigid_rc(rc).get(kind) or {}).items():
        if _gb_key(k) == key and isinstance(v, dict):
            return {"gsm": _num(v.get("gsm")), "per_kg": _num(v.get("per_kg"))}
    return dict(DEFAULT_RATE_CARD["rigid"]["greyboard"].get(key) or DEFAULT_RATE_CARD["rigid"]["greyboard"]["2.0"])


def greyboards_offered(rc):
    """Greyboard thicknesses this factory stocks (keys like "2.0"), thinnest first (RIGID_BOARDS_MATRIX: from its board rows)."""
    return sorted({b["key"] for b in rigid_boards(rc) if b["kind"] == "greyboard"}, key=float)


def greyboard_rate(rc, key):
    """{gsm, per_kg} of the default greyboard at this thickness (the insert board too); our typical when none is stocked."""
    b = board_row(rc, key, "greyboard")
    if b:
        return {"gsm": b["gsm"], "per_kg": b["per_kg"]}
    return DEFAULT_RATE_CARD["rigid"]["greyboard"].get(key) or DEFAULT_RATE_CARD["rigid"]["greyboard"]["2.0"]


def kappa_offered(rc):
    """Kappa thicknesses this factory stocks (keys like "2.0"), thinnest first; empty = kappa not offered."""
    return sorted({b["key"] for b in rigid_boards(rc) if b["kind"] == "kappa"}, key=float)


def board_row(rc, key, kind="greyboard", grade=None):
    """B2: the board a rigid quote uses: the row Quote a job picked (grade = its row number) when it is that kind and thickness,
    else the default row of that kind and thickness. None when none is stocked."""
    rows = [b for b in rigid_boards(rc) if b["kind"] == kind and b["key"] == key]
    if isinstance(grade, int) and not isinstance(grade, bool):
        pick = [b for b in rows if b["i"] == grade]
        if pick:
            return pick[0]
    return next((b for b in rows if b["default"]), rows[0] if rows else None)


def rigid_board_rate(rc, key, kind=None, grade=None):
    """{gsm, per_kg, name} of the rigid board: kappa when asked and stocked at that thickness, else greyboard."""
    b = (board_row(rc, key, "kappa", grade) if kind == "kappa" else None) or board_row(rc, key, "greyboard", grade)
    if b:
        return {"gsm": b["gsm"], "per_kg": b["per_kg"], "name": b["name"], "i": b["i"], "kind": b["kind"]}
    return dict(greyboard_rate(rc, key))


def wrap_gsms(rc, wrap):
    """17 Dec (RIGID_WRAPS W1): the GSMs a wrap is stocked in (Factory → Rigid), lightest first; [] = one GSM (the row's own)."""
    wg = ((rc.get("capability") or {}).get("rigid") or {}).get("wrap_gsms")
    lst = wg.get(wrap) if isinstance(wg, dict) else None
    return sorted({x for x in (lst or []) if _isnum(x) and x > 0})


def wrap_row(rc, s):
    """W3 / W4: the wrap row a rigid spec prices on: the GSM the brief picked (stocked), else the lightest stocked, else the row's own; on
    By GSM that GSM's own rate. A card without wrap GSMs reads exactly as before."""
    wrap = s.get("wrap") or "art"
    wr = dict((_rigid_rc(rc).get("wraps") or {}).get(wrap) or {})
    gs = wrap_gsms(rc, wrap)
    if not gs:
        return wr
    g = s.get("wrap_gsm") if s.get("wrap_gsm") in gs else gs[0]
    gr = wr.get("gsm_rates") if isinstance(wr.get("gsm_rates"), dict) else {}
    if len(gs) > 1 and _isnum(gr.get(f"{g:g}")):              # 17 Dec (user): kept in several GSMs = priced by GSM (each one asked)
        wr["rate"] = gr[f"{g:g}"]
    wr["gsm"] = g
    return wr


def wrap_m2_rate(wr):
    """₹ per m² of a wrap row: per kg × GSM, per m², or per sheet over the sheet's area (sheet_in, inches)."""
    rate = _num(wr.get("rate"))
    if wr.get("unit") == "kg":
        return _num(wr.get("gsm")) / 1000 * rate
    if wr.get("unit") == "sheet":
        sh = wr.get("sheet_in") or [20, 30]
        a = _num(sh[0]) * _num(sh[1]) * MM_PER_IN ** 2 / 1e6 if isinstance(sh, list) and len(sh) == 2 else 0
        return rate / a if a > 0 else 0.0
    return rate


def rigid_inside_offered(rc):
    """Inside linings this factory can price: plain paper always; gold paper once its rate is set.
    15 Dec (R2): when the factory ticked the linings it offers (capability.rigid.linings), only those (gold also needs its rate)."""
    ins = _rigid_rc(rc).get("inside") or {}
    ticked = ((rc.get("capability") or {}).get("rigid") or {}).get("linings")
    gold = _isnum(ins.get("gold_per_m2"))
    if isinstance(ticked, list):
        return [k for k in ("paper", "gold") if k in ticked and (k == "paper" or gold)]
    return ["paper"] + (["gold"] if gold else [])


def wraps_offered(rc):
    rates = _rigid_rc(rc).get("wraps") or {}
    return [w for w in (_rigid_cap(rc).get("wraps") or []) if isinstance(rates.get(w), dict)]


def rigid_closures(rc):
    out = [c for c in (_rigid_cap(rc).get("closures") or []) if c in RIGID_CLOSURES]
    if "magnet" in out and "ribbon" in out and "magnet_ribbon" not in out:      # 20 Dec: both offered, so both together
        out.append("magnet_ribbon")
    return out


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
    return {"R-BOOK": "magnet", "R-FOLD": "magnet", "R-DOOR": "magnet", "R-DRAW": "ribbon"}.get(design, "none")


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
    if s.get("closure") not in RIGID_CLOSURES or s["closure"] in MAGNET_CLOSURES and s.get("design") not in RIGID_FLAP:
        s["closure"] = rigid_closure_default(s.get("design"))     # magnets sit in a hinged flap only
    s["insert"] = RIGID_INSERT_OF.get(s["insert"], s["insert"])
    for k, ok, dflt in (("board_kind", RIGID_BOARD_KINDS, "greyboard"), ("inside_wrap", RIGID_INSIDE, "none")):
        if s.get(k) not in ok or s.get(k) == dflt:
            s.pop(k, None)                                 # the default is left off, so older specs read the same
    if not (_isnum(s.get("foil_sq_in")) and 0 < s["foil_sq_in"] <= 2000) or "foil" not in (s.get("extras") or []):
        s.pop("foil_sq_in", None)
    gs_ = wrap_gsms(card, s["wrap"])                         # 17 Dec (RIGID_WRAPS W4): a stocked GSM; the lightest is left off (the default)
    if not gs_ or s.get("wrap_gsm") not in gs_ or s.get("wrap_gsm") == gs_[0]:
        s.pop("wrap_gsm", None)
    mp_ = s.get("magnet_pairs")                              # M1: 1-6, on a magnet closure only
    if not (isinstance(mp_, int) and not isinstance(mp_, bool) and 1 <= mp_ <= 6 and s.get("closure") in MAGNET_CLOSURES and s.get("design") in RIGID_FLAP):
        s.pop("magnet_pairs", None)


RIGID_K = {"lid_depth_min_mm": "lid_min", "lid_depth_pct": "lid_share", "liner_inset_mm": "liner_inset", "neck_show_mm": "neck_show",
           "neck_glue_mm": "neck_glue", "hinge_strip_mm": "hinge_strip", "ribbon_tie_mm": "ribbon_tie", "ribbon_pull_mm": "ribbon_pull"}      # K1-K6


def magnet_designs(codes):
    """M1: {design: magnet pairs it has by default} for the rigid designs with a magnet closure."""
    out = {}
    for c in codes:
        if c in RIGID_FLAP:
            try:
                out[c] = rigid_geo.rigid_geometry(c, [200, 150, 75], 2.0, closure="magnet")["totals"]["magnet_pairs"]
            except (ValueError, KeyError):
                pass
    return {c: n for c, n in out.items() if n}


def magnet_pairs_of(s, tot):
    """M1 / M4: magnet pairs a box: the brief's number (1-6) on a magnet closure, else the design's own count."""
    n = s.get("magnet_pairs")
    return int(n) if isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 6 and s.get("closure") in MAGNET_CLOSURES and tot.get("magnet_pairs") else tot.get("magnet_pairs") or 0


def rigid_geometry_for(s, rc=None):
    """dielines/rigid.py for a normalised rigid spec, with the factory's turn-in, lid clearance and board GSM."""
    r = _rigid_rc(rc)
    key = _gb_key(s.get("greyboard_mm")) or "2.0"
    gb = rigid_board_rate(rc, key, s.get("board_kind"), s.get("board_grade"))
    wr = wrap_row(rc or DEFAULT_RATE_CARD, s)                          # 17 Dec (RIGID_WRAPS W3): the GSM picked
    d = s.get("design")
    cl_ = "magnet" if s.get("closure") == "magnet_ribbon" else s.get("closure")
    closure = (cl_ if cl_ in ("magnet", "ribbon", "none") else "none") if d in RIGID_FLAP else None
    pull = "ribbon" if s.get("closure") in ("ribbon", "magnet_ribbon") else "none"
    T = r.get("turn_in_mm") if _isnum(r.get("turn_in_mm")) else rigid_geo.TURN_IN
    c = r.get("lid_clear_mm") if _isnum(r.get("lid_clear_mm")) else rigid_geo.LID_CLEAR
    ov = {k: r[k] for k in ("corner_tab_mm", "sleeve_overlap_mm") if _isnum(r.get(k))}      # C1 / C2: the factory's own, else 10 / 15
    ol_, od_ = r.get("cover_overhang_len_mm"), r.get("cover_overhang_dep_mm")                 # O1: else 3 / 3
    k_ = {kk: (r[rk] / 100 if rk == "lid_depth_pct" else r[rk]) for rk, kk in RIGID_K.items() if _isnum(r.get(rk))}      # K1-K6
    if k_:
        ov["construction"] = k_
    if _isnum(r.get("hinge_play_mm")):                                                          # H1: else 1
        ov["hinge_play_mm"] = r["hinge_play_mm"]
    if _isnum(ol_) or _isnum(od_):
        ov["cover_overhang_mm"] = (ol_ if _isnum(ol_) else rigid_geo.COVER_OVERHANG, od_ if _isnum(od_) else rigid_geo.COVER_OVERHANG)
    rg = rigid_geo.rigid_geometry(d, s["inner_dims"], float(key), turn_in_mm=T, lid_clear_mm=c, **ov,
                                    board_gsm=gb.get("gsm") if _isnum(gb.get("gsm")) and gb["gsm"] > 0 else None,
                                    wrap_gsm=wr.get("gsm") if _isnum(wr.get("gsm")) and wr["gsm"] > 0 else None,
                                    closure=closure, pull=pull)
    if rg["totals"].get("magnet_pairs"):                       # 17 Dec (RIGID_WRAPS M1-M3): the number asked, everywhere the box is shown
        rg["totals"]["magnet_pairs"] = magnet_pairs_of(s, rg["totals"])
    return rg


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
    kappa = s.get("board_kind") == "kappa"
    gb = rigid_board_rate(rc, key, s.get("board_kind"), s.get("board_grade"))
    gsm, per_kg = _num(gb.get("gsm")), _num(gb.get("per_kg"))
    wrap = s.get("wrap") or "art"
    wr = wrap_row(rc, s)                                              # 17 Dec (RIGID_WRAPS W3)
    if kappa:
        return {"material": "rigid", "route": "rigid", "ply": None, "flute": "none", "strength": None,
                "greyboard_mm": float(key), "board_kind": "kappa", "gsm": gsm, "per_kg": per_kg,
                "kg_m2": round(gsm / 1000, 4), "inr_m2": round(gsm / 1000 * per_kg, 3), "corr_kg_m2": 0.0,
                "corr_inr_m2": 0.0, "caliper_mm": float(key), "wrap": wrap, "wrap_label": WRAP_LABEL.get(wrap, wrap),
                "wrap_gsm": _num(wr.get("gsm")) or None,
                "layers": [{"role": f"Kappa board {float(key):g} mm" + (f" {gb['name']}" if gb.get("name") else ""), "gsm": gsm, "per_kg": per_kg, "corrugated": False}],
                "grade_label": f"{float(key):g} mm " + (f"{gb['name']} " if gb.get("name") else "") + "kappa board", "board_label": "Kappa board", "board_row": gb.get("i"),
                "label": f"{float(key):g} mm kappa board, {WRAP_LABEL.get(wrap, wrap)} wrap"}
    return {"material": "rigid", "route": "rigid", "ply": None, "flute": "none", "strength": None,
            "greyboard_mm": float(key), "gsm": gsm, "per_kg": per_kg, "kg_m2": round(gsm / 1000, 4),
            "inr_m2": round(gsm / 1000 * per_kg, 3), "corr_kg_m2": 0.0, "corr_inr_m2": 0.0, "caliper_mm": float(key),
            "wrap": wrap, "wrap_label": WRAP_LABEL.get(wrap, wrap), "wrap_gsm": _num(wr.get("gsm")) or None,
            "layers": [{"role": f"Greyboard {float(key):g} mm" + (f" {gb['name']}" if gb.get("name") else ""), "gsm": gsm, "per_kg": per_kg, "corrugated": False}],
            "grade_label": f"{float(key):g} mm " + (f"{gb['name']} " if gb.get("name") else "") + "greyboard", "board_label": "Greyboard", "board_row": gb.get("i"),
            "label": f"{float(key):g} mm greyboard, {WRAP_LABEL.get(wrap, wrap)} wrap"}


def _pct_ladder_ok(rows):
    """A % ladder by quantity: None, or [{min_qty ≥ 1, pct ≥ 0}]."""
    return rows is None or isinstance(rows, list) and all(isinstance(r_, dict) and _isnum(r_.get("min_qty")) and r_["min_qty"] >= 1
                                                          and _isnum(r_.get("pct")) and r_["pct"] >= 0 for r_ in rows)


RIGID_CUT_NAME = {"flat": "flat die", "digital": "digital cutter", "guillotine": "guillotine"}
RIGID_CUT_MACHINES = ("board", "vgroove", "flat", "digital", "guillotine")     # 15 Dec (rigid cutting): rigid.cut_methods members
RIGID_WRAP_CUTTERS = ("flat", "digital", "guillotine")


def rigid_cut_methods(rc):
    """15 Dec (rigid cutting): rigid's own cutting machines ticked. Never answered = the board cutter and the flat die (what it priced)."""
    cm = _rigid_rc(rc).get("cut_methods")
    return list(cm) if isinstance(cm, list) else ["board", "flat"]


def rigid_wrap_methods(rc):
    """The machines ticked under Factory → Rigid that can cut a wrap: its own flat die, digital cutter and guillotine (separate from
    Mono carton's machines)."""
    own = rigid_cut_methods(rc)
    return [m for m in RIGID_WRAP_CUTTERS if m in own]


def _rigid_quick_cut(rc):
    r = _rigid_rc(rc)
    return (rc.get("modes") or {}).get("rigid_cut") == "simple" and bool(r.get("cut_per_blank_by_qty"))


def rigid_wrap_usable(rc, lays):
    """(the ticked wrap methods this factory can price for these wrap layouts, why none if empty). A guillotine needs a rate (or the
    Quick ₹ a blank) and must take the press sheet."""
    r, ok, big = _rigid_rc(rc), [], False
    g = r.get("guillotine") or {}
    longest = {"flat": [max(l.get("wrap_mm") or l["wrap"]["sheet_mm"]) for l in lays if l["wrap"]],     # a flat die cuts the blank one-up
               "digital": [max(l["wrap"]["sheet_mm"]) for l in lays if l["wrap"]], "guillotine": [max(l["wrap"]["sheet_mm"]) for l in lays if l["wrap"]]}
    for m in rigid_wrap_methods(rc):
        if m == "guillotine" and not (_rigid_quick_cut(rc) or _isnum(g.get("per_cut")) or _isnum(g.get("notch_per_1000"))):
            continue
        mx = (r.get({"flat": "die_cut", "digital": "digital_cut", "guillotine": "guillotine"}[m]) or {}).get("max_mm")
        if _isnum(mx) and mx > 0 and any(x > mx for x in longest[m]):
            big = True
            continue
        ok.append(m)
    why = None if ok else "No way to cut rigid wraps" if not rigid_wrap_methods(rc) else "Wrap too large for your cutters" if big \
        else "No cutting rate for rigid wraps"
    return ok, why


def rigid_wrap_cuts(q, rc, r, wrap_parts, rg, wpct, modes, floor):
    """The cost of cutting this quantity's wraps on each usable ticked method: [{method, label, machine, units, setup, run, die, die_label,
    note}]. Flat die: one one-up die per wrapped part (printed sheets are guillotined into blanks, then die-cut), the drawn rule shared out
    by wrap area, set-up a die and a run a blank, as before. Digital cutter: no die, set-up + a printed sheet. Guillotine: no die, the
    sheets cut in lifts (a cut each line between and around the blanks) + corner notching by hand a blank.
    Rates: Rigid's own only (separate from Mono carton's; a card that never answered has them written out, rigid_cut_written_out). The
    Quick ₹ a blank (rigid.cut_per_blank_by_qty) prices every method when the Cutting tick is on Quick and has a rate at this quantity."""
    usable, _why = rigid_wrap_usable(rc, [lay for _p, lay in wrap_parts])
    n = len(wrap_parts)
    blanks = math.ceil(q * sum(p["count"] for p, _l in wrap_parts) * (1 + wpct))
    sheets = sum(math.ceil(q * p["count"] * (1 + wpct) / lay["wrap"]["ups"]) for p, lay in wrap_parts)
    quick = modes.get("rigid_cut") == "simple"
    qrate = _slab_value(r.get("cut_per_blank_by_qty"), q, "value", None) if quick else None
    out = []
    if "flat" in usable:
        own = r.get("die_cut") or {}
        dc = {k: _num(own.get(k)) for k in RIGID_DIE_KEYS}
        mkey = "rigid_die_cut"
        if qrate is not None:                          # the Quick: ₹ a blank, and its own die (blank = the die from the Full rates)
            dc.update(setup=0, per_1000=qrate * 1000)
            if _isnum(r.get("cut_die")):
                dc.update(die_base=r["cut_die"], cut_per_inch=0, crease_per_inch=0)
            mkey = None
        wdl = rg["dielines"]["wrap"]
        w_tot = sum(p["wrap_m2"] * p["count"] for p, _l in wrap_parts) or 1
        die = sum(dc["die_base"] + p["wrap_m2"] * p["count"] / w_tot * INCH * (wdl["cut_m"] * dc["cut_per_inch"] + wdl["crease_m"] * dc["crease_per_inch"])
                  for p, _l in wrap_parts)
        setup = n * dc["setup"]
        run = blanks * dc["per_1000"] / 1000
        run = floor(mkey, setup, run) if mkey else run
        out.append({"method": "flat", "label": "Die-cut wraps", "machine": "diecut", "units": blanks, "setup": setup, "run": run, "die": die,
                    "die_label": f"Wrap die{'s' if n > 1 else ''}, {n} blank{'s' if n > 1 else ''}, {wdl['rule_m'] * INCH:,.0f} in of rule", "note": "one-up"})
    if "digital" in usable:
        if qrate is not None:
            setup, run, note = 0.0, blanks * qrate, f"₹{qrate:g} a blank"
        else:
            dd = r.get("digital_cut") or {}
            setup, note = _num(dd.get("setup")), f"{sheets:,} sheets, no die"
            run = sheets * _num(dd.get("per_sheet"))
        out.append({"method": "digital", "label": "Digital-cut wraps", "machine": "plotter", "units": sheets, "setup": setup, "run": run,
                    "die": None, "note": note})
    if "guillotine" in usable:
        g = r.get("guillotine") or {}
        lift = g["lift_sheets"] if _isnum(g.get("lift_sheets")) and g["lift_sheets"] >= 1 else 250
        cuts = sum(math.ceil(math.ceil(q * p["count"] * (1 + wpct) / lay["wrap"]["ups"]) / lift)
                   * (int(lay["wrap"].get("cols") or 1) + int(lay["wrap"].get("rows") or 1) + 2) for p, lay in wrap_parts)
        if qrate is not None:
            setup, run, note = 0.0, blanks * qrate, f"₹{qrate:g} a blank"
        else:
            setup = _num(g.get("setup"))
            run = cuts * _num(g.get("per_cut")) + blanks * _num(g.get("notch_per_1000")) / 1000
            note = f"{cuts:,} cuts in lifts of {lift:g}, corners notched by hand"
        out.append({"method": "guillotine", "label": "Guillotine-cut wraps", "machine": "guillotine", "units": blanks, "setup": setup,
                    "run": run, "die": None, "note": note})
    return out


def rigid_vgroove(q, r, rg):
    """The V-groover's charge: every groove the drawings have (shell floors, sleeve and collar folds) up to its longest groove; longer ones
    and a factory without it score the grooves by hand inside board cutting (decision 1). None when not ticked or not priced."""
    cm = r.get("cut_methods")
    v = r.get("vgroove") or {}
    if not (isinstance(cm, list) and "vgroove" in cm) or not (_isnum(v.get("setup")) or _isnum(v.get("per_groove"))):
        return None
    mx = v["max_mm"] if _isnum(v.get("max_mm")) and v["max_mm"] > 0 else None
    per_box = sum(int(p.get("grooves") or 0) * p["count"] for p in rg["parts"] if mx is None or _num(p.get("groove_mm")) <= mx)
    if not per_box:
        return None
    units = q * per_box
    return {"units": units, "setup": _num(v.get("setup")), "run": units * _num(v.get("per_groove")), "note": f"{per_box} a box"}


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
    if s.get("board_kind") == "kappa":
        if gb not in kappa_offered(rc):
            cannot.append(f"Does not stock {float(gb):g} mm kappa board" if kappa_offered(rc) else "Does not offer kappa board")
    elif not greyboards_offered(rc):
        cannot.append("No greyboard thickness offered")
    elif gb not in greyboards_offered(rc):
        cannot.append(f"Does not stock {float(gb):g} mm greyboard")
    if s.get("inside_wrap") and s["inside_wrap"] not in rigid_inside_offered(rc):
        ticked_ = ((rc.get("capability") or {}).get("rigid") or {}).get("linings")
        if isinstance(ticked_, list) and s["inside_wrap"] not in ticked_:      # 15 Dec (R2): not ticked in Factory
            cannot.append("Does not line boxes inside" if s["inside_wrap"] == "paper" else "Does not offer a gold inside lining")
        else:
            cannot.append("No rate for a gold inside lining")
    if s["wrap"] not in wraps_offered(rc):
        cannot.append(f"Does not wrap in {WRAP_LABEL.get(s['wrap'], s['wrap'])}")
    if "board" not in rigid_cut_methods(rc):           # 15 Dec (rigid cutting): Factory → Rigid → Machines you run
        cannot.append("No way to cut greyboard")
    if "window" in (s.get("features") or []) and not (rc["operations"].get("window_patch") or {}).get("offered"):
        cannot.append("No window patching")            # 20 Dec: as a carton with a window
    if not rigid_wrap_methods(rc):
        cannot.append("No way to cut rigid wraps")
    plain = s["wrap"] not in WRAP_PRINTABLE
    pm = s["print_method"]
    if pm != "none":
        if plain:
            cannot.append(f"{WRAP_LABEL[s['wrap']].capitalize()} isn't printed (foil or emboss instead)")
        elif wrap_bought(rc):
            pass                                                       # T8: the wrap is bought printed; no press of ours needed
        elif pm not in print_methods_for(rc, "rigid"):
            cannot.append({"offset": "No offset printing", "digital": "No digital printing",
                           "screen": "No screen printing"}.get(pm, f"No {pm} printing"))
        elif pm in ("offset", "screen") and s["print_colours"] > max_colours_for(rc, "rigid", pm, _rigid_rc(rc).get("max_colours") if _isnum(_rigid_rc(rc).get("max_colours")) else cap["max_colours"]):
            mx_ = max_colours_for(rc, "rigid", pm, _rigid_rc(rc).get("max_colours") if _isnum(_rigid_rc(rc).get("max_colours")) else cap["max_colours"])
            cannot.append(f"Prints up to {mx_:g} colours")
    if s["finish"] != "none":
        if plain:
            cannot.append(f"{WRAP_LABEL[s['wrap']].capitalize()} isn't laminated or varnished")
        elif s["finish"] not in finishes_for(rc, "rigid"):
            review.append(f"{s['finish'].replace('_', ' ').replace('lam', 'lamination')} not in your finishes")
        if finish_missing_rate(s, rc):
            cannot.append(f"Does not offer {finish_missing_rate(s, rc)} (no rate given)")
    rules = rc["commercial"]["review_rules"]
    for x in s["extras"]:
        if plain and x not in RIGID_EXTRAS_OK_PLAIN:
            cannot.append(f"{extra_name(x)} isn't done on {WRAP_LABEL[s['wrap']]}")
        elif x not in extras_for(rc, "rigid") or rules.get("extras", True):
            review.append(f"{extra_name(x)} requested")
    cl = s["closure"]
    if cl in ("magnet", "ribbon", "handles") and cl not in rigid_closures(rc):
        cannot.append({"magnet": "Does not fit magnets", "ribbon": "Does not fit ribbons",
                       "handles": "Does not fit rope handles"}[cl])
    elif cl == "handles" and not any(_isnum((_rigid_rc(rc).get("extras") or {}).get(k))
                                     for k in ("rope_handle_pair", "handle_fit")):
        cannot.append("No rate for rope handles")
    ins = s["insert"]
    if ins != "none":
        if ins not in RIGID_INSERTS:
            cannot.append("Insert not made for rigid boxes")
        elif ins not in rigid_inserts(rc):
            cannot.append(f"Does not make {'EVA' if ins == 'eva' else ins} inserts for rigid boxes")
        elif ins == "velvet" and not any(_isnum((_rigid_rc(rc).get("inserts") or {}).get(k_)) for k_ in ("velvet_per_box", "velvet_per_m2")):
            cannot.append("No rate for a velvet lining")
        elif rules.get("insert"):
            review.append("Insert requested")
    if s.get("pantone") and pantone_for_method(rc, "rigid", s.get("print_method")) is False and rules.get("pantone", True):
        review.append("Exact brand colour requested: you don't print Pantone")
    _moq_review(review, s["quantity"], _rigid_rc(rc).get("min_qty") or 0, rules, "rigid ")
    r_ = _rigid_rc(rc)
    if (rc.get("modes") or {}).get("rigid_making") == "simple" and d:      # R-D3: the Making Quick has no rate for this design
        byd = r_.get("make_per_box_by_design")
        if not (isinstance(byd, dict) and _isnum(byd.get(s["design"]))) and _slab_value(r_.get("make_per_box_by_qty"), s["quantity"], "value", None) is None:
            review.append(f"No making rate for this design ({name})")
    if rigid_make(rc) == "machine" and not rigid_machine_fits(s, rc):      # RE11
        review.append("Box is outside your machine line's sizes")
    if s["design_status"] in ("repeat", "modified") and rules.get("repeat", True):
        review.append("Reorder: confirm you hold the wrap die and plates" if s["design_status"] == "repeat"
                      else "Modified design: check whether the existing wrap die can be reused")
    return cannot, review


def _rigid_foil_area(s, fn, impressions, jobs):
    """Foil by area on a rigid wrap (R6): with finishing.foil_per_sq_in set, the foil run is ₹ per sq in × the brief's
    foil area (foil_sq_in; a logo by default) per box, and the block is ₹ per sq in (at least foil_min_block) when
    foil_block_per_sq_in is set. Blank = per impression and the flat block, as before."""
    if "foil" not in s["extras"] or not _isnum(fn.get("foil_per_sq_in")):
        return jobs
    sq = float(s["foil_sq_in"]) if _isnum(s.get("foil_sq_in")) and s["foil_sq_in"] > 0 else RIGID_FOIL_SQ_IN
    side = sq ** 0.5
    pulled = round(side * (side + FOIL_STEP_IN), 2)    # B4: the foil pulled, as on cartons (NEO M7)
    for it in jobs:
        if it["label"] == "Foil stamping":
            it["run"] = impressions * pulled * fn["foil_per_sq_in"]
            if _isnum(fn.get("foil_block_per_sq_in")):
                blk = max(sq * fn["foil_block_per_sq_in"], _num(fn.get("foil_min_block")))
                it["tool"] = ("foil_block", f"Foil block, {sq:g} sq in", blk)
    return jobs


CARTON_FOIL_SQ_IN = 4                            # mono carton foil area when the brief gives none: a 2 × 2 in logo
FOIL_STEP_IN = 1.0                               # foil pull: each hit advances the foil by its length plus ~1 in (NEO M7)


def _carton_foil_area(s, fn, impressions, jobs):
    """Foil by area on a mono carton (NEO M7): with finishing.foil_per_sq_in set, each box pays for the foil pulled,
    not just the patch: width × (length + FOIL_STEP_IN) of a square patch of the brief's foil_sq_in (a logo by default).
    The block is ₹ per sq in of the patch (at least foil_min_block) when foil_block_per_sq_in is set; one block per
    design, kept for reorders. Blank = per impression and the flat block, as before."""
    if "foil" not in s["extras"] or not _isnum(fn.get("foil_per_sq_in")):
        return jobs
    sq = float(s["foil_sq_in"]) if _isnum(s.get("foil_sq_in")) and s["foil_sq_in"] > 0 else CARTON_FOIL_SQ_IN
    side = sq ** 0.5
    pulled = round(side * (side + FOIL_STEP_IN), 2)
    for it in jobs:
        if it["label"] == "Foil stamping":
            it["run"] = impressions * pulled * fn["foil_per_sq_in"]
            if _isnum(fn.get("foil_block_per_sq_in")):
                blk = max(sq * fn["foil_block_per_sq_in"], _num(fn.get("foil_min_block")))
                it["tool"] = ("foil_block", f"Foil block, {sq:g} sq in", blk)
    return jobs


def _rigid_layouts(s, rc, rg):
    """Board pieces on the greyboard sheet and wrap blanks on the press sheet, one layout per part (least sheet per
    piece; the sheet is cut to the layout, so offcuts go to smaller pieces). None in a slot when a piece doesn't fit."""
    r = _rigid_rc(rc)
    sheets = greyboard_sheets(rc)                     # SHEETS_MATRIX S6: every sheet you buy (or the largest you can get)
    sw, sh = sheets[0][:2]
    out = []
    for p in rg["parts"]:
        row = {"name": p["name"], "count": p["count"], "board": None, "wrap": None, "wrap_mm": p.get("wrap_mm")}
        mine = (((s.get("sheet_override") or {}).get("parts") or {}).get(p["name"]) or {})      # UPS_EDIT_MATRIX U5: a part's own layout
        if p.get("board_mm"):
            if own_ups(mine.get("board")):
                row["board"] = custom_layout(p["board_mm"][0], p["board_mm"][1], mine["board"], {"gap": RIGID_BOARD_GAP_MM, "trim": RIGID_BOARD_TRIM_MM},
                                             max(sheets, key=lambda x: x[0] * x[1]))
            else:                                     # each sheet you buy: the layout with the least board a piece wins
                cands = [dict(l_, bought_mm=list(x[:2])) for x in sheets
                         for l_ in [dieline.best_layout(p["board_mm"][0], p["board_mm"][1], x[0], x[1], gap=RIGID_BOARD_GAP_MM, trim=RIGID_BOARD_TRIM_MM)] if l_]
                row["board"] = min(cands, key=lambda l_: (l_["m2_per_box"], -l_["ups"])) if cands else False
        if p.get("wrap_mm"):
            lays = layout_options({"print_method": "offset", "route": "rigid", "sheet_override": mine.get("wrap")}, rc, {"blank_mm": p["wrap_mm"]})
            row["wrap"] = min(lays, key=lambda l: (round(l["m2_per_box"] * 100, 2), -l["ups"])) if lays else False
        out.append(row)
    return out


def rigid_machine_fits(s, rc):
    """RE11: the box's length and width are inside the machine line's smallest and largest box (rigid.machine.min_mm / max_mm,
    [w, l] mm each; blank = no limit)."""
    mc = _rigid_rc(rc).get("machine") or {}
    L, W = sorted([float(x) for x in s["inner_dims"][:2]], reverse=True)
    lo, hi = mc.get("min_mm"), mc.get("max_mm")
    if isinstance(lo, (list, tuple)) and len(lo) == 2 and all(_isnum(x) for x in lo):
        a, b = sorted(lo, reverse=True)
        if L < a or W < b:
            return False
    if isinstance(hi, (list, tuple)) and len(hi) == 2 and all(_isnum(x) for x in hi):
        a, b = sorted(hi, reverse=True)
        if L > a or W > b:
            return False
    return True


def _rigid_at_quantity(q, s, rc, rg, lays, make_choice=None):
    """One quantity of a rigid box: greyboard, wrap paper, print and finish, wrap die and cutting, hand work (or the
    machine line, the cheaper unless make_choice pins one), closures and inserts, then the shared economics."""
    rc = with_qty_rates(rc, q)                         # Q4: the factory's tiers on rigid run rates, at this quantity
    rc = with_rigid_print(rc)                          # 15 Dec: the wrap's own printing rates
    md_ = rc.get("modes") or {}                        # 15 Dec (R-D5): the carton Cutting Quick (and punching, die) apply to wraps; the carton's print and window ticks don't
    rc = {**with_summary_rates({**rc, "modes": {k: v for k, v in md_.items() if k not in ("carton_offset", "carton_digital", "carton_screen", "carton_window")}},
                               q, carton=True), "modes": md_}
    rc = with_offset_quick(rc, "rigid_offset")         # the wrap's offset Quick form
    rc = _with_own(rc, rc.get("rigid") or {}, "rigid")             # 15 Dec (rigid v1): its own finishing, effects, minimums and packing
    r, m, pr, fn, ops, mk = _rigid_rc(rc), rc["materials"], rc["printing"], rc["finishing"], rc["operations"], rc["making"]
    cm, modes = rc["commercial"], rc.get("modes") or {}
    minimums, applied = rc.get("step_minimums") or {}, set()

    def floor(key, setup, run):                        # B2: a step's minimum charge, as on cartons (raises the run, never lowers it)
        mn = _num(minimums.get(key))
        if mn > 0 and setup + run < mn:
            applied.add(key)
            return mn - setup
        return run
    w = m.get("wastage") or {}
    rw = r.get("wastage") or {}                        # 15 Dec (PANEL_MATRIX 8.2): "Rigid boxes, if different"
    smode = rw.get("mode") == "sheets"                 # its In detail: counted in sheets
    own_pct = _isnum(rw.get("cost_pct")) or bool(rw.get("cost_by_qty"))
    cmode = not smode and (w.get("mode") in ("cost", "stage") or own_pct)     # 15 Dec (R-D1): a % (shared, or rigid's own); the old % then don't apply
    wp = wastage_plan(s, rc, None, "rigid", q) if cmode else None
    srun = _num(rw.get("run_pct")) / 100 if smode else 0.0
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

    no_tools = rc["commercial"].get("charges_tools") is False      # 15 Dec (Factory matrix D3)

    def tool(key, label, inr):
        free = repeat or (no_tools and key in ("plates", "die"))
        one_time.append({"key": key, "label": label + (" (existing, not charged)" if repeat else " (not charged)" if free else ""),
                         "inr": 0 if free else round(inr), "reused": repeat})

    # greyboard: each part's pieces on the board sheet, by weight, + board waste
    gb = rigid_board(s, rc)
    bwaste = 1 if cmode else 1 + srun if smode else 1 + _num(r.get("board_waste_pct")) / 100
    board_sheets, board_m2 = 0, 0.0
    for p, lay in zip(rg["parts"], lays):
        if lay["board"]:
            n = math.ceil(q * p["count"] / lay["board"]["ups"])
            board_sheets += n
            board_m2 += n * lay["board"]["sheet_m2"]
    board_kg = board_m2 * gb["kg_m2"]
    greyboard = board_kg * gb["per_kg"] * bwaste * (1 + _num(r.get("board_freight_pct")) / 100)
    box += greyboard
    add("greyboard", greyboard)
    op("Cut greyboard", "guillotine", tot["board_pieces"] * q, 0, greyboard,
       f"{gb['grade_label']}, {board_sheets:,} sheets")

    # wrap: blanks on the press sheet (every wrap of the box ganged on one print job), paper, print, finish, die
    wpct = 0.0 if cmode else srun if smode else _num(r.get("wrap_waste_pct")) / 100
    ss = (w.get("setup_sheets") or {}) if w.get("mode") not in ("flat", "cost", "stage") and not smode else {}
    # 15 Dec (rigid cutting, FACTORY_MATRIX §9): the wraps are cut by the cheapest ticked method at this quantity (rigid_wrap_cuts). Chosen
    # here, before the sheets are counted: the die-cutting set-up sheets (8.2) count only when the wraps are die-cut
    wrap_parts = [(p, lay) for p, lay in zip(rg["parts"], lays) if lay["wrap"]]
    cut, cands = None, []
    if wrap_parts:
        cands = rigid_wrap_cuts(q, rc, r, wrap_parts, rg, wpct, modes, floor)
        free_die = repeat or no_tools
        cut = min(cands, key=lambda c_: c_["setup"] + c_["run"] + (0 if free_die else c_["die"] or 0)) if cands else None
    net_sheets, net_area, big = 0.0, 0.0, None
    for p, lay in zip(rg["parts"], lays):
        if lay["wrap"]:
            n = q * p["count"] / lay["wrap"]["ups"]
            net_sheets += n
            net_area += n * lay["wrap"]["sheet_m2"]
            big = lay["wrap"] if big is None or lay["wrap"]["sheet_m2"] > big["sheet_m2"] else big
    setup_sheets, sparts = 0, []                       # sparts: each set-up count, for the working (16 Dec)

    def ss_add(label, n):
        nonlocal setup_sheets
        if n:
            setup_sheets += n
            sparts.append((label, n))
    bought_wrap = wrap_bought(rc) and pm != "none"           # T8: printed outside, so no print set-up sheets of ours
    if bought_wrap:
        pass
    elif pm in ("offset", "screen"):
        ss_add(f"{pm} {cols} × {_num(ss.get(pm + '_per_colour')):g}", _num(ss.get(pm + "_per_colour")) * cols)
    elif pm == "digital":
        ss_add("digital", _num(ss.get("digital")))
    if s["finish"] in LAMINATIONS:
        ss_add("lamination", _num(ss.get("lamination")))
    ss_add("die-cutting", _num(ss.get("die_cut")))
    if smode:                                          # 8.2: make-ready a colour (printed here), lamination or coating, wrap die-cutting
        if pm in ("offset", "screen") and not bought_wrap:
            ss_add(f"make-ready {cols} × {_num(rw.get('offset_per_colour')):g}", _num(rw.get("offset_per_colour")) * cols)
        if s["finish"] in LAMINATIONS + COATINGS:
            ss_add("lamination", _num(rw.get("lamination")))
        if cut and cut["method"] == "flat":
            ss_add("die-cutting", _num(rw.get("die_cut")))
    if cmode and int(wp["setup_sheets"]):
        sparts.append(("a job (Wastage card)", int(wp["setup_sheets"])))
    setup_sheets = int(round(setup_sheets)) + (int(wp["setup_sheets"]) if cmode else 0)      # cost / stage: set-up sheets a job
    psheets = math.ceil(net_sheets * (1 + wpct)) + setup_sheets if big else 0
    avg_m2 = net_area / net_sheets if net_sheets else 0.0
    parea = psheets * avg_m2
    wr = wrap_row(rc, s)                                              # 17 Dec (RIGID_WRAPS W3): the GSM picked, its rate
    paper = psheets * _num(r.get("printed_wrap_per_sheet")) if bought_wrap else parea * wrap_m2_rate(wr)
    liner = q * tot["liner_m2"] * _num((r.get("extras") or {}).get("liner_per_m2"))
    # inside lining (R4): each shell, folding base, sleeve and neck lined inside, + running wrap waste; blank = none
    ins_r, inside_m2, inside = r.get("inside") or {}, 0.0, 0.0
    lined = [p for p in rg["parts"] if p.get("kind") in RIGID_LINED]
    if s.get("inside_wrap") in ("paper", "gold"):
        inside_m2 = sum(_num(p.get("board_net_m2")) * p["count"] for p in lined)
        k_ = "gold_per_m2" if s["inside_wrap"] == "gold" else "paper_per_m2"
        irate = _num(ins_r.get(k_)) if _isnum(ins_r.get(k_)) else wrap_m2_rate(wr)
        inside = q * inside_m2 * (1 + wpct) * irate
    box += paper
    add("wrap_paper", paper)
    op("Wrap paper", "sheeter", psheets, 0, paper, f"{WRAP_LABEL.get(s['wrap'], s['wrap'])}")
    # 15 Dec (R-D4, B5): lining is its own component on every making route: cover liner, inside paper and its fitting
    fit_in = q * _num(ins_r.get("fit_per_shell")) * sum(p["count"] for p in lined) if inside else 0.0
    lining = liner + inside + fit_in
    if lining:
        box += lining
        add("lining", lining)
        op("Lining", "rigid_hand", q, 0, lining, ", ".join(x for x in (
            f"{'hinge strip (plain paper)' if s.get('design') == 'R-HINGE' else 'cover liner'} {tot['liner_m2']:.3f} m² a box" if liner else "",      # 17 Dec (AUDIT_FIX R9)
            f"{'gold ' if s.get('inside_wrap') == 'gold' else ''}inside paper {inside_m2:.3f} m² a box" if inside else "",
            "fitting" if fit_in else "") if x))
    papers = greyboard + paper + liner + inside        # the material bought (credit interest; wastage on "board")
    # Making: wrapped pieces, the paper's hand factor and the largest piece's size band
    d = designs.get(s["design"]) or {}
    wrapped = [p for p in rg["parts"] if p["wrapped"]]
    hf = _num(wr.get("hand_factor")) if _isnum(wr.get("hand_factor")) and wr["hand_factor"] > 0 else 1.0
    band = max((p["wrap_band"] for p in wrapped), key=lambda b_: "sml".index(b_), default="m")
    mrate, mlabel = None, ""
    if modes.get("rigid_making") == "simple":          # the Making Quick: ₹ a box (13 Dec P5), by design (R-D3), glue inside it (B6)
        byd = r.get("make_per_box_by_design")
        dr = byd.get(s["design"]) if isinstance(byd, dict) else None
        if _isnum(dr):
            bx = {"s": r.get("make_small_x"), "l": r.get("make_large_x")}.get(band)     # 20 Dec (QUOTE_GAPS R2): the factory's own size factors
            bf_ = bx if _isnum(bx) and bx > 0 else RIGID_MINUTE_BAND[band]
            pct = _slab_value(r.get("make_pct_by_qty") if isinstance(r.get("make_pct_by_qty"), list) else None, q, "value", 100)   # R1: % by order size
            mrate = dr * bf_ * hf * (pct / 100 if _isnum(pct) and pct > 0 else 1)
            mlabel = f"₹{dr:g} a box (your {d.get('name', 'design').replace('Rigid ', '').lower()} rate)" + (f" × {bf_:g} {dict(s='small', l='large')[band]}" if band != "m" and bf_ != 1 else "") \
                + (f" × {pct:g}% at {q:,}" if _isnum(pct) and pct != 100 else "") \
                + (f" × {hf:g} for the paper" if hf != 1 else "")
        else:
            mrate = _slab_value(r.get("make_per_box_by_qty"), q, "value", None)
            mlabel = f"₹{mrate:g} a box" if mrate is not None else ""
    glue = q * (tot["wrap_m2"] + tot["liner_m2"] + inside_m2) * _num(r.get("glue_per_m2")) if mrate is None else 0.0
    if glue:
        box += glue
        add("glue", glue)
        op("Wrap glue", "rigid_hand", q, 0, glue)        # every rupee shows a line
    pbx = r.get("print_box_by_qty") if isinstance(r.get("print_box_by_qty"), dict) else {}
    pcol = next((c for c in ("1", "2", "4") if int(c) >= (cols or 1) and isinstance(pbx.get(c), list) and pbx[c]), None)
    pbox = _slab_value(pbx.get(pcol), q, "value", None) if pcol else None
    if pm != "none" and big and not bought_wrap and _isnum(pbox):      # 20 Dec (QUOTE_GAPS R3): printing ₹ a box, Quick, by colours
        printing += q * pbox
        op("Print wraps", "offset", psheets, 0, q * pbox, f"₹{pbox:g} a box, your {pcol}-colour rate")
    elif pm != "none" and big and not bought_wrap:
        pj = _print_job(pm, cols, 1, psheets, parea, big["sheet_m2"], pr, card=True, pantone=s.get("pantone"), units=rc["capability"].get("press_units"))
        rp_ = r.get("print") or {}                     # 15 Dec: the wrap's own heavy-coverage extra and proof (blank = none)
        if pm == "offset" and s.get("coverage") == "full" and _num(rp_.get("heavy_coverage_pct")):
            pj["run"] *= 1 + _num(rp_["heavy_coverage_pct"]) / 100
            pj["note"] = (pj["note"] + " · " if pj["note"] else "") + f"+{_num(rp_['heavy_coverage_pct']):g}% heavy coverage"
        if _num(rp_.get("proof_inr")):
            tool("proof", "Proof", rp_["proof_inr"])
        if pm in ("offset", "screen"):
            mk_ = "screen_card" if pm == "screen" and _isnum(minimums.get("screen_card")) else pm
            pj["run"] = floor(mk_, pj["setup"], pj["run"])
            if mk_ in applied:
                pj["note"] = (pj["note"] + " · " if pj["note"] else "") + "minimum applied"
        printing += pj["setup"] + pj["run"]
        if pj["plates"] is not None:
            tool("plates", pj["plate_label"], pj["plates"])
        op(pj["label"] + " wrap", pm, psheets, pj["setup"], pj["run"], pj["note"])
        if pj.get("setup_how"):
            routing[-1]["setup_how"] = pj["setup_how"]          # E7
    inline_r = _num((r.get("print") or {}).get("inline_coat_per_1000")) if pm == "offset" and not bought_wrap else 0     # 15 Dec: coating on the press
    for it in _rigid_foil_area(s, fn, q * (1 + wpct), _finish_jobs(s, fn, psheets, parea, q * (1 + wpct), psheets, parea)):
        if it["machine"] == "varnish" and inline_r:
            it.update(label=it["label"] + " on the press (inline)", machine="offset", run=psheets * inline_r / 1000)
        elif it["machine"] in ("laminate", "varnish"):      # 15 Dec: the lamination / coating set-up, a job
            it["setup"] += _num(fn.get("lam_setup" if it["machine"] == "laminate" else "coat_setup"))
        it["run"] = floor(it["machine"], it["setup"], it["run"])
        finish += it["run"]
        if it["setup"]:
            finish += it["setup"]
        if it["tool"]:
            tool(*it["tool"])
        op(it["label"], it["machine"], it["units"], it["setup"], it["run"])
    if cut:                                            # the wrap cutting chosen above
        if cut["die"] is not None:
            tool("die", cut["die_label"], cut["die"])
        box += cut["setup"] + cut["run"]
        add("cutting", cut["setup"] + cut["run"])
        op(cut["label"], cut["machine"], cut["units"], cut["setup"], cut["run"], cut["note"])

    # hand work: wrapping and corner staying per piece (or the machine line), board cutting, assembly
    factor = _num(((d.get("materials") or {}).get("rigid") or {}).get("assembly"))
    bands = hand_r.get("wrap_per_shell") or {}
    wrap_hand = q * sum(_num(bands.get(p["wrap_band"])) * p["count"] for p in wrapped) * hf
    stay = q * _num(hand_r.get("corner_stay_per_shell")) * sum(p["count"] for p in wrapped if p["kind"] == "shell")
    hand_total = wrap_hand + stay
    # labour-minutes option (R7.2): a day's wage and minutes a box for this design replace wrapping, corners and
    # assembly; the largest wrapped piece's size band and the wrap's hand factor scale the minutes
    mins = (hand_r.get("minutes") or {}).get(s["design"]) if isinstance(hand_r.get("minutes"), dict) else None
    by_minutes = _isnum(hand_r.get("labour_day_inr")) and _isnum(mins)
    if by_minutes:
        hand_total = q * mins * RIGID_MINUTE_BAND[band] * hf * hand_r["labour_day_inr"] / 480
    mach_total = _num(mach_r.get("setup")) + q * tot["wrapped_pieces"] * _num(mach_r.get("per_shell"))
    mach_min = _num((rc.get("step_minimums") or {}).get("rigid_machine"))
    mach_total = max(mach_total, mach_min) if mach_min > 0 else mach_total            # Q4: a minimum for the machine line
    make = rigid_make(rc)
    fits = rigid_machine_fits(s, rc)                   # RE11: a box outside the machine line's sizes goes by hand
    use = make_choice or ("machine" if make == "machine" or make == "both" and fits and mach_total < hand_total else "hand")
    shells = q * tot["wrapped_pieces"]
    if mrate is not None:                                    # the Making summary: all in, a box (board cutting, wrapping, corners, glue, assembly)
        box += q * mrate
        add("hand_work", q * mrate)
        op("Making (your rate)", "rigid_hand", shells, 0, q * mrate, mlabel)
    elif use == "machine":
        box += mach_total
        add("hand_work", mach_total)
        op("Wrap on the machine line", "rigid_machine", shells, _num(mach_r.get("setup")),
           mach_total - _num(mach_r.get("setup")), f"{tot['wrapped_pieces']} a box")
    else:
        box += hand_total
        add("hand_work", hand_total)
        op("Wrap by hand", "rigid_hand", shells, 0, hand_total,
           f"{tot['wrapped_pieces']} a box; size " + "/".join(p["wrap_band"] for p in wrapped)
           + (f"; {mins:g} min a box at ₹{hand_r['labour_day_inr']:g} a day" if by_minutes else "")
           + (f"; × {hf:g} for the wrap" if hf != 1 else ""))
    if mrate is None:
        bcut = _num(hand_r.get("board_cut_setup")) + q * tot["board_pieces"] * _num(hand_r.get("board_cut_per_piece"))
        asm = 0.0 if by_minutes and use == "hand" else q * _num(hand_r.get("assembly_per_box")) * factor
        box += bcut + asm
        add("hand_work", bcut + asm)
        routing[0]["setup_inr"] += round(_num(hand_r.get("board_cut_setup")))
        routing[0]["run_inr"] += round(bcut - _num(hand_r.get("board_cut_setup")))      # cutting labour, beside the board
        vg = rigid_vgroove(q, r, rg)                    # 15 Dec (rigid cutting): the V-groover, when ticked and priced
        if vg:
            box += vg["setup"] + vg["run"]
            add("cutting", vg["setup"] + vg["run"])
            op("V-groove board", "vgroove", vg["units"], vg["setup"], vg["run"], vg["note"])
        if asm:
            op("Assemble", "fitting", q, 0, asm, f"× {factor:g}")

    # closures and inserts
    ex, ins_r = r.get("extras") or {}, r.get("inserts") or {}
    clos = 0.0
    quick_cl = modes.get("rigid_closures") == "simple"       # B7: the Quick side is the fitted rates only; Full = material + fitting when any is set (R5)
    if s["closure"] in MAGNET_CLOSURES and tot["magnet_pairs"]:
        pair = (2 * _num(ex.get("magnet_each")) + _num(ex.get("magnet_fit"))) \
            if not quick_cl and (_isnum(ex.get("magnet_each")) or _isnum(ex.get("magnet_fit"))) else _num(ex.get("magnet_pair"))
        clos += q * magnet_pairs_of(s, tot) * pair                   # 17 Dec (RIGID_WRAPS M2): the number asked, else the design's
    if s["closure"] in ("ribbon", "magnet_ribbon"):     # 20 Dec: a ribbon pull on its own or with the magnet
        rib = (max(tot.get("ribbon_mm") or 0, 0) or RIGID_RIBBON_MM) / 1000 * _num(ex.get("ribbon_per_m")) \
            + _num(ex.get("ribbon_fit")) if not quick_cl and (_isnum(ex.get("ribbon_per_m")) or _isnum(ex.get("ribbon_fit"))) \
            else _num(ex.get("ribbon"))
        clos += q * rib
    elif s["closure"] == "handles":
        clos += q * (_num(ex.get("rope_handle_pair")) + (0 if quick_cl else _num(ex.get("handle_fit"))))
    L, W = sorted(s["inner_dims"][:2], reverse=True)
    floor_m2 = L * W / 1e6
    kind = s["insert"]
    depth_mm = float(s["inner_dims"][2]) if len(s["inner_dims"]) > 2 and _isnum(s["inner_dims"][2]) else 0.0
    ins_note = ""
    if kind in ("eva", "foam"):                   # 17 Dec (AUDIT_FIX R10): the rate is for the thickness stated; the insert fills the box's depth
        ref = ins_r.get(f"{kind}_ref_mm")
        scale = depth_mm / ref if _isnum(ref) and ref > 0 and depth_mm > 0 else 1.0
        insert += q * floor_m2 * _num(ins_r.get(f"{kind}_per_m2")) * scale
        if scale != 1.0:
            ins_note = f", {depth_mm:g} mm deep at your {ref:g} mm rate"
    elif kind in ("satin", "velvet"):             # R10: per m² of fabric (floor + four walls) when given, else ₹ a box
        per_m2 = ins_r.get(f"{kind}_per_m2")
        if _isnum(per_m2) and per_m2 > 0:
            fabric = floor_m2 + 2 * depth_mm * (L + W) / 1e6
            insert += q * fabric * per_m2
            ins_note = f", {fabric:.3f} m² of fabric"
        else:
            insert += q * _num(ins_r.get(f"{kind}_per_box"))
    elif kind == "paperboard":
        ib = greyboard_rate(rc, RIGID_INSERT_BOARD)
        insert += q * floor_m2 * RIGID_HOLDER_AREA * _num(ib.get("gsm")) / 1000 * _num(ib.get("per_kg")) * bwaste \
            + q * _num(ins_r.get("paperboard_make"))                  # RE12: cutting and making the holder, ₹ an insert
    # 20 Dec (research): a window on a rigid box: the lid's window (half its length × 0.4 of its width, as a carton panel's) patched
    # with film at the factory's window-patching rates; it was kept on the brief and priced ₹0
    win = 0.0
    if "window" in (s.get("features") or []) and isinstance(rc["operations"].get("window_patch"), dict):
        wpr = rc["operations"]["window_patch"]          # not `wp`: that name holds the Wastage plan read below
        w_m2 = (L * 0.5 + 20) * (W * 0.4 + 20) / 1e6
        win = q * (_num(wpr.get("per_box")) + w_m2 * _num(wpr.get("film_per_m2"))) + _num(wpr.get("setup"))
        if win:
            op("Patch window", "fitting", q, _num(wpr.get("setup")), win - _num(wpr.get("setup")), f"{w_m2 * 1e4:.0f} cm² of film")
    insert += clos + win
    add("closures", insert)
    if clos:
        op("Fit " + {"magnet": "magnets", "handles": "rope handles", "magnet_ribbon": "magnets and ribbon"}.get(s["closure"], "ribbon"), "fitting", q, 0, clos)
    if kind != "none" and kind in RIGID_INSERTS:
        op("Make inserts", "fitting", q, 0, insert - clos, {"eva": "EVA", "paperboard": "1.5 mm greyboard"}.get(kind, kind) + ins_note)
    rej_pct = 0 if cmode or smode else _num(r.get("reject_pct"))
    if rej_pct:                                    # boxes rejected at QC: their whole cost, spread over the good ones
        rej = (box + printing + finish + insert) * rej_pct / 100
        box += rej
        add("rejection", rej)
        op("Rejected at QC", "fitting", q, 0, rej, f"{rej_pct:g}%")
    pk_amt, pk_note = carton_packing_cost(q, r.get("packing"), packing_quick(mk, q)) if modes.get("rigid_packing") != "simple" \
        else (q * packing_quick(mk, q), None)        # 15 Dec: Packing Q/F, as every type
    pk_factory = round(pk_amt / q, 2) if q else 0.0                                            # P1: the grey value in Quote a job
    pk_amt, pk_note = job_packing_cost(q, mk.get("job_packing"), pk_amt, pk_note,                # 19 Dec (PACKING_PER_JOB): this job's
                                       r.get("packing") if modes.get("rigid_packing") != "simple" else None)
    box += pk_amt
    add("packing", pk_amt)
    if pk_amt:
        op("Pack", "fitting", q, 0, pk_amt, pk_note or "")
    add("print", printing)
    add("finishing", finish)
    other_rows, wastage_post, net_rm = [], [], papers
    if cmode:                                          # R-D1: the shared % on the rigid cost, or on greyboard and papers; scrap on greyboard kg
        wamt, wastage_post, net_rm = _cost_wastage(wp, m, cm, papers, box + printing + finish + insert, board_kg, 0.0, routing, add)
        if not wastage_post:
            box += wamt
    other += _credit_interest(cm, net_rm, other_rows)  # B3

    units = {"box": q, "sheet": psheets, "kg": board_kg, "m2": parea, "job": 1,
             "pct": (box + printing + finish + insert) / 100}
    for c in rc.get("other_charges") or []:
        if not isinstance(c, dict) or c.get("basis") not in units or c.get("applies") not in (None, "all", "rigid"):   # 15 Dec: "applies to"
            continue
        amt = float(c.get("inr") or 0) * units[c["basis"]]
        if amt:
            other += amt
            other_rows.append({"key": "other", "label": str(c.get("name") or "Other").strip()[:40] or "Other", "inr": amt})
    lines, per_box, split, one_time_total = _economics(q, s, rc, [      # rigid's own margin: margin_for_type (8.4)
        ("box", "Box (greyboard, wrap, hand work)", box), ("printing", "Printing", printing),
        ("finish", "Lamination and finish", finish), ("insert", "Closures and inserts", insert),
        ("other", "Other charges", other)], cost, other_rows, one_time, post=wastage_post)
    weight = tot["greyboard_net_kg"] + tot.get("wrap_kg", 0.0)
    free_die_ = repeat or no_tools
    calc = {"packing_factory": pk_factory,    # 19 Dec (PACKING_PER_JOB P1); 16 Dec (PRICE_WORKING_MATRIX): the numbers this quantity priced on, for "How this price is built" (read only, never priced)
        "parts": [{"name": p["name"], "count": p["count"], "kind": p.get("kind"), "outside_mm": p.get("outside_mm"), "board_mm": p.get("board_mm"),
                   "board_pieces": p.get("board_pieces"), "wrap_mm": p.get("wrap_mm"), "wrap_band": p.get("wrap_band"),
                   "board": ({"ups": lay["board"]["ups"], "sheet_mm": lay["board"]["sheet_mm"], "sheet_m2": lay["board"]["sheet_m2"],
                              "sheets": math.ceil(q * p["count"] / lay["board"]["ups"]), "cols": lay["board"]["cols"], "rows": lay["board"]["rows"],
                              "rotated": lay["board"]["rotated"], "margins": {"gap": RIGID_BOARD_GAP_MM, "trim": RIGID_BOARD_TRIM_MM, "gripper": 0},
                              "override": lay["board"].get("override"), "fits": lay["board"].get("fits", True), "short_mm": lay["board"].get("short_mm"),
                              "bought_mm": lay["board"].get("bought_mm")}
                             if lay["board"] else None),
                   "wrap": ({"ups": lay["wrap"]["ups"], "sheet_mm": lay["wrap"]["sheet_mm"], "sheet_m2": lay["wrap"]["sheet_m2"],
                             "net": q * p["count"] / lay["wrap"]["ups"], "cols": lay["wrap"].get("cols"), "rows": lay["wrap"].get("rows"),
                             "rotated": lay["wrap"].get("rotated"), "margins": lay["wrap"].get("margins"), "standard_sheet_in": lay["wrap"].get("standard_sheet_in"),
                             "press_min_mm": lay["wrap"].get("press_min_mm"), "press_max_mm": lay["wrap"].get("press_max_mm"),
                             "override": lay["wrap"].get("override"), "fits": lay["wrap"].get("fits", True),
                             "short_mm": lay["wrap"].get("short_mm")} if lay["wrap"] else None),
                   "how": p.get("how") or []} for p, lay in zip(rg["parts"], lays)],
        "t": rg.get("greyboard_mm"), "turn_in": rg.get("turn_in_mm"), "clear": rg.get("lid_clear_mm"), "design": rg.get("design"),
        "gb_label": gb["grade_label"], "gb_kg_m2": gb["kg_m2"], "gb_per_kg": gb["per_kg"], "board_m2": board_m2, "board_kg": board_kg,
        "board_sheets": board_sheets, "bwaste": bwaste, "board_freight_pct": _num(r.get("board_freight_pct")), "greyboard": greyboard,
        "net_sheets": net_sheets, "setup_parts": sparts, "setup_sheets": setup_sheets, "wpct": wpct, "psheets": psheets, "avg_m2": avg_m2,
        "parea": parea, "paper": paper, "bought_wrap": bought_wrap, "printed_wrap_per_sheet": _num(r.get("printed_wrap_per_sheet")),
        "wrap": {**wr, "label": WRAP_LABEL.get(s["wrap"], s["wrap"]), "m2_rate": wrap_m2_rate(wr)},
        "liner": liner, "liner_m2": tot["liner_m2"], "inside": inside, "inside_m2": inside_m2, "fit_in": fit_in,
        "cut_cands": [{"label": RIGID_CUT_NAME.get(c_["method"], c_["method"]), "method": c_["method"], "run": c_["setup"] + c_["run"],
                       "die": 0 if free_die_ else (c_["die"] or 0)} for c_ in cands],
        "cut_used": cut["method"] if cut else None,
        "make": {"setting": make, "use": use, "fits": fits, "mrate": mrate, "mlabel": mlabel, "hand_total": hand_total, "mach_total": mach_total,
                 "bands": [{"name": p["name"], "band": p["wrap_band"], "rate": _num(bands.get(p["wrap_band"])), "count": p["count"]} for p in wrapped],
                 "hf": hf, "stay_rate": _num(hand_r.get("corner_stay_per_shell")), "shells_stayed": sum(p["count"] for p in wrapped if p["kind"] == "shell"),
                 "by_minutes": by_minutes, "mins": mins, "band_factor": RIGID_MINUTE_BAND[band], "day_wage": hand_r.get("labour_day_inr"),
                 "mach_setup": _num(mach_r.get("setup")), "mach_per_shell": _num(mach_r.get("per_shell")), "mach_min": mach_min,
                 "wrapped_pieces": tot["wrapped_pieces"]},
        "board_cut_setup": _num(hand_r.get("board_cut_setup")), "board_cut_per_piece": _num(hand_r.get("board_cut_per_piece")),
        "board_pieces": tot["board_pieces"], "bcut": (_num(hand_r.get("board_cut_setup")) + q * tot["board_pieces"] * _num(hand_r.get("board_cut_per_piece"))) if mrate is None else 0.0,
        "cmode": cmode, "smode": smode,
        "glue_rate": _num(r.get("glue_per_m2")), "glue_m2": tot["wrap_m2"] + tot["liner_m2"] + inside_m2, "reject_pct": rej_pct,
    }
    return {
        "qty": q, "sheets": psheets, "lines": lines, "calc": calc, "per_box": per_box, "cost_split": split,
        "order_value": round(per_box * q), "one_time": one_time, "one_time_total": round(one_time_total),
        "landed_per_box": round(per_box + one_time_total / q, 2),
        "weight_kg_box": round(weight, 3), "weight_kg_total": round(weight * q, 1),
        "routing": routing, "machine_hours": round(sum(x["hours"] for x in routing), 1),
        "wastage": {**wp, "net_sheets": math.ceil(net_sheets)} if cmode else {"mode": "rigid", "setup_sheets": setup_sheets, "run_pct": round(wpct * 100, 2),
                    "board_pct": srun * 100 if smode else _num(r.get("board_waste_pct")), "net_sheets": math.ceil(net_sheets),
                    "text": f"Wrap wastage: {setup_sheets} set-up sheets + {wpct * 100:g}% running; "
                            f"board {srun * 100 if smode else _num(r.get('board_waste_pct')):g}% beyond the sheet fit", "detail": ""},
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
    bmax = _rigid_rc(rc).get("board_cutter_max_mm")       # 15 Dec (rigid cutting): the machines' size limits, and a cutter with a rate
    if _isnum(bmax) and bmax > 0 and any(max(p["board_mm"]) > bmax for p in rg["parts"] if p.get("board_mm")):
        out.update(can_make=False, cannot=["A board piece is longer than your board cutter takes"], status_hint="cannot")
        return out
    _ok, why = rigid_wrap_usable(rc, lays)
    if why:
        out.update(can_make=False, cannot=[why], status_hint="cannot")
        return out
    big = max((l["wrap"] for l in lays if l["wrap"]), key=lambda l: l["sheet_m2"])
    out["layout"] = {**big, "parts": [{"name": l["name"], "count": l["count"],
                                      "board": {k: l["board"][k] for k in ("ups", "sheet_mm", "utilisation")} if l["board"] else None,
                                      "wrap": {k: l["wrap"][k] for k in ("ups", "sheet_mm", "utilisation")} if l["wrap"] else None}
                                     for l in lays]}
    q_main = s["quantity"]
    br = breaks or s.get("quantity_breaks") or default_breaks(q_main)
    br = sorted(set([q_main] + [int(b) for b in br if b]))
    big = [(l["name"], k, l[k]) for l in lays for k in ("board", "wrap") if isinstance(l.get(k), dict) and l[k].get("too_big")]
    if big:                                            # 16 Dec (user): a part's own layout bigger than the sheet it is cut from: refused
        n_, k_, L_ = big[0]
        out.update(can_make=False, status_hint="cannot",
                   cannot=[f"Your {n_} {k_} layout needs a {L_['sheet_mm'][0]:g} × {L_['sheet_mm'][1]:g} mm sheet; the largest is "
                           f"{L_['max_mm'][0]:g} × {L_['max_mm'][1]:g} mm. Fewer across or along, or turn the piece"])
        return out
    short = [l["name"] for l in lays for k in ("board", "wrap") if isinstance(l.get(k), dict) and l[k].get("own_ups") and not l[k].get("fits")]
    if short:                                          # UPS_EDIT_MATRIX E3: a part's own layout that doesn't fit still prices; flagged
        out["review"] = list(out.get("review") or []) + [f"Your layout for {', '.join(short)} doesn't fit the sheet you typed: priced on the sheet the pieces need. Check it."]
        out["status_hint"] = "needs_review"
    out["breaks"] = [_rigid_at_quantity(q, s, rc, rg, lays) for q in br]
    sel = out["selected"] = next(b for b in out["breaks"] if b["qty"] == q_main)
    make = rigid_make(rc)
    out["route"] = "rigid_" + sel["rigid"]["make"]
    out["board_source"] = "greyboard"
    opts = [sel] if make != "both" or not rigid_machine_fits(s, rc) else [_rigid_at_quantity(q_main, s, rc, rg, lays, c) for c in ("hand", "machine")]
    out["route_options"] = sorted(({"route": "rigid_" + o["rigid"]["make"], "label": ROUTE_LABEL["rigid_" + o["rigid"]["make"]],
                                    "landed_per_box": o["landed_per_box"], "per_box": o["per_box"], "qty": o["qty"],
                                    "one_time": [{"label": x.get("label"), "key": x.get("key"), "inr": x.get("inr")} for x in o.get("one_time") or []
                                                 if _num(x.get("inr")) > 0 and not x.get("reused")],
                                    "order": round(o["per_box"] * o["qty"] + o.get("one_time_total", 0), 2)} for o in opts), key=lambda x: x["landed_per_box"])
    out["routing"] = sel["routing"]
    new_die = s["design_status"] != "repeat"
    lead_days = int(_num(_rigid_rc(rc).get("lead_days"))) + (rc["commercial"]["lead"]["new_die"] if new_die else 0) + _extra_pass_days(s, rc)
    _terms(out, s, rc, sel, lead_days)
    out["explain"] = _explain_rigid(s, rg, board, sel, rc, out["route_options"])
    if out["terms"].get("freight") is not None:
        out["explain"] = [f"{out['terms']['freight_basis']}: ₹{out['terms']['freight']:,} to this pincode."
                          if x.startswith("Prices are ex-works") else x for x in out["explain"]]
    return out


def _explain_rigid(s, rg, board, sel, rc, route_options):
    L, W, H = rg["inner_mm"]
    tot, rr = rg["totals"], sel["rigid"]
    others = [f"{o['label']} ₹{o['order']:,.0f} order" for o in route_options if o["route"] != "rigid_" + rr["make"] and "order" in o]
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
        f"Margin {margin_for_type(rc, s, s['quantity']):g}%"      # 15 Dec (8.4): the rate the price used, named "(rigid)" when it is rigid's own
        + (" (rigid)" if _isnum(_rigid_rc(rc).get("margin_pct")) or _rigid_rc(rc).get("margin_by_qty") else "") + f" at {s['quantity']:,} boxes"
        + (f", calibration × {calib_factor(rc, 'rigid'):.2f}" if abs(calib_factor(rc, 'rigid') - 1) > 0.005 else "")
        + "; tooling " + ("on its own lines." if rc["commercial"]["tooling"] == "separate" else "spread into the box price."),
        "Prices are ex-works; freight at actuals, confirmed at dispatch. Ships in an outer carton by courier.",
    ]
    return out

# ---------------------------------------------------------------- main


CARTON_DIE_KEYS = ("die_base", "cut_per_inch", "crease_per_inch", "setup", "per_1000", "perf_per_inch", "segregation_per_1000")


def with_carton_die(rc, s):
    """T7: a card carton or a rigid wrap is cut on the carton line's die-cutter. Each rate the factory gave under carton.die_cut
    replaces the shared operations.die_cut rate for this job (and its minimum, step_minimums.carton_die_cut); blank = the shared
    rate. No carton rates = rc itself, so a card without them prices as before."""
    cd = (rc.get("carton") or {}).get("die_cut")
    mn = (rc.get("step_minimums") or {}).get("carton_die_cut")
    cr = (rc.get("carton") or {}).get("rotary_die") or {}
    cdg = (rc.get("carton") or {}).get("digital_cut") or {}
    own_other = any(_isnum(v) for v in (*cr.values(), *cdg.values()))          # 15 Dec: its own rotary and digital rates
    if s.get("route") not in ("card", "rigid") or not (isinstance(cd, dict) and any(_isnum(cd.get(k)) for k in CARTON_DIE_KEYS) or _isnum(mn) or own_other):
        return rc
    out = dict(rc)
    dc = dict(rc["operations"]["die_cut"])
    for k in CARTON_DIE_KEYS:
        if _isnum((cd or {}).get(k)):
            dc[k] = cd[k]
    ops_ = {**rc["operations"], "die_cut": dc}
    for key, own in (("rotary_die", cr), ("digital_cut", cdg)):
        if any(_isnum(v) for v in own.values()) and isinstance(ops_.get(key), dict):
            ops_[key] = {**ops_[key], **{k: v for k, v in own.items() if _isnum(v)}}
    out["operations"] = ops_
    sm = dict(rc.get("step_minimums") or {})
    if _isnum(mn):
        sm["die_cut"] = mn
    out["step_minimums"] = sm
    if _isnum((cd or {}).get("per_1000")) and isinstance(rc.get("qty_rates"), dict):     # its own rate: the shared die-cutting tiers don't apply
        out["qty_rates"] = {k: v for k, v in rc["qty_rates"].items() if k != "operations.die_cut.per_1000"}
    return out


def wrap_bought(rc):
    """T8: the rigid wrap comes printed from outside, at a price per sheet."""
    r = _rigid_rc(rc)
    return r.get("wrap_printed") == "bought" and _isnum(r.get("printed_wrap_per_sheet"))


def bought_insert_rate(rc, kind, route=None):
    """T8: (rate, unit) of a bought-in insert kind, or None: then it is priced as a board insert. 15 Dec: a mono carton (route "card")
    uses its own price and unit (carton.bought_inserts) where given, else Corrugated's."""
    bi = rc.get("bought_inserts") or {}
    own = ((rc.get("carton") or {}).get("bought_inserts") or {}) if route == "card" else {}
    v = own.get(kind) if _isnum(own.get(kind)) else bi.get(kind)
    unit = own.get("unit") if own.get("unit") in INSERT_UNITS else bi.get("unit")
    return (v, unit if unit in INSERT_UNITS else "piece") if kind in INSERT_BOUGHT and _isnum(v) else None


RIGID_DIE_KEYS = ("die_base", "cut_per_inch", "crease_per_inch", "setup", "per_1000")


def rigid_cut_written_out(full, raw):
    """15 Dec (rigid cutting, user: Rigid's cutting rates are separate from Mono carton's): each rigid flat-die, digital-cutting, minimum and
    Quick rate a card never answered is written out as the rate its wraps priced on before: the carton line's own rate, else Corrugated's
    (a factory with no cartons: Corrugated's only), with the Corrugated die price if that was on its Quick, and the box-count tiers that
    applied (a rigid quote never read a sheet-count tier). The engine then reads rigid's rates only. In place on full."""
    rr, r = (raw or {}).get("rigid") or {}, full["rigid"]
    modes = full.get("modes") or {}
    src = full if "carton" in materials_offered(full) else without_carton_cutting(full)
    leg = with_carton_die(src, {"route": "rigid"})
    dc, dd = dict(leg["operations"].get("die_cut") or {}), leg["operations"].get("digital_cut") or {}
    if modes.get("die_cost") == "simple" and _isnum(dc.get("die_flat")):           # Corrugated's one die price (die cost Quick)
        dc.update(die_base=dc["die_flat"], cut_per_inch=0, crease_per_inch=0)
    own_dc, own_dd = rr.get("die_cut") or {}, rr.get("digital_cut") or {}
    r["die_cut"] = dict(r.get("die_cut") or {})
    r["digital_cut"] = dict(r.get("digital_cut") or {})
    for k in RIGID_DIE_KEYS:
        if own_dc.get(k) is None and _isnum(dc.get(k)):
            r["die_cut"][k] = dc[k]
    for k in ("setup", "per_sheet"):
        if own_dd.get(k) is None and _isnum(dd.get(k)):
            r["digital_cut"][k] = dd[k]
    sm = full.setdefault("step_minimums", {})
    if ((raw or {}).get("step_minimums") or {}).get("rigid_die_cut") is None and _isnum((leg.get("step_minimums") or {}).get("die_cut")):
        sm["rigid_die_cut"] = leg["step_minimums"]["die_cut"]
    raw_rb = (raw or {}).get("rates_by_qty") or {}
    for k in RIGID_DIE_KEYS:              # the box-count tiers that applied, as rigid's own rates by order size (a rigid quote never read a sheet-count tier)
        src_p, dk = f"operations.die_cut.{k}", f"rigid~die_cut~{k}"
        if own_dc.get(k) is not None or dk in raw_rb:
            continue
        rows = (full.get("rates_by_qty") or {}).get(f"operations~die_cut~{k}")
        tiers = (leg.get("qty_rates") or {}).get(src_p) if QTY_RATE_PATHS.get(src_p) == "boxes" else None
        if not rows and tiers:
            rows = [{"min_qty": t["min_qty"], "value": t["rate"]} for t in tiers if isinstance(t, dict) and _isnum(t.get("rate"))]
        if rows:
            full["rates_by_qty"] = {**(full.get("rates_by_qty") or {}), dk: copy.deepcopy(rows)}
    if modes.get("rigid_cut") == "simple" and rr.get("cut_per_blank_by_qty") is None:   # the Quick it priced on
        cdie, odie = (src.get("carton") or {}).get("die_cut") or {}, (src.get("operations") or {}).get("die_cut") or {}
        if modes.get("carton_die") == "simple" and cdie.get("simple_per_sheet_by_qty"):
            slab, die = cdie["simple_per_sheet_by_qty"], cdie.get("simple_die")
        elif modes.get("punching") == "simple" and odie.get("simple_per_sheet_by_qty"):
            slab, die = odie["simple_per_sheet_by_qty"], odie.get("simple_die")
        else:
            slab, die = None, None
        if slab:
            r["cut_per_blank_by_qty"] = copy.deepcopy(slab)
            if rr.get("cut_die") is None:
                r["cut_die"] = _num(die)


def without_carton_cutting(rc):
    """15 Dec (rigid cutting, rule R4): a factory that makes no mono cartons can't see the carton line's cutting rates, so they never price
    its rigid wraps: the carton's die-cutting, rotary and digital rates, its Quick and its minimum are dropped (the machine ticks stay).
    Rigid's own Cutting rates apply, else Corrugated's (which a factory with no corrugated is asked to replace before publishing)."""
    out = dict(rc)
    c = dict(rc.get("carton") or {})
    for k in ("die_cut", "rotary_die", "digital_cut"):
        c[k] = copy.deepcopy(DEFAULT_RATE_CARD["carton"].get(k) or {})
    out["carton"] = c
    out["step_minimums"] = {k: v for k, v in (rc.get("step_minimums") or {}).items() if k != "carton_die_cut"}
    out["modes"] = {**(rc.get("modes") or {}), "carton_die": "detail"}
    return out


def quote(spec, rate_card, maker=None, breaks=None):
    """Price a spec with a rate card. Returns the itemised quote (dict)."""
    rc = effective_card(rate_card)
    s = norm_spec(spec, rc)
    if s["route"] == "rigid" and "carton" not in materials_offered(rc):
        rc = without_carton_cutting(rc)                # 15 Dec (rigid cutting): no Mono carton tab, so its cutting rates are never seen
    rc = with_carton_die(rc, s)
    if s["route"] == "rigid":                          # its own engine: greyboard pieces, wraps, hand work
        return _quote_rigid(s, rc, maker, breaks)
    geo = geometry_for(s, rc)
    board = board_build(s, rc)
    cannot, review = check(s, rc, geo)
    if any(l_.get("no_price") for l_ in board.get("layers") or []):
        cannot.append("No price for duplex paper")
    out = {
        "maker": maker or {"name": rc["profile"].get("name") or "Your factory", "city": rc["profile"].get("city")},
        "spec": s, "geometry": geo, "board": board, "layout": None,
        "can_make": not cannot, "cannot": cannot, "review": review,
        "status_hint": "cannot" if cannot else ("needs_review" if review else "auto"),
    }
    if cannot:
        return out
    route_detail = {}
    plan, per_route = choose_plan(s, rc, geo, board, detail=route_detail)
    if plan is None:                                   # C12: in pieces, or with a seam, before giving up
        geo2, why = big_box(s, rc, geo)
        if geo2:
            route_detail = {}
            plan, per_route = choose_plan(s, rc, geo2, board, detail=route_detail)
        if plan is None:                               # the reason stays; what to do instead is a suggestion
            out.update(can_make=False, cannot=["Box is larger than the biggest sheet"], status_hint="cannot",
                       **({"suggest": why} if why else {}))
            return out
        geo = out["geometry"] = geo2
        out["review"] = review = review + [n for n in geo2["big_notes"]]
        out["status_hint"] = "needs_review"
    _, route, src, layout = plan
    if layout.get("too_big"):                          # 16 Dec (user): their layout can't run on the machine at all
        if layout.get("sheet_typed"):
            layout = {**layout, "sheet_mm": layout.get("typed_sheet_mm") or layout["sheet_mm"]} if _too_big(layout.get("typed_sheet_mm") or [0, 0], layout["max_mm"]) else {**layout, "sheet_typed": False}
        out.update(can_make=False, status_hint="cannot", layout=layout,
                   cannot=[(f"Your sheet is {layout['sheet_mm'][0]:g} × {layout['sheet_mm'][1]:g} mm" if layout.get("sheet_typed") else
                            f"Your layout needs a {layout['sheet_mm'][0]:g} × {layout['sheet_mm'][1]:g} mm sheet")
                           + f"; the largest you can run is {layout['max_mm'][0]:g} × {layout['max_mm'][1]:g} mm. "
                           + ("Use a smaller sheet" if layout.get("sheet_typed") else "Fewer across or along, or turn the blank")])
        return out
    if layout.get("own_ups") and not layout.get("fits"):     # UPS_EDIT_MATRIX E3
        ts = layout.get("typed_sheet_mm") or layout["sheet_mm"]
        out["review"] = list(out["review"]) + [f"Your layout needs {layout['need_mm'][0]:g} × {layout['need_mm'][1]:g} mm; your sheet is "
                                               f"{ts[0]:g} × {ts[1]:g}: priced on the sheet the blanks need. Check it."]
        out["status_hint"] = "needs_review"
    elif layout.get("override") and not layout.get("fits"):
        out["review"] = list(out["review"]) + ["Your sheet is smaller than our blank for this design: the price follows your sheet. Check the size."]
        out["status_hint"] = "needs_review"
    out.update(layout=layout, route=route, board_source=src,
               route_options=[{"route": r, "label": ROUTE_LABEL[r], "landed_per_box": round(v, 2), **route_detail.get(r, {})}
                              for r, v in sorted(per_route.items(), key=lambda x: x[1])])

    q_main = s["quantity"]
    br = breaks or s.get("quantity_breaks") or default_breaks(q_main)
    br = sorted(set([q_main] + [int(b) for b in br if b]))
    def at_break(q):                                   # every break re-plans: more boxes can justify more ups
        if q == q_main:
            return _at_quantity(q, s, rc, geo, layout, board, route, src)
        d_ = {}
        p_, _r = choose_plan(s, rc, geo, board, q, detail=d_)
        _k, r_, src_, lay_ = p_
        return {**_at_quantity(q, s, rc, geo, lay_, board, r_, src_), "plan": {"route": r_, "ups": lay_["ups"], "board_source": src_,
                "layout": lay_, "route_options": [{"route": r, "label": ROUTE_LABEL[r], "landed_per_box": round(v, 2), **d_.get(r, {})}     # 13 Dec: for
                                                  for r, v in sorted(_r.items(), key=lambda x: x[1])]}}        # the debug working at this quantity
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
    lead_days = lead + (rc["commercial"]["lead"]["new_die"] if new_die else 0) + max(0, prod_days - 3) + _extra_pass_days(s, rc)
    fr = _terms(out, s, rc, sel, lead_days)
    out["explain"] = _explain(s, geo, layout, board, sel, rc, route, src, out["route_options"])
    if fr:                                             # the factory's zone rate replaces "freight at actuals"
        out["explain"] = [f"{fr['basis']}: ₹{fr['inr']:,} to this pincode." if x.startswith("Prices are ex-works")
                          else x for x in out["explain"]]
    out["sizing"] = sizing_line(s, rc, geo, layout)
    if geo.get("big_notes"):
        out["notes"] = list(out.get("notes") or []) + geo["big_notes"]
    out["rates_age_days"] = rates_age(rc)
    if out["rates_age_days"] is not None and out["rates_age_days"] > 30:
        out["explain"].append(f"Paper prices were set {out['rates_age_days']} days ago: the factory should refresh them.")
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
        if route == "corrugated" and base["print_method"] == "offset" and not offset_on_board(rc):     # full colour on plain board
            prints = rc["capability"]["print_methods"]
            sp["print_method"] = "digital" if "digital" in prints else "flexo"
        q = quote(sp, rc, breaks=[base["quantity"]])
        if q["can_make"]:
            out.append({"route": route, "material": mat, "backing": bk, "label": ROUTE_LABEL_BRAND[route],
                        "landed_per_box": q["selected"]["landed_per_box"], "per_box": q["selected"]["per_box"],
                        **({"design": q["spec"]["design"]} if twin else {})})
    return sorted(out, key=lambda w: w["landed_per_box"])[:k]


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
               "lamination": "lamination", "screen": "screen print"}


def complex_die(geo):
    """Cut-outs, perforation or dense rule (many small panels and locks) make a die complex."""
    dens = geo["rule_m"] / geo["blank_m2"] if geo.get("blank_m2") else 0
    return bool(geo.get("cutouts") or geo.get("slots") or geo.get("perf_m") or dens > COMPLEX_RULE_M2)


STAGE_LABEL = {"making": "making and QC", "board": "board", "flexo": "flexo", "offset": "offset", "digital": "digital print", "screen": "screen print",
               "punching": "punching", "finishing": "finishing", "gluing": "gluing"}


def stage_wastage(s, rc, geo, route, q):
    """[(stage label, % at q)] for the stages this job goes through: the board, its print method, punching on a die route,
    a finish, and gluing for a carton or a box with a glued or stitched joint. Each is the factory's own % at the order
    size (stage_<k>_by_qty, else its single stage_<k>_pct)."""
    w = (rc["materials"].get("wastage") or {})
    q = q or s.get("quantity") or 1
    keys = [] if _card(s) or route == "rigid" else ["board"]     # 15 Dec: a carton (or a rigid box) buys its sheets: there is no board-making stage
    pm = s.get("print_method")
    if _litho_inside(s):
        keys += ["offset", "flexo"]
    elif pm in ("flexo", "offset", "digital", "screen"):
        keys.append(pm)
    if route in ("die_cut", "rotary_die", "digital_cut", "rigid"):          # rigid: its wraps are die-cut
        keys.append("punching")
    if s.get("finish") and s["finish"] != "none":
        keys.append("finishing")
    if route == "rigid":
        keys.append("making")
    if _card(s) or (route != "rigid" and any(o in ("side_glue", "stitch", "tape_joint", "lock_bottom") for o in joint_ops_for(s))):
        keys.append("gluing")
    out = []
    for k in keys:
        single = w.get(f"stage_{k}_pct")
        single = single if _isnum(single) else DEFAULT_RATE_CARD["materials"]["wastage"][f"stage_{k}_pct"]
        out.append((STAGE_LABEL[k], _slab_value(w.get(f"stage_{k}_by_qty"), q, "pct", single)))
    return out


def wastage_plan(s, rc, geo, route, q=None):
    """Sheets lost to wastage: set-up sheets for each operation in the route (cutting, printing by colour,
    lamination) plus a running % by print method and die complexity. Old cards use their single flat %."""
    m = rc["materials"]
    w = m.get("wastage") or {}
    cw = (rc.get("carton") or {}).get("wastage") or {}
    if _card(s) and cw.get("mode") == "sheets":   # 15 Dec (D2): a carton counted in sheets: make-ready per colour and per process + running %
        pm, cols = s["print_method"], s["print_colours"]
        sides = 2 if s["print_sides"] == "both" and pm != "none" else 1
        parts = []
        if pm in ("offset", "screen") and _num(cw.get("offset_per_colour")):
            parts.append({"key": pm, "sheets": int(round(_num(cw["offset_per_colour"]) * cols * sides)), "colours": cols * sides})
        if s.get("finish") in LAMINATIONS + COATINGS and _num(cw.get("lamination")):
            parts.append({"key": "lamination", "sheets": int(_num(cw["lamination"]))})
        if route in ("die_cut", "rotary_die", "digital_cut") and _num(cw.get("die_cut")):
            parts.append({"key": route, "sheets": int(_num(cw["die_cut"]))})
        if joint_ops_for(s) and _num(cw.get("gluing")):
            parts.append({"key": "gluing", "sheets": int(_num(cw["gluing"]))})
        setup = sum(p_["sheets"] for p_ in parts)
        run = _num(cw.get("run_pct"))
        return {"mode": "dynamic", "setup_sheets": setup, "parts": parts, "run_pct": round(run, 2), "die": None,
                "text": f"Wastage: {setup} set-up sheets + {run:g}% running", "detail": ", ".join(f"{WASTE_LABEL.get(p_['key'], p_['key'])} {p_['sheets']}" for p_ in parts)}
    if s.get("route") == "rigid":                     # 15 Dec (PANEL_MATRIX 8.2): a rigid box reads its own Quick % (never the carton's)
        cw = (rc.get("rigid") or {}).get("wastage") or {}
    if (_card(s) or s.get("route") == "rigid") and cw.get("mode") != "sheets" and (_isnum(cw.get("cost_pct")) or cw.get("cost_by_qty")):
        # 15 Dec (mono v5): the carton's own Quick %; (8.4, O2) with its own ranges: one % alone stays flat, as before
        w = {**w, "mode": "cost", "cost_pct": cw["cost_pct"] if _isnum(cw.get("cost_pct")) else w.get("cost_pct"),
             "cost_by_qty": cw.get("cost_by_qty") or None,
             **({"cost_base": cw["cost_base"]} if cw.get("cost_base") in ("cost", "board") else {}),
             **({"job_sheets": cw["job_sheets"]} if _isnum(cw.get("job_sheets")) else {})}
    if w.get("mode") == "cost":                   # 13 Dec: no wastage sheets at all; the % is added to the cost at the end
        pct = w.get("cost_pct") if _isnum(w.get("cost_pct")) else DEFAULT_RATE_CARD["materials"]["wastage"]["cost_pct"]
        if q is not None:
            pct = _slab_value(w.get("cost_by_qty"), q, "pct", pct)          # by quantity (13 Dec); blank = the one %
        base = "board" if w.get("cost_base") == "board" else "cost"
        js = int(_num(w.get("job_sheets")))
        return {"mode": "cost", "setup_sheets": js, "parts": [], "run_pct": 0, "cost_pct": pct, "cost_base": base,
                "text": f"Wastage: {pct:g}% of the " + ("board cost" if base == "board" else "box cost") + (f" + {js} set-up sheets a job" if js else "")
                + ", added before margin", "detail": ""}
    if w.get("mode") == "stage":                  # 14 Dec: a % per stage this job goes through, summed, added to the cost like "cost"
        st = stage_wastage(s, rc, geo, route, q)
        pct = round(sum(p_ for _, p_ in st), 2)
        js = int(_num(w.get("job_sheets")))
        return {"mode": "cost", "setup_sheets": js, "parts": [], "run_pct": 0, "cost_pct": pct, "stages": st, "cost_base": "cost",
                "text": "Wastage: " + " + ".join(f"{lb} {p_:g}%" for lb, p_ in st) + f" = {pct:g}% of the box cost"
                + (f" + {js} set-up sheets a job" if js else "") + ", added before margin", "detail": ""}
    if w.get("mode") == "flat":
        pct = m["wastage_pct"]
        return {"mode": "flat", "setup_sheets": 0, "parts": [], "run_pct": pct, "text": f"Wastage: {pct:g}%",
                "detail": ""}
    ss, rp = w.get("setup_sheets") or {}, w.get("run_pct") or {}
    pm, cols = s["print_method"], s["print_colours"]
    sides = 2 if s["print_sides"] == "both" and pm != "none" else 1
    parts = [{"key": route, "sheets": ss.get(route, 0)}]
    lss = _num((rc.get("making") or {}).get("litholam_setup_sheets"))
    if s["print_method"] == "offset" and not _card(s) and s.get("route") != "rigid" and lss:
        parts.append({"key": "litholam", "sheets": int(lss)})                       # litho-lam set-up sheets
    if _litho_inside(s):                          # litho-lam: offset outside, 1-colour flexo on the inner liner
        parts.append({"key": "offset", "sheets": ss.get("offset_per_colour", 0) * cols, "colours": cols})
        parts.append({"key": "flexo", "sheets": ss.get("flexo_per_colour", 0), "colours": 1})
    elif pm in ("flexo", "offset", "screen"):
        parts.append({"key": pm, "sheets": ss.get(pm + "_per_colour", 0) * cols * sides, "colours": cols * sides})
    elif pm == "digital":
        parts.append({"key": "digital", "sheets": ss.get("digital", 0)})
    if s["finish"] in LAMINATIONS:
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
    if (m.get("wastage") or {}).get("mode") in ("flat", "cost", "stage"):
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


_CUT_SHEET_OPS = ("slot_crease", "die_cut", "rotary_die", "digital_cut", "cutter_creaser", "slotter", "creaser", "printer_slotter", "hole_punch")
# rate path -> what its quantity counts: "boxes", or "sheets" (the sheets the machine runs, where the rate is per 1,000 sheets)
QTY_RATE_PATHS = {
    **{f"operations.{k}.per_1000": "sheets" for k in _CUT_SHEET_OPS if k != "digital_cut"},
    "operations.digital_cut.per_sheet": "sheets",
    "printing.flexo_per_1000": "psheets", "printing.screen_per_1000": "psheets", "printing.offset_per_1000": "psheets",
    "operations.side_glue.per_box": "boxes", "operations.stitch.per_box": "boxes", "operations.tape_joint.per_box": "boxes",
    "operations.die_cut.setup": "boxes", "operations.die_cut.segregation_per_1000": "boxes",      # 13 Dec: punching make-ready and segregation by quantity
    "operations.lock_bottom.per_box": "boxes", "operations.hand_assembly.per_box": "boxes", "operations.strip.per_1000": "boxes",
    "carton.folder_gluer.per_1000": "boxes", "carton.folder_gluer.lock_per_1000": "boxes",
    **{f"finishing.{k}": "boxes" for k in ("gloss_lam_per_m2", "matte_lam_per_m2", "varnish_per_m2", "spot_uv_per_m2", "foil_per_1000",
                                          "cold_foil_per_1000", "emboss_per_1000", "deboss_per_1000",
                                          "metallic_ink_per_1000", "raised_uv_per_1000", "textured_per_1000")},
    "rigid.machine.per_shell": "boxes", "rigid.hand.corner_stay_per_shell": "boxes", "rigid.hand.board_cut_per_piece": "boxes",
    "rigid.hand.assembly_per_box": "boxes",
}
# the steps that can carry a minimum charge ("laminate" is the finishing machine key _finish_jobs uses)
MIN_STEPS = ("litholam", "slot_crease", "die_cut", "rotary_die", "digital_cut", "flexo", "offset", "screen", "folder_gluer", "rigid_machine",
             "laminate", "varnish", "spot_uv", "foil", "emboss", "metallic_ink", "carton_die_cut", "window_patch", "screen_card",
             "rigid_die_cut")


LAMINATIONS = ("gloss_lam", "matte_lam", "soft_touch", "thermal", "pet_lam")           # films: priced per m² of sheet, "laminate" step
COATINGS = ("varnish", "uv_varnish", "drip_off", "food_grade", "uv_matte")                             # coatings: varnish is the aqueous one
FINISH_LABEL = {"gloss_lam": "Gloss lamination", "matte_lam": "Matte lamination", "soft_touch": "Soft-touch lamination",
                "thermal": "Thermal lamination", "varnish": "Varnish", "uv_varnish": "UV varnish", "drip_off": "Drip-off UV",
                "food_grade": "Food-grade coating", "uv_matte": "UV matte coating", "pet_lam": "PET lamination"}
NEW_FINISHES = ("soft_touch", "thermal", "uv_varnish", "drip_off", "food_grade", "uv_matte", "pet_lam")           # not quotable until the factory gives the ₹/m²


def finish_missing_rate(s, rc):
    """A finish the factory ticked but has not priced is not quotable (Q6): returns its label, else None."""
    f = s.get("finish")
    if f in NEW_FINISHES and not _isnum(rc["finishing"].get(f + "_per_m2")):
        return FINISH_LABEL[f]
    return None


# rates a factory may give by order size (boxes) in Quotation: the machines and finishes priced per job, not the paper
BOX_RATE_ROOTS = ("printing.", "finishing.", "operations.", "carton.", "rigid.", "making.packing_per_box", "making.sheet_pasting")


def with_qty_rates(rc, q, sheets=None, psheets=None):
    """The rate card with each rate the factory tiered (rc["qty_rates"]) replaced by its tier at this quantity: boxes q,
    or the board sheets / press sheets the machine runs. No tiers = rc itself, so a card without them prices as before."""
    qr = rc.get("qty_rates")
    if not isinstance(qr, dict):
        qr = {}
    rb = rc.get("rates_by_qty")
    if not qr and not (isinstance(rb, dict) and rb):
        return rc
    out = dict(rc)
    for path, rows in qr.items():
        basis = QTY_RATE_PATHS.get(path)
        if not basis or not rows:
            continue
        n = {"boxes": q, "sheets": sheets, "psheets": psheets}[basis]
        node, parts = out, path.split(".")
        cur = rc
        for k in parts[:-1]:                                   # copy the dicts on the way down; the original card is never touched
            cur = (cur or {}).get(k)
        base = (cur or {}).get(parts[-1])
        if not _isnum(base) or n is None:
            continue
        val = _slab_value(rows, n, "rate", base)
        if val == base:
            continue
        for k in parts[:-1]:
            node[k] = dict(node.get(k) or {})
            node = node[k]
        node[parts[-1]] = val
    for key, rows in (rb.items() if isinstance(rb, dict) else ()):             # 14 Dec: any rate by order size in boxes
        path = key.replace("~", ".")
        if not isinstance(rows, list) or not rows or not path.startswith(BOX_RATE_ROOTS):
            continue
        parts = path.split(".")
        cur = rc
        for k in parts[:-1]:
            cur = (cur or {}).get(k)
        base = (cur or {}).get(parts[-1]) if isinstance(cur, dict) else None
        if not _isnum(base):
            continue
        val = _slab_value(rows, q, "value", base)
        if val == base:
            continue
        node = out
        for k in parts[:-1]:
            node[k] = dict(node.get(k) or {})
            node = node[k]
        node[parts[-1]] = val
    return out


CARTON_CORNERS = {"0730": 6, "0718": 4}           # 15 Dec (mono v5): designs glued at their corners on the folder-gluer (hexagon, glued-corner tray)


def packing_quick(mk, q):
    """19 Dec (PACKING_BY_QTY): the Quick packing ₹ a box at q: the ladder's row at or below q, else the single rate."""
    lad = mk.get("packing_by_qty")
    return _slab_value(lad if isinstance(lad, list) else None, q, "value", mk["packing_per_box"])


def carton_packing_cost(q, pk, quick):
    """15 Dec (mono v5): Packing in detail: labour a carton + shrink-wrap a bundle + a shipper carton, by the counts given.
    Nothing given = the Quick rate (quick ₹ a carton), so a saved card prices as before."""
    pk = pk if isinstance(pk, dict) else {}
    if not any(_isnum(pk.get(k)) for k in ("labour_per_box", "shrink_per_bundle", "shipper_inr")):
        return q * quick, None
    amt = q * _num(pk.get("labour_per_box"))
    parts = []
    if _num(pk.get("labour_per_box")):
        parts.append(f"labour ₹{_num(pk['labour_per_box']):g} a carton")
    if _num(pk.get("shrink_per_bundle")) and _num(pk.get("per_bundle")) > 0:
        b = math.ceil(q / pk["per_bundle"]); amt += b * pk["shrink_per_bundle"]; parts.append(f"{b:,} bundles shrink-wrapped")
    if _num(pk.get("shipper_inr")) and _num(pk.get("per_shipper")) > 0:
        b = math.ceil(q / pk["per_shipper"]); amt += b * pk["shipper_inr"]; parts.append(f"{b:,} shippers")
    return amt, ", ".join(parts)


def with_job_packing(raw, fields):
    """PACKING_PER_JOB P1 / P2: Quote a job's packing for this job (fields.packing_per_box: ₹ a box; fields.shipper: {inr, per}),
    kept on a copy of the card (making.job_packing); the factory's packing is never changed. Blank = the factory's (P3)."""
    if not isinstance(fields, dict):
        return raw
    jp = {}
    pb = fields.get("packing_per_box")
    if _isnum(pb) and 0 <= pb <= 10000:
        jp["per_box"] = float(pb)
    sh = fields.get("shipper")
    if isinstance(sh, dict) and _isnum(sh.get("inr")) and 0 <= sh["inr"] <= 100000 and _isnum(sh.get("per")) and 1 <= sh["per"] <= 1_000_000:
        jp["shipper_inr"], jp["per_shipper"] = float(sh["inr"]), int(sh["per"])
    if not jp:
        return raw
    out = copy.deepcopy(raw)
    out.setdefault("making", {})["job_packing"] = jp
    return out


def job_packing_cost(q, jp, amt, note, pk_used):
    """P1 / P2 / P4: the job's packing over the factory's. amt, note: the factory's packing for this order (0 when inside the conversion
    rate); pk_used: the factory's In detail packing when it priced on it (its shipper is replaced by the job's). No job packing: as given."""
    if not isinstance(jp, dict) or not jp:
        return amt, note
    parts = []
    if "per_box" in jp:
        amt = q * jp["per_box"]
        parts.append(f"₹{jp['per_box']:g} a box (this job)")
    elif "shipper_inr" in jp and isinstance(pk_used, dict) and _num(pk_used.get("shipper_inr")) and _num(pk_used.get("per_shipper")) > 0:
        amt -= math.ceil(q / pk_used["per_shipper"]) * pk_used["shipper_inr"]          # the factory's shipper, replaced by the job's
    if "shipper_inr" in jp:
        n = math.ceil(q / jp["per_shipper"])
        amt += n * jp["shipper_inr"]
        parts.append(f"{n:,} shippers at ₹{jp['shipper_inr']:g} (this job)")
    return amt, ", ".join(parts)


def _at_quantity(q, s, rc, geo, layout, board, route, src):
    m, mk, pr, fn, cm, ops = (rc["materials"], rc["making"], rc["printing"], rc["finishing"], rc["commercial"],
                              rc["operations"])
    ups, sheet_m2 = layout["ups"], layout["sheet_m2"]
    # 16 Dec (user): "Charge the leftover sheet" unticked in Quote a job: the board is paid only on what the blanks need (blanks,
    # gaps, trims, gripper), never the rest of a bought sheet, a reel's strip or a machine's minimum. Sheets and print are unchanged.
    no_left = s.get("leftover_charged") is False
    nm = need_m2(layout, geo) if no_left else None
    board_m2 = nm if nm and nm < sheet_m2 else sheet_m2
    if geo.get("split_pieces"):                       # C12: a box made in pieces takes that many blanks
        ups = ups / geo["split_pieces"]
    wp = wastage_plan(s, rc, geo, route, q)
    cmode = wp.get("mode") == "cost"                  # 13 Dec: one % of cost: trim, start-up, pasting and print wastage % are not used
    waste = wp["run_pct"] / 100
    sheets = math.ceil(q / ups * (1 + waste)) + wp["setup_sheets"]
    ws = {p_["key"]: p_["sheets"] for p_ in wp["parts"]}
    area = sheets * board_m2
    board_kg = area * board["kg_m2"]                  # board through the cutting machine, wastage included
    pw = None if cmode else m.get("print_wastage_pct")                   # print and finishing runs: their own running %, or the board's sheets
    if pw is None:
        psheets = sheets
    else:
        psheets = math.ceil(q / ups * (1 + pw / 100)) + sum(ws.get(k_, 0) for k_ in ("flexo", "offset", "digital", "lamination",
                                                                                    "screen"))
    parea = psheets * sheet_m2
    if geo.get("litho_seam"):                         # C12: each big sheet's top is printed as 2 press sheets
        psheets *= 2
    rc = with_qty_rates(rc, q, sheets, psheets)       # Q4: the factory's tiers on run rates, at this quantity
    rc = with_summary_rates(rc, q, _card(s))          # 13 Dec: summary rows by quantity (punching, die, joining, carton die-cutting)
    rc = with_carton_own(rc, s, q)                    # 15 Dec (mono v4): the carton's own finishing, effects, packing and stripping
    gic = glue_includes_cutting(s, rc, q)             # 15 Dec: the Gluing summary covers punching: cutting keeps only its die
    rc = with_glue_includes_cutting(rc, s, q)
    m, mk, pr, fn, cm, ops = rc["materials"], rc["making"], rc["printing"], rc["finishing"], rc["commercial"], rc["operations"]
    minimums = rc.get("step_minimums") or {}
    applied = set()

    def floor(key, setup, run):
        """Q4: a step's minimum charge (set-up + run at least ₹ a job). Blank or 0 = none. Raises the run, never lowers it."""
        mn = _num(minimums.get(key))
        if mn > 0 and setup + run < mn:
            applied.add(key)
            return mn - setup
        return run

    def mnote(key, note=""):
        return (note + " · " if note else "") + "minimum applied" if key in applied else note
    pm, cols = s["print_method"], s["print_colours"]
    sides = 2 if s["print_sides"] == "both" and pm != "none" else 1
    repeat = s["design_status"] == "repeat"
    carton = _card(s)
    by_weight = rc["method"] == "weight" and not carton
    routing, one_time = [], []
    box, printing, finish, feats, insert, other = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
    cost = {}                                         # cost split before margin: paper, corrugation, cutting, ...
    calc = {}                                         # 13 Dec: the working behind the board cost, for the debug formula

    def add(key, inr):
        cost[key] = cost.get(key, 0.0) + inr

    def op(name, machine, units, setup, run, note="", waste_key=None):
        speed, setup_h = SPEED[machine]
        if machine == "paster" and _num(mk.get("paster_sheets_hr")) > 0:
            speed = _num(mk["paster_sheets_hr"])            # the factory's own paster speed (lead time only)
        r = {"op": name, "machine": machine, "units": units, "setup_inr": round(setup),
             "run_inr": round(run), "hours": round(setup_h + units / speed, 2), "note": note,
             "run_rate": round(run / units, 4) if units else None}          # 13 Dec: ₹ per unit, for the debug formula
        if ws.get(waste_key):
            r["setup_sheets"] = ws[waste_key]
            r["note"] = (note + " · " if note else "") + f"{ws[waste_key]} set-up sheets"
        routing.append(r)

    held = match_die(s, rc, route) if route in ("die_cut", "rotary_die") else None
    if held and held.get("ups") and int(held["ups"]) != ups:          # the die is laid out for another sheet
        held = None                                   # (choose_plan lays the sheet out at the die's ups when it can)

    no_tools = rc["commercial"].get("charges_tools") is False      # 15 Dec (Factory matrix D3): plates and dies not charged, every type

    def tool(key, label, inr, existing=None):
        if no_tools and key in ("plates", "die", "insert_die"):
            one_time.append({"key": key, "label": label + " (not charged)", "inr": 0, "reused": False})
            return
        if existing:
            one_time.append({"key": key, "label": f"{label} (existing die {existing['id']}, not charged)", "inr": 0,
                             "reused": True, "existing": True, "die_id": existing["id"]})
            return
        one_time.append({"key": key, "label": label + (" (existing, not charged)" if repeat else ""),
                         "inr": 0 if repeat else round(inr), "reused": repeat})

    # board: made from paper reels, or bought as sheets
    md = rc.get("modes") or {}
    cb = rc.get("carton") or {}
    if carton:                        # carton board sheets, bought by the kg (wastage included)
        full_b = md.get("carton_board") != "simple"   # 15 Dec (mono v5): Board in detail adds sheeting and inward freight
        material = area * (board["inr_m2"] + (board["kg_m2"] * _num(cb.get("sheeting_per_kg")) if full_b else 0)) \
            * (1 + (_num(cb.get("board_freight_pct")) if full_b else 0) / 100)
        calc["board"] = {"kind": "carton", "area": area, "inr_m2": board["inr_m2"], "material": material, "kg_m2": board["kg_m2"],
                         "sheeting": _num(cb.get("sheeting_per_kg")) if full_b else 0, "freight_pct": _num(cb.get("board_freight_pct")) if full_b else 0}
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
        calc["board"] = {"kind": "sheets", "area": area, "inr_m2": sheet_board_rate(s, rc, board), "material": material}
        if s["route"] == "litholam":                  # the printed sheet (the brief's carton board) on bought board
            ts_ = next((l_ for l_ in board.get("layers") or [] if l_.get("role") == "Printed top sheet"), None)
            material += area * ts_["gsm"] / 1000 * ts_["per_kg"] if ts_ else 0
        box += material
        add("bought", material)
        op("Buy corrugated sheets", "corrugator", sheets, 0, material, board["label"])
    else:
        trim = layout["reel_factor"] if layout.get("reel_factor") and not no_left else (1 if cmode else 1 + m.get("trim_pct", 0) / 100)   # C2: the reel strip
        startup = startup_m2(rc, layout)              # corrugator start-up board, once per order (per-job wastage)
        area_r = area + startup
        lines = paste_lines(s, rc)                    # single facer: pasted layers (3-ply 1, 5-ply 2, 7-ply 3)
        if lines and not cmode and _num(m.get("pasting_waste_pct")):
            area_r *= 1 + _num(m["pasting_waste_pct"]) / 100           # misaligned / rejected pasted sheets
        material = area_r * board["inr_m2"] * trim
        starch = area_r * sum(l_["gsm"] / 1000 * l_["per_kg"] for l_ in board["layers"] if l_["role"] == "Starch") * trim
        corr = area_r * board["corr_kg_m2"] * corrugation_rate(mk, q) * trim
        calc["board"] = {"kind": "reels", "area": area, "startup": startup, "paste_pct": _num(m.get("pasting_waste_pct")) if lines and not cmode else 0,
                         "area_r": area_r, "trim": trim, "inr_m2": board["inr_m2"], "material": material, "starch": starch,
                         "corr_kg_m2": board["corr_kg_m2"], "corr_rate": corrugation_rate(mk, q), "corr": corr}
        fx_rate = flute_extra(mk, s)                  # 19 Dec (EFLUTE_EXTRA E2): on top of the corrugation ₹/kg
        fx = area_r * board["corr_kg_m2"] * fx_rate * trim
        calc["board"].update(fx_rate=fx_rate, fx=fx)
        box += material + corr + fx
        add("paper", material - starch)
        add("starch", starch)
        add("corrugation", corr)
        if fx:
            add("flute_extra", fx)
        op("Paper and corrugation", "corrugator", sheets, 0, material + corr + fx, board["label"]      # every rupee shows a line
           + (f" · start-up {_num(m.get('startup_m')):g} m" if startup else "")
           + (f" · {s['flute']} flute extra ₹{fx_rate:g}/kg" if fx else "")
           + (f" · ₹{corrugation_rate(mk, q):g}/kg at {q:,} boxes" if len(mk.get("corrugation_by_qty") or []) > 1 else ""))   # a ladder, not the one seeded rate
        if lines:                                     # single facer: each pasted layer is its own pass on the paster
            paste = area_r * lines * _num(mk.get("sheet_pasting_per_m2")) * trim
            box += paste
            add("sheet_pasting", paste)
            op("Paste board", "paster", sheets * lines, 0, paste, f"{lines} pasted layer{'s' if lines > 1 else ''}"
               + (f" · {_num(m.get('pasting_waste_pct')):g}% pasting waste" if _num(m.get("pasting_waste_pct")) else ""))
    if s["route"] == "litholam":                      # 16 Dec (M5): pasting onto flute, its own card on the Mono carton tab
        qp = _slab_value(mk.get("litholam_per_box_by_qty"), q, "value", None) if md.get("carton_flute_paste") == "simple" else None
        if qp is not None:                            # Quick: ₹ a carton, set-up and minimum inside
            lsetup, lrun, lnote = 0.0, q * qp, f"₹{qp:g} a carton"
        else:
            lsetup = _num(mk.get("litholam_setup"))
            lrun = floor("litholam", lsetup, litholam_paste(mk, area, sheets) - lsetup)
            lnote = "per press sheet" if mk.get("pasting_unit") == "sheet" else "per m² of board"
        box += lsetup + lrun
        add("pasting", lsetup + lrun)
        op("Paste onto flute", "litholam_hand" if rc["capability"].get("litholam_make") == "hand" else "litholam", sheets, lsetup, lrun, lnote, "litholam")

    # printing
    psum = _print_summary(rc, s, carton, pm, q)
    if psum is not None:                              # 13 Dec: the Printing summary: ₹ a sheet per colour; the minimum carries plates and make-ready
        prate, pmin = psum
        raw_run = psheets * cols * sides * prate
        run = max(raw_run, pmin)
        printing += run
        op("Print", pm, psheets * sides, 0, run, f"{cols} colour" + (f" · minimum ₹{pmin:,.0f} applied" if pmin and raw_run < pmin else ""), pm)
    elif pm == "flexo":
        print_area_cm2 = geo["net_m2"] * 1e4 * COVERAGE.get(s["coverage"], 0.3) * ups   # per sheet (Kasif, 12 Dec)
        fpass = psheets
        mr, f_how = makeready(pr["flexo_makeready"], pr.get("flexo_makeready_extra"), cols, sides)
        mr += _num(pr.get("flexo_pantone_setup")) if s.get("pantone") else 0
        run = floor("flexo", mr, max(fpass, _num(pr.get("flexo_min_sheets"))) * cols * sides * pr["flexo_per_1000"] / 1000)   # 8.3: billed at least
        printing += mr + run
        tool("plates", f"Flexo plates, {cols} colour{'s' if cols > 1 else ''}" + (" × 2 sides" if sides == 2 else ""),
             cols * sides * print_area_cm2 * pr["flexo_plate_per_cm2"])
        op("Flexo print", "flexo", fpass * sides, mr, run, mnote("flexo", f"{cols} colour"), "flexo")
        if f_how:
            routing[-1]["setup_how"] = f_how                        # E7: the set-up split shown in the working
    elif pm in ("offset", "screen", "digital"):
        inside = _litho_inside(s)                 # litho-lam inside print: the top sheet once, flexo on the inner liner
        direct = pm == "offset" and s["route"] == "corrugated"      # 13 Dec: offset straight on the board, its own rates (blank = the offset press's)
        pr_ = pr if not direct else {**pr, "offset_makeready": pr["board_offset_setup"] if _isnum(pr.get("board_offset_setup")) else pr["offset_makeready"],
                                     # E2: its own extra colour; blank = its own first; both blank = the offset press's two
                                     "offset_makeready_extra": (pr["board_offset_setup_extra"] if _isnum(pr.get("board_offset_setup_extra"))
                                                                else None if _isnum(pr.get("board_offset_setup")) else pr.get("offset_makeready_extra")),
                                     "offset_plate": pr["board_offset_plate"] if _isnum(pr.get("board_offset_plate")) else pr["offset_plate"],
                                     **({"offset_plate_unit": pr["board_offset_plate_unit"]} if pr.get("board_offset_plate_unit") in ("plate", "m2") else {}),
                                     **({"offset_extra_pass": pr["board_offset_extra_pass"]} if _isnum(pr.get("board_offset_extra_pass")) else {}),
                                     **({"pantone_setup": pr["board_offset_pantone_setup"]} if _isnum(pr.get("board_offset_pantone_setup")) else {}),
                                     **({"offset_per_1000": pr["board_offset_per_1000"], "offset_slabs": None} if _isnum(pr.get("board_offset_per_1000")) else {}),
                                     **({"offset_min_sheets": pr["board_offset_min_sheets"]} if _isnum(pr.get("board_offset_min_sheets")) else {})}
        pj = _print_job(pm, cols, 1 if inside else sides, psheets, parea, sheet_m2, pr_, card=carton or s["route"] == "litholam",     # 16 Dec (M6): Mono carton's rates
                        pantone=s.get("pantone"), units=rc["capability"].get("press_units"))
        if direct and s.get("coverage") == "full" and _num(pr.get("board_heavy_coverage_pct")):      # 15 Dec: heavy coverage on board offset
            pj["run"] *= 1 + _num(pr["board_heavy_coverage_pct"]) / 100
            pj["note"] = (pj["note"] + " · " if pj["note"] else "") + f"+{_num(pr['board_heavy_coverage_pct']):g}% heavy coverage"
        if carton and pm == "offset":                                         # 15 Dec (mono v5): heavy coverage, UV inks
            sur = (_num(pr.get("heavy_coverage_pct")) if s.get("coverage") == "full" else 0) \
                + (_num(pr.get("uv_offset_pct")) if "metallic_paper" in s["extras"] else 0)
            if sur:
                pj["run"] *= 1 + sur / 100
                pj["note"] = (pj["note"] + " · " if pj["note"] else "") + f"+{sur:g}% " + " and ".join(
                    x for x, on in (("heavy coverage", s.get("coverage") == "full" and _num(pr.get("heavy_coverage_pct"))),
                                    ("UV inks", "metallic_paper" in s["extras"] and _num(pr.get("uv_offset_pct")))) if on)
        if carton and _num(pr.get("proof_inr")):                              # a proof before the run, once a design
            tool("proof", "Proof", pr["proof_inr"])
        elif not carton and pm != "none" and _num(pr.get("corr_proof_inr")):  # 15 Dec: Corrugated's own proof
            tool("proof", "Proof", pr["corr_proof_inr"])
        if pm in ("offset", "screen"):
            mk_ = "screen_card" if pm == "screen" and carton and _isnum(minimums.get("screen_card")) else pm      # 15 Dec: the card's own screen minimum
            pj["run"] = floor(mk_, pj["setup"], pj["run"])
            pj["note"] = mnote(mk_, pj["note"])
        printing += pj["setup"] + pj["run"]
        if pj["plates"] is not None:
            tool("plates", pj["plate_label"], pj["plates"])
        wrate = pr.get("digital_card_white_per_m2") if carton and _isnum(pr.get("digital_card_white_per_m2")) else pr.get("digital_white_per_m2")
        if pm == "digital" and _num(wrate) and \
                (s.get("board_colour") != "white" if not carton else s.get("carton_board") == "kraft"):
            white = parea * _num(wrate) * sides          # white under colour on brown kraft (15 Dec: a carton's own rate first)
            printing += white
            op("White underlay", "digital", psheets * sides, 0, white, "white ink on kraft", None)
        if s["route"] == "litholam" and not carton:
            op(pj["label"] + " top sheet", pm, psheets * (1 if inside else sides), pj["setup"], pj["run"], pj["note"], pm)
            if pj.get("setup_how"):
                routing[-1]["setup_how"] = pj["setup_how"]          # E7
            if inside:
                print_area_cm2 = geo["net_m2"] * 1e4 * COVERAGE.get(s["coverage"], 0.3) * ups
                mr, run = pr["flexo_makeready"], max(psheets, _num(pr.get("flexo_min_sheets"))) * pr["flexo_per_1000"] / 1000
                printing += mr + run
                tool("plates", "Flexo plate, inside, 1 colour", print_area_cm2 * pr["flexo_plate_per_cm2"])
                op("Flexo print inside", "flexo", psheets, mr, run, "1 colour, inner liner", "flexo")
        else:
            op("Offset print on board" if direct else pj["label"], pm, psheets * sides, pj["setup"], pj["run"], pj["note"], pm)
            if pj.get("setup_how"):
                routing[-1]["setup_how"] = pj["setup_how"]          # E7

    # surface finish
    f = s["finish"]
    fw = None if cmode else m.get("finish_wastage_pct")                   # finishing: its own running %, or blank: the print sheets
    fsheets = psheets if fw is None else math.ceil(q / ups * (1 + fw / 100)) + ws.get("lamination", 0)
    farea = parea if fw is None else fsheets * sheet_m2
    lw = None if cmode else m.get("lamination_wastage_pct")               # lamination: its own running %, or blank: the finishing sheets
    lsheets = fsheets if lw is None else math.ceil(q / ups * (1 + lw / 100)) + ws.get("lamination", 0)
    larea = farea if lw is None else lsheets * sheet_m2
    jobs = _finish_jobs(s, fn, fsheets, farea, fsheets * ups, lsheets, larea)
    inline = _num(pr.get("inline_coat_per_1000")) if carton and pm == "offset" else 0     # 15 Dec: coating on the press (cartons)
    for it in jobs:                                   # and the lamination / coating set-up, a job, on every box type
        if it["machine"] == "varnish" and inline:
            it.update(label=it["label"] + " on the press (inline)", machine="offset", run=psheets * inline / 1000)
        elif it["machine"] in ("laminate", "varnish"):
            it["setup"] += _num(fn.get("lam_setup" if it["machine"] == "laminate" else "coat_setup"))
    for it in (_carton_foil_area(s, fn, fsheets * ups, jobs) if carton else jobs):
        it["run"] = floor(it["machine"], it["setup"], it["run"])
        finish += it["run"]
        if it["setup"]:                                # a set-up per job, not a tool kept for reorders
            finish += it["setup"]
        if it["tool"]:
            tool(*it["tool"])
        op(it["label"], it["machine"], it["units"], it["setup"], it["run"], "", it["waste_key"])
    if "metallic_paper" in s["extras"] and (rc.get("modes") or {}).get("metallic") != "simple" and not (carton and md.get("carton_board") == "simple"):      # metallic top paper: a premium per m² of sheet or per kg of it (15 Dec: "Not offered" on its summary: not priced)
        top_kg_m2 = (board["layers"][0]["gsm"] if board.get("layers") else 0) / 1000
        mp = parea * _num(fn.get("metallic_paper_premium")) * (top_kg_m2 if fn.get("metallic_paper_unit") == "kg" else 1)
        finish += mp
        op("Metallic paper", "sheeter", psheets, 0, mp)

    # cutting: the chosen route
    rule_in = {k: geo[k + "_m"] * INCH for k in ("cut", "crease", "perf")}
    o = ops[route]
    basis = o.get("basis")                             # per sheets or per kg; None (saved before the choice) = both
    per_kg = 0 if basis == "sheets" or carton else board_kg * (o.get("per_kg") or 0)     # 15 Dec: cartons run per sheet, never per kg
    cut_sheets = 0 if basis == "kg" else sheets                  # sheets the per-sheet rate charges
    if route == "slot_crease" and slot_lines(ops) != [["slot_crease"]]:
        # C8: the factory's own machines, pass by pass; the cheapest line it ticked at this quantity
        line = min(slot_lines(ops), key=lambda ln: sum(sum(_pass_cost(ops[k], sheets, board_kg)) for k in ln))
        run = 0.0
        costs = [_pass_cost(ops[k], sheets, board_kg) for k in line]
        short = floor("slot_crease", sum(c[0] for c in costs), sum(c[1] for c in costs)) - sum(c[1] for c in costs)   # a minimum for the whole line
        for i, k in enumerate(line):
            su, rn = costs[i]
            rn += short if i == 0 else 0
            run += su + rn
            op(SLOT_PASS[k][0], SLOT_PASS[k][1], sheets, su, rn, mnote("slot_crease") if i == 0 else "", route if i == 0 else None)
    elif route == "slot_crease":                       # per corrugator sheet (Kasif, 12 Dec)
        run = o["setup"] + floor("slot_crease", o["setup"], cut_sheets * o["per_1000"] / 1000 + per_kg)
        op("Slot and crease", "slotter", sheets, o["setup"], run - o["setup"], mnote("slot_crease"), route)
    elif route == "die_cut":
        die = o["die_base"] + ups * (rule_in["cut"] * o["cut_per_inch"] + rule_in["crease"] * o["crease_per_inch"]
                                     + rule_in["perf"] * o["perf_per_inch"])
        cd = (rc.get("carton") or {}).get("die") if carton else None      # the carton line's own die rates, if set
        if isinstance(cd, dict) and (cd.get("base") is not None or cd.get("rule_per_inch") is not None):
            rule = (ups * sum(rule_in.values()) * _num(cd["rule_per_inch"]) if cd.get("rule_per_inch") is not None
                    else die - o["die_base"])
            die = (_num(cd["base"]) if cd.get("base") is not None else o["die_base"]) + rule
        tool("die", f"Cutting die, {sum(rule_in.values()) * ups:,.0f} in of rule", die, held)
        run = o["setup"] + floor("die_cut", o["setup"], cut_sheets * o["per_1000"] / 1000 + per_kg)
        op("Die-cut and crease", "diecut", sheets, o["setup"], run - o["setup"], mnote("die_cut", f"{ups} up"), route)
        seg = q * _num(o.get("segregation_per_1000")) / 1000          # 13 Dec: punching = make-ready + punching run + segregation
        if seg:
            run += seg
            op("Segregation (separating punched boxes)", "diecut", q, 0, seg, "", route)
    elif route == "rotary_die":
        die = o["die_base"] + ups * sum(rule_in.values()) * o["rule_per_inch"]
        tool("die", f"Rotary die, {sum(rule_in.values()) * ups:,.0f} in of rule", die, held)
        run = o["setup"] + floor("rotary_die", o["setup"], cut_sheets * o["per_1000"] / 1000 + per_kg)
        op("Rotary die-cut", "rotary", sheets, o["setup"], run - o["setup"], mnote("rotary_die", f"{ups} up"), route)
    else:                                                        # digital cutting table, no die
        run = o["setup"] + floor("digital_cut", o["setup"], cut_sheets * o["per_sheet"] + per_kg)
        op("Digital cutting", "plotter", sheets, o["setup"], run - o["setup"], mnote("digital_cut", "no die"), route)
    if route == "slot_crease" and geo["cutouts"] and hole_pass(s, rc, geo):
        hp = ops["hole_punch"]                       # C8: handle / vent holes punched after slotting, a small die
        su, rn = _pass_cost(hp, sheets, board_kg)
        run += su + rn
        holes = " and ".join(x for x, f in (("handle holes", "handle_holes"), ("vent holes", "vents"))
                             if f in s["features"])
        tool("hole_die", f"Small punching die, {holes}", _num(hp.get("die")), None)
        op("Punch " + holes, "diecut", sheets, su, rn, "small die", None)
    if not by_weight:
        box += run
        add("cutting", run)
    if carton and (designs.get(s.get("design")) or {}).get("carton_family") == "c_hanger" and _num((rc.get("carton") or {}).get("hang_tab_per_1000")):
        hx = q * _num(rc["carton"]["hang_tab_per_1000"]) / 1000      # 15 Dec: the hang-tab hole in a separate punching pass (blank: the die cuts it)
        box += hx
        add("cutting", hx)
        op("Hang-tab hole punching", "diecut", q, 0, hx, "a separate pass")
    if gic:                                           # the rows keep their hours; their cost is inside the gluing rate
        for r_ in routing:
            if r_["machine"] in ("diecut", "rotary", "plotter", "strip"):
                r_["note"] = (r_["note"] + " · " if r_["note"] else "") + "inside your pasting rate"

    # joints
    joint_ops = [j for j in joint_ops_for(s) if ops[j]["offered"]]
    grate = _slab_value((rc.get("carton") or {}).get("glue_per_box_by_qty"), q, "value", None) if carton and (rc.get("modes") or {}).get("carton_glue") == "simple" else None
    if carton and joint_ops_for(s) and grate is not None:      # 13 Dec (P5): the Gluing summary: one ₹ a box
        pieces = max(1, int(geo.get("pieces") or 1))
        jc = q * pieces * grate
        box += jc
        add("joining", jc)
        op("Punching + pasting" if gic else "Gluing", "folder_gluer", q * pieces, 0, jc, "your rate a carton, punching included" if gic else "your rate a box")
        joint_ops = []
    elif carton and joint_ops_for(s):                  # the carton line's folder-gluer: set-up + run (+ crash-lock bottom)
        fg = (rc.get("carton") or {}).get("folder_gluer") or {}
        lock = "lock_bottom" in joint_ops_for(s)
        pieces = max(1, int(geo.get("pieces") or 1))
        jc = (fg.get("setup") or 0) + q * pieces * ((fg.get("per_1000") or 0) + (fg.get("lock_per_1000") or 0 if lock else 0)) / 1000
        jc = (fg.get("setup") or 0) + floor("folder_gluer", fg.get("setup") or 0, jc - (fg.get("setup") or 0))
        corners = CARTON_CORNERS.get(s.get("design"))         # 15 Dec (mono v5): corner gluing, on Gluing in detail
        gx = q * pieces * _num(fg.get(f"corner{corners}_per_1000")) / 1000 if corners else 0.0
        if gx:
            box += gx
            add("joining", gx)
            op(f"{corners}-corner gluing", "folder_gluer", q, 0, gx)
        hand = (rc.get("carton") or {}).get("hand_glue_per_box")
        hp = (rc.get("carton") or {}).get("hand_paste")                # D4: hand pasting is a machine tick; None = when a rate is given (as before)
        hc = q * pieces * _num(hand) if hand is not None and not lock and hp is not False else None    # crash-lock: always the machine
        if hc is not None and (outside_folder_gluer(geo, rc) or fg.get("offered") is False):   # a blank the folder-gluer can't run (or no folder-gluer): by hand
            jc = hc + 1                                # (so the hand rate wins below)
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
        jpb = {k: (stitch_labour(rc, geo) + stitch_wire(s, rc, geo)["inr"]) if k == "stitch" else ops[k]["per_box"] for k in joint_ops}   # U1
        j = min(joint_ops, key=lambda k: jpb[k])
        jc = q * jpb[j] * (1 if j == "lock_bottom" else geo["joints"])
        if not by_weight:
            box += jc
            add("joining", jc)
        sw = stitch_wire(s, rc, geo) if j == "stitch" else None
        op(OP_LABEL[j], {"side_glue": "glue", "stitch": "stitch", "tape_joint": "tape", "lock_bottom": "lockbottom"}[j],
           q, 0, jc, f"{sw['pins']} {STITCH_WIRES[sw['wire']].lower()}s a joint" if sw and sw["wire"]
           else f"{sw['pins']} pins a joint" if sw and (ops["stitch"].get("unit") or "joint") == "pin" else "")
    if not by_weight:
        inside = not carton and mk.get("conversion_includes_packing") is True and mk.get("conversion_mode") == "constant" \
            and src != "sheets"                           # 20 Dec (audit): the one rate never prices bought sheets, so neither does packing inside it
        detail_pk = not inside and md.get("carton_packing" if carton else "corr_packing") != "simple"
        pk_amt, pk_note = (0.0, None) if inside else carton_packing_cost(q, (cb if carton else mk).get("packing"), packing_quick(mk, q)) \
            if detail_pk else (q * packing_quick(mk, q), None)   # 15 Dec: Packing Q/F on every type
        calc["packing_factory"] = round(pk_amt / q, 2) if q else 0.0                         # P1: the grey value in Quote a job
        pk_amt, pk_note = job_packing_cost(q, mk.get("job_packing"), pk_amt, pk_note,          # 19 Dec (PACKING_PER_JOB): this job's
                                           (cb if carton else mk).get("packing") if detail_pk else None)
        box += pk_amt
        add("packing", pk_amt)
        if pk_amt:
            op("Pack", "fitting", q, 0, pk_amt, pk_note or "")
    add("print", printing)
    add("finishing", finish)

    # cut-outs and windows
    so_ = (rc.get("carton") or {}).get("strip_offered") if carton else None
    strips = so_ if isinstance(so_, bool) else bool(ops["strip"]["offered"])
    holes = geo["cutouts"] + ((geo.get("slots") or 0) if strips else 0)   # 24 Dec: lock slots never need the tick; a factory that strips keeps its charge
    if holes:
        st = q * holes * ops["strip"]["per_1000"] / 1000
        if s.get("features"):
            feats += st
        else:                                       # the design's own die-cut waste, not a cut-out the brand asked
            box += st                               # for: part of the box, never "Cut-outs and window" (QA 12)
            add("cutting", st)                      # a cost-split key: an unknown one fell into the margin row
        op("Strip cut-outs", "strip", sheets, 0, st, f"{holes} a box")
    if geo["window_m2"]:
        wsu = _num(ops["window_patch"].get("setup"))                  # 15 Dec: setting up the window patcher, once a job
        w = q * (ops["window_patch"]["per_box"] + geo["window_m2"] * ops["window_patch"]["film_per_m2"]) + wsu
        w = wsu + floor("window_patch", wsu, w - wsu)               # 15 Dec (mono v5): a minimum for the window patcher
        feats += w
        op("Window patching", "window", q, wsu, w - wsu)

    # inserts
    if s["insert"] != "none":
        L, W, H = sorted(s["inner_dims"][:2], reverse=True) + [s["inner_dims"][2]]
        n = max(1, int(s.get("items_per_box") or 1))
        kind = s["insert"]
        brate = bought_insert_rate(rc, kind, "card" if carton else None)
        if brate is not None:                              # T8: a bought-in insert at the factory's own price, plus fitting it
            rate_, unit_ = brate
            ins = q * (rate_ if unit_ == "piece" else L * W / 1e6 * rate_) + q * ops["hand_assembly"]["per_box"]
            insert += ins
            op("Fit bought " + INSERT_BOUGHT[kind].lower() + " inserts", "partition", q, 0, ins)
        else:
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
                ins_m2 = (board["corr_inr_m2"] + board["corr_kg_m2"] * corrugation_rate(mk, q)) * (1 + m.get("trim_pct", 0) / 100)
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
        if not isinstance(c, dict) or c.get("basis") not in units or c.get("applies") not in (None, "all", "carton" if carton else "corrugated"):   # 15 Dec: "applies to"
            continue
        amt = float(c.get("inr") or 0) * units[c["basis"]]
        if amt:
            other += amt
            other_rows.append({"key": "other", "label": str(c.get("name") or "Other").strip()[:40] or "Other", "inr": amt})

    # 13 Dec: constant conversion. The factory gives one ₹/kg for corrugation and every machine (slotting, creasing, cutting,
    # joining); it replaces those pieces. Board made from reels only; dies and plates stay one-time.
    crate, crow = None, None
    if not carton and not by_weight and src != "sheets" and mk.get("conversion_mode") == "constant":      # board made here from reels
        crate, crow = conversion_rate(mk, q, s, route)          # by quantity (13 Dec); by job type (19 Dec, CONVERSION_BY_JOB)
        if _isnum(crate):
            calc["conv_rate"], calc["conv_row"] = crate, crow
    if _isnum(crate):
        # "Punching is inside conversion" unticked: a die route's cutting is priced on its own (the Punching summary or detail)
        keep = ("cutting",) if route in ("die_cut", "rotary_die", "digital_cut") and mk.get("conversion_includes_cutting") is False else ()
        keep_join = mk.get("conversion_includes_joining") is False               # 14 Dec: joining priced on its own
        if keep_join:
            keep = keep + ("joining",)
        corr_amt = cost.get("corrugation", 0.0)
        pieces = sum(cost.pop(k, 0.0) for k in CONV_PIECES if k not in keep)
        conv = board_kg * crate
        fx_old = cost.pop("flute_extra", 0.0)        # EFLUTE_EXTRA E2: on top of the one rate, per kg of board, as the rate is
        fx_rate = 0.0 if crow == "mailer" else flute_extra(mk, s)     # C3: a mailer rate already holds its E-flute cost
        fx = board_kg * fx_rate
        if isinstance(calc.get("board"), dict):
            calc["board"]["fx_rate"] = fx_rate
        box += conv - pieces + fx - fx_old
        add("conversion", conv)
        if fx:
            add("flute_extra", fx)
        corr_amt += fx_old
        # the machine rows this rate replaces keep their hours but carry no cost of their own (the step list must add up)
        inside = {"paster", "slotter", "cutter_creaser", "creaser", "printer_slotter", "glue", "stitch", "tape", "lockbottom", "hand_glue"}
        if keep_join:
            inside -= {"glue", "stitch", "tape", "lockbottom", "hand_glue"}
        if not keep:
            inside |= {"diecut", "rotary", "plotter", "strip"}
        for r_ in routing:
            if r_["machine"] in inside and (r_["setup_inr"] or r_["run_inr"]):
                r_.update(setup_inr=0, run_inr=0, run_rate=None, note=(r_["note"] + " · " if r_["note"] else "") + "inside your conversion rate")
            elif r_["op"] == "Paper and corrugation":
                if fx_old:                            # 22 Dec (live check No. 7): the flute extra moved to the conversion row (or, on a mailer, dropped)
                    r_["note"] = r_["note"].replace(f" · {s['flute']} flute extra ₹{flute_extra(mk, s):g}/kg", "")
                r_["run_inr"] = round(r_["run_inr"] - corr_amt)
                r_["run_rate"] = round(r_["run_inr"] / r_["units"], 4) if r_["units"] else None
                r_["note"] = (r_["note"] + " · " if r_["note"] else "") + "corrugation is inside your conversion rate"
        op("Conversion (your one rate)", "corrugator", sheets, 0, conv + fx, f"₹{crate:g}/kg" + (f" ({CONV_ROWS[crow][1]})" if crow else "")
           + f" × {board_kg:,.0f} kg of board; replaces corrugation"
           + (" and the machine pieces" if not keep else " (punching priced on its own)")
           + (f" · {s['flute']} flute extra ₹{fx_rate:g}/kg" if fx else ""))

    # 13 Dec: wastage as one % of the box cost (board, conversion, print, finish, cut-outs, insert), after every cost and before margin.
    # A price by weight already holds its own allowance.
    board_cost = sum(cost.get(k_, 0.0) for k_ in ("carton_board", "paper", "starch", "bought"))      # the board, wastage not yet added
    wastage_post, wamt, net_rm = [], 0.0, board_cost
    if cmode and not by_weight:
        wamt, wastage_post, net_rm = _cost_wastage(wp, m, cm, board_cost, box + printing + finish + feats + insert,
                                                   board_kg, wp["setup_sheets"] * sheet_m2 * board["kg_m2"], routing, add)
        if not wastage_post:
            box += wamt
    if not by_weight:
        other += _credit_interest(cm, net_rm, other_rows)

    # economics
    lines, per_box, split, one_time_total = _economics(q, s, rc, [
        ("box", "Box (board, cutting, joining)", box), ("printing", "Printing", printing),
        ("finish", "Lamination and finish", finish), ("features", "Cut-outs and window", feats),
        ("insert", "Insert", insert), ("other", "Other charges", other)], cost, other_rows, one_time, post=wastage_post)
    if gic:
        for r_ in split:
            if r_["key"] == "joining":
                r_["label"] = "Punching + pasting"
    weight_box = geo["net_m2"] * board["kg_m2"]
    if routing:
        routing[0]["note"] = (routing[0]["note"] + " · " if routing[0]["note"] else "") + wp["text"]
    return {
        "qty": q, "sheets": sheets, "lines": lines, "per_box": per_box, "cost_split": split,
        **({"print_sheets": psheets} if psheets != sheets and (printing or finish) else {}),
        "order_value": round(per_box * q), "one_time": one_time, "one_time_total": round(one_time_total),
        "landed_per_box": round(per_box + one_time_total / q, 2),
        "weight_kg_box": round(weight_box, 3), "weight_kg_total": round(weight_box * q, 1),
        "routing": routing, "machine_hours": round(sum(r["hours"] for r in routing), 1),
        "wastage": {**wp, "net_sheets": math.ceil(q / ups)},
        "die_reuse": {"id": held["id"], "design": held.get("design"), "ups": held.get("ups")} if held else None,
        "calc": {**calc, "board_kg": board_kg, "area": area, "psheets": psheets, "ups": ups},
    }


def _cost_wastage(wp, m, cm, board_cost, full_cost, board_kg, setup_kg, routing, add):
    """13 Dec / 15 Dec: wastage as one % (cost or stage mode), added after every cost and before margin, shared by every route.
    The % is on the board (cost_base "board", a manufacturer's way) or on the whole cost; waste board sold back (the % of board_kg plus
    the set-up sheets' setup_kg) is netted inside it. Returns (amount, post lines for margin_on basic, net material for credit interest)."""
    on_board = wp.get("cost_base") == "board"
    wbase = board_cost if on_board else full_cost
    wamt = wbase * wp["cost_pct"] / 100
    scrap = 0.0
    sp_, rec_ = _num(m.get("scrap_per_kg")), _num(m.get("scrap_recovery_pct"))
    if sp_ and rec_:
        waste_kg = board_kg * wp["cost_pct"] / 100 + setup_kg
        scrap = waste_kg * sp_ * min(rec_, 100) / 100
    net_rm = board_cost + board_cost * wp["cost_pct"] / 100 - scrap
    wamt -= scrap
    post = []
    if wamt:
        if cm.get("margin_on") == "basic":             # wastage and margin both on the cost before wastage: basic × (1 + margin% + wastage%)
            post = [("wastage", "Wastage", wamt)]
        add("wastage", wamt)
        routing.append({"op": f"Wastage ({wp['cost_pct']:g}% of {'board' if on_board else 'cost'}" + (", less scrap sold" if scrap else "") + ")",
                        "machine": "overhead", "units": 0, "setup_inr": 0, "run_inr": round(wamt),
                        "hours": 0, "note": "", "run_rate": None, "base": wbase, "wastage_pct": wp["cost_pct"]})
    return wamt, post, net_rm


def _credit_interest(cm, net_rm, other_rows):
    """15 Dec: interest on the credit the factory gives: the material it pays for until the customer pays. A cost line before margin."""
    cd_, ip_ = _num(cm.get("credit_days")), _num(cm.get("interest_pct_year"))
    if cd_ > 0 and ip_ > 0 and net_rm > 0:
        ic = net_rm * ip_ / 100 / 365 * cd_
        other_rows.append({"key": "other", "label": "Interest on credit", "inr": ic})
        return ic
    return 0.0


def _economics(q, s, rc, amounts, cost, other_rows, one_time, post=()):
    """Margin, calibration and repeat discount on each cost line, the minimum-job top-up and tooling (separate lines
    or spread), then the cost split. amounts: [(line key, label, ₹ before margin)]. Marks spread tooling `included`
    in one_time. Returns (lines, per_box, cost split, one-time total). Shared by every route."""
    cm, mk = rc["commercial"], rc["making"]
    margin = 1 + margin_for_type(rc, s, q) / 100        # 15 Dec (8.4): the box type's own margin, calibration and minimum job, else the shared
    calib = calib_factor(rc, box_type(s))
    disc = 1 - (cm.get("repeat_discount_pct", 0) / 100 if REPEAT_DISCOUNT_ON and s["design_status"] == "repeat" else 0)
    k = margin * calib * disc
    lines = [{"key": key, "label": label, "per_box": inr * k / q} for key, label, inr in amounts]
    lines += [{"key": key, "label": label, "per_box": inr * calib * disc / q} for key, label, inr in post]    # not scaled by margin (13 Dec)
    lines = [l for l in lines if l["per_box"] > 0.0005]
    per_box = sum(l["per_box"] for l in lines)
    # 17 Dec (user): no minimum-job top-up. An order below the minimum job value is priced as it is; Quote a job says so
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


def paste_lines(s, rc):
    """Pasted layers on a single-facer plant (capability.board_make): 3-ply 1, 5-ply 2, 7-ply 3, 9-ply 4; a litho-lam
    box pastes one fewer (its top sheet is the litho-lam pasting). 0 on a corrugator line or bought sheets."""
    if (rc.get("capability") or {}).get("board_make") != "single_facer" or s.get("route") in ("card", "rigid"):
        return 0
    n = {3: 1, 5: 2, 7: 3, 9: 4}.get(int(s.get("ply") or 3), 1)
    return max(0, n - (1 if s.get("route") == "litholam" else 0))      # 16 Dec: on flute only (offset on board has no extra sheet)


def litholam_paste(mk, area, sheets):
    """Litho-lam pasting: ₹/m² of board (today) or ₹ per press sheet (making.pasting_unit), plus a set-up per job."""
    run = sheets * mk["pasting_per_m2"] if mk.get("pasting_unit") == "sheet" else area * mk["pasting_per_m2"]
    return run + _num(mk.get("litholam_setup"))


def _litho_inside(s):
    """Inside print on a litho-lam box (offset top sheet on flute, both sides): the inside is the flute's kraft inner
    liner, printed 1-colour flexo (founder's correction, 12 Dec 2026; was offset twice on the top sheet)."""
    return s.get("print_method") == "offset" and s.get("print_sides") == "both" and s.get("route") == "litholam"


def offset_run(pr, psheets):
    """Sheets × ₹ per 1,000 sheets (one colour, one side): the flat offset_per_1000, or with printing.offset_slabs the
    slab the job falls in (NEO M5: 1,000 / 3,000 / 5,000 sheets); the 1,000 slab bills at least 1,000 sheets."""
    sl = pr.get("offset_slabs") if isinstance(pr.get("offset_slabs"), dict) else {}
    key = "1000" if psheets <= 1000 else "3000" if psheets <= 3000 else "5000"
    rate = sl.get(key) if _isnum(sl.get(key)) else pr["offset_per_1000"]
    return (max(psheets, 1000) if key == "1000" and _isnum(sl.get("1000")) else psheets) * rate


def _extra_pass_days(s, rc):
    """One more working day for each extra offset press pass (colours beyond the press's units)."""
    if s.get("print_method") != "offset":
        return 0
    return press_passes(s.get("print_colours") or 0, rc["capability"].get("press_units")) - 1


def press_passes(cols, units):
    """Times a sheet goes through an offset press: colours ÷ the press's colour units, rounded up (1 when units is blank)."""
    return math.ceil(cols / units) if _isnum(units) and units > 0 and cols > units else 1


def makeready(first, extra, cols, sides=1):
    """MAKEREADY_EXTRA_COLOUR_MATRIX X1/X2: set-up = (first colour + each extra colour × (colours − 1)) for each side printed.
    A blank extra rate is the first colour's, so a card saved before prices as it did. Returns (₹, how) where how is the split, or None."""
    first = _num(first)
    ex = _num(extra) if _isnum(extra) else first
    cols, sides = max(1, int(cols or 1)), max(1, int(sides or 1))
    total = sides * (first + (cols - 1) * ex)
    how = (f"₹{first:,.0f} first + {cols - 1} × ₹{ex:,.0f}" + (f", × {sides} sides" if sides > 1 else "")) if cols > 1 and ex != first else None
    return total, how


def _print_job(pm, cols, sides, psheets, parea, sheet_m2, pr, card=False, pantone=False, units=None):
    """Offset, screen or digital print on psheets press sheets (parea m²): set-up, run and plates (offset only;
    None otherwise). Shared by every route that prints sheets (litho-lam, card, the rigid wrap). Flexo stays in
    _at_quantity: its plates are sized from the box's own print area."""
    if pm == "offset":
        per_m2 = pr.get("offset_plate_unit") == "m2"         # ₹ per m² of press sheet: a plate is the sheet's size
        passes = press_passes(cols, units)                    # more colours than the press has units: a second pass
        extra = (_num(pr.get("pantone_setup")) if pantone else 0) + (passes - 1) * _num(pr.get("offset_extra_pass"))
        mr_, how_ = makeready(pr["offset_makeready"], pr.get("offset_makeready_extra"), cols, sides)
        return {"label": "Offset print", "setup": mr_ + extra, "setup_how": how_,
                "run": offset_run(pr, max(psheets, _num(pr.get("offset_min_sheets")))) * cols * sides / 1000,     # 15 Dec (8.3): billed at least
                "note": f"{cols} colour" + (f", {passes} passes" if passes > 1 else "")
                        + (f", billed as {_num(pr['offset_min_sheets']):,.0f} sheets" if psheets < _num(pr.get("offset_min_sheets")) else ""),
                "plates": cols * sides * pr["offset_plate"] * (sheet_m2 if per_m2 else 1),
                "plate_label": f"Offset plates, {cols} colour{'s' if cols > 1 else ''}" + (" × 2 sides" if sides == 2 else "")}
    if pm == "screen":                                 # set-up per colour (screens and ink), run per 1,000 impressions
        su = pr.get("screen_card_setup") if card and _isnum(pr.get("screen_card_setup")) else pr.get("screen_setup")           # 15 Dec: a card carton's or
        rn = pr.get("screen_card_per_1000") if card and _isnum(pr.get("screen_card_per_1000")) else pr.get("screen_per_1000")   # rigid wrap's own screen rates
        ms = pr.get("screen_card_min_sheets") if card and _isnum(pr.get("screen_card_min_sheets")) else pr.get("screen_min_sheets")   # 8.3
        return {"label": "Screen print", "setup": cols * sides * _num(su),
                "run": max(psheets, _num(ms)) * cols * sides * _num(rn) / 1000,
                "note": f"{cols} colour" + (f", billed as {_num(ms):,.0f} sheets" if psheets < _num(ms) else ""),
                "plates": None, "plate_label": None}
    if card and _isnum(pr.get("_digital_sheet")):       # 15 Dec: the Digital Quick form: ₹ a printed sheet (a side)
        return {"label": "Digital print", "setup": 0, "run": psheets * pr["_digital_sheet"] * sides, "note": "your rate a sheet", "plates": None, "plate_label": None}
    rate, setup = pr["digital_per_m2"], pr["digital_setup"]
    if card:                                           # card cartons and rigid wraps: the card digital rate, if set
        rate = rate if pr.get("digital_card_per_m2") is None else pr["digital_card_per_m2"]
        setup = setup if pr.get("digital_card_setup") is None else pr["digital_card_setup"]
    return {"label": "Digital print", "setup": setup, "run": parea * rate * sides,
            "note": "no plates", "plates": None, "plate_label": None}


def lam_rate_m2(fn, finish):
    """Lamination rate per m² of sheet, from the card's rate in its unit (per sq inch or per m²)."""
    r = _num(fn.get(finish + "_per_m2"))
    return _unit_to_m2(r, fn.get("lam_unit", "m2"))


def _unit_to_m2(rate, unit):
    """A finishing rate in its unit (per m², per sq in or per 100 sq in of sheet) as ₹ per m²."""
    return (rate * SQIN_PER_M2 if unit == "sqin" else rate * SQIN_PER_M2 / 100 if unit == "sqin100"
            else rate * SQFT_PER_M2 if unit == "sqft" else rate)


def coat_rate_m2(fn, finish):
    """A coating's rate (varnish, UV, drip-off, ...) per m² of sheet, from the card's rate in its coat_unit."""
    return _unit_to_m2(_num(fn.get(finish + "_per_m2")), fn.get("coat_unit", "m2"))


def _finish_jobs(s, fn, psheets, parea, impressions, lsheets, larea):
    """Lamination or varnish, spot UV, foil and the finishing techniques of a spec, on psheets press sheets (parea m²);
    lamination on lsheets (larea m²); per-1,000 runs on `impressions` (boxes through the machine). Each item:
    {label, machine, units, setup (₹ per job, charged), run, tool (key, label, ₹) or None, waste_key}."""
    out, f = [], s["finish"]

    def job(label, machine, units, run, setup=0, tool=None, waste_key=None):
        out.append({"label": label, "machine": machine, "units": units, "setup": setup, "run": run, "tool": tool,
                    "waste_key": waste_key})
    if f in LAMINATIONS:
        two = 2 if s.get("lam_sides") == "both" and s.get("route") == "card" else 1      # 20 Dec (QUOTE_GAPS C1): a carton laminated both sides, twice
        job(FINISH_LABEL[f] + (", both sides" if two == 2 else ""), "laminate", lsheets * two, larea * two * lam_rate_m2(fn, f), waste_key="lamination")
    elif f in COATINGS:
        job(FINISH_LABEL[f], "varnish", psheets, parea * coat_rate_m2(fn, f))
    if "spot_uv" in s["extras"]:
        job("Spot UV", "spot_uv", psheets, parea * SPOT_UV_SHARE * _unit_to_m2(fn["spot_uv_per_m2"], fn.get("spot_uv_unit", "m2")),   # U4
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

CONV_PIECES = ("corrugation", "sheet_pasting", "cutting", "joining")     # what a constant conversion rate replaces
SPLIT_LABEL = {"conversion": "Conversion", "greyboard": "Greyboard", "wrap_paper": "Wrap paper", "lining": "Lining", "hand_work": "Hand work",
               "closures": "Closures and inserts", "glue": "Glue", "rejection": "Rejection", "carton_board": "Carton board", "paper": "Paper", "bought": "Board (bought sheets)", "weight": "Board, making and margin (by weight)",
               "starch": "Starch", "corrugation": "Corrugation", "flute_extra": "E/F flute extra", "sheet_pasting": "Sheet pasting", "pasting": "Litho-lam pasting", "cutting": "Cutting",
               "joining": "Joining", "packing": "Packing", "print": "Print", "finishing": "Finishing",
               "features": "Cut-outs and window", "insert": "Insert", "wastage": "Wastage"}


def _moq_review(review, qty, moq, rules, kind=""):
    """The one 'below your minimum' line, per box type: "Below your MOQ", "your carton MOQ", "your rigid MOQ"."""
    if moq and qty < moq and rules.get("below_moq", True):
        review.append(f"Below your {kind}MOQ of {moq:,}")


def _slab_value(slabs, q, key, single):
    """A quantity ladder's value at q (FLOW_V2 change 17): the slab with the largest "from" at or below q, read at `key`.
    No slab at or below q = `single`, as before."""
    best = None
    for sl in slabs or []:
        if isinstance(sl, dict) and _isnum(sl.get("min_qty")) and _isnum(sl.get(key)) and sl["min_qty"] <= q:
            if best is None or sl["min_qty"] >= best["min_qty"]:
                best = sl
    return best[key] if best else single


CONV_ROWS = {"ply7": ("conversion_ply7_by_qty", "7-ply and over"), "ply5": ("conversion_ply5_by_qty", "5-ply"),
             "mailer": ("conversion_mailer_by_qty", "mailers and die-cut boxes")}
DIE_ROUTES = ("die_cut", "rotary_die", "digital_cut")


def conversion_rate(mk, q, s, route):
    """CONVERSION_BY_JOB C2: the one-rate ₹/kg for this job and its row: the ply row (7-ply and over, or 5-ply), else the mailer row for a
    job cut on a die, else "Conversion, all in" (row None). A row with no range at or below q falls through."""
    ply = int(s.get("ply") or 3)
    order = (["ply7"] if ply >= 7 else ["ply5"] if ply == 5 else []) + (["mailer"] if route in DIE_ROUTES else [])
    for row in order:
        lad = mk.get(CONV_ROWS[row][0])
        v = _slab_value(lad if isinstance(lad, list) else None, q, "value", None)
        if v is not None and v > 0:                      # 20 Dec (audit): a row typed 0 is blank (no free conversion)
            return v, row
    return _slab_value(mk.get("conversion_by_qty"), q, "value", mk.get("conversion_per_kg")), None


MICRO_FLUTES = frozenset("EFG")


def flute_extra(mk, s):
    """EFLUTE_EXTRA E1-E3: the factory's ₹/kg extra when the board has an E, F or G flute (3-ply E/F/G, 5-ply EB/BE/EE), else 0."""
    v = _num(mk.get("microflute_extra_per_kg"))
    return v if v > 0 and set(str(s.get("flute") or "")) & MICRO_FLUTES else 0.0


def corrugation_rate(mk, q):
    """₹/kg to corrugate at a quantity: the slab with the largest "from" at or below q (making.corrugation_by_qty),
    else the single rate. It covers the whole order's board (start-up board and inserts too); start-up waste itself is
    materials.startup_m. No slabs = making.corrugation_per_kg, as before."""
    return _slab_value(mk.get("corrugation_by_qty"), q, "per_kg", mk["corrugation_per_kg"])


def two_point_hint(spec, rate_card, p1, p2):
    """Q5: the factory types its real price at two quantities, (qty, ₹ a box) each; this compares them with ours and
    suggests ONE thing, never applying it. Returns {ok, points: [{qty, ours, yours, gap_pct}], kind, message, ...}:
      "ok"            both gaps are within 2%: nothing to change
      "calibration"   the gap is about the same at both quantities: one factor fits (factor)
      "margin_break"  the gap differs between the two quantities: a margin from the larger quantity up (at, margin_pct, from_margin_pct)
      "step"          a margin break can't close it (it would go below 0%): the conversion step to tier (step_key, label)
    Our price is the card as it is now (calibration factor included), tooling and the minimum-job top-up as quoted."""
    rc = full_rate_card(rate_card)
    (q1, y1), (q2, y2) = sorted((tuple(p1), tuple(p2)), key=lambda t: t[0])
    if not (1 <= int(q1) < int(q2)) or y1 <= 0 or y2 <= 0:
        return {"ok": False, "cannot": ["Give two different quantities and a price at each"]}
    q1, q2 = int(q1), int(q2)
    quoted = quote({**spec, "quantity": q1}, rc, breaks=[q1, q2])
    if not quoted["can_make"]:
        return {"ok": False, "cannot": quoted["cannot"]}
    by = {b["qty"]: b for b in quoted["breaks"]}
    pts = [{"qty": q, "ours": by[q]["per_box"], "yours": y, "gap_pct": round((y / by[q]["per_box"] - 1) * 100, 1)}
           for q, y in ((q1, y1), (q2, y2))]
    out = {"ok": True, "points": pts}
    g1, g2 = pts[0]["gap_pct"], pts[1]["gap_pct"]
    if abs(g1) < 2 and abs(g2) < 2:
        return {**out, "kind": "ok", "message": "Your prices match ours at both quantities."}
    cal = [calibrate(spec, rc, y, q) for q, y in ((q1, y1), (q2, y2))]
    if all(c.get("ok") for c in cal):
        f1, f2 = cal[0]["factor"], cal[1]["factor"]
        if abs(f1 - f2) <= 0.03 * (f1 + f2) / 2:
            f = round((f1 + f2) / 2, 3)
            return {**out, "kind": "calibration", "factor": f, "current_factor": float(rc["calibration"].get("factor") or 1.0),
                    "message": f"The gap is about the same at both quantities ({g1:+.1f}% and {g2:+.1f}%): one calibration factor of ×{f:.3f} fits."}
    sel = quote({**spec, "quantity": q2}, rc, breaks=[q2])["selected"]
    cm = rc["commercial"]
    m_now = margin_for(cm, q2)
    fixed = sum(l["per_box"] for l in sel["lines"] if l["key"] in ("min_job", "tooling"))
    cost = (sel["per_box"] - fixed) / (1 + m_now / 100)
    need = round(((y2 - fixed) / cost - 1) * 100, 1) if cost > 0 else None
    if need is not None and need >= 0:
        return {**out, "kind": "margin_break", "at": q2, "margin_pct": need, "from_margin_pct": m_now,
                "message": f"The gap is not the same at both quantities ({g1:+.1f}% at {q1:,}, {g2:+.1f}% at {q2:,}). A margin of {need:g}% from {q2:,} boxes up would match your price there."}
    rows = [r for r in (sel.get("cost_split") or []) if r["key"] in ("corrugation", "cutting", "joining", "print", "finishing")]
    top = max(rows, key=lambda r: r["per_box"]) if rows else None
    label = top["label"].lower() if top else "your largest step"
    return {**out, "kind": "step", "step_key": top["key"] if top else None, "label": label,
            "message": f"A margin break can't close this gap. Look at {label}: your price falls faster with quantity than ours, so give it a lower rate from a larger quantity (By quantity)."}


def box_type(s):
    """15 Dec (PANEL_MATRIX 8.4): the box type a spec is priced as: rigid, carton (a card carton) or corrugated (litho-lam included)."""
    return "rigid" if s.get("route") == "rigid" else "carton" if _card(s) else "corrugated"


def margin_for_type(rc, s, q):
    """15 Dec (8.4, O1/O2): the margin % for this box type at q. A type's own ranges, else its own one % (flat, as before), else the
    shared margin with its ranges."""
    typ = box_type(s)
    own = rc.get(typ) if typ != "corrugated" and isinstance(rc.get(typ), dict) else {}
    if own.get("margin_by_qty"):
        return _slab_value(own["margin_by_qty"], q, "margin_pct", own["margin_pct"] if _isnum(own.get("margin_pct")) else margin_for(rc["commercial"], q))
    if _isnum(own.get("margin_pct")):
        return own["margin_pct"]
    return margin_for(rc["commercial"], q)


def min_job_for_type(rc, s):
    """15 Dec (8.4): the minimum job value for this box type: its own, else the shared one."""
    typ = box_type(s)
    own = (rc.get(typ) or {}).get("min_job_value") if typ != "corrugated" else None
    return own if _isnum(own) else (rc["making"].get("min_job_value") or 0)


def margin_for(cm, q):
    """The margin % at a quantity: the MOQ-wise slab with the largest minimum at or below q
    (commercial.margin_by_qty), else the single margin. No slabs = the single margin, as before."""
    return _slab_value(cm.get("margin_by_qty"), q, "margin_pct", cm["margin_pct"])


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
    others = [f"{r['label']} ₹{r['order']:,.0f}" for r in route_options if r["route"] != route and "order" in r]
    out = [
        f"Inside {L:.0f} × {W:.0f} × {H:.0f} mm → outside {geo['outer_mm'][0]:.0f} × {geo['outer_mm'][1]:.0f} × {geo['outer_mm'][2]:.0f} mm "
        f"({geo['caliper_mm']} mm board).",
        f"Dieline: blank {geo['blank_mm'][0]:.0f} × {geo['blank_mm'][1]:.0f} mm; rule {geo['cut_m']} m cut, {geo['crease_m']} m crease"
        + (f", {geo['perf_m']} m perforation" if geo["perf_m"] else "")
        + (f"; {geo['cutouts']} cut-out{'s' if geo['cutouts'] > 1 else ''}" if geo["cutouts"] else "")
        + (f"; {geo['slots']} lock slot{'s' if geo['slots'] > 1 else ''} (cut by the die)" if geo.get("slots") else "") + ".",
        f"Sheet: {layout['ups']} up on {layout['sheet_mm'][0]:.0f} × {layout['sheet_mm'][1]:.0f} mm "
        f"({layout['m2_per_box']:.3f} m² a box, {layout['utilisation'] * 100:.0f}% used).",
        f"Board: {board['label']}, {board['kg_m2'] * 1000:.0f} g/m², about {sel['weight_kg_box'] * 1000:.0f} g a box; "
        + ("bought as corrugated sheets." if src == "sheets" else "carton board sheets." if src == "carton"
           else "made from paper reels."),
        f"Cutting: {ROUTE_LABEL[route]}, the cheapest this factory offers at {s['quantity']:,} boxes"
        + (f" (order with one-time: {'; '.join(others)})." if others else "."),
        f"{sel['sheets']:,} sheets for {sel['qty']:,} boxes. {sel['wastage']['text']}"
        + (f" ({sel['wastage']['detail']})" if sel["wastage"].get("detail") else "")
        + f"; about {sel['machine_hours']} machine hours."
        + (f" Print and finishing run on {sel['print_sheets']:,} sheets ({rc['materials']['print_wastage_pct']:g}% running)."
           if sel.get("print_sheets") else ""),
        f"Margin {margin_for_type(rc, s, s['quantity']):g}% at {s['quantity']:,} boxes"      # 15 Dec (8.4): the box type's own, else the shared
        + (f", calibration × {calib_factor(rc, box_type(s)):.2f}" if abs(calib_factor(rc, box_type(s)) - 1) > 0.005 else "")
        + "; tooling " + ("on its own lines." if rc["commercial"]["tooling"] == "separate" else
                          "spread into the box price"
                          + (f" over {rc['commercial']['tooling_spread_boxes']:,.0f} boxes"
                             if rc["commercial"].get("tooling_spread") == "boxes" else "")
                          + (", with margin." if rc["commercial"].get("tooling_margin") else ".")),
    ]
    if sel.get("die_reuse"):
        out.append(f"Uses your existing die {sel['die_reuse']['id']}: no die charge and no die-making days.")
    out.append("Prices are ex-works; freight at actuals, confirmed at dispatch.")
    if s["design_status"] == "repeat":
        out.append("Reorder of an existing design: die and plates are not charged again"
                   + (f"; {rc['commercial']['repeat_discount_pct']}% repeat discount." if REPEAT_DISCOUNT_ON and rc['commercial'].get('repeat_discount_pct') else "."))
    return out


CALIBRATION_ON = True    # Quote a job can calibrate the factory's prices to a real quote (12 Dec, Kasif's workspace)


def calib_factor(rc, typ=None):
    """The calibration factor prices use: 1 while calibration is off. 15 Dec (8.4, O3): a box type's own factor, else the one saved
    for the whole factory (a card calibrated before keeps pricing as it did)."""
    if not CALIBRATION_ON:
        return 1.0
    own = (rc["calibration"].get("by_type") or {}).get(typ) if typ else None
    return float(own) if _isnum(own) and own > 0 else float(rc["calibration"].get("factor") or 1.0)


def calibrate(spec, rate_card, actual_per_box, qty=None):
    """Factor that makes the model's per-box price (tooling excluded) match a real quote.
    Only the lines the factor scales are used; the minimum-job top-up and spread tooling are not scaled."""
    rc = full_rate_card(rate_card)
    rc["calibration"]["factor"] = 1.0
    rc["calibration"]["by_type"] = {}                  # 15 Dec (8.4): the model's own price, no factor of any type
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
            "cost_split": sel.get("cost_split"), "spec": q["spec"], "box_type": box_type(q["spec"])}


# ---------------------------------------------------------------- debug formula (13 Dec)

def debug_trace(out, s, rc, brk=None):
    """brk: one of out["breaks"] (default the ordered quantity); its own sheet plan when it was re-planned. The whole working behind a corrugated or carton quote, as [{title, rows}], every number with where it came from.
    Shown on Quote a job under "How this price is calculated (debug)". Reads only what the engine already used."""
    try:
        if brk is not None and brk.get("qty") != out["selected"]["qty"]:
            pl = brk.get("plan") or {}
            sub = {**out, "selected": brk, "layout": pl.get("layout") or out["layout"], "route": pl.get("route") or out["route"],
                   "route_options": pl.get("route_options") or out.get("route_options"), "terms": _break_terms(out, brk)}
            return _debug_trace(sub, s, rc)
        return _debug_trace(out, s, rc)
    except Exception as e:                            # the debug view never breaks a quote
        return [{"title": "Debug", "rows": [f"Could not build the working: {e}"]}]


def _break_terms(out, brk):
    """GST totals for a quantity that isn't the ordered one (no freight: that was priced for the ordered quantity)."""
    gst = (out.get("terms") or {}).get("gst_pct", 0)
    before = brk["order_value"] + brk["one_time_total"]
    return {"gst_pct": gst, "total_before_gst": round(before), "gst": round(before * gst / 100), "total_with_gst": round(before * (1 + gst / 100))}


def _debug_trace(out, s, rc):
    """Sections of equations [label, expression, result]: the price worked out from the inside size, step by step."""
    if s.get("route") == "rigid":                     # 16 Dec (PRICE_WORKING_MATRIX): the same sections, rigid's own working
        return _debug_trace_rigid(out, s, rc)
    f = lambda x, d=2: f"{x:,.{d}f}"
    mm = lambda x: f"{x:,.1f}".rstrip("0").rstrip(".")        # UNITS_MATRIX U4: mm to 0.1, trailing zeros dropped (was whole mm)
    rs = lambda x, d=2: f"₹{f(x, d)}"
    geo, lay, board, sel = out["geometry"], out["layout"], out["board"], out["selected"]
    q, c, cm, mk = sel["qty"], sel.get("calc") or {}, rc["commercial"], rc["making"]
    secs = []

    def sec(title, rows):
        secs.append({"title": title, "rows": [r for r in rows if r]})
    secs.append({"title": "Variables used", "vars": _debug_vars(out, s, rc)})      # 13 Dec: each input, its meaning and source
    secs.append({"title": "Costing by node", "rows": _debug_modes(rc, s) if not _card(s) else _debug_nodes(rc, "carton")})   # which side priced each part
    ins, outs, t = geo["inner_mm"], geo["outer_mm"], geo["caliper_mm"]
    card = _card(s)
    own_t = None if card else (((rc.get("geometry") or {}).get("caliper_mm") or {}).get(s["flute"]))
    al = {} if card or s["style"] not in SLOTTED else allowance_for(rc, s["ply"])
    two_t = all(abs(o_ - a - 2 * t) < 0.05 for a, o_ in zip(ins, outs))
    sec("1 · Box size", [
        ["t (board thickness)", "your value" if _isnum(own_t) else ("from GSM" if card else f"recommended for {s['flute']}"), f"{f(t, 1)} mm"],
        *[[f"Outside {n_}", f"{mm(a)} + " + ("2 × " + f(t, 1) if two_t else f(o_ - a, 1) + (f" ({round((o_ - a) / t):g}t)" if t and abs((o_ - a) / t - round((o_ - a) / t)) < 0.02 else "")),
           f"{mm(o_)} mm"] for n_, a, o_ in zip(("L", "W", "H"), ins, outs)],
        ["Blank allowance", f"4 × {f(t, 1)}", f"{f(4 * t, 1)} mm"] if al and al.get("allowance_len") is None and al.get("allowance_deckle") is None else
        (["Blank allowance", "your by-ply row", f"{al['allowance_len']} × {al['allowance_deckle']} mm"] if al else None),
        *_panel_rows(geo, f),
        ["Blank area", f"{mm(geo['blank_mm'][0])} × {mm(geo['blank_mm'][1])} ÷ 1,000,000", f"{f(geo['blank_m2'], 4)} m²"],
        ["Board in the box (die outline)", f"blank {f(geo['blank_m2'], 4)} − cut-aways {f(geo['blank_m2'] - geo['net_m2'], 4)} (corners, slots, flap gaps: scrap)",
         f"{f(geo['net_m2'], 4)} m²"] if geo.get("net_m2") else None])
    if lay:
        bw, bh = (geo["blank_mm"][1], geo["blank_mm"][0]) if lay.get("rotated") else geo["blank_mm"]
        # 16 Dec (user: "509 → 519, why?"): the sum shows every margin the layout used: the press gripper (added once to the
        # length) and the end trim; an arrow is left only where a standard or minimum sheet is bigger, and it says which
        mg = lay.get("margins")
        if mg:                                           # the margins the layout itself used (a press sheet, or corrugated printed offset)
            gap, trim, grip = mg.get("gap", 0), mg.get("trim", 0), mg.get("gripper", 0) or 0
            etrim = mg["end_trim"] if _isnum(mg.get("end_trim")) else trim
        else:
            gap, trim = _geo(rc, "sheet_gap_mm"), _geo(rc, "sheet_trim_mm")
            et_ = _geo(rc, "sheet_end_trim_mm")
            etrim = et_ if _isnum(et_) else trim
            grip = _num(_geo(rc, "sheet_gripper_mm"))
        sw = lay["cols"] * bw + (lay["cols"] - 1) * gap + 2 * trim
        sh = lay["rows"] * bh + (lay["rows"] - 1) * gap + 2 * etrim + grip
        std_in = lay.get("standard_sheet_in")
        mine = bool(lay.get("own_ups"))                  # UPS_EDIT_MATRIX U6: the factory's own layout shows the same sums, marked "yours"
        where_ = "Corrugated" if not card and "corrugated" in str(lay.get("min_src", "")) else "Mono carton"
        why_up = ("your sheet" if mine else f"your {std_in[0]:g} × {std_in[1]:g} in sheet" if std_in        # SHEETS_MATRIX S5: name the limit and its place
                  else f"{lay['min_src']}, Factory → {where_} → Sheets and settings" if lay.get("min_src") else "your smallest sheet")
        up_to = lambda got, want: (f" → {mm(want)} ({why_up}" + (f", {mm(got - want)} short" if got - want > 0.5 else "") + ")"
                                   if abs(got - want) > 0.05 else "")
        ovr = bool(lay.get("override")) and not mine     # P3: a sheet + total ups typed for this quote: no layout arithmetic to show
        sec("2 · Sheet and ups", [
            ["Sheet and ups", "typed for this quote", f"{mm(lay['sheet_mm'][0])} × {mm(lay['sheet_mm'][1])} mm · {lay['ups']} up"] if ovr else None,
            None if ovr else ["Ups" + (" (yours)" if mine else ""), f"{lay['cols']} across × {lay['rows']} along" + (" (blank turned)" if lay.get("rotated") else ""), f"{lay['ups']}"],
            None if ovr else ["Sheet width", f"{lay['cols']} × {mm(bw)} + ({lay['cols']} − 1) × {mm(gap)} gap + 2 × {mm(trim)} trim", f"{mm(sw)} mm"
             + up_to(sw, lay["sheet_mm"][0])],
            None if ovr else ["Sheet length", f"{lay['rows']} × {mm(bh)} + ({lay['rows']} − 1) × {mm(gap)} gap + 2 × {mm(etrim)} "
             + ("end trim" if etrim != trim else "trim") + (f" + {mm(grip)} gripper (the edge the press holds)" if grip else ""), f"{mm(sh)} mm"
             + up_to(sh, lay["sheet_mm"][1])],
            ["Your sheet", f"{mm(lay['typed_sheet_mm'][0])} × {mm(lay['typed_sheet_mm'][1])} mm typed, smaller than the blanks need",
             f"priced on {mm(lay['sheet_mm'][0])} × {mm(lay['sheet_mm'][1])} mm"] if mine and lay.get("typed_sheet_mm") and not lay.get("fits") else None,
            ["Reel", f"deckle {mm(lay['sheet_mm'][0])} mm ({lay['sheet_mm'][0] / MM_PER_IN:.2f} in) → {lay['reel_mm'] / MM_PER_IN:g} in reel: {lay['reel_how']}",
             f"{mm(lay['reel_mm'])} mm; strip {mm(lay['reel_mm'] - lay['sheet_mm'][0])} mm paid as board (× {lay['reel_factor']:.3f})"] if lay.get("reel_mm") else None,
            ["Sheet area", f"{mm(lay['sheet_mm'][0])} × {mm(lay['sheet_mm'][1])} ÷ 1,000,000", f"{f(lay['sheet_m2'], 4)} m²"],
            None if ovr else _ups_tried(out, s, rc, sel)])
    if not card and board.get("layers"):
        rows = []
        for l_ in board["layers"]:
            g_, pk = l_.get("gsm", 0), l_.get("per_kg", 0)
            gx = f"{l_['flat_gsm']} × {l_['takeup']}" if l_.get("takeup") else f"{g_:g}"
            rows.append([l_["role"], f"{gx} g/m² × {rs(pk, 0) if float(pk).is_integer() else rs(pk)}/kg ÷ 1000", f"₹{f(g_ * pk / 1000, 3)}/m²"])
        rows.append(["Board weight", " + ".join(f"{l_.get('gsm', 0):g}" for l_ in board["layers"]) + " g/m² ÷ 1000", f"{f(board['kg_m2'], 3)} kg/m²"])
        rows.append(["Board in one box", f"{f(board['kg_m2'], 3)} kg/m² × {f(geo['net_m2'], 4)} m² board in the box (section 1)", f"{f(board['kg_m2'] * geo['net_m2'] * 1000, 0)} g"])
        rows.append(["Board price", " + ".join(f(l_.get("gsm", 0) * l_.get("per_kg", 0) / 1000, 3) for l_ in board["layers"]),   # 16 Dec (user): the grade
                     # factor was shown here but never applied (it only scales bought corrugated sheets between grades)
                     f"₹{f(board['inr_m2'], 3)}/m²"])
        for n_ in board.get("bf_notes") or []:            # Q5 (CUSTOM_GRADE_MATRIX): a BF not in your paper list
            rows.append(["BF not in your list", n_, "next listed BF up"])
        sec("3 · Board per m²", rows)
    cbd = c.get("board") or {}
    if card and cbd.get("kind") == "carton":              # 16 Dec (W3): the carton board's ₹/m² from its GSM and ₹/kg
        l_ = (board.get("layers") or [{}])[0]
        g_, pk = l_.get("gsm", 0), l_.get("per_kg", 0)
        bdef = (((rc.get("carton") or {}).get("boards") or {}).get(board.get("carton_board")) or {})
        own_g = bdef.get("price_by") != "one" and isinstance(bdef.get("gsm_prices"), dict) and _isnum(bdef["gsm_prices"].get(f"{g_:g}"))
        base = g_ * pk / 1000
        sh, fr = cbd.get("sheeting") or 0, cbd.get("freight_pct") or 0
        tot_m2 = (base + cbd["kg_m2"] * sh) * (1 + fr / 100)
        sec("3 · Board per m²", [
            [board.get("board_label") or "Carton board", f"{g_:g} g/m² × ₹{pk:g}/kg ÷ 1000 ({'your price for this GSM' if own_g else 'your board price'})", f"₹{f(base, 3)}/m²"],
            ["Board weight", f"{g_:g} g/m² ÷ 1000", f"{f(cbd['kg_m2'], 3)} kg/m²"],
            ["Sheeting", f"{f(cbd['kg_m2'], 3)} kg/m² × ₹{sh:g}/kg", f"₹{f(cbd['kg_m2'] * sh, 3)}/m²"] if sh else None,
            ["Inward freight", f"{fr:g}% of the board", f"₹{f((base + cbd['kg_m2'] * sh) * fr / 100, 3)}/m²"] if fr else None,
            ["Board price", f"{f(base, 3)}" + (f" + {f(cbd['kg_m2'] * sh, 3)}" if sh else "") + (f" × (1 + {fr:g}%)" if fr else ""), f"₹{f(tot_m2, 3)}/m²"]])
    w = sel.get("wastage") or {}
    ups = c.get("ups") or (lay or {}).get("ups") or 1
    net = w.get("net_sheets") or math.ceil(q / ups)
    upst = f(ups, 2).rstrip("0").rstrip(".")
    sec("4 · Sheets", [
        ["Net sheets", f"⌈{q:,} boxes ÷ {upst} up⌉", f"{net:,}"],
        None if w.get("mode") == "cost" else ["Set-up sheets", " + ".join(f"{p_['key'].replace('_', ' ')} {p_['sheets']}" for p_ in w.get("parts") or []) or "0", f"{w.get('setup_sheets', 0)}"],
        ["Sheets run", "no wastage sheets: wastage is a % of the cost (step 6)" if w.get("mode") == "cost"
         else f"⌈{net:,} × (1 + {w.get('run_pct', 0):g}%)⌉ + {w.get('setup_sheets', 0)}", f"{sel['sheets']:,}"],
        ["Leftover not charged (this quote)", f"the blanks need {f(need_m2(lay, geo) or 0, 4)} m² of the {f((lay or {}).get('sheet_m2', 0), 4)} m² sheet",
         "board priced on what the blanks need"] if s.get("leftover_charged") is False and lay and (need_m2(lay, geo) or 9) < lay.get("sheet_m2", 0) else None,
        ["Board area", f"{sel['sheets']:,} × {f(c.get('area', 0) / sel['sheets'] if sel.get('sheets') else 0, 4)} m²", f"{f(c.get('area', 0), 1)} m²"],
        ["Board weight", f"{f(c.get('area', 0), 1)} m² × {f(board.get('kg_m2', 0), 3)} kg/m²", f"{f(c.get('board_kg', 0), 1)} kg"],
        ["Print sheets", "your print wastage", f"{c['psheets']:,}"] if c.get("psheets") and c.get("psheets") != sel["sheets"] else None])
    b = c.get("board") or {}
    const = mk.get("conversion_mode") == "constant" and _isnum(mk.get("conversion_per_kg"))
    if b.get("kind") == "reels":
        sec("5 · Material cost", [
            ["Area run", f"{f(b['area'], 1)} + {f(b['startup'], 1)} start-up" + (f" × (1 + {b['paste_pct']:g}% pasting)" if b.get("paste_pct") else ""), f"{f(b['area_r'], 1)} m²"],
            ["Paper + starch", f"{f(b['area_r'], 1)} m² × ₹{f(b['inr_m2'], 3)} × {f(b['trim'], 3)} " + ("reel (section 2)" if lay and lay.get("reel_mm") else "trim"), rs(b["material"], 0)],
            ["Corrugation" + (" (replaced)" if const else ""), f"{f(b['area_r'], 1)} m² × {f(b['corr_kg_m2'], 3)} kg/m² × ₹{b['corr_rate']:g}/kg × {f(b['trim'], 3)}", rs(b["corr"], 0)],
            ["Conversion (one rate)", f"{f(c.get('board_kg', 0), 1)} kg × ₹{c.get('conv_rate', mk['conversion_per_kg']):g}/kg",
             rs(c.get("board_kg", 0) * c.get("conv_rate", mk["conversion_per_kg"]), 0)] if const else None,
            (["E/F flute extra", f"{f(c.get('board_kg', 0), 1)} kg × ₹{b['fx_rate']:g}/kg", rs(c.get("board_kg", 0) * b["fx_rate"], 0)] if const
             else ["E/F flute extra", f"{f(b['area_r'], 1)} m² × {f(b['corr_kg_m2'], 3)} kg/m² × ₹{b['fx_rate']:g}/kg × {f(b['trim'], 3)}", rs(b["fx"], 0)])
            if b.get("fx_rate") else None])
    elif b.get("kind") == "carton":                  # 16 Dec: at the ₹/m² worked out in section 3
        m2 = b["material"] / b["area"] if b.get("area") else 0
        sec("5 · Material cost", [["Carton board", f"{f(b['area'], 1)} m² × ₹{f(m2, 3)}/m² (section 3)", rs(b["material"], 0)]])
    elif b:
        sec("5 · Material cost", [["Bought sheets", f"{f(b['area'], 1)} m² × ₹{f(b['inr_m2'], 3)}/m²", rs(b["material"], 0)]])
    _debug_tail(out, s, rc, sec, b=b)
    return secs


def _short_one(o):
    return {"die": "die", "plates": "plates"}.get(o.get("key")) or (o.get("label") or "").split(",")[0].lower()


def _method_rows(out, sel, rs):
    """DIE_SEPARATE_MATRIX P3/D2: each cutting (or making) method this quote could use, as an order: price a box × boxes +
    each one-time = order. The cheapest order is the one used. Die and plates are never spread over the boxes here."""
    opts = [o for o in (out.get("route_options") or []) if "order" in o]
    used = out.get("route")
    if len(opts) < 2 or str(used).startswith("rigid_"):     # (a rigid box compares hand and machine making in section 6)
        return []
    word = "Cutting"
    rows = []
    for o in sorted(opts, key=lambda x: x["order"]):
        expr = f"{rs(o['per_box'])} × {o['qty']:,} boxes" + "".join(f" + {_short_one(x)} {rs(x['inr'], 0)}" for x in o.get("one_time") or [])
        rows.append([f"{word}: {o['label']}" + (" (used, the cheapest order)" if o["route"] == used else ""), expr, rs(o["order"], 0)])
    return rows


def _debug_tail(out, s, rc, sec, b=None, note=None, extra=()):
    """6 · Cost of each step, 7 · Margin and price, 8 · Order: shared by every box type (16 Dec, PRICE_WORKING_MATRIX W1).
    note(routing row) may give a row's own expression; extra: rows shown under the steps (what the engine compared)."""
    f = lambda x, d=2: f"{x:,.{d}f}"
    rs = lambda x, d=2: f"₹{f(x, d)}"
    sel = out["selected"]
    q, cm, b = sel["qty"], rc["commercial"], b or {}
    const = False
    steps, tot, wrow = [], 0, None
    basic_w = cm.get("margin_on") == "basic"
    for r in sel.get("routing") or []:
        if basic_w and r.get("wastage_pct") is not None:       # wastage and margin both sit on the cost before wastage (below)
            wrow = r
            continue
        su, rn = r.get("setup_inr") or 0, r.get("run_inr") or 0
        tot += su + rn
        rate, u = r.get("run_rate"), r.get("units")
        what = "boxes" if u == q else "sheets"
        run = f"{u:,} {what} × ₹{rate:g}" if rate and u else rs(rn, 0)
        if r.get("wastage_pct") is not None:                   # 13 Dec: wastage = the cost so far × the factory's %
            run = f"{rs(r['base'], 0)} × {r['wastage_pct']:g}%"
        if r["op"] == "Paper and corrugation" and b.get("kind") == "reels":         # its two parts, from section 5
            run = (f"{rs(b['material'], 0)} paper" if "inside your conversion rate" in (r.get("note") or "")
                   else f"{rs(b['material'], 0)} paper + {rs(b['corr'], 0)} corrugation")
        own = note(r) if note else None
        su_txt = f"set-up {r['setup_how']} = ₹{su:,} + " if r.get("setup_how") else (f"₹{su:,} set-up + " if su else "")   # E7
        steps.append([r["op"], own or (su_txt + run), rs(su + rn, 0)])
    tl = "Cost before wastage" if wrow else "Total cost"
    steps.append([tl, " + ".join(rs(x[2].replace("₹", "").replace(",", "") and float(x[2].replace("₹", "").replace(",", "")), 0) for x in steps), rs(tot, 0)])
    steps.append([tl.replace("Total cost", "Cost a box") if not wrow else "Basic a box", f"{rs(tot, 0)} ÷ {q:,} boxes", rs(tot / q)])
    sec("6 · Cost of each step", steps + list(extra))
    mpct, cal = margin_for_type(rc, s, q), calib_factor(rc, box_type(s))
    disc = cm.get("repeat_discount_pct", 0) if REPEAT_DISCOUNT_ON and s["design_status"] == "repeat" else 0
    k = (1 + mpct / 100) * cal * (1 - disc / 100)
    pre = tot / q
    mult = f"(1 + {mpct:g}%)" + (f" × {cal:.3f} calibration" if abs(cal - 1) > 1e-9 else "") + (f" × (1 − {disc:g}%)" if disc else "")
    extra = [l_ for l_ in sel["lines"] if l_["key"] in ("min_job", "tooling")]
    rows = [["Price a box", f"{rs(pre)} × {mult}" + "".join(f" + {rs(l_['per_box'])} {l_['label'].lower()}" for l_ in extra), rs(sel["per_box"])]]
    if wrow:                                          # 13 Dec: basic × (1 + margin% + wastage%), the way a costing sheet adds them
        wpct = wrow["wastage_pct"]
        mult = f"(1 + {mpct:g}% + {wpct:g}%)" + (f" × {cal:.3f} calibration" if abs(cal - 1) > 1e-9 else "") + (f" × (1 − {disc:g}%)" if disc else "")
        rows = [["Wastage", f"{rs(pre)} × {wpct:g}%", rs(pre * wpct / 100)],
                ["Profit", f"{rs(pre)} × {mpct:g}%", rs(pre * mpct / 100)],
                ["Price a box", f"{rs(pre)} × {mult}" + "".join(f" + {rs(l_['per_box'])} {l_['label'].lower()}" for l_ in extra), rs(sel["per_box"])]]
    rows += _method_rows(out, sel, rs)                # DIE_SEPARATE_MATRIX P3: the methods compared, as orders, beside the price
    mj = min_job_for_type(rc, s)
    if mj:
        rows.append(["Minimum job check", f"{rs(sel['per_box'] if wrow else pre * k)} × {q:,} = {rs((sel['per_box'] if wrow else pre * k) * q, 0)} vs {rs(mj, 0)}",
                     "below your minimum (never added to the price)" if (sel['per_box'] if wrow else pre * k) * q < mj else "above your minimum"])      # 17 Dec: no top-up
    sec("7 · Margin and price", rows)
    one = [o_ for o_ in sel.get("one_time") or [] if not o_.get("included")]
    tm = out.get("terms") or {}
    sec("8 · Order", [
        ["Boxes", f"{rs(sel['per_box'])} × {q:,}", rs(sel["order_value"], 0)],
        *[[o_["label"], "one-time" + (" (you hold it: not charged)" if o_.get("reused") else ""), rs(o_["inr"], 0)] for o_ in one],   # P5: each on its own line
        ["Freight", tm.get("freight_basis") or "", rs(tm["freight"], 0)] if tm.get("freight") else None,
        ["Before GST", f"{rs(sel['order_value'], 0)} + {rs(sel['one_time_total'], 0)}" + (f" + {rs(tm['freight'], 0)}" if tm.get("freight") else ""), rs(tm.get("total_before_gst", 0), 0)] if tm else None,
        ["With GST", f"{rs(tm.get('total_before_gst', 0), 0)} × (1 + {tm.get('gst_pct')}%)", rs(tm.get("total_with_gst", 0), 0)] if tm else None])


def _panel_rows(geo, f):
    """Blank length and width from its panels (x, y, w, h, name), as equations."""
    ps = [p_ for p_ in geo.get("panels") or [] if isinstance(p_, (list, tuple)) and len(p_) >= 5]
    bl, bw = geo["blank_mm"]
    if not ps or geo.get("split_pieces"):
        return [["Blank", "from the dieline", f"{f(bl, 0)} × {f(bw, 0)} mm"]]
    row = sorted((p_ for p_ in ps if abs(p_[1] - ps[0][1]) < 0.5), key=lambda p_: p_[0])
    x0, xe = row[0][0], bl - (row[-1][0] + row[-1][2])
    parts = ([f"{f(x0, 0)} {'glue flap' if geo.get('style') in SLOTTED else 'flap'}"] if x0 > 0.5 else []) + [f"{f(p_[2], 0)} {p_[4].lower()}" for p_ in row] \
        + ([f"{f(xe, 0)} flap"] if xe > 0.5 else [])
    top, h = row[0][1], row[0][3]
    bot = bw - top - h
    return [["Blank length", " + ".join(parts), f"{f(bl, 0)} mm"],
            ["Blank width", " + ".join(([f"{f(top, 0)} flap"] if top > 0.5 else []) + [f"{f(h, 0)} panel"] + ([f"{f(bot, 0)} flap"] if bot > 0.5 else [])), f"{f(bw, 0)} mm"]]


def _debug_vars(out, s, rc):
    """The inputs behind the working: [symbol, meaning, value, path]. path None = from the job (Quote a job);
    "=" = worked out here; else the rate-card path, which the server marks as the factory's input or our default."""
    geo, lay, board, sel = out["geometry"], out["layout"], out["board"], out["selected"]
    q, card, mk, m, cm = sel["qty"], _card(s), rc["making"], rc["materials"], rc["commercial"]
    g = lambda path: _get_path(rc, path)
    v = []
    add = lambda *r: v.append(list(r))
    ins = geo["inner_mm"]
    add("L × W × H", "Inside size of the box", " × ".join(f"{x:g}" for x in ins) + " mm", None)
    add("Qty", "Quantity", f"{q:,} boxes", None)
    add("Design", "Box style (sets the panels and flaps)", str(s.get("design") or s["style"]), None)
    if card:
        add("t", "Board thickness, from the carton board GSM", f"{geo['caliper_mm']:g} mm", "=")
        l0, bk = (board.get("layers") or [{}])[0], board.get("carton_board")       # 16 Dec (W3): the board and its price
        bdef = (((rc.get("carton") or {}).get("boards") or {}).get(bk) or {})
        own_g = bdef.get("price_by") != "one" and isinstance(bdef.get("gsm_prices"), dict) and _isnum(bdef["gsm_prices"].get(f"{l0.get('gsm', 0):g}"))
        add("Board", f"{board.get('board_label') or bk}, {l0.get('gsm', 0):g} GSM", f"₹{l0.get('per_kg', 0):g}/kg",
            f"carton.boards.{bk}.gsm_prices.{l0.get('gsm', 0):g}" if own_g else f"carton.boards.{bk}.per_kg")
        cbd = (sel.get("calc") or {}).get("board") or {}
        if cbd.get("sheeting"):
            add("Sheeting", "Cutting reels into sheets", f"₹{cbd['sheeting']:g}/kg", "carton.sheeting_per_kg")
        if cbd.get("freight_pct"):
            add("Board freight", "Inward freight on carton board", f"{cbd['freight_pct']:g}%", "carton.board_freight_pct")
    else:
        ply, fl = int(s.get("ply") or 3), s.get("flute")
        key = f"ply_{ply}" if ply in (7, 9) and not (ply == 7 and fl and len(fl) == 3) else fl
        add("t", f"Board thickness, {ply}-ply {fl}, liners included", f"{geo['caliper_mm']:g} mm", f"geometry.caliper_mm.{key}")
        if s["style"] in SLOTTED:
            add("Glue flap", "Joint flap on a slotted box", f"{_geo(rc, 'glue_flap_mm'):g} mm", "geometry.glue_flap_mm")
            al = allowance_for(rc, ply)
            if al.get("allowance_len") is None and al.get("allowance_deckle") is None:
                add("Allowance", "Blank grows by this on length and width (4 × t)", f"{4 * geo['caliper_mm']:g} mm", "=")
            else:
                add("Allowance", "Blank grows by this (length × width)", f"{al['allowance_len']} × {al['allowance_deckle']} mm", f"geometry.blank_allowance_by_ply.{min(ply, 7)}")
    if lay:
        press = (s["print_method"] == "offset" and not geo.get("litho_seam")) or card
        pre = "press" if press else "sheet"
        own = lambda k: card and _isnum(((rc.get("carton") or {}).get("layout") or {}).get(k + "_mm"))        # 15 Dec: the carton's own margins
        add("Gap", "Space between blanks on a sheet", f"{(_press_geo(rc, 'gap', card) if press else _geo(rc, 'sheet_gap_mm')):g} mm",
            "carton.layout.gap_mm" if own("gap") else f"geometry.{pre}_gap_mm")
        add("Trim", "Edge cut off each side of the sheet", f"{(_press_geo(rc, 'trim', card) if press else _geo(rc, 'sheet_trim_mm')):g} mm",
            "carton.layout.trim_mm" if own("trim") else f"geometry.{pre}_trim_mm")
        mx = rc["capability"]["press_max_mm" if press else "max_sheet_mm"]
        add("Max sheet", "Largest sheet your machines take", f"{mx[0]} × {mx[1]} mm", "capability.press_max_mm" if press else "capability.max_sheet_mm")
        if not press:
            add("Max ups", "Most blanks on one sheet", f"{_geo(rc, 'max_ups')}", "geometry.max_ups")
    if not card and board.get("layers"):
        gk = s.get("strength") or "standard"
        add("Grade", "Papers in the board (GSM / BF per layer), built from the papers you stock", board.get("grade_label") or gk,
            "materials.papers_stocked")                                     # 19 Dec (BOARD_FROM_STOCK B1): no grades table to point at
        seen = set()
        for l_ in board["layers"]:
            if l_.get("role") == "Starch" or l_.get("bf") is None or l_["bf"] in seen:
                continue
            seen.add(l_["bf"])
            at = bf_listed(m.get("paper_bf") or {}, l_["bf"])          # 22 Dec (live check No. 10): an unlisted BF names the rate it is priced at
            add(f"₹/kg BF {l_['bf']}", f"Kraft paper price at BF {l_['bf']}, delivered" + (f" (your {at:g} BF rate)" if at != l_["bf"] else ""),
                f"₹{l_['per_kg']:g}/kg", f"materials.paper_bf.{at:g}" if at != l_["bf"] else f"materials.paper_bf.{l_['bf']}")
        for l_ in board["layers"]:
            if l_.get("takeup"):
                add("Take-up", f"{l_['role'].split(' ')[0]} paper used per m² of board, the waves included", f"× {l_['takeup']:g}", f"materials.takeup.{l_['role'].split('-')[0]}")
                break
        add("Starch", "Starch per glue line and its price", f"{m['starch_gsm']:g} g/m² · ₹{m.get('starch_per_kg', STARCH_PER_KG):g}/kg", "materials.starch_per_kg")
    cmode = (sel.get("wastage") or {}).get("mode") == "cost"
    if not card and (sel.get("calc") or {}).get("board", {}).get("kind") == "reels":
        if not cmode:
            add("Trim %", "Corrugator reel and side trim", f"{m.get('trim_pct', 0):g}%", "materials.trim_pct")
        if _num(m.get("startup_m")) and not cmode:
            add("Start-up", "Board lost starting the corrugator, per order", f"{m['startup_m']:g} m", "materials.startup_m")
        crate = _slab_value(mk.get("conversion_by_qty"), q, "value", mk.get("conversion_per_kg"))
        crow = (sel.get("calc") or {}).get("conv_row")                                      # 19 Dec (CONVERSION_BY_JOB C6)
        if crow:
            crate = sel["calc"]["conv_rate"]
        if mk.get("conversion_mode") == "constant" and _isnum(crate):
            add("Conversion", f"One rate for corrugation and every machine" + (f", {CONV_ROWS[crow][1]}" if crow else "") + f", at {q:,} boxes",
                f"₹{crate:g}/kg", "making." + CONV_ROWS[crow][0] if crow
                else "making.conversion_by_qty" if mk.get("conversion_by_qty") else "making.conversion_per_kg")
        else:
            add("Corrugation", f"Running the corrugator at {q:,} boxes", f"₹{corrugation_rate(mk, q):g}/kg", "making.corrugation_by_qty")
        if flute_extra(mk, s) and crow != "mailer":                                  # 19 Dec (EFLUTE_EXTRA E7; CONVERSION_BY_JOB C3)
            add("E/F flute extra", f"On top of conversion, for {s.get('flute')} flute board", f"₹{flute_extra(mk, s):g}/kg",
                "making.microflute_extra_per_kg")
    w = sel.get("wastage") or {}
    if cmode:
        add("Wastage", f"Spoilage and trim, as a share of the box cost, at {q:,} boxes", f"{w.get('cost_pct', 0):g}%",
            "materials.wastage.cost_by_qty" if (rc["materials"].get("wastage") or {}).get("cost_by_qty") else "materials.wastage.cost_pct")
    else:
        add("Run waste", "Running wastage for this print and cutting", f"{w.get('run_pct', 0):g}%", "materials.wastage.run_pct")
        for p_ in w.get("parts") or []:
            add(f"Set-up {p_['key'].replace('_', ' ')}", "Sheets lost setting up this step", f"{p_['sheets']} sheets", "materials.wastage.setup_sheets")
    ops = rc.get("operations") or {}
    used = [out["route"]] + [k for k, lab in OP_LABEL.items() if k != out["route"] and any((r.get("op") or "").startswith(lab) for r in sel.get("routing") or [])]
    modes = rc.get("modes") or {}
    dcs = ops.get("die_cut") or {}
    pun = _slab_value(dcs.get("simple_per_sheet_by_qty"), q, "value", None) if modes.get("punching") == "simple" else None
    for k in used:
        if k == "die_cut" and pun is not None:                 # the Punching summary stands in for the machine rates
            add("Punching", f"Punching a sheet at {q:,} boxes, die inside" if not _num(dcs.get("simple_die")) else f"Punching a sheet at {q:,} boxes; die one-time ₹{dcs['simple_die']:,.0f}",
                f"₹{pun:g}/sheet", "operations.die_cut.simple_per_sheet_by_qty")
            continue
        o = ops.get(k) or {}
        vals = " · ".join(f"{fk.replace('_', ' ')} {o[fk]:g}" for fk in ("setup", "per_1000", "per_kg", "per_box", "segregation_per_1000")
                          if _isnum(o.get(fk)) and o.get(fk))
        add(OP_LABEL.get(k, k), "Your machine rates for this step", vals or "–", f"operations.{k}")
    pm = s["print_method"]
    psum = _print_summary(rc, s, card, pm, q)
    if psum is not None:                              # the Printing summary stands in for plates, make-ready and run
        add("Print", f"A sheet, per colour, at {q:,} boxes", f"₹{psum[0]:g}/sheet/colour", "printing.simple.per_sheet_by_qty")
        if psum[1]:
            add("Print minimum", "Smallest printing charge for a job; plates and make-ready are inside it", f"₹{psum[1]:,.0f}", "printing.simple.min_job")
    elif pm != "none":
        pv = rc.get("printing") or {}
        keys = [k for k in pv if k.startswith(pm + "_") and _isnum(pv.get(k)) and pv.get(k)]
        add(f"Print ({pm})", "Plates, make-ready and run rates", " · ".join(f"{k[len(pm) + 1:].replace('_', ' ')} {pv[k]:g}" for k in keys[:4]) or "–", f"printing.{pm}")
    own_pk = (rc.get("carton") or {}) if card else {}                # 22 Dec (live check No. 17): a carton's own packing, as priced (_with_own)
    own_pk_set = _isnum(own_pk.get("packing_per_box")) or bool(own_pk.get("packing_by_qty"))
    pmk = _with_own(rc, own_pk, "carton")["making"] if own_pk_set else mk
    add("Packing", f"Packing a box, at {q:,} boxes" if pmk.get("packing_by_qty") else "Packing a box", f"₹{_num(packing_quick(pmk, q)):g}/box",
        ("carton." if own_pk_set else "making.") + ("packing_by_qty" if pmk.get("packing_by_qty") else "packing_per_box"))       # 19 Dec (PACKING_BY_QTY)
    own_m = (rc.get("carton") or {}) if card else {}                # 16 Dec (8.4): the box type's own margin and minimum job
    add("Margin", f"Your margin at {q:,} boxes", f"{margin_for_type(rc, s, q):g}%",
        "carton.margin_by_qty" if own_m.get("margin_by_qty") else "carton.margin_pct" if _isnum(own_m.get("margin_pct"))
        else "commercial.margin_by_qty" if cm.get("margin_by_qty") else "commercial.margin_pct")
    mj = min_job_for_type(rc, s)
    if mj:
        add("Min job", "Smallest order value you run", f"₹{mj:,}", "carton.min_job_value" if _isnum(own_m.get("min_job_value")) else "making.min_job_value")
    add("GST", "GST on the order", f"{cm['gst_pct']:g}%", "commercial.gst_pct")
    return v


def _debug_nodes(rc, typ):
    """16 Dec (PRICE_WORKING_MATRIX W5): [card, what priced it, summary | detail | rates] for this box type's own Quotation cards."""
    import catalog                                    # catalog imports pricing: read here, not at load
    modes = rc.get("modes") or {}
    rows = []
    for n in quote_tree.TREE:
        if n.get("tab") != typ or n.get("hidden") or (n.get("when") and not catalog.shown(n["when"], rc)):
            continue
        if n["kind"] == "tick":
            quick = modes.get(n["id"]) == "simple"
            rows.append([n["title"], "your Quick rates" if quick else "your In detail rates", "summary" if quick else "detail"])
        else:
            rows.append([n["title"], "your rates for each kind you offer", "rates"])
    return rows


def _debug_vars_rigid(out, s, rc):
    """The inputs behind a rigid box's working: [symbol, meaning, value, path] (as _debug_vars)."""
    sel, c, r = out["selected"], out["selected"]["calc"], _rigid_rc(rc)
    q, cm, mk = sel["qty"], rc["commercial"], c["make"]
    v = []
    add = lambda *x: v.append(list(x))
    add("L × W × H", "Inside size of the box", " × ".join(f"{x:g}" for x in s["inner_dims"]) + " mm", None)
    add("Qty", "Quantity", f"{q:,} boxes", None)
    add("Design", "Rigid design (sets the parts)", str(s.get("design")), None)
    kind = "kappa" if s.get("board_kind") == "kappa" else "greyboard"
    gk = _gb_key(s["greyboard_mm"])
    add("Board", f"{c['gb_label']}, {c['gb_kg_m2'] * 1000:,.0f} g/m²", f"₹{c['gb_per_kg']:g}/kg", f"rigid.{kind}.{gk}.per_kg")
    add("Board sheet", "Greyboard sheets you buy", " · ".join(" × ".join(f"{x:g}" for x in g_) for g_ in greyboard_sheets(rc)) + " mm", "rigid.board_sheets")
    if c["board_freight_pct"]:
        add("Board freight", "Inward freight on greyboard", f"{c['board_freight_pct']:g}%", "rigid.board_freight_pct")
    add("Turn-in", "Wrap folded over each edge", f"{_num(r.get('turn_in_mm')):g} mm", "rigid.turn_in_mm")
    wr = c["wrap"]
    if c["bought_wrap"]:
        add("Printed wrap", "A printed sheet bought in", f"₹{c['printed_wrap_per_sheet']:g} a sheet", "rigid.printed_wrap_per_sheet")
    else:
        add("Wrap", wr["label"], f"₹{_num(wr.get('rate')):g} " + {"kg": "per kg", "m2": "per m²", "sheet": "a sheet"}.get(wr.get("unit"), ""), f"rigid.wraps.{s['wrap']}")
    w = sel.get("wastage") or {}
    if c["cmode"]:
        add("Wastage", f"A share of the box cost, at {q:,} boxes", f"{w.get('cost_pct', 0):g}%",
            "rigid.wastage.cost_by_qty" if (r.get("wastage") or {}).get("cost_by_qty") else "rigid.wastage.cost_pct" if _isnum((r.get("wastage") or {}).get("cost_pct"))
            else "materials.wastage.cost_pct")
    else:
        add("Running wastage", "On wrap and greyboard sheets", f"{c['wpct'] * 100:g}%", "rigid.wastage.run_pct" if c["smode"] else "rigid.wrap_waste_pct")
    if mk["mrate"] is not None:
        add("Making", "Your all-in rate a box for this design", mk["mlabel"], "rigid.make_per_box_by_design")
    else:
        add("Wrapping", "By hand, a piece, by wrap size (small / medium / large)", " · ".join(f"{k} ₹{_num(x):g}" for k, x in (r.get("hand") or {}).get("wrap_per_shell", {}).items()),
            "rigid.hand.wrap_per_shell")
        add("Board cutting", "Set-up a job · a piece", f"₹{c['board_cut_setup']:g} · ₹{c['board_cut_per_piece']:g}", "rigid.hand.board_cut_per_piece")
        if mk["setting"] != "hand":
            add("Machine line", "Set-up a job · a wrapped piece", f"₹{mk['mach_setup']:g} · ₹{mk['mach_per_shell']:g}", "rigid.machine.per_shell")
    add("Margin", f"Your margin on rigid boxes at {q:,} boxes", f"{margin_for_type(rc, s, q):g}%",
        "rigid.margin_by_qty" if r.get("margin_by_qty") else "rigid.margin_pct" if _isnum(r.get("margin_pct")) else "commercial.margin_pct")
    mj = min_job_for_type(rc, s)
    if mj:
        add("Min job", "Smallest order value you run", f"₹{mj:,}", "rigid.min_job_value" if _isnum(r.get("min_job_value")) else "making.min_job_value")
    add("GST", "GST on the order", f"{cm['gst_pct']:g}%", "commercial.gst_pct")
    return v


def _debug_trace_rigid(out, s, rc):
    """16 Dec (PRICE_WORKING_MATRIX): a rigid box's working in the same sections as a corrugated box or a carton: each part, the
    greyboard and wrap sheets, each material from its own price unit, each step, and the wrap cutters and making options compared."""
    f = lambda x, d=2: f"{x:,.{d}f}"
    rs = lambda x, d=2: f"₹{f(x, d)}"
    mm = lambda m: " × ".join(f"{x:,.1f}".rstrip("0").rstrip(".") for x in m) + " mm"      # U4: to 0.1 mm
    sel = out["selected"]
    c, q = sel["calc"], sel["qty"]
    secs = []

    def sec(title, rows):
        secs.append({"title": title, "rows": [x for x in rows if x]})
    secs.append({"title": "Variables used", "vars": _debug_vars_rigid(out, s, rc)})
    secs.append({"title": "Costing by node", "rows": _debug_nodes(rc, "rigid")})
    parts = c["parts"]
    # 16 Dec (PRICE_WORKING_MATRIX §7): every size with the rule that made it, written by the geometry as it applied the rule
    g1 = lambda v: f"{round(v, 1):g}"                                                     # noqa: E731
    # 17 Dec (user): only the settings this design uses. Lid clearance: a lid or sleeve over a base (lid and base, hinged lid, drawer,
    # shoulder box); cover overhang and hinge play: the hinged covers (book, collapsible, double door)
    r_ = _rigid_rc(rc)
    d_ = c.get("design") or s.get("design")
    bits = [f"greyboard {g1(c['t'])} mm", f"turn-in {g1(c['turn_in'])} mm"]
    if d_ in ("R-LID", "R-LIDF", "R-HINGE", "R-DRAW", "R-NECK"):
        bits.append(f"lid clearance {g1(c['clear'])} mm each side")
    if d_ in RIGID_FLAP:
        ol_, od_, hp_ = (r_.get(k) for k in ("cover_overhang_len_mm", "cover_overhang_dep_mm", "hinge_play_mm"))
        bits += [f"cover overhang {g1(ol_ if _isnum(ol_) else rigid_geo.COVER_OVERHANG)} mm each end, {g1(od_ if _isnum(od_) else rigid_geo.COVER_OVERHANG)} mm front",
                 f"hinge play {g1(hp_ if _isnum(hp_) else rigid_geo.HINGE_EXTRA)} mm"]
    if d_ in ("R-DRAW", "R-NECK"):
        so_ = r_.get("sleeve_overlap_mm")
        bits.append(f"sleeve overlap {g1(so_ if _isnum(so_) else rigid_geo.SLEEVE_OVERLAP)} mm")
    rows = [["Your settings", " · ".join(bits) + " (Factory → Rigid)", f"inside {mm(s['inner_dims'])}"]]
    for p in parts:
        rows += [list(h) for h in p.get("how") or []]
    sec("1 · Box size", rows)

    def sheet_row(name, piece_mm, lay, bought):
        m_ = lay.get("margins") or {}
        if (lay.get("override") and not lay.get("own_ups") and lay.get("margins") is None) or lay.get("cols") is None:
            return [name, "the sheet and ups typed for this quote", f"{lay['ups']} up on {mm(lay['sheet_mm'])}"]
        if lay.get("override"):
            name += " (yours)"
        gap, trim, grip = m_.get("gap", 0), m_.get("trim", 0), m_.get("gripper", 0) or 0
        a, b = (piece_mm[1], piece_mm[0]) if lay.get("rotated") else (piece_mm[0], piece_mm[1])
        cols, rws = lay["cols"], lay["rows"]
        wid = cols * a + (cols - 1) * gap + 2 * trim
        lng = rws * b + (rws - 1) * gap + 2 * trim + grip
        expr = (f"{cols} across × {rws} along" + (" (piece turned)" if lay.get("rotated") else "") + " · "
                f"width {cols} × {g1(a)} + {cols - 1} × {g1(gap)} gap + 2 × {g1(trim)} trim = {g1(wid)} · "
                f"length {rws} × {g1(b)} + {rws - 1} × {g1(gap)} gap + 2 × {g1(trim)} trim" + (f" + {g1(grip)} gripper" if grip else "") + f" = {g1(lng)}")
        sw, sh = lay["sheet_mm"]
        if lay.get("standard_sheet_in"):
            si = lay["standard_sheet_in"]
            expr += f" · fits your {si[0]:g} × {si[1]:g} in sheet"
        elif abs(sw - wid) > 0.6 or abs(sh - lng) > 0.6:
            expr += f" · your press's smallest sheet is {mm(lay.get('press_min_mm') or [sw, sh])}"
        elif bought:
            expr += f" · cut from your {mm(bought)} sheet"
        elif lay.get("press_max_mm"):
            expr += f" · the sheet is cut to this size (your press takes up to {mm(lay['press_max_mm'])})"
        return [name, expr, f"{lay['ups']} up on {mm(lay['sheet_mm'])}"]
    gsheets = greyboard_sheets(rc)                    # SHEETS_MATRIX S6: every greyboard sheet you buy (or the largest you can get)
    bought = gsheets[0][:2]
    rows = [["Greyboard sheets" + (" (largest you can get)" if sheets_mode(rc, "greyboard") == "range" else " you buy"),
             "Factory → Rigid → Sheets and settings", " · ".join(mm(x) for x in gsheets)]]
    rows += [sheet_row(f"{p['name']}: board", p["board_mm"], p["board"], p["board"].get("bought_mm") or bought) for p in parts if p["board"]]
    rows += [sheet_row(f"{p['name']}: wrap", p["wrap_mm"], p["wrap"], None) for p in parts if p["wrap"]]
    rows.append("Each piece uses the layout with the least sheet a box among those that fit.")
    sec("2 · Sheet and ups", rows)
    gsm = c["gb_kg_m2"] * 1000
    wr = c["wrap"]
    if c["bought_wrap"]:
        wrow = ["Printed wrap", f"₹{c['printed_wrap_per_sheet']:g} a printed sheet (bought in)", rs(c["printed_wrap_per_sheet"]) + " a sheet"]
    elif wr.get("unit") == "kg":
        wrow = [wr["label"], f"{_num(wr.get('gsm')):g} g/m² × ₹{_num(wr.get('rate')):g}/kg ÷ 1000", f"₹{f(wr['m2_rate'], 3)}/m²"]
    elif wr.get("unit") == "sheet":
        wrow = [wr["label"], f"₹{_num(wr.get('rate')):g} a sheet ÷ its m²", f"₹{f(wr['m2_rate'], 3)}/m²"]
    else:
        wrow = [wr["label"], "your ₹ per m²", f"₹{f(wr['m2_rate'], 3)}/m²"]
    sec("3 · Board per m²", [
        [c["gb_label"], f"{gsm:,.0f} g/m² × ₹{c['gb_per_kg']:g}/kg ÷ 1000", f"₹{f(gsm * c['gb_per_kg'] / 1000, 3)}/m²"],
        ["Greyboard weight", f"{gsm:,.0f} g/m² ÷ 1000", f"{f(c['gb_kg_m2'], 3)} kg/m²"], wrow])
    rows = []
    for p in parts:
        if p["board"]:
            rows.append([f"{p['name']}: greyboard sheets", f"⌈{q:,} × {p['count']} ÷ {p['board']['ups']} up⌉", f"{p['board']['sheets']:,}"])
    rows += [["Greyboard sheets", " + ".join(f"{p['board']['sheets']:,}" for p in parts if p["board"]), f"{c['board_sheets']:,}"],
             ["Greyboard area and weight", f"{f(c['board_m2'], 1)} m² × {f(c['gb_kg_m2'], 3)} kg/m²", f"{f(c['board_kg'], 1)} kg"]]
    for p in parts:
        if p["wrap"]:
            rows.append([f"{p['name']}: wrap sheets", f"{q:,} × {p['count']} ÷ {p['wrap']['ups']} up", f(p["wrap"]["net"], 1)])
    rows += [["Set-up sheets", " + ".join(f"{lb} = {n:g}" if "×" in lb else f"{lb} {n:g}" for lb, n in c["setup_parts"]) or "none", f"{c['setup_sheets']:,}"],
             ["Press sheets run", f"⌈{f(c['net_sheets'], 1)} × (1 + {c['wpct'] * 100:g}%)⌉ + {c['setup_sheets']:,}", f"{c['psheets']:,}"],
             ["Wrap area", f"{c['psheets']:,} × {f(c['avg_m2'], 4)} m²", f"{f(c['parea'], 1)} m²"]]
    sec("4 · Sheets", rows)
    gb_expr = f"{f(c['board_kg'], 1)} kg × ₹{c['gb_per_kg']:g}/kg" + (f" × {c['bwaste']:g} board waste" if c["bwaste"] != 1 else "") \
        + (f" × (1 + {c['board_freight_pct']:g}% freight)" if c["board_freight_pct"] else "")
    sec("5 · Material cost", [
        ["Greyboard", gb_expr, rs(c["greyboard"], 0)],
        ["Wrap paper", f"{c['psheets']:,} sheets × ₹{c['printed_wrap_per_sheet']:g}" if c["bought_wrap"] else f"{f(c['parea'], 1)} m² × ₹{f(wr['m2_rate'], 3)}/m²",
         rs(c["paper"], 0)],
        ["Hinge strip (plain paper)" if c.get("design") == "R-HINGE" else "Cover liner", f"{q:,} × {f(c['liner_m2'], 4)} m² × your liner rate", rs(c["liner"], 0)] if c["liner"] else None,
        ["Inside lining", f"{q:,} × {f(c['inside_m2'], 4)} m² + running waste", rs(c["inside"], 0)] if c["inside"] else None])
    mk = c["make"]

    def note(r):                                       # a step's own working, where the engine's line holds more than one thing
        if r["op"] == "Cut greyboard":
            return f"{rs(c['greyboard'], 0)} greyboard (section 5)" + (f" + ₹{c['board_cut_setup']:g} set-up + {q * c['board_pieces']:,} pieces × ₹{c['board_cut_per_piece']:g}"
                                                                     if c["bcut"] else "")
        if r["op"] == "Wrap paper":
            return f"section 5, {c['psheets']:,} press sheets"
        if r["op"] == "Wrap by hand" and not mk["by_minutes"]:
            per = " + ".join(f"{b_['name']} ₹{b_['rate']:g} ({b_['band']})" + (f" × {b_['count']}" if b_["count"] > 1 else "") for b_ in mk["bands"])
            return f"{q:,} × ({per})" + (f" × {mk['hf']:g} for the wrap" if mk["hf"] != 1 else "") \
                + (f" + {q * mk['shells_stayed']:,} trays × ₹{mk['stay_rate']:g} corner stays" if mk["stay_rate"] and mk["shells_stayed"] else "")
        if r["op"] == "Wrap by hand":
            return f"{q:,} boxes × {mk['mins']:g} min × {mk['band_factor']:g} for the box size × ₹{_num(mk['day_wage']):g} a day ÷ 480 min" + (f" × {mk['hf']:g} for the wrap" if mk["hf"] != 1 else "")
        if r["op"] == "Wrap on the machine line":
            return f"₹{mk['mach_setup']:,.0f} set-up + {q * mk['wrapped_pieces']:,} pieces × ₹{mk['mach_per_shell']:g}" + (f" (minimum ₹{mk['mach_min']:,.0f})" if mk["mach_min"] else "")
        if r["op"] == "Wrap glue":
            return f"{q:,} boxes × {f(c['glue_m2'], 4)} m² wrapped and lined × ₹{c['glue_rate']:g}/m²"
        if r["op"] == "Lining":
            return "section 5" + (", with fitting" if c["fit_in"] else "")
        if r["op"] == "Print wraps" and str(r.get("note") or "").endswith("-colour rate"):     # 22 Dec (live check A2): the ₹ a box rate, as priced
            return f"{q:,} boxes × {r['note'].split(',')[0]}"
        if r["op"] == "Rejected at QC" and c["reject_pct"]:
            return f"{rs((r.get('run_inr') or 0) * 100 / c['reject_pct'], 0)} cost so far × {c['reject_pct']:g}%"
        su, rn, u = r.get("setup_inr") or 0, r.get("run_inr") or 0, r.get("units") or 0
        if u and rn:                                   # every other step: its units × the rate a unit (as a corrugated step reads)
            word = {"diecut": "blanks", "guillotine": "blanks", "plotter": "sheets", "offset": "sheets", "screen": "sheets", "digital": "sheets",
                    "laminate": "sheets", "varnish": "sheets", "foil": "boxes", "vgroove": "grooves", "rigid_machine": "pieces"}.get(r["machine"],
                                                                                                                         "boxes" if u == q else "pieces")
            return (f"₹{su:,} set-up + " if su else "") + f"{u:,} {word} × ₹{rn / u:,.4g}"
        return None
    extra = []
    if len(c["cut_cands"]) > 0:                        # W4: every ticked wrap cutter, its ₹ (die included unless reused or not charged)
        extra.append(["Wrap cutting (cheapest)", " vs ".join(f"{x['label']} {rs(x['run'] + x['die'], 0)}" + (" incl. die" if x["die"] else "") for x in c["cut_cands"]),
                      RIGID_CUT_NAME.get(c["cut_used"], c["cut_used"] or "–")])
    if mk["mrate"] is not None:
        extra.append(["Making", f"your all-in rate: {mk['mlabel']}", "your rate"])
    else:
        opts = [f"hand {rs(mk['hand_total'], 0)}"] + ([f"machine line {rs(mk['mach_total'], 0)}" + ("" if mk["fits"] else " (box outside its sizes)")]
                                                    if mk["setting"] != "hand" else [])
        extra.append(["Making (cheaper)" if mk["setting"] == "both" else "Making", " vs ".join(opts), "machine line" if mk["use"] == "machine" else "hand"])
    _debug_tail(out, s, rc, sec, note=note, extra=extra)
    return secs


def _get_path(d, path):
    for k in path.split("."):
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def _ups_tried(out, s, rc, sel):
    """13 Dec: every ups that fits the sheet on the chosen route, with its landed ₹ a box (die or plates spread over the
    order) at this quantity: the cheapest is the one used. A row [label, expression, result] or None."""
    try:
        route, src, q = out["route"], out.get("board_source") or "reels", sel["qty"]
        ours_s = {k: v for k, v in s.items() if k != "sheet_override"}       # 17 Dec: our options are listed beside the factory's own layout too
        lays = sorted(layout_options(ours_s, rc, out["geometry"], route), key=lambda l: l["ups"])
        def order(l, s_=ours_s):                       # DIE_SEPARATE_MATRIX P4: boxes + one-time, never tooling spread a box
            a_ = _at_quantity(q, s_, rc, out["geometry"], l, out["board"], route, src)
            return a_["per_box"] * q + a_.get("one_time_total", 0)
        got = [(l["ups"], l["sheet_mm"], order(l)) for l in lays]
        if not got:
            return None
        best = min(got, key=lambda x: (x[2], -x[0]))
        sz = lambda m: f"{m[0]:.0f} × {m[1]:.0f} mm"                       # 16 Dec: each option named by its sheet
        tried = " · ".join(f"{u} up on {sz(m)} ₹{v:,.0f}" for u, m, v in got) if len(got) > 1 else f"only {got[0][0]} up fits your sheet and press"
        mine = out.get("layout") or {}
        if mine.get("own_ups"):
            tried += f" · yours: {mine['ups']} up on {sz(mine['sheet_mm'])} ₹{order(mine, s):,.0f}"
        return ["Ups tried (order total)", tried, f"{best[0]} up on {sz(best[1])} (cheapest, our pick)"]
    except Exception:                                 # the working never breaks over this line
        return None


NODE_SIDES = [   # id, title, what the summary stands for, what the detail is
    ("conversion", "Conversion", "one ₹/kg for corrugation and every machine, by quantity", "corrugation and each machine, from the dieline"),
    ("paper_extras", "Paper extras", "kraft only, our take-up; starch inside conversion", "your light-paper bands, white-top by BF, take-up and starch"),
    ("slotting", "Slotting and creasing", "one combined pass", "each machine you ticked"),
    ("joining", "Joining", "one ₹ a box for any joint, by quantity", "each joint from its own rate"),
    ("printing", "Printing", "each method has its own rates (not switched)", "plates, make-ready and run for your method"),
    ("punching", "Punching", "₹ a sheet by quantity, die inside or one-time", "die, make-ready, punching run, segregation"),
    ("wastage", "Wastage", "a % of cost by quantity", "set-up sheets and running % by machine"),
    ("sheet_size", "Sheet and size", "our standard trim, gap and flaps", "your trim, gap, gripper and flaps"),
    ("packing", "Packing", "inside conversion", "₹ a box"),
]


def _debug_modes(rc, s):
    """[title, what priced it, summary | detail] for the parts of this quote the tree has a choice for."""
    modes = rc.get("modes") or {}
    rows = []
    for nid, title, simple, detail in NODE_SIDES:
        if nid == "printing" and s.get("print_method") == "none":
            continue
        on = modes.get(nid) == "simple"
        rows.append([title, simple if on else detail, "summary" if on else "detail"])
    return rows

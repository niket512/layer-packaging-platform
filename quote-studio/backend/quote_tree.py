"""Quotation as a tree (13 Dec 2026). The spec is research/factory-feedback/QUOTATION_TREE_2026-12-13.md.

A node is one of:
  tick   a summary on top and a detail below it; "☐ In detail" picks which side prices the job (the other is greyed, kept)
  group  a heading whose children are always in use
and holds leaves (one input each) and nested nodes, so a detail can hold ticks of its own.

This file is data only. build() resolves each leaf's label, unit and show-condition from today's RATE_SECTIONS and
OPERATIONS, so nothing is typed twice. Leaves marked new=True are paths the engine does not read yet (phase P1).
RATE_SECTIONS stays the source for validation, Monthly prices and Factory & capability; this tree is what Quotation
will draw (phase P2).
"""

# ---------------------------------------------------------------- builders (plain dicts, JSON-safe)


def L(path, qty=False, label=None, unit=None, key="value", base=None, always=False, when=None):
    """An input that exists today. qty: one cell per quantity column, stored as slabs [{min_qty, <key>}]; base: the single
    value the first column writes (its own leaf, drawn inside the row). label/unit: only where today's catalog has none. when: its own show condition."""
    d = {"path": path, "qty": qty, "label": label, "unit": unit, "key": key, "base": base, "always": always}
    if when:
        d["when"] = when
    return d


def NEW(path, label, unit, qty=False, key="value", base=None, when=None, always=False):
    """An input the engine reads since P1 but Quotation does not show yet. when: its own show condition; always: priced on both sides of its tick."""
    return {"path": path, "qty": qty, "label": label, "unit": unit, "key": key, "base": base, "when": when, "new": True, "always": always}


def OPS(key, only=None, qty=(), always=False):
    """Every field of one operation (catalog.OPERATIONS); only: a subset; qty: the ones given per quantity column; always: priced
    on both sides of its tick (the combined slotting pass and the stitching rate a joint also count on detail), never greyed."""
    return {"ops": key, "only": list(only) if only else None, "qty": list(qty), "always": always}


def T(id, title, tab, summary=(), detail=(), when=None, note=None, mode=None, also=None, hidden=False, pointer=None):
    """tick node. note: a read-only summary line when there is nothing to type. mode: the existing key the tick writes
    ({"path", "simple", "detail"}); None: it writes modes.<id>."""
    return {"kind": "tick", "id": id, "title": title, "tab": tab, "summary": list(summary), "detail": list(detail),
            "when": when, "note": note, "mode": mode, "also": also, "hidden": hidden, "pointer": pointer}


def G(id, title, tab, children, when=None, also=None, hidden=False, pointer=None):
    """group node. pointer: for a node another tab already draws, the one grey line a second tab shows instead (maker.js)."""
    return {"kind": "group", "id": id, "title": title, "tab": tab, "children": list(children), "when": when, "also": also, "hidden": hidden,
            "pointer": pointer}


REELS = "board_source=reels|board_source=both"
WHITE = "capability.outside_faces~white_top|capability.outside_faces~duplex_grey|capability.outside_faces~duplex_white|capability.inside_faces~white_top|capability.inside_faces~duplex_grey|capability.inside_faces~duplex_white"      # 16 Dec (FIXLIST 3.2): the white papers offered, not the old board colours
# 15 Dec: carton cutting methods (Factory → Carton line). None ticked = flat die (the engine's rule), so: flat ticked, or nothing ticked
# The page's card always has the list written out (pricing.card_for_form), so each group follows its own tick: nothing ticked, nothing shows
# 15 Dec (R3): Rigid's printing rates apply only when the wraps are printed here: not "bought printed", or bought with no sheet price yet
# (the engine then still prints in-house, so those rows are not dead). "!path" = blank.
RIGID_PRINTS_HERE = "rigid.wrap_printed!=bought|!rigid.printed_wrap_per_sheet"
INSERTS_CORR = "capability.inserts_by_type.corrugated~partition|capability.inserts_by_type.corrugated~divider|capability.inserts_by_type.corrugated~insert|capability.inserts_by_type.corrugated~diecut_tray|capability.inserts_by_type.corrugated~paperboard|capability.inserts_by_type.corrugated~foam|capability.inserts_by_type.corrugated~epe|capability.inserts_by_type.corrugated~eva|capability.inserts_by_type.corrugated~pulp|capability.inserts_by_type.corrugated~honeycomb"     # 15 Dec (Factory matrix D1): any insert kind offered
INSERTS_CARTON = "capability.inserts_by_type.carton~partition|capability.inserts_by_type.carton~divider|capability.inserts_by_type.carton~insert|capability.inserts_by_type.carton~diecut_tray|capability.inserts_by_type.carton~paperboard|capability.inserts_by_type.carton~foam|capability.inserts_by_type.carton~epe|capability.inserts_by_type.carton~eva|capability.inserts_by_type.carton~pulp|capability.inserts_by_type.carton~honeycomb"
CUT_FLAT = "carton.cut_methods~flat"
RIGID_OWN_MAKING = "modes.rigid_making!=simple"      # 15 Dec (rigid cutting): a Quick Making rate is all in, board cutting and grooving included
CUT_DIE = "carton.cut_methods~flat|carton.cut_methods~rotary"     # a method that uses a die (flat or rotary)
PRINTS = "capability.print_methods~flexo|capability.print_methods~offset|capability.print_methods~digital|capability.print_methods~screen"

# ---------------------------------------------------------------- the tree

TREE = [
    # ===== Corrugated ==========================================================================================
    G("board", "Board", "corrugated", [
        G("paper_prices", "Paper prices", "corrugated", [
            L("materials.paper_bf"),
            L("board_rates.unit"), L("board_rates.ply_3"), L("board_rates.ply_5"), L("board_rates.ply_7"), L("board_rates.ply_9"),
            L("board_rates.inward_freight_pct"),
            L("materials.kraft_shade_extra"),
            L("materials.white_top_per_kg"),      # 16 Dec (DUPLEX_KINDS M10): white-top's own price
            L("materials.duplex_grey_per_kg"), L("materials.duplex_white_back_per_kg"),      # 16 Dec (DUPLEX_KINDS): each back its own price
            L("materials.white_top_by_bf"), L("materials.duplex_grey_by_gsm"), L("materials.duplex_white_by_gsm"),      # 14 Dec: the papers' prices by BF, drawn by paperRows
            NEW("board_rates.white_top_pct", "White board bought as sheets, extra", "%", when=WHITE + "&board_source=sheets"),
            T("paper_extras", "Paper extras", "corrugated", note="Kraft only; take-up and starch GSM are set once under Factory & capability", when=REELS, detail=[
                L("materials.paper_gsm_extra"),
                L("materials.starch_per_kg"),
            ]),
        ]),
        G("grades", "Board thickness", "corrugated", [      # 19 Dec (BOARD_FROM_STOCK B1): only the thickness is left here
            L("geometry.caliper_mm"),                       # 19 Dec (BOARD_FROM_STOCK B1): no grades table
        ]),
    ]),

    T("conversion", "Conversion", "corrugated", when=REELS + "|board_source=sheets",
      mode={"path": "making.conversion_mode", "simple": "constant", "detail": "pieces"},
      summary=[NEW("making.conversion_by_qty", "Conversion, all in", "₹/kg", qty=True, base="making.conversion_per_kg"),
               L("making.conversion_per_kg"),
               # 19 Dec (CONVERSION_BY_JOB C1): optional rows by job type; blank = "Conversion, all in"
               NEW("making.conversion_mailer_by_qty", "Mailers and die-cut boxes", "₹/kg", qty=True),
               # 20 Dec (regression): shown by the walls ticked (a new factory's draft keeps default plies it never ticked)
               NEW("making.conversion_ply5_by_qty", "5-ply", "₹/kg", qty=True,
                   when="|".join(f"capability.flute_combos~{c}" for c in ("AA", "AB", "AC", "BB", "BC", "BE", "CC", "EB", "EE"))),
               NEW("making.conversion_ply7_by_qty", "7-ply and over", "₹/kg", qty=True,
                   when="|".join(f"capability.flute_combos~{c}" for c in ("AAA", "ABA", "ABC", "ACA", "BBB", "BBC", "BCB", "BCC", "CCC", "BCBC"))),
               L("making.microflute_extra_per_kg", always=True),   # 19 Dec (EFLUTE_EXTRA E1/E2): on top of either mode, never greyed
               NEW("making.conversion_includes_cutting", "Punching is inside my conversion rate", "bool"),
               NEW("making.conversion_includes_joining", "Joining is inside my conversion rate", "bool"),
               NEW("making.conversion_includes_packing", "Packing is inside my conversion rate", "bool")],
      detail=[
          G("corrugating", "Corrugating", "corrugated", [
              L("making.corrugation_by_qty", qty=True, unit="₹/kg", key="per_kg"), L("making.sheet_pasting_per_m2"), L("making.paster_sheets_hr"),
          ]),
          T("slotting", "Slotting and creasing", "corrugated",
            summary=[OPS("slot_crease", always=True)],
            detail=[OPS("cutter_creaser"), OPS("slotter"), OPS("creaser"), OPS("printer_slotter"), OPS("hole_punch")]),
          T("joining", "Joining", "corrugated",
            summary=[NEW("making.joint_per_box", "Any joint, per box", "₹/box", qty=True)],
            detail=[
                OPS("side_glue"), OPS("tape_joint"), OPS("lock_bottom"),
                T("stitching", "Stitching", "corrugated", summary=[
                    NEW("operations.stitch.unit", "Stitching priced", "stitch_unit", always=True, when="operations.stitch.offered"),      # 19 Dec (UNITS_FIX U1 / U2)
                    OPS("stitch", only=["per_box"], always=True),
                    NEW("operations.stitch.pins_per_joint", "Pins a joint (blank: we count them)", "pins", always=True, when="operations.stitch.offered"),
                    NEW("operations.stitch.pins_per_box", "Or pins a box", "pins", always=True, when="operations.stitch.offered")],        # 20 Dec (S3)
                  # 20 Dec (PINS_AND_PAPERS S1 / S2): pins priced per 1,000 or per kg of wire; four pin types; the unit's own rows only
                  detail=[NEW("operations.stitch.pin_unit", "Pins priced", "pin_unit", when="operations.stitch.offered"),
                          *[L(f"operations.stitch.{w}_per_1000", label=f"{lab} pins", unit="₹/1,000 pins", when="operations.stitch.pin_unit=1000&operations.stitch.offered")
                            for w, lab in (("gi", "GI"), ("copper", "Copper-coated"), ("brass", "Brass / copper"), ("nickel", "Nickel-coated"))],
                          *[L(f"operations.stitch.{w}_per_kg", label=f"{lab} wire", unit="₹/kg", when="operations.stitch.pin_unit=kg&operations.stitch.offered")
                            for w, lab in (("gi", "GI"), ("copper", "Copper-coated"), ("brass", "Brass / copper"), ("nickel", "Nickel-coated rust-proof"))],
                          L("operations.stitch.g_per_pin", label="Weight of a pin", unit="g", when="operations.stitch.pin_unit=kg&operations.stitch.offered"),
                          OPS("stitch", only=["pin_spacing_mm"])]),
            ]),
      ]),

    G("printing", "Printing", "corrugated", [
        G("flexo", "Flexo printing", "corrugated", [
            L("printing.flexo_per_1000"), L("printing.flexo_makeready"), L("printing.flexo_makeready_extra"), L("printing.flexo_plate_per_cm2"),
            L("step_minimums.flexo"), L("printing.flexo_pantone_setup"),
            NEW("printing.flexo_min_sheets", "Bill at least, sheets a colour", "sheets"),          # 15 Dec (PANEL_MATRIX 8.3): blank = off
        ]),
        G("board_offset", "Offset printing on board", "corrugated", [
            L("printing.board_offset_per_1000"), L("printing.board_offset_setup"), L("printing.board_offset_setup_extra"), L("printing.board_offset_plate"),
            NEW("printing.board_offset_min_sheets", "Bill at least, sheets a colour", "sheets"),      # 8.3: blank = the offset press's
            # 15 Dec: its own plate unit and second pass (blank = the offset press's), heavy coverage
            NEW("printing.board_offset_plate_unit", "Offset plate priced", "plate_unit"),
            NEW("printing.board_offset_extra_pass", "Second pass on the press", "₹/job"),
            NEW("printing.board_offset_pantone_setup", "Pantone ink, each", "₹/job", when="capability.pantone_by_type.corrugated"),
            NEW("printing.board_heavy_coverage_pct", "Heavy coverage (full-bleed print), extra", "% of the run"),
        ], when="capability.print_methods_by_type.corrugated~offset"),     # 16 Dec (C1): the one control
        G("digital", "Digital printing", "corrugated", [
            L("printing.digital_per_m2"), L("printing.digital_setup"), L("printing.digital_white_per_m2"),
        ]),
        G("screen", "Screen printing", "corrugated", [
            L("printing.screen_per_1000"), L("printing.screen_setup"), L("step_minimums.screen"), NEW("printing.screen_min_sheets", "Bill at least, sheets a colour", "sheets"),
        ]),
        NEW("printing.corr_proof_inr", "Proof, on a new design", "₹",
            when="capability.print_methods_by_type.corrugated~flexo|capability.print_methods_by_type.corrugated~offset|capability.print_methods_by_type.corrugated~digital|capability.print_methods_by_type.corrugated~screen"),
    ]),

    G("corr_finish", "Surface finish", "corrugated", [
        L("finishing.gloss_lam_per_m2"),
        L("finishing.matte_lam_per_m2"),
        L("finishing.soft_touch_per_m2"),
        L("finishing.thermal_per_m2"),
        L("finishing.pet_lam_per_m2"),
        L("finishing.varnish_per_m2"),
        L("finishing.uv_varnish_per_m2"),
        L("finishing.drip_off_per_m2"),
        L("finishing.uv_matte_per_m2"),
        L("finishing.food_grade_per_m2"),
        L("step_minimums.laminate"),
        L("step_minimums.varnish"),
        NEW("finishing.lam_setup", "Lamination set-up", "₹ a job", when="capability.finishes_by_type.corrugated~gloss_lam|capability.finishes_by_type.corrugated~matte_lam|capability.finishes_by_type.corrugated~soft_touch|capability.finishes_by_type.corrugated~thermal|capability.finishes_by_type.corrugated~pet_lam"), NEW("finishing.coat_setup", "Coating set-up", "₹ a job", when="capability.finishes_by_type.corrugated~varnish|capability.finishes_by_type.corrugated~uv_varnish|capability.finishes_by_type.corrugated~drip_off|capability.finishes_by_type.corrugated~food_grade|capability.finishes_by_type.corrugated~uv_matte"),     # 16 Dec (FIXLIST 4.6)
    ]),
    G("corr_effects", "Effects", "corrugated", [
        L("finishing.spot_uv_block"),
        NEW("finishing.spot_uv_unit", "Spot UV run priced", "spot_uv_unit", when="capability.extras_by_type.corrugated~spot_uv"),   # 19 Dec (UNITS_FIX U4)
        L("finishing.spot_uv_per_m2"),
        L("finishing.cold_foil_block"),
        L("finishing.cold_foil_per_1000"),
        L("finishing.emboss_block"),
        L("finishing.emboss_per_1000"),
        L("finishing.deboss_block"),
        L("finishing.deboss_per_1000"),
        L("finishing.metallic_ink_setup"),
        L("finishing.metallic_ink_per_1000"),
        L("finishing.raised_uv_block"),
        L("finishing.raised_uv_per_1000"),
        L("finishing.textured_block"),
        L("finishing.textured_per_1000"),
        L("step_minimums.spot_uv"),
        L("step_minimums.foil"),
        L("step_minimums.emboss"),
        L("step_minimums.metallic_ink"),
        T("hot_foil", "Hot foil", "corrugated", when="capability.extras_by_type.corrugated~foil",
          summary=[NEW("finishing.foil_per_1000", "Hot foil run", "₹/1,000"), NEW("finishing.foil_block", "Foil block", "₹")],
          detail=[L("finishing.foil_per_sq_in"), L("finishing.foil_block_per_sq_in"), L("finishing.foil_min_block")]),
    ]),
    T("punching", "Punching and cutting", "corrugated",
      summary=[NEW("operations.die_cut.simple_per_sheet_by_qty", "Punching, per sheet", "₹/sheet", qty=True, when="need:die_cut"),
               NEW("operations.die_cut.simple_die", "Die, one-time (blank: inside the sheet rate)", "₹", when="need:die_cut")],
      detail=[
          # 15 Dec (panel matrix R6): the same groups as Mono carton's Cutting: Flat die, Rotary die, Digital cutting, then stripping (every method)
          G("die_flat", "Flat die", "corrugated", when="need:die_cut&operations.die_cut.offered", children=[
              OPS("die_cut", only=["die_base", "cut_per_inch", "crease_per_inch", "perf_per_inch", "setup", "per_1000", "segregation_per_1000"]),
              OPS("die_cut", only=["per_kg"]),        # corrugated only: a run per kg of board (cartons run per sheet)
          ]),
          G("rotary", "Rotary die", "corrugated", [OPS("rotary_die")], when="need:rotary_die&operations.rotary_die.offered"),      # each method: only
          G("digital_cut", "Digital cutting", "corrugated", [OPS("digital_cut")], when="need:digital_cut&operations.digital_cut.offered"),  # when it is run
          OPS("strip"),
      ]),

    # 15 Dec (panel matrix M2): Inserts, a rate table by kind. Bought kinds at your price; kinds made here (partition, die-cut insert,
    # paperboard) are priced from your board and Cutting. Mono carton shows the bought rows inside its own Inserts card.
    G("corr_inserts", "Inserts", "corrugated", [
        L("bought_inserts.unit"), L("bought_inserts.foam"), L("bought_inserts.epe"), L("bought_inserts.eva"),
        L("bought_inserts.pulp"), L("bought_inserts.honeycomb"),
        OPS("hand_assembly", only=["per_box"], always=True),     # 15 Dec (Factory matrix D5): the fitting rate; no machine tick (always shown)
    ], when=INSERTS_CORR),
    T("corr_packing", "Packing", "corrugated",
      summary=[NEW("making.packing_by_qty", "Packing, per box", "₹ a box", qty=True, base="making.packing_per_box"),     # 19 Dec (PACKING_BY_QTY)
               L("making.packing_per_box")],
      detail=[NEW("making.packing.labour_per_box", "Packing labour", "₹ a box"),
              NEW("making.packing.shrink_per_bundle", "Shrink-wrap, a bundle", "₹"), NEW("making.packing.per_bundle", "Boxes in a bundle", "boxes"),
              NEW("making.packing.shipper_inr", "Shipper carton", "₹"), NEW("making.packing.per_shipper", "Boxes in a shipper", "boxes")]),

    # ===== Mono carton =========================================================================================
    # 15 Dec (mono v3, research/factory-feedback/BUILD_MONO_CARTON_V3.md): shop-floor order. The set-once settings (sheet sizes, press and
    # carton sheet margins, glue flap, folder-gluer limits) are in Factory & capability → Carton line.
    # 15 Dec (mono v4, AUDIT_MONO_CARTON_PANEL.md): every component is the carton's own card, in shop-floor order. A blank carton rate keeps
    # the shared one (a saved card prices as it did); "Same as Corrugated" copies them in.
    # 15 Dec (mono v5, the aligned model): every component card is one Quick/Full tick. Quick = the owner's rates; "In detail" adds the parts.
    # 15 Dec (panel matrix, PANEL_MATRIX.md): Board is a price list (R2); freight and sheeting are rows, as Corrugated's inward freight
    G("carton_board", "Board", "carton", [
        L("carton.boards"),
        NEW("carton.board_freight_pct", "Inward freight on board", "%"), NEW("carton.sheeting_per_kg", "Sheeting reels into sheets", "₹/kg"),
        T("metallic", "Metallic board", "carton", note="Not offered", detail=[
            L("finishing.metallic_paper_unit"), L("finishing.metallic_paper_premium"),
        ]),
    ]),

    # 15 Dec (mono v5): Printing reads as Corrugated's: one table, a row a method (plate, make-ready, run, minimum, other), no Quick/Full;
    # the offset extras that don't fit a column are rows under it (maker.js cartonPrintSheet)
    G("carton_print", "Printing", "carton", [
        G("carton_offset", "Offset printing", "carton", [
            L("printing.offset_plate", label="Plate, per colour"), L("printing.offset_makeready"), L("printing.offset_makeready_extra"), L("printing.offset_per_1000"),
            L("step_minimums.offset"), L("printing.pantone_setup"), L("printing.offset_slabs"), L("printing.offset_plate_unit"),
            L("printing.offset_extra_pass"), NEW("printing.offset_min_sheets", "Bill at least, sheets a colour", "sheets"),
            NEW("printing.heavy_coverage_pct", "Heavy coverage (full-bleed print), extra", "% of the run"),
            NEW("printing.uv_offset_pct", "UV inks on metallic board, extra", "% of the run"),
            NEW("printing.inline_coat_per_1000", "Coating on the press (inline), instead of a coating pass", "₹/1,000 sheets"),
        ], when="capability.print_methods_by_type.carton~offset"),
        G("carton_digital", "Digital printing", "carton", [
            L("printing.digital_card_per_m2"), L("printing.digital_card_setup"),
            NEW("printing.digital_card_white_per_m2", "White under colour on kraft board", "₹/m²"),
        ], when="capability.print_methods_by_type.carton~digital"),
        G("carton_screen", "Screen printing", "carton", [
            L("printing.screen_card_setup"), L("printing.screen_card_per_1000"), L("step_minimums.screen_card"), NEW("printing.screen_card_min_sheets", "Bill at least, sheets a colour", "sheets"),
        ], when="capability.print_methods_by_type.carton~screen"),
        NEW("printing.proof_inr", "Proof, on a new design", "₹", when="capability.print_methods_by_type.carton~offset|capability.print_methods_by_type.carton~digital|capability.print_methods_by_type.carton~screen"),
    ]),

    G("carton_finish", "Surface finish", "carton", [
        NEW("carton.finish.gloss_lam_per_m2", "Gloss lamination", "₹/m²", when="capability.finishes_by_type.carton~gloss_lam"),
        NEW("carton.finish.matte_lam_per_m2", "Matte lamination", "₹/m²", when="capability.finishes_by_type.carton~matte_lam"),
        NEW("carton.finish.soft_touch_per_m2", "Soft-touch lamination", "₹/m²", when="capability.finishes_by_type.carton~soft_touch"),
        NEW("carton.finish.thermal_per_m2", "Thermal lamination", "₹/m²", when="capability.finishes_by_type.carton~thermal"),
        NEW("carton.finish.pet_lam_per_m2", "PET lamination", "₹/m²", when="capability.finishes_by_type.carton~pet_lam"),
        NEW("carton.finish.varnish_per_m2", "Water-based coating", "₹/m²", when="capability.finishes_by_type.carton~varnish"),
        NEW("carton.finish.uv_varnish_per_m2", "UV varnish", "₹/m²", when="capability.finishes_by_type.carton~uv_varnish"),
        NEW("carton.finish.drip_off_per_m2", "Drip-off UV", "₹/m²", when="capability.finishes_by_type.carton~drip_off"),
        NEW("carton.finish.uv_matte_per_m2", "UV matte coating", "₹/m²", when="capability.finishes_by_type.carton~uv_matte"),
        NEW("carton.finish.food_grade_per_m2", "Food-grade coating", "₹/m²", when="capability.finishes_by_type.carton~food_grade"),
        NEW("carton.minimums.laminate", "Lamination minimum", "₹/job"), NEW("carton.minimums.varnish", "Coating minimum", "₹/job"),
        NEW("carton.finish.lam_setup", "Lamination set-up", "₹ a job", when="capability.finishes_by_type.carton~gloss_lam|capability.finishes_by_type.carton~matte_lam|capability.finishes_by_type.carton~soft_touch|capability.finishes_by_type.carton~thermal|capability.finishes_by_type.carton~pet_lam"), NEW("carton.finish.coat_setup", "Coating set-up", "₹ a job", when="capability.finishes_by_type.carton~varnish|capability.finishes_by_type.carton~uv_varnish|capability.finishes_by_type.carton~drip_off|capability.finishes_by_type.carton~food_grade|capability.finishes_by_type.carton~uv_matte"),     # 16 Dec (FIXLIST 4.6)
    ]),

    G("carton_effects", "Effects", "carton", [
        NEW("carton.finish.spot_uv_block", "Spot UV screen", "₹", when="capability.extras_by_type.carton~spot_uv"),
        NEW("carton.finish.spot_uv_unit", "Spot UV run priced", "spot_uv_unit", when="capability.extras_by_type.carton~spot_uv"),   # 19 Dec (U4)
        NEW("carton.finish.spot_uv_per_m2", "Spot UV run", "₹", when="capability.extras_by_type.carton~spot_uv"),
        NEW("carton.finish.cold_foil_block", "Cold foil plate", "₹", when="capability.extras_by_type.carton~cold_foil"),
        NEW("carton.finish.cold_foil_per_1000", "Cold foil run", "₹/1,000", when="capability.extras_by_type.carton~cold_foil"),
        NEW("carton.finish.emboss_block", "Emboss block", "₹", when="capability.extras_by_type.carton~emboss"),
        NEW("carton.finish.emboss_per_1000", "Embossing run", "₹/1,000", when="capability.extras_by_type.carton~emboss"),
        NEW("carton.finish.deboss_block", "Deboss block", "₹", when="capability.extras_by_type.carton~deboss"),
        NEW("carton.finish.deboss_per_1000", "Debossing run", "₹/1,000", when="capability.extras_by_type.carton~deboss"),
        NEW("carton.finish.metallic_ink_setup", "Metallic ink set-up", "₹/job", when="capability.extras_by_type.carton~metallic_ink"),
        NEW("carton.finish.metallic_ink_per_1000", "Metallic ink run", "₹/1,000", when="capability.extras_by_type.carton~metallic_ink"),
        NEW("carton.finish.raised_uv_block", "Raised UV screen", "₹", when="capability.extras_by_type.carton~raised_uv"),
        NEW("carton.finish.raised_uv_per_1000", "Raised UV run", "₹/1,000", when="capability.extras_by_type.carton~raised_uv"),
        NEW("carton.finish.textured_block", "Texture plate", "₹", when="capability.extras_by_type.carton~textured"),
        NEW("carton.finish.textured_per_1000", "Textured effect run", "₹/1,000", when="capability.extras_by_type.carton~textured"),
        NEW("carton.minimums.spot_uv", "Spot UV minimum", "₹/job"), NEW("carton.minimums.foil", "Foil minimum", "₹/job"),
        NEW("carton.minimums.emboss", "Emboss minimum", "₹/job"), NEW("carton.minimums.metallic_ink", "Metallic ink minimum", "₹/job"),
        T("carton_foil", "Hot foil", "carton", when="capability.extras_by_type.carton~foil",
          summary=[NEW("carton.finish.foil_per_1000", "Hot foil run", "₹/1,000"), NEW("carton.finish.foil_block", "Foil block", "₹")],
          detail=[NEW("carton.finish.foil_per_sq_in", "Hot foil by area", "₹/sq in"), NEW("carton.finish.foil_block_per_sq_in", "Foil block by area", "₹/sq in"),
                  NEW("carton.finish.foil_min_block", "Foil block minimum", "₹")]),
    ]),

    # 16 Dec (LITHOLAM_OFF_MATRIX M5): a mono carton made On flute: its printed sheet pasted onto flute board. Quick: ₹ a carton; Full: the
    # pasting rate (₹/m² or a sheet), set-up and minimum. The same keys litho-lam used, so a saved value keeps its price
    T("carton_flute_paste", "Pasting onto flute", "carton", when="capability.materials~carton&capability.carton_backings~flute",
      summary=[NEW("making.litholam_per_box_by_qty", "Pasting onto flute, a carton", "₹ a carton", qty=True)],
      detail=[L("making.pasting_unit", label="Pasting priced"), L("making.pasting_per_m2", label="Pasting onto flute"),
              L("making.litholam_setup", label="Pasting set-up"), NEW("step_minimums.litholam", "Pasting minimum", "₹/job"),
              L("making.litholam_setup_sheets", label="Pasting set-up sheets", unit="sheets", always=True,
                  when="materials.wastage.mode!=cost&materials.wastage.mode!=stage")]),
    T("carton_die", "Cutting", "carton",          # 15 Dec (rigid cutting): Rigid has its own Cutting card (rigid_cut)
      # 15 Dec: each method's rows show only when it is ticked in Factory → Carton line (none ticked = flat die, as the engine prices it)
      summary=[NEW("carton.die_cut.simple_per_sheet_by_qty", "Punching, per sheet", "₹ a sheet", qty=True),
               NEW("carton.die_cut.simple_die", "Die, one-time", "₹", when=CUT_DIE)],
      detail=[G("carton_flat", "Flat die", "carton", [
                  L("carton.die_cut.die_base"), L("carton.die_cut.cut_per_inch"), L("carton.die_cut.crease_per_inch"),
                  NEW("carton.die_cut.perf_per_inch", "Perforation rule", "₹/inch"),
                  L("carton.die_cut.setup"), L("carton.die_cut.per_1000"), L("step_minimums.carton_die_cut"),
                  NEW("carton.die_cut.segregation_per_1000", "Blanking (separating cartons from the waste)", "₹/1,000 cartons"),
              ], when=CUT_FLAT),
              G("carton_rotary", "Rotary die", "carton", [
                  L("carton.rotary_die.die_base"), L("carton.rotary_die.rule_per_inch"), L("carton.rotary_die.setup"), L("carton.rotary_die.per_1000"),
              ], when="carton.cut_methods~rotary"),
              G("carton_digital_cut", "Digital cutting", "carton", [
                  L("carton.digital_cut.setup"), L("carton.digital_cut.per_sheet"),
              ], when="carton.cut_methods~digital"),
              NEW("carton.strip_per_1000", "Stripping cut-outs", "₹/1,000 cut-outs", when="carton.strip_offered"),
              NEW("carton.hang_tab_per_1000", "Hang-tab hole, a separate punching pass", "₹/1,000 cartons")]),     # blank: the die cuts it

    T("carton_window", "Window", "carton", also=["corrugated"], pointer="Window rates: under Mono carton", when="operations.window_patch.offered",
      summary=[NEW("carton.window_per_box_by_qty", "Window, per carton (film and patching)", "₹ a carton", qty=True)],
      detail=[OPS("window_patch"), NEW("step_minimums.window_patch", "Window patching minimum", "₹/job")]),

    # 15 Dec: each machine's rates show only while it is ticked in Factory → Mono carton → Machines you run (catalog.MACHINES "rates")
    T("carton_glue", "Gluing", "carton", when="carton.folder_gluer.offered|carton.hand_paste",
      summary=[NEW("carton.glue_per_box_by_qty", "Pasting, per carton", "₹ a carton", qty=True),
               NEW("carton.glue_includes_cutting", "Includes punching", "bool")],
      detail=[G("carton_folder_gluer", "Folder-gluer", "carton", [
                  L("carton.folder_gluer.setup"), L("carton.folder_gluer.per_1000"), L("step_minimums.folder_gluer"),
              ], when="carton.folder_gluer.offered"),
              G("carton_corner_gluing", "4- and 6-corner gluing", "carton", [
                  NEW("carton.folder_gluer.corner4_per_1000", "4-corner gluing, extra", "₹/1,000 cartons"),
                  NEW("carton.folder_gluer.corner6_per_1000", "6-corner gluing (hexagon), extra", "₹/1,000 cartons"),
              ], when="carton.folder_gluer.offered&carton.folder_gluer.corner_gluing"),
              G("carton_crash_lock", "Crash-lock bottoms", "carton", [L("carton.folder_gluer.lock_per_1000")],
                when="carton.folder_gluer.offered&carton.folder_gluer.crash_lock"),
              G("carton_hand_paste", "Hand pasting", "carton", [L("carton.hand_glue_per_box")], when="carton.hand_paste")]),

    # Inserts (M2): a rate table by kind. The carton's own fitting; the bought kinds are Corrugated's rows (drawn inside this card, or a
    # pointer line when the factory makes corrugated). Kinds made here are priced from the board and Cutting.
    # 15 Dec: Mono carton's own price for each bought insert kind (blank: Corrugated's, shown as "uses X"); made kinds follow its board and Cutting
    G("carton_inserts", "Inserts", "carton", [
        NEW("carton.bought_inserts.unit", "Bought inserts priced", "insert_unit", when="capability.inserts_by_type.carton~foam|capability.inserts_by_type.carton~epe|capability.inserts_by_type.carton~eva|capability.inserts_by_type.carton~pulp|capability.inserts_by_type.carton~honeycomb"),
        NEW("carton.bought_inserts.foam", "Foam insert", "₹", when="capability.inserts_by_type.carton~foam"),
        NEW("carton.bought_inserts.epe", "EPE foam insert", "₹", when="capability.inserts_by_type.carton~epe"),
        NEW("carton.bought_inserts.eva", "EVA foam insert", "₹", when="capability.inserts_by_type.carton~eva"),
        NEW("carton.bought_inserts.pulp", "Moulded pulp insert", "₹", when="capability.inserts_by_type.carton~pulp"),
        NEW("carton.bought_inserts.honeycomb", "Honeycomb insert", "₹", when="capability.inserts_by_type.carton~honeycomb"),
        NEW("carton.insert_fit_per_box", "Fitting an insert", "₹ a carton"),
    ], when=INSERTS_CARTON),

    T("carton_packing", "Packing", "carton",
      summary=[NEW("carton.packing_by_qty", "Packing, per carton", "₹ a carton", qty=True, base="carton.packing_per_box"),     # 19 Dec
               NEW("carton.packing_per_box", "Packing, per carton", "₹ a carton")],
      detail=[NEW("carton.packing.labour_per_box", "Packing labour", "₹ a carton"),
              NEW("carton.packing.shrink_per_bundle", "Shrink-wrap, a bundle", "₹"), NEW("carton.packing.per_bundle", "Cartons in a bundle", "cartons"),
              NEW("carton.packing.shipper_inr", "Shipper carton", "₹"), NEW("carton.packing.per_shipper", "Cartons in a shipper", "cartons")]),

    # ===== Rigid (15 Dec, rigid v1) ===========================================================================
    # Shop-floor order. Printing, Surface finish, Effects, Lining, Closures, Inserts and Packing are rigid's own cards: a blank rate
    # uses the shared one (a saved card prices as it did); "Same as Corrugated / Mono carton" copies them in. Cutting is the carton's
    # (a pointer when the factory makes cartons). Set-once rows are under Factory → Rigid boxes.
    G("rigid_board", "Board", "rigid", [L("rigid.boards"), NEW("rigid.board_freight_pct", "Inward freight on board", "%")]),
    G("rigid_wrap", "Wrap paper", "rigid", [L("rigid.wraps"), L("rigid.printed_wrap_per_sheet")]),
    # 15 Dec (panel matrix M5): the wrap's own printing, one rate table as Corrugated and Mono carton (maker.js rigidPrintSheet)
    G("rigid_print", "Printing", "rigid", [
        # 20 Dec (QUOTE_GAPS R3): printing ₹ a box by colours (a simple quoter); blank = the rates below
        NEW("rigid.print_box_by_qty.1", "Printing, ₹ a box, 1 colour", "₹ a box", qty=True),
        NEW("rigid.print_box_by_qty.2", "Printing, ₹ a box, 2 colours", "₹ a box", qty=True),
        NEW("rigid.print_box_by_qty.4", "Printing, ₹ a box, full colour", "₹ a box", qty=True),
        G("rigid_offset", "Offset printing", "rigid", [
            NEW("rigid.print.offset_plate", "Plate, per colour", "₹"), NEW("rigid.print.offset_makeready", "Make-ready, first colour", "₹"),
            NEW("rigid.print.offset_makeready_extra", "Make-ready, each extra colour", "₹"),
            NEW("rigid.print.offset_per_1000", "Run, per colour", "₹/1,000 sheets"), NEW("rigid.minimums.offset", "Offset minimum", "₹/job"),
            NEW("rigid.print.offset_min_sheets", "Bill at least, sheets a colour", "sheets"),          # 8.3: blank = Mono carton's (shown grey)
            NEW("rigid.print.pantone_setup", "Pantone ink, each", "₹ a job", when="capability.pantone"),
            NEW("rigid.print.offset_plate_unit", "Offset plate priced", "plate_unit"),
            NEW("rigid.print.offset_extra_pass", "Second pass on the press", "₹ a job"),
            NEW("rigid.print.heavy_coverage_pct", "Heavy coverage (full-bleed print), extra", "% of the run"),
            NEW("rigid.print.inline_coat_per_1000", "Coating on the press (inline), instead of a coating pass", "₹/1,000 sheets"),
        ], when="capability.print_methods_by_type.rigid~offset&" + RIGID_PRINTS_HERE),
        G("rigid_digital", "Digital printing", "rigid", [L("rigid.print.digital_card_per_m2"), L("rigid.print.digital_card_setup")],
          when="capability.print_methods_by_type.rigid~digital&" + RIGID_PRINTS_HERE),
        G("rigid_screen", "Screen printing", "rigid", [L("rigid.print.screen_card_setup"), L("rigid.print.screen_card_per_1000"),
                                                       NEW("rigid.minimums.screen_card", "Screen minimum", "₹/job"),
                                                       NEW("rigid.print.screen_card_min_sheets", "Bill at least, sheets a colour", "sheets")],
          when="capability.print_methods_by_type.rigid~screen&" + RIGID_PRINTS_HERE),
        NEW("rigid.print.proof_inr", "Proof, on a new design", "₹",
            when="capability.print_methods_by_type.rigid~offset|capability.print_methods_by_type.rigid~digital|capability.print_methods_by_type.rigid~screen&" + RIGID_PRINTS_HERE),
    ]),
    G("rigid_finish", "Surface finish", "rigid", [
        NEW("rigid.finish.gloss_lam_per_m2", "Gloss lamination", "₹/m²", when="capability.finishes_by_type.rigid~gloss_lam"),
        NEW("rigid.finish.matte_lam_per_m2", "Matte lamination", "₹/m²", when="capability.finishes_by_type.rigid~matte_lam"),
        NEW("rigid.finish.soft_touch_per_m2", "Soft-touch lamination", "₹/m²", when="capability.finishes_by_type.rigid~soft_touch"),
        NEW("rigid.finish.thermal_per_m2", "Thermal lamination", "₹/m²", when="capability.finishes_by_type.rigid~thermal"),
        NEW("rigid.finish.pet_lam_per_m2", "PET lamination", "₹/m²", when="capability.finishes_by_type.rigid~pet_lam"),
        NEW("rigid.finish.varnish_per_m2", "Water-based coating", "₹/m²", when="capability.finishes_by_type.rigid~varnish"),
        NEW("rigid.finish.uv_varnish_per_m2", "UV varnish", "₹/m²", when="capability.finishes_by_type.rigid~uv_varnish"),
        NEW("rigid.finish.drip_off_per_m2", "Drip-off UV", "₹/m²", when="capability.finishes_by_type.rigid~drip_off"),
        NEW("rigid.finish.uv_matte_per_m2", "UV matte coating", "₹/m²", when="capability.finishes_by_type.rigid~uv_matte"),
        NEW("rigid.finish.food_grade_per_m2", "Food-grade coating", "₹/m²", when="capability.finishes_by_type.rigid~food_grade"),
        NEW("rigid.minimums.laminate", "Lamination minimum", "₹/job"), NEW("rigid.minimums.varnish", "Coating minimum", "₹/job"),
        NEW("rigid.finish.lam_setup", "Lamination set-up", "₹ a job", when="capability.finishes_by_type.rigid~gloss_lam|capability.finishes_by_type.rigid~matte_lam|capability.finishes_by_type.rigid~soft_touch|capability.finishes_by_type.rigid~thermal|capability.finishes_by_type.rigid~pet_lam"), NEW("rigid.finish.coat_setup", "Coating set-up", "₹ a job", when="capability.finishes_by_type.rigid~varnish|capability.finishes_by_type.rigid~uv_varnish|capability.finishes_by_type.rigid~drip_off|capability.finishes_by_type.rigid~food_grade|capability.finishes_by_type.rigid~uv_matte"),     # 16 Dec (FIXLIST 4.6)
    ]),
    G("rigid_effects", "Effects", "rigid", [
        NEW("rigid.finish.spot_uv_block", "Spot UV screen", "₹", when="capability.extras_by_type.rigid~spot_uv"),
        NEW("rigid.finish.spot_uv_unit", "Spot UV run priced", "spot_uv_unit", when="capability.extras_by_type.rigid~spot_uv"),   # 19 Dec (U4)
        NEW("rigid.finish.spot_uv_per_m2", "Spot UV run", "₹", when="capability.extras_by_type.rigid~spot_uv"),
        NEW("rigid.finish.cold_foil_block", "Cold foil plate", "₹", when="capability.extras_by_type.rigid~cold_foil"),
        NEW("rigid.finish.cold_foil_per_1000", "Cold foil run", "₹/1,000", when="capability.extras_by_type.rigid~cold_foil"),
        NEW("rigid.finish.emboss_block", "Emboss block", "₹", when="capability.extras_by_type.rigid~emboss"),
        NEW("rigid.finish.emboss_per_1000", "Embossing run", "₹/1,000", when="capability.extras_by_type.rigid~emboss"),
        NEW("rigid.finish.deboss_block", "Deboss block", "₹", when="capability.extras_by_type.rigid~deboss"),
        NEW("rigid.finish.deboss_per_1000", "Debossing run", "₹/1,000", when="capability.extras_by_type.rigid~deboss"),
        NEW("rigid.finish.metallic_ink_setup", "Metallic ink set-up", "₹/job", when="capability.extras_by_type.rigid~metallic_ink"),
        NEW("rigid.finish.metallic_ink_per_1000", "Metallic ink run", "₹/1,000", when="capability.extras_by_type.rigid~metallic_ink"),
        NEW("rigid.finish.raised_uv_block", "Raised UV screen", "₹", when="capability.extras_by_type.rigid~raised_uv"),
        NEW("rigid.finish.raised_uv_per_1000", "Raised UV run", "₹/1,000", when="capability.extras_by_type.rigid~raised_uv"),
        NEW("rigid.finish.textured_block", "Texture plate", "₹", when="capability.extras_by_type.rigid~textured"),
        NEW("rigid.finish.textured_per_1000", "Textured effect run", "₹/1,000", when="capability.extras_by_type.rigid~textured"),
        NEW("rigid.minimums.spot_uv", "Spot UV minimum", "₹/job"), NEW("rigid.minimums.foil", "Foil minimum", "₹/job"),
        NEW("rigid.minimums.emboss", "Emboss minimum", "₹/job"), NEW("rigid.minimums.metallic_ink", "Metallic ink minimum", "₹/job"),
        T("rigid_foil", "Hot foil", "rigid", when="capability.extras_by_type.rigid~foil",
          summary=[NEW("rigid.finish.foil_per_1000", "Hot foil run", "₹/1,000"), NEW("rigid.finish.foil_block", "Foil block", "₹")],
          detail=[NEW("rigid.finish.foil_per_sq_in", "Hot foil by area", "₹/sq in"), NEW("rigid.finish.foil_block_per_sq_in", "Foil block by area", "₹/sq in"),
                  NEW("rigid.finish.foil_min_block", "Foil block minimum", "₹")]),
    ]),
    # 15 Dec (rigid cutting, FACTORY_MATRIX §9): rigid's own Cutting. Quick: ₹ a wrap blank + a wrap die; Full: a group a machine, each shown while
    # its machine is ticked in Factory → Rigid → Machines you run (rigid.cut_methods: its own machines, separate from Mono carton's).
    # Greyboard and V-grooving price on both sides of the tick (they are not wrap cutting) and sit inside a Quick Making rate.
    T("rigid_cut", "Cutting", "rigid",
      summary=[NEW("rigid.cut_per_blank_by_qty", "Wrap cutting, a blank", "₹ a blank", qty=True),
               NEW("rigid.cut_die", "Wrap die, one-time, each", "₹", when="rigid.cut_methods~flat")],
      detail=[G("rigid_cut_board", "Greyboard", "rigid", [
                  L("rigid.hand.board_cut_setup", always=True), L("rigid.hand.board_cut_per_piece", always=True),
              ], when=RIGID_OWN_MAKING + "&rigid.cut_methods~board"),
              G("rigid_vgroove", "V-grooving", "rigid", [
                  NEW("rigid.vgroove.setup", "V-grooving set-up", "₹/job", always=True),
                  NEW("rigid.vgroove.per_groove", "V-groove", "₹ a groove", always=True),
              ], when=RIGID_OWN_MAKING + "&rigid.cut_methods~vgroove"),
              G("rigid_flat", "Flat die", "rigid", [
                  NEW("rigid.die_cut.die_base", "Die, fixed part", "₹"), NEW("rigid.die_cut.cut_per_inch", "Cutting rule", "₹/inch"),
                  NEW("rigid.die_cut.crease_per_inch", "Creasing rule", "₹/inch"), NEW("rigid.die_cut.setup", "Die-cutting set-up", "₹/job"),
                  NEW("rigid.die_cut.per_1000", "Die-cutting run", "₹/1,000 blanks"), NEW("step_minimums.rigid_die_cut", "Die-cutting minimum", "₹/job"),
              ], when="rigid.cut_methods~flat"),
              G("rigid_digital_cut", "Digital cutting", "rigid", [
                  NEW("rigid.digital_cut.setup", "Digital cutting set-up", "₹/job"), NEW("rigid.digital_cut.per_sheet", "Digital cutting", "₹ a sheet"),
              ], when="rigid.cut_methods~digital"),
              G("rigid_guillotine", "Guillotine", "rigid", [
                  NEW("rigid.guillotine.setup", "Guillotine set-up", "₹/job"), NEW("rigid.guillotine.per_cut", "Guillotine", "₹ a cut"),
                  NEW("rigid.guillotine.notch_per_1000", "Corner notching", "₹/1,000 blanks"),
              ], when="rigid.cut_methods~guillotine")]),
    T("rigid_making", "Making", "rigid",
      summary=[NEW("rigid.make_per_box_by_design", "Making, ₹ a box", "table:rigid_make_by_design"),
               # 20 Dec (QUOTE_GAPS R1 / R2): by order size, % of each design's rate; the factory's own small / large box factors
               NEW("rigid.make_pct_by_qty", "Making by order size", "% of your rate", qty=True),
               NEW("rigid.make_small_x", "Small box ×", "× your rate"), NEW("rigid.make_large_x", "Large box ×", "× your rate")],
      detail=[
          T("rigid_hand", "Hand work", "rigid", when="capability.rigid.make=hand|capability.rigid.make=both",
            summary=[L("rigid.hand.wrap_per_shell"), L("rigid.hand.corner_stay_per_shell"),
                     L("rigid.hand.assembly_per_box")],       # labour time replaces wrapping, corners and assembly only (board cutting: Cutting)
            detail=[L("rigid.hand.labour_day_inr"), L("rigid.hand.minutes")]),
          L("rigid.glue_per_m2"),
          G("rigid_machine", "Machine line", "rigid", [
              L("rigid.machine.setup"), L("rigid.machine.per_shell"), L("step_minimums.rigid_machine"),
          ], when="capability.rigid.make=machine|capability.rigid.make=both"),
      ]),
    G("rigid_lining", "Lining", "rigid", [
        L("rigid.extras.liner_per_m2"), L("rigid.inside.paper_per_m2"), L("rigid.inside.gold_per_m2"), L("rigid.inside.fit_per_shell"),
    ]),
    T("rigid_closures", "Closures", "rigid",
      summary=[L("rigid.extras.magnet_pair"), L("rigid.extras.ribbon"), L("rigid.extras.rope_handle_pair", always=True)],
      detail=[NEW("rigid.extras.magnet_each", "Magnet, each", "₹", when="capability.rigid.closures~magnet"),
              NEW("rigid.extras.magnet_fit", "Fitting a magnet pair", "₹ a pair", when="capability.rigid.closures~magnet"),
              NEW("rigid.extras.ribbon_per_m", "Ribbon", "₹/m", when="capability.rigid.closures~ribbon"),
              NEW("rigid.extras.ribbon_fit", "Fitting a ribbon", "₹ a box", when="capability.rigid.closures~ribbon"),
              NEW("rigid.extras.handle_fit", "Fitting rope handles", "₹ a pair", when="capability.rigid.closures~handles")]),
    G("rigid_inserts", "Inserts", "rigid", [
        L("rigid.inserts.eva_per_m2"), L("rigid.inserts.eva_ref_mm"), L("rigid.inserts.foam_per_m2"), L("rigid.inserts.foam_ref_mm"),
        L("rigid.inserts.satin_per_box"), L("rigid.inserts.satin_per_m2"), L("rigid.inserts.velvet_per_box"), L("rigid.inserts.velvet_per_m2"),      # 17 Dec (AUDIT_FIX R10)
        NEW("rigid.inserts.paperboard_make", "Paperboard insert, making", "₹ an insert", when="capability.rigid.inserts~paperboard"),
    ]),
    T("rigid_packing", "Packing", "rigid",
      summary=[NEW("rigid.packing_by_qty", "Packing, per box", "₹ a box", qty=True, base="rigid.packing_per_box"),     # 19 Dec
               NEW("rigid.packing_per_box", "Packing, per box", "₹ a box")],
      detail=[NEW("rigid.packing.labour_per_box", "Packing labour", "₹ a box"),
              NEW("rigid.packing.shrink_per_bundle", "Shrink-wrap, a bundle", "₹"), NEW("rigid.packing.per_bundle", "Boxes in a bundle", "boxes"),
              NEW("rigid.packing.shipper_inr", "Shipper carton", "₹"), NEW("rigid.packing.per_shipper", "Boxes in a shipper", "boxes")]),

    # ===== For every box type ==================================================================================
    # 15 Dec (panel matrix): the shared band holds overlays only (Wastage, Profit and terms, Other charges, Delivery). Finishing, Effects,
    # Packing and insert fitting are each box type's own cards.
    G("wastage_all", "Wastage", "common", [
    T("wastage", "All box types", "common",
      mode={"path": "materials.wastage.mode", "simple": "cost", "detail": "stage"},
      summary=[NEW("materials.wastage.cost_by_qty", "Wastage + rejection", "%", qty=True, key="pct", base="materials.wastage.cost_pct"),
               L("materials.wastage.cost_pct", label="Wastage + rejection (from 1 box)", unit="%"),
               NEW("materials.wastage.cost_base", "Applies to", "cost_base"),
               NEW("materials.wastage.job_sheets", "Set-up sheets a job", "sheets", always=True),     # 15 Dec (PANEL_MATRIX 8.1): priced and shown on both sides
               NEW("materials.scrap_per_kg", "Scrap sold", "₹/kg"),
               NEW("materials.scrap_recovery_pct", "Scrap recovered", "%")],
      detail=[
          NEW("materials.wastage.stage_board_by_qty", "Making the board (trim, start-up, pasting)", "%", qty=True, key="pct", base="materials.wastage.stage_board_pct"),
          NEW("materials.wastage.stage_flexo_by_qty", "Flexo printing", "%", qty=True, key="pct", base="materials.wastage.stage_flexo_pct", when="capability.print_methods~flexo"),
          NEW("materials.wastage.stage_offset_by_qty", "Offset printing", "%", qty=True, key="pct", base="materials.wastage.stage_offset_pct", when="capability.print_methods~offset"),
          NEW("materials.wastage.stage_digital_by_qty", "Digital printing", "%", qty=True, key="pct", base="materials.wastage.stage_digital_pct", when="capability.print_methods~digital"),
          NEW("materials.wastage.stage_screen_by_qty", "Screen printing", "%", qty=True, key="pct", base="materials.wastage.stage_screen_pct", when="capability.print_methods~screen"),
          NEW("materials.wastage.stage_punching_by_qty", "Punching and die-cutting", "%", qty=True, key="pct", base="materials.wastage.stage_punching_pct", when="need:die_cut"),
          NEW("materials.wastage.stage_finishing_by_qty", "Lamination and finishing", "%", qty=True, key="pct", base="materials.wastage.stage_finishing_pct"),
          NEW("materials.wastage.stage_gluing_by_qty", "Gluing and stitching", "%", qty=True, key="pct", base="materials.wastage.stage_gluing_pct"),
          NEW("materials.wastage.stage_making_by_qty", "Making and QC (rigid boxes)", "%", qty=True, key="pct", base="materials.wastage.stage_making_pct",
              when="capability.materials~rigid"),
          G("wastage_sheets", "Sheet-based wastage (your earlier setting)", "common", [
              L("materials.wastage.setup_sheets", label="Set-up sheets, per machine", unit="sheets"),
              L("materials.wastage.run_pct", label="Running wastage, by process", unit="%"),
              L("materials.trim_pct"), L("materials.startup_m"), L("materials.pasting_waste_pct"),
              L("rigid.board_waste_pct"), L("rigid.wrap_waste_pct"), L("rigid.reject_pct"),
              T("print_waste", "Print and finishing waste", "common", note="Same sheets as the board", detail=[
                  L("materials.print_wastage_pct", label="Wastage on print and finishing", unit="%"),
                  L("materials.finish_wastage_pct", label="Wastage on finishing", unit="%"),
                  L("materials.lamination_wastage_pct", label="Lamination wastage", unit="%"),
              ]),
          ], when="materials.wastage.mode=dynamic|materials.wastage.mode=flat"),
      ]),

        # M3: Mono carton, if different: its own % (blank = the % above), or counted in sheets (D2)
        T("carton_wastage", "Mono carton, if different", "common", when="capability.materials~carton&capability.carton_backings~card",
          mode={"path": "carton.wastage.mode", "simple": None, "detail": "sheets"},
          summary=[NEW("carton.wastage.cost_by_qty", "Wastage + rejection, mono cartons", "%", qty=True, key="pct", base="carton.wastage.cost_pct"),   # 8.4 (O2): ranges
                   NEW("carton.wastage.cost_pct", "Wastage + rejection, mono cartons (from 1 box)", "%")],
          detail=[NEW("carton.wastage.offset_per_colour", "Make-ready sheets, per colour", "sheets"), NEW("carton.wastage.lamination", "Lamination set-up sheets", "sheets"),
                  NEW("carton.wastage.die_cut", "Die-cutting set-up sheets", "sheets"), NEW("carton.wastage.gluing", "Gluing set-up sheets", "sheets"),
                  NEW("carton.wastage.run_pct", "Running wastage", "%")]),

        # 15 Dec (PANEL_MATRIX 8.2): Rigid boxes, if different: the same shape as Mono carton's (no gluing: rigid has no folder-gluer)
        T("rigid_wastage", "Rigid boxes, if different", "common", when="capability.materials~rigid",
          mode={"path": "rigid.wastage.mode", "simple": None, "detail": "sheets"},
          summary=[NEW("rigid.wastage.cost_by_qty", "Wastage + rejection, rigid boxes", "%", qty=True, key="pct", base="rigid.wastage.cost_pct"),
                   NEW("rigid.wastage.cost_pct", "Wastage + rejection, rigid boxes (from 1 box)", "%")],
          detail=[NEW("rigid.wastage.offset_per_colour", "Make-ready sheets, per colour", "sheets"), NEW("rigid.wastage.lamination", "Lamination set-up sheets", "sheets"),
                  NEW("rigid.wastage.die_cut", "Die-cutting set-up sheets", "sheets"), NEW("rigid.wastage.run_pct", "Running wastage", "%")]),
    ]),

    G("profit_terms", "Profit and terms", "common", [
        L("commercial.margin_pct"), L("commercial.margin_by_qty", qty=True, unit="%", key="margin_pct", base="commercial.margin_pct"),
        # 15 Dec (PANEL_MATRIX 8.4, O1/O2): a box type's own margin, with its own ranges; blank = the shared margin and its ranges
        NEW("carton.margin_by_qty", "Mono carton, if different", "%", qty=True, key="margin_pct", base="carton.margin_pct",
            when="capability.materials~carton&capability.carton_backings~card"),
        NEW("carton.margin_pct", "Mono carton, if different (from 1 box)", "%", when="capability.materials~carton&capability.carton_backings~card"),
        NEW("rigid.margin_by_qty", "Rigid boxes, if different", "%", qty=True, key="margin_pct", base="rigid.margin_pct", when="capability.materials~rigid"),
        L("rigid.margin_pct", label="Rigid boxes, if different (from 1 box)"),
        L("commercial.charges_tools"),          # 15 Dec (Factory matrix D3): on a new design, do you charge plates and a die? Every box type
        T("tooling", "Die and plates", "common", note="Separate one-time lines",
          mode={"path": "commercial.tooling", "simple": "separate", "detail": "spread"},
          detail=[L("commercial.tooling_spread"), L("commercial.tooling_spread_boxes"), L("commercial.tooling_margin")]),
        L("commercial.gst_pct"), L("commercial.payment"),
        NEW("commercial.credit_days", "Credit you give", "days"), NEW("commercial.interest_pct_year", "Interest on credit", "% a year"),
        L("commercial.validity_days"),
        L("commercial.lead.plain"), L("commercial.lead.printed"), L("commercial.lead.new_die"), L("rigid.lead_days", label="Rigid boxes, working days"),
        T("other_charges", "Other charges", "common", note="None", detail=[L("other_charges")]),
    ]),

    T("delivery", "Delivery and samples", "common", note="Ex-works: freight at actuals", hidden=True, detail=[
        L("commercial.freight.unit"), L("commercial.freight.local"), L("commercial.freight.state"), L("commercial.freight.national"),
        L("commercial.sample_inr"), L("commercial.sample_unit"), L("commercial.sample_days"),
    ]),
]

# Inputs Quotation no longer offers (litho-lam left the factory tabs on 13 Dec; "New or reorder" is being removed). The keys
# stay in saved cards and are read as before; they have no place in the tree.
RETIRED = [
    "materials.duplex_per_kg",       # 16 Dec (DUPLEX_KINDS_MATRIX): the one duplex price, written out to each back on load (K6)
    "materials.kraft_shades", "materials.duplex_back",    # 16 Dec (FACTORY_FIRST_MATRIX F3, F4): golden and the duplex backs are outside / inside paper chips in Factory
    "rigid.greyboard", "rigid.kappa", "capability.rigid.greyboard", "capability.rigid.kappa",   # 16 Dec (RIGID_BOARDS_MATRIX): one rows table, rigid.boards
    "materials.top_sheet_per_kg", "materials.top_sheet_gsm",       # 16 Dec: never read (the pasting rates moved to Mono carton → Pasting onto flute)
    "capability.litholam_seam", "capability.litholam_make", "capability.offset_on_board",
    "commercial.repeat_discount_pct", "materials.wastage_pct",      # the old flat % of sheets is kept for cards already on it
    "capability.white_inside", "materials.inside_paper",             # 14 Dec: replaced by the inside papers a factory offers (capability.inside_faces)
    "operations.die_cut.die_flat",    # 15 Dec (panel matrix): the "Die cost: one price" tick left the page; a saved one is written out as the die price
    "rigid.make_per_box_by_qty",      # 15 Dec (rigid v1): the Making Quick is by design now; a saved by-quantity rate still prices a design with none
]

# The tabs Quotation draws from the tree (all of them since P5).
LIVE_TABS = ("corrugated", "carton", "rigid", "common")

# Quantity columns every "× Q" row uses (Quotation sets them once, above the tabs).
QTY_COLUMNS_DEFAULT = [1, 1000, 5000, 10000]


# ---------------------------------------------------------------- resolve against today's catalog


def build(rate_sections, operations, tree=None):
    """The tree with every leaf resolved: {path, label, unit, when, qty, new}. OPS(...) expands to one leaf per field."""
    fields = {}
    for s in rate_sections:
        if s.get("view") != "quote":
            continue
        for f in s["fields"]:
            fields.setdefault(f[0], (f[1], f[2], f[4] if len(f) > 4 else None))
    ops = {o["key"]: o for o in operations}

    def leaf(x):
        if "ops" in x:
            o = ops[x["ops"]]
            out = []
            for f in o["fields"]:
                fk, lab, unit = f[0], f[1], f[2]
                if x["only"] and fk not in x["only"]:
                    continue
                out.append({"path": f"operations.{o['key']}.{fk}", "qty": fk in x["qty"], "label": f"{o['label']}: {lab}", "unit": unit,
                            "when": None, "key": "value", "base": None, "op": o["key"], "field": fk, "always": bool(x.get("always"))})
            return out
        label, unit, when = fields.get(x["path"], (None, None, None))
        return [{"path": x["path"], "qty": x["qty"], "label": x.get("label") or label or x["path"], "unit": x.get("unit") or unit or "",
                 "when": x.get("when") or when, "key": x.get("key") or "value", "base": x.get("base"), "always": bool(x.get("always")),
                 **({"new": True} if x.get("new") else {})}]

    def walk(n):
        if "kind" not in n:
            return leaf(n)
        out = dict(n)
        if n["kind"] == "tick":
            out["summary"] = [y for x in n["summary"] for y in walk(x)]
            out["detail"] = [y for x in n["detail"] for y in walk(x)] if n["detail"] else []
        else:
            out["children"] = [y for x in n["children"] for y in walk(x)]
        return [out]
    return [walk(n)[0] for n in (tree or TREE)]


def leaves(tree):
    """Every leaf, depth first (summary, then detail)."""
    for n in tree:
        yield from _leaves(n)


def _leaves(n):
    if "kind" not in n:
        yield n
        return
    for c in (n["summary"] + n["detail"]) if n["kind"] == "tick" else n["children"]:
        yield from _leaves(c)


def nodes(tree):
    """Every node (tick and group), depth first."""
    for n in tree:
        yield from _nodes(n)


def _nodes(n):
    if "kind" not in n:
        return
    yield n
    for c in (n["summary"] + n["detail"]) if n["kind"] == "tick" else n["children"]:
        yield from _nodes(c)


# ---------------------------------------------------------------- ids the engine reads (data only, no catalog needed)


def tick_ids(tree=None):
    """Every tick node's id, depth first."""
    return [n["id"] for n in nodes(tree or TREE) if n["kind"] == "tick"]


TICK_IDS = tick_ids()
# A tick that writes an existing key instead of modes.<id>: id -> (key, the value that means "summary")
MIRROR = {n["id"]: (n["mode"]["path"], n["mode"]["simple"]) for n in nodes(TREE) if n["kind"] == "tick" and n.get("mode")}

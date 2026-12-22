import copy
"""Labels and help text the two frontends are built from, plus reference specs and demo factories."""
import designs
import quote_tree  # noqa: E402  (data only; ALWAYS_OPS reads its insert conditions)
import pricing
import spec

# Rate-card form. Each field: (path, label, unit, help, when). "when" shows a field only if it applies:
#   "path=value" (equals), "path~value" (list contains), "path" (truthy); "a|b" = either; "a&b|c" = a and (b or c).
# Each section belongs to a "view": "factory" (Factory & capability, slow-changing) or "quote" (Quotation, fast-changing).
# Sections below "What you make" have a "tab", from how pricing.py reads their keys (research/maker-ui-audit/tabs/DECISION.md):
#   "corrugated" = read only on the corrugated route, "carton" = only on the litho-lam or card routes,
#   "common" = read on routes of both types ("For every box type", below the tabs).
# Both views use the same tab bar. "line": "flute" marks a Corrugated-tab section the litho-lam route also reads
# (the flute board). For a factory that makes litho-lam but not corrugated it shows in the Mono carton tab instead;
# its "corrugated_only" keys then hide.
# Each key has one input per view. A factory's tabs are the box types it makes: pricing.materials_offered()
# (see quote_tabs() below; maker.js mirrors it). "rigid" = read only on the rigid route (RIGID_SPEC §2). A section with
# "also": "rigid" (offset press and printing, both carton-tab) shows in the Rigid tab when the factory makes rigid but
# not mono cartons, so the rigid wrap's print rates are never hidden and never asked twice.
REELS = "board_source=reels|board_source=both"
MICRO_WHEN = "|".join(f"capability.flute_combos~{c}" for c in ("E", "F", "G", "EB", "BE", "EE"))   # 19 Dec (EFLUTE_EXTRA E1): makes a
# micro-flute. 20 Dec (regression): the walls ticked only, never the draft's default flutes (a new factory ticked none)
SHEETS = "board_source=sheets|board_source=both"
CARD = "capability.materials~carton&capability.carton_backings~card"
LITHO = "capability.materials~carton&capability.carton_backings~flute"      # 16 Dec: on flute, printed or not
RIGID = "capability.materials~rigid"
CARD_OR_RIGID = "capability.materials~carton|capability.materials~rigid&capability.carton_backings~card|capability.materials~rigid"   # 15 Dec: wraps use the carton press
RIGID_MACHINE = "capability.rigid.make=machine|capability.rigid.make=both"
RATE_SECTIONS = [
    # ---- Factory & capability: slow-changing, set once. Factory profile and What you make on top, then one tab per
    # box type made (the same tab bar and rule as Quotation), then the sections for every box type.
    {"id": "profile", "view": "factory", "title": "Factory profile", "intro": "Who you are, and what you hold. Brands see your name and city on every quote; the rest helps Snaplogo match briefs to you and never changes your prices.",
     "fields": [
         ("profile.name", "Factory name", "", "As brands will see it"),
         ("profile.contact", "Contact person", "", "Who approves quotes"),
         ("profile.phone", "Mobile / WhatsApp", "", "Snaplogo's team calls you on this number"),
         ("profile.city", "City", "", ""),
         ("profile.area", "Area / locality", "", "e.g. Peenya. Brands see it with your city"),
         ("profile.pincode", "Factory pincode", "", "6 digits"),
         ("profile.years", "Years in operation", "", ""),
         ("profile.gst", "GSTIN", "", "Optional. Brands see it on your box studio"),
         ("profile.certifications", "Certifications", "multi:certification", "Tick what you hold today"),
         ("profile.testing_lab", "Testing lab", "bool", "BS, BCT and GSM tested in-house"),
         ("profile.samples", "Samples you make", "multi:sample", "What a brand can ask you for before ordering"),
     ]},
    {"id": "make", "view": "factory", "title": "What you make",
     "intro": "Pick at least one. Each box type you make gets its own tab here and under Quotation.",
     "fields": [
         ("capability.materials", "What you make", "multi:material", "Switch on each one you make. Each adds its own rates."),
         ("capability.carton_backings", "Mono cartons", "multi:backing",
          "Card: your carton line (duplex, FBB). On flute: the printed carton board pasted onto E/F flute board.",
          "capability.materials~carton"),
     ]},
    # "Slotting and joints you run" and "Cutting and extras you run" were removed (TAB3 item 5): the operations a factory
    # runs are implied by the designs it ticks (pricing.design_ops); their switches live in Quotation's "More operations".
    # ---- Factory & capability, Rigid tab (RIGID_SPEC §2: the "Rigid" subhead)
    # ---- Factory & capability, by box type (15 Dec, FACTORY_MATRIX.md, D1-D5): every tab reads Designs, Printing, Finishes and effects,
    # Machines you run, What you stock, Sheets and settings, Inserts and add-ons. Box-type facts are asked on their tab (F2).
    {"id": "designs", "view": "factory", "tab": "corrugated", "title": "Corrugated designs you make", "special": "designs",
     "material": "corrugated",
     "intro": "Pick the corrugated designs you make, or send us a PDF of your boxes. Briefs for other designs never reach you.",
     "fields": []},
    {"id": "corr_printing", "view": "factory", "tab": "corrugated", "title": "Printing",
     "intro": "What you print on corrugated board. Give each method its rates under Quotation → Corrugated.",
     "fields": [
         ("capability.print_methods_by_type.corrugated", "Printing on corrugated", "multi:print_method_corr", "Tick what you print on corrugated board", "capability.materials~corrugated"),
         ("capability.max_colours_by_method.corrugated", "Colours and Pantone, by method", "table:print_rules:corrugated", "Each print method you tick: how many colours it prints at most, and whether you match an exact brand colour (Pantone). Digital prints full colour", "capability.print_methods_by_type.corrugated~flexo|capability.print_methods_by_type.corrugated~offset|capability.print_methods_by_type.corrugated~screen"),     # 17 Dec (FACTORY_SCREEN_MATRIX F3)
     ]},
    {"id": "corr_finishes", "view": "factory", "tab": "corrugated", "title": "Finishes and effects",
     "intro": "Only what you do on corrugated boxes. Give each its rate under Quotation → Corrugated.",
     "fields": [
         ("capability.finishes_by_type.corrugated", "Finishes", "groups:finish", "Films go over the whole sheet; coatings are brushed or rolled on"),
         ("capability.extras_by_type.corrugated", "Effects", "multi:extras_effects", "Brands see only the ones you tick"),
     ]},
    {"id": "machines_corrugated", "view": "factory", "tab": "corrugated", "title": "Machines you run", "ops": "toggle", "machines": "corrugated",
     "op_keys": ["slot_crease", "cutter_creaser", "slotter", "creaser", "printer_slotter", "hole_punch", "die_cut", "rotary_die", "digital_cut", "strip",
                 "side_glue", "stitch", "tape_joint", "lock_bottom", "window_patch"],
     "fields": [
         ("capability.diecut_max_mm", "Flat die: largest sheet", "mm×mm", "Only if your die-cutter takes a smaller sheet than your corrugator"),
     ]},
    {"id": "corr_stock", "view": "factory", "tab": "corrugated", "line": "flute", "title": "What you stock",
     "intro": "The board you make or buy, and the papers you keep.",
     "fields": [
         ("capability.flute_combos", "Wall construction", "combos", "Tick each flute combination you make. Single wall is 3-ply, double wall 5-ply, triple wall 7-ply"),
         ("board_source", "Your corrugated board", "board_source", "Make it from paper reels, buy ready-made sheets, or both (the cheaper is used)"),
         ("capability.outside_faces", "Outside papers", "multi:outside_faces", "The papers a brand can have on the outside of a box. Brown kraft is always offered", "capability.materials~corrugated"),     # 16 Dec (FACTORY_FIRST_MATRIX F2-F4)
         ("capability.inside_faces", "Inside papers", "multi:inside_faces", "The papers a brand can have on the inside", "capability.materials~corrugated"),
         ("materials.papers_stocked", "Papers you stock", "table:papers", "The GSMs and BFs you keep for each paper. We build each board strength from these: the cheapest mix that reaches its strength.", "board_source=reels|board_source=both"),
     ]},
    {"id": "geometry", "view": "factory", "tab": "corrugated", "line": "flute", "corrugated_only": ["geometry.sheet_trim_mm", "geometry.sheet_gap_mm", "capability.max_sheet_mm"], "title": "Sheets and settings",
     "intro": "How the blank is sized and laid on a sheet, the sheets your machines take, and your corrugator's settings. Set once.",
     "fields": [
         ("capability.corr_sheets_mode", "Sheet sizes", "corr_sheet_mode", "Any size between your smallest and largest sheet, only the sizes you buy, or made on your reels"),        # SHEETS_MATRIX S6, C2
         ("capability.corr_sheets_in", "Sheet sizes you buy", "table:sheet_sizes_in", "Each box goes on the size with the least board a box", "capability.corr_sheets_mode=fixed"),
         ("capability.reel_choice", "Reel width", "reel_choice", "A rule (how most factories price), or the reel widths you stock", "capability.corr_sheets_mode=reels"),
         ("capability.reel_plus_in", "Rule: next whole inch, plus", "in", "Added to the deckle rounded up to the next whole inch. 1 is typical", "capability.corr_sheets_mode=reels&capability.reel_choice!=list"),
         ("capability.reel_min_in", "Rule: smallest reel", "in", "e.g. 24. Blank: no smallest", "capability.corr_sheets_mode=reels&capability.reel_choice!=list"),
         ("capability.reel_max_in", "Rule: largest reel", "in", "e.g. 48. Blank: your largest corrugated sheet", "capability.corr_sheets_mode=reels&capability.reel_choice!=list"),
         ("capability.reels_in", "Reels you stock", "table:reels_in", "Each sheet runs on the narrowest reel that fits", "capability.corr_sheets_mode=reels&capability.reel_choice=list"),
         ("capability.cutoff_min_mm", "Corrugator: shortest cut-off", "mm", "Blank: no limit", "capability.corr_sheets_mode=reels"),
         ("capability.cutoff_max_mm", "Corrugator: longest cut-off", "mm", "Blank: your largest corrugated sheet", "capability.corr_sheets_mode=reels"),
         ("capability.max_sheet_mm", "Largest corrugated sheet", "mm×mm", "Width × length your machines take. Needed before you publish"),
         ("geometry.min_sheet_mm", "Smallest corrugated sheet", "mm×mm", "The smallest sheet your machines can feed. Blank: no limit"),
         ("geometry.blank_allowance_by_ply", "Blank allowance, slotted boxes", "table:allowance_ply", "Regular slotted boxes (RSC, full-overlap, telescope): what the blank grows by on length and on width. Leave blank for 4 × board thickness"),
         ("capability.split_big_boxes", "Make long boxes in pieces", "bool", "A regular slotted box longer than your largest sheet is made in 2 or 4 pieces joined at the factory"),
         ("geometry.glue_flap_mm", "Glue flap", "mm", "Slotted boxes only. Tuck-end and die-cut styles size their own flap"),
         ("geometry.sheet_trim_mm", "Sheet trim, each side", "mm", "Trimmed off each side of the sheet width, and each end of its length unless you set an end trim"),
         ("geometry.sheet_gap_mm", "Gap between blanks", "mm", "When more than one blank fits on a sheet"),
         ("geometry.sheet_end_trim_mm", "Trim, each end of the length", "mm", "Blank: the side trim"),
         ("geometry.sheet_gripper_mm", "Gripper edge, on the sheet length", "mm", "Blank: none"),
         ("geometry.max_ups", "Most blanks on one sheet (ups)", "ups", "The most boxes you cut from one corrugated sheet; we pick the cheapest ups up to this for each quantity"),
         ("materials.takeup.E", "Take-up, E-flute", "×", "Set by your corrugator's flute rolls: how much longer the fluted paper is than the board (E about 1.25, B 1.35, C 1.45)", "capability.flutes~E&" + REELS),
         ("materials.takeup.B", "Take-up, B-flute", "×", "", "capability.flutes~B&" + REELS),
         ("materials.takeup.C", "Take-up, C-flute", "×", "", "capability.flutes~C&" + REELS),
         ("materials.takeup.A", "Take-up, A-flute", "×", "", "capability.flutes~A&" + REELS),
         ("materials.takeup.F", "Take-up, F-flute", "×", "", "capability.flutes~F&" + REELS),
         ("materials.starch_gsm", "Starch per glue line", "GSM", "Starch laid on each glue line. A 3-ply board has two glue lines", REELS),
     ]},
    {"id": "corr_addons", "view": "factory", "tab": "corrugated", "title": "Inserts and add-ons",
     "fields": [
         ("capability.inserts_by_type.corrugated", "Inserts you offer", "multi:insert_kind", "Bought kinds at your price; the others are made from your board and die"),
     ]},
    {"id": "designs_carton", "view": "factory", "tab": "carton", "title": "Carton designs you make", "special": "designs",
     "material": "carton",
     "intro": "Pick the mono carton designs you make (on flute too, if you laminate onto flute). Briefs for other designs never reach you.",
     "fields": []},
    {"id": "carton_printing", "view": "factory", "tab": "carton", "title": "Printing",
     "intro": "What you print on mono cartons. Give each method its rates under Quotation → Mono carton.",
     "fields": [
         ("capability.print_methods_by_type.carton", "Printing on cartons", "multi:print_method_card", "Tick what you print on mono cartons", "capability.materials~carton"),     # 16 Dec (FIXLIST 1.2): card or flute
         ("capability.max_colours_by_method.carton", "Colours and Pantone, by method", "table:print_rules:carton", "Each print method you tick: how many colours it prints at most, and whether you match an exact brand colour (Pantone). Digital prints full colour", "capability.materials~carton&capability.print_methods_by_type.carton~flexo|capability.print_methods_by_type.carton~offset|capability.print_methods_by_type.carton~screen"),     # 17 Dec (FACTORY_SCREEN_MATRIX F3)
     ]},
    {"id": "carton_finishes", "view": "factory", "tab": "carton", "title": "Finishes and effects",
     "intro": "Only what you do on mono cartons. Give each its rate under Quotation → Mono carton.",
     "fields": [
         ("capability.finishes_by_type.carton", "Finishes", "groups:finish", "Films go over the whole sheet; coatings are brushed or rolled on", "capability.materials~carton"),
         ("capability.extras_by_type.carton", "Effects", "multi:extras_effects", "Brands see only the ones you tick", "capability.materials~carton"),
         ("capability.extras_metallic", "Metallic board or top sheet", "extra_tick:metallic_paper", "Tick if you print on metallic board or a metallic top sheet. It costs more per m² than plain board", "capability.materials~carton"),     # 16 Dec (FACTORY_FIRST_MATRIX F9)
     ]},
    {"id": "machines_carton", "view": "factory", "tab": "carton", "title": "Machines you run", "machines": "carton",
     "intro": "Your carton line's machines. Each one you tick is priced at its rates under Quotation → Mono carton.",
     "fields": [
         ("carton.cut_methods", "Die-cutters", "multi:cut_method", "We price every one you tick and use the cheapest at each quantity", CARD),
         ("carton.folder_gluer.offered", "Folder-gluer", "bool", "Without it, cartons are pasted by hand (if you do) or don't reach you", CARD),
         ("carton.strip_offered", "Stripping cut-outs", "bool", "Cartons with windows or holes don't reach you without it", CARD),
         ("operations.window_patch.offered", "Window patcher", "bool", "Window cartons don't reach you without it", CARD),
         ("carton.folder_gluer.min_mm", "Folder-gluer: smallest blank", "mm×mm", "A blank outside the folder-gluer's sizes is pasted by hand, or sent for review", CARD),
         ("carton.folder_gluer.max_mm", "Folder-gluer: largest blank", "mm×mm", "", CARD),
         ("carton.folder_gluer.crash_lock", "Crash-lock bottoms", "bool", "Crash-lock (auto-bottom) cartons don't reach you without it", CARD),
         ("carton.folder_gluer.corner_gluing", "4- and 6-corner gluing", "bool", "Glued-corner trays and hexagon cartons don't reach you without it", CARD),
         ("carton.hand_paste", "Hand pasting", "bool", "Cartons are pasted by hand when that is cheaper, or when the folder-gluer can't take the blank", CARD),
     ]},
    {"id": "carton_stock", "view": "factory", "tab": "carton", "title": "What you stock",
     "fields": [
         ("carton.boards", "Carton boards you stock", "table:carton_stock", "Tick each board you offer and tap the GSMs you keep. Their prices go under Quotation → Mono carton", CARD),
     ]},
    # 15 Dec (R5): for a factory with no Mono carton this card lands on the Rigid tab; the page folds it into Rigid's own Sheets and settings
    {"id": "carton_line", "view": "factory", "tab": "carton", "also": ["rigid", "corrugated"], "merge_into": {"rigid": "rigid_sheets", "corrugated": "geometry"},
     "title": "Sheets and settings",          # 16 Dec: a corrugated-only factory that prints offset sets its press here too (its board goes through it)
     "intro": "Your sheets and press, and the margins a carton or wrap is laid out with. Set once.",
     "fields": [
         ("capability.press_sheets_mode", "Sheet sizes", "sheet_mode", "Only the sizes you buy, or any size between your limits", CARD_OR_RIGID),      # SHEETS_MATRIX S6
         ("capability.press_sheets_in", "Sheet sizes you buy", "table:sheet_sizes_in", "Each carton goes on the size with the least board a carton", CARD_OR_RIGID + "&capability.press_sheets_mode!=range"),
         ("carton.sheet_min_mm", "Smallest sheet you can get", "mm×mm", "Blank: no limit", CARD_OR_RIGID + "&capability.press_sheets_mode=range"),
         ("carton.sheet_max_mm", "Largest sheet you can get", "mm×mm", "Blank: your machines' largest", CARD_OR_RIGID + "&capability.press_sheets_mode=range"),
         ("capability.press_max_mm", "Largest sheet your press takes", "mm×mm", "Width × length in mm, e.g. 1016 × 711 for a 40 × 28 in press. Needed before you publish", "capability.print_methods~offset"),
         ("capability.press_min_mm", "Smallest sheet your press takes", "mm×mm", "Width × length in mm, e.g. 508 × 381 (20 × 15 in). Blank: no limit", "capability.print_methods~offset"),
         ("carton.diecut_max_mm", "Die-cutter: largest sheet", "mm×mm", "For cartons not printed offset (plain, digital, screen). Blank: no limit", CARD),
         ("carton.diecut_min_mm", "Die-cutter: smallest sheet", "mm×mm", "For cartons not printed offset. Blank: no limit", CARD),
         ("geometry.press_gripper_mm", "Offset press gripper", "mm", "The edge your offset press holds, left unprinted, added once to every sheet through it: mono cartons, rigid wraps and corrugated board printed offset", "capability.print_methods~offset"),
         ("capability.press_units", "Colours in one pass", "press_units", "4 on a 4-colour press. A job with more colours takes a second pass", "capability.print_methods~offset"),
         ("carton.layout.trim_mm", "Trim, each side", "mm", "Paper trimmed off each edge of the sheet. Blank: the value shown in grey", CARD_OR_RIGID),
         ("carton.layout.gap_mm", "Gap between cartons", "mm", "Usually 0: neighbouring cartons share a cut line. Blank: the value shown in grey", CARD),
         ("carton.glue_flap_mm", "Carton glue flap", "mm", "", CARD),
         ("geometry.press_trim_mm", "On-flute press: trim", "mm", "The printed sheet of a carton on flute, each edge", "capability.carton_backings~flute"),
         ("geometry.press_gap_mm", "On-flute press: gap between blanks", "mm", "", "capability.carton_backings~flute"),
     ]},
    {"id": "carton_addons", "view": "factory", "tab": "carton", "title": "Inserts and add-ons",
     "fields": [
         ("capability.inserts_by_type.carton", "Inserts you offer", "multi:insert_kind", "Bought kinds at your price; the others are made from your board and die", "capability.materials~carton"),     # 16 Dec (FIXLIST 1.2): card or flute
     ]},
    {"id": "designs_rigid", "view": "factory", "tab": "rigid", "title": "Rigid designs you make", "special": "designs",
     "material": "rigid",
     "intro": "Pick the rigid designs you make. Briefs for other rigid designs never reach you.",
     "fields": []},
    {"id": "rigid_printing", "view": "factory", "tab": "rigid", "title": "Printing",
     "intro": "What you print on wraps. Give each method its rates under Quotation → Rigid.",
     "fields": [
         ("capability.print_methods_by_type.rigid", "Printing on wraps", "multi:print_method_rigid", "Tick what you print on rigid wraps", RIGID),
         ("rigid.wrap_printed", "Wraps are", "wrap_printed", "Printed here uses your printing rates under Quotation → Rigid. Bought printed uses your price for a printed sheet", RIGID),
         ("capability.max_colours_by_method.rigid", "Colours and Pantone, by method", "table:print_rules:rigid", "Each print method you tick: how many colours it prints at most, and whether you match an exact brand colour (Pantone). Digital prints full colour", "capability.materials~rigid&capability.print_methods_by_type.rigid~flexo|capability.print_methods_by_type.rigid~offset|capability.print_methods_by_type.rigid~screen"),     # 17 Dec (FACTORY_SCREEN_MATRIX F3)
     ]},
    {"id": "rigid_finishes", "view": "factory", "tab": "rigid", "title": "Finishes and effects",
     "intro": "Only what you do on rigid boxes. Give each its rate under Quotation → Rigid.",
     "fields": [
         ("capability.finishes_by_type.rigid", "Finishes", "groups:finish", "Films go over the whole wrap; coatings are brushed or rolled on", RIGID),
         ("capability.extras_by_type.rigid", "Effects", "multi:extras_effects", "Brands see only the ones you tick", RIGID),
     ]},
    {"id": "rigid_make", "view": "factory", "tab": "rigid", "title": "Machines you run", "machines": "rigid",
     "fields": [
         ("capability.rigid.make", "Made by", "rigid_make", "Hand, a machine line, or both (we use the cheaper at each quantity)", RIGID),
         ("rigid.machine.min_mm", "Machine line: smallest box", "mm×mm", "Smallest box your wrapping line takes. A smaller box is made by hand", RIGID + "&" + RIGID_MACHINE),
         ("rigid.machine.max_mm", "Machine line: largest box", "mm×mm", "Largest box your wrapping line takes. A larger box is made by hand", RIGID + "&" + RIGID_MACHINE),
         ("rigid.cut_methods", "Cutting machines", "multi:rigid_cut", "Each one you tick is priced at its rates under Quotation → Rigid → Cutting", RIGID),
         ("rigid.board_cutter_max_mm", "Board cutter: longest piece", "mm", "A box with a longer board piece doesn't reach you. Blank: no limit", RIGID + "&rigid.cut_methods~board"),
         ("rigid.vgroove.max_mm", "V-groover: longest groove", "mm", "Longer grooves are scored by hand. Blank: no limit", RIGID + "&rigid.cut_methods~vgroove"),
         ("rigid.die_cut.max_mm", "Flat die: longest wrap blank", "mm", "A longer wrap blank is cut another way. Blank: no limit", RIGID + "&rigid.cut_methods~flat"),
         ("rigid.digital_cut.max_mm", "Digital cutter: longest sheet", "mm", "A longer press sheet is cut another way. Blank: no limit", RIGID + "&rigid.cut_methods~digital"),
         ("rigid.guillotine.max_mm", "Guillotine: longest cut", "mm", "A press sheet longer than this is not cut on it. Blank: no limit", RIGID + "&rigid.cut_methods~guillotine"),
         ("rigid.guillotine.lift_sheets", "Guillotine: sheets a lift", "sheets", "Sheets cut together in one stack", RIGID + "&rigid.cut_methods~guillotine"),
     ]},
    {"id": "rigid_stock", "view": "factory", "tab": "rigid", "title": "What you stock",
     "fields": [
         ("rigid.boards", "Boards you stock", "table:rigid_boards", "Greyboard and kappa: each thickness and GSM you keep, with a name if you like. One default per thickness; price them under Quotation → Board", "capability.materials~rigid"),     # 16 Dec (FACTORY_FIRST_MATRIX F7)
         ("capability.rigid.wraps", "Wrap papers", "multi:rigid_wrap", "Art and kraft are printed; textured, coloured, leather-feel and velvet take foil only", RIGID),
         ("capability.rigid.wrap_gsms", "Wrap paper GSMs", "table:wrap_gsms", "The GSMs you keep for each wrap paper. One GSM: priced as today; more: a brand picks one (the lightest first)", RIGID),      # 17 Dec (RIGID_WRAPS W1)
     ]},
    {"id": "rigid_sheets", "view": "factory", "tab": "rigid", "title": "Sheets and settings",
     "fields": [
         ("rigid.board_sheets_mode", "Greyboard sheet sizes", "sheet_mode", "Only the sizes you buy, or any size up to your largest", RIGID),          # SHEETS_MATRIX S6
         ("rigid.board_sheets", "Greyboard sheets you buy", "table:sheet_sizes_mm", "Each piece is cut from the sheet that wastes least", RIGID + "&rigid.board_sheets_mode!=range"),
         ("rigid.board_range_max_mm", "Largest greyboard sheet you can get", "mm×mm", "Width × length in mm", RIGID + "&rigid.board_sheets_mode=range"),
         ("rigid.turn_in_mm", "Wrap turn-in", "mm", "Wrap folded over the edge into the box", RIGID),
         ("rigid.corner_tab_mm", "Corner overlap", "mm", "The wrap tab that turns round each vertical corner of a box or tray (lid and base, drawer tray, book box base). Blank: 10", RIGID),      # 17 Dec (RIGID_WRAPS C1)
         ("rigid.sleeve_overlap_mm", "Sleeve and collar glue overlap", "mm", "Where a drawer sleeve or a shoulder collar wrap meets itself. Blank: 15", RIGID),      # C2
         ("rigid.cover_overhang_len_mm", "Cover overhang, length (each end)", "mm", "How far a book, collapsible or double-door cover stands past the tray at each end. Blank: 3", RIGID),      # O1
         ("rigid.cover_overhang_dep_mm", "Cover overhang, depth (front)", "mm", "How far the cover stands past the tray at the front. Blank: 3", RIGID),
         ("rigid.hinge_play_mm", "Hinge play", "mm", "Hinge gap = 2 × board thickness + this play, so the cover folds shut without straining the wrap. Blank: 1", RIGID),      # H1
         # 17 Dec (RIGID_SIX_MATRIX K1-K6): construction values, blank = today's
         ("rigid.lid_depth_min_mm", "Partial lid depth, at least", "mm", "A partial lid (lid and base, shoulder box) is this deep at least. Blank: 20", RIGID),
         ("rigid.lid_depth_pct", "Partial lid depth, share of box height", "%", "Or this share of the box height, whichever is deeper. Blank: 30", RIGID),
         ("rigid.liner_inset_mm", "Cover liner inset", "mm", "How far the inside liner of a book, collapsible or double-door cover stops short of its edges. Blank: 3", RIGID),
         ("rigid.neck_show_mm", "Shoulder band showing", "mm", "Shoulder box: the band of collar that shows between lid and base when closed. Blank: 8", RIGID),
         ("rigid.neck_glue_mm", "Shoulder collar glued inside", "mm", "Shoulder box: how far the collar wrap is carried down inside the base. Blank: 10", RIGID),
         ("rigid.hinge_strip_mm", "Hinge strip depth", "mm", "Hinged-lid box: the paper strip glued across the back of lid and base. Blank: 30", RIGID),
         ("rigid.ribbon_tie_mm", "Ribbon tie, each", "mm", "A ribbon-tie closure: the length of each of its two ties. Blank: 250", RIGID),
         ("rigid.ribbon_pull_mm", "Drawer pull ribbon", "mm", "The ribbon loop that pulls a drawer out. Blank: 80", RIGID),
         ("rigid.lid_clear_mm", "Lid clearance, each side", "mm", "Gap each side between base and lid", RIGID),
         ("rigid.wrap_gap_mm", "Gap between wraps", "mm", "Rigid wraps are cut one-up, so they need a gap. Blank: your litho-lam gap", RIGID),
     ]},
    {"id": "rigid_addons", "view": "factory", "tab": "rigid", "title": "Inserts and add-ons",
     "fields": [
         ("capability.rigid.closures", "Closures and add-ons you fit", "groups:rigid_closure", "Magnets go in the book, double-door and collapsible boxes; ribbon ties and rope handles on any", RIGID),
         ("capability.rigid.linings", "Inside linings you offer", "multi:rigid_lining", "Paper inside, or gold paper inside. Give their prices under Quotation → Rigid → Lining", RIGID),
         ("capability.rigid.inserts", "Inserts and linings for rigid boxes", "groups:rigid_insert", "Paperboard inserts are cut from 1.5 mm greyboard; a lining covers the inside", RIGID),
     ]},
    # ---- Factory, minimum orders: one card for every box type (FLOW_V2 change 1). Each box type states its own minimum;
    # the minimum job value is the ₹ floor every order is topped up to, whatever the box type.
    {"id": "minimum_order", "view": "factory", "tab": "common", "title": "Minimum orders",
     "intro": "The smallest order you take for each box type. Smaller orders still reach you, marked for review.",
     "fields": [
         ("capability.min_qty", "Corrugated minimum order", "boxes", "Smaller corrugated orders still reach you, marked Below your MOQ", "capability.materials~corrugated"),
         ("carton.min_qty", "Mono carton minimum order", "boxes", "Smaller carton orders still reach you, marked Below your carton MOQ", "capability.materials~carton"),
         ("rigid.min_qty", "Rigid minimum order", "boxes", "Smaller rigid orders still reach you, marked Below your rigid MOQ", RIGID),
         ("making.min_job_value", "Minimum job value", "₹", "Quote a job tells you when an order is below this. It is never added to the price"),      # 17 Dec (user): no top-up
         ("carton.min_job_value", "Mono carton minimum job value", "₹", "Blank: the minimum job value above", "capability.materials~carton"),        # 15 Dec (PANEL_MATRIX 8.4)
         ("rigid.min_job_value", "Rigid minimum job value", "₹", "Blank: the minimum job value above", RIGID),
     ]},
    # "Dies you already hold" removed from Factory & capability (founder, 6 Dec). Saved dies still price (pricing.match_die);
    # the upload API stays (maker_api /dies/import).

    # ---- Quotation, Corrugated tab
    # "How you price" removed (founder, 12 Dec): material consumption only, the way Indian costing sheets build a price.
    # No saved card used the weight basis; the engine keeps reading `method` for old data (rate card default "material").
    {"id": "board", "view": "quote", "tab": "corrugated", "line": "flute", "title": "Mill prices",
     "intro": "Where your board comes from and what it costs today. Update these when the mill rate changes.",
     "fields": [
         ("materials.paper_bf", "Kraft paper price by BF, delivered", "table:paper_bf", "₹ per kg you pay for each grade, delivered to your factory (freight included), before GST", REELS),
         ("materials.paper_gsm_extra", "Extra for light paper", "table:gsm_extra",
          "Added to the BF price for light kraft. Leave 0 if your mill charges the same. Flute paper counts at its flat GSM", REELS),
         ("materials.kraft_shades", "Kraft shades you stock", "table:kraft_shades",
          "Natural (NS) is your BF price. Tick golden (GY), black or coloured if you also run them; brands then see each as a board colour", REELS),
         ("materials.kraft_shade_extra", "Kraft shade premium", "table:shade_extra",
          "Enter your mill's extra ₹/kg over natural, or 0 if there's no extra. Applies to stocked shades on the outer and inner liners when pricing by material.", "capability.outside_faces~golden|capability.outside_faces~black|capability.outside_faces~coloured&" + REELS),     # 16 Dec (FACTORY_FIRST F3): golden is chosen in Factory
         ("materials.white_top_by_bf", "White-top price by BF", "table:white_top_bf", "Blank BF = your white-top liner price", REELS),
         ("materials.duplex_grey_by_gsm", "Duplex, grey back, price by GSM", "table:duplex_grey_gsm", "Duplex has no BF: its price moves with GSM. Blank = your flat grey-back duplex price",      # 17 Dec (TOP_PAPERS D2)
          REELS + "&capability.outside_faces~duplex_grey|capability.inside_faces~duplex_grey"),
         ("materials.duplex_white_by_gsm", "Duplex, white back, price by GSM", "table:duplex_white_gsm", "Duplex has no BF: its price moves with GSM. Blank = your flat white-back duplex price",
          REELS + "&capability.outside_faces~duplex_white|capability.inside_faces~duplex_white"),
         ("materials.white_top_per_kg", "White-top kraft", "₹/kg", "Needed while you offer it. A blank BF below uses this", "capability.outside_faces~white_top|capability.inside_faces~white_top&" + REELS),     # 16 Dec (DUPLEX_KINDS M10)
         ("materials.duplex_per_kg", "Duplex liner (one price, before 16 Dec)", "₹/kg", "Each back now has its own price", REELS),     # 16 Dec (DUPLEX_KINDS): read only on cards not yet written out
         ("materials.duplex_grey_per_kg", "Duplex, grey back", "₹/kg", "Needed while you offer it. A blank BF below uses this", "capability.outside_faces~duplex_grey|capability.inside_faces~duplex_grey&" + REELS),
         ("materials.duplex_back", "Duplex you stock", "duplex_back", "", REELS),
         ("materials.duplex_white_back_per_kg", "Duplex, white back", "₹/kg", "Needed while you offer it. A blank BF below uses this", "capability.outside_faces~duplex_white|capability.inside_faces~duplex_white&" + REELS),
         ("materials.starch_per_kg", "Starch price", "₹/kg", "", REELS),
         ("board_rates.unit", "Bought sheets priced per", "board_unit", "", SHEETS),
         ("board_rates.ply_3", "3-ply sheet, base grade", "₹/board_unit", "Base = our Standard strength; other strengths are scaled by their paper cost",
          "capability.plies~3&" + SHEETS),
         ("board_rates.ply_5", "5-ply sheet, base grade", "₹/board_unit", "", "capability.plies~5&" + SHEETS),
         ("board_rates.ply_7", "7-ply sheet, base grade", "₹/board_unit", "", "capability.plies~7&" + SHEETS),
         ("board_rates.ply_9", "9-ply sheet, base grade", "₹/board_unit", "", "capability.plies~9&" + SHEETS),
         ("board_rates.inward_freight_pct", "Inward freight on sheets", "%", "Your one inward freight rate: cartage on the sheets you buy. Paper and board prices are delivered, so nothing is added to them", SHEETS),
     ]},
    {"id": "board_build", "view": "quote", "tab": "corrugated", "line": "flute", "title": "What the box is made of",
     "intro": "Inside paper and board thickness. Each board strength is built for you from the papers you stock.",
     "fields": [
         ("capability.white_inside", "White inside (brown outside)", "bool", "Brands can pick a white inner liner", REELS),
         ("materials.inside_paper", "White inside paper", "inside_paper", "", "capability.white_inside&" + REELS),
         ("geometry.caliper_mm", "Board thickness", "table:caliper",          # 13 Dec: asked with the flutes, our recommendation in grey
          "Whole board, liners included (not the flute alone); sets the outside size and the blank"),
     ]},
    # 13 Dec: two ways to charge conversion, asked before the rates it replaces. In pieces: the corrugating and the
    # slotting-and-joints steps follow. One rate: one ₹/kg instead, and those steps hide (slotting and joints stay for a
    # factory that also buys sheets, whose boxes still use them; die-cutting stays: it prices mono cartons and extras too)
    {"id": "conversion", "view": "quote", "tab": "corrugated", "line": "flute", "title": "Conversion charge", "when": REELS,
     "fields": [
         ("making.conversion_mode", "How you charge conversion", "conversion_mode",
          "One rate: a single ₹/kg for corrugation, pasting and every machine. In pieces: corrugation and each machine priced from the dieline"),
         ("making.conversion_per_kg", "Conversion, all in", "₹/kg", "Corrugation, pasting, slotting, creasing, cutting and joining, per kg of board",
          "making.conversion_mode=constant"),
         # 19 Dec (EFLUTE_EXTRA E1): shown to a factory that makes an E, F or G flute; on top of either conversion mode
         ("making.microflute_extra_per_kg", "E/F flute extra", "₹/kg",
          "Added per kg when the board has an E, F or G flute. Blank: no extra", MICRO_WHEN + "&" + REELS),
     ]},
    {"id": "sheet_pasting", "view": "quote", "tab": "corrugated", "line": "flute", "title": "Corrugating and pasting",
     "when": "making.conversion_mode!=constant",
     "intro": "Running the corrugator, and pasting the liners onto single-face board on a single-facer line.",
     "fields": [
         ("making.corrugation_by_qty", "Corrugation rate by quantity", "table:corr_slabs",
          "Running the corrugator, ₹ per kg of board, from each quantity up. The first row is from 1 box and covers every order; add rows for bigger orders, e.g. ₹8 from 5,000", REELS + "&making.conversion_mode!=constant"),
         ("making.sheet_pasting_per_m2", "Sheet pasting", "₹/m²/layer",
          "Per pasted layer: 3-ply once, 5-ply twice, 7-ply three times. Blank: in your corrugation ₹/kg", "capability.board_make=single_facer&" + REELS + "&making.conversion_mode!=constant"),
         ("making.paster_sheets_hr", "Pasting machine speed", "sheets/hr", "Per pass. Sets lead time only, never the price",
          "capability.board_make=single_facer&" + REELS),
     ]},
    {"id": "joints", "view": "quote", "tab": "corrugated", "line": "flute", "title": "Slotting and joints", "ops": "rates",
     "when": "making.conversion_mode!=constant|board_source=sheets|board_source=both",
     "op_keys": ["slot_crease", "cutter_creaser", "slotter", "creaser", "printer_slotter", "hole_punch", "side_glue", "stitch", "tape_joint", "lock_bottom"],
     "intro": "Slotted boxes and joints on flute board. We price every route you offer and use the cheapest at the ordered quantity.",
     "fields": []},
    # V5: whether a factory runs a machine is set once, here; Quotation prices the ones ticked
    {"id": "bought_inserts", "view": "quote", "tab": "corrugated", "also": "carton", "title": "Bought inserts",
     "intro": "Foam, EPE, EVA, moulded pulp or honeycomb you buy in for a box. Blank: we price it as a die-cut board insert.",
     "fields": [
         ("bought_inserts.unit", "Bought inserts priced", "insert_unit", "Per piece, or per m² of the box's floor", "capability.inserts_by_type.corrugated~foam|capability.inserts_by_type.carton~foam|capability.inserts_by_type.corrugated~epe|capability.inserts_by_type.carton~epe|capability.inserts_by_type.corrugated~eva|capability.inserts_by_type.carton~eva|capability.inserts_by_type.corrugated~pulp|capability.inserts_by_type.carton~pulp|capability.inserts_by_type.corrugated~honeycomb|capability.inserts_by_type.carton~honeycomb"),
         ("bought_inserts.foam", "Foam insert", "₹", "Your cost for one, or per m² as chosen above, before fitting", "capability.inserts_by_type.corrugated~foam|capability.inserts_by_type.carton~foam"),
         ("bought_inserts.epe", "EPE foam insert", "₹", "", "capability.inserts_by_type.corrugated~epe|capability.inserts_by_type.carton~epe"),
         ("bought_inserts.eva", "EVA foam insert", "₹", "", "capability.inserts_by_type.corrugated~eva|capability.inserts_by_type.carton~eva"),
         ("bought_inserts.pulp", "Moulded pulp insert", "₹", "", "capability.inserts_by_type.corrugated~pulp|capability.inserts_by_type.carton~pulp"),
         ("bought_inserts.honeycomb", "Honeycomb insert", "₹", "", "capability.inserts_by_type.corrugated~honeycomb|capability.inserts_by_type.carton~honeycomb"),
     ]},
    {"id": "board_offset", "view": "quote", "tab": "corrugated", "title": "Offset printing on board", "when": "capability.offset_on_board",
     "fields": [
         ("printing.board_offset_plate", "Plate", "₹/colour", "Blank = your offset plate rate"),
         ("printing.board_offset_setup", "Set-up, first colour", "₹", "Includes setting the press for the job. Blank = your offset make-ready"),
         ("printing.board_offset_setup_extra", "Set-up, each extra colour", "₹/colour", "Blank = the same as the first colour"),
         ("printing.board_offset_per_1000", "Run", "₹/1,000/colour", "Blank = your offset run rate"),
     ]},
    {"id": "flexo", "view": "quote", "tab": "corrugated", "title": "Flexo printing",
     "intro": "Set-up is paid once per order; run cost is per 1,000 sheets through the machine.",
     "fields": [
         ("printing.flexo_plate_per_cm2", "Flexo plate", "₹/cm²", "Plate area is worked out from print coverage", "capability.print_methods~flexo"),
         ("printing.flexo_makeready", "Flexo set-up, first colour", "₹", "Includes setting the machine for the job", "capability.print_methods~flexo"),
         ("printing.flexo_makeready_extra", "Flexo set-up, each extra colour", "₹/colour", "Blank = the same as the first colour", "capability.print_methods~flexo"),
         ("printing.flexo_per_1000", "Flexo run", "₹/1,000/colour", "", "capability.print_methods~flexo"),
         ("step_minimums.flexo", "Flexo minimum", "₹/job", "Lowest charge for a flexo print job: set-up and run together. Blank: no minimum", "capability.print_methods~flexo"),
         ("printing.flexo_pantone_setup", "Pantone ink, each", "₹/job", "Mixing and wash-up for each Pantone. Blank: priced like a normal colour",
          "capability.pantone&capability.print_methods~flexo"),
     ]},
    {"id": "digital", "view": "quote", "tab": "corrugated", "also": ["carton", "rigid"], "title": "Digital printing", "intro": "Corrugated, and your card rate when you have none of your own.",
     "fields": [
         ("printing.digital_per_m2", "Digital print", "₹/m²", "", "capability.print_methods~digital"),
         ("printing.digital_setup", "Digital set-up", "₹/job", "", "capability.print_methods~digital"),
         ("printing.digital_white_per_m2", "White under colour on kraft", "₹/m²",
          "Blank if you don't lay white, or it's in your digital rate", "capability.print_methods~digital"),
     ]},
    {"id": "screen", "view": "quote", "tab": "corrugated", "also": ["carton", "rigid"], "title": "Screen printing", "intro": "Set-up per colour; run per 1,000 impressions per colour.",
     "fields": [
         ("printing.screen_setup", "Screen set-up", "₹/colour", "", "capability.print_methods~screen"),
         ("printing.screen_per_1000", "Screen run", "₹/1,000/colour", "", "capability.print_methods~screen"),
         ("step_minimums.screen", "Screen minimum", "₹/job", "Lowest charge for a screen print job: set-up and run together. Blank: no minimum", "capability.print_methods~screen"),
     ]},
    {"id": "litholam", "view": "quote", "tab": "corrugated", "line": "flute", "title": "Litho-lam (offset top sheet)",
     "intro": "Your offset-printed top sheet, pasted onto flute board. Offset printing rates are just below.",
     "fields": [
         ("making.pasting_unit", "Litho-lam pasting priced", "pasting_unit", "Per m² of board, or per press sheet", LITHO),
         ("making.pasting_per_m2", "Litho-lam pasting", "₹/m²", "Laminating the printed sheet to flute", LITHO),
         ("making.litholam_setup", "Litho-lam set-up", "₹/job", "Once per order: glue and roller set-up. Blank if it's in your pasting rate", LITHO),
         ("capability.litholam_seam", "Allow a seam on oversize top sheets", "bool",
          "A box bigger than your offset press can take its top sheet as 2 printed sheets joined with a seam", LITHO),
         ("capability.litholam_make", "Litho-lam pasted by", "litholam_make", "Machine or hand. Sets lead time only", LITHO),
     ]},
    {"id": "wastage_corrugated", "view": "quote", "tab": "corrugated", "line": "flute", "rows": "corrugated", "title": "Wastage",
     "when": "materials.wastage.mode!=cost&materials.wastage.mode!=stage",                      # 13 Dec: one % of cost leaves nothing to set here
     "intro": "Board lost making the sheet. Set-up sheets and the running % for each machine are in Wastage under For every box type.",
     "fields": [
         ("materials.trim_pct", "Corrugator trim", "%", "Board lost to reel and side trim (3% is typical)", REELS),
         ("materials.startup_m", "Corrugator start-up", "m/order", "Metres of board run once per order before the board is good. 0 for none",
          "materials.wastage.mode!=flat&" + REELS),
         ("materials.pasting_waste_pct", "Pasting waste", "%", "Board lost to misaligned or rejected pasted sheets, on top of trim. 1–3% is typical",
          "capability.board_make=single_facer&" + REELS),
         ("making.litholam_setup_sheets", "Litho-lam set-up sheets", "sheets", "Sheets spoilt setting up each job. Blank for none", LITHO),
     ]},
    {"id": "curve_corrugated", "view": "quote", "tab": "corrugated", "title": "Price by quantity", "special": "curve",
     "intro": "How the price of the sample box falls as the order grows. Check it against how you really quote.",
     "fields": []},

    # 15 Dec (panel matrix M6): set-once settings live in Factory, never in Quotation (R5)
    # ---- Quotation, Mono carton tab
    {"id": "carton", "view": "quote", "tab": "carton", "title": "Mill prices",
     "intro": "Your carton line. GSM you stock and what each board costs delivered.",
     "fields": [
         ("carton.boards", "Carton boards", "table:carton_prices", "₹ per kg delivered for each board you stock (Factory → Mono carton). Tap a GSM to give it its own price", CARD),
         ("finishing.metallic_paper_unit", "Metallic paper priced", "metallic_unit", "", "capability.extras~metallic_paper"),
         ("finishing.metallic_paper_premium", "Metallic paper extra", "₹/m²", "", "capability.extras~metallic_paper"),
     ]},
    {"id": "carton_cutter", "view": "quote", "tab": "carton", "title": "Die-cutting, carton line",
     "intro": "Your platen or Bobst for card cartons and rigid wraps. Blank uses your corrugated die-cutting rates.",
     "fields": [
         ("carton.die_cut.die_base", "Die, fixed part", "₹", "Blank = your die-cutting rate", "capability.carton_backings~card"),
         ("carton.die_cut.cut_per_inch", "Cutting rule", "₹/inch", "Blank = your die-cutting rate", "capability.carton_backings~card"),
         ("carton.die_cut.crease_per_inch", "Creasing rule", "₹/inch", "Blank = your die-cutting rate", "capability.carton_backings~card"),
         ("carton.die_cut.setup", "Die-cutting set-up", "₹/job", "Blank = your die-cutting rate", "capability.carton_backings~card"),
         ("carton.die_cut.per_1000", "Die-cutting run", "₹/1,000 sheets", "Blank = your die-cutting rate", "capability.carton_backings~card"),
         ("step_minimums.carton_die_cut", "Die-cutting minimum", "₹/job", "Lowest charge for a carton-line die-cutting job. Blank: no minimum", "capability.carton_backings~card"),
         ("carton.rotary_die.die_base", "Rotary die, fixed part", "₹", "Blank = your corrugated rotary-die rate", "carton.cut_methods~rotary"),
         ("carton.rotary_die.rule_per_inch", "Rotary die, rule", "₹/inch", "Blank = your corrugated rotary-die rate", "carton.cut_methods~rotary"),
         ("carton.rotary_die.setup", "Rotary set-up", "₹/job", "Blank = your corrugated rotary-die rate", "carton.cut_methods~rotary"),
         ("carton.rotary_die.per_1000", "Rotary run", "₹/1,000 sheets", "Blank = your corrugated rotary-die rate", "carton.cut_methods~rotary"),
         ("carton.digital_cut.setup", "Digital cutting set-up", "₹/job", "Blank = your corrugated digital-cutting rate", "carton.cut_methods~digital"),
         ("carton.digital_cut.per_sheet", "Digital cutting, per sheet", "₹/sheet", "Blank = your corrugated digital-cutting rate", "carton.cut_methods~digital"),
     ]},
    {"id": "folder", "view": "quote", "tab": "carton", "title": "Folder-gluer", "intro": "Side seam and crash-lock bottoms on your carton line.",
     "fields": [
         ("carton.folder_gluer.setup", "Folder-gluer set-up", "₹/job", "", CARD),
         ("carton.folder_gluer.per_1000", "Folder-gluer run", "₹/1,000 boxes", "Side seam", CARD),
         ("carton.folder_gluer.lock_per_1000", "Crash-lock bottom, extra", "₹/1,000 boxes", "", CARD),
         ("step_minimums.folder_gluer", "Folder-gluer minimum", "₹/job", "Lowest charge for a folder-gluer job: set-up and run together. Blank: no minimum", CARD),
         ("carton.hand_glue_per_box", "Hand gluing", "₹/box",
          "Leave blank if you don't. We use whichever is cheaper at each quantity; crash-lock stays on the machine", CARD),
     ]},
    {"id": "offset", "view": "quote", "tab": "carton", "also": "rigid", "title": "Offset printing",
     "intro": "Prints your mono cartons and litho-lam sheets. Set-up is paid once per order; run cost is per 1,000 sheets.",
     "fields": [
         ("printing.offset_plate", "Offset plate", "₹/colour", "", "capability.print_methods_by_type.carton~offset|capability.print_methods_by_type.rigid~offset"),
         ("printing.offset_plate_unit", "Offset plate priced", "plate_unit", "Per plate, or per m² of your press sheet (a plate a colour)",
          "capability.print_methods_by_type.carton~offset|capability.print_methods_by_type.rigid~offset"),
         ("printing.offset_makeready", "Offset make-ready, first colour", "₹", "Includes setting the press for the job", "capability.print_methods_by_type.carton~offset|capability.print_methods_by_type.rigid~offset"),
         ("printing.offset_makeready_extra", "Offset make-ready, each extra colour", "₹/colour", "Blank = the same as the first colour", "capability.print_methods_by_type.carton~offset|capability.print_methods_by_type.rigid~offset"),
         ("printing.offset_per_1000", "Offset run, per colour", "₹/1,000 sheets", "₹1 a sheet a colour is 1,000", "capability.print_methods_by_type.carton~offset|capability.print_methods_by_type.rigid~offset"),
         ("printing.pantone_setup", "Pantone ink, each", "₹/job", "Mixing and wash-up for each Pantone. Blank: priced like a normal colour",
          "capability.pantone&capability.print_methods_by_type.carton~offset|capability.print_methods_by_type.rigid~offset"),
         ("printing.offset_extra_pass", "Second pass on the press", "₹/job", "When colours exceed your press units. Blank: no extra",
          "capability.print_methods_by_type.carton~offset|capability.print_methods_by_type.rigid~offset"),
         ("step_minimums.offset", "Offset minimum", "₹/job", "Lowest charge for an offset print job: make-ready and run together. Blank: no minimum", "capability.print_methods_by_type.carton~offset|capability.print_methods_by_type.rigid~offset"),
         ("printing.offset_slabs", "Offset run by sheets", "table:offset_slabs",
          "Your offset run. Add breaks if you charge less per 1,000 sheets on bigger jobs", "capability.print_methods_by_type.carton~offset|capability.print_methods_by_type.rigid~offset"),
     ]},
    {"id": "digital_card", "view": "quote", "tab": "carton", "also": "rigid", "title": "Digital printing on card",
     "intro": "Cartons and rigid wraps, if your card digital press costs differ. Blank uses your corrugated digital rate.",
     "fields": [
         ("printing.digital_card_per_m2", "Digital print on card", "₹/m²", "", "capability.print_methods_by_type.carton~digital&capability.carton_backings~card"),
         ("printing.digital_card_setup", "Digital set-up on card", "₹/job", "", "capability.print_methods_by_type.carton~digital&capability.carton_backings~card"),
     ]},
    {"id": "screen_card", "view": "quote", "tab": "carton", "title": "Screen printing on card",
     "intro": "Set-up per colour; run per 1,000 impressions per colour. Your own rates for cartons.",
     "fields": [
         ("printing.screen_card_setup", "Screen set-up, per colour", "₹", "", "capability.print_methods_by_type.carton~screen&capability.carton_backings~card"),
         ("printing.screen_card_per_1000", "Screen run, per colour", "₹/1,000 impressions", "", "capability.print_methods_by_type.carton~screen&capability.carton_backings~card"),
         ("step_minimums.screen_card", "Screen minimum", "₹/job", "Lowest charge for a screen job on card. Blank: no minimum", "capability.print_methods_by_type.carton~screen&capability.carton_backings~card"),
     ]},
    {"id": "wastage_carton", "view": "quote", "tab": "carton", "rows": "carton", "title": "Wastage", "when": "materials.wastage.mode!=cost&materials.wastage.mode!=stage",
     "intro": "Sheets lost on the carton line. Die-cutting and the other shared machines are in Wastage under For every box type.",
     "fields": []},
    {"id": "curve_carton", "view": "quote", "tab": "carton", "title": "Price by quantity", "special": "curve",
     "intro": "How the price of the sample box falls as the order grows. Check it against how you really quote.",
     "fields": []},

    # ---- Quotation, Rigid tab (RIGID_SPEC §2). Offset, lamination, foil, die-cutting, margin and minimum job are shared
    # (Mono carton tab / For every box type); the maker shows them as "Also in your rigid price".
    {"id": "rigid_board", "view": "quote", "tab": "rigid", "title": "Greyboard",
     "intro": "Board pieces are guillotine-cut from your sheet and priced by weight.",
     "fields": [
         ("rigid.boards", "Board prices", "table:rigid_board_prices",
          "One row a board: greyboard or kappa, thickness, GSM and ₹ per kg delivered. Mark the default for each thickness", RIGID),     # RIGID_BOARDS_MATRIX
     ]},
    {"id": "rigid_wrap", "view": "quote", "tab": "rigid", "title": "Wrap paper",
     "intro": "The paper wrapped round each piece, before printing. Print and lamination use your offset and finishing rates.",
     "fields": [
         ("rigid.wraps", "Wrap papers", "table:rigid_wraps", "₹ per kg (give the GSM), per m² or per sheet, for each paper you offer", RIGID),
         ("rigid.inside.paper_per_m2", "Inside lining paper", "₹/m²", "Optional. Blank uses the outside wrap's rate", RIGID + "&capability.rigid.linings~paper"),
         ("rigid.extras.liner_per_m2", "Book-box cover liner", "₹/m²", "Paper lining a book box's cover; also the hinged-lid box's plain paper hinge strip", RIGID),
         ("rigid.inside.gold_per_m2", "Gold inside paper", "₹/m²", "Your price for gold paper inside the box", RIGID + "&capability.rigid.linings~gold"),
         ("rigid.glue_per_m2", "Glue", "₹/m²", "Optional. Per m² of paper wrapped or lined", RIGID),
         ("rigid.printed_wrap_per_sheet", "Printed wrap, per sheet", "₹/sheet", "What your supplier charges for one printed sheet, cut to size. Lamination and foil are still added", RIGID + "&rigid.wrap_printed=bought"),
     ]},
    # ---- Quotation, Rigid tab: the wrap's own printing (15 Dec): the same rows as Mono carton, its own numbers
    {"id": "rigid_print", "view": "quote", "tab": "rigid", "title": "Printing on wraps",
     "intro": "Printing the wrap paper. Your own rates for rigid boxes. Blank: your Mono carton rate.",
     "fields": [
         ("rigid.print.digital_card_per_m2", "Digital print on the wrap", "₹/m²", "", "capability.print_methods_by_type.rigid~digital"),
         ("rigid.print.digital_card_setup", "Digital set-up", "₹/job", "", "capability.print_methods_by_type.rigid~digital"),
         ("rigid.print.screen_card_setup", "Screen set-up, per colour", "₹", "", "capability.print_methods_by_type.rigid~screen"),
         ("rigid.print.screen_card_per_1000", "Screen run, per colour", "₹/1,000 impressions", "", "capability.print_methods_by_type.rigid~screen"),
     ]},
    {"id": "rigid_extras", "view": "quote", "tab": "rigid", "title": "Closures, linings and inserts",
     "intro": "Fitted, per box.",
     "fields": [
         ("rigid.extras.magnet_pair", "Magnet pair", "₹/pair", "Two magnets, fitted", RIGID + "&capability.rigid.closures~magnet"),
         ("rigid.extras.ribbon", "Ribbon", "₹/box", "Tie or drawer pull, fitted", RIGID + "&capability.rigid.closures~ribbon"),
         ("rigid.extras.rope_handle_pair", "Rope handles, fitted", "₹/pair", "A pair of paper or cotton rope handles, fitted", RIGID + "&capability.rigid.closures~handles"),
         ("rigid.inserts.eva_per_m2", "EVA insert", "₹/m²", "Per m² of box floor, cut to shape", RIGID + "&capability.rigid.inserts~eva"),
         # 17 Dec (AUDIT_FIX R10): the thickness the rate is for; the insert fills the box's depth, priced in proportion
         ("rigid.inserts.eva_ref_mm", "EVA rate is for", "mm thick", "The insert is as deep as the box and priced in proportion. Blank: the floor rate at any depth", RIGID + "&capability.rigid.inserts~eva"),
         ("rigid.inserts.foam_per_m2", "Foam insert", "₹/m²", "Per m² of box floor", RIGID + "&capability.rigid.inserts~foam"),
         ("rigid.inserts.foam_ref_mm", "Foam rate is for", "mm thick", "The insert is as deep as the box and priced in proportion. Blank: the floor rate at any depth", RIGID + "&capability.rigid.inserts~foam"),
         ("rigid.inserts.satin_per_box", "Satin lining", "₹/box", "", RIGID + "&capability.rigid.inserts~satin"),
         ("rigid.inserts.satin_per_m2", "Satin lining, by size", "₹/m²", "Per m² of fabric: floor and four walls. Blank: the ₹ a box above", RIGID + "&capability.rigid.inserts~satin"),
         ("rigid.inserts.velvet_per_box", "Velvet lining", "₹/box", "Blank (and no ₹/m² below): you don't offer it", RIGID + "&capability.rigid.inserts~velvet"),
         ("rigid.inserts.velvet_per_m2", "Velvet lining, by size", "₹/m²", "Per m² of fabric: floor and four walls. Blank: the ₹ a box above", RIGID + "&capability.rigid.inserts~velvet"),
     ]},
    {"id": "rigid_hand", "view": "quote", "tab": "rigid", "title": "Hand work",
     "intro": "Per piece and per box, by hand. A lid-and-base box is two wrapped pieces; a book box adds its cover.",
     "fields": [
         ("rigid.hand.wrap_per_shell", "Wrapping per piece", "table:rigid_bands",
          "Small under 0.06 m² of wrap, medium under 0.15 m², large above", RIGID),
         ("rigid.hand.corner_stay_per_shell", "Corner staying", "₹/piece", "Taping the four corners of a base or lid", RIGID),
         ("rigid.hand.board_cut_setup", "Board cutting set-up", "₹/job", "", RIGID),
         ("rigid.hand.board_cut_per_piece", "Board cutting", "₹/piece", "Every greyboard piece cut", RIGID),
         ("rigid.hand.assembly_per_box", "Assembly", "₹/box", "Fitting parts together; a book box counts 3, a drawer 1, a neck box 2", RIGID),
         ("rigid.hand.labour_day_inr", "Or by labour time: a day's wage", "₹/day", "Optional. With minutes a box, replaces the rates above", RIGID),
         ("rigid.hand.minutes", "Minutes a box, by design", "table:rigid_minutes", "One person's minutes to make one box", RIGID),
         ("rigid.inside.fit_per_shell", "Fitting an inside lining", "₹/piece", "Optional. Per base, lid or sleeve lined", RIGID + "&capability.rigid.linings~paper|capability.rigid.linings~gold"),
     ]},
    {"id": "rigid_machine", "view": "quote", "tab": "rigid", "title": "Machine line",
     "intro": "Your automatic wrapping line. We use the cheaper of hand or machine at each quantity.",
     "fields": [
         ("rigid.machine.setup", "Machine set-up", "₹/job", "", RIGID + "&" + RIGID_MACHINE),
         ("rigid.machine.per_shell", "Machine run", "₹/piece", "Per wrapped piece", RIGID + "&" + RIGID_MACHINE),
         ("step_minimums.rigid_machine", "Machine line minimum", "₹/job", "Lowest charge for a job on the wrapping line: set-up and run together. Blank: no minimum", RIGID + "&" + RIGID_MACHINE),
     ]},
    {"id": "wastage_rigid", "view": "quote", "tab": "rigid", "rows": "carton", "title": "Wastage",
     "intro": "Board and wrap lost, and boxes thrown away at QC. Set-up sheets for each machine are in Wastage under For every box type.",
     "fields": [
         ("rigid.board_waste_pct", "Board waste", "%", "Board lost beyond the sheet fit", RIGID),
         ("rigid.wrap_waste_pct", "Wrap wastage", "%", "Running loss on wrap sheets; set-up sheets come from Wastage", RIGID),
         ("rigid.reject_pct", "Rejected at QC", "%", "Optional. Boxes you throw away, as % of cost", RIGID),
     ]},
    {"id": "curve_rigid", "view": "quote", "tab": "rigid", "title": "Price by quantity", "special": "curve",
     "intro": "How the price of the sample box falls as the order grows. Check it against how you really quote.",
     "fields": []},

    # ---- Quotation, For every box type (below the tabs)
    {"id": "cutting", "view": "quote", "tab": "common", "title": "Die-cutting and extras", "ops": "rates",
     "op_keys": ["die_cut", "rotary_die", "digital_cut", "strip", "window_patch", "hand_assembly"],
     "intro": "One die-cutter for every box you make. The dieline measures the rule, cut-outs and joints of each box; we price every route you offer and use the cheapest at the ordered quantity.",
     "fields": []},
    {"id": "finishing", "view": "quote", "tab": "common", "title": "Finishing", "intro": "Per m² of sheet, which includes the trim around the box.",
     "fields": [
         ("finishing.gloss_lam_per_m2", "Gloss lamination (BOPP)", "₹/m²", "", "capability.finishes_by_type.corrugated~gloss_lam"),
         ("finishing.matte_lam_per_m2", "Matte lamination (BOPP)", "₹/m²", "", "capability.finishes_by_type.corrugated~matte_lam"),
         ("finishing.soft_touch_per_m2", "Soft-touch lamination", "₹/m²", "A velvet-feel film. Blank: you don't offer it", "capability.finishes_by_type.corrugated~soft_touch"),
         ("finishing.thermal_per_m2", "Thermal lamination", "₹/m²", "A heat-bonded film with no glue. Blank: you don't offer it", "capability.finishes_by_type.corrugated~thermal"),
         ("finishing.pet_lam_per_m2", "PET lamination", "₹/m²", "A stiff, clear polyester film, tougher than BOPP. Blank: you don't offer it", "capability.finishes_by_type.corrugated~pet_lam"),
         ("finishing.varnish_per_m2", "Water-based coating (aqueous varnish)", "₹/m²", "Water-based; costs less than lamination", "capability.finishes_by_type.corrugated~varnish"),
         ("finishing.uv_varnish_per_m2", "UV varnish", "₹/m²", "A hard, glossy cured coating. Blank: you don't offer it", "capability.finishes_by_type.corrugated~uv_varnish"),
         ("finishing.drip_off_per_m2", "Drip-off UV", "₹/m²", "UV coating that leaves a raised texture where a pattern is printed. Blank: you don't offer it", "capability.finishes_by_type.corrugated~drip_off"),
         ("finishing.uv_matte_per_m2", "UV matte coating", "₹/m²", "A UV-cured coat with a matte look. Blank: you don't offer it", "capability.finishes_by_type.corrugated~uv_matte"),
         ("finishing.food_grade_per_m2", "Food-grade coating", "₹/m²", "A coating safe for direct food contact. Blank: you don't offer it", "capability.finishes_by_type.corrugated~food_grade"),
         ("step_minimums.laminate", "Lamination minimum", "₹/job", "Lowest charge for a lamination job, gloss or matte. Blank: no minimum", "capability.finishes_by_type.corrugated~gloss_lam|capability.finishes_by_type.corrugated~matte_lam|capability.finishes_by_type.corrugated~soft_touch|capability.finishes_by_type.corrugated~thermal|capability.finishes_by_type.corrugated~pet_lam"),
         ("step_minimums.varnish", "Varnish minimum", "₹/job", "Lowest charge for a varnish or UV coating job. Blank: no minimum", "capability.finishes_by_type.corrugated~varnish|capability.finishes_by_type.corrugated~uv_varnish|capability.finishes_by_type.corrugated~drip_off|capability.finishes_by_type.corrugated~uv_matte|capability.finishes_by_type.corrugated~food_grade"),
         ("step_minimums.spot_uv", "Spot UV minimum", "₹/job", "Lowest charge for a spot or raised UV job. Blank: no minimum", "capability.extras_by_type.corrugated~spot_uv|capability.extras_by_type.corrugated~raised_uv"),
         ("step_minimums.foil", "Foil minimum", "₹/job", "Lowest charge for a hot or cold foil job. Blank: no minimum", "capability.extras_by_type.corrugated~foil|capability.extras_by_type.corrugated~cold_foil"),
         ("step_minimums.emboss", "Emboss minimum", "₹/job", "Lowest charge for an emboss, deboss or texture job. Blank: no minimum", "capability.extras_by_type.corrugated~emboss|capability.extras_by_type.corrugated~deboss|capability.extras_by_type.corrugated~textured"),
         ("step_minimums.metallic_ink", "Metallic ink minimum", "₹/job", "Lowest charge for a metallic ink job. Blank: no minimum", "capability.extras_by_type.corrugated~metallic_ink"),
         ("finishing.spot_uv_block", "Spot UV screen", "₹", "One-time", "capability.extras_by_type.corrugated~spot_uv"),
         ("finishing.spot_uv_per_m2", "Spot UV run", "₹", "In the unit above", "capability.extras_by_type.corrugated~spot_uv"),
         ("finishing.foil_per_sq_in", "Hot foil by area", "₹/sq in", "Priced by the area the foil covers. Blank: a per-1,000 rate saved earlier still applies", "capability.extras_by_type.corrugated~foil"),
         ("finishing.foil_block_per_sq_in", "Foil block by area", "₹/sq in", "One block per design, priced by its area. Blank: a flat block saved earlier still applies", "capability.extras_by_type.corrugated~foil"),
         ("finishing.foil_min_block", "Foil block minimum", "₹", "With the block by area", "capability.extras_by_type.corrugated~foil"),
         ("finishing.cold_foil_block", "Cold foil plate", "₹", "One-time", "capability.extras_by_type.corrugated~cold_foil"),
         ("finishing.cold_foil_per_1000", "Cold foil run", "₹/1,000", "", "capability.extras_by_type.corrugated~cold_foil"),
         ("finishing.emboss_block", "Emboss block", "₹", "One-time", "capability.extras_by_type.corrugated~emboss"),
         ("finishing.emboss_per_1000", "Embossing run", "₹/1,000", "", "capability.extras_by_type.corrugated~emboss"),
         ("finishing.deboss_block", "Deboss block", "₹", "One-time", "capability.extras_by_type.corrugated~deboss"),
         ("finishing.deboss_per_1000", "Debossing run", "₹/1,000", "", "capability.extras_by_type.corrugated~deboss"),
         ("finishing.metallic_ink_setup", "Metallic ink set-up", "₹/job", "", "capability.extras_by_type.corrugated~metallic_ink"),
         ("finishing.metallic_ink_per_1000", "Metallic ink run", "₹/1,000", "", "capability.extras_by_type.corrugated~metallic_ink"),
         ("finishing.raised_uv_block", "Raised UV screen", "₹", "One-time", "capability.extras_by_type.corrugated~raised_uv"),
         ("finishing.raised_uv_per_1000", "Raised UV run", "₹/1,000", "", "capability.extras_by_type.corrugated~raised_uv"),
         ("finishing.textured_block", "Texture plate", "₹", "One-time", "capability.extras_by_type.corrugated~textured"),
         ("finishing.textured_per_1000", "Textured effect run", "₹/1,000", "", "capability.extras_by_type.corrugated~textured"),
     ]},
    {"id": "wastage", "view": "quote", "tab": "common", "title": "Wastage", "special": "wastage",
     "intro": "Sheets spoiled while setting up each machine, plus a running loss during the run.", "fields": []},
    {"id": "other", "view": "quote", "tab": "common", "title": "Other charges", "intro": "Margin applies to these.",
     "fields": [
         ("other_charges", "Other charges", "table:other", "Misc costs your sheet adds (overheads, testing...). Inward freight goes under Board and paper. Margin applies"),
     ]},
    {"id": "commercial", "view": "quote", "tab": "common", "title": "Margin and terms",
     "intro": "What every quote states. Brands compare these as much as the price. Quotes are ex-works: freight is confirmed at dispatch.",
     "fields": [
         ("commercial.margin_pct", "Margin", "%", "Added on top of your costs"),
         ("commercial.margin_by_qty", "Margin by quantity", "table:margin_slabs",
          "Optional. A different margin from a quantity up, e.g. 10% from 5,000 boxes. Empty: your one margin"),
         ("rigid.margin_pct", "Rigid boxes, if different", "%", "Optional. Blank uses your margin for every box type", RIGID),
         ("making.packing_per_box", "Packing", "₹/box", ""),
         ("commercial.gst_pct", "GST", "%", "5% for corrugated boxes (HSN 4819) since 22 Sep 2025"),
         ("commercial.charges_tools", "On a new design, do you charge plates and a die?", "yes_no",
          "No: new designs are priced with no plate or die cost, on every box type. Yes: your plate and die prices are used"),
         ("commercial.tooling", "Die and plates", "tooling", "Separate lines (recommended) or spread into the box price"),
         ("commercial.tooling_spread", "Spread over", "tooling_spread", "", "commercial.tooling=spread"),
         ("commercial.tooling_spread_boxes", "Number of boxes", "boxes", "Die and plates ÷ this number, per box",
          "commercial.tooling=spread&commercial.tooling_spread=boxes"),
         ("commercial.tooling_margin", "Add margin to spread tooling", "bool", "", "commercial.tooling=spread"),
         ("commercial.repeat_discount_pct", "Discount on reorders", "%", "Off the box price when a brand reorders the same design"),
         ("commercial.payment", "Payment terms", "", ""),
         ("commercial.validity_days", "Quote valid for", "days", ""),
         ("commercial.lead.plain", "Lead time, plain", "days", "Working days from artwork approval"),
         ("commercial.lead.printed", "Lead time, printed", "days", ""),
         ("commercial.lead.new_die", "Extra for a new die", "days", ""),
         ("rigid.lead_days", "Rigid lead time", "days", "Working days from artwork approval; a new die adds its days", RIGID),
     ]},
    # no Samples section (founder, Dec 2026): a saved sample price still applies; new factories offer none
    {"id": "delivery", "view": "quote", "tab": "common", "title": "Freight and samples",
     "intro": "Optional. Blank freight keeps your quotes ex-works; blank sample price means you don't offer samples.",
     "fields": [
         ("commercial.freight.unit", "Freight priced", "freight_unit", "Per kg of boxes, or per box"),
         ("commercial.freight.local", "Freight, local", "₹/kg", "Same area: the first 3 pincode digits match yours. Blank: freight at actuals"),
         ("commercial.freight.state", "Freight, in your state", "₹/kg", "Blank: freight at actuals"),
         ("commercial.freight.national", "Freight, other states", "₹/kg", "Blank: freight at actuals"),
         ("commercial.sample_inr", "Sample price", "₹", "Blank: you don't offer samples. 0: free"),
         ("commercial.sample_unit", "Sample priced", "sample_unit", "", "commercial.sample_inr!=null"),
         ("commercial.sample_days", "Sample ready in", "days", "Working days", "commercial.sample_inr!=null"),
     ]},
]
QUOTE_TABS = [("corrugated", "Corrugated"), ("carton", "Mono carton"), ("rigid", "Rigid")]

# Quotation "Essentials" (research/maker-ui-audit/sections/DECISION.md): the rates that move a quote most, shown first in
# each tab and in For every box type; every other section sits under a closed "More rates". Each path is an input of a
# Quotation section (operations as operations.<key>.<field>) and lands in the group its own section shows in, so a
# litho-lam-only factory gets its flute-board rates in the Mono carton tab. Only the inputs that apply to a factory show
# (8-10 for a typical card). Board grades stay under More rates: they change about once a year.
ESSENTIALS = [
    # Corrugated: the mill prices, then the conversion rates every corrugated route reads
    "materials.paper_bf", "board_rates.ply_3", "board_rates.ply_5",   # the shade premium is in Mill prices and Monthly, not here (T5: keeps the list under ten)
    "board_rates.ply_7", "board_rates.ply_9",
    "making.corrugation_by_qty", "making.sheet_pasting_per_m2",
    "printing.flexo_plate_per_cm2", "printing.flexo_makeready", "printing.flexo_per_1000",
    "operations.slot_crease.setup", "operations.slot_crease.per_1000", "operations.side_glue.per_box",
    # Mono carton
    "carton.boards", "making.pasting_per_m2",
    "printing.offset_plate", "printing.offset_makeready", "printing.offset_slabs",
    "carton.folder_gluer.setup", "carton.folder_gluer.per_1000",
    # Rigid
    "rigid.boards", "rigid.wraps", "rigid.hand.wrap_per_shell", "rigid.hand.assembly_per_box",
    "rigid.machine.per_shell", "rigid.extras.magnet_pair",
    # For every box type
    "commercial.margin_pct",
    "operations.die_cut.die_base", "operations.die_cut.cut_per_inch", "operations.die_cut.setup", "operations.die_cut.per_1000",
    "printing.digital_per_m2", "finishing.gloss_lam_per_m2", "finishing.matte_lam_per_m2",
    "printing.screen_setup", "printing.screen_per_1000",
]
# Monthly prices for returning factories: mill prices and the date they were set, grouped by box type. These rates
# move out of Essentials when the Monthly view is available. The kraft shade premium stays next to the stock selector
# under Board and paper, and Monthly prices edits the same rate. Rigid: greyboard ₹/kg and wrap paper rates.
MONTHLY = [        # Q7: every mill price (what is bought by the kg, m² or sheet and moves with the market); a mirror, never a move
    # corrugated
    "materials.paper_bf", "materials.paper_gsm_extra", "materials.kraft_shade_extra",          # 16 Dec (FACTORY_FIRST): stock ticks are not prices
    "materials.white_top_per_kg", "materials.white_top_by_bf", "materials.duplex_grey_per_kg", "materials.duplex_grey_by_gsm", "materials.duplex_white_back_per_kg", "materials.duplex_white_by_gsm",     # 16 Dec (DUPLEX_KINDS): each paper's own price
    "materials.starch_per_kg", "board_rates.unit", "board_rates.ply_3", "board_rates.ply_5", "board_rates.ply_7", "board_rates.ply_9",
    "board_rates.inward_freight_pct",
    # mono carton
    "carton.boards",
    # rigid
    "rigid.boards", "rigid.wraps", "rigid.inside.paper_per_m2", "rigid.inside.gold_per_m2",
]

# The name a factory's people say for a field, shown in brackets beside the official label (maker.js lab()). First cut from
# trade usage: flexo plate is "stereo" on the shop floor. Keys are rate-card paths; a path not in RATE_SECTIONS is a bug.
TRADE_NAMES = {
    "printing.flexo_plate_per_cm2": "stereo",
    "printing.flexo_makeready": "make-ready",
    "printing.offset_plate": "CTP plate",
    "printing.screen_setup": "silk screen",
    "printing.digital_white_per_m2": "white underbase",
    "finishing.gloss_lam_per_m2": "BOPP gloss",
    "finishing.matte_lam_per_m2": "matt film",
    "finishing.spot_uv_per_m2": "spot varnish",
    "finishing.raised_uv_per_1000": "3D UV",
    "finishing.emboss_block": "emboss die",
    "finishing.deboss_block": "deboss die",
    "carton.folder_gluer.setup": "gluing machine",
    "carton.folder_gluer.lock_per_1000": "auto-lock bottom",
    "carton.hand_glue_per_box": "hand pasting",
    "carton.glue_flap_mm": "glue lap",
    "geometry.glue_flap_mm": "glue lap",
    "geometry.caliper_mm": "caliper",
    "materials.takeup.E": "micro flute",
    "materials.startup_m": "start-up waste",
    "materials.paper_bf": "brown paper",
    "board_rates.ply_3": "single wall",
    "board_rates.ply_5": "double wall",
    "board_rates.ply_7": "triple wall",
    "capability.flute_combos": "ply",
    "capability.carton_backings": "folding cartons",
    "capability.inserts_by_type.corrugated": "dividers",
    "commercial.tooling": "tooling",
    "rigid.boards": "chipboard",
    "rigid.hand.wrap_per_shell": "shell = lid or base",
    "rigid.hand.corner_stay_per_shell": "corner pasting",
}


# ---------------------------------------------------------------- one visibility rule (TAB3 + founder: Quotation is dynamic)
# A field shows only when its "when" holds for the card (maker.js shown() is the same rule, token for token). Besides
# "path=value", "path!=value", "path~value", "path" and "a|b", "a&b": "need:<op>" holds when the designs ticked for the box
# types made imply that operation (pricing.design_ops), or ALWAYS_OPS says so. Hidden values stay saved and still price.
ALWAYS_OPS = {"hand_assembly": quote_tree.INSERTS_CORR + "|" + quote_tree.INSERTS_CARTON, "window_patch": "capability.materials~carton"}   # T7: a mono carton can always ask for a window     # implied by a capability tick, not by a design


def implied_ops(rc):
    """Operations the factory's ticked designs (per box type made) imply: slotting for slotted designs, die-cutting for
    die-cut ones, lock-bottom gluing for crash-lock, window patching for window cartons... Mono cartons on card are
    always die-cut."""
    full = pricing.full_rate_card(rc)
    made = pricing.materials_offered(full)
    by = full["capability"].get("designs_by_material")
    codes = []
    for mat in ("corrugated", "carton"):
        if mat not in made:
            continue
        lst = by.get(mat) if isinstance(by, dict) and isinstance(by.get(mat), list) else None
        if lst is None:
            lst = [c for c in pricing.maker_designs(full)
                   if any(r in designs.materials_of(designs.get(c)) for r in pricing.DESIGN_MATERIAL_ROUTES[mat])]
        codes += lst
    out = set()
    for c in codes:
        d = designs.get(c)
        if d:
            out |= set(pricing.design_ops(d))
    if "card" in pricing.routes_offered(full):
        out.add("die_cut")
    if "slot_crease" in out:                       # the slotting line machine by machine, and the hole punch (Q3)
        out |= {"cutter_creaser", "slotter", "creaser", "printer_slotter", "hole_punch"}
    for op, when in ALWAYS_OPS.items():
        if shown(when, full, set()):
            out.add(op)
    return out


def _get(o, path):
    for k in path.split("."):
        o = o.get(k) if isinstance(o, dict) else None
    return o


def shown(when, rc, need=None):
    """maker.js shown(), for the server and the tests: does a field with this condition show for this card?"""
    if not when:
        return True
    full = pricing.full_rate_card(rc)
    carton_made = "carton" in pricing.materials_offered(full)

    def listed(p):
        # 13 Dec bug fix: a mono-carton backing left saved after Mono carton is unticked must not keep its fields asked
        if p == "capability.carton_backings" and not carton_made:
            return []
        return [str(x) for x in (_get(full, p) or [])]

    def one(c):
        if c.startswith("!"):                              # 15 Dec (R3): "!path" is true when the value is blank
            return not one(c[1:])
        if c.startswith("need:"):
            n = implied_ops(full) if need is None else need
            return c[5:] in n
        if "!~" in c:                                      # list does not contain (T5)
            p, v = c.split("!~", 1)
            return v not in listed(p)
        if "~" in c:
            p, v = c.split("~", 1)
            return v in listed(p)
        if "!=" in c:
            p, v = c.split("!=", 1)
            x = _get(full, p)
            return ("null" if x is None else str(x)) != v
        if "=" in c:
            p, v = c.split("=", 1)
            return str(_get(full, p)) == v
        return bool(_get(full, c))
    return all(any(one(c) for c in grp.split("|")) for grp in when.split("&"))


def _op(k):
    return next(o for o in OPERATIONS if o["key"] == k)


def _mc(key, label, what, used_for, tick, limits=(), rates=()):
    """A machine card: its name, what it is and what it is used for, the tick it writes, its size limits (asked on the card), and the
    Quotation rates it carries (shown only while it is ticked: tests/test_panel_matrix.py)."""
    return {"key": key, "label": label, "what": what, "used_for": used_for, "tick": tick, "limits": list(limits), "rates": list(rates)}


def _op_mc(k, tick=None, limits=(), rates=()):
    o = _op(k)
    return _mc(k, o["label"], o["what"], o["used_for"], tick or {"path": f"operations.{k}.offered"}, limits, rates)


# 15 Dec: "Machines you run" is the same card on every tab: one card a machine (tick, name, what it is, used for, its size limits).
# Built once OPERATIONS exists (MACHINES at the end of this file).
def _machines():
  return {
    "corrugated": [_op_mc(k, limits=["capability.diecut_max_mm"] if k == "die_cut" else ()) for k in
                   ("slot_crease", "cutter_creaser", "slotter", "creaser", "printer_slotter", "hole_punch", "die_cut", "rotary_die", "digital_cut",
                    "strip", "side_glue", "stitch", "tape_joint", "lock_bottom", "window_patch")],
    "carton": [
        _op_mc("die_cut", {"path": "carton.cut_methods", "member": "flat"}, rates=["carton.die_cut.die_base", "carton.die_cut.setup", "carton.die_cut.per_1000"]),
        _op_mc("rotary_die", {"path": "carton.cut_methods", "member": "rotary"}, rates=["carton.rotary_die.die_base", "carton.rotary_die.per_1000"]),
        _op_mc("digital_cut", {"path": "carton.cut_methods", "member": "digital"}, rates=["carton.digital_cut.setup", "carton.digital_cut.per_sheet"]),
        _op_mc("strip", {"path": "carton.strip_offered"}, rates=["carton.strip_per_1000"]),
        _op_mc("window_patch", rates=["carton.window_per_box_by_qty", "step_minimums.window_patch"]),
        _mc("folder_gluer", "Folder-gluer", "Folds and glues the side seam of the flat carton in one pass.", "Tuck-end, sleeve and seal-end cartons",
            {"path": "carton.folder_gluer.offered"}, ["carton.folder_gluer.min_mm", "carton.folder_gluer.max_mm"],
            ["carton.folder_gluer.setup", "carton.folder_gluer.per_1000", "step_minimums.folder_gluer"]),
        _mc("crash_lock", "Crash-lock bottoms", "The folder-gluer also glues the auto-lock bottom, so the carton pops open.", "Crash-lock (auto-bottom) cartons",
            {"path": "carton.folder_gluer.crash_lock"}, rates=["carton.folder_gluer.lock_per_1000"]),
        _mc("corner_gluing", "4- and 6-corner gluing", "The folder-gluer also glues the corners of a tray or a hexagon carton.", "Glued-corner trays, hexagon cartons",
            {"path": "carton.folder_gluer.corner_gluing"}, rates=["carton.folder_gluer.corner4_per_1000", "carton.folder_gluer.corner6_per_1000"]),
        _mc("hand_paste", "Hand pasting", "Pasting the side seam by hand, or on a semi-automatic pasting bench.", "Short runs, and blanks the folder-gluer can't take", {"path": "carton.hand_paste"},
            rates=["carton.hand_glue_per_box"]),
    ],
    "rigid": [
        _mc("rigid_hand", "Hand wrapping", "Karigars wrap and assemble each box by hand.", "Any rigid design, any size", {"path": "capability.rigid.make", "make": "hand"},
            rates=["rigid.hand.wrap_per_shell", "rigid.hand.corner_stay_per_shell", "rigid.hand.assembly_per_box"]),
        _mc("rigid_machine", "Machine line", "An automatic line glues and wraps the board pieces.", "Long runs within the line's sizes",
            {"path": "capability.rigid.make", "make": "machine"}, ["rigid.machine.min_mm", "rigid.machine.max_mm"],
            ["rigid.machine.setup", "rigid.machine.per_shell", "step_minimums.rigid_machine"]),
        # 15 Dec (rigid cutting, FACTORY_MATRIX §9): greyboard and wrap cutting, all rigid's own ticks (rigid.cut_methods), separate from
        # Mono carton's machines (user, 15 Dec)
        _mc("board_cutter", "Board cutter", "A board cutter or guillotine cuts the greyboard pieces from the sheet.", "Every rigid box",
            {"path": "rigid.cut_methods", "member": "board"}, ["rigid.board_cutter_max_mm"], ["rigid.hand.board_cut_setup", "rigid.hand.board_cut_per_piece"]),
        _mc("vgroove", "V-grooving machine", "Cuts the V-grooves a one-piece tray, sleeve or collar folds on.",
            "Grooves up to its length; without it they are scored by hand", {"path": "rigid.cut_methods", "member": "vgroove"}, ["rigid.vgroove.max_mm"],
            ["rigid.vgroove.setup", "rigid.vgroove.per_groove"]),
        _mc("die_cut", "Die punching (flat die)", "A platen or Bobst cuts each wrap blank with a steel-rule die.", "Wraps at any run length; a die is made once",
            {"path": "rigid.cut_methods", "member": "flat"}, ["rigid.die_cut.max_mm"], ["rigid.die_cut.die_base", "rigid.die_cut.setup", "rigid.die_cut.per_1000"]),
        _mc("digital_cut", "Digital cutting (no die)", "A flatbed cutter cuts the wraps from the printed sheet with no die.", "Short runs and samples",
            {"path": "rigid.cut_methods", "member": "digital"}, ["rigid.digital_cut.max_mm"], ["rigid.digital_cut.setup", "rigid.digital_cut.per_sheet"]),
        _mc("guillotine", "Guillotine for wraps", "Cuts the printed sheet into square wrap blanks; the corners are notched by hand.", "Short runs with no die",
            {"path": "rigid.cut_methods", "member": "guillotine"}, ["rigid.guillotine.max_mm", "rigid.guillotine.lift_sheets"],
            ["rigid.guillotine.setup", "rigid.guillotine.per_cut", "rigid.guillotine.notch_per_1000"]),
    ],
}


def op_card_shown(rc, key, need=None):
    """An operation shows in Quotation (open, with its "I run this" switch) only when the factory's designs imply it;
    the rest are not asked (founder, 6 Dec: no "More operations" fold). Values are kept and still price."""
    full = pricing.full_rate_card(rc)
    return key in (implied_ops(full) if need is None else need)


def op_shown(rc, key, need=None):
    """An operation's rates show when its card shows and the factory runs it (switched on)."""
    full = pricing.full_rate_card(rc)
    return op_card_shown(full, key, need) and bool((full["operations"].get(key) or {}).get("offered"))


def caliper_rows(rc):
    """Board thickness rows the form shows: one per ticked combination (and the 7/9-ply rows for the plies made)."""
    full = pricing.card_for_form(rc)
    combos = pricing.flute_combos(full) or []
    keys = [pricing.COMBO_SPEC[c][1] if pricing.COMBO_SPEC[c][0] in (3, 5) or len(c) == 3 and pricing.COMBO_SPEC[c][0] == 7
            else f"ply_{pricing.COMBO_SPEC[c][0]}" for c in combos]
    return [k for k in full["geometry"]["caliper_mm"] if k in keys]


def visible_fields(rc, view="quote"):
    """Every input path that shows for this card in a view (sections whose tab this factory has, conditions met)."""
    full = pricing.card_for_form(rc)
    need = implied_ops(full)
    out = []
    for sec in RATE_SECTIONS:
        if sec["view"] != view or (sec.get("tab") and section_home(sec, full) is None):
            continue
        if sec.get("when") and not shown(sec["when"], full, need):
            continue
        in_carton = section_home(sec, full) == "carton" and sec.get("tab") != "carton"
        hide = set(sec.get("corrugated_only") or []) if in_carton else set()
        out += [f[0] for f in sec["fields"] if (len(f) < 5 or shown(f[4], full, need)) and f[0] not in hide]
        for k in sec.get("op_keys") or []:
            if op_shown(full, k, need):
                out += [f"operations.{k}.{fk}" for fk, *_ in next(o for o in OPERATIONS if o["key"] == k)["fields"]]
    if view == "quote":                                     # 13 Dec: only the side of each tick node that prices this card
        idle = inactive_paths(full)
        out = [p for p in out if p not in idle]
        tabs = quote_tabs(full)
        for n in quote_tree.nodes(QUOTE_TREE):
            if n["kind"] == "tick" and n["tab"] in quote_tree.LIVE_TABS and not n.get("hidden") and full["modes"].get(n["id"]) == "simple":
                # 15 Dec: only a tab this factory has (a corrugated-only factory is never asked a carton summary), and a node whose own condition holds
                if n["tab"] != "common" and n["tab"] not in tabs and not any(a_ in tabs for a_ in n.get("also") or []):
                    continue
                if n.get("when") and not shown(n["when"], full, need):
                    continue
                out += [l["path"] for x in n["summary"] for l in quote_tree._leaves(x)
                        if l.get("new") and l["path"] not in out and (not l.get("when") or shown(l["when"], full, need))]
    return out


def inactive_paths(full):
    """Paths of the side of each tick node that does not price this card: its detail when the node is on its summary, its
    summary when on detail. Greyed in Quotation, kept in the card, never a needed answer."""
    modes = full.get("modes") or pricing.node_modes(full)
    buys = full.get("board_source", "reels") != "reels"        # a factory that buys sheets still slots and joins those boxes
    out = set()
    for n in quote_tree.nodes(QUOTE_TREE):
        if n["kind"] != "tick" or n["tab"] not in quote_tree.LIVE_TABS:
            continue
        for x in (n["detail"] if modes.get(n["id"]) == "simple" else n["summary"]):
            if buys and n["id"] == "conversion" and x.get("id") in ("slotting", "joining"):
                continue
            out |= {l["path"] for l in quote_tree._leaves(x) if not l.get("always")}
    return out


def quote_tabs(rc):
    """The Quotation tabs a factory sees: one per box type it makes, the rule pricing.materials_offered() uses."""
    made = pricing.materials_offered(rc)
    return [t for t, _ in QUOTE_TABS if t in made]


def section_home(sec, rc):
    """Which tab a section shows in for this factory (both views): flute-board sections move to Mono carton for a
    factory that makes litho-lam but not corrugated. None: no tab of this factory shows it; "top": above the tabs."""
    tab = sec.get("tab")
    if tab is None:
        return "top"
    if tab == "common":
        return "common"
    tabs = quote_tabs(rc)
    if sec.get("line") == "flute" and "corrugated" not in tabs and "flute" in pricing.backings_offered(rc):
        return "carton"
    if tab not in tabs:                                       # offset press and printing for the rigid wrap; "also" may list several tabs
        for t in ([sec["also"]] if isinstance(sec.get("also"), str) else sec.get("also") or []):
            if t in tabs:
                return t
    return tab if tab in tabs else None


# Wastage form: set-up sheets per operation and running % by process ("when" as in RATE_SECTIONS); the fourth item
# tags a row read for one box type only (the table is one, because the mode switch is global)
WASTAGE = {
    "setup_sheets": [
        ("slot_crease", "Slotting and creasing", "operations.slot_crease.offered", "corrugated"),
        ("die_cut", "Flat die-cutting", "operations.die_cut.offered"),
        ("rotary_die", "Rotary die-cutting", "operations.rotary_die.offered"),
        ("digital_cut", "Digital cutting", "operations.digital_cut.offered"),
        ("flexo_per_colour", "Flexo, per colour", "capability.print_methods~flexo", "corrugated"),
        ("offset_per_colour", "Offset, per colour", "capability.print_methods~offset", "carton"),
        ("digital", "Digital print", "capability.print_methods~digital"),
        ("lamination", "Lamination", "capability.finishes_by_type.corrugated~gloss_lam|capability.finishes_by_type.corrugated~matte_lam|capability.finishes_by_type.corrugated~soft_touch|capability.finishes_by_type.corrugated~thermal|capability.finishes_by_type.corrugated~pet_lam"),
        ("screen_per_colour", "Screen, per colour", "capability.print_methods~screen"),
    ],
    "run_pct": [
        ("plain", "Plain (no print)", ""),
        ("flexo", "Flexo printed", "capability.print_methods~flexo", "corrugated"),
        ("offset", "Offset printed", "capability.print_methods~offset", "carton"),
        ("digital", "Digital printed", "capability.print_methods~digital"),
        ("screen", "Screen printed", "capability.print_methods~screen"),
        ("die_cut", "Die-cut, simple shape", "operations.die_cut.offered|operations.rotary_die.offered"),
        ("complex_die", "Die-cut, complex (locks, cut-outs)", "operations.die_cut.offered|operations.rotary_die.offered"),
    ],
}

# Cutting and joining operations. "placeholder": no public Indian rate was found; the default is our
# estimate until a factory confirms it.
OPERATIONS = [
    {"key": "slot_crease", "line": "flute", "label": "Slotting and creasing", "used_for": "Shipping, open-top, full-overlap and telescope boxes",
     "what": "Flaps are slotted and creased on a slotter or printer-slotter. No die.",
     "fields": [("setup", "Set-up", "₹/job"), ("per_1000", "Run", "₹/1,000 sheets"), ("per_kg", "Run, per kg of board", "₹/kg")]},
    {"key": "cutter_creaser", "line": "flute", "label": "Cutter-creaser (rotary)", "used_for": "Trimming and long creases before slotting",
     "what": "A rotary cutter-creaser trims the sheet and presses the long creases; the slotter then cuts the flaps.",
     "fields": [("setup", "Set-up", "₹/job"), ("per_1000", "Run", "₹/1,000 sheets"), ("per_kg", "Run, per kg of board", "₹/kg"),
                ("max_sheet_mm", "Largest sheet", "mm×mm")]},
    {"key": "slotter", "line": "flute", "label": "Slotter", "used_for": "Cutting the flap slots of regular boxes",
     "what": "A slotter cuts the slots between the flaps. Used with a creaser, or after the cutter-creaser.",
     "fields": [("setup", "Set-up", "₹/job"), ("per_1000", "Run", "₹/1,000 sheets"), ("per_kg", "Run, per kg of board", "₹/kg"),
                ("max_sheet_mm", "Largest sheet", "mm×mm")]},
    {"key": "creaser", "line": "flute", "label": "Creaser", "used_for": "Pressing the fold lines after the slotter",
     "what": "A creasing pass presses the fold lines when the slotter does not.",
     "fields": [("setup", "Set-up", "₹/job"), ("per_1000", "Run", "₹/1,000 sheets"), ("per_kg", "Run, per kg of board", "₹/kg"),
                ("max_sheet_mm", "Largest sheet", "mm×mm")]},
    {"key": "printer_slotter", "line": "flute", "label": "Printer-slotter", "used_for": "Printing, slotting and creasing in one pass",
     "what": "One machine prints, slots and creases the sheet in a single pass.",
     "fields": [("setup", "Set-up", "₹/job"), ("per_1000", "Run", "₹/1,000 sheets"), ("per_kg", "Run, per kg of board", "₹/kg"),
                ("max_sheet_mm", "Largest sheet", "mm×mm")]},
    {"key": "hole_punch", "line": "flute", "label": "Hole punching", "used_for": "Handle and vent holes on slotted boxes", "placeholder": True,
     "what": "An extra pass with a small die punches handle or vent holes, so the box keeps the slotter instead of a full die.",
     "fields": [("die", "Punch die", "₹"), ("setup", "Set-up", "₹/job"), ("per_1000", "Run", "₹/1,000 sheets"), ("per_kg", "Run, per kg of board", "₹/kg")]},
    {"key": "die_cut", "label": "Die punching (flat die)", "used_for": "Mailers, trays, product boxes, any shaped box, cut-outs",
     "what": "A wooden die with steel rules cuts and creases the sheet. The die is made once and reused on reorders.",
     "fields": [("die_base", "Die, fixed part", "₹"), ("cut_per_inch", "Cutting rule", "₹/inch"),
                ("crease_per_inch", "Creasing rule", "₹/inch"), ("perf_per_inch", "Perforation rule", "₹/inch"),
                ("setup", "Make-ready", "₹/job"), ("per_1000", "Punching run", "₹/1,000 sheets"),
                ("segregation_per_1000", "Segregation", "₹/1,000 boxes"),
                ("per_kg", "Die-cutting run, per kg of board", "₹/kg")]},
    {"key": "rotary_die", "label": "Die-cutting, rotary die", "used_for": "Very long runs of any die-cut style",
     "what": "A curved die on a cylinder: a costlier die but a faster, cheaper run.",
     "fields": [("die_base", "Die, fixed part", "₹"), ("rule_per_inch", "Rule", "₹/inch"),
                ("setup", "Set-up", "₹/job"), ("per_1000", "Run", "₹/1,000 sheets"), ("per_kg", "Run, per kg of board", "₹/kg")]},
    {"key": "digital_cut", "label": "Digital cutting (no die)", "used_for": "Samples and short runs of any style", "placeholder": True,
     "what": "A cutting table cuts each sheet from the dieline file. No die cost, slower per sheet.",
     "fields": [("setup", "Set-up", "₹/job"), ("per_sheet", "Per sheet", "₹"), ("per_kg", "Per kg of board", "₹/kg")]},
    {"key": "strip", "label": "Stripping cut-outs", "used_for": "Windows, handle holes, vents", "placeholder": True,
     "what": "Removing the waste from holes the die cuts.",
     "fields": [("per_1000", "Per cut-out", "₹/1,000 boxes")]},
    {"key": "side_glue", "line": "flute", "label": "Side-seam gluing", "used_for": "Shipping, tuck-end and sleeve boxes",
     "what": "Gluing the manufacturer's joint so the box arrives flat and ready to open.",
     "fields": [("per_box", "Per joint", "₹/box")]},
    {"key": "stitch", "line": "flute", "label": "Stitching (pins)", "used_for": "Slotted shipping boxes, heavy boxes", "placeholder": True,
     "what": "Joining the side seam with metal stitches.",
     # 19 Dec (UNITS_FIX U1): the stitching rate is ₹ in the unit chosen (a joint, a pin, an inch of height)
     "fields": [("per_box", "Stitching rate", "₹"), ("gi_per_kg", "GI wire", "₹/kg"), ("copper_per_kg", "Copper-coated wire", "₹/kg"),
                ("brass_per_kg", "Brass / copper wire", "₹/kg"), ("nickel_per_kg", "Nickel-coated rust-proof wire", "₹/kg"),
                # 20 Dec (PINS_AND_PAPERS S1 / S2): pins by count
                ("gi_per_1000", "GI pins", "₹/1,000 pins"), ("copper_per_1000", "Copper-coated pins", "₹/1,000 pins"),
                ("brass_per_1000", "Brass / copper pins", "₹/1,000 pins"), ("nickel_per_1000", "Nickel-coated pins", "₹/1,000 pins"),
                ("pin_spacing_mm", "Pin spacing", "mm"), ("g_per_pin", "Weight of a pin", "g")]},
    {"key": "tape_joint", "line": "flute", "label": "Taped joint", "used_for": "Slotted shipping boxes", "placeholder": True,
     "what": "Joining the side seam with tape.",
     "fields": [("per_box", "Per joint", "₹/box")]},
    {"key": "lock_bottom", "line": "flute", "label": "Lock-bottom gluing", "used_for": "Crash-lock (auto-bottom) boxes", "placeholder": True,
     "what": "Gluing the side seam and the folding bottom so the box pops open locked.",
     "fields": [("per_box", "Per box", "₹/box")]},
    {"key": "window_patch", "label": "Window patching", "used_for": "Window boxes", "placeholder": True,
     "what": "Sticking clear film behind a cut-out window.",
     "fields": [("per_box", "Patching", "₹ a carton"), ("film_per_m2", "Film", "₹/m²"), ("setup", "Set-up", "₹/job")]},
    {"key": "hand_assembly", "label": "Hand assembly", "used_for": "Partitions and inserts", "placeholder": True,
     "what": "Slotting partitions together or fitting inserts by hand.",
     "fields": [("per_box", "Per box", "₹/box")]},
]

# Q6: pickers that show one list as labelled groups ("groups:<name>" units): the saved list and its keys are unchanged
CHOICE_GROUPS = {
    "finish": [["Lamination (a film over the sheet)", ["gloss_lam", "matte_lam", "soft_touch", "thermal", "pet_lam"]],
               ["Coating (brushed or rolled on)", ["varnish", "uv_varnish", "uv_matte", "drip_off", "food_grade"]]],
    "rigid_closure": [["Closure", ["magnet", "ribbon"]], ["Add-ons", ["handles"]]],
    "rigid_insert": [["Insert", ["paperboard", "eva", "foam"]], ["Lining", ["satin", "velvet"]]],
}

CHOICES = {
    "sheet_mode": {"fixed": "Fixed sizes", "range": "Any size"},
    "corr_sheet_mode": {"range": "Any size", "fixed": "Fixed sizes", "reels": "From reels"},       # C2 (phase b)
    "reel_choice": {"rule": "Rule", "list": "Reels you stock"},      # SHEETS_MATRIX S6 (help: only the sizes you buy, or any size between limits)
    "style": spec.ENUMS["style"],
    "ply": {3: "3-ply", 5: "5-ply", 7: "7-ply", 9: "9-ply"},
    "use": {"courier": "Courier and e-commerce", "retail": "Retail shelf", "gift": "Gifting", "bulk": "Bulk and industrial"},
    "category": {**{k: v for k, v in spec.ENUMS["category"].items() if k != "other"},
                 "industrial": "Industrial and auto parts", "pharma": "Pharma and health", "other": "Something else"},
    "flute_simple": {"E": "E", "B": "B", "C": "C", "A": "A", "F": "F", "G": "G"},
    "print_method": {"none": "Plain", "flexo": "Flexo", "offset": "Offset", "digital": "Digital", "screen": "Screen"},
    # 15 Dec: the print methods each box type runs (Factory), and the cutting methods of the carton line
    "print_method_corr": {"flexo": "Flexo", "offset": "Offset on board", "digital": "Digital", "screen": "Screen"},
    "print_method_card": {"offset": "Offset", "digital": "Digital", "screen": "Screen"},
    "print_method_rigid": {"offset": "Offset", "digital": "Digital", "screen": "Screen"},
    "insert_kind": {"partition": "Partition grid", "divider": "Single divider", "insert": "Die-cut holder", "diecut_tray": "Die-cut tray",
                    "paperboard": "Paperboard insert", "foam": "Foam", "epe": "EPE foam", "eva": "EVA foam", "pulp": "Moulded pulp", "honeycomb": "Honeycomb pad"},
    "cut_method": {"flat": "Flat die", "rotary": "Rotary die", "digital": "Digital cutting (no die)"},
    "material": {"corrugated": "Corrugated", "carton": "Mono carton", "rigid": "Rigid"},
    "certification": {"fsc": "FSC", "iso9001": "ISO 9001", "food": "Food grade (FSSC, BRC)", "pharma": "Pharma GMP", "other": "Other"},
    "sample": {"plotter": "Plotter sample", "printed": "Printed sample", "none": "No samples"},
    "backing": {"card": "Card (duplex, FBB)", "flute": "On flute (printed sheet pasted on E/F flute)"},     # 16 Dec (M1): both again
    "finish": {"none": "None", "gloss_lam": "Gloss lamination", "matte_lam": "Matte lamination", "soft_touch": "Soft-touch lamination",
               "thermal": "Thermal lamination", "varnish": "Water-based coating (aqueous varnish)", "uv_varnish": "UV varnish", "drip_off": "Drip-off UV",
               "food_grade": "Food-grade coating", "uv_matte": "UV matte coating", "pet_lam": "PET lamination"},
    "extras": {"foil": "Hot foil", "cold_foil": "Cold foil", "emboss": "Emboss", "deboss": "Deboss",
               "metallic_ink": "Metallic ink", "metallic_paper": "Metallic paper", "spot_uv": "Spot UV",
               "raised_uv": "Raised UV", "textured": "Textured effects"},
    "extras_effects": {},                      # filled below: the effects, without metallic paper (a material)
    "metallic_unit": pricing.METALLIC_UNITS,
    "method": {"material": "By material (your paper and step rates)", "weight": "By box weight (one selling ₹/kg)"},
    "tooling": {"separate": "Separate one-time lines", "spread": "Spread into box price"},
    "tooling_spread": {"order": "The ordered quantity", "boxes": "A fixed number of boxes"},
    "other_basis": pricing.OTHER_BASIS,
    "conversion_mode": {"pieces": "In pieces (from the dieline)", "constant": "One rate for everything"},
    "board_make": pricing.BOARD_MAKE, "litholam_make": pricing.LITHOLAM_MAKE, "pasting_unit": pricing.PASTING_UNITS,
    "insert_unit": pricing.INSERT_UNITS, "wrap_printed": {"here": "Printed here", "bought": "Bought printed"},
    "board_source": {"reels": "We make it from paper reels", "sheets": "We buy ready-made sheets", "both": "Both (use the cheaper)"},
    "board_unit": {"m2": "₹ per m²", "sqft": "₹ per sq ft", "kg": "₹ per kg"},
    "plate_unit": pricing.PLATE_UNITS,
    "lam_unit": pricing.LAM_UNITS, "coat_unit": pricing.LAM_UNITS,
    "spot_uv_unit": pricing.LAM_UNITS, "stitch_unit": pricing.STITCH_UNITS,      # 19 Dec (UNITS_FIX U1 / U4)
    "pin_unit": pricing.PIN_UNITS,                                               # 20 Dec (PINS_AND_PAPERS S1)
    "cost_base": {"cost": "Whole cost", "board": "Board only"},
    "freight_unit": pricing.FREIGHT_UNITS,
    "sample_unit": {"box": "Per box", "set": "Per set"},
    "cut_basis": {"sheets": "Per 1,000 sheets", "kg": "Per kg of board"},
    "gsm_extra": {"lt120": "Below 120 GSM", "lt140": "120–139 GSM"},
    "kraft_shade": {"natural": "Natural (NS)", "golden": "Golden (GY)", "black": "Black", "coloured": "Coloured (red, blue…)"},   # 20 Dec (K1)
    "outside_faces": pricing.OUTSIDE_FACES, "inside_faces": pricing.INSIDE_FACES,      # 14 Dec: the papers on the outside / inside of a box
    "rigid_make": {"hand": "By hand", "machine": "Machine line", "both": "Both (use the cheaper)"},
    "rigid_cut": {"board": "Board cutter", "vgroove": "V-grooving machine", "flat": "Die punching (flat die)", "digital": "Digital cutting (no die)",
                  "guillotine": "Guillotine for wraps"},
    "rigid_greyboard": {"1.5": "1.5 mm", "2.0": "2 mm", "2.5": "2.5 mm", "3.0": "3 mm"},
    "rigid_lining": {"paper": "Paper inside", "gold": "Gold paper inside"},
    "rigid_wrap": {"art": "Art paper (printed)", "kraft": "Kraft paper (printed)", "texture": "Speciality paper (coloured or textured, foil only)",
                   "speciality": "Coloured speciality paper (Sona, Cordenons)", "leather": "Faux leather or cloth",
                   "velvet": "Velvet"},
    "rigid_closure": {"magnet": "Magnets", "ribbon": "Ribbon tie or pull", "handles": "Rope handles"},
    "rigid_insert": {"paperboard": "Paperboard (greyboard)", "eva": "EVA foam", "foam": "Foam", "satin": "Satin lining", "velvet": "Velvet lining"},
    "wrap_unit": pricing.WRAP_UNITS,
    "rigid_band": {"s": "Small piece", "m": "Medium piece", "l": "Large piece"},
    "grade": {"standard": "Standard", "medium": "Medium", "heavy": "Heavy-duty", "extra_heavy": "Extra heavy-duty"},
    "top_paper": {"kraft": "Kraft", "golden": "Golden kraft", "black": "Black kraft", "coloured": "Coloured kraft", "white_top": "White-top", "duplex_grey": "Duplex, grey back", "duplex_white": "Duplex, white back"},
    "inner_paper": {"kraft": "Kraft", "white_top": "White-top", "duplex_grey": "Duplex, grey back", "duplex_white": "Duplex, white back"},
    "duplex_back": {"grey": "Grey back", "white": "White back"},
    "inside_paper": {"white_top": "White-top kraft", "duplex": "Duplex"},
}

CHOICES["extras_effects"] = {k: v for k, v in CHOICES["extras"].items() if k != "metallic_paper"}

# "tab": the Quotation tab whose live quote shows the sample; "backing": the carton route it needs
SAMPLE_SPECS = [
    {"id": "plain_rsc", "tab": "corrugated", "label": "Plain shipping box", "detail": "300 × 200 × 150 mm, 3-ply B, no print",
     "spec": {"style": "rsc", "inner_dims": [300, 200, 150], "ply": 3, "flute": "B", "print_method": "none",
              "quantity": 1000}},
    {"id": "flexo_mailer", "tab": "corrugated", "label": "Logo mailer", "detail": "250 × 180 × 80 mm, 3-ply E, 1-colour flexo",
     "spec": {"style": "mailer", "inner_dims": [250, 180, 80], "ply": 3, "flute": "E", "print_method": "flexo",
              "print_colours": 1, "coverage": "logo", "quantity": 1000}},
    {"id": "litho_mailer", "tab": "carton", "backing": "flute", "label": "Full-colour mailer", "detail": "309 × 223 × 49 mm, litho-lam 4-colour, gloss",
     "spec": {"style": "mailer", "material": "carton", "backing": "flute", "carton_board": "gd2", "carton_gsm": 300,     # 16 Dec: a mono carton on flute
              "inner_dims": [309, 223, 49], "ply": 3, "flute": "E", "print_method": "offset",
              "print_colours": 4, "finish": "gloss_lam", "quantity": 1000, "board_colour": "white"}},
    {"id": "mono_carton", "tab": "carton", "backing": "card", "label": "Mono carton", "detail": "60 × 60 × 150 mm reverse tuck, 300 GSM duplex, 4-colour offset",
     "spec": {"design": "TUCK", "material": "carton", "backing": "card", "carton_board": "gd2", "carton_gsm": 300,
              "inner_dims": [60, 60, 150], "print_method": "offset", "print_colours": 4, "quantity": 2000}},
]

# The Rigid tab's live sample (not in SAMPLE_SPECS, which older zero-change tests re-price on code without rigid):
# the RIGID_SPEC check box, 200 × 150 × 75 mm lid and base, 2 mm greyboard, 4-colour art wrap, matte lamination.
RIGID_SAMPLE_SPECS = [
    {"id": "rigid_lid", "tab": "rigid", "label": "Rigid lid and base", "detail": "200 × 150 × 75 mm, 2 mm greyboard, 4-colour art wrap, matte",
     "spec": {"design": "R-LID", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art",
              "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000}},
    {"id": "rigid_book", "tab": "rigid", "label": "Magnetic book box", "detail": "200 × 150 × 75 mm, 2 mm greyboard, 4-colour art wrap, magnet",
     "spec": {"design": "R-BOOK", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art",
              "closure": "magnet", "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000}},
]

# Demo factories. Sample data, not real firms. The litho factory's rates reproduce a real itemised quote
# (312 × 226 × 52 mm OD mailer, 285 GSM top, 4-colour, gloss; Dec 2026) within about 1%.
# Demo factories for sales demos. Names are invented; rates are typical Bengaluru rates (Nov 2026).
# Each one is a different kind of shop, so a brief gets several distinct quotes.
_DEMO = {"demo": True}
DEMO_MAKERS = [
    ("MK-KAVERI", {     # litho-lam carton plant, calibrated to a real itemised quote
        "profile": {"name": "Kaveri Litho Cartons", "city": "Bengaluru", "area": "Peenya", "pincode": "560058",
                    "contact": "Demo", "years": "2–5 years", **_DEMO},
        "capability": {"styles": ["mailer", "tuck_end", "crash_lock", "sleeve", "rsc"], "plies": [3, 5],
                       "flutes": ["E", "B", "C"], "print_methods": ["none", "flexo", "offset"], "max_colours": 4,
                       "finishes": ["none", "gloss_lam", "matte_lam", "varnish"], "extras": ["spot_uv"],
                       "press_sheets_in": [[18, 23], [20, 30], [23, 25], [23, 36], [25, 36], [28, 40]],
                       "min_qty": 500, "materials": ["corrugated", "carton", "rigid"], "carton_backings": ["card", "flute"],
                       # rigid boxes by hand next to the offset line (added for the /b/kaveri demo, DEMO_VERSION 7)
                       "designs_by_material": {"rigid": ["R-LID", "R-LIDF", "R-BOOK", "R-DRAW", "R-NECK", "R-FOLD", "R-HINGE", "R-DOOR"]},
                       "rigid": {"make": "hand", "greyboard": ["1.5", "2.0", "2.5"],
                                 "wraps": ["art", "kraft", "texture", "speciality", "leather"],
                                 "closures": ["magnet", "ribbon", "handles"], "inserts": ["eva", "foam", "paperboard", "satin"]}},
        "board_source": "reels",
        "materials": {"top_sheet_gsm": 285},
        # rigid rates, all to verify with a Bengaluru rigid maker (RIGID_SPEC §5), same bands as Ivory's:
        # greyboard ₹41–45/kg, art paper ₹85–120/kg, hand work at ~20–30 pieces an hour, magnets ₹1–5 each + fixing
        "rigid": {"greyboard": {"1.5": {"gsm": 950, "per_kg": 44}, "2.0": {"gsm": 1250, "per_kg": 42},     # to verify
                                "2.5": {"gsm": 1550, "per_kg": 42}, "3.0": {"gsm": 1850, "per_kg": 42}},
                  "wraps": {"art": {"gsm": 128, "unit": "kg", "rate": 95}, "kraft": {"gsm": 120, "unit": "kg", "rate": 72},
                            "texture": {"gsm": 120, "unit": "m2", "rate": 68},                              # to verify
                            "speciality": {"gsm": 120, "unit": "sheet", "rate": 70, "sheet_in": [20, 30], "hand_factor": 1.1},
                            "leather": {"gsm": 300, "unit": "m2", "rate": 95, "hand_factor": 1.4}},
                  "hand": {"wrap_per_shell": {"s": 3, "m": 4.5, "l": 7}, "corner_stay_per_shell": 0.4,     # to verify
                           "board_cut_setup": 300, "board_cut_per_piece": 0.25, "assembly_per_box": 1.5,
                           "labour_day_inr": 700, "minutes": {"R-LID": 10, "R-LIDF": 11, "R-BOOK": 18, "R-DRAW": 14,
                                                              "R-NECK": 16, "R-FOLD": 22, "R-HINGE": 15, "R-DOOR": 28}},
                  "extras": {"magnet_pair": 6, "ribbon": 5, "liner_per_m2": 18,                            # to verify
                             "rope_handle_pair": 1.5, "handle_fit": 2},
                  # RECALIBRATION (12 Dec 2026, RIGID_BUILD.md; NEO R7: ₹49 at 1,000 for a drawer box was far too low):
                  # labour by minutes at ₹700 a day, 3 pc QC rejects, glue, a premium-packaging margin, and the new rows
                  # (kappa, speciality and faux-leather wraps, gold inside lining). All to verify with a rigid maker.
                  "margin_pct": 20, "reject_pct": 3, "glue_per_m2": 4,
                  "kappa": {"1.5": {"gsm": 1000, "per_kg": 48}, "2.0": {"gsm": 1300, "per_kg": 46},
                            "2.5": {"gsm": 1600, "per_kg": 46}},
                  "inside": {"gold_per_m2": 45, "fit_per_shell": 1.0},
                  "min_qty": 300, "lead_days": 15},
        "operations": {"slot_crease": {"offered": True}, "die_cut": {"offered": True, "cut_per_inch": 16, "crease_per_inch": 16},
                       "side_glue": {"offered": True}, "strip": {"offered": True}, "lock_bottom": {"offered": True},
                       "window_patch": {"offered": True}},
        "printing": {"offset_per_1000": 260, "offset_makeready": 400},
        "finishing": {"gloss_lam_per_m2": 8},
        "commercial": {"margin_pct": 12},
        # mono cartons on its offset line: board ₹/kg are mid-band Q2-2026 rates (research/box-types/materials.csv)
        "carton": {"boards": {"gd2": {"per_kg": 40, "gsm": [250, 285, 300, 350, 400], "gsm_prices": {"285": 46}},   # 285 GSM at ₹46: the real quote's printed top sheet (16 Dec: it moved here from the hidden litho-lam setting)
                              "wb": {"per_kg": 48, "gsm": [300, 350]},
                              "fbb": {"per_kg": 80, "gsm": [250, 300, 350]},
                              "sbs": {"per_kg": 82, "offered": False},
                              "kraft": {"per_kg": 55, "gsm": [250, 300, 350], "offered": True}},
                   "folder_gluer": {"setup": 700, "per_1000": 220, "lock_per_1000": 140}, "min_qty": 1000},
        "calibration": {"factor": 1.0, "references": [
            {"note": "Itemised quote, 312 × 226 × 52 mm OD litho-lam mailer, 285 GSM top, 4-colour, gloss lamination",
             "actual": {"1000": 23.5, "5000": 21.5, "10000": 20.9}, "die": 5000, "plates": 3200}]},
    }),
    ("MK-NANDI", {      # corrugated plant: own board, shipping cartons, 2-colour flexo
        "profile": {"name": "Nandi Board & Box", "city": "Bengaluru", "area": "Bommasandra", "pincode": "560099",
                    "contact": "Demo", "years": "5–10 years", **_DEMO},
        "capability": {"styles": ["rsc", "hsc", "fol", "telescope", "mailer", "tray"], "plies": [3, 5, 7],
                       "flutes": ["E", "B", "C", "A"], "print_methods": ["none", "flexo"], "max_colours": 2,
                       "finishes": ["none"], "min_qty": 300, "max_sheet_mm": [2200, 1600]},
        "board_source": "both",
        "materials": {"paper_bf": {"16": 35, "18": 37, "20": 40, "22": 43, "25": 47}},
        "board_rates": {"unit": "m2", "ply_3": 21, "ply_5": 32, "ply_7": 44, "inward_freight_pct": 2},
        "operations": {"slot_crease": {"offered": True}, "die_cut": {"offered": True}, "side_glue": {"offered": True},
                       "stitch": {"offered": True, "per_box": 0.35}, "tape_joint": {"offered": True},
                       "strip": {"offered": True}},
        "making": {"corrugation_per_kg": 8, "min_job_value": 4000},
        "commercial": {"margin_pct": 15, "lead": {"plain": 5, "printed": 9, "new_die": 3}},
    }),
    ("MK-PRINTLOOP", {  # digital short-run: no plates, tiny MOQs, pricier per box
        "profile": {"name": "Printloop Short Run", "city": "Bengaluru", "area": "HSR Layout", "pincode": "560102",
                    "contact": "Demo", "years": "Less than 2 years", **_DEMO},
        "capability": {"styles": ["mailer", "tuck_end", "tray", "sleeve", "telescope"], "plies": [3], "flutes": ["E"],
                       "print_methods": ["none", "digital"], "max_colours": 0,
                       "finishes": ["none", "matte_lam", "gloss_lam"], "min_qty": 50, "max_sheet_mm": [1000, 700]},
        "board_source": "sheets",
        "board_rates": {"unit": "m2", "ply_3": 24, "inward_freight_pct": 3},
        "operations": {"slot_crease": {"offered": False}, "die_cut": {"offered": True}, "digital_cut": {"offered": True},
                       "side_glue": {"offered": True}, "strip": {"offered": True}, "window_patch": {"offered": True}},
        "printing": {"digital_per_m2": 60, "digital_setup": 1000},
        "making": {"min_job_value": 2000},
        "commercial": {"margin_pct": 20, "lead": {"plain": 5, "printed": 7, "new_die": 2}},
    }),
    ("MK-FOLDWELL", {   # young mailer specialist: buys board, hungry on price and MOQ
        "profile": {"name": "Foldwell Mailers", "city": "Bengaluru", "area": "Yeshwanthpur", "pincode": "560022",
                    "contact": "Demo", "years": "Less than 2 years", **_DEMO},
        "capability": {"styles": ["mailer", "tray", "sleeve", "tuck_end"], "plies": [3, 5], "flutes": ["E", "B"],
                       "print_methods": ["none", "flexo"], "max_colours": 2, "finishes": ["none"],
                       "min_qty": 200, "max_sheet_mm": [1400, 1000]},
        "board_source": "sheets",
        "board_rates": {"unit": "m2", "ply_3": 21.5, "ply_5": 33, "inward_freight_pct": 2},
        "operations": {"slot_crease": {"offered": False}, "die_cut": {"offered": True, "die_base": 1000, "cut_per_inch": 13,
                                                                      "crease_per_inch": 13, "per_1000": 500},
                       "side_glue": {"offered": True, "per_box": 0.35}, "strip": {"offered": True},
                       "hand_assembly": {"offered": True, "per_box": 0.5}},
        "printing": {"flexo_makeready": 400, "flexo_per_1000": 220},
        "making": {"min_job_value": 2000},
        "commercial": {"margin_pct": 10, "lead": {"plain": 4, "printed": 7, "new_die": 2}},
    }),
    ("MK-IVORY", {      # premium gift boxes: offset, foil, spot UV, matte lamination, higher margin
        "profile": {"name": "Ivory Lane Gift Boxes", "city": "Bengaluru", "area": "Rajajinagar", "pincode": "560010",
                    "contact": "Demo", "years": "5–10 years", **_DEMO},
        "capability": {"styles": ["telescope", "tray", "sleeve", "tuck_end", "mailer", "crash_lock"], "plies": [3],
                       "flutes": ["E", "F", "B"], "print_methods": ["none", "offset"], "max_colours": 6,
                       "finishes": ["none", "matte_lam", "gloss_lam", "varnish"], "extras": ["spot_uv", "foil"],
                       "press_sheets_in": [[20, 30], [23, 36], [25, 36], [28, 40]], "min_qty": 300,
                       # what it derived before (corrugated, litho-lam on flute), plus hand-made rigid boxes
                       "materials": ["corrugated", "carton", "rigid"], "carton_backings": ["flute"],
                       "designs_by_material": {"rigid": ["R-LID", "R-LIDF", "R-BOOK", "R-DRAW", "R-NECK", "R-FOLD", "R-HINGE", "R-DOOR"]},
                       "rigid": {"make": "hand", "greyboard": ["1.5", "2.0", "2.5"],
                                 "wraps": ["art", "kraft", "texture", "speciality", "leather"],
                                 "closures": ["magnet", "ribbon", "handles"], "inserts": ["eva", "foam", "paperboard", "satin"]}},
        "board_source": "reels",
        "materials": {"top_sheet_gsm": 300, "top_sheet_per_kg": 50},
        # rigid rates, all to verify with a Bengaluru rigid maker (RIGID_SPEC §5): greyboard ₹41–45/kg (IndiaMART),
        # art paper ₹85–120/kg, hand work from ~₹700 a day at 20–30 pieces an hour, magnets ₹1–5 each + fixing
        "rigid": {"greyboard": {"1.5": {"gsm": 950, "per_kg": 43}, "2.0": {"gsm": 1250, "per_kg": 41},     # to verify
                                "2.5": {"gsm": 1550, "per_kg": 41}, "3.0": {"gsm": 1850, "per_kg": 41}},
                  "wraps": {"art": {"gsm": 128, "unit": "kg", "rate": 92}, "kraft": {"gsm": 120, "unit": "kg", "rate": 70},
                            "texture": {"gsm": 120, "unit": "m2", "rate": 65},                              # to verify
                            "speciality": {"gsm": 120, "unit": "sheet", "rate": 70, "sheet_in": [20, 30], "hand_factor": 1.1},
                            "leather": {"gsm": 300, "unit": "m2", "rate": 95, "hand_factor": 1.4}},
                  "hand": {"wrap_per_shell": {"s": 3, "m": 4.5, "l": 7}, "corner_stay_per_shell": 0.4,     # to verify
                           "board_cut_setup": 300, "board_cut_per_piece": 0.25, "assembly_per_box": 1.5,
                           "labour_day_inr": 700, "minutes": {"R-LID": 10, "R-LIDF": 11, "R-BOOK": 18, "R-DRAW": 14,
                                                              "R-NECK": 16, "R-FOLD": 22, "R-HINGE": 15, "R-DOOR": 28}},
                  "extras": {"magnet_pair": 6, "ribbon": 5, "liner_per_m2": 18,                            # to verify
                             "rope_handle_pair": 1.5, "handle_fit": 2},
                  # RECALIBRATION (12 Dec 2026, RIGID_BUILD.md; NEO R7: ₹49 at 1,000 for a drawer box was far too low):
                  # labour by minutes at ₹700 a day, 3 pc QC rejects, glue, a premium-packaging margin, and the new rows
                  # (kappa, speciality and faux-leather wraps, gold inside lining). All to verify with a rigid maker.
                  "margin_pct": 25, "reject_pct": 3, "glue_per_m2": 4,
                  "kappa": {"1.5": {"gsm": 1000, "per_kg": 48}, "2.0": {"gsm": 1300, "per_kg": 46},
                            "2.5": {"gsm": 1600, "per_kg": 46}},
                  "inside": {"gold_per_m2": 45, "fit_per_shell": 1.0},
                  "min_qty": 200, "lead_days": 15},
        "operations": {"slot_crease": {"offered": False}, "die_cut": {"offered": True, "cut_per_inch": 18, "crease_per_inch": 18},
                       "side_glue": {"offered": True}, "strip": {"offered": True}, "lock_bottom": {"offered": True},
                       "window_patch": {"offered": True, "per_box": 1.0}, "hand_assembly": {"offered": True, "per_box": 1.2}},
        "printing": {"offset_plate": 900, "offset_makeready": 500, "offset_per_1000": 320},
        "finishing": {"matte_lam_per_m2": 10, "foil_per_1000": 1200},
        "commercial": {"margin_pct": 22, "lead": {"plain": 8, "printed": 14, "new_die": 3},
                       "review_rules": {"below_moq": True, "extras": False, "insert": False, "repeat": True}},
    }),
    ("MK-VRISHABHA", {  # heavy-duty export cartons: 5/7-ply, stitched, strong board
        "profile": {"name": "Vrishabha Export Cartons", "city": "Hoskote", "area": "Hoskote industrial area",
                    "pincode": "562114", "contact": "Demo", "years": "More than 10 years", **_DEMO},
        "capability": {"styles": ["rsc", "fol", "hsc", "telescope", "tray"], "plies": [3, 5, 7],
                       "flutes": ["B", "C", "A"], "print_methods": ["none", "flexo"], "max_colours": 3,
                       "finishes": ["none"], "min_qty": 500, "max_sheet_mm": [2400, 1800]},
        "board_source": "reels",
        "materials": {"paper_bf": {"16": 35, "18": 37, "20": 40, "22": 43, "25": 46}},
        "operations": {"slot_crease": {"offered": True, "per_1000": 400}, "die_cut": {"offered": False},
                       "side_glue": {"offered": True}, "stitch": {"offered": True, "per_box": 0.3},
                       "tape_joint": {"offered": True, "per_box": 0.45}},
        "making": {"corrugation_per_kg": 7.5, "min_job_value": 6000},
        "commercial": {"margin_pct": 12, "lead": {"plain": 6, "printed": 10, "new_die": 3}},
    }),
    ("MK-ROTALINE", {   # volume plant: rotary die, cheap per box at 2,000+, high MOQ
        "profile": {"name": "Rotaline Packs", "city": "Nelamangala", "area": "Nelamangala", "pincode": "562123",
                    "contact": "Demo", "years": "5–10 years", **_DEMO},
        "capability": {"styles": ["mailer", "rsc", "tray", "tuck_end", "hsc"], "plies": [3, 5],
                       "flutes": ["E", "B", "C"], "print_methods": ["none", "flexo"], "max_colours": 3,
                       "finishes": ["none", "varnish"], "min_qty": 2000, "max_sheet_mm": [2000, 1400]},
        "board_source": "reels",
        "operations": {"slot_crease": {"offered": True}, "die_cut": {"offered": True},
                       "rotary_die": {"offered": True, "die_base": 7000, "rule_per_inch": 110, "per_1000": 220},
                       "side_glue": {"offered": True, "per_box": 0.3}, "strip": {"offered": True, "per_1000": 120},
                       "tape_joint": {"offered": True}},
        "printing": {"flexo_per_1000": 200},
        "making": {"corrugation_per_kg": 7.5, "packing_per_box": 0.1, "min_job_value": 8000},
        "commercial": {"margin_pct": 10, "lead": {"plain": 6, "printed": 10, "new_die": 5}},
    }),
    ("MK-LAKEVIEW", {   # generalist: corrugated and printed cartons, buys or makes board
        "profile": {"name": "Lakeview Packaging", "city": "Bengaluru", "area": "Kengeri", "pincode": "560060",
                    "contact": "Demo", "years": "2–5 years", **_DEMO},
        "capability": {"styles": ["mailer", "rsc", "tuck_end", "crash_lock", "hsc", "tray", "telescope"], "plies": [3, 5],
                       "flutes": ["E", "B", "C"], "print_methods": ["none", "flexo", "offset"], "max_colours": 4,
                       "finishes": ["none", "gloss_lam", "matte_lam"], "min_qty": 500,
                       "press_sheets_in": [[20, 30], [23, 36], [25, 36]]},
        "board_source": "both",
        "board_rates": {"unit": "m2", "ply_3": 22.5, "ply_5": 34, "inward_freight_pct": 3},
        "operations": {"slot_crease": {"offered": True}, "die_cut": {"offered": True}, "side_glue": {"offered": True},
                       "strip": {"offered": True}, "lock_bottom": {"offered": True}, "tape_joint": {"offered": True}},
        "commercial": {"margin_pct": 15},
    }),
]
for _mid, _d in DEMO_MAKERS:     # demo factories price on set-up sheets per job (Kasif, 12 Dec: replaces the one flat %)
    _d.setdefault("materials", {}).setdefault("wastage", {"mode": "dynamic"})

RETIRED_DEMO_MAKERS = ["MK-LITHO", "MK-CORR", "MK-DIGI"]     # removed from the database on start, with their quotes
DEMO_VERSION = 10         # bump to refresh the demo factories in an existing database


# ---------------------------------------------------------------- N2 (13 Dec): how a field starts for a NEW factory
# needed   the factory's own answer; nothing we guess is safe (empty, amber, counted, blocks Publish from N3)
# check    a typical value prices until the factory looks at it (grey placeholder "Typical x", "Looks right")
# once     standard, rarely different: the collapsed "Set once" sections
# optional blank is a valid answer (the field's own blank meaning)
# Factories that have published see today's page; this only shapes the first setup.
START_NEEDED = {
    "profile.name", "profile.contact", "profile.phone", "profile.city", "profile.pincode",
    "capability.materials", "capability.carton_backings",
    # 17 Dec (FACTORY_SCREEN_MATRIX section 2): walls, board source, machines, printing / finishes / inserts, rigid make / closures /
    # inserts, colours, starch and the corrugation rate are assumed when blank (shown in Quote a job), never needed
    "capability.press_max_mm", "capability.press_units", "commercial.charges_tools",
    "printing.offset_plate", "printing.offset_makeready", "printing.offset_per_1000",     # 15 Dec (mono v5): the offset row a factory answers (no hidden make-ready)
    "capability.rigid.wraps",
    # 15 Dec: each box type's own printing rates (needed only for a method that type runs)
    "printing.digital_card_per_m2", "printing.screen_card_setup", "printing.screen_card_per_1000",
    "rigid.make_per_box_by_design",      # 15 Dec (rigid v1): making ₹ a box for each design made, while the Making Quick prices
    "rigid.print.digital_card_per_m2", "rigid.print.screen_card_setup", "rigid.print.screen_card_per_1000", "rigid.print.offset_per_1000",
    # mill prices (founder, 13 Dec: needed)
    "materials.paper_bf", "materials.white_top_per_kg",      # 16 Dec (DUPLEX_KINDS M10): white-top's own price
    "board_rates.ply_3", "board_rates.ply_5", "board_rates.ply_7", "board_rates.ply_9",
    "making.conversion_per_kg", "carton.boards", "rigid.boards", "rigid.wraps",
    # the Printing and Punching summaries (13 Dec, P2): a first column from 1 box
    # 17 Dec (F4): corrugated punching is inside the conversion rate unless machines are given: not needed
    "carton.die_cut.simple_per_sheet_by_qty", "carton.glue_per_box_by_qty",          # 15 Dec (mono v3): a carton's punching and pasting, a first column from 1 box
    # margin (founder, 13 Dec: needed)
    "commercial.margin_pct",
}
START_OPTIONAL = {      # has a typical value, but leaving it alone is a valid answer
    "profile.testing_lab", "profile.certifications", "profile.samples", "capability.pantone", "capability.extras",
    "capability.litholam_seam", "capability.litholam_make", "capability.white_inside", "materials.inside_paper",
    "materials.kraft_shade_extra", "materials.white_top_by_bf", "materials.duplex_grey_by_bf", "materials.duplex_white_by_bf", "materials.duplex_grey_by_gsm", "materials.duplex_white_by_gsm", "materials.duplex_back", "bought_inserts.unit",
    "commercial.tooling_margin", "commercial.freight.unit", "commercial.sample_unit", "capability.extras_metallic",
    "finishing.metallic_paper_unit", "making.pasting_unit", "rigid.hand.minutes",
}
START_OP_OPTIONAL = {"per_kg", "max_sheet_mm", "pin_spacing_mm", "gi_per_kg", "copper_per_kg", "nickel_per_kg", "wire_gsm",
                     "brass_per_kg", "gi_per_1000", "copper_per_1000", "brass_per_1000", "nickel_per_1000"}      # 20 Dec (S2)


def _default_of(path):
    d = pricing.DEFAULT_RATE_CARD
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def _has_value(d):
    return not (d is None or d is False or d == "" or d == [] or d == {})


def field_start(path, sec=None, op_field=None):
    """needed | check | once | optional for one field (N2)."""
    if path in START_NEEDED:
        return "needed"
    if path in START_OPTIONAL:
        return "optional"
    if sec is not None and sec.get("collapsed"):
        return "once"
    if op_field in START_OP_OPTIONAL:
        return "optional"
    return "check" if _has_value(_default_of(path)) else "optional"


def start_map():
    """{path: state} for every Quotation and Factory field and every operation field."""
    out = {}
    for sec in RATE_SECTIONS:
        for f in sec["fields"]:
            out.setdefault(f[0], field_start(f[0], sec))
        for k in sec.get("op_keys") or []:
            op = next(o for o in OPERATIONS if o["key"] == k)
            for fk, *_ in op["fields"]:
                out.setdefault(f"operations.{k}.{fk}", field_start(f"operations.{k}.{fk}", sec, fk))
    for leaf in quote_tree.leaves(QUOTE_TREE):             # 13 Dec: the summary rows the tree adds
        out.setdefault(leaf["path"], field_start(leaf["path"]))
    return out


# ---------------------------------------------------------------- N3 (13 Dec): what a new factory must answer before its first publish
# Works on the card exactly as the page sends it: an unanswered needed field is blank (None / empty), not our typical value.
# A factory that has published before is never checked (server.h_maker_put).
def _raw_get(o, path):
    for k in path.split("."):
        o = o.get(k) if isinstance(o, dict) else None
    return o


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _ticked(raw, path, default):
    v = _raw_get(raw, path)
    return v if isinstance(v, list) and v else default


def _met(path, raw):
    """Is this needed field answered in the card the page sent?"""
    v = _raw_get(raw, path)
    if path == "materials.paper_bf":                   # 20 Dec (user): one BF priced is enough; a blank BF is not used
        return isinstance(v, dict) and any(_num(x) for x in v.values())
    if path == "making.corrugation_by_qty":
        return isinstance(v, list) and bool(v) and isinstance(v[0], dict) and _num(v[0].get("per_kg"))
    if path == "carton.die_cut.simple_per_sheet_by_qty" and _raw_get(raw, "carton.glue_includes_cutting") is True:
        return True                                        # 15 Dec: punching is inside the pasting rate
    if path in SLAB_VALUE_PATHS:                            # a quantity row: answered when its first column has a number
        return isinstance(v, list) and any(isinstance(sl, dict) and _num(sl.get("value")) for sl in v)
    if path == "carton.boards":                         # 17 Dec (PRICE_BASIS S2 / S3): each board stocked, on its own switch; By GSM rows are asked one by one
        stocked = [b for b in v.values() if isinstance(b, dict) and b.get("offered") is not False and b.get("gsm")] if isinstance(v, dict) else []
        return bool(stocked) and all(b.get("price_by") == "gsm" or _num(b.get("per_kg")) for b in stocked)
    if path == "materials.white_top_per_kg" and pricing.price_by((raw or {}).get("materials") or {}, "white_top") == "bf":
        return True                                     # on By BF each BF row is asked instead (basis_rows_needed)
    if path == "rigid.boards":                                  # RIGID_BOARDS_MATRIX R7: at least one greyboard row with GSM and price
        return any(b["kind"] == "greyboard" for b in pricing.rigid_boards(pricing.full_rate_card(raw)))
    if path in ("rigid.greyboard", "rigid.wraps"):
        cap = "capability.rigid.greyboard" if path == "rigid.greyboard" else "capability.rigid.wraps"
        key = "per_kg" if path == "rigid.greyboard" else "rate"
        ticks = _ticked(raw, cap, [])
        if path == "rigid.wraps":                       # 17 Dec (RIGID_WRAPS W2): a wrap kept in several GSMs: each GSM's rate
            wg = _raw_get(raw, "capability.rigid.wrap_gsms") or {}
            multi = lambda t: isinstance(wg, dict) and len(wg.get(str(t)) or []) > 1      # noqa: E731
            return bool(ticks) and isinstance(v, dict) and all(isinstance(v.get(str(t)), dict) and (
                all(_num((v[str(t)].get("gsm_rates") or {}).get(f"{g:g}")) for g in wg[str(t)]) if multi(t) else _num(v[str(t)].get(key))) for t in ticks)
        return bool(ticks) and isinstance(v, dict) and all(isinstance(v.get(str(t)), dict) and _num(v[str(t)].get(key)) for t in ticks)
    if path == "rigid.make_per_box_by_design":                # a rate for each rigid design made; on the detail side the hand rows answer it
        made = _ticked(raw, "capability.rigid.designs", None) or [d for d in pricing.rigid_designs(pricing.full_rate_card(raw))]
        return _raw_get(raw, "modes.rigid_making") == "detail" or (isinstance(v, dict) and all(_num(v.get(d)) for d in made))
    if path == "capability.press_max_mm":
        return isinstance(v, list) and len(v) == 2 and all(_num(x) and x > 0 for x in v)
    if path.startswith("capability.print_methods_by_type."):      # 15 Dec: a card with only the one list has it on every type
        if not isinstance(_raw_get(raw, "capability.print_methods_by_type"), dict):     # an old card: its one list is every type's
            v = _raw_get(raw, "capability.print_methods")
        return isinstance(v, list) and bool(v)
    if path.startswith("capability.inserts_by_type.") or path in ("capability.rigid.closures", "capability.rigid.inserts"):
        return isinstance(v, list)                         # an empty list is an answer ("None", NEW_FACTORY_START_MATRIX)
    if path in ("capability.inserts", "commercial.charges_tools"):
        return isinstance(v, bool)
    if path == "rigid.print.offset_per_1000":                # 15 Dec (panel matrix R4): blank uses the Mono carton run when the factory makes cartons
        return _num(v) or ("carton" in pricing.materials_offered(raw) and _num(_raw_get(raw, "printing.offset_per_1000")))
    if path == "printing.offset_quick_per_sheet":              # 15 Dec: needed only while the offset Quick form prices; on its detail the old rows answer it
        return _num(v) or (_raw_get(raw, "modes.carton_offset") == "detail")
    if path == "capability.carton_backings":                # also the optional litho-lam tick under Corrugated board: needed only with mono carton
        return "carton" not in pricing.materials_offered(raw) or (isinstance(v, list) and bool(v))
    d = _default_of(path)
    if _num(d):
        return _num(v)
    if isinstance(d, list) or d is None and path in ("capability.materials", "capability.carton_backings", "capability.flute_combos"):
        return isinstance(v, list) and bool(v)
    if isinstance(d, str) or path.startswith("profile."):
        return isinstance(v, str) and bool(v.strip())
    return v not in (None, "", [], {})


def onboarding_needed(raw):
    """[(path, label)] of the needed fields this factory shows and has not answered (empty = ready to publish)."""
    shown_paths = set(visible_fields(raw, "quote")) | set(visible_fields(raw, "factory"))
    labels = {**{l["path"]: l["label"] for l in quote_tree.leaves(QUOTE_TREE)}, **{f[0]: f[1] for sec in RATE_SECTIONS for f in sec["fields"]}}
    out = [(p, labels.get(p, p)) for p in sorted(START_NEEDED) if p in shown_paths and not _met(p, raw)]
    out += [(p, labels.get(p, p)) for p in own_rates_needed(raw)]
    cap_ = (raw or {}).get("capability") or {}                # 15 Dec (R2): gold inside ticked but not priced: no hidden fallback
    if "rigid" in pricing.materials_offered(raw) and _raw_get(raw, "rigid.wrap_printed") == "bought" and not _num(_raw_get(raw, "rigid.printed_wrap_per_sheet")):
        out.append(("rigid.printed_wrap_per_sheet", labels.get("rigid.printed_wrap_per_sheet", "Printed wrap, per sheet")))     # 15 Dec (R3): else it prints in-house
    if "rigid" in pricing.materials_offered(raw) and "gold" in ((cap_.get("rigid") or {}).get("linings") or []) and not _num(_raw_get(raw, "rigid.inside.gold_per_m2")):
        out.append(("rigid.inside.gold_per_m2", labels.get("rigid.inside.gold_per_m2", "Gold inside paper")))
    return out


EFFECT_KEYS = {"spot_uv": ("spot_uv_block", "spot_uv_per_m2"), "cold_foil": ("cold_foil_block", "cold_foil_per_1000"), "emboss": ("emboss_block", "emboss_per_1000"),
               "deboss": ("deboss_block", "deboss_per_1000"), "metallic_ink": ("metallic_ink_setup", "metallic_ink_per_1000"), "raised_uv": ("raised_uv_block", "raised_uv_per_1000"),
               "textured": ("textured_block", "textured_per_1000"), "foil": ("foil_per_1000", "foil_block")}


def duplex_needed(raw, made):
    """16 Dec (LITHOLAM_OFF_MATRIX C4): duplex stocked with no price of its own anywhere (flat, by back, by BF) is needed before
    publishing; it no longer falls back to the hidden litho-lam top-sheet price."""
    if "corrugated" not in made or ((raw or {}).get("board_source") or "reels") not in ("reels", "both"):
        return []                                          # 16 Dec (PUBLISH_BLOCKERS B4): on bought sheets duplex has no paper price
    m = (raw or {}).get("materials") or {}
    out = []                                               # 16 Dec (DUPLEX_KINDS_MATRIX K5): each back offered, its own price (or every BF priced)
    bfs = list(m.get("paper_bf") or {}) if isinstance(m.get("paper_bf"), dict) else []
    for kind, flat, tab in (("duplex_grey", "duplex_grey_per_kg", "duplex_grey_by_gsm"), ("duplex_white", "duplex_white_back_per_kg", "duplex_white_by_gsm")):
        if kind not in duplex_kinds_used(raw):
            continue
        if pricing.price_by(m, kind) == "gsm":           # 17 Dec (PRICE_BASIS S3): its bands are asked one by one (basis_rows_needed)
            continue
        t = m.get(tab) if isinstance(m.get(tab), dict) else {}           # 17 Dec (TOP_PAPERS D2): every GSM band priced counts as its price
        old = m.get(tab.replace("_gsm", "_bf")) if isinstance(m.get(tab.replace("_gsm", "_bf")), dict) else {}      # D5: old by-BF rows price at their average
        if not (_num(m.get(flat)) or _num(m.get("duplex_per_kg")) or all(_num(t.get(b)) for b in pricing.DUPLEX_BANDS) or any(_num(x) for x in old.values())):
            out.append(f"materials.{flat}")
    return out


def duplex_kinds_used(raw):
    """The duplex backs a factory offers: a duplex face ticked, or an offered grade with that paper."""
    full = pricing.full_rate_card(raw)
    cap, m = full["capability"], full["materials"]
    out = {f for f in (cap.get("outside_faces") or []) + (cap.get("inside_faces") or []) if str(f).startswith("duplex")}
    for g in (m.get("grades") or {}).values():
        if isinstance(g, dict) and g.get("offered", True) is not False and g.get("top_gsm") is not None:
            out |= {f for f in pricing.grade_faces(g, m) if str(f).startswith("duplex")}
    return out


def paper_prices_needed(raw):
    """16 Dec (DUPLEX_KINDS_MATRIX K5): checked on every publish: a duplex back offered with no price of its own
    would have every quote on it refused. [(path, label)]."""
    if "corrugated" not in pricing.materials_offered(raw):
        return []
    labels = {"materials.duplex_grey_per_kg": "Duplex, grey back", "materials.duplex_white_back_per_kg": "Duplex, white back"}
    return [(p, labels[p]) for p in duplex_needed(raw, pricing.materials_offered(raw))]


def duplex_used(raw):
    """16 Dec (user: blocked on "Duplex liner" with no duplex chosen): duplex is used when a duplex face is ticked (outside or
    inside) or an offered grade has a duplex top or inner paper. GSMs listed under Papers you stock alone do not make it used."""
    full = pricing.full_rate_card(raw)
    cap = full["capability"]
    if any(str(f).startswith("duplex") for f in (cap.get("outside_faces") or []) + (cap.get("inside_faces") or [])):
        return True
    return any(isinstance(g, dict) and g.get("offered", True) is not False and g.get("top_gsm") is not None
               and any(str(g.get(k) or "").startswith("duplex") for k in ("top_paper", "inner_paper"))
               for g in (full["materials"].get("grades") or {}).values())


def rigid_cut_needed(raw, made):
    """15 Dec (rigid cutting): a ticked rigid cutting machine's rates with nothing visible to fall back on. Guillotine and V-groover: always
    (no one else has them). Flat die and digital cutter: only with no Mono carton or Corrugated tab (their rates are the grey "uses")."""
    if "rigid" not in made:
        return []
    full = pricing.full_rate_card(raw)
    own, wrap = pricing.rigid_cut_methods(full), pricing.rigid_wrap_methods(full)
    quick = full["modes"].get("rigid_cut") == "simple"
    shared = "carton" in made or "corrugated" in made
    need = []
    if "guillotine" in own and not quick:
        need += ["rigid.guillotine.per_cut", "rigid.guillotine.notch_per_1000"]
    if "vgroove" in own:
        need += ["rigid.vgroove.per_groove"]
    if not shared:
        if quick:
            if not _raw_get(raw, "rigid.cut_per_blank_by_qty"):
                need.append("rigid.cut_per_blank_by_qty")
            if "flat" in wrap:
                need.append("rigid.cut_die")
        else:
            if "flat" in wrap:
                need += [f"rigid.die_cut.{k}" for k in ("die_base", "cut_per_inch", "crease_per_inch", "setup", "per_1000")]
            if "digital" in wrap:
                need += ["rigid.digital_cut.setup", "rigid.digital_cut.per_sheet"]
    return [p for p in need if p == "rigid.cut_per_blank_by_qty" or not _num(_raw_get(raw, p))]


def sheets_needed(raw, made):
    """SHEETS_MATRIX decision 2: the largest sheet of the main machine is the factory's own, never our default: the corrugated
    sheet (makes corrugated), the offset press (prints offset), the greyboard sheets (rigid, fixed sizes)."""
    cap = (raw or {}).get("capability") or {}
    out = []
    if "corrugated" in made and not pricing._pair(cap.get("max_sheet_mm")):
        out.append("capability.max_sheet_mm")
    if "corrugated" in made:                                   # 17 Dec (FACTORY_SCREEN_MATRIX F6): the smallest sheet and the sheet sizes too
        if not pricing._pair(_raw_get(raw, "geometry.min_sheet_mm")):
            out.append("geometry.min_sheet_mm")
        if cap.get("corr_sheets_mode") not in ("range", "fixed", "reels"):
            out.append("capability.corr_sheets_mode")
        elif cap.get("corr_sheets_mode") == "fixed" and not cap.get("corr_sheets_in"):
            out.append("capability.corr_sheets_in")
    if "carton" in made and "card" in (cap.get("carton_backings") or []):
        if cap.get("press_sheets_mode") not in ("range", "fixed"):
            out.append("capability.press_sheets_mode")
        elif cap.get("press_sheets_mode") == "fixed" and not cap.get("press_sheets_in"):
            out.append("capability.press_sheets_in")
        elif cap.get("press_sheets_mode") == "range":
            out += [p for p in ("carton.sheet_min_mm", "carton.sheet_max_mm") if not pricing._pair(_raw_get(raw, p))]
    if "offset" in (cap.get("print_methods") or []) and not pricing._pair(cap.get("press_min_mm")):
        out.append("capability.press_min_mm")
    if "offset" in (cap.get("print_methods") or []) and not pricing._pair(cap.get("press_max_mm")):
        out.append("capability.press_max_mm")
    r = (raw or {}).get("rigid") or {}
    if "rigid" in made and r.get("board_sheets_mode") != "range" and not (r.get("board_sheets") or pricing._pair(r.get("board_sheet_mm"))):
        out.append("rigid.board_sheets")
    return out


def keep_unmade_prices(data, saved):
    """17 Dec (F11): a new factory's page starts the carton board and rigid board / wrap prices blank (blank_paths). For a box type the
    factory doesn't make, those rows are hidden, so a blank there is never an answer: it keeps the saved (or typical) value, never refused."""
    made = pricing.materials_offered(data)
    old = pricing.full_rate_card(saved)
    for root, key, typ in (("rigid.greyboard", "per_kg", "rigid"), ("rigid.wraps", "rate", "rigid"), ("carton.boards", "per_kg", "carton")):
        if typ in made:
            continue
        rows, was = _raw_get(data, root), _raw_get(old, root) or {}
        if not isinstance(rows, dict):
            continue
        for k, row in rows.items():
            if isinstance(row, dict) and key in row and row[key] is None:
                if _num((was.get(k) or {}).get(key)):
                    row[key] = was[k][key]
                else:
                    row.pop(key)


CORR_PRINT_RATES = {"flexo": ("printing.flexo_per_1000", "printing.flexo_plate_per_cm2"), "offset": ("printing.board_offset_per_1000", "printing.board_offset_plate"),
                    "digital": ("printing.digital_per_m2",), "screen": ("printing.screen_per_1000", "printing.screen_setup")}


def print_rates_needed(raw, made):
    """17 Dec (FACTORY_SCREEN_MATRIX section 2): each corrugated print method ticked needs its run rate and its plate / set-up rate."""
    if "corrugated" not in made:
        return []
    by = (((raw or {}).get("capability") or {}).get("print_methods_by_type") or {})
    ticked = by.get("corrugated") if isinstance(by, dict) and isinstance(by.get("corrugated"), list) else []
    need = [p for m in ticked for p in CORR_PRINT_RATES.get(m, ())]
    if "offset" in ticked and not any("offset" in (by.get(t) or []) for t in ("carton", "rigid") if isinstance(by.get(t), list)):
        need.append("printing.board_offset_setup")     # 17 Dec (AUDIT_FIX_MATRIX_1 A2): no offset make-ready is asked to fall back on
    return [p for p in need if not _num(_raw_get(raw, p))]


def basis_rows_needed(raw):
    """17 Dec (PRICE_BASIS S3, S6): a paper or board priced by its table: every row of it is needed (one a BF or GSM stocked, or a GSM band),
    on a first publish and on every prices publish after (a BF or GSM added in Factory later is asked). [(path, label)]."""
    made = pricing.materials_offered(raw)
    m = (raw or {}).get("materials") or {}
    full = pricing.full_rate_card(raw)
    out = []
    faces = set((full["capability"].get("outside_faces") or []) + (full["capability"].get("inside_faces") or []))
    reels = ((raw or {}).get("board_source") or "reels") in ("reels", "both")
    if "corrugated" in made and reels:
        if "white_top" in faces and pricing.price_by(m, "white_top") == "bf":
            t = m.get("white_top_by_bf") if isinstance(m.get("white_top_by_bf"), dict) else {}
            out += [(f"materials.white_top_by_bf.{r}", f"White-top kraft, {r} BF") for r in pricing.price_rows(full["materials"], "white_top") if not _num(t.get(r))]
        for kind, tab, name in (("duplex_grey", "duplex_grey_by_gsm", "Duplex, grey back"), ("duplex_white", "duplex_white_by_gsm", "Duplex, white back")):
            if kind in duplex_kinds_used(raw) and pricing.price_by(m, kind) == "gsm":
                t = m.get(tab) if isinstance(m.get(tab), dict) else {}
                out += [(f"materials.{tab}.{b}", f"{name}, {lbl}") for b, lbl in pricing.DUPLEX_BANDS.items() if not _num(t.get(b))]
    if "carton" in made:
        for k, b in ((_raw_get(raw, "carton.boards") or {}).items() if isinstance(_raw_get(raw, "carton.boards"), dict) else []):
            if isinstance(b, dict) and b.get("offered") is not False and b.get("price_by") == "gsm":
                gp = b.get("gsm_prices") if isinstance(b.get("gsm_prices"), dict) else {}
                out += [(f"carton.boards.{k}.gsm_prices.{g:g}", f"{b.get('label') or k}, {g:g} GSM") for g in (b.get("gsm") or []) if _num(g) and not _num(gp.get(f"{g:g}"))]
    return out


def own_rates_needed(raw):
    """15 Dec (panel matrix R4): a box type's own Surface finish, Effects and Packing rate falls back to Corrugated's. A factory that makes no
    corrugated can't see those, so each own rate it offers is needed (never a hidden value). [path], sorted."""
    made = pricing.materials_offered(raw)
    out = rigid_cut_needed(raw, made) + duplex_needed(raw, made) + sheets_needed(raw, made) + print_rates_needed(raw, made) + [p for p, _l in basis_rows_needed(raw)]
    ina = inactive_paths(pricing.full_rate_card(raw))     # 16 Dec (PUBLISH_BLOCKERS B5): a greyed rate is never needed
    if "corrugated" in made:
        return sorted(p for p in out if p not in ina)
    cap = (raw or {}).get("capability") or {}
    for typ, pre in (("carton", "carton"), ("rigid", "rigid")):
        if typ not in made:                                   # 16 Dec (FIXLIST 1.2): card or flute
            continue
        by_f, by_x = (cap.get("finishes_by_type") or {}).get(typ), (cap.get("extras_by_type") or {}).get(typ)     # D1: this type's own lists
        fins = [f for f in (by_f if isinstance(by_f, list) else cap.get("finishes") or []) if f in pricing.LAMINATIONS + pricing.COATINGS]
        exts = [x for x in (by_x if isinstance(by_x, list) else cap.get("extras") or []) if x in EFFECT_KEYS]
        out += [f"{pre}.finish.{f}_per_m2" for f in fins] + [f"{pre}.finish.{k}" for x in exts for k in EFFECT_KEYS[x]] + [f"{pre}.packing_per_box"]
        if typ == "carton":                     # its bought insert kinds: no Corrugated price to fall back on
            ins = (cap.get("inserts_by_type") or {}).get("carton") or []
            out += [f"carton.bought_inserts.{k}" for k in ins if k in pricing.INSERT_BOUGHT]
    return sorted(p for p in out if not _num(_raw_get(raw, p)) and p not in ina)


CORR_CUTTERS = ("slot_crease", "cutter_creaser", "slotter", "creaser", "printer_slotter", "die_cut", "rotary_die", "digital_cut")
CORR_JOINERS = ("side_glue", "stitch", "tape_joint", "lock_bottom")


# 17 Dec (FACTORY_SCREEN_MATRIX F11): Factory & capability and Quotation publish separately. Which answers belong to which page.
FACTORY_ROOTS = ("profile", "capability", "board_source", "materials.papers_stocked")


def factory_paths():
    out = set(FACTORY_ROOTS)
    for sec in RATE_SECTIONS:
        if sec.get("view") == "factory":
            out |= {f[0] for f in sec["fields"] if f[0] not in ("carton.boards", "rigid.boards")}       # shared tables: split below
    for ms in MACHINES.values():
        out |= {m["tick"]["path"] for m in ms}
    out |= {f"operations.{k}.max_sheet_mm" for k in SHEET_LIMIT_OPS}      # 22 Dec (live check No. 25): asked on the machine card
    return out


SHEET_LIMIT_OPS = ("cutter_creaser", "slotter", "creaser", "printer_slotter")     # the corrugated machines whose largest sheet Factory asks


# 22 Dec (live check N1): parts of a Factory path that Quotation prices (a stocked paper's own GSM prices); they publish with prices
QUOTE_SUBPATHS = ("materials.papers_stocked.prices",)


def path_view(p):
    """factory | quote: the page a path is answered on."""
    if any(p == x or p.startswith(x + ".") for x in QUOTE_SUBPATHS):
        return "quote"
    fp = factory_paths()
    return "factory" if any(p == x or p.startswith(x + ".") for x in fp) else "quote"


def _getp(d, path):
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def _setp(d, path, v):
    ks = path.split(".")
    for k in ks[:-1]:
        if not isinstance(d.get(k), dict):
            d[k] = {}
        d = d[k]
    d[ks[-1]] = copy.deepcopy(v)


def merge_part(cur, new, part):
    """The card a page's publish saves: the saved card with only that page's answers taken from the draft. Carton boards: stock (offered,
    GSMs) is Factory's, ₹/kg Quotation's. Rigid board rows: the rows are Factory's, each row's ₹/kg Quotation's (matched by kind, mm, GSM)."""
    cur, new = copy.deepcopy(cur or {}), copy.deepcopy(new or {})
    fac, quo = (new, cur) if part == "factory" else (cur, new)       # where each page's answers come from
    out = copy.deepcopy(quo)
    for p in factory_paths():
        v = _getp(fac, p)
        if v is None and _getp(out, p) is None:
            continue
        _setp(out, p, v)
    for p in QUOTE_SUBPATHS:                                          # Quotation's part of a Factory path
        v = _getp(quo, p)
        if v is None and _getp(out, p) is None:
            continue
        _setp(out, p, v)
    fb, qb = (_getp(fac, "carton.boards") or {}), (_getp(quo, "carton.boards") or {})
    if isinstance(fb, dict) and fb or isinstance(qb, dict) and qb:
        boards = {}
        for k in set(fb) | set(qb):
            b = {**(qb.get(k) or {})} if isinstance(qb.get(k), dict) else {}
            f_ = fb.get(k) if isinstance(fb.get(k), dict) else {}
            for kk in ("offered", "gsm"):
                if kk in f_:
                    b[kk] = f_[kk]
            boards[k] = b
        _setp(out, "carton.boards", boards)
    fr, qr = _getp(fac, "rigid.boards"), _getp(quo, "rigid.boards")
    if isinstance(fr, list):
        key = lambda r: (r.get("kind"), r.get("mm"), r.get("gsm"))
        price = {key(r): r.get("per_kg") for r in (qr or []) if isinstance(r, dict)}
        _setp(out, "rigid.boards", [{**r, "per_kg": price.get(key(r), r.get("per_kg") if part == "factory" and not qr else None)} for r in fr if isinstance(r, dict)])
    return out


def needed_for_part(raw, part):
    """The needed answers a page's publish checks: its own page only (Quotation: both, since prices need what the factory makes)."""
    need = onboarding_needed(raw)
    return [(p, l) for p, l in need if part != "factory" or path_view(p) == "factory"]


# 17 Dec (FACTORY_SCREEN_MATRIX N2): what a quote rests on that the factory hasn't said, for the note under Quote a job's price
ASSUMED_FIELDS = {
    "corrugated": ["geometry.blank_allowance_by_ply", "geometry.glue_flap_mm", "geometry.sheet_trim_mm", "geometry.sheet_gap_mm",
                   "geometry.sheet_end_trim_mm", "geometry.sheet_gripper_mm", "geometry.max_ups", "materials.takeup.E", "materials.takeup.B",
                   "materials.takeup.C", "materials.starch_gsm", "materials.starch_per_kg"],
    "carton": ["carton.glue_flap_mm", "geometry.press_gripper_mm"],
    "rigid": ["rigid.turn_in_mm", "rigid.lid_clear_mm", "rigid.corner_tab_mm", "rigid.sleeve_overlap_mm", "rigid.cover_overhang_len_mm", "rigid.cover_overhang_dep_mm", "rigid.hinge_play_mm"],      # 17 Dec (RIGID_WRAPS C5)
}


def _val_text(v, path):
    if path.endswith("blank_allowance_by_ply"):
        return "4 × board thickness"
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        unit = "×" if ".takeup." in path else " GSM" if path.endswith("_gsm") else " ₹/kg" if path.endswith("_per_kg") else "" if path.endswith("max_ups") else " mm"
        return f"{v:g}{unit}" if unit != "×" else f"{v:g}×"
    return str(v)


RIGID_USES = {      # 17 Dec: the rigid settings each design uses (the Quote a job note lists only these)
    "rigid.lid_clear_mm": ("R-LID", "R-LIDF", "R-HINGE", "R-DRAW", "R-NECK"), "rigid.sleeve_overlap_mm": ("R-DRAW", "R-NECK"),
    "rigid.cover_overhang_len_mm": ("R-BOOK", "R-FOLD", "R-DOOR"), "rigid.cover_overhang_dep_mm": ("R-BOOK", "R-FOLD", "R-DOOR"),
    "rigid.hinge_play_mm": ("R-BOOK", "R-FOLD", "R-DOOR"), "rigid.lid_depth_min_mm": ("R-LID", "R-NECK"), "rigid.lid_depth_pct": ("R-LID", "R-NECK"),
    "rigid.liner_inset_mm": ("R-BOOK", "R-FOLD", "R-DOOR"), "rigid.neck_show_mm": ("R-NECK",), "rigid.neck_glue_mm": ("R-NECK",),
    "rigid.hinge_strip_mm": ("R-HINGE",), "rigid.ribbon_tie_mm": ("R-BOOK", "R-FOLD", "R-DOOR"), "rigid.ribbon_pull_mm": ("R-DRAW",),
}


def assumptions(raw, box, design=None):
    """[{path, label, value}] the price for this box type rests on, because the factory left them blank: machines, walls, board source and
    the sheet and making settings at our typical values. Each path is the field to fill (Quote a job links to it)."""
    raw = raw or {}
    full = pricing.full_rate_card(raw)
    labels = {f[0]: f[1] for sec in RATE_SECTIONS for f in sec["fields"]}
    out = []
    cap_ = raw.get("capability") or {}
    if box == "corrugated":
        if raw.get("board_source") is None:
            out.append({"path": "board_source", "label": "Your corrugated board", "value": "made from reels"})
        if cap_.get("flute_combos") == []:
            out.append({"path": "capability.flute_combos", "label": "Wall construction", "value": "single wall B, double wall BC"})
        if "corrugated" in pricing.machines_assumed(full):
            out.append({"path": "operations.die_cut.offered", "label": "Machines you run", "value": "none given: cutting and joining inside your conversion rate"})
    if box == "carton" and "carton" in pricing.machines_assumed(full):
        out.append({"path": "carton.cut_methods", "label": "Die-cutters", "value": "a flat die"})
    if box == "carton" and "flute_carton" in pricing.machines_assumed(full):
        out.append({"path": "operations.die_cut.offered", "label": "Die punching, cartons on flute", "value": "a flat die"})
    if box == "rigid":
        if not isinstance(_raw_get(raw, "rigid.cut_methods"), list) or not _raw_get(raw, "rigid.cut_methods"):
            out.append({"path": "rigid.cut_methods", "label": "Cutting machines", "value": "board cutter and flat die"})
        if _raw_get(raw, "capability.rigid.make") is None:
            out.append({"path": "capability.rigid.make", "label": "Made by", "value": "hand"})
        for p_, lbl_, v_ in (("rigid.corner_tab_mm", "Corner overlap", "10 mm"), ("rigid.sleeve_overlap_mm", "Sleeve and collar glue overlap", "15 mm"),
                             ("rigid.cover_overhang_len_mm", "Cover overhang, length", "3 mm"), ("rigid.cover_overhang_dep_mm", "Cover overhang, depth", "3 mm"),
                             ("rigid.hinge_play_mm", "Hinge play", "1 mm"), ("rigid.lid_depth_min_mm", "Partial lid depth, at least", "20 mm"),
                             ("rigid.lid_depth_pct", "Partial lid depth, share of height", "30%"), ("rigid.liner_inset_mm", "Cover liner inset", "3 mm"),
                             ("rigid.neck_show_mm", "Shoulder band showing", "8 mm"), ("rigid.neck_glue_mm", "Shoulder collar glued inside", "10 mm"),
                             ("rigid.hinge_strip_mm", "Hinge strip depth", "30 mm"), ("rigid.ribbon_tie_mm", "Ribbon tie, each", "250 mm"),
                             ("rigid.ribbon_pull_mm", "Drawer pull ribbon", "80 mm")):
            if design and p_ in RIGID_USES and design not in RIGID_USES[p_]:
                continue                                         # not used by this design
            if not _num(_raw_get(raw, p_)):                      # 17 Dec (RIGID_WRAPS C5, RIGID_SIX)
                out.append({"path": p_, "label": lbl_, "value": v_})
    dz = designs.get(design) if design else None
    die_cut = bool(dz) and box == "corrugated" and (dz.get("cut") == "die" or dz.get("base") not in pricing.SLOTTED)
    for p in ASSUMED_FIELDS.get(box, []):
        if design and p in RIGID_USES and design not in RIGID_USES[p]:
            continue                                             # 17 Dec: a setting this design doesn't use
        if die_cut and p == "geometry.blank_allowance_by_ply":
            continue                                             # 22 Dec (live check No. 19): slotted boxes only; a die-cut blank is the die's
        if dz and box == "corrugated" and p == "geometry.glue_flap_mm" and dz.get("joint") == "none":
            continue                                             # no glued joint, no glue flap (a mailer)
        v = _raw_get(raw, p)
        if v is None or (p.endswith("blank_allowance_by_ply") and not any(_num(x) for r in (v or {}).values() if isinstance(r, dict) for x in r.values())):
            d = _default_of(p)
            if d is not None:
                out.append({"path": p, "label": labels.get(p, p), "value": _val_text(d, p)})
    return out


# 22 Dec (live check No. 3, No. 4): what a Factory page shows before publish: a box type ticked with no design, and a ticked design
# the factory can't make for a machine or step it unticked (0427 needs its cut-outs stripped). The brand page would otherwise drop it
# without a word. Only these refusals count: size, flute and print limits depend on the brand's job.
DESIGN_STEP_REASONS = ("Does not strip cut-outs", "Does not glue crash-lock", "Does not glue ", "No folder-gluer", "No window patching")
MAT_NAMES = {"corrugated": "Corrugated", "carton": "Mono carton", "rigid": "Rigid"}


def design_problems(raw):
    full = pricing.full_rate_card(raw)
    made = pricing.materials_offered(full)
    by = full["capability"].get("designs_by_material")
    flutes = full["capability"].get("flutes") or ["B"]
    out, groups = [], {}
    for mat in ("corrugated", "carton", "rigid"):
        if mat not in made:
            continue
        lst = by.get(mat) if isinstance(by, dict) and isinstance(by.get(mat), list) else None
        if lst is not None and not lst:
            out.append({"path": f"capability.designs_by_material.{mat}", "material": mat,
                        "message": f"{MAT_NAMES[mat]} is ticked but none of its designs are: brands can't order one"})
            continue
        if mat == "rigid":
            continue
        if lst is None:                                         # older cards: the designs list, as implied_ops reads it
            lst = [c for c in pricing.maker_designs(full)
                   if any(r in designs.materials_of(designs.get(c)) for r in pricing.DESIGN_MATERIAL_ROUTES[mat])]
        for c in lst:
            d = designs.get(c)
            if not d:
                continue
            spec = {"design": c, "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "none"}
            if mat == "carton":
                spec.update(material="carton")
            else:
                spec.update(ply=3, flute=flutes[0] if isinstance(flutes, list) and flutes else "B")
            try:
                r = pricing.quote(spec, raw, breaks=[1000])
            except Exception:                                   # a check, never a reason to block the page
                continue
            why = [w for w in (r.get("cannot") or []) if isinstance(w, str) and w.startswith(DESIGN_STEP_REASONS)]
            if why:
                groups.setdefault((mat, why[0]), []).append(f"{d.get('name') or c} ({c})")
    for (mat, why), names in groups.items():                    # one line a reason: "<reason>, so brands can't order: a, b and 3 more"
        shown = ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")
        out.append({"path": f"capability.designs_by_material.{mat}", "material": mat, "designs": len(names),
                    "message": f"{MAT_NAMES[mat]}: {why[0].lower() + why[1:]}, so brands can't order {shown}"})
    return out


def onboarding_status(raw):
    """What the page's progress line shows (N4): the needed fields still unanswered, and how many this factory has to answer in all."""
    shown_paths = set(visible_fields(raw, "quote")) | set(visible_fields(raw, "factory"))
    labels = {**{l["path"]: l["label"] for l in quote_tree.leaves(QUOTE_TREE)}, **{f[0]: f[1] for sec in RATE_SECTIONS for f in sec["fields"]}}
    order = {}
    for i, sec in enumerate(RATE_SECTIONS):
        for j, f in enumerate(sec["fields"]):
            order.setdefault(f[0], (i, j))
    mine = [p for p in START_NEEDED if p in shown_paths and (p != "capability.carton_backings" or "carton" in pricing.materials_offered(raw))]
    todo = sorted((p for p in mine if not _met(p, raw)), key=lambda p: (order.get(p, (999, 0)), p))
    extra = [(p, l) for p, l in onboarding_needed(raw) if p not in START_NEEDED]       # 16 Dec (FIXLIST C1): the same list the publish checks
    needed = [{"path": p, "label": labels.get(p, p)} for p in todo] + [{"path": p, "label": l} for p, l in extra]
    for n in needed:                                       # 17 Dec (F10, F11): which page each answer is on
        n["view"] = path_view(n["path"])
    return {"needed": needed, "total": len(mine) + len(extra), "problems": design_problems(raw)}


SLAB_VALUE_PATHS = {"operations.die_cut.simple_per_sheet_by_qty", "carton.die_cut.simple_per_sheet_by_qty", "carton.glue_per_box_by_qty", "rigid.cut_per_blank_by_qty"}
_TABLE_START = {"materials.paper_bf", "making.corrugation_by_qty", "carton.boards", "rigid.boards", "rigid.wraps"}


def blank_paths(raw):
    """What the page blanks in a new factory's draft: [[path as a list, replacement]]. GET returns the typical values filled in
    (a blank prices on them); the page shows the numbers still at our typical value as unanswered, and a publish sends them blank."""
    out = []
    full = pricing.card_for_form(raw)
    bf = _raw_get(raw, "materials.paper_bf")
    keys = list(bf) if isinstance(bf, dict) and bf else list(pricing.NEW_CARD_PAPER_BF)
    if not (isinstance(bf, dict) and bf and all(_num(x) for x in bf.values())):
        out.append([["materials", "paper_bf"], {k: (bf.get(k) if isinstance(bf, dict) and _num(bf.get(k)) else None) for k in keys}])
    ladder = _raw_get(raw, "making.corrugation_by_qty")
    made = pricing.materials_offered(raw)
    flute_card = "carton" in made and "flute" in (pricing._backings(((raw or {}).get("capability")) or {}) or [])
    # 15 Dec: a carton-only or rigid-only factory has no corrugation rate to give; a blank one would refuse its first publish
    if ("corrugated" in made or flute_card) and not (isinstance(ladder, list) and ladder and isinstance(ladder[0], dict) and _num(ladder[0].get("per_kg"))):
        out.append([["making", "corrugation_by_qty"], [{"min_qty": 1, "per_kg": None}]])
    for k in (full.get("carton") or {}).get("boards") or {}:
        b = _raw_get(raw, f"carton.boards.{k}") or {}
        if not _num(b.get("per_kg")):
            out.append([["carton", "boards", k, "per_kg"], None])
    for t in (full.get("rigid") or {}).get("greyboard") or {}:
        g = (_raw_get(raw, "rigid.greyboard") or {}).get(t) or {}
        if not _num(g.get("per_kg")):
            out.append([["rigid", "greyboard", t, "per_kg"], None])
    for w in (full.get("rigid") or {}).get("wraps") or {}:
        g = (_raw_get(raw, "rigid.wraps") or {}).get(w) or {}
        if not _num(g.get("rate")):
            out.append([["rigid", "wraps", w, "rate"], None])
    # 15 Dec (Factory matrix D1): each box type's own lists, chosen by a new factory. 16 Dec (NEW_FACTORY_START_MATRIX S1, S3-S9): for every
    # box type, not only those made at first load (a type ticked later kept our defaults: Flexo, all ten inserts, Flat die)
    one_print = isinstance(_raw_get(raw, "capability.print_methods"), list)
    for key_, types_ in (("finishes", ("corrugated", "carton", "rigid")), ("inserts", ("corrugated", "carton")), ("print_methods", ("corrugated", "carton", "rigid"))):
        for ty in types_:
            if key_ == "print_methods" and one_print:
                continue
            if not isinstance(_raw_get(raw, f"capability.{key_}_by_type.{ty}"), list):
                out.append([["capability", f"{key_}_by_type", ty], None])
    # 16 Dec (NEW_FACTORY_PREFILL_AUDIT, user: "remove the default values"): a new factory's machines, rigid stock and sheets start
    # unchosen; only paths the saved card doesn't hold (a published factory never gets these: blank is served before the first publish)
    for path_, repl in (("operations.slot_crease.offered", False), ("operations.die_cut.offered", False), ("operations.strip.offered", False),
                        ("operations.side_glue.offered", False), ("carton.folder_gluer.crash_lock", False),      # the folder-gluer stays: it asks the pasting rate
                        ("carton.folder_gluer.corner_gluing", False), ("carton.strip_offered", False), ("rigid.cut_methods", None),       # 17 Dec (F8): unanswered = board cutter + flat die, assumed
                        ("capability.rigid.linings", []), ("rigid.boards", []), ("capability.max_sheet_mm", None),
                        ("rigid.board_sheets", None), ("rigid.board_sheet_mm", None), ("capability.split_big_boxes", False),
                        ("making.conversion_includes_cutting", False), ("making.conversion_includes_joining", False)):
        if _raw_get(raw, path_) is None:
            out.append([path_.split("."), repl])
    for path_, repl in (("board_source", None), ("capability.press_max_mm", None), ("capability.print_methods", ["none"]),    # 16 Dec (FIXLIST 1.4, C2, 3.3)
                        ("capability.corr_sheets_mode", None), ("capability.press_sheets_mode", None)):                       # 17 Dec (F6): sheet sizes are the factory's choice
        if _raw_get(raw, path_) is None:
            out.append([path_.split("."), repl])
    for k_ in ("outside_faces", "inside_faces"):              # 16 Dec (DUPLEX_KINDS, NEW_FACTORY_START): papers start as brown kraft only
        if not isinstance(_raw_get(raw, f"capability.{k_}"), list):
            out.append([["capability", k_], ["kraft"]])
    for k_, repl_ in (("wraps", None), ("closures", []), ("inserts", [])):      # 17 Dec (F7, F8): closures / inserts untouched = None
        if not isinstance(_raw_get(raw, f"capability.rigid.{k_}"), list):
            out.append([["capability", "rigid", k_], repl_])
    if _raw_get(raw, "capability.inserts") is None:            # 17 Dec (F7): no insert kinds until ticked (the old yes/no offered all ten)
        out.append([["capability", "inserts"], False])
    if not isinstance(_raw_get(raw, "carton.cut_methods"), list):
        out.append([["carton", "cut_methods"], None])          # 15 Dec: the page shows the methods it would price; a new factory chooses them
    for path, repl_ in (("capability.materials", ["corrugated"]), ("capability.carton_backings", None), ("capability.flute_combos", [])):
        v = _raw_get(raw, path)                                # 17 Dec: Corrugated ticked (F2); walls blank = assumed B / BC (F5)
        if not (isinstance(v, list) and v):
            out.append([path.split("."), repl_])
    for path, st in start_map().items():
        if st not in ("needed", "check") or path in _TABLE_START:
            continue
        d = _default_of(path)
        if not _num(d) or _num(_raw_get(raw, path)):
            continue
        out.append([path.split("."), None])
    return out


def payload():
    return {"enums": {k: {str(a): b for a, b in v.items()} for k, v in spec.ENUMS.items()},
            "fields": spec.FIELDS, "rate_sections": RATE_SECTIONS, "choices": {k: {str(a): b for a, b in v.items()}
                                                                              for k, v in CHOICES.items()},
            "rate_card_defaults": pricing.DEFAULT_RATE_CARD, "samples": SAMPLE_SPECS, "rigid_samples": RIGID_SAMPLE_SPECS,
            "operations": OPERATIONS, "start": start_map(), "machines": MACHINES,
            "factory_paths": sorted(factory_paths()), "quote_subpaths": list(QUOTE_SUBPATHS),      # 22 Dec (N1): the page splits edits as merge_part does
            "quote_tree": QUOTE_TREE, "qty_columns_default": QTY_COLUMNS_DEFAULT,      # 13 Dec: Quotation as a tree (P2)
            "style_needs": {st: {"cut": pricing.CUT_ROUTES[st], "joint": pricing.JOINTS[st]} for st in pricing.CUT_ROUTES},
            "features": {k: v for k, v in pricing.dieline.FEATURES.items()},
            "wastage": WASTAGE, "quote_tabs": QUOTE_TABS, "joint_ops": pricing.JOINT_OPS, "typical": spec.TYPICAL,
            "qty_rate_paths": pricing.QTY_RATE_PATHS, "box_rate_roots": list(pricing.BOX_RATE_ROOTS), "min_steps": list(pricing.MIN_STEPS),
            "choice_groups": CHOICE_GROUPS, "essentials": ESSENTIALS, "monthly": MONTHLY, "trade_names": TRADE_NAMES, "common_designs": designs.COMMON_BY_MATERIAL,
            "design_ops": {c: pricing.design_ops(d) for c, d in designs.DESIGNS.items()},
            "combo_ticks": pricing.COMBO_TICKS, "combo_ply": {c: p for c, (p, _f) in pricing.COMBO_SPEC.items()},
            "always_ops": ALWAYS_OPS,
            "families": [{"key": k, "label": v["label"], "for": v["for"], "hero": v["hero"]} for k, v in designs.FAMILIES.items()]
            + [{"key": "insert", "label": "Inserts and partitions", "for": "Dividers, holders and pads inside a box", "hero": "0933"}],
            # mono carton families: the factory tab's carton list groups by these (designs.CARTON_FAMILIES)
            "carton_families": [{"key": k, **v} for k, v in designs.CARTON_FAMILIES.items()],
            "designs": [{**{k: d.get(k) for k in ("code", "name", "family", "summary", "base", "cut", "joint", "art_recipe",
                                                   "art_dims")}, "materials": designs.materials_of(d),
                         **({"carton_family": designs.carton_family(d)} if designs.carton_family(d) else {}),
                         **({"carton_hidden": True} if d.get("carton_hidden") else {})}
                        for d in designs.DESIGNS.values()]}


# 13 Dec: Quotation as a tree (research/factory-feedback/QUOTATION_TREE_2026-12-13.md). Data only until phase P2 draws it.
import quote_tree  # noqa: E402
QUOTE_TREE = quote_tree.build(RATE_SECTIONS, OPERATIONS)
QUOTE_TREE_RETIRED = quote_tree.RETIRED
QTY_COLUMNS_DEFAULT = quote_tree.QTY_COLUMNS_DEFAULT

MACHINES = _machines()      # 15 Dec: every tab's machine cards (payload "machines")

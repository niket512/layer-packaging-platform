"""Read a factory's lead (a WhatsApp / IndiaMART / call-note message, or a photo) into the "Quote a job" form.

Rules first, always, at no cost: factory shorthand such as "3ply 12*10*6 120gsm 16bf 1 clr 5000pc" or
"3 ply ka box 12x10x6 inch 5000 pcs chahiye". AI (llm.chat_json) only when the factory asks (`ai: true`) and required
fields are still empty, on the text with phone numbers and emails masked. Photos go through vision.read / clean and
fill only what the text left empty; a size comes from a photo only when numbers are printed in it.

FIELDS (exactly the names the test form sends to POST /api/makers/<id>/test, maker.js testFields()):
  material        corrugated | carton | rigid
  design          catalogue code: 0427 mailer, 0201 RSC, TUCK, 0713 crash-lock, 0200 HSC, 0203 FOL, 0320 lid & base,
                  0422 tray, 0503 sleeve, 0509 drawer, 0462 pizza, CAKE, MITHAI, PILLOW, 0217 handle, R-LID, R-BOOK,
                  R-DRAW, R-NECK
  inner_dims      [L, W, H] inside size in mm (inches / cm converted; an outside size has the wall taken off)
  ply             3 | 5 | 7 | 9
  flute           E | B | C | A | F | BC | EB ...
  strength        the factory's grade nearest the board's GSM/BF (only with a rate card and a GSM or BF in the lead)
  board_colour    kraft | white
  kraft_shade     natural | golden ("golden kraft", "GY", "yellow kraft" / "natural", "NS", "brown"; corrugated kraft)
  backing         card | flute (mono carton; flute = litho-lam)
  carton_board    gd2 | wb | fbb | sbs | kraft | art
  carton_gsm      200-500 (a mono carton's board)
  greyboard_mm    rigid board thickness
  wrap            art | kraft | texture | velvet (rigid)
  closure         magnet | ribbon (rigid)
  print_method    none | flexo | offset | digital | screen
  print_colours   0-6
  print_sides     outside | both
  coverage        logo | partial | full
  finish          none | matte_lam | gloss_lam | varnish
  extras          [spot_uv, foil, emboss, deboss, metallic_ink, raised_uv, ...] (pricing.EXTRAS)
  insert          partition | divider | foam | epe | eva ...
  features        [window, handle_holes, tear_strip, vents]
  items_per_box   1-48
  quantity        10-1,000,000 (the smallest when the lead lists several)
  quantity_breaks the other quantities listed ("1000/2000/5000" -> quantity 1000, breaks [2000, 5000])
  design_status   new | repeat
  pincode / city  where to deliver ("deliver to 560058", "dispatch to Pune")
  pantone         true when an exact brand colour is asked for
  inside_colour   white ("white inside"; corrugated)
  needed_in_days  0-365 ("in 10 days", "urgent" = 7)
  sample          plain | printed
One key is NOT a test-form field yet (strip it before POST .../test; it maps to an inline grade later):
  board           paper per layer as the rate card names a grade: {top_gsm, top_bf, medium_gsm, medium_bf, inner_gsm,
                  inner_bf, middle_gsm?, middle_bf?}; only the numbers the lead gave.

read(text) -> (fields, notes, size) is pure (no rate card, no network). read_lead(H, mid, body) is the route.
"""
import json
import re

import designs
import spec

MAX_TEXT = 2000
MAX_IMAGES = 3
MAX_IMAGE_BYTES = 8 * 1024 * 1024
REQUIRED = ("material", "design", "inner_dims", "quantity", "print_method")
REQUIRED_BY = {"corrugated": ("ply",)}

# ---------------------------------------------------------------- masking

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<![\d/.])(?:\+?91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?![\d/])"       # mobiles, +91 / 0 prefix
                   r"|(?<![\d/.])0\d{2,4}[\s-]\d{3,4}[\s-]?\d{3,4}(?![\d/])")                       # landlines 022-2345 6789


def mask(text):
    """(text with phone numbers and emails replaced, True if anything was masked)."""
    t, n1 = EMAIL.subn("[email]", text or "")
    t, n2 = PHONE.subn("[phone]", t)
    return t, bool(n1 or n2)


# ---------------------------------------------------------------- vocabulary

N = r"(\d+(?:\.\d+)?)"
UNIT = r"(mm|cm|inches|inch|in(?![a-z])|\"|'')"
LEN_MM = {"mm": 1, "cm": 10, "in": 25.4, "inch": 25.4, "inches": 25.4, '"': 25.4, "''": 25.4}
WORDNUM = {"one": 1, "single": 1, "ek": 1, "two": 2, "do": 2, "double": 2, "three": 3, "teen": 3, "four": 4,
           "char": 4, "chaar": 4, "five": 5, "paanch": 5, "six": 6, "seven": 7, "nine": 9}
QWORD = (r"(?:pcs|pc|pieces?|pis|pces|nos|no\.s|numbers|nag|units?|boxes|box|qty|piece|pkt)(?![a-z])")
MULT = {"k": 1000, "thousand": 1000, "hazar": 1000, "hazaar": 1000, "hajar": 1000, "hazaar": 1000,
        "lakh": 100000, "lakhs": 100000, "lac": 100000, "lacs": 100000, "l": 100000}
MULT_RX = r"(k|thousand|hazaa?r|hajar|lakhs?|lacs?|l(?=\s*" + QWORD + r"))"
OUTER_RX = re.compile(r"\b(outer|outside|external|od|o\.d|o/d|bahar|bahari|overall)\b")
INNER_RX = re.compile(r"\b(inner|inside|internal|id|i\.d|i/d|andar|andar\s*ka)\b")
PRICE_BEFORE = re.compile(r"(₹|rs\.?|inr|@|rate|price|budget|target)\s*[:\-]?\s*$")

# box names -> (design, material hint); the first match in this order wins
BOX_NAMES = [
    (r"\bpizza\b", "0462", None),
    (r"\bcake\s*box", "CAKE", None),
    (r"\b(mithai|sweet)\s*box", "MITHAI", None),
    (r"\bpillow\b", "PILLOW", "carton"),
    (r"\b(crash[\s-]*lock|lock[\s-]*bottom|auto[\s-]*(lock|bottom)|snap[\s-]*lock)\b", "CRASH", None),
    (r"\b(reverse|straight)?\s*tuck\b|\bmono[\s-]*cartons?\b|\bmonocartons?\b", "TUCK", "carton"),
    (r"\b(mailer|e-?com(merce)?\s*box|courier\s*box|roll[\s-]*end|die[\s-]*cut\s*box)\b", "0427", "corrugated"),
    (r"\b(rsc|regular\s*slotted|shipping\s*(box|carton)|shipper|master\s*cartons?|outer\s*cartons?|brown\s*box(es)?"
     r"|corrugated\s*(box(es)?|cartons?)|carton\s*box(es)?|export\s*cartons?)\b", "0201", "corrugated"),
    (r"\b(hsc|half\s*slotted|open[\s-]*top)\b", "0200", "corrugated"),
    (r"\b(fol|full[\s-]*overlap)\b", "0203", "corrugated"),
    (r"\b(telescop\w*|top[\s-]*(and|&|n)?[\s-]*bottom|lid[\s-]*(and|&|n)[\s-]*base)\b", "LIDBASE", None),
    (r"\b(drawer|sliding|slider)\b", "DRAWER", None),
    (r"\bsleeve\b", "0503", None),
    (r"\btray\b", "0422", None),
    (r"\bhandle\s*box\b", "0217", "corrugated"),
]
RIGID_RX = re.compile(r"\b(rigid|magnetic|magnet|grey\s*board|gray\s*board|greyboard|kappa\s*board|hamper|"
                      r"book\s*(style\s*)?box|shoulder|neck\s*box)\b")
CARTON_RX = re.compile(r"\b(mono[\s-]*cartons?|monocartons?|duplex|fbb|sbs|art\s*card|ivory|tuck|white\s*back|"
                       r"grey\s*back)\b")
CORR_RX = re.compile(r"\b(\d\s*-?\s*(ply|plai|play|layer)|corrugat\w*|flute|bf|mailer|rsc|shipping|shipper|master\s*carton|"
                     r"brown\s*box|kraft\s*box|e-?com\w*\s*box|courier\s*box)\b")
UV_PRINT_RX = re.compile(r"\buv\s*(print\w*|printer)\b(?!\s*(coat|varnish))")
# print methods in factory words, priced as the nearest one we model, each with a note for the factory to check
OTHER_PRINT = (
    (r"\bpre[\s-]*print\w*", "flexo", "Pre-print read as flexo (priced as post-print). Confirm."),
    (r"\b(roto)?gravure\b|\broto\b", "offset", "Gravure read as offset. Gravure suits very large runs."),
    (r"\bsilk[\s-]*screen\w*", "screen", ""),
    (r"\binkjet\b|\bink[\s-]jet\b|\bindigo\b", "digital", "Inkjet / Indigo read as digital."),
    (UV_PRINT_RX.pattern, "digital", "UV print read as digital (UV flatbed), not a UV coating."),
)
PRINT_NOTE_ONLY = ((r"\bpad\s*print\w*", "Pad printing is for plastic or metal items: not priced here."),
                   (r"\bletter[\s-]*press\b", "Letterpress isn't used for boxes now: not priced here."))
GOLDEN_RX = re.compile(r"\b(golden\s*(yellow|kraft|shade|colou?r|brown|paper)|gy(\s*(kraft|shade|paper))?|"
                       r"kraft\s*golden|yellow\s*kraft|light\s*kraft)\b")       # not "golden sample"
NATURAL_RX = re.compile(r"\b(ns|natural|brown\s*kraft|natural\s*(shade|brown|kraft))\b")
LITHO_RX = re.compile(r"\b(litho[\s-]*lam\w*|litho|offset\s*(print(ed|ing)?\s*)?on\s*(corrugated|flute|e[\s-]*flute))\b")
FLUTES = ("E", "B", "C", "A", "F", "BC", "EB", "BE", "AC", "AB", "BB", "CC", "EE")
WALL_BY_PLY = {3: "B", 5: "BC", 7: "BBC", 9: "BBC"}


def _f(x):
    return float(x)


def _round(x):
    return round(float(x), 6)          # UNITS_MATRIX U2: a size is never rounded before it is priced (was 0.1 mm)


def _qty(num, mult):
    v = float(num) * (MULT.get(mult, 1) if mult else 1)
    return int(round(v))


class _Lead:
    """One pass over a lead. `t` is the working text: each rule removes what it read so later rules don't re-read it."""

    def __init__(self, text):
        t = " " + (text or "").lower() + " "
        for a, b in (("×", "x"), ("✕", "x"), ("✖", "x"), ("”", '"'), ("“", '"'), ("″", '"'), ("’", "'"),
                     ("‘", "'"), ("–", "-"), ("—", "-"), (" ", " ")):
            t = t.replace(a, b)
        # 2,000 / 1,00,000 -> 2000 / 100000 (not GSM lists: those use slashes)
        t = re.sub(r"(?<![\d.])\d{1,3}(?:,\d{2})*,\d{3}(?![\d,])(?!\s*(gsm|bf))", lambda m: m.group(0).replace(",", ""), t)
        self.raw = t
        self.t = t
        self.f = {}
        self.notes = []
        self.size = None

    def cut(self, m):
        self.t = self.t[:m.start()] + " " * (m.end() - m.start()) + self.t[m.end():]

    def has(self, rx):
        return re.search(rx, self.raw) is not None

    # ------------------------------------------------------------ size
    def sizes(self):
        sep = r"\s*(?:x|\*|by|into|बाय)\s*"
        lab = r"\s*\(?\s*[lwhbd]?\s*\)?\s*"
        pats = [
            re.compile(r"(?:l|len|length)\s*[:=\-]?\s*" + N + r"\s*" + UNIT + r"?[\s,x*]*(?:w|b|wid|width|breadth)\s*[:=\-]?\s*"
                       + N + r"\s*" + UNIT + r"?[\s,x*]*(?:h|d|ht|height|depth)\s*[:=\-]?\s*" + N + r"\s*" + UNIT + r"?"),
            re.compile(N + r"\s*" + UNIT + r"?" + lab + sep + N + r"\s*" + UNIT + r"?" + lab + sep + N + r"\s*" + UNIT + r"?"
                       + r"(?:\s*\(?\s*[lwhbd]\s*\)?(?![a-z]))?"),
        ]
        found = []
        for rx in pats:
            for m in rx.finditer(self.t):
                g = m.groups()
                nums, units = [_f(g[0]), _f(g[2]), _f(g[4])], [u for u in (g[1], g[3], g[5]) if u]
                if units and units[-1] == "in" and re.match(r"\s+(a|an|the|one|each|stock)\b", self.t[m.end():]):
                    units = units[:-1]
                found.append((m, nums, units))
            if found:
                break
        if not found:
            return
        if len(found) > 1:
            self.notes.append("The lead has more than one size; read the first. Check it.")
        m, nums, units = found[0]
        after = self.t[m.end():m.end() + 14]
        unit = units[-1] if units else None
        if not unit:
            u = re.match(r"\s*[(\-]?\s*(mm|cm|inches|inch|in(?![a-z])|\")", after)
            unit = u.group(1) if u else None
        if not unit:                                  # "size in inch: ...", "inch me" (a unit word not after a number)
            u = re.search(r"(?<![\d.\s])\s*\b(mm|cm|inches|inch|millimet\w*|centimet\w*)\b", self.raw)
            u = u or re.search(r"(?:^|[^\d.\s])\s+(mm|cm|inches|inch)\b", self.raw)
            if u:
                w = u.group(1)
                unit = "mm" if w.startswith("milli") else "cm" if w.startswith("centi") else w
        win = self.raw[max(0, m.start() - 40):m.end() + 25]
        outer = bool(OUTER_RX.search(win)) or (not INNER_RX.search(win) and bool(OUTER_RX.search(self.raw))
                                               and not INNER_RX.search(self.raw))
        self.cut(m)
        self.size = {"nums": nums, "unit": unit, "side": "outer" if outer else "inner", "text": m.group(0).strip()}

    def finish_size(self):
        """Units and outer -> inner, once the material and board are known."""
        s = self.size
        if not s:
            return
        nums, unit = s["nums"], s["unit"]
        if not unit:
            mat = self.f.get("material")
            if max(nums) > 40:
                unit = "mm" if max(nums) >= 100 else "cm"
            else:
                unit = "cm" if mat in ("carton", "rigid") else "in"
            s["unit"], s["assumed_unit"] = unit, True
            self.notes.append(f"No unit on the size: read {s['text']} as {'inches' if unit == 'in' else unit}.")
        mm = [_round(x * LEN_MM[unit]) for x in nums]
        if s["side"] == "outer":
            wall = self._wall()
            s["outer_mm"] = mm
            mm = [_round(x - 2 * wall) for x in mm]
            self.notes.append(f"Outside size {'×'.join(f'{x:g}' for x in s['outer_mm'])} mm: inside taken as "
                              f"{'×'.join(f'{x:g}' for x in mm)} mm ({wall:g} mm wall).")
        try:
            self.f["inner_dims"] = spec.clean("inner_dims", mm)
        except ValueError:
            self.notes.append(f"The size {s['text']} is outside 5–1500 mm; not used.")
        s["unit"] = "in" if unit in ("inch", "inches", '"', "''") else unit
        if s["side"] != "outer" and s["unit"] in spec.UNIT_MM and "inner_dims" in self.f:
            self.f["inner_dims_typed"] = {"values": [float(x) for x in nums], "unit": s["unit"]}     # U3: shown back as typed

    def _wall(self):
        import dieline
        mat = self.f.get("material")
        if mat == "rigid":
            return float(self.f.get("greyboard_mm") or 2.0) + 0.3
        if mat == "carton" and self.f.get("backing") != "flute":
            return 0.5
        fl = self.f.get("flute") or WALL_BY_PLY.get(self.f.get("ply") or 3, "B")
        return float(dieline.CALIPER.get(fl, 3.0))

    # ------------------------------------------------------------ board
    def board(self):
        def nums(s):
            return [int(x) for x in re.split(r"\s*/\s*", s.strip())]
        gsm = []
        for rx in (r"(\d{2,3}(?:\s*/\s*\d{2,3}){0,4})\s*-?\s*g(?:sm|ms|m)\b", r"\bgsm\s*[:\-]?\s*(\d{2,3}(?:\s*/\s*\d{2,3}){0,4})\b"):
            m = re.search(rx, self.t)
            if m:
                gsm = nums(m.group(1))
                self.cut(m)
                break
        bf = []
        for rx in (r"(\d{2}(?:\s*/\s*\d{2}){0,4})\s*-?\s*bf\b", r"\bbf\s*[:\-]?\s*(\d{2}(?:\s*/\s*\d{2}){0,4})\b"):
            m = re.search(rx, self.t)
            if m:
                bf = [x for x in nums(m.group(1)) if 10 <= x <= 45]
                self.cut(m)
                break
        m = re.search(r"\b([3579])\s*-?\s*(?:ply|plies|plys|plai|play|layers?)\b|\b(three|five|seven)\s*-?\s*ply\b", self.t)
        if m:
            self.f["ply"] = int(m.group(1)) if m.group(1) else {"three": 3, "five": 5, "seven": 7}[m.group(2)]
            self.cut(m)
        m = re.search(r"\b(micro|narrow)\s*-?\s*flute\b", self.t)
        if m:
            self.f["flute"] = "E" if m.group(1) == "micro" else "B"
            self.cut(m)
        else:
            m = re.search(r"\b([abcef]{1,2}|[abcef]\s*/\s*[abcef])\s*-?\s*flutes?\b|\bflutes?\s*[:\-]?\s*([abcef]{1,2}|[abcef]\s*/\s*[abcef])\b"
                          r"|(?<![\w/])([abce]\s*/\s*[abce])(?![\w/])", self.t)
            if m:
                fl = re.sub(r"[\s/]", "", next(g for g in m.groups() if g)).upper()
                if fl in FLUTES:
                    self.f["flute"] = fl
                    self.cut(m)
        if gsm and (self.has(r"duplex|fbb|sbs|mono|art\s*card|ivory|white\s*back|grey\s*back|tuck")
                    or (len(gsm) == 1 and gsm[0] >= 230 and "ply" not in self.f and not bf)):
            if 200 <= gsm[0] <= 500:
                self.f["carton_gsm"] = gsm[0]
            return
        layers = {}
        if len(gsm) == 1:
            layers.update(top_gsm=gsm[0], medium_gsm=gsm[0], inner_gsm=gsm[0])
        elif len(gsm) == 2:
            layers.update(top_gsm=gsm[0], medium_gsm=gsm[1], inner_gsm=gsm[0])
        elif len(gsm) == 3:
            layers.update(top_gsm=gsm[0], medium_gsm=gsm[1], inner_gsm=gsm[2])
        elif len(gsm) >= 4:
            layers.update(top_gsm=gsm[0], medium_gsm=gsm[1], middle_gsm=gsm[2], inner_gsm=gsm[-1])
            if "ply" not in self.f and len(gsm) in (5, 7):
                self.f["ply"] = len(gsm)
            if len(gsm) >= 5 and gsm[3] != gsm[1]:
                self.notes.append("The two flute papers differ; the first was used for both.")
        if len(gsm) == 3 and "ply" not in self.f:
            self.f["ply"] = 3
        if len(bf) == 1:
            layers.update(top_bf=bf[0], medium_bf=bf[0], inner_bf=bf[0])
        elif len(bf) == 2:
            layers.update(top_bf=bf[0], medium_bf=bf[1], inner_bf=bf[0])
        elif len(bf) == 3:
            layers.update(top_bf=bf[0], medium_bf=bf[1], inner_bf=bf[2])
        elif len(bf) >= 4:
            layers.update(top_bf=bf[0], medium_bf=bf[1], middle_bf=bf[2], inner_bf=bf[-1])
        if (len(gsm) >= 4 or len(bf) >= 4) and self.f.get("ply", 5) == 3:
            layers.pop("middle_gsm", None), layers.pop("middle_bf", None)
        if layers:
            self.f["board"] = layers

    # ------------------------------------------------------------ material and box
    def material(self):
        design, hint = None, None
        for rx, code, mat in BOX_NAMES:
            if re.search(rx, self.raw):
                design, hint = code, mat
                break
        rigid = RIGID_RX.search(self.raw) and not re.search(r"\b(rigid|stiff)\s*(corrugated|carton)", self.raw)
        corr = CORR_RX.search(self.raw) or "ply" in self.f or "flute" in self.f or "board" in self.f
        if rigid and not ("ply" in self.f or "board" in self.f):
            mat = "rigid"
        elif LITHO_RX.search(self.raw) or ("offset" in self.raw and ("ply" in self.f or "flute" in self.f)):
            mat = "carton"
            self.f["backing"] = "flute"
            self.notes.append("Offset print on corrugated board: read as a litho-laminated box (mono carton on flute).")
        elif corr:
            mat = "corrugated"
        elif "carton_gsm" in self.f or CARTON_RX.search(self.raw):
            mat = "carton"
        else:
            mat = hint
        if design == "CRASH":
            design = "0713" if mat == "carton" else "0711"
        elif design == "LIDBASE":
            design = "R-LID" if mat == "rigid" else "0320"
        elif design == "DRAWER":
            design = "R-DRAW" if mat == "rigid" else "0509"
        if mat == "rigid":
            if re.search(r"\b(magnetic|magnet|book)\b", self.raw):
                design = "R-BOOK"
                self.f["closure"] = "magnet"
            elif re.search(r"\b(shoulder|neck)\b", self.raw):
                design = "R-NECK"
            elif design not in ("R-LID", "R-DRAW"):
                design = "R-LID"
                if not re.search(r"\b(lid|base|top)\b", self.raw):
                    self.notes.append("Rigid box: read as lid and base. Change it if it's a book or drawer box.")
            if re.search(r"\bribbon\b", self.raw) and "closure" not in self.f:
                self.f["closure"] = "ribbon"
        if not mat and design:
            mat = "carton" if design in ("TUCK", "0713", "PILLOW") else "corrugated"
        if mat == "carton" and "backing" not in self.f:
            self.f["backing"] = "card"
        if design == "TUCK" and mat == "corrugated":
            pass                                           # an E-flute tuck box: the design is made on flute too
        if mat:
            self.f["material"] = mat
        if design and designs.get(design):
            self.f["design"] = design
        if mat == "carton" and self.f.get("backing") == "card":
            for rx, k in ((r"\bfbb\b|\bivory\b", "fbb"), (r"art\s*card|\bc[12]s\b", "art"), (r"\bsbs\b", "sbs"), (r"white\s*back", "wb"),
                          (r"grey\s*back|gray\s*back", "gd2"), (r"\bkraft\s*(board|card)\b", "kraft")):
                if re.search(rx, self.raw):
                    self.f["carton_board"] = k
                    break
            else:
                if "duplex" in self.raw:
                    self.f["carton_board"] = "gd2"
                    self.notes.append("Duplex: read as grey-back. Pick white-back if the lead means it.")
        if mat == "rigid":
            m = re.search(r"(\d(?:\.\d)?)\s*mm\s*(?:thick\s*)?(?:grey|gray|kappa|board|greyboard)", self.t)
            if m:
                try:
                    self.f["greyboard_mm"] = spec.clean("greyboard_mm", m.group(1))
                    self.cut(m)
                except ValueError:
                    pass
            for rx, k in ((r"\bvelvet\b", "velvet"), (r"\btextur\w*", "texture"), (r"\bart\s*paper\b", "art"),
                          (r"\bkraft\s*paper\b", "kraft")):
                if re.search(rx, self.raw):
                    self.f["wrap"] = k
                    break
        if mat == "corrugated":
            if GOLDEN_RX.search(self.raw):                 # golden-yellow kraft (GY): a shade of kraft board
                self.f.update(board_colour="kraft", kraft_shade="golden")
            elif re.search(r"\b(natural|brown|kraft|nature)\b", self.raw) or NATURAL_RX.search(self.raw):
                self.f["board_colour"] = "kraft"
                if NATURAL_RX.search(self.raw):
                    self.f["kraft_shade"] = "natural"
            elif re.search(r"\bwhite\b", self.raw):
                self.f["board_colour"] = "white"

    # ------------------------------------------------------------ print and finish
    def printing(self):
        t = self.t
        m = re.search(r"\b(\d)\s*\+\s*(\d)\s*(?:clr|clrs|col|cols|colou?rs?|colors?|c(?![a-z])|rang)?", t)
        cols, both = None, False
        if m and re.search(r"clr|col|colou?r|rang|print|\dc", t[max(0, m.start() - 14):m.end() + 14]):
            cols, both = max(int(m.group(1)), int(m.group(2))), int(m.group(2)) > 0
            self.cut(m)
        if cols is None:
            m = re.search(r"\b(\d|one|single|two|three|four|five|six|ek|do|teen|char|chaar)\s*-?\s*(?:clr|clrs|col|cols|colou?rs?|colors?|"
                          r"c(?![a-z])|rang|kalar)\b", self.t)
            if m:
                v = m.group(1)
                cols = int(v) if v.isdigit() else WORDNUM.get(v)
                self.cut(m)
        if cols is None:                                 # "orange print", "red and black printing"
            names = r"(red|blue|black|green|orange|yellow|pink|purple|maroon|navy|golden|gold|silver|brown|violet)"
            m = re.search(r"\b" + names + r"(?:\s*(?:,|and|&|\+|aur)\s*" + names + r")*\s*(?:colou?r\s*)?print(?:ing|ed)?\b",
                          self.raw)
            if m:
                cols = len(re.findall(names, m.group(0)))
        if cols is None and re.search(r"\b(multi[\s-]*colou?r|full[\s-]*colou?r|cmyk|4[\s-]*colou?r\s*process|photo\s*print)\b", self.raw):
            cols = 4
        none = re.search(r"\b(plain|no\s*print(ing)?|without\s*print(ing)?|un-?printed|bina\s*print(ing)?|"
                         r"print(ing)?\s*(nahi|nahin|not\s*required|nil))\b", self.raw)
        method = None
        for rx, k in ((r"\bflexo\w*", "flexo"), (r"\boffset\b|\blitho", "offset"), (r"\bdigital\b", "digital"),
                      (r"\bscreen\b", "screen")):
            if re.search(rx, self.raw):
                method = k
                break
        if method is None:                               # trade words for methods we price as the nearest one
            for rx, k, note in OTHER_PRINT:
                if re.search(rx, self.raw):
                    method = k
                    if note:
                        self.notes.append(note)
                    break
        for rx, note in PRINT_NOTE_ONLY:                  # methods we don't price: a note, nothing set
            if re.search(rx, self.raw):
                self.notes.append(note)
        mat = self.f.get("material")
        if none and not cols and not method:
            self.f["print_method"], self.f["print_colours"] = "none", 0
            return
        if cols is not None and not 1 <= cols <= 6:
            cols = None
        if cols is not None or method:
            if not method:
                method = "offset" if mat in ("carton", "rigid") else "flexo"
            self.f["print_method"] = method
            if cols is not None:
                self.f["print_colours"] = cols
        elif re.search(r"\b(printed|printing|print|logo)\b", self.raw) and mat:
            self.f["print_method"] = "offset" if mat in ("carton", "rigid") else "flexo"
            self.notes.append("Printed, colours not given.")
        if both or re.search(r"\b(both\s*sides?|inside\s*(and|&)\s*outside|inside\s*print(ing)?|dono\s*(side|taraf)|"
                             r"double\s*side[d]?|2\s*sides?)\b", self.raw):
            self.f["print_sides"] = "both"
        if re.search(r"\b(full\s*print|all\s*over|full\s*coverage|full\s*bleed|pura\s*print)\b", self.raw):
            self.f["coverage"] = "full"
        elif re.search(r"\blogo\b", self.raw) and self.f.get("print_method") not in (None, "none"):
            self.f["coverage"] = "logo"

    def finishes(self):
        r = self.raw
        if re.search(r"\bmatt?e?\s*(lam\w*|finish)?\b(?!\s*paper)", r) and re.search(r"\bmatt?e?\b", r):
            self.f["finish"] = "matte_lam"
        elif re.search(r"\bgloss(y)?\b", r):
            self.f["finish"] = "gloss_lam"
        elif re.search(r"\b(lamination|laminated|lam|bopp)\b", r) and not LITHO_RX.search(r):
            self.f["finish"] = "gloss_lam"
            self.notes.append("Lamination, matte or gloss not said: read as gloss.")
        elif re.search(r"\b(varnish|aqueous|(?<!spot\s)(?<!raised\s)uv(\s*coat\w*)?)\b", r) and \
                not re.search(r"\b(spot|raised)\s*uv\b", r) and not UV_PRINT_RX.search(r):   # "UV print" is digital
            self.f["finish"] = "varnish"
        ex = []
        for rx, k in ((r"\bspot\s*uv\b", "spot_uv"), (r"\braised\s*uv\b", "raised_uv"), (r"\bcold\s*foil\b", "cold_foil"),
                      (r"(?<!cold\s)\b(gold|silver|hot)?\s*foil\w*\b", "foil"), (r"\bemboss\w*", "emboss"),
                      (r"\bdeboss\w*", "deboss"), (r"\bmetallic\s*ink\b", "metallic_ink")):
            if re.search(rx, r) and k not in ex:
                if k == "foil" and "cold_foil" in ex:
                    continue
                ex.append(k)
        if ex:
            self.f["extras"] = ex

    # ------------------------------------------------------------ delivery, colour match, timeline (run before quantity)
    def order_terms(self):
        r = self.raw
        pin = re.search(r"(?<![\d.])[1-9]\d{5}(?!\d|\.\d)(?!\s*(?:" + QWORD + r"|k\b|gsm|mm|pcs))", r)
        if pin and re.search(r"pin\s*(code)?|deliver\w*|dispatch|ship\w*|\bto\b|\bat\b", r[max(0, pin.start() - 25):pin.start()]):
            self.f["pincode"] = pin.group(0)
        else:
            m = re.search(r"\b(?:deliver\w*|dispatch|ship\w*|send)\s*(?:to|at|in)\s+([a-z][a-z ]{2,24}?)(?=[\s,.;]|$)", r)
            if m:
                for k, city in spec.CITIES.items():
                    if re.search(r"\b" + k + r"\b", m.group(1)):
                        self.f["city"] = city
                        break
        if re.search(r"\bpantone\b|\bpms\b|exact\s*(brand\s*)?colou?r|colou?r\s*match", r):
            self.f["pantone"] = True
        if re.search(r"\b(white\s*inside|inside\s*white|andar\s*(se\s*)?safed|white\s*(liner|from\s*inside))\b", r):
            self.f["inside_colour"] = "white"
        d = re.search(r"\b(?:in|within|by|need\w*\s*in)\s+(\d{1,3})\s*(day|days|din|week|weeks|hafte?)\b", r)
        if d:
            self.f["needed_in_days"] = int(d.group(1)) * (7 if d.group(2).startswith(("week", "haft")) else 1)
        elif re.search(r"\b(urgent|asap|immediately|jaldi)\b", r):
            self.f["needed_in_days"] = 7
        if re.search(r"\bprinted\s*sample\b", r):
            self.f["sample"] = "printed"
        elif re.search(r"\b(plain\s*)?sample\b(?!\s*(?:order|piece\s*size))", r) and "golden sample" not in r:
            self.f["sample"] = "plain"

    # ------------------------------------------------------------ inside, cut-outs, order
    def extras(self):
        r = self.raw
        feats = []
        for rx, k in ((r"\bwindow\b", "window"), (r"\b(handle|hand)\s*holes?\b|\bhandle\s*cut", "handle_holes"),
                      (r"\btear\s*(strip|tape|open)|\bzipper\b", "tear_strip"), (r"\b(air\s*holes?|vents?|ventilation)\b", "vents")):
            if re.search(rx, r):
                feats.append(k)
        if feats:
            self.f["features"] = feats
        for rx, k in ((r"\bpartitions?\b", "partition"), (r"\bdividers?\b", "divider"), (r"\bepe\b", "epe"),
                      (r"\beva\b", "eva"), (r"\bfoam\b", "foam"), (r"\bhoneycomb\b", "honeycomb"),
                      (r"\b(moulded|molded)\s*pulp\b", "pulp")):
            if re.search(rx, r):
                self.f["insert"] = k
                break
        m = re.search(r"\b(\d{1,2})\s*(?:pcs|pc|bottles?|jars?|units?|nos|items?|pieces?)\s*(?:per|in\s*(?:one|each|a|1)|/)\s*box\b"
                      r"|\bek\s*box\s*(?:me|mein)\s*(\d{1,2})\b", self.t)
        if m:
            v = int(m.group(1) or m.group(2))
            if 1 <= v <= 48:
                self.f["items_per_box"] = v
                self.cut(m)
        if re.search(r"\b(repeat|re-?order|same\s*(as\s*)?(last|before|previous|old)|same\s*design|purana\s*design)\b", r):
            self.f["design_status"] = "repeat"
        elif re.search(r"\bnew\s*design\b|\bnaya\s*design\b", r):
            self.f["design_status"] = "new"

    def quantity(self):
        for rx in (r"\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b",                         # dates
                   r"(?<![\d.])[1-9]\d{5}(?![\d.])(?!\s*(?:" + QWORD + r"|k\b))"):        # pincodes
            for m in list(re.finditer(rx, self.t)):
                self.cut(m)
        t = self.t
        one = r"(\d+(?:\.\d+)?)\s*" + MULT_RX + r"?"
        lst = one + r"(?:\s*(?:/|,|&|\band\b|\bor\b|\bse\b|-|\s)\s*" + one + r"){1,4}"
        noun = r"(?:boxes|box|cartons?|mailers?|pcs|pieces|nos)\b"
        skip_word = r"(?!(?:ply|plai|play|layers?|gsm|bf|inch|inches|in|mm|cm|clr|colou?rs?|colors?|x|by|into)\b)"

        def parse_list(s):
            return [_qty(m.group(1), m.group(2)) for m in re.finditer(one, s)]

        def priced(m):
            return PRICE_BEFORE.search(t[max(0, m.start() - 12):m.start()])

        passes = [
            (r"(?:qty|quantity|qnty|requirement|req|moq)\s*(?:of|is|:|-|=)?\s*(" + lst + r"|" + one + r")", False),
            (r"(?<![\d.\w])(" + lst + r")\s*" + QWORD, False),
            (r"(?<![\d.\w])(" + one + r")\s*" + QWORD, False),
            (r"(?<![\d.\w])(" + one + r")\s+" + skip_word + r"(?:[a-z]+\s+){1,2}" + noun, False),   # 500 corrugated boxes
            (r"(?<![\d.\w])(" + lst + r")(?![\d.]|\s*(?:gsm|bf|mm|cm|in|ply|x|\*))", True),
            (r"(?<![\d.\w])(\d+(?:\.\d+)?)\s*(k|lakhs?|lacs?|hazaa?r|hajar|thousand)\b", False),
            (r"(?<![\d.\w])(\d{3,5})(?![\d.]|\s*(?:gsm|bf|mm|cm|in|ply|x|\*|%|days?|din))", False),
        ]
        hits = []
        for i, (rx, need_big) in enumerate(passes):
            for m in re.finditer(rx, t):
                if priced(m):
                    continue
                vals = [_qty(m.group(1), m.group(2))] if i == 5 else parse_list(m.group(1))
                if need_big and not (min(vals) >= 100 and max(vals) >= 500):
                    continue
                hits.append((m, vals))
            if hits:
                if i == len(passes) - 1:
                    if len(hits) > 1:                    # several bare numbers: don't guess
                        return
                    self.notes.append(f"Read {hits[0][1][0]:,} as the quantity.")
                break
        if not hits:
            return
        m, vals = hits[0]
        vals = sorted({v for v in vals if 10 <= v <= 1_000_000})
        if not vals:
            return
        self.cut(m)
        self.f["quantity"] = vals[0]
        if len(vals) > 1:
            self.f["quantity_breaks"] = vals[1:5]


def read(text):
    """Rules only. (fields, notes, size) for a lead's text; size: {nums, unit, side, text, outer_mm?} or None."""
    L = _Lead(text)
    L.sizes()
    L.board()
    L.material()
    L.printing()
    L.finishes()
    L.extras()
    L.order_terms()
    L.quantity()
    L.finish_size()
    f = {}
    for k, v in L.f.items():                       # every value as the test form would send it
        if k in ("board", "inner_dims_typed"):     # (the size as typed: Quote a job shows it back exactly, UNITS_MATRIX U3)
            f[k] = v
            continue
        try:
            c = spec.clean(k, v)
        except (ValueError, TypeError):
            c = None
        if c is not None and c != []:
            f[k] = c
    return f, L.notes, L.size


def missing(fields):
    req = list(REQUIRED) + list(REQUIRED_BY.get(fields.get("material"), ()))
    return [k for k in req if fields.get(k) in (None, "", [])]


# ---------------------------------------------------------------- fit to the factory

def nearest_grade(rc, board, ply=3):
    """(grade key, label) of the factory's grade nearest these papers (GSM, then BF), or (None, None)."""
    import pricing
    best = None
    for k in pricing.grades_offered(rc):
        g = pricing.grade_at(rc["materials"]["grades"].get(k) or {}, ply)    # 5-ply's own papers at 5-ply
        d = 0.0
        for side in ("top", "medium", "inner"):
            if board.get(side + "_gsm") is not None and g.get(side + "_gsm") is not None:
                d += abs(float(board[side + "_gsm"]) - float(g[side + "_gsm"]))
            if board.get(side + "_bf") is not None and g.get(side + "_bf") is not None:
                d += 5 * abs(float(board[side + "_bf"]) - float(g[side + "_bf"]))
        if best is None or d < best[0]:
            best = (d, k)
    if not best:
        return None, None
    return best[1], pricing.grade_label(rc, best[1], ply)


def fit(fields, rc):
    """Notes and small mappings against this factory's rate card: the nearest board grade, box types and designs it
    makes. Never changes what the lead said, only adds strength and warns."""
    import pricing
    notes = []
    rc = pricing.full_rate_card(rc)
    mat = fields.get("material")
    offered = pricing.materials_offered(rc)
    if mat and mat not in offered:
        notes.append(f"You don't list {spec.ENUMS['material'][mat].lower()} boxes under Factory & capability.")
    d = fields.get("design")
    if d and d not in pricing.maker_designs(rc):
        notes.append(f"{d} · {designs.get(d)['name']} isn't in your designs list; pick the closest you make.")
    if fields.get("board") and mat in ("corrugated", "carton") and fields.get("backing") != "card":
        k, label = nearest_grade(rc, fields["board"], fields.get("ply") or 3)
        if k:
            fields["strength"] = k
            notes.append(f"Board priced on your nearest grade: {spec.ENUMS['strength'].get(k, k)} ({label}).")
    return notes


# ---------------------------------------------------------------- AI fallback and photos

AI_KEYS = {
    "material": "corrugated | carton (mono carton, duplex, FBB) | rigid (greyboard, magnetic)",
    "design": "one code: 0427 mailer, 0201 shipping box (RSC), TUCK tuck-end carton, 0713 crash-lock carton, "
              "0200 open top, 0203 full overlap, 0320 lid and base, 0422 tray, 0503 sleeve, 0509 drawer, 0462 pizza, "
              "R-LID rigid lid-base, R-BOOK rigid magnetic, R-DRAW rigid drawer",
    "inner_dims": "[L, W, H] inside size in millimetres (convert inches x25.4, cm x10)",
    "quantity": "integer number of boxes (the smallest if several)",
    "print_method": "none | flexo | offset | digital | screen",
    "ply": "3 | 5 | 7",
    "print_colours": "0-6",
    "flute": "E | B | C | BC",
    "finish": "none | matte_lam | gloss_lam | varnish",
    "board_colour": "kraft | white",
    "pincode": "6-digit delivery pincode, only if written",
    "pantone": "true if an exact brand colour / Pantone is asked for",
    "inside_colour": "brown | white (white inside the box)",
    "needed_in_days": "days until needed, integer (urgent = 7)",
    "sample": "none | plain | printed",
}
AI_OPTIONAL = ("pincode", "pantone", "inside_colour", "needed_in_days", "sample")     # asked only when missing keys are


def ai_prompt(keys):
    return ("You read a packaging enquiry sent to an Indian box factory (WhatsApp, IndiaMART, call notes; English, "
            "Hindi or Hinglish). Return JSON {\"fields\": {...}} with only these keys, each null unless the message "
            "states it or makes it plain:\n" + "\n".join(f"- {k}: {AI_KEYS[k]}" for k in keys) +
            "\nNever guess a size or quantity that is not written. No prices.")


def _clean_ai(k, v):
    if v is None or v == "" or k not in AI_KEYS:
        return None
    if k == "design":
        d = designs.get(str(v).strip().upper()) or designs.get(str(v).strip())
        return d["code"] if d else None
    try:
        return spec.clean(k, v)
    except (ValueError, TypeError):
        return None


def photo_fields(imgs, rc=None):
    """vision.clean images -> (form fields, notes). Look from the photo; a size only from printed numbers."""
    import vision
    out, notes = {}, []
    made = []
    if rc:
        import pricing
        made = pricing.maker_designs(rc)
    for im in imgs or []:
        box = im.get("box")
        if box:
            if made:
                box = vision.rigid_box(box, made)
            cands = box.get("cands") or ([box["design"]] if box.get("design") else [])
            pick = next((c for c in cands if c in made), cands[0] if cands else None)
            if pick and "design" not in out:
                out["design"] = pick
            for k in ("material", "backing", "finish", "board_colour", "closure"):    # (kraft shade: words only)
                if box.get(k) and k not in out:
                    out[k] = box[k]
            look = box.get("print_look")
            if look and "print_method" not in out:
                if look == "none":
                    out.update(print_method="none", print_colours=0)
                else:
                    out["coverage"] = "full" if look == "full" else "logo"
                    out["print_colours"] = 4 if look == "full" else 1
            for nm in box.get("not_made") or []:
                notes.append(f"The photo shows {nm}.")
        rd = im.get("read") or {}
        dims = vision._dims_mm(rd.get("text") or "")
        if dims and "inner_dims" not in out:
            out["inner_dims"] = dims
            notes.append("Size from numbers printed in the photo. Check if it's the inside or outside size.")
    if out.get("design") and "material" not in out:
        d = designs.get(out["design"])
        out["material"] = "rigid" if out["design"].startswith("R-") else \
            "carton" if d and d.get("family") == "product" else "corrugated"
    if "coverage" in out and "print_method" not in out:
        out["print_method"] = "offset" if out.get("material") in ("carton", "rigid") else "flexo"
    clean = {}
    for k, v in out.items():
        try:
            c = spec.clean(k, v)
        except (ValueError, TypeError):
            c = None
        if c is not None:
            clean[k] = c
    return clean, notes


def _images(body, H):
    imgs = body.get("images") or []
    if not isinstance(imgs, list):
        raise H.ApiError(400, "images must be a list")
    if len(imgs) > MAX_IMAGES:
        raise H.ApiError(400, f"At most {MAX_IMAGES} photos")
    out = []
    for im in imgs:
        url = im.get("data_url") if isinstance(im, dict) else None
        if not isinstance(url, str) or not re.match(r"data:image/(png|jpeg|jpg|webp);base64,", url):
            raise H.ApiError(400, "Photos must be PNG, JPEG or WebP")
        if len(url) > MAX_IMAGE_BYTES * 4 // 3 + 64:
            raise H.ApiError(400, "A photo is larger than 8 MB")
        out.append({"data_url": url, **({"video": True} if im.get("video") else {})})   # a video's 4-frame collage: the reader is told
    return out


def read_lead(H, mid, body):
    """POST /api/makers/<id>/leads/read {text?, images?, ai?} ->
    {fields, read, ai, missing, notes, masked, cost_inr, capped, size}."""
    import budget
    row = H.get_maker(mid)
    if not isinstance(body, dict):
        raise H.ApiError(400, "Send text or photos")
    text = body.get("text") or ""
    if not isinstance(text, str):
        raise H.ApiError(400, "text must be a string")
    images = _images(body, H)
    if not text.strip() and not images:
        raise H.ApiError(400, "Paste the lead's message or add a photo")
    notes = []
    if len(text) > MAX_TEXT:
        text = text[:MAX_TEXT]
        notes.append(f"Only the first {MAX_TEXT:,} characters were read.")
    masked_text, had_contact = mask(text)
    fields, n, size = read(masked_text)
    notes += n
    read_keys = [k for k in fields]
    ai_keys, cost, capped, masked = [], 0.0, False, False
    rc = H.pricing.full_rate_card(row["data"])

    with budget.maker_scope(mid):
        if images:
            if not H.llm.key():
                notes.append("Photos need our AI, which is off here.")
            elif budget.check(photo=True):
                capped = True
            else:
                if len(images) > 2:
                    notes.append("Read the first 2 photos.")
                import vision
                r = vision.read(images[:2], masked_text, H)
                masked = masked or had_contact
                cost += float((r.get("usage") or {}).get("inr") or 0)
                if r.get("ok"):
                    pf, pn = photo_fields(r["images"], rc)
                    for k, v in pf.items():
                        if k not in fields:
                            fields[k] = v
                            ai_keys.append(k)
                    notes += pn
                elif r.get("why") == "cap":
                    capped = True
                else:
                    notes.append("Couldn't read the photo. Fill the form from it.")
        want = missing(fields)
        if want:                                                  # the AI is called only for gaps in the required keys;
            want += [k for k in AI_OPTIONAL if k not in fields]   # then it may fill these order terms too
        if body.get("ai") and want and text.strip():
            if not H.llm.key():
                notes.append("AI is off here; rules read what they could.")
            elif budget.check():
                capped = True
            else:
                masked = masked or had_contact
                try:
                    H.llm.LAST.clear()
                    out = H.llm.chat_json([{"role": "system", "content": ai_prompt(want)},
                                           {"role": "user", "content": masked_text}], max_tokens=300, temperature=0)
                    raw, model = out if isinstance(out, tuple) else (out, None)
                    cost += H.llm.cost_inr(model or H.llm.model(), (H.llm.LAST or {}).get("usage"))
                    got = (raw or {}).get("fields") if isinstance((raw or {}).get("fields"), dict) else (raw or {})
                    for k in want:
                        v = _clean_ai(k, got.get(k))
                        if v is not None:
                            fields[k] = v
                            ai_keys.append(k)
                except H.llm.LLMError as e:
                    if str(e).startswith("ai_cap"):
                        capped = True
                    else:
                        notes.append("AI couldn't read it just now; rules read what they could.")
    if capped:
        notes.append("Today's AI reads for your factory are used up. Rules still read the text.")
    notes += fit(fields, rc)
    if "strength" in fields and "strength" not in read_keys and "strength" not in ai_keys:
        read_keys.append("strength")
    return {"fields": fields, "read": read_keys, "ai": ai_keys, "missing": missing(fields), "notes": notes,
            "masked": masked, "cost_inr": round(cost, 4), "capped": capped, "size": size}

"""The "Describe it" fallback of the visual brand flow: one contract for every level.

POST  /api/briefs/<id>/ask   {level, focus?, text<=500, images?<=2}
      The brand can change anything from any level: the server rebuilds what every level offers (only what the
      factory makes; the current level's options count as "on screen"), reads the brand's words with the LLM (or with
      rules when there is no key or the LLM fails), and then, by confidence:
        one match >= 0.8  -> applied with source "chat" (the response carries `before`; POST /api/asks/<n>/undo)
        0.4 to 0.8        -> "Closest we have" suggestions (top 3)
        otherwise         -> unmet: appended to brief.unmet and sent to the factory as a note
      The AI never prices: prices only ever come from pricing.quote, and a reply mentioning money is replaced.
POST  /api/asks/<n>/undo     put back the fields an ask changed
GET   /api/asks              every ask (console "Asked for, not shown"), grouped by tag
GET   /api/makers/<id>/asks  one factory's inbox of asks
PATCH /api/asks/<n>          {status: reviewed|added|declined, resolution}

Every ask is logged in the `asks` table (db.py). Loaded by server.py; never imports server.
"""
import base64
import json
import re
import time

import level_look
import vision

try:                                   # Agent B's board ladder, when present
    import level_board
except Exception:                      # pragma: no cover
    level_board = None

LEVELS = ("L1", "L2", "L3", "L4")
LEVEL_NAME = {"L1": "Box family", "L2": "Design", "L3": "Material & size", "L4": "Look & order", "review": "Review"}
LEVEL_FIELDS = {
    "L1": ["family"],
    "L2": ["design", "family", "style", "usage", "shape", "weight_band", "items_per_box", "fragility", "category"],
    "L3": ["inner_dims", "product_dims", "ply", "flute", "strength", "board_colour", "stacking",
           "greyboard_mm", "wrap", "closure"],
    "L4": ["print_look", "print_colours", "print_sides", "coverage", "finish", "extras", "features", "insert",
           "quantity", "design_status", "needed_in_days", "pincode", "city", "artwork", "sample", "order_frequency"],
}
FIELD_LEVEL = {}
for _lvl in LEVELS:
    for _f in LEVEL_FIELDS[_lvl]:
        FIELD_LEVEL.setdefault(_f, _lvl)
ALL_FIELDS = set(FIELD_LEVEL)
NAV = [  # (pattern, level) for "take me there" words; checked in order
    (re.compile(r"\b(start (over|again)|other (box )?(famil\w*|types?)|all box types|different (kind|type) of box)\b"), "L1"),
    (re.compile(r"\b(show|see|browse|other|different|more|explore|compare)\b[\w ]{0,30}\b(designs?|boxes|box|options|styles|shapes|mailers|cartons|trays|sleeves)\b"), "L2"),
    (re.compile(r"\b(change|edit|show|see)\b[\w ]{0,20}\b(material|board|gsm|ply|flute|size)\b"), "L3"),
    (re.compile(r"\b(change|edit|show|see)\b[\w ]{0,20}\b(print|finish|look|quantity|extras?)\b"), "L4"),
    (re.compile(r"\b(review|summary|send (it|to)|place (the )?order|checkout|get (the )?quote)\b"), "review"),
]
BACK = re.compile(r"\b(go back|back to|previous step|take me back|undo that step)\b")
TOGGLES = {"features", "extras"}
SAID_COVERS = {"print_method": ("print_method", "print_look"), "material": ("material", "design", "family", "style"),
               "ply": ("ply", "strength"), "flute": ("flute",), "finish": ("finish",), "extras": ("extras",),
               "carton_board": ("carton_board",), "features": ("features",)}
SAY_FIELDS = {"material", "ply", "flute", "print_method", "finish", "extras", "carton_board", "features"}   # pricing.not_made
DESIGN_FIELDS = {"design", "family", "style"}
APPLY_AT, SUGGEST_AT = 0.8, 0.4
MIN_GAP = 2.0                          # seconds between asks on one brief
MAX_TEXT, MAX_IMAGES = 500, 2
LLM_TOKENS, LLM_TIMEOUT = 300, 20
_last = {}

FAMILY_STYLES = {"mailer": ["mailer"], "product": ["tuck_end", "crash_lock"], "shipping": ["rsc", "hsc", "fol"],
                 "lidbase": ["telescope"], "sleeve": ["sleeve"], "tray": ["tray"]}
FAMILY_ALIASES = {
    "mailer": ["mailer", "e-commerce box", "ecommerce box", "subscription box", "pizza box", "self locking",
               "unboxing", "courier box", "d2c box"],
    "product": ["product box", "retail box", "carton", "product carton", "mono carton", "tuck end", "folding carton",
                "cosmetic box"],
    "shipping": ["shipping box", "shipping", "shipper", "shipping carton", "master carton", "rsc", "corrugated box",
                 "brown box", "outer box", "slotted"],
    "lidbase": ["lid and base", "lid & base", "two piece", "telescope", "shoe box", "hamper box", "gift box with lid",
                "top and bottom", "lid"],
    "sleeve": ["sleeve", "drawer", "slide", "sliding", "matchbox", "pull out", "slide out"],
    "tray": ["tray", "display", "counter display", "open tray", "shelf ready"],
}
DESIGN_ALIASES = {
    "0427": ["mailer", "roll end tuck top", "rett", "e-commerce mailer", "pizza style mailer", "self locking mailer"],
    "0462": ["pizza box", "pizza"], "0747": ["pizza style", "pre glued mailer"],
    "0509": ["drawer", "drawer box", "matchbox", "slide out", "pull out drawer"],
    "0503": ["sleeve", "slip sleeve", "belly band", "band"],
    "0320": ["telescope", "lid and base", "two piece"], "0300": ["lid and base", "lid & base"],
    "0306": ["shoe box", "shoebox"], "0201": ["rsc", "regular slotted", "standard carton", "master carton"],
    "0203": ["fol", "full overlap"], "0200": ["hsc", "open top", "half slotted"],
    "TUCK": ["tuck end", "reverse tuck", "straight tuck", "mono carton", "product box"],
    "0713": ["crash lock", "auto bottom", "lock bottom", "crash bottom"], "0711": ["auto bottom shipper"],
    "0217": ["handle box", "carry box", "handle"], "0222": ["handle box", "tall carry box"],
    "0730": ["hexagon", "hex box"], "0476": ["octagon"], "0717": ["bottle carrier", "wine carrier"],
    "0715": ["bottle shipper", "wine shipper"], "0885": ["peel and seal", "tear strip mailer", "returnable"],
    "0887": ["self seal", "peel and seal shipper"], "0422": ["tray", "locking tray"],
    "0802": ["counter display", "display tray"], "0818": ["shelf ready", "srp", "retail ready"],
    "0310": ["tube", "cylinder", "round box"], "0240": ["hang tab", "hanger", "euro slot", "peg hook"],
}
STYLE_ALIASES = {"mailer": ["mailer", "pizza box", "e-commerce box"], "rsc": ["rsc", "shipping box", "carton"],
                 "tuck_end": ["tuck end", "product box"], "crash_lock": ["crash lock", "auto bottom"],
                 "hsc": ["open top", "hsc"], "fol": ["full overlap", "fol"], "telescope": ["lid and base", "telescope"],
                 "tray": ["tray"], "sleeve": ["sleeve", "drawer"]}
L3_ALIASES = {
    "ply:3": ["3 ply", "three ply", "single wall"], "ply:5": ["5 ply", "five ply", "double wall"],
    "ply:7": ["7 ply", "seven ply", "triple wall"], "ply:9": ["9 ply", "nine ply", "quad wall"],
    "strength:standard": ["standard board", "normal"], "strength:medium": ["medium strength"],
    "strength:heavy": ["heavy duty", "heavy board", "sturdy"], "strength:extra_heavy": ["extra heavy", "extra strong"],
    "board_colour:kraft": ["kraft", "brown", "natural", "eco"], "board_colour:white": ["white", "white top", "bleached"],
    "kraft_shade:natural": ["natural kraft", "natural brown", "brown kraft", "ns kraft", "dark kraft"],   # shown only where
    "kraft_shade:golden": ["golden kraft", "golden", "golden yellow", "gy kraft", "light kraft", "yellow kraft"],   # stocked
    "kraft_shade:black": ["black kraft", "black box", "black corrugated", "black"],                                   # 20 Dec (K1)
    "kraft_shade:coloured": ["coloured kraft", "colored kraft", "red kraft", "blue kraft", "colour kraft", "coloured box"],
}
# made of: brand words → material + backing (founder, 6 Dec: Corrugated · Mono carton · Rigid; litho-lam is a mono
# carton on flute). "laminated" alone stays the film finish.
# rigid (RIGID_SPEC §4): words that always mean a rigid box, and ones that do only at a factory that makes them
# ("book box", "hamper box" are products elsewhere: books, gift hampers)
RIGID_WORDS = ["rigid", "rigid box", "rigid boxes", "kappa box", "greyboard", "grey board box", "chipboard box",
               "hard box", "magnetic box", "magnetic gift box", "magnet box", "set-up box", "setup box", "luxury box",
               "rigid drawer box", "rigid book box", "rigid hamper box", "shoulder neck box", "shoulder box"]
RIGID_WORDS_MAKER = ["book box", "hamper box", "drawer box rigid", "premium gift box"]
RIGID_ROW_ALIASES = {
    "wrap:art": ["printed wrap", "art paper", "printed paper"], "wrap:kraft": ["kraft", "kraft paper", "brown", "eco"],
    "wrap:texture": ["textured", "texture paper", "textured paper", "linen", "premium paper"],
    "wrap:velvet": ["velvet", "soft touch", "fabric wrap"],
    "closure:magnet": ["magnet", "magnetic", "magnetic closure", "magnetic flap"],
    "closure:ribbon": ["ribbon", "ribbon pull", "ribbon tie", "bow"], "closure:none": ["no closure", "no magnet"],
    "insert:eva": ["eva", "eva foam", "eva insert", "eva foam insert", "cut out foam insert"],
    "insert:foam": ["foam", "sponge", "foam insert", "cushion insert"],
    "insert:paperboard": ["paperboard insert", "card insert", "holder"], "insert:satin": ["satin", "satin lining"],
    "insert:none": ["no insert", "empty"],
    "greyboard_mm:1.5": ["1.5 mm", "thin board"], "greyboard_mm:2.0": ["2 mm"], "greyboard_mm:2.5": ["2.5 mm"],
    "greyboard_mm:3.0": ["3 mm", "thick board"],
}
MATERIAL_OPTS = [
    ("material:carton_card", "Mono carton", {"material": "carton", "backing": "card"}, "card",
     ["mono carton", "monocarton", "mono cartons", "duplex box", "duplex carton", "folding carton", "paperboard box",
      "card box", "card only"]),
    ("material:carton_flute", "Mono carton on flute", {"material": "carton", "backing": "flute"}, "litholam",
     ["laminated box", "printed e-flute", "printed e flute", "litho", "litho lam", "litholam", "litho-lam",
      "micro flute", "microflute", "on flute"]),
    ("material:corrugated", "Corrugated", {"material": "corrugated"}, "corrugated",
     ["corrugated", "corrugated box", "corrugated board"]),
    ("material:rigid", "Rigid box", {"material": "rigid"}, "rigid", RIGID_WORDS + RIGID_WORDS_MAKER),
]
STRONGER = re.compile(r"\b(strong(er)?|sturd(y|ier)|tough(er)?|more robust|robust|thicker|sturdier|"
                      r"won'?t (crush|bend|collapse)|doesn'?t (crush|bend)|crush|more strength)\b")
WEAKER = re.compile(r"\b(lighter|thinner|less strong|cheaper board|weaker|lightweight)\b")
ECO = re.compile(r"\b(eco|sustainab\w*|green|natural|plastic[- ]free|biodegradable|compostable)\b")
UNSUPPORTED = [("water resistant", re.compile(r"water ?(proof|resistant)|moisture|humid|wax(ed)? coat")),
               ("recycled content", re.compile(r"\brecycled\b|\bvirgin\b|fsc")),
               ("magnetic closure", re.compile(r"\bmagnet")), ("ribbon", re.compile(r"\bribbon")),
               ("embossing", re.compile(r"\bembos|\bdebos")), ("food grade", re.compile(r"food[- ]?(grade|safe)")),
               ("tissue paper", re.compile(r"\btissue")), ("custom shape", re.compile(r"custom shape|odd shape")),
               ("rigid box", re.compile(r"\brigid\b|\bgreyboard|\bchipboard")),
               ("soft touch", re.compile(r"soft[- ]?touch|velvet"))]
STOP = set("""a an the and or with without of for to in on at by is are be it its this that these those my our we i you
your me us please want need needs would like love looking look something some can could should may might also just
really very make made get give have has had do does want wanted kind sort type thing things one ones box boxes
which what how any more than as from into it's im i'm let lets so but not no yes ok okay""".split())
WEAK = set("print printed printing colour color finish board side design look style size option change make "
           "show want use instead".split())
MONEY = re.compile(r"₹|\brs\.?\s*\d|\binr\s*\d|\d\s*(rupees|rs\b|/-)|\bper box\b.*\d|\bprice\b.*\d", re.I)


def _stem(w):
    if len(w) > 4 and re.search(r"(x|ch|sh)es$", w):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss") and not w[-2].isdigit():
        return w[:-1]
    return w


def _norm(t):
    words = re.sub(r"[^a-z0-9.]+", " ", (t or "").lower().replace("&", " and ")).split()
    return " " + " ".join(_stem(w) for w in words) + " "


def _has(t, phrase):
    p = _norm(phrase).strip()
    return bool(p) and (" " + p + " ") in t


def _tokens(t):
    return [w for w in _norm(t).split() if len(w) >= 3 and w not in STOP and w + "s" not in STOP]


def tag_of(text):
    w = [x for x in re.sub(r"[^a-z0-9 ]+", " ", (text or "").lower()).split() if x not in STOP]
    return " ".join(w[:3]) or (text or "").strip().lower()[:30]


# ---------------------------------------------------------------- what each level shows (server-side)

def _styles(b, H):
    st = b.get("maker_styles")
    if st is None and b.get("maker_id"):
        rc = H.rate_card(b)
        st = H.pricing.styles_ready(rc) if rc else None
    return st


def _makeable_designs(b, H):
    st = _styles(b, H)
    rigid = "rigid" in _routes(b, H)
    out, no = [], []
    for d in H.designs.DESIGNS.values():
        if d.get("family") not in H.designs.FAMILIES:
            continue
        if H.designs.rigid_only(d):                  # rigid designs: only where the factory makes rigid boxes; elsewhere
            if rigid:                                # they stay unseen (the rigid ask keeps its own reply)
                out.append(d)
            continue
        (out if st is None or d["base"] in st else no).append(d)
    return out, no


def _routes(b, H):
    """Engine routes of the factory in scope (the brief's copy, else its rate card); none without a factory."""
    r = b.get("maker_routes")
    if r is None and b.get("maker_id"):
        rc = H.rate_card(b)
        r = H.pricing.routes_offered(rc) if rc else None
    return r or []


def _route_now(b, H):
    """The engine route the brief prices on now (rigid, card ...), None before a box is chosen."""
    try:
        eff, _ = H.spec.effective(b)
        if not eff.get("style") and not eff.get("design"):
            return None
        return H.pricing.norm_spec(H.spec.pricing_spec(eff), H.rate_card(b) if b.get("maker_id") else None)["route"]
    except Exception:
        return None


def _design_aliases(d):
    al = [d["code"], d["name"]] + list(d.get("aliases") or []) + DESIGN_ALIASES.get(d["code"], [])
    if d.get("opening") == "drawer":                 # closure/opening go to the LLM as fields; only this one is a name
        al.append("drawer")
    return list(dict.fromkeys(a for a in al if a))


def shown_for(level, b, H):
    """(shown, not_offered, on_screen ids) for a level, rebuilt from the factory's rate card."""
    eff, _ = H.spec.effective(b)
    name = b.get("maker_name") or "This factory"
    shown, no, screen = [], [], set()
    if level == "L1":
        ok, gone = _makeable_designs(b, H)
        fams = {d["family"] for d in ok}
        st = _styles(b, H)
        if not H.designs.DESIGNS:
            fams = {f for f, ss in FAMILY_STYLES.items() if st is None or set(ss) & set(st)}
        for k, f in H.designs.FAMILIES.items():
            o = {"id": f"family:{k}", "label": f["label"], "aliases": FAMILY_ALIASES.get(k, []) + [f["for"]],
                 "field": "family", "set": {"family": k}, "group": "family"}
            if k in fams:
                shown.append(o)
            else:
                no.append({**o, "why": f"{name} doesn't make these"})
        screen = {o["id"] for o in shown}
    elif level == "L2":
        ok, gone = _makeable_designs(b, H)
        fam = eff.get("family")
        if H.designs.DESIGNS:
            for d in ok:
                o = {"id": f"design:{d['code']}", "label": d["name"], "aliases": _design_aliases(d), "field": "design",
                     "set": {"design": d["code"]}, "group": d["family"], "code": d["code"],
                     "closure": d.get("closure"), "opening": d.get("opening")}
                shown.append(o)
                if d["family"] == fam or not fam:
                    screen.add(o["id"])
            for d in gone:
                no.append({"id": f"design:{d['code']}", "label": d["name"], "aliases": _design_aliases(d),
                           "field": "design", "why": f"{name} doesn't make this design", "code": d["code"]})
        else:
            st = _styles(b, H) or list(H.spec.ENUMS["style"])
            for s in st:
                code = H.designs.BASE_CODE.get(s)
                o = {"id": f"style:{s}", "label": H.spec.ENUMS["style"][s], "field": "style", "set": {"style": s},
                     "aliases": STYLE_ALIASES.get(s, []) + ([code] if code else []), "code": code, "group": "style"}
                shown.append(o)
                screen.add(o["id"])
        for k, lab in H.spec.ENUMS["usage"].items():
            shown.append({"id": f"filter:usage={k}", "label": lab, "aliases": [k], "field": "usage",
                          "set": {"usage": k}, "group": "filter"})
        for k, lab in H.spec.ENUMS["shape"].items():
            shown.append({"id": f"filter:shape={k}", "label": lab + " products", "aliases": [], "field": "shape",
                          "set": {"shape": k}, "group": "filter"})
    elif level == "L3":
        shown, no = _board_shown(b, H, eff, name)
        screen = {o["id"] for o in shown}
    elif level == "L4":
        try:
            groups, not_offered, _P = level_look.look_groups(b, H)
        except H.ApiError:
            groups, not_offered = [], []
        for g in groups:
            for o in g["options"]:
                shown.append({"id": o["id"], "label": o["label"], "aliases": o.get("aliases") or [],
                              "field": g["key"], "set": o["set"], "value": o["value"], "group": g["key"],
                              "on": o.get("on", o.get("current"))})
        no = [{**x, "field": x["id"].split(":")[0]} for x in not_offered]
        screen = {o["id"] for o in shown}
    return shown, no, screen


def _board_shown(b, H, eff, name):
    shown, no = [], []
    if level_board is not None and b.get("maker_id"):
        try:
            v = level_board.board_view(b, H)
            for c in v.get("ladder") or []:
                shown.append({"id": f"board:{c['id']}", "field": "board", "group": "ladder",
                              "label": f"{c['ply']}-ply {H.pricing.wall_name(c['ply'], c['flute'])} board" + (f", {c['grade']}" if c.get("grade") else ""),
                              "set": {"ply": c["ply"], "flute": c["flute"], "strength": c["strength"]},
                              "aliases": [f"{c['ply']} ply", c.get("grade") or "", c.get("label") or ""], "rank": c["metrics"]["holds_kg"],
                              "current": c.get("current")})
            for row in (v.get("rigid") or {}).get("rows") or []:      # a rigid box: board, wrap, closure, insert
                for c in row["options"]:
                    i = f"{row['key']}:{c['value']:.1f}" if row["key"] == "greyboard_mm" else f"{row['key']}:{c['value']}"
                    shown.append({"id": i, "label": f"{c['label']} {row['label'].lower()}" if row["key"] == "greyboard_mm"
                                  else f"{c['label']} {row['label'].lower()}", "field": row["key"], "set": c["set"],
                                  "group": row["key"], "aliases": RIGID_ROW_ALIASES.get(i, []),
                                  "current": c.get("current")})
            for c in v.get("colour") or []:
                sh = c.get("shade")                    # kraft split by shade where the factory stocks more than natural
                shown.append({"id": f"board_colour:{c['value']}" + (f":{sh}" if sh else ""), "label": c["label"],
                              "field": "board_colour", "set": c.get("set") or {"board_colour": c["value"]}, "group": "colour",
                              "aliases": L3_ALIASES.get(f"kraft_shade:{sh}", []) if sh in H.pricing.SHADE_FACES else
                              L3_ALIASES.get(f"board_colour:{c['value']}", []) + L3_ALIASES.get(f"kraft_shade:{sh}", [])})
            ft = v.get("finetune") or {}
            for key, field in (("plies", "ply"), ("flutes", "flute"), ("grades", "strength")):
                for c in ft.get(key) or []:
                    shown.append({"id": f"{field}:{c['value']}", "label": c["label"], "field": field, "set": c["set"],
                                  "group": field, "aliases": L3_ALIASES.get(f"{field}:{c['value']}", [])})
        except Exception:
            shown = []
    if not shown:                       # fallback: the factory's plies, grades and colours
        rc = H.rate_card(b)
        cap = rc["capability"] if rc else {"plies": [3, 5, 7, 9], "flutes": list(H.spec.ENUMS["flute"])}
        for p in (3, 5, 7, 9):
            o = {"id": f"ply:{p}", "label": f"{p}-ply", "field": "ply", "set": {"ply": p}, "group": "ply",
                 "aliases": L3_ALIASES[f"ply:{p}"]}
            (shown if p in cap["plies"] else no).append(o if p in cap["plies"] else
                                                        {**o, "why": f"{name} doesn't make {p}-ply board"})
        for g, lab in H.spec.ENUMS["strength"].items():
            shown.append({"id": f"strength:{g}", "label": lab, "field": "strength", "set": {"strength": g},
                          "group": "strength", "aliases": L3_ALIASES.get(f"strength:{g}", [])})
        for c, lab in H.spec.ENUMS["board_colour"].items():
            shown.append({"id": f"board_colour:{c}", "label": lab, "field": "board_colour",
                          "set": {"board_colour": c}, "group": "colour", "aliases": L3_ALIASES[f"board_colour:{c}"]})
    if b.get("maker_id"):                          # made of: offered routes for this design, the rest declined
        try:
            rc = H.rate_card(b)
            d = H.designs.get(eff.get("design"))
            allowed = H.designs.materials_of(d) if d else list(H.pricing.ROUTES)   # no design yet: any
            routes = H.pricing.routes_offered(rc)
            for oid, label, sets, route, aliases in MATERIAL_OPTS:
                o = {"id": oid, "label": label, "field": "material", "set": dict(sets), "group": "material",
                     "aliases": aliases}
                if route == "rigid":                # the brief moves to the rigid twin (server.material_swap)
                    if "rigid" in routes:
                        shown.append(o)
                    else:
                        no.append({**o, "aliases": RIGID_WORDS, "why": f"{name} doesn't make rigid boxes"})
                    continue
                if route in routes and route in allowed:
                    shown.append(o)
                else:
                    why = (f"{name} doesn't make mono cartons" if route == "card" and route not in routes else
                           f"{name} doesn't laminate onto flute" if route == "litholam" and route not in routes else
                           f"Not made as {label.lower()}")
                    no.append({**o, "why": why})
        except Exception:
            pass
    ids = {o["id"] for o in shown}
    for p in (3, 5, 7, 9):
        if f"ply:{p}" not in ids and not any(o.get("set", {}).get("ply") == p for o in shown):
            if not any(x["id"] == f"ply:{p}" for x in no):
                no.append({"id": f"ply:{p}", "label": f"{p}-ply", "field": "ply", "aliases": L3_ALIASES[f"ply:{p}"],
                           "why": f"{name} doesn't make {p}-ply board for this box"})
    return shown, no


# ---------------------------------------------------------------- scoring

def _score(t, o):
    """How well the brand's words name this option: 0.95 code, 0.85 a full alias or label, else partial."""
    code = o.get("code")
    if code and re.search(r"(?<![\w.])" + re.escape(code.lower()) + r"(?![\w])", t):
        return 0.95
    # "fefco 427" / "style 427" for 0427, or "427" alone. A bare number in a sentence is a quantity: "300 shipping
    # boxes" was read as 0300 and answered "doesn't make lid-and-base boxes" (QA, 9 Dec); never "300 gsm" (8 Dec)
    if code and re.fullmatch(r"\d{4}", code) and code.startswith("0") and (
            re.search(r"(?:fefco|style|design|code|type|model|no\.?|#|the)\s*" + code[1:] + r"(?![\w.])"
                      r"(?!\s*(gsm|gm|g|kg|mm|cm|in|inch|ml|ltr|l|pcs|pieces?|box(?:es)?|units?|nos|ply|x|×)\b)", t)
            or t.strip() == code[1:]):
        return 0.9
    best = 0.0
    for a in [o["label"]] + list(o.get("aliases") or []):
        if a and len(_norm(a).strip()) >= 3 and _has(t, a):
            n = len(_norm(a).split())
            best = max(best, min(0.93, 0.85 + 0.04 * (n - 1)))     # "shipping carton" beats "carton"
    if best:
        return best
    lab = set(_tokens(o["label"])) - WEAK
    said = set(_tokens(t)) - WEAK
    if lab and said:
        hit = len(lab & said)
        if hit:
            return min(0.75, 0.45 + 0.3 * hit / len(lab))
    return 0.0


def _strength_step(eff, shown, up=True):
    """Next board up (or down) the factory's ladder, else the next strength grade, as an option id."""
    ladder = sorted([o for o in shown if o.get("group") == "ladder"], key=lambda o: o.get("rank") or 0)
    if ladder:
        cur = next((i for i, o in enumerate(ladder) if o.get("current")), None)
        if cur is None:
            cur = 0 if up else len(ladder) - 1
            return ladder[cur]["id"] if not up else (ladder[1]["id"] if len(ladder) > 1 else None)
        j = cur + (1 if up else -1)
        return ladder[j]["id"] if 0 <= j < len(ladder) else None
    grades = ["standard", "medium", "heavy", "extra_heavy"]
    g = eff.get("strength") or "standard"
    i = grades.index(g) + (1 if up else -1) if g in grades else 1
    if 0 <= i < len(grades):
        return f"strength:{grades[i]}"
    ply = int(eff.get("ply") or 3)
    nxt = {3: 5, 5: 7}.get(ply) if up else {7: 5, 5: 3}.get(ply)
    return f"ply:{nxt}" if nxt else None


def shown_all(level, b, H):
    """Every level's options (tagged with their level), the ones the factory doesn't make, and what is on screen."""
    shown, no, screen, seen = [], [], set(), set()
    order = [level] + [lv for lv in LEVELS if lv != level] if level in LEVELS else list(LEVELS)
    for lv in order:
        try:
            s, n, sc = shown_for(lv, b, H)
        except Exception:                            # one level failing must not stop the ask
            continue
        if lv == level:
            screen = sc
        for o in s:
            if o["id"] not in seen:
                seen.add(o["id"])
                shown.append({**o, "level": lv})
        for o in n:
            if o["id"] not in seen:
                seen.add(o["id"])
                no.append({**o, "level": lv})
    return shown, no, screen


def _alias_code(H, t):
    """designs.lookup with whole-word matching ('fol' must not match 'folded'): (code, exact?)."""
    for d in H.designs.DESIGNS.values():
        if d["code"][:1].isdigit() and re.search(r"(?<![\w.])" + re.escape(d["code"].lower()) + r"(?![\w])(?!\s*(ml|ltr|l|gm|g|kg|cm|mm|oz|in|inch|pcs|boxes)\b)", t) \
                and not re.search(r"(?<![\w.])" + re.escape(d["code"].lstrip("0").lower()) + r"\s*(ml|ltr|l|gm|g|kg|cm|mm|oz|in|inch)\b", t):
            return d["code"], True
    for k, code in (getattr(H.designs, "ALIASES", None) or {}).items():
        if _has(t, k) and H.designs.get(code):
            return code, len(k.split()) > 1 or k in ("rsc", "hsc", "fol", "pizza")
    return None, False


def nav_intent(t, level):
    if BACK.search(t):
        return "back"
    for rx, lv in NAV:
        if rx.search(t):
            return lv
    return None


# ---------------------------------------------------------------- "what I'm packing" (L1, or any level)

PRODUCT_KEYS = ("category", "product_dims", "items_per_box", "weight_band", "fragility", "usage", "quantity")
PRODUCT_HINT = re.compile(r"\b(pack(ing)?|we sell|i sell|for (my|our)|products?|jars?|bottles?|tubes?|pouch(es)?|tins?|"
                          r"candles?|shirts?|tees?|clothes|kurtas?|serums?|creams?|chocolates?|sweets?|cookies?|tea|"
                          r"coffee|books?|earbuds?|chargers?|soaps?|perfumes?|jewell?ery|rings?|watch(es)?|shoes?)\b")


def _best_preset(H, t, cat):
    best, score = None, 0.0
    said = set(_tokens(t)) - WEAK
    for k, p in H.spec.PRESETS.items():
        words = set(_tokens(p["label"] + " " + p["hint"].split("·")[0] + " " + p["fields"].get("product_name", "")))
        s = len(said & (words - {"box", "boxe"})) + (1.5 if cat and p["fields"].get("category") == cat else 0)
        if s > score:
            best, score = k, s
    return (best, score) if score >= 1 else (None, 0)


def product_intent(text, b, H, up):
    """The brand said what it packs: product fields (theirs), typical values (assumed), a family and a starting design."""
    t = _norm(text)
    cat = up.get("category")
    preset, score = _best_preset(H, t, cat)
    if not (cat or preset) or not (cat or PRODUCT_HINT.search(t)):
        return None
    pf = H.spec.PRESETS[preset]["fields"] if preset else {}
    mine = {k: up[k] for k in PRODUCT_KEYS if k in up}
    if not cat and pf.get("category"):
        mine["category"] = pf["category"]
    name = re.sub(r"\s+", " ", re.sub(r"\b\d[\d,]*\s*(k\b)?\s*(boxes|box|pcs|pieces|units)\b", " ", text, flags=re.I))
    name = re.sub(r"^(i|we)\s+(sell|pack|make)\s+|^(for|of|with|packing|pack)\s+|\s+(for|of|with)$", "", name.strip(" ,.-"),
                  flags=re.I).strip(" ,.-")
    if name:
        mine["product_name"] = name[:60][0].upper() + name[:60][1:]
    assume = {k: pf[k] for k in ("usage", "fragility", "weight_band", "items_per_box") if k in pf and k not in mine}
    if "product_dims" not in mine and "inner_dims" not in up:
        if pf.get("product_dims"):
            assume["product_dims"] = pf["product_dims"]
        elif pf.get("inner_dims"):
            assume["inner_dims"] = pf["inner_dims"]
        else:
            usage = mine.get("usage") or assume.get("usage") or H.spec.CAT_DEFAULTS.get(mine.get("category"), {}).get("usage")
            assume["inner_dims"] = H.spec.TYPICAL.get(usage or "courier", H.spec.TYPICAL["courier"])["inner_dims"]
    assume.setdefault("quantity", 1000) if "quantity" not in mine else None
    if "print_look" not in up:
        assume["print_look"] = "logo"               # a logo print is the common start; full colour stays one tap away
    # the box: the preset's (or the rules') style, else the best-fitting design this factory makes
    trial = json.loads(json.dumps(b))
    H.spec.set_fields(trial, assume, "preset")
    H.spec.set_fields(trial, mine, "chat")
    for k in DESIGN_FIELDS:
        (trial.get("fields") or {}).pop(k, None)
    eff, sug = H.spec.effective(trial)
    styles = _styles(b, H) or list(H.spec.ENUMS["style"])
    want = pf.get("style") or eff.get("style") or "mailer"
    st = want if want in styles else H.spec.best_style(eff.get("usage"), styles, want)
    try:
        P = level_look.Pricer(trial, H)
    except H.ApiError:
        P = None
    code = H.designs.BASE_CODE.get(st)
    cands = [code] if code and H.designs.get(code) else []
    ok, _gone = _makeable_designs(b, H)
    ranked = sorted(ok, key=lambda d: -H.designs.fit(d, eff.get("usage"), eff.get("shape"), eff.get("weight_band"),
                                                     eff.get("inner_dims"))[0])
    cands += [d["code"] for d in ranked if d["code"] not in cands][:6]
    design = next((c for c in cands if _makeable(P, {"design": c})), None)
    if not design:
        return {"mine": mine, "assume": assume, "design": None, "family": None, "eff": eff}
    d = H.designs.get(design)
    return {"mine": mine, "assume": {**assume, "design": design}, "design": design, "family": d["family"], "eff": eff}


def _product_reply(H, pi):
    eff, mine = pi["eff"], pi["mine"]
    what = mine.get("product_name") or H.spec.ENUMS["category"].get(mine.get("category"), "Your product")
    fam = H.designs.FAMILIES[pi["family"]]["label"].lower()
    bits = []
    if eff.get("fragility") == "high":
        bits.append("fragile")
    kg = H.spec.weight_kg(eff.get("weight_band"))
    if kg:
        bits.append(f"{kg:g} kg")
    return f"For {what[0].lower() + what[1:]}" if what else "Picked for your product"


# ---------------------------------------------------------------- rules engine (no key, or the LLM failed)

def rules(text, level, b, H, shown, no):
    """Same shape as the LLM contract: {matches, set, unmet, go, product}. Works across every level."""
    eff, _ = H.spec.effective(b)
    t = _norm(text)
    ids = {o["id"]: o for o in shown}
    noids = {o["id"]: o for o in no}
    matches, sets, unmet = {}, {}, []

    def match(i, c):
        matches[i] = max(matches.get(i, 0), c)

    up = {k: v for k, v in H.spec.parse_text(text).items() if not k.startswith("_")
          and k not in ("product_name", "city", "quantity_breaks")}
    if up.get("finish") == "matte_lam" and not re.search(r"\bmatt?e\b", t):
        up.pop("finish")                            # parse_text's matte rule is loose ("mat")
    if up.get("usage") == "courier" and not re.search(r"courier|e-?commerce|d2c|online|deliver|customer|amazon|flipkart", t):
        up.pop("usage")                             # "shipping carton" names a box, not how it ships
    if "product_dims" in up and (re.search(r"\b(size|box|carton|inside|make it)\b", t) or b.get("usecase")) and \
            not re.search(r"\b(product|item|jar|bottle|my \w+ is)\b", t):
        up["inner_dims"] = up.pop("product_dims")   # "change the size to 20x15x8 cm" means the box; so does a bare
        #                                             "25x18x8 cm" on Your box, which asks the box size (QA B5)
    code, exact = _alias_code(H, t)
    if code:
        up.pop("style", None)                       # the design says more than parse_text's style word
        i = f"design:{code}"
        if i in ids:
            match(i, 0.95 if exact else 0.6)
        elif i in noids:
            unmet.append({"text": noids[i]["label"], "tag": noids[i]["label"].lower(), "kind": "not_offered", "id": i})
    mk = H.db.maker_get(b.get("maker_id") or "") if b.get("maker_id") else None
    rc = H.pricing.full_rate_card(mk["data"]) if mk else None
    for k, v in up.items():
        say = H.pricing.not_made(rc, k, v, {**eff, **{x: up[x] for x in ("material", "ply") if x in up}}) \
            if rc and k in SAY_FIELDS and not (k == "material" and v == "rigid") else None   # rigid: its own path
        if say:                                     # this factory doesn't make it: say so plainly, set nothing
            unmet = [u for u in unmet if not str(u.get("id") or "").startswith(k + ":")]
            unmet.append({"text": H.spec.describe(k, v) if k in H.spec.FIELDS else str(v), "tag": f"{k} {v}"[:40].lower(),
                          "kind": "not_offered", "say": say})
            continue
        if k in TOGGLES:
            cands = [f"{k}:{x}" for x in v]
        elif k == "style":
            c = H.designs.BASE_CODE.get(v)
            cands = [f"design:{c}" if c and H.designs.get(c) else f"style:{v}"]
        else:
            cands = [f"{k}:{v}"]
        for i in cands:
            if i in ids:
                match(i, 0.9 if k != "style" else 0.7)
            elif k not in TOGGLES and any(o.get("set") == {k: v} for o in shown):
                match(next(o["id"] for o in shown if o.get("set") == {k: v}), 0.9)
            elif i in noids:
                unmet.append({"text": noids[i]["label"], "tag": noids[i]["label"].lower(), "kind": "not_offered",
                              "id": i})
            elif k in TOGGLES:
                lab = (H.spec.FEATURES.get(i.split(":", 1)[1]) or i.split(":", 1)[1].replace("_", " ")).lower()
                unmet.append({"text": lab, "tag": lab, "kind": "not_offered"})
            elif k in ALL_FIELDS and k not in TOGGLES and k not in DESIGN_FIELDS:
                sets[k] = v

    for rx, upwards in ((STRONGER, True), (WEAKER, False)):     # one step along the factory's ladder
        if rx.search(t) and not re.search(r"\b(lighter|darker) (colou?r|shade)", t):
            i = _strength_step(eff, shown, upwards)
            if i and i in ids:
                match(i, 0.85)
            elif i:
                fld, _, val = i.partition(":")
                sets[fld] = int(val) if fld == "ply" else val
            else:
                unmet.append({"text": text, "tag": "stronger board" if upwards else "lighter board", "kind": "not_offered"})
            break
    kraft_id = next((x for x in ("board_colour:kraft", "board_colour:kraft:natural") if x in ids), None)
    if ECO.search(t) and eff.get("board_colour") != "kraft" and kraft_id:
        match(kraft_id, 0.6)

    for o in shown:                                 # words against labels, aliases and codes
        s = _score(t, o)
        if s >= SUGGEST_AT:
            match(o["id"], s)
    if any(_score(t, o) >= APPLY_AT for o in shown + no if o.get("field") == "material"):
        for i in [i for i, c in matches.items() if ids[i]["field"] in DESIGN_FIELDS and c < 0.9
                  and not (i.startswith("design:R-") and matches.get("material:rigid", 0) >= APPLY_AT)]:
            matches.pop(i)                          # "mono carton" names the material, not the product carton family
    best_shown = max(matches.values(), default=0)
    for o in no:
        s = _score(t, o)
        if s >= APPLY_AT and s >= best_shown and not any(u.get("id") == o["id"] for u in unmet):
            unmet.append({"text": o["label"], "tag": o["label"].lower(), "kind": "not_offered", "id": o["id"]})
    said = {f for u in unmet if u.get("say") for f in SAID_COVERS.get(u["tag"].split(" ")[0], ())}
    if said:                                        # the plain line already says it: no second "doesn't offer"
        unmet = [u for u in unmet if u.get("say") or str(u.get("id") or "").split(":")[0] not in said]
    for name, rx in UNSUPPORTED:
        if rx.search(t) and not any(name in (u.get("tag") or "") for u in unmet):
            unmet.append({"text": text, "tag": name, "kind": "not_in_catalogue"})
    if "rigid" in _routes(b, H):                    # a factory that makes rigid boxes: rigid, magnet, ribbon are ours
        named = [i for i, c in matches.items() if c >= APPLY_AT and i.startswith("design:")]
        rigid_box = matches.get("material:rigid", 0) >= APPLY_AT or any(
            H.designs.rigid_only(H.designs.get(i[7:]) or {}) for i in named) or _route_now(b, H) == "rigid"
        if rigid_box:
            if re.search(r"\bmagnet", t) and "design:R-BOOK" in ids and all(i == "design:R-BOOK" for i in named):
                match("design:R-BOOK", 0.92)        # "magnetic" means the book box (magnets sit in its flap)
            book = "design:R-BOOK" in matches and matches["design:R-BOOK"] >= APPLY_AT or (
                not named and eff.get("design") == "R-BOOK")
            if re.search(r"\bribbon|\bbow\b", t) and not book:
                sets["closure"] = "ribbon"
            handled = {"rigid box"} | ({"magnetic closure"} if book else set()) | (
                {"ribbon"} if "closure" in sets else set())
            unmet = [u for u in unmet if u.get("tag") not in handled]

    # "candles in glass jars": what they pack, when it isn't really a change to a look or board option
    product = None
    strong_other = any(c >= APPLY_AT and ids[i]["field"] not in DESIGN_FIELDS | {"usage", "shape"}
                       for i, c in matches.items())
    if not strong_other and not any(m >= APPLY_AT and i.startswith("design:") for i, m in matches.items()):
        product = product_intent(text, b, H, up)
        if product:                                 # its fields replace the piecemeal matches of the same words
            for k in PRODUCT_KEYS:
                sets.pop(k, None)
            matches = {i: c for i, c in matches.items() if ids[i]["field"] not in DESIGN_FIELDS | {"usage", "shape"}}
    return {"matches": [{"id": i, "confidence": round(c, 2)} for i, c in sorted(matches.items(), key=lambda x: -x[1])],
            "set": sets, "unmet": unmet, "go": nav_intent(t, level), "product": product, "reply": ""}


# ---------------------------------------------------------------- LLM

SYSTEM = """You map what a brand types to options in Snaplogo's visual box studio. The brand can change anything \
from any step (family L1, design L2, material & size L3, look & order L4), or say what it is packing. You get every \
option the factory makes (`shown`, ids grouped by step; `on_screen` is the current step), the ones it does not \
(`not_offered`), the brand's current choices and its words (and maybe a photo).

Return ONLY JSON:
{"matches":[{"id":"<an id from shown or not_offered>","confidence":0.0}],
 "set":{"<field>":<value>},
 "go":"L1|L2|L3|L4|review|back|null",
 "unmet":[{"text":"what they asked for, in their words","tag":"2-3 word catalogue tag","near":"<id or null>"}],
 "reply":"one line, at most 25 words"}

Rules:
- matches: only ids in shown or not_offered. confidence >= 0.8 only when the words clearly name that one option; \
0.4-0.8 for close alternatives. A design id (design:CODE) or family id (family:KEY) for box requests.
- set: only fields listed in `fields` with values from `enums`, or numbers / sizes in mm the brand stated \
(inner_dims = the box's inside size, product_dims = the product's size, [L,W,H] mm). Product words go in \
category / product_name / fragility / weight_band / usage. Never invent values.
- go: only when they ask to see or go somewhere ("show me other designs" -> L2, "go back" -> back), else null.
- unmet: anything we do not show (magnetic closure, ribbon, emboss...). Keep their words.
- Never mention prices, rupees or costs. Never promise what the factory doesn't list. Plain English, warm, brief."""


def _llm(text, level, focus, b, H, shown, no, screen, images):
    eff, _ = H.spec.effective(b)
    f = b.get("fields") or {}
    fields = sorted(ALL_FIELDS | {"product_name"})
    enums = {k: list(H.spec.ENUMS[k]) for k in fields if k in H.spec.ENUMS}
    enums["features"] = list(H.spec.FEATURES)
    enums["extras"] = list(H.pricing.EXTRAS) if hasattr(H, "pricing") else ["spot_uv", "foil"]
    by_level = {}
    for o in shown:
        by_level.setdefault(o.get("level", level), []).append(
            {"id": o["id"], "label": o["label"], **({"aliases": o["aliases"][:4]} if o.get("aliases") else {}),
             **({k: o[k] for k in ("closure", "opening") if o.get(k)})})
    ctx = {"level": level, "level_name": LEVEL_NAME.get(level), "focus": focus, "factory": b.get("maker_name"),
           "brief": {k: {"value": eff.get(k), "source": (f.get(k) or {}).get("source", "assumed")}
                     for k in ("product_name", "category", "family", "design", "style", "inner_dims", "product_dims",
                               "quantity", "usage", "weight_band", "fragility", "ply", "flute", "strength",
                               "board_colour", "print_look", "finish", "features", "insert") if eff.get(k) is not None},
           "shown": {lv: v[:90] for lv, v in by_level.items()}, "on_screen": sorted(screen)[:60],
           "not_offered": [{"id": o["id"], "label": o["label"], "why": o.get("why")} for o in no[:60]],
           "fields": fields, "enums": enums}
    content = [{"type": "text", "text": "Context:\n" + json.dumps(ctx, ensure_ascii=False) +
                "\n\nThe brand wrote: " + json.dumps(text or "(photo only)", ensure_ascii=False)}]
    for im in images[:MAX_IMAGES]:
        content.append({"type": "image_url", "image_url": {"url": im["data_url"], "detail": "low"}})
    out, model = H.llm.chat_json([{"role": "system", "content": SYSTEM}, {"role": "user", "content": content}],
                                 max_tokens=LLM_TOKENS, timeout=LLM_TIMEOUT)
    return (out if isinstance(out, dict) else {}), model


# ---------------------------------------------------------------- guardrails and apply

def _clean_reply(r):
    r = re.sub(r"\s+", " ", str(r or "")).strip()[:220]
    return "" if MONEY.search(r) else r


def _makeable(P, updates):
    """True if the factory can make the brief with these changes (or it can't be priced yet)."""
    if P is None:
        return True
    b2 = json.loads(json.dumps(P.b))
    try:
        P.H.apply_set(b2, updates)
    except P.H.ApiError:
        return False
    eff, _ = P.H.spec.effective(b2)
    if P.H.spec.missing_for_quote(eff):
        return True
    return P.price_eff(eff) is not None


def _updates_for(o, eff):
    f = o["field"]
    if f in TOGGLES:
        cur = list(eff.get(f) or [])
        v = o.get("value") or o["id"].split(":", 1)[1]
        return {f: cur if v in cur else cur + [v]}
    return dict(o.get("set") or {})


def _level_of(o, field):
    return o.get("level") if o else FIELD_LEVEL.get(field, "L4")


def resolve(raw, level, b, H, shown, no, screen, P):
    """Guardrails on a raw result (LLM or rules): only known ids and fields, a trial price for each change, no prices."""
    eff, _ = H.spec.effective(b)
    ids = {o["id"]: o for o in shown}
    noids = {o["id"]: o for o in no}
    unmet = []
    for u in raw.get("unmet") or []:
        if isinstance(u, str):
            u = {"text": u}
        if isinstance(u, dict) and str(u.get("text") or "").strip():
            unmet.append({"text": str(u["text"]).strip()[:160], "tag": str(u.get("tag") or tag_of(u["text"]))[:40].lower(),
                          "kind": u.get("kind") if u.get("kind") in ("not_offered", "not_in_catalogue")
                          else "not_in_catalogue", **({"id": u["id"]} if u.get("id") else {}),
                          **({"say": str(u["say"])} if u.get("say") else {})})
    for u in unmet:
        if u["kind"] != "not_offered":
            hit = next((o for o in no if _score(_norm(u["tag"]), o) >= APPLY_AT), None)
            if hit:
                u.update(kind="not_offered", tag=hit["label"].lower(), id=hit["id"])
    seen_tags, uniq = set(), []
    for u in unmet:
        if u["tag"] not in seen_tags:
            seen_tags.add(u["tag"])
            uniq.append(u)
    unmet = uniq
    matches = []
    for m in raw.get("matches") or []:
        if not isinstance(m, dict):
            continue
        i = str(m.get("id") or "")
        try:
            c = max(0.0, min(1.0, float(m.get("confidence"))))
        except (TypeError, ValueError):
            continue
        if i in ids:
            matches.append((i, c))
        elif i in noids and c >= SUGGEST_AT and not any(u.get("id") == i for u in unmet):
            unmet.append({"text": noids[i]["label"], "tag": noids[i]["label"].lower(), "kind": "not_offered", "id": i})
    matches.sort(key=lambda x: -x[1])

    applied, labels, hit_ids, already, suggestions, levels = {}, [], [], [], [], []

    def take(ups, label, lvl, oid=None):
        cur = {k: v for k, v in applied.items()}
        if not _makeable(P, {**cur, **ups}):
            return False
        applied.update(ups)
        labels.append(label)
        levels.append(lvl)
        if oid:
            hit_ids.append(oid)
        return True

    by_field = {}
    for i, c in matches:
        by_field.setdefault(ids[i]["field"], []).append((i, c))
    order = sorted(by_field, key=lambda f: (f != "design", f != "family"))     # the design decides the family
    for field in order:
        lst = by_field[field]
        if field == "family" and "design" in applied:
            continue
        strong = [x for x in lst if x[1] >= APPLY_AT]
        if len(strong) > 1 and strong[0][1] - strong[1][1] >= 0.035:
            strong = strong[:1]                     # a clearly better reading wins
        if len(strong) == 1:
            o = ids[strong[0][0]]
            ups = _updates_for(o, {**eff, **applied})
            if field in TOGGLES and set(ups[field]) == set(eff.get(field) or []):
                already.append(o["label"])
                continue
            if field in ("design", "family") and all(eff.get(k) == v for k, v in ups.items()):
                already.append(o["label"])
                continue
            code = o.get("code") or ""
            label = o["label"] + (f" (FEFCO {code})" if code[:1].isdigit() else "")
            if not take(ups, label, _level_of(o, field), o["id"]):
                unmet.append({"text": o["label"], "tag": o["label"].lower(), "kind": "not_offered", "id": o["id"]})
        else:
            for i, c in lst[:3]:
                if c >= SUGGEST_AT:
                    suggestions.append({"id": i, "label": ids[i]["label"], "field": field, "confidence": round(c, 2),
                                        "set": _updates_for(ids[i], eff), "level": _level_of(ids[i], field)})
    if "family" in applied or "design" in applied:            # a new box: drop design chips that no longer fit
        suggestions = [s for s in suggestions if s["field"] not in DESIGN_FIELDS]
    if any(u.get("id") for u in unmet):            # the words named something the factory doesn't make
        suggestions = [x for x in suggestions if x["confidence"] >= 0.6]
    suggestions = sorted(suggestions, key=lambda s: -s["confidence"])[:3]
    if P is not None and P.base is not None:          # each option shows what it does to the all-in price
        for sg in suggestions:
            try:
                p = P.trial(sg["set"])[0]
            except Exception:
                p = None
            if p is not None:
                sg["delta"] = round(p - P.base, 2)

    sets = raw.get("set") if isinstance(raw.get("set"), dict) else {}
    for k, v in sets.items():
        if k not in ALL_FIELDS | {"product_name"} or k in applied:
            continue
        if k in DESIGN_FIELDS and not any(o.get("set", {}).get(k) == v for o in shown):
            continue                                # a box this factory doesn't make (QA: "Box family Rigid box")
        try:
            cv = H.spec.clean(k, v)
        except (ValueError, TypeError):
            cv = None
        if cv is None or (eff.get(k) == cv and (b.get("fields") or {}).get(k)):
            continue
        if k == "product_name":
            applied[k] = cv
            continue
        label = f"{H.spec.FIELDS.get(k, k).lower()} {H.spec.brand_describe(k, cv, b)}"      # 20 Dec (audit): sizes as typed
        if not take({k: cv}, label[0].upper() + label[1:], FIELD_LEVEL.get(k, "L4")):
            unmet.append({"text": label, "tag": label.lower()[:40], "kind": "not_offered"})

    # what they pack: product fields are theirs, the rest stays assumed, and the box is a starting design
    product = raw.get("product")
    assume = {}
    if product and product.get("design") and not ({"design", "family"} & set(applied)):
        for k, v in product["mine"].items():
            try:
                if H.spec.clean(k, v) is not None:
                    applied[k] = H.spec.clean(k, v)
            except (ValueError, TypeError):
                pass
        assume = dict(product["assume"])
        applied["family"] = product["family"]
        labels.append(_product_reply(H, product))
        levels.append("L2")

    jump = []
    for lv in dict.fromkeys(levels):
        if lv != level and lv in LEVEL_NAME:
            jump.append({"level": lv, "level_name": LEVEL_NAME[lv], "label": f"See it in {LEVEL_NAME[lv]}"})
    go = raw.get("go") if raw.get("go") in LEVELS + ("review", "back") else None
    if go == "back":
        go = {"L2": "L1", "L3": "L2", "L4": "L3", "review": "L4"}.get(level) if not ({"family", "design"} & set(applied)) \
            else "L2"
    if applied and go in ("L3", "L4", "review") and not product:
        go = None                                   # "change the size to …" is a change, not a trip
    if product and "family" in applied and assume:
        go = "L2"
    if go == level:
        go = None
    if go:
        jump = [j for j in jump if j["level"] != go and j["level"] != "L1"]
    found = [i for i in hit_ids + [s["id"] for s in suggestions] if i in screen]
    return {"applied": applied, "assume": assume, "labels": labels, "already": already, "suggestions": suggestions,
            "jump": jump[:2], "go": {"level": go, "focus": None} if go else None, "unmet": unmet,
            "found_on_screen": found, "product": bool(assume)}


def _reply(res, b, engine_reply):
    name = b.get("maker_name") or "the factory"
    if res.get("product"):
        r = res["labels"][-1]
        return r + (f" Noted for {name}: {_and([u['tag'] for u in res['unmet']])}." if res["unmet"] else "")
    if engine_reply and res["applied"] and not res["unmet"]:
        return engine_reply
    bits = []
    if res["applied"]:
        bits.append("Done: " + ", ".join(l[0].lower() + l[1:] if l[1:2].islower() else l for l in res["labels"][:3]) + ".")
    elif res["already"]:
        bits.append(f"{res['already'][0]} is already set.")
    if res["suggestions"] and not res["applied"]:
        bits.append("Closest we have: " + ", ".join(s["label"] for s in res["suggestions"]) + ".")
    says = list(dict.fromkeys(u["say"] for u in res["unmet"] if u.get("say")))
    if says:                                        # what it doesn't make, plainly (founder, 8 Dec)
        bits.append(" ".join(f"{name} {x}." for x in says))
    rest = [u for u in res["unmet"] if not u.get("say") and not _covered(u, says + list(res["labels"]))]
    if rest:
        offered = list(dict.fromkeys(_say(u["tag"]) for u in rest if u["kind"] == "not_offered"))
        new = list(dict.fromkeys(u["tag"] for u in rest if u["kind"] != "not_offered"))
        if offered:
            bits.append(f"{name} doesn't offer {_and(offered)}.")
        if new:
            bits.append(f"We don't show {_and(new)} yet. Sent to {name} as a note.")
    if not bits and res.get("go"):
        return f"Opening {LEVEL_NAME.get(res['go']['level'], res['go']['level'])}."
    if not bits and engine_reply:
        return engine_reply
    return " ".join(bits) or "Noted."


BOXY = re.compile(r"\b(box|carton|mailer|tray|sleeve|bag|pouch|tube|tin|crate)\b")


def _is_rigid(u):
    words = f"{u.get('tag') or ''} {u.get('text') or ''}".lower()      # the AI's tag may be "rigid magnetic box"
    return u.get("tag") == "rigid box" or bool(re.search(r"\brigid\b", words)) or bool(
        u.get("tag") in ("magnetic closure", "magnetic box") and re.search(r"magnet(ic)?\s+(gift\s+)?box", words))


KEY_ROWS = ("qwertyuiop", "asdfghjkl", "zxcvbnm")


def gibberish(text):
    """Keyboard mash ("asdfgh qwerty", "jjjjj"): no word in it reads as a word. Digits or a known word: not gibberish."""
    words = re.findall(r"[a-z]+", (text or "").lower())
    if not words or re.search(r"\d", text or "") or re.search(r"[^\x00-\x7f]", text or ""):
        return False                                  # numbers, or Hindi and other scripts: read normally
    def mash(w):
        return (len(w) >= 4 and (any(w[i:i + 4] in r or w[i:i + 4] in r[::-1] for r in KEY_ROWS for i in range(len(w) - 3))
                                 or re.search(r"[^aeiouy]{5,}", w) or re.fullmatch(r"(.)\1{3,}", w))) or not re.search(r"[aeiouy]", w)
    return all(mash(w) for w in words)


CHATTER = re.compile(r"(?:hi+|hey+|hello+|hii+|helo|namaste|namaskar|good\s+(?:morning|afternoon|evening)|yo|sup|ok(?:ay)?|k|"
                     r"thanks?|thank\s+you|thx|ty|test(?:ing)?|help|please|pls|yes|no|hmm+|what|why|how|who|"
                     r"how\s+are\s+you|anyone\s+there|start|go)")


def chatter(text):
    """Small talk with nothing about a box in it ("hi", "hello?", "thanks", "test"): asked back, never reported as
    something the factory doesn't make (QA, 9 Dec: "Kaveri Litho Cartons doesn't offer hi")."""
    words = [w for w in re.split(r"[\s,.!?;:'\"()-]+", (text or "").lower().strip()) if w]
    return bool(words) and len(words) <= 4 and bool(CHATTER.fullmatch(" ".join(words)))


def _not_made(unmet, b, level):
    """'Kaveri Litho Cartons doesn't make pillow boxes.' / short form for a mixed answer: 'No window here'."""
    name = b.get("maker_name") or "This factory"
    says = list(dict.fromkeys(u["say"] for u in unmet if u.get("say")))
    if says:                                        # plain words with what it does make (pricing.not_made)
        rest = [u for u in unmet if not u.get("say") and not _covered(u, says)]
        lg, sh = _not_made(rest, b, level) if rest else (None, None)
        return " ".join(f"{name} {x}." for x in says) + (" " + lg if lg else ""), \
            "Not made here: " + _and([u["text"] for u in unmet if u.get("say")]) + ("; " + sh if sh else "")
    isrigid = _is_rigid
    rigid = [u for u in unmet if isrigid(u)]
    if rigid:                                      # a factory without rigid boxes: say so, then the closest boxes
        rest = [u for u in unmet if not isrigid(u)
                and not re.search(r"magnet", f"{u.get('tag') or ''} {u.get('text') or ''}".lower())]   # part of it
        lg, sh = _not_made(rest, b, level) if rest else (None, None)
        return f"{name} doesn't make rigid boxes." + (" " + lg if lg else ""), "No rigid boxes here" + (
            "; " + sh if sh else "")
    things = []
    for u in unmet:
        t = _say((u.get("text") or "").strip(" .,!?"))
        t = t if t and len(t.split()) <= 4 else (u.get("tag") or t)
        t = re.sub(r"^(a|an|the|some)\s+", "", t)
        if t and t not in things:
            things.append(t)
    if not things:
        return None, None
    boxes = [t for t in things if BOXY.search(t)]
    other = [t for t in things if t not in boxes]
    plural = lambda t: re.sub(r"\b(box)\b(?!.*\bbox\b)", "boxes", t) if re.search(r"\bbox\b", t) else \
        re.sub(r"\bcarton\b", "cartons", t) if re.search(r"\bcarton\b", t) else (t if t.endswith("s") else t + "s")
    parts = ([f"make {_and([plural(t) for t in boxes])}"] if boxes else []) + ([f"offer {_and(other)}"] if other else [])
    long = f"{name} doesn't {' or '.join(parts)}."
    short = "No " + _and(things) + " here"
    return long, short


def _and(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _roots(t):
    return {re.sub(r"(ing|es|s)$", "", w) for w in re.findall(r"[a-z]{4,}", str(t or "").lower())} - {"make", "offer", "doesn", "they", "board"}


def _covered(u, said):
    """An unmet line whose words a plain "doesn't make" line or an applied change already says ("emboss" after
    "doesn't do emboss"; "window carton" after "Done: window")."""
    return bool(_roots(u.get("tag")) & _roots(" ".join(said)))


def _say(t):
    """Lower case for a sentence, keeping trade names as written: spot UV, SBS, FBB, C-flute, FEFCO."""
    t = str(t or "").lower()
    t = re.sub(r"\b(uv|sbs|fbb|eva|epe|gsm|fefco|cmyk|ok)\b", lambda m: m.group(1).upper(), t)
    return re.sub(r"\b([a-f]{1,3})-flute\b", lambda m: m.group(1).upper() + "-flute", t)


def _save_images(images, bid, H):
    out = []
    types = {"image/png": ("png", b"\x89PNG"), "image/jpeg": ("jpg", b"\xff\xd8"), "image/webp": ("webp", b"RIFF"),
             "image/gif": ("gif", b"GIF8")}
    if not isinstance(images or [], list):
        raise H.ApiError(400, "images must be a list")
    for im in (images or [])[:MAX_IMAGES]:
        url = str((im or {}).get("data_url") or "") if isinstance(im, dict) else ""
        m = re.match(r"data:(image/[\w.+-]+);base64,(.+)$", url, re.S)
        if not m or m.group(1) not in types:
            raise H.ApiError(400, "Photos must be PNG, JPEG, WebP or GIF")
        try:
            raw = base64.b64decode(re.sub(r"\s", "", m.group(2)), validate=True)
        except Exception:
            raise H.ApiError(400, "Photo data is not valid base64")
        ext, magic = types[m.group(1)]
        if not raw.startswith(magic) or len(raw) > 6 * 1024 * 1024:
            raise H.ApiError(400, "That photo is not a valid image under 6 MB")
        H.db.UPLOADS.mkdir(parents=True, exist_ok=True)
        name = f"{bid}-{H.db.new_id('ASK')}.{ext}"
        (H.db.UPLOADS / name).write_bytes(raw)
        one = {"url": "/uploads/" + name, "data_url": url, "name": str(im.get("name") or "")[:80]}
        v = im.get("video")
        if isinstance(v, dict):                       # 4 frames of a video, read in the browser (web/shared/util.js)
            try:
                secs = max(0, min(int(float(v.get("secs") or 0)), 36000))
            except (TypeError, ValueError):
                secs = 0
            one["video"] = {"secs": secs, "frames": 4}
        out.append(one)
    return out


MAX_KEPT_IMAGES = 12


def keep_images(b, images, kind="chat"):
    """Photos the brand sent in the chat go with the box: the spec page (/s/<token>) and its PDF show them to the
    factory (founder, 12 Dec 2026). Before, they stayed in the asks table only. Newest kept, at most 12."""
    if not images:
        return
    have = (b.setdefault("assets", {})).setdefault("images", [])
    seen = {i.get("url") for i in have if isinstance(i, dict)}
    for im in images:
        if im.get("url") and im["url"] not in seen:
            have.append({"url": im["url"], "kind": "video" if im.get("video") else kind, "name": im.get("name") or ""})
            seen.add(im["url"])
    del have[:-MAX_KEPT_IMAGES]


def _mirror_notes(b):
    """Keep the unmet asks in the brief's notes too, so the factory sees them in today's brief snapshot."""
    live = [u for u in (b.get("unmet") or []) if not u.get("undone")]
    f = b.setdefault("fields", {})
    if live:
        txt = "Asked for: " + "; ".join(dict.fromkeys(u["tag"] for u in live))
        f["notes"] = {"value": txt[:120], "source": "chat", "at": int(time.time())}
    elif (f.get("notes") or {}).get("value", "").startswith("Asked for:"):
        f.pop("notes", None)


# Not in the catalogue, but we know what comes closest (only offered when this factory can make it)
CLOSEST = [
    (re.compile(r"\bmagnet"), [{"design": "0418"}, {"design": "0426"}, {"design": "0300"}]),
    (re.compile(r"\brigid\b|\bluxury\b|\bpremium box\b|\bhard box\b"), [{"design": "0300"}, {"design": "0330"}, {"design": "0306"}]),
    (re.compile(r"\bribbon|\bbow\b"), [{"design": "0509"}, {"design": "0300"}]),
    (re.compile(r"\bdrawer"), [{"design": "0509"}, {"design": "0503"}]),
    (re.compile(r"\bfoil|\bgold\b|\bsilver\b|\bmetallic"), [{"print_look": "full", "finish": "gloss_lam"}, {"print_look": "full"}]),
    (re.compile(r"\bembos|\bdebos|\btexture|\bvelvet|\bsoft.?touch"), [{"finish": "matte_lam"}, {"finish": "varnish"}]),
    (re.compile(r"\bfoam\b|\bcushion|\bbubble"), [{"insert": "insert"}, {"insert": "partition"}]),
]
PROTECT = re.compile(r"\b(break|broke|broken|breaking|damag|crush|crack|leak|dent|shatter)")


def closest_for(text, b, H, P):
    """Closest makeable options for an ask the factory's catalogue doesn't have, priced, best first."""
    t = (text or "").lower()
    out = []
    for rx, cands in CLOSEST:
        if not rx.search(t):
            continue
        for upd in cands:
            if P is None or P.base is None:
                break
            p = P.trial(upd)[0]
            if p is None:
                continue
            if "design" in upd:
                d = H.designs.get(upd["design"])
                label = d["name"] if d else upd["design"]
                fld, lvl = "design", "L2"
            else:
                fld = next(iter(upd))
                label = " + ".join(H.spec.describe(k, v) for k, v in upd.items())
                lvl = "L4"
            out.append({"id": f"{fld}:{list(upd.values())[0]}", "label": label, "set": upd, "level": lvl, "field": fld,
                        "confidence": 0.7, "delta": round(p - P.base, 2)})
        if out:
            break
    return out[:3]


def closest_boxes(text, b, H):
    """The closest boxes this factory makes for a rigid / magnetic ask, each priced at its typical size (or the
    product's size on Your box). Rules only, never the AI; up to 3."""
    import copy
    t = (text or "").lower()
    cands = []
    for rx, opts in CLOSEST[:2]:                     # magnetic, then rigid / luxury
        if rx.search(t) or rx is CLOSEST[1][0]:
            cands += [o["design"] for o in opts if o["design"] not in cands]
    cands += [c for c in ("0509", "0503", "0427") if c not in cands]   # then drawer and mailer boxes, which feel premium
    ok = {d["code"] for d in _makeable_designs(b, H)[0]}
    out = []
    for code in cands:
        d = H.designs.get(code)
        if not d or code not in ok:
            continue
        b2 = copy.deepcopy(b)
        try:
            H.apply_set(b2, {"design": code, "family": d["family"]}, "preset")
        except H.ApiError:
            continue
        e2 = H.spec.effective(b2)[0]
        typ = {k: v for k, v in (("quantity", 1000), ("print_look", "logo")) if not e2.get(k)}   # typical, as on L1
        if typ:
            H.spec.set_fields(b2, typ, "preset")
        p = H.cheapest(H.spec.effective(b2)[0], b.get("maker_id"))
        if p is None:
            continue
        out.append({"id": f"design:{code}", "label": re.sub(r"\s*\(FEFCO[^)]*\)", "", d["name"]),
                    "set": {"design": code, "family": d["family"]}, "level": "L2", "field": "design",
                    "confidence": 0.7, "delta": None, "price": round(p, 2)})
    return out[:3]


CHEAPER = re.compile(r"\b(cheaper|cheap|lower (the )?(price|cost)|less expensive|budget|save money|reduce (the )?cost|"
                     r"cost less|economical|affordable|(bring|get) (the )?price down|too (expensive|costly)|lower cost)\b")


def cheaper_options(b, H, P):
    """Changes that lower the all-in price at this factory, priced by the engine, biggest saving first."""
    eff = P.eff
    base = P.base
    cands = []
    d = H.designs.get(eff.get("design"))
    if d:                                                         # the cheapest other design in the same family
        best = None
        for o in H.designs.in_family(d["family"]):
            if o["code"] == d["code"]:
                continue
            p = P.trial({"design": o["code"]})[0]
            if p is not None and (best is None or p < best[0]):
                best = (p, o)
        if best:
            cands.append(({"design": best[1]["code"]}, f"{best[1]['name']} instead", "L2", "design", best[0]))
    if (eff.get("strength") or "standard") != "standard":
        cands.append(({"strength": "standard"}, "Lightest board grade", "L3", "strength", None))
    if (eff.get("ply") or 3) > 3:
        cands.append(({"ply": 3}, "3-ply board", "L3", "ply", None))
    if eff.get("board_colour") == "white":
        cands.append(({"board_colour": "kraft"}, "Kraft board instead of white", "L3", "board_colour", None))
    look = eff.get("print_look")
    if look == "full":
        cands.append(({"print_look": "logo"}, "Logo print instead of full colour", "L4", "print_look", None))
    elif look == "logo" and (eff.get("print_colours") or 1) > 1:
        cands.append(({"print_colours": 1}, "One print colour", "L4", "print_colours", None))
    if look in ("logo", "full"):
        cands.append(({"print_look": "none"}, "No print", "L4", "print_look", None))
    if (eff.get("print_sides") or "outside") == "both":
        cands.append(({"print_sides": "outside"}, "Print outside only", "L4", "print_sides", None))
    if eff.get("finish") not in (None, "none"):
        cands.append(({"finish": "none"}, "No lamination or finish", "L4", "finish", None))
    if eff.get("features"):
        cands.append(({"features": []}, "No cut-outs or extras", "L4", "features", None))
    if eff.get("insert") not in (None, "none"):
        cands.append(({"insert": "none"}, "No insert", "L4", "insert", None))
    q = int(eff.get("quantity") or 1000)
    cands.append(({"quantity": q * 2}, f"Order {q * 2:,} boxes (per box)", "L3", "quantity", None))
    out = []
    for upd, label, lvl, fld, p in cands:
        if p is None:
            p = P.trial(upd)[0]
        if p is None or base is None or p >= base - 0.05:
            continue
        out.append({"id": f"{fld}:{list(upd.values())[0]}", "set": upd, "label": f"{label} · saves ₹{base - p:.2f} a box",
                    "level": lvl, "field": fld, "price": round(p, 2), "saving": round(base - p, 2)})
    out.sort(key=lambda o: -o["saving"])
    return out[:4]


COLOUR_NAMES = {"orange": "#E8792B", "red": "#C8102E", "blue": "#1F4E9C", "navy": "#1B2A4A", "green": "#2E7D4F",
                "yellow": "#F2C230", "black": "#111111", "white": "#FFFFFF", "pink": "#E26C9A", "purple": "#6B3FA0",
                "brown": "#7A4E2D", "grey": "#8A8D91", "gray": "#8A8D91", "maroon": "#7A1F3D", "gold": "#C9A227",
                "silver": "#B8BCC2", "teal": "#1F7A7A"}
_HEX = re.compile(r"(?:#|\bcode\s*[:#]?\s*|\(\s*)([0-9a-f]{6})\b|\b([0-9a-f]{6})\s*(?:code|hex)\b|#([0-9a-f]{6})\b", re.I)
_INCH = re.compile(r"\d\s*(?:in|inch|inches|\")(?![a-z])", re.I)


def _colour_of(text):
    """('orange', '#B94508') from 'orange colour (b94508 code)'; a hex alone or a name alone also works."""
    low = (text or "").lower()
    m = _HEX.search(low)
    hexv = ("#" + next(g for g in m.groups() if g).upper()) if m else None
    hits = [(mm.start(), n) for n in COLOUR_NAMES for mm in [re.search(rf"\b{n}\b", low)] if mm]
    name = min(hits)[1] if hits else None               # "navy blue" → navy (the first colour word)
    if not (hexv or (name and re.search(r"\b(colou?r|print|printed|box(es)?)\b", low))):
        return None, None
    return name, hexv or COLOUR_NAMES.get(name)


NO_PRINT = re.compile(r"\b(no|without)\s+(print|printing|logo)\b|\b(plain|unprinted|blank)\b")


def _spec_on_l1(b, H, level, text, res, reply):
    """A spec typed on Box type ("3 ply corrugated boxes in orange (b94508) 11 by 11 by 8 in") used to stop there:
    sizes and ply applied, no box type, colour dropped. Now: keep the colour as a one-colour print (and a factory
    note), and when no box is chosen yet pick one by rules (flat and wide: mailer; else the standard shipping box;
    a mono carton: tuck-end) and go to Design with it chosen. Sizes typed in inches are echoed in cm (in)."""
    if level != "L1" or not text:
        return reply
    f = b.setdefault("fields", {})
    extra = []
    name, hexv = _colour_of(text)
    low = text.lower()
    if hexv and (NO_PRINT.search(low) or (name in ("brown", "white") and not _HEX.search(low))):
        hexv = None                                 # "plain brown, no print": the board's colour, never an ink (QA, 7 Dec)
    if hexv:
        look = (f.get("print_look") or {}).get("value")
        if look != "full":
            try:
                H.apply_set(b, {"print_look": "logo", "print_colours": 1, "coverage": "full"}, "chat")
                res["applied"].update({"print_look": "logo", "print_colours": 1, "coverage": "full"})
            except H.ApiError:
                pass
        label = f"{(name or 'Colour').capitalize()} {hexv}"
        b.setdefault("unmet", []).append({"text": f"Box colour {label}", "tag": f"box colour {hexv.lower()}",
                                          "kind": "note", "level": level, "verbatim": text, "at": int(time.time())})
        extra.append(f"{label} · one colour, full surface · noted for the factory")
    has_box = bool((f.get("design") or {}).get("value") or (f.get("family") or {}).get("value"))
    dims = (f.get("inner_dims") or {}).get("value")
    spec_given = bool(dims or {"ply", "material", "flute", "strength"} & set(res["applied"]))
    if not has_box and spec_given and not b.get("usecase"):
        allowed = set()
        try:
            import level_product
            allowed = set(level_product._allowed(b, H))
        except Exception:
            pass
        mat = (f.get("material") or {}).get("value")
        if mat == "carton":
            prefs = ["TUCK", "0215", "0713"]
        elif dims and len(dims) == 3 and dims[2] < 0.35 * min(dims[0], dims[1]):
            prefs = ["0427", "0471", "0201"]
        else:
            prefs = ["0201", "0711", "0427"]
        code = next((c for c in prefs if not allowed or c in allowed), None)
        if code:
            H.apply_set(b, {"design": code}, "suggested")
            res["applied"]["design"] = code
            d = H.designs.get(code) or {}
            nm = re.sub(r"\s*\(FEFCO[^)]*\)", "", d.get("name", code))
            fam = (H.designs.FAMILIES.get(d.get("family")) or {}).get("label", "")
            extra.insert(0, (nm if not fam or fam == nm else f"{fam} · {nm}") + " ★ picked for you")
            res["go"] = {"level": "L2", "focus": None}
            res["suggestions"] = []
    if dims and not res.get("go") and "design" in res["applied"] and not b.get("usecase"):
        res["go"] = {"level": "L2", "focus": None}      # a box named with its size: on to Design
    if dims and any(re.match(r"\s*inside size", l or "", re.I) for l in res.get("labels") or []):
        cm = " × ".join(f"{round(v / 10, 1):g}" for v in dims)
        sized = f"Inside {H.spec.size_text(dims, b.get('size_unit'), b.get('typed'))}"   # in their unit; inches by default
        labs = res.get("labels") or []
        res["labels"] = [sized if re.match(r"\s*inside size", l or "", re.I) else l for l in labs]
        if sized not in res["labels"]:
            extra.append(sized)
    if not extra:
        return reply
    res["labels"] = [*extra[:1], *(res.get("labels") or []), *extra[1:]] if extra else res.get("labels")
    return " · ".join([reply] + extra) if reply else " · ".join(extra)


def h_ask(m, body, H):
    row = H.get_brief(m[0])
    b = row["data"]
    level = body.get("level") if body.get("level") in LEVELS + ("review", "P") else None
    if level == "P":                                  # "Your box" (product path) reads like the Design step
        level = "L2"
    if not level:
        raise H.ApiError(400, "level must be L1, L2, L3, L4 or review")
    text = str(body.get("text") or "").strip()[:MAX_TEXT]
    focus = str(body.get("focus") or "")[:40] or None
    pick = body.get("photo") if isinstance(body.get("photo"), dict) else None     # "Which one is this box for?"
    if pick:                                          # a tap on a product read from an earlier photo: no new AI call
        return vision.handle(row, b, H, level, "", [], None, focus, pick=pick)
    now = time.time()
    if now - _last.get(row["id"], 0) < MIN_GAP:
        raise H.ApiError(429, "One moment: send that again in a second")
    images = _save_images(body.get("images"), row["id"], H)
    if not text and not images:
        raise H.ApiError(400, "Tell us what you're looking for")
    keep_images(b, images)
    _last[row["id"]] = now
    shown, no, screen = shown_all(level, b, H)
    if H.spec.unit_in(text):                          # sizes read back in the unit they typed (QA 20)
        b["size_unit"] = H.spec.unit_in(text)
    images_llm = images
    if images:                                        # photos, on any step: the image layer (vision.py) merges them
        snap = json.loads(json.dumps(b))
        try:
            pv = vision.handle(row, b, H, level, text, images, rules(text, level, b, H, shown, no) if text else None,
                               focus)
        except H.ApiError:
            raise
        except Exception as e:                        # never let the photo layer break the chat
            vision._log(f"merge failed: {type(e).__name__}: {e}")
            b.clear()
            b.update(snap)
            pv = None if text else vision.unread(row, b, H, level, focus, text, images)
        if pv:
            return pv
        images_llm = []                               # the photo was looked at already: the words carry on alone
    try:
        P = level_look.Pricer(b, H)
    except H.ApiError:
        P = None

    engine, model, err = "rules", None, None
    empty = {"matches": [], "set": {}, "unmet": [], "go": None, "product": None}
    raw = rules(text, level, b, H, shown, no) if text else empty
    try:
        pp = _product_path(row, b, H, level, text, images, raw, now, focus)
    except H.ApiError:
        raise
    except Exception:                                 # never let the product path break the chat
        pp = None
    if pp:
        return pp
    confident = any(x["confidence"] >= APPLY_AT for x in raw["matches"]) or raw["set"] or raw.get("product") \
        or (raw.get("go") and not raw["matches"])
    if H.llm.available() and (images_llm or not confident) and not (text and CHEAPER.search(_norm(text))):
        try:
            out, model = _llm(text, level, focus, b, H, shown, no, screen, images_llm)
            out.setdefault("go", raw.get("go"))
            sets = out.get("set") if isinstance(out.get("set"), dict) else {}
            boxy = any(str(x.get("id", "")).startswith(("design:", "family:")) and (x.get("confidence") or 0) >= APPLY_AT
                       for x in out.get("matches") or [] if isinstance(x, dict))
            if (sets.get("category") or sets.get("product_name")) and not boxy:    # what they pack: pick the box here
                up = {**H.spec.parse_text(text), **{k: v for k, v in sets.items() if k in PRODUCT_KEYS}}
                out["product"] = product_intent(text, b, H, up) or None
            llm_unmet = [u for u in out.get("unmet") or []]           # the AI's reading wins; keep what rules pinned
            out["unmet"] = [u for u in raw.get("unmet") or [] if u.get("id") or not llm_unmet] + llm_unmet
            raw, engine = out, "llm"
        except H.llm.LLMError as e:
            err = str(e)[:200]
        except Exception as e:                       # never let the AI break the studio
            err = f"{type(e).__name__}: {e}"[:200]
    res = resolve(raw, level, b, H, shown, no, screen, P)
    if "rigid" not in _routes(b, H):                 # QA (6 Dec): no rigid-only fields where rigid isn't made
        dropped = [k for k in ("closure", "wrap", "greyboard_mm") if k in res["applied"]]
        if res["applied"].get("insert") == "satin":
            dropped.append("insert")
        for k in dropped:
            res["applied"].pop(k, None)
        if dropped:
            res["labels"] = [l for l in res.get("labels") or []
                             if not re.search(r"\b(closure|magnet|ribbon|wrap|greyboard|satin)\b", l or "", re.I)]
    if "rigid" in _routes(b, H) and H.designs.rigid_only(H.designs.get(res["applied"].get("design")) or {}) \
            and res["applied"].get("material") != "rigid":
        res["applied"]["material"] = "rigid"         # an R-* design (the AI's pick, "shoulder neck box") is made of rigid
    rigid_now = "rigid" in _routes(b, H) and (_route_now(b, H) == "rigid" or res["applied"].get("material") == "rigid"
                                               or H.designs.rigid_only(H.designs.get(res["applied"].get("design")) or {}))
    for k in ("insert", "items_per_box"):                # inserts are not offered in the brand flows
        if k == "insert" and rigid_now and res["applied"].get(k) in H.pricing.RIGID_INSERTS + ("none",):
            continue                                     # (a rigid box has its own Insert row)
        if k in res["applied"]:
            res["applied"].pop(k)
            res["labels"] = [l for l in res["labels"] if "insert" not in l.lower() and "holder" not in l.lower()
                             and "partition" not in l.lower()]
            if k == "insert" and not any(u.get("tag") == "insert" for u in res["unmet"]):
                res["unmet"].append({"text": "inserts", "tag": "insert", "kind": "not_offered"})
    if res["applied"].get("print_look") == "logo" and _keeps_full(text, b, H):   # "add my logo" on full colour (QA B9)
        for k in ("print_look", "print_colours", "coverage", "print_method"):
            res["applied"].pop(k, None)
        res["labels"] = [l for l in res["labels"] if l != H.spec.describe("print_look", "logo")
                         and not l.lower().startswith("logo")]
        res["already"] = ["Full colour, with your logo,"] + list(res.get("already") or [])
        res["logo"] = True
    if res["applied"].get("material") == "rigid" and H.designs.rigid_only(H.designs.get(res["applied"].get("design")) or {}):
        res["labels"] = [l for l in res["labels"] if l != "Rigid box"]     # "Rigid magnetic book box" says it
    cheap = None
    cheap_asked = bool(text and CHEAPER.search(_norm(text)) and P and P.base is not None and not res["applied"])
    if cheap_asked:
        cheap = cheaper_options(b, H, P)                # "something cheaper": what lowers the price here, priced
        if cheap:
            res = {**res, "suggestions": cheap, "unmet": [], "go": None, "jump": []}
        else:                                           # nothing to tap: say so (not a request to log)
            res = {**res, "suggestions": [], "unmet": [], "go": None, "jump": []}
    alternatives = []
    if not res["applied"] and res["unmet"] and not cheap:
        res = {**res, "suggestions": [], "go": None}  # we don't have it: say so plainly, change nothing
        if any(_is_rigid(u) for u in res["unmet"]):    # "rigid magnetic box": coming soon, and the closest boxes we
            res["suggestions"] = closest_boxes(text, b, H)   # make, priced (QA B12)
    if res.get("product"):
        if text and PROTECT.search(text.lower()) and P is not None:    # "my candles keep breaking": protect it
            extra = {"fragility": "high"}             # (inserts are not offered in the brand flows)
            res = {**res, "applied": {**res.get("applied", {}), **extra},
                   "labels": list(res.get("labels") or []) + (["Die-cut holder to stop breakage"] if "insert" in extra else [])}
    if not cheap_asked and not (res["applied"] or res["suggestions"] or res["unmet"] or res["already"] or res["go"]):
        res["unmet"].append({"text": text or "See the photo", "tag": tag_of(text) if text else "photo",
                             "kind": "not_in_catalogue"})
    if text and not res["applied"] and not res.get("product") and (gibberish(text) or chatter(text)):
        res = {**res, "unmet": [], "suggestions": [], "go": None}   # "asdfgh qwerty", "hi": ask, don't report it (QA 19)
        reply = ("Hi! What goes in the box? Give its size and quantity if you know them, or add a photo."
                 if chatter(text) else "Sorry, I didn't catch that. What goes in the box? You can also give its size and quantity.")
        res["unmet"] = []
        aid = H.db.ask_add(row["id"], b.get("maker_id"), level, focus, text, [], [], {"applied": {}, "reply": reply},
                           engine, model, "unclear", None, None)
        return {"ask_id": aid, "engine": engine, "outcome": "unclear", "applied": {}, "assumed": {}, "labels": [],
                "before": {}, "suggestions": [], "alternatives": [], "jump": [], "go": None, "unmet": [], "reply": reply,
                "factory": b.get("maker_name"), "brief": H.brief_view(H.db.brief_get(row["id"]), with_messages=False)}
    reply = _reply(res, b, _clean_reply(raw.get("reply")) if engine == "llm" else "")
    noted = level == "review"                         # only on Review is free text a note for the factory
    not_made, not_made_short = _not_made(res["unmet"], b, level) if res["unmet"] and not noted else (None, None)
    if not_made and not res["applied"]:
        reply = not_made
    if cheap_asked:
        reply = "Ways to save:" if cheap else "Nothing cheaper here."

    f = b.setdefault("fields", {})
    touched = set(res["applied"]) | set(res["assume"])
    if "family" in res["applied"] and "design" not in res["applied"] and "design" not in res["assume"]:
        touched.add("design")                         # a new family: the old design no longer applies
    # Undo puts back every field the change touched, also the ones it moved on the side (a typed box size drops the
    # product size; QA B1), and the product path's answers when they changed
    snap_f = json.loads(json.dumps(f))
    snap_uc = json.loads(json.dumps(b.get("usecase"))) if b.get("usecase") else None
    before = {}
    if res["applied"] or res["assume"]:
        try:
            if "design" in touched and "design" not in res["applied"]:
                f.pop("design", None)
            if res["applied"]:
                H.apply_set(b, res["applied"], "chat")
                if b.get("usecase") and "inner_dims" in res["applied"]:   # Your box: a typed box size is the brand's
                    uc = b["usecase"]                                     # own answer (QA B4), so later answer taps keep it
                    uc["answers"] = {**(uc.get("answers") or {}), "box_inner": f["inner_dims"]["value"]}
                    uc["own"] = sorted(set(uc.get("own") or ()) | {"box_inner"})
                    uc["photo"] = [k for k in uc.get("photo") or [] if k != "box_inner"]
            if res["assume"]:
                H.spec.set_fields(b, {k: v for k, v in res["assume"].items()
                                      if k not in f or f[k].get("source") in ("preset", "suggested")}, "preset")
            before = {k: snap_f.get(k) for k in set(snap_f) | set(f) | touched if snap_f.get(k) != f.get(k)}
            if (b.get("usecase") or None) != snap_uc:
                before["__usecase"] = snap_uc
        except H.ApiError as e:
            f.clear()                                 # all or nothing
            f.update(snap_f)
            if snap_uc:
                b["usecase"] = snap_uc
            res["unmet"].append({"text": text, "tag": tag_of(text), "kind": "not_offered"})
            res["applied"], res["assume"], before, reply, res["go"] = {}, {}, {}, e.msg, None
    try:                                              # founder (6 Dec): a full spec typed on Box type moves the brand on
        reply = _spec_on_l1(b, H, level, text, res, reply)
    except H.ApiError:
        pass
    if res["applied"].get("material") == "rigid" and level == "L1" and not res.get("go") \
            and (f.get("family") or {}).get("value") == "rigid" and not (f.get("design") or {}).get("value"):
        res["go"] = {"level": "L2", "focus": None}  # "rigid": the Rigid box designs next
        res["suggestions"] = []
    if res["applied"]:
        outcome = "applied"
    elif res["suggestions"] or res["already"] or res["go"]:
        outcome = "suggested"
    else:
        outcome = "unmet"
    if res["found_on_screen"] and outcome in ("applied", "suggested"):
        outcome = "found_but_missed"
    first = res["unmet"][0] if res["unmet"] else None
    result = {"applied": res["applied"], "assumed": res["assume"], "labels": res["labels"],
              "suggestions": res["suggestions"], "alternatives": alternatives, "jump": res["jump"], "go": res["go"], "unmet": res["unmet"],
              "before": before, "reply": reply, "found_on_screen": res["found_on_screen"], "llm_error": err}
    tag = first["tag"] if first else (res["found_on_screen"][0] if res["found_on_screen"] else None)
    aid = H.db.ask_add(row["id"], b.get("maker_id"), level, focus, text, [i["url"] for i in images],
                       [o["id"] for o in shown if o["id"] in screen][:200], result, engine, model, outcome,
                       first["kind"] if first else None, tag)
    for u in res["unmet"] if noted else []:          # elsewhere it is logged for our demand data only
        b.setdefault("unmet", []).append({"text": u["text"], "tag": u["tag"], "kind": u["kind"], "level": level,
                                          "ask_id": aid, "verbatim": text, "at": int(now),
                                          "images": [i["url"] for i in images]})
    _mirror_notes(b)
    H.db.brief_put(row["id"], b)
    return {"ask_id": aid, "engine": engine, "model": model, "outcome": outcome, "applied": res["applied"],
            "assumed": res["assume"], "labels": res["labels"], "before": before, "suggestions": res["suggestions"],
            "alternatives": alternatives,
            "jump": res["jump"], "go": res["go"], "unmet": res["unmet"], "reply": reply,
            "suggest_label": "Ways to save" if cheap else None, "noted": noted and bool(res["unmet"]),
            "logo_pick": bool(text and re.search(r"\blogo\b", text.lower()) and not (b.get("assets") or {}).get("logo")
                              and (res.get("logo") or res["applied"].get("print_look") in ("logo", "full"))),
            "not_made": not_made, "not_made_short": not_made_short, "factory": b.get("maker_name"), "brief": H.brief_view(H.db.brief_get(row["id"]), with_messages=False)}


LOGO_ONLY = re.compile(r"\b(logo (print|only)|(just|only) (the |my |our )?logo|logo,? (in )?(1|2|one|two)|(1|2|one|two)[- ]colou?r|"
                       r"cheaper|simple|plain|instead)\b")


def _keeps_full(text, b, H):
    """'Add my logo' on a full-colour box: the logo prints in the full colour, so keep it (not a 1-2 colour logo).
    Asking for a logo print by name ('logo only', 'one colour', 'cheaper') still changes it."""
    t = (text or "").lower()
    if not re.search(r"\blogo\b", t) or LOGO_ONLY.search(t):
        return False
    return H.spec.effective(b)[0].get("print_look") == "full"


FOR_PRODUCT = re.compile(r"\b(box(es)?|carton(s)?|packaging|mailer(s)?)\s+(for|of)\s+(?!(a |an |the )?(courier|shipping|shelf|retail|gift|bulk|delivery)\b)\w")


def H_usecases():
    import usecases
    return usecases


PRODUCT_TEXT = re.compile(r"\b(i|we)\s+(sell|ship|pack|make)\b|\bpacking\b|\bfor (my|our)\b")


BOX_SIZE = re.compile(r"\b(box(es)?|cartons?|size|inside)\b[\s,:-]{0,4}(of\s+)?\d|"
                      r"\d\s*(cm|mm|in(ch(es)?)?|\")\s*(box(es)?|cartons?)\b")


def _stated(text, H):
    """What the brand plainly said about the box itself, beside the product: the print, finish, packed weight, board
    colour and a size that names the box ("500 boxes, 20 x 15 x 10 cm"). A size after "for my bottle" is the product's."""
    t = (text or "").lower()
    up = H.spec.parse_text(text)
    out = {k: up[k] for k in ("print_look", "finish", "weight_band", "board_colour") if up.get(k)}
    if out.get("finish") == "matte_lam" and not re.search(r"\bmatt?e\b", t):
        out.pop("finish")                           # parse_text's matte rule is loose ("mat")
    if up.get("product_dims") and BOX_SIZE.search(t):
        out["inner_dims"] = up["product_dims"]
    return out


def _product_path(row, b, H, level, text, images, raw, now, focus):
    """A product we know, and no box type named: switch to the product path ("Your box") instead of box types."""
    import level_product as LP
    if not text or CHEAPER.search(_norm(text)):
        return None                                 # (photos were read by vision.py before this)
    mat = next((m for m in raw.get("matches") or [] if m["id"].startswith("material:") and m["confidence"] >= APPLY_AT),
               None)
    mat_set = next((o[2] for o in MATERIAL_OPTS if mat and o[0] == mat["id"]), None)
    if mat_set:                                     # "mono carton for my soap": the product on the rest of the words
        rest = text
        for o in MATERIAL_OPTS:
            for a in sorted(o[4], key=len, reverse=True):
                rest = re.sub(r"(?i)\b" + re.escape(a) + r"s?\b", " ", rest)
        if not LP.match(rest)[0] and not PRODUCT_TEXT.search(rest.lower()):
            return None                             # only the material: the box path sets it
        text = rest
    mid = level in ("L3", "L4", "review")            # mid-funnel: only a clear "what I ship", and the brand stays put
    cur = H_usecases().get((b.get("usecase") or {}).get("id"))
    m0 = LP.match(text)[0]
    # "they're 300 ml jars": a size or count for the product already on screen updates it, wherever the brand is
    same = bool(cur and LP.answers_from_text(cur, text) and not (m0 and m0["id"] != cur["id"] and LP.strong(text, m0)))
    if mid and not same:
        if not (PRODUCT_TEXT.search(text.lower()) or FOR_PRODUCT.search(text.lower()) or (m0 and LP.strong(text, m0))
                or (m0 and cur and cur["id"] == m0["id"])):
            return None
    rigid_d = next((x["id"][7:] for x in raw["matches"] if x["confidence"] >= APPLY_AT and x["id"].startswith("design:R-")),
                   None) if mat_set and mat_set.get("material") == "rigid" else None
    if any(x["confidence"] >= APPLY_AT and x["id"].startswith(("design:", "family:")) and not (rigid_d and x["id"].startswith(
            "design:R-")) for x in raw["matches"]):
        return None                                 # "mailer for candles": they named the box, stay on that path
    e, close = LP.match(text)
    if same:
        e, close = cur, []
    estimated = False
    name, answers, overrides = None, {}, None
    cand = e or (close[0] if close else None)
    if cand and (close or not LP.strong(text, cand)) and H.llm.available():
        # one loose word ("plates") or two close readings: the AI decides, or it is something we don't list
        ai, info = LP.nearest_by_ai(text, H)
        if ai:
            e, close = ai, ([ai] + [x for x in close if x["id"] != ai["id"]] if close else [])
        elif info:
            e, close = None, []
            cand = None
            g = H_usecases().get(LP.GENERIC_ID)
            name = info.get("name") or LP.clean_name(text) or None
            if info.get("size"):
                answers["variant"] = info["size"]
            if info.get("dims_mm"):                 # the AI's estimate of one item; the brand can change it
                answers["my_dims"] = info["dims_mm"]
            if info.get("weight_g"):
                answers["my_item_g"] = info["weight_g"]
            if info.get("fragile"):
                overrides = {"fragility": "high"}
            e, estimated = g, True
    if not e and close:
        e = close[0]
    if not e and (raw.get("product") or PRODUCT_TEXT.search(text.lower()) or FOR_PRODUCT.search(text.lower())):
        e, info = LP.nearest_by_ai(text, H)         # a product we don't list: the closest one, size estimated
        if not e and (info or not H.llm.available()):  # nothing close: "Your product" with a size question
            info = info or {}
            e = H_usecases().get(LP.GENERIC_ID)
            name = info.get("name") or LP.clean_name(text) or None
            if info.get("size"):
                answers["variant"] = info["size"]
            if info.get("dims_mm"):                 # the AI's estimate of one item; the brand can change it
                answers["my_dims"] = info["dims_mm"]
            if info.get("weight_g"):
                answers["my_item_g"] = info["weight_g"]
            if info.get("fragile"):
                overrides = {"fragility": "high"}
        estimated = bool(e)
    if not e:
        return None
    f = b.setdefault("fields", {})
    keys = set(LP.PRODUCT_KEYS) | set(LP.BOX_KEYS) | {"style", "print_look", "print_method", "print_colours", "coverage", "finish", "weight_band", "board_colour", "inner_dims", "quantity"}
    before = {k: (json.loads(json.dumps(f[k])) if k in f else None) for k in keys}
    before["__usecase"] = json.loads(json.dumps(b.get("usecase"))) if b.get("usecase") else None
    said = LP.answers_from_text(e, text)            # what the brand said is theirs; the AI's estimates are ours
    old = b.get("usecase") or {}
    keep = dict(old.get("answers") or {}) if old.get("id") == e["id"] else {}    # same product: a new size keeps the rest
    if mat_set:                                     # pinned first, so the product's box is one made that way
        H.spec.set_fields(b, mat_set, "chat")
    LP.apply(b, H, e["id"], {**keep, **answers, **said}, close=[x["id"] for x in close],
             estimated=estimated, name=name, overrides=overrides, own=list(said), design=rigid_d)
    qty = H.spec.parse_text(text).get("quantity")
    if qty:                                         # "500 boxes for chocolates": their number, not the typical one
        H.spec.set_fields(b, {"quantity": qty}, "chat")
    stated = _stated(text, H)                       # QA (7 Dec): the size, print, finish and weight they typed are theirs
    if stated:
        try:
            H.apply_set(b, stated, "chat")
        except H.ApiError:
            stated = {}
    for k in list(stated) + (["quantity"] if qty else []):
        if k in f:                                  # the same value as the product's own guess is still their answer
            f[k]["source"] = "chat"
    if stated:
        if "inner_dims" in stated and b.get("usecase"):
            uc = b["usecase"]                       # a typed box size stays through later answer taps (QA B4)
            uc["answers"] = {**(uc.get("answers") or {}), "box_inner": f["inner_dims"]["value"]}
            uc["own"] = sorted(set(uc.get("own") or ()) | {"box_inner"})
    label = name or (e["label"] if not estimated else f"Closest to {e['label'].lower()}")
    gone = [u for u in raw.get("unmet") or [] if _is_rigid(u)]     # "rigid box for my jewellery" where rigid isn't made
    nm_long, nm_short = _not_made(gone, b, level) if gone else (None, None)
    labels = [label] + [H.spec.brand_describe(k, v, b) for k, v in stated.items() if k != "inner_dims"]      # 20 Dec (audit): brand words
    if "inner_dims" in stated:
        labels.append("box " + H.spec.size_text(stated["inner_dims"], b.get("size_unit"), b.get("typed")) + " inside")
    result = {"applied": {"usecase": e["id"], **stated}, "labels": labels, "before": before, "reply": label,
              "go": None if mid else {"level": "P", "focus": None}, "unmet": gone, "suggestions": []}
    aid = H.db.ask_add(row["id"], b.get("maker_id"), level, focus, text, [], [], result, "rules" if not estimated
                       else "llm", None, "applied", None, None)
    H.db.brief_put(row["id"], b)
    return {"ask_id": aid, "engine": "rules", "outcome": "applied", "applied": {"usecase": e["id"], **stated}, "assumed": {},
            "labels": labels, "before": before, "suggestions": [], "alternatives": [], "jump": [],
            "go": None if mid else {"level": "P", "focus": None}, "unmet": gone, "reply": label, "usecase": e["id"],
            "not_made": nm_long, "not_made_short": nm_short,
            "factory": b.get("maker_name"), "brief": H.brief_view(H.db.brief_get(row["id"]), with_messages=False)}


def h_undo(m, _body, H):
    a = H.db.ask_get(int(m[0]))
    if not a:
        raise H.ApiError(404, "Ask not found")
    row = H.get_brief(a["brief_id"])
    b = row["data"]
    res = a.get("result") or {}
    if not res.get("undone"):
        f = b.setdefault("fields", {})
        bf = dict(res.get("before") or {})
        if "__usecase" in bf:                           # undo a switch to the product path
            uc = bf.pop("__usecase")
            if uc:
                b["usecase"] = uc
            else:
                b.pop("usecase", None)
        for k, old in bf.items():
            if old is None:
                f.pop(k, None)
            else:
                f[k] = old
        for u in b.get("unmet") or []:
            if u.get("ask_id") == a["id"]:
                u["undone"] = True
        b["unmet"] = [u for u in b.get("unmet") or [] if not u.get("undone")]
        _mirror_notes(b)
        H.db.brief_put(row["id"], b)
        res["undone"] = True
        H.db.ask_update(a["id"], result=res, status="undone" if a.get("status") == "new" else a.get("status"))
    return {"ok": True, "brief": H.brief_view(H.db.brief_get(row["id"]), with_messages=False)}


def _ask_out(a, names):
    r = a.get("result") or {}
    return {"id": a["id"], "brief_id": a["brief_id"], "maker_id": a["maker_id"],
            "maker": names.get(a["maker_id"], a["maker_id"]), "level": a["level"], "focus": a["focus"],
            "text": a["text"], "images": a.get("images") or [], "engine": a["engine"], "outcome": a["outcome"],
            "unmet_kind": a["unmet_kind"], "tag": a["tag"], "status": a["status"], "resolution": a["resolution"],
            "created": a["created"], "applied": r.get("applied"), "reply": r.get("reply"), "undone": r.get("undone"),
            "unmet": r.get("unmet") or []}


def _names(H):
    return {r["id"]: H.maker_meta(r)["name"] for r in H.db.makers()}


def h_asks(_m, body, H):
    names = _names(H)
    rows = [_ask_out(a, names) for a in H.db.asks(limit=1000)]
    groups = {}
    for a in rows:
        if a["undone"]:
            continue
        if a["outcome"] == "found_but_missed" and not a["unmet"]:
            items = [(a["tag"] or "untagged", "found_but_missed")]
        else:
            items = [(u.get("tag") or "untagged", u.get("kind") or "not_in_catalogue") for u in a["unmet"]]
        for tag, kind in dict.fromkeys(items):         # one row per thing asked for, even several in one message
            g = groups.setdefault(tag, {"tag": tag, "count": 0, "makers": [], "briefs": [], "kinds": [], "levels": [],
                                        "examples": [], "last": 0, "ids": []})
            g["count"] += 1
            g["ids"].append(a["id"])
            for k, v in (("makers", a["maker"]), ("briefs", a["brief_id"]), ("kinds", kind), ("levels", a["level"])):
                if v and v not in g[k]:
                    g[k].append(v)
            if a["text"] and len(g["examples"]) < 3 and a["text"] not in g["examples"]:
                g["examples"].append(a["text"])
            g["last"] = max(g["last"], a["created"] or 0)
    return {"asks": rows, "groups": sorted(groups.values(), key=lambda g: (-g["count"], -g["last"])),
            "llm": H.llm.available()}


def h_maker_asks(m, _body, H):
    H.get_maker(m[0])
    names = _names(H)
    rows = [_ask_out(a, names) for a in H.db.asks(maker=m[0], limit=300)]
    return {"asks": [a for a in rows if (a["unmet_kind"] in ("not_offered", "not_in_catalogue") or a["outcome"] == "unmet")
                     and not a["undone"]]}           # includes asks we answered with the closest thing (still noted)


def h_ask_patch(m, body, H):
    a = H.db.ask_get(int(m[0]))
    if not a:
        raise H.ApiError(404, "Ask not found")
    st = body.get("status")
    if st is not None and st not in ("new", "reviewed", "added", "declined"):
        raise H.ApiError(400, "status must be reviewed, added or declined")
    H.db.ask_update(a["id"], **{k: v for k, v in (("status", st),
                                                  ("resolution", str(body["resolution"])[:300]
                                                   if body.get("resolution") is not None else None)) if v is not None})
    return _ask_out(H.db.ask_get(a["id"]), _names(H))


ROUTES = [
    ("POST", r"/api/briefs/([\w-]+)/ask", h_ask),
    ("POST", r"/api/asks/(\d+)/undo", h_undo),
    ("GET", r"/api/asks", h_asks),
    ("GET", r"/api/makers/([\w-]+)/asks", h_maker_asks),
    ("PATCH", r"/api/asks/(\d+)", h_ask_patch),
]

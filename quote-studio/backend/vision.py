"""Image understanding for the brand side: a photo in the chat becomes a product, a box look, or both, and is
merged into the product path ("Your box") or the box-type path. Decided after a research + debate round.

- One vision call per chat message, covering both photos (gpt-4.1-mini, fallback gpt-4o-mini, via llm.chat_json),
  the stored 1280 px image at detail "high", JSON mode, 15 s timeout. Usage is logged (about Rs 0.13 a photo).
- The model returns kinds, ids and words only: no confidence and no size measured from the pixels. The server checks
  every id and value against our lists and drops anything unknown (`clean`).
- Confidence is ours: "From your photo" for what was identified, and for the size only when a number printed in
  the photo (`read.text`: a label, a ruler, a listing) gave it. Otherwise the size is the product's preset
  ("Typical"), or for a product we don't list a size class ("Estimated").
- Typed words beat the photo on the product and on numbers; the photo wins on the box look.
- The AI never prices: prices come from the engine only.

`handle` is called by ask.h_ask when a message carries photos (Box type, Design, Your box). It returns the full ask
response, or None to let the typed words carry on alone (no key, or nothing in the photo, with text typed).
Never imports server.py; uses the H namespace.
"""
import copy
import json
import os
import re
import sys
import time

import designs
import usecases

KINDS = ("product", "box", "product_and_box", "screenshot", "sketch", "logo", "other")
PRODUCT_KINDS = ("product", "product_and_box", "screenshot")
FROM = ("item", "print", "typed")                 # where the product came from: the item shown, its pack's print, words
MATERIALS = ("glass", "ceramic", "metal", "plastic", "paper", "fabric", "other")
FRAGILE_MATERIALS = ("glass", "ceramic")
READ_FROM = ("label", "ruler", "listing", "sketch")
SIZE_CLASSES = ("phone", "book", "shoebox", "large")
PRINT_LOOKS = ("none", "logo", "full")
FINISHES = ("none", "gloss_lam", "matte_lam", "varnish")
FINISH_IN = {"gloss": "gloss_lam", "glossy": "gloss_lam", "matte": "matte_lam", "matt": "matte_lam"}   # plain words in
BOARD_COLOURS = ("kraft", "white")
EXTRA_NOT_MADE = ("foil",)             # with ask.UNSUPPORTED's names: what we tell the model we don't make
TRIM = {"ribbon": "ribbon", "bow": "ribbon", "velvet": "soft touch", "fabric": "soft touch", "soft touch": "soft touch",
        "foil": "foil", "magnetic": "magnetic closure", "embossing": "embossing", "emboss": "embossing"}
TIMEOUT, TOKENS = 15, 800
INR_PER_USD = 88

# The box in plain words, by how it opens (photo understanding v2, after a research bake-off). The model never sees a
# design code or a family name; the server maps the shape to the first design in the list this factory makes.
# key: (family or None, designs best first, what the model reads)
SHAPES = {
    "tuck_carton": ("product", ["TUCK", "0215", "0713"],
                    "thin paperboard carton, flaps tuck in at BOTH ends (top and bottom), upright shelf pack"),
    "snap_bottom": ("product", ["0215", "0713", "TUCK"], "paperboard carton, tuck flap on top, crash/snap-lock bottom, heavier item"),
    "mailer": ("mailer", ["0427", "0429", "0418", "0426"],
               "the usual e-commerce mailer: flat-ish box, one-piece lid hinged at the back that folds down over the front, "
               "side flaps tuck in, thick rolled walls"),
    "cube_mailer": ("mailer", ["0471", "0427"], "like mailer but near cube-shaped"),
    "auto_bottom_ecom": ("mailer", ["0886", "0720", "0427"],
                         "taller box with a hinged top lid and a self-locking (pop-up) bottom you can see, tear strip"),
    "peel_seal_mailer": ("mailer", ["0885", "0886", "0427"], "mailer with an adhesive strip / tear strip to seal"),
    "book_wrap": ("mailer", ["0401", "0404"], "very flat wrap folder for books or flat items"),
    "pizza": ("mailer", ["0462", "0747", "CAKE"], "very flat square box with a hinged lid, pizza or cake style"),
    "window_carton": ("product", ["WINDOW", "TUCK"], "thin paperboard carton with a clear plastic window to see the product"),
    "shipper": ("shipping", ["0201", "0711", "0202"], "brown corrugated carton, four top flaps meet in the middle, usually taped"),
    "lid_base": ("lidbase", ["0300", "0320", "0306", "0307"], "separate lid sits over a base (two pieces)"),
    "shoe_box": ("lidbase", ["0306", "0300"], "shoe box: base with a loose lid, long and low"),
    "tube": ("lidbase", ["0310", "0312"], "cylinder tube with caps"),
    "drawer": ("sleeve", ["0509", "0503"], "inner tray slides out of an outer sleeve"),
    "sleeve": ("sleeve", ["0503", "0509"], "open-ended band slid over a box or tray"),
    "tray": ("tray", ["0422", "0430", "0448", "0718"], "open-top tray"),
    "display": ("tray", ["0802", "0808", "0485", "0826"], "counter display tray / shelf-ready box with a front window or tear-off top"),
    "handle": ("product", ["0217", "0222"], "carry box with a built-in handle on top"),
    "hexagon": ("product", ["0730"], "hexagonal carton"),
    "bottle_carrier": ("product", ["0717"], "carrier with dividers for bottles"),
    "rigid": (None, ["0300", "0330", "0306"], "thick rigid chipboard/greyboard gift box wrapped in paper (often magnetic flap)"),
    "neck": (None, ["0300", "0320"], "rigid shoulder-neck box: the lid sits on a raised inner collar, a band of the base "
             "shows below the lid (perfume, watch)"),
    "pillow": ("product", ["PILLOW", "TUCK"], "curved pillow-shaped carton: the two ends close as curved flaps"),
    "bag": (None, [], "pouch, bag or envelope, not a box"),
    "unsure": (None, [], "can't tell"),
}
SHAPE_NOT_MADE = {"rigid": "rigid box", "neck": "rigid box", "pillow": "pillow box"}

# 2-3 word reasons on the "Which is closest?" cards
REASON = {
    "TUCK": "Flap tucks in", "0215": "Snap-lock base", "0713": "Pops open", "0427": "Lid tucks front",
    "0471": "Deep, tuck lid", "0426": "Thick front wall", "0429": "Flaps inside lid", "0418": "Locking tabs",
    "0443": "Tall, flip lid", "0409": "Flip lid", "0720": "Flip lid, auto-base", "0212": "Flip lid",
    "0201": "Flaps meet, taped", "0711": "Auto-lock base", "0216": "Snap-lock base", "0202": "Flaps overlap",
    "0203": "Full overlap", "0885": "Peel and seal", "0886": "Peel, pops open", "0887": "Peel and seal",
    "0300": "Lid lifts off", "0306": "Shallow lid", "0320": "Lid lifts off", "0307": "Lid lifts off",
    "0330": "Lid lifts off", "0312": "Cap lid", "0310": "Caps both ends", "0503": "Slides on", "0509": "Slides out", "0422": "Open tray",
    "0430": "Thick tray walls", "0448": "Open tray", "0718": "Open tray", "0802": "Counter display",
    "0808": "Header card", "0485": "Opens to display", "0826": "Easel display", "0200": "Open top",
    "0240": "Hang tab", "0222": "Carry handle", "0217": "Carry handle", "0717": "Bottle carrier",
    "0715": "Built-in dividers", "0730": "Hexagon", "0462": "Pizza style", "0747": "Pizza style",
    "0476": "Octagon", "0421": "Tray, tuck lid", "0401": "Wraps flat", "0404": "Wraps flat",
    "PILLOW": "Curved ends", "WINDOW": "Clear window", "CAKE": "Cake style",
}

NOT_SEEN = "Couldn't spot a product or box. What do you ship?"
NO_KEY = "Photos need our AI, which is off here. Type what you ship."
CAPPED = "We've read a lot of photos today. Type what you ship and we'll carry on."
WHICH = "Which one is this box for?"
WHAT_GOES = "What goes in it?"
CLOSEST_Q = "Which is closest?"
SOMETHING_ELSE = "Something else"
LOOK_WORDS = {"none": "plain", "logo": "logo print", "full": "full colour"}
FINISH_WORDS = {"gloss_lam": "gloss", "matte_lam": "matte", "varnish": "varnish"}


# ---------------------------------------------------------------- the call

def _not_made_names():
    import ask
    return [n for n, _rx in ask.UNSUPPORTED] + list(EXTRA_NOT_MADE)


def _box_families():
    return {k: f for k, f in designs.FAMILIES.items() if k != "insert"}


def prompt():
    """Product first; the box as a plain-word shape (no design codes, no family names: the server maps them)."""
    prods = "; ".join(f"{e['id']}={e['label']}" for e in usecases.load() if not e.get("generic"))
    shapes = "\n".join(f"  {k} = {v[2]}" for k, v in SHAPES.items())
    return (
        "You look at photos a D2C brand sent while ordering a custom box. Our first job is WHAT GOES IN THE BOX: "
        "the box we recommend comes from the product. Describe each photo in order. Reply ONLY JSON:\n"
        '{"images":[{"kind":"product|box|product_and_box|screenshot|sketch|logo|other",'
        '"product":{"id":"<PRODUCTS id or null>","from":"item|print|typed|null","name":"<the item in 1-4 words or null>",'
        '"count":<int or null>},"guess":["<PRODUCTS id>", "..."],'
        '"material":"glass|ceramic|metal|plastic|paper|fabric|other|null","fragile":true|false,'
        '"size_class":"phone|book|shoebox|large|null",'
        '"read":{"text":"<size numbers printed or written in the image, verbatim, else empty>","from":"label|ruler|listing|sketch|null"},'
        '"box":null or {"shape":"<a SHAPES key>","shape2":"<the next closest SHAPES key>","build":"folded|rigid",'
        '"trim":["ribbon|velvet|foil|magnetic|embossing"],"print_look":"none|logo|full",'
        '"finish":"none|gloss|matte|varnish|foil|other","board_colour":"kraft|white|other","board":"card|flute|corrugated|null"},'
        '"colour_hex":"#rrggbb or null"}]}\n'
        "Rules:\n"
        "- kind: exactly one of the listed words. box = any box or pack is shown (theirs, a competitor's, an inspiration), "
        "even when its print names the product; product_and_box = the item itself and a box; sketch = a drawing or dieline; "
        "screenshot = a listing page or app screen; logo = a logo or artwork; other = anything else.\n"
        "- box: fill it whenever any box or pack is visible (also when the product is printed on it).\n"
        "- product.id: the item they sell. from=item when the item itself is visible; from=print when words printed or "
        "written on the packaging or drawing name it (e.g. 'incense sticks', 'agarbatti', 'face serum', '200 ml candle'); "
        "from=typed when only the brand's message names it. Brand names alone do not count. If nothing names or shows "
        "it: null. Never stretch.\n"
        "- count: how many of the item are shown, else null.\n"
        "- guess: ONLY when product.id is null and a box is shown: up to 4 PRODUCTS ids that typically ship in a box of "
        "this shape, proportions and look, most likely first. Else [].\n"
        "- box.shape: decide by HOW IT OPENS and what it is made of, not by its print. box.shape2: when you are not sure, "
        "the next closest SHAPES key (another way it could open); null when the photo shows how it opens. SHAPES:\n" + shapes + "\n"
        "- box.build: rigid = thick (2-3 mm) greyboard walls wrapped in paper or fabric, hard square edges that do not "
        "flex, often a magnetic flap or a book-style lid. A folded paperboard or corrugated box is folded, even a premium "
        "printed lid-and-base box.\n"
        "- box.board: WHAT THE BOX IS MADE OF. Always answer it when a box is visible; decide from the whole box, "
        "not only a cut edge:\n"
        "  card = a mono carton: thin paperboard (under 1 mm), very sharp crisp folds and corners, smooth coated "
        "surface, light; shelf cartons for cosmetics, medicine, food, tea, perfume; tuck flaps with small dust flaps. "
        "The inside or back is plain grey or white board with no waves. A premium printed cosmetic box in two "
        "pieces (a lid lifting off a base, often with a card insert) is card too, unless its walls are thick "
        "greyboard (then build rigid).\n"
        "  corrugated = fluted board 2-5 mm thick: brown kraft or white liner, matte surface, slightly rounded or "
        "crushed edges and walls that bulge a little, waves visible at a cut edge; e-commerce mailers with thick "
        "rolled side walls, shipping cartons with flaps and tape, pizza boxes. Most mailer boxes are corrugated. "
        "Only call it corrugated when the walls look thick and soft-edged or waves show at an edge.\n"
        "  flute = corrugated board with a glossy full-colour printed sheet laminated on it: thick walls like "
        "corrugated but a printed, shiny surface.\n"
        "  null only when no box is visible. If unsure between card and corrugated, judge by wall thickness.\n"
        "- box.trim: only what you clearly see: ribbon or bow, velvet or fabric cover, foil (shiny metallic gold or "
        "silver print), magnetic flap, embossing. Else [].\n"
        "- print_look: none = plain, logo = a logo or 1-2 colour print, full = full-colour artwork. On a sketch or "
        "dieline, use what is written on it ('4-colour', 'CMYK' = full).\n"
        "- read.text: ONLY numbers with units that give the item's size, volume, weight or length, or a box's "
        "dimensions (e.g. '200 ml', '9 inches', '30 x 20 cm', '500 g'). Not doses (mg), not piece counts, not prices, "
        "not a size chart listing several box sizes. Else ''. Never estimate a size from how it looks.\n"
        "- size_class: only when product.id is null and an item is shown: phone = fits in a hand (up to about 16 cm), "
        "book = flat-ish up to about 28 cm, shoebox = up to about 35 cm and bulky, large = bigger. Else null.\n"
        "- colour_hex: a logo's main colour, else null.\n"
        "PRODUCTS: " + prods)


# A video the brand chose is read in the browser as 4 frames on one 2 x 2 picture (web/shared/util.js readVideo):
# one photo to the reader, seen from several angles (founder, 12 Dec 2026). Sound is not read.
VIDEO_NOTE = ("4 frames from the brand's video, in time order: top-left, top-right, bottom-left, bottom-right. "
              "It is ONE item or box seen as the video moves: describe it as one photo, using every frame (one may "
              "show how it opens, another a cut edge, a label or a size). Count items in the frame that shows the most.")


def read(images, text, H):
    """One call for the message's photos. {ok, why (no_key|cap|timeout|junk|error), images, model, usage, ms}."""
    t0 = time.time()
    if not H.llm.available():
        return {"ok": False, "why": "no_key", "images": []}
    content = [{"type": "text", "text": "The brand wrote: " + json.dumps(text or "(photo only)", ensure_ascii=False)
                + f"\n{len(images)} photo(s):"}]
    for n, im in enumerate(images[:2], 1):
        if im.get("video"):
            content.append({"type": "text", "text": f"Photo {n} is {VIDEO_NOTE}"})
        content.append({"type": "image_url", "image_url": {"url": im["data_url"], "detail": "high"}})
    try:
        H.llm.LAST.clear() if hasattr(H.llm, "LAST") else None
        out = H.llm.chat_json([{"role": "system", "content": prompt()}, {"role": "user", "content": content}],
                              max_tokens=TOKENS, timeout=TIMEOUT, temperature=0)
    except Exception as e:                           # timeouts, network, junk JSON: never break the chat
        why = "cap" if str(e).startswith("ai_cap") else \
            "timeout" if isinstance(e, TimeoutError) or "timed out" in str(e).lower() else \
            "junk" if "json" in str(e).lower() else "error"
        _log(f"failed ({why}): {type(e).__name__}: {str(e)[:120]}")
        return {"ok": False, "why": why, "images": [], "ms": int((time.time() - t0) * 1000)}
    raw, model = out if isinstance(out, tuple) else (out, None)
    usage = dict((getattr(H.llm, "LAST", None) or {}).get("usage") or {})
    ms = int((time.time() - t0) * 1000)
    pt, ct = usage.get("prompt_tokens") or 0, usage.get("completion_tokens") or 0
    inr = round((pt * 0.4 + ct * 1.6) / 1e6 * INR_PER_USD, 3)
    _log(f"{model} {len(images)} photo(s) {ms} ms, {pt} in / {ct} out tokens, ~Rs {inr}")
    imgs = clean(raw, len(images))
    kept = json.dumps(raw, ensure_ascii=False)[:2000]        # the model's own reply, kept as a regression fixture
    if imgs is None:
        return {"ok": False, "why": "junk", "images": [], "model": model, "usage": usage, "ms": ms, "raw": kept}
    return {"ok": True, "images": imgs, "model": model, "usage": {**usage, "inr": inr}, "ms": ms, "raw": kept}


def _log(msg):
    if not os.environ.get("QS_QUIET"):                # tests run quiet
        print("[vision] " + msg, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- the server's checks

def _txt(v, n):
    return re.sub(r"\s+", " ", str(v)).strip()[:n] if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""


def _one(v, allowed):
    return v if isinstance(v, str) and v in allowed else None


def clean(raw, n=2):
    """Only known kinds, ids and values survive; None when the reply isn't the shape we asked for.
    Reads the v2 reply (product {...}, box.shape) and, defensively, the older one (usecase_id, box.family / design),
    including a design code or family label in any of those slots."""
    if not isinstance(raw, dict) or not isinstance(raw.get("images"), list):
        return None
    nm_names = _not_made_names()
    out = []
    for im in raw["images"][:max(1, n)]:
        if not isinstance(im, dict):
            continue
        p = im.get("product") if isinstance(im.get("product"), dict) else {}
        if isinstance(im.get("product"), str):         # "product": "incense_sticks"
            p = {"id": im["product"]}
        uid = p.get("id") if p.get("id") is not None else im.get("usecase_id")
        e = usecases.get(uid) if isinstance(uid, str) else None
        if e and e.get("generic"):
            e = None
        name = " ".join(_txt(p.get("name") if p.get("name") is not None else im.get("name"), 40).split()[:4])
        if name.lower() in ("null", "none", "unknown"):
            name = ""
        cnt = p.get("count") if p.get("count") is not None else im.get("count")
        try:
            count = int(cnt) if cnt is not None and not isinstance(cnt, bool) else None
        except (TypeError, ValueError):
            count = None
        count = count if count and 1 <= count <= 48 else None
        material = _one(im.get("material"), MATERIALS)
        rd = im.get("read") if isinstance(im.get("read"), dict) else {}
        rtext = _size_text(_txt(rd.get("text"), 120))
        read_ = {"text": rtext, "from": _one(rd.get("from"), READ_FROM)} if re.search(r"\d", rtext) else None
        box = _clean_box(im.get("box"), nm_names) if isinstance(im.get("box"), dict) else None
        kind = _one(im.get("kind"), KINDS)
        if not kind:                                  # a kind we don't list ("cake"): keep what it showed
            if box:
                kind = "product_and_box" if e else "box"
            else:
                kind = "product" if (e or name) else "other"
        guess = []
        for g in im.get("guess") if isinstance(im.get("guess"), list) else []:
            ge = usecases.get(g) if isinstance(g, str) else None
            if ge and not ge.get("generic") and ge["id"] not in guess and (not e or ge["id"] != e["id"]):
                guess.append(ge["id"])
        hexv = im.get("colour_hex")
        out.append({"kind": kind, "usecase_id": e["id"] if e else None, "from": _one(p.get("from"), FROM),
                    "name": name, "count": count, "guess": guess[:4] if not e else [],
                    "material": material, "fragile": bool(im.get("fragile") is True) or material in FRAGILE_MATERIALS,
                    "read": read_, "size_class": _one(im.get("size_class"), SIZE_CLASSES), "box": box,
                    "colour_hex": hexv.lower() if isinstance(hexv, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", hexv) else None})
    return out


def _clean_box(bx, nm_names):
    """The box: a SHAPES key (or a design code / family label in any slot) -> family, designs best first, the next
    closest shape's designs, look, and what we don't make."""
    shape, fam, cands = _shape(bx.get("shape"))
    if not cands and not fam:                         # the older reply: family + design (a code may sit in either)
        f_ = _family(bx.get("family"))
        d = _design(bx.get("design"))
        if d and (d.get("family") not in _box_families() or (f_ and d["family"] != f_)):
            d = None                                  # a code from another family (or an insert): not trusted
        if not d and not f_:
            d = _design(bx.get("family"))             # "TUCK" in the family slot is the design
            d = d if d and d.get("family") in _box_families() else None
        fam = f_ or (d["family"] if d else None)
        cands = [d["code"]] if d else []
    s2, fam2, alt = _shape(bx.get("shape2"))
    if (s2 and s2 == shape) or (alt and alt[:1] == cands[:1]):
        fam2, alt = None, []
    nm = []
    found = list(bx.get("not_made") if isinstance(bx.get("not_made"), list) else [])
    if shape in SHAPE_NOT_MADE:
        found.append(SHAPE_NOT_MADE[shape])
    if str(bx.get("build") or "").lower() == "rigid":
        found.append("rigid box")
    for t in bx.get("trim") if isinstance(bx.get("trim"), list) else []:
        found.append(TRIM.get(str(t).strip().lower(), str(t)))
    fin = str(bx.get("finish") or "").strip().lower()
    if fin == "foil":
        found.append("foil")
    if bx.get("print_look") == "none":                # foil is a print: a plain box has none
        found = [x for x in found if "foil" not in str(x).lower()]
    for s_ in found:
        hit = canonical_not_made(_txt(s_, 40), nm_names)
        if hit and hit not in nm:
            nm.append(hit)
    box = {"shape": shape, "family": fam, "design": cands[0] if cands else None, "cands": cands,
           "alt_family": fam2, "alt": alt, "shape2": s2,
           "print_look": _one(bx.get("print_look"), PRINT_LOOKS),
           "finish": _one(FINISH_IN.get(fin, fin), FINISHES), "board_colour": _one(bx.get("board_colour"), BOARD_COLOURS),
           "not_made": nm}
    bd = BOARD_MATERIAL.get(str(bx.get("board") or "").strip().lower())
    box["board"] = str(bx.get("board") or "").strip().lower() or None
    if bd:                                         # thin card / printed flute / corrugated: made of (photo source)
        box.update(bd)
    keys = ("family", "design", "print_look", "finish", "board_colour", "not_made")
    if not any(box[k] for k in keys) and shape in (None, "unsure"):
        return None
    return box


def _shape(v):
    """(shape key or None, family or None, designs best first) for a SHAPES key, a design code or name, or a family."""
    if not isinstance(v, str) or not v.strip():
        return None, None, []
    key = re.sub(r"[\s-]+", "_", v.strip().lower())
    if key in SHAPES:
        fam, cands, _w = SHAPES[key]
        return key, fam, list(cands)
    d = _design(v)
    if d and d.get("family") in _box_families():
        return None, d["family"], [d["code"]]
    f = _family(v)
    if f:
        return None, f, [designs.FAMILIES[f]["hero"]]
    return None, None, []


def _family(v):
    """'mailer' or its label 'Mailer box' -> 'mailer'; anything else None."""
    if not isinstance(v, str):
        return None
    low = v.strip().lower()
    return next((k for k, f in _box_families().items() if low in (k, f["label"].lower())), None)


def _design(v):
    """'0427', '0427 Mailer box', 'tuck' or 'Mailer box' -> the catalogue design; anything else None."""
    if not isinstance(v, str) or not v.strip():
        return None
    v = v.strip()
    d = designs.get(v) or designs.get(v.split()[0]) or designs.get(v.upper()) or designs.get(v.split()[0].upper())
    if d:
        return d
    low = v.lower()
    return next((d for d in designs.DESIGNS.values() if d["name"].lower() == low), None)


_UNITS_RX = r"(ml|l|ltr|litre|g|gm|gms|grams?|kg|oz|fl|cm|mm|in|inch|inches|ft|\"|”|″)"


def _size_text(s):
    """The printed numbers we may use: lengths, volumes, weights, dimensions. Doses (mg), prices, bare counts and
    size charts (several box sizes, or dot leaders) are dropped."""
    if not s:
        return ""
    low = s.lower()
    if len(re.findall(r"\d\s*[x×*]\s*\d+(?:\.\d+)?\s*[x×*]\s*\d", low)) >= 2 or re.search(r"\.{4,}|…{2,}", low):
        return ""
    keep = []
    for seg in re.split(r"[;\n|]|,(?!\d)", s):
        sl = seg.lower()
        if re.search(r"\d\s*mg\b|%|₹|\brs\.?\s*\d|\bmrp\b|\$", sl):
            continue
        if not re.search(r"\d\s*" + _UNITS_RX + r"(?![a-z])|\d\s*[x×*]\s*\d", sl):
            continue
        keep.append(seg.strip())
    return "; ".join(keep)[:60]


def canonical_not_made(s, names=None):
    """'Rigid gift box' -> 'rigid box' (ask.UNSUPPORTED's own name); None for anything not on our list."""
    import ask
    low = (s or "").lower()
    if not low:
        return None
    for name, rx in ask.UNSUPPORTED:
        if rx.search(low) or name in low:
            return name
    return next((n for n in (names or _not_made_names()) if n in low), None)


# ---------------------------------------------------------------- size from what is printed in the photo

_UNIT = {"ml": ("ml", 1), "l": ("ml", 1000), "ltr": ("ml", 1000), "litre": ("ml", 1000), "g": ("g", 1),
         "gm": ("g", 1), "kg": ("g", 1000), "oz": ("ml", 29.6)}
_QTY = re.compile(r"(\d+(?:\.\d+)?)\s*(ml|ltr|litre|l|kg|gm|g|oz)\b")


def _amount(s):
    m = _QTY.search((s or "").lower())
    if not m:
        return None
    dim, k = _UNIT[m.group(2)]
    return dim, float(m.group(1)) * k


_LEN = {"mm": 1, "cm": 10, "in": 25.4, "inch": 25.4, "inches": 25.4, '"': 25.4, "”": 25.4, "″": 25.4}
_LEN_RX = r"(mm|cm|inches|inch|in(?![a-z])|\"|”|″)"
_DIMS = re.compile(r"(?:[lwhd]\s*[:=]?\s*)?(\d+(?:\.\d+)?)\s*(?:mm|cm|in)?\s*[x×*]\s*(?:[lwhd]\s*[:=]?\s*)?(\d+(?:\.\d+)?)\s*"
                   r"(?:mm|cm|in)?\s*[x×*]\s*(?:[lwhd]\s*[:=]?\s*)?(\d+(?:\.\d+)?)\s*" + _LEN_RX)


def _dims_mm(text):
    """'25 x 18 x 8 cm' / 'L 80 x W 60 x H 160 mm' -> [250, 180, 80] mm; None without a unit."""
    m = _DIMS.search((text or "").lower())
    if not m:
        return None
    k = _LEN[m.group(4)]
    d = [round(float(m.group(i)) * k, 6) for i in (1, 2, 3)]           # UNITS_MATRIX U2: exact
    return d if all(5 <= x <= 3000 for x in d) else None


def _length_mm(text):
    """The first single length printed: '9 inches (23 cm)' -> 228.6 mm. Not 'x' dimensions, not '4 in a box'."""
    low = (text or "").lower()
    for m in re.finditer(r"(?<![\d.])(\d+(?:\.\d+)?)\s*" + _LEN_RX, low):
        if m.group(2) == "in" and re.match(r"\s+(a|an|the|each|one|every|box|pack)\b", low[m.end():]):
            continue
        mm = float(m.group(1)) * _LEN[m.group(2)]
        if 10 <= mm <= 3000:
            return mm
    return None


def size_from_read(e, text, H, box=False):
    """{'variant': id} when the printed numbers name (or sit near) one of the product's sizes, {'my_dims': mm} for
    printed dimensions no preset fits ({'box_inner': mm} when they are a box's, from a sketch), else {}.
    A single printed length ('9 inches') picks the preset whose longest side is nearest (stick length -> pack size).
    Never from pixels."""
    if not text or not re.search(r"\d", text):
        return {}
    dims = _dims_mm(text) or H.spec.parse_text(text).get("product_dims")
    if box and dims and len(dims) == 3:              # numbers on a drawing are the box's inside size
        return {"box_inner": [float(x) for x in dims]}
    a = H_LP().answers_from_text(e, text)
    if "variant" in a:
        return {"variant": a["variant"]}
    q = usecases.question(e, "variant")
    got = _amount(text)
    if q and got:                                    # '250 ml' with presets 100 / 200 / 300 ml: the nearest one
        best = None
        for o in q["options"]:
            if not isinstance(o, dict):
                continue
            m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(ml|ltr|litre|l|kg|gm|g|oz)\s*", o["label"].lower())
            if not m:
                continue
            dim, k = _UNIT[m.group(2)]
            if dim != got[0]:
                continue
            ratio = max(got[1], float(m.group(1)) * k) / max(1e-6, min(got[1], float(m.group(1)) * k))
            if ratio <= 1.5 and (best is None or ratio < best[0]):
                best = (ratio, o["id"])
        if best:
            return {"variant": best[1]}
    if dims and len(dims) == 3:
        return {"my_dims": [float(x) for x in dims]}
    ln = _length_mm(text)
    if q and ln and not got:                         # '9 inches' sticks -> the pack whose longest side is nearest
        best = None
        for o in q["options"]:
            pd = o.get("product_dims_mm") if isinstance(o, dict) else None
            if not pd:
                continue
            ratio = max(ln, max(pd)) / max(1e-6, min(ln, max(pd)))
            if ratio <= 1.25 and (best is None or ratio < best[0]):
                best = (ratio, o["id"])
        if best:
            return {"variant": best[1]}
    return {}


def H_LP():
    import level_product
    return level_product


# ---------------------------------------------------------------- merging into the flows

def _usable(imgs):
    out = []
    for im in imgs or []:
        if im["kind"] == "other" and not im.get("box") and not im.get("usecase_id"):
            continue
        if im["kind"] == "logo" or im.get("box") or im.get("usecase_id") or \
                (im["kind"] in PRODUCT_KINDS and im["name"]):
            out.append(im)
    return out


def _entry_of(im):
    e = usecases.get(im["usecase_id"]) if im.get("usecase_id") else None
    if not e and im.get("name") and (im["kind"] in PRODUCT_KINDS or im.get("from") == "print"):
        e, _close = H_LP().match(im["name"])         # a name we know by rules (the model gave no id)
    return e


def products(imgs):
    """[(entry or None, image)] for the products shown, one per distinct product, in photo order. A product the model
    named counts on any kind of photo (the incense carton: kind box, product read from its print)."""
    out, seen = [], set()
    for im in _usable(imgs):
        e = _entry_of(im)
        if not e and im["kind"] not in PRODUCT_KINDS:
            continue                                  # a box with no product named: "What goes in it?"
        key = e["id"] if e else (im.get("name") or "").lower()
        if key and key not in seen:
            seen.add(key)
            out.append((e, im))
    return out


def _box_of(imgs):
    boxes = [im["box"] for im in _usable(imgs) if im.get("box")]
    return next((x for x in boxes if x.get("family") or x.get("design")), boxes[0] if boxes else None)


def _first_allowed(cands, fam, allowed):
    """The first of the shape's designs this factory makes, else its family's main design, else any in the family."""
    code = next((c for c in cands or [] if c in allowed), None)
    if code or not fam:
        return code
    hero = designs.FAMILIES[fam].get("hero")
    return hero if hero in allowed else next((c for c in allowed if (designs.get(c) or {}).get("family") == fam), None)


def _pin(box, allowed, text_design=None):
    """(design code or None, closest-for-not-made design or None, family we can't make or None)."""
    if text_design:
        return text_design, None, None
    if not box:
        return None, None, None
    import ask
    nm = box.get("not_made") or []
    cands = box.get("cands") or ([box["design"]] if box.get("design") else [])
    code = next((c for c in cands if c in allowed), None)
    if code:                                         # what we make instead is the box we pinned
        return code, (code if nm else None), None
    closest = None
    for name in nm:
        for rx, cs in ask.CLOSEST:
            if rx.search(name):
                closest = next((c["design"] for c in cs if "design" in c and c["design"] in allowed), None)
                if closest:
                    break
        if closest:
            break
    if closest:
        return closest, closest, None
    fam = box.get("family")
    if fam:
        alt = _first_allowed([], fam, allowed)
        return alt, None, (None if alt else FAMILY_PLURAL.get(fam, designs.FAMILIES[fam]["label"].lower()))
    return None, None, None


def _alt_code(box, allowed):
    """The design for the model's second-closest shape, at this factory (None when it gave none)."""
    if not box or not (box.get("alt") or box.get("alt_family")):
        return None
    return _first_allowed(box.get("alt"), box.get("alt_family"), allowed)


def _card(code):
    """A 'Which is closest?' card: our 3D drawing, the name and a 2-3 word reason."""
    d = designs.get(code)
    return {"label": re.sub(r"\s*\(FEFCO[^)]*\)", "", d["name"]), "design": code,
            "why": REASON.get(code) or "", "art": d.get("art_recipe") or {"r": "slotted"}, "art_dims": d.get("art_dims")}


def _chips(imgs, code, fam):
    """'What goes in it?': the model's guesses (checked against our ids), topped up with the products we recommend
    this design for (then its family), plus 'Something else'."""
    ids = []
    for im in imgs or []:
        for g in im.get("guess") or []:
            if g not in ids and usecases.get(g):
                ids.append(g)
    ids = ids[:4]
    if len(ids) < 3 and (code or fam):
        fam = fam or (designs.get(code) or {}).get("family")
        ranked = []
        for n, e in enumerate(usecases.load()):
            if e.get("generic"):
                continue
            for i, x in enumerate(e.get("designs") or []):
                if x["code"] == code:
                    ranked.append((i, n, e["id"]))
                elif fam and (designs.get(x["code"]) or {}).get("family") == fam:
                    ranked.append((10 + i, n, e["id"]))
        for _i, _n, uid in sorted(ranked):
            if uid not in ids and len(ids) < 4:
                ids.append(uid)
    return [{"label": usecases.get(u)["label"], "usecase": u} for u in ids] + \
        [{"label": SOMETHING_ELSE, "other": True}]


def _closest_look(box):
    import ask
    for name in box.get("not_made") or [] if box else []:
        for rx, cands in ask.CLOSEST:
            if rx.search(name):
                look = next((c for c in cands if "design" not in c and set(c) <= {"print_look", "finish"}), None)
                if look:
                    return look
    return {}


# a printed sheet laminated on flute is corrugated to a buyer (founder, 11 Dec 2026: Mono carton lists card cartons only)
BOARD_MATERIAL = {"card": {"material": "carton", "backing": "card"}, "flute": {"material": "corrugated"},
                  "corrugated": {"material": "corrugated"}}


def fit_material(box, allowed, routes):
    """The photo's material against this factory (founder, 12 Dec 2026: say clearly whether it is corrugated or a mono
    carton). A mono carton leads with the shape's card designs (made on flute where the factory only laminates); a
    shape with no carton version (a mailer read as thin card) stays corrugated. A pillow box is 'not made' only where
    the factory doesn't make one. A material the factory doesn't make is not applied. Rigid is rigid_box's."""
    if not box or box.get("material") == "rigid":
        return box
    out, routes = dict(box), list(routes or [])
    cands = list(out.get("cands") or ([out["design"]] if out.get("design") else []))
    card = lambda c: "card" in designs.materials_of(designs.get(c) or {})          # noqa: E731
    if out.get("shape") == "pillow" and "PILLOW" in allowed and "card" in routes:
        out["not_made"] = [n for n in out.get("not_made") or [] if n != "pillow box"]
        out.update(material="carton", backing="card")
    if out.get("material") == "carton":
        firsts = [c for c in cands if card(c)]
        if firsts and ("card" in routes or "litholam" in routes):
            cands = firsts + [c for c in cands if c not in firsts]
            if "card" not in routes:
                out["backing"] = "flute"
        else:
            # a mono carton the factory can't make as one: say so, then offer the box in corrugated (12 Dec 2026: a
            # cream box video at Lakeview, which makes no cartons, came back as "Lid-and-base box, corrugated" with
            # no word that the carton itself isn't made, and read as the AI getting the material wrong)
            # mailers and shippers are corrugated: a thin-card reading of one is a misread, switched without a word
            if (SHAPES.get(out.get("shape")) or (None,))[0] not in ("mailer", "shipping"):
                d = designs.get(cands[0]) if cands and ("card" in routes or "litholam" in routes) else None
                gone = "mono carton " + re.sub(r"\s*\(FEFCO[^)]*\)", "", d["name"]).lower() if d else "mono carton"
                nm = list(out.get("not_made") or [])
                out["not_made"] = nm + [gone] if gone not in nm else nm
            out["material"] = "corrugated"
            out.pop("backing", None)
    if out.get("material") == "corrugated" and "corrugated" not in routes:
        out.pop("material", None)
    out["cands"] = cands
    out["design"] = cands[0] if cands else out.get("design")
    return out


RIGID_SHAPE = ["R-BOOK", "R-LID", "R-LIDF"]       # SHAPES["rigid"] at a factory that makes rigid boxes


def rigid_box(box, allowed):
    """A rigid box in the photo (shape rigid, build rigid) at a factory that makes rigid boxes: the rigid design (the
    folded shape's rigid twin; magnetic -> book box), material rigid, and rigid / magnet / ribbon are no longer
    'not made'. Elsewhere the box is unchanged (closest folded box, 'We don't make rigid boxes')."""
    made = [c for c in allowed if designs.rigid_only(designs.get(c) or {})]
    nm = list(box.get("not_made") or [])
    if not made or not (box.get("shape") == "rigid" or "rigid box" in nm):
        return box
    cands = ["R-BOOK"] if "magnetic closure" in nm else []
    if box.get("shape") == "neck":
        cands = ["R-NECK"] + cands + RIGID_SHAPE
    elif box.get("shape") == "rigid":               # a drawer or neck read as the next closest shape leads
        cands += [{"drawer": "R-DRAW", "neck": "R-NECK"}.get(box.get("shape2"))] + RIGID_SHAPE
    else:
        fam = box.get("family")
        cands += [designs.rigid_twin(c) for c in box.get("cands") or []] + \
            [{"mailer": "R-BOOK", "lidbase": "R-LID", "sleeve": "R-DRAW"}.get(fam), "R-LID", "R-BOOK"]
    cands = [c for c in dict.fromkeys(cands) if c in made] or made
    out = {**box, "family": "rigid", "design": cands[0], "cands": cands, "alt": [], "alt_family": None,
           "material": "rigid", "backing": None}
    drop = {"rigid box"} | ({"magnetic closure"} if cands[0] == "R-BOOK" else set())
    if "ribbon" in nm and cands[0] != "R-BOOK":
        out["closure"] = "ribbon"
        drop.add("ribbon")
    out["not_made"] = [n for n in nm if n not in drop]
    return out


def _look(box):
    if not box:
        return {}
    out = {k: box[k] for k in ("material", "backing", "print_look", "finish", "board_colour", "closure") if box.get(k)}
    for k, v in _closest_look(box).items():
        out.setdefault(k, v)
    return out


FAMILY_PLURAL = {"mailer": "mailer boxes", "product": "product cartons", "shipping": "shipping cartons",
                 "lidbase": "lid and base boxes", "sleeve": "sleeves and drawers", "tray": "trays and displays"}


def _plural(t):
    if re.search(r"\bbox$", t):
        return t + "es"
    return t + "s" if re.search(r"(carton|mailer|tray|sleeve|closure)$", t) else t


def not_made_line(names, closest_label):
    """'We don't make rigid boxes. Closest: lid-and-base box.'"""
    if not names:
        return None
    things = [_plural(n) for n in names[:2]]
    s = "We don't make " + (things[0] if len(things) == 1 else f"{things[0]} or {things[1]}") + "."
    return s + (f" Closest: {closest_label}." if closest_label else "")


MATERIAL_WORDS = {"corrugated": "corrugated", "carton": "mono carton", "rigid": "rigid"}


def box_words(code, look):
    """'Mailer box · corrugated · full colour, matte': what it is, what it's made of, then the look."""
    d = designs.get(code) if code else None
    name = re.sub(r"\s*\(FEFCO[^)]*\)", "", d["name"]) if d else "Your box"
    mat = MATERIAL_WORDS.get(look.get("material"))
    if mat and mat not in name.lower():                 # 'Rigid lid and base box' already says rigid
        name += " · " + mat
    bits = [LOOK_WORDS[look["print_look"]]] if look.get("print_look") else []
    if look.get("finish") in FINISH_WORDS:
        bits.append(FINISH_WORDS[look["finish"]])
    return name + (" · " + ", ".join(bits) if bits else "")


def look_line(look):
    """'Full colour, matte, white board': the look alone, when the photo gave no box style."""
    bits = [LOOK_WORDS[look["print_look"]]] if look.get("print_look") else []
    bits += [FINISH_WORDS[look["finish"]]] if look.get("finish") in FINISH_WORDS else []
    bits += [look["board_colour"] + " board"] if look.get("board_colour") else []
    return _cap(", ".join(bits) or "Your look")


def _cap(s):
    return s[:1].upper() + s[1:] if s else s


def product_line(e, im, a, read_ok, estimated, name, count_photo, rt=""):
    """'200 ml candle jars · 4 per box · from your photo' / 'Candle jars · from your photo · size typical' /
    'Ceramic planter · size estimated'."""
    noun = (name or (im or {}).get("name") or e["label"]).strip()
    if estimated:
        return f"{_cap(noun)} · size estimated"
    v = usecases.variant(e, a)
    n = usecases.count(e, a)
    parts = []
    if read_ok and a.get("my_dims"):
        parts.append(_cap(noun) + " · " + "×".join(f"{x / 10:g}" for x in a["my_dims"]) + " cm")
    elif read_ok and _length_mm(rt) and not _amount(rt) and not _dims_mm(rt) and not a.get("my_dims"):
        # a printed length picked the pack ('9 inches' -> 20 sticks): say what was printed, not the preset
        m = re.search(r"(?<![\d.])(\d+(?:\.\d+)?)\s*" + _LEN_RX, rt.lower())
        parts.append(_cap(noun) + " · " + (m.group(1) + " " + {"in": "in", "inch": "in", "inches": "in", '"': "in",
                                                               "”": "in", "″": "in"}.get(m.group(2), m.group(2))))
    elif read_ok and a.get("box_inner"):            # a drawing's box size
        parts.append(_cap(noun) + " · " + "×".join(f"{x / 10:g}" for x in a["box_inner"]) + " cm box")
    elif read_ok:
        parts.append(f"{v['label']} {noun.lower()}")
    else:
        parts.append(_cap(noun))
    if count_photo and n > 1:
        parts.append(f"{n} per box")
    parts.append("from your photo")
    if not read_ok:
        parts.append("size typical")
    return " · ".join(parts)


def _snap(f, keys):
    return {k: (copy.deepcopy(f[k]) if k in f else None) for k in keys}


BOX_SNAP = ("design", "family", "style", "inner_dims", "material", "backing", "print_look", "finish", "board_colour",
            "closure",
            "print_method",
            "print_colours", "coverage")


def mark(b, H, sets):
    """Set these fields from the photo (source "photo"), also when the value is already ours (a preset)."""
    H.apply_set(b, sets, "photo")
    f = b.get("fields") or {}
    keys = set(sets) | ({"family", "style"} if "design" in sets else set())
    for k in keys:
        if k in f and f[k].get("source") in ("preset", "suggested", None):
            f[k]["source"] = "photo"


def _makeable_look(b, H, look):
    """The look keys this factory can make on this brief (one at a time, in order)."""
    import ask
    import level_look
    try:
        P = level_look.Pricer(b, H)
    except Exception:
        P = None
    ok = {}
    for k, v in look.items():
        if k == "backing" and "material" in look and "material" not in ok:
            continue                                  # a backing only with the material it belongs to
        if ask._makeable(P, {**ok, k: v}):
            ok[k] = v
    return ok


def _respond(row, b, H, level, focus, text, images, reading, outcome, *, line, applied=None, before=None,
             go=None, usecase=None, unmet=None, not_made=None, tail=None, change=None, choices=None, fail=False,
             labels=None, lead=None):
    applied = applied or {}
    unmet = unmet or []
    if level in ("L3", "L4", "review") and go and go.get("level") != level:
        go = None                                     # mid-funnel: the changes land where they belong; the brand stays
    # lead: the question over the choices ("What goes in it?", "Which is closest?"), shown after the applied line
    photo = {"line": line, "not_made": not_made, "tail": tail, "change": change, "choices": choices or [],
             "lead": lead, "fail": fail}
    result = {"applied": applied, "labels": labels or [line], "before": before or {}, "reply": line, "go": go,
              "unmet": unmet, "suggestions": [], "photo": photo, "vision": reading}
    first = unmet[0] if unmet else None
    aid = H.db.ask_add(row["id"], b.get("maker_id"), level, focus, text, [i["url"] for i in images], [], result,
                       "llm" if (reading or {}).get("model") else "rules", (reading or {}).get("model"), outcome,
                       first["kind"] if first else None, first["tag"] if first else None)
    H.db.brief_put(row["id"], b)
    out = {"ask_id": aid, "engine": "llm", "model": (reading or {}).get("model"), "outcome": outcome,
           "applied": applied, "assumed": {}, "labels": labels or [line], "before": before or {}, "suggestions": [],
           "alternatives": [], "jump": [], "go": go, "unmet": unmet, "reply": line, "photo": photo,
           "factory": b.get("maker_name"), "brief": H.brief_view(H.db.brief_get(row["id"]), with_messages=False)}
    if usecase:
        out["usecase"] = usecase
    return out


def unread(row, b, H, level, focus, text, images):
    """'Couldn't spot a product or box. What do you ship?' (the merge failed, nothing typed)."""
    return _respond(row, b, H, level, focus, text, images, None, "photo_unread", line=NOT_SEEN, fail=True)


def _stored(pick, row, H):
    """(the reading, the photo answer it gave) of an earlier photo answer on this brief."""
    a = H.db.ask_get(int(pick.get("ask") or 0)) if str(pick.get("ask") or "").isdigit() else None
    if not a or a["brief_id"] != row["id"]:
        raise H.ApiError(404, "That photo answer has expired")
    res = a.get("result") or {}
    return res.get("vision") or {}, res.get("photo") or {}


def handle(row, b, H, level, text, images, raw, focus, pick=None):
    """The photo(s) in this message, merged into the product path or the box path. None: let the words carry on.
    pick: a tap on an earlier photo answer, no new AI call: {ask, pick: i} (which product), {ask, usecase: id}
    ("What goes in it?") or {ask, design: code} ("Which is closest?")."""
    import ask
    LP = H_LP()
    forced_design = forced_uc = None
    if pick is not None:
        reading, shown = _stored(pick, row, H)
        offered = shown.get("choices") or []
        text = ""
        if pick.get("design") is not None:
            if pick["design"] not in [c.get("design") for c in offered]:
                raise H.ApiError(400, "Pick one of the boxes shown")
            forced_design = pick["design"]
            text = reading.get("typed") or ""         # their words still count after the tap
        elif pick.get("usecase") is not None:
            if pick["usecase"] not in [c.get("usecase") for c in offered] or not usecases.get(pick["usecase"]):
                raise H.ApiError(400, "Pick one of the products shown")
            forced_uc = pick["usecase"]
    else:
        if not H.llm.available():
            if text:
                return None
            capped = H.llm.key() if hasattr(H.llm, "key") else False   # a key, so the daily cap switched it off
            return _respond(row, b, H, level, focus, text, images, None, "photo_unread",
                            line=CAPPED if capped else NO_KEY, fail=True)
        reading = read(images, text, H)
        if text:
            reading["typed"] = text[:300]
    imgs = reading.get("images") if reading.get("ok") else []
    usable = _usable(imgs)
    if not usable:
        if text:
            return None
        line = CAPPED if reading.get("why") == "cap" else NOT_SEEN    # over the daily AI cap: say so, rules carry on
        return _respond(row, b, H, level, focus, text, images, reading, "photo_unread", line=line, fail=True)

    f = b.setdefault("fields", {})
    allowed = LP._allowed(b, H)
    prods = products(imgs)
    box = _box_of(imgs)
    if box:                                           # a rigid box at a factory that makes them (RIGID_SPEC §4)
        box = rigid_box(box, allowed)
        box = fit_material(box, allowed, ask._routes(b, H))
    text_design = None
    for x in (raw or {}).get("matches") or []:          # "a mailer like this": their words name the box
        c = x["id"][7:]
        if x["confidence"] >= ask.APPLY_AT and x["id"].startswith("design:") and c in allowed and not \
                re.search(r"(?<![\d.])0?" + re.escape(c.lstrip("0")) + r"\s*(ml|ltr|l|gm|g|kg|cm|mm|oz|in)\b",
                          (text or "").lower()):          # '300 ml' is a size, not FEFCO 0300
            text_design = c
            break
    code, closest, fam_gone = _pin(box, allowed, text_design)
    if forced_design and forced_design in allowed:     # "Which is closest?": the brand's tap pins it
        code, closest, fam_gone = forced_design, None, None
    look = _look(box)
    unmet, nm_line = [], None
    nm_names = list((box or {}).get("not_made") or [])
    unmet = [{"text": n, "tag": n, "kind": "not_in_catalogue"} for n in nm_names]       # logged for our demand data
    if fam_gone:
        nm_names.append(fam_gone)
        unmet.append({"text": fam_gone, "tag": fam_gone, "kind": "not_offered"})
    if nm_names:
        d = designs.get(closest) if closest else None
        lab = re.sub(r"\s*\(FEFCO[^)]*\)", "", d["name"]).lower() if d else None
        if not lab and _closest_look(box):
            lab = box_words(None, _closest_look(box)).split(" · ", 1)[-1]
        nm_line = not_made_line(nm_names, lab)
    logo_notes = [im["colour_hex"] for im in usable if im["kind"] == "logo" and im.get("colour_hex")]

    # which product: typed words first, then a tap, then the photo, then the product already on the brief (box photos)
    te = None
    if text and not text_design:
        te, tclose = LP.match(text)
        if not te and tclose:
            ids = {e["id"] for e, _im in prods if e}
            te = next((c for c in tclose if c["id"] in ids), tclose[0])
    chosen, source = None, None
    if te:
        chosen, source = (te, next((im for e, im in prods if e and e["id"] == te["id"]), None)), "text"
    elif forced_uc:
        chosen, source = (usecases.get(forced_uc), None), "tap"
    elif pick is not None and pick.get("pick") is not None:
        try:
            i = int(pick.get("pick"))
        except (TypeError, ValueError):
            i = -1
        if not 0 <= i < len(prods):
            raise H.ApiError(400, "Pick one of the products shown")
        chosen, source = prods[i], "photo"
    elif len(prods) >= 2:
        choices = [{"label": _cap((im.get("name") or (e or {}).get("label") or "Product")), "pick": i}
                   for i, (e, im) in enumerate(prods[:4])]
        return _respond(row, b, H, level, focus, text, images, reading, "suggested", line=WHICH, choices=choices)
    elif prods:
        chosen, source = prods[0], "photo"
    elif box and (code or (look and not fam_gone)) and usecases.get((b.get("usecase") or {}).get("id")):
        chosen, source = (usecases.get(b["usecase"]["id"]), None), "brief"     # a box for the product on screen

    # "Which is closest?": only when the model's top two shapes are different families at this factory. A product we
    # know settles it when one of the two is a box we recommend for it (no question).
    if code and not forced_design and not text_design and not nm_names:
        alt = _alt_code(box, allowed)
        if alt and alt != code and designs.get(alt)["family"] != designs.get(code)["family"]:
            e0 = chosen[0] if chosen else None
            recs = [d["code"] for d in (e0 or {}).get("designs") or []]
            if e0 and not e0.get("generic") and code not in recs and alt in recs:
                code = alt
            elif not (e0 and not e0.get("generic") and code in recs):
                return _respond(row, b, H, level, focus, text, images, reading, "suggested", line=CLOSEST_Q,
                                lead=CLOSEST_Q, choices=[_card(code), _card(alt)])

    for hx in logo_notes:                              # logos: later; for now the colour goes to the factory as a note
        b.setdefault("unmet", []).append({"text": f"Logo colour {hx}", "tag": f"logo colour {hx}", "kind": "note",
                                          "level": level, "verbatim": text, "at": int(time.time()),
                                          "images": [i["url"] for i in images]})
    if logo_notes:
        ask._mirror_notes(b)

    if chosen:
        return _product(row, b, H, level, focus, text, images, reading, chosen, source, code, look, unmet, nm_line,
                        tapped=bool(forced_design))
    if box and (code or (look and not fam_gone)):
        return _box(row, b, H, level, focus, text, images, reading, code, look, unmet, nm_line,
                    chips=_chips(imgs, code, (box or {}).get("family")))
    if nm_line:
        return _respond(row, b, H, level, focus, text, images, reading, "unmet", line=nm_line, unmet=unmet,
                        not_made=None, lead=WHAT_GOES, choices=_chips(imgs, None, None))
    if text:                                          # only a logo: noted, and their words carry on
        return None
    if logo_notes or any(im["kind"] == "logo" for im in usable):
        return _respond(row, b, H, level, focus, text, images, reading, "noted", line="Logo noted", tail=WHAT_GOES)
    return _respond(row, b, H, level, focus, text, images, reading, "photo_unread", line=NOT_SEEN, fail=True)


def _own_pack(im):
    """The product and its box in one photo (shown together, or the product printed on the box): the brand's own pack."""
    return bool(im and im.get("box") and (im["kind"] == "product_and_box" or im.get("from") == "print"))


def _product(row, b, H, level, focus, text, images, reading, chosen, source, code, look, unmet, nm_line, tapped=False):
    LP = H_LP()
    e, im = chosen
    f = b.setdefault("fields", {})
    keys = set(LP.PRODUCT_KEYS) | set(LP.BOX_KEYS) | {"style"} | set(BOX_SNAP)
    before = _snap(f, keys)
    before["__usecase"] = copy.deepcopy(b.get("usecase")) if b.get("usecase") else None
    old = b.get("usecase") or {}
    answers, photo_keys, overrides = {}, set(), None
    estimated, name, read_ok = False, None, False
    said = LP.answers_from_text(e, text) if (text and e) else {}
    same = bool(e) and old.get("id") == e["id"]
    if source in ("brief", "tap") and same:             # a box photo for the product already on the brief
        answers = dict(old.get("answers") or {})
        photo_keys = set(old.get("photo") or [])
    elif e and im:                                      # the photo shows this product
        rt = (im.get("read") or {}).get("text") or ""
        sketch = im["kind"] == "sketch" or (im.get("read") or {}).get("from") == "sketch"
        sz = size_from_read(e, rt, H, box=sketch) if not ({"variant", "my_dims", "box_inner"} & set(said)) else {}
        if sz:
            answers.update(sz)
            photo_keys |= set(sz)
            read_ok = True
        cq = usecases.question(e, "count")
        if im.get("count") and cq and "count" not in said and im["kind"] in PRODUCT_KINDS and im.get("from") != "print" \
                and im["count"] <= max(int(o) for o in cq["options"]):   # items shown, not '18 sticks' on a pack
            answers["count"] = im["count"]
            photo_keys.add("count")
        if im.get("fragile") and "fragility" not in said:
            overrides = {"fragility": "high"}
            photo_keys.add("fragility")
    elif not e and im:                                  # a product we don't list: size class, tagged Estimated
        e = usecases.get(LP.GENERIC_ID)
        estimated, name = True, (im.get("name") or "Your product")
        if im.get("size_class"):
            answers["variant"] = im["size_class"]
        sz = size_from_read(e, (im.get("read") or {}).get("text") or "", H)
        if sz.get("my_dims"):
            answers["my_dims"] = sz["my_dims"]
            photo_keys.add("my_dims")
            read_ok = True
        if im.get("fragile"):
            overrides = {"fragility": "high"}
            photo_keys.add("fragility")
    elif source == "tap":                               # "What goes in it?": the box's sketch numbers, if any
        rd = next((x for x in (reading.get("images") or []) if x.get("read") and (
            x["kind"] == "sketch" or x["read"].get("from") == "sketch")), None)
        sz = size_from_read(e, rd["read"]["text"], H, box=True) if rd else {}
        if sz.get("box_inner"):
            answers["box_inner"] = sz["box_inner"]
            photo_keys.add("box_inner")
            read_ok = True
    # the photo's box: pinned when it is one we recommend for this product, the brand's own pack, or the box came
    # first ("What goes in it?"); an inspiration we wouldn't pick becomes an extra card ("Like your photo")
    style = None
    recs = [d["code"] for d in e.get("designs") or []]
    if code and not tapped and source not in ("brief", "tap") and not e.get("generic") and code not in recs \
            and not _own_pack(im) and not (source == "text" and _box_typed(reading)):
        style, code = code, None
    own = set(said)
    if same and source not in ("brief", "tap"):         # a new photo of the product on screen: their answers stay
        own |= set(old.get("own") or [])
        answers = {**(old.get("answers") or {}), **{k: v for k, v in answers.items() if k not in own}}
        photo_keys = (set(old.get("photo") or []) | photo_keys) - own
        if overrides and "fragility" in own:
            overrides = None
    answers.update(said)
    LP.apply(b, H, e["id"], answers, close=[], estimated=estimated, name=name, overrides=overrides,
             own=sorted(own) if source != "brief" else None, photo=sorted(photo_keys),
             photo_product=(source == "photo") if source != "brief" else None,
             photo_design=code or ("" if style else None), photo_style=style)
    qty = H.spec.parse_text(text).get("quantity") if text else None
    if qty:
        H.spec.set_fields(b, {"quantity": qty}, "chat")
    applied = {"usecase": e["id"]}
    look_ok = _makeable_look(b, H, look) if look else {}
    if look_ok:
        mark(b, H, look_ok)
        applied.update(look_ok)
    if code:
        applied["design"] = code
    uc = b["usecase"]
    a = usecases.resolve(e, uc.get("answers"))
    box_part = ((box_words(code, look_ok).replace(" · ", ", ", 1) if code else look_line(look_ok)) + " · like your photo"
                if (code or look_ok) else "")
    if source == "brief":                               # the box style only when the photo gave one
        line = (box_words(code, look_ok) if code else look_line(look_ok)) + " · like your photo"
    elif source == "tap":                               # they said what goes in their box
        line = e["label"] + (" · " + box_part if box_part else "")
    elif source == "text" and not im:                   # their words named the product; the photo gave the look
        line = e["label"] + (" · " + box_part if box_part else "")
    else:
        line = product_line(e, im, a, read_ok, estimated, name, "count" in photo_keys,
                            ((im or {}).get("read") or {}).get("text") or "")
        if box_part:
            line = line.replace(" · from your photo", "") + " · " + box_part
    return _respond(row, b, H, level, focus, text, images, reading, "applied", line=line, applied=applied,
                    before=before, go={"level": "P", "focus": None}, usecase=e["id"], unmet=unmet, not_made=nm_line,
                    change={"level": "P", "focus": "product_dims" if source not in ("brief", "tap") else "design"})


def _box_typed(reading):
    """Their words asked for a box like the photo's ('a box like this'): then the photo's box is pinned."""
    return bool(re.search(r"\blike (this|these|that|the photo|my photo|in the photo)\b|\bsame (box|style)\b",
                          (reading.get("typed") or "").lower()))


def _box(row, b, H, level, focus, text, images, reading, code, look, unmet, nm_line, chips=None):
    f = b.setdefault("fields", {})
    pn = (f.get("product_name") or {}).get("value")
    if pn:                                            # a product is already known: the use-case funnel, box pinned
        e, close = H_LP().match(pn)
        e = e or (close[0] if close else None)
        if e:
            return _product(row, b, H, level, focus, text, images, reading, (e, None), "brief", code, look, unmet,
                            nm_line)
    before = _snap(f, BOX_SNAP)
    sets = {}
    if code:
        sets["design"] = code
        sets["family"] = designs.get(code)["family"]
    sk = next((x for x in (reading.get("images") or []) if x.get("read") and (
        x["kind"] == "sketch" or x["read"].get("from") == "sketch")), None)
    dims = _dims_mm(sk["read"]["text"]) if sk else None
    if dims:                                          # a drawing's numbers are the box's inside size
        sets["inner_dims"] = dims
    if sets:
        mark(b, H, sets)
    look_ok = _makeable_look(b, H, look) if look else {}
    if look_ok:
        mark(b, H, look_ok)
    applied = {**sets, **look_ok}
    eff, _ = H.spec.effective(b)
    cur = code or eff.get("design")
    line = (box_words(cur, look_ok) if cur else look_line(look_ok)) + " · like your photo"
    ask_what = not eff.get("product_name")
    return _respond(row, b, H, level, focus, text, images, reading, "applied", line=line, applied=applied,
                    # no product yet: stay in the use-case funnel and ask what goes in it (tap chips); the box waits,
                    # pinned, for the product path ("Your box") that their answer opens
                    before=before, go=None if ask_what else ({"level": "L2", "focus": None} if cur else None),
                    unmet=unmet, not_made=nm_line, lead=WHAT_GOES if ask_what else None,
                    choices=chips if ask_what else None,
                    change={"level": "L2", "focus": "design"} if cur else None)

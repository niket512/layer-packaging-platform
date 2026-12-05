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

KINDS = ("product", "box", "product_and_box", "screenshot", "logo", "other")
PRODUCT_KINDS = ("product", "product_and_box", "screenshot")
MATERIALS = ("glass", "ceramic", "metal", "plastic", "paper", "fabric", "other")
FRAGILE_MATERIALS = ("glass", "ceramic")
READ_FROM = ("label", "ruler", "listing", "sketch")
SIZE_CLASSES = ("phone", "book", "shoebox", "large")
PRINT_LOOKS = ("none", "logo", "full")
FINISHES = ("none", "gloss_lam", "matte_lam", "varnish")
BOARD_COLOURS = ("kraft", "white")
EXTRA_NOT_MADE = ("foil", "pillow box")             # with ask.UNSUPPORTED's names: what we tell the model we don't make
TIMEOUT, TOKENS = 15, 700
INR_PER_USD = 88

NOT_SEEN = "Couldn't spot a product or box. What do you ship?"
NO_KEY = "Photos need our AI, which is off here. Type what you ship."
CAPPED = "We've read a lot of photos today. Type what you ship and we'll carry on."
WHICH = "Which one is this box for?"
WHAT_GOES = "What goes in it?"
LOOK_WORDS = {"none": "plain", "logo": "logo print", "full": "full colour"}
FINISH_WORDS = {"gloss_lam": "gloss", "matte_lam": "matte", "varnish": "varnish"}


# ---------------------------------------------------------------- the call

def _not_made_names():
    import ask
    return [n for n, _rx in ask.UNSUPPORTED] + list(EXTRA_NOT_MADE)


def _box_families():
    return {k: f for k, f in designs.FAMILIES.items() if k != "insert"}


def prompt():
    prods = "; ".join(f"{e['id']}={e['label']}" for e in usecases.load() if not e.get("generic"))
    fams = []
    for k, f in _box_families().items():
        ds = ", ".join(f"{d['code']} {d['name']}" for d in designs.DESIGNS.values() if d.get("family") == k)
        fams.append(f"{k} ({f['label']}): {ds}")
    return (
        "You look at photos a D2C brand sent while ordering a custom corrugated box from us. Describe each photo, "
        "in the order given. Reply ONLY JSON: "
        '{"images":[{"kind":"product|box|product_and_box|screenshot|logo|other","usecase_id":"<id from PRODUCTS or null>",'
        '"name":"<the item in 1-4 words>","count":<int or null>,"material":"glass|ceramic|metal|plastic|paper|fabric|other|null",'
        '"fragile":true|false,"read":{"text":"<size numbers printed or written in the image>","from":"label|ruler|listing|sketch|null"},'
        '"size_class":"phone|book|shoebox|large|null","box":{"family":"' + "|".join(_box_families()) + '|null",'
        '"design":"<a code from DESIGNS, e.g. 0427, or null>",'
        '"print_look":"none|logo|full|null","finish":"none|gloss_lam|matte_lam|varnish|null","board_colour":"kraft|white|null",'
        '"not_made":["..."]} or null,"colour_hex":"#rrggbb or null"}]}\n'
        "Rules:\n"
        "- kind: product = the item they sell; box = a box or packaging (theirs, a competitor's or an inspiration); "
        "product_and_box = both clearly shown; screenshot = a listing page or app screen; logo = a logo or artwork; "
        "other = anything else (people, rooms, unrelated documents).\n"
        "- usecase_id: the PRODUCTS id that is this item, else null. Do not stretch.\n"
        "- count: how many of the item are shown, else null.\n"
        "- read.text: ONLY numbers with units printed or written in the image that give the item's size, volume or "
        "weight (e.g. '200 ml', '30 x 20 cm', '500 g'), else ''. Never estimate a size from how the item looks.\n"
        "- size_class: only when usecase_id is null: phone = fits in a hand (up to about 16 cm), book = flat-ish up to "
        "about 28 cm, shoebox = up to about 35 cm and bulky, large = bigger. Else null.\n"
        "- box: null unless a box or packaging is visible. design: the closest code in that family. print_look: none = "
        "plain, logo = a logo or 1-2 colour print, full = full-colour artwork. board_colour: kraft = brown, white = white. "
        "not_made: what the box has from NOT_MADE, else [].\n"
        "- colour_hex: a logo's main colour, else null.\n"
        "PRODUCTS: " + prods + "\n"
        "FAMILIES and DESIGNS: " + " | ".join(fams) + "\n"
        "NOT_MADE: " + ", ".join(_not_made_names()))


def read(images, text, H):
    """One call for the message's photos. {ok, why (no_key|cap|timeout|junk|error), images, model, usage, ms}."""
    t0 = time.time()
    if not H.llm.available():
        return {"ok": False, "why": "no_key", "images": []}
    content = [{"type": "text", "text": "The brand wrote: " + json.dumps(text or "(photo only)", ensure_ascii=False)
                + f"\n{len(images)} photo(s):"}]
    for im in images[:2]:
        content.append({"type": "image_url", "image_url": {"url": im["data_url"], "detail": "high"}})
    try:
        H.llm.LAST.clear() if hasattr(H.llm, "LAST") else None
        out = H.llm.chat_json([{"role": "system", "content": prompt()}, {"role": "user", "content": content}],
                              max_tokens=TOKENS, timeout=TIMEOUT)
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
    """Only known kinds, ids and values survive; None when the reply isn't the shape we asked for."""
    if not isinstance(raw, dict) or not isinstance(raw.get("images"), list):
        return None
    nm_names = _not_made_names()
    out = []
    for im in raw["images"][:max(1, n)]:
        if not isinstance(im, dict):
            continue
        uid = im.get("usecase_id")
        e = usecases.get(uid) if isinstance(uid, str) else None
        if e and e.get("generic"):
            e = None
        name = " ".join(_txt(im.get("name"), 40).split()[:4])
        try:
            count = int(im.get("count")) if im.get("count") is not None and not isinstance(im.get("count"), bool) else None
        except (TypeError, ValueError):
            count = None
        count = count if count and 1 <= count <= 48 else None
        material = _one(im.get("material"), MATERIALS)
        rd = im.get("read") if isinstance(im.get("read"), dict) else {}
        rtext = _txt(rd.get("text"), 60)
        read_ = {"text": rtext, "from": _one(rd.get("from"), READ_FROM)} if re.search(r"\d", rtext) else None
        box = None
        bx = im.get("box") if isinstance(im.get("box"), dict) else None
        if bx:
            fam = _family(bx.get("family"))
            d = _design(bx.get("design"))
            if d and (d.get("family") not in _box_families() or (fam and d["family"] != fam)):
                d = None                             # a code from another family (or an insert): not trusted
            fam = fam or (d["family"] if d else None)
            nm = []
            for s in bx.get("not_made") if isinstance(bx.get("not_made"), list) else []:
                hit = canonical_not_made(_txt(s, 40), nm_names)
                if hit and hit not in nm:
                    nm.append(hit)
            box = {"family": fam, "design": d["code"] if d else None,
                   "print_look": _one(bx.get("print_look"), PRINT_LOOKS), "finish": _one(bx.get("finish"), FINISHES),
                   "board_colour": _one(bx.get("board_colour"), BOARD_COLOURS), "not_made": nm}
            if not any(v for v in box.values()):
                box = None
        kind = _one(im.get("kind"), KINDS) or "other"
        hexv = im.get("colour_hex")
        out.append({"kind": kind, "usecase_id": e["id"] if e else None, "name": name, "count": count,
                    "material": material, "fragile": bool(im.get("fragile") is True) or material in FRAGILE_MATERIALS,
                    "read": read_, "size_class": _one(im.get("size_class"), SIZE_CLASSES), "box": box,
                    "colour_hex": hexv.lower() if isinstance(hexv, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", hexv) else None})
    return out


def _family(v):
    """'mailer' or its label 'Mailer box' -> 'mailer'; anything else None."""
    if not isinstance(v, str):
        return None
    low = v.strip().lower()
    return next((k for k, f in _box_families().items() if low in (k, f["label"].lower())), None)


def _design(v):
    """'0427', '0427 Mailer box' or 'Mailer box' -> the catalogue design; anything else None."""
    if not isinstance(v, str) or not v.strip():
        return None
    v = v.strip()
    d = designs.get(v) or designs.get(v.split()[0])
    if d:
        return d
    low = v.lower()
    return next((d for d in designs.DESIGNS.values() if d["name"].lower() == low), None)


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


def size_from_read(e, text, H):
    """{'variant': id} when the printed numbers name (or sit near) one of the product's sizes, {'my_dims': mm} for
    printed dimensions no preset fits, else {}. Never from pixels."""
    if not text or not re.search(r"\d", text):
        return {}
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
    dims = H.spec.parse_text(text).get("product_dims")
    if dims and len(dims) == 3:
        return {"my_dims": [float(x) for x in dims]}
    return {}


def H_LP():
    import level_product
    return level_product


# ---------------------------------------------------------------- merging into the flows

def _usable(imgs):
    out = []
    for im in imgs or []:
        if im["kind"] == "other" and not im.get("box"):
            continue
        if im["kind"] == "logo" or im.get("box") or (im["kind"] in PRODUCT_KINDS and (im["usecase_id"] or im["name"])):
            out.append(im)
    return out


def _entry_of(im):
    e = usecases.get(im["usecase_id"]) if im.get("usecase_id") else None
    if not e and im.get("name"):
        e, _close = H_LP().match(im["name"])         # a name we know by rules (the model gave no id)
    return e


def products(imgs):
    """[(entry or None, image)] for the products shown, one per distinct product, in photo order."""
    out, seen = [], set()
    for im in _usable(imgs):
        if im["kind"] not in PRODUCT_KINDS:
            continue
        e = _entry_of(im)
        key = e["id"] if e else (im.get("name") or "").lower()
        if key and key not in seen:
            seen.add(key)
            out.append((e, im))
    return out


def _box_of(imgs):
    boxes = [im["box"] for im in _usable(imgs) if im.get("box")]
    return next((x for x in boxes if x.get("family") or x.get("design")), boxes[0] if boxes else None)


def _pin(box, allowed, text_design=None):
    """(design code or None, closest-for-not-made design or None, family we can't make or None)."""
    if text_design:
        return text_design, None, None
    if not box:
        return None, None, None
    import ask
    closest = None
    for name in box.get("not_made") or []:
        for rx, cands in ask.CLOSEST:
            if rx.search(name):
                closest = next((c["design"] for c in cands if "design" in c and c["design"] in allowed), None)
                if closest:
                    break
        if closest:
            break
    fam = box.get("family")
    code = box.get("design")
    if code and code in allowed:                     # what we make instead is the box we pinned
        return code, (code if box.get("not_made") else None), None
    if closest:
        return closest, closest, None
    if fam:
        hero = designs.FAMILIES[fam].get("hero")
        if hero in allowed:
            return hero, None, None
        alt = next((c for c in allowed if (designs.get(c) or {}).get("family") == fam), None)
        return alt, None, (None if alt else FAMILY_PLURAL.get(fam, designs.FAMILIES[fam]["label"].lower()))
    return None, None, None


def _closest_look(box):
    import ask
    for name in box.get("not_made") or [] if box else []:
        for rx, cands in ask.CLOSEST:
            if rx.search(name):
                look = next((c for c in cands if "design" not in c and set(c) <= {"print_look", "finish"}), None)
                if look:
                    return look
    return {}


def _look(box):
    if not box:
        return {}
    out = {k: box[k] for k in ("print_look", "finish", "board_colour") if box.get(k)}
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


def box_words(code, look):
    """'Mailer box · full colour, matte'."""
    d = designs.get(code) if code else None
    name = re.sub(r"\s*\(FEFCO[^)]*\)", "", d["name"]) if d else "Your box"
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


def product_line(e, im, a, read_ok, estimated, name, count_photo):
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


BOX_SNAP = ("design", "family", "style", "inner_dims", "print_look", "finish", "board_colour", "print_method",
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
        if ask._makeable(P, {**ok, k: v}):
            ok[k] = v
    return ok


def _respond(row, b, H, level, focus, text, images, reading, outcome, *, line, applied=None, before=None,
             go=None, usecase=None, unmet=None, not_made=None, tail=None, change=None, choices=None, fail=False,
             labels=None):
    applied = applied or {}
    unmet = unmet or []
    if level in ("L3", "L4", "review") and go and go.get("level") != level:
        go = None                                     # mid-funnel: the changes land where they belong; the brand stays
    photo = {"line": line, "not_made": not_made, "tail": tail, "change": change, "choices": choices or [],
             "fail": fail}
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
    a = H.db.ask_get(int(pick.get("ask") or 0)) if str(pick.get("ask") or "").isdigit() else None
    if not a or a["brief_id"] != row["id"]:
        raise H.ApiError(404, "That photo answer has expired")
    return (a.get("result") or {}).get("vision") or {}


def handle(row, b, H, level, text, images, raw, focus, pick=None):
    """The photo(s) in this message, merged into the product path or the box path. None: let the words carry on."""
    import ask
    LP = H_LP()
    if pick is not None:                              # "Which one is this box for?": the brand tapped one (no new call)
        reading = _stored(pick, row, H)
        text = ""
    else:
        if not H.llm.available():
            if text:
                return None
            capped = H.llm.key() if hasattr(H.llm, "key") else False   # a key, so the daily cap switched it off
            return _respond(row, b, H, level, focus, text, images, None, "photo_unread",
                            line=CAPPED if capped else NO_KEY, fail=True)
        reading = read(images, text, H)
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
    text_design = None
    for x in (raw or {}).get("matches") or []:          # "a mailer like this": their words name the box
        c = x["id"][7:]
        if x["confidence"] >= ask.APPLY_AT and x["id"].startswith("design:") and c in allowed and not \
                re.search(r"(?<![\d.])0?" + re.escape(c.lstrip("0")) + r"\s*(ml|ltr|l|gm|g|kg|cm|mm|oz|in)\b",
                          (text or "").lower()):          # '300 ml' is a size, not FEFCO 0300
            text_design = c
            break
    code, closest, fam_gone = _pin(box, allowed, text_design)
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

    # which product: typed words first, then the photo, then the product already on the brief (box photos)
    te = None
    if text and not text_design:
        te, tclose = LP.match(text)
        if not te and tclose:
            ids = {e["id"] for e, _im in prods if e}
            te = next((c for c in tclose if c["id"] in ids), tclose[0])
    chosen, source = None, None
    if te:
        chosen, source = (te, next((im for e, im in prods if e and e["id"] == te["id"]), None)), "text"
    elif pick is not None:
        try:
            i = int(pick.get("pick") or 0)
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

    for hx in logo_notes:                              # logos: later; for now the colour goes to the factory as a note
        b.setdefault("unmet", []).append({"text": f"Logo colour {hx}", "tag": f"logo colour {hx}", "kind": "note",
                                          "level": level, "verbatim": text, "at": int(time.time()),
                                          "images": [i["url"] for i in images]})
    if logo_notes:
        ask._mirror_notes(b)

    if chosen:
        return _product(row, b, H, level, focus, text, images, reading, chosen, source, code, look, unmet, nm_line)
    if box and (code or (look and not fam_gone)):
        return _box(row, b, H, level, focus, text, images, reading, code, look, unmet, nm_line)
    if nm_line:
        return _respond(row, b, H, level, focus, text, images, reading, "unmet", line=nm_line, unmet=unmet,
                        not_made=None)
    if text:                                          # only a logo: noted, and their words carry on
        return None
    if logo_notes or any(im["kind"] == "logo" for im in usable):
        return _respond(row, b, H, level, focus, text, images, reading, "noted", line="Logo noted", tail=WHAT_GOES)
    if text:
        return None
    return _respond(row, b, H, level, focus, text, images, reading, "photo_unread", line=NOT_SEEN, fail=True)


def _product(row, b, H, level, focus, text, images, reading, chosen, source, code, look, unmet, nm_line):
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
    if source == "brief":                               # a box photo for the product already on the brief
        answers = dict(old.get("answers") or {})
        photo_keys = set(old.get("photo") or [])
    elif e and im:                                      # the photo shows this product
        rt = (im.get("read") or {}).get("text") or ""
        sz = size_from_read(e, rt, H) if not ({"variant", "my_dims"} & set(said)) else {}
        if sz:
            answers.update(sz)
            photo_keys |= set(sz)
            read_ok = True
        if im.get("count") and usecases.question(e, "count") and "count" not in said:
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
    own = set(said)
    if same and source != "brief":                      # a new photo of the product on screen: their answers stay
        own |= set(old.get("own") or [])
        answers = {**(old.get("answers") or {}), **{k: v for k, v in answers.items() if k not in own}}
        photo_keys = (set(old.get("photo") or []) | photo_keys) - own
        if overrides and "fragility" in own:
            overrides = None
    answers.update(said)
    LP.apply(b, H, e["id"], answers, close=[], estimated=estimated, name=name, overrides=overrides,
             own=sorted(own) if source != "brief" else None, photo=sorted(photo_keys),
             photo_product=(source == "photo") if source != "brief" else None, photo_design=code or None)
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
    elif source == "text" and not im:                   # their words named the product; the photo gave the look
        line = e["label"] + (" · " + box_part if box_part else "")
    else:
        line = product_line(e, im, a, read_ok, estimated, name, "count" in photo_keys)
        if box_part:
            line = line.replace(" · from your photo", "") + " · " + box_part
    return _respond(row, b, H, level, focus, text, images, reading, "applied", line=line, applied=applied,
                    before=before, go={"level": "P", "focus": None}, usecase=e["id"], unmet=unmet, not_made=nm_line,
                    change={"level": "P", "focus": "product_dims" if source != "brief" else "design"})


def _box(row, b, H, level, focus, text, images, reading, code, look, unmet, nm_line):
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
    if sets:
        mark(b, H, sets)
    look_ok = _makeable_look(b, H, look) if look else {}
    if look_ok:
        mark(b, H, look_ok)
    applied = {**sets, **look_ok}
    eff, _ = H.spec.effective(b)
    cur = code or eff.get("design")
    line = (box_words(cur, look_ok) if cur else look_line(look_ok)) + " · like your photo"
    return _respond(row, b, H, level, focus, text, images, reading, "applied", line=line, applied=applied,
                    # no product yet: stay in the use-case funnel and ask what goes in it; the box waits, pinned,
                    # for the product path ("Your box") that their answer opens
                    before=before, go=None if not eff.get("product_name") else ({"level": "L2", "focus": None} if cur else None),
                    unmet=unmet, not_made=nm_line, tail=None if eff.get("product_name") else WHAT_GOES,
                    change={"level": "L2", "focus": "design"} if cur else None)

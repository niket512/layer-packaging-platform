"""Snaplogo Quote Studio server: one process serving the API, the brand studio, the factory workspace
and the console. Python standard library only.

    python3 backend/server.py            # http://localhost:8787
    PORT=9000 python3 backend/server.py
    HOST=0.0.0.0 ADMIN_KEY=... DATA_DIR=/data python3 backend/server.py     # on a public host

Settings (environment or quote-studio/.env): HOST, PORT, DATA_DIR, ADMIN_KEY, FRAME_ANCESTORS, SEED_ONLY_DEMO,
REQUIRE_CONTACT, AI_CAP_* (budget.py), OPENAI_* (llm.py). See README "Settings".
"""
import base64
import hmac
import html
import json
import mimetypes
import os
import re
import sys
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))

import catalog  # noqa: E402
import chat  # noqa: E402
import db  # noqa: E402
import designs  # noqa: E402
import dieline  # noqa: E402
import llm  # noqa: E402
import pricing  # noqa: E402
import reasons  # noqa: E402
import spec  # noqa: E402
import analytics  # noqa: E402
import budget  # noqa: E402
import track  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
MAX_BODY = 25 * 1024 * 1024
IMAGE_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif"}


class ApiError(Exception):
    def __init__(self, code, msg, extra=None):
        super().__init__(msg)
        self.code, self.msg, self.extra = code, msg, extra or {}


NO_CONTENT = object()             # a handler returning this answers 204 with no body
LOOPBACK = ("127.0.0.1", "localhost", "::1")
DEFAULT_FRAME_ANCESTORS = ("'self' https://snaplogo.in https://www.snaplogo.in https://*.lovable.app "
                           "https://*.lovableproject.com")

# ---------------------------------------------------------------- admin key
# Maker writes and maker-only reads, the console, the global asks list and analytics need ADMIN_KEY.
# Brand routes stay public. With no ADMIN_KEY set (local only: main() refuses a public HOST without one) all open.
ADMIN_ROUTES = [
    (None, r"/api/admin/.*"),
    (None, r"/api/console"),
    ("POST", r"/api/makers"),
    (None, r"/api/makers/.+"),          # one factory: its rate card, quotes, asks, files, dies, designs
    (None, r"/api/price"),              # prices any rate card, with its line-by-line breakdown
    (None, r"/api/quotes/.+"),          # the factory answers a quote
    ("GET", r"/api/asks"),
    ("PATCH", r"/api/asks/\d+"),
]


def admin_route(method, path):
    return any((m is None or m == method) and re.fullmatch(rx, path) for m, rx in ADMIN_ROUTES)


def admin_ok(headers, query):
    """True when the request carries the admin key (or none is configured, local use)."""
    want = os.environ.get("ADMIN_KEY", "").strip()
    if not want:
        return True
    auth = headers.get("Authorization") or ""
    got = (headers.get("X-Admin-Key") or (auth[7:] if auth.lower().startswith("bearer ") else "")
           or query.get("key") or "").strip()
    return bool(got) and hmac.compare_digest(got.encode(), want.encode())


# ---------------------------------------------------------------- helpers

def set_scope(b, mid):
    """Put one factory in scope for this brief: the chat, prices and recommendations serve only it."""
    row = db.maker_get(mid) if mid else None
    if not row:
        for k in ("maker_id", "maker_name", "maker_styles", "maker_prints"):
            b.pop(k, None)
        return False
    rc = pricing.full_rate_card(row["data"])
    b.update(maker_id=mid, maker_name=maker_meta(row)["name"], maker_styles=pricing.styles_ready(rc),
             maker_prints=[m for m in rc["capability"]["print_methods"] if m != "none"])
    return True


def scope_meta(b):
    return {"id": b["maker_id"], "name": b.get("maker_name"), "styles": b.get("maker_styles")} if b.get("maker_id") else None


def fit_check(b):
    """True when the factory in scope can make the box as specified. Records why not."""
    if not b.get("maker_id"):
        return True
    eff, _ = spec.effective(b)
    if spec.missing_for_quote(eff):
        return True
    e = estimate(eff, b["maker_id"])
    ok = bool(e.get("can_make"))
    b["fit_why"] = [] if ok else [w for c in e.get("cannot") or [] for w in c["why"]][:2] or e.get("reasons", [])[:2]
    return ok


LOOK_ORDER = {"full": ["full", "logo", "none"], "logo": ["logo", "none", "full"], "none": ["none", "logo", "full"]}


def recommend(b, limit=3):
    """Boxes the factory in scope can make that serve the brand's purpose: rules over its own rate card, no AI.
    For each style it makes, start from the brand's box and fix only what the factory can't do."""
    row = db.maker_get(b.get("maker_id") or "")
    if not row:
        return []
    rc = pricing.full_rate_card(row["data"])
    cap = rc["capability"]
    eff, _ = spec.effective(b)
    usage = eff.get("usage") or "courier"
    fit = spec.STYLE_FIT.get(usage, spec.STYLE_FIT["courier"])
    if spec.missing_for_quote(eff):        # no size yet: price on a typical box for the purpose (a copy, never saved)
        typ = spec.TYPICAL.get(usage, spec.TYPICAL["courier"])
        fill = {k: {"value": v, "source": "preset"} for k, v in typ.items()
                if not eff.get(k) and not (k == "print_look" and eff.get("print_method"))}
        b = {**b, "fields": {**fill, **(b.get("fields") or {})}}
        eff, _ = spec.effective(b)
    styles = [st for st in pricing.styles_ready(rc) if fit.get(st, 0) > 0] or pricing.styles_ready(rc)
    looks = LOOK_ORDER.get(eff.get("print_look") or "logo", LOOK_ORDER["logo"])
    out = []
    for st in styles:
        changes = {} if st == eff.get("style") else {"style": st}
        look_i, price = 0, None
        for _ in range(7):
            trial = {**b, "fields": {**(b.get("fields") or {}), **{k: {"value": v, "source": "user"} for k, v in changes.items()}}}
            if "print_look" in changes:
                for k in ("print_method", "print_colours"):
                    if (trial["fields"].get(k) or {}).get("source") != "user" or k in changes:
                        trial["fields"].pop(k, None)
            te = spec.effective(trial)[0]
            e = estimate(te, row["id"])
            if e.get("can_make"):
                price = e["landed_min"]
                break
            why = " ".join(w for c in e.get("cannot") or [] for w in c["why"])
            if "style" in why:
                break
            if "printing" in why or "Prints up to" in why or ("larger than" in why and looks[look_i] == "full"):
                look_i += 1
                if look_i >= len(looks):
                    break
                changes["print_look"] = looks[look_i]
            elif "-ply" in why:
                changes["ply"] = min(cap["plies"], key=lambda p: abs(p - (te.get("ply") or 3)))
            elif "-flute" in why:
                changes["flute"] = next((f for f in cap["flutes"] if f in ("E", "B", "C", "F", "A")), cap["flutes"][0])
            elif "cut-outs" in why or "window" in why.lower():
                changes["features"] = []
            else:
                break
        if price is None:
            continue
        labels = []
        for k, v in changes.items():
            if k == "style":
                labels.append(spec.ENUMS["style"][v])
            elif k == "print_look":
                labels.append({"none": "no print", "logo": "logo print (1–2 colours)", "full": "full colour"}[v])
            elif k == "ply":
                labels.append(f"{v}-ply board")
            elif k == "flute":
                labels.append(f"{v}-flute")
            elif k == "features":
                labels.append("no cut-outs")
        out.append({"value": changes, "style": st, "label": spec.ENUMS["style"][st], "price": price,
                    "look": changes.get("print_look", eff.get("print_look")),
                    "changes": labels, "hint": spec.STYLE_HINTS.get(st), "fit": fit.get(st, 0),
                    "score": fit.get(st, 0) * 10 - 3 * len(changes)})
    out.sort(key=lambda r: (-r["score"], r["price"]))
    if out:
        out[0]["recommended"] = True
    return out[:limit]


GSTIN_RX = re.compile(r"\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]")


def clean_gstin(v):
    """A GSTIN in the standard 15-character form, else None (a half-typed one is not shown to brands)."""
    g = re.sub(r"\s+", "", str(v or "")).upper()
    return g if GSTIN_RX.fullmatch(g) else None


def listing_meta(data):
    """The Google rating Snaplogo's admin entered for this factory (factories cannot set it themselves)."""
    li = data.get("listing") or {}
    r = li.get("google_rating")
    if not isinstance(r, (int, float)) or isinstance(r, bool) or not 1 <= r <= 5:
        return None
    n = li.get("google_reviews")
    return {"rating": round(float(r), 1),
            "reviews": int(n) if isinstance(n, int) and not isinstance(n, bool) and n >= 0 else None,
            "url": li.get("maps_url") or None}


def maker_meta(row):
    p = row["data"].get("profile", {})
    return {"id": row["id"], "name": p.get("name") or row["id"], "city": p.get("city"), "pincode": p.get("pincode"),
            "area": p.get("area"), "years": p.get("years"), "demo": bool(p.get("demo")),
            "gstin": clean_gstin(p.get("gst")), "google": listing_meta(row["data"])}


def instant_quote(qd, row):
    """One factory's instant quote, in the shape the brand's quote cards use."""
    sel = qd["selected"]
    min_qty = (row["data"].get("capability") or {}).get("min_qty")
    return {"maker": maker_meta(row), "status": "instant", "qty": sel["qty"], "per_box": sel["per_box"],
            "landed_per_box": sel["landed_per_box"], "one_time_total": sel["one_time_total"], "lines": sel["lines"],
            "one_time": sel["one_time"], "lead_days": qd["terms"]["lead_days"], "terms": qd["terms"],
            "breaks": [{"qty": b["qty"], "per_box": b["per_box"], "one_time_total": b["one_time_total"]}
                       for b in qd.get("breaks") or []],
            "min_qty": min_qty, "below_moq": bool(min_qty and sel["qty"] < min_qty),
            "review": qd.get("review") or [], "route": qd.get("route")}


def estimate(eff, maker=None):
    """Instant estimate from the factory in scope (maker id), or across every active factory's rate card."""
    missing = spec.missing_for_quote(eff)
    if missing:
        return {"ready": False, "missing": missing}
    sp = spec.pricing_spec(eff)
    one = db.maker_get(maker) if maker else None
    rows = [one] if one else db.makers(active_only=True)
    res, reasons, quotes, cannot = [], [], [], []
    for r in rows:
        try:
            qd = pricing.quote(sp, r["data"], maker_meta(r), breaks=[sp["quantity"]])
        except Exception as e:                      # a bad rate card must not break the studio
            reasons.append(f"{maker_meta(r)['name']}: {e}")
            continue
        if qd["can_make"]:
            res.append(qd)
            quotes.append(instant_quote(qd, r))
        else:
            reasons += qd["cannot"]
            cannot.append({"maker": maker_meta(r), "why": qd["cannot"][:2]})
    if not res:
        return {"ready": True, "can_make": 0, "factories": len(rows), "reasons": sorted(set(reasons))[:4],
                "qty": sp["quantity"], "quotes": [], "cannot": cannot}
    lp = [x["selected"]["landed_per_box"] for x in res]
    pb = [x["selected"]["per_box"] for x in res]
    ot = [x["selected"]["one_time_total"] for x in res]
    ld = [x["terms"]["lead_days"] for x in res]
    return {"ready": True, "can_make": len(res), "factories": len(rows), "qty": sp["quantity"],
            "landed_min": min(lp), "landed_max": max(lp),
            "per_box_min": min(pb), "per_box_max": max(pb), "one_time_min": min(ot), "one_time_max": max(ot),
            "lead_min": min(ld), "lead_max": max(ld), "weight_g": round(res[0]["selected"]["weight_kg_box"] * 1000),
            "board": res[0]["board"]["label"],
            "quotes": sorted(quotes, key=lambda q: (q["below_moq"], q["landed_per_box"])), "cannot": cannot}


def estimate_line(e):
    if not e or not e.get("ready") or not e.get("can_make"):
        return None
    return (f"₹{e['landed_min']:.2f}–₹{e['landed_max']:.2f} per box all-in (die and plates included) at {e['qty']:,} "
            f"from {e['can_make']} factories")


def cheapest(eff, maker=None):
    """Lowest all-in price per box (from the factory in scope), or None if it can't be made."""
    e = estimate(eff, maker)
    return e.get("landed_min") if e.get("ready") and e.get("can_make") else None


PRICED_CHOICES = {"style", "print_look", "strength", "finish", "design_status", "quantity", "insert", "weight_band"}


def enrich_options(opts, b):
    """Put the live all-in price on each choice, so the brand sees what a change costs before tapping it."""
    if not opts:
        return opts
    eff, _ = spec.effective(b)
    if opts.get("kind") == "start" and b.get("maker_styles"):
        opts["styles"] = [x for x in opts["styles"] if x["value"] in b["maker_styles"]]
        for p in opts["presets"]:                     # name the box this factory would actually use
            f = spec.PRESETS[p["value"]]["fields"]
            if f.get("style") not in b["maker_styles"]:
                st = spec.best_style(f.get("usage"), b["maker_styles"], f.get("style"))
                p["hint"] = p["hint"].split(" · ")[0] + " · " + spec.ENUMS["style"][st].lower()
        return opts
    if opts.get("kind") == "recommend":
        opts["items"] = recommend(b)
        opts["usage"] = eff.get("usage")
        if spec.style_mismatch(b):                   # the brand's own pick stays one tap away
            st = eff["style"]
            opts["items"] = [r for r in opts["items"] if r["style"] != st][:3]
            p = cheapest(eff, b.get("maker_id"))
            if p is not None:
                opts["items"].append({"value": {"style": st}, "style": st, "label": spec.ENUMS["style"][st],
                                      "price": p, "look": eff.get("print_look"), "changes": [], "keep": True,
                                      "hint": f"Keep my {spec.ENUMS['style'][st].split(' (')[0].lower()}"})
        return opts
    if opts.get("kind") == "essentials" and b.get("maker_prints") is not None:
        need = {"logo": {"flexo", "offset", "digital"}, "full": {"offset", "digital"}}
        for it in opts["look"]["items"]:
            if it["value"] in need and not need[it["value"]] & set(b["maker_prints"]):
                it["hint"] = f"{b['maker_name']} doesn't print this"
        return opts
    if opts.get("slot") == "choose":
        key = b.get("change_field")
        if key not in PRICED_CHOICES:
            return opts
        base = cheapest(eff, b.get("maker_id"))
        for it in opts.get("items") or []:
            trial = {**b, "fields": {**(b.get("fields") or {}), key: {"value": it["value"], "source": "user"}}}
            if key in ("print_look",):
                trial["fields"].pop("print_method", None)
            p = cheapest(spec.effective(trial)[0], b.get("maker_id"))
            it["price"] = p
            if p is None:
                it["hint"] = "No factory on Snaplogo makes this yet"
            elif base:
                it["delta_pct"] = round((p - base) / base * 100)
        opts["base_price"] = base
    elif opts.get("kind") == "assumptions":
        opts["price"] = cheapest(eff, b.get("maker_id"))
    return opts


def quote_summary(row, for_brand=True):
    d = row["data"]
    sel = d.get("final") or d["selected"]
    out = {"id": row["id"], "maker": d["maker"], "status": row["status"], "qty": sel["qty"],
           "per_box": sel["per_box"], "lines": sel["lines"], "one_time": sel["one_time"],
           "one_time_total": sel["one_time_total"], "landed_per_box": sel["landed_per_box"],
           "lead_days": d["terms"]["lead_days"], "terms": d["terms"], "note": d.get("maker_note"),
           "breaks": [{"qty": b["qty"], "per_box": b["per_box"], "one_time_total": b["one_time_total"]}
                      for b in d["breaks"]],
           "created": row["created"], "updated": row["updated"], "responded_at": d.get("responded_at")}
    if not for_brand:
        out.update({"review": d.get("review"), "routing": d.get("routing"), "explain": d.get("explain"),
                    "board": d.get("board"), "layout": d.get("layout"), "brief_id": row["brief_id"],
                    "decline_reason": d.get("decline_reason")})
    return out


def geometry(eff):
    if not (eff.get("style") and eff.get("inner_dims")):
        return None
    try:
        ns = pricing.norm_spec(spec.pricing_spec(eff))
        return pricing.apply_design(dieline.generate(ns["style"], ns["inner_dims"], ns["flute"],
                                pricing.ply_caliper(ns["ply"]), ns["features"], ns["form"],
                                design=ns.get("design")), ns)
    except Exception:
        return None


CONFIG_ENUMS = {"style": "style", "print_look": "print_look", "finish": "finish", "strength": "strength",
                "insert": "insert", "design_status": "design_status"}
CONFIG_HINTS = {"insert": {"partition": "fewer factories make these", "insert": "fewer factories make these"},
                "design_status": {"repeat": "no die or plate cost"}}


def _trial(b, key, value):
    f = {**(b.get("fields") or {}), key: {"value": value, "source": "user"}}
    if key == "print_look":
        for k in ("print_method", "print_colours"):
            if (f.get(k) or {}).get("source") != "user":
                f.pop(k, None)
    return cheapest(spec.effective({**b, "fields": f})[0], b.get("maker_id"))


def config(b):
    """The price-stage panel: every choice that shapes the price, its options, and each option's all-in price."""
    eff, _ = spec.effective(b)
    est = estimate(eff, b.get("maker_id"))
    base = est.get("landed_min") if est.get("ready") and est.get("can_make") else None
    rows = []
    for a in spec.assumptions(b):
        k = a["key"]
        row = {**a, "value": eff.get(k)}
        if k in CONFIG_ENUMS:
            row["control"] = "select"
            opts = []
            for val, lab in spec.ENUMS[CONFIG_ENUMS[k]].items():
                p = base if val == (eff.get(k) or ("none" if k in ("finish", "insert") else None)) else _trial(b, k, val)
                opts.append({"value": val, "label": lab, "price": p, "hint": CONFIG_HINTS.get(k, {}).get(val),
                             "delta_pct": round((p - base) / base * 100) if p is not None and base else None})
            row["options"] = opts
            row["value"] = eff.get(k) or ("none" if k in ("finish", "insert") else ("new" if k == "design_status" else None))
        elif k == "quantity":
            row["control"] = "quantity"
            qs = sorted({250, 500, 1000, 2000, 5000, int(eff.get("quantity") or 1000)})
            row["options"] = [{"value": q, "label": f"{q:,}", "price": base if q == eff.get("quantity") else _trial(b, k, q)}
                              for q in qs]
        elif k == "inner_dims":
            row["control"] = "dims"
            row["value"] = [round(d / 10, 1) for d in eff.get("inner_dims") or []]
        elif k == "features":
            row["control"] = "multi"
            cur = list(eff.get("features") or [])
            row["value"] = cur
            row["options"] = []
            for val, lab in spec.FEATURES.items():
                nxt = [x for x in cur if x != val] if val in cur else cur + [val]
                p = _trial(b, k, nxt)
                row["options"].append({"value": val, "label": lab, "on": val in cur, "price": p,
                                       "delta_pct": round((p - base) / base * 100) if p is not None and base else None})
        rows.append(row)
    return {"estimate": est, "rows": rows, "submitted": bool(b.get("submitted"))}


def h_brief_config(m, _):
    return config(get_brief(m[0])["data"])


def _clean_set(b, key, value):
    """Validate one change from the visual flow; returns the cleaned value to store."""
    f = b.setdefault("fields", {})
    if key == "inner_dims" and isinstance(value, dict) and "unit" in value:
        try:
            unit = {"mm": 1, "cm": 10, "in": 25.4}[(value or {}).get("unit", "cm")]
            value = [float(value[x]) * unit for x in ("l", "w", "h")]
        except (KeyError, TypeError, ValueError):
            raise ApiError(400, "Enter length, width and height")
        if min(value) <= 0:
            raise ApiError(400, "Sizes must be above zero")
    if key not in spec.FIELDS:
        raise ApiError(400, f"Unknown field {key}")
    try:
        if spec.clean(key, value) is None:
            raise ValueError
    except (ValueError, TypeError):
        raise ApiError(400, f"Check the {spec.FIELDS.get(key, key).lower()}: that value isn't valid")
    if key == "inner_dims":
        f.pop("product_dims", None)
    if key == "product_dims":
        f.pop("inner_dims", None)
    if key == "print_look":
        for k in ("print_method", "print_colours"):
            if (f.get(k) or {}).get("source") != "user":
                f.pop(k, None)
    if key == "style":
        b["style_kept"] = True
        d = designs.get((f.get("design") or {}).get("value"))
        if d and d["base"] != value:          # a style typed or picked directly replaces the design
            f.pop("design", None)
    return value


def apply_set(b, updates, source="user"):
    """Apply several field changes at once (a board bundle sets ply, flute and strength together)."""
    clean = {k: _clean_set(b, k, v) for k, v in updates.items()}
    f = b.setdefault("fields", {})
    if "family" in clean and "design" not in clean:   # a new family drops a design from another family
        cur = designs.get((f.get("design") or {}).get("value"))
        if cur and cur["family"] != clean["family"]:
            f.pop("design", None)
            if (f.get("style") or {}).get("value") == cur["base"]:
                f.pop("style", None)
    d = designs.get(clean.get("design"))
    if d:                                     # a design also sets its style and family, so older code paths agree
        clean.setdefault("style", d["base"])
        clean.setdefault("family", d["family"])
        b["style_kept"] = True
    spec.set_fields(b, clean, source)
    if d and "inner_dims" not in clean and "product_dims" not in clean and "product_dims" not in f \
            and (f.get("inner_dims") or {}).get("source") not in OWN:
        spec.set_fields(b, {"inner_dims": designs.typical_dims(d["code"])}, "preset")
    return clean


def repoint_design(b):
    """While the design is still our pick (preset), a filter change on L2 moves it to the best match, so the
    selected card and the Recommended tag agree."""
    f = b.get("fields") or {}
    if (f.get("design") or {}).get("source") not in ("preset", "suggested") or not b.get("maker_id"):
        return
    try:
        fits = designs_view(b, {}).get("fits") or []
    except ApiError:
        return
    if fits and fits[0]["code"] != f["design"]["value"]:
        apply_set(b, {"design": fits[0]["code"]}, "preset")


def h_brief_config_set(m, body):
    """One change (key, value) or several ({set: {...}}) from the flow: saved at once, returns brief and panel."""
    row = get_brief(m[0])
    b = row["data"]
    updates = body.get("set") if isinstance(body.get("set"), dict) else {body.get("key"): body.get("value")}
    for k in body.get("clear") or []:                 # back to the suggested value
        if k in spec.FIELDS:
            (b.get("fields") or {}).pop(k, None)
    if body.get("preset") in spec.PRESETS:              # "Not sure? Start from what you're packing"
        pf = dict(spec.PRESETS[body["preset"]]["fields"])
        st = pf.pop("style", None)
        code = designs.BASE_CODE.get(st)
        if code and st in (b.get("maker_styles") or [st]):
            pf["design"], pf["family"] = code, designs.get(code)["family"]
        for k in ("design", "style", "family"):
            if (b.get("fields", {}).get(k) or {}).get("source") == "preset":
                b["fields"].pop(k)
        spec.set_fields(b, {k: v for k, v in pf.items() if k not in (b.get("fields") or {})
                            or b["fields"][k]["source"] in ("preset", "suggested")}, "preset")
        b["preset"] = body["preset"]
    if updates and None not in updates:
        apply_set(b, updates)
        if set(updates) & set(reasons.FILTER_KEYS):
            repoint_design(b)
    if isinstance(body.get("assume"), dict):             # typical values shown as assumptions until the brand sets them
        cur = b.get("fields") or {}
        spec.set_fields(b, {k: v for k, v in body["assume"].items() if k in spec.FIELDS and
                            (k not in cur or cur[k]["source"] in ("preset", "suggested"))}, "preset")
        pl = (b.get("fields") or {}).get("print_look") or {}
        if pl.get("source") == "preset" and pl.get("value") == "full":   # full colour the factory can't do here: a logo
            e2, _ = spec.effective(b)
            est = estimate(e2, b.get("maker_id"))
            if typical_look(e2, b) != "full" or (est.get("ready") and not est.get("can_make")):
                spec.set_fields(b, {"print_look": "logo"}, "preset")
    db.brief_put(row["id"], b)
    out = {"brief": brief_view(db.brief_get(row["id"]))}
    if not body.get("lite"):
        out["config"] = config(b)
    return out


# ---------------------------------------------------------------- L1 families, L2 designs

def typical_look(eff, b=None):
    """The print look we assume before the brand picks one: the purpose's typical look (gift and retail print
    full colour), else a logo; a logo where the factory has no full-colour press."""
    look = (spec.TYPICAL.get(eff.get("usage") or "") or {}).get("print_look") or "logo"
    prints = (b or {}).get("maker_prints")
    if look == "full" and prints is not None and not {"offset", "digital"} & set(prints):
        return "logo"
    return look


def _trial_brief(b, fam=None, design=None, look=None):
    """A copy of the brief with a design set and typical values filled in (source preset) where the brand has none."""
    b2 = json.loads(json.dumps(b))
    f = b2.setdefault("fields", {})
    cur, _ = spec.effective(b)
    current = bool(design) and cur.get("design") == design   # the selected card prices the brief as it stands (= sidebar)
    if design:
        for k in ("design", "style", "family"):
            f.pop(k, None)
        f["design"] = {"value": design, "source": "user"}
    eff, _ = spec.effective(b2)
    fam = fam or eff.get("family")
    typ = {"quantity": 1000, "print_look": look or typical_look(eff, b)}
    own_size = (f.get("inner_dims") or {}).get("source") in OWN or "product_dims" in f
    if design and not own_size and not current:     # each design at its own typical proportions until the brand sizes it
        f.pop("inner_dims", None)
        typ["inner_dims"] = designs.typical_dims(design)
    elif not (eff.get("inner_dims") or eff.get("product_dims")):
        typ["inner_dims"] = (designs.FAMILIES.get(fam) or designs.FAMILIES["mailer"])["dims"]
    for k, v in typ.items():
        if not eff.get(k) and not (k == "print_look" and eff.get("print_method")):
            f[k] = {"value": v, "source": "preset"}
    return b2


def _price_design(b, rc, row, code, fam, look=None):
    b2 = _trial_brief(b, fam, code, look)
    eff, _ = spec.effective(b2)
    try:
        qd = pricing.quote(spec.pricing_spec(eff), rc, maker_meta(row), breaks=[eff.get("quantity") or 1000])
    except Exception:
        qd = None
    if not (qd and qd["can_make"]) and look is None and ((b2["fields"].get("print_look") or {}).get("source") == "preset"
                                                         and eff.get("print_look") == "full"):
        return _price_design(b, rc, row, code, fam, "logo")      # full colour doesn't fit this box here: a logo
    return (qd["selected"]["landed_per_box"] if qd and qd["can_make"] else None), eff


def _scope(b):
    row = db.maker_get(b.get("maker_id") or "")
    if not row:
        raise ApiError(400, "Pick a factory first")
    return row, pricing.full_rate_card(row["data"])


def range_ratio(b2, skip=("design",)):
    """How far the price can still move (low, high as multiples of today's price) from what is assumed in b2."""
    eff, _ = spec.effective(b2)
    est = estimate(eff, b2.get("maker_id"))
    r = price_range(b2, eff, est, skip=skip)
    if not r or not est.get("landed_min"):
        return 1.0, 1.0, []
    base = est["landed_min"]
    return r["low"] / base, r["high"] / base, r["pending"]


def families_view(b):
    """L1: the families this factory can make, each with its design count and a from-price."""
    row, rc = _scope(b)
    eff, _ = spec.effective(b)
    out = []
    for key, fam in designs.FAMILIES.items():
        prices, n, makeable, common = [], 0, [], []
        for d in designs.in_family(key):
            p, _e = _price_design(b, rc, row, d["code"], key)
            if p is not None:
                n += 1
                prices.append(p)
                makeable.append(d["code"])
                if d.get("d2c", 2) >= 2:
                    common.append(p)
        if not n:
            continue
        own_size = bool(eff.get("inner_dims") or eff.get("product_dims"))
        start = fam["hero"] if fam["hero"] in makeable else makeable[0]
        sd = designs.get(start)                         # the tile shows the design the preview will start on
        lo, hi, pending = range_ratio(_trial_brief(b, key, start))
        out.append({"key": key, "label": fam["label"], "for": fam["for"], "art": sd.get("art_recipe") or fam["art"],
                    "art_dims": sd.get("art_dims"), "dims": fam["dims"], "hero": fam["hero"], "start": start,
                    "designs": n, "from_price": min(prices),
                    "price_low": round(min(prices) * lo, 2), "price_high": round(max(common or prices) * hi, 2),
                    "pending": pending,
                    "at": "your size" if own_size else "a typical size",
                    "current": eff.get("family") == key})
    hidden = [designs.FAMILIES[k]["label"] for k in designs.FAMILIES if k not in {f["key"] for f in out}]
    return {"families": out, "not_made": hidden, "maker": scope_meta(b),
            "presets": [{"key": k, "label": p["label"], "hint": p["hint"]} for k, p in spec.PRESETS.items()]}


def designs_view(b, body):
    """L2: every design in a family the factory makes, ranked by fit to the brand's product, each priced."""
    row, rc = _scope(b)
    eff, _ = spec.effective(b)
    fam = body.get("family") or eff.get("family") or "mailer"
    if fam not in designs.FAMILIES:
        raise ApiError(400, "Unknown box family")
    cur = eff.get("design")
    cards, not_made = [], 0
    inner = None
    first = cur if designs.get(cur) and designs.get(cur)["family"] == fam else None
    first = first or next((d["code"] for d in designs.in_family(fam)), None)
    lo, hi, pending = range_ratio(_trial_brief(b, fam, first)) if first else (1.0, 1.0, [])
    for d in designs.in_family(fam):
        price, deff = _price_design(b, rc, row, d["code"], fam)
        if price is None:
            not_made += 1
            continue
        inner = inner or deff.get("inner_dims")
        score, why = designs.fit(d, eff.get("usage"), eff.get("shape"), eff.get("weight_band"), deff.get("inner_dims"))
        cards.append({"code": d["code"], "name": d["name"], "summary": d["summary"], "closure": d["closure"],
                      "opening": d["opening"], "art": d.get("art_recipe") or {"r": "slotted"},
                      "art_dims": d.get("art_dims"), "price": price,
                      "price_low": round(price * lo, 2), "price_high": round(price * hi, 2),
                      "score": score, "why_not": why, "good_for": designs.good_for(d), "d2c": d.get("d2c", 2),
                      "fefco": d["code"][0].isdigit(), "current": d["code"] == cur,
                      "approx": d["code"] not in dieline.DESIGN_GENERATORS,
                      "base": d["base"], "pieces": d.get("pieces", 1)})
    fits = sorted([c for c in cards if not c["why_not"]], key=lambda c: (-c["score"], c["price"]))
    less = sorted([c for c in cards if c["why_not"]], key=lambda c: (-c["score"], c["price"]))
    cheap = min((c for c in fits if c["score"] >= 60), key=lambda c: c["price"], default=None)
    if fits:                       # our pick, with its reason; "Lowest price" only on another card
        fits[0]["recommended"] = True
        fits[0]["reason"] = reasons.design_reason(designs.get(fits[0]["code"]), eff, cheapest=cheap is fits[0])
    if cheap and cheap is not fits[0]:
        cheap["badge"] = "Lowest price"
    own_size = bool(eff.get("inner_dims") or eff.get("product_dims"))
    return {"family": fam, "label": designs.FAMILIES[fam]["label"], "fits": fits, "less": less, "pending": pending,
            "not_made": not_made, "inner_dims": inner, "own_size": own_size,
            "qty": eff.get("quantity") or 1000, "look": eff.get("print_look") or "logo",
            "size_presets": [{"label": lab, "value": dm, "key": "product_dims"}
                             for lab, dm in spec.SIZE_PRESETS.get(eff.get("category"), [])],
            "box_sizes": [{"label": lab, "value": dm, "key": "inner_dims"} for lab, dm in
                          (("Small", [150, 100, 60]), ("Medium", [250, 200, 80]), ("Large", [400, 300, 250]))]}


def h_brief_preview(m, body):
    """What the box and price would be if the brand applied this answer. Saves nothing."""
    row = get_brief(m[0])
    b = json.loads(json.dumps(row["data"]))
    if isinstance(body.get("set"), dict):          # visual flow: field changes, not a chat action
        try:
            apply_set(b, body["set"])
        except ApiError:
            raise
        eff, _ = spec.effective(b)
        return {"effective": eff, "geometry": geometry(eff), "estimate": estimate(eff, b.get("maker_id"))}
    action = body.get("action")
    if not (isinstance(action, dict) and "slot" in action):
        raise ApiError(400, "action must be an object with a slot")
    try:
        spec.apply_action(b, action["slot"], action.get("value"))
    except (ValueError, TypeError, KeyError) as e:
        raise ApiError(400, f"Cannot preview this: {e}")
    eff, _ = spec.effective(b)
    return {"effective": eff, "geometry": geometry(eff), "estimate": estimate(eff, b.get("maker_id"))}


# ---------------------------------------------------------------- price range: wide while values are assumed, final when confirmed

OWN = ("user", "chat", "rules", "image")
RANGE_PARTS = [("design", "design"), ("size", "size"), ("quantity", "quantity"), ("print", "print"), ("board", "board")]


def price_range(b, eff, est, skip=()):
    """Low–high all-in price per box from what is still assumed, priced with the factory's own rate card.
    Each assumed value is tried at plausible alternatives; the swings combine in quadrature. Empty `pending` = final."""
    if not (est.get("ready") and est.get("can_make") and b.get("maker_id")):
        return None
    row = db.maker_get(b["maker_id"])
    if not row:
        return None
    rc = pricing.full_rate_card(row["data"])
    base = est["landed_min"]
    f = b.get("fields") or {}
    mine = lambda *ks: any((f.get(k) or {}).get("source") in OWN for k in ks)

    def trial(updates):
        b2 = json.loads(json.dumps(b))
        ff = b2.setdefault("fields", {})
        for k, v in updates.items():
            if k == "inner_dims":
                ff.pop("product_dims", None)
            if k == "print_look":
                for x in ("print_method", "print_colours", "coverage"):
                    if (ff.get(x) or {}).get("source") not in OWN:
                        ff.pop(x, None)
            ff[k] = {"value": v, "source": "user"}
        e2, _ = spec.effective(b2)
        try:
            q = pricing.quote(spec.pricing_spec(e2), rc, breaks=[e2.get("quantity") or 1000])
        except Exception:
            return None
        return q["selected"]["landed_per_box"] if q["can_make"] else None

    alts = {}
    if eff.get("design") and not mine("design"):
        alts["design"] = [{"design": d["code"]} for d in designs.in_family(eff.get("family") or "")
                          if d["code"] != eff["design"] and d.get("d2c", 2) >= 2]
    if eff.get("inner_dims") and not mine("inner_dims", "product_dims"):
        alts["size"] = [{"inner_dims": [round(x * k, 1) for x in eff["inner_dims"]]} for k in (0.75, 1.35)]
    if not mine("quantity"):
        q = eff.get("quantity") or 1000
        alts["quantity"] = [{"quantity": max(100, q // 2)}, {"quantity": q * 2}]
    if not mine("print_look", "print_method"):
        alts["print"] = [{"print_look": v} for v in ("none", "logo", "full") if v != eff.get("print_look")]
    if not mine("ply", "strength", "flute"):
        alts["board"] = [{"strength": "heavy"}, {"ply": 5 if (eff.get("ply") or 3) == 3 else 3}]
    lo2 = hi2 = 0.0
    pending, swings = [], {}
    for key, label in RANGE_PARTS:
        if key not in alts or key in skip:
            continue
        prices = [p for p in (trial(a) for a in alts[key]) if p is not None]
        pending.append(label)
        swings[label] = round(max(abs(min(prices) - base), abs(max(prices) - base)) / base, 4) if prices and base else 0.0
        if not prices:
            continue
        lo2 += min(0.0, (min(prices) - base) / base) ** 2
        hi2 += max(0.0, (max(prices) - base) / base) ** 2
    lo, hi = base * max(0.45, 1 - lo2 ** 0.5), base * (1 + hi2 ** 0.5)
    return {"low": round(lo, 2), "high": round(hi, 2), "pending": pending, "swings": swings, "parts": len(RANGE_PARTS),
            "confirmed": len(RANGE_PARTS) - len(pending), "final": not pending}


def brief_view(row, with_messages=True):
    b = row["data"]
    eff, sug = spec.effective(b)
    fields = {}
    for k in spec.FIELDS:
        if k in (b.get("fields") or {}):
            f = b["fields"][k]
            fields[k] = {"value": f["value"], "source": f["source"], "text": spec.describe(k, f["value"])}
        elif k in sug:     # `why` (the long sentence) is for the chat; the UI shows `reason` (2-3 words) and `tag`
            fields[k] = {"value": sug[k][0], "source": "suggested", "why": sug[k][1], "text": spec.describe(k, sug[k][0])}
    uc = b.get("usecase")
    for k, f in fields.items():
        if f["source"] in ("suggested", "preset"):
            f["tag"] = reasons.field_tag(k, eff, fields, uc)
            f["reason"] = reasons.field_reason(k, f["value"], eff, fields, uc)
    if "strength" in fields and b.get("maker_id") and db.maker_get(b["maker_id"]):   # grades are named by their papers
        fields["strength"]["text"] = pricing.grade_label(pricing.full_rate_card(db.maker_get(b["maker_id"])["data"]),
                                                         fields["strength"]["value"])
    geo = geometry(eff)
    est = estimate(eff, b.get("maker_id"))
    est["range"] = price_range(b, eff, est)
    if est["range"] and not est["range"]["final"]:      # the sidebar's "Our picks": what the price still rests on
        est["picks"] = reasons.picks(est["range"].get("swings"), eff, fields, b.get("usecase"))
    out = {"id": row["id"], "status": row["status"], "maker": scope_meta(b), "fields": fields, "effective": eff,
           "missing": spec.missing_for_quote(eff), "slot": b.get("pending_slot"), "assets": b.get("assets") or {},
           "brand_colour": b.get("brand_colour"), "box_colour": b.get("box_colour"), "geometry": geo,
           "estimate": est, "version": b.get("version", 0), "usecase": b.get("usecase"),
           "changed_since_submit": bool(b.get("submitted_spec")) and b.get("submitted_spec") != spec.pricing_spec(eff),
           "quotes": [quote_summary(q) for q in db.quotes_for_brief(row["id"]) if q["status"] != "superseded"]}
    if with_messages:
        out["messages"] = [{"id": m["id"], "role": m["role"], **m["data"], "at": m["created"]} for m in db.msgs(row["id"])]
    return out


def save_images(images, bid):
    out = []
    if not isinstance(images or [], list):
        raise ApiError(400, "images must be a list")
    for im in (images or [])[:4]:
        if not isinstance(im, dict):
            raise ApiError(400, "each image must be an object with data_url")
        url = str(im.get("data_url") or "")
        m = re.match(r"data:(image/[\w.+-]+);base64,(.+)$", url, re.S)
        if not m or m.group(1) not in IMAGE_TYPES:
            raise ApiError(400, "Images must be PNG, JPEG, WebP or GIF")
        try:
            raw = base64.b64decode(re.sub(r"\s", "", m.group(2)), validate=True)
        except (ValueError, base64.binascii.Error):
            raise ApiError(400, "Image data is not valid base64")
        magic = {"png": b"\x89PNG", "jpg": b"\xff\xd8", "gif": b"GIF8", "webp": b"RIFF"}[IMAGE_TYPES[m.group(1)]]
        if not raw.startswith(magic):
            raise ApiError(400, "That file is not the image type it claims to be")
        if len(raw) > 6 * 1024 * 1024:
            raise ApiError(400, "Image is larger than 6 MB")
        name = f"{bid}-{db.new_id('IMG')}.{IMAGE_TYPES[m.group(1)]}"
        (db.UPLOADS / name).write_bytes(raw)
        out.append({"url": "/uploads/" + name, "data_url": url, "name": im.get("name", "")})
    return out


def get_brief(bid):
    row = db.brief_get(bid)
    if not row:
        raise ApiError(404, "Brief not found")
    return row


def get_maker(mid):
    row = db.maker_get(mid)
    if not row:
        raise ApiError(404, "Factory not found")
    return row


# ---------------------------------------------------------------- handlers

def h_health(_, __):
    """Public: up, and whether the AI is on. With the admin key (or locally): the counts and today's AI use."""
    on = llm.available()
    out = {"ok": True, "llm": on, "model": llm.model() if on else None}
    if not track.ctx() or track.ctx().get("admin"):
        turns = db.q("select data from messages where role='assistant'")
        ai = sum(1 for t in turns if t["data"].get("llm"))
        out.update({"assistant_turns": len(turns), "ai_turns": ai, "makers": len(db.makers()),
                    "briefs": len(db.briefs(1000)), "quotes": len(db.quotes(10000)), "ai_today": budget.usage(),
                    "schema": db.schema_version()})
    return out


def h_catalog(_, __):
    return catalog.payload()


def h_makers(_, __):
    return [{"id": r["id"], "active": r["active"], **maker_meta(r), "slug": r.get("slug"),
             "styles": r["data"].get("capability", {}).get("styles"), "updated": r["updated"]} for r in db.makers()]


def h_maker_create(_, body):
    data = pricing.deep_merge({}, body.get("data") or {})
    data.setdefault("profile", {}).setdefault("name", body.get("name") or "New factory")
    data.setdefault("materials", {}).setdefault("wastage", {"mode": "dynamic"})   # new factories: per-job wastage
    mid = db.maker_insert(data)
    return {"id": mid, "slug": db.maker_get(mid).get("slug"), "data": pricing.full_rate_card(data)}


def h_maker_get(m, _):
    r = get_maker(m[0])
    return {"id": r["id"], "active": r["active"], "slug": r.get("slug"), "data": pricing.full_rate_card(r["data"]),
            "updated": r["updated"]}


def h_maker_put(m, body):
    cur = get_maker(m[0])
    data = body.get("data")
    if not isinstance(data, dict):
        raise ApiError(400, "data must be an object")
    bad = pricing.validate_rate_card(data)
    if bad:
        raise ApiError(400, "These rates need a number: " + ", ".join(bad), {"fields": bad})
    full = pricing.full_rate_card(data)
    cap = full["capability"]
    own = {"style": (pricing.styles_ready(full) or cap["styles"] or ["rsc"])[0], "inner_dims": [250, 180, 80], "ply": (cap["plies"] or [3])[0],
           "print_method": next((p for p in cap["print_methods"] if p != "none"), "none"), "quantity": 1000}
    try:                                            # refuse a rate card that cannot price a box
        for sp in [x["spec"] for x in catalog.SAMPLE_SPECS] + [own]:
            pricing.quote(sp, data)
    except Exception as e:
        raise ApiError(400, f"Rate card has an invalid value: {e}")
    if body.get("slug"):                           # the brand link /b/<slug>
        try:
            db.maker_set_slug(m[0], body["slug"])
        except ValueError as e:
            raise ApiError(400, str(e))
    data = {k: v for k, v in data.items() if k != "listing"}       # the rating is the admin's, never the factory's
    if (cur["data"] or {}).get("listing"):
        data["listing"] = cur["data"]["listing"]
    db.maker_put(m[0], data, 1 if body.get("active", True) else 0)
    return h_maker_get(m, None)


def h_maker_listing(m, body):
    """PUT /api/admin/makers/<id>/listing: the factory's Google rating, review count and Maps link.
    An empty rating clears it. Admin only (every /api/admin/ route needs the key)."""
    r = get_maker(m[0])
    body = body or {}

    def number(key, lo, hi, cast):
        v = body.get(key)
        if v in (None, ""):
            return None
        try:
            v = cast(str(v).replace(",", "").strip())
        except ValueError:
            raise ApiError(400, f"{key} must be a number")
        if not lo <= v <= hi:
            raise ApiError(400, f"{key} must be between {lo} and {hi}")
        return v
    rating = number("google_rating", 1, 5, float)
    reviews = number("google_reviews", 0, 10_000_000, int)
    url = str(body.get("maps_url") or "").strip()
    if url and not re.match(r"https://(www\.)?(google\.[a-z.]+/maps|maps\.google\.[a-z.]+|maps\.app\.goo\.gl|goo\.gl/maps|g\.page)/?", url):
        raise ApiError(400, "maps_url must be a Google Maps link (https://maps.app.goo.gl/… or https://www.google.com/maps/…)")
    data = dict(r["data"])
    if rating is None:
        data.pop("listing", None)
    else:
        data["listing"] = {"google_rating": round(rating, 1), "google_reviews": reviews, "maps_url": url or None,
                           "updated": db.now()}
    db.maker_put(r["id"], data, r["active"])
    return {"id": r["id"], **maker_meta(db.maker_get(r["id"]))}


def h_maker_calibrate(m, body):
    r = get_maker(m[0])
    rc = body.get("data") or r["data"]
    if not isinstance(body.get("spec"), dict):
        raise ApiError(400, "spec is required")
    try:
        actual = float(body.get("actual_per_box"))
    except (TypeError, ValueError):
        raise ApiError(400, "actual_per_box must be a number")
    if actual <= 0:
        raise ApiError(400, "actual_per_box must be more than zero")
    res = pricing.calibrate(body["spec"], rc, actual, body.get("qty"))
    if res.get("ok") and body.get("save"):
        d = r["data"]
        d.setdefault("calibration", {})["factor"] = res["factor"]
        d["calibration"].setdefault("references", []).append(
            {"spec": body["spec"], "actual_per_box": body["actual_per_box"], "model_per_box": res["model_per_box"],
             "at": db.now()})
        db.maker_put(m[0], d)
    return res


def h_maker_quotes(m, _):
    get_maker(m[0])
    out = []
    for qrow in db.quotes_for_maker(m[0]):
        d = qrow["data"]
        snap = d.get("brief_snapshot")             # the brief as it was when this quote was priced
        if not snap:
            br = db.brief_get(qrow["brief_id"])
            bv = brief_view(br, with_messages=False) if br else None
            snap = {"fields": bv["fields"], "assets": bv["assets"], "effective": bv["effective"],
                    "brand_colour": bv["brand_colour"], "box_colour": bv["box_colour"]} if bv else None
        out.append({**quote_summary(qrow, for_brand=False),
                    "brief": {**snap, "id": qrow["brief_id"], "geometry": d.get("geometry")} if snap else None})
    return out


def h_price(_, body):
    if body.get("maker_id"):
        r = get_maker(body["maker_id"])
        rc, meta = r["data"], maker_meta(r)
    else:
        rc, meta = body.get("rate_card") or {}, None
    try:
        return pricing.quote(body.get("spec") or {}, rc, meta, breaks=body.get("breaks"))
    except (ValueError, KeyError, TypeError) as e:
        raise ApiError(400, f"Cannot price this: {e}")


def h_dieline(_, body):
    s = pricing.norm_spec(body.get("spec") or {})
    return pricing.apply_design(dieline.generate(s["style"], s["inner_dims"], s["flute"],
                                pricing.ply_caliper(s["ply"]), s["features"], s["form"],
                                design=s.get("design")), s)


def h_brief_create(_, body):
    brief = {"fields": {}, "assets": {}, "version": 0}
    c = track.ctx()
    slug = body.get("link") or track.link_slug()            # opened from /b/<slug> (body, or the page it came from)
    link = db.maker_by_slug(slug) if slug else None
    maker = body.get("maker") or (link["id"] if link else None)
    set_scope(brief, maker)
    via = body.get("via") or (c.get("referer_query") or {}).get("via")
    if link:
        brief["link"] = {"slug": link["slug"], "via": str(via)[:60] if via else None}
    g = chat.greeting(brief)
    g["options"] = enrich_options(g["options"], brief)
    vid = c.get("visitor_id")
    internal = bool(c.get("internal") or track.visitor_internal(vid))
    bid = db.brief_insert(brief, "draft", body.get("session"), visitor_id=vid,
                          session_id=c.get("session_id") or (str(body.get("session") or "")[:64] or None),
                          maker_slug=link["slug"] if link else None, internal=1 if internal else 0)
    db.msg_add(bid, "assistant", {"text": g["reply"], "options": g["options"]})
    if vid:
        track.visitor_touch(vid, {"via": via} if via else None, internal, c.get("ua_class"))
    track.log("brief_created", bid, {"maker": brief.get("maker_id"), "link": link["slug"] if link else None,
                                     "via": via, "ua_class": c.get("ua_class")})
    return brief_view(db.brief_get(bid))


def h_brief_get(m, _):
    return brief_view(get_brief(m[0]))


def h_brief_patch(m, body):
    row = get_brief(m[0])
    b = row["data"]
    ups = body.get("fields") or {}
    if not isinstance(ups, dict):
        raise ApiError(400, "fields must be an object")
    bad = []
    for k, v in ups.items():
        if v is None:
            continue
        try:
            if k not in spec.FIELDS or spec.clean(k, v) is None:
                bad.append(k)
        except (ValueError, TypeError):
            bad.append(k)
    if bad:
        raise ApiError(400, "Check " + ", ".join(spec.FIELDS.get(k, k).lower() for k in bad) +
                       ": that value isn't valid", {"fields": bad})
    clear = [k for k, v in ups.items() if v is None]
    for k in clear:
        (b.get("fields") or {}).pop(k, None)
    changed = spec.set_fields(b, {k: v for k, v in ups.items() if v is not None}, "user")
    for k in ("box_colour", "brand_colour"):
        if k in body:
            b[k] = body[k]
    if "maker_id" in body and body["maker_id"] != b.get("maker_id"):
        if body["maker_id"] and not db.maker_get(body["maker_id"]):
            raise ApiError(400, "Unknown factory")
        set_scope(b, body["maker_id"])
        continue_flow(b, row["id"], f"You're now talking to **{b.get('maker_name')}**." if b.get("maker_id") else "")
    if "logo" in body:
        logo = body["logo"]
        if isinstance(logo, str) and logo.startswith("data:image/"):    # uploaded from the visual flow
            logo = save_images([{"data_url": logo, "name": "logo"}], row["id"])[0]["url"]
            b.pop("brand_colour", None)
        b.setdefault("assets", {})["logo"] = logo
    db.brief_put(row["id"], b)
    return {**brief_view(db.brief_get(row["id"])), "changed": changed + clear}


def continue_flow(b, bid, lead=""):
    """After the factory changes: re-check the box against its rate card and post the next step."""
    slot = spec.next_slot(b, fit_check)
    b["pending_slot"] = slot
    q = spec.question(slot, b)
    if slot == "start":
        q = chat.greeting(b)["reply"]
    opts = enrich_options(spec.options(slot, b), b)
    db.msg_add(bid, "assistant", {"text": (lead + "\n\n" + q).strip(), "options": opts})


def h_brief_chat(m, body):
    row = get_brief(m[0])
    b = row["data"]
    text = str(body.get("text") or "").strip()[:2000]
    action = body.get("action")
    if action is not None and not (isinstance(action, dict) and "slot" in action):
        raise ApiError(400, "action must be an object with a slot")
    images = save_images(body.get("images"), row["id"])
    if not text and not images and not action:
        raise ApiError(400, "Empty message")
    if action and action.get("value") == "__submit__":
        db.msg_add(row["id"], "user", {"text": action.get("label") or "Get quotes", "images": []})
        return h_brief_submit(m, {})
    user_text = text or (action or {}).get("label") or ""
    db.msg_add(row["id"], "user", {"text": user_text, "images": [i["url"] for i in images]})
    hist = [{"role": x["role"], "text": x["data"].get("text")} for x in db.msgs(row["id"])][:-1]
    est = estimate(spec.effective(b)[0], b.get("maker_id"))
    before = json.dumps(row["data"], sort_keys=True)
    start_logo, start_colour = (b.get("assets") or {}).get("logo"), b.get("brand_colour")
    res = chat.turn(b, hist, text, images, action, estimate_line(est), fit=fit_check)
    cur = db.brief_get(row["id"])["data"]
    if json.dumps(cur, sort_keys=True) != before:   # edited in the Spec tab while the AI was thinking: merge
        for k in res["changed"]:
            if k in b.get("fields", {}):
                cur.setdefault("fields", {})[k] = b["fields"][k]
        for k in ("pending_slot", "pending_images", "skipped", "preset", "essentials_done", "unit_check",
                  "change_field", "after_done", "after_asked", "fit_why", "pick_by_purpose", "style_kept"):
            if b.get(k) is None:
                cur.pop(k, None)
            else:
                cur[k] = b[k]
        cur.setdefault("assets", {})["images"] = (b.get("assets") or {}).get("images", [])
        if (b.get("assets") or {}).get("logo") != start_logo:
            cur["assets"]["logo"] = b["assets"]["logo"]
        if b.get("brand_colour") != start_colour:
            cur["brand_colour"] = b["brand_colour"]
        b = cur
    db.brief_put(row["id"], b)
    try:
        res["options"] = enrich_options(res["options"], b)
    except Exception:                                   # prices on choices are a nicety, never a blocker
        traceback.print_exc()
    db.msg_add(row["id"], "assistant", {"text": res["reply"], "options": res["options"],
                                        "findings": res["findings"], "changed": res["changed"],
                                        "llm": res["llm"], "error": res["error"], "ai_reason": res.get("ai_reason")})
    return brief_view(db.brief_get(row["id"]))


PHONE_RX = re.compile(r"(?:\+?91|0)?([6-9]\d{9})")


def clean_contact(c):
    """{name, phone} from the Send form: a name and an Indian mobile number, stored as +91XXXXXXXXXX."""
    if not isinstance(c, dict):
        raise ApiError(400, "contact must be an object with name and phone")
    name = re.sub(r"\s+", " ", str(c.get("name") or "")).strip()[:80]
    digits = re.sub(r"[\s()+.-]", "", str(c.get("phone") or ""))
    m = PHONE_RX.fullmatch(digits) if digits.isdigit() else None
    if not name:
        raise ApiError(400, "Add your name so the factory knows who to call", {"field": "name"})
    if not m:
        raise ApiError(400, "Enter a 10-digit mobile number", {"field": "phone"})
    return name, "+91" + m.group(1)


def h_brief_submit(m, body=None):
    row = get_brief(m[0])
    b = row["data"]
    body = body or {}
    eff, _s = spec.effective(b)
    miss = spec.missing_for_quote(eff)
    if miss:
        raise ApiError(400, "Still needed: " + ", ".join(miss), {"missing": miss})
    contact = None
    if body.get("contact") is not None:
        contact = clean_contact(body["contact"])
    elif os.environ.get("REQUIRE_CONTACT") == "1" and not db.contacts_for_brief(row["id"]):
        raise ApiError(400, "Add your name and phone to send", {"missing": ["contact"]})
    if contact:
        db.contact_add(row["id"], *contact)
        track.log("contact_submitted", row["id"], {})
    for q in db.quotes_for_brief(row["id"]):
        if q["status"] != "superseded":
            q["data"]["superseded_at"] = db.now()
            db.quote_put(q["id"], row["id"], q["maker_id"], "superseded", q["data"])
    b["version"] = b.get("version", 0) + 1
    sp = spec.pricing_spec(eff)
    b["submitted_spec"] = sp
    made, skipped, first = 0, [], None
    bv = brief_view(row, with_messages=False)
    snapshot = {"fields": bv["fields"], "assets": bv["assets"], "effective": bv["effective"],
                "brand_colour": bv["brand_colour"], "box_colour": bv["box_colour"]}
    scoped = db.maker_get(b["maker_id"]) if b.get("maker_id") else None
    for r in ([scoped] if scoped else db.makers(active_only=True)):
        try:
            qd = pricing.quote(sp, r["data"], maker_meta(r))
        except Exception as e:
            traceback.print_exc()
            skipped.append({"maker": maker_meta(r)["name"], "why": [f"rate card error: {e}"]})
            continue
        qd["brief_snapshot"] = snapshot
        if not qd["can_make"]:
            skipped.append({"maker": maker_meta(r)["name"], "why": qd["cannot"]})
            continue
        unmet = [u.get("text") or u.get("tag") for u in (b.get("unmet") or []) if isinstance(u, dict)]
        if unmet:                                     # asked for something we couldn't show: the factory looks first
            qd["review"] = list(qd["review"]) + [f"Brand also asked for: {t}" for t in unmet[:5] if t]
        auto = r["data"].get("commercial", {}).get("auto_approve") and not qd["review"]
        status = "confirmed" if auto else ("needs_review" if qd["review"] else "estimate")
        qd["brief_version"] = b["version"]
        if auto:
            qd["responded_at"] = db.now()
        db.quote_insert(row["id"], r["id"], status, qd)
        made += 1
        first = first or qd
    b["submitted"] = b.get("submitted") or bool(made)
    b["pending_slot"] = "after" if made else "quote"
    db.brief_put(row["id"], b, "submitted")
    if made and not row.get("sent_at"):
        db.brief_cols(row["id"], sent_at=db.now())
    sel = (first or {}).get("selected") or {}
    track.log("quote_sent", row["id"], {
        "made": made, "skipped": len(skipped), "maker": b.get("maker_id"), "qty": sel.get("qty"),
        "unit": sel.get("per_box"), "landed": sel.get("landed_per_box"), "one_time": sel.get("one_time_total"),
        "days": ((first or {}).get("terms") or {}).get("lead_days"), "version": b["version"],
        "unmet_count": len(b.get("unmet") or []),
        "contact_captured": bool(contact or db.contacts_for_brief(row["id"]))}, step="review")
    n = made
    text = (f"Sent to {n} factor{'y' if n == 1 else 'ies'} that can make this box. Each one starts from its own rate "
            "card, so you already see a price; it turns green when the factory confirms it."
            if n else "None of the factories on Snaplogo can make this exact box yet. Try another style or print, "
                      "or we'll find a factory for you.")
    if made and not b.get("after_done"):
        text += "\n\n" + spec.question("after", b).split(". ", 1)[1]
        opts = spec.options("after", b)
    else:
        opts = spec.options("quote", b)
    db.msg_add(row["id"], "assistant", {"text": text, "options": opts, "submitted": True, "skipped": skipped})
    return brief_view(db.brief_get(row["id"]))


def h_quote_action(m, body):
    qrow = db.quote_get(m[0])
    if not qrow:
        raise ApiError(404, "Quote not found")
    d, act = qrow["data"], body.get("action")
    if qrow["status"] not in ("estimate", "needs_review"):
        raise ApiError(409, "This quote was already answered or replaced by a newer brief. Refresh your requests.")
    if act == "approve":
        status = "confirmed"
    elif act == "adjust":
        sel = json.loads(json.dumps(d["selected"]))
        for l in sel["lines"]:
            if l["key"] in (body.get("lines") or {}):
                l["per_box"] = round(float(body["lines"][l["key"]]), 2)
        for o in sel["one_time"]:
            if o["key"] in (body.get("one_time") or {}):
                o["inr"] = round(float(body["one_time"][o["key"]]))
        sel["per_box"] = round(sum(l["per_box"] for l in sel["lines"]), 2)
        sel["one_time_total"] = sum(o["inr"] for o in sel["one_time"] if not o.get("included"))
        sel["landed_per_box"] = round(sel["per_box"] + sel["one_time_total"] / sel["qty"], 2)
        sel["order_value"] = round(sel["per_box"] * sel["qty"])
        d["final"] = sel
        for b in d.get("breaks", []):              # keep the price-break table consistent at this quantity
            if b["qty"] == sel["qty"]:
                b.update({k: sel[k] for k in ("per_box", "one_time_total", "landed_per_box", "order_value", "lines", "one_time")})
        t = d["terms"]
        order = sel["order_value"] + sel["one_time_total"] + (t.get("freight") or 0)
        t.update({"total_before_gst": round(order), "gst": round(order * t["gst_pct"] / 100),
                  "total_with_gst": round(order * (1 + t["gst_pct"] / 100))})
        if body.get("lead_days"):
            d["terms"]["lead_days"] = int(body["lead_days"])
        status = "adjusted"
    elif act == "decline":
        status = "declined"
        d["decline_reason"] = body.get("reason") or "Not a fit right now"
    else:
        raise ApiError(400, "action must be approve, adjust or decline")
    if body.get("note"):
        d["maker_note"] = str(body["note"])[:300]
    d["responded_at"] = db.now()
    db.quote_put(qrow["id"], qrow["brief_id"], qrow["maker_id"], status, d)
    return quote_summary(db.quote_get(qrow["id"]), for_brand=False)


def h_console(_, __):
    mk = {r["id"]: maker_meta(r)["name"] for r in db.makers()}
    return {"health": h_health(None, None),
            "makers": h_makers(None, None),
            "briefs": [{"id": r["id"], "status": r["status"], "updated": r["updated"],
                        "fields": {k: v["value"] for k, v in (r["data"].get("fields") or {}).items()},
                        "version": r["data"].get("version", 0)} for r in db.briefs(50)],
            "quotes": [{"id": r["id"], "brief_id": r["brief_id"], "maker": mk.get(r["maker_id"], r["maker_id"]),
                        "status": r["status"], "per_box": (r["data"].get("final") or r["data"]["selected"])["per_box"],
                        "qty": r["data"]["selected"]["qty"], "updated": r["updated"]} for r in db.quotes(100)]}


def h_events(_, body):
    """POST /api/events: a batch from the browser tracker. Always 204 for a well-formed batch."""
    try:
        accepted, dropped = track.ingest(body)
    except ValueError as e:
        raise ApiError(400, str(e))
    track.ctx()["reply_headers"] = {"X-Events-Accepted": str(accepted), "X-Events-Dropped": str(dropped)}
    return NO_CONTENT


def h_funnel(_, __):
    try:
        return analytics.funnel(track.ctx().get("query") or {})
    except ValueError as e:
        raise ApiError(400, str(e))


# ---------------------------------------------------------------- level modules (L3 board, L4 look, ask)
# Each module exposes ROUTES = [(method, regex, fn)], fn(match_groups, body, H) -> dict, and never imports server.
from types import SimpleNamespace  # noqa: E402

H = SimpleNamespace(ApiError=ApiError, db=db, spec=spec, pricing=pricing, designs=designs, dieline=dieline, llm=llm,
                    get_brief=get_brief, get_maker=get_maker, brief_view=brief_view, estimate=estimate,
                    cheapest=cheapest, config=config, apply_set=apply_set, geometry=geometry, maker_meta=maker_meta,
                    rate_card=lambda b: pricing.full_rate_card(db.maker_get(b["maker_id"])["data"])
                    if b.get("maker_id") and db.maker_get(b["maker_id"]) else None)


def _module_routes():
    out = []
    for name in ("level_board", "level_look", "ask", "maker_api", "level_product"):
        try:
            mod = __import__(name)
        except ImportError:
            continue
        for meth, rx, fn in getattr(mod, "ROUTES", []):
            out.append((meth, rx, (lambda f: lambda m, body: f(m, body, H))(fn)))
    return out


ROUTES = [
    ("GET", r"/api/health", h_health), ("GET", r"/api/catalog", h_catalog),
    ("GET", r"/api/makers", h_makers), ("POST", r"/api/makers", h_maker_create),
    ("GET", r"/api/makers/([\w-]+)", h_maker_get), ("PUT", r"/api/makers/([\w-]+)", h_maker_put),
    ("POST", r"/api/makers/([\w-]+)/calibrate", h_maker_calibrate),
    ("GET", r"/api/makers/([\w-]+)/quotes", h_maker_quotes),
    ("POST", r"/api/price", h_price), ("POST", r"/api/dieline", h_dieline),
    ("POST", r"/api/briefs", h_brief_create), ("GET", r"/api/briefs/([\w-]+)", h_brief_get),
    ("PATCH", r"/api/briefs/([\w-]+)", h_brief_patch), ("POST", r"/api/briefs/([\w-]+)/chat", h_brief_chat),
    ("POST", r"/api/briefs/([\w-]+)/submit", h_brief_submit),
    ("POST", r"/api/briefs/([\w-]+)/preview", h_brief_preview),
    ("GET", r"/api/briefs/([\w-]+)/config", h_brief_config),
    ("POST", r"/api/briefs/([\w-]+)/config", h_brief_config_set),
    ("POST", r"/api/quotes/([\w-]+)/action", h_quote_action),
    ("GET", r"/api/console", h_console),
    ("GET", r"/api/briefs/([\w-]+)/families", lambda m, _: families_view(get_brief(m[0])["data"])),
    ("POST", r"/api/briefs/([\w-]+)/designs", lambda m, body: designs_view(get_brief(m[0])["data"], body or {})),
    ("GET", r"/api/designs", lambda _, __: {"families": designs.FAMILIES, "designs": list(designs.DESIGNS.values())}),
    ("POST", r"/api/events", h_events),
    ("GET", r"/api/admin/funnel", h_funnel),
    ("PUT", r"/api/admin/makers/([\w-]+)/listing", h_maker_listing),
] + _module_routes()

# brand writes that count as a real action on the brief (page-load creation and read-only previews don't)
ACTION_ROUTES = [("PATCH", r"/api/briefs/([\w-]+)"),
                 ("POST", r"/api/briefs/([\w-]+)/(chat|submit|config|ask|product)"),
                 ("DELETE", r"/api/briefs/([\w-]+)/product")]
MAX_EVENTS_BODY = 256 * 1024

STATIC = {"/": "index.html", "/brand/": "brand/index.html", "/maker/": "maker/index.html",
          "/console/": "console/index.html"}


class Handler(BaseHTTPRequestHandler):
    server_version = "SnaplogoQuoteStudio/1.0"

    def log_message(self, fmt, *args):
        if os.environ.get("QS_QUIET"):
            return
        sys.stderr.write("%s %s\n" % (time.strftime("%H:%M:%S"), fmt % args))

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        data = b"" if code == 204 else body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        if code != 204:
            self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _query(self):
        return {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}

    def _api(self, method):
        path = urlparse(self.path).path.rstrip("/") or "/"
        admin = admin_ok(self.headers, self._query())
        track.begin(self.headers, self.path, self.client_address[0] if self.client_address else None, admin)
        try:
            return self._route(method, path, admin)
        finally:
            track.end()

    def _fail(self, path, code, msg, extra=None):
        if code >= 500 or (code not in (401, 404) and path.startswith(("/api/briefs/", "/api/asks/"))):
            track.log("server_error", None, {"endpoint": re.sub(r"/[A-Z]{2}-[0-9A-F]{6,}|/\d+", "/:id", path),
                                             "status": code, "message": str(msg)[:120]})
        return self._send(code, {"error": msg, **(extra or {})})

    def _route(self, method, path, admin):
        for meth, pat, fn in ROUTES:
            m = re.fullmatch(pat, path)
            if m and meth == method:
                if admin_route(method, path) and not admin:
                    return self._send(401, {"error": "Admin key required", "admin": True})
                body = {}
                n = int(self.headers.get("Content-Length") or 0)
                if n > (MAX_EVENTS_BODY if path == "/api/events" else MAX_BODY):
                    return self._send(413, {"error": "Request too large"})
                if n:
                    try:
                        body = json.loads(self.rfile.read(n) or b"{}")
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        return self._send(400, {"error": "Body must be JSON"})
                    if not isinstance(body, dict):
                        return self._send(400, {"error": "Body must be a JSON object"})
                try:
                    out = fn(m.groups(), body)
                except ApiError as e:
                    return self._fail(path, e.code, e.msg, e.extra)
                except (TypeError, ValueError, KeyError, AttributeError) as e:
                    traceback.print_exc()                 # malformed input reaching a handler
                    return self._fail(path, 400, f"Bad request: {type(e).__name__}: {e}")
                except Exception as e:
                    traceback.print_exc()
                    return self._fail(path, 500, f"Server error: {type(e).__name__}: {e}")
                for am, rx in ACTION_ROUTES:
                    a = re.fullmatch(rx, path)
                    if a and am == method:
                        try:
                            db.brief_touch(a.group(1), body.get("level") if a.lastindex and
                                           a.group(a.lastindex) == "ask" else None)
                        except Exception:
                            pass
                        break
                if out is NO_CONTENT:
                    return self._send(204, b"", extra=track.ctx().get("reply_headers"))
                return self._send(200, out)
        return self._send(404, {"error": "No such endpoint"})

    def _html_headers(self, brand):
        fa = (os.environ.get("FRAME_ANCESTORS") or DEFAULT_FRAME_ANCESTORS).strip() if brand else "'self'"
        return {"Content-Security-Policy": f"frame-ancestors {fa}", "Referrer-Policy": "strict-origin-when-cross-origin"}

    def _brand_link(self, slug):
        """/b/<slug>: the brand studio locked to one factory, with first-touch attribution from the query."""
        row = db.maker_by_slug(slug)
        if not row or not row["active"]:
            page = (f"<!doctype html><meta charset=utf-8><title>Not found</title><p>No factory at "
                    f"/b/{html.escape(slug)}.</p>").encode()
            return self._send(404, page, "text/html; charset=utf-8", self._html_headers(True))
        q = self._query()
        track.begin(self.headers, self.path, self.client_address[0] if self.client_address else None)
        try:
            c = track.ctx()
            vid = c.get("visitor_id")
            fresh = not vid
            vid = vid or track.new_visitor_id()
            attrs = {**q, "via": q.get("via") or f"b/{row['slug']}",
                     "referrer": q.get("referrer") or q.get("ref") or self.headers.get("Referer"),
                     "landing_path": q.get("landing") or q.get("landing_path") or self.path}
            if c["ua_class"] != "bot":
                track.visitor_touch(vid, attrs, c["internal"], c["ua_class"])
            c["visitor_id"] = vid
            track.log("link_open", None, {"slug": row["slug"], "ua_class": c["ua_class"],
                                          **{k: q[k] for k in track.ATTR_KEYS if q.get(k)}})
            internal = c["internal"]
        finally:
            track.end()
        link = {"slug": row["slug"], "maker": row["id"], "name": maker_meta(row)["name"], "visitor": vid,
                "via": attrs["via"], "internal": internal}
        boot = json.dumps(link).replace("</", "<\\/")
        script = ("<script>window.QS_LINK=" + boot + ";(function(){try{var u=new URL(location.href);"
                  "if(!u.searchParams.get('maker')){u.searchParams.set('maker',window.QS_LINK.maker);"
                  "history.replaceState(history.state,'',u.pathname+u.search+u.hash);}}catch(e){}})();</script>")
        page = (WEB / "brand" / "index.html").read_text()
        page = page.replace("<head>", "<head>\n" + script, 1).replace(
            "<html", f'<html data-maker="{html.escape(row["id"])}" data-maker-slug="{html.escape(row["slug"])}"', 1).replace(
            '<a class="logo" href="/">', f'<a class="logo" href="/b/{html.escape(row["slug"])}">', 1)   # stay on the link
        extra = self._html_headers(True)
        if fresh:
            https = (self.headers.get("X-Forwarded-Proto") or "").lower() == "https"
            extra["Set-Cookie"] = (f"qs_vid={vid}; Path=/; Max-Age=31536000; HttpOnly; "
                                   + ("SameSite=None; Secure; Partitioned" if https else "SameSite=Lax"))
        return self._send(200, page.encode(), "text/html; charset=utf-8", extra)

    def _static(self):
        path = urlparse(self.path).path
        if path in ("/brand", "/maker", "/console"):
            return self._send(301, b"", "text/plain", {"Location": path + "/"})
        m = re.fullmatch(r"/b/([A-Za-z0-9-]{1,40})/?", path)
        if m:
            return self._brand_link(m.group(1).lower())
        if path.startswith("/uploads/"):
            base, rel = db.UPLOADS, path[len("/uploads/"):]
        else:
            base, rel = WEB, STATIC.get(path, path.lstrip("/"))
        target = (base / rel).resolve()
        if not target.is_relative_to(base.resolve()) or not target.is_file():
            return self._send(404, {"error": "Not found"})
        ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript",):
            ctype += "; charset=utf-8"
        if target.suffix == ".js":
            ctype = "text/javascript; charset=utf-8"
        extra = self._html_headers(path.startswith("/brand/")) if target.suffix == ".html" else None
        self._send(200, target.read_bytes(), ctype, extra)

    def do_GET(self):
        if self.path.startswith("/api/"):
            return self._api("GET")
        return self._static()

    def do_POST(self):
        return self._api("POST")

    def do_PUT(self):
        return self._api("PUT")

    def do_PATCH(self):
        return self._api("PATCH")

    def do_DELETE(self):
        return self._api("DELETE")


def fresh_demo_db():
    """SEED_ONLY_DEMO=1: start from an empty database holding only the demo factories. The old database file is
    kept beside it (quote_studio.<time>.bak.db), never deleted. Runs once: the new database remembers it was made
    this way, so restarts with the switch still on keep their data."""
    if os.environ.get("SEED_ONLY_DEMO") != "1":
        return None
    if db.DB.exists():
        db.init()
        if db.meta_get("seed_mode") == "demo_only":
            return None
        backup = db.DB.with_name(f"quote_studio.{time.strftime('%Y%m%d-%H%M%S')}.bak.db")
        db.DB.rename(backup)
        for ext in ("-wal", "-shm"):
            side = Path(str(db.DB) + ext)
            if side.exists():
                side.rename(Path(str(backup) + ext))
    else:
        backup = None
    db.init()
    db.meta_set("seed_mode", "demo_only")
    return backup


def seed():
    """Create the demo factories, and refresh them when the demo data changes (real factories are untouched)."""
    for mid in catalog.RETIRED_DEMO_MAKERS:
        if db.maker_get(mid):
            db.maker_delete(mid)
    for mid, data in catalog.DEMO_MAKERS:
        row = db.maker_get(mid)
        if row is None or row["data"].get("_demo_version") != catalog.DEMO_VERSION:
            db.maker_put(mid, {**data, "_demo_version": catalog.DEMO_VERSION})


def main():
    host = os.environ.get("HOST", "127.0.0.1").strip() or "127.0.0.1"
    port = int(os.environ.get("PORT", 8787))
    if host not in LOOPBACK and not os.environ.get("ADMIN_KEY", "").strip():
        sys.exit(f"Refusing to listen on {host} without ADMIN_KEY: the factory workspace and console would be open.")
    print(f"Data in {db.configure()}")
    backup = fresh_demo_db()
    if backup:
        print(f"SEED_ONLY_DEMO: started an empty database; the old one is at {backup}")
    db.init()
    seed()
    srv = ThreadingHTTPServer((host, port), Handler)
    print(f"Snaplogo Quote Studio on http://{'localhost' if host in LOOPBACK else host}:{port}")
    print(f"  brand link    http://localhost:{port}/b/kaveri")
    print(f"  admin key     {'required (ADMIN_KEY)' if os.environ.get('ADMIN_KEY') else 'off (local only)'}")
    print(f"  brand studio  http://localhost:{port}/brand/")
    print(f"  factory       http://localhost:{port}/maker/")
    print(f"  console       http://localhost:{port}/console/")
    print(f"  LLM: {'on, ' + llm.model() if llm.available() else 'off (no OPENAI_API_KEY in .env); chat runs on rules'}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

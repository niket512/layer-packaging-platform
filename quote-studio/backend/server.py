"""Manlink Quote Studio server: one process serving the API, the brand studio, the factory workspace
and the console. Python standard library only.

    python3 backend/server.py            # http://localhost:8787
    PORT=9000 python3 backend/server.py
    HOST=0.0.0.0 ADMIN_KEY=... DATA_DIR=/data python3 backend/server.py     # on a public host

Settings (environment or quote-studio/.env): HOST, PORT, DATA_DIR, ADMIN_KEY, FRAME_ANCESTORS, SEED_ONLY_DEMO,
AI_CAP_* (budget.py), OPENAI_* (llm.py). See README "Settings".
"""
import base64
import contextlib
import gzip
import hashlib
import hmac
import html
import json
import mimetypes
import os
import re
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))

import catalog  # noqa: E402
import chat  # noqa: E402
import db  # noqa: E402
import maker_auth  # noqa: E402
import designs  # noqa: E402
import dieline  # noqa: E402
import llm  # noqa: E402
import pricing  # noqa: E402
import reasons  # noqa: E402
import spec  # noqa: E402
import market  # noqa: E402
import analytics  # noqa: E402
import find_report  # noqa: E402
import factory_report  # noqa: E402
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
    ("POST", r"/api/find/embeddings/sync"),   # re-embed changed maker profiles (find_market.py)
]


# one change at a time per box: each write reads the brief, changes it and saves it whole, so two at once lost one
# (QA, 9 Dec, phone: the size saved on leaving its field and the weight tapped next went 2 ms apart; the size was lost)
_brief_locks, _brief_locks_guard = {}, threading.Lock()


def brief_lock(method, path):
    m = re.match(r"/api/briefs/([\w-]+)", path) if method != "GET" else None
    if not m:
        return contextlib.nullcontext()
    with _brief_locks_guard:
        if len(_brief_locks) > 5000:                # a long-running server: forget idle boxes
            for k in [k for k, v in _brief_locks.items() if not v.locked()][:2500]:
                _brief_locks.pop(k, None)
        return _brief_locks.setdefault(m.group(1), threading.Lock())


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


def maker_scope(headers):
    """The factories signed in on this browser (their workspaces /f/<name>, maker_auth.py): a frozenset of ids, or None.
    16 Dec: one browser may be signed in to several factories; each request is checked against the one it is for."""
    return frozenset(maker_auth.sessions(track._cookie(headers.get("Cookie"), maker_auth.COOKIE))) or None


def scope_allows(path, mids):
    """What a factory's own link may reach on admin routes: its own workspace routes, prices (h_price keeps it to
    its own rate card) and answers to its own quotes. Never another factory, the console, asks or analytics."""
    m = re.fullmatch(r"/api/makers/([\w-]+)(/.*)?", path)
    if m:
        return m.group(1) in mids
    if path == "/api/price":
        return True
    m = re.fullmatch(r"/api/quotes/([\w-]+)/action", path)
    if m:
        qrow = db.quote_get(m.group(1))
        return bool(qrow) and qrow["maker_id"] in mids
    return False


def scoped_maker():
    """The factories this request is limited to (private links without the admin key): a frozenset, else None."""
    c = track.ctx() or {}
    return None if c.get("admin") else c.get("maker_scope")


# ---------------------------------------------------------------- helpers

def set_scope(b, mid):
    """Put one factory in scope for this brief: the chat, prices and recommendations serve only it."""
    row = db.maker_get(mid) if mid else None
    if not row:
        for k in ("maker_id", "maker_name", "maker_styles", "maker_prints", "maker_prints_by_type", "maker_routes", "maker_flutes"):
            b.pop(k, None)
        return False
    rc = pricing.full_rate_card(row["data"])
    b.update(maker_id=mid, maker_name=maker_meta(row)["name"], maker_styles=pricing.styles_ready(rc),
             maker_prints=[m for m in rc["capability"]["print_methods"] if m != "none"],
             maker_prints_by_type={t: [m for m in pricing.print_methods_for(rc, r) if m != "none"]       # 16 Dec (BRAND_MATRIX D3)
                                   for t, r in (("corrugated", "corrugated"), ("carton", "card"), ("rigid", "rigid"))},
             maker_routes=pricing.routes_offered(rc), maker_flutes=pricing.flutes_by_ply(rc))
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


PRINT_WORD = {"flexo": "flexo", "offset": "offset (full colour)", "digital": "digitally",
              "screen": "screen print"}
MADE_WORD = {"corrugated": "corrugated boxes", "carton": "mono cartons", "rigid": "rigid boxes"}


def _and(xs):
    xs = [str(x) for x in xs]
    return " and ".join(xs) if len(xs) < 3 else ", ".join(xs[:-1]) + " and " + xs[-1]


def unmade_lines(b, changed):
    """What the brand just asked for that the factory in scope doesn't make, in plain words with what it does make
    (founder, 8 Dec: "say plainly that this manufacturer does not make it"). Only the fields this message changed;
    read from the factory's own ticks (capability), never guessed. [] when it makes everything asked."""
    row = db.maker_get(b.get("maker_id") or "") if b.get("maker_id") else None
    if not row or not changed:
        return []
    rc = pricing.full_rate_card(row["data"])
    cap, name = rc["capability"], b.get("maker_name") or row.get("name") or "This factory"
    v, eff = spec.values(b), spec.effective(b)[0]
    mats = pricing.materials_offered(rc)
    out = []
    say = (lambda t: out.append(f"{name} {t}."))
    mat = v.get("material") if "material" in changed else None
    if mat and mat not in mats:
        say(f"doesn't make {MADE_WORD[mat]}. They make {_and(MADE_WORD[m] for m in mats)}")
    route = eff.get("material") or v.get("material") or "corrugated"
    if "ply" in changed and route == "corrugated" and v.get("ply") and v["ply"] not in cap["plies"]:
        say(f"doesn't make {v['ply']}-ply board. They make {_and(f'{p}-ply' for p in cap['plies'])}")
    if "flute" in changed and route == "corrugated" and v.get("flute") and "reels" in pricing.board_sources(rc):
        miss = [f for f in pricing._flutes(v.get("ply") or eff.get("ply") or 3, v["flute"]) if f not in cap["flutes"]]
        if miss:
            say(f"doesn't run {miss[0]}-flute. They run {_and(f + '-flute' for f in cap['flutes'])}")
    pm = v.get("print_method") if "print_method" in changed else None
    if pm and pm != "none" and pm not in cap["print_methods"]:
        others = [PRINT_WORD[p] for p in cap["print_methods"] if p != "none"]
        say(f"doesn't print {PRINT_WORD[pm]}. " + (f"They print {_and(others)}" if others else "They make plain boxes only"))
    pc = v.get("print_colours") if "print_colours" in changed or "print_look" in changed else None
    if pc and (eff.get("print_method") in ("flexo", "screen", "offset")) and pc > (cap.get("max_colours") or 0) > 0:
        say(f"prints up to {cap['max_colours']} colours")
    fin = v.get("finish") if "finish" in changed else None
    if fin and fin != "none" and fin not in cap["finishes"]:
        have = [spec.ENUMS["finish"][f].lower() for f in cap["finishes"] if f != "none" and f in spec.ENUMS["finish"]]
        say(f"doesn't do {spec.ENUMS['finish'][fin].lower()}" + (f". They do {_and(have)}" if have else ""))
    if "extras" in changed:
        miss = [x for x in v.get("extras") or [] if x not in (cap.get("extras") or [])]
        if miss:
            say(f"doesn't do {_and(pricing.extra_name(x).lower() for x in miss)}")
    if "style" in changed and route != "rigid" and v.get("style") and v["style"] not in cap["styles"]:
        say(f"doesn't make the {spec.ENUMS['style'][v['style']].lower()}")
    if "carton_board" in changed and v.get("carton_board") and "carton" in mats \
            and v["carton_board"] not in pricing.carton_boards(rc):
        boards = rc["carton"]["boards"]
        say(f"doesn't stock {spec.ENUMS['carton_board'][v['carton_board']].lower()}. Their boards: "
            + _and(boards[k].get("label", k) for k in pricing.carton_boards(rc)))
    if "features" in changed:
        ops = rc["operations"]
        if "window" in (v.get("features") or []) and not ops["window_patch"]["offered"]:
            say("doesn't fit window film")
        if any(f in (v.get("features") or []) for f in ("window", "handle_holes", "vents")) and not ops["strip"]["offered"]:
            say("doesn't cut windows, handles or vents")
    return out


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
MAPS_RX = re.compile(r"https://(www\.)?(google\.[a-z.]+/maps|maps\.google\.[a-z.]+|maps\.app\.goo\.gl|goo\.gl/maps|g\.page)(/|\?|$)")


def clean_gstin(v):
    """A GSTIN in the standard 15-character form, else None (a half-typed one is not shown to brands)."""
    g = re.sub(r"\s+", "", str(v or "")).upper()
    return g if GSTIN_RX.fullmatch(g) else None


def listing_meta(data):
    """The factory's Google rating, entered by Manlink's admin (a factory cannot set its own)."""
    li = data.get("listing") or {}
    r = li.get("google_rating")
    if not isinstance(r, (int, float)) or isinstance(r, bool) or not 1 <= r <= 5:
        return None
    n = li.get("google_reviews")
    url = li.get("maps_url")
    return {"rating": round(float(r), 1),
            "reviews": n if isinstance(n, int) and not isinstance(n, bool) and n >= 0 else None,
            "url": url if isinstance(url, str) and MAPS_RX.match(url) else None}


def clean_listing(body):
    """Admin input {google_rating, google_reviews, maps_url} -> the stored listing, or None to clear it."""
    def number(key, lo, hi, cast):
        v = body.get(key)
        if v in (None, ""):
            return None
        try:
            v = cast(str(v).replace(",", "").strip())
        except ValueError:
            raise ApiError(400, "Google rating must be a number from 1 to 5" if key == "google_rating"
                           else "Review count must be a whole number", {"field": key})
        if not lo <= v <= hi:
            raise ApiError(400, "Google rating must be from 1 to 5" if key == "google_rating"
                           else "Review count must be 0 or more", {"field": key})
        return v
    rating = number("google_rating", 1, 5, float)
    reviews = number("google_reviews", 0, 100_000_000, int)
    url = str(body.get("maps_url") or "").strip()
    if url and not MAPS_RX.match(url):
        raise ApiError(400, "Paste the factory's Google Maps link (https://maps.app.goo.gl/… or https://www.google.com/maps/…)",
                       {"field": "maps_url"})
    if rating is None:
        return None
    return {"google_rating": round(rating, 1), "google_reviews": reviews, "maps_url": url or None, "updated": db.now()}


def maker_meta(row):
    p = row["data"].get("profile", {})
    return {"id": row["id"], "name": p.get("name") or row["id"], "city": p.get("city"), "pincode": p.get("pincode"),
            "area": p.get("area"), "years": p.get("years"), "demo": bool(p.get("demo")), "logo": p.get("logo"),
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


def _below_min_job(row, sp, qd):
    """20 Dec (audit): {min, value} when this order's value (boxes + one-time) is under the factory's minimum job for the box type."""
    try:
        mj = pricing.min_job_for_type(pricing.full_rate_card(row["data"]), qd.get("spec") or sp)
    except Exception:
        return None
    val = qd["selected"]["order_value"] + qd["selected"]["one_time_total"]
    return {"min": round(mj), "value": round(val)} if mj and val < mj else None


def estimate(eff, maker=None):
    """Instant estimate from the factory in scope (maker id), or across every active factory's rate card."""
    missing = spec.missing_for_quote(eff)
    if missing:
        return {"ready": False, "missing": missing}
    sp = spec.pricing_spec(eff)
    one = db.maker_get(maker) if maker else None
    rows = [one] if one else market.published(db)        # 22 Dec (MARKETPLACE_MATRIX 10): published, not demo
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
    sh = shipper_quote(eff, one, eff["outer_shipper"]) if one and eff.get("outer_shipper") else None
    for q in quotes if sh else []:                    # mono cartons by courier: the outer shipper the brand added
        q["shipper"] = sh
    lp = [x["selected"]["landed_per_box"] for x in res]
    pb = [x["selected"]["per_box"] for x in res]
    ot = [x["selected"]["one_time_total"] for x in res]
    ld = [x["terms"]["lead_days"] for x in res]
    return {"ready": True, "can_make": len(res), "factories": len(rows), "qty": sp["quantity"],
            "landed_min": min(lp), "landed_max": max(lp),
            # 22 Dec (user, live check No. 13): the price a box is rounded first, and the total is that price × quantity, so the two
            # the brand reads always agree (was boxes + one-time unrounded: "₹21.12 a box · ₹21,123 for 1,000")
            "order_min": min(round(x["selected"]["landed_per_box"] * x["selected"]["qty"]) for x in res),
            # 20 Dec (audit): the factory in scope's smallest job, when this order is under it (the factory re-prices it)
            **({"below_min_job": mj_} if one and (mj_ := _below_min_job(one, sp, res[0])) else {}),
            "per_box_min": min(pb), "per_box_max": max(pb), "one_time_min": min(ot), "one_time_max": max(ot),
            "lead_min": min(ld), "lead_max": max(ld), "weight_g": round(res[0]["selected"]["weight_kg_box"] * 1000),
            "gst_pct": min(x["terms"]["gst_pct"] for x in res),
            "freight_offered": bool(one) and freight_offered(one["data"]),
            "board": res[0]["board"]["label"],
            "quotes": sorted(quotes, key=lambda q: (q["below_moq"], q["landed_per_box"])), "cannot": cannot}


def freight_offered(rc):
    """Did the factory set any zone freight rate (else its quotes are ex-works, freight at actuals). Freight is off."""
    if not pricing.FREIGHT_ON:
        return False
    fr = ((rc or {}).get("commercial") or {}).get("freight")
    return isinstance(fr, dict) and "mode" not in fr and any(
        isinstance(fr.get(z), (int, float)) and not isinstance(fr.get(z), bool) for z in pricing.FREIGHT_ZONES)


def shipper_quote(eff, row, n):
    """A plain corrugated outer box (RSC) holding n mono cartons, priced on the same factory's corrugated route, for
    cartons sent by courier. None unless the brief is a mono carton by courier and this factory makes corrugated."""
    try:
        n = int(n or 0)
        rc = pricing.full_rate_card(row["data"])
        if n < 1 or eff.get("usage") != "courier" or "corrugated" not in pricing.routes_offered(rc):
            return None
        s = pricing.norm_spec(spec.pricing_spec(eff), rc)
        if s.get("route") != "card":                  # on flute (litho-lam) already ships as a corrugated box
            return None
        outer = pricing.geometry_for(s, rc)["outer_mm"]
    except Exception:
        return None
    best = None                                       # n cartons as a x b x c, the arrangement with the least board
    for a in range(1, n + 1):
        for b_ in range(1, n + 1):
            if n % (a * b_):
                continue
            c = n // (a * b_)
            L, W, H = sorted(outer[:2], reverse=True) + [outer[2]]
            d = [L * a, W * b_, H * c]
            area = d[0] * d[1] + d[0] * d[2] + d[1] * d[2]
            if best is None or area < best[0]:
                best = (area, d)
    inner = [round(x + SHIPPER_CLEARANCE_MM) for x in best[1]]
    qty = -(-int(s["quantity"]) // n)
    sp = {"design": "0201", "style": "rsc", "inner_dims": inner, "quantity": qty, "material": "corrugated",
          "print_method": "none", "ply": 3}
    for attempt in (sp, {k: v for k, v in sp.items() if k != "design"}):   # the factory's own RSC, or the bare style
        try:
            q = pricing.quote(attempt, row["data"], maker_meta(row), breaks=[qty])
        except Exception:
            continue
        if q["can_make"]:
            sel = q["selected"]
            total = round(sel["landed_per_box"] * qty)
            return {"n": n, "qty": qty, "inner_mm": inner, "board": q["board"]["label"],
                    "per_shipper": sel["landed_per_box"], "per_box": round(total / int(s["quantity"]), 2),
                    "total": total, "one_time_total": sel["one_time_total"],
                    "label": f"Outer shipper, {n} carton{'s' if n > 1 else ''} each"}
    return None


SHIPPER_CLEARANCE_MM = 6       # room around the cartons inside a shipper (mm per dimension)


def shipper_offer(eff, row):
    """Review: should a mono carton by courier get an outer shipper, and at what price (1, 2, 4 cartons a shipper).
    None when it isn't a mono carton by courier; {"note"} when the factory doesn't make corrugated."""
    try:
        rc = pricing.full_rate_card(row["data"])
        s = pricing.norm_spec(spec.pricing_spec(eff), rc)
    except Exception:
        return None
    if eff.get("usage") != "courier" or s.get("route") != "card":
        return None
    opts = [o for o in (shipper_quote(eff, row, n) for n in spec.SHIPPER_N) if o]
    if not opts:
        return {"note": "Needs an outer shipper by courier", "options": [], "n": 0}
    return {"options": opts, "n": int(eff.get("outer_shipper") or 0)}


def estimate_line(e):
    if not e or not e.get("ready") or not e.get("can_make"):
        return None
    return (f"₹{e['landed_min']:.2f}–₹{e['landed_max']:.2f} per box all-in at {e['qty']:,} "
            f"from {e['can_make']} factories")


def cheapest(eff, maker=None):
    """Lowest all-in price per box (from the factory in scope), or None if it can't be made."""
    if not maker:                                    # 22 Dec (market): the lowest among published factories, one memoised quote each
        if spec.missing_for_quote(eff):
            return None
        sp = spec.pricing_spec(eff)
        return market.lowest(db, sp, [sp["quantity"]])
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
                it["hint"] = "No factory on Manlink makes this yet"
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
           "created": row["created"], "updated": row["updated"], "responded_at": d.get("responded_at"),
           **({"sample_request": d["sample_request"]} if d.get("sample_request") else {}),
           **({"shipper": d["shipper"]} if d.get("shipper") else {})}
    if not for_brand:
        out.update({"review": d.get("review"), "routing": d.get("routing"), "explain": d.get("explain"),
                    "spec": d.get("spec"),             # what was priced: the factory's Brief panel lists exactly this
                    "board": d.get("board"), "layout": d.get("layout"), "brief_id": row["brief_id"],
                    "decline_reason": d.get("decline_reason")})
    return out


def geometry(eff):
    if not (eff.get("style") and eff.get("inner_dims")):
        return None
    try:
        ns = pricing.norm_spec(spec.pricing_spec(eff))
        if ns.get("route") in ("card", "rigid"):   # carton board: its GSM sets the thickness; rigid: greyboard + wraps
            return pricing.geometry_for(ns, None)
        return pricing.apply_design(dieline.generate(ns["style"], ns["inner_dims"], ns["flute"],
                                pricing.ply_caliper(ns["ply"]), ns["features"], ns["form"],
                                design=ns.get("design")), ns)
    except Exception:
        return None


CONFIG_ENUMS = {"style": "style", "print_look": "print_look", "finish": "finish", "strength": "strength",
                "insert": "insert", "design_status": "design_status"}
CONFIG_HINTS = {"insert": {"partition": "fewer factories make these", "insert": "fewer factories make these"},
                "design_status": {"repeat": "a box made for you before"}}


LOOK_SUITS = {"logo": {"flexo", "digital", "screen", "offset"}, "full": {"offset", "digital"}}   # = level_look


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
    if key in spec.SIZE_KEYS and isinstance(value, dict) and "unit" in value:
        try:
            unit = value["unit"] if value["unit"] in spec.UNIT_MM else None
            nums = [float(value[x]) for x in ("l", "w", "h")]
            value = spec.to_mm(nums, unit)                      # UNITS_MATRIX U2: converted once, exactly
        except (KeyError, TypeError, ValueError):
            raise ApiError(400, "Enter length, width and height")
        if unit is None:
            raise ApiError(400, "Enter length, width and height")
        spec.keep_typed(b, key, nums, unit)                     # U3: shown back exactly as typed
        if min(value) <= 0:
            raise ApiError(400, "Sizes must be above zero")
    if key not in spec.FIELDS:
        raise ApiError(400, f"Unknown field {key}")
    try:
        if spec.clean(key, value) is None:
            raise ValueError
    except (ValueError, TypeError) as e:
        if str(e).startswith("A box needs"):
            raise ApiError(400, str(e))
        raise ApiError(400, f"Check the {spec.FIELDS.get(key, key).lower()}: that value isn't valid")
    if key == "inner_dims":
        f.pop("product_dims", None)
    if key == "product_dims":
        f.pop("inner_dims", None)
    if key == "print_look":
        tapped = b.get("print_method_by") == "brand"        # the brand picked a method on the Printing row
        pm = (f.get("print_method") or {}).get("value")
        fits = pm in LOOK_SUITS.get(value, ())
        for k in ("print_method", "print_colours"):
            if (f.get(k) or {}).get("source") != "user" or (k == "print_method" and tapped and not fits):
                f.pop(k, None)
        if tapped and not fits:
            b.pop("print_method_by", None)                  # it doesn't suit the new look: our ★ again
    if key == "style":
        b["style_kept"] = True
        d = designs.get((f.get("design") or {}).get("value"))
        if d and d["base"] != value:          # a style typed or picked directly replaces the design
            f.pop("design", None)
    return value


NO_PRINT_DROPS = ("print_sides", "finish", "print_colours", "coverage", "print_method")


def apply_set(b, updates, source="user"):
    """Apply several field changes at once (a board bundle sets ply, flute and strength together). A new material
    moves the design to its twin in that material (material_swap), keeping the design's own source and the size."""
    clean = {k: _clean_set(b, k, v) for k, v in updates.items()}
    f = b.setdefault("fields", {})
    if clean.get("print_look") == "none":            # no print: the print's extras go with it (QA 1: they were hidden
        for k in NO_PRINT_DROPS:                     # from the screen but still priced and listed)
            if k not in clean:
                f.pop(k, None)
        rigid = spec.is_rigid({"material": clean.get("material") or (f.get("material") or {}).get("value"),
                               "design": clean.get("design") or (f.get("design") or {}).get("value")})
        ex = [x for x in (f.get("extras") or {}).get("value") or [] if rigid and x in spec.PLAIN_EXTRAS]
        if "extras" in f and "extras" not in clean:
            if ex:
                f["extras"]["value"] = ex
            else:
                f.pop("extras", None)
    if "print_method" in clean and source == "user":
        b["print_method_by"] = "brand"                      # kept when the look changes (if it suits the look)
    swap = None
    if clean.get("material") and "design" not in clean and b.get("maker_id"):
        cur_d = (f.get("design") or {}).get("value")
        row = db.maker_get(b["maker_id"])
        mrc = pricing.full_rate_card(row["data"]) if row else None
        swap = material_swap(cur_d, clean["material"], mrc)
        if swap is not None:
            dsrc = (f.get("design") or {}).get("source") or source
            for k in ("design", "style", "family"):
                f.pop(k, None)
        elif clean["material"] == "rigid" and not cur_d and "family" not in clean and mrc \
                and pricing.rigid_designs(mrc):
            clean["family"] = "rigid"               # no box yet: Rigid opens the Rigid box family
        if clean["material"] == "rigid":
            clean.pop("backing", None)
            f.pop("backing", None)
    if "family" in clean and "design" not in clean:   # a new family drops a design from another family
        cur = designs.get((f.get("design") or {}).get("value"))
        if cur and not designs.family_holds(clean["family"], cur):    # (the rigid umbrella keeps a rigid design)
            f.pop("design", None)
            if (f.get("style") or {}).get("value") == cur["base"]:
                f.pop("style", None)
    d = designs.get(clean.get("design"))
    if d:                                     # a design also sets its style and family, so older code paths agree
        clean.setdefault("style", d["base"])
        if clean.get("family") == designs.RIGID_UMBRELLA and designs.family_holds(designs.RIGID_UMBRELLA, d):
            clean["family"] = d["family"]     # "a rigid box" + a rigid design: the design's own rigid family
        clean.setdefault("family", d["family"])
        b["style_kept"] = True
    # the same design again ("Looks right" confirming our pick) keeps the size on the brief (QA B1)
    same = bool(d) and (f.get("design") or {}).get("value") == d["code"] and "inner_dims" in f
    spec.set_fields(b, clean, source)
    if swap:                                  # the same box in the new material: same size, the design's own source
        t = designs.get(swap)
        spec.set_fields(b, {"design": swap, "style": t["base"], "family": t["family"]}, dsrc)
        b["style_kept"] = True
    if d and not same and "inner_dims" not in clean and "product_dims" not in clean and "product_dims" not in f \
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
        was = (cur.get("design") or {}).get("value")
        spec.set_fields(b, {k: v for k, v in body["assume"].items() if k in spec.FIELDS and
                            (k not in cur or cur[k]["source"] in ("preset", "suggested"))}, "preset")
        cur = b.get("fields") or {}
        now = (cur.get("design") or {}).get("value")
        if now != was and designs.get(now) and "product_dims" not in cur \
                and (cur.get("inner_dims") or {}).get("source") not in OWN:
            # a new box type's design opens at its own typical size (the size its tile priced), as a design tap does
            spec.set_fields(b, {"inner_dims": designs.typical_dims(now)}, "preset")
        pl =(b.get("fields") or {}).get("print_look") or {}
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
        # set here, not through `typ`: eff above still holds the old size, so `typ` would skip it (QA fix 3/10)
        f["inner_dims"] = {"value": designs.typical_dims(design), "source": "preset"}
    elif not (eff.get("inner_dims") or eff.get("product_dims")):
        typ["inner_dims"] = (designs.FAMILIES.get(fam) or designs.FAMILIES["mailer"])["dims"]
    for k, v in typ.items():
        if not eff.get(k) and not (k == "print_look" and eff.get("print_method")):
            f[k] = {"value": v, "source": "preset"}
    return b2


_PD_MEMO = {}


_PR_MEMO, _PR_RC = {}, {}


def print_rank(scope, eff, have, look):
    """24 Dec (user: pick the cheapest method that can make the box): the print routes that suit this look, cheapest landed ₹ a box
    first at the brief's quantity, on the factory in scope (an id, or a draft rate card from Quote a job). None = can't tell yet
    (no size): the usual order stands. Only the routes the factory runs come in; one it can't make this box on goes last."""
    if spec.missing_for_quote(eff):
        return None
    row, meta = None, None
    if isinstance(scope, dict):
        rc, key0 = pricing.full_rate_card(scope), None
    else:
        row = db.maker_get(scope or "")
        if not row:
            return None
        key0 = (row["id"], row.get("updated"))
        rc = _PR_RC.get(key0)
        if rc is None:
            if len(_PR_RC) > 200:
                _PR_RC.clear()
            rc = _PR_RC[key0] = pricing.full_rate_card(row["data"])
        meta = maker_meta(row)
    base = {k: v for k, v in eff.items() if k not in ("print_method", "print_colours", "coverage")}
    try:                                         # only the methods the Look step offers for this box type and look (level_look.ROUTE_METHODS)
        route = pricing.norm_spec(spec.pricing_spec({**base, "print_method": have[0]}), rc)["route"]
    except (ValueError, KeyError, TypeError):
        return None
    route = "corrugated" if route == "litholam" and base.get("material") != "carton" else route
    import level_look
    offered = level_look.ROUTE_METHODS.get((route, look))
    have = [m for m in have if offered is None or m in offered]
    if len(have) < 2:
        return have or None
    key = key0 and (key0, look, tuple(have), json.dumps(spec.pricing_spec(base), sort_keys=True, default=str))
    if key and key in _PR_MEMO:
        return _PR_MEMO[key]
    price = {}
    for m in have:
        e = {**base, "print_method": m, "print_colours": 1 if look == "logo" else 4, "coverage": "logo" if look == "logo" else "full"}
        e.setdefault("board_colour", "white" if look == "full" else "kraft")
        e.setdefault("print_sides", "outside")
        try:
            q = pricing.quote(spec.pricing_spec(e), rc, meta, breaks=[e.get("quantity") or 1000])
            price[m] = q["selected"]["landed_per_box"] if q.get("can_make") and q.get("selected") else None
        except (ValueError, KeyError, TypeError, ZeroDivisionError):
            price[m] = None
    out = sorted(have, key=lambda m: (price[m] is None, price[m] or 0, have.index(m))) if any(v is not None for v in price.values()) else None
    if key:
        if len(_PR_MEMO) > 20000:
            _PR_MEMO.clear()
        _PR_MEMO[key] = out
    return out


spec.PRINT_RANK = print_rank


def _price_design(b, rc, row, code, fam, look=None):
    if row is None:                                  # 22 Dec (market): the lowest among published factories that can make it
        best = (None, None)
        b2 = _trial_brief(b, fam, code, look)        # keyed by what is priced, so briefs that differ only elsewhere share it
        e2, _ = spec.effective(b2)
        fk = json.dumps([spec.pricing_spec(e2) if not spec.missing_for_quote(e2) else e2, (b2.get("fields") or {}).get("print_look"),
                         (b2.get("fields") or {}).get("print_method")], sort_keys=True, default=str)
        for r in market.published(db):
            k = (r["id"], r.get("updated"), code, fam, look, fk)
            if k not in _PD_MEMO:
                if len(_PD_MEMO) > 20000:
                    _PD_MEMO.clear()
                _PD_MEMO[k] = _price_design(b, market.full_card(r), r, code, fam, look)
            p, e = _PD_MEMO[k]
            if p is not None and (best[0] is None or p < best[0]):
                best = (p, e)
        if best[1] is None:
            b2 = _trial_brief(b, fam, code, look)
            best = (None, spec.effective(b2)[0])
        return best
    b2 = _trial_brief(b, fam, code, look)
    eff, _ = spec.effective(b2)
    try:
        qd = pricing.quote(spec.pricing_spec(eff), rc, maker_meta(row), breaks=[eff.get("quantity") or 1000])
    except Exception:
        qd = None
    if not (qd and qd["can_make"]) and look is None and ((b2["fields"].get("print_look") or {}).get("source") == "preset"
                                                         and eff.get("print_look") == "full"):
        return _price_design(b, rc, row, code, fam, "logo")      # full colour doesn't fit this box here: a logo
    if not (qd and qd["can_make"]) and (b2["fields"].get("print_look") or {}).get("source") == "preset" \
            and not (b2["fields"].get("print_method") or {}).get("value"):
        # 17 Dec (AUDIT_FIX_MATRIX_1 B1): the typical look can't be printed here (no offset on this box type): the type's own
        # method, then plain; the tile shows the first that can be made
        ps = spec.pricing_spec(eff)
        routes = [eff["material"]] if eff.get("material") in ("corrugated", "carton", "rigid") else pricing.design_materials(ps)
        own = list(dict.fromkeys(m for r_ in routes for m in pricing.print_methods_for(rc, "card" if r_ == "carton" else r_)
                                 if m not in ("none", ps.get("print_method"))))
        for m_ in own + ["none"]:
            b3 = json.loads(json.dumps(b2))
            b3["fields"]["print_method"] = {"value": m_, "source": "preset"}
            if m_ == "none":
                b3["fields"]["print_look"] = {"value": "none", "source": "preset"}
            e3, _ = spec.effective(b3)
            try:
                q3 = pricing.quote(spec.pricing_spec(e3), rc, maker_meta(row), breaks=[e3.get("quantity") or 1000])
            except Exception:
                q3 = None
            if q3 and q3["can_make"]:
                return q3["selected"]["landed_per_box"], e3
    return (qd["selected"]["landed_per_box"] if qd and qd["can_make"] else None), eff


def _scope(b):
    if market.is_market(b):                          # 22 Dec: every published factory; options from their union
        return None, market.union_card(db)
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


SWITCH_MATERIALS = ("corrugated", "carton", "rigid")   # the Made of switch on Box type (Rigid "soon" where not made)
RIGID_SOON = {"value": "rigid", "label": "Rigid", "soon": True, "line": "Rigid boxes coming soon."}
# a rigid design back to the folded box it is the twin of (designs.json rigid_twin, reversed; R-NECK has none: 0300)
FOLDED_OF = {"R-LID": "0300", "R-LIDF": "0330", "R-DRAW": "0509", "R-BOOK": "0418", "R-NECK": "0300", "R-FOLD": "0418", "R-HINGE": "0409", "R-DOOR": "0418"}
RIGID_FOR_FAMILY = {"mailer": "R-BOOK", "lidbase": "R-LID", "sleeve": "R-DRAW"}   # no twin: the closest rigid box


def material_swap(code, mat, rc):
    """The design a brief moves to when the brand picks this material (RIGID_SPEC §4 twins): a folded design picked as
    Rigid becomes its rigid twin (0300 -> R-LID ...), a rigid design picked as Corrugated / Mono carton goes back to its
    folded box. None: keep the design (it is made that way, or there is none); "" : no such box here (clear it)."""
    d = designs.get(code)
    if not d or rc is None:
        return None
    if mat == "rigid":
        if designs.rigid_only(d) or "rigid" not in pricing.routes_offered(rc):
            return None
        made = pricing.rigid_designs(rc)
        for c in (designs.rigid_twin(code), RIGID_FOR_FAMILY.get(d["family"]), "R-LID", "R-BOOK"):
            if c and c in made:
                return c
        return next(iter(made), "")
    if mat in ("corrugated", "carton") and designs.rigid_only(d):
        c = FOLDED_OF.get(code)
        return c if c and design_in_material(c, rc, mat) and c in pricing.maker_designs(rc) else ""
    return None


def design_in_material(code, rc, mat):
    """This factory can make this design as this material: a route of the design's own (designs.json `materials`)
    that the factory runs and that belongs to the material, and ticked for it (capability.designs_by_material)."""
    d = designs.get(code)
    offered = pricing.routes_offered(rc)
    if not d or not any(r in offered and pricing.design_material(r) == mat for r in designs.materials_of(d)):
        return False
    # Mono carton lists real carton styles only: designs with a card route (tuck-end, pillow, window, sleeve ...),
    # made in card or, where the factory only laminates, on flute. Mailers, shipping boxes and displays that exist
    # only as printed card laminated on corrugated are not cartons to a buyer (founder, 11 Dec 2026)
    if mat == "carton" and "card" not in designs.materials_of(d):
        return False
    by = rc["capability"].get("designs_by_material")
    ticked = by.get(mat) if isinstance(by, dict) else None
    return not isinstance(ticked, list) or code in ticked


def made_of_switch(rc):
    """The Made of switch on Box type: the materials this factory makes with at least one design each, and per
    material the designs and families it can make in it. None when it makes only one (no switch shown)."""
    opts, makes = [], pricing.maker_designs(rc)
    for m in SWITCH_MATERIALS:
        if m not in pricing.materials_offered(rc):
            continue
        codes = [c for c in makes if designs.get(c)["family"] in designs.FAMILIES and design_in_material(c, rc, m)]
        if codes:
            opts.append({"value": m, "label": pricing.MATERIAL_LABEL[m], "codes": codes,
                         "families": list(dict.fromkeys(designs.get(c)["family"] for c in codes))})
    if len(opts) < 2:
        return None
    for o in opts:                                 # a box picked in another material moves to its twin (no clear)
        o["swaps"] = {c: t for c in makes if designs.get(c) and (t := material_swap(c, o["value"], rc))
                      and t in o["codes"]}
    return {"options": opts}          # 16 Dec (BRAND_MATRIX A1): only the box types this factory makes; no "Rigid · Coming soon"


def single_material(rc):
    """Step 1 at a factory that makes one material (no switch): that material, pre-chosen, so the stepper and the
    summary can name it ({value, label}); None where it makes two or more (or none)."""
    if made_of_switch(rc):
        return None
    makes = pricing.maker_designs(rc)
    for m in SWITCH_MATERIALS:
        if m in pricing.materials_offered(rc) and any(designs.get(c)["family"] in designs.FAMILIES
                                                      and design_in_material(c, rc, m) for c in makes):
            return {"value": m, "label": pricing.MATERIAL_LABEL[m]}
    return None


def switch_material(b, rc):
    """The material that filters Box type and Design: set on the brief by the brand (a tap here or on Material &
    size, their chat words, their photo), never our own guess; only at a factory the switch shows for."""
    f = (b.get("fields") or {}).get("material") or {}
    mat = f.get("value")
    if f.get("source") in (None, "preset", "suggested") or mat not in SWITCH_MATERIALS:
        return None
    sw = made_of_switch(rc)
    return mat if sw and any(o["value"] == mat for o in sw["options"]) else None


def is_mono(rc, mat=None, sw=None):
    """Box type and Design group by the mono carton families (designs.CARTON_FAMILIES): Mono carton chosen on the
    switch, or a factory that makes mono cartons only."""
    return False          # off until the brand Design step handles the c_* keys (MONO_BUILD.md: deferred)


def family_groups(mono):
    """(key, family, designs) in display order: the mono carton families (hidden designs left out), else FAMILIES."""
    if mono:
        return [(k, f, designs.in_carton_family(k)) for k, f in designs.CARTON_FAMILIES.items()]
    return [(k, f, designs.in_family(k)) for k, f in designs.FAMILIES.items()]


def families_view(b):
    """L1: the families this factory can make, each with its design count and a from-price. With a material on
    the brief (the Made of switch) only the designs this factory makes in it count."""
    row, rc = _scope(b)
    eff, _ = spec.effective(b)
    sw = made_of_switch(rc)
    mat = switch_material(b, rc)
    mono = is_mono(rc, mat, sw)
    out = []
    for key, fam, pool in family_groups(mono):
        prices, n, makeable, common, best = [], 0, [], [], None
        for d in pool:
            if mat and not design_in_material(d["code"], rc, mat):
                continue
            p, _e = _price_design(b, rc, row, d["code"], d["family"] if mono else key)
            if p is not None:
                n += 1
                prices.append(p)
                makeable.append(d["code"])
                sc = designs.fit(d, eff.get("usage"), eff.get("shape"), eff.get("weight_band"), None)[0]
                if best is None or (sc, -p) > (best[0], -best[1]):
                    best = (sc, p, d["code"])
                if d.get("d2c", 2) >= 2:
                    common.append(p)
        if not n:
            continue
        own_size = bool(eff.get("inner_dims") or eff.get("product_dims"))
        start = fam["hero"] if fam["hero"] in makeable else makeable[0]
        sd = designs.get(start)                         # the tile shows the design the preview will start on
        lo, hi, pending = (1.0, 1.0, []) if row is None else range_ratio(_trial_brief(b, sd["family"] if mono else key, start))   # market: no ranges
        ad = sd.get("art_dims")
        if key in ("tray", "c_display") and ad:         # a tray tile reads as a tray, not a tall box (QA fix 13)
            ad = [ad[0], ad[1], min(ad[2], round(0.3 * max(ad[0], ad[1]), 2))]
        own = designs.FAMILIES.get(sd["family"]) or {}  # a mono family borrows art and size from its design's family
        out.append({"key": key, "label": fam["label"], "for": fam["for"], "art": sd.get("art_recipe") or fam.get("art") or own.get("art"),
                    "art_dims": ad, "dims": fam.get("dims") or own.get("dims"), "hero": fam["hero"], "start": start,
                    **({"set_family": designs.get(best[2])["family"],          # mono: the brief's own family to set
                        "real": sorted({designs.get(c)["family"] for c in makeable})} if mono else {}),
                    "designs": n, "from_price": min(prices),
                    "best": best[2], "best_score": best[0],      # its best fit for the product (step 2's default)
                    "price_low": round(min(prices) * lo, 2), "price_high": round(min(prices) if row is None else max(common or prices) * hi, 2),
                    "pending": pending,
                    "at": "your size" if own_size else "a typical size",
                    "current": (designs.carton_family(designs.get(eff.get("design"))) if mono else eff.get("family")) == key})
    hidden = [] if mono else [designs.FAMILIES[k]["label"] for k in designs.FAMILIES   # rigid: shown only where made, never as noise
                              if k not in {f["key"] for f in out} and k not in designs.RIGID_FAMILIES]
    # the best fit for the product; on a tie the catalogue's own order (mailer first), not the cheapest family
    # (nothing known about the product yet: the catalogue's first box type)
    told = any(eff.get(k) for k in ("usage", "shape", "weight_band"))
    rec = max(reversed(out), key=lambda f: f["best_score"], default=None) if told else (out[0] if out else None)
    return {"families": out, "not_made": hidden, "maker": scope_meta(b), "mono": mono,
            "market": {"makers": market.makers_count(db)} if row is None else None,
            "recommended": rec["key"] if rec else None,          # step 2 opens on it when the brief has no box type
            "made_of": {**sw, "current": mat} if sw else None,
            "single": None if sw else single_material(rc),       # step 1 pre-chosen at a one-material factory
            "presets": [{"key": k, "label": p["label"], "hint": p["hint"]} for k, p in spec.PRESETS.items()]}


def designs_view(b, body):
    """Step 2 (Box type & design): every design in a family the factory makes, ranked by fit to the brand's
    product, each priced. family "all": every family's designs (in the brand's material), ranked the same way."""
    row, rc = _scope(b)
    eff, _ = spec.effective(b)
    fam = body.get("family") or eff.get("family") or "mailer"
    if fam != "all" and not designs.is_family(fam) and fam not in designs.CARTON_FAMILIES:
        raise ApiError(400, "Unknown box family")
    cur = eff.get("design")
    cards, not_made = [], 0
    inner = None
    mat = switch_material(b, rc)                    # the Made of switch: only designs made in that material
    if fam == "all":                                # mono carton: every carton family's designs (as the type row)
        pool = [d for k, _f, ds in family_groups(is_mono(rc, mat, made_of_switch(rc))) for d in ds]
    else:
        pool = designs.in_carton_family(fam) if fam in designs.CARTON_FAMILIES else designs.in_family(fam)
    fam_designs = [d for d in pool if not mat or design_in_material(d["code"], rc, mat)]
    not_made = len(pool) - len(fam_designs)
    codes = {d["code"] for d in fam_designs}
    first = cur if cur in codes else None
    first = first or next((d["code"] for d in fam_designs), None)
    lo, hi, pending = range_ratio(_trial_brief(b, designs.get(first)["family"], first)) if first and row is not None else (1.0, 1.0, [])
    for d in fam_designs:
        price, deff = _price_design(b, rc, row, d["code"], d["family"])
        if price is None:
            not_made += 1
            continue
        inner = inner or deff.get("inner_dims")
        score, why = designs.fit(d, eff.get("usage"), eff.get("shape"), eff.get("weight_band"), deff.get("inner_dims"))
        cards.append({"code": d["code"], "name": d["name"], "family": d["family"], "summary": d["summary"], "closure": d["closure"],
                      "opening": d["opening"], "art": d.get("art_recipe") or {"r": "slotted"},
                      "art_dims": d.get("art_dims"), "price": price,
                      "price_low": round(price * lo, 2), "price_high": round(price * hi, 2),
                      "score": score, "why_not": why, "good_for": designs.good_for(d), "d2c": d.get("d2c", 2),
                      "fefco": d["code"][0].isdigit(), "current": d["code"] == cur,
                      # rigid designs have exact geometry of their own (dielines/rigid.py), not a closest-die stand-in
                      "approx": d["code"] not in dieline.DESIGN_GENERATORS and not designs.rigid_only(d),
                      "base": d["base"], "pieces": d.get("pieces", 1)})
    sel = next((c for c in cards if c["current"]), None)
    if sel and row is not None:    # the selected card shows the sidebar's own range (one source, QA fix 10); none in the market
        est = estimate(eff, b.get("maker_id"))
        r = price_range(b, eff, est) if est.get("landed_min") is not None \
            and abs(est["landed_min"] - sel["price"]) < 0.01 else None
        if r:
            sel["price_low"], sel["price_high"] = r["low"], r["high"]
    fits = sorted([c for c in cards if not c["why_not"]], key=lambda c: (-c["score"], c["price"]))
    less = sorted([c for c in cards if c["why_not"]], key=lambda c: (-c["score"], c["price"]))
    cheap = min((c for c in fits if c["score"] >= 60), key=lambda c: c["price"], default=None)
    if fits:                       # our pick, with its reason; "Lowest price" only on another card
        fits[0]["recommended"] = True
        fits[0]["reason"] = (reasons.design_reason(designs.get(fits[0]["code"]), eff, cheapest=cheap is fits[0])
                             or reasons.fallback("design", fits[0]["code"], eff))     # never a bare badge
    if cheap and cheap is not fits[0]:
        cheap["badge"] = "Lowest price"
    own_size = bool(eff.get("inner_dims") or eff.get("product_dims"))
    return {"family": fam, "label": "All box types" if fam == "all" else "Rigid box" if fam == designs.RIGID_UMBRELLA
            else (designs.FAMILIES.get(fam) or designs.CARTON_FAMILIES[fam])["label"], "fits": fits, "less": less, "pending": pending,
            "not_made": not_made, "inner_dims": inner, "own_size": own_size,
            "qty": eff.get("quantity") or 1000, "look": eff.get("print_look") or "logo",
            "size_presets": [{"label": lab, "value": dm, "key": "product_dims"}
                             for lab, dm in spec.SIZE_PRESETS.get(eff.get("category"), [])],
            "box_sizes": [{"label": lab, "value": dm, "key": "inner_dims"} for lab, dm in
                          (("Small", [150, 100, 60]), ("Medium", [250, 200, 80]), ("Large", [400, 300, 250]))]}


def fit_to_maker(b):
    """After a factory switch: drop the material, box type and design the new factory can't make (QA fix 1), so the
    brand lands on the earliest step it must choose again. The same lists as Box type and Design decide. Returns
    the fields dropped."""
    row = db.maker_get(b.get("maker_id") or "")
    if not row:
        return []
    rc = pricing.full_rate_card(row["data"])
    f, out = b.setdefault("fields", {}), []

    def drop(*keys):
        for k in keys:
            if f.pop(k, None) is not None:
                out.append(k)
    mat = (f.get("material") or {}).get("value")
    if mat and mat not in pricing.materials_offered(rc):
        drop("material", "backing", "carton_board", "carton_gsm")
    bk = (f.get("backing") or {}).get("value")
    if bk and bk not in pricing.backings_offered(rc):
        drop("backing", "carton_board", "carton_gsm")
    if b.get("usecase"):                     # the product path re-picks its box for this factory (POST …/product)
        return out
    eff, _ = spec.effective(b)
    fam = eff.get("family")
    fams = families_view(b)["families"]          # mono groups name the brief's own families under "real"
    shown = {x["key"] for x in fams} | {r for x in fams for r in x.get("real", [])}
    if fam and fam not in shown and not (fam == designs.RIGID_UMBRELLA and shown & set(designs.RIGID_FAMILIES)):
        drop("family", "design", "style")
    elif fam and eff.get("design"):
        dv = designs_view(b, {"family": fam})
        if eff["design"] not in {c["code"] for c in dv["fits"] + dv["less"]}:
            drop("design", "style")
    return out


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
    card = eff.get("material") == "carton" and eff.get("backing") == "card"
    if card and not mine("carton_board", "carton_gsm", "backing"):     # a card carton: another board or thickness
        alts["board"] = [{"carton_board": "fbb"}, {"carton_gsm": 400}]
    elif not card and not mine("ply", "strength", "flute"):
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


def made_of_text(b, eff):
    """What the box is made of as the engine prices it: route, material, backing, carton board and a short text
    ("Mono carton · 300 GSM grey-back duplex", "Mono carton on flute", "Corrugated")."""
    if not (eff.get("style") and eff.get("inner_dims")):
        return None
    try:
        row = db.maker_get(b.get("maker_id") or "")
        rc = pricing.full_rate_card(row["data"]) if row else None
        ns = pricing.norm_spec(spec.pricing_spec(eff), rc)
    except Exception:
        return None
    out = {k: ns.get(k) for k in ("route", "material", "backing", "carton_board", "carton_gsm")}
    if ns["route"] == "card":
        lab = ((rc or pricing.DEFAULT_RATE_CARD)["carton"]["boards"].get(ns["carton_board"]) or {}).get("label", "")
        out["text"] = f"Mono carton · {ns['carton_gsm']} GSM {lab[:1].lower() + lab[1:]}"
    elif ns["route"] == "rigid":                  # "Rigid · 2 mm greyboard · printed art wrap, matte lam · magnet"
        out.update({k: ns.get(k) for k in ("greyboard_mm", "wrap", "closure", "insert", "design", "twin_of")})
        out["text"] = spec.rigid_text(ns)
    else:
        out["text"] = pricing.ROUTE_LABEL_BRAND[ns["route"]]
    return out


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
                                                         fields["strength"]["value"], eff.get("ply") or 3)
    geo = geometry(eff)
    est = estimate(eff, b.get("maker_id"))
    est["range"] = None if market.is_market(b) else price_range(b, eff, est)      # 22 Dec: the market shows "from", no range
    made = made_of_text(b, eff)
    if est["range"] and not est["range"]["final"]:      # the sidebar's "Our picks": what the price still rests on
        est["picks"] = reasons.picks(est["range"].get("swings"), {**eff, **(made or {})}, fields, b.get("usecase"))
    sm = scope_meta(b)
    if sm:
        mk = db.maker_get(b["maker_id"])
        sm = {**sm, "whatsapp": bool(mk), "whatsapp_direct": bool(mk and wa_number((mk["data"].get("profile") or {}).get("phone")))}
    out = {"id": row["id"], "status": row["status"], "maker": sm, "market": {"makers": market.makers_count(db)} if market.is_market(b) else None,
           "fields": fields, "effective": eff,
           "missing": spec.missing_for_quote(eff), "slot": b.get("pending_slot"), "assets": b.get("assets") or {},
           "typed": {k: t for k, t in (b.get("typed") or {}).items()
                     if k not in spec.SIZE_KEYS or spec.typed_matches(t, eff.get(k))},         # UNITS_MATRIX U3: sizes as typed
           "brand_colour": b.get("brand_colour"), "box_colour": b.get("box_colour"), "geometry": geo,
           "courier": courier_of(b, eff) if geo else None,
           "estimate": est, "version": b.get("version", 0), "usecase": b.get("usecase"), "made_of": made,
           "changed_since_submit": bool(b.get("submitted_spec")) and b.get("submitted_spec") != spec.pricing_spec(eff),
           "quotes": [quote_summary(q) for q in db.quotes_for_brief(row["id"]) if q["status"] != "superseded"]}
    if with_messages:
        out["messages"] = [{"id": m["id"], "role": m["role"], **m["data"], "at": m["created"]} for m in db.msgs(row["id"])]
    return out


def courier_of(b, eff):
    """Box path: what a courier bills at least for this box (its outside and own weight; the product's weight is not
    known here), with a trim hint. Display only: no ₹ until a real courier rate card is checked."""
    mk = db.maker_get(b["maker_id"]) if b.get("maker_id") else None
    return pricing.courier_for(spec.pricing_spec(eff), mk["data"] if mk else None, None,
                               eff.get("product_dims") or None)


FILE_TYPES = {"pdf": (b"%PDF",), "ai": (b"%PDF", b"%!PS")}   # an .ai file is PDF- or PostScript-based


def h_brief_file(m, body):
    """Artwork the brand attaches (QA 21): a PDF or Illustrator file, kept for the factory and linked on the spec page.
    Never shown in the studio and never served as anything it could run (SVG is drawn to a PNG in the browser)."""
    row = get_brief(m[0])
    b = row["data"]
    name = re.sub(r"[^\w .()-]", "", str((body or {}).get("name") or "artwork"))[:80] or "artwork"
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    mm = re.match(r"data:[\w./+-]*;base64,(.+)$", str((body or {}).get("data_url") or ""), re.S)
    if ext not in FILE_TYPES or not mm:
        raise ApiError(400, "Attach a PDF or AI file, or a PNG, JPG, WebP or SVG image")
    try:
        raw = base64.b64decode(re.sub(r"\s", "", mm.group(1)), validate=True)
    except (ValueError, base64.binascii.Error):
        raise ApiError(400, "That file could not be read")
    if not raw.startswith(FILE_TYPES[ext]):
        raise ApiError(400, "That file is not the type its name says")
    if len(raw) > 15 * 1024 * 1024:
        raise ApiError(400, "Files up to 15 MB")
    files = b.setdefault("assets", {}).setdefault("files", [])
    if len(files) >= 6:
        raise ApiError(400, "Up to 6 artwork files")
    stored = f"{row['id']}-{db.new_id('FILE')}.{ext}"
    (db.UPLOADS / stored).write_bytes(raw)
    files.append({"url": "/uploads/" + stored, "name": name, "kb": round(len(raw) / 1024)})
    db.brief_put(row["id"], b)
    return {"files": files}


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
    d = row.get("data") if isinstance(row, dict) else None
    if isinstance(d, dict) and d.get("maker_id"):          # 20 Dec (phone bug): the flutes its factory makes today, for the default flute
        m = db.maker_get(d["maker_id"])
        if m:
            d["maker_flutes"] = pricing.flutes_by_ply(pricing.full_rate_card(m["data"]))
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
    c = track.ctx() or {}
    if c.get("admin"):
        rows = db.makers()
    elif c.get("maker_scope"):
        rows = [r for r in db.makers() if r["id"] in c["maker_scope"]]
    else:                                           # brands: a factory shows once its rates are set
        rows = [r for r in db.makers() if r.get("rates_set_at")]
    return [{"id": r["id"], "active": r["active"], **maker_meta(r), "slug": r.get("slug"),
             "styles": r["data"].get("capability", {}).get("styles"), "updated": r["updated"]} for r in rows]


def h_maker_create(_, body):
    data = pricing.deep_merge({}, body.get("data") or {})
    data.setdefault("profile", {}).setdefault("name", body.get("name") or "New factory")
    data.setdefault("materials", {}).setdefault("wastage", {"mode": "cost", "cost_pct": 5})   # new factories: one % of the box cost (13 Dec)
    # 13 Dec (P2): a new factory starts on every summary of the Quotation tree: one conversion rate, a rate a sheet for print and
    # punching, wastage and profit added on basic. Each node's tick opens its detail; nothing is lost by choosing either side.
    import quote_tree
    data.setdefault("modes", {k: "simple" for k in quote_tree.TICK_IDS if k not in quote_tree.MIRROR})
    data.setdefault("making", {}).setdefault("conversion_mode", "constant")
    data.setdefault("commercial", {}).setdefault("margin_on", "basic")
    data.setdefault("carton", {}).setdefault("layout", {"trim_mm": 3, "gap_mm": 0})   # 15 Dec (mono v3): carton dies share cut lines
    data.setdefault("geometry", {}).setdefault("press_gripper_mm", 10)        # 16 Dec (OFFSET_CORRUGATED_SHEET_MATRIX M4): the offset press's gripper
    data.setdefault("rigid", {}).setdefault("wrap_gap_mm", pricing.DEFAULT_RATE_CARD["geometry"]["press_gap_mm"])   # 15 Dec (rigid v1): wraps are cut one-up, with a gap
    cap0 = data.setdefault("capability", {})                 # 15 Dec: print methods per box type; a new factory given one list starts with it on every type
    if isinstance(cap0.get("print_methods"), list) and not isinstance(cap0.get("print_methods_by_type"), dict):
        cap0["print_methods_by_type"] = {k: list(cap0["print_methods"]) for k in ("corrugated", "carton", "rigid")}
    fin = data.setdefault("finishing", {})                  # 15 Dec (mono v3): a new factory's finishing rates are per 100 sq in of sheet, as shops quote them
    if "lam_unit" not in fin and "coat_unit" not in fin:
        fin["lam_unit"] = fin["coat_unit"] = "sqin100"
        for k_ in ("gloss_lam", "matte_lam", "varnish"):     # our typical rates are per m²: the same price in the new unit
            d_ = pricing.DEFAULT_RATE_CARD["finishing"].get(k_ + "_per_m2")
            if k_ + "_per_m2" not in fin and isinstance(d_, (int, float)):
                fin[k_ + "_per_m2"] = round(d_ / (pricing.SQIN_PER_M2 / 100), 2)
    cap_ = data.get("capability") or {}
    if "offset" in (cap_.get("print_methods") or []) and cap_.get("max_colours") is None:
        cap_["max_colours"] = 4                   # new cards printing offset: full colour (4) is not blocked
    pricing.new_card_papers(data)             # new factories: BFs 16/18/20/22/24, Extra heavy-duty at 24 BF (C4)
    new_card_grades(data)                     # new factories: 5/7-ply middle liners = each grade's flute paper
    mid = db.maker_insert(data)
    return {"id": mid, "slug": db.maker_get(mid).get("slug"), "data": pricing.card_for_form(data)}


def new_card_grades(data):
    """A new factory's four base grades get their own 5/7-ply middle liners: the grade's flute paper (founder's
    answer, research/structure/DECISION.md). Saved cards without them keep the inner liner (today's prices)."""
    grades = data["materials"].setdefault("grades", {})
    for k, base in pricing.DEFAULT_RATE_CARD["materials"]["grades"].items():
        g = grades.setdefault(k, {}) if isinstance(grades.get(k, {}), dict) else None
        if g is None:
            continue
        full = {**base, **{x: v for x, v in g.items() if v is not None}}
        for layer in ("middle", "middle2"):
            g.setdefault(f"{layer}_gsm", full["medium_gsm"])
            g.setdefault(f"{layer}_bf", full["medium_bf"])


def h_maker_get(m, _):
    r = get_maker(m[0])
    # the workspace edits this: an old card's wall construction and paper stock written out (same offered set, same prices)
    out = {"id": r["id"], "active": r["active"], "slug": r.get("slug"), "data": pricing.card_for_form(r["data"]),
           "updated": r["updated"], "rates_set": bool(r.get("rates_set_at")),
           "brand_link": f"/b/{r['slug']}" if r.get("rates_set_at") and r.get("slug") else None}
    if not r.get("rates_set_at"):                   # N3: a new factory's unanswered numbers (the page shows them blank)
        out["blank"] = catalog.blank_paths(r["data"])
    out["published_parts"] = (r["data"] or {}).get("published_parts") or {}        # 17 Dec (F11): when each page was last published
    d_ = db.draft_get(r["id"])                       # 17 Dec (F1): a saved draft newer than what's published: the page carries on from it
    if d_ and (d_["saved_at"] or 0) >= (r["updated"] or 0):
        out["draft"] = d_
    return out


def h_maker_draft(m, body):
    """17 Dec (FACTORY_SCREEN_MATRIX F1): Save draft: what the factory typed, kept on Manlink without publishing (brands see nothing)."""
    get_maker(m[0])
    data = (body or {}).get("data")
    if not isinstance(data, dict):
        raise ApiError(400, "data must be an object")
    return {"saved_at": db.draft_put(m[0], data)}


def h_maker_onboarding(m, body):
    """N4: what a factory that has not published still has to answer, for the draft the page sends (nothing is saved)."""
    data = body.get("data")
    if not isinstance(data, dict):
        raise ApiError(400, "data must be an object")
    return catalog.onboarding_status(data)


def h_maker_put(m, body):
    cur = get_maker(m[0])
    data = body.get("data")
    if not isinstance(data, dict):
        raise ApiError(400, "data must be an object")
    data.pop("_confirmed", None)                     # 17 Dec (BLOCKERS R2d): "Looks right" marks live in the draft only, never the card
    part = body.get("part") if body.get("part") in ("factory", "quote") else None      # 17 Dec (F11): a page's own publish
    parts = dict((cur["data"] or {}).get("published_parts") or {})
    if part:
        data = catalog.merge_part(cur["data"], data, part)
        if part == "quote" and not cur.get("rates_set_at") and not parts.get("factory"):
            raise ApiError(400, "Publish Factory & capability first: your prices need to know what you make")
    if part == "factory" and not cur.get("rates_set_at"):
        need = catalog.needed_for_part(data, "factory")
        if need:
            raise ApiError(400, "Fill these in before you publish: " + ", ".join(lbl for _p, lbl in need[:8]) + (f" and {len(need) - 8} more" if len(need) > 8 else ""),
                           {"fields": [p for p, _l in need], "needed": [{"path": p, "label": lbl} for p, lbl in need]})
    elif (body.get("first_publish") or part == "quote") and not cur.get("rates_set_at"):      # N3: the first prices publish: every needed answer
        need = catalog.onboarding_needed(data)
        if need:
            raise ApiError(400, "Fill these in before you publish: " + ", ".join(lbl for _p, lbl in need[:8]) + (f" and {len(need) - 8} more" if len(need) > 8 else ""),
                           {"fields": [p for p, _l in need], "needed": [{"path": p, "label": lbl} for p, lbl in need]})
    catalog.keep_unmade_prices(data, cur["data"] or {})     # 17 Dec (F11): a hidden blank price for a box type not made keeps its saved value
    mk_ = data.get("making") if isinstance(data.get("making"), dict) else {}      # 16 Dec (Risali): a corrugation row left blank (hidden while
    if isinstance(mk_.get("corrugation_by_qty"), list):                           # conversion is "all in") prices on the default: drop it, never refuse
        kept = [r for r in mk_["corrugation_by_qty"] if not (isinstance(r, dict) and r.get("per_kg") is None)]
        mk_["corrugation_by_qty"] = kept or None
    if cur.get("rates_set_at") and part != "factory":     # 16 Dec (K5): every prices publish (a new paper ticked in Factory waits for its price)
        need = catalog.paper_prices_needed(data) + catalog.basis_rows_needed(data)      # 17 Dec (PRICE_BASIS S6): a row added in Factory is asked
        if need:
            raise ApiError(400, "Price these papers before you publish: " + ", ".join(lbl for _p, lbl in need),
                           {"fields": [p for p, _l in need], "needed": [{"path": p, "label": lbl} for p, lbl in need]})
    bad = pricing.validate_rate_card(data)
    if bad and "materials.papers_stocked" in bad:      # 17 Dec: say which paper and value, never the internal name
        why = pricing.papers_problem((data.get("materials") or {}).get("papers_stocked"))
        print("papers_stocked refused:", why, json.dumps((data.get("materials") or {}).get("papers_stocked"))[:2000], flush=True)
        raise ApiError(400, f"Papers you stock (Factory → Corrugated → What you stock): {why}.", {"fields": bad})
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
    logo = ((db.maker_get(m[0])["data"].get("profile") or {}).get("logo"))
    if logo and isinstance(data.get("profile"), dict) and "logo" not in data["profile"]:
        data["profile"]["logo"] = logo               # set by admin; the workspace form doesn't carry it
    elif logo and not isinstance(data.get("profile"), dict):
        data["profile"] = {"logo": logo}
    data.pop("listing", None)                        # the Google rating is set by admin, never by the factory's own save
    if (cur["data"] or {}).get("listing"):
        data["listing"] = cur["data"]["listing"]
    parts[part or "quote"] = db.now()                # 17 Dec (F11): when each page was last published
    if not part:
        parts["factory"] = parts["quote"]
    data["published_parts"] = parts
    db.maker_put(m[0], data, 1 if body.get("active", True) else 0)
    if part != "factory":
        db.maker_mark_rates_set(m[0])               # the first prices publish: its brand link opens and is shown in the workspace
    market_warm()                                    # 22 Dec: the market's prices for this factory changed
    return h_maker_get(m, None)


# ---------------------------------------------------------------- Test and calibrate (factory workspace)
# The test builds a brand brief from the factory's form (design, size, board, print, finish, extras, quantity), fills
# anything left out the way the brand studio does (spec.effective, with this factory's print routes and box types)
# and prices it with the same spec the brand's instant quote uses (spec.pricing_spec), so a test price is the price a
# brand would see for that brief, on the draft rate card the factory is editing.

def _rigid_closure_ok(code, c):
    return c != "magnet" or code in pricing.RIGID_FLAP


def _grade_name(rc, k):
    g = rc["materials"]["grades"].get(k) or {}
    return spec.ENUMS["strength"].get(k) or str(g.get("label") or k.replace("_", " ").capitalize())


def _bs_est_tag(rc, key, ply):
    """Quote a job's grade list: our BS estimate when the factory hasn't given its own (its own is already in the label)."""
    g = rc["materials"]["grades"].get(key)
    if not isinstance(g, dict) or pricing.grade_bs(g, ply) is not None or isinstance(g.get("bs_est"), dict):     # 19 Dec: the label names it
        return ""
    est = pricing.grade_bs_est(pricing.grade_at(g, ply), ply)
    return f" · ≈BS {est:g}" if est else ""


def test_options(rc):
    """What the Test and calibrate form offers per box type at this factory: the designs it makes in that material and
    the boards, prints, finishes and extras it runs (the same lists the brand studio offers)."""
    rc = pricing.full_rate_card(rc)
    cap = rc["capability"]
    makes = pricing.maker_designs(rc)
    prints = [m for m in cap.get("print_methods") or ["none"] if m in spec.ENUMS["print_method"]]
    finishes = [f for f in cap.get("finishes") or ["none"] if f in spec.ENUMS["finish"]] or ["none"]
    if "none" not in finishes:
        finishes = ["none"] + finishes
    extras = [x for x in cap.get("extras") or [] if x in pricing.EXTRAS]
    folded_inserts = [k for k in spec.ENUMS["insert"] if k not in ("satin", "velvet")] if cap.get("inserts") else ["none"]
    grades = [{"key": k, "label": f"{pricing.grade_label(rc, k)}{_bs_est_tag(rc, k, 3)}",
               "by_ply": {str(p): re.sub(r"^\d-ply · ", "", pricing.grade_label(rc, k, p)) + _bs_est_tag(rc, k, p)      # 19 Dec: the BS stays, the ply goes
                          for p in cap.get("plies") or [3]},          # 5-ply shows its own layup (8 Dec); BS (13 Dec)
               "values": {str(p): pricing.grade_values(pricing.grade_of(rc, k), p) for p in cap.get("plies") or [3]}}     # Q3: a custom grade starts here
              for k in pricing.grades_offered(rc)]
    colours = [c for c in cap.get("board_colours") or ["kraft", "white"] if c in spec.ENUMS["board_colour"]] or ["kraft"]
    # 16 Dec (NEW_FACTORY_START_MATRIX S11): "Colours at most 0" stays 0, so Quote a job opens on No print
    out = {"types": [], "max_colours": cap["max_colours"] if isinstance(cap.get("max_colours"), int) and not isinstance(cap.get("max_colours"), bool) else 4, "finishes": finishes, "extras": extras,
           "factor": pricing.calib_factor(rc), "factors": {t_: pricing.calib_factor(rc, t_) for t_ in ("corrugated", "carton", "rigid")}}     # 8.4: each type's
    out["job_rows"] = {str(p): [list(r) for r in pricing.job_rows(p)] for p in (3, 5, 7, 9)}        # G3: a custom grade's rows by ply
    out["job_grade"] = pricing.JOB_GRADE
    out["gsm_range"], out["bf_range"] = list(pricing.GSM_RANGE), list(pricing.BF_RANGE)
    for mat in pricing.materials_offered(rc):
        codes = [c for c in makes if design_in_material(c, rc, mat)]
        t = {"designs": [{"code": c, "name": designs.get(c)["name"], "family": designs.get(c)["family"],
                          "base": designs.get(c)["base"], "routes": designs.materials_of(designs.get(c))} for c in codes]}
        if mat == "rigid":
            t.update(greyboards=[float(g) for g in pricing.greyboards_offered(rc)], wraps=pricing.wraps_offered(rc),
                     wrap_gsms={w: pricing.wrap_gsms(rc, w) for w in pricing.wraps_offered(rc) if len(pricing.wrap_gsms(rc, w)) > 1},      # 17 Dec (RIGID_WRAPS W4)
                     magnet_pairs=pricing.magnet_designs([c for c in codes]),      # M1: each magnet design's own count
                     closures=["none"] + pricing.rigid_closures(rc), inserts=["none"] + pricing.rigid_inserts(rc),
                     prints=["none"] + [m for m in pricing.print_methods_for(rc, "rigid") if m in ("offset", "digital", "screen")],      # B4: Rigid's own
                     board_kinds=["greyboard"] + (["kappa"] if pricing.kappa_offered(rc) else []),
                     insides=["none"] + pricing.rigid_inside_offered(rc),
                     boards=[{k: b[k] for k in ("i", "kind", "mm", "gsm", "per_kg", "name", "default")} for b in pricing.rigid_boards(rc)])   # RIGID_BOARDS_MATRIX R5
        else:
            styles = sorted({d["base"] for d in t["designs"]} | ({"mailer", "rsc", "tuck_end"} if not codes else set()))
            t["boards"] = {st: pricing.board_options(rc, st) for st in styles}
            for st, bo in t["boards"].items():         # Quote a job: every flute the factory ticked (QA, factory 2)
                if mat != "corrugated":
                    continue
                allf = pricing.factory_flutes(rc, st)
                bo["usual"] = {p: list(bo["flutes"].get(p) or []) for p in allf}
                bo["flutes"], bo["plies"] = allf, sorted(allf)
            t["grades"], t["colours"], t["inserts"] = grades, colours, folded_inserts
            if mat == "corrugated":
                t["white_inside"] = bool(pricing.white_inside(rc))      # Quote a job: the white-inside choice shows only where offered
                t["outside_faces"], t["inside_faces"] = pricing.outside_faces(rc), pricing.inside_faces(rc)      # 14 Dec: the papers a brief can name
                # 13 Dec: offset on a corrugated box only when the factory prints offset straight onto board (no litho-lam)
                t["prints"] = [m for m in prints if m != "offset" or pricing.offset_on_board(rc)] or ["none"]
                t["shades"] = pricing.kraft_shades(rc)      # natural, plus the kraft shades stocked
            else:
                bks = pricing.backings_offered(rc)
                allb = rc.get("carton", {}).get("boards") or {}
                t["backings"] = bks
                t["carton_boards"] = [{"key": k, "label": spec.ENUMS["carton_board"].get(k, k),
                                       "gsm": sorted(g for g in allb[k].get("gsm") or [] if pricing._isnum(g))}
                                      for k in pricing.carton_boards(rc)]
                cprints = pricing.print_methods_for(rc, "card")          # 16 Dec (M6): on flute prints what the Mono carton tab prints
                t["prints_by_backing"] = {"card": ["none"] + [m for m in cprints if m in ("offset", "digital", "screen")],      # B4: Mono carton's own + plain
                                          "flute": ["none"] + [m for m in cprints if m in ("offset", "digital", "screen")]}
        out["types"].append(mat)
        out[mat] = t
    return out


def _field_ok(k, v):
    try:
        return k in spec.FIELDS and spec.clean(k, v) is not None
    except (ValueError, TypeError):
        return False


def _clean_own_layout(ov):
    """UPS_EDIT_MATRIX: {"cols", "rows", "rotated", "sheet_mm"?} the factory set for one quote, or None."""
    try:
        c, r = int(ov["cols"]), int(ov["rows"])
    except (TypeError, ValueError, KeyError):
        return None
    if not (1 <= c <= 48 and 1 <= r <= 48 and c * r <= 96) or float(ov["cols"]) != c or float(ov["rows"]) != r:
        return None
    out = {"cols": c, "rows": r, "rotated": bool(ov.get("rotated"))}
    sh = ov.get("sheet_mm")
    if isinstance(sh, (list, tuple)) and len(sh) == 2:
        try:
            w, l = float(sh[0]), float(sh[1])
        except (TypeError, ValueError):
            return None
        if not (50 <= w <= 5000 and 50 <= l <= 5000):
            return None
        out["sheet_mm"] = [w, l]
    return out


def _clean_sheet_override(ov):
    """The sheet and ups a factory typed for one quote: its own across × along (UPS_EDIT_MATRIX), each rigid part's
    ({"parts": {name: {"board": ..., "wrap": ...}}}), or the older {"sheet_mm": [w, l], "ups": n | None}. Factory side only."""
    if isinstance(ov, dict) and isinstance(ov.get("parts"), dict):
        parts = {}
        for name, kinds in list(ov["parts"].items())[:12]:
            if isinstance(name, str) and isinstance(kinds, dict):
                k_ = {k: _clean_own_layout(kinds.get(k)) for k in ("board", "wrap") if isinstance(kinds.get(k), dict)}
                k_ = {k: v for k, v in k_.items() if v}
                if k_:
                    parts[name[:60]] = k_
        return {"parts": parts} if parts else None
    if isinstance(ov, dict) and "cols" in ov:
        return _clean_own_layout(ov)
    try:
        w, l = (float(x) for x in ov["sheet_mm"])
        n = ov.get("ups")
        n = int(n) if n not in (None, "", "auto") else None
    except (TypeError, ValueError, KeyError):
        return None
    if not (50 <= w <= 5000 and 50 <= l <= 5000) or (n is not None and not 1 <= n <= 48):
        return None
    return {"sheet_mm": [w, l], "ups": n}


def job_card(rc, fields):
    """16 Dec (CUSTOM_GRADE_MATRIX): the card a Quote a job brief prices on: the factory's, plus a grade typed for this job."""
    if isinstance(fields, dict) and fields.get("strength") == pricing.JOB_GRADE:
        _v, bad = pricing.clean_job_grade(fields.get("custom_grade"), fields.get("ply") or 3)
        if bad:
            raise ApiError(400, "Custom grade: check " + ", ".join(bad) + f" (GSM {pricing.GSM_RANGE[0]}–{pricing.GSM_RANGE[1]}, "
                                f"BF {pricing.BF_RANGE[0]}–{pricing.BF_RANGE[1]})")
    return pricing.with_job_packing(pricing.with_job_overhang(pricing.with_job_liners(pricing.with_job_grade(rc, fields), fields), fields),
                                    fields)      # 17 Dec (TOP_PAPERS G7, RIGID_WRAPS O2); 19 Dec (PACKING_PER_JOB P1 / P2)


def test_brief(fields, rc):
    """test_brief_core, plus a sheet the factory typed for this quote (P3), kept out of the brand's spec fields."""
    ov = fields.get("sheet_override") if isinstance(fields, dict) else None
    faces = {k: fields[k] for k in ("outside_face", "inside_face") if isinstance(fields, dict) and isinstance(fields.get(k), str)}      # 14 Dec
    sp, assumed = _test_brief_core({k: v for k, v in fields.items() if k not in ("sheet_override", "outside_face", "inside_face", "custom_grade", "inner_dims_typed",
                                                                               "leftover_charged", "board_grade", "top_liner", "inner_liner", "cover_overhang",
                                                                               "die_inr", "insert_per_box", "plates_inr", "packing_per_box", "shipper")}
                                   if isinstance(fields, dict) else fields, rc)
    ov = _clean_sheet_override(ov) if ov else None
    full = pricing.full_rate_card(rc)                  # 16 Dec: the same lists Quote a job offers (test_options reads the full card)
    if isinstance(fields, dict) and isinstance(fields.get("inner_dims_typed"), dict):      # UNITS_MATRIX: Quote a job sends the size as typed
        t_ = fields["inner_dims_typed"]
        try:
            if t_.get("unit") in spec.UNIT_MM and len(t_.get("values") or []) == 3:
                sp["inner_dims"] = spec.clean("inner_dims", spec.to_mm(t_["values"], t_["unit"]))
        except (ValueError, TypeError):
            pass
    if faces.get("outside_face") not in pricing.outside_faces(full):
        faces.pop("outside_face", None)
    if faces.get("inside_face") not in pricing.inside_faces(full):
        faces.pop("inside_face", None)
    keep = {"leftover_charged": False} if isinstance(fields, dict) and fields.get("leftover_charged") is False else {}    # 16 Dec: Quote a job's tick
    if isinstance(fields, dict) and isinstance(fields.get("board_grade"), int) and not isinstance(fields["board_grade"], bool):
        keep["board_grade"] = fields["board_grade"]      # RIGID_BOARDS_MATRIX R5: the board row Quote a job picked
    return ({**sp, **faces, **keep, **({"sheet_override": ov} if ov else {})}), assumed


def _test_brief_core(fields, rc):
    """(pricing spec, assumed) for a test brief: the fields as a brand brief at this factory, gaps filled by the brand
    studio's own rules. assumed: [{key, label, value, why}] for what the factory left out."""
    if not isinstance(fields, dict):
        raise ApiError(400, "fields must be an object")
    fields = {k: v for k, v in fields.items() if v is not None and v != ""}
    side = fields.pop("dims_side", "inside")
    if side not in ("inside", "outside"):
        raise ApiError(400, "dims_side must be inside or outside")
    if side == "outside":
        return _test_brief_outside(fields, rc)
    bad = [k for k, v in fields.items() if not _field_ok(k, v)]
    if bad:
        raise ApiError(400, "Check " + ", ".join(spec.FIELDS.get(k, k).lower() for k in bad) +
                       ": that value isn't valid", {"fields": bad})
    full = pricing.full_rate_card(rc)
    b = {"fields": {}, "maker_prints": [m for m in full["capability"]["print_methods"] if m != "none"],
         "maker_routes": pricing.routes_offered(full), "maker_flutes": pricing.flutes_by_ply(full), "maker_rc": rc}   # 24 Dec: ★ on price
    spec.set_fields(b, fields, "user")
    eff, sug = spec.effective(b)
    sp = spec.pricing_spec(eff)
    try:
        route = pricing.norm_spec(sp, full)["route"]
    except (ValueError, KeyError, TypeError):
        route = None
    skip = {"quantity_breaks", "design_status"} | ({"ply", "flute", "strength", "board_colour"} if route == "rigid" else
                                                   {"ply", "flute", "strength", "board_colour"} if route == "card" else
                                                   {"board_colour"} if route == "litholam" else set())
    assumed = [{"key": k, "label": spec.FIELDS.get(k, k), "value": spec.describe(k, v), "why": why}
               for k, (v, why) in sug.items() if k in sp and k not in skip]
    return sp, assumed


def _test_brief_outside(fields, rc):
    """A test brief whose size is the box's outside (buyers often give it): the inside is the outside less what this
    factory's board and box style add (its own board thickness, the tuck on a carton, the wrap and greyboard on a
    rigid box). The inside used is shown first in `assumed`."""
    outer = fields.get("inner_dims")
    if not (isinstance(outer, list) and len(outer) == 3 and _field_ok("inner_dims", outer)):
        return test_brief(fields, rc)                       # the size check names the problem
    outer = [float(x) for x in outer]
    full = pricing.full_rate_card(rc)
    inner, add = outer, [0.0, 0.0, 0.0]
    for _ in range(4):                                      # the flute is picked by size: settle it
        sp, _a = test_brief({**fields, "inner_dims": inner}, rc)
        try:
            geo = pricing.geometry_for(pricing.norm_spec(sp, full), full)
        except (ValueError, KeyError, TypeError):
            return sp, _a
        add = [round(float(o) - float(i), 1) for o, i in zip(geo["outer_mm"], geo["inner_mm"])]
        nxt = [round(o - a, 1) for o, a in zip(outer, add)]
        if min(nxt) < 20:
            raise ApiError(400, "That outside size is too small for this board: the inside would be under 20 mm")
        if nxt == inner:
            break
        inner = nxt
    sp, assumed = test_brief({**fields, "inner_dims": inner}, rc)
    assumed.insert(0, {"key": "inner_dims", "label": "Inside size", "value": " × ".join(f"{x:g}" for x in inner) + " mm",
                       "why": f"Outside {' × '.join(f'{x:g}' for x in outer)} mm, less {' / '.join(f'{x:g}' for x in add)} mm "
                              f"that your board adds to length / width / height"})
    return sp, assumed


def _with_factor(rc, f, typ=None):
    """The card with a calibration factor: a box type's own (15 Dec, PANEL_MATRIX 8.4 O3), or with typ None every factor set to f."""
    full = pricing.full_rate_card(rc)
    if typ:
        return pricing.deep_merge(full, {"calibration": {"by_type": {typ: f}}})
    return pricing.deep_merge(full, {"calibration": {"factor": f, "by_type": {k: f for k in (full["calibration"].get("by_type") or {})}}})


def h_maker_test_options(m, body):
    r = get_maker(m[0])
    return test_options((body or {}).get("data") or r["data"])


def h_maker_grades_check(m, body):
    """The grade table's live check: each grade's board GSM, burst, what it holds and ₹/m² at each ply, priced
    from the draft card the factory is typing (or the saved one)."""
    r = get_maker(m[0])
    rc = (body or {}).get("data") or r["data"]
    try:
        return pricing.grade_check(rc)
    except (KeyError, TypeError, ValueError) as e:
        raise ApiError(400, f"Cannot check these grades: {e}")


VIEW_NAME = {"quote": "Quotation", "factory": "Factory & capability", "monthly": "Monthly prices"}


def _debug_where():
    """Rate-card path -> where the factory sets it ("Quotation › Board grades"), from the catalog."""
    out = {}
    # 22 Dec (live check No. 17): an operation's rates are set in Quotation, so its Quotation section names it before Factory's machine tick
    for sec in sorted(catalog.RATE_SECTIONS, key=lambda s_: s_.get("view") == "factory"):
        where = f"{VIEW_NAME.get(sec.get('view'), 'Quotation')} › {sec.get('title') or sec['id']}"
        for f in sec.get("fields") or []:
            out.setdefault(f[0], where)
        for k in sec.get("op_keys") or []:
            out.setdefault(f"operations.{k}", where)
        if sec.get("special") == "wastage" or sec["id"].startswith("wastage"):
            out.setdefault("materials.wastage", where)
    return out


def _debug_sources(secs, raw):
    """13 Dec: the Variables used table: each card path becomes 'Your input · where' or 'Our default · where' (the
    value is still ours); a job value says Quote a job; a worked-out one says so."""
    where = _debug_where()

    def find(path):
        if path in where:
            return where[path]
        best = max((p for p in where if path.startswith(p + ".") or p.startswith(path)), key=len, default=None)
        return where.get(best) if best else "Quotation"

    def vals(card, path):                             # the numbers at a path (a prefix such as printing.flexo takes its keys)
        v = pricing._get_path(card or {}, path)
        if v is None and "." in path:
            head, tail = path.rsplit(".", 1)
            parent = pricing._get_path(card or {}, head)
            if isinstance(parent, dict):
                v = {k: x for k, x in parent.items() if str(k).startswith(tail)} or None
        if isinstance(v, dict):                       # an on/off tick isn't a rate
            v = {k: x for k, x in v.items() if not isinstance(x, bool)}
        return v

    def own(path):                                    # the factory's own value: set, and not our default
        mine = vals(raw, path)
        if mine in (None, "", [], {}):
            return False
        dflt = vals(pricing.DEFAULT_RATE_CARD, path)
        if isinstance(mine, dict) and isinstance(dflt, dict):
            return any(x is not None and x != dflt.get(k) for k, x in mine.items())
        return mine != dflt
    for sec in secs:
        for r in sec.get("vars") or []:
            p = r[3]
            r[3] = ("The job (Quote a job)" if p is None else "Worked out from the above" if p == "="
                    else f"{'Your input' if own(p) else 'Our typical value (unchanged)'} · {find(p)}")


def one_layout(q, sp, rc, meta):
    """J1: Quote a job prices every quantity on the main quantity's sheet and ups, so the quote has one die and one plate set.
    A layout the factory set itself wins; rigid boxes (a layout for each part) are left as they are."""
    lay = q.get("layout") or {}
    if (sp.get("sheet_override") or q.get("route") == "rigid" or len(q.get("breaks") or []) < 2 or not q.get("can_make")
            or not all(isinstance(lay.get(k), int) for k in ("cols", "rows")) or not lay.get("sheet_mm")):
        return q
    pin = _clean_own_layout({"cols": lay["cols"], "rows": lay["rows"], "rotated": lay.get("rotated"), "sheet_mm": lay["sheet_mm"]})
    if not pin:
        return q
    q2 = pricing.quote({**sp, "sheet_override": pin}, rc, meta)
    if not q2.get("can_make"):
        return q
    q2["one_layout"] = {"cols": lay["cols"], "rows": lay["rows"], "sheet_mm": lay["sheet_mm"]}
    return q2


def job_charges(q, fields):
    """J3 / J4: Quote a job's die (₹, one-time) and insert (₹ a box) for this job, in every quantity. The engine's own values are
    kept as die_engine / insert_engine so the page shows them in grey."""
    die, ins = fields.get("die_inr"), fields.get("insert_per_box")
    for b in [q.get("selected") or {}] + [x for x in (q.get("breaks") or []) if x is not q.get("selected")]:
        if not b:
            continue
        il = next((l for l in b.get("lines") or [] if l.get("key") == "insert"), None)
        b["insert_engine"] = il["per_box"] if il else 0.0
        if isinstance(ins, (int, float)) and not isinstance(ins, bool) and 0 <= ins <= 100000 and il is not None:
            d = round(ins - il["per_box"], 2)
            il["per_box"] = round(ins, 2)
            b["per_box"] = round(b["per_box"] + d, 2)
            if isinstance(b.get("order_value"), (int, float)):
                b["order_value"] = round(b["order_value"] + d * b["qty"], 2)
            if isinstance(b.get("landed_per_box"), (int, float)):
                b["landed_per_box"] = round(b["landed_per_box"] + d, 2)
            b["insert_job"] = True
        for o in b.get("one_time") or []:
            want = {"die": die, "plates": fields.get("plates_inr")}.get(o.get("key"))      # 17 Dec: plates too, one-time and editable
            if o.get("key") in ("die", "plates"):
                o["engine_inr"] = o["inr"]
                if isinstance(want, (int, float)) and not isinstance(want, bool) and 0 <= want <= 10_000_000 and not o.get("reused"):
                    o["inr"], o["job"] = round(want), True
        b["one_time_total"] = round(sum(o.get("inr") or 0 for o in b.get("one_time") or []), 2)
        if b.get("qty"):                                  # 22 Dec (live check No. 11): the landed price follows the typed charges
            b["landed_per_box"] = round(b["per_box"] + b["one_time_total"] / b["qty"], 2)
    sel, t = q.get("selected"), q.get("terms")
    if sel and isinstance(t, dict) and isinstance(t.get("gst_pct"), (int, float)):     # ...and so do the order totals the working shows
        order = sel["order_value"] + sel["one_time_total"] + (t.get("freight") or 0)
        t.update({"total_before_gst": round(order), "gst": round(order * t["gst_pct"] / 100),
                  "total_with_gst": round(order * (1 + t["gst_pct"] / 100))})


def h_maker_test(m, body):
    """Price a test brief with the factory's draft rate card: the quote (same shape as POST /api/price) plus `test`:
    the spec priced, what was assumed, the calibration factor in use and the price without it."""
    r = get_maker(m[0])
    rc = job_card(body.get("data") or r["data"], body.get("fields"))
    sp, assumed = test_brief(body.get("fields"), rc)
    try:
        q = pricing.quote(sp, rc, maker_meta(r))
        q = one_layout(q, sp, rc, maker_meta(r))                  # 17 Dec (QUOTE_JOB_CHARGES J1): one die for the quote
    except (ValueError, KeyError, TypeError) as e:
        raise ApiError(400, f"Cannot price this: {e}")
    job_charges(q, body.get("fields") or {})                     # J3 / J4: this job's die and insert
    if q.get("can_make") and q.get("selected"):                  # 17 Dec (user): below the minimum job value: said, never added
        mj = pricing.min_job_for_type(pricing.full_rate_card(rc), q.get("spec") or {})
        val = q["selected"]["per_box"] * q["selected"]["qty"]
        if mj and val < mj:
            q["below_min_job"] = {"min": mj, "value": round(val)}
    f = pricing.calib_factor(pricing.full_rate_card(rc), pricing.box_type(q["spec"]) if q.get("spec") else None)     # 8.4: this box type's
    if q.get("can_make") and q.get("selected"):     # 13 Dec: the full working, factory side only (16 Dec: rigid boxes too)
        drc = pricing.with_carton_die(pricing.effective_card(rc), q["spec"])      # the card the engine priced from (summary rows standing in)
        q["debug"] = pricing.debug_trace(q, q["spec"], drc)
        q["debug_by_qty"] = {str(b["qty"]): pricing.debug_trace(q, q["spec"], drc, b) for b in q.get("breaks") or []}   # one working per quantity
        for secs in [q["debug"], *q["debug_by_qty"].values()]:
            _debug_sources(secs, rc)
    q["test"] = {"spec": sp, "assumed": assumed, "factor": f, "uncalibrated_per_box": None,
                 "box_type": pricing.box_type(q["spec"]) if q.get("spec") else None}
    try:                                              # 17 Dec (FACTORY_SCREEN_MATRIX N2): what this price rests on that the factory hasn't said
        q["test"]["factory_assumed"] = catalog.assumptions(rc, q["test"]["box_type"], (q.get("spec") or {}).get("design")) if q["test"]["box_type"] else []
    except Exception:
        q["test"]["factory_assumed"] = []
    try:                                              # 17 Dec (user): the value assumed for this job, not only the rule
        sp_ = q.get("spec") or {}
        cal = (q.get("geometry") or {}).get("caliper_mm") or (pricing.board_caliper(sp_["ply"], sp_["flute"]) if sp_.get("ply") and sp_.get("flute") else None)
        for a_ in q["test"]["factory_assumed"]:
            if a_["path"] == "geometry.blank_allowance_by_ply" and cal:
                a_["value"] = f"4 × board thickness = 4 × {cal:g} mm = {4 * cal:g} mm on length and on width ({sp_.get('ply')}-ply {pricing.wall_name(sp_.get('ply') or 3, sp_.get('flute'))}-flute)"
    except Exception:
        pass
    if q.get("can_make") and (q.get("board") or {}).get("layers") and q.get("geometry") and (q.get("spec") or {}).get("route") in ("corrugated", "litholam"):
        q["test"]["holds_kg"] = pricing.board_metrics(q["board"], q["geometry"], 1.0)["holds_kg"]      # Q10: the brand Board step's "Up to N kg"
    flds = body.get("fields") if isinstance(body.get("fields"), dict) else {}
    q["test"]["order"] = {k: flds[k] for k in ("needed_in_days", "sample", "artwork") if flds.get(k) not in (None, "")}   # words only, never priced
    if q["can_make"]:
        q["test"]["uncalibrated_per_box"] = q["selected"]["per_box"] if abs(f - 1) < 1e-9 else \
            pricing.quote(sp, _with_factor(rc, 1.0), breaks=[sp["quantity"]])["selected"]["per_box"]
    if isinstance(body.get("methods"), list) and isinstance(body.get("fields"), dict):
        q["test"].update(test_methods(body["fields"], [m for m in body["methods"] if m in spec.ENUMS["print_method"]][:5], rc))
    return q


def test_methods(fields, methods, rc):
    """Quote a job's Printing row: the job total (boxes + die and plates) for each print method the form offers,
    and ★ = the brand studio's own pick for this look (spec.suggest), so the factory sees the same rule."""
    fields = {k: v for k, v in fields.items() if v is not None and v != ""}
    printed = fields.get("print_method") not in (None, "none")
    look = "full" if printed and int(fields.get("print_colours") or 0) >= 4 else "logo"
    base = {k: v for k, v in fields.items() if k not in ("print_method", "print_colours", "coverage")}
    try:
        star = test_brief({**base, "print_look": look}, rc)[0].get("print_method")
    except ApiError:
        star = None
    out = []
    for m in methods:
        f2 = {**fields, "print_method": m}
        if m == "none":
            f2["print_colours"] = 0
        elif not printed:
            f2["print_colours"] = 1
        try:
            sp2, _ = test_brief(f2, rc)
            q2 = pricing.quote(sp2, rc, breaks=[sp2["quantity"]])
        except (ApiError, ValueError, KeyError, TypeError):
            q2 = {"can_make": False}
        sel = q2.get("selected") if q2.get("can_make") else None
        out.append({"method": m, "total": round(sel["order_value"] + (sel.get("one_time_total") or 0)) if sel else None})
    return {"methods": out, "method_star": star if printed else None}


def h_maker_calibrate(m, body):
    """The factor that makes the model's box price match a real quote. Takes the test brief (`fields`, built as in
    POST …/test) or a raw `spec`. Also returns the price now (current factor) and after the new factor."""
    r = get_maker(m[0])
    rc = job_card(body.get("data") or r["data"], body.get("fields"))
    if isinstance(body.get("fields"), dict):
        sp, _ = test_brief(body["fields"], rc)
    elif isinstance(body.get("spec"), dict):
        sp = body["spec"]
    else:
        raise ApiError(400, "spec is required")
    try:
        actual = float(body.get("actual_per_box"))
    except (TypeError, ValueError):
        raise ApiError(400, "actual_per_box must be a number")
    if actual <= 0:
        raise ApiError(400, "actual_per_box must be more than zero")
    res = pricing.calibrate(sp, rc, actual, body.get("qty"))
    if res.get("ok"):
        qty = body.get("qty") or sp.get("quantity") or 1000
        sp_q = {**sp, "quantity": qty}
        typ = res["box_type"]                          # 15 Dec (PANEL_MATRIX 8.4, O3): calibrating sets this box type's factor only
        cur = pricing.calib_factor(pricing.full_rate_card(rc), typ)
        now = pricing.quote(sp_q, rc, breaks=[qty])["selected"]
        after = pricing.quote(sp_q, _with_factor(rc, res["factor"], typ), breaks=[qty])["selected"]
        res.update(current_factor=cur, current_per_box=now["per_box"], after_per_box=after["per_box"],
                   after_cost_split=after.get("cost_split"), qty=qty)
    if res.get("ok") and body.get("save"):
        d = r["data"]
        d.setdefault("calibration", {}).setdefault("by_type", {})[pricing.box_type(res["spec"])] = res["factor"]
        d["calibration"].setdefault("references", []).append(
            {"spec": sp, "actual_per_box": body["actual_per_box"], "model_per_box": res["model_per_box"],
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


def h_maker_two_point(m, body):
    """Q5: the factory's real price at two quantities against ours, and one suggestion (pricing.two_point_hint). Takes the
    test brief (`fields`) or a raw `spec`, the draft `data`, and `points`: [[qty, price a box], [qty, price a box]].
    Nothing is saved or applied."""
    r = get_maker(m[0])
    rc = job_card(body.get("data") or r["data"], body.get("fields"))
    if isinstance(body.get("fields"), dict):
        sp, _ = test_brief(body["fields"], rc)
    elif isinstance(body.get("spec"), dict):
        sp = body["spec"]
    else:
        raise ApiError(400, "spec is required")
    pts = body.get("points")
    try:
        pts = [(int(a), float(b)) for a, b in pts]
        assert len(pts) == 2
    except (TypeError, ValueError, AssertionError):
        raise ApiError(400, "points must be two [quantity, price a box] pairs")
    return pricing.two_point_hint(sp, rc, pts[0], pts[1])


def h_price(_, body):
    own = scoped_maker()
    if own and body.get("maker_id") is not None and body.get("maker_id") not in own:
        raise ApiError(403, "This link opens only your own factory")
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
    if s["route"] == "rigid":                      # dielines/rigid.py: the wrap sheet, board sheet and parts under "rigid"
        try:
            return pricing.rigid_dieline(s, pricing.full_rate_card(body.get("rate_card") or {}))
        except ValueError as e:
            raise ApiError(400, f"Cannot draw this: {e}")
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
    if body.get("market") and not brief.get("maker_id"):     # 22 Dec: a marketplace brief (/market/): every published factory
        brief["market"] = True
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
        changed += fit_to_maker(b)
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
    res = chat.turn(b, hist, text, images, action, estimate_line(est), fit=fit_check, unmade=unmade_lines)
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
    """{phone, name?} from the Send form: an Indian WhatsApp number, stored as +91XXXXXXXXXX; the name is optional
    (founder, 7 Dec: the box studio asks only the WhatsApp number, and not as a must). No number: None (nothing kept)."""
    if not isinstance(c, dict):
        raise ApiError(400, "contact must be an object with a phone")
    name = re.sub(r"\s+", " ", str(c.get("name") or "")).strip()[:80]
    digits = re.sub(r"[\s()+.-]", "", str(c.get("phone") or ""))
    if not digits:
        return None
    m = PHONE_RX.fullmatch(digits) if digits.isdigit() else None
    if not m:
        raise ApiError(400, "Enter a 10-digit WhatsApp number", {"field": "phone"})
    return name, "+91" + m.group(1)


def wa_number(phone):
    """A factory's phone as wa.me wants it (91XXXXXXXXXX), or None."""
    d = re.sub(r"\D", "", str(phone or ""))
    m = PHONE_RX.fullmatch(d)
    return "91" + m.group(1) if m else None


WA_ROWS = [("design", "Box"), ("style", "Box"), ("inner_dims", "Inside size"), ("product_dims", "Product size"),
           ("items_per_box", "Items a box"), ("weight_band", "Product weight"), ("material", "Made of"),
           ("carton_board", "Board"), ("greyboard_mm", "Greyboard"), ("ply", "Board"), ("strength", "Strength"),
           ("flute", "Flute"), ("board_colour", "Board colour"), ("print_look", "Print"), ("print_method", "Print with"),
           ("print_colours", "Colours"), ("print_sides", "Print sides"), ("finish", "Finish"), ("extras", "Extras"),
           ("features", "Features"), ("insert", "Insert"), ("design_status", "Artwork"), ("pincode", "Deliver to")]
WA_SKIP = {"nothing", "none", "no finish", "no extras"}
WA_SURE = {"inner_dims", "product_dims"}           # sizes only when the brand gave them (no guessed size goes out)


def enquiry(row, sample=False):
    """What the brand's Send tells the factory, in one place for the WhatsApp text and the spec page (/s/<token>):
    the spec lines, the quantity and the studio price of the last quote, and the brand's name. None: no factory."""
    b = row["data"]
    mk = db.maker_get(b["maker_id"]) if b.get("maker_id") else None
    if not mk:
        return None
    f = brief_view(row, with_messages=False)["fields"]
    rows, seen = [], set()
    for k, label in WA_ROWS:
        fd = f.get(k) or {}
        t = fd.get("text")
        if not t or label in seen or str(t).strip().lower() in WA_SKIP:
            continue
        if k in WA_SURE and fd.get("source") not in reasons.OWN + (reasons.PHOTO,):
            continue
        seen.add(label)
        rows.append((label, t))
    qs = [q for q in db.quotes_for_brief(row["id"]) if q["status"] != "superseded" and q["maker_id"] == mk["id"]
          and bool(q["data"].get("sample_request")) == bool(sample)]
    qd = qs[-1]["data"] if qs else {}
    sel = qd.get("selected") or {}
    qty, per = int(sel.get("qty") or 0) or None, sel.get("landed_per_box")
    # 16 Dec (BRAND_MATRIX F1): the factory reads the price in its own terms: the box price, each one-time item, the order total
    box = sel.get("per_box")
    ots = [(o.get("label") or "One-time", round(float(o.get("inr") or 0))) for o in sel.get("one_time") or []
           if not o.get("included") and float(o.get("inr") or 0) > 0]
    # 22 Dec (user, live check No. 13): the order total the brand saw: the rounded price a box (one-time spread in) × quantity
    order = round(per * qty) if per is not None and qty else (round(box * qty + sum(v for _l, v in ots)) if box is not None and qty else None)
    who = db.contacts_for_brief(row["id"])
    sure = (f.get("inner_dims") or {}).get("source") in reasons.OWN + (reasons.PHOTO,)
    return {"maker": mk, "name": maker_meta(mk)["name"], "rows": rows, "qty": qty, "per_box": per, "box_per": box, "one_time_items": ots,
            "order": order if order is not None else (round(per * qty) if per is not None and qty else None), "one_time": sel.get("one_time_total"),
            "lead": (qd.get("terms") or {}).get("lead_days"), "terms": qd.get("terms") or {},
            "from": who[-1]["name"] if who and who[-1].get("name") else None, "size_sure": sure,
            "quoted_at": qs[-1].get("created") if qs else None}


# the addresses people reach this site by: a link that leaves the site (WhatsApp, a shared page) uses one of these
PUBLIC_HOSTS = {"manlink.in", "studio.snaplogo.in"}


def site_url():
    """This site's address for links that leave it (WhatsApp, shared pages): PUBLIC_URL, else the public address the
    request came in on. The load balancer's own elb.amazonaws.com name is never put in a link."""
    env = os.environ.get("PUBLIC_URL")
    if env:
        return env.rstrip("/")
    c = track.ctx()
    host = str(c.get("host") or "").lower()
    bare = host.split(":")[0]
    if bare.startswith("www.") and bare[4:] in PUBLIC_HOSTS:
        bare = bare[4:]
    if bare in PUBLIC_HOSTS:
        return f"https://{bare}"
    if bare.endswith(".elb.amazonaws.com"):
        return "https://studio.snaplogo.in"
    return f"{'https' if c.get('https') else 'http'}://{host}" if host else ""


def whatsapp_for(brief_id, sample=False):
    """The brand's Send opens WhatsApp to the factory with every detail of the box (the spec, the quantity, the
    price) and a link to the full specification page. A factory without a mobile number on file: WhatsApp opens
    with the same message and the brand picks the chat ("direct": False)."""
    import spec_share
    row = db.brief_get(brief_id)
    e = enquiry(row, sample)
    if not e:
        return None
    num = wa_number(((e["maker"].get("data") or {}).get("profile") or {}).get("phone"))
    lines = [f"Hi {e['name']}, {'a sample request' if sample else 'a box enquiry'} from Manlink Quote Studio.",
             f"Ref: {row['id']}", ""]
    lines += [f"{label}: {t}" for label, t in e["rows"]]
    lines.append("")
    if e["qty"]:
        lines.append(f"Quantity: {e['qty']:,} boxes")
    if e.get("box_per") is not None:                 # 16 Dec (BRAND_MATRIX F1, F2): the factory's own terms
        lines.append(f"Box price: Rs {e['box_per']:,.2f} a box")
        lines += [f"{lbl}: Rs {v:,} (one-time)" for lbl, v in e["one_time_items"]]
        if e["order"]:
            lines.append(f"Order total: Rs {e['order']:,.0f} + GST" + (" (boxes + one-time)" if e["one_time_items"] else ""))
    elif e["per_box"] is not None:
        lines.append(f"Studio price: Rs {e['per_box']:,.2f} a box + GST")
    if e["lead"]:
        lines.append(f"Ready in: {e['lead']} working days after artwork approval")
    if e["from"]:                                   # the brand sends from its own WhatsApp: the number shows already
        lines += ["", f"From: {e['from']}"]
    link = spec_share.link(row)
    nf = len(((row["data"].get("assets") or {}).get("files")) or [])
    if link:
        lines += ["", f"Full specification{f' and {nf} artwork file' + ('s' if nf > 1 else '') if nf else ''}: {link}"]
    lines += ["", "Please confirm the price."]
    text = "\n".join(lines)[:1900]
    return {"url": f"https://wa.me/{num or ''}?text={quote(text)}", "name": e["name"], "direct": bool(num),
            "text": text, "spec_url": link}


def admin_maker_row(r):
    p = r["data"].get("profile") or {}
    sent = db.q("select count(distinct brief_id) n from quotes where maker_id=?", (r["id"],), one=True)
    return {"id": r["id"], "name": p.get("name") or r["id"], "phone": p.get("phone") or "", "city": p.get("city") or "",
            "logo": p.get("logo"), "area": p.get("area") or "", "gstin": clean_gstin(p.get("gst")),
            "google": listing_meta(r["data"]), "slug": r.get("slug"), "active": bool(r["active"]), "demo": bool(r["data"].get("_demo_version")),
            "workspace_link": f"/f/{r['slug']}" if r.get("slug") else None,
            "password": "changed by factory" if r.get("password_by_factory") else "starting" if r.get("password_hash") else "none",
            "brand_link": f"/b/{r['slug']}" if r.get("slug") else None,
            "rates_set": bool(r.get("rates_set_at")), "rates_set_at": r.get("rates_set_at"),
            "market_hidden": bool((r["data"].get("listing") or {}).get("market_hidden")),
            "briefs_sent": (sent or {}).get("n") or 0, "created": r["created"], "updated": r["updated"]}


def h_f_login(_, body):
    row = db.maker_by_slug(str(body.get("slug") or "").lower())
    if not row or not row["active"]:
        raise ApiError(404, "No factory at this link")
    key = (row["id"], (track.ctx() or {}).get("ip"))
    if maker_auth.throttled(key):
        raise ApiError(429, "Too many tries. Wait 15 minutes, or ask Manlink to reset your password.")
    if not row.get("password_hash"):
        raise ApiError(403, "No password yet. Ask Manlink for yours.")
    if not maker_auth.check_password(body.get("password"), row["password_hash"]):
        maker_auth.failed(key)
        raise ApiError(401, "That password is not right", {"field": "password"})
    maker_auth.cleared(key)
    c = track.ctx()                                 # 16 Dec: added to this browser's other factory sign-ins
    value = maker_auth.cookie_value(c.get("maker_cookie"), row["id"], maker_auth.session_start(row["id"]))
    c["reply_headers"] = {"Set-Cookie": maker_auth.cookie(value, c.get("https"))}
    return {"ok": True}


def _signed_in(c, body):
    """The factory a workspace request names (body "maker"), among this browser's sign-ins; an old page that names none:
    the only one."""
    have = maker_auth.sessions(c.get("maker_cookie"))
    mid = (body or {}).get("maker")
    if mid:
        return mid if mid in have else None, have
    return (next(iter(have)) if len(have) == 1 else None), have


def h_f_logout(_, body):
    c = track.ctx()                                 # 16 Dec: signs out of this factory only; an old page (none named): all
    mid, have = _signed_in(c, body)
    if (body or {}).get("maker"):
        if mid:
            maker_auth.session_end(have[mid])
        value = maker_auth.cookie_value(c.get("maker_cookie"), (body or {}).get("maker"))
    else:
        for t in maker_auth.cookie_tokens(c.get("maker_cookie")):
            maker_auth.session_end(t)
        value = ""
    c["reply_headers"] = {"Set-Cookie": maker_auth.cookie(value, c.get("https"))}
    return {"ok": True}


def h_f_password(_, body):
    c = track.ctx()
    mid, _have = _signed_in(c, body)
    if not mid:
        raise ApiError(401, "Sign in again")
    row = db.maker_get(mid)
    if not maker_auth.check_password(body.get("current"), row.get("password_hash")):
        raise ApiError(400, "Your current password is not right", {"field": "current"})
    bad = maker_auth.password_problem(body.get("new"))
    if bad:
        raise ApiError(400, bad, {"field": "new"})
    maker_auth.set_password(mid, body["new"], by_factory=True)     # every other device is signed out
    value = maker_auth.cookie_value(c.get("maker_cookie"), mid, maker_auth.session_start(mid))     # this browser's other factories stay
    c["reply_headers"] = {"Set-Cookie": maker_auth.cookie(value, c.get("https"))}
    return {"ok": True}


def h_admin_makers(_, __):
    return [admin_maker_row(r) for r in sorted(db.makers(), key=lambda r: -(r["created"] or 0))]


def h_admin_maker_create(_, body):
    name = re.sub(r"\s+", " ", str(body.get("name") or "")).strip()[:80]
    if len(name) < 2:
        raise ApiError(400, "Add the factory's name", {"field": "name"})
    num = wa_number(body.get("phone"))
    if not num:
        raise ApiError(400, "Enter a 10-digit mobile number", {"field": "phone"})
    phone = "+" + num
    same = next((r for r in db.makers() if (r["data"].get("profile") or {}).get("phone") == phone), None)
    if same and body.get("allow_same_phone") is not True:     # 22 Dec (user): relaxed: the admin may add a second factory on purpose
        raise ApiError(409, "A factory with this mobile number already exists",
                       {"field": "phone", "existing": {"id": same["id"], "name": maker_meta(same)["name"], "slug": same.get("slug")}})
    made = h_maker_create(None, {"name": name, "data": {"profile": {"name": name, "phone": phone}}})
    pw = maker_auth.new_password()
    maker_auth.set_password(made["id"], pw, by_factory=False)
    return {**admin_maker_row(db.maker_get(made["id"])), "new_password": pw}       # shown once


def h_admin_maker_update(m, body):
    r = get_maker(m[0])
    pw = None
    if body.get("reset_password"):
        pw = maker_auth.new_password()
        maker_auth.set_password(r["id"], pw, by_factory=False)
    if "active" in body:
        db.maker_put(r["id"], r["data"], 1 if body["active"] else 0)
    if "slug" in body:                              # its links /f/<slug> and /b/<slug>; the old ones stop working
        try:
            db.maker_set_slug(r["id"], str(body.get("slug") or "").strip().lower())
        except ValueError as e:
            raise ApiError(400, str(e), {"field": "slug"})
    if "google_rating" in body:                     # the Google rating shown on its box studio; empty clears it
        li = clean_listing(body)
        data = db.maker_get(r["id"])["data"]
        if (data.get("listing") or {}).get("market_hidden"):     # 22 Dec: the marketplace switch survives a rating edit
            li = {**(li or {}), "market_hidden": True}
        if li:
            data["listing"] = li
        else:
            data.pop("listing", None)
        db.maker_put(r["id"], data, db.maker_get(r["id"])["active"])
    if "market_hidden" in body:                     # 22 Dec (user): kept off the marketplace (/market/, /api/market/makers); its own pages stay
        data = db.maker_get(r["id"])["data"]
        li = dict(data.get("listing") or {})
        if body.get("market_hidden") is True:
            li["market_hidden"] = True
        else:
            li.pop("market_hidden", None)
        if li:
            data["listing"] = li
        else:
            data.pop("listing", None)
        db.maker_put(r["id"], data, db.maker_get(r["id"])["active"])
    if "phone" in body or "name" in body or "logo" in body:
        data = db.maker_get(r["id"])["data"]
        prof = data.setdefault("profile", {})
        if "logo" in body:                          # the factory's logo, shown on its box studio (admin uploads it)
            if body["logo"]:
                prof["logo"] = save_images([{"data_url": body["logo"], "name": "factory-logo"}], r["id"])[0]["url"]
            else:
                prof.pop("logo", None)
        if "name" in body:
            name = re.sub(r"\s+", " ", str(body.get("name") or "")).strip()[:80]
            if len(name) < 2:
                raise ApiError(400, "Add the factory's name", {"field": "name"})
            prof["name"] = name
        if "phone" in body:
            num = wa_number(body.get("phone"))
            if not num:
                raise ApiError(400, "Enter a 10-digit mobile number", {"field": "phone"})
            prof["phone"] = "+" + num
        db.maker_put(r["id"], data, db.maker_get(r["id"])["active"])
    out = admin_maker_row(db.maker_get(r["id"]))
    return {**out, "new_password": pw} if pw else out


def h_admin_maker_delete(m, _=None):
    """Delete a factory for good: its profile, rates, quotes, saved jobs and sign-ins. A demo factory stays deleted
    (seed skips it)."""
    r = get_maker(m[0])
    db.maker_delete(r["id"])
    if r["id"] in dict(catalog.DEMO_MAKERS):
        gone = set(filter(None, (db.meta_get("deleted_demo_makers") or "").split(",")))
        db.meta_set("deleted_demo_makers", ",".join(sorted(gone | {r["id"]})))
    return {"ok": True, "id": r["id"]}


def h_brief_submit(m, body=None):
    row = get_brief(m[0])
    b = row["data"]
    body = body or {}
    eff, _s = spec.effective(b)
    miss = spec.missing_for_quote(eff)
    if miss:
        raise ApiError(400, "Still needed: " + ", ".join(miss), {"missing": miss})
    contact = None
    if body.get("contact") is not None:               # Review no longer asks (12 Dec 2026); never required
        contact = clean_contact(body["contact"])
    if contact:
        db.contact_add(row["id"], *contact)
        track.log("contact_submitted", row["id"], {})
    if body.get("sample"):                            # "Get a sample first": the same path, flagged, kept apart
        out = sample_request(row, b, eff)
        out["whatsapp"] = whatsapp_for(row["id"], sample=True)
        return out
    for q in db.quotes_for_brief(row["id"]):
        if q["status"] != "superseded" and not q["data"].get("sample_request"):   # a sample request stays open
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
    pub = market.published(db)
    if market.is_market(b):                           # 22 Dec (market): only the factories the brand ticked; none = to the Manlink team
        want = [str(x) for x in (body.get("makers") or []) if isinstance(x, str)]
        targets = [r for r in pub if r["id"] in want]
        b["market_sent"] = {"makers": [r["id"] for r in targets], "at": db.now(), "to_team": not targets}
    else:
        targets = [scoped] if scoped else pub
    sent = []
    for r in targets:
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
        attach_shipper(qd, eff, r)
        auto = r["data"].get("commercial", {}).get("auto_approve") and not qd["review"]
        status = "confirmed" if auto else ("needs_review" if qd["review"] else "estimate")
        qd["brief_version"] = b["version"]
        if auto:
            qd["responded_at"] = db.now()
        if market.is_market(b):
            qd["via"] = "market"
        db.quote_insert(row["id"], r["id"], status, qd)
        sent.append({"id": r["id"], "name": maker_meta(r)["name"]})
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
    text = ("We've got your box. The Manlink team will find a factory for it and come back to you." if market.is_market(b) and not n else
            f"Sent to {n} manufacturer{'' if n == 1 else 's'} on Manlink. Each starts from its own rates; a price turns green when they confirm it."
            if market.is_market(b) else None) or (f"Sent to {n} factor{'y' if n == 1 else 'ies'} that can make this box. Each one starts from its own rate "
            "card, so you already see a price; it turns green when the factory confirms it."
            if n else "None of the factories on Manlink can make this exact box yet. Try another style or print, "
                      "or we'll find a factory for you.")
    if made and not b.get("after_done"):
        text += "\n\n" + spec.question("after", b).split(". ", 1)[1]
        opts = spec.options("after", b)
    else:
        opts = spec.options("quote", b)
    db.msg_add(row["id"], "assistant", {"text": text, "options": opts, "submitted": True, "skipped": skipped})
    if market.is_market(b) and not made:              # the team finds a factory: the brief stays sent to us
        b["submitted"] = True
        b["pending_slot"] = "after"
        db.brief_put(row["id"], b, "submitted")
        if not row.get("sent_at"):
            db.brief_cols(row["id"], sent_at=db.now())
    out = brief_view(db.brief_get(row["id"]))
    out["whatsapp"] = whatsapp_for(row["id"]) if made and not market.is_market(b) else None
    out["sent"] = sent
    return out


def h_brief_top(m, _=None):
    """22 Dec (market): the last step: the published factories ranked for this brief, each with its own quote."""
    row = get_brief(m[0])
    b = row["data"]
    if not market.is_market(b):
        raise ApiError(400, "Only a marketplace brief has a top list")
    st = str((track.ctx() or {}).get("query", {}).get("state") or "").upper()[:3] or None      # 22 Dec: ?state=KA | ALL
    return market.top(db, b, H, state=st)


def h_market_makers(_, __):
    """22 Dec (user): the marketplace's factories, one list for /market/ and /find/: published, listed, with their state.
    ?state=KA narrows it. Public: brands already see these factories."""
    st = str((track.ctx() or {}).get("query", {}).get("state") or "").upper()[:3] or None
    return market.directory(db, H, st)


def attach_shipper(qd, eff, mrow):
    """The outer shipper the brand added (mono cartons by courier) rides on the quote: its own line, in the totals."""
    sh = shipper_quote(eff, mrow, eff.get("outer_shipper")) if eff.get("outer_shipper") else None
    if not sh:
        return
    qd["shipper"] = sh
    t = qd["terms"]
    order = t["total_before_gst"] + sh["total"]
    t.update(total_before_gst=round(order), gst=round(order * t["gst_pct"] / 100),
             total_with_gst=round(order * (1 + t["gst_pct"] / 100)))


def sample_request(row, b, eff):
    """A sample request: priced like the order (so the factory sees the box), flagged sample_request with the
    factory's sample price and days, stored as its own quote row (never superseding the order's quotes)."""
    scoped = db.maker_get(b["maker_id"]) if b.get("maker_id") else None
    if not scoped:
        raise ApiError(400, "Pick a factory first")
    sp = spec.pricing_spec(eff)
    qd = pricing.quote(sp, scoped["data"], maker_meta(scoped))
    smp = (qd.get("terms") or {}).get("sample") if qd["can_make"] else None
    if not smp:
        raise ApiError(400, f"{maker_meta(scoped)['name']} doesn't offer samples for this box")
    for q in db.quotes_for_brief(row["id"]):            # one open sample request at a time
        if q["status"] != "superseded" and q["data"].get("sample_request"):
            q["data"]["superseded_at"] = db.now()
            db.quote_put(q["id"], row["id"], q["maker_id"], "superseded", q["data"])
    bv = brief_view(row, with_messages=False)
    qd["brief_snapshot"] = {"fields": bv["fields"], "assets": bv["assets"], "effective": bv["effective"],
                            "brand_colour": bv["brand_colour"], "box_colour": bv["box_colour"]}
    qd["sample_request"] = {**smp, "requested_at": db.now()}
    qd["review"] = ["Sample requested before the order"] + list(qd["review"])
    qd["brief_version"] = b.get("version", 0)
    attach_shipper(qd, eff, scoped)
    db.quote_insert(row["id"], scoped["id"], "needs_review", qd)
    b["sample_requested_at"] = db.now()
    db.brief_put(row["id"], b, row["status"])
    track.log("sample_request", row["id"], {"maker": scoped["id"], "inr": smp["inr"], "days": smp["days"]}, step="review")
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
        order = sel["order_value"] + sel["one_time_total"] + (t.get("freight") or 0) + ((d.get("shipper") or {}).get("total") or 0)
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


def h_maker_tracking(m, _):
    """GET /api/admin/makers/<id>/tracking: one factory's link opens, funnel, details entered and journeys."""
    try:
        return factory_report.report(m[0], track.ctx().get("query") or {})
    except LookupError:
        raise ApiError(404, "No such factory")
    except ValueError as e:
        raise ApiError(400, str(e))


def h_find_report(_, __):
    """GET /api/admin/find: the box marketplace's visits, taps, suppliers listed and contacted."""
    try:
        return find_report.report(track.ctx().get("query") or {})
    except ValueError as e:
        raise ApiError(400, str(e))


def h_funnel(_, __):
    try:
        return analytics.funnel(track.ctx().get("query") or {})
    except ValueError as e:
        raise ApiError(400, str(e))


# ---------------------------------------------------------------- level modules (L3 board, L4 look, ask)
# Each module exposes ROUTES = [(method, regex, fn)], fn(match_groups, body, H) -> dict, and never imports server.
from types import SimpleNamespace  # noqa: E402

H = SimpleNamespace(ApiError=ApiError, db=db, spec=spec, market=market, pricing=pricing, designs=designs, dieline=dieline, llm=llm,
                    get_brief=get_brief, get_maker=get_maker, brief_view=brief_view, whatsapp_for=whatsapp_for, estimate=estimate,
                    cheapest=cheapest, config=config, apply_set=apply_set, geometry=geometry, maker_meta=maker_meta,
                    shipper_offer=shipper_offer, material_swap=material_swap,
                    test_brief=test_brief, test_options=test_options, design_in_material=design_in_material, set_scope=set_scope,   # find_market.py
                    site_url=lambda: site_url(),                                                                              # find_share.py
                    rate_card=lambda b: market.union_card(db) if market.is_market(b) else pricing.full_rate_card(db.maker_get(b["maker_id"])["data"])
                    if b.get("maker_id") and db.maker_get(b["maker_id"]) else None)


def _module_routes():
    out = []
    for name in ("level_board", "level_look", "ask", "maker_api", "level_product", "sheets", "find_market", "find_share", "project_fields"):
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
    ("POST", r"/api/makers/([\w-]+)/onboarding", h_maker_onboarding), ("GET", r"/api/makers/([\w-]+)", h_maker_get), ("PUT", r"/api/makers/([\w-]+)", h_maker_put),
    ("POST", r"/api/makers/([\w-]+)/draft", h_maker_draft),
    ("POST", r"/api/makers/([\w-]+)/calibrate", h_maker_calibrate),
    ("POST", r"/api/makers/([\w-]+)/two-point", h_maker_two_point),
    ("POST", r"/api/makers/([\w-]+)/test", h_maker_test),
    ("POST", r"/api/makers/([\w-]+)/test/options", h_maker_test_options),
    ("POST", r"/api/makers/([\w-]+)/grades/check", h_maker_grades_check),
    ("GET", r"/api/makers/([\w-]+)/quotes", h_maker_quotes),
    ("POST", r"/api/price", h_price), ("POST", r"/api/dieline", h_dieline),
    ("POST", r"/api/briefs", h_brief_create), ("GET", r"/api/briefs/([\w-]+)", h_brief_get),
    ("PATCH", r"/api/briefs/([\w-]+)", h_brief_patch), ("POST", r"/api/briefs/([\w-]+)/chat", h_brief_chat),
    ("POST", r"/api/briefs/([\w-]+)/submit", h_brief_submit), ("GET", r"/api/briefs/([\w-]+)/top", h_brief_top), ("GET", r"/api/market/makers", h_market_makers),
    ("POST", r"/api/briefs/([\w-]+)/files", h_brief_file),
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
    ("GET", r"/api/admin/find", h_find_report),
    ("GET", r"/api/admin/makers/([\w-]+)/tracking", h_maker_tracking),
    ("GET", r"/api/admin/makers", h_admin_makers), ("POST", r"/api/admin/makers", h_admin_maker_create),
    ("POST", r"/api/admin/makers/([\w-]+)", h_admin_maker_update),
    ("DELETE", r"/api/admin/makers/([\w-]+)", h_admin_maker_delete),
    ("POST", r"/api/f/login", h_f_login), ("POST", r"/api/f/logout", h_f_logout),
    ("POST", r"/api/f/password", h_f_password),
] + _module_routes()

# brand writes that count as a real action on the brief (page-load creation and read-only previews don't)
ACTION_ROUTES = [("PATCH", r"/api/briefs/([\w-]+)"),
                 ("POST", r"/api/briefs/([\w-]+)/(chat|submit|config|ask|product)"),
                 ("DELETE", r"/api/briefs/([\w-]+)/product")]
MAX_EVENTS_BODY = 256 * 1024

# The studio's own tools. The directory domain (manlink.in) does not serve them; the studio host keeps them all.
DIRECTORY_HOSTS = ("manlink.in", "www.manlink.in")
INTERNAL_FOLDERS = ("/admin", "/console", "/dev")     # no public page loads anything from these folders
INTERNAL_PAGES = ("/maker", "/maker/index.html", "/brand", "/brand/index.html")   # only the entry pages: /f/ and /b/ load the files beside them


def internal_path(path):
    p = path.rstrip("/") or "/"
    return p in INTERNAL_FOLDERS or p in INTERNAL_PAGES or p.startswith(tuple(f + "/" for f in INTERNAL_FOLDERS))


STATIC = {"/": "index.html", "/brand/": "brand/index.html", "/maker/": "maker/index.html", "/favicon.ico": "favicon.svg",
          "/console/": "console/index.html", "/admin/": "admin/index.html",
          "/admin/factory/": "admin/factory.html",
          "/admin/marketplace/": "admin/marketplace.html",
          "/find/": "find/index.html",       # the box marketplace (find_market.py), framed by snaplogo.in/lp/boxes
          "/directory/": "directory/index.html",      # the directory's home: manlink.in's root, with every maker's profile (?maker=)
          "/manufacturers/": "manufacturers/index.html",   # the filter page: pick the box, city, order size and certificates
          "/project/": "project/project.html"}   # the Add project page: its inputs come from project_fields.py

# ---------------------------------------------------------------- caching and compression (research/mobile fix 10)
# The brand page names every script and stylesheet with a content version (?v=<hash>): its <link>/<script> tags and
# an import map that versions each ES module, so a module imported by a relative path ('../shared/util.js') is
# versioned too. Versioned URLs are cached for a year (immutable); everything else static revalidates with an ETag
# (304); /api stays no-store. Text responses over 1 KB are gzipped when the browser accepts it.
_FILE_VER = {}
_GZ_CACHE = {}
COMPRESSIBLE = ("text/", "application/json", "application/javascript", "image/svg+xml")
IMMUTABLE = "public, max-age=31536000, immutable"
_ASSET_RX = re.compile(r'((?:src|href)=")(/(?:brand|shared|find|directory)/[^"?#]+\.(?:js|css))(")')


def file_version(path):
    """Short content hash of a file under web/, memoised on (mtime, size)."""
    st = path.stat()
    key = (st.st_mtime_ns, st.st_size)
    hit = _FILE_VER.get(path)
    if not hit or hit[0] != key:
        hit = (key, hashlib.sha1(path.read_bytes()).hexdigest()[:10])
        _FILE_VER[path] = hit
    return hit[1]


def versioned_url(url):
    p = WEB / url.lstrip("/")
    return f"{url}?v={file_version(p)}" if p.is_file() else url


def versioned_page(text, dirs):
    """The page with versioned asset URLs, and the import map that versions its modules' own imports."""
    text = _ASSET_RX.sub(lambda m: m.group(1) + versioned_url(m.group(2)) + m.group(3), text)
    imports = {}
    for d in dirs:
        for f in sorted((WEB / d).glob("*.js")):
            url = f"/{d}/{f.name}"
            imports[url] = versioned_url(url)
    return text, '<script type="importmap">' + json.dumps({"imports": imports}).replace("</", "<\\/") + "</script>"


def brand_html(text):
    """The brand page with versioned asset URLs and an import map for its modules."""
    text, tag = versioned_page(text, ("brand", "shared"))
    return text.replace("</head>", tag + "\n</head>", 1)          # after <meta charset>, before any module script


def find_html(text):
    """/find/ and the directory home. The map goes where the page marks it: before the modules in the head."""
    text, tag = versioned_page(text, ("find", "shared", "directory"))
    return text.replace("<!--importmap-->", tag, 1)


def gzip_bytes(data, key=None):
    if key is not None:
        hit = _GZ_CACHE.get(key)
        if hit is not None:
            return hit
    out = gzip.compress(data, compresslevel=6, mtime=0)
    if key is not None:
        if len(_GZ_CACHE) > 256:
            _GZ_CACHE.clear()
        _GZ_CACHE[key] = out
    return out


class Handler(BaseHTTPRequestHandler):
    server_version = "SnaplogoQuoteStudio/1.0"

    def log_message(self, fmt, *args):
        if os.environ.get("QS_QUIET"):
            return
        sys.stderr.write("%s %s\n" % (time.strftime("%H:%M:%S"), fmt % args))

    def _accepts_gzip(self):
        return "gzip" in (self.headers.get("Accept-Encoding") or "").lower()

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None, cache="no-store", gz_key=None):
        data = b"" if code == 204 else body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        compressible = code not in (204, 304) and len(data) > 1024 and ctype.startswith(COMPRESSIBLE)
        gz = compressible and self._accepts_gzip()
        if gz:
            data = gzip_bytes(data, gz_key)
        self.send_response(code)
        if code != 204:
            self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        if gz:
            self.send_header("Content-Encoding", "gzip")
        if compressible:
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("X-Content-Type-Options", "nosniff")
        if (self.headers.get("Host") or "").split(":")[0].lower() in DIRECTORY_HOSTS:
            self.send_header("Strict-Transport-Security", "max-age=31536000")     # manlink.in is served over https only
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _query(self):
        return {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}

    def _api(self, method):
        path = urlparse(self.path).path.rstrip("/") or "/"
        admin = admin_ok(self.headers, self._query())
        scope = None if admin else maker_scope(self.headers)
        track.begin(self.headers, self.path, self.client_address[0] if self.client_address else None, admin)
        track.ctx().update(maker_scope=scope, maker_cookie=track._cookie(self.headers.get("Cookie"), maker_auth.COOKIE),
                           https=(self.headers.get("X-Forwarded-Proto") or "").lower() == "https", query=self._query(),
                           host=self.headers.get("X-Forwarded-Host") or self.headers.get("Host"))
        try:
            return self._route(method, path, admin, scope)
        finally:
            track.end()

    def _fail(self, path, code, msg, extra=None):
        if code >= 500 or (code not in (401, 404) and path.startswith(("/api/briefs/", "/api/asks/"))):
            track.log("server_error", None, {"endpoint": re.sub(r"/[A-Z]{2}-[0-9A-F]{6,}|/\d+", "/:id", path),
                                             "status": code, "message": str(msg)[:120]})
        return self._send(code, {"error": msg, **(extra or {})})

    def _route(self, method, path, admin, scope=None):
        for meth, pat, fn in ROUTES:
            m = re.fullmatch(pat, path)
            if m and meth == method:
                if admin_route(method, path) and not admin and not (scope and scope_allows(path, scope)):
                    if scope:
                        return self._send(403, {"error": "This link opens only your own factory"})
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
                    with brief_lock(method, path):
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
                return self._send(200, out, extra=track.ctx().get("reply_headers"))
        return self._send(404, {"error": "No such endpoint"})

    def _moved(self, location):
        """A permanent redirect to the one address a page has (M4)."""
        return self._send(301, b"", "text/plain; charset=utf-8", {"Location": location})

    def _manufacturers(self, host, raw_query):
        """/manufacturers/: the filter page. It takes no parameters of its own: ad tags are ignored, a city or box type
        must be one the directory has, and anything else is an address that does not exist (M4). It stays noindex."""
        import manufacturer_pages
        if not manufacturer_pages.filter_query_ok(parse_qs(raw_query, keep_blank_values=True)):
            return self._not_found(host)
        query = parse_qs(raw_query, keep_blank_values=True)
        text = (WEB / "manufacturers" / "index.html").read_text(encoding="utf-8")
        page = manufacturer_pages.filter_html(text, manufacturer_pages.site_for(host), query).encode()
        robots = "index,follow" if manufacturer_pages.filter_indexable(query) else "noindex"     # the page, a city, a box type or both
        return self._send(200, page, "text/html; charset=utf-8",
                          {**self._html_headers(True), "X-Robots-Tag": robots}, cache="no-cache")

    def _not_found(self, host):
        """The HTML 404 for a directory address that does not exist. It leads on to the city and box-type pages (M4)."""
        import manufacturer_pages
        page = manufacturer_pages.not_found_html(manufacturer_pages.site_for(host)).encode()
        return self._send(404, page, "text/html; charset=utf-8", {"X-Robots-Tag": "noindex"}, cache="no-cache")

    def _html_headers(self, brand):
        fa = (os.environ.get("FRAME_ANCESTORS") or DEFAULT_FRAME_ANCESTORS).strip() if brand else "'self'"
        return {"Content-Security-Policy": f"frame-ancestors {fa}", "Referrer-Policy": "strict-origin-when-cross-origin"}

    def _maker_link(self, slug):
        """/f/<name>: one factory's workspace, behind its password (maker_auth.py). Signed in: the workspace, locked to
        that factory. Otherwise: the sign-in page."""
        row = db.maker_by_slug(slug)
        extra = {**self._html_headers(False), "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex"}
        if not row or not row["active"]:
            page = ("<!doctype html><meta charset=utf-8><title>Not found</title><p style='font:16px system-ui;margin:40px'>"
                    "No factory at this link. Ask Manlink for yours.</p>").encode()
            return self._send(404, page, "text/html; charset=utf-8", extra)
        name = maker_meta(row)["name"]
        if row["id"] not in (maker_scope(self.headers) or ()):
            page = (WEB / "maker" / "signin.html").read_text()
            page = page.replace("{{NAME}}", html.escape(name)).replace("{{SLUG}}", html.escape(row["slug"]))
            return self._send(200, page.encode(), "text/html; charset=utf-8", extra, cache="no-store")
        boot = json.dumps({"id": row["id"], "slug": row["slug"], "name": name}).replace("</", "<\\/")
        page = (WEB / "maker" / "index.html").read_text()
        page = page.replace("<head>", "<head>\n<script>window.QS_MAKER=" + boot + ";</script>", 1)
        return self._send(200, page.encode(), "text/html; charset=utf-8", extra, cache="no-store")

    def _brand_link(self, slug):
        """/b/<slug>: the brand studio locked to one factory, with first-touch attribution from the query."""
        row = db.maker_by_slug(slug)
        if row and row["active"] and not row.get("rates_set_at") and not admin_ok(self.headers, self._query()):
            page = (f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                    f"<title>Opening soon</title><p style='font:16px system-ui;margin:40px'>"
                    f"{html.escape(maker_meta(row)['name'])}'s box studio opens soon.</p>").encode()
            return self._send(404, page, "text/html; charset=utf-8", self._html_headers(True))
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
                                          **{k: q[k] for k in track.ATTR_KEYS if q.get(k)},
                                          **({"referrer": str(attrs["referrer"])[:300]} if attrs.get("referrer") else {})})
            internal = c["internal"]
        finally:
            track.end()
        link = {"slug": row["slug"], "maker": row["id"], "name": maker_meta(row)["name"], "logo": maker_meta(row)["logo"],
                **{k: maker_meta(row)[k] for k in ("area", "city", "gstin", "google")}, "visitor": vid,
                "via": attrs["via"], "internal": internal}
        boot = json.dumps(link).replace("</", "<\\/")
        script = ("<script>window.QS_LINK=" + boot + ";(function(){try{var u=new URL(location.href);"
                  "if(!u.searchParams.get('maker')){u.searchParams.set('maker',window.QS_LINK.maker);"
                  "history.replaceState(history.state,'',u.pathname+u.search+u.hash);}}catch(e){}})();</script>")
        page = brand_html((WEB / "brand" / "index.html").read_text())
        page = page.replace("<head>", "<head>\n" + script, 1).replace(
            "<html", f'<html data-maker="{html.escape(row["id"])}" data-maker-slug="{html.escape(row["slug"])}"', 1).replace(
            '<a class="logo" href="/">', f'<a class="logo" href="/b/{html.escape(row["slug"])}">', 1)   # stay on the link
        extra = {**self._html_headers(True), "X-Robots-Tag": "noindex"}      # a factory's own studio link: not for search
        if fresh:
            https = (self.headers.get("X-Forwarded-Proto") or "").lower() == "https"
            extra["Set-Cookie"] = (f"qs_vid={vid}; Path=/; Max-Age=31536000; HttpOnly; "
                                   + ("SameSite=None; Secure; Partitioned" if https else "SameSite=Lax"))
        return self._send(200, page.encode(), "text/html; charset=utf-8", extra, cache="no-cache")

    def _static(self):
        parsed = urlparse(self.path)
        path, query = parsed.path, parse_qs(parsed.query, keep_blank_values=True)
        host = (self.headers.get("Host") or "").split(":")[0].lower()
        on_directory = host in DIRECTORY_HOSTS
        tail = f"?{parsed.query}" if parsed.query else ""      # ad and tracking tags survive every redirect below
        if on_directory and internal_path(path):
            return self._not_found(host)                       # the studio's tools are not on the directory domain (C1)
        import manufacturer_pages
        if path in ("/suppliers", "/suppliers/", "/suppliers/index.html"):
            # the old directory address: its home is manlink.in's root, and a profile link keeps its ?maker=
            return self._moved(("/" if on_directory else "https://manlink.in/") + tail)
        if path in ("/directory", "/directory/", "/directory/index.html"):
            return self._moved("/" + tail) if on_directory else self._not_found(host)   # the directory is only at manlink.in's root
        maker_link = on_directory and "maker" in query and path in ("/", "", "/index.html")
        if maker_link and not manufacturer_pages.known_maker(query["maker"][0]):
            return self._not_found(host)                       # a maker the directory does not list: a 404, not a copy (H2)
        if on_directory and path == "/index.html":
            return self._moved("/" + tail)                     # one address for the directory's home (M4)
        if path in ("/", "") and on_directory:
            path = "/directory/"                               # manlink.in serves the directory home at its root (its assets are absolute paths)
        if path in ("/brand", "/maker", "/console", "/admin", "/admin/factory", "/admin/marketplace", "/market", "/find", "/manufacturers"):
            return self._send(301, b"", "text/plain", {"Location": path + "/"})
        if path == "/manufacturers/index.html":
            return self._moved("/manufacturers/" + tail)       # one address for the filter page (M4)
        if path == "/manufacturers/":
            return self._manufacturers(host, parsed.query)     # the filter page: canonical, first cards, every page link (H3)
        if path == "/market/":                         # 22 Dec: the marketplace: the brand page in market mode (one codebase)
            page = brand_html((WEB / "brand" / "index.html").read_text())
            page = page.replace("<head>", '<head>\n<script>window.QS_MODE="market";</script>', 1).replace(
                '<a class="logo" href="/">', '<a class="logo" href="/market/">', 1)
            return self._send(200, page.encode(), "text/html; charset=utf-8", {**self._html_headers(True), "X-Robots-Tag": "noindex"}, cache="no-cache")
        m = re.fullmatch(r"/b/([A-Za-z0-9-]{1,40})/?", path)
        if m:
            return self._brand_link(m.group(1).lower())
        m = re.fullmatch(r"/f/([A-Za-z0-9-]{1,40})/?", path)
        if m:
            return self._maker_link(m.group(1).lower())
        m = re.fullmatch(r"/s/([A-Za-z0-9_-]{20,64})/?", path)      # a brief's spec for the factory (spec_share.py)
        if m:
            import spec_share
            code, page = spec_share.page(m.group(1))
            return self._send(code, page, "text/html; charset=utf-8", {
                **self._html_headers(False), "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex"})
        m = re.fullmatch(r"/q/([A-Za-z0-9_-]{20,64})/?", path)      # a factory's shared quote (maker_jobs.py)
        if m:
            import maker_jobs
            code, page = maker_jobs.share_page(m.group(1))
            return self._send(code, page, "text/html; charset=utf-8", {
                **self._html_headers(False), "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex"})
        m = re.fullmatch(r"/find/r/([A-Za-z0-9_-]{20,64})(/dieline\.svg|/?)", path)   # a box sent from the marketplace
        if m:
            import find_share
            private = {"Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex"}
            if m.group(2).endswith(".svg"):
                code, svg = find_share.dieline_svg(m.group(1))
                if code != 200:
                    return self._send(code, {"error": "Not found"})
                return self._send(code, svg, "image/svg+xml", {**private, "Content-Disposition": 'attachment; filename="dieline.svg"'})
            code, page = find_share.page(m.group(1))
            return self._send(code, page, "text/html; charset=utf-8", {**self._html_headers(False), **private})
        if path == "/llms.txt" and on_directory:           # what the directory is, for AI tools (manufacturer_pages.llms)
            import manufacturer_pages
            return self._send(200, manufacturer_pages.llms(manufacturer_pages.site_for(host)).encode(), "text/plain; charset=utf-8", cache="public, max-age=3600")
        if path in ("/robots.txt", "/sitemap.xml"):        # crawl rules and sitemap for the box makers (manufacturer_pages.py)
            import manufacturer_pages
            if path == "/robots.txt":
                return self._send(200, manufacturer_pages.robots(manufacturer_pages.site_for(host)).encode(), "text/plain; charset=utf-8", cache="public, max-age=3600")
            return self._send(200, manufacturer_pages.sitemap(manufacturer_pages.site_for(host)).encode(), "application/xml; charset=utf-8", cache="public, max-age=3600")
        if path.startswith("/suppliers/"):                     # the old city and box-type pages: their filter, ad tags kept
            import manufacturer_pages
            old = manufacturer_pages.filter_redirect(path)
            if old:
                return self._moved(old + (f"&{parsed.query}" if parsed.query else ""))
            return self._not_found(host)                       # every other old address is gone
        if path.startswith("/uploads/"):
            base, rel = db.UPLOADS, path[len("/uploads/"):]
        else:
            base, rel = WEB, STATIC.get(path, path.lstrip("/"))
        target = (base / rel).resolve()
        if not target.is_relative_to(base.resolve()) or not target.is_file():
            return self._send(404, {"error": "Not found"})
        ctype = mimetypes.guess_type(str(target))[0] or ("image/svg+xml" if target.suffix == ".svg" else "application/octet-stream")
        if ctype.startswith("text/") or ctype in ("application/javascript",):
            ctype += "; charset=utf-8"
        if target.suffix == ".js":
            ctype = "text/javascript; charset=utf-8"
        extra = dict(self._html_headers(path.startswith(("/brand/", "/find/", "/directory/", "/manufacturers/", "/project/")))) if target.suffix == ".html" else {}
        if path.startswith(("/find/", "/project/", "/admin/", "/console/", "/maker/", "/brand/", "/dev/")):
            extra["X-Robots-Tag"] = "noindex"       # the tools: not for search
        if base == db.UPLOADS and target.suffix in (".pdf", ".ai"):     # artwork files: download, never run in the page
            ctype = "application/pdf" if target.suffix == ".pdf" else "application/octet-stream"
            extra.update({"Content-Disposition": "attachment", "X-Content-Type-Options": "nosniff"})
        data = target.read_bytes()
        if base == db.UPLOADS and target.suffix in (".mp4", ".mov", ".webm", ".3gp"):     # iPhones play a video only in ranges
            r = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
            extra["Accept-Ranges"] = "bytes"
            if r and any(r.groups()):
                size = len(data)
                start = int(r.group(1)) if r.group(1) else max(0, size - int(r.group(2)))
                end = min(int(r.group(2)), size - 1) if r.group(1) and r.group(2) else size - 1
                if start > end:
                    return self._send(416, b"", ctype, {"Content-Range": f"bytes */{size}"})
                return self._send(206, data[start:end + 1], ctype, {**extra, "Content-Range": f"bytes {start}-{end}/{size}"})
        if target.suffix == ".html" and base == WEB and rel == "brand/index.html":
            data = brand_html(data.decode()).encode()
        if target.suffix == ".html" and base == WEB and rel in ("find/index.html", "directory/index.html"):
            data = find_html(data.decode()).encode()
        if target.suffix == ".html" and base == WEB and rel == "directory/index.html":
            import manufacturer_pages
            data = manufacturer_pages.hub_html(data.decode(), manufacturer_pages.site_for(host)).encode()      # the search description and the directory copy
        gz = len(data) > 1024 and ctype.startswith(COMPRESSIBLE) and self._accepts_gzip()
        etag = f'"{hashlib.sha1(data).hexdigest()[:16]}{"-gz" if gz else ""}"'
        extra["ETag"] = etag
        versioned = "v" in self._query() and target.suffix in (".js", ".css")
        cache = IMMUTABLE if versioned else "no-cache"
        if etag in [t.strip() for t in (self.headers.get("If-None-Match") or "").split(",")]:
            return self._send(304, b"", ctype, extra, cache=cache)
        self._send(200, data, ctype, extra, cache=cache, gz_key=etag)

    def do_GET(self):
        if self._canonical_redirect():
            return
        if self.path.startswith("/api/"):
            return self._api("GET")
        return self._static()

    def _canonical_redirect(self):
        """One address per page: https, and manlink.in without www. The load balancer says the scheme (X-Forwarded-Proto);
        a request without it (local, or the health check) is left alone."""
        if self.path.startswith("/api/health"):
            return False
        host = (self.headers.get("Host") or "").split(":")[0].lower()
        proto = (self.headers.get("X-Forwarded-Proto") or "").lower()
        target = "manlink.in" if host == "www.manlink.in" else host
        if proto != "http" and target == host:
            return False
        self._send(301, b"", "text/plain; charset=utf-8", {"Location": f"https://{target}{self.path}"})
        return True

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
    deleted = set((db.meta_get("deleted_demo_makers") or "").split(","))     # the admin deleted these
    for mid, data in catalog.DEMO_MAKERS:
        if mid in deleted:
            continue
        row = db.maker_get(mid)
        if row is None or row["data"].get("_demo_version") != catalog.DEMO_VERSION:
            db.maker_put(mid, {**data, "_demo_version": catalog.DEMO_VERSION})


_WARMING = threading.Lock()


def market_warm():
    """22 Dec (market): price the marketplace's first two steps for a new brief in the background (every published factory),
    so the first brand doesn't wait for them. Run at start and after a factory publishes."""
    def run():
        if not _WARMING.acquire(blocking=False):
            return
        try:
            b = {"fields": {}, "assets": {}, "version": 0, "market": True}
            families_view(b)
            for fam in designs.FAMILIES:
                try:
                    designs_view(b, {"family": fam})
                except Exception:
                    pass
        except Exception:
            traceback.print_exc()
        finally:
            _WARMING.release()
    threading.Thread(target=run, daemon=True).start()


def _embed_makers():
    try:
        import llm, maker_embed
        if not llm.key():
            print("  embeddings    off (no OPENAI_API_KEY): makers are ordered by the rules")
            return
        print("  embeddings    ", maker_embed.sync(), "(new or changed profiles)")
    except Exception as e:
        print(f"  embeddings    failed: {type(e).__name__}: {e}")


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
    market_warm()
    threading.Thread(target=_embed_makers, daemon=True).start()     # maker profiles → embeddings, in the background
    srv = ThreadingHTTPServer((host, port), Handler)
    print(f"Manlink Quote Studio on http://{'localhost' if host in LOOPBACK else host}:{port}")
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

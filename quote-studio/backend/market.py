"""22 Dec 2026 (user): the marketplace. One brand flow over every published factory (MARKETPLACE_MATRIX_2026-12-22.md):
the options are what at least one factory makes (decided on the union of their capabilities), every price is the lowest
among the factories that can make it ("from ₹X"), and the last step ranks the factories with their own quotes.

Published = active, rates published (rates_set_at), not a demo factory. The same definition serves the unscoped
estimate and submit, so a brief with no factory never reaches an unpublished or demo factory."""
import copy
import json
import re
from collections import OrderedDict

import catalog
import pricing

_DEMO = {mid for mid, _d in catalog.DEMO_MAKERS}
_FULL = {}                      # (id, updated) -> full rate card
_UNION = {}                     # key of the published set -> union rate card
_MEMO = OrderedDict()           # (id, updated, spec, breaks) -> (can_make, landed_per_box)
MEMO_MAX = 20000
STATE_NAMES = {"DL": "Delhi", "HR": "Haryana", "PB": "Punjab", "HP": "Himachal Pradesh", "JK": "Jammu & Kashmir",
               "UP": "Uttar Pradesh", "RJ": "Rajasthan", "GJ": "Gujarat", "MH": "Maharashtra", "MP": "Madhya Pradesh",
               "CG": "Chhattisgarh", "TS": "Telangana", "AP": "Andhra Pradesh", "KA": "Karnataka", "TN": "Tamil Nadu",
               "KL": "Kerala", "WB": "West Bengal", "OD": "Odisha", "AS": "Assam", "NE": "North East", "BR": "Bihar"}


def state_of(row):
    """22 Dec: a factory's state, from its pincode (the postal circle)."""
    return pricing.pin_state(((row.get("data") or {}).get("profile") or {}).get("pincode"))


def states(rows):
    """[{code, name, makers}] of the states these factories are in, most factories first."""
    n = {}
    for r in rows:
        s = state_of(r)
        if s:
            n[s] = n.get(s, 0) + 1
    return [{"code": s, "name": STATE_NAMES.get(s, s), "makers": c} for s, c in sorted(n.items(), key=lambda x: (-x[1], x[0]))]


def directory(db, H, state=None):
    """Every factory in the marketplace, as /market/ and /find/ both need them: who, where, what they make."""
    rows = published(db)
    out = []
    for r in rows:
        s = state_of(r)
        if state and state != "ALL" and s != state:
            continue
        rc = full_card(r)
        cap = rc.get("capability") or {}
        meta = H.maker_meta(r)
        mats = pricing.materials_offered(rc)
        by = cap.get("designs_by_material") if isinstance(cap.get("designs_by_material"), dict) else {}
        out.append({"id": r["id"], "slug": r.get("slug"), "name": meta["name"], "city": meta.get("city"), "area": meta.get("area"),
                    "pincode": meta.get("pincode"), "state": s, "state_name": STATE_NAMES.get(s, s) if s else None,
                    "materials": mats, "designs": {m: by.get(m) for m in mats if isinstance(by.get(m), list)},
                    "print_methods": {t: [m for m in pricing.print_methods_for(rc, rt) if m != "none"]
                                      for t, rt in (("corrugated", "corrugated"), ("carton", "card"), ("rigid", "rigid")) if t in mats},
                    "min_qty": cap.get("min_qty"), "brand_url": f"/b/{r.get('slug')}" if r.get("slug") else None})
    return {"makers": out, "states": states(rows), "state": state if state and state != "ALL" else None}


def is_market(b):
    return bool((b or {}).get("market")) and not (b or {}).get("maker_id")


BUILT_BY_US = {"risali-draft", "ascella", "svt", "neoconcepts", "7ply", "apex", "veerpack", "akpackaging", "sanghvi", "mittal"}   # from public data + averages
HIDDEN_SLUGS = {"dummy", "dummy-factory", "updated-factory", "updated-dummy"}     # our own test factories on live
_TESTY = re.compile(r"\b(dummy|test)\b", re.I)


def _listed(r):
    """In the market: not one of our test factories (by link, by name, or hidden by admin: listing.market_hidden)."""
    d = r.get("data") or {}
    name = ((d.get("profile") or {}).get("name")) or ""
    return r.get("slug") not in HIDDEN_SLUGS and not _TESTY.search(name) and not (d.get("listing") or {}).get("market_hidden")


def published(db):
    rows = db.makers(active_only=True)
    if all(r["id"] in _DEMO for r in rows):     # a demo-only database (the tests, a fresh local copy): every factory, as before
        return rows
    return [r for r in rows if r.get("rates_set_at") and r["id"] not in _DEMO and _listed(r)]


def full_card(row):
    k = (row["id"], row.get("updated"))
    if k not in _FULL:
        if len(_FULL) > 500:
            _FULL.clear()
        _FULL[k] = pricing.full_rate_card(row["data"])
    return _FULL[k]


def _merge(a, b, key=""):
    """The union of two rate cards, for which options to show only (prices never come from it): lists united, ticks on
    where any factory has them, size limits widened (max of maxima, min of minima), other values from the first."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = dict(a)
        for k, v in b.items():
            out[k] = _merge(a[k], v, k) if k in a else copy.deepcopy(v)
        return out
    if isinstance(a, list) and isinstance(b, list):
        if a and b and all(isinstance(x, (int, float)) for x in a + b) and len(a) == len(b) == 2 and "max" in key:
            return [max(x, y) for x, y in zip(a, b)]
        if a and b and all(isinstance(x, (int, float)) for x in a + b) and len(a) == len(b) == 2 and "min" in key:
            return [min(x, y) for x, y in zip(a, b)]
        seen, out = set(), []
        for x in a + b:
            s = json.dumps(x, sort_keys=True, default=str)
            if s not in seen:
                seen.add(s)
                out.append(copy.deepcopy(x))
        return out
    if isinstance(a, bool) or isinstance(b, bool):
        if a is None or b is None:
            return a if b is None else b
        return bool(a) or bool(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if "max" in key:
            return max(a, b)
        if "min" in key:
            return min(a, b)
        return a
    return b if a is None else a


def union_card(db):
    rows = published(db)
    k = tuple((r["id"], r.get("updated")) for r in rows)
    if k not in _UNION:
        _UNION.clear()
        out = None
        for r in rows:
            out = copy.deepcopy(full_card(r)) if out is None else _merge(out, full_card(r))
        _UNION[k] = out or pricing.full_rate_card({})
    return _UNION[k]


def _memo_quote(row, sp, breaks):
    k = (row["id"], row.get("updated"), json.dumps(sp, sort_keys=True, default=str), tuple(breaks))
    hit = _MEMO.get(k)
    if hit is not None:
        _MEMO.move_to_end(k)
        return hit
    try:
        qd = pricing.quote(sp, row["data"], None, breaks=list(breaks))
        v = (True, qd["selected"]["landed_per_box"]) if qd["can_make"] else (False, None)
    except Exception:
        v = (False, None)
    _MEMO[k] = v
    if len(_MEMO) > MEMO_MAX:
        _MEMO.popitem(last=False)
    return v


def lowest(db, sp, breaks):
    """The lowest all-in price a box among published factories for this pricing spec, or None (none can make it)."""
    best = None
    for r in published(db):
        ok, p = _memo_quote(r, sp, breaks)
        if ok and (best is None or p < best):
            best = p
    return best


def makers_count(db):
    return len(published(db))


# ---------------------------------------------------------------- the last step: the top 5

RELAX = (                     # nearest matches: the factory's closest makeable version, one change at a time (as recommend())
    ("print_look", "logo", "Print: your logo in one colour"),
    ("print_method", None, "Print: their own print method"),
    ("finish", "none", "Finish: none"),
    ("features", [], "Cut-outs: none"),
    ("extras", [], "Extras: none"),
)


def _card(row, qd, exact, diffs, qty, brand_city, H):
    sel, t = qd["selected"], qd["terms"]
    meta = H.maker_meta(row)
    rc = full_card(row)
    moq = int((rc.get("capability") or {}).get("min_qty") or 0)
    basis = (row["data"].get("listing") or {}).get("rates_basis") or row["data"].get("rates_basis") \
        or ("snaplogo" if row.get("slug") in BUILT_BY_US else "factory")      # 22 Dec: a factory that filled its own card: its own rates
    st = state_of(row)
    return {"maker": {"id": row["id"], "name": meta["name"], "city": meta.get("city"), "area": meta.get("area"),
                      "state": st, "state_name": STATE_NAMES.get(st, st) if st else None},
            "exact": exact, "diffs": diffs, "per_box": sel["per_box"], "landed_per_box": sel["landed_per_box"],
            "order_total": round(sel["landed_per_box"] * qty), "one_time_total": sel["one_time_total"],
            "gst_pct": t["gst_pct"], "lead_days": t["lead_days"], "min_qty": moq or None,
            "below_min": bool(moq and qty < moq) or bool(qd.get("review") and any("minimum" in str(x).lower() for x in qd["review"])),
            "basis": "factory" if basis == "factory" else "snaplogo",
            "_same_city": bool(brand_city and meta.get("city") and brand_city.lower() in str(meta.get("city")).lower())}


def top(db, b, H, n=5, state=None):
    eff, _ = H.spec.effective(b)
    miss = H.spec.missing_for_quote(eff)
    every = published(db)
    pin = ((b.get("fields") or {}).get("pincode") or {}).get("value") if isinstance((b.get("fields") or {}).get("pincode"), dict) else None
    where = {"states": states(every), "state": state if state and state != "ALL" else None, "brand_state": pricing.pin_state(pin) if pin else None}
    rows = [r for r in every if not where["state"] or state_of(r) == where["state"]]      # 22 Dec (user): a state filter
    if miss:
        return {"ready": False, "missing": miss, "makers": len(rows), "cards": [], "exact": 0, "qty": eff.get("quantity"),
                "sent": b.get("market_sent"), **where}
    sp = H.spec.pricing_spec(eff)
    qty = int(sp.get("quantity") or 1000)
    city = (b.get("fields") or {}).get("city", {}).get("value") if isinstance((b.get("fields") or {}).get("city"), dict) else None
    exact, near = [], []
    for r in rows:
        try:
            qd = pricing.quote(sp, r["data"], H.maker_meta(r), breaks=[qty])
        except Exception:
            continue
        if qd["can_make"]:
            exact.append(_card(r, qd, True, [], qty, city, H))
            continue
        for k, v, say in RELAX:                                  # its closest version, one change
            b2 = json.loads(json.dumps(b))
            if k == "print_method":
                own = [m for m in pricing.print_methods_for(full_card(r), "corrugated") if m != "none"]
                if not own or eff.get("print_method") in own:
                    continue
                v = own[0]
                say = f"Print: {v}"
            if eff.get(k) in (v, None) or eff.get(k) == []:
                continue
            try:
                H.apply_set(b2, {k: v})
            except Exception:
                continue
            e2, _ = H.spec.effective(b2)
            try:
                q2 = pricing.quote(H.spec.pricing_spec(e2), r["data"], H.maker_meta(r), breaks=[qty])
            except Exception:
                continue
            if q2["can_make"]:
                near.append(_card(r, q2, False, [say], qty, city, H))
                break

    def rank(c):
        return (not c["exact"], c["below_min"], c["order_total"])
    exact.sort(key=rank)
    near.sort(key=rank)
    out = exact + near
    # ties within 2% of the one above: shorter lead time, then lower minimum, then the brand's own city
    i = 1
    while i < len(out):
        a, c = out[i - 1], out[i]
        if a["exact"] == c["exact"] and a["below_min"] == c["below_min"] and c["order_total"] <= a["order_total"] * 1.02 \
                and (c["lead_days"], c["min_qty"] or 0, not c["_same_city"]) < (a["lead_days"], a["min_qty"] or 0, not a["_same_city"]):
            out[i - 1], out[i] = c, a
            i = max(1, i - 1)
        else:
            i += 1
    out = out[:n]
    for i, c in enumerate(out):
        c.pop("_same_city", None)
        c["rank"] = i + 1
        c["recommended"] = i == 0
        c["reason"] = None
    if out:
        f = out[0]
        f["reason"] = ("Lowest price, makes every pick" if f["exact"] else "Closest match at the lowest price") \
            if len(out) > 1 else ("Makes every pick" if f["exact"] else "The closest match")
    msg = None if out else (f"No manufacturer in {STATE_NAMES.get(where['state'], where['state'])} on Snaplogo makes this yet. Try All India, or send it to us."
                            if where["state"] else "No manufacturer on Snaplogo makes this yet. Send it to us: we'll find a factory.")
    return {"ready": True, "missing": [], "qty": qty, "makers": len(rows), "exact": len(exact), "cards": out, "message": msg,
            "sent": b.get("market_sent"), **where}       # sent: {makers, at, to_team} once requested (the page shows it after a reload)

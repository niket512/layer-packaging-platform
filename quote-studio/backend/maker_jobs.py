"""A factory's saved jobs ("Quote a job"): the quotes it makes for its own leads, a WhatsApp quote text and a public
read-only share page.

Privacy: jobs live only in the maker_jobs table. They never reach briefs, asks, quotes, the console, the funnel or
brand matching. The one way out is POST …/jobs/<jid>/to-snaplogo, which makes an inbox brief only when the factory
taps it. The share page (/q/<token>) shows the factory name, the box, price breaks, one-time costs, terms and
validity; never rates, the cost split, the calibration factor or the lead's message.

adjust_pct ("This quote only", -50 to +50) scales the per-box prices and order values in a job's outputs (quote text
and share page). It never changes rates; one-time plates and dies are left as quoted.

Routes are registered by maker_api.py's "jobs (agent J)" block; server.py serves /q/<token> via share_page().
Uses db.q / db.ex only (no server import).
"""
import html
import json
import re
import secrets

import db
import spec

MAX_JOBS = 50                 # the list returns the latest 50
MAX_FORM = 20000              # bytes of JSON
MAX_LEAD = 2000
MAX_SEGMENTS = 1500
SHARE_DAYS = 30               # a share link works for 30 days after the last share
ADJUST_LIMIT = 50.0
TOKEN_RX = r"[A-Za-z0-9_-]{20,64}"

TOOL_NAMES = {"plates": "plates", "die": "die", "spot_uv_block": "spot UV screen", "foil_block": "foil block",
              "emboss_block": "emboss block", "screen": "screens"}
SPEC_KEYS = ("design", "style", "material", "backing", "inner_dims", "quantity", "quantity_breaks", "ply", "flute",
             "board_colour", "kraft_shade", "strength", "carton_board", "carton_gsm", "greyboard_mm", "wrap", "closure",
             "print_method", "print_colours", "pantone", "print_sides", "coverage", "finish", "extras", "features", "insert",
             "items_per_box", "design_status", "route")


class JobError(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code, self.msg = code, msg


# ---------------------------------------------------------------- cleaning

def _num(v, lo=None, hi=None):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if x != x or (lo is not None and x < lo) or (hi is not None and x > hi):
        return None
    return x


def _text(v, n):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def clean_adjust(v):
    if v in (None, ""):
        return 0.0
    x = _num(v)
    if x is None or abs(x) > ADJUST_LIMIT:
        raise JobError(400, f"This-quote-only change must be a percentage from -{ADJUST_LIMIT:g} to +{ADJUST_LIMIT:g}")
    return round(x, 2)


def clean_form(form):
    if not isinstance(form, dict):
        raise JobError(400, "form must be an object")
    if len(json.dumps(form)) > MAX_FORM:
        raise JobError(400, "form is too large")
    return form


def _money_rows(rows, keys):
    out = []
    for r in rows or []:
        if isinstance(r, dict):
            out.append({k: r.get(k) for k in keys if k in r})
    return out


def clean_phone(v):
    """The customer's WhatsApp number as digits with the country code (a 10-digit number gets 91); '' when blank.
    10 to 13 digits, or a 400. Kept with the job only: it never goes to Snaplogo, the share page or the brand side."""
    if v in (None, ""):
        return ""
    digits = re.sub(r"\D", "", str(v))
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if not 10 <= len(digits) <= 13:
        raise JobError(400, "The WhatsApp number must have 10 to 13 digits")
    return "91" + digits if len(digits) == 10 else digits


def snapshot(result):
    """The parts of a POST …/test result a job keeps. Drops rates (board layers' per-kg prices, routing, machine
    hours, wastage) and keeps the cost split for the factory's own view only (never shown on the share page)."""
    if not isinstance(result, dict):
        raise JobError(400, "result must be the priced quote")
    sel = result.get("selected") if isinstance(result.get("selected"), dict) else {}
    breaks = []
    for b in result.get("breaks") or []:
        if not isinstance(b, dict):
            continue
        qty, pb = _num(b.get("qty"), 1), _num(b.get("per_box"), 0)
        if qty and pb is not None:
            breaks.append({"qty": int(qty), "per_box": round(pb, 2),
                           "order_value": round(_num(b.get("order_value"), 0) or pb * qty)})
    if not breaks and _num(sel.get("qty"), 1) and _num(sel.get("per_box"), 0) is not None:
        breaks = [{"qty": int(sel["qty"]), "per_box": round(float(sel["per_box"]), 2),
                   "order_value": round(_num(sel.get("order_value"), 0) or sel["per_box"] * sel["qty"])}]
    sp = result.get("spec") or (result.get("test") or {}).get("spec") or {}
    geo = result.get("geometry") if isinstance(result.get("geometry"), dict) else {}
    board = result.get("board") if isinstance(result.get("board"), dict) else {}
    terms = result.get("terms") if isinstance(result.get("terms"), dict) else {}
    maker = result.get("maker") if isinstance(result.get("maker"), dict) else {}
    od = (result.get("test") or {}).get("order") if isinstance((result.get("test") or {}).get("order"), dict) else {}
    order = {}                                  # what the customer asked beyond the box: words for the quote text, never priced
    if sp.get("pincode") or sp.get("city"):
        order["deliver"] = _text(sp.get("pincode") or sp.get("city"), 40)
    if _num(od.get("needed_in_days"), 1, 365) is not None:
        order["needed_in_days"] = int(_num(od["needed_in_days"]))
    if od.get("sample") in ("plain", "printed"):
        order["sample"] = od["sample"]
    segs = [s for s in (geo.get("segments") or [])[:MAX_SEGMENTS]
            if isinstance(s, list) and len(s) >= 5 and all(_num(x) is not None for x in s[:4])]
    return {
        "maker": {k: maker.get(k) for k in ("name", "city")},
        "can_make": bool(result.get("can_make")) and bool(breaks),
        "spec": {k: sp.get(k) for k in SPEC_KEYS if sp.get(k) not in (None, "", [])},
        "assumed": _money_rows((result.get("test") or {}).get("assumed"), ("key", "label", "value")),
        "geometry": {"design_label": geo.get("design_label"), "style_label": geo.get("style_label"),
                     "inner_mm": geo.get("inner_mm"), "outer_mm": geo.get("outer_mm"), "blank_mm": geo.get("blank_mm"),
                     "segments": [[round(float(x), 1) for x in s[:4]] + [str(s[4])] for s in segs]},
        "board": {k: board.get(k) for k in ("ply", "flute", "strength", "grade_label", "board_label", "top_paper",
                                            "carton_gsm", "greyboard_mm", "wrap_label", "route", "material")
                  if board.get(k) not in (None, "")},
        "breaks": breaks,
        "selected": {"qty": breaks[0]["qty"] if breaks else None,
                     "per_box": _num(sel.get("per_box"), 0),
                     "one_time": [{"key": str(o.get("key") or ""), "label": _text(o.get("label"), 80),
                                   "inr": round(_num(o.get("inr"), 0) or 0), "reused": bool(o.get("reused"))}
                                  for o in sel.get("one_time") or [] if isinstance(o, dict)],
                     "one_time_total": round(_num(sel.get("one_time_total"), 0) or 0),
                     "cost_split": _money_rows(sel.get("cost_split"), ("key", "label", "per_box")),
                     "weight_kg_box": _num(sel.get("weight_kg_box"), 0)},
        "terms": {k: terms.get(k) for k in ("gst_pct", "validity_days", "payment", "lead_days", "freight_basis",
                                            "tooling", "freight")},
        "order": order,
    }


# ---------------------------------------------------------------- outputs (adjust applied here, nowhere else)

def adjusted_breaks(snap, adjust_pct):
    f = 1 + (adjust_pct or 0) / 100.0
    return [{"qty": b["qty"], "per_box": round(b["per_box"] * f, 2), "order_value": round(b["per_box"] * f * b["qty"])}
            for b in snap.get("breaks") or []]


def _mm(d):
    try:
        return "×".join(f"{round(float(x)):g}" for x in d) + " mm"   # whole mm (inch leads gave 304.8)
    except (TypeError, ValueError):
        return ""


def box_name(snap):
    g, sp = snap.get("geometry") or {}, snap.get("spec") or {}
    return g.get("design_label") or (spec.describe("design", sp["design"]) if sp.get("design") else None) or \
        g.get("style_label") or "Box"


def board_text(snap):
    b, sp = snap.get("board") or {}, snap.get("spec") or {}
    route = sp.get("route") or b.get("route")
    if route == "rigid" or sp.get("material") == "rigid":
        gb = b.get("greyboard_mm") or sp.get("greyboard_mm")
        parts = [f"{float(gb):g} mm greyboard" if gb else "", b.get("wrap_label") or ""]
        return ", ".join(p for p in parts if p)
    if route == "card" or (sp.get("material") == "carton" and sp.get("backing") != "flute"):
        return b.get("grade_label") or (f"{sp.get('carton_gsm')} GSM" if sp.get("carton_gsm") else "")
    ply, flute = b.get("ply") or sp.get("ply"), b.get("flute") or sp.get("flute")
    txt = f"{ply}-ply" if ply else ""
    if flute and flute != "none":
        txt += f" {flute}-flute"
    if b.get("grade_label"):
        txt += f", {b['grade_label']}"
    if route == "litholam" or (sp.get("material") == "carton" and sp.get("backing") == "flute"):
        txt = "Printed sheet on " + txt
    elif sp.get("board_colour"):
        txt += ", golden kraft" if sp.get("kraft_shade") == "golden" and sp["board_colour"] != "white" else f", {sp['board_colour']}"
    return txt.strip(", ")


def print_text(snap):
    sp = snap.get("spec") or {}
    pm = sp.get("print_method")
    if not pm or pm == "none" or not sp.get("print_colours"):
        return "Plain, no print"
    n = int(sp.get("print_colours") or 0)
    col = "full colour" if n == 4 and pm in ("offset", "digital") else f"{n}-colour"
    out = f"{col} {re.split(r' \(|,', spec.describe('print_method', pm))[0].lower()}"
    if sp.get("pantone"):
        out += ", exact brand colour" if pm in ("flexo", "offset") else ", brand colour close match"
    if sp.get("print_sides") == "both":
        out += ", both sides" + (" (inside 1-colour flexo)" if pm == "offset" and sp.get("route") == "litholam" else "")
    return out


def finish_text(snap):
    sp = snap.get("spec") or {}
    bits = []
    if sp.get("finish") and sp["finish"] != "none":
        bits.append(spec.describe("finish", sp["finish"]))
    if sp.get("extras"):
        bits.append(spec.describe("extras", sp["extras"]))
    if sp.get("features"):
        bits.append(spec.describe("features", sp["features"]))
    if sp.get("closure") and sp["closure"] != "none":
        bits.append(spec.describe("closure", sp["closure"]))
    if sp.get("insert") and sp["insert"] != "none":
        bits.append(spec.describe("insert", sp["insert"]) + " insert")
    return ", ".join(b for b in bits if b and b != "—")


def summary(snap):
    sp = snap.get("spec") or {}
    bits = [box_name(snap), _mm(sp.get("inner_dims") or (snap.get("geometry") or {}).get("inner_mm") or [])]
    bt = board_text(snap)
    if bt:
        bits.append(bt.split(",")[0])
    if sp.get("strength") == "custom_job":           # CUSTOM_GRADE_MATRIX Q11: a quote on a grade typed for this job
        bits.append("Custom grade")
    return " · ".join(b for b in bits if b)


def tooling_lines(snap):
    """J6: each one-time charge on its own line ("Die: ₹4,791 one-time"); reused tools and a spread setting as before."""
    sel, terms = snap.get("selected") or {}, snap.get("terms") or {}
    ot = sel.get("one_time") or []
    if not ot or terms.get("tooling") == "spread":
        t = tooling_text(snap)
        return [t] if t else []
    out = []
    for o in ot:
        if o.get("reused") or not o.get("inr"):
            continue
        n = TOOL_NAMES.get(o.get("key")) or (o.get("label") or "").split(",")[0].lower()
        out.append(f"{n[:1].upper() + n[1:]}: ₹{round(o['inr']):,} one-time")
    reused = [TOOL_NAMES.get(o.get("key"), "die") for o in ot if o.get("reused")]
    if reused:
        out.append(f"Existing {' + '.join(reused)}, no charge")
    return out


def tooling_text(snap):
    sel, terms = snap.get("selected") or {}, snap.get("terms") or {}
    ot = sel.get("one_time") or []
    if not ot:
        return ""
    names = []
    for o in ot:
        n = TOOL_NAMES.get(o.get("key")) or (o.get("label") or "").split(",")[0].lower()
        if n and n not in names:
            names.append(n)
    label = " + ".join(names) if names else "tooling"
    label = label[:1].upper() + label[1:]
    if terms.get("tooling") == "spread":
        return f"{label} included in the box price"
    paid = round(sum(o["inr"] for o in ot if not o.get("reused")))
    reused = [TOOL_NAMES.get(o.get("key"), "die") for o in ot if o.get("reused")]
    out = f"{label} ₹{paid:,} one-time" if paid else ""
    if reused:
        out = (out + " · " if out else "") + f"existing {' + '.join(reused)}, no charge"
    return out[:1].upper() + out[1:]


def _rs(x):
    return f"₹{x:,.2f}"


def quote_text(snap, adjust_pct=0, maker_name=None):
    """A short WhatsApp-ready quote in the factory's voice."""
    if not snap.get("breaks"):
        raise JobError(400, "Price the job first: there is no price to quote")
    sp, terms = snap.get("spec") or {}, snap.get("terms") or {}
    name = maker_name or (snap.get("maker") or {}).get("name") or "Our factory"
    size = _mm(sp.get("inner_dims") or (snap.get("geometry") or {}).get("inner_mm") or [])
    outer = _mm((snap.get("geometry") or {}).get("outer_mm") or []) \
        if any((a or {}).get("key") == "inner_dims" for a in snap.get("assumed") or []) else ""   # buyer gave the outside
    lines = [f"*Quote – {name}*",
             f"{box_name(snap)}, {outer} outside ({size} inside)" if size and outer else
             f"{box_name(snap)}, {size} inside" if size else box_name(snap)]
    spec_line = " · ".join(t for t in (board_text(snap), print_text(snap), finish_text(snap)) if t)
    if spec_line:
        lines.append(spec_line)
    lines.append("")
    f_ = 1 + (adjust_pct or 0) / 100.0
    ins_of = lambda b: next((l["per_box"] for l in b.get("lines") or [] if l.get("key") == "insert"), 0) if (sp.get("insert") or "none") != "none" else 0   # noqa: E731
    for b in snap.get("breaks") or []:                # 17 Dec (QUOTE_JOB_CHARGES J6): the box price, the insert on its own line
        lines.append(f"{b['qty']:,} pcs: {_rs(round((b['per_box'] - ins_of(b)) * f_, 2))} a box")
    sel_ = snap.get("selected") or {}
    if ins_of(sel_):
        lines.append(f"Insert: {_rs(round(ins_of(sel_) * f_, 2))} a box")
    tl = tooling_lines(snap)
    lines += tl
    order = snap.get("order") or {}
    fr = terms.get("freight") if _num(terms.get("freight"), 0) is not None else None
    where = order.get("deliver")
    if fr is not None:                              # a zone freight rate was priced: the amount, as an estimate
        lines.append(f"Freight to {where or 'your pincode'}: ₹{fr:,.0f} extra (estimate, confirmed at dispatch)")
    elif where:
        lines.append(f"Delivery to {where}: ex-works, freight at actuals")
    asks = []
    if order.get("needed_in_days"):
        asks.append(f"Needed in {order['needed_in_days']} days")
    if order.get("sample"):
        asks.append(f"{order['sample']} sample requested")
    if asks:
        lines.append(" · ".join(asks))
    t = []
    if terms.get("gst_pct") is not None:
        t.append(f"GST {terms['gst_pct']:g}% extra")
    fb = str(terms.get("freight_basis") or "")
    if fr is None and not where:                    # as before: one word on freight when nothing was asked
        t.append("ex-works" if not fb or fb.lower().startswith("ex-works") else "freight included")
    if terms.get("payment"):
        t.append(str(terms["payment"]).split(",")[0].strip())
    if terms.get("lead_days"):
        t.append(f"{int(terms['lead_days'])} working days")
    if terms.get("validity_days"):
        t.append(f"valid {int(terms['validity_days'])} days")
    lines.append(" · ".join(t))
    return "\n".join(lines)


# ---------------------------------------------------------------- store (maker_jobs table, db.py migration 3)

def _row(r):
    if not r:
        return None
    d = dict(r)
    d["data"] = d["data"] if isinstance(d["data"], dict) else json.loads(d["data"] or "{}")
    return d


def _get(mid, jid):
    r = _row(db.q("select * from maker_jobs where id=? and maker_id=?", (jid, mid), one=True))
    if not r:
        raise JobError(404, "Job not found")
    return r


def job_out(r, full=True):
    d = r["data"]
    snap = d.get("snapshot") or {}
    first = (adjusted_breaks(snap, d.get("adjust_pct") or 0) or [{}])[0]
    out = {"id": r["id"], "name": r["name"], "created": r["created"], "updated": r["updated"],
           "summary": summary(snap), "price_per_box": first.get("per_box"), "qty": first.get("qty"),
           "adjust_pct": d.get("adjust_pct") or 0, "shared": bool(r.get("share_token")),
           "sent_to_snaplogo": d.get("brief_id"), "customer_phone": d.get("customer_phone") or ""}
    if full:
        out.update(form=d.get("form") or {}, result=snap, lead_text=d.get("lead_text") or "",
                   share_url=f"/q/{r['share_token']}" if r.get("share_token") else None,
                   share_expires=r.get("share_expires"))
    return out


def _default_name(snap):
    sp = snap.get("spec") or {}
    q = sp.get("quantity") or (snap.get("breaks") or [{}])[0].get("qty")
    return _text(f"{box_name(snap).split(' (')[0]} {_mm(sp.get('inner_dims') or [])}" + (f" · {q:,} pcs" if q else ""),
                 80)


def create(mid, body):
    body = body or {}
    form = clean_form(body.get("form") or {})
    snap = snapshot(body.get("result"))
    data = {"form": form, "snapshot": snap, "adjust_pct": clean_adjust(body.get("adjust_pct")),
            "lead_text": str(body.get("lead_text") or "")[:MAX_LEAD], "quoted_at": db.now()}
    if body.get("customer_phone"):
        data["customer_phone"] = clean_phone(body["customer_phone"])
    name = _text(body.get("name"), 80) or _default_name(snap)
    t = db.now()
    jid = db._insert_new("JOB", lambda nid: db.ex(
        "insert into maker_jobs (id, maker_id, name, data, created, updated) values (?,?,?,?,?,?)",
        (nid, mid, name, json.dumps(data), t, t)))
    return job_out(_get(mid, jid))


def update(mid, jid, body):
    r = _get(mid, jid)
    d, body = r["data"], body or {}
    if "form" in body:
        d["form"] = clean_form(body["form"])
    if "result" in body:
        d["snapshot"], d["quoted_at"] = snapshot(body["result"]), db.now()
    if "adjust_pct" in body:
        d["adjust_pct"] = clean_adjust(body["adjust_pct"])
    if "lead_text" in body:
        d["lead_text"] = str(body["lead_text"] or "")[:MAX_LEAD]
    if "customer_phone" in body:
        d["customer_phone"] = clean_phone(body["customer_phone"])
    name = _text(body["name"], 80) if body.get("name") else r["name"]
    db.ex("update maker_jobs set name=?, data=?, updated=? where id=?", (name, json.dumps(d), db.now(), jid))
    return job_out(_get(mid, jid))


def listing(mid):
    rows = db.q("select * from maker_jobs where maker_id=? order by created desc, rowid desc limit ?", (mid, MAX_JOBS))
    return {"jobs": [job_out(_row(r), full=False) for r in rows]}


def get(mid, jid):
    return job_out(_get(mid, jid))


def delete(mid, jid):
    _get(mid, jid)
    db.ex("delete from maker_jobs where id=? and maker_id=?", (jid, mid))
    return {"ok": True, "deleted": jid}


def share(mid, jid):
    """A share link for this job: an unguessable token (128 bits), kept across re-shares; each share renews the
    30-day window. Deleting the job revokes it."""
    r = _get(mid, jid)
    if not (r["data"].get("snapshot") or {}).get("breaks"):
        raise JobError(400, "Price the job before sharing it")
    token = r.get("share_token") or secrets.token_urlsafe(16)
    exp = db.now() + SHARE_DAYS * 86400
    db.ex("update maker_jobs set share_token=?, share_expires=? where id=?", (token, exp, jid))
    return {"url": f"/q/{token}", "expires": exp}


def to_snaplogo(mid, jid, maker_name=None):
    """Hand this lead to Snaplogo's inbox as a brief (source factory_lead). Only on the factory's tap; a second tap
    returns the same brief. Kept out of the funnel (internal) since it is not a brand visit."""
    r = _get(mid, jid)
    d = r["data"]
    if d.get("brief_id") and db.brief_get(d["brief_id"]):
        return {"brief_id": d["brief_id"], "already": True}
    b = {"fields": {}, "assets": {}, "version": 0, "source": "factory_lead",
         "factory_lead": {"maker_id": mid, "maker_name": maker_name, "job_id": jid, "job_name": r["name"],
                          "lead_text": d.get("lead_text") or "", "summary": summary(d.get("snapshot") or {})}}
    fields = {k: v for k, v in (d.get("form") or {}).items() if k in spec.FIELDS and v not in (None, "", [])
              and not (k == "strength" and v == "custom_job")}          # a grade typed for one job exists only at that factory (the summary says "Custom grade")
    spec.set_fields(b, fields, "user")
    t = db.now()
    bid = db.brief_insert(b, "submitted", None, sent_at=t, internal=1, first_action_at=t)
    d["brief_id"] = bid
    db.ex("update maker_jobs set data=? where id=?", (json.dumps(d), jid))
    return {"brief_id": bid, "already": False}


# ---------------------------------------------------------------- public share page (/q/<token>)

def public_view(token):
    """What the share page may show, or None. A whitelist: no rates, cost split, factor or lead text."""
    if not re.fullmatch(TOKEN_RX, str(token or "")):
        return None
    r = _row(db.q("select * from maker_jobs where share_token=?", (token,), one=True))
    if not r:
        return None
    mk = db.maker_get(r["maker_id"])
    if not mk:
        return None
    d = r["data"]
    snap = d.get("snapshot") or {}
    prof = mk["data"].get("profile") or {}
    terms = snap.get("terms") or {}
    quoted = d.get("quoted_at") or r["created"]
    sp, g = snap.get("spec") or {}, snap.get("geometry") or {}
    return {"expired": bool(r.get("share_expires")) and r["share_expires"] < db.now(),
            "maker": prof.get("name") or (snap.get("maker") or {}).get("name") or "Factory",
            "city": prof.get("city") or (snap.get("maker") or {}).get("city"),
            "phone": prof.get("phone"), "name": r["name"], "box": box_name(snap),
            "inner": _mm(sp.get("inner_dims") or g.get("inner_mm") or []), "outer": _mm(g.get("outer_mm") or []),
            "outer_mm": g.get("outer_mm"), "board": board_text(snap), "print": print_text(snap),
            "finish": finish_text(snap), "breaks": adjusted_breaks(snap, d.get("adjust_pct") or 0),
            "tooling": tooling_text(snap), "terms": terms, "quoted_at": quoted,
            "valid_until": quoted + int(terms.get("validity_days") or 15) * 86400,
            "blank_mm": g.get("blank_mm"), "segments": g.get("segments") or [],
            "colour": "golden" if sp.get("kraft_shade") == "golden" and sp.get("board_colour") != "white" else
                      sp.get("board_colour") or ("white" if sp.get("material") == "carton" else "kraft")}


def _date(ts):
    import time
    return time.strftime("%-d %b %Y", time.localtime(ts))


def _dieline_svg(v):
    segs, blank = v.get("segments") or [], v.get("blank_mm") or []
    if not segs:
        return ""
    xs = [c for s in segs for c in (s[0], s[2])]
    ys = [c for s in segs for c in (s[1], s[3])]
    x0, y0 = min(xs), min(ys)
    w, h = max(max(xs) - x0, 1), max(max(ys) - y0, 1)
    pad = max(w, h) * 0.02
    style = {"cut": "", "crease": ' stroke-dasharray="6 4" class="cr"', "perf": ' stroke-dasharray="2 3" class="cr"'}
    lines = "".join(f'<line x1="{s[0]:g}" y1="{s[1]:g}" x2="{s[2]:g}" y2="{s[3]:g}"{style.get(s[4], "")}/>'
                    for s in segs)
    return (f'<svg class="dl" viewBox="{x0 - pad:g} {y0 - pad:g} {w + 2 * pad:g} {h + 2 * pad:g}" role="img" '
            f'aria-label="Flat layout (dieline)"><g fill="none" stroke="currentColor" stroke-width="1.2" '
            f'vector-effect="non-scaling-stroke" stroke-linecap="round">{lines}</g></svg>')


def _box_svg(v):
    """An isometric sketch of the box at its outside proportions."""
    try:
        L, W, H = (float(x) for x in v.get("outer_mm") or [])
    except (TypeError, ValueError):
        return ""
    s = 150.0 / max(L, W, H)
    L, W, H = L * s, W * s, H * s
    c, k = 0.866, 0.5
    top = [(0, 0), (L * c, L * k), (L * c - W * c, L * k + W * k), (-W * c, W * k)]
    ox = W * c + 10
    pt = lambda p, dy=0: f"{p[0] + ox:.1f},{p[1] + dy + 10:.1f}"
    a, b, cc, d = top
    left = [d, cc, (cc[0], cc[1] + H), (d[0], d[1] + H)]
    right = [cc, b, (b[0], b[1] + H), (cc[0], cc[1] + H)]
    poly = lambda ps, cls: f'<polygon class="{cls}" points="{" ".join(pt(p) for p in ps)}"/>'
    wv, hv = L * c + W * c + 20, L * k + W * k + H + 20
    fill = "white" if v.get("colour") == "white" else "kraft"
    return (f'<svg class="iso {fill}" viewBox="0 0 {wv:.0f} {hv:.0f}" role="img" aria-label="Box shape">'
            f'{poly(top, "t")}{poly(left, "l")}{poly(right, "r")}</svg>')


def share_page(token):
    """(status, html bytes) for GET /q/<token>."""
    v = public_view(token)
    e = html.escape
    head = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta name="robots" content="noindex, nofollow"><link rel="stylesheet" href="/q/q.css">')
    if not v:
        return 404, (head + "<title>Quote not found</title></head><body><main class=\"q gone\"><h1>Quote not found"
                     "</h1><p>This link is not valid any more. Ask the factory for a fresh quote.</p></main></body>"
                     "</html>").encode()
    if v["expired"]:
        return 410, (head + f"<title>Quote expired · {e(v['maker'])}</title></head><body><main class=\"q gone\">"
                     f"<h1>This quote link has expired</h1><p>Ask {e(v['maker'])} for a fresh quote.</p></main>"
                     "</body></html>").encode()
    t = v["terms"]
    rows = "".join(f"<tr><td>{b['qty']:,} pcs</td><td class=\"n\"><b>{_rs(b['per_box'])}</b></td>"
                   f"<td class=\"n\">₹{b['order_value']:,}</td></tr>" for b in v["breaks"])
    spec_rows = [("Inside size", v["inner"]), ("Outside size", v["outer"]),
                 ("Board", v["board"]), ("Print", v["print"]), ("Finish and extras", v["finish"])]
    dl = "".join(f"<dt>{e(k)}</dt><dd>{e(x)}</dd>" for k, x in spec_rows if x)
    terms = [("GST", f"{t['gst_pct']:g}% extra" if t.get("gst_pct") is not None else ""),
             ("One-time", re.sub(r" one-time$", "", v["tooling"])), ("Lead time", f"{int(t['lead_days'])} working days after artwork approval"
                                         if t.get("lead_days") else ""),
             ("Payment", t.get("payment") or ""), ("Delivery", t.get("freight_basis") or ""),
             ("Valid till", _date(v["valid_until"]))]
    tl = "".join(f"<dt>{e(k)}</dt><dd>{e(str(x))}</dd>" for k, x in terms if x)
    who = e(v["city"]) if v.get("city") else ""
    contact = f'<a class="ph" href="tel:{e(re.sub(r"[^0-9+]", "", v["phone"]))}">{e(v["phone"])}</a>' \
        if v.get("phone") else ""
    art = _box_svg(v) + _dieline_svg(v)
    body = f"""<title>Quote · {e(v['maker'])}</title></head><body>
<main class="q">
  <header class="qh"><div><p class="eyebrow">Quotation</p><h1>{e(v['maker'])}</h1>
    <p class="sub">{' · '.join(x for x in (who, contact) if x)}</p></div>
    <div class="qmeta"><span>Quoted {_date(v['quoted_at'])}</span><span>Valid till {_date(v['valid_until'])}</span>
    <button class="pr" type="button" id="printBtn">Save as PDF</button></div></header>
  <section class="card"><h2>{e(v['box'])}</h2><dl class="kv">{dl}</dl>
    {f'<div class="art">{art}</div>' if art else ''}</section>
  <section class="card"><h2>Price</h2>
    <table class="br"><thead><tr><th>Quantity</th><th class="n">Per box</th><th class="n">Order value</th></tr></thead>
    <tbody>{rows}</tbody></table><p class="note">Prices before GST.</p></section>
  <section class="card"><h2>Terms</h2><dl class="kv">{tl}</dl></section>
</main><script src="/q/q.js" defer></script></body></html>"""
    return 200, (head + body).encode()

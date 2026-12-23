"""Funnel instrumentation: the request context, visitors, events and the server's own events.

- Request context (thread-local, one per HTTP request): visitor, session, internal flag, hashed IP, device class,
  brief in the path, and what the request spent on the AI. server.Handler opens and closes it.
- Visitor id: the X-Anon-Id header (Phase 2 tracker), else the qs_vid cookie set by /b/<slug>.
  Session id: X-Session-Id, else the brief's session.
- POST /api/events (ingest): a batch from the browser. Names are checked against CLIENT_EVENTS; names the server
  logs itself (SERVER_EVENTS) are refused from the browser so the funnel can't be faked. Duplicate ids are ignored.
- No raw IPs are stored; the AI cap uses a salted hash only when no visitor id is known.

Never imports server.py.
"""
import hashlib
import json
import os
import re
import threading
import time
import uuid
from urllib.parse import parse_qs, urlparse

import db

ID_RX = re.compile(r"[A-Za-z0-9_.:-]{6,64}")
SLUG_RX = re.compile(r"/b/([a-z0-9][a-z0-9-]{0,39})/?$")
MAX_EVENTS = 100
MAX_PROPS = 2048
ATTR_KEYS = ("utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "gclid", "referrer",
             "landing_path", "via")

# what the browser may send (Phase 2 tracker; see README "Events")
CLIENT_EVENTS = {
    "session_start", "step_view", "step_complete", "path_switch", "choice", "ask_sent", "ask_done", "ask_suggestion_tap",
    "ask_undo", "photo_upload", "logo_upload", "price_shown", "cant_make", "view", "factory_switch", "error",
    "idle", "active", "page_hidden", "send_click", "contact_shown", "whatsapp_open",
    "maker_contact",                       # /find/: a brand went to a box maker (WhatsApp, call or website)
    "find_visit", "find_click", "find_shown",     # /find/: arrivals, taps, suppliers listed (find_report.py)
    "find_time",                           # /find/: how long the page was on screen
}
# what only the server logs
SERVER_EVENTS = {"link_open", "brief_created", "ask", "photo_read", "quote_sent", "contact_submitted",
                 "ai_capped", "server_error"}

_local = threading.local()


# ---------------------------------------------------------------- request context

def ua_class(ua):
    u = (ua or "").lower()
    if not u or re.search(r"bot|crawl|spider|slurp|preview|curl|wget|python|uptime|monitor|headless", u):
        return "bot"
    if re.search(r"ipad|tablet", u):
        return "tablet"
    if re.search(r"mobi|android|iphone", u):
        return "mobile"
    return "desktop"


def ip_hash(ip):
    salt = os.environ.get("ADMIN_KEY") or "qs"
    return "ip:" + hashlib.sha256((salt + "|" + (ip or "")).encode()).hexdigest()[:16] if ip else None


def _clean_id(v):
    v = str(v or "").strip()
    return v if ID_RX.fullmatch(v) else None


def _cookie(header, name):
    for part in (header or "").split(";"):
        k, _, v = part.strip().partition("=")
        if k == name:
            return v
    return None


def begin(headers, path_qs, client_ip=None, admin=False):
    """Open the context for one request. headers: a mapping with .get()."""
    url = urlparse(path_qs)
    query = {k: v[0] for k, v in parse_qs(url.query).items()}
    ref = headers.get("Referer") or ""
    ref_q = {k: v[0] for k, v in parse_qs(urlparse(ref).query).items()} if ref else {}
    fwd = (headers.get("X-Forwarded-For") or "").split(",")[0].strip()
    m = re.match(r"/api/briefs/([\w-]+)", url.path)
    ctx = {
        "visitor_id": _clean_id(headers.get("X-Anon-Id")) or _clean_id(_cookie(headers.get("Cookie"), "qs_vid")),
        "session_id": _clean_id(headers.get("X-Session-Id")),
        "internal": headers.get("X-Internal") == "1" or query.get("internal") == "1" or ref_q.get("internal") == "1",
        "ip": ip_hash(fwd or client_ip),
        "ua_class": ua_class(headers.get("User-Agent")),
        "referer": ref, "referer_query": ref_q, "query": query, "path": url.path,
        "brief_id": m.group(1) if m else None,
        "admin": admin, "t0": time.time(), "llm": [], "capped": None,
    }
    _local.ctx = ctx
    return ctx


def end():
    _local.ctx = None


def ctx():
    return getattr(_local, "ctx", None) or {}


def note_llm(model, ms, inr, photo):
    c = ctx()
    if c:
        c["llm"].append({"model": model, "ms": ms, "inr": inr, "photo": photo})


def request_usage():
    """What this request spent: wall time so far (ms), AI cost (Rs) and the last model used."""
    c = ctx()
    if not c:
        return {}
    calls = c.get("llm") or []
    return {"ms": int((time.time() - c["t0"]) * 1000),
            "inr": round(sum(x.get("inr") or 0 for x in calls), 4) if calls else None,
            "model": calls[-1]["model"] if calls else None}


def link_slug():
    """The /b/<slug> link this request came from (its Referer), if any."""
    m = SLUG_RX.search(urlparse(ctx().get("referer") or "").path)
    return m.group(1) if m else None


# ---------------------------------------------------------------- visitors

def _attr(d):
    out = {}
    for k in ATTR_KEYS:
        v = d.get(k)
        if k == "referrer" and not v:
            v = d.get("ref")
        if k == "landing_path" and not v:
            v = d.get("landing")
        if v not in (None, ""):
            out[k] = str(v)[:300]
    return out


def visitor_touch(vid, attrs=None, internal=False, ua=None):
    """Create the visitor on first sight with its first-touch attribution; later touches fill only what is empty
    and move last_seen. internal is sticky."""
    if not _clean_id(vid):
        return
    a = _attr(attrs or {})
    t = db.now()
    with db._lock:
        cur = db.rows("select * from visitors where id=?", (vid,))
        if not cur:
            db.ex("insert or ignore into visitors (id, ua_class, first_seen, last_seen, internal, "
                  + ", ".join(ATTR_KEYS) + ") values (?,?,?,?,?," + ",".join("?" * len(ATTR_KEYS)) + ")",
                  (vid, ua, t, t, 1 if internal else 0, *[a.get(k) for k in ATTR_KEYS]))
            return
        cur = cur[0]
        sets = {k: v for k, v in a.items() if not cur.get(k)}
        sets["last_seen"] = t
        if internal and not cur.get("internal"):
            sets["internal"] = 1
        if ua and not cur.get("ua_class"):
            sets["ua_class"] = ua
        db.ex("update visitors set " + ", ".join(f"{k}=?" for k in sets) + " where id=?", (*sets.values(), vid))


def visitor_internal(vid):
    if not vid:
        return False
    r = db.rows("select internal from visitors where id=?", (vid,))
    return bool(r and r[0]["internal"])


def new_visitor_id():
    return "v-" + uuid.uuid4().hex[:20]


# ---------------------------------------------------------------- events

def _props(p):
    if not isinstance(p, dict):
        return "{}"
    s = json.dumps(p, ensure_ascii=False, default=str)
    return s if len(s) <= MAX_PROPS else json.dumps({"_truncated": True, "_bytes": len(s)})


def _brief_ids(bid):
    """(visitor_id, session_id, internal) stored on a brief."""
    if not bid:
        return None, None, False
    r = db.rows("select visitor_id, session_id, session, internal from briefs where id=?", (bid,))
    if not r:
        return None, None, False
    r = r[0]
    return r["visitor_id"], r["session_id"] or (r["session"] or None), bool(r["internal"])


def log(name, brief_id=None, props=None, step=None, path=None):
    """A server-side event, stamped with the request's visitor and session (or the brief's)."""
    try:
        c = ctx()
        bid = brief_id or c.get("brief_id")
        bv, bs, binternal = _brief_ids(bid)
        vid = c.get("visitor_id") or bv
        internal = bool(c.get("internal") or binternal or visitor_internal(vid))
        db.ex("insert or ignore into events (id, visitor_id, session_id, brief_id, name, step, path, props, ts, "
              "received, source, internal) values (?,?,?,?,?,?,?,?,?,?,?,?)",
              ("s-" + uuid.uuid4().hex, vid, c.get("session_id") or bs, bid, name, step, path, _props(props or {}),
               round(time.time(), 3), db.now(), "server", 1 if internal else 0))
    except Exception:                                  # tracking never breaks a request
        pass


def _ts(v, now):
    try:
        t = float(v)
    except (TypeError, ValueError):
        return now
    if t > 1e11:                                      # Date.now() milliseconds
        t /= 1000
    return round(t, 3) if abs(t - now) < 86400 else now


def ingest(body):
    """POST /api/events. Returns (accepted, dropped). Raises ValueError on a malformed batch."""
    if not isinstance(body, dict) or not isinstance(body.get("events"), list):
        raise ValueError("events must be a list")
    c = ctx()
    vid = _clean_id(body.get("anon_id")) or c.get("visitor_id")
    sid = _clean_id(body.get("session_id")) or c.get("session_id")
    internal = bool(body.get("internal") is True or c.get("internal") or visitor_internal(vid))
    evs = body["events"]
    dropped = max(0, len(evs) - MAX_EVENTS)
    attrs = dict(body.get("attribution") or {}) if isinstance(body.get("attribution"), dict) else {}
    now = time.time()
    rows, steps = [], []
    for e in evs[:MAX_EVENTS]:
        name = e.get("name") if isinstance(e, dict) else None
        eid = _clean_id(e.get("event_id") or e.get("id")) if isinstance(e, dict) else None
        if name not in CLIENT_EVENTS or not eid:
            dropped += 1
            continue
        props = e.get("props") if isinstance(e.get("props"), dict) else {}
        if str(e.get("path") or "") == "find":        # the marketplace: no bots, and the device as we see it
            if c.get("ua_class") == "bot" and name.startswith("find_"):
                dropped += 1
                continue
            if name == "find_visit":
                props = {**props, "device": c.get("ua_class")}
        if name == "session_start":
            attrs = {**props, **attrs}
        bid = str(e.get("brief_id") or "")[:40] or None
        step = str(e.get("step") or "")[:20] or None
        path = str(e.get("path") or "")[:20] or None
        rows.append(("c-" + eid, vid, sid, bid, name, step, path, _props(props), _ts(e.get("ts"), now), db.now(),
                     "client", 1 if internal else 0))
        if bid and name == "step_view" and step:
            steps.append((bid, step))
    if vid and not all(r[6] == "find" for r in rows):   # marketplace visitors are not the box studio's
        visitor_touch(vid, attrs, internal, c.get("ua_class"))
    with db._lock, db._conn() as conn:
        before = conn.total_changes
        conn.executemany("insert or ignore into events (id, visitor_id, session_id, brief_id, name, step, path, "
                         "props, ts, received, source, internal) values (?,?,?,?,?,?,?,?,?,?,?,?)", rows)
        accepted = conn.total_changes - before
    dropped += len(rows) - accepted                   # duplicates (retries) are ignored
    for bid, step in steps:
        db.brief_touch(bid, step, action=False)
        _link_brief(bid, vid, sid)
    return accepted, dropped


def _link_brief(bid, vid, sid):
    r = db.rows("select visitor_id, session_id from briefs where id=?", (bid,))
    if r:
        db.brief_cols(bid, **{k: v for k, v in (("visitor_id", vid), ("session_id", sid)) if v and not r[0][k]})


# ---------------------------------------------------------------- server hooks

def on_ask(aid, brief_id, level, engine, model, outcome, unmet_kind, tag, images, result, ms, inr):
    """Called by db.ask_add: an `ask` event, and a `photo_read` event when the ask carried photos."""
    c = ctx()
    props = {"ask_id": aid, "level": level, "engine": engine, "model": model, "outcome": outcome,
             "unmet_kind": unmet_kind, "tag": tag, "ms": ms, "inr": inr, "photos": len(images or []),
             "capped": c.get("capped")}
    log("ask", brief_id, props, step=level)
    if images:
        v = (result or {}).get("vision") or {}
        kinds = [i.get("kind") for i in v.get("images") or [] if isinstance(i, dict)]
        log("photo_read", brief_id, {"ask_id": aid, "ok": bool(v.get("ok")), "why": v.get("why"),
                                     "kind": kinds[0] if kinds else None, "kinds": kinds,
                                     "ms": v.get("ms"), "inr": (v.get("usage") or {}).get("inr"),
                                     "outcome": outcome, "capped": c.get("capped")}, step=level)

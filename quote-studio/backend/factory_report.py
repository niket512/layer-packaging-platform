"""GET /api/admin/makers/<id>/tracking: one factory's brand traffic, for the admin page /admin/factory/?id=<id>.

What it answers, for the factory's box studio (its link /b/<slug>, the website's /lp/studio/<slug> frame, and the demo
picker when that factory was chosen):
- how often each link was opened (by `via`, utm source and campaign, and the site it came from), unique visitors;
- the funnel: visits, sessions that did something, reached Review, sent a quote request, left a phone, WhatsApp;
- the details brands entered (each brief: product, box, size, quantity, print, delivery, contact) and which values
  they picked most;
- journeys: each session as a timeline, from opening the link to leaving the page.

Query string: days (7, 30, 90; 0 = everything; default 30), internal=1 to include our own testing.
Reads only; never imports server.py. Admin only (every /api/admin/ route needs the key).
"""
import json
import time
from collections import Counter, defaultdict
from urllib.parse import urlparse

import db
import spec

STEP = {"L1": "Made of", "L2": "Box type & design", "L3": "Material & size", "L4": "Look & order", "P": "Your box",
        "review": "Review"}
STEP_ORDER = ["L1", "P", "L2", "L4", "L3", "review"]
# fields worth listing as "details entered", in this order
DETAIL_KEYS = ["product_name", "category", "usage", "material", "family", "style", "design", "inner_dims",
               "product_dims", "items_per_box", "weight_band", "ply", "flute", "carton_board", "board_colour",
               "print_look", "print_colours", "print_sides", "finish", "extras", "insert", "quantity",
               "needed_in_days", "city", "pincode", "sample", "artwork", "notes"]
NUMERIC = {"quantity", "items_per_box", "ply", "print_colours", "carton_gsm", "needed_in_days", "greyboard_mm",
           "outer_shipper"}
OURS = ("preset", "suggested")             # our own assumptions, not the brand's
MAX_JOURNEYS = 60
MAX_BRIEFS = 200


def _j(s):
    try:
        v = json.loads(s or "{}")
        return v if isinstance(v, dict) else {}
    except ValueError:
        return {}


def _host(url):
    try:
        h = urlparse(url or "").hostname or ""
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def _link_label(via, slug):
    v = (via or "").strip()
    if not v or v == f"b/{slug}":
        return f"Studio link /b/{slug}"
    if v.startswith("lp/studio"):
        return f"Website snaplogo.in/{v}"
    return f"Shared link (via {v})"


def _val(key, value):
    if key in ("pincode", "artwork") and value not in (None, ""):
        return str(value) if key == "pincode" else "Added"
    try:
        return spec.describe(key, value)
    except Exception:                              # an old or odd value never breaks the report
        return str(value)


def _short(v, n=60):
    s = "" if v is None else str(v)
    try:
        x = json.loads(s)
        if isinstance(x, list) and all(isinstance(i, (int, float)) for i in x):
            s = " × ".join(f"{i:g}" for i in x)
    except (ValueError, TypeError):
        pass
    return s if len(s) <= n else s[:n - 1] + "…"


def _inr(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return f"₹{x:,.2f}" if x < 100 else f"₹{x:,.0f}"


# how the brand reached a step (step_view's `via`, web/brand/brand.js): "back button" separates a brand pressing Back
# from the page moving on its own (QA 10 Dec: an Instagram visit read as the studio jumping back to Made of)
VIA = {"back_button": "back button", "stepper": "tapped the stepper", "next_button": "Continue",
       "phone_next": "Next on the phone bar", "review_button": "Review and send", "chat_jump": "after a chat message",
       "describe": "after describing the box", "review_value": "from Review", "back_to_review": "Back to review",
       "scroll": "scrolled to it", "section": "opened the section", "new_box": "new box", "asked_chip": "a chat suggestion",
       "load": "page load", "deeplink": "link"}


def _describe_event(e, asks):
    """One timeline line for an event, or None to leave it out."""
    p, n = e["props"], e["name"]
    step = STEP.get(e.get("step") or "", e.get("step") or "")
    if n == "link_open":
        src = p.get("utm_source") or _host(p.get("referrer")) or None
        return ("open", f"Opened {_link_label(p.get('via'), p.get('slug'))}" + (f" · from {src}" if src else ""))
    if n == "session_start":
        bits = ["returning visitor" if p.get("returning") else None, "inside the website" if p.get("framed") else None]
        bits = [b for b in bits if b]
        return ("start", "Studio loaded" + (f" ({', '.join(bits)})" if bits else ""))
    if n == "step_view":
        how = VIA.get(p.get("via") or "")
        return ("step", f"Viewed {step or 'a step'}" + (f" ({how})" if how else ""))
    if n == "choice":
        f = p.get("field") or ""
        label = spec.FIELDS.get(f, f.replace("_", " ").capitalize())
        val = p.get("value")
        try:                                      # the tracker sends lists as JSON and numbers as they were
            if isinstance(val, str) and val[:1] in "[{":
                val2 = json.loads(val)
            elif isinstance(val, str) and f in NUMERIC and val.replace(".", "", 1).isdigit():
                val2 = float(val) if "." in val else int(val)
            else:
                val2 = val
            shown = _val(f, val2)
        except (ValueError, TypeError):
            shown = _short(val)
        how = {"chat": " (typed in chat)", "photo": " (from a photo)", "recommended_accepted": " (our pick)",
               "undo": " (undo)"}.get(p.get("source"), "")
        if val is None:
            return ("choice", f"Cleared {label}{how}")
        return ("choice", f"Set {label}: {_short(shown)}{how}")
    if n == "ask":
        a = asks.get(p.get("ask_id")) or {}
        text = (a.get("text") or "").strip()
        out = {"applied": "applied", "suggested": "offered options", "unmet": "can't make it", "note": "kept as a note",
               "answered": "answered", "found_but_missed": "option was on screen", "unclear": "not understood"}.get(p.get("outcome"), p.get("outcome") or "")
        photos = f" + {p['photos']} photo{'s' if p['photos'] != 1 else ''}" if p.get("photos") else ""
        return ("chat", (f"Typed in chat: “{_short(text, 120)}”" if text else "Sent a chat message")
                + photos + (f" → {out}" if out else ""))
    if n == "photo_upload":
        what = (f"a {p['secs']} s video" if isinstance(p.get("secs"), int) and p["secs"] > 0 else "a video") \
            if p.get("video") else "a photo"
        return ("chat", f"Uploaded {what}" + (" (could not be read)" if p.get("ok") is False else ""))
    if n == "photo_read":
        return ("chat", f"Photo read as: {p.get('kind') or 'nothing useful'}") if p.get("ok") else None
    if n == "logo_upload":
        return ("choice", "Uploaded their logo")
    if n == "path_switch":
        return ("step", "Switched to " + ("“what I pack” (product) path" if p.get("to") == "product" else "box-type path"))
    if n == "cant_make":
        r = p.get("reasons") or []
        return ("warn", "Saw “factory can't make this”" + (f": {_short('; '.join(map(str, r)), 100)}" if r else ""))
    if n == "price_shown":
        if p.get("kind") == "range" and p.get("low") != p.get("high"):
            return ("price", f"Saw price {_inr(p.get('low'))} – {_inr(p.get('high'))} a box")
        q = p.get("qty")
        return ("price", f"Saw price {_inr(p.get('unit'))} a box" + (f" × {int(q):,} = {_inr(p.get('total'))}" if q else ""))
    if n == "view":
        if p.get("design_drawer"):
            return ("view", f"Opened design details ({p['design_drawer']})")
        if p.get("breakdown_open"):
            return ("view", "Opened the price breakdown")
        if p.get("tab") and p["tab"] != "preview":
            return ("view", f"Opened the {p['tab']} tab")
        if p.get("factory_info"):
            return ("view", "Opened the factory details (rating, GSTIN)")
        if p.get("new_box"):
            return ("start", "Started a new box")
        return None
    if n == "factory_switch":
        return ("step", f"Switched factory ({p.get('from')} → {p.get('to')})")
    if n == "contact_shown":
        return ("send", "Saw the name & phone form")
    if n == "send_click":
        what = "Get a sample" if p.get("sample") else "Send"
        return ("send", f"Tapped {what}" + (f" (blocked: {p['blocked']})" if p.get("blocked") else ""))
    if n == "contact_submitted":
        return ("send", "Shared name & phone")
    if n == "quote_sent":
        q = p.get("qty")
        return ("done", "Sent the quote request" + (f": {int(q):,} boxes at {_inr(p.get('landed') or p.get('unit'))} a box" if q else ""))
    if n == "sample_request":
        return ("done", "Asked for a sample" + (f" ({_inr(p.get('inr'))})" if p.get("inr") else ""))
    if n == "whatsapp_open":
        return ("done", "Opened WhatsApp to the factory")
    if n == "page_hidden":
        last = STEP.get(p.get("last_step") or "", p.get("last_step") or "")
        secs = round((p.get("active_ms") or 0) / 1000)
        return ("leave", "Left the page" + (f" on {last}" if last else "") + (f" · {secs // 60}m {secs % 60}s active" if secs else ""))
    if n == "error" or n == "server_error":
        return ("warn", f"Hit an error: {_short(p.get('message') or p.get('endpoint') or p.get('status'), 80)}")
    return None                                       # idle, active, step_complete, ask_sent/ask_done (the ask covers it)


def _window(query):
    try:
        days = int(query.get("days") or 30)
    except ValueError:
        raise ValueError("days must be a whole number")
    days = max(0, min(days, 3650))
    since = time.time() - days * 86400 if days else 0
    return days, since, query.get("internal") == "1"


def report(maker_id, query):
    m = db.maker_get(maker_id)
    if not m:
        raise LookupError("No such factory")
    slug = m.get("slug") or ""
    days, since, internal = _window(query)
    inc = "" if internal else " and coalesce(internal,0)=0"

    # ---- the factory's briefs and sessions
    briefs = db.rows("select id, status, data, created, updated, visitor_id, session_id, maker_slug, step_reached, "
                     "sent_at, first_action_at, internal from briefs where (json_extract(data,'$.maker_id')=? or "
                     "maker_slug=?) and created>=?" + inc + " order by created desc", (maker_id, slug or "\u0000", since))
    bids = {b["id"] for b in briefs}
    start_rows = db.rows("select session_id from events where name='session_start' and ts>=? and "
                         "json_extract(props,'$.maker')=?" + inc, (since, maker_id))
    sids = {r["session_id"] for r in start_rows if r["session_id"]} | {b["session_id"] for b in briefs if b["session_id"]}

    # ---- every event in those sessions or on those briefs
    evs = []
    if sids or bids:
        sl, bl = sorted(sids) or ["\u0000"], sorted(bids) or ["\u0000"]
        evs = db.rows("select id, visitor_id, session_id, brief_id, name, step, props, ts, source from events where ts>=? "
                      f"and (session_id in ({','.join('?' * len(sl))}) or brief_id in ({','.join('?' * len(bl))}))"
                      + inc + " order by ts", (since, *sl, *bl))
    for e in evs:
        e["props"] = _j(e["props"])
    brief_sess = {b["id"]: b["session_id"] for b in briefs}
    for e in evs:                                     # server events carry the brief; put them in its session
        if not e["session_id"] and e["brief_id"]:
            e["session_id"] = brief_sess.get(e["brief_id"]) or f"brief:{e['brief_id']}"

    # ---- link opens (the page load of /b/<slug>; logged by the server, before any script runs)
    opens = db.rows("select id, visitor_id, props, ts from events where name='link_open' and ts>=? and "
                    "json_extract(props,'$.slug')=?" + inc + " order by ts", (since, slug or "\u0000"))
    for o in opens:
        o["props"] = _j(o["props"])
    bots = sum(1 for o in opens if o["props"].get("ua_class") == "bot")
    opens = [o for o in opens if o["props"].get("ua_class") != "bot"]

    vids = {e["visitor_id"] for e in evs if e["visitor_id"]} | {o["visitor_id"] for o in opens if o["visitor_id"]}
    visitors = {}
    if vids:
        vl = sorted(vids)
        visitors = {v["id"]: v for v in db.rows(f"select * from visitors where id in ({','.join('?' * len(vl))})", vl)}

    # ---- per session (a session from a bot, e.g. a crawler that runs scripts, is left out like its link opens)
    sess = defaultdict(list)
    for e in evs:
        if e["session_id"]:
            sess[e["session_id"]].append(e)
    bot_sessions = [s for s, es in sess.items()
                    if any((visitors.get(e["visitor_id"]) or {}).get("ua_class") == "bot" for e in es if e["visitor_id"])]
    for s in bot_sessions:
        sess.pop(s)
    gone = set(bot_sessions)
    evs = [e for e in evs if e["session_id"] not in gone]
    bot_vis = {v for v, row in visitors.items() if row.get("ua_class") == "bot"}
    briefs = [b for b in briefs if b["visitor_id"] not in bot_vis and b["session_id"] not in gone]
    sent_briefs = {e["brief_id"] for e in evs if e["name"] == "quote_sent"}
    contacts = {}
    if bids:
        bl = sorted(bids)
        for c in db.rows(f"select brief_id, name, phone, created from contacts where brief_id in ({','.join('?' * len(bl))}) "
                         "order by id", bl):
            contacts[c["brief_id"]] = c

    def flags(es):
        names = {e["name"] for e in es}
        steps = {e["step"] for e in es if e["name"] == "step_view" and e["step"]}
        acted = bool(names & {"choice", "ask", "photo_upload", "logo_upload", "path_switch", "send_click"})
        return {"acted": acted, "review": "review" in steps or bool(names & {"contact_shown", "send_click"}),
                "sent": "quote_sent" in names, "contact": "contact_submitted" in names,
                "whatsapp": "whatsapp_open" in names, "sample": "sample_request" in names, "steps": steps}

    sflags = {s: flags(es) for s, es in sess.items()}

    # ---- totals and funnel
    sessions_n = len(sess)
    totals = {
        "link_opens": len(opens), "bot_opens": bots, "bot_sessions": len(bot_sessions),
        "visitors": len({o["visitor_id"] for o in opens if o["visitor_id"]} | {e["visitor_id"] for e in evs if e["visitor_id"]}),
        "sessions": sessions_n,
        "acted": sum(f["acted"] for f in sflags.values()),
        "reached_review": sum(f["review"] for f in sflags.values()),
        "quote_requests": len(sent_briefs),
        "contacts": len(contacts),
        "whatsapp": sum(f["whatsapp"] for f in sflags.values()),
        "samples": sum(f["sample"] for f in sflags.values()),
        "chat_messages": sum(1 for e in evs if e["name"] == "ask"),
        "photos": sum(1 for e in evs if e["name"] == "photo_upload"),
    }
    step_counts = Counter(s for f in sflags.values() for s in f["steps"])
    funnel = [{"label": "Opened a link", "n": len(opens)},
              {"label": "Studio loaded (sessions)", "n": sessions_n},
              {"label": "Did something (picked, typed or uploaded)", "n": totals["acted"]},
              *[{"label": f"Reached {STEP[s]}", "n": step_counts[s], "step": s} for s in STEP_ORDER if step_counts.get(s)],
              {"label": "Sent a quote request", "n": totals["quote_requests"]},
              {"label": "Opened WhatsApp to the factory", "n": totals["whatsapp"]}]

    # ---- links: opens by link, source and campaign, with what those visitors went on to do
    vis_sent = defaultdict(bool)
    for s, es in sess.items():
        if sflags[s]["sent"]:
            for e in es:
                if e["visitor_id"]:
                    vis_sent[e["visitor_id"]] = True
    links = {}
    for o in opens:
        p = o["props"]
        v = visitors.get(o["visitor_id"]) or {}
        first = v.get("first_seen") and abs((v.get("first_seen") or 0) - o["ts"]) < 5     # this open was the first touch
        src = (p.get("utm_source") or _host(p.get("referrer")) or (first and (v.get("utm_source") or _host(v.get("referrer"))))
               or "direct")
        key = (_link_label(p.get("via"), slug), src, p.get("utm_campaign") or "")
        L = links.setdefault(key, {"link": key[0], "source": key[1], "campaign": key[2], "opens": 0, "visitors": set(),
                                   "first": o["ts"], "last": o["ts"]})
        L["opens"] += 1
        L["last"] = o["ts"]
        if o["visitor_id"]:
            L["visitors"].add(o["visitor_id"])
    link_rows = []
    for L in links.values():
        v = L.pop("visitors")
        link_rows.append({**L, "visitors": len(v), "sent": sum(1 for x in v if vis_sent.get(x))})
    link_rows.sort(key=lambda r: -r["opens"])
    picker = sum(1 for s, es in sess.items() if not any(e["name"] == "link_open" for e in es)
                 and any(e["name"] == "session_start" and not e["props"].get("link") for e in es))

    # ---- opens per day (India time) for the chart
    daily = Counter(time.strftime("%Y-%m-%d", time.gmtime(o["ts"] + 19800)) for o in opens)
    sdaily = Counter(time.strftime("%Y-%m-%d", time.gmtime(min(e["ts"] for e in es) + 19800)) for es in sess.values())
    qdaily = Counter(time.strftime("%Y-%m-%d", time.gmtime(e["ts"] + 19800)) for e in evs if e["name"] == "quote_sent")
    span = days or max(1, min(90, int((time.time() - min([o["ts"] for o in opens] + [time.time()])) // 86400) + 1))
    by_day = []
    for i in range(span - 1, -1, -1):
        d = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 19800 - i * 86400))
        by_day.append({"day": d, "opens": daily.get(d, 0), "sessions": sdaily.get(d, 0), "sent": qdaily.get(d, 0)})

    # ---- details entered: each brief the brand touched
    details, picked = [], defaultdict(Counter)
    for b in briefs:
        d = _j(b["data"])
        fields = d.get("fields") or {}
        own = {k: f for k, f in fields.items() if isinstance(f, dict) and f.get("source") not in OURS
               and f.get("value") not in (None, "", [])}
        if not own and not b["first_action_at"] and b["id"] not in sent_briefs:
            continue
        for k, f in own.items():
            if k in DETAIL_KEYS and k not in ("notes", "pincode", "artwork", "product_dims", "inner_dims"):
                picked[k][_short(_val(k, f["value"]), 40)] += 1
        items = [{"key": k, "label": spec.FIELDS.get(k, k), "value": _short(_val(k, own[k]["value"]), 90),
                  "source": own[k].get("source")} for k in DETAIL_KEYS if k in own]
        c = contacts.get(b["id"])
        v = visitors.get(b["visitor_id"]) or {}
        details.append({"id": b["id"], "created": b["created"], "updated": b["updated"],
                        "status": "sent" if b["id"] in sent_briefs or b["sent_at"] else b["status"],
                        "step": STEP.get(b["step_reached"] or "", b["step_reached"] or ""),
                        "via": _link_label((d.get("link") or {}).get("via") or v.get("via"), slug) if (d.get("link") or v.get("via")) else "Demo picker",
                        "device": v.get("ua_class"), "fields": items,
                        "contact": {"name": c["name"], "phone": c["phone"]} if c else None,
                        "unmet": [str(u.get("text") or u.get("tag") or u)[:80] for u in (d.get("unmet") or [])][:5],
                        "session_id": b["session_id"]})
        if len(details) >= MAX_BRIEFS:
            break
    popular = [{"field": k, "label": spec.FIELDS.get(k, k), "values": [{"value": v, "n": n} for v, n in c.most_common(5)],
                "n": sum(c.values())} for k, c in picked.items()]
    popular.sort(key=lambda r: (DETAIL_KEYS.index(r["field"]) if r["field"] in DETAIL_KEYS else 99))

    # ---- journeys: latest sessions first, each a timeline
    ask_ids = [e["props"].get("ask_id") for e in evs if e["name"] == "ask" and e["props"].get("ask_id")]
    asks = {}
    if ask_ids:
        asks = {a["id"]: a for a in db.rows(f"select id, text, outcome from asks where id in ({','.join('?' * len(ask_ids))})",
                                            ask_ids)}
    opens_by_vis = defaultdict(list)
    for o in opens:
        opens_by_vis[o["visitor_id"]].append(o)
    order = sorted(sess, key=lambda s: -max(e["ts"] for e in sess[s]))
    journeys = []
    for s in order[:MAX_JOURNEYS]:
        es = sess[s]
        t0, t1 = min(e["ts"] for e in es), max(e["ts"] for e in es)
        vid = next((e["visitor_id"] for e in es if e["visitor_id"]), None)
        pre = [o for o in opens_by_vis.get(vid, []) if t0 - 120 <= o["ts"] <= t0 + 5]
        lines, last = [], None
        for e in sorted([{**o, "name": "link_open", "step": None} for o in pre[-1:]] + es, key=lambda x: x["ts"]):
            d = _describe_event(e, asks)
            if not d:
                continue
            kind, text = d
            if last and last["text"] == text:
                last["times"] += 1
                continue
            if last and kind == last["kind"] and kind in ("price", "leave"):   # a run of prices (or the two page-hide
                last.update(text=text, ts=e["ts"])                              # signals): keep the latest
                continue
            last = {"ts": e["ts"], "kind": kind, "text": text, "times": 1}
            lines.append(last)
        v = visitors.get(vid) or {}
        f = sflags[s]
        bid = next((e["brief_id"] for e in es if e["brief_id"]), None)
        start = next((e["props"] for e in es if e["name"] == "session_start"), {})
        journeys.append({
            "session": s, "visitor": vid, "brief": bid, "start": t0, "end": t1, "seconds": round(t1 - t0),
            "device": v.get("ua_class") or start.get("ua_class"),
            "source": v.get("utm_source") or _host(v.get("referrer")) or ("direct" if v else None),
            "via": _link_label(v.get("via"), slug) if v.get("via") else ("Demo picker" if not pre else None),
            "returning": bool(start.get("returning")),
            "outcome": "Sent a quote request" if f["sent"] else "Reached Review" if f["review"]
            else "Did something" if f["acted"] else "Looked only",
            "contact": (contacts.get(bid) or {}).get("name") if bid else None,
            "events": len(es), "lines": lines[-120:], "trimmed": max(0, len(lines) - 120)})

    return {"maker": {"id": m["id"], "name": ((m["data"] or {}).get("profile") or {}).get("name") or m["id"],
                      "slug": slug, "brand_link": f"/b/{slug}" if slug else None, "active": bool(m["active"])},
            "window": {"days": days, "since": since, "internal_included": internal},
            "totals": totals, "funnel": funnel, "links": link_rows, "picker_sessions": picker,
            "by_day": by_day, "details": details, "popular": popular, "journeys": journeys,
            "more_journeys": max(0, len(order) - MAX_JOURNEYS)}

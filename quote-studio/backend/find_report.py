"""GET /api/admin/find: the box marketplace (/find/, or /suppliers/ with page=suppliers) for /admin/marketplace/: visits, taps, suppliers listed and
contacted. Built from the events web/find/track.js sends (path "find"). Behind the admin key (server.py).
On /suppliers/ also the questions left unanswered in the WhatsApp panel ("stops").
"stay" is how long each source's visits had the page on screen, for visits since that has been measured.
A link with ?utm_campaign=name is a source of its own ("ig · name"), so one ad can be told from another.
"whatsapp" is who tapped a maker's WhatsApp button and whether WhatsApp opened. Whether they pressed send can't be seen.

A WhatsApp, call or website tap saved before visits were counted (no session) is in the tap and supplier numbers,
not in the visit ones.

Query: days (1 = today, 7, 30; 0 = everything; default 30), internal=1 to include our own testing. Days are India days.
"""
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import db
import designs

IST = timezone(timedelta(hours=5, minutes=30))
MAKERS_FILE = Path(__file__).resolve().parents[1] / "web" / "find" / "makers.json"
NAMES = ("find_visit", "find_click", "find_shown", "maker_contact", "find_time")
# taps that mean someone has begun on a box, not just looked
STARTS = {"ask", "message", "upload", "startFamily", "browse", "design", "product", "need", "skipNeed", "match"}
CLICKS = {
    "message": "Typed a message", "upload": "Sent a file", "startFamily": "Started from a box", "browse": "Browsed suppliers",
    "design": "Picked a design", "need": "Answered a question", "match": "Recommend suppliers", "profile": "Opened a profile",
    "change": "Changed a detail", "download": "Downloaded the dieline", "show": "3D / dieline view", "closed": "Opened or closed the box",
    "toggle": "Finish option", "sizeOf": "Size: box inside / product", "sizeMode": "Size not known", "unit": "Size unit",
    "rail": "Opened the box list", "newBox": "Started a new box", "open": "Switched box", "skipNeed": "Skipped a question",
    "family": "Picked a kind of design", "redesign": "Change design", "closeProfile": "Closed a profile", "useOurs": "Used our pick",
    "dropMethod": "Removed print method", "ownDesign": "Shape not listed: send a file", "allDesigns": "Show more designs", "product": "Picked what goes inside",
    "ask": "Tapped WhatsApp on a supplier", "filter": "Filtered by made of",
    "tab": "Picked a box on the first screen",
    "link": "See the full list", "rigidTab": "Rigid dieline sheet", "pantone": "Pantone colour", "homeCity": "Use Bengaluru",
}
HOW = {"whatsapp": "WhatsApp", "call": "Call", "website": "Website"}
# the WhatsApp panel's questions; "blocked" = tapped Open WhatsApp with some unanswered, "left" = closed it without sending
QUESTIONS = {"made": "Material", "design": "Box type", "size": "Size", "qty": "How many boxes", "print": "Print"}
STOPPED = {"blocked": ("tapped", "Tapped Open WhatsApp"), "left": ("closed", "Closed the WhatsApp panel")}
JOURNEYS = 40
BANDS = (3, 10, 30, 60)                                   # seconds; web/find/track.js tells the time at these marks


def _makers():
    try:
        return {m["id"]: m["name"] for m in json.loads(MAKERS_FILE.read_text())["makers"]}
    except (OSError, ValueError, KeyError):
        return {}


def _design(code):
    d = designs.DESIGNS.get(code)
    return d["name"] if d else code


def _num(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _click(props, makers):
    """What was tapped, in words: the action, and for a few of them which one."""
    act, v = str(props.get("act") or ""), str(props.get("v") or "")
    text = CLICKS.get(act, act or "Tap")
    if props.get("label") and act in ("need", "family", "startFamily", "product", "toggle"):
        v = str(props["label"])[:40]
    elif act == "design" and v:
        v = _design(v)
    elif act in ("profile", "ask") and v.isdigit():
        v = makers.get(int(v), v)
    elif act in ("need", "toggle"):
        v = v.replace("_", " ").replace(":", ": ")
    elif act in ("rail", "match", "open", "closeProfile", "redesign", "message"):
        v = ""
    else:
        v = v.replace("_", " ")
    return f"{text}: {v}" if v else text


def report(query):
    try:
        days = int(query.get("days", 30))
    except (TypeError, ValueError):
        raise ValueError("days is a number")
    if not 0 <= days <= 3650:
        raise ValueError("days is 0 to 3650")
    internal = 1 if query.get("internal") == "1" else 0
    page = "suppliers" if query.get("page") == "suppliers" else "find"       # /suppliers/ is counted apart
    now = time.time()
    since = 0
    if days:                                            # today and the days before it
        start = datetime.fromtimestamp(now, IST).replace(hour=0, minute=0, second=0, microsecond=0)
        since = (start - timedelta(days=days - 1)).timestamp()
    rows = db.rows(f"select visitor_id, session_id, name, props, ts from events where path='find' and name in "
                   f"({','.join('?' * len(NAMES))}) and ts >= ? and (internal=0 or ?=1) order by ts",
                   (*NAMES, since, internal))
    makers = _makers()
    visitors, visits, clicks, sup, daily, looked, sources, devices = set(), {}, {}, {}, {}, {}, {}, {}
    totals = {"clicks": 0, "lists": 0, "shown": 0, "profiles": 0, "whatsapp": 0, "call": 0, "website": 0}
    lists = set()
    stops, opened, reached = {}, set(), set()

    def supplier(mid):
        return sup.setdefault(mid, {"id": mid, "name": makers.get(mid, f"#{mid}"), "shown": 0, "instant": 0, "profile": 0,
                                    "whatsapp": 0, "call": 0, "website": 0, "brands": set()})

    for r in rows:
        try:
            p = json.loads(r["props"] or "{}")
        except ValueError:
            p = {}
        if (p.get("page") or "find") != page:
            continue
        vid, ts, name = r["visitor_id"], r["ts"], r["name"]
        day = datetime.fromtimestamp(ts, IST).strftime("%Y-%m-%d")
        d = daily.setdefault(day, {"day": day, "visitors": set(), "suppliers": set(), "whatsapp": 0})
        key = r["session_id"]
        v = {"visitor": vid, "start": ts, "end": ts, "device": None, "source": None,
             "started": False, "saw": False, "contacted": False, "whatsapp": False, "steps": [], "wa": {},
             "timed": False, "hidden": False, "loads": {}, "touched": False, "scrolled": False}
        if key:                                           # taps from before visits were counted have none
            v = visits.setdefault(key, v)
        v["end"] = ts
        if key and vid:
            visitors.add(vid)
            d["visitors"].add(vid)
        step = None
        if name == "find_time":
            load, secs = str(p.get("load") or ""), _num(p.get("seconds")) or 0
            v["loads"][load] = max(v["loads"].get(load, 0), min(secs, 6 * 3600))
            v["touched"] = v["touched"] or p.get("touched") is True
            v["scrolled"] = v["scrolled"] or p.get("scrolled") is True
        elif name == "find_visit":
            src = str(p.get("source") or p.get("from") or "Direct")
            tag = str(p.get("campaign") or "")[:60]
            v["source"] = v["source"] or (f"{src} · {tag}" if tag else src)
            v["device"] = v["device"] or p.get("device")
            v["timed"] = v["timed"] or bool(p.get("timed"))
            v["hidden"] = v["hidden"] or bool(p.get("hidden"))
            step = "Arrived"
        elif name == "find_click" and str(p.get("act") or "") in STOPPED:     # not counted as a tap
            column, step = STOPPED[str(p["act"])]
            left = [QUESTIONS[k] for k in str(p.get("v") or "").split() if k in QUESTIONS]
            for q in left or ["All answered, not sent"]:
                w = stops.setdefault(q, {"tapped": set(), "closed": set(), "visits": []})
                w[column].add(vid)
                w["visits"].append((vid, v))
            step += f", still needed: {', '.join(left).lower()}" if left else " with everything filled"
        elif name == "find_click":
            totals["clicks"] += 1
            act = str(p.get("act") or "")
            v["started"] = v["started"] or act in STARTS
            step = _click(p, makers)
            c = clicks.setdefault(step, {"what": step, "taps": 0, "visitors": set()})
            c["taps"] += 1
            c["visitors"].add(vid)
            if act == "ask":
                opened.add(vid)
                asked = str(p.get("v") or "")
                if asked.isdigit():
                    v["wa"].setdefault(makers.get(int(asked), f"#{asked}"), {"ts": ts, "opened": False})
            if page == "suppliers" and act in ("ask", "profile"):
                v["saw"] = True                           # from the makers on the home screen, which list nothing
            if act == "profile" and str(p.get("v") or "").isdigit():
                totals["profiles"] += 1
                supplier(int(p["v"]))["profile"] += 1
        elif name == "find_shown":
            ids = [i for i in (p.get("ids") or []) if _num(i) is not None]
            quoting = {i for i in (p.get("quoting") or []) if _num(i) is not None}
            v["started"] = v["saw"] = True
            d["suppliers"].add(key)
            totals["shown"] += len(ids)
            for i in ids:
                s = supplier(i)
                s["shown"] += 1
                s["instant"] += i in quoting
            box = (key, p.get("box_no"))
            if box not in lists:                          # one box, however often its list was redrawn
                lists.add(box)
                totals["lists"] += 1
                what = " · ".join(x for x in (str(p.get("box") or "").replace("_", " "),
                                              _design(p["design"]) if p.get("design") else "") if x)
                if what:
                    w = looked.setdefault(what, {"what": what, "lists": 0, "qty": []})
                    w["lists"] += 1
                    if _num(p.get("qty")):
                        w["qty"].append(p["qty"])
            step = f"Saw {len(ids)} suppliers" + (f", {len(quoting & set(ids))} with an instant quote" if quoting & set(ids) else "")
        else:                                             # maker_contact
            how = p.get("how") if p.get("how") in HOW else "website"
            mid = _num(p.get("maker_id"))
            v["contacted"] = v["saw"] = True
            totals[how] += 1
            if how == "whatsapp":
                d["whatsapp"] += 1
                v["whatsapp"] = True
                reached.add(vid)
                name_of = makers.get(mid) or str(p.get("maker") or "A supplier")
                v["wa"].setdefault(name_of, {"ts": ts, "opened": False})["opened"] = True
            if mid is not None:
                s = supplier(mid)
                s[how] += 1
                s["brands"].add(vid)
            step = f"{HOW[how]} → {makers.get(mid) or p.get('maker') or 'a supplier'}"
        if step and not (v["steps"] and v["steps"][-1]["text"] == step):
            v["steps"].append({"ts": ts, "text": step})

    stay = {}
    for v in visits.values():
        k = v["source"] or "Not known"
        sources[k] = sources.get(k, 0) + 1
        v["on"] = sum(v["loads"].values()) if v["timed"] else None
        if v["timed"]:
            w = stay.setdefault(k, {"source": k, "visits": 0, "never": 0, "bands": [0] * (len(BANDS) + 1),
                                    "touched": 0, "scrolled": 0, "tapped": 0, "opened": 0})
            w["visits"] += 1
            w["touched"] += v["touched"]
            w["scrolled"] += v["scrolled"]
            w["tapped"] += bool(v["wa"])
            w["opened"] += v["whatsapp"]
            if v["hidden"] and not v["on"]:
                w["never"] += 1                           # loaded out of sight and never looked at
            else:
                w["bands"][sum(v["on"] >= b for b in BANDS)] += 1
        k = v["device"] or "Not known"
        devices[k] = devices.get(k, 0) + 1
    totals.update(visitors=len(visitors), visits=len(visits), started=sum(v["started"] for v in visits.values()),
                  saw_suppliers=sum(v["saw"] for v in visits.values()),
                  contacted=sum(v["contacted"] for v in visits.values()),
                  wa_tapped=sum(bool(v["wa"]) for v in visits.values()),
                  wa_opened=sum(v["whatsapp"] for v in visits.values()))
    taps = sorted(({"ts": t["ts"], "source": v["source"], "device": v["device"], "maker": who, "opened": t["opened"]}
                   for v in visits.values() for who, t in v["wa"].items()), key=lambda t: -t["ts"])[:JOURNEYS]
    latest = sorted(visits.values(), key=lambda v: -v["start"])[:JOURNEYS]
    return {
        "window": {"days": days, "since": since, "internal_included": bool(internal)},
        "totals": totals,
        "daily": [{"day": d["day"], "visitors": len(d["visitors"]), "suppliers": len(d["suppliers"]), "whatsapp": d["whatsapp"]}
                  for d in sorted(daily.values(), key=lambda d: d["day"])],
        "suppliers": sorted(({**s, "brands": len(s["brands"])} for s in sup.values()),
                            key=lambda s: (-s["whatsapp"], -(s["call"] + s["website"]), -s["profile"], -s["shown"], s["name"])),
        "clicks": sorted(({**c, "visitors": len(c["visitors"])} for c in clicks.values()), key=lambda c: (-c["taps"], c["what"])),
        "looked_for": sorted(({"what": w["what"], "lists": w["lists"],
                               "qty": sorted(w["qty"])[len(w["qty"]) // 2] if w["qty"] else None} for w in looked.values()),
                             key=lambda w: (-w["lists"], w["what"])),
        "sources": sorted(({"name": k, "visits": n} for k, n in sources.items()), key=lambda x: -x["visits"]),
        "devices": sorted(({"name": k, "visits": n} for k, n in devices.items()), key=lambda x: -x["visits"]),
        "panel": {"opened": len(opened), "reached": len(opened & reached)},
        # "stopped": of those people, the ones whose visit never got to WhatsApp
        "stops": sorted(({"what": q, "tapped": len(w["tapped"]), "closed": len(w["closed"]),
                          "stopped": len({vid for vid, v in w["visits"] if not v["whatsapp"]})} for q, w in stops.items()),
                        key=lambda w: (-w["stopped"], -(w["tapped"] + w["closed"]), w["what"])),
        "whatsapp": taps,
        "stay": sorted(stay.values(), key=lambda w: (-w["visits"], w["source"])),
        # seconds: on screen where measured; before that, first record to last, and nothing to go on with only one
        "journeys": [{"start": v["start"], "seconds": v["on"] if v["timed"] else int(v["end"] - v["start"]) or None,
                      "device": v["device"], "source": v["source"],
                      "contacted": v["contacted"], "saw": v["saw"], "steps": v["steps"][:60],
                      "whatsapp": "opened" if v["whatsapp"] else "tapped" if v["wa"] else None} for v in latest],
    }

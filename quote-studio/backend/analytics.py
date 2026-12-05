"""GET /api/admin/funnel: the demo's questions as JSON, from the SQL in docs/analytics.sql (one source of truth).

Query string: since (YYYY-MM-DD in India time, or epoch seconds; default: everything), until (same; default: now),
internal=1 to include our own testing. Behind the admin key (server.py).
"""
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import db

SQL_FILE = Path(__file__).resolve().parents[1] / "docs" / "analytics.sql"
IST = timezone(timedelta(hours=5, minutes=30))


def queries():
    """{name: sql} from the "-- name: x" sections of docs/analytics.sql."""
    out, name, buf = {}, None, []
    for line in SQL_FILE.read_text().splitlines():
        m = re.match(r"--\s*name:\s*(\w+)", line)
        if m:
            if name:
                out[name] = "\n".join(buf).strip()
            name, buf = m.group(1), []
        elif name:
            buf.append(line)
    if name:
        out[name] = "\n".join(buf).strip()
    return out


def parse_time(v, default, end=False):
    if v in (None, ""):
        return default
    v = str(v).strip()
    if re.fullmatch(r"\d+(\.\d+)?", v):
        return float(v)
    try:
        d = datetime.strptime(v, "%Y-%m-%d").replace(tzinfo=IST)
    except ValueError:
        raise ValueError("since and until take YYYY-MM-DD or epoch seconds")
    return (d + timedelta(days=1)).timestamp() - 0.001 if end else d.timestamp()


def _pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return round(xs[lo] + (xs[hi] - xs[lo]) * (k - lo))


def funnel(query):
    since = parse_time(query.get("since"), 0)
    until = parse_time(query.get("until"), time.time() + 60, end=True)
    params = {"since": since, "until": until, "internal": 1 if query.get("internal") == "1" else 0}
    res = {name: db.rows(sql, params) for name, sql in queries().items()}
    by_step = {}
    for r in res.pop("q3_time_on_step", []):
        if r["ms"] is not None:
            by_step.setdefault(r["step"], []).append(r["ms"])
    out = {
        "window": {"since": since, "until": until, "internal_included": bool(params["internal"])},
        "totals": (res.pop("totals") or [{}])[0],
        "funnel": res.pop("q1_funnel"),
        "steps_reached": res.pop("steps_reached"),
        "drop_off": res.pop("q2_drop_off"),
        "time_on_step": [{"step": s, "n": len(v), "median_ms": _pct(v, 0.5), "p75_ms": _pct(v, 0.75)}
                         for s, v in sorted(by_step.items())],
        "choices": res.pop("q4_choices"),
        "chat": {"outcomes": res.pop("q5_chat_outcomes"), "top_unmet": res.pop("q5_top_unmet"),
                 **((res.pop("q5_chat_per_session") or [{}])[0])},
        "photos": res.pop("q6_photos"),
        "price_at_exit": res.pop("q7_price_at_exit"),
        "attribution": {"first_touch": res.pop("q8_attribution"), "links": res.pop("q8_links")},
        "errors": (res.pop("q9_errors") or [{}])[0],
        "paths": res.pop("q10_paths"),
    }
    out.update(res)                                   # any query added to the .sql later shows up as-is
    return out

"""Daily caps on AI calls, so a public link can't run up the OpenAI bill.

One unit is one llm.chat_json call (a text read or a photo read). Counted per visitor and globally, per day in
India time, in the ai_usage table (global row: visitor_id '*'). Over a cap, llm.available() turns false and
chat_json refuses, so every caller takes its rules-only branch; an `ai_capped` event is logged once per request.

  AI_CAP_VISITOR_DAY          AI calls per visitor per day          (default 40)
  AI_CAP_VISITOR_PHOTOS_DAY   of which with photos                  (default 10)
  AI_CAP_GLOBAL_DAY           AI calls per day across everyone      (default 1500)
  0 or a negative number switches a cap off.

The visitor is the request's anonymous id, else a salted hash of the IP. Calls outside an HTTP request (tests,
scripts) count only toward the global cap.
"""
import os
import time

import db
import track

GLOBAL = "*"


def _cap(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def caps():
    return {"visitor": _cap("AI_CAP_VISITOR_DAY", 40), "visitor_photos": _cap("AI_CAP_VISITOR_PHOTOS_DAY", 10),
            "global": _cap("AI_CAP_GLOBAL_DAY", 1500)}


def today():
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() + 5.5 * 3600))     # IST


def _who():
    c = track.ctx()
    return c.get("visitor_id") or c.get("ip")


def _usage(conn, day, who):
    r = conn.execute("select calls, photo_calls from ai_usage where day=? and visitor_id=?", (day, who)).fetchone()
    return (r[0], r[1]) if r else (0, 0)


def _over(conn, day, who, photo, cp):
    g, _ = _usage(conn, day, GLOBAL)
    if cp["global"] > 0 and g >= cp["global"]:
        return "global"
    if who:
        calls, photos = _usage(conn, day, who)
        if cp["visitor"] > 0 and calls >= cp["visitor"]:
            return "visitor"
        if photo and cp["visitor_photos"] > 0 and photos >= cp["visitor_photos"]:
            return "visitor_photos"
    return None


def _capped(reason, photo):
    c = track.ctx()
    if c and not c.get("capped") and str(c.get("path") or "").startswith("/api/briefs/"):   # brand asks only
        c["capped"] = reason
        track.log("ai_capped", None, {"scope": reason, "photo": bool(photo), "caps": caps()})


def check(photo=False):
    """None when an AI call is allowed now, else the cap that is reached (visitor, visitor_photos, global)."""
    try:
        with db._lock, db._conn() as conn:
            reason = _over(conn, today(), _who(), photo, caps())
    except Exception:
        return None                                   # no table yet (old test DB): never block on bookkeeping
    if reason:
        _capped(reason, photo)
    return reason


def take(photo=False):
    """Check and count one AI call in one step. None when allowed (and counted), else the cap reached."""
    day, who, cp = today(), _who(), caps()
    try:
        with db._lock, db._conn() as conn:
            reason = _over(conn, day, who, photo, cp)
            if not reason:
                for w in [GLOBAL] + ([who] if who else []):
                    conn.execute("insert into ai_usage (day, visitor_id, calls, photo_calls) values (?,?,1,?) "
                                 "on conflict(day, visitor_id) do update set calls=calls+1, "
                                 "photo_calls=photo_calls+excluded.photo_calls", (day, w, 1 if photo else 0))
    except Exception:
        return None
    if reason:
        _capped(reason, photo)
    return reason


def usage(day=None):
    day = day or today()
    r = db.rows("select calls, photo_calls from ai_usage where day=? and visitor_id=?", (day, GLOBAL))
    return {"day": day, "calls": r[0]["calls"] if r else 0, "photo_calls": r[0]["photo_calls"] if r else 0,
            "caps": caps()}

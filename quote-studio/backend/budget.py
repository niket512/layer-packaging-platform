"""Daily caps on AI calls, so a public link can't run up the OpenAI bill.

One unit is one llm.chat_json call (a text read or a photo read). Counted per visitor and globally, per day in
India time, in the ai_usage table (global row: visitor_id '*'). Over a cap, llm.available() turns false and
chat_json refuses, so every caller takes its rules-only branch; an `ai_capped` event is logged once per request.

  AI_CAP_VISITOR_DAY          AI calls per visitor per day          (default 1000)
  AI_CAP_VISITOR_PHOTOS_DAY   of which with photos                  (default 10)
  AI_CAP_GLOBAL_DAY           AI calls per day across everyone      (default 1500)
  0 or a negative number switches a cap off.

The visitor is the request's anonymous id, else a salted hash of the IP. Calls outside an HTTP request (tests,
scripts) count only toward the global cap.

Factory pool (lead reading, agent L): inside `with maker_scope(mid):` calls count in a separate pool instead of the
visitor and global caps above (rows 'maker:<id>' and 'maker:*'), so factories never use up the brand side's AI.
  AI_CAP_MAKER_DAY            AI calls per factory per day          (default 30)
  AI_CAP_MAKER_PHOTOS_DAY     of which with photos                  (default 10)
  AI_CAP_MAKERS_DAY           AI calls per day across all factories (default 500)
"""
import os
import threading
import time
from contextlib import contextmanager

import db
import track

GLOBAL = "*"
MAKERS_ALL = "maker:*"
_scope = threading.local()


def _cap(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def caps():
    return {"visitor": _cap("AI_CAP_VISITOR_DAY", 1000), "visitor_photos": _cap("AI_CAP_VISITOR_PHOTOS_DAY", 10),
            "global": _cap("AI_CAP_GLOBAL_DAY", 1500), "maker": _cap("AI_CAP_MAKER_DAY", 30),
            "maker_photos": _cap("AI_CAP_MAKER_PHOTOS_DAY", 10), "makers": _cap("AI_CAP_MAKERS_DAY", 500)}


@contextmanager
def maker_scope(mid):
    """AI calls made inside count in this factory's pool (and the all-factories pool), not the brand caps."""
    prev = getattr(_scope, "mid", None)
    _scope.mid = mid
    try:
        yield
    finally:
        _scope.mid = prev


def _maker():
    return getattr(_scope, "mid", None)


def _over_maker(conn, day, mid, photo, cp):
    a, _ = _usage(conn, day, MAKERS_ALL)
    if cp["makers"] > 0 and a >= cp["makers"]:
        return "makers"
    calls, photos = _usage(conn, day, "maker:" + mid)
    if cp["maker"] > 0 and calls >= cp["maker"]:
        return "maker"
    if photo and cp["maker_photos"] > 0 and photos >= cp["maker_photos"]:
        return "maker_photos"
    return None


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
    """None when an AI call is allowed now, else the cap that is reached (visitor, visitor_photos, global; in a
    maker scope: maker, maker_photos, makers)."""
    mid = _maker()
    try:
        with db._lock, db._conn() as conn:
            reason = _over_maker(conn, today(), mid, photo, caps()) if mid else \
                _over(conn, today(), _who(), photo, caps())
    except Exception:
        return None                                   # no table yet (old test DB): never block on bookkeeping
    if reason and not mid:
        _capped(reason, photo)
    return reason


def take(photo=False):
    """Check and count one AI call in one step. None when allowed (and counted), else the cap reached."""
    day, who, cp, mid = today(), _who(), caps(), _maker()
    try:
        with db._lock, db._conn() as conn:
            reason = _over_maker(conn, day, mid, photo, cp) if mid else _over(conn, day, who, photo, cp)
            if not reason:
                for w in ([MAKERS_ALL, "maker:" + mid] if mid else [GLOBAL] + ([who] if who else [])):
                    conn.execute("insert into ai_usage (day, visitor_id, calls, photo_calls) values (?,?,1,?) "
                                 "on conflict(day, visitor_id) do update set calls=calls+1, "
                                 "photo_calls=photo_calls+excluded.photo_calls", (day, w, 1 if photo else 0))
    except Exception:
        return None
    if reason and not mid:
        _capped(reason, photo)
    return reason


def usage(day=None):
    day = day or today()
    r = db.rows("select calls, photo_calls from ai_usage where day=? and visitor_id=?", (day, GLOBAL))
    return {"day": day, "calls": r[0]["calls"] if r else 0, "photo_calls": r[0]["photo_calls"] if r else 0,
            "caps": caps()}


def maker_usage(mid, day=None):
    """Today's AI calls for one factory: {day, calls, photo_calls, caps}."""
    day = day or today()
    r = db.rows("select calls, photo_calls from ai_usage where day=? and visitor_id=?", (day, "maker:" + mid))
    return {"day": day, "calls": r[0]["calls"] if r else 0, "photo_calls": r[0]["photo_calls"] if r else 0,
            "caps": caps()}

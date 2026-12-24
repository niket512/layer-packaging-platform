"""SQLite store shared by the brand studio, the factory workspace and the console. JSON columns.

Where it lives: DATA_DIR (env) or quote-studio/data, holding quote_studio.db and uploads/. server.main() calls
configure() once the environment is loaded; tests call init(path) after pointing UPLOADS at a temp folder.

Schema changes are versioned migrations (PRAGMA user_version), applied in order by init(), all additive.
"""
import json
import secrets
import os
import re
import sqlite3
from contextlib import contextmanager
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
UPLOADS = DATA / "uploads"
DB = DATA / "quote_studio.db"
_lock = threading.RLock()


def configure(data_dir=None):
    """Point the store at DATA_DIR (or the default quote-studio/data)."""
    global DATA, UPLOADS, DB
    DATA = Path(data_dir or os.environ.get("DATA_DIR") or ROOT / "data").expanduser().resolve()
    UPLOADS = DATA / "uploads"
    DB = DATA / "quote_studio.db"
    return DATA


SCHEMA = """
create table if not exists makers   (id text primary key, data text, active int default 1, created int, updated int);
create table if not exists briefs   (id text primary key, session text, status text, data text, created int, updated int);
create table if not exists messages (id integer primary key autoincrement, brief_id text, role text, data text, created int);
create table if not exists quotes   (id text primary key, brief_id text, maker_id text, status text, data text,
                                     created int, updated int);
create index if not exists ix_msg_brief on messages(brief_id);
create index if not exists ix_q_brief on quotes(brief_id);
create index if not exists ix_q_maker on quotes(maker_id);
create table if not exists asks     (id integer primary key autoincrement, brief_id text, maker_id text, level text,
                                     focus text, text text, images text, shown text, result text, engine text,
                                     model text, outcome text, unmet_kind text, tag text, status text default 'new',
                                     resolution text, created int);
create index if not exists ix_ask_brief on asks(brief_id);
create index if not exists ix_ask_maker on asks(maker_id);
"""


# ---------------------------------------------------------------- migrations

def _cols(c, table):
    return {r[1] for r in c.execute(f"pragma table_info({table})").fetchall()}


def _add_col(c, table, col, decl):
    if col not in _cols(c, table):
        c.execute(f"alter table {table} add column {col} {decl}")


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s or "").lower()).strip("-")[:40]


def slug_for(mid, name=None, taken=()):
    """kaveri for MK-KAVERI; a factory with a random id gets its name instead. Unique against `taken`."""
    suffix = str(mid or "")[3:] if str(mid or "").upper().startswith("MK-") else str(mid or "")
    hexish = bool(re.fullmatch(r"[0-9A-Fa-f]{6,}", suffix)) and any(ch.isdigit() for ch in suffix)
    base = (slugify(name) if hexish else slugify(suffix)) or slugify(suffix) or "factory"
    slug, n = base, 2
    while slug in taken:
        slug, n = f"{base}-{n}", n + 1
    return slug


def _m2(c):
    """Publishing: factory slugs, visitors, events, contacts, AI usage, brief funnel columns, ask latency and cost."""
    _add_col(c, "makers", "slug", "text")
    taken = {r[0] for r in c.execute("select slug from makers where slug is not null")}
    for mid, data in c.execute("select id, data from makers where slug is null").fetchall():
        try:
            name = (json.loads(data or "{}").get("profile") or {}).get("name")
        except ValueError:
            name = None
        slug = slug_for(mid, name, taken)
        taken.add(slug)
        c.execute("update makers set slug=? where id=?", (slug, mid))
    c.execute("create unique index if not exists ix_makers_slug on makers(slug)")
    for col, decl in (("visitor_id", "text"), ("session_id", "text"), ("maker_slug", "text"),
                      ("step_reached", "text"), ("sent_at", "int"), ("internal", "int default 0"),
                      ("first_action_at", "int")):
        _add_col(c, "briefs", col, decl)
    # every brief made before this migration is our own testing: keep it out of the funnel
    c.execute("update briefs set internal=1")
    c.execute("update briefs set session_id=session where session_id is null and session != ''")
    c.execute("update briefs set sent_at=updated where status='submitted' and sent_at is null")
    c.execute("update briefs set first_action_at=updated where first_action_at is null and (status='submitted' "
              "or id in (select brief_id from asks) or (select count(*) from messages m where m.brief_id=briefs.id) > 1)")
    c.execute("create index if not exists ix_briefs_visitor on briefs(visitor_id)")
    c.execute("create index if not exists ix_briefs_created on briefs(created)")
    _add_col(c, "asks", "latency_ms", "int")
    _add_col(c, "asks", "cost_inr", "real")
    c.execute("""create table if not exists visitors (
        id text primary key, utm_source text, utm_medium text, utm_campaign text, utm_term text, utm_content text,
        gclid text, referrer text, landing_path text, via text, ua_class text,
        first_seen int, last_seen int, internal int default 0)""")
    c.execute("""create table if not exists events (
        id text primary key, visitor_id text, session_id text, brief_id text, name text not null, step text,
        path text, props text, ts real, received int, source text, internal int default 0)""")
    c.execute("create index if not exists ix_ev_name_ts on events(name, ts)")
    c.execute("create index if not exists ix_ev_session on events(session_id)")
    c.execute("create index if not exists ix_ev_brief on events(brief_id)")
    c.execute("create index if not exists ix_ev_visitor on events(visitor_id)")
    c.execute("""create table if not exists contacts (
        id integer primary key autoincrement, brief_id text, name text, phone text, created int)""")
    c.execute("create index if not exists ix_contacts_brief on contacts(brief_id)")
    c.execute("""create table if not exists ai_usage (
        day text, visitor_id text, calls int default 0, photo_calls int default 0, primary key(day, visitor_id))""")
    c.execute("create table if not exists meta (key text primary key, value text)")


def _m3(c):
    """maker_jobs (agent J): a factory's own saved quotes for its leads. Private to that factory: never read by the
    console, the funnel, the asks list or brand matching (backend/maker_jobs.py)."""
    c.execute("""create table if not exists maker_jobs (
        id text primary key, maker_id text not null, name text, data text, share_token text, share_expires int,
        created int, updated int)""")
    c.execute("create index if not exists ix_jobs_maker on maker_jobs(maker_id, created)")
    c.execute("create unique index if not exists ix_jobs_token on maker_jobs(share_token)")


def _m4(c):
    """SaaS: each factory's private workspace link (/f/<access_token>) and when it first saved its rates (its brand
    link /b/<slug> is shared from then on). Factories made before this already priced: their rates count as set."""
    _add_col(c, "makers", "access_token", "text")
    _add_col(c, "makers", "rates_set_at", "int")
    for (mid,) in c.execute("select id from makers where access_token is null").fetchall():
        c.execute("update makers set access_token=? where id=?", (new_token(), mid))
    c.execute("update makers set rates_set_at=updated where rates_set_at is null")
    c.execute("create unique index if not exists ix_makers_token on makers(access_token)")


def new_token():
    return secrets.token_urlsafe(24)


def _m5(c):
    """Factory sign-in (maker_auth.py): the workspace /f/<name> asks for a password. Hash only; sessions keep the
    SHA-256 of their cookie. A factory with no password yet signs in once the admin page gives it one."""
    _add_col(c, "makers", "password_hash", "text")
    _add_col(c, "makers", "password_set_at", "int")
    _add_col(c, "makers", "password_by_factory", "int default 0")
    c.execute("""create table if not exists maker_sessions (
        id text primary key, maker_id text not null, created int, expires int)""")
    c.execute("create index if not exists ix_msess_maker on maker_sessions(maker_id)")


def _m6(c):
    """17 Dec (FACTORY_SCREEN_MATRIX F1): a factory's saved draft: what it typed, kept on Snaplogo without publishing, so the
    same link opens where it stopped on any device. One per factory; brands never see it."""
    c.execute("""create table if not exists maker_drafts (
        maker_id text primary key, data text not null, saved_at int)""")


# the box a brand sends to a maker from the marketplace, shown at /find/r/<token> (find_share.py)
_M7 = "create table if not exists find_shares (token text primary key, data text, created int);"


MIGRATIONS = [(1, SCHEMA), (2, _m2), (3, _m3), (4, _m4), (5, _m5), (6, _m6), (7, _M7)]   # append only; never edit a step that has shipped
VERSION = MIGRATIONS[-1][0]


def init(path=None):
    global DB
    if path:
        DB = Path(path)
    DB.parent.mkdir(parents=True, exist_ok=True)
    UPLOADS.mkdir(parents=True, exist_ok=True)
    with _lock, _conn() as c:
        v = c.execute("pragma user_version").fetchone()[0]
        for n, step in MIGRATIONS:
            if n <= v:
                continue
            if callable(step):
                step(c)
            else:
                c.executescript(step)
            c.execute(f"pragma user_version={int(n)}")


def schema_version():
    with _lock, _conn() as c:
        return c.execute("pragma user_version").fetchone()[0]


def meta_get(key):
    r = q("select value from meta where key=?", (key,), one=True)
    return r["value"] if r else None


def meta_set(key, value):
    ex("insert into meta (key, value) values (?,?) on conflict(key) do update set value=excluded.value",
       (key, str(value)))


def rows(sql, args=()):
    """Plain dict rows (no JSON decoding): analytics."""
    with _lock, _conn() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


@contextmanager
def _conn():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    try:
        with c:                      # commit or roll back
            yield c
    finally:
        c.close()


def new_id(prefix):
    """12 random hex characters (48 bits). Ids double as links (?brief=), so they must not be guessable."""
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


def _insert_new(prefix, insert):
    """Insert under a fresh id; a collision retries with another id and never overwrites a row."""
    for _ in range(5):
        nid = new_id(prefix)
        try:
            insert(nid)
            return nid
        except sqlite3.IntegrityError:
            continue
    raise RuntimeError(f"could not find a free {prefix} id")


def now():
    return int(time.time())


def _row(r):
    if r is None:
        return None
    d = dict(r)
    if "data" in d:
        d["data"] = json.loads(d["data"])
    return d


def q(sql, args=(), one=False):
    with _lock, _conn() as c:
        rows = c.execute(sql, args).fetchall()
    rows = [_row(r) for r in rows]
    return (rows[0] if rows else None) if one else rows


def ex(sql, args=()):
    with _lock, _conn() as c:
        cur = c.execute(sql, args)
        return cur.lastrowid


# makers
def maker_put(mid, data, active=1):
    t = now()
    if q("select id from makers where id=?", (mid,), one=True):
        ex("update makers set data=?, active=?, updated=? where id=?", (json.dumps(data), active, t, mid))
    else:
        _maker_insert(mid, data, active, t)


def _maker_insert(mid, data, active, t):
    with _lock:
        taken = {r["slug"] for r in q("select slug from makers where slug is not null")}
        slug = slug_for(mid, (data.get("profile") or {}).get("name"), taken)
        ready = t if data.get("_demo_version") else None      # demo factories ship priced; a new one sets its rates
        ex("insert into makers (id, data, active, created, updated, slug, access_token, rates_set_at) "
           "values (?,?,?,?,?,?,?,?)", (mid, json.dumps(data), active, t, t, slug, new_token(), ready))


def maker_insert(data, active=1):
    """A new factory under a fresh id (never overwrites)."""
    return _insert_new("MK", lambda mid: _maker_insert(mid, data, active, now()))


def draft_get(mid):
    r = q("select data, saved_at from maker_drafts where maker_id=?", (mid,), one=True)
    return {"data": r["data"] if isinstance(r["data"], dict) else json.loads(r["data"]), "saved_at": r["saved_at"]} if r else None


def draft_put(mid, data):
    t = now()
    ex("insert into maker_drafts (maker_id, data, saved_at) values (?,?,?) on conflict(maker_id) do update set data=excluded.data, saved_at=excluded.saved_at",
       (mid, json.dumps(data), t))
    return t


def draft_clear(mid):
    ex("delete from maker_drafts where maker_id=?", (mid,))


def maker_mark_rates_set(mid):
    ex("update makers set rates_set_at=? where id=? and rates_set_at is null", (now(), mid))


def maker_by_slug(slug):
    return q("select * from makers where slug=?", (str(slug or "").lower(),), one=True)


def maker_set_slug(mid, slug):
    slug = slugify(slug)
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,39}", slug or ""):
        raise ValueError("A link name needs 2-40 letters, digits or dashes")
    other = maker_by_slug(slug)
    if other and other["id"] != mid:
        raise ValueError(f"The link /b/{slug} is taken by another factory")
    ex("update makers set slug=? where id=?", (slug, mid))
    return slug


def maker_delete(mid):
    """Remove a factory, every quote it made, its own saved jobs and its sign-ins."""
    ex("DELETE FROM quotes WHERE maker_id=?", (mid,))
    ex("DELETE FROM maker_jobs WHERE maker_id=?", (mid,))
    ex("DELETE FROM maker_sessions WHERE maker_id=?", (mid,))
    ex("DELETE FROM makers WHERE id=?", (mid,))


def maker_get(mid):
    return q("select * from makers where id=?", (mid,), one=True)


def makers(active_only=False):
    return q("select * from makers" + (" where active=1" if active_only else "") + " order by created")


# briefs
def brief_put(bid, data, status=None, session=None):
    t = now()
    cur = q("select id, status, session from briefs where id=?", (bid,), one=True)
    if cur:
        ex("update briefs set data=?, status=?, updated=? where id=?", (json.dumps(data), status or cur["status"], t, bid))
    else:
        ex("insert into briefs (id, session, status, data, created, updated) values (?,?,?,?,?,?)",
           (bid, session or "", status or "draft", json.dumps(data), t, t))


BRIEF_COLS = ("visitor_id", "session_id", "maker_slug", "step_reached", "sent_at", "internal", "first_action_at")


def brief_insert(data, status="draft", session=None, **cols):
    """A new brief under a fresh id (never overwrites), with its funnel columns."""
    cols = {k: v for k, v in cols.items() if k in BRIEF_COLS and v is not None}
    t = now()
    names = ["id", "session", "status", "data", "created", "updated", *cols]

    def ins(bid):
        ex(f"insert into briefs ({', '.join(names)}) values ({', '.join('?' * len(names))})",
           (bid, session or "", status, json.dumps(data), t, t, *cols.values()))
    return _insert_new("BR", ins)


def brief_cols(bid, **cols):
    """Set funnel columns on a brief (unknown keys ignored)."""
    cols = {k: v for k, v in cols.items() if k in BRIEF_COLS}
    if cols:
        ex("update briefs set " + ", ".join(f"{k}=?" for k in cols) + " where id=?", (*cols.values(), bid))


STEP_ORDER = {"L1": 1, "P": 2, "L2": 2, "L3": 3, "L4": 4, "review": 5}


def brief_touch(bid, step=None, action=True):
    """A real brand action on this brief: stamp the first one, and raise the furthest step reached."""
    with _lock:
        r = q("select step_reached, first_action_at from briefs where id=?", (bid,), one=True)
        if not r:
            return
        cols = {}
        if action and not r["first_action_at"]:
            cols["first_action_at"] = now()
        if step in STEP_ORDER and STEP_ORDER[step] > STEP_ORDER.get(r["step_reached"] or "", 0):
            cols["step_reached"] = step
        brief_cols(bid, **cols)


def brief_get(bid):
    return q("select * from briefs where id=?", (bid,), one=True)


def briefs(limit=50):
    return q("select * from briefs order by updated desc limit ?", (limit,))


# messages
def msg_add(bid, role, data):
    return ex("insert into messages (brief_id, role, data, created) values (?,?,?,?)", (bid, role, json.dumps(data), now()))


def msgs(bid):
    return q("select * from messages where brief_id=? order by id", (bid,))


# quotes
def quote_put(qid, bid, mid, status, data):
    t = now()
    if q("select id from quotes where id=?", (qid,), one=True):
        ex("update quotes set status=?, data=?, updated=? where id=?", (status, json.dumps(data), t, qid))
    else:
        ex("insert into quotes (id, brief_id, maker_id, status, data, created, updated) values (?,?,?,?,?,?,?)",
           (qid, bid, mid, status, json.dumps(data), t, t))


def quote_insert(bid, mid, status, data):
    """A new quote under a fresh id (never overwrites)."""
    t = now()
    return _insert_new("QT", lambda qid: ex(
        "insert into quotes (id, brief_id, maker_id, status, data, created, updated) values (?,?,?,?,?,?,?)",
        (qid, bid, mid, status, json.dumps(data), t, t)))


def quote_get(qid):
    return q("select * from quotes where id=?", (qid,), one=True)


def quotes_for_brief(bid):
    return q("select * from quotes where brief_id=? order by created", (bid,))


def quotes_for_maker(mid):
    return q("select * from quotes where maker_id=? and status != 'superseded' order by created desc", (mid,))


def quotes(limit=100):
    return q("select * from quotes order by updated desc limit ?", (limit,))


# asks: every "Describe it" message from the visual flow (the catalogue gap log)
ASK_JSON = ("images", "shown", "result")


def _ask(r):
    if r is None:
        return None
    d = dict(r)
    for k in ASK_JSON:
        try:
            d[k] = json.loads(d[k]) if d.get(k) else None
        except (TypeError, ValueError):
            pass
    return d


def ask_add(brief_id, maker_id, level, focus, text, images, shown, result, engine, model, outcome,
            unmet_kind=None, tag=None, latency_ms=None, cost_inr=None):
    """Log one ask. Latency, cost and model default to what this request spent on the AI (track.py)."""
    usage = {}
    try:
        import track
        usage = track.request_usage()
    except Exception:                                 # logging must never break an ask
        usage = {}
    latency_ms = usage.get("ms") if latency_ms is None else latency_ms
    cost_inr = usage.get("inr") if cost_inr is None else cost_inr
    model = model or usage.get("model")
    aid = ex("insert into asks (brief_id, maker_id, level, focus, text, images, shown, result, engine, model, "
             "outcome, unmet_kind, tag, status, created, latency_ms, cost_inr) "
             "values (?,?,?,?,?,?,?,?,?,?,?,?,?,'new',?,?,?)",
             (brief_id, maker_id, level, focus, text, json.dumps(images or []), json.dumps(shown or []),
              json.dumps(result or {}), engine, model, outcome, unmet_kind, tag, now(), latency_ms, cost_inr))
    try:
        import track
        track.on_ask(aid, brief_id, level, engine, model, outcome, unmet_kind, tag, images, result,
                     latency_ms, cost_inr)
    except Exception:
        pass
    return aid


def ask_get(aid):
    with _lock, _conn() as c:
        return _ask(c.execute("select * from asks where id=?", (aid,)).fetchone())


def asks(kind=None, maker=None, status=None, brief=None, outcome=None, limit=500):
    sql, args = "select * from asks where 1=1", []
    for col, val in (("unmet_kind", kind), ("maker_id", maker), ("status", status), ("brief_id", brief),
                     ("outcome", outcome)):
        if val:
            sql += f" and {col}=?"
            args.append(val)
    sql += " order by id desc limit ?"
    args.append(int(limit))
    with _lock, _conn() as c:
        return [_ask(r) for r in c.execute(sql, args).fetchall()]


def ask_update(aid, **cols):
    cols = {k: v for k, v in cols.items() if k in ("status", "resolution", "result", "outcome")}
    if not cols:
        return
    if "result" in cols:
        cols["result"] = json.dumps(cols["result"])
    ex("update asks set " + ", ".join(f"{k}=?" for k in cols) + " where id=?", (*cols.values(), aid))



# ---------------------------------------------------------------- contacts

def contact_add(brief_id, name, phone):
    return ex("insert into contacts (brief_id, name, phone, created) values (?,?,?,?)", (brief_id, name, phone, now()))


def contacts_for_brief(brief_id):
    return rows("select * from contacts where brief_id=? order by id", (brief_id,))

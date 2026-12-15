"""Factory sign-in: each factory's workspace /f/<name> asks for its password.

- Passwords are stored as PBKDF2-SHA256 hashes (makers.password_hash); never the password itself.
- The admin page makes a starting password (shown once, sent to the factory on WhatsApp); the factory changes it from
  its workspace. A change or an admin reset signs every device out.
- Signing in sets an HttpOnly cookie (qs_fs) holding a random session id; the database keeps only its SHA-256
  (maker_sessions). Sessions last 30 days.
- Wrong passwords are throttled per factory and address: 8 tries in 15 minutes."""
import hashlib
import hmac
import secrets
import threading
import time

import db

ITER = 200_000
MIN_LEN = 8
SESSION_DAYS = 30
COOKIE = "qs_fs"
TRIES, WINDOW = 8, 15 * 60
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"          # no 0/o, 1/l/i: easy to read out on a call

_fails = {}
_fails_lock = threading.Lock()


def hash_password(pw):
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, ITER)
    return f"pbkdf2_sha256${ITER}${salt.hex()}${dk.hex()}"


def check_password(pw, stored):
    try:
        algo, n, salt, want = str(stored or "").split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", str(pw or "").encode(), bytes.fromhex(salt), int(n))
        return hmac.compare_digest(dk.hex(), want)
    except (ValueError, TypeError):
        return False


def new_password():
    """A starting password the admin sends to the factory: 10 letters and digits, as abcde-23456."""
    s = "".join(secrets.choice(ALPHABET) for _ in range(10))
    return f"{s[:5]}-{s[5:]}"


def password_problem(pw):
    pw = str(pw or "")
    if len(pw) < MIN_LEN:
        return f"Use at least {MIN_LEN} characters"
    if len(pw) > 200:
        return "That password is too long"
    return None


def _sid_hash(token):
    return hashlib.sha256(str(token).encode()).hexdigest()


def session_start(mid):
    token = secrets.token_urlsafe(32)
    t = db.now()
    db.ex("insert into maker_sessions (id, maker_id, created, expires) values (?,?,?,?)",
          (_sid_hash(token), mid, t, t + SESSION_DAYS * 86400))
    return token


def session_maker(token):
    """The factory id a session cookie belongs to, or None (unknown, expired or a paused factory)."""
    if not token or len(token) > 100:
        return None
    r = db.q("select s.maker_id, s.expires, m.active from maker_sessions s join makers m on m.id = s.maker_id "
             "where s.id=?", (_sid_hash(token),), one=True)
    if not r or r["expires"] < db.now() or not r["active"]:
        return None
    return r["maker_id"]


MAX_SESSIONS = 8                # 16 Dec (user: a second factory signed in on one browser broke the first's tab): one browser
                                # keeps one session per factory, joined by "." in the one cookie (tokens are URL-safe base64)


def cookie_tokens(value):
    """The session tokens in a cookie value (old cookies hold one)."""
    return [t for t in str(value or "").split(".") if t][:MAX_SESSIONS * 2]


def sessions(value):
    """{factory id: token} of the live sessions in a cookie value."""
    out = {}
    for t in cookie_tokens(value):
        mid = session_maker(t)
        if mid and mid not in out:
            out[mid] = t
    return out


def cookie_value(value, mid, token=None):
    """The cookie value with this factory's session replaced by token (None: removed); dead sessions are dropped."""
    keep = {m: t for m, t in sessions(value).items() if m != mid}
    if token:
        keep[mid] = token
    return ".".join(list(keep.values())[-MAX_SESSIONS:])


def session_end(token):
    if token:
        db.ex("delete from maker_sessions where id=?", (_sid_hash(token),))


def sessions_end_all(mid):
    db.ex("delete from maker_sessions where maker_id=?", (mid,))


def set_password(mid, pw, by_factory):
    """Save a new password and sign every device out."""
    db.ex("update makers set password_hash=?, password_set_at=?, password_by_factory=? where id=?",
          (hash_password(pw), db.now(), 1 if by_factory else 0, mid))
    sessions_end_all(mid)


def cookie(token, https, clear=False):
    clear = clear or not token
    age = 0 if clear else SESSION_DAYS * 86400
    return (f"{COOKIE}={'' if clear else token}; Path=/; Max-Age={age}; HttpOnly; SameSite=Lax"
            + ("; Secure" if https else ""))


def throttled(key):
    now = time.time()
    with _fails_lock:
        recent = [t for t in _fails.get(key, []) if now - t < WINDOW]
        _fails[key] = recent
        return len(recent) >= TRIES


def failed(key):
    with _fails_lock:
        _fails.setdefault(key, []).append(time.time())


def cleared(key):
    with _fails_lock:
        _fails.pop(key, None)

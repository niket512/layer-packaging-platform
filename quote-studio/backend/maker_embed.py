"""Embeddings for the /suppliers/ makers, kept in step with web/suppliers/makers-all.json.

One vector per maker, made from the maker's profile text: name and place, the box types and capabilities it states,
and what it says about itself (about, products, services, machines, certificates, making, ply). Buyer reviews,
warnings and contact details are left out, so a number or a complaint never changes a maker's place in a search.

  sync()          hashes each maker's profile text. A new maker, or one whose text changed, is embedded again;
                  a removed maker is dropped; nothing is re-embedded when nothing changed. Saved after every batch.
  ensure_fresh()  runs sync() when makers-all.json has changed since the last check (by modification time), so a
                  profile edit counts without a restart. Run at start-up, on every search, and by
                  POST /api/find/embeddings/sync.
  rank(brief, ids) embeds the brief now (cached per text) and scores the listed makers by cosine similarity.

Config (llm.py): OPENAI_API_KEY, OPENAI_BASE_URL. EMBED_MODEL (default text-embedding-3-large; the index is rebuilt when the model changes).
Without a key nothing is embedded: sync() reports why, and rank() returns None, so the page keeps its rules order.
The index is kept at DATA_DIR/maker_embeddings.json.
"""
import base64
import hashlib
import json
import math
import os
import re
import threading
import urllib.request
from array import array
from collections import OrderedDict
from pathlib import Path

import llm

ROOT = Path(__file__).resolve().parents[1]
MAKERS = ROOT / "web" / "suppliers" / "makers-all.json"
BATCH = 96              # profiles per embeddings request
MAX_PROFILE = 2000      # characters of profile text per maker
MAX_QUERY = 600         # characters of brief per query
CACHE_QUERIES = 500
DETAIL_KEYS = ("about", "products", "services", "machines", "certs", "making", "ply")

_sync_lock = threading.Lock()   # one sync at a time; a search never waits for it
_qlock = threading.Lock()      # the query cache
_seen_mtime = None
_index = None           # {"model": str, "makers": {id: {"hash": str, "vec": [floats]}}}, in memory
_queries = OrderedDict()


class Off(Exception):
    """No embeddings key: nothing can be embedded."""


def model():
    return os.environ.get("EMBED_MODEL", "text-embedding-3-large").strip()


def index_path():
    import db
    return Path(db.DATA) / "maker_embeddings.json"


def _words(v):
    if v is None or v == "":
        return ""
    if isinstance(v, (list, tuple)):
        return ", ".join(str(x) for x in v if x not in (None, ""))
    if isinstance(v, dict):
        return "; ".join(f"{k}: {_words(x)}" for k, x in v.items() if x not in (None, ""))
    return str(v)


def _cap_label(key):
    return re.sub(r"[._]+", " ", key).strip()


def profile_text(m):
    """The text a maker is embedded from. Stable for the same profile; no contact details or buyer reviews."""
    d = m.get("details") or {}
    if not isinstance(d, dict):
        d = {}
    stated = [k for k, t in (m.get("types") or {}).items() if isinstance(t, dict) and t.get("stated")]
    caps = [_cap_label(k) for k in (m.get("caps") or {}).get("Y", []) if isinstance(k, str)]
    parts = [f"{m.get('name', '')}. {m.get('city', '')}{', ' + m['area'] if m.get('area') else ''}."]
    if stated:
        parts.append("Makes: " + ", ".join(_cap_label(k) for k in stated) + ".")
    if caps:
        parts.append("Stated capabilities: " + ", ".join(caps) + ".")
    for k in DETAIL_KEYS:
        v = _words(d.get(k))
        if v:
            parts.append(f"{k.capitalize()}: {v}")
    return "\n".join(parts)[:MAX_PROFILE]


def _digest(text):
    return hashlib.sha256(f"{model()}\n{text}".encode()).hexdigest()


def _unit(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def _embed(texts):
    """One embeddings request for a list of texts: unit vectors in the same order."""
    k = llm.key()
    if not k:
        raise Off("no OPENAI_API_KEY")
    base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    req = urllib.request.Request(base + "/embeddings", method="POST",
                                 data=json.dumps({"model": model(), "input": texts}).encode(),
                                 headers={"Authorization": "Bearer " + k, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60, context=llm.ssl_context()) as r:
        rows = sorted(json.load(r)["data"], key=lambda x: x["index"])
    return [_unit(row["embedding"]) for row in rows]


def _load_makers(path=None):
    data = json.loads(Path(path or MAKERS).read_text(encoding="utf-8"))
    return data.get("makers", [])


def _read_index():
    p = index_path()
    if p.exists():
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if raw.get("model") == model():
                return {"model": raw["model"], "makers": {
                    k: {"hash": v["hash"], "vec": array("f", base64.b64decode(v["vec"])).tolist()}
                    for k, v in raw.get("makers", {}).items()}}
        except (ValueError, KeyError, TypeError):
            pass
    return {"model": model(), "makers": {}}


def _save_index(idx):
    p = index_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    out = {"model": idx["model"], "makers": {
        k: {"hash": v["hash"], "vec": base64.b64encode(array("f", v["vec"]).tobytes()).decode()}
        for k, v in idx["makers"].items()}}
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(out), encoding="utf-8")
    os.replace(tmp, p)


def sync(path=None, force=False):
    """Embed what is new or changed, drop what is gone. Returns the counts, or {'off': why} with no key."""
    global _index, _seen_mtime
    if not llm.key():
        return {"off": "no OPENAI_API_KEY"}
    with _sync_lock:
        makers = _load_makers(path)
        idx = _index if _index and _index["model"] == model() else _read_index()
        todo, texts, counts = [], {}, {"added": 0, "changed": 0, "removed": 0, "unchanged": 0}
        ids = {str(m["id"]) for m in makers}
        for m in makers:
            k, t = str(m["id"]), profile_text(m)
            h = _digest(t)
            prev = idx["makers"].get(k)
            if force or prev is None or prev["hash"] != h:
                todo.append((k, h))
                texts[k] = t
            else:
                counts["unchanged"] += 1
        for k in [k for k in idx["makers"] if k not in ids]:
            del idx["makers"][k]
            counts["removed"] += 1
        for i in range(0, len(todo), BATCH):
            chunk = todo[i:i + BATCH]
            for (k, h), v in zip(chunk, _embed([texts[k] for k, _ in chunk])):
                counts["changed" if k in idx["makers"] else "added"] += 1
                idx["makers"][k] = {"hash": h, "vec": v}
            _save_index(idx)
        if todo or counts["removed"]:
            _save_index(idx)
        _index = idx
        _seen_mtime = Path(path or MAKERS).stat().st_mtime
        return counts


def ensure_fresh():
    """Sync when makers-all.json has changed since the last look. Quiet when there is no key."""
    global _seen_mtime
    try:
        mtime = MAKERS.stat().st_mtime
    except OSError:
        return None
    if mtime == _seen_mtime and _index is not None and _index["model"] == model():
        return None
    if not llm.key():
        _seen_mtime = mtime
        return None
    if not _sync_lock.acquire(blocking=False):      # a sync is running: the search goes on with what is indexed
        return None
    _sync_lock.release()
    return sync()


def query_vector(text):
    text = text.strip()[:MAX_QUERY]
    with _qlock:
        if text in _queries:
            _queries.move_to_end(text)
            return _queries[text]
    v = _embed([text])[0]
    with _qlock:
        _queries[text] = v
        while len(_queries) > CACHE_QUERIES:
            _queries.popitem(last=False)
    return v


def rank(brief, ids):
    """{id: similarity} for the listed makers, or None when there is no key or no brief."""
    if not llm.key() or not (brief or "").strip():
        return None
    ensure_fresh()
    idx = _index
    if idx is None or idx["model"] != model():      # nothing indexed for this model yet (the sync is still running): rules order
        return None
    q = query_vector(brief)
    out = {}
    for i in ids:
        e = idx["makers"].get(str(i))
        if e:
            out[str(i)] = sum(a * b for a, b in zip(q, e["vec"]))
    return out


if __name__ == "__main__":
    import sys
    print(sync(force="--force" in sys.argv) if llm.key() else "off: set OPENAI_API_KEY in quote-studio/.env")

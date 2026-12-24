"""The box a brand sends to a maker from the marketplace (/find/): a read-only page at /find/r/<token>, linked in the
WhatsApp message, holding what they chose, what they typed, their own files and the dieline. WhatsApp's own link
cannot carry files, so the page does (as /s/<token> does for a factory's brief, spec_share.py).

POST /api/find/share            {rows, words, spec?} -> {token, url}
POST /api/find/share/<token>/file  {name, data_url}   -> {files}

The token is unguessable (128 bits). No price (each maker's quote is in that maker's own message), no name or phone
number. The drawing is made here from the spec, never taken from the browser. Anyone with the link can read it."""
import base64
import html
import json
import re
import secrets
import threading
import time

import db

ROUTES = []
TOKEN_RX = r"[A-Za-z0-9_-]{20,64}"
MAX_FILES, MAX_FILE = 4, 18 * 1024 * 1024            # a request is 25 MB at most, and base64 adds a third
PER_HOUR = 30                                        # links one address may make in an hour
MAX_STORE = 1024 * 1024 * 1024                       # every shared file together: the disk is small
_lock = threading.Lock()
_made = {}                                           # address -> times it made a link
# what a file must start with to be kept as its extension says
MAGIC = {"pdf": (b"%PDF",), "jpg": (b"\xff\xd8",), "png": (b"\x89PNG",), "webp": (b"RIFF",), "gif": (b"GIF8",),
         "mp4": (), "mov": (), "webm": (b"\x1a\x45\xdf\xa3",), "3gp": ()}
ISO_VIDEO = ("mp4", "mov", "3gp")                    # these say what they are at byte 4
VIDEO = ("mp4", "mov", "webm", "3gp")
SPEC_KEYS = ("design", "style", "material", "backing", "inner_dims", "ply", "flute", "strength", "features", "insert",
             "form", "carton_board", "carton_gsm", "greyboard_mm", "closure", "wrap", "inside_wrap")


def _route(method, rx):
    def deco(fn):
        ROUTES.append((method, rx, fn))
        return fn
    return deco


def _line(v, n=200):
    return " ".join(str(v).split())[:n] if isinstance(v, (str, int, float)) else ""


def _get(token):
    if not re.fullmatch(TOKEN_RX, str(token or "")):
        return None
    r = db.q("select data, created from find_shares where token = ?", (token,), one=True)
    return {**r["data"], "created": r["created"]} if r else None          # db.q reads data as JSON


@_route("POST", r"/api/find/share")
def create(_, body, H):
    import track
    who, now = (track.ctx() or {}).get("ip") or "", time.time()
    with _lock:
        times = [t for t in _made.get(who, []) if now - t < 3600]
        if len(times) >= PER_HOUR:
            raise H.ApiError(429, "Too many links for now. Try again in an hour.")
        _made[who] = times + [now]
    rows = body.get("rows")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 40:
        raise H.ApiError(400, "Nothing to share")
    data = {"rows": [[_line(r[0], 40), _line(r[1], 300)] for r in rows
                     if isinstance(r, list) and len(r) == 2 and _line(r[0]) and _line(r[1])],
            "words": [w for w in (_line(x, 600) for x in (body.get("words") or [])[:20]) if w],
            "files": []}
    if not data["rows"]:
        raise H.ApiError(400, "Nothing to share")
    spec = body.get("spec")
    if isinstance(spec, dict):                       # a size they gave: draw it
        spec = {k: spec[k] for k in SPEC_KEYS if spec.get(k) not in (None, "")}
        d = spec.get("inner_dims")
        if (isinstance(d, list) and len(d) == 3
                and all(isinstance(x, (int, float)) and 10 <= x <= 1500 for x in d)):
            data["spec"] = spec
    token = secrets.token_urlsafe(16)
    db.ex("insert into find_shares (token, data, created) values (?, ?, ?)", (token, json.dumps(data), db.now()))
    base = H.site_url()
    return {"token": token, "url": f"{base}/find/r/{token}" if base else f"/find/r/{token}"}


@_route("POST", rf"/api/find/share/({TOKEN_RX})/file")
def add_file(m, body, H):
    name = re.sub(r"[^\w .()-]", "", str(body.get("name") or "file"))[-80:] or "file"
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    ext = "jpg" if ext == "jpeg" else "mov" if ext == "qt" else "mp4" if ext == "m4v" else ext
    head, _, b64 = str(body.get("data_url") or "").partition(",")
    if ext not in MAGIC or not head.startswith("data:") or not head.endswith(";base64"):
        raise H.ApiError(400, "Attach a PDF, a picture or a video")
    try:
        raw = base64.b64decode(b64, validate=True)
    except ValueError:
        raise H.ApiError(400, "That file could not be read")
    ok = raw[4:8] == b"ftyp" if ext in ISO_VIDEO else raw.startswith(MAGIC[ext])
    if not ok:
        raise H.ApiError(400, "That file is not the type its name says")
    if len(raw) > MAX_FILE:
        raise H.ApiError(400, "Files up to 18 MB each")
    with _lock:
        data = _get(m[0])
        if not data:
            raise H.ApiError(404, "Link not found")
        if len(data["files"]) >= MAX_FILES or time.time() - data.pop("created") > 3600:
            raise H.ApiError(400, "No more files can be added to this link")
        if sum(p.stat().st_size for p in db.UPLOADS.glob("FS-*")) + len(raw) > MAX_STORE:
            raise H.ApiError(400, "We can’t take more files right now")
        stored = f"FS-{secrets.token_hex(12)}.{ext}"
        (db.UPLOADS / stored).write_bytes(raw)
        data["files"].append({"url": "/uploads/" + stored, "name": name, "kb": round(len(raw) / 1024), "ext": ext})
        db.ex("update find_shares set data = ? where token = ?", (json.dumps(data), m[0]))
    return {"files": len(data["files"])}


def _geometry(data):
    """The flat drawing for the spec, as /api/dieline draws it; None when it cannot be drawn."""
    import server
    if not data.get("spec"):
        return None
    try:
        g = server.h_dieline(None, {"spec": data["spec"]})
    except Exception:
        return None
    return g if g.get("segments") and g.get("blank_mm") else None


def dieline_svg(token):
    """(status, svg bytes) for GET /find/r/<token>/dieline.svg: the flat drawing at full size, in mm."""
    data = _get(token)
    g = data and _geometry(data)
    if not g:
        return 404, b""
    w, h = g["blank_mm"]
    ink = {"cut": "#101217", "crease": "#C2410C", "perf": "#2D6CDF"}
    dash = {"crease": "4 3", "perf": "1.5 2"}
    lines = "".join(
        f'<line x1="{s[0]:g}" y1="{s[1]:g}" x2="{s[2]:g}" y2="{s[3]:g}" stroke="{ink.get(s[4], ink["cut"])}"'
        + (f' stroke-dasharray="{dash[s[4]]}"' if s[4] in dash else "") + "/>" for s in g["segments"])
    return 200, (f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="{w + 4:g}mm" '
                 f'height="{h + 4:g}mm" viewBox="-2 -2 {w + 4:g} {h + 4:g}" stroke-width="0.35" fill="none">{lines}</svg>'
                 ).encode()


def page(token):
    """(status, html bytes) for GET /find/r/<token>."""
    from maker_jobs import _box_svg, _dieline_svg, _date
    e = html.escape
    head = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta name="robots" content="noindex, nofollow"><link rel="stylesheet" href="/q/q.css">')
    data = _get(token)
    if not data:
        return 404, (head + '<title>Box not found</title></head><body><main class="q gone"><h1>Box not found</h1>'
                     "<p>This link is not valid. Ask the brand to send the box again.</p></main></body></html>").encode()
    rows = "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in data["rows"])
    title = next((v for k, v in data["rows"] if k == "Box"), "Custom box")
    words = "".join(f"<li>{e(w)}</li>" for w in data["words"])
    pics, clips, docs = [], [], []
    for f in data["files"]:
        url, name = e(f["url"]), e(f["name"])
        get = f'<p class="note"><a href="{url}" download="{name}">Download {name}</a> · {f["kb"]:,} KB</p>'
        if f["ext"] == "pdf":
            docs.append(f'<li><a href="{url}" download="{name}">{name}</a> <span class="note">{f["kb"]:,} KB</span></li>')
        elif f["ext"] in VIDEO:
            clips.append(f'<video controls playsinline preload="metadata" src="{url}" style="width:100%;'
                         f'max-height:420px;border-radius:10px;background:#000"></video>{get}')
        else:
            pics.append(f'<a href="{url}" target="_blank" rel="noopener"><img src="{url}" alt="{name}" '
                        f'style="max-width:100%;max-height:420px;border-radius:10px;border:1px solid #e5e2da"></a>{get}')
    drawing = ""
    g = _geometry(data)
    if g:
        v = {"outer_mm": g.get("outer_mm"), "segments": g["segments"], "blank_mm": g["blank_mm"],
             "colour": "kraft"}
        w, h = g["blank_mm"]
        drawing = (f'<section class="card"><h2>Dieline</h2><div class="art">{_box_svg(v)}{_dieline_svg(v)}</div>'
                   f'<p class="note">Flat size {w:g} × {h:g} mm · solid lines cut, dashed lines fold · '
                   f'<a href="/find/r/{e(token)}/dieline.svg" download="dieline.svg">Download full size (SVG)</a></p></section>')
    files = "".join(pics + clips) + (f"<ul>{''.join(docs)}</ul>" if docs else "")
    body = f"""<title>Box request · {e(title)}</title></head><body>
<main class="q">
  <header class="qh"><div><p class="eyebrow">Box request · Snaplogo box marketplace</p><h1>{e(title)}</h1></div>
    <div class="qmeta"><span>{_date(data["created"])}</span>
    <button class="pr" type="button" id="printBtn">Save as PDF</button></div></header>
  <section class="card"><h2>Box details</h2><dl class="kv">{rows}</dl></section>
  {drawing}
  {f'<section class="card"><h2>Their files</h2>{files}</section>' if files else ''}
  {f'<section class="card"><h2>In their words</h2><ul>{words}</ul></section>' if words else ''}
  <p class="note">Reply on WhatsApp with your rate per box, any die charge, your minimum order and lead time.</p>
</main><script src="/q/q.js" defer></script></body></html>"""
    return 200, (head + body).encode()

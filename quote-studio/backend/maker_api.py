"""Factory workspace endpoints: the factory's own design files, the dies it already holds, and the catalogue
designs it can make.

POST   /api/makers/<id>/files              {name, data_url}  PDF, PNG or JPEG, up to 15 MB; appended to
                                           capability.design_files (status "new"); returns the maker
POST   /api/makers/<id>/dies               {design, inner_mm, flute?, ups?, kind?, client?, note?, file?{name,data_url}}
                                           appended to dies; returns the maker
DELETE /api/makers/<id>/dies/<die_id>      (also POST /api/makers/<id>/dies/<die_id>/delete); returns the maker
GET    /api/makers/<id>/designs            {families:[{key,label,designs:[{code,name,summary,art_recipe,art_dims,
                                           base,cut,can_make,why,made}]}], mode}

Loaded by server.py (ROUTES); never imports server. Uses H.db, H.get_maker, H.ApiError, H.pricing, H.designs.
"""
import base64
import re

ROUTES = []

MAX_FILE = 15 * 1024 * 1024
FILE_TYPES = {"application/pdf": ("pdf", b"%PDF"), "image/png": ("png", b"\x89PNG"),
              "image/jpeg": ("jpg", b"\xff\xd8\xff")}
DIE_KINDS = ("flat", "rotary")


def _route(method, rx):
    def deco(fn):
        ROUTES.append((method, rx, fn))
        return fn
    return deco


def _maker_out(H, mid):
    r = H.get_maker(mid)
    return {"id": r["id"], "active": r["active"], "data": H.pricing.full_rate_card(r["data"]), "updated": r["updated"]}


def _text(v, n):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def save_file(H, mid, f, prefix="DOC"):
    """Check a {name, data_url} upload (PDF, PNG or JPEG by its first bytes, ≤ 15 MB), save it, return its record."""
    if not isinstance(f, dict):
        raise H.ApiError(400, "file must be an object with name and data_url")
    m = re.match(r"data:([\w/.+-]+);base64,(.+)$", str(f.get("data_url") or ""), re.S)
    if not m or m.group(1) not in FILE_TYPES:
        raise H.ApiError(400, "Upload a PDF, PNG or JPEG")
    ext, magic = FILE_TYPES[m.group(1)]
    if len(m.group(2)) > MAX_FILE * 4 // 3 + 8:
        raise H.ApiError(400, "File is larger than 15 MB")
    try:
        raw = base64.b64decode(re.sub(r"\s", "", m.group(2)), validate=True)
    except (ValueError, base64.binascii.Error):
        raise H.ApiError(400, "File data is not valid base64")
    if not raw.startswith(magic):
        raise H.ApiError(400, "That file is not the type it claims to be")
    if len(raw) > MAX_FILE:
        raise H.ApiError(400, "File is larger than 15 MB")
    name = f"{mid}-{H.db.new_id(prefix)}.{ext}"
    H.db.UPLOADS.mkdir(parents=True, exist_ok=True)
    (H.db.UPLOADS / name).write_bytes(raw)
    shown = _text(re.split(r"[\\/]", str(f.get("name") or ""))[-1], 120) or f"design.{ext}"
    return {"name": shown, "url": "/uploads/" + name, "at": H.db.now(), "type": ext, "bytes": len(raw)}


@_route("POST", r"/api/makers/([\w-]+)/files")
def h_file_add(m, body, H):
    row = H.get_maker(m[0])
    rec = save_file(H, m[0], body or {})
    rec["status"] = "new"
    data = row["data"]
    cap = data.setdefault("capability", {})
    cap["design_files"] = list(cap.get("design_files") or []) + [rec]
    H.db.maker_put(m[0], data, row["active"])
    return _maker_out(H, m[0])


def clean_die(H, body):
    """Validate a die record from the form. Raises ApiError with a plain message."""
    d = H.designs.get(body.get("design"))
    if not d:
        raise H.ApiError(400, "Pick the box design this die cuts")
    try:
        dims = [round(float(x), 1) for x in body.get("inner_mm")][:3]
    except (TypeError, ValueError):
        dims = []
    if len(dims) != 3 or min(dims) < 5 or max(dims) > 1500:
        raise H.ApiError(400, "Inside size must be three numbers in mm (5 to 1500)")
    flute = str(body.get("flute") or "").upper() or None
    if flute and (flute not in H.dieline.CALIPER or flute == "NONE"):
        raise H.ApiError(400, "Unknown flute")
    ups = body.get("ups")
    if ups not in (None, ""):
        try:
            ups = int(float(ups))
        except (TypeError, ValueError):
            ups = 0
        if not 1 <= ups <= 48:
            raise H.ApiError(400, "Ups must be a whole number from 1 to 48")
    else:
        ups = None
    kind = body.get("kind") or "flat"
    if kind not in DIE_KINDS:
        raise H.ApiError(400, "Die kind must be flat or rotary")
    return {"design": d["code"], "inner_mm": dims, "flute": flute, "ups": ups, "kind": kind,
            "client": _text(body.get("client"), 80), "note": _text(body.get("note"), 300)}


@_route("POST", r"/api/makers/([\w-]+)/dies")
def h_die_add(m, body, H):
    row = H.get_maker(m[0])
    body = body or {}
    die = clean_die(H, body)
    die["id"] = H.db.new_id("DIE")
    if body.get("file"):
        die["file_url"] = save_file(H, m[0], body["file"], "DIEFILE")["url"]
    die["added"] = H.db.now()
    data = row["data"]
    data["dies"] = list(data.get("dies") or []) + [die]
    H.db.maker_put(m[0], data, row["active"])
    return _maker_out(H, m[0])


def _die_delete(m, _body, H):
    row = H.get_maker(m[0])
    data = row["data"]
    dies = list(data.get("dies") or [])
    keep = [d for d in dies if not (isinstance(d, dict) and d.get("id") == m[1])]
    if len(keep) == len(dies):
        raise H.ApiError(404, "Die not found")
    data["dies"] = keep
    H.db.maker_put(m[0], data, row["active"])
    return _maker_out(H, m[0])


ROUTES.append(("DELETE", r"/api/makers/([\w-]+)/dies/([\w-]+)", _die_delete))
ROUTES.append(("POST", r"/api/makers/([\w-]+)/dies/([\w-]+)/delete", _die_delete))


@_route("GET", r"/api/makers/([\w-]+)/designs")
def h_designs(m, _body, H):
    """Every catalogue design by family, with whether this factory's operations can make it (can_make, why)
    and whether it is in the factory's list (made; old cards derive the list from styles + operations)."""
    rc = H.pricing.full_rate_card(H.get_maker(m[0])["data"])
    made = set(H.pricing.maker_designs(rc))
    fams = []
    for key, fam in H.designs.FAMILIES.items():
        rows = []
        for d in H.designs.in_family(key):
            ok, why = H.pricing.design_needs(rc, d)
            rows.append({"code": d["code"], "name": d["name"], "summary": d["summary"],
                         "art_recipe": d.get("art_recipe") or {"r": "slotted"}, "art_dims": d.get("art_dims"),
                         "base": d["base"], "cut": d.get("cut"), "can_make": ok, "why": why,
                         "made": d["code"] in made})
        fams.append({"key": key, "label": fam["label"], "designs": rows})
    mode = "list" if isinstance(rc["capability"].get("designs"), list) or \
        isinstance(rc["capability"].get("designs_by_material"), dict) else "derived"
    return {"families": fams, "mode": mode, "uses": H.pricing.maker_uses(rc)}


# ---------------------------------------------------------------- dies upload (Excel or CSV), backend/dies_import.py
# POST /api/makers/<id>/dies/import, one route with three uses:
#   {template: "xlsx"|"csv"}           → {name, data_url}   the template to download
#   {file: {name, data_url}}           → {name, rows:[{row, design, design_name, inner_mm, flute, ups, note,
#                                         errors, duplicate}], ready, errors, duplicates}   preview, nothing saved
#   {save: true, rows: [{design, inner_mm, flute, ups, note}]}
#                                      → the maker, plus import: {added, skipped}. Each row goes through clean_die
#                                        (the single-add form's checks and shape); rows with errors and dies already
#                                        held are skipped. Die type is not asked: rotary when the factory runs only
#                                        a rotary die-cutter, else flat (the form's old default).
def _default_kind(H, data):
    ops = H.pricing.full_rate_card(data)["operations"]
    return "rotary" if ops.get("rotary_die", {}).get("offered") and not ops.get("die_cut", {}).get("offered") \
        else "flat"


@_route("POST", r"/api/makers/([\w-]+)/dies/import")
def h_dies_import(m, body, H):
    import dies_import as DI
    row = H.get_maker(m[0])
    body = body or {}
    data = row["data"]
    if body.get("template"):
        return DI.template("csv" if body["template"] == "csv" else "xlsx")
    if body.get("file"):
        try:
            return DI.preview(body["file"], data.get("dies"))
        except DI.DieFileError as e:
            raise H.ApiError(400, str(e))
    if not body.get("save") or not isinstance(body.get("rows"), list):
        raise H.ApiError(400, "Send template, file, or save with rows")
    if len(body["rows"]) > DI.MAX_ROWS:
        raise H.ApiError(400, f"At most {DI.MAX_ROWS} dies at a time")
    kind = _default_kind(H, data)
    dies = list(data.get("dies") or [])
    held = {DI.die_key(d) for d in dies if isinstance(d, dict)}
    added, skipped, now = [], 0, H.db.now()
    for r in body["rows"]:
        if not isinstance(r, dict):
            skipped += 1
            continue
        try:
            die = clean_die(H, {"design": r.get("design"), "inner_mm": r.get("inner_mm"), "flute": r.get("flute"),
                                "ups": r.get("ups") or 1, "kind": kind, "note": r.get("note")})
        except H.ApiError:
            skipped += 1
            continue
        k = DI.die_key(die)
        if k in held:
            skipped += 1
            continue
        held.add(k)
        die.update(id=H.db.new_id("DIE"), added=now, source="upload")
        added.append(die)
    if added:
        data["dies"] = dies + added
        H.db.maker_put(m[0], data, row["active"])
    return {**_maker_out(H, m[0]), "import": {"added": len(added), "skipped": skipped}}


# --- jobs (agent J) -------------------------------------------------- "Quote a job": saved jobs and outputs
# backend/maker_jobs.py. Private to the factory (maker_jobs table); never in console, funnel, asks or matching.
# POST   /api/makers/<id>/jobs                 {name?, form, result, adjust_pct?, lead_text?} → the job
# GET    /api/makers/<id>/jobs                 → {jobs:[{id, name, created, summary, price_per_box, qty, ...}]}
# GET    /api/makers/<id>/jobs/<jid>           → the job (form, result snapshot, adjust_pct, lead_text, share_url)
# PATCH  /api/makers/<id>/jobs/<jid>           {name?, form?, result?, adjust_pct?, lead_text?} → the job
# DELETE /api/makers/<id>/jobs/<jid>           → {ok}; also revokes its share link
# POST   /api/makers/<id>/jobs/<jid>/share     → {url: "/q/<token>", expires}
# POST   /api/makers/<id>/jobs/<jid>/to-snaplogo → {brief_id, already}: an inbox brief (source factory_lead), on tap
# POST   /api/makers/<id>/quote-text           {form, result, adjust_pct?} → {text}
def _jobs(fn):
    def run(m, body, H):
        import maker_jobs as MJ
        H.get_maker(m[0])
        try:
            return fn(MJ, m, body or {}, H)
        except MJ.JobError as e:
            raise H.ApiError(e.code, e.msg)
    return run


ROUTES += [
    ("POST", r"/api/makers/([\w-]+)/jobs", _jobs(lambda MJ, m, b, H: MJ.create(m[0], b))),
    ("GET", r"/api/makers/([\w-]+)/jobs", _jobs(lambda MJ, m, b, H: MJ.listing(m[0]))),
    ("GET", r"/api/makers/([\w-]+)/jobs/([\w-]+)", _jobs(lambda MJ, m, b, H: MJ.get(m[0], m[1]))),
    ("PATCH", r"/api/makers/([\w-]+)/jobs/([\w-]+)", _jobs(lambda MJ, m, b, H: MJ.update(m[0], m[1], b))),
    ("DELETE", r"/api/makers/([\w-]+)/jobs/([\w-]+)", _jobs(lambda MJ, m, b, H: MJ.delete(m[0], m[1]))),
    ("POST", r"/api/makers/([\w-]+)/jobs/([\w-]+)/share", _jobs(lambda MJ, m, b, H: MJ.share(m[0], m[1]))),
    ("POST", r"/api/makers/([\w-]+)/jobs/([\w-]+)/to-snaplogo", _jobs(
        lambda MJ, m, b, H: MJ.to_snaplogo(m[0], m[1], H.maker_meta(H.get_maker(m[0]))["name"]))),
    ("POST", r"/api/makers/([\w-]+)/quote-text", _jobs(lambda MJ, m, b, H: {"text": MJ.quote_text(
        MJ.snapshot(b.get("result")), MJ.clean_adjust(b.get("adjust_pct")),
        H.maker_meta(H.get_maker(m[0]))["name"])})),
]


# --- leads (agent L)
# POST /api/makers/<id>/leads/read  {text?: str<=2000, images?: [{data_url}]<=3, ai?: bool}
#   -> {fields, read, ai, missing, notes, masked, cost_inr, capped, size}. Rules first (no cost); AI only when ai is
#   true and required fields are still empty, phones/emails masked, in the factory's own AI pool (budget.py).
@_route("POST", r"/api/makers/([\w-]+)/leads/read")
def h_leads_read(m, body, H):
    import lead_parse
    return lead_parse.read_lead(H, m[0], body or {})
# --- end leads (agent L)

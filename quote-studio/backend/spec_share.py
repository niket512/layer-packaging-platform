"""The final specification a brand sends to a factory: a read-only page at /s/<token>, linked in the WhatsApp
message the brand's Send opens (server.whatsapp_for).

The token is unguessable (128 bits), made on the first link and kept on the brief, so a re-send links the same page,
and the page always shows the brief as it stands now. A whitelist: the box, its spec lines, the size only when the
brand gave it, the brand's logo and pictures, the quantity and the all-in studio price. Never die & plates, the brand's phone number,
the factory's rates or the chat."""
import html
import re
import secrets

import db
from maker_jobs import _box_svg, _dieline_svg, _date

TOKEN_RX = r"[A-Za-z0-9_-]{20,64}"


def link(row):
    """The absolute link to this brief's spec page, making its token on first use. "" when the site has no address."""
    import server
    b = row["data"]
    if not b.get("spec_token"):
        cur = db.brief_get(row["id"])                # the latest copy: never overwrite a newer save
        b = cur["data"]
        b["spec_token"] = secrets.token_urlsafe(16)
        db.brief_put(row["id"], b)
        row["data"] = b
    base = server.site_url()
    return f"{base}/s/{b['spec_token']}" if base else f"/s/{b['spec_token']}"


def _find(token):
    if not re.fullmatch(TOKEN_RX, str(token or "")):
        return None
    r = db.q("select id from briefs where json_extract(data, '$.spec_token') = ?", (token,), one=True)
    return db.brief_get(r["id"]) if r else None


def _mm(d):
    try:
        return " × ".join(f"{float(x):g}" for x in d) + " mm" if d and len(d) == 3 else ""
    except (TypeError, ValueError):
        return ""


def _rs(x, p=0):
    return f"₹{x:,.{p}f}"


def page(token):
    """(status, html bytes) for GET /s/<token>."""
    import server
    e = html.escape
    head = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta name="robots" content="noindex, nofollow"><link rel="stylesheet" href="/q/q.css">')
    row = _find(token)
    en = server.enquiry(row) if row else None
    if not en:
        return 404, (head + "<title>Specification not found</title></head><body><main class=\"q gone\"><h1>"
                     "Specification not found</h1><p>This link is not valid any more. Ask the brand to send the box "
                     "again.</p></main></body></html>").encode()
    b = row["data"]
    eff, _ = server.spec.effective(b)
    g = server.geometry(eff) or {}
    sure = en["size_sure"]
    rows = list(en["rows"])
    if sure and g.get("outer_mm"):                   # the outside size only follows a size the brand gave
        at = next((i + 1 for i, (k, _) in enumerate(rows) if k == "Inside size"), len(rows))
        rows.insert(at, ("Outside size", _mm(g["outer_mm"])))
    dl = "".join(f"<dt>{e(k)}</dt><dd>{e(str(x))}</dd>" for k, x in rows)
    art = ""
    if sure:                                         # no drawing at a size we only guessed
        v = {"outer_mm": g.get("outer_mm"), "segments": g.get("segments") or [], "blank_mm": g.get("blank_mm"),
             "colour": eff.get("board_colour") or "kraft"}
        art = _box_svg(v) + _dieline_svg(v)
    assets = b.get("assets") or {}
    pics = [assets["logo"]] if isinstance(assets.get("logo"), str) and assets["logo"].startswith("/uploads/") else []
    pics += [i.get("url") for i in assets.get("images") or [] if isinstance(i, dict)
             and str(i.get("url") or "").startswith("/uploads/") and i.get("url") not in pics]
    files = "".join(f'<li><a href="{e(x["url"])}" download>{e(x.get("name") or "Artwork")}</a>'
                    f' <span class="note">{x.get("kb") or 0:,} KB</span></li>'
                    for x in (assets.get("files") or []) if str(x.get("url") or "").startswith("/uploads/"))
    # every picture loads with the page (no lazy loading): Save as PDF prints straight away and must include them
    gallery = "".join(f'<a href="{e(u)}" target="_blank" rel="noopener"><img src="{e(u)}" alt="" '
                      f'style="max-height:120px;max-width:180px;border-radius:8px;margin:0 8px 8px 0;'
                      f'border:1px solid #e5e2da;background:#fff"></a>' for u in pics[:13])
    box_p = en.get("box_per")                        # 16 Dec (BRAND_MATRIX F1, F2): box price, each one-time item, the order total
    price = [("Quantity", f"{en['qty']:,} boxes" if en["qty"] else ""),
             ("Box price", f"{_rs(box_p, 2)} a box") if box_p is not None else ("Studio price", f"{_rs(en['per_box'], 2)} a box" if en["per_box"] is not None else ""),
             *[(lbl, f"{_rs(v)} one-time") for lbl, v in (en.get("one_time_items") or [])],
             ("Order total", _rs(en["order"]) if en["order"] else ""),
             ("GST", f"{en['terms']['gst_pct']:g}% extra" if en["terms"].get("gst_pct") is not None else ""),
             ("Ready in", f"{int(en['lead'])} working days after artwork approval" if en["lead"] else "")]
    pl = "".join(f"<dt>{e(k)}</dt><dd>{e(x)}</dd>" for k, x in price if x)
    box = next((x for k, x in en["rows"] if k == "Box"), "Custom box")
    when = _date(en["quoted_at"]) if en["quoted_at"] else ""
    body = f"""<title>Box specification · {e(row['id'])}</title></head><body>
<main class="q">
  <header class="qh"><div><p class="eyebrow">Box specification · for {e(en['name'])}</p><h1>{e(box)}</h1>
    <p class="sub">Ref {e(row['id'])}{' · from ' + e(en['from']) if en['from'] else ''}</p></div>
    <div class="qmeta">{f'<span>Sent {when}</span>' if when else ''}
    <button class="pr" type="button" id="printBtn">Save as PDF</button></div></header>
  <section class="card"><h2>Specification</h2><dl class="kv">{dl}</dl>
    {f'<div class="art">{art}</div>' if art else ''}</section>
  {f'<section class="card"><h2>Logo and pictures</h2><div>{gallery}</div></section>' if gallery else ''}
  {f'<section class="card"><h2>Artwork files</h2><ul>{files}</ul></section>' if files else ''}
  {f'<section class="card"><h2>Order and studio price</h2><dl class="kv">{pl}</dl><p class="note">The price '
   f'Snaplogo Quote Studio showed the brand from your rate card. Please confirm it on WhatsApp.</p></section>'
   if pl else ''}
</main><script src="/q/q.js" defer></script></body></html>"""
    return 200, (head + body).encode()

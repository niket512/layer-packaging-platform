"""Search pages for /suppliers/: the box makers as plain HTML that Google can read.

The finder at /suppliers/ is drawn by app.js from web/suppliers/makers-all.json, so a crawler sees almost nothing.
This module builds, from the same file, the pages a search needs:

GET /robots.txt                       crawl rules and the sitemap address
GET /sitemap.xml                      every indexable page below
GET /suppliers/<city>/                /suppliers/bengaluru/            (3 cities)
GET /suppliers/<type>/                /suppliers/mailer-boxes/         (box types with enough makers)
GET /suppliers/<type>-<city>/         /suppliers/rigid-boxes-mumbai/   (type in city, with enough makers)
GET /suppliers/makers/<slug>/         one page per maker; the slug is the finder's own (?maker=<slug>)
hub_html()                            /suppliers/ itself: the same finder, with a plain directory under it

Only what the maker's own website and our research say is shown. A maker page is indexed only when its About text has
real length; the others keep their link but stay out of search. Phone numbers are not printed: the WhatsApp button
carries the business number, as the finder does.
"""
import html
import json
import re
import unicodedata
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
DATA = WEB / "suppliers" / "makers-all.json"
SITE = "https://studio.snaplogo.in"
MANLINK = "https://manlink.in"      # the brand domain serves the same pages at its root


def site_for(host):
    """The address the pages name for themselves (canonical, sitemap): the host they were asked for."""
    return MANLINK if host in ("manlink.in", "www.manlink.in") else SITE


def hub_of(site):
    return f"{site}/" if site == MANLINK else f"{site}/suppliers/"
MIN_LISTED = 3      # a landing page is made only when it lists at least this many makers
MIN_ABOUT = 80      # characters of About a maker page needs before search may index it

# the city names as the data writes them: slug -> (name in the data, label for titles)
CITIES = {
    "bengaluru": ("Bengaluru", "Bengaluru (Bangalore)"),
    "mumbai": ("Mumbai", "Mumbai"),
    "delhi-ncr": ("Delhi NCR", "Delhi NCR"),
}
# the box types the data uses: key -> (URL slug, heading)
TYPES = {
    "mailer": ("mailer-boxes", "Mailer boxes"),
    "shipping": ("shipping-cartons", "Shipping cartons"),
    "mono": ("mono-cartons", "Mono cartons"),
    "rigid": ("rigid-boxes", "Rigid boxes"),
    "food": ("food-boxes", "Food boxes"),
    "tray_sleeve": ("trays-and-sleeves", "Trays and sleeves"),
    "die_cut": ("die-cut-boxes", "Die-cut boxes"),
    "paper_bag": ("paper-bags", "Paper bags"),
    "inserts": ("box-inserts", "Box inserts"),
    "paper_tube": ("paper-tubes", "Paper tubes"),
}
CAP_FAMILY = {"corrugated": "Corrugated", "mono_carton": "Mono carton", "rigid": "Rigid", "pouch": "Pouches", "all": "Also"}
CSS = """
*{box-sizing:border-box}body{margin:0;font:16px/1.55 "Schibsted Grotesk",ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;
color:#f2f2f4;background:#141416;-webkit-font-smoothing:antialiased}
a{color:#3ecf8a}a:focus-visible{outline:3px solid #3ecf8a;outline-offset:2px}
.wrap{max-width:880px;margin:0 auto;padding:0 20px}
.top{border-bottom:1px solid #2e2e33;background:#1b1b1e}.top .wrap{display:flex;align-items:center;gap:18px;min-height:56px;flex-wrap:wrap}
.logo{color:#f2f2f4;font-weight:700;text-decoration:none;letter-spacing:-.01em}
.top nav{display:flex;gap:16px;margin-left:auto;font-size:14px}.top nav a{color:#a4a4ab;text-decoration:none}
main{padding:28px 20px 40px}
.crumbs{font-size:13px;color:#a4a4ab;margin:0 0 10px}.crumbs a{color:#a4a4ab}
h1{font-size:30px;line-height:1.2;margin:0 0 12px;letter-spacing:-.02em}
h2{font-size:18px;margin:30px 0 10px}
.lede{color:#d6d6dc;margin:0 0 16px;max-width:680px}
.muted{color:#a4a4ab}
.btns{display:flex;gap:10px;flex-wrap:wrap;margin:18px 0 6px}
.btn{display:inline-block;padding:10px 16px;border-radius:10px;background:#27272b;color:#f2f2f4;text-decoration:none;font-weight:600;font-size:14.5px;border:1px solid #2e2e33}
.btn.go{background:#3ecf8a;color:#111113;border-color:#3ecf8a}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:0;padding:0;list-style:none}
.chip{font-size:13px;padding:3px 10px;border-radius:999px;background:#27272b;color:#d6d6dc;text-decoration:none;display:inline-block}
.list{list-style:none;margin:0;padding:0;border-top:1px solid #2e2e33}
.list>li{padding:14px 0;border-bottom:1px solid #2e2e33}
.list>li>.chips{margin-top:8px}
.list .nm{font-weight:600;font-size:16px}.list .nm a{color:#f2f2f4;text-decoration:none}.list .nm a:hover{text-decoration:underline}
.list .meta{font-size:13.5px;color:#a4a4ab;margin:2px 0 6px}
.facts{display:grid;grid-template-columns:auto 1fr;gap:6px 18px;margin:0 0 6px;font-size:15px}
.facts dt{color:#a4a4ab}.facts dd{margin:0}
.about p{margin:0 0 10px;color:#d6d6dc;max-width:700px}
.note{font-size:13px;color:#a4a4ab;border-top:1px solid #2e2e33;margin-top:30px;padding-top:14px}
footer{border-top:1px solid #2e2e33;padding:18px 20px 28px;color:#a4a4ab;font-size:13px;max-width:880px;margin:0 auto}
"""


def _slug(text):
    """The finder's own slug (app.js slugOf): name and city, lower case, one dash between runs of other characters."""
    s = unicodedata.normalize("NFKD", text).lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def _esc(x):
    return html.escape(str(x), quote=True)


def _makes(m, key):
    v = (m.get("types") or {}).get(key)
    return bool(v) and (bool(v.get("stated")) or v.get("v") is not None)


def _paragraphs(text):
    return [p.strip() for p in re.split(r"\s*\|\s*", text) if p.strip()][:4]


def _first_sentence(text, limit=155):
    flat = " ".join(text.split())
    if len(flat) <= limit:
        return flat
    return flat[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _cap_label(key):
    fam, _, rest = key.partition(".")
    label = CAP_FAMILY.get(fam, fam.replace("_", " ").capitalize())
    return f"{label}: {rest.replace('_', ' ')}" if rest else label


def _moq(m):
    moq = m.get("moq")
    if isinstance(moq, dict) and moq.get("stated") and isinstance(moq.get("v"), (int, float)) and moq["v"] > 0:
        return int(moq["v"])
    return None


def _chips(items):
    return f"<ul class=\"chips\">{''.join(f'<li class=\"chip\">{_esc(i)}</li>' for i in items)}</ul>"


@lru_cache(maxsize=1)
def _load():
    """The makers with their page facts, the landing pages, and the lookups the pages need. Read once per process."""
    makers = json.loads(DATA.read_text(encoding="utf-8"))["makers"]
    for m in makers:
        m["_slug"] = _slug(f"{m['name']} {m['city']}")
        d = m.get("details")
        about = d.get("about") if isinstance(d, dict) else None
        m["_about"] = (about or "").strip() if isinstance(about, str) else ""
        m["_indexable"] = len(m["_about"]) >= MIN_ABOUT
        m["_types"] = [k for k in TYPES if _makes(m, k)]
        m["_city"] = next(c for c, (data, _) in CITIES.items() if data == m["city"])
    by_city = {c: [m for m in makers if m["_city"] == c] for c in CITIES}
    landing = {}                                    # URL slug -> {kind, city?, type?, makers}
    for c in CITIES:
        if len(by_city[c]) >= MIN_LISTED:
            landing[c] = {"kind": "city", "city": c, "makers": by_city[c]}
    for t, (tslug, _) in TYPES.items():
        rows = [m for m in makers if t in m["_types"]]
        if len(rows) >= MIN_LISTED:
            landing[tslug] = {"kind": "type", "type": t, "makers": rows}
    for c in CITIES:
        for t, (tslug, _) in TYPES.items():
            rows = [m for m in by_city[c] if t in m["_types"]]
            if len(rows) >= MIN_LISTED:
                landing[f"{tslug}-{c}"] = {"kind": "combo", "type": t, "city": c, "makers": rows}
    return {"makers": makers, "landing": landing, "by_slug": {m["_slug"]: m for m in makers}, "by_city": by_city}


def _city_label(c):
    return CITIES[c][1]


def _landing_copy(spec):
    """(page title, meta description, heading, lede, crumb list) for one landing page."""
    n = len(spec["makers"])
    if spec["kind"] == "city":
        city = _city_label(spec["city"])
        return (f"Box manufacturers in {city}", f"Box makers in {city}: {n} listed with what they make, minimum orders "
                f"and certificates. Message any of them on WhatsApp free.", f"Box manufacturers in {city}",
                f"{n} makers in {city} list their box work on their own websites. Open a profile to see what they make, "
                f"their minimum order and certificates, then message them on WhatsApp.",
                [("Box makers", "/suppliers/"), (city, None)])
    label = TYPES[spec["type"]][1]
    if spec["kind"] == "type":
        where = "Bengaluru, Mumbai and Delhi NCR"
        return (f"{label} manufacturers in {where}", f"{n} makers of {label.lower()} in {where}. Compare their capabilities, "
                f"minimum orders and certificates, then message them on WhatsApp free.", f"{label} manufacturers in {where}",
                f"{n} makers list {label.lower()} in Bengaluru, Mumbai or Delhi NCR. Open a profile to see what each one "
                f"makes, then message the ones that fit your box.",
                [("Box makers", "/suppliers/"), (label, None)])
    city = _city_label(spec["city"])
    return (f"{label} manufacturers in {city}", f"{n} makers of {label.lower()} in {city}. See what each makes, its minimum "
            f"order and certificates, then message them on WhatsApp free.", f"{label} manufacturers in {city}",
            f"{n} makers in {city} list {label.lower()}. Open a profile to see what each one makes, its minimum order and "
            f"certificates, then message them on WhatsApp.",
            [("Box makers", "/suppliers/"), (label, f"/suppliers/{TYPES[spec['type']][0]}/"), (city, None)])


def _related(slug, spec):
    """Links from a landing page to the pages around it: the same type in other cities, the other types here."""
    landing = _load()["landing"]
    groups = []
    if spec["kind"] == "city":
        c = spec["city"]
        groups.append(("Box types in " + _city_label(c), [(TYPES[t][1], f"{TYPES[t][0]}-{c}") for t in TYPES
                                                         if f"{TYPES[t][0]}-{c}" in landing]))
        groups.append(("Other cities", [(_city_label(o), o) for o in CITIES if o != c and o in landing]))
    elif spec["kind"] == "type":
        t = spec["type"]
        groups.append(("By city", [(_city_label(c), f"{TYPES[t][0]}-{c}") for c in CITIES
                                   if f"{TYPES[t][0]}-{c}" in landing]))
        groups.append(("Other box types", [(TYPES[o][1], TYPES[o][0]) for o in TYPES
                                           if o != t and TYPES[o][0] in landing]))
    else:
        t, c = spec["type"], spec["city"]
        groups.append(("Same box type, other cities", [(_city_label(o), f"{TYPES[t][0]}-{o}") for o in CITIES
                                                       if o != c and f"{TYPES[t][0]}-{o}" in landing]))
        groups.append((f"Other box types in {_city_label(c)}", [(TYPES[o][1], f"{TYPES[o][0]}-{c}") for o in TYPES
                                                               if o != t and f"{TYPES[o][0]}-{c}" in landing]))
    out = []
    for head, links in groups:
        if links:
            chips = "".join(f'<li><a class="chip" href="/suppliers/{_esc(s)}/">{_esc(name)}</a></li>' for name, s in links)
            out.append(f"<h2>{_esc(head)}</h2><ul class=\"chips\">{chips}</ul>")
    return "".join(out)


def _maker_li(m, with_city=False):
    bits = [m.get("area") or "", m["city"] if with_city else "", f"Since {m['since']}" if m.get("since") else ""]
    moq = _moq(m)
    if moq:
        bits.append(f"Minimum {moq:,} pieces")
    meta = " · ".join(b for b in bits if b)
    types = [TYPES[k][1] for k in m["_types"]][:4]
    return (f"<li><div class=\"nm\"><a href=\"/suppliers/makers/{_esc(m['_slug'])}/\">{_esc(m['name'])}</a></div>"
            f"<div class=\"meta\">{_esc(meta)}</div>" + (_chips(types) if types else "") + "</li>")


def _shell(title, desc, body, canonical, robots, ld):
    scripts = "".join(
        '<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False).replace("</", "<\\/") + "</script>"
        for x in ld)
    return (
        "<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
        f"<title>{_esc(title)} · Manlink</title>\n"
        f"<meta name=\"description\" content=\"{_esc(desc)}\">\n"
        f"<meta name=\"robots\" content=\"{robots}\">\n"
        f"<link rel=\"canonical\" href=\"{_esc(canonical)}\">\n"
        f"<meta property=\"og:title\" content=\"{_esc(title)}\">\n"
        f"<meta property=\"og:description\" content=\"{_esc(desc)}\">\n"
        f"<meta property=\"og:url\" content=\"{_esc(canonical)}\">\n"
        "<meta property=\"og:type\" content=\"website\">\n"
        "<meta name=\"theme-color\" content=\"#141416\">\n"
        f"<style>{CSS}</style>\n{scripts}\n</head>\n<body>\n"
        "<header class=\"top\"><div class=\"wrap\">"
        "<a class=\"logo\" href=\"https://snaplogo.in/\">manlink</a>"
        "<nav><a href=\"/suppliers/\">Box makers</a><a href=\"/find/\">Instant quotes</a></nav>"
        "</div></header>\n"
        f"<main class=\"wrap\">{body}</main>\n"
        "<footer>Listed from each maker's own website and Manlink's research. Ask the maker to confirm details before "
        "you order. Manlink is free for brands and takes no commission.</footer>\n"
        "</body>\n</html>\n")


def _crumb_html(crumbs):
    parts = [f'<a href="{_esc(href)}">{_esc(name)}</a>' if href else _esc(name) for name, href in crumbs]
    return f"<p class=\"crumbs\">{' › '.join(parts)}</p>"


def _landing_page(slug, spec, site=SITE):
    title, desc, heading, lede, crumbs = _landing_copy(spec)
    rows = sorted(spec["makers"], key=lambda m: (m.get("name") or "").lower())
    canonical = f"{site}/suppliers/{slug}/"
    body = (
        _crumb_html(crumbs)
        + f"<h1>{_esc(heading)}</h1><p class=\"lede\">{_esc(lede)}</p>"
        + "<div class=\"btns\"><a class=\"btn go\" href=\"/suppliers/\">Find the right maker</a>"
          "<a class=\"btn\" href=\"/find/\">Get instant quotes</a></div>"
        + f"<h2>Makers</h2><ol class=\"list\">{''.join(_maker_li(m, with_city=spec['kind'] == 'type') for m in rows)}</ol>"
        + _related(slug, spec)
    )
    ld = [
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name,
             "item": f"{site}{href}" if href else canonical}
            for i, (name, href) in enumerate(crumbs)]},
        {"@context": "https://schema.org", "@type": "ItemList", "name": heading, "numberOfItems": len(rows),
         "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": m["name"],
                              "url": f"{site}/suppliers/makers/{m['_slug']}/"} for i, m in enumerate(rows)]},
    ]
    return 200, _shell(title, desc, body, canonical, "index,follow", ld)


def _maker_page(m, site=SITE):
    d = m.get("details") if isinstance(m.get("details"), dict) else {}
    canonical = f"{site}/suppliers/makers/{m['_slug']}/"
    city_url = f"/suppliers/{m['_city']}/"
    types = [TYPES[k][1] for k in m["_types"]]
    caps = [_cap_label(k) for k in ((m.get("caps") or {}).get("Y") or [])][:14]
    certs = [c for c in (d.get("certs") or m.get("certs") or []) if isinstance(c, str)][:10]
    products = [p for p in (d.get("products") or []) if isinstance(p, str)][:12]
    services = [s for s in (d.get("services") or []) if isinstance(s, str)][:10]
    title = f"{m['name']} · Box manufacturer in {m['city']}"
    desc = (_first_sentence(m["_about"]) if m["_about"] else
            f"{m['name']}, box maker in {m['city']}. Box types, minimum order and certificates on Manlink.")
    facts = [("Based in", ", ".join(x for x in [m.get("area"), m["city"]] if x))]
    if m.get("since"):
        facts.append(("Since", str(m["since"])))
    if _moq(m):
        facts.append(("Minimum order", f"{_moq(m):,} pieces"))
    website = str(m.get("website") or "")
    buttons = []
    if m.get("whatsapp"):
        buttons.append(f"<a class=\"btn go\" href=\"https://wa.me/91{_esc(m['whatsapp'])}\" rel=\"noopener\">Message on WhatsApp</a>")
    buttons.append(f"<a class=\"btn\" href=\"/suppliers/?maker={_esc(m['_slug'])}\">Open in the finder</a>")
    if website.startswith("http"):
        buttons.append(f"<a class=\"btn\" href=\"{_esc(website)}\" rel=\"nofollow noopener\">Website</a>")
    about = "".join(f"<p>{_esc(p)}</p>" for p in _paragraphs(m["_about"]))
    sections = [
        ("Makes", _chips(types) if types else ""),
        ("About", f"<div class=\"about\">{about}</div>" if about else ""),
        ("Capabilities", _chips(caps) if caps else ""),
        ("Products", _chips(products) if products else ""),
        ("Services", _chips(services) if services else ""),
        ("Certifications", _chips(certs) if certs else ""),
    ]
    body = [
        _crumb_html([("Box makers", "/suppliers/"), (m["city"], city_url), (m["name"], None)]),
        f"<h1>{_esc(m['name'])}</h1>",
        "<dl class=\"facts\">" + "".join(f"<dt>{_esc(k)}</dt><dd>{_esc(v)}</dd>" for k, v in facts) + "</dl>",
        f"<div class=\"btns\">{''.join(buttons)}</div>",
    ]
    body += [f"<h2>{h}</h2>{inner}" for h, inner in sections if inner]
    alike = [o for o in _load()["by_city"][m["_city"]]
             if o is not m and set(o["_types"]) & set(m["_types"])][:6]
    if alike:
        body.append("<h2>Other makers in " + _esc(m["city"]) + "</h2><ol class=\"list\">"
                    + "".join(_maker_li(o) for o in alike) + "</ol>")
    body.append("<p class=\"note\">Details come from the maker's own website and Manlink's research. Ask the maker to "
                "confirm them, and their price and lead time, before you order.</p>")
    address = {"@type": "PostalAddress", "addressLocality": m["city"], "addressCountry": "IN"}
    if m.get("area"):
        address["streetAddress"] = m["area"]
    org = {"@context": "https://schema.org", "@type": "Organization", "name": m["name"], "url": canonical,
           "address": address, "description": desc}
    if website.startswith("http"):
        org["sameAs"] = [website]
    if m.get("since"):
        org["foundingDate"] = str(m["since"])
    ld = [
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Box makers", "item": f"{site}/suppliers/"},
            {"@type": "ListItem", "position": 2, "name": m["city"], "item": f"{site}{city_url}"},
            {"@type": "ListItem", "position": 3, "name": m["name"], "item": canonical}]},
        org,
    ]
    robots = "index,follow" if m["_indexable"] else "noindex,follow"
    return 200, _shell(title, desc, "".join(body), canonical, robots, ld), robots


def page(path, site=SITE):
    """(status, html, robots) for a /suppliers/ search page, or None when the path is not one of them."""
    m = re.fullmatch(r"/suppliers/makers/([a-z0-9-]+)/?", path)
    if m:
        maker = _load()["by_slug"].get(m.group(1))
        return _maker_page(maker, site) if maker else None
    m = re.fullmatch(r"/suppliers/([a-z0-9-]+)/?", path)
    if m and m.group(1) in _load()["landing"]:
        code, body = _landing_page(m.group(1), _load()["landing"][m.group(1)], site)
        return code, body, "index,follow"
    return None


def sitemap(site=SITE):
    """The XML sitemap: the hub, every landing page, and every maker page search may index."""
    data = _load()
    lastmod = datetime.fromtimestamp(DATA.stat().st_mtime, timezone.utc).strftime("%Y-%m-%d")
    urls = [hub_of(site)]
    urls += [f"{site}/suppliers/{slug}/" for slug in data["landing"]]
    urls += [f"{site}/suppliers/makers/{m['_slug']}/" for m in data["makers"] if m["_indexable"]]
    rows = "".join(f"  <url><loc>{_esc(u)}</loc><lastmod>{lastmod}</lastmod></url>\n" for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + rows + "</urlset>\n")


ROBOTS = f"""User-agent: *
Allow: /suppliers/
Disallow: /api/
Disallow: /admin/
Disallow: /uploads/
Disallow: /q/
Disallow: /s/
Disallow: /find/r/

Sitemap: {SITE}/sitemap.xml
"""


def robots(site=SITE):
    return ROBOTS.replace(f"Sitemap: {SITE}/sitemap.xml", f"Sitemap: {site}/sitemap.xml")


def hub_html(text, site=SITE):
    """/suppliers/ itself: the finder stays as it is. Its head gets the search description and canonical, and under the
    finder a plain directory of the city and box-type pages, so a crawler can walk from the hub to each of them."""
    data = _load()
    # the same count the finder shows (app.js fitting('all')): any box type listed, stated or likely
    total = sum(1 for m in data["makers"] if any(t in m["types"] for t in TYPES))
    text = text.replace('data-count="all"></span>', f'data-count="all">{total}</span>', 1)     # the count, before any script runs
    desc = (f"{total} box makers in Bengaluru, Mumbai and Delhi NCR: compare what each makes, minimum orders and "
            f"certificates. Free for brands, no commission.")
    head = (f'<meta name="description" content="{_esc(desc)}">\n'
            '<meta name="robots" content="index,follow">\n'
            f'<link rel="canonical" href="{hub_of(site)}">\n'
            '<meta property="og:title" content="Box manufacturers in Bengaluru, Mumbai and Delhi NCR · Manlink">\n'
            f'<meta property="og:description" content="{_esc(desc)}">\n'
            f'<meta property="og:url" content="{hub_of(site)}">\n'
            '<meta property="og:type" content="website">\n'
            '<meta property="og:site_name" content="Manlink">\n'
            '<meta name="twitter:card" content="summary">\n'
            '<script type="application/ld+json">' + json.dumps({
                "@context": "https://schema.org", "@type": "WebSite", "name": "Manlink",
                "url": f"{hub_of(site)}", "description": desc}, ensure_ascii=False).replace("</", "<\\/") + "</script>\n")
    text = text.replace("</title>", "</title>\n" + head, 1)
    cities = [f'<li><a class="chip" href="/suppliers/{c}/">{_esc(CITIES[c][1])}</a></li>' for c in CITIES if c in data["landing"]]
    types = [f'<li><a class="chip" href="/suppliers/{TYPES[t][0]}/">{_esc(TYPES[t][1])}</a></li>'
             for t in TYPES if TYPES[t][0] in data["landing"]]
    directory = ('<nav class="seo-dir" aria-label="Browse box makers" style="max-width:880px;margin:0 auto;padding:8px 20px 40px;'
                 'font:14px/1.5 \'Instrument Sans\',system-ui,sans-serif;color:#47524D">'
                 '<h2 style="font-size:16px;color:#141A17;margin:18px 0 8px">Box makers by city</h2>'
                 f'<ul class="chips" style="display:flex;flex-wrap:wrap;gap:6px;list-style:none;padding:0">{"".join(cities)}</ul>'
                 '<h2 style="font-size:16px;color:#141A17;margin:18px 0 8px">Box makers by type</h2>'
                 f'<ul class="chips" style="display:flex;flex-wrap:wrap;gap:6px;list-style:none;padding:0">{"".join(types)}</ul>'
                 "</nav>\n")
    return text.replace("</body>", directory + "</body>", 1)

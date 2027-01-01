"""The manufacturers directory's search pages (/manufacturers/): the filter page as plain HTML that Google can read, the
filter addresses that search may index, the sitemap and the robots file.

GET /manufacturers/                   the filter page: its count, first cards and a link to every indexable filter in the HTML
GET /manufacturers/?city=Mumbai       a city, a box type, or a box type in a city (one value each): indexed, with its own
                                      title, heading, description and canonical. Any other filter is noindex and names
                                      /manufacturers/ as its canonical
GET /sitemap.xml                      the manufacturers page and each indexable filter address
GET /robots.txt                       crawl rules and the sitemap address
filter_redirect()                     the old city and box-type addresses, which now redirect to their filter

Only what the maker's own website and our research say is shown. Phone numbers are not printed: the WhatsApp button
carries the business number.
"""
import html
import json
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
DATA = WEB / "manufacturers" / "makers-all.json"
SITE = "https://studio.snaplogo.in"
MANLINK = "https://manlink.in"      # the brand domain serves the same pages at its root

MIN_LISTED = 3      # a landing page is made only when it lists at least this many makers
TITLE_MAX = 60      # a <title> stays within this; the "· Manlink" suffix is dropped when the whole would not fit
TRACKING = re.compile(r"utm_[a-z_]+|gclid|fbclid|msclkid")
# the settings the filter page writes into its address (web/manufacturers/app.js readUrl and syncUrl)
FILTER_KEYS = {"city", "type", "cert", "staff", "order", "rating", "q", "sort"}
FILTER_SORTS = {"rating", "moq", "name"}
CITY_NAMES = {"Bengaluru", "Mumbai", "Delhi NCR"}
# the link style of the directory links under the filter page: the site's chips, which these pages do not load
CHIP = ("display:inline-block;padding:5px 11px;border:1px solid #E2DAC0;border-radius:999px;background:#fff;"
        "color:#141A17;text-decoration:none;font:13px/1.4 'Instrument Sans',system-ui,sans-serif")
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
# the page's own look when it is not found: the dark studio pages' palette
CSS = """
*{box-sizing:border-box}body{margin:0;font:16px/1.55 "Schibsted Grotesk",ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;
color:#f2f2f4;background:#141416;-webkit-font-smoothing:antialiased}
a{color:#3ecf8a}a:focus-visible{outline:3px solid #3ecf8a;outline-offset:2px}
.wrap{max-width:880px;margin:0 auto;padding:0 20px}
.top{border-bottom:1px solid #2e2e33;background:#1b1b1e}.top .wrap{display:flex;align-items:center;gap:18px;min-height:56px;flex-wrap:wrap}
.logo{color:#f2f2f4;font-weight:700;text-decoration:none;letter-spacing:-.01em}
.top nav{display:flex;gap:16px;margin-left:auto;font-size:14px}.top nav a{color:#a4a4ab;text-decoration:none}
main{padding:28px 20px 40px}
h1{font-size:30px;line-height:1.2;margin:0 0 12px;letter-spacing:-.02em}
.lede{color:#d6d6dc;margin:0 0 16px;max-width:680px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:0;padding:0;list-style:none}
.chip{font-size:13px;padding:3px 10px;border-radius:999px;background:#27272b;color:#d6d6dc;text-decoration:none;display:inline-block}
footer{position:static;border-top:1px solid transparent;padding:18px 20px 28px;color:#a4a4ab;font-size:13px;max-width:880px;margin:24px auto 0}
"""


ABOUT = [
    "Manlink lists box manufacturers in Bengaluru, Mumbai and Delhi NCR. Each listing shows what the maker says it makes, "
    "its minimum order where one is stated, the standard certificates it names and where it is based.",
    "A maker is listed from its own website and public listings. Where a maker does not state a minimum order or a "
    "certificate, that field is left empty rather than guessed. A listing is not a certificate, so confirm prices, "
    "lead times and details with the maker before you order.",
    "Use a maker's WhatsApp button, where one is shown, to message it directly. Say which box you need, with its size, "
    "quantity and finish, and ask for a price and a lead time. A maker appears under each box type it names, and a city "
    "has a page for a box type only when it has at least three makers for it.",
    "Each count is the number of makers listed in a city, and how many of those list at least one box type. This "
    "directory covers these three metro areas only. It does not list makers elsewhere in India.",
]


def _slug(text):
    """The finder's own slug (app.js slugOf): name and city, lower case, one dash between runs of other characters."""
    s = unicodedata.normalize("NFKD", text).lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def _esc(x):
    return html.escape(str(x), quote=True)


def hub_of(site):
    """The directory's home: manlink.in's root. The studio address has no directory home of its own."""
    return f"{site}/"


def site_for(host):
    """The address the pages name for themselves (canonical, sitemap): the host they were asked for."""
    return MANLINK if host in ("manlink.in", "www.manlink.in") else SITE


def _makes(m, key):
    v = (m.get("types") or {}).get(key)
    return bool(v) and (bool(v.get("stated")) or v.get("v") is not None)


def _boxes(m):
    """Whether the listing names at least one box type. This is the one count every page uses: the filter page, its
    landing pages and the sitemap."""
    return any(t in (m.get("types") or {}) for t in TYPES)


def _moq(m):
    moq = m.get("moq")
    if isinstance(moq, dict) and moq.get("stated") and isinstance(moq.get("v"), (int, float)) and moq["v"] > 0:
        return int(moq["v"])
    return None


def _chips(items):
    return f"<ul class=\"chips\">{''.join(f'<li class=\"chip\">{_esc(i)}</li>' for i in items)}</ul>"


@lru_cache(maxsize=1)
def _load():
    """The makers, and the filter addresses that have a page: a city, a box type, or a box type in a city, each
    listing at least MIN_LISTED makers. Read once per process."""
    raw = json.loads(DATA.read_text(encoding="utf-8"))
    makers = raw["makers"]
    for m in makers:
        m["_slug"] = _slug(f"{m['name']} {m['city']}")         # the slug the profile links use (the directory's slugOf)
        m["_types"] = [k for k in TYPES if _makes(m, k)]
        m["_city"] = next(c for c, (data, _) in CITIES.items() if data == m["city"])
        m["_boxes"] = _boxes(m)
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
    return {"makers": makers, "landing": landing, "by_slug": {m["_slug"]: m for m in makers}, "built": raw.get("built", "")}


def _city_label(c):
    return CITIES[c][1]


def _city_filter(c):
    """A city's address: the filter page for that city."""
    return "/manufacturers/?city=" + quote(CITIES[c][0])


def _type_filter(t, c=None):
    """A box type's address: the filter page for that type, and for that city when one is given."""
    return f"/manufacturers/?type={t}" + (f"&city={quote(CITIES[c][0])}" if c else "")


def _page_title(core):
    """The <title>: the page's own title, with '· Manlink' after it when the whole fits in TITLE_MAX characters."""
    full = f"{core} · Manlink"
    return full if len(full) <= TITLE_MAX else core


def _landing_copy(spec):
    """(page title, meta description, heading) for an indexable filter: a city, a box type, or a box type in a city."""
    n = len(spec["makers"])
    if spec["kind"] == "city":
        city = _city_label(spec["city"])
        k = sum(1 for m in spec["makers"] if m["_boxes"])          # the same count as the filter page
        return (f"Box manufacturers in {city}", f"Box makers in {city}: {n} listed, {k} list a box type. Compare them on "
                f"what they make, minimum order and certificates. Free to message.", f"Box manufacturers in {city}")
    label = TYPES[spec["type"]][1]
    if spec["kind"] == "type":
        where = "Bengaluru, Mumbai and Delhi NCR"
        short = f"{label} manufacturers in Bengaluru, Mumbai, Delhi NCR"
        short = short if len(short) <= TITLE_MAX else f"{label} makers in Bengaluru, Mumbai, Delhi NCR"
        return (short, f"{n} makers of {label.lower()} in {where}. Compare their capabilities, "
                f"minimum orders and certificates, then message them on WhatsApp free.", f"{label} manufacturers in {where}")
    city = _city_label(spec["city"])
    return (f"{label} manufacturers in {city}", f"{n} makers of {label.lower()} in {city}. See what each makes, its minimum "
            f"order and certificates, then message them on WhatsApp free.", f"Find {label.lower()} manufacturers in {city}")


def _maker_li(m, with_city=False):
    bits = [m.get("area") or "", m["city"] if with_city else "", f"Since {m['since']}" if m.get("since") else ""]
    moq = _moq(m)
    if moq:
        bits.append(f"Minimum {moq:,} pieces")
    meta = " · ".join(b for b in bits if b)
    types = [TYPES[k][1] for k in m["_types"]][:4]
    return (f"<li><div class=\"nm\">{_esc(m['name'])}</div>"
            f"<div class=\"meta\">{_esc(meta)}</div>" + (_chips(types) if types else "") + "</li>")


def _shell(title, desc, body, canonical, robots):
    return (
        "<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
        f"<title>{_esc(_page_title(title))}</title>\n"
        f"<meta name=\"description\" content=\"{_esc(desc)}\">\n"
        f"<meta name=\"robots\" content=\"{robots}\">\n"
        f"<link rel=\"canonical\" href=\"{_esc(canonical)}\">\n"
        "<meta name=\"theme-color\" content=\"#141416\">\n"
        f"<style>{CSS}</style>\n</head>\n<body>\n"
        "<header class=\"top\"><div class=\"wrap\">"
        "<a class=\"logo\" href=\"/\">manlink</a>"
        "<nav><a href=\"/manufacturers/\">Manufacturers</a></nav>"
        "</div></header>\n"
        f"<main class=\"wrap\">{body}</main>\n"
        "<footer>Listed from each maker's own website and Manlink's research. Ask the maker to confirm details before "
        "you order. Manlink is free for brands and takes no commission.</footer>\n"
        "</body>\n</html>\n")


def filter_redirect(path):
    """The filter page that an old city or box-type address (/suppliers/mumbai/, /suppliers/mailer-boxes/,
    /suppliers/mailer-boxes-mumbai/) now points to. Only an address whose page existed redirects; None for any other."""
    m = re.fullmatch(r"/suppliers/([a-z0-9-]+)/?", path)
    spec = _load()["landing"].get(m.group(1)) if m else None
    if spec is None:
        return None
    return _type_filter(spec["type"], spec.get("city")) if "type" in spec else _city_filter(spec["city"])


def filter_query_ok(query):
    """The filter page takes the settings it writes into its own address (type, city, certificate, team size, order,
    rating, search text, sort) and ad tags, which it ignores. Any other name, or a value that cannot be one of these,
    is an address that does not exist (M4). A type the page does not know is ignored by the page, not an error."""
    for key, values in query.items():
        if TRACKING.fullmatch(key):
            continue
        if key not in FILTER_KEYS:
            return False
        for v in values:
            if key == "city" and v not in CITY_NAMES:
                return False
            if key == "type" and not re.fullmatch(r"[a-z_]{1,40}", v):
                return False
            if key in ("cert", "staff") and not re.fullmatch(r"[^<>\"'&]{1,60}", v):
                return False
            if key in ("order", "rating") and not re.fullmatch(r"[0-9.]{1,6}", v):
                return False
            if key == "q" and (len(v) > 80 or re.search(r"[<>\"']", v)):
                return False
            if key == "sort" and v not in FILTER_SORTS:
                return False
    return True


def _city_slug(name):
    return next((c for c, (n, _) in CITIES.items() if n == name), None)


def filter_spec(query):
    """The landing page an indexable filter address matches: ?type=, ?city= or both, one value each, and only when that
    page exists. Every other filter address is noindex and names the plain address as canonical (H3)."""
    keys = {k for k in query if not TRACKING.fullmatch(k)}
    if not keys or not keys <= {"type", "city"} or any(len(query[k]) != 1 for k in keys):
        return None
    t = query["type"][0] if "type" in keys else None
    c = _city_slug(query["city"][0]) if "city" in keys else None
    if ("type" in keys and t not in TYPES) or ("city" in keys and c is None):
        return None
    slug = f"{TYPES[t][0]}-{c}" if t and c else TYPES[t][0] if t else c
    return slug if slug in _load()["landing"] else None


def _filter_keys(query):
    return {k for k in query if not TRACKING.fullmatch(k)}


def filter_indexable(query):
    """True for the manufacturers page itself and for a city, box-type or city-and-type filter; every other filter is
    noindex. Ad tags do not count as a filter."""
    return not _filter_keys(query) or filter_spec(query) is not None


def _ranked(rows):
    return sorted((m for m in rows if m["_boxes"]),
                  key=lambda m: (-(m.get("rating") or 0), -(m.get("reviews") or 0), (m.get("name") or "").lower()))


def filter_html(text, site=SITE, query=None):
    """/manufacturers/ with its count, its first 24 makers and a link to every city and box-type page in the HTML, so a
    crawler can read them without the script. The script still draws the full list once the feed loads. An indexable
    filter (filter_spec) gets the landing page's title, description and heading, and names itself as canonical. Any other
    filter address stays noindex and names the plain address as canonical (H3)."""
    data = _load()
    query = query or {}
    slug = filter_spec(query)
    if slug:
        spec = data["landing"][slug]
        title, desc, heading = _landing_copy(spec)
        path = _type_filter(spec["type"], spec.get("city")) if "type" in spec else _city_filter(spec["city"])
        rows = _ranked(spec["makers"])
        where = _city_label(spec["city"]) if "city" in spec else "Bengaluru, Mumbai and Delhi NCR"
        count = f"{len(rows):,} makers with a packaging type in {where}"
        text = text.replace("<title>Packaging manufacturers by city and type · Manlink</title>",
                            f"<title>{_esc(_page_title(title))}</title>", 1)
        text = text.replace("<h1>Find packaging manufacturers across India</h1>", f"<h1>{_esc(heading)}</h1>", 1)
        head = (f'<link rel="canonical" href="{_esc(site + path)}">\n<meta name="robots" content="index,follow">\n'
                f'<meta name="description" content="{_esc(desc)}">\n')
    else:
        rows = _ranked(data["makers"])
        count = f"{len(rows):,} makers with a packaging type in Bengaluru, Mumbai and Delhi NCR"
        robots = "index,follow" if filter_indexable(query) else "noindex,follow"
        desc = (f"{len(rows):,} makers with a packaging type in Bengaluru, Mumbai and Delhi NCR. Compare what each makes, "
                f"minimum order and certificates, then message them on WhatsApp free.")
        head = (f'<link rel="canonical" href="{_esc(site)}/manufacturers/">\n<meta name="robots" content="{robots}">\n'
                f'<meta name="description" content="{_esc(desc)}">\n')
    text = text.replace('data-count="boxes"></p>', f'data-count="boxes">{count}</p>', 1)
    cards = "".join(_maker_li(m, with_city=True) for m in rows[:24])
    text = text.replace('id="list"></ol>', f'id="list">{cards}</ol>', 1)
    text = text.replace("</main>", _group_nav(_landing_groups(data), "Browse makers", "margin:28px 0 0") + "</main>", 1)
    return text.replace("</title>", "</title>\n" + head, 1)


def sitemap(site=SITE):
    """The XML sitemap: the manufacturers page and each filter address that search may index (a city, a box type, or a
    box type in a city), and on manlink.in its home. lastmod is the date the maker data was built (its "built" field),
    the one real date the site has for these pages; the file's modified time is not used (M7)."""
    data = _load()
    urls = [hub_of(site)] if site == MANLINK else []
    urls.append(f"{site}/manufacturers/")
    for spec in data["landing"].values():
        urls.append(site + (_type_filter(spec["type"], spec.get("city")) if "type" in spec else _city_filter(spec["city"])))
    built = data.get("built") or ""
    lastmod = f"<lastmod>{_esc(built)}</lastmod>" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", built) else ""
    rows = "".join(f"  <url><loc>{_esc(u)}</loc>{lastmod}</url>\n" for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + rows + "</urlset>\n")


def llms(site=SITE):
    """/llms.txt: what the directory is, and its filter pages, for AI tools and crawlers (llmstxt.org). The titles are the
    filter pages' own, so the list matches the sitemap."""
    data = _load()
    lines = ["# Manlink", "",
             "> Manlink lists packaging manufacturers in Bengaluru, Mumbai and Delhi NCR, India. Describe what you need, "
             "compare makers by what they make, minimum order and certificates, and message them on WhatsApp.", "",
             "## Filter pages", ""]
    for spec in data["landing"].values():
        title, _, _ = _landing_copy(spec)
        path = _type_filter(spec["type"], spec.get("city")) if "type" in spec else _city_filter(spec["city"])
        lines.append(f"- [{title}]({site}{path})")
    lines += ["", "## Optional", "", f"- [All makers]({site}/manufacturers/): every listed maker, with filters by city and box type"]
    return "\n".join(lines) + "\n"


ROBOTS = f"""User-agent: *
Allow: /manufacturers/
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


def _landing_groups(data):
    """The filter pages that exist, grouped for a reader: (heading, [(label, address)]) for the cities, the box types,
    and each box type in each city."""
    land = data["landing"]
    cities = [(_city_label(c), _city_filter(c)) for c in CITIES if c in land]
    types = [(TYPES[t][1], _type_filter(t)) for t in TYPES if TYPES[t][0] in land]
    combos = [(f"{TYPES[t][1]} in {_city_label(c)}", _type_filter(t, c))
              for c in CITIES for t in TYPES if f"{TYPES[t][0]}-{c}" in land]
    return [("Makers by city", cities), ("Makers by box type", types), ("Makers by box type and city", combos)]


def _group_nav(groups, label, style):
    body = "".join(f'<h2 style="font-size:16px;color:#141A17;margin:18px 0 8px">{_esc(h)}</h2>'
                   f'<ul class="chips" style="display:flex;flex-wrap:wrap;gap:6px;list-style:none;padding:0">'
                   + "".join(f'<li><a class="chip" href="{_esc(href)}" style="{CHIP}">{_esc(name)}</a></li>' for name, href in links)
                   + "</ul>"
                   for h, links in groups if links)
    return f'<nav class="seo-dir" aria-label="{_esc(label)}" style="{style}">{body}</nav>'


def known_maker(raw):
    """The maker slug a finder link names, when the directory lists that maker; otherwise None (H2)."""
    slug = str(raw).strip().lower()
    return slug if slug in _load()["by_slug"] else None


def _directory_html(data):
    """The block under the finder on /suppliers/: what the directory is, then its city and box-type pages."""
    font = "font:14px/1.5 'Instrument Sans',system-ui,sans-serif;color:#47524D"
    about = "".join(f"<p>{_esc(p)}</p>" for p in ABOUT)
    intro = (f'<section class="seo-dir" aria-label="About this directory" style="max-width:880px;margin:0 auto;'
             f'padding:8px 20px 0;{font}">'
             '<h2 style="font-size:16px;color:#141A17;margin:18px 0 8px">About this directory</h2>' + about + "</section>")
    return intro + _group_nav(_landing_groups(data)[:2], "Browse makers",
                              f"max-width:880px;margin:0 auto;padding:8px 20px 40px;{font}")


def hub_html(text, site=SITE):
    """/suppliers/ itself: the finder stays as it is. Its head gets the search description and canonical, and under the
    finder a plain directory of the city and box-type pages, so a crawler can walk from the hub to each of them."""
    data = _load()
    total = sum(1 for m in data["makers"] if m["_boxes"])          # the one count: makers that list a box type
    text = text.replace('data-count="all"></span>', f'data-count="all">{total}</span>', 1)     # the count, before any script runs
    desc = (f"Find packaging manufacturers across India. {total} of {len(data['makers'])} listed makers list a "
            "packaging type. Compare minimum orders and certificates.")
    head = (f'<meta name="description" content="{_esc(desc)}">\n'
            '<meta name="robots" content="index,follow">\n'
            f'<link rel="canonical" href="{hub_of(site)}">\n'
            '<meta property="og:title" content="Find packaging manufacturers across India · Manlink">\n'
            f'<meta property="og:description" content="{_esc(desc)}">\n'
            f'<meta property="og:url" content="{hub_of(site)}">\n'
            '<meta property="og:type" content="website">\n'
            '<meta property="og:site_name" content="Manlink">\n'
            f'<meta property="og:image" content="{site}/shared/og-image.png">\n'
            '<meta property="og:image:width" content="1200">\n'
            '<meta property="og:image:height" content="630">\n'
            '<meta name="twitter:card" content="summary_large_image">\n'
            f'<meta name="twitter:image" content="{site}/shared/og-image.png">\n'
            '<script type="application/ld+json">' + json.dumps({
                "@context": "https://schema.org", "@type": "WebSite", "name": "Manlink",
                "url": f"{hub_of(site)}", "description": desc}, ensure_ascii=False).replace("</", "<\\/") + "</script>\n")
    text = text.replace("</title>", "</title>\n" + head, 1)
    return text.replace("</body>", _directory_html(data) + "</body>", 1)


def not_found_html(site=SITE):
    """The HTML page for an address that is not on the site. It says so and leads on to the cities and box types."""
    body = ("<h1>Page not found</h1><p class=\"lede\">This address is not on Manlink. Start from a city or a box type.</p>"
            + _group_nav(_landing_groups(_load())[:2], "Browse makers", "margin:18px 0 0"))
    return _shell("Page not found", "This page is not on Manlink. Browse box makers by city or box type.",
                  body, f"{site}/manufacturers/", "noindex,follow")

"""The inputs for a packaging project (/project/): which questions to ask for the kind of packaging the buyer named.

POST /api/project/fields  {kind, other?} → {fields, source}
    kind   one of the categories in web/shared/categories.json, or 'other' with `other` = the buyer's own words
    fields the questions to show, in order: {key, label, type, options?, hint?}; type is text, number, choice or
           dimensions. The first two are always the required ones: what goes in it, and how many. The rest are optional.
           source is 'ai' when the model wrote the optional ones, else 'default' (the same questions for any packaging).

The model reads the kind and writes the questions a manufacturer would need to quote that packaging. There are no
per-kind rules here: the prompt asks it to reason from the kind. The answers it returns are checked for shape only
(types, lengths, counts), not for content. Each kind's questions are cached for the day, so a kind costs one AI call.
No prices, capacities or lead times are asked for or stored here.
"""
import json
import re
import sys
from pathlib import Path

ROUTES = []
# the packaging categories, the same list the pages read (web/shared/categories.json); a new category is added there
CATEGORIES = json.loads((Path(__file__).resolve().parent.parent / "web" / "shared" / "categories.json")
                        .read_text(encoding="utf-8"))["categories"]
CATEGORY_LABEL = {c["key"]: c["label"] for c in CATEGORIES}
TYPES = ("text", "number", "choice", "dimensions")
MAX_FIELDS = 6                                     # a project asks at most this many questions (files are separate)
# the only two required questions, for every packaging kind; the model never writes these
REQUIRED = [
    {"key": "item", "label": "What goes in it", "type": "text", "hint": "e.g. food, cosmetics, gifts"},
    {"key": "qty", "label": "How many", "type": "number"},
]
REQUIRED_KEYS = {f["key"] for f in REQUIRED}
DEFAULT = REQUIRED + [
    {"key": "size", "label": "Size", "type": "dimensions"},
    {"key": "material", "label": "Material", "type": "text", "hint": "e.g. paper, glass, plastic"},
    {"key": "print", "label": "Print", "type": "choice", "options": ["No print", "Logo", "Full colour"]},
    {"key": "finish", "label": "Finish", "type": "text"},
]
PROMPT = """You help a buyer of packaging in India describe what they need to a manufacturer.
The buyer chose this packaging kind: {kind}

Write the optional questions a manufacturer would need answered before quoting this packaging. Reason from the kind
itself; include only questions that matter for that kind, and leave out questions that do not apply to it.
The buyer is always asked what goes in it and how many; do not write those two. Return 2 to 4 questions, no more, in
the order a buyer should answer them. Each question:
- key: short snake_case name, unique in the list
- label: the question in plain words, under 60 characters
- type: one of "text", "number", "choice", "dimensions"
- options: only for "choice": 2 to 8 short options
- hint: optional, under 60 characters, an example or what to write

Do not ask for prices, minimum orders, lead times or the manufacturer's name. Do not state facts about the packaging.
Reply with JSON only: {"fields": [ ... ]}"""
_KEY = re.compile(r"^[a-z][a-z0-9_]{1,30}$")
_CACHE = {}


def clean_fields(raw):
    """The model's optional questions, checked for shape only, after the two required ones. Returns the full list,
    or None when fewer than 2 optional questions are left."""
    items = raw.get("fields") if isinstance(raw, dict) else None
    if not isinstance(items, list):
        return None
    out, keys = [], set()
    for f in items:
        if not isinstance(f, dict):
            continue
        key, label, typ = f.get("key"), f.get("label"), f.get("type")
        if not (isinstance(key, str) and _KEY.match(key)) or key in keys or key in REQUIRED_KEYS:
            continue
        if not (isinstance(label, str) and 1 <= len(label.strip()) <= 60) or typ not in TYPES:
            continue
        field = {"key": key, "label": label.strip(), "type": typ}
        if isinstance(f.get("hint"), str) and f["hint"].strip():
            field["hint"] = f["hint"].strip()[:60]
        if typ == "choice":
            opts = [str(o).strip()[:40] for o in (f.get("options") or []) if str(o).strip()][:8]
            if len(opts) < 2:
                continue
            field["options"] = opts
        out.append(field)
        keys.add(key)
        if len(out) == MAX_FIELDS - len(REQUIRED):
            break
    return [dict(f) for f in REQUIRED] + out if len(out) >= 2 else None


def _cache_key(kind, other):
    return f"{kind}|{' '.join(other.split()).lower()[:60]}" if kind == "other" else kind


def fields_route(_, body, H):
    body = body if isinstance(body, dict) else {}
    kind = str(body.get("kind") or "").strip().lower()
    other = " ".join(str(body.get("other") or "").split())[:60]
    if kind not in CATEGORY_LABEL:
        raise H.ApiError(400, "Choose a packaging type")
    if kind == "other" and not other:
        raise H.ApiError(400, "Say which packaging")
    key = _cache_key(kind, other)
    if key in _CACHE:
        return {"fields": _CACHE[key], "source": "ai"}
    if not H.llm.available():
        return {"fields": DEFAULT, "source": "default"}
    named = other if kind == "other" else CATEGORY_LABEL[kind].lower()
    try:
        raw, _model = H.llm.chat_json([{"role": "user", "content": PROMPT.replace("{kind}", named)}],
                                      max_tokens=900, timeout=45, temperature=0)
    except H.llm.LLMError as e:
        print(f"project fields failed: {str(e)[:200]}", file=sys.stderr)
        return {"fields": DEFAULT, "source": "default"}
    fields = clean_fields(raw)
    if not fields:
        return {"fields": DEFAULT, "source": "default"}
    if len(_CACHE) > 300:
        _CACHE.pop(next(iter(_CACHE)))
    _CACHE[key] = fields
    return {"fields": fields, "source": "ai"}


ROUTES.append(("POST", r"/api/project/fields", fields_route))

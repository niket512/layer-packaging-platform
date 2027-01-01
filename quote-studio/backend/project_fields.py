"""The inputs for a packaging project (/project/): the questions a buyer answers for each packaging kind.

POST /api/project/fields  {kind, other?} → {fields, source}
    kind   one of the categories in web/shared/categories.json, or 'other'
    fields the questions to show, in order: {key, label, type, options?, hint?}; type is text, number, choice or
           dimensions. The first two are always the required ones: what goes in it, and how many. The rest are optional.
    source always 'preloaded': the questions come from web/shared/project-questions.json, not from a model, so a kind
           shows the same questions every time and costs no AI call.

Every category in categories.json must have an entry in project-questions.json; tests/test_project_fields.py checks it.
No prices, capacities or lead times are asked for or stored here.
"""
import json
import sys
from pathlib import Path

ROUTES = []
WEB = Path(__file__).resolve().parent.parent / "web" / "shared"
# the packaging categories, the same list the pages read (web/shared/categories.json); a new category is added there
CATEGORIES = json.loads((WEB / "categories.json").read_text(encoding="utf-8"))["categories"]
CATEGORY_LABEL = {c["key"]: c["label"] for c in CATEGORIES}
# the questions for each kind, preloaded; the same file the page reads
QUESTIONS = json.loads((WEB / "project-questions.json").read_text(encoding="utf-8"))["questions"]
MAX_FIELDS = 7                                     # a project asks at most this many questions: 2 required, up to 5 optional (files are separate)
# the two required questions, for every packaging kind: what goes in it (a list per kind, from the same file) and how many
ITEMS = json.loads((WEB / "project-questions.json").read_text(encoding="utf-8")).get("items", {})
QTY = {"key": "qty", "label": "How many", "type": "number", "unit": "pieces"}


ITEM_LABELS = json.loads((WEB / "project-questions.json").read_text(encoding="utf-8")).get("item_labels", {})
# a kind with types (boxes: rigid, corrugated, monocarton) asks its questions per type; the buyer picks the type first
_QDATA = json.loads((WEB / "project-questions.json").read_text(encoding="utf-8"))
TYPES = _QDATA.get("types", {})
TYPE_QUESTIONS = _QDATA.get("type_questions", {})


def required_for(kind):
    opts = ITEMS.get(kind) or ITEMS.get("other") or []
    label = ITEM_LABELS.get(kind, "What goes in it")
    return [{"key": "item", "label": label, "type": "select", "options": list(opts)}, dict(QTY)]


REQUIRED = required_for("other")
DEFAULT = REQUIRED + [dict(f) for f in QUESTIONS["other"]]


def questions_for(kind, type_key=None):
    """The full list for a kind: the two required questions, then that kind's own questions (for a kind with types,
    the questions of the chosen type)."""
    if TYPES.get(kind):
        own = TYPE_QUESTIONS.get(kind, {}).get(type_key, [])
    else:
        own = QUESTIONS.get(kind, QUESTIONS["other"])
    return required_for(kind) + [dict(f) for f in own][:MAX_FIELDS - 2]


def fields_route(_, body, H):
    body = body if isinstance(body, dict) else {}
    kind = str(body.get("kind") or "").strip().lower()
    if kind not in CATEGORY_LABEL:
        raise H.ApiError(400, "Choose a packaging type")
    type_key = str(body.get("type") or "").strip().lower() or None
    if TYPES.get(kind):
        if type_key not in {t["key"] for t in TYPES[kind]}:
            raise H.ApiError(400, "Choose a type")
    return {"fields": questions_for(kind, type_key), "types": TYPES.get(kind, []), "source": "preloaded"}


ROUTES.append(("POST", r"/api/project/fields", fields_route))

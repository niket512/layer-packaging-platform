"""The project questions are preloaded per packaging kind: every category has its own, and a new category fails here until it does."""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import project_fields as P  # noqa: E402

WEB = Path(__file__).resolve().parents[2] / "web" / "shared"


class ApiError(Exception):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status = status


def H():
    return SimpleNamespace(ApiError=ApiError)


class EveryKindHasQuestions(unittest.TestCase):
    def test_each_category_has_its_own_questions(self):
        cats = [c["key"] for c in json.loads((WEB / "categories.json").read_text(encoding="utf-8"))["categories"]]
        missing = [k for k in cats if k not in P.QUESTIONS]
        self.assertEqual(missing, [], "add these kinds to web/shared/project-questions.json")

    def test_no_orphan_kinds(self):
        cats = [c["key"] for c in json.loads((WEB / "categories.json").read_text(encoding="utf-8"))["categories"]]
        self.assertEqual([k for k in P.QUESTIONS if k not in cats], [])


class Shape(unittest.TestCase):
    def test_required_two_come_first_for_every_kind(self):
        for kind in P.QUESTIONS:
            fields = P.questions_for(kind)
            self.assertEqual([f["key"] for f in fields[:2]], ["item", "qty"], kind)

    def test_two_required_and_up_to_five_optional(self):
        for kind in P.QUESTIONS:
            fields = P.questions_for(kind)
            self.assertLessEqual(len(fields), 7, kind)
            self.assertGreaterEqual(len(fields), 3, kind)

    def test_keys_unique_and_choices_have_options(self):
        for kind, items in P.QUESTIONS.items():
            keys = [f["key"] for f in items]
            self.assertEqual(len(keys), len(set(keys)), kind)
            for f in items:
                self.assertIn(f["type"], ("text", "number", "choice", "dimensions", "select", "multi"), kind)
                if f["type"] in ("choice", "select"):
                    self.assertGreaterEqual(len(f["options"]), 2, kind)
                    self.assertLessEqual(len(f["options"]), 10, kind)


class Route(unittest.TestCase):
    def test_every_kind_has_a_what_goes_in_it_list_and_no_duplicate_options(self):
        import json
        from pathlib import Path
        data = json.loads((Path(__file__).resolve().parents[2] / "web" / "shared" / "project-questions.json").read_text(encoding="utf-8"))
        for kind in P.QUESTIONS:
            opts = data["items"].get(kind)
            self.assertTrue(opts, kind)
            self.assertTrue(2 <= len(opts) <= 10, kind)
            self.assertEqual(len(opts), len(set(opts)), kind)
            for f in data["questions"][kind]:
                self.assertLessEqual(len(f["label"]), 60, f"{kind}: {f['label']}")
                self.assertLessEqual(len(f.get("hint", "")), 60, f"{kind}: {f.get('hint')}")
                if f["type"] in ("select", "choice", "multi"):
                    self.assertEqual(len(f["options"]), len(set(f["options"])), f"{kind}: {f['key']}")

    def test_returns_the_kinds_questions_without_a_model(self):
        out = P.fields_route(None, {"kind": "jars"}, H())
        self.assertEqual(out["source"], "preloaded")
        self.assertEqual([f["key"] for f in out["fields"]][:2], ["item", "qty"])

    def test_unknown_kind_is_refused(self):
        with self.assertRaises(ApiError):
            P.fields_route(None, {"kind": "nonsense"}, H())


if __name__ == "__main__":
    unittest.main()

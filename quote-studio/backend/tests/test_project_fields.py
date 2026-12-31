"""The project inputs: the model's answer is checked for shape, and the page gets the default questions when AI is off."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import project_fields as P  # noqa: E402


class ApiError(Exception):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status = status


class Llm:
    LLMError = RuntimeError

    def __init__(self, ok=True, reply=None):
        self.ok, self.reply, self.calls = ok, reply, 0

    def available(self):
        return self.ok

    def key(self):
        return "k" if self.ok else ""

    def chat_json(self, messages, **kw):
        self.calls += 1
        return self.reply, "m"


def H(llm):
    return SimpleNamespace(llm=llm, ApiError=ApiError)


class CleanFields(unittest.TestCase):
    def test_keeps_valid_fields_in_order(self):
        out = P.clean_fields({"fields": [
            {"key": "item", "label": "What goes in it", "type": "text"},
            {"key": "print", "label": "Print", "type": "choice", "options": ["No print", "Logo"]},
            {"key": "size", "label": "Size", "type": "dimensions", "hint": "in mm"}]})
        self.assertEqual([f["key"] for f in out], ["item", "qty", "print", "size"])
        self.assertEqual(out[2]["options"], ["No print", "Logo"])
        self.assertEqual(out[0]["label"], "What goes in it")   # the required ones keep their own wording

    def test_drops_bad_keys_types_and_single_option_choices(self):
        out = P.clean_fields({"fields": [
            {"key": "Bad Key", "label": "x", "type": "text"},
            {"key": "ok_one", "label": "Fine", "type": "text"},
            {"key": "ok_one", "label": "Dup", "type": "text"},
            {"key": "wrong", "label": "x", "type": "price"},
            {"key": "one_opt", "label": "x", "type": "choice", "options": ["only"]},
            {"key": "ok_two", "label": "Also fine", "type": "number"},
            {"key": "ok_three", "label": "Third", "type": "text"}]})
        self.assertEqual([f["key"] for f in out], ["item", "qty", "ok_one", "ok_two", "ok_three"])

    def test_never_more_than_six_questions(self):
        many = [{"key": f"q_{i}", "label": f"Question {i}", "type": "text"} for i in range(12)]
        out = P.clean_fields({"fields": many})
        self.assertEqual(len(out), 6)
        self.assertEqual(len(P.DEFAULT), 6)

    def test_the_two_required_questions_are_always_first(self):
        out = P.clean_fields({"fields": [{"key": "q_one", "label": "A", "type": "text"},
                                         {"key": "q_two", "label": "B", "type": "text"}]})
        self.assertEqual([f["key"] for f in out], ["item", "qty", "q_one", "q_two"])
        self.assertEqual(P.DEFAULT[:2], P.REQUIRED)

    def test_model_cannot_replace_or_drop_the_required_ones(self):
        out = P.clean_fields({"fields": [{"key": "qty", "label": "Quantity?", "type": "text"},
                                         {"key": "item", "label": "Contents", "type": "choice", "options": ["a", "b"]},
                                         {"key": "q_one", "label": "A", "type": "text"},
                                         {"key": "q_two", "label": "B", "type": "text"}]})
        self.assertEqual(out[0], P.REQUIRED[0])
        self.assertEqual(out[1], P.REQUIRED[1])
        self.assertEqual([f["key"] for f in out], ["item", "qty", "q_one", "q_two"])

    def test_too_few_optional_fields_is_none(self):
        self.assertIsNone(P.clean_fields({"fields": [{"key": "a", "label": "x", "type": "text"}]}))
        self.assertIsNone(P.clean_fields({"nope": []}))
        self.assertIsNone(P.clean_fields(None))


class Route(unittest.TestCase):
    def call(self, llm, body):
        return P.fields_route(None, body, H(llm))

    def test_default_questions_when_ai_is_off(self):
        out = self.call(Llm(ok=False), {"kind": "jars"})
        self.assertEqual(out["source"], "default")
        self.assertEqual(out["fields"], P.DEFAULT)

    def test_ai_answer_is_used_and_cached_per_kind(self):
        reply = {"fields": [{"key": "a_one", "label": "A", "type": "text"}, {"key": "b_two", "label": "B", "type": "number"},
                            {"key": "c_three", "label": "C", "type": "text"}]}
        llm = Llm(reply=reply)
        self.assertEqual(self.call(llm, {"kind": "labels"})["source"], "ai")
        self.assertEqual(self.call(llm, {"kind": "labels"})["source"], "ai")
        self.assertEqual(llm.calls, 1)

    def test_bad_answer_falls_back_to_defaults(self):
        out = self.call(Llm(reply={"fields": []}), {"kind": "bottles"})
        self.assertEqual(out["source"], "default")

    def test_every_registered_category_is_accepted(self):
        keys = [c["key"] for c in P.CATEGORIES]
        self.assertIn("boxes", keys)
        for key in keys:
            if key == "other":
                continue
            out = self.call(Llm(reply={"fields": [{"key": "a_one", "label": "A", "type": "text"},
                                                  {"key": "b_two", "label": "B", "type": "number"}]}), {"kind": key})
            self.assertEqual(out["source"], "ai", key)

    def test_other_needs_words_and_a_known_kind(self):
        with self.assertRaises(ApiError):
            self.call(Llm(), {"kind": "other", "other": "   "})
        with self.assertRaises(ApiError):
            self.call(Llm(), {"kind": "furniture"})


if __name__ == "__main__":
    unittest.main()

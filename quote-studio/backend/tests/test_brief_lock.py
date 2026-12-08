"""Two changes to one box at once both stick (QA, 9 Dec, phone: the size saved on leaving its field and the weight
tapped next went out 2 ms apart, and the size was lost)."""
import sys
import threading
import time
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_publish import HttpCase  # noqa: E402  (also sets sys.path and the env)

import server  # noqa: E402


class BriefLock(HttpCase):
    def test_two_changes_at_once_both_stick(self):
        code, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"})
        self.assertEqual(code, 200, b)
        bid = b["id"]
        real = server.get_brief

        def slow(i):                                 # widen the read-then-write gap so the race always shows
            row = real(i)
            time.sleep(0.05)
            return row
        with mock.patch.object(server, "get_brief", slow):
            self._both(bid)

    def _both(self, bid):
        for _ in range(3):
            calls = [{"key": "inner_dims", "value": [254, 203, 102]}, {"key": "weight_band", "value": "0.5-2"}]
            ts = [threading.Thread(target=self.jreq, args=("POST", f"/api/briefs/{bid}/config", c)) for c in calls]
            [t.start() for t in ts]
            [t.join() for t in ts]
            _, got = self.jreq("GET", f"/api/briefs/{bid}")
            self.assertEqual(got["fields"].get("inner_dims", {}).get("value"), [254, 203, 102])
            self.assertEqual(got["fields"].get("weight_band", {}).get("value"), "0.5-2")
            self.jreq("POST", f"/api/briefs/{bid}/config", {"clear": ["inner_dims", "weight_band"], "set": {}})

    def test_reads_and_other_routes_take_no_lock(self):
        self.assertIsInstance(server.brief_lock("GET", "/api/briefs/BR-1"), type(server.contextlib.nullcontext()))
        self.assertIsInstance(server.brief_lock("POST", "/api/makers/MK-1"), type(server.contextlib.nullcontext()))
        self.assertIs(server.brief_lock("POST", "/api/briefs/BR-1/config"), server.brief_lock("POST", "/api/briefs/BR-1/ask"))


if __name__ == "__main__":
    unittest.main()

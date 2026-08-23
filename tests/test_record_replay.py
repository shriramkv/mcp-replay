import sys
import unittest

from mcp_replay.demo import DEMO_MESSAGES, HEALTHY, REGRESSED
from mcp_replay.grade import grade
from mcp_replay.record import record_from_messages
from mcp_replay.replay import replay


class TestRecordReplay(unittest.TestCase):
    def setUp(self):
        self.cassette = record_from_messages(HEALTHY, DEMO_MESSAGES)

    def test_records_requests_and_notification(self):
        # 5 requests + 1 notification in DEMO_MESSAGES
        self.assertEqual(len(self.cassette.requests), 5)
        self.assertEqual(len(self.cassette.interactions), 6)
        init = self.cassette.requests[0]
        self.assertEqual(init.method, "initialize")
        self.assertIn("result", init.response)

    def test_replay_healthy_is_clean_A(self):
        result = replay(HEALTHY, self.cassette)
        g = grade(result)
        self.assertEqual(g.letter, "A", msg=str([c.to_json() for c in result.regressions]))
        self.assertEqual(result.regressions, [])
        self.assertEqual(result.missing, [])

    def test_replay_regressed_detects_changes(self):
        result = replay(REGRESSED, self.cassette)
        regressed_methods = {c.method for c in result.regressions}
        self.assertIn("tools/call", regressed_methods)
        kinds = set()
        for c in result.regressions:
            kinds.update(c.kinds)
        self.assertIn("value-change", kinds)  # add off-by-one
        self.assertIn("structure-change", kinds)  # echo extra key
        self.assertLess(grade(result).score, 100.0)

    def test_ping_time_not_flagged_on_healthy(self):
        result = replay(HEALTHY, self.cassette)
        ping = [c for c in result.comparisons if c.method == "tools/call"][2]
        self.assertEqual(ping.status, "match")

    def test_missing_when_server_cannot_start(self):
        result = replay([sys.executable, "-c", "import sys; sys.exit(0)"], self.cassette)
        # every request is missing -> F (the D cap is a ceiling, not a floor)
        self.assertEqual(len(result.missing), result.total)
        self.assertEqual(grade(result).letter, "F")


if __name__ == "__main__":
    unittest.main()

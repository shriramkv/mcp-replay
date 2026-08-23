import json
import os
import tempfile
import unittest

from mcp_replay.cassette import Cassette, Interaction


class TestCassette(unittest.TestCase):
    def test_add_and_roundtrip(self):
        cas = Cassette(meta={"server": ["x"]})
        cas.add_request({"id": 1, "method": "initialize"}, {"id": 1, "result": {}})
        cas.add_notification({"method": "notifications/initialized"})
        cas.add_request(
            {"id": 2, "method": "tools/list"}, {"id": 2, "result": {"tools": []}}
        )
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "c.jsonl")
            cas.save(path)
            loaded = Cassette.load(path)
        self.assertEqual(len(loaded.interactions), 3)
        self.assertEqual(len(loaded.requests), 2)
        self.assertEqual(loaded.meta["server"], ["x"])
        self.assertEqual(loaded.interactions[1].kind, "notification")

    def test_seq_is_monotonic(self):
        cas = Cassette()
        a = cas.add_request({"id": 1, "method": "m"}, None)
        b = cas.add_notification({"method": "n"})
        self.assertEqual((a.seq, b.seq), (0, 1))

    def test_method_property(self):
        it = Interaction(0, "request", {"method": "tools/call"}, None)
        self.assertEqual(it.method, "tools/call")

    def test_load_empty_raises(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "empty.jsonl")
            open(path, "w").close()
            with self.assertRaises(ValueError):
                Cassette.load(path)

    def test_headerless_tolerated(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "bare.jsonl")
            with open(path, "w") as fh:
                fh.write(
                    json.dumps(
                        {"seq": 0, "kind": "request", "message": {"method": "m"},
                         "response": {"result": 1}}
                    )
                    + "\n"
                )
            loaded = Cassette.load(path)
        self.assertEqual(len(loaded.interactions), 1)


if __name__ == "__main__":
    unittest.main()

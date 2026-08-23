import unittest

from mcp_replay.normalize import diff, normalize


class TestNormalize(unittest.TestCase):
    def test_masks_timestamp_and_uuid(self):
        resp = {
            "id": 9,
            "jsonrpc": "2.0",
            "result": {
                "text": "pong at 2026-08-23T10:11:12.5Z",
                "requestId": "123e4567-e89b-12d3-a456-426614174000",
            },
        }
        n = normalize(resp)
        self.assertNotIn("id", n)
        self.assertNotIn("jsonrpc", n)
        self.assertEqual(n["result"]["text"], "pong at <TS>")
        self.assertEqual(n["result"]["requestId"], "<UUID>")

    def test_volatile_fields_do_not_regress(self):
        a = {"id": 1, "result": {"t": "at 2026-01-01T00:00:00Z"}}
        b = {"id": 2, "result": {"t": "at 2026-08-23T09:09:09Z"}}
        kinds, _ = diff(a, b)
        self.assertEqual(kinds, set())

    def test_value_change(self):
        a = {"id": 1, "result": {"content": [{"text": "5"}]}}
        b = {"id": 1, "result": {"content": [{"text": "6"}]}}
        kinds, detail = diff(a, b)
        self.assertIn("value-change", kinds)
        self.assertTrue(detail)

    def test_structure_change_added_key(self):
        a = {"id": 1, "result": {"content": []}}
        b = {"id": 1, "result": {"content": [], "echoed": True}}
        kinds, _ = diff(a, b)
        self.assertIn("structure-change", kinds)

    def test_error_status_change(self):
        a = {"id": 1, "result": {"ok": True}}
        b = {"id": 1, "error": {"code": -1, "message": "boom"}}
        kinds, _ = diff(a, b)
        self.assertIn("error-status-change", kinds)

    def test_missing_response(self):
        a = {"id": 1, "result": {}}
        kinds, _ = diff(a, None)
        self.assertEqual(kinds, {"missing-response"})

    def test_ignore_path(self):
        a = {"id": 1, "result": {"content": [{"text": "5"}]}}
        b = {"id": 1, "result": {"content": [{"text": "6"}]}}
        kinds, _ = diff(a, b, ignore_paths=["result.content[].text"])
        self.assertEqual(kinds, set())

    def test_reorder_tolerated_when_allowed(self):
        a = {"id": 1, "result": {"tools": [{"n": "a"}, {"n": "b"}]}}
        b = {"id": 1, "result": {"tools": [{"n": "b"}, {"n": "a"}]}}
        strict, _ = diff(a, b)
        self.assertIn("ordering-change", strict)
        lenient, _ = diff(a, b, allow_reorder=True)
        self.assertEqual(lenient, set())

    def test_type_change_is_structural(self):
        a = {"id": 1, "result": {"n": 5}}
        b = {"id": 1, "result": {"n": "5"}}
        kinds, _ = diff(a, b)
        self.assertIn("structure-change", kinds)

    def test_int_float_not_structural(self):
        a = {"id": 1, "result": {"n": 5}}
        b = {"id": 1, "result": {"n": 5.0}}
        kinds, _ = diff(a, b)
        self.assertNotIn("structure-change", kinds)


if __name__ == "__main__":
    unittest.main()

import unittest

from mcp_replay.redact import REDACTED, redact


class TestRedact(unittest.TestCase):
    def test_redacts_known_keys(self):
        obj = {"authorization": "Bearer abc", "params": {"api_key": "xyz"}}
        out = redact(obj)
        self.assertEqual(out["authorization"], REDACTED)
        self.assertEqual(out["params"]["api_key"], REDACTED)

    def test_redacts_extra_keys(self):
        obj = {"session_cookie": "value-here"}
        out = redact(obj, extra_keys=["session_cookie"])
        self.assertEqual(out["session_cookie"], REDACTED)

    def test_masks_bearer_in_free_text(self):
        obj = {"note": "use Bearer sk_live_012345 to auth"}
        out = redact(obj)
        self.assertIn(REDACTED, out["note"])
        self.assertNotIn("sk_live_012345", out["note"])

    def test_masks_long_token(self):
        obj = {"note": "token is " + "a" * 40}
        out = redact(obj)
        self.assertNotIn("a" * 40, out["note"])

    def test_does_not_mutate_input(self):
        obj = {"token": "keepme"}
        redact(obj)
        self.assertEqual(obj["token"], "keepme")

    def test_none_passthrough(self):
        self.assertIsNone(redact(None))


if __name__ == "__main__":
    unittest.main()

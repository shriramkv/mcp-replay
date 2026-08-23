import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

from mcp_replay.cli import main


class TestCli(unittest.TestCase):
    def test_demo_runs(self):
        with tempfile.TemporaryDirectory() as d:
            rc = main(["demo", "--dir", d, "--no-color"])
        self.assertEqual(rc, 0)

    def test_replay_healthy_passes_gates(self):
        with tempfile.TemporaryDirectory() as d:
            # produce a cassette via demo first
            main(["demo", "--dir", d, "--no-color"])
            cassette = os.path.join(d, "session.jsonl")
            self.assertTrue(os.path.exists(cassette))
            badge = os.path.join(d, "badge.json")
            rc = main(
                [
                    "replay",
                    "--server",
                    f"{sys.executable} -m mcp_replay.samples.sample_server",
                    "--cassette",
                    cassette,
                    "--min-grade",
                    "A",
                    "--fail-on-regression",
                    "--badge",
                    badge,
                    "--no-color",
                ]
            )
            self.assertEqual(rc, 0)
            with open(badge) as fh:
                data = json.load(fh)
            self.assertEqual(data["label"], "mcp-replay")
            self.assertTrue(data["message"].startswith("A"))

    def test_replay_regressed_fails_gate(self):
        with tempfile.TemporaryDirectory() as d:
            main(["demo", "--dir", d, "--no-color"])
            cassette = os.path.join(d, "session.jsonl")
            rc = main(
                [
                    "replay",
                    "--server",
                    f"{sys.executable} -m mcp_replay.samples.sample_server_regressed",
                    "--cassette",
                    cassette,
                    "--fail-on-regression",
                    "--no-color",
                ]
            )
            self.assertEqual(rc, 1)

    def test_json_output_parses(self):
        with tempfile.TemporaryDirectory() as d:
            main(["demo", "--dir", d, "--no-color"])
            cassette = os.path.join(d, "session.jsonl")
            import contextlib

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                main(
                    [
                        "replay",
                        "--server",
                        f"{sys.executable} -m mcp_replay.samples.sample_server",
                        "--cassette",
                        cassette,
                        "--json",
                        "--no-color",
                    ]
                )
            data = json.loads(buf.getvalue())
            self.assertEqual(data["grade"], "A")
            self.assertEqual(data["totals"]["regressions"], 0)

    def test_proxy_record_end_to_end(self):
        """Feed JSON-RPC lines to the record proxy over a real pipe."""
        with tempfile.TemporaryDirectory() as d:
            cassette = os.path.join(d, "live.jsonl")
            messages = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": "add", "arguments": {"a": 40, "b": 2}},
                },
            ]
            stdin_data = "\n".join(json.dumps(m) for m in messages) + "\n"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "mcp_replay",
                    "record",
                    "--server",
                    f"{sys.executable} -m mcp_replay.samples.sample_server",
                    "--cassette",
                    cassette,
                ],
                input=stdin_data,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertTrue(os.path.exists(cassette))
            # the client should have seen the add result (42) on stdout
            self.assertIn("42", proc.stdout)

            # and the recorded cassette should replay clean against the same server
            rc = main(
                [
                    "replay",
                    "--server",
                    f"{sys.executable} -m mcp_replay.samples.sample_server",
                    "--cassette",
                    cassette,
                    "--min-grade",
                    "A",
                    "--no-color",
                ]
            )
            self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()

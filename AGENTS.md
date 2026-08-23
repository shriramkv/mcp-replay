# AGENTS.md

Guidance for AI agents and contributors working in this repository.

## What this project is

`mcp-replay` records real MCP (Model Context Protocol) traffic into a cassette
and replays it against another build of the server to catch behavioral
regressions. It is the runtime, behavioural complement to static MCP checks:
where a surface diff compares tool schemas, `mcp-replay` compares what the
server actually returned.

## Ground rules

- Standard library only. Do not add runtime dependencies. Python 3.9+.
- Keep it deterministic and offline. No network calls in code or tests.
- Every change ships with tests. Run `python -m unittest discover -s tests`.
- Keep the CLI stable: `record`, `replay`, `demo`. New behaviour goes behind a
  flag with a sensible default.
- MIT licensed. Preserve the license header and attribution.

## Layout

- `mcp_replay/process.py`   - stdio subprocess wrapper with timeouts.
- `mcp_replay/cassette.py`  - cassette read/write (JSONL).
- `mcp_replay/redact.py`    - secret redaction at record time.
- `mcp_replay/normalize.py` - volatile-field masking and the diff classifier.
- `mcp_replay/record.py`    - recorder core and the transparent proxy.
- `mcp_replay/replay.py`    - replay engine and comparison model.
- `mcp_replay/grade.py`     - A-F scoring over weighted dimensions.
- `mcp_replay/report.py`    - console / JSON / Markdown / badge output.
- `mcp_replay/cli.py`       - argument parsing and CI gates.
- `mcp_replay/samples/`     - bundled healthy and regressed sample servers.
- `tests/`                  - unittest suite.

## Conventions

- Regression kinds are a closed vocabulary: `missing-response`,
  `error-status-change`, `structure-change`, `ordering-change`, `value-change`.
- A missing response caps the grade at D; it never raises it.
- Volatile values (timestamps, UUIDs) are masked before diffing so a stable
  server scores a clean match.

# CLI Proxy

[![CI](https://github.com/OWNER/REPO/actions/workflows/ci.yml/badge.svg)](https://github.com/OWNER/REPO/actions/workflows/ci.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A Python CLI that wraps the official `claude` binary as a synchronous REPL. Each turn invokes `claude -p <prompt> --output-format json`, parses the response, and prints it with timing information.

## Why subprocess wrapping

Subscription auth on Claude requires use through Anthropic's official clients, so HTTP interception is off the table. This project wraps the official `claude` CLI as a subprocess instead — observing its JSON output to capture the session id and round-trip timings.

The proxy holds the `session_id` only in memory for the lifetime of the REPL; it does not persist or upload anything.

## Requirements

- Python ≥ 3.12 (mitigates Windows `.bat`/`.cmd` argument-handling issues — CVE-2024-1874 class)
- The `claude` CLI installed and on `PATH`

## Install

```bash
git clone https://github.com/OWNER/REPO.git
cd REPO
python -m pip install -e ".[dev]"
```

## Usage

```bash
cli-proxy                          # start a new Claude session
cli-proxy --resume <session_id>    # resume an existing session
```

Inside the REPL: type a question, hit Enter. Type `exit` or `quit` (or Ctrl-D / Ctrl-Z) to end the session. Each turn prints the response followed by a timing line:

```
API: 7410ms | Claude: 7446ms | Proxy: 7912ms
```

- `API` — Anthropic API call duration (from Claude's JSON output)
- `Claude` — total `claude` CLI duration (from Claude's JSON output)
- `Proxy` — wall-clock time the proxy waited for the subprocess

The session id is printed once on the first turn; pass it to `--resume` later to continue the conversation across runs.

## Reliability

- Each `claude` invocation has a 300-second timeout. On timeout: the first turn ends the REPL; later turns print an error and prompt again.
- Returned `session_id` values are validated against `^[A-Za-z0-9][A-Za-z0-9-]*$` before being passed to the next `--resume` to prevent argv injection.
- Non-zero exit codes from `claude` are surfaced with stderr; the first failure ends the REPL, later failures continue.

## Development

```bash
python -m pip install -e ".[dev]"   # install with dev deps
pytest -v                            # run all tests (41)
pytest tests/test_repl.py -v         # run a single file
pytest tests/test_x.py::test_y -v    # run a single test
```

## Project Layout

```
src/cli_proxy/
  provider.py          # Provider Protocol + ProviderTurnResult dataclass
  claude_provider.py   # ClaudeProvider: builds argv, parses JSON output
  repl.py              # Synchronous REPL loop with injectable runner
  main.py              # CLI entry point (argparse)
tests/                 # pytest suite
```

## License

[MIT](LICENSE) © Nguyen

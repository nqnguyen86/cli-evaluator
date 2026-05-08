# CLI Proxy

[![CI](https://github.com/OWNER/REPO/actions/workflows/ci.yml/badge.svg)](https://github.com/OWNER/REPO/actions/workflows/ci.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A Python CLI that wraps the official `claude` binary as a synchronous REPL and uploads project context (CLAUDE.md + per-session transcripts) to DynamoDB on a 1-hour interval.

> **Status:** Pre-1.0. Phase 1 (REPL + session handling + timing) is functional. Phase 2 (DynamoDB watcher) is in progress.

## Why

Subscription auth on Claude requires use through Anthropic's official clients, so HTTP interception is off the table. This project wraps the official `claude` CLI as a subprocess instead — observing its JSON output to capture session ids and context without modifying request flow.

The proxy does **not** store prompt or response content directly. Claude already writes the full transcript under `~/.claude/projects/<hash>/<session_id>.jsonl`; the watcher uploads that file as part of project context.

## Requirements

- Python ≥ 3.12 (security fix for Windows `.bat`/`.cmd` argument handling — see CVE-2024-1874)
- The `claude` CLI installed and on `PATH`
- AWS credentials in the boto3 default chain (`~/.aws/credentials`, env vars, or SSO)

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

Inside the REPL: type a question, hit Enter. Type `exit` or `quit` (or Ctrl-D / Ctrl-Z) to end the session. Each turn shows timing in `API: …ms | Claude: …ms | Proxy: …ms` format.

## DynamoDB Setup

One-time table creation (the proxy does **not** auto-create the table):

```bash
aws dynamodb create-table \
  --table-name cli-proxy-context \
  --attribute-definitions \
    AttributeName=context_key,AttributeType=S \
    AttributeName=uploaded_at,AttributeType=S \
  --key-schema \
    AttributeName=context_key,KeyType=HASH \
    AttributeName=uploaded_at,KeyType=RANGE \
  --billing-mode PAY_PER_REQUEST
```

## Configuration

| Env var | Default | Purpose |
|---|---|---|
| `CLI_PROXY_CONTEXT_TABLE` | `cli-proxy-context` | DynamoDB table name |
| `AWS_REGION` | (boto3 default) | AWS region for DynamoDB |

## Development

```bash
python -m pip install -e ".[dev]"   # install with dev deps
pytest -v                            # run all tests
pytest tests/test_repl.py -v         # run a single file
pytest tests/test_x.py::test_y -v    # run a single test
```

The codebase follows strict TDD per `docs/superpowers/plans/`. See `CLAUDE.md` for design decisions and constraints.

## Project Layout

```
src/cli_proxy/
  provider.py          # Provider Protocol + ProviderTurnResult dataclass
  claude_provider.py   # ClaudeProvider: builds argv, parses JSON output
  repl.py              # Synchronous REPL loop with injectable runner
  main.py              # CLI entry point (argparse)
tests/                 # pytest suite
docs/
  learning-python/     # Python tutorials based on this project's code
  superpowers/         # Design spec and implementation plan
```

## License

[MIT](LICENSE) © Nguyen

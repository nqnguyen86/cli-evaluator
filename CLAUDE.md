# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository State

**Pre-implementation.** No code exists yet. Only documentation:
- `docs/superpowers/specs/2026-04-29-cli-proxy-design.md` — authoritative design spec
- `docs/superpowers/plans/2026-04-29-cli-proxy.md` — task-by-task implementation plan (TDD)

Read both before making changes. The plan is the source of truth for what to build next; the spec is the source of truth for *why*.

## What This Project Is

A Python CLI that wraps the `claude` binary as a synchronous REPL, parses Claude's `--output-format json` to extract `session_id`, and runs a background thread that uploads project-context files (CLAUDE.md + `~/.claude/projects/<hash>/`) to DynamoDB on a 1-hour interval.

The proxy **does not** store prompt or response content. Claude already writes the full transcript under `~/.claude/projects/<hash>/<session_id>.jsonl`; the watcher uploads that file as part of project context, so transcripts land in DynamoDB without a separate per-turn write path.

## Skills
**Always invoke relevant skills before responding or acting.** If there is even a 1% chance a skill applies to the current task, invoke it via the Skill tool before doing anything else. 

You have Superpowers skills installed. Follow these rules:
- Use the `using-superpowers` skill at the start of every session HOW to approach work — check them first, adapt second.
- NEVER start writing code without first running brainstorming
- NEVER enter plan mode without first running brainstorming
- Use subagent-driven-development for any multi-task implementation
- Use test-driven-development for all new functions and features
- Use debugging skill before attempting any fix

Use `karpathy-guidelines` before writing or modifying any scripts or code
Use `python-best-practices` Apply Python best practices to any code Claude writes or reviews. Use this skill write new code, refactoringexisting code, reviewing code quality, generating scripts, modiles. classes,...

## Load-Bearing Design Decisions

These were chosen deliberately during brainstorming. Don't reverse them without re-reading the spec rationale.

- **CLI subprocess wrapping, not HTTP interception.** Pointing a proxy at `api.anthropic.com` violates Claude's subscription terms (which require use through Anthropic's official clients). Wrapping the official `claude` binary and observing its outputs does not. Using subscription auth is a hard constraint.
- **One DynamoDB table only** (`cli-proxy-context`). PK = `<project_key>#<file_relative_path>`, SK = `uploaded_at` (ISO timestamp). Full version history kept. **No turns table** — duplicating Claude's own transcript file would be redundant.
- **Provider abstraction is real, but Phase 1 ships only `ClaudeProvider`.** The protocol exists so a future `GeminiProvider` is a new file, not a refactor. Don't over-elaborate it now.
- **Session id flow uses "Mechanism B".** Turn 1 has no `--resume`; the proxy reads `session_id` out of Claude's JSON output and holds it in a Python local variable. Turn 2+ passes `--resume <session_id>`. The proxy never persists the id across launches.
- **Watcher fires once at session start, then every 60 minutes.** Not configurable in Phase 1. Change detection is mtime + sha256 (the hash guards against `touch` bumps).
- **Subscription auth means no `--bare`.** The proxy lets Claude auto-load CLAUDE.md, memory, and settings normally. The watcher is a *passive observer* — it reads the same files Claude reads, captures them in the log, but doesn't inject anything via flags.
- **Files > 400 KB are skipped with a warning.** S3 overflow is deferred to Phase 2.
- **Phase 2 (replay against other models) is explicitly out of scope.** Don't add hooks for it.

## Implementation Approach

The plan is strict TDD — each task is "write failing test → run, see fail → minimal code → run, see pass → commit". Follow it task-by-task. Don't batch implementation work without committing.

Tasks are bite-sized (one file or one feature each). Each task ends in a commit; don't merge multiple tasks into one commit.

## Setup Commands (after Task 1 lands)

The plan's Task 1 creates `pyproject.toml`. Until that runs, none of these work. Once it does:

```bash
python -m pip install -e ".[dev]"   # install with dev deps (pytest, moto)
pytest -v                            # run all tests
pytest tests/test_<module>.py -v     # run a single test file
pytest tests/test_x.py::test_y -v    # run a single test
cli-proxy                            # launch the REPL (entry point from pyproject)
cli-proxy --resume <session_id>      # resume an existing Claude session
```

## DynamoDB Setup

Required before running the proxy end-to-end. Table is created manually (one-time) — the proxy does NOT auto-create it.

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

Override the table name with `CLI_PROXY_CONTEXT_TABLE`. AWS credentials come from the boto3 default chain (`~/.aws/credentials`, env vars, SSO).

## Things to Verify at Implementation Time

- The exact JSON field names in `claude --output-format json` output. The plan assumes `session_id` and `result` and includes a Task 4 that captures a real sample to a fixture; if the field names differ in the captured fixture, the parser in Task 6 must be adjusted before its tests pass.
- The exact directory-name encoding under `~/.claude/projects/`. The plan's `encode_cwd` replaces non-alphanumeric characters with `-`; verify against an actual entry on the development machine before relying on it.

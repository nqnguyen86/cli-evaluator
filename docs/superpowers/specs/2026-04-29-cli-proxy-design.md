# CLI Proxy for Claude Code — Design (Phase 1)

**Date:** 2026-04-29 (revised)
**Status:** Draft, pending user review
**Scope:** Phase 1 only. Phase 2 (additional providers like Gemini, replay against other models) is out of scope but the architecture leaves a clean seam for it.

---

## 1. Purpose

A Python CLI tool that does two things:

1. **Wraps a model CLI as a synchronous REPL.** Each user prompt becomes one subprocess invocation (in v1 this is `claude`). The proxy does not store prompt or response content — Claude already records the full transcript in `~/.claude/projects/<hash>/`.
2. **Periodically uploads project context files to DynamoDB** so the captured transcripts can be associated with the context (CLAUDE.md, memory, settings) that was active at the time.

Result: one DynamoDB table (`cli-proxy-context`), one thin REPL, one watcher, and a small **Provider** abstraction so future providers (Gemini, etc.) can be added without restructuring.

## 2. Goals

- A REPL with multi-turn continuity, identical UX to running `claude` directly.
- Subscription auth (no API key required).
- Pure passthrough of user input — never modify the prompt.
- The proxy holds *only* the session id in memory; no transcript capture, no per-turn DynamoDB writes.
- Periodic context-file uploads to DynamoDB with version history.
- Provider abstraction designed so adding a Gemini (or other) provider in the future is a new file, not a rewrite.

For the exhaustive list of what is NOT in scope, see §14.

## 3. Architecture

```
                ┌──────────────────────────┐
   user ─────▶  │   REPL Loop              │  ─── stdout
                │   (cli_proxy.py)         │
                └─────┬─────────────────┬──┘
                      │                 │
                      ▼                 ▼
              ┌───────────────┐  ┌──────────────────────┐
              │ Provider      │  │ Context Watcher      │
              │ (ClaudeProv.) │  │ (background thread)  │
              │  build_cmd()  │  │  hourly + on start   │
              │  parse()      │  │                      │
              │  watched()    │  │                      │
              └──────┬────────┘  └────────┬─────────────┘
                     │                    │
              spawns subprocess       writes
                     │                    │
                     ▼                    ▼
              ┌─────────────┐      ┌──────────────────┐
              │   claude    │      │  cli-proxy-      │
              │  (or other  │      │  context table   │
              │  provider)  │      │  (DynamoDB)      │
              └─────────────┘      └──────────────────┘
```

**Components:**
- **REPL loop** — reads input, drives one turn via the provider, prints response, loops.
- **Provider** (Phase 1: only `ClaudeProvider`) — knows how to build the subprocess command, how to parse the output for `session_id` and response text, and which paths to watch.
- **Context watcher** — background thread; on session start and every hour after, polls watched paths via mtime + sha256 and uploads changed files.
- **Context writer** — writes versioned records to the `cli-proxy-context` DynamoDB table.

## 4. Provider Abstraction

```python
class Provider(Protocol):
    name: str  # e.g., "claude", "gemini"

    def build_command(self, user_input: str, session_id: str | None) -> list[str]:
        """Return argv to pass to subprocess.run.
        If session_id is None, this is the first turn (new session).
        Otherwise, command should resume that session id."""

    def parse_output(self, stdout: str) -> ProviderTurnResult:
        """Extract session_id and displayable response from the provider's output."""

    def watched_paths(self, cwd: Path) -> list[Path]:
        """Files / directories to watch and upload for this provider, given the user's CWD."""

    def project_key(self, cwd: Path) -> str:
        """Stable identifier for the provider's notion of 'project' for the given CWD.
        Used as part of the DynamoDB context_key. For Claude, this is the project hash
        under ~/.claude/projects/<hash>/."""
```

```python
@dataclass
class ProviderTurnResult:
    session_id: str
    response_text: str
```

**Phase 1 ships exactly one implementation: `ClaudeProvider`.** The other-provider seam is in place but no other provider exists.

## 5. Claude Provider (the only Phase 1 implementation)

### 5.1 build_command

| Case | Command |
|---|---|
| First turn, no `--resume` flag at proxy launch | `claude -p "<user_input>" --output-format json` |
| First turn, proxy launched with `--resume <id>` | `claude -p "<user_input>" --resume <id> --output-format json` |
| Subsequent turns (any case) | `claude -p "<user_input>" --resume <session_id> --output-format json` |

The proxy holds `session_id` in a local Python variable across the REPL's lifetime. After the first turn it is always populated.

### 5.2 parse_output

`claude --output-format json` emits a single JSON object on stdout. We parse it and extract:
- `session_id` — used for `--resume` on subsequent turns
- `result` — printed to the user as the response

**The exact JSON field names will be verified with a quick test at implementation time.** If `session_id` is named differently in the actual output, we adapt the parser. The shape of the design doesn't change.

### 5.3 watched_paths

For a given CWD, returns:
- `<cwd>/CLAUDE.md` (if it exists)
- All files recursively under `~/.claude/projects/<project-hash>/`

`<project-hash>` is resolved by listing `~/.claude/projects/` and decoding each entry's name back to an absolute path, matching the CWD. If no match exists yet (e.g., the user has never run claude in this directory), `watched_paths` returns just `<cwd>/CLAUDE.md` for now; the next periodic tick will retry the project-hash resolution and pick up the new directory once it appears.

### 5.4 project_key

Returns the resolved project hash (e.g., `-home-user-myproj`). Used as the prefix for `context_key` in DynamoDB so a multi-project user's context records partition cleanly.

## 6. Session Model

Each launch of the proxy creates one **session**. The session is owned by the *provider* (Claude); the proxy only holds the provider's `session_id` in a local variable for the lifetime of the REPL. The exact subprocess command for each turn is in §5.1; the user-facing flow is in §7.

**The proxy does not maintain any cross-launch session state.** No state file, no DB lookup. To resume a prior session, note the id printed after turn 1 and pass it via `--resume` next time.

Exiting the REPL (`exit`, `quit`, EOF, Ctrl+C) ends the session and stops the context-watcher thread. The transcript file at `~/.claude/projects/<hash>/<id>.jsonl` persists (Claude wrote it) and the watcher will have uploaded it.

## 7. REPL Behavior

```
$ python cli_proxy.py
[proxy] Started. Provider=claude, project=<hash>, watcher=on.

> what's the time complexity of mergesort?
[proxy] Session: 4f3a8b1c-... (use --resume 4f3a8b1c-... to continue later)

O(n log n) in all cases. ...

> implement it in python
class Solution:
    ...

> exit
[proxy] Session ended.
```

- **First user prompt:** proxy fires turn 1, parses JSON, prints session id once, then prints `result`.
- **Subsequent prompts:** proxy fires turn N with `--resume <id>`, parses JSON, prints `result` (does not re-print the session id; it's the same).
- **Exit:** `exit`, `quit`, Ctrl+C, EOF — all clean shutdown paths.

## 8. Context Watcher

Runs as a background thread inside the proxy. Started when the REPL starts; stopped when the REPL exits.

### 8.1 What is watched

Whatever the active provider's `watched_paths(cwd)` returns. For Phase 1's Claude provider this is `<cwd>/CLAUDE.md` and recursively everything under `~/.claude/projects/<hash>/`.

The transcript file Claude writes for the current session lives under `~/.claude/projects/<hash>/`, so the watcher naturally captures the conversation as it grows.

### 8.2 When the watcher fires

- **Once at session start**, before the first user prompt is read.
- **Every 60 minutes thereafter**, on a wall-clock timer. The interval is a constant, not configurable in Phase 1.

### 8.3 Change detection

For each watched file, the watcher tracks `(absolute_path → last_uploaded_mtime, last_uploaded_sha256)` in memory. The map is seeded at session start by querying DynamoDB for the latest version of each file, or empty if none exists.

On each tick:
1. Stat each watched file. Files that no longer exist get a `deleted: true` marker written, and are dropped from the in-memory map.
2. If a file's `mtime > last_uploaded_mtime`, compute its `sha256`. If the hash differs from the last uploaded hash, upload a new version. Update the in-memory map.
3. Discover new files inside watched directories: for any new file, treat as never-uploaded and upload.

The hash check guards against `touch` operations that bump mtime without changing content.

### 8.4 Failure handling

| Failure | Behavior |
|---|---|
| Reading a watched file fails (permissions, deleted mid-tick) | Log a warning, skip, continue |
| DynamoDB write fails | Log warning, retry on next tick |
| Watcher thread crashes (uncaught exception) | Log clear error to stderr, REPL keeps running, suggest restart |
| Project hash unresolved (no entry under `~/.claude/projects/`) | Watcher uploads only `<cwd>/CLAUDE.md` for now; retries hash resolution every tick |

### 8.5 File size

DynamoDB items cap at 400 KB. Phase 1 policy: skip files exceeding 400 KB (post-encoding) and log a warning naming the file. Overflow-to-S3 is a Phase 2 concern.

## 9. DynamoDB Schema

### 9.1 `cli-proxy-context` (sole table)

| | |
|---|---|
| Partition key | `context_key` (String) — `"<project_key>#<file_relative_path>"` |
| Sort key | `uploaded_at` (String, ISO 8601 timestamp) |

**Item:**

```json
{
  "context_key": "<project_key>#CLAUDE.md",
  "uploaded_at": "2026-04-29T10:30:00Z",
  "provider": "claude",
  "file_path_absolute": "/path/to/project/CLAUDE.md",
  "file_mtime": "2026-04-28T22:14:00Z",
  "file_size_bytes": 2412,
  "file_sha256": "<hex>",
  "deleted": false,
  "content": "<file contents, UTF-8>"
}
```

For deletions: `deleted: true`, `content` omitted.

**Queries supported:**
- "Latest version of file F for project P" → query `context_key = "P#F"` desc, limit 1
- "What context was active during a turn at time T?" → for each `context_key` of project P, query `uploaded_at <= T` desc, limit 1
- "Full history of file F" → query `context_key = "P#F"`

The session transcript files Claude writes (e.g., `~/.claude/projects/<hash>/<session_id>.jsonl`) are captured under the same schema, with `context_key = "<project_key>#<session_id>.jsonl"`. So "the conversation for session X" is just one of these context records.

**On-demand billing.** No GSIs in Phase 1.

### 9.2 No turns table

There is no separate turns table. Per-turn data lives entirely in the provider's own session transcript file (which the watcher uploads). The proxy never duplicates it.

## 10. Configuration

Read from environment variables, all optional:

| Variable | Default | Purpose |
|---|---|---|
| `CLI_PROXY_CONTEXT_TABLE` | `cli-proxy-context` | DynamoDB table name |
| `AWS_REGION` | (boto3 default chain) | AWS region for DynamoDB |
| AWS credentials | (boto3 default chain) | `~/.aws/credentials`, env vars, or SSO |

CLI flags:

| Flag | Purpose |
|---|---|
| `--resume <session_id>` | Resume a prior Claude session |
| (no flags) | Start a new session |

No config file in Phase 1.

## 11. Error Handling

| Failure | Behavior |
|---|---|
| `claude` binary not on PATH | Print clear error, exit before starting REPL |
| Turn 1 fails before producing JSON (network, claude crash) | Print error, end REPL, ask user to relaunch |
| Subsequent turn fails | Print error including stderr, return to prompt; do NOT crash REPL |
| `claude` JSON parse fails | Print raw stdout + parse error to user; if turn 1 (no session_id yet), end REPL; else return to prompt |
| User Ctrl+C / `exit` / `quit` / EOF | Stop watcher thread, exit cleanly |
| Watcher failures | See §8.4 |

## 12. Dependencies

- **Python** ≥ 3.10
- **boto3** — AWS SDK for DynamoDB writes
- **Standard library otherwise:** `subprocess`, `json`, `pathlib`, `os`, `sys`, `threading`, `hashlib`, `signal`, `argparse`

Install: `pip install boto3`.

## 13. Testing

- Unit tests for the context writer (mocked DynamoDB via `moto`).
- Unit tests for the change-detection logic in the watcher (fake FS with controlled mtimes).
- Unit test for the project-hash resolver (fake `~/.claude/projects/` layout).
- Unit test for `ClaudeProvider.build_command` (covers turn 1 / turn N / `--resume` / no-`--resume`).
- Unit test for `ClaudeProvider.parse_output` (sample claude JSON).
- Integration smoke test: run the proxy against the real `claude` binary, verify a transcript appears in DynamoDB.

Tests live in `tests/`, run with `python -m pytest`.

## 14. Out of Scope (Explicitly)

- Local file logging.
- Phase 2 (replaying captured logs against other models).
- HTTP proxy / API interception.
- Concurrent / background turns.
- Prompt modification or templating.
- Auto-creation of DynamoDB tables (user creates manually, one-time).
- Search UI over logs.
- Packaging as a pip-installable tool.
- Streaming output (`--output-format stream-json`).
- Auto-discovering past sessions and offering a picker.
- A separate daemon for context watching when the proxy isn't running.
- File-size overflow to S3.
- Any provider other than Claude.

## 15. Open Questions

1. **User-scope CLAUDE.md.** Should `~/.claude/CLAUDE.md` also be watched? Currently scoped project-only per user instruction. **Tentative: leave excluded.**
2. **DynamoDB table creation.** Manual one-time setup, documented in README. **Tentative: manual.**
3. **Files > 400 KB.** Skip with warning. Overflow to S3 deferred. **Tentative: skip.**
4. **Streaming output.** No streaming in v1; user waits until Claude's full response is ready before seeing anything. Acceptable for v1, or important enough to switch to `--output-format stream-json` now? **Tentative: non-streaming v1, streaming as a v2 improvement.**
5. **Provider field in context records.** Storing `provider: "claude"` on every context item even when only one provider exists. Slight redundancy now, future-proof later. **Tentative: include.**

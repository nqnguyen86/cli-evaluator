from __future__ import annotations

import sys
from typing import Callable, TextIO

from .provider import Provider, ProviderTurnResult


_EXIT_WORDS = {"exit", "quit"}


def _default_runner(cmd: list[str]):
    import subprocess
    return subprocess.run(cmd, capture_output=True, text=True)


def _default_reader(prompt: str) -> str:
    return input(prompt)


def run_repl(
    *,
    provider: Provider,
    initial_session_id: str | None,
    run_subprocess: Callable | None = None,
    read_input: Callable[[str], str] | None = None,
    out: TextIO | None = None,
) -> None:
    runner = run_subprocess or _default_runner
    reader = read_input or _default_reader
    sink = out or sys.stdout

    session_id = initial_session_id
    session_id_printed = False
    turn = 0

    while True:
        try:
            user_input = reader("> ")
        except EOFError:
            print("Session ended.", file=sink)
            return

        stripped = user_input.strip()
        if not stripped:
            continue
        if stripped.lower() in _EXIT_WORDS:
            print("Session ended.", file=sink)
            return

        cmd = provider.build_command(stripped, session_id)
        result = runner(cmd)

        if result.returncode != 0:
            print(
                f"[error] {provider.name} exited {result.returncode}: {result.stderr}",
                file=sink,
            )
            if turn == 0 and session_id is None:
                return
            continue

        try:
            parsed: ProviderTurnResult = provider.parse_output(result.stdout)
        except Exception as e:
            print(f"[error] could not parse output: {e}", file=sink)
            print(result.stdout, file=sink)
            if turn == 0 and session_id is None:
                return
            continue

        session_id = parsed.session_id
        if not session_id_printed:
            print(
                f"Session: {session_id} (use --resume {session_id} to continue later)",
                file=sink,
            )
            session_id_printed = True

        print(parsed.response_text, file=sink)
        turn += 1

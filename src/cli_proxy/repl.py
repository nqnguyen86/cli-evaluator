from __future__ import annotations

import subprocess
import time
from typing import Callable, TextIO

from rich.console import Console
from rich.markdown import Markdown

from .provider import Provider, ProviderTurnResult


_EXIT_WORDS = {"exit", "quit"}

RunnerFn = Callable[[list[str]], "subprocess.CompletedProcess[str]"]


_DEFAULT_TIMEOUT_S = 300


def _default_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd, capture_output=True, text=True, timeout=_DEFAULT_TIMEOUT_S
    )


def run_repl(
    *,
    provider: Provider,
    initial_session_id: str | None,
    run_subprocess: RunnerFn | None = None,
    read_input: Callable[[str], str] | None = None,
    out: TextIO | None = None,
) -> None:
    """Run the synchronous question/answer loop against a provider.

    Reads user input, sends each non-empty line to the provider as one turn,
    prints the response, and prints a timing line. Exits on 'exit', 'quit',
    or EOF, or if the very first turn fails (which usually means a config
    problem, not a transient error).

    Args:
        provider: Backend that builds the subprocess command and parses output.
        initial_session_id: If set, resume an existing provider session on turn 1.
        run_subprocess: Optional injected runner; defaults to subprocess.run.
        read_input: Optional injected input reader; defaults to console input.
        out: Optional output stream; defaults to stdout.
    """
    runner: RunnerFn = run_subprocess or _default_runner
    console = Console(file=out, highlight=False)

    session_id = initial_session_id
    session_id_printed = False
    turn = 0

    while True:
        try:
            if read_input is not None:
                user_input = read_input("> ")
            else:
                user_input = console.input("[bold cyan]> [/bold cyan]")
        except EOFError:
            console.print("[dim]Session ended.[/dim]")
            return

        stripped = user_input.strip()
        if not stripped:
            continue
        if stripped.lower() in _EXIT_WORDS:
            console.print("[dim]Session ended.[/dim]")
            return

        cmd = provider.build_command(stripped, session_id)
        t0 = time.perf_counter()
        try:
            result = runner(cmd)
        except subprocess.TimeoutExpired:
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            console.print(
                f"[bold red]\\[error][/bold red] {provider.name} timed out "
                f"after {elapsed_ms}ms"
            )
            if turn == 0 and session_id is None:
                return
            continue
        elapsed_ms = int((time.perf_counter() - t0) * 1000)

        if result.returncode != 0:
            console.print(
                f"[bold red]\\[error][/bold red] {provider.name} exited "
                f"{result.returncode}: {result.stderr}"
            )
            if turn == 0 and session_id is None:
                return
            continue

        try:
            parsed: ProviderTurnResult = provider.parse_output(result.stdout)
        except (ValueError, KeyError) as e:
            console.print(f"[bold red]\\[error][/bold red] could not parse output: {e}")
            console.print(result.stdout)
            if turn == 0 and session_id is None:
                return
            continue

        session_id = parsed.session_id
        if not session_id_printed:
            console.print(
                f"[dim]Session:[/dim] [cyan]{session_id}[/cyan] "
                f"[dim](use --resume {session_id} to continue later)[/dim]"
            )
            session_id_printed = True

        console.print(Markdown(parsed.response_text))
        parts = []
        if parsed.duration_api_ms is not None:
            parts.append(f"API: {parsed.duration_api_ms}ms")
        if parsed.duration_ms is not None:
            parts.append(f"Claude: {parsed.duration_ms}ms")
        parts.append(f"Proxy: {elapsed_ms}ms")
        console.print(f"[dim]{' | '.join(parts)}[/dim]")
        turn += 1

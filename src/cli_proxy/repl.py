from __future__ import annotations

from typing import Callable, TextIO

from rich.console import Console
from rich.markdown import Markdown

from .provider import Provider, ProviderTurnResult


_EXIT_WORDS = {"exit", "quit"}


def _default_runner(cmd: list[str]):
    import subprocess
    return subprocess.run(cmd, capture_output=True, text=True)


def run_repl(
    *,
    provider: Provider,
    initial_session_id: str | None,
    run_subprocess: Callable | None = None,
    read_input: Callable[[str], str] | None = None,
    out: TextIO | None = None,
) -> None:
    runner = run_subprocess or _default_runner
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
        result = runner(cmd)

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
        except Exception as e:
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
        turn += 1

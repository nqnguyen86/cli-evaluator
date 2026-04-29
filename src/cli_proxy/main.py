from __future__ import annotations

import argparse
import logging
import os
import sys

from .claude_provider import ClaudeProvider
from .repl import run_repl


def _parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="cli-proxy",
        description="Wraps `claude` and runs it as a REPL.",
    )
    p.add_argument(
        "--resume",
        default=None,
        help="Resume an existing Claude session by id.",
    )
    return p.parse_args(argv)


def _resolve_table_name() -> str:
    return os.environ.get("CLI_PROXY_CONTEXT_TABLE", "cli-proxy-context")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="[%(name)s] %(levelname)s: %(message)s",
    )
    args = _parse_args(argv if argv is not None else sys.argv[1:])

    provider = ClaudeProvider()
    print(f"[proxy] Started. Provider={provider.name}.")

    run_repl(
        provider=provider,
        initial_session_id=args.resume,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

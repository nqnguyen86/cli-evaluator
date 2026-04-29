from __future__ import annotations

from pathlib import Path

from .provider import ProviderTurnResult


class ClaudeProvider:
    name = "claude"

    def build_command(
        self, user_input: str, session_id: str | None
    ) -> list[str]:
        cmd = ["claude", "-p", user_input]
        if session_id is not None:
            cmd.extend(["--resume", session_id])
        cmd.extend(["--output-format", "json"])
        return cmd

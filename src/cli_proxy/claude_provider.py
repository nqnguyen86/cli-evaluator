from __future__ import annotations

import json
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

    def parse_output(self, stdout: str) -> ProviderTurnResult:
        try:
            data = json.loads(stdout)
        except json.JSONDecodeError as e:
            raise ValueError(f"claude output is not valid JSON: {e}") from e
        return ProviderTurnResult(
            session_id=data["session_id"],
            response_text=data["result"],
        )

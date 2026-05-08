from __future__ import annotations

import json
import re
from pathlib import Path

from .provider import ProviderTurnResult


_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*$")


class ClaudeProvider:
    """Provider that drives the official `claude` CLI binary as a subprocess."""

    name = "claude"

    def build_command(
        self, user_input: str, session_id: str | None
    ) -> list[str]:
        """Build the `claude -p ... --output-format json` argv for one turn.

        Args:
            user_input: Raw user prompt; passed through unchanged.
            session_id: If set, resume an existing Claude session via --resume.

        Returns:
            Argv list ready to hand to subprocess.run.
        """
        cmd = ["claude", "-p", user_input]
        if session_id is not None:
            cmd.extend(["--resume", session_id])
        cmd.extend(["--output-format", "json"])
        return cmd

    def parse_output(self, stdout: str) -> ProviderTurnResult:
        """Parse Claude's `--output-format json` stdout into a ProviderTurnResult.

        Args:
            stdout: Captured stdout from one `claude -p` invocation.

        Returns:
            Parsed turn result with session_id, response_text, and timings.

        Raises:
            ValueError: stdout is not valid JSON.
            KeyError: required field (session_id or result) is missing.
        """
        try:
            data = json.loads(stdout)
        except json.JSONDecodeError as e:
            raise ValueError(f"claude output is not valid JSON: {e}") from e
        session_id = data["session_id"]
        if not isinstance(session_id, str) or not _SESSION_ID_RE.fullmatch(session_id):
            # Reject anything that could be misread as a flag or shell metachar
            # when re-passed to `claude --resume <session_id>` next turn.
            raise ValueError(f"invalid session_id format: {session_id!r}")
        return ProviderTurnResult(
            session_id=session_id,
            response_text=data["result"],
            duration_ms=data.get("duration_ms"),
            duration_api_ms=data.get("duration_api_ms"),
        )

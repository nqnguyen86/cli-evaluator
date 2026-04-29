from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class ProviderTurnResult:
    session_id: str
    response_text: str


class Provider(Protocol):
    name: str

    def build_command(
        self, user_input: str, session_id: str | None
    ) -> list[str]:
        """Build subprocess argv. session_id=None means a new conversation."""
        ...

    def parse_output(self, stdout: str) -> ProviderTurnResult:
        """Extract session_id and displayable response from provider stdout."""
        ...

    def watched_paths(self, cwd: Path) -> list[Path]:
        """Files/directories to upload to DynamoDB context table."""
        ...

    def project_key(self, cwd: Path) -> str:
        """Stable identifier used as the prefix of context_key for this CWD."""
        ...

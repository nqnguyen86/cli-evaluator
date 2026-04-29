import json
from pathlib import Path

import pytest

from cli_proxy.claude_provider import ClaudeProvider


FIXTURE = Path(__file__).parent / "fixtures" / "claude_output_sample.json"


def test_build_command_first_turn_no_session():
    p = ClaudeProvider()
    cmd = p.build_command("hello", session_id=None)
    assert cmd == ["claude", "-p", "hello", "--output-format", "json"]


def test_build_command_with_session_id():
    p = ClaudeProvider()
    cmd = p.build_command("hello", session_id="abc-123")
    assert cmd == [
        "claude", "-p", "hello",
        "--resume", "abc-123",
        "--output-format", "json",
    ]


def test_build_command_preserves_user_input_unchanged():
    p = ClaudeProvider()
    weird = 'multi\nline "with quotes" and $shell chars'
    cmd = p.build_command(weird, session_id=None)
    assert weird in cmd


def test_parse_output_extracts_session_id_and_result():
    raw = FIXTURE.read_text(encoding="utf-8")
    p = ClaudeProvider()
    r = p.parse_output(raw)
    assert len(r.session_id) >= 8
    assert r.response_text.strip() != ""


def test_parse_output_synthetic_minimal():
    raw = json.dumps({"session_id": "uuid-1", "result": "the answer"})
    r = ClaudeProvider().parse_output(raw)
    assert r.session_id == "uuid-1"
    assert r.response_text == "the answer"


def test_parse_output_invalid_json_raises():
    with pytest.raises(ValueError):
        ClaudeProvider().parse_output("not json at all")


def test_parse_output_missing_field_raises():
    raw = json.dumps({"session_id": "x"})  # no `result`
    with pytest.raises(KeyError):
        ClaudeProvider().parse_output(raw)

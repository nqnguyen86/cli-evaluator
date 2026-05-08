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


# --- Unicode ---

def test_build_command_unicode_cjk():
    p = ClaudeProvider()
    inp = "你好，世界！请解释量子计算。"
    cmd = p.build_command(inp, session_id=None)
    assert inp in cmd


def test_build_command_unicode_emoji_and_rtl():
    p = ClaudeProvider()
    inp = "hello 🎉 مرحبا 🌍"
    cmd = p.build_command(inp, session_id=None)
    assert inp in cmd


def test_parse_output_unicode_response_text():
    raw = json.dumps({
        "session_id": "uuid-1",
        "result": "日本語の回答: 元気です 🎌\nArabic: مرحبا بالعالم",
        "duration_ms": 800,
    })
    r = ClaudeProvider().parse_output(raw)
    assert "元気" in r.response_text
    assert "مرحبا" in r.response_text
    assert r.duration_ms == 800


def test_parse_output_unicode_in_session_id():
    # session_ids are UUIDs in practice; parser must not break on any string
    raw = json.dumps({"session_id": "abc-123", "result": "Ñoño café résumé"})
    r = ClaudeProvider().parse_output(raw)
    assert "café" in r.response_text
    assert r.duration_ms is None


# --- duration_ms ---

def test_parse_output_duration_ms_present():
    raw = json.dumps({"session_id": "s1", "result": "ok", "duration_ms": 1234})
    r = ClaudeProvider().parse_output(raw)
    assert r.duration_ms == 1234


def test_parse_output_duration_ms_absent_is_none():
    raw = json.dumps({"session_id": "s1", "result": "ok"})
    r = ClaudeProvider().parse_output(raw)
    assert r.duration_ms is None


def test_parse_output_duration_api_ms_present():
    raw = json.dumps({"session_id": "s1", "result": "ok", "duration_ms": 1234, "duration_api_ms": 1200})
    r = ClaudeProvider().parse_output(raw)
    assert r.duration_api_ms == 1200
    assert r.duration_api_ms <= r.duration_ms


def test_parse_output_duration_api_ms_absent_is_none():
    raw = json.dumps({"session_id": "s1", "result": "ok"})
    r = ClaudeProvider().parse_output(raw)
    assert r.duration_api_ms is None


def test_parse_output_real_fixture_has_both_durations():
    raw = FIXTURE.read_text(encoding="utf-8")
    r = ClaudeProvider().parse_output(raw)
    assert r.duration_ms is not None and r.duration_ms > 0
    assert r.duration_api_ms is not None and r.duration_api_ms > 0
    assert r.duration_api_ms <= r.duration_ms


# --- session_id validation (defense against argv injection on next turn) ---

def test_parse_output_accepts_uuid_session_id():
    raw = json.dumps({"session_id": "550e8400-e29b-41d4-a716-446655440000", "result": "ok"})
    r = ClaudeProvider().parse_output(raw)
    assert r.session_id == "550e8400-e29b-41d4-a716-446655440000"


def test_parse_output_rejects_session_id_with_shell_metachars():
    raw = json.dumps({"session_id": "abc; rm -rf /", "result": "ok"})
    with pytest.raises(ValueError, match="session_id"):
        ClaudeProvider().parse_output(raw)


def test_parse_output_rejects_session_id_starting_with_dash():
    raw = json.dumps({"session_id": "--malicious", "result": "ok"})
    with pytest.raises(ValueError, match="session_id"):
        ClaudeProvider().parse_output(raw)


def test_parse_output_rejects_empty_session_id():
    raw = json.dumps({"session_id": "", "result": "ok"})
    with pytest.raises(ValueError, match="session_id"):
        ClaudeProvider().parse_output(raw)

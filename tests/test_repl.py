import io
import subprocess
from unittest.mock import MagicMock

from cli_proxy.provider import ProviderTurnResult
from cli_proxy.repl import run_repl


class _FakeRunResult:
    def __init__(self, returncode: int, stdout: str = "", stderr: str = ""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def _provider_with(results: list[ProviderTurnResult]):
    p = MagicMock()
    p.build_command.side_effect = lambda inp, sid: ["fake", inp]
    iterator = iter(results)
    p.parse_output.side_effect = lambda raw: next(iterator)
    return p


def test_first_turn_prints_session_id_then_response():
    p = _provider_with([ProviderTurnResult("uuid-1", "answer one")])
    runner = MagicMock(return_value=_FakeRunResult(0, '{"x": 1}'))
    out = io.StringIO()

    inputs = iter(["hello", "exit"])
    run_repl(
        provider=p,
        initial_session_id=None,
        run_subprocess=runner,
        read_input=lambda prompt: next(inputs),
        out=out,
    )

    text = out.getvalue()
    assert "uuid-1" in text
    assert "answer one" in text


def test_second_turn_uses_session_id_and_does_not_reprint_it():
    p = _provider_with([
        ProviderTurnResult("uuid-1", "first"),
        ProviderTurnResult("uuid-1", "second"),
    ])
    runner = MagicMock(return_value=_FakeRunResult(0, '{"x": 1}'))
    out = io.StringIO()

    inputs = iter(["a", "b", "exit"])
    run_repl(
        provider=p,
        initial_session_id=None,
        run_subprocess=runner,
        read_input=lambda prompt: next(inputs),
        out=out,
    )

    second_call = p.build_command.call_args_list[1]
    assert second_call.args == ("b", "uuid-1") or second_call.kwargs.get("session_id") == "uuid-1"
    # Session announcement line is printed exactly once (not repeated on turn 2).
    assert out.getvalue().count("Session: uuid-1") == 1


def test_initial_session_id_uses_resume():
    p = _provider_with([ProviderTurnResult("resumed-id", "ok")])
    runner = MagicMock(return_value=_FakeRunResult(0, '{"x": 1}'))
    out = io.StringIO()
    inputs = iter(["hi", "exit"])
    run_repl(
        provider=p,
        initial_session_id="resumed-id",
        run_subprocess=runner,
        read_input=lambda prompt: next(inputs),
        out=out,
    )
    first_call = p.build_command.call_args_list[0]
    assert first_call.args == ("hi", "resumed-id") or first_call.kwargs.get("session_id") == "resumed-id"


def test_exit_quit_eof_all_end_repl():
    for terminator in ["exit", "quit", EOFError()]:
        p = _provider_with([])
        runner = MagicMock(return_value=_FakeRunResult(0, '{"x": 1}'))
        out = io.StringIO()

        def reader(prompt, _t=terminator):
            if isinstance(_t, EOFError):
                raise _t
            return _t

        run_repl(
            provider=p,
            initial_session_id=None,
            run_subprocess=runner,
            read_input=reader,
            out=out,
        )
        p.build_command.assert_not_called()


def test_subprocess_failure_on_first_turn_ends_repl():
    p = _provider_with([])
    runner = MagicMock(return_value=_FakeRunResult(1, "", "boom"))
    out = io.StringIO()
    inputs = iter(["hello", "exit"])
    run_repl(
        provider=p,
        initial_session_id=None,
        run_subprocess=runner,
        read_input=lambda prompt: next(inputs),
        out=out,
    )
    assert "boom" in out.getvalue()
    p.parse_output.assert_not_called()


def test_subprocess_failure_on_later_turn_continues():
    p = MagicMock()
    p.build_command.side_effect = lambda inp, sid: ["fake", inp]
    p.parse_output.side_effect = [
        ProviderTurnResult("uuid-1", "first ok"),
    ]
    runner_results = [
        _FakeRunResult(0, '{"x": 1}'),
        _FakeRunResult(1, "", "transient err"),
    ]
    runner = MagicMock(side_effect=runner_results)
    out = io.StringIO()

    inputs = iter(["a", "b", "exit"])
    run_repl(
        provider=p,
        initial_session_id=None,
        run_subprocess=runner,
        read_input=lambda prompt: next(inputs),
        out=out,
    )
    text = out.getvalue()
    assert "first ok" in text
    assert "transient err" in text


# --- Unicode ---

def test_unicode_cjk_input_passes_through_to_provider():
    p = _provider_with([ProviderTurnResult("uuid-1", "ok")])
    runner = MagicMock(return_value=_FakeRunResult(0, '{"x": 1}'))
    out = io.StringIO()
    inp = "你好世界 🌏"
    inputs = iter([inp, "exit"])
    run_repl(
        provider=p,
        initial_session_id=None,
        run_subprocess=runner,
        read_input=lambda prompt: next(inputs),
        out=out,
    )
    first_call = p.build_command.call_args_list[0]
    assert first_call.args[0] == inp


def test_unicode_rtl_input_passes_through_to_provider():
    p = _provider_with([ProviderTurnResult("uuid-1", "ok")])
    runner = MagicMock(return_value=_FakeRunResult(0, '{"x": 1}'))
    out = io.StringIO()
    inp = "مرحبا بالعالم"
    inputs = iter([inp, "exit"])
    run_repl(
        provider=p,
        initial_session_id=None,
        run_subprocess=runner,
        read_input=lambda prompt: next(inputs),
        out=out,
    )
    first_call = p.build_command.call_args_list[0]
    assert first_call.args[0] == inp


def test_unicode_response_renders_without_error():
    response = "日本語: 元気です。Arabic: مرحبا. Emoji: 🎉🌍"
    p = _provider_with([ProviderTurnResult("uuid-1", response)])
    runner = MagicMock(return_value=_FakeRunResult(0, '{"x": 1}'))
    out = io.StringIO()
    inputs = iter(["hello", "exit"])
    run_repl(
        provider=p,
        initial_session_id=None,
        run_subprocess=runner,
        read_input=lambda prompt: next(inputs),
        out=out,
    )
    # Rich Markdown renders without crashing; some multibyte chars survive plain-text output
    text = out.getvalue()
    assert len(text) > 0


# --- Timing display ---

def test_timing_shows_proxy_ms_always():
    p = _provider_with([ProviderTurnResult("uuid-1", "done")])
    runner = MagicMock(return_value=_FakeRunResult(0, '{"x": 1}'))
    out = io.StringIO()
    inputs = iter(["hi", "exit"])
    run_repl(
        provider=p,
        initial_session_id=None,
        run_subprocess=runner,
        read_input=lambda prompt: next(inputs),
        out=out,
    )
    assert "Proxy:" in out.getvalue()
    assert "ms" in out.getvalue()


def test_timing_shows_claude_ms_when_duration_present():
    p = _provider_with([ProviderTurnResult("uuid-1", "done", duration_ms=987)])
    runner = MagicMock(return_value=_FakeRunResult(0, '{"x": 1}'))
    out = io.StringIO()
    inputs = iter(["hi", "exit"])
    run_repl(
        provider=p,
        initial_session_id=None,
        run_subprocess=runner,
        read_input=lambda prompt: next(inputs),
        out=out,
    )
    text = out.getvalue()
    assert "Claude: 987ms" in text
    assert "Proxy:" in text


def test_timing_omits_claude_ms_when_duration_absent():
    p = _provider_with([ProviderTurnResult("uuid-1", "done")])  # duration_ms=None
    runner = MagicMock(return_value=_FakeRunResult(0, '{"x": 1}'))
    out = io.StringIO()
    inputs = iter(["hi", "exit"])
    run_repl(
        provider=p,
        initial_session_id=None,
        run_subprocess=runner,
        read_input=lambda prompt: next(inputs),
        out=out,
    )
    text = out.getvalue()
    assert "Claude:" not in text
    assert "Proxy:" in text


def test_timing_shows_api_ms_when_present():
    p = _provider_with([ProviderTurnResult("uuid-1", "done", duration_ms=1000, duration_api_ms=950)])
    runner = MagicMock(return_value=_FakeRunResult(0, '{"x": 1}'))
    out = io.StringIO()
    inputs = iter(["hi", "exit"])
    run_repl(
        provider=p,
        initial_session_id=None,
        run_subprocess=runner,
        read_input=lambda prompt: next(inputs),
        out=out,
    )
    text = out.getvalue()
    assert "API: 950ms" in text
    assert "Claude: 1000ms" in text
    assert "Proxy:" in text


# --- Timeout handling ---

def test_subprocess_timeout_on_first_turn_ends_repl():
    p = _provider_with([])
    runner = MagicMock(side_effect=subprocess.TimeoutExpired(cmd=["fake"], timeout=5))
    out = io.StringIO()
    inputs = iter(["hello", "exit"])
    run_repl(
        provider=p,
        initial_session_id=None,
        run_subprocess=runner,
        read_input=lambda prompt: next(inputs),
        out=out,
    )
    assert "timed out" in out.getvalue().lower()
    p.parse_output.assert_not_called()


def test_subprocess_timeout_on_later_turn_continues():
    p = MagicMock()
    p.build_command.side_effect = lambda inp, sid: ["fake", inp]
    p.parse_output.side_effect = [ProviderTurnResult("uuid-1", "first ok")]
    runner = MagicMock(side_effect=[
        _FakeRunResult(0, '{"x": 1}'),
        subprocess.TimeoutExpired(cmd=["fake"], timeout=5),
    ])
    out = io.StringIO()
    inputs = iter(["a", "b", "exit"])
    run_repl(
        provider=p,
        initial_session_id=None,
        run_subprocess=runner,
        read_input=lambda prompt: next(inputs),
        out=out,
    )
    text = out.getvalue()
    assert "first ok" in text
    assert "timed out" in text.lower()


def test_timing_omits_api_ms_when_absent():
    p = _provider_with([ProviderTurnResult("uuid-1", "done", duration_ms=1000)])
    runner = MagicMock(return_value=_FakeRunResult(0, '{"x": 1}'))
    out = io.StringIO()
    inputs = iter(["hi", "exit"])
    run_repl(
        provider=p,
        initial_session_id=None,
        run_subprocess=runner,
        read_input=lambda prompt: next(inputs),
        out=out,
    )
    text = out.getvalue()
    assert "API:" not in text
    assert "Claude: 1000ms" in text
    assert "Proxy:" in text

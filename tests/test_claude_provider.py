from cli_proxy.claude_provider import ClaudeProvider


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

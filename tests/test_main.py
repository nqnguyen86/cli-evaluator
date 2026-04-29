from cli_proxy.main import _parse_args, _resolve_table_name


def test_parse_args_no_resume():
    args = _parse_args([])
    assert args.resume is None


def test_parse_args_with_resume():
    args = _parse_args(["--resume", "abc-123"])
    assert args.resume == "abc-123"


def test_resolve_table_name_default(monkeypatch):
    monkeypatch.delenv("CLI_PROXY_CONTEXT_TABLE", raising=False)
    assert _resolve_table_name() == "cli-proxy-context"


def test_resolve_table_name_env_override(monkeypatch):
    monkeypatch.setenv("CLI_PROXY_CONTEXT_TABLE", "custom-table")
    assert _resolve_table_name() == "custom-table"

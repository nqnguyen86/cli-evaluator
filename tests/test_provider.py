from cli_proxy.provider import ProviderTurnResult


def test_provider_turn_result_holds_session_and_response():
    r = ProviderTurnResult(session_id="abc-123", response_text="hello")
    assert r.session_id == "abc-123"
    assert r.response_text == "hello"

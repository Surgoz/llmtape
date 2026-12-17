from __future__ import annotations

from llmtape import Matcher, RequestData


def _req(url: str, body: object = None) -> RequestData:
    body_type = "json" if body is not None else "text"
    return RequestData(
        method="POST",
        url=url,
        headers={},
        body_type=body_type,
        body=body if body is not None else "",
    )


def test_matches_method_and_canonical_url() -> None:
    matcher = Matcher()
    expected = _req("https://api.example.com/v1/chat?b=2&a=1")
    actual = _req("https://API.example.com/v1/chat?a=1&b=2")
    assert matcher.compare(expected, actual) is None


def test_ignores_configured_query_params() -> None:
    matcher = Matcher.create(ignore_query_params=["api-version"])
    expected = _req("https://example.com/chat?api-version=2025-01-01")
    actual = _req("https://example.com/chat?api-version=2026-01-01")
    assert matcher.compare(expected, actual) is None


def test_strict_body_mismatch_gives_reason() -> None:
    matcher = Matcher(fields=("method", "url", "body"))
    expected = _req("https://api.example.com/v1/chat", {"messages": ["a"]})
    actual = _req("https://api.example.com/v1/chat", {"messages": ["b"]})
    reason = matcher.compare(expected, actual)
    assert reason is not None
    assert "body differs" in reason

from __future__ import annotations

from llmtape import REDACTED, Scrubber


def test_scrubs_credential_headers_case_insensitively() -> None:
    scrubber = Scrubber(include_env=False)
    headers = {
        "Authorization": "Bearer sk-proj-abcdefghijklmnopqrstuvwxyz",
        "X-API-KEY": "super-secret-key-123",
        "x-goog-api-key": "AIzaSyA1234567890abcdefghijklmnopqrstuv",
        "Content-Type": "application/json",
    }
    result = scrubber.scrub_headers(headers)
    assert result["authorization"] == REDACTED
    assert result["x-api-key"] == REDACTED
    assert result["x-goog-api-key"] == REDACTED
    assert result["content-type"] == "application/json"


def test_scrubs_provider_keys_and_env_secrets_in_nested_json() -> None:
    secret_env = "env-secret-value-987654321"
    scrubber = Scrubber(env={"MY_APP_TOKEN": secret_env, "SHORT_KEY": "abc"})
    payload = {
        "model": "gpt-4o-mini",
        "messages": [
            {
                "role": "system",
                "content": (
                    "Keys: sk-proj-abcdefghijklmnopqrstuvwxyz "
                    "sk-ant-api03-abcdefghijklmnopqrstuvwxyz "
                    "AIzaSyA1234567890abcdefghijklmnopqrstuv "
                    "Bearer abcdefghijklmnop123456 "
                    f"token={secret_env}"
                ),
            }
        ],
        "credentials": {"password": "hunter2hunter2", "client_secret": "shhh"},
    }
    original = repr(payload)
    cleaned = scrubber.scrub_value(payload)
    rendered = repr(cleaned)

    assert "sk-proj-" not in rendered
    assert "sk-ant-api03" not in rendered
    assert "AIzaSyA" not in rendered
    assert "abcdefghijklmnop123456" not in rendered
    assert secret_env not in rendered
    assert "hunter2hunter2" not in rendered
    assert "shhh" not in rendered
    assert "<REDACTED:MY_APP_TOKEN>" in rendered
    # Input was not mutated in place.
    assert repr(payload) == original


def test_custom_patterns() -> None:
    scrubber = Scrubber(
        include_env=False,
        extra_patterns=[r"CUSTOM_[A-Z0-9]{20}", (r"internal-\d+", "internal-***")],
    )
    text = "CUSTOM_ABCDEFGHIJ1234567890 and internal-42"
    assert scrubber.scrub_text(text) == f"{REDACTED} and internal-***"


def test_normalizes_top_level_volatile_fields_but_keeps_tool_call_ids() -> None:
    scrubber = Scrubber(include_env=False, normalize=True)
    body = {
        "id": "chatcmpl-xyz",
        "created": 1_760_000_123,
        "system_fingerprint": "fp_abc",
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "tool_calls": [{"id": "call_keep_me", "type": "function"}],
                }
            }
        ],
    }
    normalized = scrubber.normalize_response_body(body)
    assert normalized["id"] == "<normalized-id>"
    assert normalized["created"] == 1_700_000_000
    assert normalized["system_fingerprint"] == "<normalized-fingerprint>"
    assert normalized["choices"][0]["message"]["tool_calls"][0]["id"] == "call_keep_me"


def test_normalize_can_be_disabled() -> None:
    scrubber = Scrubber(include_env=False, normalize=False)
    assert scrubber.normalize_response_body({"id": "chatcmpl-xyz"}) == {"id": "chatcmpl-xyz"}

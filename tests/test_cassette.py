from __future__ import annotations

import json
from pathlib import Path

import pytest

from llmtape import (
    Cassette,
    CassetteError,
    CassetteNotFoundError,
    Interaction,
    RequestData,
    ResponseData,
)
from llmtape.cassette import decode_body, encode_body


def _sample_interaction() -> Interaction:
    return Interaction(
        request=RequestData(
            method="POST",
            url="https://api.example.com/v1/chat",
            headers={"content-type": "application/json"},
            body_type="json",
            body={"messages": [{"role": "user", "content": "héllo"}]},
        ),
        response=ResponseData(
            status=200,
            headers={"content-type": "application/json"},
            body_type="json",
            body={"answer": "hi"},
        ),
    )


def test_save_and_load_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "demo.json"
    cassette = Cassette(interactions=[_sample_interaction()])
    cassette.save(path)

    raw_text = path.read_text(encoding="utf-8")
    assert raw_text.endswith("\n")
    assert '"body": {\n' in raw_text  # pretty-printed JSON, not an escaped string
    assert "héllo" in raw_text

    loaded = Cassette.load(path)
    assert loaded.version == 1
    assert len(loaded.interactions) == 1
    loaded_req = loaded.interactions[0].request
    assert loaded_req.body == {"messages": [{"role": "user", "content": "héllo"}]}
    assert loaded_req.body_bytes() == b'{"messages":[{"role":"user","content":"h\xc3\xa9llo"}]}'


@pytest.mark.parametrize(
    ("raw", "content_type", "expected_type"),
    [
        (b'{"a": 1}', "application/json", "json"),
        (b'{"a": 1}', "text/plain", "json"),
        (b"data: [DONE]\n\n", "text/event-stream", "text"),
        (b"\xff\xfe\x00binary", "application/octet-stream", "base64"),
        (b"", "application/json", "text"),
    ],
)
def test_body_codec(raw: bytes, content_type: str, expected_type: str) -> None:
    body_type, body = decode_body(raw, content_type)
    assert body_type == expected_type
    encoded = encode_body(body_type, body)
    if expected_type == "json":
        # JSON bodies are canonicalized to compact separators for deterministic matching.
        assert json.loads(encoded) == json.loads(raw)
    else:
        assert encoded == raw


def test_missing_cassette_raises_not_found(tmp_path: Path) -> None:
    with pytest.raises(CassetteNotFoundError):
        Cassette.load(tmp_path / "missing.json")


def test_unsupported_version_raises(tmp_path: Path) -> None:
    path = tmp_path / "future.json"
    path.write_text(json.dumps({"version": 999, "interactions": []}), encoding="utf-8")
    with pytest.raises(CassetteError, match="Unsupported cassette version"):
        Cassette.load(path)


def test_malformed_interaction_raises(tmp_path: Path) -> None:
    path = tmp_path / "broken.json"
    path.write_text(
        json.dumps({"version": 1, "interactions": [{"request": {}}]}),
        encoding="utf-8",
    )
    with pytest.raises(CassetteError, match="Malformed"):
        Cassette.load(path)

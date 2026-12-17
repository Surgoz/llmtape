from __future__ import annotations

import asyncio
from pathlib import Path

import anthropic
import httpx
import httpx2
import openai

import llmtape
from tests.conftest import (
    ANTHROPIC_SSE_BODY,
    ANTHROPIC_URL,
    OPENAI_SSE_BODY,
    OPENAI_URL,
    anthropic_payload,
    openai_payload,
)


def test_openai_sync_record_and_offline_replay(tmp_path: Path) -> None:
    path = tmp_path / "openai.json"
    secret = "sk-proj-1234567890abcdefghijklmnopqrstuvwxyz"
    down = httpx2.MockTransport(
        lambda req: httpx2.Response(
            200, json=openai_payload("refund processed"), headers={"x-request-id": "req_1"}
        )
    )

    with llmtape.use(path, transport=down):
        client = openai.OpenAI(api_key=secret, base_url="https://api.openai.com/v1")
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "Was my refund processed?"}],
        )
        assert resp.choices[0].message.content == "refund processed"

    cassette_text = path.read_text(encoding="utf-8")
    assert secret not in cassette_text
    assert "REDACTED" in cassette_text

    def fail_network(request: httpx2.Request) -> httpx2.Response:
        raise AssertionError(f"Unexpected network call: {request.url}")

    with llmtape.use(path, mode="replay", transport=httpx2.MockTransport(fail_network)):
        client = openai.OpenAI(api_key="dummy", base_url="https://api.openai.com/v1")
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "Was my refund processed?"}],
        )
        assert resp.choices[0].message.content == "refund processed"


def test_openai_streaming_sse_replay(tmp_path: Path) -> None:
    path = tmp_path / "openai_stream.json"
    down = httpx2.MockTransport(
        lambda req: httpx2.Response(
            200, content=OPENAI_SSE_BODY.encode(), headers={"content-type": "text/event-stream"}
        )
    )

    def collect(stream: object) -> str:
        return "".join(
            chunk.choices[0].delta.content or "" for chunk in stream  # type: ignore[union-attr]
        )

    with llmtape.use(path, transport=down):
        client = openai.OpenAI(api_key="sk-test-1234567890123456")
        chunks = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "Say hello"}],
            stream=True,
        )
        assert collect(chunks) == "Hello world"

    with llmtape.use(path, mode="replay"):
        client = openai.OpenAI(api_key="sk-test-1234567890123456")
        chunks = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "Say hello"}],
            stream=True,
        )
        assert collect(chunks) == "Hello world"


def test_openai_async_record_and_replay(tmp_path: Path) -> None:
    path = tmp_path / "openai_async.json"
    down = httpx2.MockTransport(lambda req: httpx2.Response(200, json=openai_payload("async ok")))

    async def record_call() -> str | None:
        with llmtape.use(path, async_transport=down):
            client = openai.AsyncOpenAI(api_key="sk-test-1234567890123456")
            resp = await client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": "ping"}],
            )
            return resp.choices[0].message.content

    async def replay_call() -> str | None:
        with llmtape.use(path, mode="replay"):
            client = openai.AsyncOpenAI(api_key="sk-test-1234567890123456")
            resp = await client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": "ping"}],
            )
            return resp.choices[0].message.content

    assert asyncio.run(record_call()) == "async ok"
    assert asyncio.run(replay_call()) == "async ok"


def test_openai_with_legacy_httpx_client(tmp_path: Path) -> None:
    path = tmp_path / "legacy.json"
    down = httpx.MockTransport(lambda req: httpx.Response(200, json=openai_payload("legacy ok")))

    with llmtape.use(path, transport=down):
        client = openai.OpenAI(
            api_key="sk-test-1234567890123456",
            http_client=httpx.Client(),
        )
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "ping"}],
        )
        assert resp.choices[0].message.content == "legacy ok"

    with llmtape.use(path, mode="replay"):
        client = openai.OpenAI(
            api_key="sk-test-1234567890123456",
            http_client=httpx.Client(),
        )
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "ping"}],
        )
        assert resp.choices[0].message.content == "legacy ok"


def test_anthropic_sync_and_streaming_replay(tmp_path: Path) -> None:
    path = tmp_path / "anthropic.json"
    secret = "sk-ant-api03-1234567890abcdefghijklmnopqrstuvwxyz"
    down = httpx2.MockTransport(lambda req: httpx2.Response(200, json=anthropic_payload()))

    with llmtape.use(path, transport=down):
        client = anthropic.Anthropic(api_key=secret)
        msg = client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=64,
            messages=[{"role": "user", "content": "Hello"}],
        )
        assert msg.content[0].text == "Hi there!"  # type: ignore[union-attr]

    assert secret not in path.read_text(encoding="utf-8")

    with llmtape.use(path, mode="replay"):
        client = anthropic.Anthropic(api_key=secret)
        msg = client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=64,
            messages=[{"role": "user", "content": "Hello"}],
        )
        assert msg.content[0].text == "Hi there!"  # type: ignore[union-attr]


def test_anthropic_async_streaming_replay(tmp_path: Path) -> None:
    path = tmp_path / "anthropic_stream.json"
    down = httpx2.MockTransport(
        lambda req: httpx2.Response(
            200, content=ANTHROPIC_SSE_BODY.encode(), headers={"content-type": "text/event-stream"}
        )
    )

    async def stream_text(mode: llmtape.Mode) -> str:
        kwargs = {} if mode == "replay" else {"async_transport": down}
        with llmtape.use(path, mode=mode, **kwargs):
            client = anthropic.AsyncAnthropic(api_key="sk-ant-api03-1234567890123456")
            parts: list[str] = []
            async with client.messages.stream(
                model="claude-haiku-4-5",
                max_tokens=64,
                messages=[{"role": "user", "content": "Hi"}],
            ) as stream:
                async for event in stream:
                    if event.type == "content_block_delta":
                        parts.append(event.delta.text)  # type: ignore[union-attr]
            return "".join(parts)

    assert asyncio.run(stream_text("once")) == "Hi stream"
    assert asyncio.run(stream_text("replay")) == "Hi stream"


def test_endpoints_constants_match_sdk_urls() -> None:
    assert OPENAI_URL.endswith("/v1/chat/completions")
    assert ANTHROPIC_URL.endswith("/v1/messages")

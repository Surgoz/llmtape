"""llmtape demo — record one real exchange, then replay it forever.

Run it twice to see the difference:

    LLMTAPE_MODE=record python examples/demo.py   # calls the provider, writes a cassette
    LLMTAPE_MODE=replay python examples/demo.py   # replays offline: 0 network calls

The provider here is a local stub so the demo needs no API key and no network.
Point ``llmtape.use(...)`` at your real client to capture real traffic instead.
"""

from __future__ import annotations

import os
from pathlib import Path

import httpx

import llmtape

MODE = os.environ.get("LLMTAPE_MODE", "once")
CASSETTE = Path("cassettes/chat.json")
ENDPOINT = "https://api.openai.com/v1/chat/completions"


def stub_provider(request: httpx.Request) -> httpx.Response:
    """Stand-in for the real provider. Never reached during replay."""
    return httpx.Response(
        200,
        json={
            "id": "chatcmpl-live-123",
            "created": 1_760_000_000,
            "choices": [
                {"index": 0, "message": {"role": "assistant", "content": "Hello!"}}
            ],
            "usage": {"prompt_tokens": 9, "completion_tokens": 2, "total_tokens": 11},
        },
    )


class ForbiddenTransport(httpx.BaseTransport):
    """Fails loudly if replay ever touches the network."""

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        raise AssertionError(f"replay must not call the network: {request.url}")

    def close(self) -> None:
        return None


def main() -> None:
    print(f"$ python examples/demo.py      (LLMTAPE_MODE={MODE})")
    transport = ForbiddenTransport() if MODE == "replay" else httpx.MockTransport(stub_provider)

    with llmtape.use(CASSETTE, mode=MODE, transport=transport) as tape:
        with httpx.Client() as client:
            resp = client.post(
                ENDPOINT,
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": "Say hello"}],
                },
            )
        body = resp.json()
        print(f"POST {ENDPOINT}")
        print(f"  → {resp.status_code}  id={body['id']}  tokens={body['usage']['total_tokens']}")
        print(f'  "{body["choices"][0]["message"]["content"]}"')

    if MODE == "record":
        print(f"  recorded → {CASSETTE}  ({len(tape.interactions)} interaction, secrets scrubbed)")
    else:
        print("  replayed from cassette  (0 network calls, 0 tokens billed)")

    if CASSETTE.exists():
        print()
        print(f"$ head -c 360 {CASSETTE}")
        print(CASSETTE.read_text(encoding="utf-8")[:360].rstrip())


if __name__ == "__main__":
    main()

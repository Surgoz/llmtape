from __future__ import annotations

from typing import Any

OPENAI_URL = "https://api.openai.com/v1/chat/completions"
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"


def openai_payload(text: str = "Hello!") -> dict[str, Any]:
    return {
        "id": "chatcmpl-live-123",
        "object": "chat.completion",
        "created": 1_760_000_000,
        "model": "gpt-4o-mini",
        "system_fingerprint": "fp_live_abc",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": text},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14},
    }


OPENAI_SSE_BODY = (
    'data: {"id":"chatcmpl-live-123","object":"chat.completion.chunk","created":1760000000,'
    '"model":"gpt-4o-mini","choices":[{"index":0,"delta":{"role":"assistant","content":""},'
    '"finish_reason":null}]}\n\n'
    'data: {"id":"chatcmpl-live-123","object":"chat.completion.chunk","created":1760000000,'
    '"model":"gpt-4o-mini","choices":[{"index":0,"delta":{"content":"Hello"},"finish_reason":null}]}\n\n'
    'data: {"id":"chatcmpl-live-123","object":"chat.completion.chunk","created":1760000000,'
    '"model":"gpt-4o-mini","choices":[{"index":0,"delta":{"content":" world"},'
    '"finish_reason":"stop"}]}\n\n'
    "data: [DONE]\n\n"
)


def anthropic_payload(text: str = "Hi there!") -> dict[str, Any]:
    return {
        "id": "msg_live_123",
        "type": "message",
        "role": "assistant",
        "model": "claude-haiku-4-5",
        "content": [{"type": "text", "text": text}],
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 8, "output_tokens": 5},
    }


ANTHROPIC_SSE_BODY = (
    'event: message_start\ndata: {"type":"message_start","message":{"id":"msg_live_123",'
    '"type":"message","role":"assistant","model":"claude-haiku-4-5","content":[],'
    '"stop_reason":null,"stop_sequence":null,"usage":{"input_tokens":8,"output_tokens":1}}}\n\n'
    'event: content_block_start\ndata: {"type":"content_block_start","index":0,'
    '"content_block":{"type":"text","text":""}}\n\n'
    'event: content_block_delta\ndata: {"type":"content_block_delta","index":0,'
    '"delta":{"type":"text_delta","text":"Hi stream"}}\n\n'
    'event: content_block_stop\ndata: {"type":"content_block_stop","index":0}\n\n'
    'event: message_delta\ndata: {"type":"message_delta","delta":{"stop_reason":"end_turn",'
    '"stop_sequence":null},"usage":{"output_tokens":5}}\n\n'
    'event: message_stop\ndata: {"type":"message_stop"}\n\n'
)

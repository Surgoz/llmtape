"""Quickstart example mirroring the README.

Run from the repo root:
    pytest --llmtape-record examples/test_chat.py   # records with a real OPENAI_API_KEY
    pytest --llmtape-mode=replay examples/test_chat.py
"""

import pytest
from openai import OpenAI


@pytest.mark.llmtape("quickstart.json")
def test_summarizer() -> None:
    client = OpenAI()
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": "Summarize: the refund was processed."}],
    )
    assert resp.choices[0].message.content is not None

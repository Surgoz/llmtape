# Contributing to llmtape

Thanks for considering a contribution! llmtape is built in the open, and small, focused PRs are very welcome.

## Setup

We use [`uv`](https://docs.astral.sh/uv/) (or any standard Python ≥3.10 virtualenv):

```bash
git clone https://github.com/rakeshaipro/llmtape.git
cd llmtape
uv venv
uv pip install -e ".[dev]"
```

## Checks before opening a PR

```bash
uv run coverage run -m pytest
uv run coverage report -m
uv run ruff check .
uv run mypy
```

All tests must pass **offline** — never commit real API keys or unscrubbed cassettes. CI runs with `LLMTAPE_MODE=replay`.

## Project layout

- `src/llmtape/cassette.py` — versioned cassette schema, JSON load/save, canonical bodies
- `src/llmtape/scrubber.py` — header, body, and environment secret redaction
- `src/llmtape/matcher.py` — request-to-interaction matching
- `src/llmtape/session.py` — `Tape` state machine and `use()` context manager
- `src/llmtape/transport.py` — sync/async `httpx` transports
- `src/llmtape/plugin.py` — pytest plugin (`@pytest.mark.llmtape`, `llmtape` fixture)

## Picking up an issue

Issues labeled [`good first issue`](https://github.com/rakeshaipro/llmtape/labels/good%20first%20issue) are scoped for newcomers. Comment on the issue before starting so we don't duplicate work.

## Privacy checklist for cassette fixtures

When adding a cassette under `tests/fixtures/` or `examples/`:
1. Only use synthetic prompts — never paste real customer data.
2. Verify no `sk-...`, `sk-ant-...`, or personal tokens appear anywhere in the file.
3. Prefer minimal payloads that exercise one behavior.

"""Request matching for replayed interactions."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from llmtape.cassette import RequestData

MatchField = Literal["method", "url", "body"]

_MAX_DIFF_CHARS = 400


def _canonical_url(url: str, ignored_params: frozenset[str]) -> str:
    parts = urlsplit(url)
    query = urlencode(
        sorted(
            (key, value)
            for key, value in parse_qsl(parts.query, keep_blank_values=True)
            if key not in ignored_params
        )
    )
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path, query, ""))


def _snippet(value: object) -> str:
    rendered = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
    if len(rendered) > _MAX_DIFF_CHARS:
        return rendered[: _MAX_DIFF_CHARS - 3] + "..."
    return rendered


@dataclass(slots=True)
class Matcher:
    """Decides whether an outgoing request matches a recorded interaction.

    By default requests match on ``method`` and canonical ``url``. Include
    ``"body"`` in ``fields`` for strict payload verification in multi-turn tests.
    """

    fields: tuple[MatchField, ...] = ("method", "url")
    ignore_query_params: frozenset[str] = field(default_factory=frozenset)

    @classmethod
    def create(
        cls,
        fields: Iterable[MatchField] = ("method", "url"),
        *,
        ignore_query_params: Iterable[str] = (),
    ) -> Matcher:
        """Build a matcher from iterables (convenience for callers)."""
        return cls(
            fields=tuple(fields),
            ignore_query_params=frozenset(ignore_query_params),
        )

    def compare(self, expected: RequestData, actual: RequestData) -> str | None:
        """Return ``None`` on match, or a human-readable reason on mismatch."""
        if "method" in self.fields and expected.method.upper() != actual.method.upper():
            return f"method differs: expected {expected.method}, got {actual.method}"

        if "url" in self.fields:
            left = _canonical_url(expected.url, self.ignore_query_params)
            right = _canonical_url(actual.url, self.ignore_query_params)
            if left != right:
                return f"url differs: expected {left!r}, got {right!r}"

        if "body" in self.fields:
            left_body = expected.body if expected.body_type == "json" else expected.body_bytes()
            right_body = actual.body if actual.body_type == "json" else actual.body_bytes()
            if left_body != right_body:
                return (
                    f"body differs: expected {_snippet(left_body)}, got {_snippet(right_body)}"
                )
        return None

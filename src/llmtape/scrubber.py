"""Secret redaction and response normalization for recorded cassettes."""

from __future__ import annotations

import os
import re
from collections.abc import Iterable, Mapping
from typing import Any

REDACTED = "<REDACTED>"

# Order matters: provider-specific prefixes (sk-ant-) must precede generic sk-.
_DEFAULT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsk-ant-[A-Za-z0-9_-]{12,}\b"), "sk-ant-***"),
    (re.compile(r"\bsk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_-]{16,}\b"), "sk-***"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"), "AIza***"),
    (re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{10,}"), "Bearer ***"),
)

SENSITIVE_HEADERS: frozenset[str] = frozenset(
    {
        "authorization",
        "proxy-authorization",
        "x-api-key",
        "api-key",
        "x-goog-api-key",
        "cookie",
        "set-cookie",
        "x-amz-security-token",
        "x-aws-api-key",
    }
)

SENSITIVE_JSON_KEYS: frozenset[str] = frozenset(
    {
        "api_key",
        "apikey",
        "access_token",
        "refresh_token",
        "id_token",
        "client_secret",
        "password",
        "secret",
        "authorization",
        "x-api-key",
        "api-key",
    }
)

_ENV_SECRET_MARKERS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL")
_ENV_MIN_LENGTH = 8


def _compile_pattern(pattern: str | re.Pattern[str]) -> re.Pattern[str]:
    return re.compile(pattern) if isinstance(pattern, str) else pattern


class Scrubber:
    """Removes credentials from recorded traffic and stabilizes volatile metadata.

    Parameters
    ----------
    extra_patterns:
        Additional regexes (or ``(regex, replacement)`` pairs) to redact in strings.
    include_env:
        If ``True`` (default), values of environment variables whose names contain
        ``KEY``, ``TOKEN``, ``SECRET``, ``PASSWORD``, or ``CREDENTIAL`` are redacted.
    env:
        Optional explicit environment mapping (useful in tests).
    normalize:
        If ``True`` (default), top-level provider IDs/timestamps and volatile
        response headers are normalized so re-recording yields clean git diffs.
    """

    def __init__(
        self,
        *,
        extra_patterns: Iterable[str | re.Pattern[str] | tuple[str, str]] = (),
        include_env: bool = True,
        env: Mapping[str, str] | None = None,
        normalize: bool = True,
    ) -> None:
        self.normalize = normalize
        patterns: list[tuple[re.Pattern[str], str]] = list(_DEFAULT_PATTERNS)
        for item in extra_patterns:
            raw_pattern: str | re.Pattern[str]
            replacement: str
            if isinstance(item, tuple):
                raw_pattern, replacement = item
            else:
                raw_pattern, replacement = item, REDACTED
            patterns.append((_compile_pattern(raw_pattern), replacement))
        self._patterns = tuple(patterns)

        env_secrets: list[tuple[str, str]] = []
        if include_env:
            source = os.environ if env is None else env
            for name, value in source.items():
                upper = name.upper()
                if (
                    len(value) >= _ENV_MIN_LENGTH
                    and any(marker in upper for marker in _ENV_SECRET_MARKERS)
                    and not value.startswith("***")
                ):
                    env_secrets.append((value, f"<REDACTED:{name}>"))
        self._env_secrets = tuple(sorted(env_secrets, key=lambda pair: len(pair[0]), reverse=True))

    def scrub_text(self, text: str) -> str:
        """Redact known secrets from an arbitrary string."""
        for secret, replacement in self._env_secrets:
            if secret in text:
                text = text.replace(secret, replacement)
        for pattern, replacement in self._patterns:
            text = pattern.sub(replacement, text)
        return text

    def scrub_headers(self, headers: Mapping[str, str]) -> dict[str, str]:
        """Lowercase header names and redact credential headers."""
        return {
            name.lower(): REDACTED if name.lower() in SENSITIVE_HEADERS else self.scrub_text(value)
            for name, value in headers.items()
        }

    def scrub_value(self, value: Any) -> Any:
        """Recursively scrub a JSON-compatible structure without mutating it."""
        if isinstance(value, Mapping):
            return {
                str(key): REDACTED
                if str(key).lower() in SENSITIVE_JSON_KEYS and isinstance(item, str)
                else self.scrub_value(item)
                for key, item in value.items()
            }
        if isinstance(value, list | tuple):
            return [self.scrub_value(item) for item in value]
        if isinstance(value, str):
            return self.scrub_text(value)
        return value

    def normalize_response_body(self, body: Any) -> Any:
        """Normalize volatile top-level provider fields (ids, timestamps).

        Only top-level metadata is touched: nested tool-call IDs and user content
        are left intact because applications may send them back in later turns.
        """
        if not self.normalize or not isinstance(body, Mapping):
            return body
        normalized = dict(body)
        if isinstance(normalized.get("id"), str):
            normalized["id"] = "<normalized-id>"
        for key in ("created", "created_at", "updated_at"):
            if isinstance(normalized.get(key), int | float) and not isinstance(
                normalized.get(key), bool
            ):
                normalized[key] = 1_700_000_000
        if isinstance(normalized.get("system_fingerprint"), str):
            normalized["system_fingerprint"] = "<normalized-fingerprint>"
        return normalized

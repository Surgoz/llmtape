from __future__ import annotations

from pathlib import Path

import httpx
from _pytest.pytester import Pytester

_PLUGIN_TEST = """
import httpx
import pytest

@pytest.mark.llmtape("chat.json")
def test_chat(llmtape):
    resp = httpx.post("https://api.example.com/chat", json={"q": "hi"})
    assert resp.status_code == 200
    assert resp.json()["echo"] == "hi"
    assert llmtape.calls_made == 1
"""


def _seed_cassette(pytester: Pytester, name: str = "chat.json") -> Path:
    import llmtape

    path = pytester.path / "tests" / "cassettes" / name
    down = httpx.MockTransport(lambda req: httpx.Response(200, json={"echo": req.json()["q"]}))
    with llmtape.use(path, transport=down):
        httpx.post("https://api.example.com/chat", json={"q": "hi"})
    return path


_OFFLINE_CONFTEST = """
import httpx

def fake_handle(self, request):
    import json
    return httpx.Response(200, json={"echo": json.loads(request.read())["q"]})

httpx.HTTPTransport.handle_request = fake_handle
"""


def test_marker_records_then_replays_offline(pytester: Pytester) -> None:
    pytester.makepyfile(test_chat=_PLUGIN_TEST, conftest=_OFFLINE_CONFTEST)
    record = pytester.runpytest("--llmtape-record")
    record.assert_outcomes(passed=1)

    cassette = pytester.path / "tests" / "cassettes" / "chat.json"
    assert cassette.is_file()

    replay = pytester.runpytest("--llmtape-mode=replay")
    replay.assert_outcomes(passed=1)


def test_replay_missing_cassette_fails_with_hint(pytester: Pytester) -> None:
    pytester.makepyfile(test_chat=_PLUGIN_TEST, conftest=_OFFLINE_CONFTEST)
    result = pytester.runpytest("--llmtape-mode=replay")
    result.assert_outcomes(errors=1)
    result.stdout.fnmatch_lines(["*Cassette not found in replay mode*", "*--llmtape-mode=record*"])


def test_unmarked_test_is_not_intercepted(pytester: Pytester) -> None:
    pytester.makepyfile(
        test_plain="""
        import httpx
        def test_unmarked():
            resp = httpx.post("https://api.example.com/chat")
            assert resp.status_code == 200
        """
    )
    # Custom transport isn't wired, so the request actually reaches MockTransport via
    # a markerless check: no cassette directory should be created.
    pytester.makepyfile(
        conftest="""
        import httpx
        _orig = httpx.HTTPTransport.handle_request
        def fake(self, request):
            return httpx.Response(200)
        httpx.HTTPTransport.handle_request = fake
        """
    )
    result = pytester.runpytest()
    result.assert_outcomes(passed=1)
    assert not (pytester.path / "tests" / "cassettes").exists()


def test_auto_named_cassette_and_fixture_without_marker(pytester: Pytester) -> None:
    pytester.makepyfile(
        test_auto="""
        import httpx
        import llmtape

        def test_uses_fixture(llmtape):
            resp = httpx.post("https://api.example.com/auto", json={"n": 1})
            assert resp.status_code == 200
        """
    )
    # Seed the auto-named cassette for this nodeid.
    import llmtape

    slug = "test_auto.py_test_uses_fixture"
    cassette = pytester.path / "tests" / "cassettes" / f"{slug}.json"
    down = httpx.MockTransport(lambda req: httpx.Response(200, json={"ok": True}))
    with llmtape.use(cassette, transport=down):
        httpx.post("https://api.example.com/auto", json={"n": 1})

    result = pytester.runpytest("--llmtape-mode=replay")
    result.assert_outcomes(passed=1)


def test_path_traversal_in_marker_is_rejected(pytester: Pytester) -> None:
    pytester.makepyfile(
        test_evil="""
        import pytest
        @pytest.mark.llmtape("../evil.json")
        def test_evil():
            pass
        """
    )
    result = pytester.runpytest()
    result.assert_outcomes(errors=1)
    result.stdout.fnmatch_lines(["*must stay inside*"])
    assert not (pytester.path / "tests" / "evil.json").exists()

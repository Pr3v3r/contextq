"""Offline provider contract tests; no model downloads or network calls."""

import json
from contextlib import contextmanager

import httpx
import pytest

from backend import answers

HITS = [{"page": 2, "chunk_index": 7, "text": "Dashboard :8090\nhttp://localhost:8090"}]


@pytest.fixture(autouse=True)
def config(monkeypatch):
    monkeypatch.setenv("ANSWER_MODE", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "mock")


def provider(monkeypatch, pieces, status=200, finish="STOP"):
    captured = {}

    @contextmanager
    def stream(*args, **kwargs):
        captured.update(kwargs["json"])
        request = httpx.Request("POST", "https://example.invalid")
        frames = [
            "data: "
            + json.dumps(
                {
                    "candidates": [
                        {
                            "content": {"parts": [{"text": piece}]},
                            "finishReason": finish,
                        }
                    ]
                }
            )
            for piece in pieces
        ]
        yield httpx.Response(status, request=request, text="\n".join(frames))

    monkeypatch.setattr(answers.httpx, "stream", stream)
    return captured


def test_structured_evidence_and_history(monkeypatch):
    def forbidden(*args):
        raise AssertionError("extractor must not gate Gemini")

    monkeypatch.setattr(answers, "passages", forbidden)
    captured = provider(monkeypatch, ["Port ", "8090 [page 2]"])
    history = [{"role": "user", "content": "Tell me about the dashboard"}]
    events = list(answers.generate("What port?", HITS, history))
    assert "".join(e.get("text", "") for e in events) == "Port 8090 [page 2]"
    payload = json.loads(captured["contents"][0]["parts"][0]["text"])
    assert payload["evidence"] == HITS
    assert payload["history"] == history
    assert events[-1]["sources"] == HITS


def test_abstention(monkeypatch):
    provider(monkeypatch, ["INSUF", "FICIENT"])
    events = list(answers.generate("Unrelated?", HITS))
    assert events[0]["text"] == answers.ABSTAIN
    assert not events[-1]["sources"]


@pytest.mark.parametrize("text", ["Port 8090", "Port 8090 [page 99]"])
def test_bad_citations(monkeypatch, text):
    provider(monkeypatch, [text])
    with pytest.raises(answers.AnswerError, match="invalid_citations"):
        list(answers.generate("Port?", HITS))


@pytest.mark.parametrize(
    "status,code",
    [(429, "gemini_quota"), (403, "gemini_auth"), (500, "gemini_unavailable")],
)
def test_provider_error(monkeypatch, status, code):
    provider(monkeypatch, [], status)
    with pytest.raises(answers.AnswerError, match=code):
        list(answers.generate("Port?", HITS))


def test_missing_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY")
    with pytest.raises(answers.AnswerError, match="gemini_not_configured"):
        list(answers.generate("Port?", HITS))


def test_greeting(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY")
    events = list(answers.generate("Hi", []))
    assert events[0]["text"].startswith("Hello")
    assert events[-1]["usage"]["calls"] == 0


def test_followup_and_summary():
    assert "dashboard" in answers.retrieval_question(
        "What about it?", [{"role": "user", "content": "dashboard"}]
    )
    assert answers.summary_request("Summarize this PDF")


def test_overview_caveat_only_for_overview(monkeypatch):
    captured_focused = provider(monkeypatch, ["Port 8090 [page 2]"])
    list(answers.generate("What port?", HITS, overview=False))
    focused = captured_focused["system_instruction"]["parts"][0]["text"]
    captured_overview = provider(monkeypatch, ["Overview [page 2]."])
    list(answers.generate("Summarize", HITS, overview=True))
    overview = captured_overview["system_instruction"]["parts"][0]["text"]
    assert "Do not add coverage caveats" in focused
    assert "coverage may be partial" not in focused
    assert "coverage may be partial" in overview
    assert "without citing that note" in overview


def test_incomplete(monkeypatch):
    provider(monkeypatch, ["Port 8090 [page 2]"], finish="MAX_TOKENS")
    with pytest.raises(answers.AnswerError, match="incomplete_generation"):
        list(answers.generate("Port?", HITS))

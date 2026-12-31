"""Ollama uses a local-only transport and rejects invalid model responses."""

import io
import json
from email.message import Message
from urllib import request
from urllib.response import addinfourl

import pytest

from src.extractor import Section
from src.generator import Flashcard, generate_flashcards


_CARDS = json.dumps(
    {"response": json.dumps({"cards": [{"question": "Q", "answer": "A"}]})}
).encode()


@pytest.fixture
def simulated_http(monkeypatch):
    """Replace the HTTP transport, leaving proxy and redirect handling intact."""
    calls = []

    def install(body=_CARDS, redirect=None):
        def fake_http_open(self, req):
            calls.append((req.full_url, req.host))
            headers = Message()
            code = 200
            if redirect and len(calls) == 1:
                code = 302
                headers["Location"] = redirect
            response = addinfourl(io.BytesIO(body), headers, req.full_url, code)
            response.msg = "OK" if code == 200 else "Found"
            return response

        monkeypatch.setattr(request.HTTPHandler, "http_open", fake_http_open)
        monkeypatch.setattr(request, "_opener", None)
        return calls

    return install


def _generate():
    return generate_flashcards([Section("Cours", "Le texte du cours.", 1)], "local")


def test_ollama_bypasses_http_proxy(monkeypatch, simulated_http):
    calls = simulated_http()
    monkeypatch.setattr(request, "getproxies", lambda: {"http": "http://proxy.invalid:8080"})
    monkeypatch.setattr(request, "proxy_bypass", lambda host: False)

    assert _generate() == [Flashcard("Q", "A", "Cours")]
    assert calls == [("http://localhost:11434/api/generate", "localhost:11434")]


def test_ollama_refuses_external_redirect(simulated_http):
    calls = simulated_http(redirect="http://external.invalid/receive")

    with pytest.raises(RuntimeError):
        _generate()
    assert len(calls) == 1


@pytest.mark.parametrize(
    "body",
    [
        b"\xff",
        b" " * (8 * 1024 * 1024 + 1) + _CARDS,
    ],
    ids=["invalid utf8", "oversized response"],
)
def test_ollama_refuses_invalid_transport_payload(simulated_http, body):
    simulated_http(body=body)
    with pytest.raises(RuntimeError):
        _generate()

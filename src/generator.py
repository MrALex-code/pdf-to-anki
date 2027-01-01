"""Offline and optional local-Ollama flashcard generation."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from http.client import HTTPException
from typing import Sequence
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .extractor import Section


@dataclass(frozen=True)
class Flashcard:
    """A question and answer pair, optionally associated with a section."""

    question: str
    answer: str
    section: str = ""


_DEFINITION_VERBS = (r"est définie? comme|se définit comme|désigne|signifie|"
                     r"correspond à|consiste en|est|is|are|means|refers to")
_DEFINITION_MARKER = re.compile(rf"\s+(?:{_DEFINITION_VERBS})\s+", re.IGNORECASE)
_DEFINITION = re.compile(
    r"(?P<term>[^.!?:\n]{2,80}?)\s+"
    rf"(?P<verb>{_DEFINITION_VERBS})\s+"
    r"(?P<meaning>[^.!?\n]{8,}(?:[.!?]|$))",
    re.IGNORECASE,
)
_COLON_DEFINITION = re.compile(r"(?P<term>[^:\n]{2,80}):\s*(?P<meaning>[^.\n]{12,}\.?)")
_BULLET = re.compile(r"^(?:[-*•▪◦]|\d+[.)])\s+(.+)$")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _offline_cards(sections: Sequence[Section]) -> list[Flashcard]:
    cards: list[Flashcard] = []
    seen: set[tuple[str, str]] = set()

    def add(question: str, answer: str, section: str) -> None:
        question = _clean(question)
        answer = "\n".join(_clean(line) for line in answer.splitlines()).strip()
        key = (question.casefold(), answer.casefold())
        if question and answer and key not in seen:
            seen.add(key)
            cards.append(Flashcard(question, answer, section))

    for section in sections:
        body = section.text.strip()
        if body:
            add(f"Que faut-il retenir sur « {section.title} » ?", body, section.title)

        for sentence in _SENTENCE_SPLIT.split(body):
            sentence = sentence.strip()
            # Required marker prechecks avoid unanchored regex retries at every
            # character of ordinary prose, without changing either grammar.
            match = _DEFINITION.search(sentence) if _DEFINITION_MARKER.search(sentence) else None
            if match is None and ":" in sentence:
                match = _COLON_DEFINITION.search(sentence)
            if match:
                term = _clean(match.group("term")).strip(" -")
                meaning = _clean(match.group("meaning"))
                if term and meaning:
                    add(f"Que signifie « {term} » ?", meaning, section.title)

        bullet_items: list[str] = []

        def save_bullets() -> None:
            if len(bullet_items) >= 2:
                add(
                    f"Quels sont les éléments principaux de « {section.title} » ?",
                    "\n".join(f"- {item}" for item in bullet_items),
                    section.title,
                )
            bullet_items.clear()

        for line in body.splitlines():
            match = _BULLET.match(line.strip())
            if match:
                bullet_items.append(_clean(match.group(1)))
            else:
                save_bullets()
        save_bullets()

    return cards


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_MAX_OLLAMA_RESPONSE_BYTES = 8 * 1024 * 1024


def _ollama_cards(sections: Sequence[Section], model: str) -> list[Flashcard]:
    # The PDF content is only meant for the local model, never a proxy or redirect.
    opener = build_opener(ProxyHandler({}), _NoRedirect())
    cards: list[Flashcard] = []
    for section in sections:
        prompt = (
            "À partir uniquement du texte fourni, crée des flashcards utiles pour "
            "réviser. N'invente aucune information. Réponds uniquement en JSON sous "
            'la forme {"cards":[{"question":"...","answer":"..."}]}. '
            "Fais des questions courtes et des réponses autonomes.\n\n"
            f"TITRE : {section.title}\nTEXTE :\n{section.text}"
        )
        request = Request(
            "http://localhost:11434/api/generate",
            data=json.dumps(
                {"model": model, "prompt": prompt, "stream": False, "format": "json"}
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with opener.open(request, timeout=120) as response:
                body = response.read(_MAX_OLLAMA_RESPONSE_BYTES + 1)
                if len(body) > _MAX_OLLAMA_RESPONSE_BYTES:
                    raise RuntimeError("Réponse Ollama trop volumineuse (8 Mio maximum).")
                payload = json.loads(body.decode("utf-8"))
        except (URLError, TimeoutError, UnicodeError, json.JSONDecodeError, HTTPException) as error:
            raise RuntimeError(f"Impossible de contacter Ollama ({model}) : {error}") from error

        try:
            generated = json.loads(payload["response"])
            raw_cards = generated["cards"]
            if not isinstance(raw_cards, list):
                raise TypeError("'cards' doit être une liste")
            for item in raw_cards:
                question, answer = item["question"], item["answer"]
                if not isinstance(question, str) or not isinstance(answer, str):
                    raise TypeError("question et answer doivent être du texte")
                if question.strip() and answer.strip():
                    cards.append(Flashcard(question.strip(), answer.strip(), section.title))
        except (KeyError, TypeError, json.JSONDecodeError) as error:
            raise RuntimeError(
                f"Réponse Ollama invalide pour la section « {section.title} » : {error}"
            ) from error
    return cards


def generate_flashcards(
    sections: Sequence[Section], ollama_model: str | None = None
) -> list[Flashcard]:
    """Generate cards offline by default, or with a local Ollama model."""
    if ollama_model:
        return _ollama_cards(sections, ollama_model)
    return _offline_cards(sections)

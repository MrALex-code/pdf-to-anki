"""Temporary, time-limited GUI PDF processing; never accepts a browser path."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
import sys

import pymupdf as fitz

from .extractor import extract_document_sections
from .generator import generate_flashcards

MAX_PAGES = 150
MAX_TEXT_CHARS = 500_000
MAX_RAW_TEXT_CHARS = 4_000_000  # Separate cap before removing margins/whitespace; CLI remains uncapped.
MAX_CARDS = 500
MAX_JSON_BYTES = 4 * 1024 * 1024
MAX_QUESTION = 4000
MAX_ANSWER = 20000
MAX_SECTION = 500


def generate_document(path: Path, model: str | None = None) -> dict:
    try:
        with fitz.open(path) as document:
            if not document.is_pdf or document.needs_pass:
                raise ValueError("PDF chiffré ou illisible. Déverrouille-le avant l'import.")
            pages = document.page_count
            if not 0 < pages <= MAX_PAGES:
                raise ValueError(f"Le PDF doit contenir de 1 à {MAX_PAGES} pages.")
            sections = extract_document_sections(document, MAX_RAW_TEXT_CHARS, MAX_TEXT_CHARS)
    except (fitz.FileDataError, fitz.EmptyFileError, OSError):
        raise ValueError("Ce fichier PDF est illisible ou endommagé.") from None
    if not sections:
        raise ValueError("Aucun texte exploitable. Un PDF numérisé nécessite un OCR local préalable.")
    if sum(len(s.title) + len(s.text) for s in sections) > MAX_TEXT_CHARS:
        raise ValueError("Ce document contient trop de texte. Découpe-le en chapitres.")
    try:
        cards = generate_flashcards(sections, model)
    except RuntimeError:
        raise ValueError("Ollama n'a pas répondu correctement. Vérifie le serveur et le modèle local installé.") from None
    if not cards:
        raise ValueError("Aucune carte générée. Essaie un PDF avec du texte structuré.")
    if len(cards) > MAX_CARDS:
        raise ValueError("Trop de cartes générées. Découpe le PDF en chapitres.")
    counts = Counter(section.title for section in sections)
    unique = {s.title: s.page_number for s in sections if counts[s.title] == 1}
    result = []
    for c in cards:
        if len(c.question) > MAX_QUESTION or len(c.answer) > MAX_ANSWER or len(c.section) > MAX_SECTION:
            raise ValueError("Une carte dépasse la taille maximale. Découpe le PDF en chapitres.")
        result.append(dict(question=c.question, answer=c.answer, section=c.section,
                           page=unique.get(c.section)))
    return dict(pages=pages, mode="ollama" if model else "offline", cards=result)


def main() -> None:
    try:
        result = generate_document(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None)
        content = json.dumps(result, ensure_ascii=False).encode('utf-8')
        if len(content) > MAX_JSON_BYTES:
            raise ValueError("Le résultat est trop volumineux. Découpe le PDF en chapitres.")
    except ValueError as error:
        content = json.dumps({'error':str(error)}, ensure_ascii=False).encode('utf-8')
    except Exception:
        # Do not leak local file names, PDF material, or model output in diagnostics.
        content = json.dumps({'error':'Impossible de traiter ce PDF.'}).encode('utf-8')
    sys.stdout.buffer.write(content)


if __name__ == '__main__':
    main()

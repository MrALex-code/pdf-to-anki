"""Export flashcards as Anki-compatible CSV or structured Markdown."""

from __future__ import annotations

import csv
from html import escape
from pathlib import Path
from typing import Sequence

from .generator import Flashcard


def export_anki(cards: Sequence[Flashcard], output_path: str | Path) -> None:
    """Write semicolon-separated UTF-8 CSV with Anki import directives."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as output_file:
        output_file.write("#separator:Semicolon\n#html:false\n#columns:Front;Back\n")
        # Quoting every field also protects a question starting with '#'
        # from being interpreted as an Anki comment.
        writer = csv.writer(output_file, delimiter=";", quoting=csv.QUOTE_ALL)
        for card in cards:
            writer.writerow((card.question, card.answer))


def _markdown_text(text: str) -> str:
    # Card contents come from PDFs or a model, not trusted document markup.
    return escape(text, quote=False).replace("[", "&#91;").replace("]", "&#93;")


def export_markdown(cards: Sequence[Flashcard], output_path: str | Path) -> None:
    """Write cards as Markdown sections, suitable for Obsidian or Notion."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Fiches de révision", ""]
    for index, card in enumerate(cards, start=1):
        if card.section:
            lines.extend((f"## {_markdown_text(card.section)}", ""))
        lines.extend(
            (
                f"### {index}. {_markdown_text(card.question)}",
                "",
                "**Réponse :**",
                "",
                _markdown_text(card.answer),
                "",
            )
        )
    path.write_text("\n".join(lines), encoding="utf-8")

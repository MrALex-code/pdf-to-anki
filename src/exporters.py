"""Export flashcards as Anki-compatible CSV or structured Markdown."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Sequence

from .generator import Flashcard


def export_anki(cards: Sequence[Flashcard], output_path: str | Path) -> None:
    """Write semicolon-separated UTF-8 CSV with Anki's Front/Back columns."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as output_file:
        writer = csv.writer(output_file, delimiter=";", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(("Front", "Back"))
        for card in cards:
            writer.writerow((card.question, card.answer))


def export_markdown(cards: Sequence[Flashcard], output_path: str | Path) -> None:
    """Write cards as Markdown sections, suitable for Obsidian or Notion."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Fiches de révision", ""]
    for index, card in enumerate(cards, start=1):
        if card.section:
            lines.extend((f"## {card.section}", ""))
        lines.extend(
            (
                f"### {index}. {card.question}",
                "",
                f"**Réponse :** {card.answer}",
                "",
            )
        )
    path.write_text("\n".join(lines), encoding="utf-8")

"""Command-line entry point for pdf-to-anki."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .exporters import export_anki, export_markdown
from .extractor import extract_sections
from .generator import generate_flashcards


def _output_paths(
    pdf_path: Path, output: Path | None, export_format: str
) -> tuple[Path | None, Path | None]:
    if export_format == "anki":
        return (output or pdf_path.with_suffix(".csv"), None)
    if export_format == "md":
        return (None, output or pdf_path.with_suffix(".md"))

    base = output or pdf_path.with_suffix("")
    if base.suffix.lower() in {".csv", ".md"}:
        base = base.with_suffix("")
    return base.with_suffix(".csv"), base.with_suffix(".md")


def build_parser() -> argparse.ArgumentParser:
    """Construct the CLI parser."""
    parser = argparse.ArgumentParser(
        prog="pdf-to-anki",
        description="Transforme un PDF de cours en flashcards Anki ou Markdown.",
    )
    parser.add_argument("pdf", type=Path, help="fichier PDF à traiter")
    parser.add_argument(
        "--format",
        choices=("anki", "md", "both"),
        default="anki",
        help="format de sortie (défaut : anki)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="chemin du fichier (ou préfixe pour --format both)",
    )
    parser.add_argument(
        "--ollama",
        metavar="NOM_MODELE",
        help="utiliser un modèle Ollama local au lieu des heuristiques hors ligne",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    args = build_parser().parse_args(argv)
    pdf_path: Path = args.pdf
    if not pdf_path.is_file():
        print(f"Erreur : fichier introuvable : {pdf_path}", file=sys.stderr)
        return 2
    if pdf_path.suffix.lower() != ".pdf":
        print(f"Erreur : le fichier doit avoir l'extension .pdf : {pdf_path}", file=sys.stderr)
        return 2

    anki_path, markdown_path = _output_paths(pdf_path, args.output, args.format)
    if any(path.resolve() == pdf_path.resolve() for path in (anki_path, markdown_path) if path):
        print("Erreur : le fichier de sortie ne peut pas écraser le PDF source.", file=sys.stderr)
        return 2

    try:
        sections = extract_sections(pdf_path)
        if not sections:
            print("Erreur : aucun texte exploitable n'a été extrait du PDF.", file=sys.stderr)
            return 1
        cards = generate_flashcards(sections, args.ollama)
        if not cards:
            print("Erreur : aucune fiche n'a pu être générée.", file=sys.stderr)
            return 1
        if anki_path:
            export_anki(cards, anki_path)
            print(f"{len(cards)} fiche(s) exportée(s) : {anki_path}")
        if markdown_path:
            export_markdown(cards, markdown_path)
            print(f"{len(cards)} fiche(s) exportée(s) : {markdown_path}")
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""CLI protects input documents and distinct exports from accidental clobbering."""

import os
from pathlib import Path

import pymupdf as fitz
import pytest

from src.cli import main


def _pdf(path: Path) -> bytes:
    with fitz.open() as document:
        page = document.new_page()
        page.insert_text((72, 72), "Voici une phrase complète.")
        document.save(path)
    return path.read_bytes()


def test_refuses_hardlinked_source(tmp_path: Path) -> None:
    source = tmp_path / "lesson.pdf"
    original = _pdf(source)
    target = tmp_path / "alias.csv"
    os.link(source, target)

    assert main([str(source), "--output", str(target)]) == 2
    assert source.read_bytes() == original
    assert target.read_bytes() == original


def test_refuses_colliding_exports(tmp_path: Path) -> None:
    source = tmp_path / "lesson.pdf"
    _pdf(source)
    target = tmp_path / "revision.csv"
    target.write_bytes(b"existing export")
    os.link(target, tmp_path / "revision.md")

    assert main([str(source), "--format", "both", "--output", str(target)]) == 2
    assert target.read_bytes() == b"existing export"


def test_refuses_symlink_export_collision(tmp_path: Path) -> None:
    source = tmp_path / "lesson.pdf"
    _pdf(source)
    target = tmp_path / "revision.csv"
    try:
        (tmp_path / "revision.md").symlink_to(target)
    except OSError:
        pytest.skip("symlink creation unavailable on this system")

    assert main([str(source), "--format", "both", "--output", str(target)]) == 2
    assert not target.exists()


def test_both_preserves_dotted_filename(tmp_path: Path) -> None:
    source = tmp_path / "cours.v2.pdf"
    _pdf(source)
    assert main([str(source), "--format", "both"]) == 0
    assert (tmp_path / "cours.v2.csv").is_file()
    assert (tmp_path / "cours.v2.md").is_file()

def test_both_preserves_dotted_output_prefix(tmp_path: Path) -> None:
    source = tmp_path / "cours.pdf"
    _pdf(source)
    prefix = tmp_path / "revision.v2"
    assert main([str(source), "--format", "both", "--output", str(prefix)]) == 0
    assert (tmp_path / "revision.v2.csv").is_file()
    assert (tmp_path / "revision.v2.md").is_file()


def test_invalid_pdf_returns_error(tmp_path: Path) -> None:
    source = tmp_path / "invalid.pdf"
    source.write_bytes(b"not a PDF")
    assert main([str(source)]) == 1
    assert not (tmp_path / "invalid.csv").exists()

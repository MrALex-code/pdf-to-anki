# Cartéclat MVP Implementation Plan

> **For agentic workers:** Follow TDD and execute the plan in task order; each checkbox is a verification gate.

**Goal:** A French local-browser workshop from PDF to an editable, verified Anki/Markdown export.

**Architecture:** A loopback-only single-request stdlib HTTP server serves packaged HTML/CSS/JS and a token-protected API. A bounded subprocess uses the existing extractor and generator; the browser owns edited cards, never an arbitrary path. Temporary PDF and export files are removed before the response returns.

**Tech Stack:** Python >=3.10, existing PyMuPDF, browser-native HTML/CSS/JS, no added runtime dependency, no paid/cloud API.

**Spec:** Approved Cartéclat prototype and direction artistique (violet #34294E / #5934A2 / lilac #DCCBF9 / ivory #FBF9F4; original stacked-card logo; French importer → preview → export).

## Global Constraints
- Base 936d54b6bfec8586a95262def35e33548162c5d9; no remote writes or merge.
- 127.0.0.1 only; exact Host for all paths; exact Origin and random per-run CSRF token for POST; no CORS, no arbitrary local path.
- File chooser only; process only explicit Generate action; 20 MiB PDF, 150 pages, 500k extracted chars, 500 cards, 4 MiB export JSON/result, 35s offline / 180s Ollama worker timeouts. Ollama explicitly selected, loopback only, no automatic pull; reject names indicating cloud.
- Preserve CLI and existing exporter behavior; use static download filenames to prevent path traversal and overwritten input; provenance is only the start page of an unambiguous section, not exact card location. No session/document storage on server.
- UI reflects approved design; no fake cards in real state; accessible labels/focus/state/errors, editable question/answer, skip/delete, duplicate warnings, zero-state OCR guidance.

## Review Focus
- Cross-origin, forged Host, invalid/missing CSRF tokens: HTTP rejection before reading body.
- Invalid PDF, scan-only PDF, oversized or encrypted PDF, malformed JSON/export: controlled errors, no partial output.
- Conflicting first fields after editing and empty excluded cards: visibly flag or disable unsafe export; no fictitious provenance.
- Existing Anki CSV directives/quoting + Markdown escaping: actual downloads parsed against original values.
- Slow, broken, or missing Ollama: clear failure without external requests; bound worker and request body.

## Task 1 — backend and local security
Files: `src/gui.py` (HTTP + launcher), `src/gui_worker.py` (bounded processing), `tests/test_gui.py`.
- [x] RED: real HTTP tests for `create_server(port=0)`, GET `/api/session`, POST `/api/generate` raw PDF and `/api/export` JSON; wrong Host/Origin/token/type/size/invalid/encrypted/empty PDF, safe CSV/Markdown; worker provenance and Ollama with mocked generator.
- [x] GREEN: implement fixed routes, strict headers and bounded handlers, subprocess worker using existing functions and tmp files. Error payload `{error: str}`; generate result `{pages, cards:[{question,answer,section,page}], mode}`; export `{format:"anki"|"md",cards:[...]}` returns attachment.
- [x] Run targeted and historical tests; review and commit.

## Task 2 — UI and package
Files: `src/web/index.html`, `style.css`, `app.js`, `logo.svg`, `pyproject.toml`, `tests/test_gui.py`, `README.md`.
- [x] RED: GET static HTML asset routes, CSP, script and chart-free local UI, package CLI new `carteclat` command with `--help` and `--no-browser`.
- [x] Implement accessible responsive importer, card preview and export; fixed data routes; DOM text/value only, never raw markup; duplicate warnings after edits, skip/delete, mask answer, keyboard and focus, safe downloads, no local storage.
- [x] Add package assets, document Windows/mac/Linux installation and limitations. Verify JS syntax and real browser if available, wheel installation and CLI, real HTTP integration. Commit.

## Verification
43 passed with the optional real Chromium test enabled on Python 3.12 and PyMuPDF 1.28.2, including 22 historical tests, 20 HTTP/worker acceptance tests, one actual browser workflow. System Chromium wrapper failed and Playwright CDN was unavailable; a disposable registry-provided Chromium binary passed. Browser tested at 320/390/768/1024/1440 px, keyboard focus with pagination/deletion, actual text editing/skip/export, no external browser requests. CLI and packaged GUI launch/asset smoke succeeded. No real Ollama model or native Anki GUI exercised.

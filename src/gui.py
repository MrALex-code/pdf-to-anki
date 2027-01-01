"""Cartéclat: private, local-only browser workshop."""
from __future__ import annotations

import argparse
import hmac
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import time
import webbrowser

from .exporters import export_anki, export_markdown
from .generator import Flashcard
from .gui_worker import MAX_CARDS, MAX_QUESTION, MAX_ANSWER, MAX_SECTION, MAX_JSON_BYTES

MAX_PDF_BYTES = 20 * 1024 * 1024
BODY_TIMEOUT = 20
WEB = Path(__file__).with_name('web')
ASSETS = {'/': ('index.html', 'text/html; charset=utf-8'),
          '/style.css': ('style.css', 'text/css; charset=utf-8'),
          '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
          '/logo.svg': ('logo.svg', 'image/svg+xml')}
MODEL = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:/-]{0,99}\Z')
CLOUD = re.compile(r'(?:^|[-:/.])cloud(?:$|[-:/.])', re.I)


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message


class LocalServer(HTTPServer):
    def __init__(self, port: int):
        super().__init__(('127.0.0.1', port), Handler)
        self.origin = f'http://127.0.0.1:{self.server_port}'
        self.token = secrets.token_urlsafe(32)

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(BODY_TIMEOUT)
        return connection, address

    def handle_error(self, request, client_address):
        # Request and PDF data must not appear in logs.
        pass


def create_server(port: int = 0) -> LocalServer:
    return LocalServer(port)


def generate_pdf(raw: bytes, model: str | None) -> dict:
    if not raw.startswith(b'%PDF-'):
        raise ApiError(422, 'Sélectionne un véritable fichier PDF.')
    if model is not None and (not MODEL.fullmatch(model) or CLOUD.search(model) or '://' in model):
        raise ApiError(422, 'Choisis le nom d’un modèle Ollama local installé, sans service cloud.')
    with tempfile.TemporaryDirectory(prefix='carteclat-') as directory:
        path = Path(directory) / 'source.pdf'
        path.write_bytes(raw)
        command = [sys.executable, '-m', f'{__package__}.gui_worker', str(path)]
        if model:
            command.append(model)
        try:
            process = subprocess.run(command, capture_output=True, timeout=180 if model else 35, check=True)
            if len(process.stdout) > MAX_JSON_BYTES:
                raise ValueError('result exceeds limit')
            result = json.loads(process.stdout)
        except subprocess.TimeoutExpired:
            raise ApiError(422, 'Le traitement prend trop de temps. Découpe le PDF ou vérifie Ollama.') from None
        except (OSError, subprocess.CalledProcessError, ValueError):
            raise ApiError(422, 'Impossible de traiter ce PDF.') from None
        if 'error' in result:
            raise ApiError(422, result['error'])
        return result


def export_payload(payload: bytes) -> tuple[bytes, str, str]:
    try:
        value = json.loads(payload)
        fmt, supplied = value['format'], value['cards']
        if fmt not in ('anki', 'md') or not isinstance(supplied, list) or not 1 <= len(supplied) <= MAX_CARDS:
            raise ValueError
        cards = []
        for item in supplied:
            q, a, s = item['question'], item['answer'], item.get('section', '')
            if not all(isinstance(field, str) for field in (q,a,s)) or not q.strip() or not a.strip():
                raise ValueError
            if len(q) > MAX_QUESTION or len(a) > MAX_ANSWER or len(s) > MAX_SECTION or '\x00' in q+a+s:
                raise ValueError
            cards.append(Flashcard(q.strip(), a.strip(), s.strip()))
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise ApiError(422, 'Les cartes ou le format d’export sont invalides.') from None
    with tempfile.TemporaryDirectory(prefix='carteclat-') as directory:
        filename = 'cartes.csv' if fmt == 'anki' else 'cartes.md'
        path = Path(directory) / filename
        exporter = export_anki if fmt == 'anki' else export_markdown
        exporter(cards, path)
        if path.stat().st_size > MAX_JSON_BYTES:
            raise ApiError(413, "L’export est trop volumineux. Réduis le nombre de cartes.")
        return path.read_bytes(), 'text/csv; charset=utf-8' if fmt == 'anki' else 'text/markdown; charset=utf-8', filename


class Handler(BaseHTTPRequestHandler):
    server: LocalServer

    def log_message(self, format, *args):
        pass

    def _respond(self, status, body, content_type='application/json; charset=utf-8', filename=None):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'; form-action 'none'; img-src 'self'; connect-src 'self'")
        if filename:
            self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status, value):
        self._respond(status, json.dumps(value, ensure_ascii=False).encode('utf-8'))

    def _header(self, name):
        values = self.headers.get_all(name, [])
        return values[0] if len(values) == 1 else None

    def _validate_host(self):
        if self._header('Host') != self.server.origin.removeprefix('http://'):
            raise ApiError(403, 'Accès local uniquement.')

    def _validate_post(self):
        self._validate_host()
        token = self._header('X-CSRF-Token') or ''
        if self._header('Origin') != self.server.origin or not token.isascii() or not hmac.compare_digest(token, self.server.token):
            raise ApiError(403, 'Requête non autorisée. Recharge la page locale.')

    def _body(self, limit, content_type):
        if self._header('Content-Type') != content_type:
            raise ApiError(415, 'Format de requête non pris en charge.')
        length = self._header('Content-Length')
        if self.headers.get_all('Transfer-Encoding') or length is None or not re.fullmatch(r'[0-9]{1,10}', length):
            raise ApiError(400, 'Longueur de requête invalide.')
        count = int(length)
        if count > limit:
            raise ApiError(413, 'Fichier ou requête trop volumineux.')
        deadline = time.monotonic() + BODY_TIMEOUT
        data = bytearray()
        while len(data) < count:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ApiError(408, 'Temps de transfert dépassé.')
            self.connection.settimeout(remaining)
            try:
                chunk = self.rfile.read1(min(65536,count-len(data)))
            except TimeoutError:
                raise ApiError(408, 'Temps de transfert dépassé.') from None
            if not chunk:
                raise ApiError(400, 'Transfert incomplet.')
            data.extend(chunk)
        return bytes(data)

    def do_GET(self):
        try:
            self._validate_host()
            if self.path == '/api/session':
                self._json(200, {'token': self.server.token, 'maxPdfBytes': MAX_PDF_BYTES})
            elif self.path in ASSETS:
                filename, media = ASSETS[self.path]
                self._respond(200, (WEB / filename).read_bytes(), media)
            else:
                raise ApiError(404, 'Page introuvable.')
        except ApiError as error:
            self._json(error.status, {'error':error.message})
        except OSError:
            self._json(500, {'error':'Ressource locale indisponible.'})

    def do_POST(self):
        try:
            self._validate_post()
            if self.path == '/api/generate':
                if 'X-Ollama-Model' in self.headers and not self._header('X-Ollama-Model'):
                    raise ApiError(422, 'Nom de modèle local invalide.')
                result = generate_pdf(self._body(MAX_PDF_BYTES,'application/pdf'), self._header('X-Ollama-Model'))
                self._json(200, result)
            elif self.path == '/api/export':
                body, media, filename = export_payload(self._body(MAX_JSON_BYTES,'application/json'))
                self._respond(200, body, media, filename)
            else:
                raise ApiError(404, 'Action inconnue.')
        except ApiError as error:
            self._json(error.status, {'error':error.message})
        except (OSError, UnicodeError):
            self._json(422, {'error':'Impossible de terminer cette action locale.'})

    def do_OPTIONS(self):
        self._json(405, {'error':'Requête non autorisée.'})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog='carteclat', description='Ouvre l’atelier local Cartéclat dans ton navigateur.')
    parser.add_argument('--no-browser', action='store_true', help='Afficher l’adresse sans ouvrir le navigateur.')
    args = parser.parse_args(argv)
    with create_server() as server:
        print(f'Cartéclat : {server.origin}\nArrêt : Ctrl+C', flush=True)
        if not args.no_browser:
            webbrowser.open(server.origin)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

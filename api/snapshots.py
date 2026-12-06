"""Vercel Python serverless adapter for GET /api/snapshots and /api/snapshots?slug=..."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import sys
import urllib.parse

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.handlers import handle_snapshot_by_slug, handle_snapshots_index  # noqa: E402


class handler(BaseHTTPRequestHandler):  # noqa: N801
    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        path = parsed.path.rstrip("/")
        ui_dir = ROOT / "snapshots" / "ui"

        slug = (query.get("slug") or [""])[0]
        if not slug and path.startswith("/api/snapshots/"):
            slug = urllib.parse.unquote(path[len("/api/snapshots/") :])

        if slug:
            status, data = handle_snapshot_by_slug(ui_dir, slug)
        else:
            status, data = handle_snapshots_index(ui_dir)
        self._send_json(status, data)

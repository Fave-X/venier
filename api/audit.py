"""Vercel Python serverless adapter for GET /api/audit?wallet=..."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler
import json
import os
from pathlib import Path
import sys
import urllib.parse

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.coingecko import DEFAULT_COINGECKO_BASE_URL  # noqa: E402
from engine.solana_rpc import DEFAULT_SOLANA_RPC_URL  # noqa: E402
from server.handlers import AuditCache, handle_live_audit  # noqa: E402


_WARM_CACHE = AuditCache(ttl_seconds=300, max_entries=32)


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
        status, data = handle_live_audit(
            query,
            api_key=os.environ.get("COINGECKO_API_KEY", ""),
            base_url=os.environ.get("COINGECKO_BASE_URL", DEFAULT_COINGECKO_BASE_URL),
            rpc_url=os.environ.get("SOLANA_RPC_URL", DEFAULT_SOLANA_RPC_URL),
            cache=_WARM_CACHE,
        )
        self._send_json(status, data)

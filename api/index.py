"""Unified Vercel Python serverless entrypoint for Venier (/api/health, /api/snapshots, /api/audit)."""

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
from server.handlers import (  # noqa: E402
    AuditCache,
    handle_health,
    handle_live_audit,
    handle_snapshot_by_slug,
    handle_snapshots_index,
)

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
        ui_dir = ROOT / "snapshots" / "ui"

        route_param = (query.get("__route") or [""])[0].strip("/")
        raw_path = parsed.path.rstrip("/")
        if route_param:
            subpath = "/" + route_param
        elif raw_path.startswith("/api/index"):
            subpath = ""
        elif raw_path.startswith("/api"):
            subpath = raw_path[len("/api") :] or ""
        else:
            subpath = raw_path

        # Support direct query routes cleanly
        if not subpath and "wallet" in query:
            subpath = "/audit"
        elif not subpath and "slug" in query:
            subpath = "/snapshots"

        if subpath == "/health" or subpath == "":
            api_key_set = bool(os.environ.get("COINGECKO_API_KEY", "").strip())
            status, data = handle_health(ui_dir, api_key_set)
            self._send_json(status, data)
            return

        if subpath == "/snapshots":
            slug = (query.get("slug") or [""])[0]
            if slug:
                status, data = handle_snapshot_by_slug(ui_dir, slug)
            else:
                status, data = handle_snapshots_index(ui_dir)
            self._send_json(status, data)
            return

        if subpath.startswith("/snapshots/"):
            slug = urllib.parse.unquote(subpath[len("/snapshots/") :])
            status, data = handle_snapshot_by_slug(ui_dir, slug)
            self._send_json(status, data)
            return

        if subpath == "/audit":
            status, data = handle_live_audit(
                query,
                api_key=os.environ.get("COINGECKO_API_KEY", ""),
                base_url=os.environ.get("COINGECKO_BASE_URL", DEFAULT_COINGECKO_BASE_URL),
                rpc_url=os.environ.get("SOLANA_RPC_URL", DEFAULT_SOLANA_RPC_URL),
                cache=_WARM_CACHE,
            )
            self._send_json(status, data)
            return

        self._send_json(404, {"error": f"Unknown API endpoint: {subpath or raw_path}"})

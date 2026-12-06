#!/usr/bin/env python3
"""Local HTTP proxy server for Execution Autopsy (keeps COINGECKO_API_KEY server-side)."""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from typing import Any, Callable
import urllib.parse

from engine.coingecko import DEFAULT_COINGECKO_BASE_URL
from engine.receipts import load_dotenv
from engine.solana_rpc import DEFAULT_SOLANA_RPC_URL
from server.handlers import (
    AuditCache,
    handle_health,
    handle_live_audit,
    handle_snapshot_by_slug,
    handle_snapshots_index,
)


def make_request_handler(
    *,
    repo_root: Path,
    api_key: str,
    base_url: str,
    rpc_url: str,
    cache: AuditCache,
    audit_fn: Callable[..., dict[str, Any]] | None = None,
) -> type[BaseHTTPRequestHandler]:
    snapshots_ui_dir = repo_root / "snapshots" / "ui"

    class ProxyHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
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
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            query = urllib.parse.parse_qs(parsed.query)

            if path == "/api/health":
                status, data = handle_health(snapshots_ui_dir, bool(api_key))
                self._send_json(status, data)
                return

            if path == "/api/snapshots":
                slug = (query.get("slug") or [""])[0]
                if slug:
                    status, data = handle_snapshot_by_slug(snapshots_ui_dir, slug)
                else:
                    status, data = handle_snapshots_index(snapshots_ui_dir)
                self._send_json(status, data)
                return

            if path.startswith("/api/snapshots/"):
                slug = urllib.parse.unquote(path[len("/api/snapshots/") :])
                status, data = handle_snapshot_by_slug(snapshots_ui_dir, slug)
                self._send_json(status, data)
                return

            if path == "/api/audit":
                status, data = handle_live_audit(
                    query,
                    api_key=api_key,
                    base_url=base_url,
                    rpc_url=rpc_url,
                    cache=cache,
                    audit_fn=audit_fn,
                )
                self._send_json(status, data)
                return

            self._send_json(404, {"error": f"Not found: {path}"})

        def log_message(self, format: str, *args: Any) -> None:
            # Suppress noisy default stderr request logs during tests; override if needed
            return

    return ProxyHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    *,
    repo_root: Path | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
    rpc_url: str | None = None,
    audit_fn: Callable[..., dict[str, Any]] | None = None,
) -> ThreadingHTTPServer:
    root = repo_root or Path(__file__).resolve().parent.parent
    env_cfg = load_dotenv(root / ".env")
    resolved_key = (
        api_key if api_key is not None else env_cfg.get("COINGECKO_API_KEY", "")
    ).strip()
    resolved_base = (
        base_url or env_cfg.get("COINGECKO_BASE_URL", "") or DEFAULT_COINGECKO_BASE_URL
    ).strip()
    resolved_rpc = (
        rpc_url or env_cfg.get("SOLANA_RPC_URL", "") or DEFAULT_SOLANA_RPC_URL
    ).strip()

    handler_cls = make_request_handler(
        repo_root=root,
        api_key=resolved_key,
        base_url=resolved_base,
        rpc_url=resolved_rpc,
        cache=AuditCache(ttl_seconds=300, max_entries=64),
        audit_fn=audit_fn,
    )
    return ThreadingHTTPServer((host, port), handler_cls)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Execution Autopsy API proxy server.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000).")
    args = parser.parse_args(argv)

    srv = create_server(host=args.host, port=args.port)
    print(f"Execution Autopsy API proxy listening on http://{args.host}:{args.port}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

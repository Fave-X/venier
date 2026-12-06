"""Receipt generation, canonical SHA-256 hashing, and secret hygiene helpers."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from typing import Any
import urllib.parse


ENV_KEYS = (
    "COINGECKO_API_KEY",
    "COINGECKO_BASE_URL",
    "SOLANA_RPC_URL",
    "PROBE_WALLET_ADDRESS",
)


def utc_now_iso() -> str:
    """Return current UTC timestamp formatted as ISO-8601 Z string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_dotenv(env_path: Path) -> dict[str, str]:
    """Load key=value pairs from ``.env``; OS environment variables override."""
    values: dict[str, str] = {}
    if env_path.is_file():
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[len("export ") :].strip()
            if "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if len(val) >= 2 and (
                (val[0] == val[-1] == '"') or (val[0] == val[-1] == "'")
            ):
                val = val[1:-1]
            if key:
                values[key] = val

    for key, val in os.environ.items():
        if key in values or key in ENV_KEYS:
            values[key] = val
    return values


def sanitize_text(text: str, secret: str) -> str:
    """Replace literal and URL-encoded occurrences of ``secret`` with ``$COINGECKO_API_KEY``."""
    if not secret:
        return text
    out = text.replace(secret, "$COINGECKO_API_KEY")
    encoded_strict = urllib.parse.quote(secret, safe="")
    encoded_plus = urllib.parse.quote_plus(secret)
    if encoded_strict:
        out = out.replace(encoded_strict, "$COINGECKO_API_KEY")
    if encoded_plus:
        out = out.replace(encoded_plus, "$COINGECKO_API_KEY")
    return out


def sanitize_obj(obj: Any, secret: str) -> Any:
    """Recursively sanitize all strings in a JSON-compatible object."""
    if not secret:
        return obj
    if isinstance(obj, str):
        return sanitize_text(obj, secret)
    if isinstance(obj, list):
        return [sanitize_obj(item, secret) for item in obj]
    if isinstance(obj, dict):
        return {
            sanitize_text(str(k), secret): sanitize_obj(v, secret)
            for k, v in obj.items()
        }
    return obj


def canonical_json_str(obj: Any) -> str:
    """Serialize ``obj`` deterministically with sorted keys and compact separators."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_canonical(obj: Any) -> str:
    """Compute SHA-256 hex digest of ``canonical_json_str(obj)``."""
    if obj is None:
        return hashlib.sha256(b"").hexdigest()
    return hashlib.sha256(canonical_json_str(obj).encode("utf-8")).hexdigest()


def build_sanitized_curl(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: dict[str, Any] | None = None,
    secret: str = "",
) -> str:
    """Format a copyable curl command with secrets replaced by ``$COINGECKO_API_KEY``."""
    safe_url = sanitize_text(url, secret)
    parts = ["curl", "-sS"]
    if method.upper() != "GET":
        parts.extend(["-X", method.upper()])
    if headers:
        for k, v in headers.items():
            safe_val = sanitize_text(str(v), secret)
            parts.extend(["-H", f'"{k}: {safe_val}"'])
    if body is not None:
        safe_body = sanitize_obj(body, secret)
        body_str = json.dumps(safe_body, separators=(",", ":"), ensure_ascii=False)
        escaped_body = body_str.replace("'", "'\\''")
        parts.extend(["-d", f"'{escaped_body}'"])
    parts.append(f'"{safe_url}"')
    return " ".join(parts)


@dataclass(frozen=True)
class Receipt:
    """Cryptographically verifiable API call receipt."""

    receipt_id: str
    source: str
    endpoint: str
    params: dict[str, Any]
    status_code: int
    fetched_at: str
    elapsed_ms: float
    sha256: str
    curl: str
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

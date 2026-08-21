"""Local OpenAI-compatible OccultBus API gateway.

This server is intentionally local-only by default. It authenticates callers
with a generated local key and routes requests through OccultBus dynamic plans.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import subprocess
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


def restrict_key_permissions(path: Path) -> None:
    """Apply owner-only permissions, including an explicit NTFS ACL on Windows."""
    try:
        path.chmod(0o600)
    except OSError:
        pass
    if os.name == "nt":
        user = os.environ.get("USERNAME")
        if not user:
            raise RuntimeError("Cannot determine Windows user for OccultBus API key ACL.")
        result = subprocess.run(["icacls", str(path), "/inheritance:r", "/grant:r", f"{user}:(R,W)"], capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise RuntimeError("Could not apply restrictive ACL to OccultBus API key file.")


def ensure_api_key(home: Path) -> str:
    home.mkdir(parents=True, exist_ok=True)
    path = home / "occultbus_api_key.txt"
    if path.is_file():
        restrict_key_permissions(path)
        existing = path.read_text(encoding="utf-8").strip()
        if existing:
            return existing
    key = "occultbus_" + secrets.token_urlsafe(32)
    path.write_text(key + "\n", encoding="utf-8")
    restrict_key_permissions(path)
    return key


def is_authorized(header: str | None, key: str) -> bool:
    return bool(header and header == "Bearer " + key)


def validate_host(host: str) -> str:
    """OccultBus is a local gateway; never expose it on LAN interfaces."""
    normalized = host.strip().lower()
    if normalized not in {"127.0.0.1", "localhost"}:
        raise ValueError("OccultBus API may bind only to 127.0.0.1 or localhost.")
    return "127.0.0.1" if normalized == "localhost" else normalized


def message_text(messages: list[dict[str, Any]]) -> str:
    parts = []
    for message in messages:
        content = message.get("content", "")
        if isinstance(content, str):
            parts.append(content)
    return "\n".join(parts).strip()


def make_handler(home: Path, provider_env: Path | None = None):
    key = ensure_api_key(home)

    class Handler(BaseHTTPRequestHandler):
        server_version = "OccultBus/0.1"

        def log_message(self, *_: Any) -> None:
            return  # avoid logging authorization headers or request content

        def send_json(self, status: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def authorized(self) -> bool:
            if is_authorized(self.headers.get("Authorization"), key):
                return True
            self.send_json(HTTPStatus.UNAUTHORIZED, {"error": {"message": "Invalid OccultBus API key", "type": "authentication_error"}})
            return False

        def do_GET(self) -> None:
            if self.path == "/health":
                self.send_json(HTTPStatus.OK, {"status": "ok", "service": "occultbus"}); return
            if self.path == "/v1/models":
                if not self.authorized(): return
                self.send_json(HTTPStatus.OK, {"object": "list", "data": [{"id": "occultbus", "object": "model", "owned_by": "local"}]}); return
            self.send_json(HTTPStatus.NOT_FOUND, {"error": {"message": "Not found"}})

        def do_POST(self) -> None:
            if self.path != "/v1/chat/completions":
                self.send_json(HTTPStatus.NOT_FOUND, {"error": {"message": "Not found"}}); return
            if not self.authorized(): return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                prompt = message_text(payload.get("messages", []))
                if not prompt:
                    raise ValueError("messages with text content are required")
                os.environ["OCCULTBUS_HOME"] = str(home)
                import tarot_rag
                import tarot_router
                deck = tarot_router.load_deck(home / "deck.json")
                env = tarot_router.parse_env(provider_env or (home / ".env"))
                rag_items = tarot_rag.retrieve(home / "rag.sqlite3", prompt)
                result = tarot_router.execute(deck, prompt, env, home / "deck.json", rag_items, max_agents=20, keys_path=home / "solomons_keys.json")
                content = result.get("final") or json.dumps(result)
                if payload.get("stream"):
                    chunk = {"id": "chatcmpl-occultbus", "object": "chat.completion.chunk", "model": "occultbus", "choices": [{"index": 0, "delta": {"role": "assistant", "content": content}, "finish_reason": "stop"}]}
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-cache")
                    self.end_headers()
                    self.wfile.write(("data: " + json.dumps(chunk) + "\n\n" + "data: [DONE]\n\n").encode("utf-8"))
                    self.wfile.flush()
                else:
                    self.send_json(HTTPStatus.OK, {"id": "chatcmpl-occultbus", "object": "chat.completion", "model": "occultbus", "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}]})
            except Exception as exc:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": {"message": type(exc).__name__, "type": "occultbus_error"}})

    return Handler


def serve(home: Path, host: str, port: int, provider_env: Path | None) -> None:
    host = validate_host(host)
    from occultbus.cli import bootstrap
    home.mkdir(parents=True, exist_ok=True)
    bootstrap(home)
    os.environ["OCCULTBUS_HOME"] = str(home)
    server = ThreadingHTTPServer((host, port), make_handler(home, provider_env))
    print(f"OccultBus API listening on http://{host}:{port}/v1")
    server.serve_forever()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the local OccultBus OpenAI-compatible API")
    parser.add_argument("--home", type=Path, default=Path(os.environ.get("OCCULTBUS_HOME", str(Path.home() / ".occultbus"))))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--provider-env", type=Path, default=Path(os.environ["OCCULTBUS_PROVIDER_ENV"]) if os.environ.get("OCCULTBUS_PROVIDER_ENV") else None)
    args = parser.parse_args(argv)
    serve(args.home, validate_host(args.host), args.port, args.provider_env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

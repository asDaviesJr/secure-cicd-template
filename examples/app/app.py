"""Minimal HTTP service used to exercise the reusable workflows.

Standard library only, so the runtime image needs no third-party packages.

Endpoints:
  GET /health  -> 200 {"status": "ok"}
  GET /        -> 200 {"service": "secure-cicd-template-example"}
  anything else -> 404 {"error": "not found"}
"""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SERVICE_NAME = "secure-cicd-template-example"


class Handler(BaseHTTPRequestHandler):
    def version_string(self) -> str:
        # Do not advertise the Python version in the Server header.
        return "example"

    def _send_json(self, status: int, body: dict) -> None:
        payload = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:  # noqa: N802 (name required by BaseHTTPRequestHandler)
        path = self.path.split("?", 1)[0]
        if path == "/health":
            self._send_json(200, {"status": "ok"})
        elif path == "/":
            self._send_json(200, {"service": SERVICE_NAME})
        else:
            self._send_json(404, {"error": "not found"})

    def log_request(self, code: int | str = "-", size: int | str = "-") -> None:
        # One line per request on stdout: method, path without query string, status.
        print(f"{self.command} {self.path.split('?', 1)[0]} {code}", flush=True)


def make_server(host: str, port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)


def main() -> None:
    # Default to loopback. The container image sets HOST=0.0.0.0 explicitly.
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8080"))
    server = make_server(host, port)
    print(f"Listening on {host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

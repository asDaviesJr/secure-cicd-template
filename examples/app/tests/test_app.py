import http.client
import json
import threading

import pytest

from app import make_server


@pytest.fixture()
def server():
    srv = make_server("127.0.0.1", 0)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield srv
    srv.shutdown()
    srv.server_close()
    thread.join(timeout=5)


def get(srv, path):
    host, port = srv.server_address[:2]
    conn = http.client.HTTPConnection(host, port, timeout=5)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        return resp.status, dict(resp.getheaders()), json.loads(resp.read())
    finally:
        conn.close()


def test_health_returns_ok(server):
    status, headers, body = get(server, "/health")
    assert status == 200
    assert body == {"status": "ok"}
    assert headers["Content-Type"] == "application/json"


def test_health_ignores_query_string(server):
    status, _, body = get(server, "/health?probe=1")
    assert status == 200
    assert body == {"status": "ok"}


def test_root_returns_service_name(server):
    status, _, body = get(server, "/")
    assert status == 200
    assert body["service"] == "secure-cicd-template-example"


def test_unknown_path_returns_404(server):
    status, _, body = get(server, "/does-not-exist")
    assert status == 404
    assert body == {"error": "not found"}


def test_security_headers_present(server):
    _, headers, _ = get(server, "/health")
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Cache-Control"] == "no-store"
    assert "Python" not in headers.get("Server", "")

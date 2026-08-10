"""Exercise the real urllib transport against a localhost server (no mocking)."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from agent_eval.adapters._http import post_json
from agent_eval.adapters.base import AdapterError


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        self.server.received = json.loads(self.rfile.read(length))
        self.server.last_headers = dict(self.headers)
        self.send_response(self.server.status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(self.server.response_body)

    def log_message(self, *args):  # silence the default logging
        pass


def _start(body=b'{"output": "ok"}', status=200):
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    httpd.response_body = body
    httpd.status = status
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd


def _url(httpd):
    host, port = httpd.server_address
    return f"http://{host}:{port}/run"


def test_post_json_round_trip():
    httpd = _start(body=b'{"output": "hi", "usage": {"prompt_tokens": 3}}')
    try:
        data = post_json(_url(httpd), {"input": "x"}, {"X-Test": "yes"}, timeout=5.0)
        assert data["output"] == "hi"
        assert httpd.received == {"input": "x"}
        assert httpd.last_headers.get("X-Test") == "yes"
        assert httpd.last_headers.get("Content-Type") == "application/json"
    finally:
        httpd.shutdown()


def test_post_json_non_json_response_raises():
    httpd = _start(body=b"this is not json")
    try:
        with pytest.raises(AdapterError):
            post_json(_url(httpd), {"input": "x"}, {}, timeout=5.0)
    finally:
        httpd.shutdown()


def test_post_json_http_error_raises():
    httpd = _start(body=b'{"error": "boom"}', status=500)
    try:
        with pytest.raises(AdapterError) as exc:
            post_json(_url(httpd), {"input": "x"}, {}, timeout=5.0)
        assert "HTTP 500" in str(exc.value)
    finally:
        httpd.shutdown()


@pytest.mark.parametrize("url", ["file:///example.txt", "ftp://example.com/run", "relative"])
def test_post_json_rejects_non_http_schemes(url):
    with pytest.raises(AdapterError, match="expected http or https"):
        post_json(url, {"input": "x"}, {}, timeout=5.0)


@pytest.mark.parametrize(
    "url", ["https://", "http://[broken", "http://example.com:bad", "http://example.com:0"]
)
def test_post_json_rejects_invalid_http_urls(url):
    with pytest.raises(AdapterError, match="invalid endpoint URL"):
        post_json(url, {"input": "x"}, {}, timeout=5.0)

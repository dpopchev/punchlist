"""Tests for punchlist.http_json -- the two requests of the login, against a local http.server."""

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from punchlist.http_json import HttpError, get_json, post_form

pytestmark = pytest.mark.edge


@dataclass
class _Seen:
    body: str = ""
    authorization: str = ""
    status: int = 200
    answer: dict[str, object] = field(default_factory=lambda: {"ok": True})


@dataclass(frozen=True)
class _Server:
    url: str
    seen: _Seen


def _handler(seen: _Seen) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def _answer(self) -> None:
            seen.authorization = self.headers.get("Authorization", "")
            length = int(self.headers.get("Content-Length", "0"))
            seen.body = self.rfile.read(length).decode()
            payload = json.dumps(seen.answer).encode()
            self.send_response(seen.status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_POST(self) -> None:
            self._answer()

        def do_GET(self) -> None:
            self._answer()

        def log_message(self, format: str, *args: object) -> None:
            pass

    return Handler


@pytest.fixture
def server() -> Iterator[_Server]:
    seen = _Seen()
    httpd = HTTPServer(("127.0.0.1", 0), _handler(seen))
    thread = Thread(target=lambda: httpd.serve_forever(poll_interval=0.01), daemon=True)
    thread.start()
    yield _Server(f"http://127.0.0.1:{httpd.server_address[1]}/", seen)
    httpd.shutdown()
    httpd.server_close()
    thread.join()


def test_post_form_sends_the_fields_as_a_form(server: _Server) -> None:
    post_form(server.url, {"a": "1", "b": "x y"})
    assert server.seen.body == "a=1&b=x+y"


def test_post_form_returns_the_json_of_the_answer(server: _Server) -> None:
    assert post_form(server.url, {"a": "1"}) == {"ok": True}


def test_get_json_sends_the_bearer_as_the_authorization_header(server: _Server) -> None:
    get_json(server.url, "tok")
    assert server.seen.authorization == "Bearer tok"


def test_get_json_returns_the_json_of_the_answer(server: _Server) -> None:
    assert get_json(server.url, "tok") == {"ok": True}


def test_an_answer_outside_2xx_is_refused_with_its_status(server: _Server) -> None:
    server.seen.status = 400
    server.seen.answer = {"error": "invalid_grant"}
    with pytest.raises(HttpError) as refused:
        post_form(server.url, {"code": "secret-code"})
    assert refused.value.status == 400


def test_the_refusal_names_the_error_text_of_the_body(server: _Server) -> None:
    server.seen.status = 400
    server.seen.answer = {"error": "invalid_grant"}
    with pytest.raises(HttpError, match="invalid_grant"):
        get_json(server.url, "tok")


def test_the_refusal_holds_no_bearer(server: _Server) -> None:
    server.seen.status = 401
    with pytest.raises(HttpError) as refused:
        get_json(server.url, "tok-secret")
    assert "tok-secret" not in str(refused.value)

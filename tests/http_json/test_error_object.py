"""Tests for punchlist.http_json -- an answer outside 2xx whose body is the JSON of an error, on a
local http.server: the cause is the message of a Google error object, and the JSON of any other
body is kept as it is."""

from collections.abc import Iterator
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from punchlist.http_json import HttpError, get_json, post_form

pytestmark = pytest.mark.edge


@dataclass
class _Answer:
    status: int = 500
    body: bytes = b""


@dataclass(frozen=True)
class _Server:
    url: str
    answer: _Answer


def _handler(answer: _Answer) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def _answer(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            self.rfile.read(length)
            self.send_response(answer.status)
            self.send_header("Content-Length", str(len(answer.body)))
            self.end_headers()
            self.wfile.write(answer.body)

        def do_POST(self) -> None:
            self._answer()

        def do_GET(self) -> None:
            self._answer()

        def log_message(self, format: str, *args: object) -> None:
            pass

    return Handler


@pytest.fixture
def server() -> Iterator[_Server]:
    answer = _Answer()
    httpd = HTTPServer(("127.0.0.1", 0), _handler(answer))
    thread = Thread(target=lambda: httpd.serve_forever(poll_interval=0.01), daemon=True)
    thread.start()
    yield _Server(f"http://127.0.0.1:{httpd.server_address[1]}/", answer)
    httpd.shutdown()
    httpd.server_close()
    thread.join()


def _refusal_by_post(server: _Server) -> str:
    with pytest.raises(HttpError) as refused:
        post_form(server.url, {})
    return str(refused.value)


def _refusal_by_get(server: _Server) -> str:
    with pytest.raises(HttpError) as refused:
        get_json(server.url, "tok")
    return str(refused.value)


def test_a_post_refused_with_a_google_error_gives_its_message_as_the_cause(server: _Server) -> None:
    server.answer.body = b'{"error": {"code": 500, "message": "Backend Error"}}'
    assert _refusal_by_post(server) == "HTTP 500: Backend Error"


def test_a_get_refused_with_a_google_error_gives_its_message_as_the_cause(server: _Server) -> None:
    server.answer.body = b'{"error": {"code": 500, "message": "Backend Error"}}'
    assert _refusal_by_get(server) == "HTTP 500: Backend Error"


def test_a_google_error_with_no_message_is_the_status_alone(server: _Server) -> None:
    server.answer.body = b'{"error": {"code": 500}}'
    assert _refusal_by_post(server) == "HTTP 500"


def test_a_google_error_with_an_empty_message_is_the_status_alone(server: _Server) -> None:
    server.answer.body = b'{"error": {"code": 500, "message": ""}}'
    assert _refusal_by_post(server) == "HTTP 500"


def test_an_error_text_of_the_token_endpoint_stays_as_its_json(server: _Server) -> None:
    server.answer.status = 400
    server.answer.body = b'{"error": "invalid_grant", "error_description": "Bad Request"}'
    assert (
        _refusal_by_post(server)
        == 'HTTP 400: {"error": "invalid_grant", "error_description": "Bad Request"}'
    )


def test_a_json_body_with_no_error_stays_as_its_json(server: _Server) -> None:
    server.answer.body = b'{"ok": false}'
    assert _refusal_by_post(server) == 'HTTP 500: {"ok": false}'

"""Tests for punchlist.http_json -- an answer outside 2xx whose body is empty, blank or a text, on a
local http.server."""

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


def test_a_post_refused_with_an_empty_body_is_the_status_alone(server: _Server) -> None:
    assert _refusal_by_post(server) == "HTTP 500"


def test_a_get_refused_with_an_empty_body_is_the_status_alone(server: _Server) -> None:
    assert _refusal_by_get(server) == "HTTP 500"


def test_a_refusal_with_a_blank_body_is_the_status_alone(server: _Server) -> None:
    server.answer.body = b"  \n"
    assert _refusal_by_post(server) == "HTTP 500"


def test_an_empty_refusal_of_another_status_is_the_status_alone(server: _Server) -> None:
    server.answer.status = 404
    assert _refusal_by_get(server) == "HTTP 404"


def test_a_refusal_with_a_text_body_keeps_the_text_after_the_status(server: _Server) -> None:
    server.answer.body = b"Backend Error"
    assert _refusal_by_post(server) == "HTTP 500: Backend Error"

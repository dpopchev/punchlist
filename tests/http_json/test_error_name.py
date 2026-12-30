"""Tests for punchlist.http_json -- the error name of an answer outside 2xx: the word that the
`error` key of its JSON body names, the name the token module decides a refusal by, and empty
where the body names none. The text of the error is kept as it was."""

from collections.abc import Iterator
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from punchlist.http_json import HttpError, post_form

pytestmark = pytest.mark.edge


@dataclass
class _Answer:
    status: int = 400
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


def _refusal(server: _Server) -> HttpError:
    with pytest.raises(HttpError) as refused:
        post_form(server.url, {"grant_type": "refresh_token"})
    return refused.value


def test_an_error_answer_names_the_error_of_its_error_key(server: _Server) -> None:
    server.answer.body = (
        b'{"error": "invalid_client", "error_description": "invalid_grant is in this text only."}'
    )
    assert _refusal(server).error_name == "invalid_client"


def test_the_text_of_an_error_answer_is_kept_as_its_json(server: _Server) -> None:
    server.answer.body = (
        b'{"error": "invalid_client", "error_description": "invalid_grant is in this text only."}'
    )
    assert str(_refusal(server)) == (
        'HTTP 400: {"error": "invalid_client", "error_description": '
        '"invalid_grant is in this text only."}'
    )


def test_a_google_error_object_names_no_error(server: _Server) -> None:
    server.answer.status = 403
    server.answer.body = b'{"error": {"code": 403, "message": "Forbidden"}}'
    assert _refusal(server).error_name == ""


def test_a_body_with_no_error_key_names_no_error(server: _Server) -> None:
    server.answer.body = b'{"ok": false}'
    assert _refusal(server).error_name == ""


def test_a_body_that_is_no_json_object_names_no_error(server: _Server) -> None:
    server.answer.body = b'["invalid_grant"]'
    assert _refusal(server).error_name == ""


def test_a_body_that_is_not_json_names_no_error(server: _Server) -> None:
    server.answer.status = 500
    server.answer.body = b"<html>Backend Error</html>"
    assert _refusal(server).error_name == ""


def test_a_body_with_a_byte_that_is_no_utf_8_still_names_its_error(server: _Server) -> None:
    server.answer.body = b'{"error": "invalid_grant", "error_description": "\xff"}'
    assert _refusal(server).error_name == "invalid_grant"

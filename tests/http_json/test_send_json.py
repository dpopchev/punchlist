"""The request that writes: a JSON body sent with a method and a bearer, against a local server."""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from punchlist.http_json import HttpError, WriteMethod, send_json

pytestmark = pytest.mark.edge


@dataclass
class _Seen:
    method: str = ""
    path: str = ""
    content_type: str = ""
    authorization: str = ""
    body: object = None
    status: int = 200
    answer: bytes = b'{"id": "t1", "title": "Taken"}'


@dataclass(frozen=True)
class _Server:
    url: str
    seen: _Seen


def _handler(seen: _Seen) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_PATCH(self) -> None:
            seen.method = self.command
            seen.path = self.path
            seen.content_type = self.headers.get("Content-Type", "")
            seen.authorization = self.headers.get("Authorization", "")
            length = int(self.headers.get("Content-Length", "0"))
            seen.body = json.loads(self.rfile.read(length))
            self.send_response(seen.status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(seen.answer)))
            self.end_headers()
            self.wfile.write(seen.answer)

        def log_message(self, format: str, *args: object) -> None:
            pass

    return Handler


@pytest.fixture
def server() -> Iterator[_Server]:
    seen = _Seen()
    httpd = HTTPServer(("127.0.0.1", 0), _handler(seen))
    thread = Thread(target=lambda: httpd.serve_forever(poll_interval=0.01), daemon=True)
    thread.start()
    yield _Server(f"http://127.0.0.1:{httpd.server_address[1]}/lists/l1/tasks/t1", seen)
    httpd.shutdown()
    httpd.server_close()
    thread.join()


def _patch(server: _Server) -> object:
    return send_json(WriteMethod.PATCH, server.url, "tok", {"title": "Taken", "due": None})


def test_it_sends_the_request_with_the_method_given(server: _Server) -> None:
    _patch(server)
    assert server.seen.method == "PATCH"


def test_it_sends_the_request_to_the_address_given(server: _Server) -> None:
    _patch(server)
    assert server.seen.path == "/lists/l1/tasks/t1"


def test_it_sends_the_body_as_json_with_a_null_kept(server: _Server) -> None:
    _patch(server)
    assert server.seen.body == {"title": "Taken", "due": None}


def test_it_says_the_body_is_json(server: _Server) -> None:
    _patch(server)
    assert server.seen.content_type == "application/json"


def test_it_sends_the_bearer_as_the_authorization_header(server: _Server) -> None:
    _patch(server)
    assert server.seen.authorization == "Bearer tok"


def test_it_returns_the_json_of_the_answer(server: _Server) -> None:
    assert _patch(server) == {"id": "t1", "title": "Taken"}


def test_an_empty_answer_is_an_empty_object(server: _Server) -> None:
    server.seen.answer = b""
    assert _patch(server) == {}


def test_an_answer_outside_2xx_is_refused_with_its_status(server: _Server) -> None:
    server.seen.status = 404
    with pytest.raises(HttpError) as refused:
        _patch(server)
    assert refused.value.status == 404


def test_the_refusal_holds_no_bearer(server: _Server) -> None:
    server.seen.status = 401
    with pytest.raises(HttpError) as refused:
        send_json(WriteMethod.PATCH, server.url, "tok-secret", {})
    assert "tok-secret" not in str(refused.value)

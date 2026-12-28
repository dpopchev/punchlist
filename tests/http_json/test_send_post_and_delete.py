"""The requests that make and delete: a POST with a JSON body and a DELETE with none, against a
local server."""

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
    content_type: str | None = None
    length: str | None = None
    body: bytes = b""
    status: int = 200
    answer: bytes = b'{"id": "t2", "title": "Made"}'


@dataclass(frozen=True)
class _Server:
    url: str
    seen: _Seen


def _handler(seen: _Seen) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def _record(self) -> None:
            seen.method = self.command
            seen.path = self.path
            seen.content_type = self.headers.get("Content-Type")
            seen.length = self.headers.get("Content-Length")
            seen.body = self.rfile.read(int(seen.length or "0"))
            self.send_response(seen.status)
            self.send_header("Content-Length", str(len(seen.answer)))
            self.end_headers()
            self.wfile.write(seen.answer)

        def do_POST(self) -> None:
            self._record()

        def do_DELETE(self) -> None:
            self._record()

        def log_message(self, format: str, *args: object) -> None:
            pass

    return Handler


@pytest.fixture
def server() -> Iterator[_Server]:
    seen = _Seen()
    httpd = HTTPServer(("127.0.0.1", 0), _handler(seen))
    thread = Thread(target=lambda: httpd.serve_forever(poll_interval=0.01), daemon=True)
    thread.start()
    yield _Server(f"http://127.0.0.1:{httpd.server_address[1]}/lists/l1/tasks", seen)
    httpd.shutdown()
    httpd.server_close()
    thread.join()


def test_a_post_is_sent_with_the_method_post(server: _Server) -> None:
    send_json(WriteMethod.POST, server.url, "tok", {"title": "Made"})
    assert server.seen.method == "POST"


def test_a_post_sends_its_body_as_json(server: _Server) -> None:
    send_json(WriteMethod.POST, server.url, "tok", {"title": "Made"})
    assert json.loads(server.seen.body) == {"title": "Made"}


def test_a_post_returns_the_json_of_the_answer(server: _Server) -> None:
    answer = send_json(WriteMethod.POST, server.url + "?parent=p", "tok", {"title": "Made"})
    assert answer == {"id": "t2", "title": "Made"}


def test_a_post_keeps_the_query_of_its_address(server: _Server) -> None:
    send_json(WriteMethod.POST, server.url + "?parent=p&previous=q", "tok", {"title": "Made"})
    assert server.seen.path == "/lists/l1/tasks?parent=p&previous=q"


def test_a_delete_is_sent_with_the_method_delete(server: _Server) -> None:
    send_json(WriteMethod.DELETE, server.url + "/t1", "tok", {})
    assert server.seen.method == "DELETE"


def test_a_delete_sends_no_body(server: _Server) -> None:
    send_json(WriteMethod.DELETE, server.url + "/t1", "tok", {"title": "never sent"})
    assert server.seen.body == b""


def test_a_delete_says_no_body_is_json(server: _Server) -> None:
    send_json(WriteMethod.DELETE, server.url + "/t1", "tok", {})
    assert server.seen.content_type is None


def test_the_empty_answer_of_a_delete_is_an_empty_object(server: _Server) -> None:
    server.seen.answer = b""
    assert send_json(WriteMethod.DELETE, server.url + "/t1", "tok", {}) == {}


def test_a_delete_outside_2xx_is_refused_with_its_status(server: _Server) -> None:
    server.seen.status = 404
    with pytest.raises(HttpError) as refused:
        send_json(WriteMethod.DELETE, server.url + "/t1", "tok", {})
    assert refused.value.status == 404


def test_a_delete_refused_with_the_status_410_holds_it(server: _Server) -> None:
    server.seen.status = 410
    with pytest.raises(HttpError) as refused:
        send_json(WriteMethod.DELETE, server.url + "/t1", "tok", {})
    assert refused.value.status == 410


def test_the_refusal_of_a_delete_holds_no_bearer(server: _Server) -> None:
    server.seen.status = 500
    with pytest.raises(HttpError) as refused:
        send_json(WriteMethod.DELETE, server.url + "/t1", "tok-secret", {})
    assert "tok-secret" not in str(refused.value)

"""Tests for punchlist.http_json -- a 2xx answer whose body is not JSON, on a local http.server."""

from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from punchlist.http_json import HttpError, get_json, post_form

pytestmark = pytest.mark.edge


class _PageHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self._answer_page()

    def do_GET(self) -> None:
        self._answer_page()

    def _answer_page(self) -> None:
        body = b"<html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def url() -> Iterator[str]:
    httpd = HTTPServer(("127.0.0.1", 0), _PageHandler)
    thread = Thread(target=lambda: httpd.serve_forever(poll_interval=0.01), daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}/"
    httpd.shutdown()
    httpd.server_close()
    thread.join()


def test_post_form_refuses_a_body_that_is_not_json(url: str) -> None:
    with pytest.raises(HttpError, match="the answer is not JSON"):
        post_form(url, {})


def test_get_json_refuses_a_body_that_is_not_json(url: str) -> None:
    with pytest.raises(HttpError, match="the answer is not JSON"):
        get_json(url, "token")


def test_refusal_of_a_body_that_is_not_json_holds_the_status_of_the_answer(url: str) -> None:
    with pytest.raises(HttpError) as raised:
        post_form(url, {})
    assert raised.value.status == 200


def test_refusal_of_a_body_that_is_not_json_holds_no_part_of_the_body(url: str) -> None:
    with pytest.raises(HttpError) as raised:
        post_form(url, {})
    assert "<html>" not in str(raised.value)

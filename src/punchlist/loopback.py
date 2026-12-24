"""The loopback receiver of the login -- one GET on 127.0.0.1, the redirect of Google."""

from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qsl, urlsplit

_PAGE = b"<html><body><p>gtasks is connected. You can close this tab.</p></body></html>"


class LoopbackTimeout(TimeoutError):  # noqa: N818 -- the name the login run and its tests use
    """No redirect arrived on the loopback port within the time given."""


# Blocks for one GET, given a timeout in seconds; returns its query parameters.
Wait = Callable[[float], dict[str, str]]


class _Receiver(HTTPServer):
    """Keeps the query parameters of the one GET it answers."""

    received: dict[str, str] | None = None


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if not isinstance(self.server, _Receiver):
            raise TypeError("the handler serves only the receiver of the loopback")
        self.server.received = dict(parse_qsl(urlsplit(self.path).query))
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(_PAGE)))
        self.end_headers()
        self.wfile.write(_PAGE)

    def log_message(self, format: str, *args: object) -> None:
        """Stay silent: the request line holds the code of the login."""


def open_loopback() -> tuple[int, Wait]:
    """Bind 127.0.0.1 on a free port; return the port and the `wait` for one GET on it.

    `wait(timeout)` answers the browser, closes the socket and returns the query parameters;
    with no GET in time it closes the socket and raises LoopbackTimeout.
    """
    server = _Receiver(("127.0.0.1", 0), _Handler)
    port = int(server.server_address[1])

    def wait(timeout: float) -> dict[str, str]:
        server.timeout = timeout
        try:
            server.handle_request()
        finally:
            server.server_close()
        if server.received is None:
            raise LoopbackTimeout(f"no redirect arrived within {timeout:g} seconds")
        return server.received

    return port, wait

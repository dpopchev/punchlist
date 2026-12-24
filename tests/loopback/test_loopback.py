"""Tests for punchlist.loopback -- the receiver of the redirect, against the real local socket."""

import urllib.request
from threading import Thread

import pytest

from punchlist.loopback import LoopbackTimeout, open_loopback

pytestmark = pytest.mark.edge


def test_wait_returns_the_query_parameters_of_the_get() -> None:
    port, wait = open_loopback()
    sent = Thread(
        target=lambda: urllib.request.urlopen(f"http://127.0.0.1:{port}/?code=c&state=s").read()
    )
    sent.start()
    received = wait(5.0)
    sent.join()
    assert received == {"code": "c", "state": "s"}


def test_the_browser_is_answered_with_a_page_saying_the_tab_can_be_closed() -> None:
    port, wait = open_loopback()
    answers: list[str] = []
    sent = Thread(
        target=lambda: answers.append(
            urllib.request.urlopen(f"http://127.0.0.1:{port}/?code=c").read().decode()
        )
    )
    sent.start()
    wait(5.0)
    sent.join()
    assert "close" in answers[0]


def test_a_wait_with_no_get_is_refused() -> None:
    _, wait = open_loopback()
    with pytest.raises(LoopbackTimeout):
        wait(0.1)

"""A test run shortens the wait of the test driver for each pressed key and leaves a pause as the
library has it."""

import asyncio
import time
from collections.abc import Awaitable, Callable

import pytest
from textual import _wait, app, pilot

pytestmark = pytest.mark.edge  # times the wait this run set on the installed textual


def _shortest(wait: Callable[[float], Awaitable[None]]) -> float:
    """The shortest of ten waits of an idle process, in seconds: load cannot make it shorter."""

    async def timed() -> float:
        start = time.monotonic()
        await wait(0)
        return time.monotonic() - start

    async def drive() -> float:
        return min([await timed() for _ in range(10)])

    return asyncio.run(drive())


def test_the_wait_for_a_key_is_shorter_than_one_step_of_the_library() -> None:
    assert _shortest(vars(app)["wait_for_idle"]) < 0.015


def test_a_pause_keeps_the_wait_of_the_library() -> None:
    assert vars(pilot)["wait_for_idle"] is _wait.wait_for_idle
